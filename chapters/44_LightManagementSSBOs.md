\newpage

# Chapter 44: Light Management & SSBOs

Replace raw light pointer arrays with a `LightManager` that owns its data and streams point lights to the GPU via a Shader Storage Buffer Object, removing the hard cap of four lights. Then give instanced objects shadows with a second depth shader.

---

## Introduction

In **Chapter 42b**, we gave every glTF object its material maps. In **Chapter 43**, we extracted the rendering pipeline into a composable `SceneRenderer`. The result was clean at the orchestration level—but light data was left in its original form from the early Blinn-Phong days:

```cpp
// SceneRenderer.h — Chapter 43
DirectionalLight* m_DirLight = nullptr;
glm::vec3* m_PointLightPositions = nullptr;
glm::vec3* m_PointLightColors = nullptr;
int m_PointLightCount = 0;
```

And in `RenderPassData`, mirrored as raw pointers again:

```cpp
// RenderPassData.h — Chapter 43
DirectionalLight* DirLight = nullptr;
glm::vec3* PointLightPositions = nullptr;
glm::vec3* PointLightColors = nullptr;
int PointLightCount = 0;
```

The `ForwardRenderPath` then uploaded each light individually in a loop:

```cpp
shader->SetInt("u_LightCount", lightCount);
for (int i = 0; i < lightCount; ++i)
{
    shader->SetVec3("u_LightPositions[" + std::to_string(i) + "]", data.PointLightPositions[i]);
    shader->SetVec3("u_LightColors[" + std::to_string(i) + "]", data.PointLightColors[i]);
}
```

And the shader declared a fixed-size array:

```glsl
uniform vec3 u_LightPositions[4];
uniform vec3 u_LightColors[4];
uniform int u_LightCount;
```

**Three concrete problems:**

| Problem | Consequence |
|---------|-------------|
| **Pointer ownership** | `SceneRenderer` doesn't own the light data — it borrows raw pointers from `SandboxApp`. Lifetime bugs are silent. |
| **Separated position and color** | `PointLight` (Ch17) already bundles position, attenuation, and color together. The engine was ignoring attenuation and passing position/color as separate arrays. |
| **Fixed cap of 4** | The uniform array is declared at compile time. More than 4 lights requires a shader recompile. |

**This chapter's solution**: a `ShaderStorageBuffer` class that streams an arbitrary-length array of lights to the GPU, and a `LightManager` that owns the lights, manages the dirty state, and drives the upload.

---

## What We're Building

| Class / File | Description |
|---|---|
| **ShaderStorageBuffer** | RAII wrapper for `GL_SHADER_STORAGE_BUFFER`. Like `VertexBuffer` (Ch9) but for SSBOs. |
| **GPUPointLight** | POD struct matching the GLSL `std430` layout. Uploaded as a tightly-packed array. |
| **LightManager** | Owns `DirectionalLight` (value) and `vector<PointLight>`. Converts to `GPUPointLight`, uploads via dirty flag. |
| **RenderPassData** update | Replace four raw pointer fields with `LightManager* Lights`. |
| **SceneRenderer** update | Create and own `LightManager`. New API: `SetDirectionalLight(const&)`, `AddPointLight`, `ClearPointLights`. |
| **ForwardRenderPath** update | Set `u_PointLightCount` uniform. |
| **defaultlit.shader** update | `layout(std430, binding=0) readonly buffer LightBuffer`; tri-factor attenuation. |
| **ShadowPass** update | `shadow_depth_instanced.shader` and a second draw loop, so instanced objects cast shadows. |

---

## Background: SSBOs vs Uniforms

Before writing code, it helps to know exactly what an SSBO is and why it fits this use case.

### Three ways to get data into a shader

| Mechanism | Size Limit | Writable from Shader | Variable-length array | Use case |
|---|---|---|---|---|
| Uniform variables | At least 1024 `float` values per shader stage | No | No (fixed at compile time) | Per-frame scalars, matrices |
| Uniform Buffer Object (UBO) | ≥16 KB guaranteed, often 64 KB | No | No | Shared constant data across shaders |
| **Shader Storage Buffer (SSBO)** | ≥128 MB guaranteed | Yes | **Yes** (`T array[]`) | Large, variable-length data |

Point lights are the canonical SSBO use case: the count varies, the data is large enough to stress UBO limits in complex scenes, and the shader only needs to read it.

### The GL call that matters

```cpp
// Bind an SSBO to a numbered "binding point"
glBindBufferBase(GL_SHADER_STORAGE_BUFFER, bindingPoint, m_ssbo);
```

The binding point is just an integer index—a rendezvous point between C++ and GLSL:

```cpp
// C++: bind to point 0
glBindBufferBase(GL_SHADER_STORAGE_BUFFER, 0, m_ssbo);
```

```glsl
// GLSL: declare at point 0
layout(std430, binding = 0) readonly buffer LightBuffer { ... };
```

As long as both sides use the same integer, the GPU knows which buffer to read.

---

## Step 1: ShaderStorageBuffer

Create the RAII wrapper. It mirrors `VertexBuffer` (Chapter 9): generate on construction, delete on destruction, no copying.

