\newpage

# Chapter 42: Material System

Build a flexible material abstraction layer that encapsulates shaders, parameters, and textures, preparing for component-based rendering in the ECS architecture.

---

## Introduction

In **Chapters 36-41**, we implemented PBR theory, physically-based rendering, image-based lighting, HDR pipeline, bloom, and color grading. Our rendering is now production-quality—but there's a significant architectural problem hiding in `SandboxApp.cpp`.

**The problem**: Every render call manually sets shader uniforms:

```cpp
// Current approach: ~15 lines of uniform setup PER OBJECT
m_DefaultLitShader->Bind();
m_DefaultLitShader->SetMatrix4fv("u_Model", model);
m_DefaultLitShader->SetVec3("u_Albedo", glm::vec3(obj.Color));
m_DefaultLitShader->SetFloat("u_Metallic", obj.Metallic);
m_DefaultLitShader->SetFloat("u_Roughness", obj.Roughness);
m_DefaultLitShader->SetFloat("u_AO", 1.0f);
m_DefaultLitShader->SetBool("u_UseAlbedoTexture", obj.TexturePtr != nullptr);
// ... texture bindings, normal map, alpha, etc.
```

**Consequences**:
- **Duplication**: Every new kind of object needs its own copy of this code
- **Error-prone**: Miss one uniform? Silent rendering bugs
- **Inflexible**: Adding a new material property requires editing multiple places

**The solution**: A **Material System** that:
1. Encapsulates shader and material parameters together
2. Provides a single `Bind()` call that sets all uniforms of the surface
3. Supports different material types (lit, unlit, transparent)
4. Prepares for the ECS `MeshRenderer` component (Part XIII)

```cpp
// After: One call for the whole surface
material->Bind();
```

---

## What We're Building

By the end of this chapter, you'll have:

| Feature | Description |
|---------|-------------|
| **RenderMaterial Class** | Encapsulates shader + parameters + textures |
| **Material Parameters** | Type-safe storage for floats, vectors, textures |
| **PBR Material** | Pre-configured material for physically-based rendering |
| **Unlit Material** | Simple material for UI elements and debug rendering |
| **Bind Pattern** | Single `Bind()` call uploads all uniforms to GPU |
| **SceneObject Integration** | Replace inline uniforms with material references |

**Architectural Impact**: This chapter bridges manual rendering (Chapters 1-41) to the composable SceneRenderer architecture (Chapter 43+). Materials encapsulate surface properties while renderers own transforms and lighting.

---

## Design Goals

### Why Abstract Materials?

Consider the current rendering code flow:

```
Application Code                     GPU
     │                                │
     ├─→ Bind Shader ────────────────→│
     ├─→ Set u_Albedo ───────────────→│
     ├─→ Set u_Metallic ─────────────→│
     ├─→ Set u_Roughness ────────────→│
     ├─→ Set u_AO ───────────────────→│
     ├─→ Bind Texture 0 ─────────────→│
     ├─→ Bind Texture 1 ─────────────→│
     ├─→ ... (12+ more uniforms) ───→│
     │                                │
```

With a Material System:

```
Application Code                     GPU
     │                                │
     ├─→ RenderMaterial::Bind() ─────→│ (encapsulates all uniforms)
     │                                │
```

### Design Principles

| Principle | Description |
|-----------|-------------|
| **Encapsulation** | Hide shader uniform details from application code |
| **Composition** | Materials compose shader + parameters + textures |
| **Type Safety** | The type is stored with the value and checked at run time |
| **Extensibility** | Easy to add new material types without modifying core |
| **Performance** | Minimize state changes, sort by material for batching |

---

## Material System Architecture

### Class Hierarchy

```mermaid
classDiagram
    class RenderMaterial {
        m_Shader
        m_Parameters
        m_TextureSlots
        Bind()
        SetFloat()
        SetTexture()
    }
    class PBRMaterial {
        SetAlbedo()
        SetMetallic()
        SetRoughness()
        SetNormalTexture()
        SetIrradianceMap()
    }
    class UnlitMaterial {
        SetColor()
        SetMainTexture()
    }
    RenderMaterial <|-- PBRMaterial
    RenderMaterial <|-- UnlitMaterial
```

The base class stores and uploads the values. The derived classes only add setters with clear names. You can add your own class in the same way.

### Data Flow

```mermaid
flowchart LR
    set["SetAlbedo(), SetRoughness(), ..."] --> params["m_Parameters"]
    settex["SetAlbedoTexture(), ..."] --> slots["m_TextureSlots"]
    subgraph bind["Bind()"]
        upload["UploadParameters()"]
        textures["BindTextures()"]
    end
    params --> upload
    slots --> textures
    upload --> gpu["GPU program"]
    textures --> gpu
```

A setter only stores a value. Nothing reaches the GPU before `Bind()`.

---

## TextureSlots Constants

Before implementing materials, we define standardized texture slot assignments. This prevents slot collisions between different texture types and makes the code self-documenting.

These are the numbers from the last chapters. They go into `Commons.h`. Until now, this file only included the OpenGL headers. The Sandbox cannot include GLFW, so that part has to go:

**Replace `VizEngine/src/VizEngine/OpenGL/Commons.h` with:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Commons.h

#pragma once

namespace VizEngine
{
    /**
     * Standard texture slot assignments for PBR rendering.
     * Use these constants to avoid slot collisions between materials and manual binding.
     * Shaders with several samplers repeat these numbers in layout(binding = N).
     */
    namespace TextureSlots
    {
        // Material textures (0-4)
        constexpr int Albedo = 0;
        constexpr int Normal = 1;
        constexpr int MetallicRoughness = 2;
        constexpr int AO = 3;
        constexpr int Emissive = 4;

        // IBL textures (5-7)
        constexpr int Irradiance = 5;
        constexpr int Prefiltered = 6;
        constexpr int BRDF_LUT = 7;

        // Shadow map (8)
        constexpr int ShadowMap = 8;

        // Post-processing (9-11)
        constexpr int HDRBuffer = 9;
        constexpr int BloomTexture = 10;
        constexpr int ColorGradingLUT = 11;

        // User/custom (12-15)
        constexpr int Custom0 = 12;
        constexpr int Custom1 = 13;
        constexpr int Custom2 = 14;
        constexpr int Custom3 = 15;
    }
}
```

Four engine files got their OpenGL functions through `Commons.h`. They now include glad directly:

**Update `VizEngine/src/VizEngine/OpenGL/VertexBuffer.cpp`:**

```diff
 #include "VertexBuffer.h"
-#include "Commons.h"
+#include <glad/glad.h>
 #include "VizEngine/Log.h"
```

**Update `VizEngine/src/VizEngine/OpenGL/IndexBuffer.cpp`:**

```diff
 #include "IndexBuffer.h"
-#include "Commons.h"
+#include <glad/glad.h>
 #include "VizEngine/Log.h"
```

**Update `VizEngine/src/VizEngine/OpenGL/VertexArray.cpp`:**

```diff
 #include "VertexArray.h"
-#include "Commons.h"
+#include <glad/glad.h>
 #include "VizEngine/Log.h"
```

**Update `VizEngine/src/VizEngine/OpenGL/ErrorHandling.cpp`:**

```diff
 #include "ErrorHandling.h"
-#include "Commons.h"
+#include <glad/glad.h>
 #include "VizEngine/Log.h"
```

A shader cannot include a C++ header, so the numbers in `layout(binding = N)` stay. Add a comment that names the other place:

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 uniform float u_Alpha;           // Opacity (Chapter 33: Blending)

-// Every sampler gets its own fixed texture unit.
+// Every sampler gets its own fixed texture unit (same numbers as TextureSlots in Commons.h).
 // Without this they all default to unit 0, and a samplerCube and a sampler2D on one unit is a GL error at draw time.
```