**Create `VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.h
// Chapter 44: Light Management & SSBOs — RAII wrapper for GL_SHADER_STORAGE_BUFFER.
// Mirrors VertexBuffer (Chapter 9): construct, SetData, Bind to a binding point, destroy.

#pragma once

#include "VizEngine/Core.h"
#include <cstddef>

namespace VizEngine
{
    /**
     * ShaderStorageBuffer wraps a GL_SHADER_STORAGE_BUFFER (SSBO).
     *
     * SSBOs (OpenGL 4.3+) are like uniform buffers but:
     *   - Readable AND writable from shaders
     *   - Much larger capacity (at least 128 MB guaranteed)
     *   - Support variable-length arrays (`[]` in GLSL)
     *
     * Usage:
     *   ShaderStorageBuffer ssbo;
     *   ssbo.SetData(data.data(), data.size() * sizeof(T));  // upload
     *   ssbo.Bind(0);  // bind to binding point 0 → layout(binding=0) in shader
     */
    class VizEngine_API ShaderStorageBuffer
    {
    public:
        ShaderStorageBuffer();
        ~ShaderStorageBuffer();

        // Prevent copying — one buffer, one owner.
        ShaderStorageBuffer(const ShaderStorageBuffer&) = delete;
        ShaderStorageBuffer& operator=(const ShaderStorageBuffer&) = delete;

        // Allow moving.
        ShaderStorageBuffer(ShaderStorageBuffer&& other) noexcept;
        ShaderStorageBuffer& operator=(ShaderStorageBuffer&& other) noexcept;

        /**
         * Upload data to the GPU.
         * If size <= previously allocated size, uses glBufferSubData (no reallocation).
         * Otherwise reallocates with glBufferData and GL_DYNAMIC_DRAW.
         */
        void SetData(const void* data, size_t size);

        /**
         * Bind this SSBO to a numbered binding point.
         * Must match `layout(std430, binding = N)` in the GLSL shader.
         */
        void Bind(unsigned int bindingPoint) const;

        void Unbind(unsigned int bindingPoint) const;

        unsigned int GetID() const { return m_ssbo; }

    private:
        unsigned int m_ssbo = 0;
        size_t       m_allocatedSize = 0;
    };
}
```

**Create `VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.cpp
// Chapter 44: Light Management & SSBOs

#include "ShaderStorageBuffer.h"
#include <glad/glad.h>

namespace VizEngine
{
    ShaderStorageBuffer::ShaderStorageBuffer()
    {
        glGenBuffers(1, &m_ssbo);
    }

    ShaderStorageBuffer::~ShaderStorageBuffer()
    {
        if (m_ssbo)
            glDeleteBuffers(1, &m_ssbo);
    }

    ShaderStorageBuffer::ShaderStorageBuffer(ShaderStorageBuffer&& other) noexcept
        : m_ssbo(other.m_ssbo), m_allocatedSize(other.m_allocatedSize)
    {
        other.m_ssbo = 0;
        other.m_allocatedSize = 0;
    }

    ShaderStorageBuffer& ShaderStorageBuffer::operator=(ShaderStorageBuffer&& other) noexcept
    {
        if (this != &other)
        {
            if (m_ssbo)
                glDeleteBuffers(1, &m_ssbo);
            m_ssbo = other.m_ssbo;
            m_allocatedSize = other.m_allocatedSize;
            other.m_ssbo = 0;
            other.m_allocatedSize = 0;
        }
        return *this;
    }

    void ShaderStorageBuffer::SetData(const void* data, size_t size)
    {
        if (size == 0) return;

        glBindBuffer(GL_SHADER_STORAGE_BUFFER, m_ssbo);

        if (m_allocatedSize > 0 && size <= m_allocatedSize)
        {
            // Reuse existing allocation — no realloc overhead.
            glBufferSubData(GL_SHADER_STORAGE_BUFFER, 0, (GLsizeiptr)size, data);
        }
        else
        {
            // Allocate (or grow) the buffer.
            glBufferData(GL_SHADER_STORAGE_BUFFER, (GLsizeiptr)size, data, GL_DYNAMIC_DRAW);
            m_allocatedSize = size;
        }

        glBindBuffer(GL_SHADER_STORAGE_BUFFER, 0);
    }

    void ShaderStorageBuffer::Bind(unsigned int bindingPoint) const
    {
        glBindBufferBase(GL_SHADER_STORAGE_BUFFER, bindingPoint, m_ssbo);
    }

    void ShaderStorageBuffer::Unbind(unsigned int bindingPoint) const
    {
        glBindBufferBase(GL_SHADER_STORAGE_BUFFER, bindingPoint, 0);
    }
}
```

### SetData: the allocation strategy

`SetData` tracks the last-allocated size and avoids a full `glBufferData` reallocation when the new data fits the existing buffer:

```
First frame (10 lights, 480 B):
  m_allocatedSize == 0 → glBufferData(480 B, GL_DYNAMIC_DRAW)
  m_allocatedSize = 480

Second frame (still 10 lights, 480 B):
  480 <= 480 → glBufferSubData (no realloc, faster)

Third frame (20 lights, 960 B):
  960 > 480 → glBufferData(960 B) — grows the buffer
  m_allocatedSize = 960
```

`glBufferData` orphans the old buffer and allocates a new one; the GPU can pipeline this without a stall. `glBufferSubData` just copies into the existing allocation — faster when the size is stable.

---

## Step 2: GPUPointLight and std430 Layout

Before building `LightManager`, we need to understand *why* the C++ struct must be written exactly the way it is.

### The std430 layout rules

GLSL's `std430` packing defines precise alignment rules for every type:

| GLSL type | Base alignment (bytes) |
|---|---|
| `float` | 4 |
| `vec2` | 8 |
| `vec3` | **16** (rounded up) |
| `vec4` | 16 |
| `struct` | the largest alignment of its members |

The size of a struct is rounded up to a multiple of its alignment, so that every array element starts correctly. The other buffer layout, `std140`, rounds the alignment of structs and arrays up to 16 bytes in addition. `std430` does not.

The key trap: **`vec3` has 16-byte alignment**. If you declare a GLSL struct with a `vec3` field, the GPU expects it at a 16-byte boundary, and a second `vec3` after it starts 16 bytes later, not 12. A C++ `glm::vec3` is only 12 bytes—so if you just `memcpy` a `glm::vec3` array, the GPU reads garbage.

### The solution: vec4 instead of vec3

Use `vec4` for position and color. A `vec4` is naturally 16-byte aligned and 16 bytes in size—there is no padding. The C++ `glm::vec4` has identical layout. The GPU reads exactly what you write.

```
GPUPointLight memory layout (std430):

Offset  Size  Field
──────  ────  ─────
0       16    Position  (vec4: xyz = world pos, w unused)
16      16    Color     (vec4: xyz = diffuse radiance, w unused)
32       4    Constant
36       4    Linear
40       4    Quadratic
44       4    _pad
Total   48 bytes — multiple of 16 ✓
```

The C++ struct mirrors this exactly:

```cpp
struct GPUPointLight
{
    glm::vec4 Position;   // 16 bytes
    glm::vec4 Color;      // 16 bytes
    float Constant;       //  4 bytes
    float Linear;         //  4 bytes
    float Quadratic;      //  4 bytes
    float _pad = 0.0f;    //  4 bytes (explicit — no surprises)
};                        // 48 bytes total
static_assert(sizeof(GPUPointLight) == 48,
    "GPUPointLight must be 48 bytes for std430 compatibility");
```

The `static_assert` turns a silent runtime misread into a compile error. If you ever change the struct and break the layout, the build tells you immediately.

> [!NOTE]
> `GPUPointLight` is a *separate* struct from `PointLight` (Chapter 17). `PointLight` is the user-facing representation with `Ambient`, `Diffuse`, `Specular` — a Blinn-Phong legacy. `GPUPointLight` is the GPU-side layout optimized for PBR: just position, a single diffuse color (the radiance), and the three attenuation coefficients. `LightManager::Upload()` converts between them.

---

## Step 3: LightManager

`LightManager` owns the lights, manages a dirty flag, and drives the `ShaderStorageBuffer`.

**Create `VizEngine/src/VizEngine/Renderer/LightManager.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/LightManager.h
// Chapter 44: Light Management & SSBOs — owns scene lights and streams point lights
// to the GPU via a Shader Storage Buffer Object.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/Light.h"
#include "VizEngine/OpenGL/ShaderStorageBuffer.h"
#include "glm.hpp"
#include <vector>
#include <memory>

namespace VizEngine
{
    /**
     * GPU-side point light struct matching GLSL std430 layout.
     *
     * std430 aligns a vec3 to 16 bytes but gives it a size of 12, so a vec3 or vec4 after
     * it starts 4 bytes later than in C++, while a float moves into the gap.
     * A vec4 has size and alignment 16, so both layouts agree.
     *
     * Size: 2 × vec4 (32 B) + 3 × float + pad (16 B) = 48 bytes per light.
     * The GLSL counterpart (layout(std430)) produces the same 48-byte stride.
     */
    struct GPUPointLight
    {
        glm::vec4 Position;   // xyz = world position, w unused
        glm::vec4 Color;      // xyz = diffuse radiance,  w unused
        float Constant;
        float Linear;
        float Quadratic;
        float _pad = 0.0f;
    };
    static_assert(sizeof(GPUPointLight) == 48, "GPUPointLight must be 48 bytes for std430 compatibility");

    /**
     * LightManager owns the scene's lights and handles GPU upload.
     *
     * Responsibilities:
     *   - Stores DirectionalLight (value, not pointer — no dangling risk)
     *   - Stores an arbitrary number of PointLights (vector, no fixed cap)
     *   - Converts PointLight → GPUPointLight and uploads to SSBO on demand
     *   - Dirty flag: skips re-upload when lights haven't changed
     *
     * SceneRenderer owns one LightManager and calls Upload() + Bind() each frame
     * before dispatching to the active render path.
     */
    class VizEngine_API LightManager
    {
    public:
        LightManager();

        // =====================================================================
        // Mutation (each sets m_Dirty = true)
        // =====================================================================

        void AddPointLight(const PointLight& light);
        void ClearPointLights();
        void SetDirectionalLight(const DirectionalLight& light);
        void ClearDirectionalLight();

        // =====================================================================
        // Accessors
        // =====================================================================

        const DirectionalLight& GetDirectionalLight() const { return m_DirLight; }
        bool HasDirectionalLight() const { return m_HasDirLight; }
        int  GetPointLightCount() const  { return static_cast<int>(m_PointLights.size()); }

        // =====================================================================
        // GPU operations (called by SceneRenderer once per frame)
        // =====================================================================

        /**
         * Convert PointLights to GPUPointLight array and upload to SSBO.
         * No-op if nothing changed since last Upload().
         */
        void Upload();

        /**
         * Bind the SSBO to a numbered binding point.
         * Must match `layout(std430, binding = N)` in the shader.
         * Default binding point 0 matches the defaultlit.shader LightBuffer block.
         */
        void Bind(unsigned int bindingPoint = 0) const;

    private:
        DirectionalLight         m_DirLight;
        bool                     m_HasDirLight = false;

        std::vector<PointLight>  m_PointLights;

        std::unique_ptr<ShaderStorageBuffer> m_SSBO;
        bool m_Dirty = true;
    };
}
```

**Create `VizEngine/src/VizEngine/Renderer/LightManager.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/LightManager.cpp
// Chapter 44: Light Management & SSBOs

#include "LightManager.h"

namespace VizEngine
{
    LightManager::LightManager()
        : m_SSBO(std::make_unique<ShaderStorageBuffer>())
    {
    }

    void LightManager::AddPointLight(const PointLight& light)
    {
        m_PointLights.push_back(light);
        m_Dirty = true;
    }

    void LightManager::ClearPointLights()
    {
        m_PointLights.clear();
        m_Dirty = true;
    }

    void LightManager::SetDirectionalLight(const DirectionalLight& light)
    {
        m_DirLight = light;
        m_HasDirLight = true;
        m_Dirty = true;
    }

    void LightManager::ClearDirectionalLight()
    {
        m_HasDirLight = false;
        m_DirLight = DirectionalLight{};
        m_Dirty = true;
    }

    void LightManager::Upload()
    {
        if (!m_Dirty)
            return;

        if (m_PointLights.empty())
        {
            // Upload a single zero-filled light so the SSBO is never empty.
            // The shader uses u_PointLightCount to skip the loop — this is safe.
            GPUPointLight empty{};
            m_SSBO->SetData(&empty, sizeof(GPUPointLight));
        }
        else
        {
            // Convert PointLight (Blinn-Phong layout) → GPUPointLight (std430).
            std::vector<GPUPointLight> gpu;
            gpu.reserve(m_PointLights.size());

            for (const auto& pl : m_PointLights)
            {
                GPUPointLight g;
                g.Position  = glm::vec4(pl.Position,  0.0f);
                g.Color     = glm::vec4(pl.Diffuse,   0.0f);  // PBR uses diffuse as radiance
                g.Constant  = pl.Constant;
                g.Linear    = pl.Linear;
                g.Quadratic = pl.Quadratic;
                g._pad      = 0.0f;
                gpu.push_back(g);
            }

            m_SSBO->SetData(gpu.data(), gpu.size() * sizeof(GPUPointLight));
        }

        m_Dirty = false;
    }

    void LightManager::Bind(unsigned int bindingPoint) const
    {
        m_SSBO->Bind(bindingPoint);
    }
}
```