**Update `VizEngine/src/resources/shaders/tonemapping.shader`:**

```diff
 // Uniforms
 // ============================================================================
-layout(binding = 9) uniform sampler2D u_HDRBuffer;  // Fixed texture unit
+// Fixed texture units (same numbers as TextureSlots in Commons.h), so an unused sampler never shares unit 0
+layout(binding = 9) uniform sampler2D u_HDRBuffer;
 uniform int u_ToneMappingMode;  // 0=Reinhard, 1=ReinhardExt, 2=Exposure, 3=ACES, 4=Uncharted2
 uniform float u_Exposure;       // For exposure-based and manual control
```

> [!TIP]
> **Why standardized slots?** OpenGL guarantees at least 16 texture units per shader stage (0-15). By defining constants, we ensure materials, IBL, shadows, and post-processing never accidentally use the same slot. This eliminates a common source of rendering bugs.

---

## Step 1: Create MaterialParameter Type

We need a type-safe way to store different parameter types (float, vec3, vec4, int, textures).

**Create `VizEngine/src/VizEngine/Renderer/MaterialParameter.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/MaterialParameter.h

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include <variant>
#include <memory>
#include <string>

namespace VizEngine
{
    class Texture;

    /**
     * Type-safe storage for material parameter values.
     * Supports common shader uniform types.
     */
    using MaterialParameterValue = std::variant<
        float,
        int,
        bool,
        glm::vec2,
        glm::vec3,
        glm::vec4,
        glm::mat3,
        glm::mat4,
        std::shared_ptr<Texture>
    >;

    /**
     * Texture slot binding information.
     * Handles both 2D textures and cubemaps via the IsCubemap flag.
     */
    struct VizEngine_API TextureSlot
    {
        std::string UniformName;            // e.g., "u_AlbedoTexture"
        std::shared_ptr<Texture> TextureRef;
        int Slot = 0;                       // Texture unit (0-15)
        bool IsCubemap = false;             // True if texture is a cubemap

        TextureSlot() = default;
        TextureSlot(const std::string& name, std::shared_ptr<Texture> tex, int slot, bool isCube = false)
            : UniformName(name), TextureRef(tex), Slot(slot), IsCubemap(isCube) {}
    };
}
```

> [!NOTE]
> We use `std::variant` (C++17) for type-safe parameter storage. The variant remembers which type it holds, so the engine calls the right `glUniform` function. A wrong name or a wrong type is not a compile error. `GetParameter<T>()` checks the type at run time and returns the default value if it does not match.

---

## Step 2: Create RenderMaterial Base Class

**Create `VizEngine/src/VizEngine/Renderer/RenderMaterial.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/RenderMaterial.h

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Renderer/MaterialParameter.h"
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

namespace VizEngine
{
    class Shader;
    class Texture;

    /**
     * RenderMaterial encapsulates a shader and its parameters.
     * Provides a single Bind() call that sets all uniforms.
     *
     * Usage:
     *   auto material = std::make_shared<RenderMaterial>(shader);
     *   material->SetFloat("u_Roughness", 0.5f);
     *   material->SetTexture("u_AlbedoTexture", texture, 0);
     *
     *   // In render loop:
     *   material->Bind();
     *   // Render mesh...
     *
     * Note: Named "RenderMaterial" to avoid conflict with existing Material struct
     *       used for glTF model loading.
     */
    class VizEngine_API RenderMaterial
    {
    public:
        /**
         * Create material with shader.
         * @param shader Shader program to use for rendering
         * @param name Optional material name for debugging
         */
        RenderMaterial(std::shared_ptr<Shader> shader, const std::string& name = "Unnamed");
        virtual ~RenderMaterial() = default;

        // =====================================================================
        // Core Operations
        // =====================================================================

        /**
         * Bind shader and upload all parameters to GPU.
         * Call this before rendering with this material.
         */
        virtual void Bind();

        /**
         * Unbind shader (optional, for explicit state management).
         */
        virtual void Unbind();

        // =====================================================================
        // Parameter Setters (Type-safe)
        // =====================================================================

        void SetFloat(const std::string& name, float value);
        void SetInt(const std::string& name, int value);
        void SetBool(const std::string& name, bool value);
        void SetVec2(const std::string& name, const glm::vec2& value);
        void SetVec3(const std::string& name, const glm::vec3& value);
        void SetVec4(const std::string& name, const glm::vec4& value);
        void SetMat3(const std::string& name, const glm::mat3& value);
        void SetMat4(const std::string& name, const glm::mat4& value);

        // =====================================================================
        // Texture Binding
        // =====================================================================

        /**
         * Set texture for a uniform sampler.
         * @param name Uniform name (e.g., "u_AlbedoTexture")
         * @param texture Texture to bind
         * @param slot Texture unit (0-15)
         * @param isCubemap True if texture is a cubemap
         */
        void SetTexture(const std::string& name, std::shared_ptr<Texture> texture, int slot, bool isCubemap = false);

        // =====================================================================
        // Parameter Query
        // =====================================================================

        template<typename T>
        T GetParameter(const std::string& name, const T& defaultValue = T{}) const
        {
            auto it = m_Parameters.find(name);
            if (it != m_Parameters.end())
            {
                if (auto* value = std::get_if<T>(&it->second))
                {
                    return *value;
                }
            }
            return defaultValue;
        }

        bool HasParameter(const std::string& name) const;

        // =====================================================================
        // Accessors
        // =====================================================================

        const std::string& GetName() const { return m_Name; }
        void SetName(const std::string& name) { m_Name = name; }

        std::shared_ptr<Shader> GetShader() const { return m_Shader; }
        void SetShader(std::shared_ptr<Shader> shader) { m_Shader = shader; }

        bool IsValid() const { return m_Shader != nullptr; }

    protected:
        /**
         * Upload all stored parameters to the shader.
         * Override in derived classes for custom upload logic.
         */
        virtual void UploadParameters();

        /**
         * Bind all textures to their slots.
         */
        virtual void BindTextures();

    protected:
        std::string m_Name;
        std::shared_ptr<Shader> m_Shader;

        // Parameter storage
        std::unordered_map<std::string, MaterialParameterValue> m_Parameters;

        // Texture bindings (handles both 2D textures and cubemaps)
        std::vector<TextureSlot> m_TextureSlots;
    };
}
```

---

## Step 3: Implement RenderMaterial Base Class