### The dirty flag

Every mutation method sets `m_Dirty = true`. `Upload()` checks the flag first and returns early if nothing changed:

```
Frame N:   AddPointLight() called → m_Dirty = true
           Upload() → converts + uploads → m_Dirty = false

Frame N+1: No changes
           Upload() → m_Dirty == false → early return (no GL call)

Frame N+2: ColorEdit3 in UI → ClearPointLights + AddPointLight → m_Dirty = true
           Upload() → re-converts + uploads → m_Dirty = false
```

The dirty flag makes the common case (static lights, most frames) zero-overhead at the upload level.

### Why a placeholder when empty?

Uploading a single zeroed element is a belt-and-suspenders measure — the buffer is always a valid, non-empty allocation regardless of what any driver does with a zero-size SSBO. The shader's `u_PointLightCount` uniform controls loop iteration count, so the placeholder is never read.

---

## Step 4: Wire SceneRenderer

### RenderPassData

Replace the four raw pointer light fields with a single `LightManager*`. A forward declaration is enough. The one of `DirectionalLight` goes away, since only the raw pointer field needed it:

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/RenderPassData.h
 // Chapter 43: Shared data structures for the multi-pass rendering pipeline.
+// Chapter 44: Light data replaced with LightManager pointer (SSBO-backed).

 #pragma once
...
 	class Skybox;
 	class FullscreenQuad;
-	struct DirectionalLight;
+	class LightManager;

 	/**
...
 		float IBLIntensity = 0.3f;

-		// Light data (forward path uses these directly)
-		DirectionalLight* DirLight = nullptr;
-		glm::vec3* PointLightPositions = nullptr;
-		glm::vec3* PointLightColors = nullptr;
-		int PointLightCount = 0;
+		// Light data — LightManager owns lights + SSBO (Chapter 44).
+		// Upload() and Bind() called by SceneRenderer before Execute().
+		LightManager* Lights = nullptr;

 		// Lower hemisphere fallback
```

### SceneRenderer.h

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 43: Central orchestrator for the rendering pipeline.
 // Composes shadow pass, render path, and post-processing into a single Render() call.
+// Chapter 44: Light ownership moved to LightManager (SSBO-backed, no fixed light cap).

 #pragma once
...
 	class ShadowPass;
 	class PostProcessPipeline;
+	class LightManager;
 	class Scene;
 	class Camera;
...
 	class Skybox;
 	struct DirectionalLight;
+	struct PointLight;

 	/**
...
 		float GetIBLIntensity() const { return m_IBLIntensity; }

-		// Lights
-		void SetDirectionalLight(DirectionalLight* light) { m_DirLight = light; }
-		void SetPointLights(glm::vec3* positions, glm::vec3* colors, int count);
+		// Lights (Chapter 44: owned by LightManager, no raw pointers)
+		void SetDirectionalLight(const DirectionalLight& light);
+		void AddPointLight(const PointLight& light);
+		void ClearPointLights();
+		LightManager* GetLightManager() { return m_LightManager.get(); }

 		// Lower hemisphere
...
 		float m_IBLIntensity = 0.3f;

-		// Lights (pointers to SandboxApp-owned data)
-		DirectionalLight* m_DirLight = nullptr;
-		glm::vec3* m_PointLightPositions = nullptr;
-		glm::vec3* m_PointLightColors = nullptr;
-		int m_PointLightCount = 0;
+		// Lights (Chapter 44: owned by LightManager)
+		std::unique_ptr<LightManager> m_LightManager;

 		// Lower hemisphere
```

### SceneRenderer.cpp

The constructor creates the `LightManager`. `Render()` calls `Upload()` and `Bind()` before the shadow pass, so the SSBO is ready for every pass that follows.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "PostProcessPipeline.h"
 #include "PBRMaterial.h"
+#include "LightManager.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
...
 		m_PostProcess = std::make_unique<PostProcessPipeline>(width, height);

+		// Create light manager (Chapter 44)
+		m_LightManager = std::make_unique<LightManager>();
+
 		// Default to forward rendering
 		m_ActivePath = std::make_unique<ForwardRenderPath>();
...
 		// =====================================================================
+		// 0. Light upload (Chapter 44) — convert + stream to SSBO before any pass
+		// =====================================================================
+		m_LightManager->Upload();
+		m_LightManager->Bind(0);
+
+		// =====================================================================
 		// 1. Shadow Pass (shared across all render paths)
 		// =====================================================================
 		ShadowData shadowData;
-		if (m_ShadowPass && m_ShadowPass->IsValid() && m_DirLight)
+		if (m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight())
 		{
-			shadowData = m_ShadowPass->Process(scene, *m_DirLight, renderer);
+			shadowData = m_ShadowPass->Process(scene, m_LightManager->GetDirectionalLight(), renderer);
 		}
...
 			passData.UseIBL = m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut;
 			passData.IBLIntensity = m_IBLIntensity;
-			passData.DirLight = m_DirLight;
-			passData.PointLightPositions = m_PointLightPositions;
-			passData.PointLightColors = m_PointLightColors;
-			passData.PointLightCount = m_PointLightCount;
+			passData.Lights = m_LightManager.get();
 			passData.LowerHemisphereColor = m_LowerHemisphereColor;
 			passData.LowerHemisphereIntensity = m_LowerHemisphereIntensity;
...
 	}

-	void SceneRenderer::SetPointLights(glm::vec3* positions, glm::vec3* colors, int count)
+	void SceneRenderer::SetDirectionalLight(const DirectionalLight& light)
 	{
-		if (count > 0 && (!positions || !colors))
-		{
-			m_PointLightPositions = nullptr;
-			m_PointLightColors = nullptr;
-			m_PointLightCount = 0;
-			return;
-		}
+		m_LightManager->SetDirectionalLight(light);
+	}

-		m_PointLightPositions = positions;
-		m_PointLightColors = colors;
-		m_PointLightCount = count;
+	void SceneRenderer::AddPointLight(const PointLight& light)
+	{
+		m_LightManager->AddPointLight(light);
+	}
+
+	void SceneRenderer::ClearPointLights()
+	{
+		m_LightManager->ClearPointLights();
 	}
```

### Why Upload before the shadow pass?

The shadow pass doesn't read the point light SSBO, but `Bind(0)` establishes the binding point for the duration of the frame. Once `glBindBufferBase` is called, the binding persists until explicitly changed. The forward pass executes after the shadow pass and reads the already-bound SSBO—no rebind needed.

If a later pass ever rebinds point 0, the render path that reads the lights must call `data.Lights->Bind(0)` again. Nothing does that yet.

---

## Step 5: Wire ForwardRenderPath

`SetupLighting` previously ran a loop building uniform strings like `"u_LightPositions[2]"`. That loop is gone. `SceneRenderer` has already bound the SSBO, so one integer uniform replaces it.

`RenderInstancedObject` has its own check of the directional light, so it changes too:

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 #include "ForwardRenderPath.h"
+#include "LightManager.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
...
 		shader->SetVec3("u_ViewPos", data.CameraPtr->GetPosition());

-		// Point lights (guard against null arrays)
-		int lightCount = data.PointLightCount;
-		if (lightCount > 0 && (!data.PointLightPositions || !data.PointLightColors))
-			lightCount = 0;
-
-		shader->SetInt("u_LightCount", lightCount);
-		for (int i = 0; i < lightCount; ++i)
+		// Point lights — SSBO already uploaded + bound by SceneRenderer before Execute().
+		// Just tell the shader how many entries are valid.
+		if (data.Lights)
 		{
-			shader->SetVec3("u_LightPositions[" + std::to_string(i) + "]",
-			                data.PointLightPositions[i]);
-			shader->SetVec3("u_LightColors[" + std::to_string(i) + "]",
-			                data.PointLightColors[i]);
+			shader->SetInt("u_PointLightCount", data.Lights->GetPointLightCount());
+		}
+		else
+		{
+			shader->SetInt("u_PointLightCount", 0);
 		}

-		// Directional light
-		if (data.DirLight)
+		// Directional light — single light, cheap to upload as uniforms.
+		if (data.Lights && data.Lights->HasDirectionalLight())
 		{
+			const auto& dl = data.Lights->GetDirectionalLight();
 			shader->SetBool("u_UseDirLight", true);
-			shader->SetVec3("u_DirLightDirection", data.DirLight->GetDirection());
-			shader->SetVec3("u_DirLightColor", data.DirLight->Diffuse);
+			shader->SetVec3("u_DirLightDirection", dl.GetDirection());
+			shader->SetVec3("u_DirLightColor", dl.Diffuse);
 		}
 		else
...
 		shader.SetVec3("u_ViewPos", data.CameraPtr->GetPosition());

-		if (data.DirLight)
+		if (data.Lights && data.Lights->HasDirectionalLight())
 		{
-			shader.SetVec3("u_DirLightDirection", data.DirLight->GetDirection());
-			shader.SetVec3("u_DirLightColor", data.DirLight->Diffuse);
+			const auto& dl = data.Lights->GetDirectionalLight();
+			shader.SetVec3("u_DirLightDirection", dl.GetDirection());
+			shader.SetVec3("u_DirLightColor", dl.Diffuse);
 		}
```

---

## Step 6: Update the Shader

The shader change is the most visible part of this chapter. The fixed uniform arrays become a single SSBO block, and the attenuation model gains the full three-factor formula from Chapter 17.

### Replace the uniform arrays with the SSBO block

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 // ============================================================================
-// Lights (up to 4 point lights)
+// Lights — Chapter 44: SSBO replaces fixed uniform arrays (no 4-light cap).
+//
+// GPUPointLight must match the C++ GPUPointLight struct in LightManager.h.
+// std430 packs vec4 at 16-byte alignment, float at 4-byte — 48 bytes total.
 // ============================================================================
-uniform vec3 u_LightPositions[4];
-uniform vec3 u_LightColors[4];
-uniform int u_LightCount;
+struct PointLight
+{
+    vec4 Position;   // xyz = world position, w unused
+    vec4 Color;      // xyz = diffuse radiance, w unused
+    float Constant;
+    float Linear;
+    float Quadratic;
+    float _pad;
+};
+
+layout(std430, binding = 0) readonly buffer LightBuffer
+{
+    PointLight lights[];
+};
+uniform int u_PointLightCount;

 // ============================================================================
```

### Update the lighting loop

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
     vec3 Lo = vec3(0.0);

-    for (int i = 0; i < u_LightCount; ++i)
+    for (int i = 0; i < u_PointLightCount; ++i)
     {
         // ====================================================================
-        // Per-Light Calculations
+        // Per-Light Calculations (Chapter 44: reads from SSBO, not uniform array)
         // ====================================================================

         // Light direction and distance
-        vec3 L = normalize(u_LightPositions[i] - v_WorldPos);
+        vec3 lightPos = lights[i].Position.xyz;
+        vec3 L = normalize(lightPos - v_WorldPos);
         vec3 H = normalize(V + L);  // Halfway vector
-        float dist = length(u_LightPositions[i] - v_WorldPos);
+        float dist = length(lightPos - v_WorldPos);

-        // Attenuation (inverse square law)
-        float attenuation = 1.0 / (dist * dist);
-        vec3 radiance = u_LightColors[i] * attenuation;
+        // Attenuation — tri-factor model (Chapter 17) replaces inverse-square.
+        // 1 / (Kc + Kl*d + Kq*d²) gives artist-controllable falloff.
+        float attenuation = 1.0 / (lights[i].Constant
+                                  + lights[i].Linear    * dist
+                                  + lights[i].Quadratic * dist * dist);
+        vec3 radiance = lights[i].Color.xyz * attenuation;

         // ====================================================================
```

### Attenuation: inverse-square vs tri-factor

The old shader used `1.0 / (distance * distance)` — the physically correct inverse-square law. The new shader uses the tri-factor model from Chapter 17's `PointLight` struct:

```
attenuation = 1 / (Kc + Kl*d + Kq*d²)
```

This gives artists three knobs:

| Coefficient | Effect |
|---|---|
| **Kc** (Constant) | Keeps the result at 1.0 or less, even at distance 0. Keep at 1.0. |
| **Kl** (Linear) | Linear falloff. Larger → faster dropoff. |
| **Kq** (Quadratic) | Quadratic falloff. Dominates at distance. |

The `PointLight` struct's defaults are `Constant=1.0`, `Linear=0.09`, `Quadratic=0.032`.

**This changes the brightness of the scene.** The light now falls off more slowly:

| Distance | Inverse-square | Tri-factor (defaults) |
|---|---|---|
| 1 | 1.0 | 0.89 |
| 5 | 0.04 | 0.44 |
| 10 | 0.01 | 0.20 |
| 20 | 0.0025 | 0.064 |
| 30 | 0.0011 | 0.031 |

At 10 units, a point light is about 20 times brighter than before. With the old intensity of 30, the four lights would drown the sun and its shadows. We lower the intensity to 3 in the next step. That is still about twice as bright as before at this distance, so the lights stay visible.

Neither formula ever reaches zero. Forward+ rendering in **Chapter 46** needs a distance at which a light stops, and it will add one.

---

## Step 7: Update SandboxApp

`SandboxApp` previously passed raw pointers and separate arrays. The new API takes values and individual lights.

**Initialization** (inside `OnCreate`):

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_SceneRenderer->SetUseIBL(m_UseIBL);
 		m_SceneRenderer->SetIBLIntensity(m_IBLIntensity);
-		m_SceneRenderer->SetDirectionalLight(&m_Light);
-		m_SceneRenderer->SetPointLights(m_PBRLightPositions, m_PBRLightColors, 4);
+		m_SceneRenderer->SetDirectionalLight(m_Light);
+		for (int i = 0; i < 4; ++i)
+		{
+			VizEngine::PointLight pl;
+			pl.Position = m_PBRLightPositions[i];
+			pl.Diffuse  = m_PBRLightColors[i];
+			m_SceneRenderer->AddPointLight(pl);
+		}
 		m_SceneRenderer->SetSkybox(m_Skybox.get());
 		m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
```

**UI callbacks** — sync the `LightManager` when the user edits values. For point lights, a local lambda avoids repetition:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		uiManager.Text("Directional Light");
-		uiManager.DragFloat3("Direction", &m_Light.Direction.x, 0.01f, -1.0f, 1.0f);
+		if (uiManager.DragFloat3("Direction", &m_Light.Direction.x, 0.01f, -1.0f, 1.0f))
+			m_SceneRenderer->SetDirectionalLight(m_Light);
 		bool sunChanged = uiManager.SliderFloat("Sun Intensity", &m_SunIntensity, 0.0f, 20.0f);
 		sunChanged |= uiManager.ColorEdit3("Dir Color", &m_SunColor.x);
 		if (sunChanged)
 		{
 			m_Light.Diffuse = m_SunColor * m_SunIntensity;
+			m_SceneRenderer->SetDirectionalLight(m_Light);
 		}
 		uiManager.Separator();
 		uiManager.Text("Point Lights (4x)");

-		bool lightsChanged = uiManager.SliderFloat("Intensity", &m_PBRLightIntensity, 0.0f, 1000.0f);
-		lightsChanged |= uiManager.ColorEdit3("Point Color", &m_PBRLightColor.x);
-		if (lightsChanged)
+		auto rebuildPointLights = [&]()
+		{
+			m_SceneRenderer->ClearPointLights();
+			for (int i = 0; i < 4; ++i)
+			{
+				VizEngine::PointLight pl;
+				pl.Position = m_PBRLightPositions[i];
+				pl.Diffuse  = m_PBRLightColors[i];
+				m_SceneRenderer->AddPointLight(pl);
+			}
+		};
+
+		if (uiManager.SliderFloat("Intensity", &m_PBRLightIntensity, 0.0f, 100.0f))
 		{
 			for (int i = 0; i < 4; ++i)
 				m_PBRLightColors[i] = m_PBRLightColor * m_PBRLightIntensity;
+			rebuildPointLights();
 		}
-
+		if (uiManager.ColorEdit3("Point Color", &m_PBRLightColor.x))
+		{
+			for (int i = 0; i < 4; ++i)
+				m_PBRLightColors[i] = m_PBRLightColor * m_PBRLightIntensity;
+			rebuildPointLights();
+		}
 		uiManager.EndWindow();
```

**Light intensity** — lower the point lights to match the new falloff:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
-		glm::vec3(30.0f), glm::vec3(30.0f), glm::vec3(30.0f), glm::vec3(30.0f)
+		glm::vec3(3.0f), glm::vec3(3.0f), glm::vec3(3.0f), glm::vec3(3.0f)
 	};
-	float m_PBRLightIntensity = 30.0f;
+	float m_PBRLightIntensity = 3.0f;
```

> [!NOTE]
> With the old pointer API, any mutation to `m_Light` was automatically visible to the renderer—the pointer always pointed at the live struct. With `LightManager`, it owns a copy, so you must call `SetDirectionalLight(m_Light)` to sync changes. This is the cost of clear ownership: the engine controls its own data lifetime, but the caller must explicitly push updates. The dirty flag means multiple `SetDirectionalLight` calls in a frame are coalesced into one GPU upload.

`DirectionalLight` has a constructor that takes a direction and a color. Now that point lights are added one by one, give `PointLight` the same:

**Update `VizEngine/src/VizEngine/Core/Light.h`:**

```diff
         PointLight() = default;
         PointLight(const glm::vec3& position) : Position(position) {}
+
+        PointLight(const glm::vec3& position, const glm::vec3& color)
+            : Position(position)
+            , Ambient(color * 0.1f)
+            , Diffuse(color * 0.8f)
+            , Specular(color) {}
     };
```

With this, `m_SceneRenderer->AddPointLight(VizEngine::PointLight(position, color))` adds one light in one line. This constructor is optional. It stores 80% of the color as `Diffuse`, and the Sandbox sets `Diffuse` directly, because it wants the exact value. Only the check in **Step 9** uses it.

| Sun off, point lights at intensity 0 | Sun off, point lights at intensity 10 |
|---|---|
| ![The scene from behind without sun and point lights: the ground, the duck and the cube are dark and evenly lit](../images/44-point-lights-off.png) | ![The same view with point lights: the marble is almost white, and the duck and the cube are much brighter](../images/44-point-lights-on.png) |

You can take the same pictures after **Step 9**, when the project builds again. Set **Sun Intensity** to 0 in the **Lighting** panel, and then change **Intensity** from 0 to 10. With the sun at its normal brightness, the four lights are hard to see. Without it, only the light from the sky is left, as in the left picture. There are no shadows in either picture, because only the sun casts them. The camera is behind the scene, where the point lights are.

RenderDoc (**Chapter 12**) can show the buffer itself:

![RenderDoc with the contents of the light buffer: four rows with the positions and colors of the point lights, and the struct GPUPointLight below](../images/44-light-buffer.png)

Each row is one `GPUPointLight`. The positions are the four entries of `m_PBRLightPositions`, and the color is 3.0 because of the intensity of 3. The length is 192 bytes: 4 lights of 48 bytes. To get this view, select a draw call of the scene, open the buffer in the fragment shader stage of **Pipeline State**, and enter the struct in the **Format** field.

---

## Step 8: Instanced Shadows

One gap is left from **Chapter 43**. `ShadowPass` skips every object with an `InstanceCount`, so the instanced cubes from **Chapter 35** float above the ground with no shadow.

The reason is where the model matrix lives. `shadow_depth.shader` reads it from the `u_Model` uniform, one per draw. Instanced objects store one matrix per instance in vertex attributes 6 to 9. They need their own vertex shader.

### The shader

**Create `VizEngine/src/resources/shaders/shadow_depth_instanced.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 44: shadow_depth.shader for instanced draws
layout(location = 0) in vec4 aPos;

// Per-instance model matrix, same locations as instanced.shader (Chapter 35)
layout(location = 6) in vec4 aInstanceModel0;
layout(location = 7) in vec4 aInstanceModel1;
layout(location = 8) in vec4 aInstanceModel2;
layout(location = 9) in vec4 aInstanceModel3;

uniform mat4 u_LightSpaceMatrix;  // Light's projection * view

void main()
{
    mat4 instanceModel = mat4(
        aInstanceModel0,
        aInstanceModel1,
        aInstanceModel2,
        aInstanceModel3
    );

    gl_Position = u_LightSpaceMatrix * instanceModel * aPos;
}


#shader fragment
#version 460 core

void main()
{
    // Depth is written automatically, no color output needed
}
```

It uses the same attribute locations as `instanced.shader`, so `LinkInstanceBuffer` needs no change.

### ShadowPass.h

Add a second shader next to `m_ShadowDepthShader`, and give `Process` one more parameter:

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/ShadowPass.h
 // Chapter 43: Encapsulates shadow map generation (extracted from SandboxApp).
+// Chapter 44: Instanced objects cast shadows (separate instanced depth shader).

 #pragma once
...
 		 * @param light The directional light to cast shadows from
 		 * @param renderer The renderer for draw calls
+		 * @param drawInstanced False when instanced objects are not drawn, so they cast no shadow (Chapter 44)
 		 * @return ShadowData with the depth texture and light-space matrix
 		 */