**Create `VizEngine/src/VizEngine/Renderer/RenderMaterial.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/RenderMaterial.cpp

#include "RenderMaterial.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Log.h"

namespace VizEngine
{
    RenderMaterial::RenderMaterial(std::shared_ptr<Shader> shader, const std::string& name)
        : m_Name(name), m_Shader(shader)
    {
        if (!m_Shader)
        {
            VP_CORE_WARN("RenderMaterial '{}' created with null shader", name);
        }
    }

    void RenderMaterial::Bind()
    {
        if (!m_Shader)
        {
            VP_CORE_ERROR("RenderMaterial::Bind() called with null shader: {}", m_Name);
            return;
        }

        m_Shader->Bind();
        BindTextures();
        UploadParameters();
    }

    void RenderMaterial::Unbind()
    {
        if (m_Shader)
        {
            m_Shader->Unbind();
        }
    }

    // =========================================================================
    // Parameter Setters
    // =========================================================================

    void RenderMaterial::SetFloat(const std::string& name, float value)
    {
        m_Parameters[name] = value;
    }

    void RenderMaterial::SetInt(const std::string& name, int value)
    {
        m_Parameters[name] = value;
    }

    void RenderMaterial::SetBool(const std::string& name, bool value)
    {
        m_Parameters[name] = value;
    }

    void RenderMaterial::SetVec2(const std::string& name, const glm::vec2& value)
    {
        m_Parameters[name] = value;
    }

    void RenderMaterial::SetVec3(const std::string& name, const glm::vec3& value)
    {
        m_Parameters[name] = value;
    }

    void RenderMaterial::SetVec4(const std::string& name, const glm::vec4& value)
    {
        m_Parameters[name] = value;
    }

    void RenderMaterial::SetMat3(const std::string& name, const glm::mat3& value)
    {
        m_Parameters[name] = value;
    }

    void RenderMaterial::SetMat4(const std::string& name, const glm::mat4& value)
    {
        m_Parameters[name] = value;
    }

    // =========================================================================
    // Texture Binding
    // =========================================================================

    void RenderMaterial::SetTexture(const std::string& name, std::shared_ptr<Texture> texture, int slot, bool isCubemap)
    {
        // Check if slot already exists, update it
        for (auto& texSlot : m_TextureSlots)
        {
            if (texSlot.UniformName == name)
            {
                texSlot.TextureRef = texture;
                texSlot.Slot = slot;
                texSlot.IsCubemap = isCubemap;
                return;
            }
        }

        // Add new slot
        m_TextureSlots.emplace_back(name, texture, slot, isCubemap);
    }

    // =========================================================================
    // Parameter Query
    // =========================================================================

    bool RenderMaterial::HasParameter(const std::string& name) const
    {
        return m_Parameters.find(name) != m_Parameters.end();
    }

    // =========================================================================
    // Upload Logic
    // =========================================================================

    void RenderMaterial::UploadParameters()
    {
        if (!m_Shader) return;

        for (const auto& [name, value] : m_Parameters)
        {
            // Use std::visit to handle each variant type
            std::visit([this, &name](auto&& arg) {
                using T = std::decay_t<decltype(arg)>;

                if constexpr (std::is_same_v<T, float>)
                {
                    m_Shader->SetFloat(name, arg);
                }
                else if constexpr (std::is_same_v<T, int>)
                {
                    m_Shader->SetInt(name, arg);
                }
                else if constexpr (std::is_same_v<T, bool>)
                {
                    m_Shader->SetBool(name, arg);
                }
                else if constexpr (std::is_same_v<T, glm::vec2>)
                {
                    m_Shader->SetVec2(name, arg);
                }
                else if constexpr (std::is_same_v<T, glm::vec3>)
                {
                    m_Shader->SetVec3(name, arg);
                }
                else if constexpr (std::is_same_v<T, glm::vec4>)
                {
                    m_Shader->SetVec4(name, arg);
                }
                else if constexpr (std::is_same_v<T, glm::mat3>)
                {
                    m_Shader->SetMatrix3fv(name, arg);
                }
                else if constexpr (std::is_same_v<T, glm::mat4>)
                {
                    m_Shader->SetMatrix4fv(name, arg);
                }
                // Textures are handled separately in BindTextures
            }, value);
        }
    }

    void RenderMaterial::BindTextures()
    {
        if (!m_Shader) return;

        for (const auto& texSlot : m_TextureSlots)
        {
            if (texSlot.TextureRef)
            {
                texSlot.TextureRef->Bind(texSlot.Slot);
                m_Shader->SetInt(texSlot.UniformName, texSlot.Slot);
            }
        }
    }
}
```

---

## Step 4: Create PBR Material

The PBR material pre-configures all the uniforms needed for our `defaultlit.shader`.

**Create `VizEngine/src/VizEngine/Renderer/PBRMaterial.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/PBRMaterial.h

#pragma once

#include "RenderMaterial.h"
#include "glm.hpp"

namespace VizEngine
{
    /**
     * Physically-Based Rendering material for use with defaultlit.shader.
     * Encapsulates surface properties (metallic-roughness workflow) and texture bindings.
     *
     * Note: Transform and camera matrices are NOT part of the material.
     *       Renderers set those directly on the shader (per-frame/per-object concern).
     *
     * Usage:
     *   auto pbrMaterial = std::make_shared<PBRMaterial>(shader);
     *   pbrMaterial->SetAlbedo(glm::vec3(1.0f, 0.76f, 0.33f));  // Gold
     *   pbrMaterial->SetMetallic(1.0f);
     *   pbrMaterial->SetRoughness(0.3f);
     */
    class VizEngine_API PBRMaterial : public RenderMaterial
    {
    public:
        /**
         * Create PBR material with shader.
         * @param shader Should be the defaultlit.shader or compatible
         * @param name Material name for debugging
         */
        PBRMaterial(std::shared_ptr<Shader> shader, const std::string& name = "PBR Material");
        ~PBRMaterial() override = default;

        // =====================================================================
        // PBR Properties (Metallic-Roughness Workflow)
        // =====================================================================

        void SetAlbedo(const glm::vec3& albedo);
        glm::vec3 GetAlbedo() const;

        void SetMetallic(float metallic);
        float GetMetallic() const;

        void SetRoughness(float roughness);
        float GetRoughness() const;

        void SetAO(float ao);
        float GetAO() const;

        void SetAlpha(float alpha);
        float GetAlpha() const;

        // =====================================================================
        // Texture Maps
        // =====================================================================

        void SetAlbedoTexture(std::shared_ptr<Texture> texture);
        void SetNormalTexture(std::shared_ptr<Texture> texture);
        void SetMetallicRoughnessTexture(std::shared_ptr<Texture> texture);
        void SetAOTexture(std::shared_ptr<Texture> texture);
        void SetEmissiveTexture(std::shared_ptr<Texture> texture);

        // =====================================================================
        // IBL (Environment) Maps
        // =====================================================================

        void SetIrradianceMap(std::shared_ptr<Texture> irradianceMap);
        void SetPrefilteredMap(std::shared_ptr<Texture> prefilteredMap);
        void SetBRDFLUT(std::shared_ptr<Texture> brdfLut);
        void SetUseIBL(bool useIBL);

        // Lower hemisphere fallback (prevents black reflections on flat surfaces)
        void SetLowerHemisphereColor(const glm::vec3& color);
        glm::vec3 GetLowerHemisphereColor() const;
        void SetLowerHemisphereIntensity(float intensity);
        float GetLowerHemisphereIntensity() const;

        // =====================================================================
        // Shadow Map Texture
        // =====================================================================

        void SetShadowMap(std::shared_ptr<Texture> shadowMap);

    protected:
        void UploadParameters() override;

    private:
        // Cached values for convenience getters
        glm::vec3 m_Albedo = glm::vec3(1.0f);
        float m_Metallic = 0.0f;
        float m_Roughness = 0.5f;
        float m_AO = 1.0f;
        float m_Alpha = 1.0f;

        bool m_UseIBL = false;
        bool m_HasAlbedoTexture = false;
        bool m_HasNormalTexture = false;

        // Lower hemisphere fallback
        glm::vec3 m_LowerHemisphereColor = glm::vec3(0.1f, 0.1f, 0.15f);
        float m_LowerHemisphereIntensity = 0.5f;
    };
}
```

> [!NOTE]
> **Why no transform methods?** Transform matrices (`u_Model`, `u_View`, `u_Projection`, `u_NormalMatrix`) are per-frame/per-object rendering concerns, not surface properties. Renderers set them directly on the shader via `shader->SetMatrix4fv()`. This separation prevents type-mismatch bugs (e.g., accidentally storing a mat4 for a mat3 uniform) and keeps the material focused on what it represents: surface appearance.

---