-		ShadowData Process(Scene& scene, const DirectionalLight& light, Renderer& renderer);
+		ShadowData Process(Scene& scene, const DirectionalLight& light, Renderer& renderer,
+		                   bool drawInstanced = true);

 		bool IsValid() const { return m_IsValid; }
...
 		std::shared_ptr<Texture> m_ShadowMapDepth;
 		std::shared_ptr<Shader> m_ShadowDepthShader;
+		std::shared_ptr<Shader> m_InstancedShadowDepthShader;  // Chapter 44

 		int m_Resolution;
```

### ShadowPass.cpp

The constructor loads the new shader after the regular depth shader. If that fails, only the instanced objects lose their shadows.

`Process` gets three changes. It turns on depth clamping before it draws. After the existing loop, a second loop draws the instanced objects. Then it turns clamping off again:

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 		}

+		// Load instanced variant (Chapter 44). Not fatal: without it, only instanced objects lose their shadows.
+		try
+		{
+			m_InstancedShadowDepthShader = std::make_shared<Shader>("resources/shaders/shadow_depth_instanced.shader");
+		}
+		catch (const std::exception& e)
+		{
+			VP_CORE_ERROR("ShadowPass: Instanced objects will not cast shadows: {}", e.what());
+		}
+
 		m_IsValid = true;
 		VP_CORE_INFO("ShadowPass created: {}x{}", resolution, resolution);
 	}

-	ShadowData ShadowPass::Process(Scene& scene, const DirectionalLight& light, Renderer& renderer)
+	ShadowData ShadowPass::Process(Scene& scene, const DirectionalLight& light, Renderer& renderer,
+	                               bool drawInstanced)
 	{
 		ShadowData result;
...
 		renderer.EnablePolygonOffset(2.0f, 4.0f);

+		// Clamp casters behind the light's near plane to it instead of clipping them (Chapter 44)
+		glEnable(GL_DEPTH_CLAMP);
+
 		m_ShadowDepthShader->Bind();
 		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);

-		// Render scene geometry (depth only)
-		// Note: instanced objects are skipped — they use per-instance model matrices
-		// from vertex attributes, not the u_Model uniform. Instanced shadows need
-		// their own depth shader, which we write in the next chapter.
+		// Regular objects: one u_Model per draw
 		for (auto& obj : scene)
 		{
...
 		}

+		// Instanced objects (Chapter 44): model matrices come from vertex attributes, not u_Model
+		if (drawInstanced && m_InstancedShadowDepthShader)
+		{
+			m_InstancedShadowDepthShader->Bind();
+			m_InstancedShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);
+
+			for (auto& obj : scene)
+			{
+				if (!obj.Active || !obj.MeshPtr) continue;
+				if (obj.InstanceCount <= 0) continue;
+
+				obj.MeshPtr->Bind();
+				renderer.DrawInstanced(
+					obj.MeshPtr->GetVertexArray(),
+					obj.MeshPtr->GetIndexBuffer(),
+					*m_InstancedShadowDepthShader,
+					obj.InstanceCount
+				);
+			}
+		}
+
+		glDisable(GL_DEPTH_CLAMP);
 		renderer.DisablePolygonOffset();
 		m_ShadowMapFramebuffer->Unbind();
```