**Create `VizEngine/src/VizEngine/Renderer/PBRMaterial.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/PBRMaterial.cpp

#include "PBRMaterial.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/OpenGL/Commons.h"  // TextureSlots constants

namespace VizEngine
{
    PBRMaterial::PBRMaterial(std::shared_ptr<Shader> shader, const std::string& name)
        : RenderMaterial(shader, name)
    {
        // Set default PBR values
        SetFloat("u_Metallic", m_Metallic);
        SetFloat("u_Roughness", m_Roughness);
        SetFloat("u_AO", m_AO);
        SetVec3("u_Albedo", m_Albedo);
        SetBool("u_UseAlbedoTexture", false);
        SetBool("u_UseNormalMap", false);
        SetFloat("u_Alpha", m_Alpha);
        SetBool("u_UseIBL", false);

        // Lower hemisphere defaults (prevents black reflections on flat surfaces)
        SetVec3("u_LowerHemisphereColor", m_LowerHemisphereColor);
        SetFloat("u_LowerHemisphereIntensity", m_LowerHemisphereIntensity);
    }

    // =========================================================================
    // PBR Properties
    // =========================================================================

    void PBRMaterial::SetAlbedo(const glm::vec3& albedo)
    {
        m_Albedo = albedo;
        SetVec3("u_Albedo", albedo);
    }

    glm::vec3 PBRMaterial::GetAlbedo() const
    {
        return m_Albedo;
    }

    void PBRMaterial::SetMetallic(float metallic)
    {
        m_Metallic = glm::clamp(metallic, 0.0f, 1.0f);
        SetFloat("u_Metallic", m_Metallic);
    }

    float PBRMaterial::GetMetallic() const
    {
        return m_Metallic;
    }

    void PBRMaterial::SetRoughness(float roughness)
    {
        m_Roughness = glm::clamp(roughness, 0.05f, 1.0f);  // Min 0.05 to avoid singularities
        SetFloat("u_Roughness", m_Roughness);
    }

    float PBRMaterial::GetRoughness() const
    {
        return m_Roughness;
    }

    void PBRMaterial::SetAO(float ao)
    {
        m_AO = glm::clamp(ao, 0.0f, 1.0f);
        SetFloat("u_AO", m_AO);
    }

    float PBRMaterial::GetAO() const
    {
        return m_AO;
    }

    void PBRMaterial::SetAlpha(float alpha)
    {
        m_Alpha = glm::clamp(alpha, 0.0f, 1.0f);
        SetFloat("u_Alpha", m_Alpha);
    }

    float PBRMaterial::GetAlpha() const
    {
        return m_Alpha;
    }

    // =========================================================================
    // Texture Maps (using TextureSlots constants from Commons.h)
    // =========================================================================

    void PBRMaterial::SetAlbedoTexture(std::shared_ptr<Texture> texture)
    {
        if (texture)
        {
            SetTexture("u_AlbedoTexture", texture, TextureSlots::Albedo);
            m_HasAlbedoTexture = true;
            SetBool("u_UseAlbedoTexture", true);
        }
        else
        {
            // Clear the slot too, so the old texture is not bound and kept alive
            SetTexture("u_AlbedoTexture", nullptr, TextureSlots::Albedo);
            m_HasAlbedoTexture = false;
            SetBool("u_UseAlbedoTexture", false);
        }
    }

    void PBRMaterial::SetNormalTexture(std::shared_ptr<Texture> texture)
    {
        if (texture)
        {
            SetTexture("u_NormalTexture", texture, TextureSlots::Normal);
            m_HasNormalTexture = true;
            SetBool("u_UseNormalMap", true);
        }
        else
        {
            SetTexture("u_NormalTexture", nullptr, TextureSlots::Normal);
            m_HasNormalTexture = false;
            SetBool("u_UseNormalMap", false);
        }
    }

    void PBRMaterial::SetMetallicRoughnessTexture(std::shared_ptr<Texture> texture)
    {
        if (texture)
        {
            SetTexture("u_MetallicRoughnessTexture", texture, TextureSlots::MetallicRoughness);
            SetBool("u_UseMetallicRoughnessTexture", true);
        }
        else
        {
            SetTexture("u_MetallicRoughnessTexture", nullptr, TextureSlots::MetallicRoughness);
            SetBool("u_UseMetallicRoughnessTexture", false);
        }
    }

    void PBRMaterial::SetAOTexture(std::shared_ptr<Texture> texture)
    {
        if (texture)
        {
            SetTexture("u_AOTexture", texture, TextureSlots::AO);
            SetBool("u_UseAOTexture", true);
        }
        else
        {
            SetTexture("u_AOTexture", nullptr, TextureSlots::AO);
            SetBool("u_UseAOTexture", false);
        }
    }

    void PBRMaterial::SetEmissiveTexture(std::shared_ptr<Texture> texture)
    {
        if (texture)
        {
            SetTexture("u_EmissiveTexture", texture, TextureSlots::Emissive);
            SetBool("u_UseEmissiveTexture", true);
        }
        else
        {
            SetTexture("u_EmissiveTexture", nullptr, TextureSlots::Emissive);
            SetBool("u_UseEmissiveTexture", false);
        }
    }

    // =========================================================================
    // IBL Maps (using TextureSlots constants)
    // =========================================================================

    void PBRMaterial::SetIrradianceMap(std::shared_ptr<Texture> irradianceMap)
    {
        if (irradianceMap)
        {
            SetTexture("u_IrradianceMap", irradianceMap, TextureSlots::Irradiance, true);  // true = cubemap
        }
    }

    void PBRMaterial::SetPrefilteredMap(std::shared_ptr<Texture> prefilteredMap)
    {
        if (prefilteredMap)
        {
            SetTexture("u_PrefilteredMap", prefilteredMap, TextureSlots::Prefiltered, true);  // true = cubemap
        }
    }

    void PBRMaterial::SetBRDFLUT(std::shared_ptr<Texture> brdfLut)
    {
        if (brdfLut)
        {
            SetTexture("u_BRDF_LUT", brdfLut, TextureSlots::BRDF_LUT);  // Note: uniform name must match shader
        }
    }

    void PBRMaterial::SetUseIBL(bool useIBL)
    {
        m_UseIBL = useIBL;
        SetBool("u_UseIBL", useIBL);
    }

    void PBRMaterial::SetLowerHemisphereColor(const glm::vec3& color)
    {
        m_LowerHemisphereColor = color;
        SetVec3("u_LowerHemisphereColor", color);
    }

    glm::vec3 PBRMaterial::GetLowerHemisphereColor() const
    {
        return m_LowerHemisphereColor;
    }

    void PBRMaterial::SetLowerHemisphereIntensity(float intensity)
    {
        m_LowerHemisphereIntensity = glm::clamp(intensity, 0.0f, 1.0f);
        SetFloat("u_LowerHemisphereIntensity", m_LowerHemisphereIntensity);
    }

    float PBRMaterial::GetLowerHemisphereIntensity() const
    {
        return m_LowerHemisphereIntensity;
    }

    // =========================================================================
    // Shadow Map Texture
    // =========================================================================

    void PBRMaterial::SetShadowMap(std::shared_ptr<Texture> shadowMap)
    {
        if (shadowMap)
        {
            SetTexture("u_ShadowMap", shadowMap, TextureSlots::ShadowMap);
        }
    }

    // =========================================================================
    // Upload Override
    // =========================================================================

    void PBRMaterial::UploadParameters()
    {
        // Call base implementation to upload all stored parameters
        RenderMaterial::UploadParameters();

        // Any PBR-specific upload logic can be added here
        // (currently all handled by base class via stored parameters)
    }
}
```

The metallic-roughness, AO and emissive setters are ready for later. Our shader has no samplers for these maps yet. **Chapter 42b** adds all three.

---

## Step 5: Create Unlit Material

For debug rendering and effects, we need a simple unlit material. It uses `unlit.shader` from the first part of the book.