The light sits only 15 units from the origin, and the cube grid is wide. When the light is low, cubes on its side of the grid end up behind its near plane. Normally they would be clipped and lose their shadows. With `GL_DEPTH_CLAMP` they are drawn at the nearest depth instead, which still shadows everything below them.

Two loops mean one shader switch per frame, however the scene is ordered. The second loop runs before `DisablePolygonOffset()`, so instanced casters get the same depth bias as everything else.

> [!NOTE]
> `instanced.shader` ignores `ObjectTransform`, so the shadow shader does too. If you add `u_Model` to one, add it to both, or the shadows will drift away from the cubes.

### SceneRenderer.cpp

`SetInstancedShader()` is optional, and without it `ForwardRenderPath` does not draw instanced objects. They must not cast shadows then either, so update the call from Step 4:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		if (m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight())
 		{
-			shadowData = m_ShadowPass->Process(scene, m_LightManager->GetDirectionalLight(), renderer);
+			// Without an instanced shader the main pass skips instanced objects, so they must not cast shadows
+			const bool drawInstanced = m_InstancedShader != nullptr;
+			shadowData = m_ShadowPass->Process(scene, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
 		}
```

---

## Step 9: Update Build Files

In the `VIZENGINE_SOURCES` section (OpenGL subsection), add:

```cmake
    src/VizEngine/OpenGL/ShaderStorageBuffer.cpp
```

In the `VIZENGINE_SOURCES` section (Renderer subsection), add:

```cmake
    src/VizEngine/Renderer/LightManager.cpp
```

In the `VIZENGINE_HEADERS` section (OpenGL headers subsection), add:

```cmake
    src/VizEngine/OpenGL/ShaderStorageBuffer.h
```

In the `VIZENGINE_HEADERS` section (Renderer headers subsection), add:

```cmake
    src/VizEngine/Renderer/LightManager.h
```

### Build and Run

```bash
# Windows
cmake --build build --config Debug
cd build\bin\Debug
.\Sandbox.exe
cd ..\..\..

# Linux
cmake --build build
cd build/bin
./Sandbox
cd ../..
```

### Check it

Turn on **Show Instancing Demo** in the OpenGL Essentials panel and press F3. The shadow map now shows the grid of cubes.

A grid of cube shadows appears on the ground.

| Without this step | With instanced shadows |
|---|---|
| ![A grid of light blue cubes floats above the scene, and the ground below has no shadows from them](../images/44-cubes-before.png) | ![The same view: the cubes now have shadows on the marble ground](../images/44-cubes-after.png) |

Without the shadows, it is hard to say how high the cubes are. With them, each cube has its place above the ground.

Only the directional light casts shadows; the point lights and the IBL fill them with some light. For darker shadows, raise **Sun Intensity** in the Lighting panel. Cubes near the corners of the grid may cast none, because the light's orthographic box only reaches 15 units to each side. Depth clamping does not help there: it covers the near and far planes, not the sides.

The cubes cast shadows but do not receive them. `instanced.shader` has its own simple lighting and does not sample the shadow map.

Now check the main feature of this chapter: the number of lights is no longer fixed. Add a fifth light with a temporary line in `OnCreate()`, after the loop with the four `AddPointLight` calls:

```cpp
m_SceneRenderer->AddPointLight(VizEngine::PointLight(
    glm::vec3(-1.5f, 0.0f, 4.5f), glm::vec3(10.0f, 0.0f, 0.0f)));
```

![The scene from behind in sunlight, with red light on the back of the duck, on one side of the cube and on the marble](../images/44-fifth-light.png)

Turn **Show Instancing Demo** off again and fly behind the scene. The red light shines on the duck, the cube and the marble next to them. You did not change a shader or an array size: `LightManager` made the buffer larger, and `u_PointLightCount` tells the shader how many lights are in it.

Do not move **Intensity** or **Point Color** during this check. They build the list again with only the four lights of the Sandbox, and the red light disappears. Remove the temporary line when you are done.

---

## What We Changed

| Before (Chapter 43) | After (Chapter 44) |
|---|---|
| `DirectionalLight* m_DirLight` in SceneRenderer | `LightManager` owns a `DirectionalLight` value |
| `glm::vec3* m_PointLightPositions/Colors` | `vector<PointLight>` — no pointer aliasing |
| Fixed cap of 4 lights | Arbitrary count via `vector<>` and SSBO |
| Per-light `shader->SetVec3` loop each frame | Single `Bind(0)` + one `SetInt` |
| Inverse-square attenuation in shader | Tri-factor attenuation via SSBO data |
| `SetDirectionalLight(DirectionalLight*)` | `SetDirectionalLight(const DirectionalLight&)` |
| `SetPointLights(vec3*, vec3*, int)` | `AddPointLight / ClearPointLights` |
| Instanced objects cast no shadows | `shadow_depth_instanced.shader` draws them into the shadow map |

The `SceneRenderer` now owns its lights. The scene and the camera still come in as arguments of `Render()`, and the skybox is still a raw pointer to an object that the application owns.

---

## What's Next

Chapter 44 removes the light cap from the forward path. The same SSBO binding point 0 is available to Forward+ (Chapter 46) and Deferred (Chapter 47)—those paths read the same `LightBuffer` block and add tile-based or screen-space culling on top of it.

Before those advanced paths, **Chapter 45: Depth & Normal Prepass** adds an optional geometry pass that writes depth before the main render. Forward+ requires it; it also enables screen-space effects (SSAO, SSR) that need a camera-space depth buffer before shading begins.

> **Next:** [Chapter 45: Depth & Normal Prepass](45_DepthNormalPrepass.md)

> **Previous:** [Chapter 43: Scene Renderer Architecture](43_SceneRendererArchitecture.md)

> **Index:** [Table of Contents](INDEX.md)