**Create `VizEngine/src/VizEngine/Renderer/UnlitMaterial.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/UnlitMaterial.h

#pragma once

#include "RenderMaterial.h"
#include "glm.hpp"

namespace VizEngine
{
    /**
     * Simple unlit material for UI, debug rendering, and effects.
     * Uses unlit.shader - no lighting calculations.
     */
    class VizEngine_API UnlitMaterial : public RenderMaterial
    {
    public:
        UnlitMaterial(std::shared_ptr<Shader> shader, const std::string& name = "Unlit Material");
        ~UnlitMaterial() override = default;

        // Color
        void SetColor(const glm::vec4& color);
        glm::vec4 GetColor() const;

        // Texture
        void SetMainTexture(std::shared_ptr<Texture> texture);
        void SetUseTexture(bool useTexture);

        // Transforms
        void SetMVP(const glm::mat4& mvp);

    private:
        glm::vec4 m_Color = glm::vec4(1.0f);
    };
}
```

**Create `VizEngine/src/VizEngine/Renderer/UnlitMaterial.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/UnlitMaterial.cpp

#include "UnlitMaterial.h"
#include "VizEngine/OpenGL/Texture.h"

namespace VizEngine
{
    UnlitMaterial::UnlitMaterial(std::shared_ptr<Shader> shader, const std::string& name)
        : RenderMaterial(shader, name)
    {
        SetVec4("u_ObjectColor", m_Color);
        SetBool("u_UseTexture", false);
    }

    void UnlitMaterial::SetColor(const glm::vec4& color)
    {
        m_Color = color;
        SetVec4("u_ObjectColor", color);
    }

    glm::vec4 UnlitMaterial::GetColor() const
    {
        return m_Color;
    }

    void UnlitMaterial::SetMainTexture(std::shared_ptr<Texture> texture)
    {
        if (texture)
        {
            SetTexture("u_MainTex", texture, 0);
            SetBool("u_UseTexture", true);
        }
        else
        {
            // Clear the stored texture slot to prevent BindTextures from binding stale texture
            RenderMaterial::SetTexture("u_MainTex", nullptr, 0);
            SetBool("u_UseTexture", false);
        }
    }

    void UnlitMaterial::SetUseTexture(bool useTexture)
    {
        SetBool("u_UseTexture", useTexture);
    }

    void UnlitMaterial::SetMVP(const glm::mat4& mvp)
    {
        SetMat4("u_MVP", mvp);
    }
}
```

The shader always reads a texture so far. Add a switch, so a material without a texture works too:

**Update `VizEngine/src/resources/shaders/unlit.shader`:**

```diff
 uniform vec4 u_ObjectColor;
 uniform sampler2D u_MainTex;
+uniform bool u_UseTexture = true;  // UnlitMaterial turns this off when it has no texture

 void main()
 {
     // Sample texture and multiply with vertex color and object color
-    vec4 texColor = texture(u_MainTex, v_TexCoord);
+    vec4 texColor = u_UseTexture ? texture(u_MainTex, v_TexCoord) : vec4(1.0);
     vec3 combinedColor = v_Color.rgb * u_ObjectColor.rgb * texColor.rgb;
     FragColor = vec4(combinedColor, texColor.a * u_ObjectColor.a);
```

---

## Step 6: Material Factory

Provide convenient factory methods for creating common material types.

**Create `VizEngine/src/VizEngine/Renderer/MaterialFactory.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/MaterialFactory.h

#pragma once

#include "VizEngine/Core.h"
#include <memory>
#include <string>
#include "glm.hpp"

namespace VizEngine
{
    class RenderMaterial;
    class PBRMaterial;
    class UnlitMaterial;
    class Shader;

    /**
     * Factory for creating pre-configured materials.
     * Centralizes shader loading and default parameter setup.
     */
    class VizEngine_API MaterialFactory
    {
    public:
        /**
         * Create a PBR material with the default lit shader.
         * @param name Material name
         * @return Configured PBRMaterial
         */
        static std::shared_ptr<PBRMaterial> CreatePBR(const std::string& name = "PBR Material");

        /**
         * Create a PBR material with custom shader.
         * @param shader Custom PBR-compatible shader
         * @param name Material name
         * @return Configured PBRMaterial
         */
        static std::shared_ptr<PBRMaterial> CreatePBR(
            std::shared_ptr<Shader> shader, 
            const std::string& name = "PBR Material"
        );

        /**
         * Create an unlit material with the default unlit shader.
         * @param name Material name
         * @return Configured UnlitMaterial
         */
        static std::shared_ptr<UnlitMaterial> CreateUnlit(const std::string& name = "Unlit Material");

        /**
         * Create an unlit material with custom shader.
         * @param shader Custom unlit-compatible shader
         * @param name Material name
         * @return Configured UnlitMaterial
         */
        static std::shared_ptr<UnlitMaterial> CreateUnlit(
            std::shared_ptr<Shader> shader,
            const std::string& name = "Unlit Material"
        );

        // =====================================================================
        // Pre-configured Material Presets
        // =====================================================================

        /**
         * Create a metallic gold material.
         */
        static std::shared_ptr<PBRMaterial> CreateGold(const std::string& name = "Gold");

        /**
         * Create a rough plastic material.
         */
        static std::shared_ptr<PBRMaterial> CreatePlastic(
            const glm::vec3& color = glm::vec3(0.8f, 0.2f, 0.2f),
            const std::string& name = "Plastic"
        );

        /**
         * Create a polished chrome material.
         */
        static std::shared_ptr<PBRMaterial> CreateChrome(const std::string& name = "Chrome");

        /**
         * Create a copper material.
         */
        static std::shared_ptr<PBRMaterial> CreateCopper(const std::string& name = "Copper");

        // =====================================================================
        // Shader Cache Management
        // =====================================================================

        /**
         * Clear cached shaders.
         * Call when shaders need to be reloaded (e.g., hot-reload).
         */
        static void ClearCache();

    private:
        // Cached default shaders (lazy loaded)
        static std::shared_ptr<Shader> s_DefaultPBRShader;
        static std::shared_ptr<Shader> s_DefaultUnlitShader;

        static std::shared_ptr<Shader> GetDefaultPBRShader();
        static std::shared_ptr<Shader> GetDefaultUnlitShader();
    };
}
```

**Create `VizEngine/src/VizEngine/Renderer/MaterialFactory.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/MaterialFactory.cpp

#include "MaterialFactory.h"
#include "PBRMaterial.h"
#include "UnlitMaterial.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/Log.h"

#include <exception>

namespace VizEngine
{
    // Static shader cache
    std::shared_ptr<Shader> MaterialFactory::s_DefaultPBRShader = nullptr;
    std::shared_ptr<Shader> MaterialFactory::s_DefaultUnlitShader = nullptr;

    std::shared_ptr<Shader> MaterialFactory::GetDefaultPBRShader()
    {
        if (!s_DefaultPBRShader)
        {
            try
            {
                s_DefaultPBRShader = std::make_shared<Shader>("resources/shaders/defaultlit.shader");
            }
            catch (const std::exception& e)
            {
                VP_CORE_ERROR("MaterialFactory: Exception loading default PBR shader: {}", e.what());
                s_DefaultPBRShader = nullptr;
            }
        }
        return s_DefaultPBRShader;
    }

    std::shared_ptr<Shader> MaterialFactory::GetDefaultUnlitShader()
    {
        if (!s_DefaultUnlitShader)
        {
            try
            {
                s_DefaultUnlitShader = std::make_shared<Shader>("resources/shaders/unlit.shader");
            }
            catch (const std::exception& e)
            {
                VP_CORE_ERROR("MaterialFactory: Exception loading default unlit shader: {}", e.what());
                s_DefaultUnlitShader = nullptr;
            }
        }
        return s_DefaultUnlitShader;
    }

    // =========================================================================
    // Factory Methods
    // =========================================================================

    std::shared_ptr<PBRMaterial> MaterialFactory::CreatePBR(const std::string& name)
    {
        auto shader = GetDefaultPBRShader();
        if (!shader)
        {
            VP_CORE_ERROR("MaterialFactory::CreatePBR: Default PBR shader not available");
            return nullptr;
        }
        return CreatePBR(shader, name);
    }

    std::shared_ptr<PBRMaterial> MaterialFactory::CreatePBR(
        std::shared_ptr<Shader> shader,
        const std::string& name)
    {
        if (!shader)
        {
            VP_CORE_ERROR("MaterialFactory::CreatePBR: Null shader provided");
            return nullptr;
        }
        return std::make_shared<PBRMaterial>(shader, name);
    }

    std::shared_ptr<UnlitMaterial> MaterialFactory::CreateUnlit(const std::string& name)
    {
        auto shader = GetDefaultUnlitShader();
        if (!shader)
        {
            VP_CORE_ERROR("MaterialFactory::CreateUnlit: Default unlit shader not available");
            return nullptr;
        }
        return CreateUnlit(shader, name);
    }

    std::shared_ptr<UnlitMaterial> MaterialFactory::CreateUnlit(
        std::shared_ptr<Shader> shader,
        const std::string& name)
    {
        if (!shader)
        {
            VP_CORE_ERROR("MaterialFactory::CreateUnlit: Null shader provided");
            return nullptr;
        }
        return std::make_shared<UnlitMaterial>(shader, name);
    }

    // =========================================================================
    // Presets
    // =========================================================================

    std::shared_ptr<PBRMaterial> MaterialFactory::CreateGold(const std::string& name)
    {
        auto material = CreatePBR(name);
        if (material)
        {
            material->SetAlbedo(glm::vec3(1.0f, 0.766f, 0.336f));  // Gold color
            material->SetMetallic(1.0f);
            material->SetRoughness(0.3f);
        }
        return material;
    }

    std::shared_ptr<PBRMaterial> MaterialFactory::CreatePlastic(
        const glm::vec3& color,
        const std::string& name)
    {
        auto material = CreatePBR(name);
        if (material)
        {
            material->SetAlbedo(color);
            material->SetMetallic(0.0f);
            material->SetRoughness(0.5f);
        }
        return material;
    }

    std::shared_ptr<PBRMaterial> MaterialFactory::CreateChrome(const std::string& name)
    {
        auto material = CreatePBR(name);
        if (material)
        {
            material->SetAlbedo(glm::vec3(0.95f, 0.95f, 0.95f));  // Near-white for chrome
            material->SetMetallic(1.0f);
            material->SetRoughness(0.1f);
        }
        return material;
    }

    std::shared_ptr<PBRMaterial> MaterialFactory::CreateCopper(const std::string& name)
    {
        auto material = CreatePBR(name);
        if (material)
        {
            material->SetAlbedo(glm::vec3(0.955f, 0.637f, 0.538f));  // Copper color
            material->SetMetallic(1.0f);
            material->SetRoughness(0.35f);
        }
        return material;
    }

    // =========================================================================
    // Cache Management
    // =========================================================================

    void MaterialFactory::ClearCache()
    {
        s_DefaultPBRShader = nullptr;
        s_DefaultUnlitShader = nullptr;
        VP_CORE_INFO("MaterialFactory: Shader cache cleared");
    }
}
```

> [!WARNING]
> If you create a material without passing a shader, it uses the factory's own copy of the default shader. Set the camera and light uniforms on `material->GetShader()` before you draw.

The factory caches its shaders in static variables, which live until the program ends. By then the OpenGL context is gone. The engine must free them earlier, when it shuts down.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Core/Input.h"
+#include "Renderer/MaterialFactory.h"
...
 		VP_CORE_INFO("Shutting down Engine...");
 
+		// The factory caches its shaders in static variables. Free them while the OpenGL context exists
+		MaterialFactory::ClearCache();
+
```

---

## Step 7: Update CMakeLists.txt

In the `VIZENGINE_SOURCES` section (Renderer subsection), add:

```cmake
    src/VizEngine/Renderer/RenderMaterial.cpp
    src/VizEngine/Renderer/PBRMaterial.cpp
    src/VizEngine/Renderer/UnlitMaterial.cpp
    src/VizEngine/Renderer/MaterialFactory.cpp
```

In the `VIZENGINE_HEADERS` section (Renderer headers subsection), add:

```cmake
    src/VizEngine/Renderer/MaterialParameter.h
    src/VizEngine/Renderer/RenderMaterial.h
    src/VizEngine/Renderer/PBRMaterial.h
    src/VizEngine/Renderer/UnlitMaterial.h
    src/VizEngine/Renderer/MaterialFactory.h
```

---

## Step 8: Update VizEngine.h

Export the new material classes in the main header:

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Renderer/Bloom.h"

+// Material System (Chapter 42)
+#include "VizEngine/Renderer/MaterialParameter.h"
+#include "VizEngine/Renderer/RenderMaterial.h"
+#include "VizEngine/Renderer/PBRMaterial.h"
+#include "VizEngine/Renderer/UnlitMaterial.h"
+#include "VizEngine/Renderer/MaterialFactory.h"
+
 // Core types
 #include "VizEngine/Core/Camera.h"
```

---

## Step 9: Give SceneObject a Material Reference

Our demo scene uses one shared material and copies the values of each object into it. A larger project gives every object its own material. Add an optional reference for this:

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
 namespace VizEngine
 {
+    class RenderMaterial;
+
     /**
      * SceneObject bundles everything needed to render an object in the scene.
...
         std::shared_ptr<Texture> NormalTexturePtr;  // Optional normal map (Chapter 34)

+        // Optional reference to a material of its own (Chapter 42)
+        std::shared_ptr<RenderMaterial> MaterialRef;
+
         // Instancing (Chapter 35)
         int InstanceCount = 0;                       // 0 = normal draw, >0 = instanced draw
...
         bool Active = true;                          // Enable/disable rendering
         std::string Name = "Object";                 // Display name for UI
+
+        bool HasMaterialRef() const { return MaterialRef != nullptr; }

         SceneObject() = default;
```

The reference is a hook for later: nothing in our render code reads it yet. A forward declaration is enough here, because `SceneObject` only stores a pointer.

---

## Step 10: Refactor SandboxApp with Materials

Create one material at startup. Everything that is the same for all objects is set once:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine.h>
+#include <VizEngine/OpenGL/Commons.h>
 #include <VizEngine/OpenGL/Texture3D.h>
...
 				m_UseIBL = false;
 			}
 		}
+
+		// =========================================================================
+		// Material System Setup (Chapter 42)
+		// =========================================================================
+		m_PBRMaterial = std::make_shared<VizEngine::PBRMaterial>(m_DefaultLitShader, "Scene PBR Material");
+
+		// Textures that are the same for every object
+		m_PBRMaterial->SetIrradianceMap(m_IrradianceMap);
+		m_PBRMaterial->SetPrefilteredMap(m_PrefilteredMap);
+		m_PBRMaterial->SetBRDFLUT(m_BRDFLut);
+		m_PBRMaterial->SetShadowMap(m_ShadowMapDepth);

 		// =========================================================================
...
 	float m_Brightness = 0.0f;

+	// Material System (Chapter 42)
+	std::shared_ptr<VizEngine::PBRMaterial> m_PBRMaterial;
+
 	// Stencil outlines
 	bool m_EnableOutlines = true;
```

Then use it in the two helpers from **Chapter 37**. Note the separation of concerns: the material owns surface properties and texture bindings, while transforms and camera/light uniforms are set directly on the shader.

- `SetupDefaultLitShader()` keeps the camera, the lights, the light-space matrix and the IBL intensity. The texture bindings go away, because the material does them.
- `RenderSingleObject()` fills the material, binds it, and sets the matrices.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_DefaultLitShader->SetVec3("u_DirLightColor", m_Light.Diffuse);

-		// Shadow mapping (shadow map in texture unit 8)
+		// Shadow mapping
 		m_DefaultLitShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
-		m_ShadowMapDepth->Bind(8);
-		m_DefaultLitShader->SetInt("u_ShadowMap", 8);

-		// Image-based lighting (texture units 5, 6, 7)
-		if (m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut)
-		{
-			m_IrradianceMap->Bind(5);
-			m_DefaultLitShader->SetInt("u_IrradianceMap", 5);
+		// Image-based lighting
+		bool useIBL = m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut;
+		m_DefaultLitShader->SetFloat("u_MaxReflectionLOD", 4.0f);  // maxMipLevels - 1
+		m_DefaultLitShader->SetFloat("u_IBLIntensity", m_IBLIntensity);

-			m_PrefilteredMap->Bind(6);
-			m_DefaultLitShader->SetInt("u_PrefilteredMap", 6);
-
-			m_BRDFLut->Bind(7);
-			m_DefaultLitShader->SetInt("u_BRDF_LUT", 7);
-
-			m_DefaultLitShader->SetFloat("u_MaxReflectionLOD", 4.0f);  // maxMipLevels - 1
-			m_DefaultLitShader->SetBool("u_UseIBL", true);
-			m_DefaultLitShader->SetFloat("u_IBLIntensity", m_IBLIntensity);
-		}
-		else
-		{
-			m_DefaultLitShader->SetBool("u_UseIBL", false);
-			m_DefaultLitShader->SetFloat("u_IBLIntensity", 0.0f);
-		}
-
-		// Lower hemisphere fallback for dark reflections
-		m_DefaultLitShader->SetVec3("u_LowerHemisphereColor", m_LowerHemisphereColor);
-		m_DefaultLitShader->SetFloat("u_LowerHemisphereIntensity", m_LowerHemisphereIntensity);
+		// Settings that belong to the material
+		m_PBRMaterial->SetUseIBL(useIBL);
+		m_PBRMaterial->SetLowerHemisphereColor(m_LowerHemisphereColor);
+		m_PBRMaterial->SetLowerHemisphereIntensity(m_LowerHemisphereIntensity);
 	}
...
 	void RenderSingleObject(VizEngine::SceneObject& obj, VizEngine::Renderer& renderer)
 	{
-		m_DefaultLitShader->Bind();
+		// Surface properties go into the material
+		m_PBRMaterial->SetAlbedo(glm::vec3(obj.Color));
+		m_PBRMaterial->SetAlpha(obj.Color.a);
+		m_PBRMaterial->SetMetallic(obj.Metallic);
+		m_PBRMaterial->SetRoughness(obj.Roughness);
+		m_PBRMaterial->SetAO(1.0f);

-		// Matrices
+		// Shared material: every map is set or cleared per object
+		m_PBRMaterial->SetAlbedoTexture(obj.TexturePtr);
+		m_PBRMaterial->SetNormalTexture(m_EnableNormalMaps ? obj.NormalTexturePtr : nullptr);
+
+		// Bind shader and textures, upload all parameters
+		m_PBRMaterial->Bind();
+
+		// Transforms belong to the object, not to the material
 		glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
 		glm::mat3 normalMatrix = glm::transpose(glm::inverse(glm::mat3(model)));
 		m_DefaultLitShader->SetMatrix4fv("u_Model", model);
 		m_DefaultLitShader->SetMatrix3fv("u_NormalMatrix", normalMatrix);
-
-		// Material
-		m_DefaultLitShader->SetVec3("u_Albedo", glm::vec3(obj.Color));
-		m_DefaultLitShader->SetFloat("u_Alpha", obj.Color.a);
-		m_DefaultLitShader->SetFloat("u_Metallic", obj.Metallic);
-		m_DefaultLitShader->SetFloat("u_Roughness", obj.Roughness);
-		m_DefaultLitShader->SetFloat("u_AO", 1.0f);
-
-		// Albedo texture (texture unit 0)
-		if (obj.TexturePtr)
-		{
-			obj.TexturePtr->Bind(0);
-			m_DefaultLitShader->SetInt("u_AlbedoTexture", 0);
-		}
-		m_DefaultLitShader->SetBool("u_UseAlbedoTexture", obj.TexturePtr != nullptr);
-
-		// Normal map (texture unit 1)
-		bool useNormalMap = m_EnableNormalMaps && obj.NormalTexturePtr;
-		if (useNormalMap)
-		{
-			obj.NormalTexturePtr->Bind(1);
-			m_DefaultLitShader->SetInt("u_NormalTexture", 1);
-		}
-		m_DefaultLitShader->SetBool("u_UseNormalMap", useNormalMap);

 		renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_DefaultLitShader);
```

All other helpers call `RenderSingleObject()`, so opaque objects, transparent objects and the outline now use the material.

The tone mapping pass has its own shader and stays as it is. Only replace the numbers with the new constants:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			m_ToneMappingShader->Bind();

-			// HDR texture (texture unit 9)
-			m_HDRColorTexture->Bind(9);
-			m_ToneMappingShader->SetInt("u_HDRBuffer", 9);
+			// HDR texture
+			m_HDRColorTexture->Bind(VizEngine::TextureSlots::HDRBuffer);
+			m_ToneMappingShader->SetInt("u_HDRBuffer", VizEngine::TextureSlots::HDRBuffer);

 			// Tone mapping parameters
...
 			m_ToneMappingShader->SetFloat("u_WhitePoint", m_WhitePoint);

-			// Bloom (texture unit 10)
+			// Bloom
 			m_ToneMappingShader->SetBool("u_EnableBloom", bloomTexture != nullptr);
 			m_ToneMappingShader->SetFloat("u_BloomIntensity", m_BloomIntensity);
 			if (bloomTexture)
 			{
-				bloomTexture->Bind(10);
-				m_ToneMappingShader->SetInt("u_BloomTexture", 10);
+				bloomTexture->Bind(VizEngine::TextureSlots::BloomTexture);
+				m_ToneMappingShader->SetInt("u_BloomTexture", VizEngine::TextureSlots::BloomTexture);
 			}

-			// Color grading (texture unit 11)
+			// Color grading
 			bool enableColorGrading = m_EnableColorGrading && m_ColorGradingLUT;
 			m_ToneMappingShader->SetBool("u_EnableColorGrading", enableColorGrading);
...
 			if (enableColorGrading)
 			{
-				m_ColorGradingLUT->Bind(11);
-				m_ToneMappingShader->SetInt("u_ColorGradingLUT", 11);
+				m_ColorGradingLUT->Bind(VizEngine::TextureSlots::ColorGradingLUT);
+				m_ToneMappingShader->SetInt("u_ColorGradingLUT", VizEngine::TextureSlots::ColorGradingLUT);
 			}
```

> [!NOTE]
> **Normal Matrix Optimization**: The normal matrix is computed as `transpose(inverse(mat3(model)))` once per object on the CPU, avoiding expensive per-vertex inverse() calls in the shader. See **Chapter 37** for details.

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

The picture is the same as before. That is the goal of a refactoring.

---

## Testing and Validation

### Verify Correct Binding

1. **Test basic rendering**: Scene should look identical to before refactoring
2. **Test parameter changes**: Modify material properties in ImGui, verify real-time updates
3. **Test textures**: Ensure albedo textures still apply correctly

For the second test, set **Rotation Speed** to 0, select **Sphere** in the **Scene Objects** panel, and move **Roughness** and **Metallic**.

### Try the Factory and the Unlit Material

The Sandbox uses one `PBRMaterial` for everything. `MaterialFactory`, `UnlitMaterial` and `SceneObject::MaterialRef` are ready for your own projects, but nothing in our scene uses them. A temporary check shows that they work. Add this to `DrawScene()`, directly after `RenderSceneObjects()`:

```cpp
		// Temporary: draw spheres with materials from the factory
		auto gold = VizEngine::MaterialFactory::CreateGold();
		auto chrome = VizEngine::MaterialFactory::CreateChrome();
		auto plastic = VizEngine::MaterialFactory::CreatePlastic();
		auto unlit = VizEngine::MaterialFactory::CreateUnlit();

		// The PBR materials share the factory's shader. It needs the camera and the lights as well
		auto sceneShader = m_DefaultLitShader;
		m_DefaultLitShader = gold->GetShader();
		SetupDefaultLitShader();

		float x = -3.6f;
		for (auto& material : { gold, chrome, plastic })
		{
			material->SetIrradianceMap(m_IrradianceMap);
			material->SetPrefilteredMap(m_PrefilteredMap);
			material->SetBRDFLUT(m_BRDFLut);
			material->SetShadowMap(m_ShadowMapDepth);
			material->SetUseIBL(true);
			material->Bind();

			glm::mat4 model = glm::translate(glm::mat4(1.0f), glm::vec3(x, 4.5f, 0.0f));
			m_DefaultLitShader->SetMatrix4fv("u_Model", model);
			m_DefaultLitShader->SetMatrix3fv("u_NormalMatrix", glm::mat3(1.0f));
			renderer.Draw(m_SphereMesh->GetVertexArray(), m_SphereMesh->GetIndexBuffer(), *m_DefaultLitShader);
			x += 2.4f;
		}
		m_DefaultLitShader = sceneShader;

		// The unlit material needs one matrix and no lights
		glm::mat4 model = glm::translate(glm::mat4(1.0f), glm::vec3(x, 4.5f, 0.0f));
		unlit->SetColor(glm::vec4(0.8f, 0.2f, 0.2f, 1.0f));
		unlit->SetMVP(m_Camera.GetProjectionMatrix() * m_Camera.GetViewMatrix() * model);
		unlit->Bind();
		renderer.Draw(m_SphereMesh->GetVertexArray(), m_SphereMesh->GetIndexBuffer(), *unlit->GetShader());
```

![Four spheres in a row above the scene: gold, chrome that mirrors the sky, shaded red plastic, and a flat red disk](../images/42-factory.png)

From left to right: gold, chrome, plastic, unlit. The last two have the same color. The plastic sphere has a lit side, a dark side and a highlight. The unlit sphere looks like a flat disk, because its shader does not calculate any light. That is useful for debug shapes and light markers.

The check creates its materials in every frame, which is fine for a test. A real project creates them once. Remove the code before you continue.

### Performance Comparison

| Metric | Before (Manual) | After (Material) |
|--------|-----------------|------------------|
| **Uniform calls/object** | 11 | 18 |
| **Texture binds/object** | 2 | 6 |
| **Shader calls in our code** | One per uniform | One `Bind()` |
| **Texture units** | Chosen at every call | Fixed in the material |

The numbers are for an object with a color texture and a normal map. They are higher now, because `Bind()` also sends the environment maps, the shadow map and the ground color for every object. Before, we set these once per frame. For our small scene the cost does not matter. An engine with thousands of objects sets such shared values once per pass.

> [!NOTE]
> The Material System doesn't immediately improve GPU performance—it's an **architectural improvement** that enables future optimizations like material sorting and instancing.

### Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Black objects** | Material not bound | Call `material->Bind()` before rendering |
| **Wrong textures** | Slot conflicts | Ensure unique texture slots (0-15) |
| **Missing uniforms** | Parameter not set | Verify all required uniforms are set |
| **Shader errors** | Wrong shader for material | Use PBRMaterial with defaultlit.shader |

---

## Best Practices

### Material Organization

1. **One material per visual appearance**: Gold, chrome, plastic should be separate materials
2. **Share shaders**: Multiple materials can reference the same shader
3. **Cache materials**: Don't create materials every frame
4. **Use the factory**: `MaterialFactory::CreateGold()` ensures correct configuration

### Parameter Management

1. **Set once, bind many**: Set view/projection matrices once per pass, not per object
2. **Group by frequency**: Separate per-frame, per-material, and per-object parameters
3. **Default values**: Always set sensible defaults in material constructors

### Future Considerations

1. **Material Instances**: Share a base material and override single parameters. This book does not build them.
2. **Material Sorting**: Sort draw calls by material to minimize state changes. This book does not build it either.
3. **Shader Variants**: Compile-time permutations for optional features (Chapter 74)

---

## Cross-Chapter Integration

### Callbacks to Previous Chapters

> In **Chapter 37**, we implemented the Cook-Torrance BRDF with manual uniform setup. The Material System now encapsulates all those uniforms (`u_Albedo`, `u_Metallic`, `u_Roughness`, `u_AO`) behind setters with fixed types.

> In **Chapter 38**, we added IBL with irradiance and prefiltered maps. The `PBRMaterial` class provides `SetIrradianceMap()` and `SetPrefilteredMap()` methods that handle cubemap binding. The lower hemisphere fallback (`SetLowerHemisphereColor()`, `SetLowerHemisphereIntensity()`) prevents black reflections on flat metallic surfaces by blending in a color where the environment is darker.

> The shadow mapping from **Chapter 29** is integrated via `SetShadowMap()` for the depth texture binding. The light-space matrix is set directly on the shader by the renderer, maintaining the material/renderer separation.

### Forward References

> **Chapter 43: Scene Renderer Architecture** extracts the monolithic render loop from SandboxApp into a composable SceneRenderer with swappable render paths. The PBRMaterial is used for surface properties while renderers set transforms/camera/lights directly on the shader.

> **Part XII (Chapters 43-50)** builds on the Material System to create three swappable render paths (Forward, Forward+, Deferred) and screen-space effects (SSAO, SSR). The material/renderer separation established here ensures each render path can use PBRMaterial without storing inappropriate state.

> In **Chapter 51: ECS with EnTT**, we'll create a `MeshRendererComponent` that stores a `std::shared_ptr<RenderMaterial>`. The renderer will iterate over entities with `MeshRendererComponent` and call `material->Bind()` for each.

> **Chapter 52: Core Components** will introduce `MaterialComponent` as a reusable building block, enabling material assignment in the scene editor.

> The Material System prepares for **shader variants** (Part XVII) by abstracting which shader is used from how it's configured.

---

## Milestone

**Chapter 42 Complete - Material System**

At this point, your engine has:

**Material abstraction** that encapsulates shader + parameters + textures
**Type-safe parameters** using C++17 `std::variant`, checked at run time
**PBRMaterial class** pre-configured for metallic-roughness workflow
**UnlitMaterial class** for debug rendering
**MaterialFactory** with convenient presets (Gold, Chrome, Plastic)
**Clean render interface**: `material->Bind()` uploads all surface uniforms and textures
**Lower hemisphere fallback** prevents black reflections on flat metallic surfaces

**Architectural comparison**:
- **Before**: Shader uniforms scattered across render code
- **After**: RenderMaterials encapsulate the surface properties and their textures

The Material System is the **bridge** between manual rendering (Chapters 1-41) and the composable SceneRenderer architecture (Chapter 43+). You now have the abstraction layer needed for swappable render paths and screen-space effects.

---

## What's Next

In **Chapter 42b: glTF Material Maps**, we'll put the unused `PBRMaterial` texture setters to work and bind a glTF model's normal, metallic-roughness, occlusion and emissive maps.

In **Chapter 43: Scene Renderer Architecture**, we'll extract the monolithic render loop from SandboxApp into a composable SceneRenderer with swappable render paths (Strategy Pattern). This is the foundation for Forward+, Deferred, and screen-space effects in Chapters 44-50.

In **Chapter 51: ECS with EnTT**, we'll integrate the industry-standard EnTT library to create a proper Entity-Component System. Materials will become components attached to entities, and a RenderSystem will automatically render all entities with `MeshRendererComponent`.

> **Next:** [Chapter 42b: glTF Material Maps](42b_glTFMaterialMaps.md)

> **Previous:** [Chapter 41: Color Grading](41_ColorGrading.md)

> **Index:** [Table of Contents](INDEX.md)
