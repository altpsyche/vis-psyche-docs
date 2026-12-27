\newpage

# Chapter 46: Forward+ Rendering

Let a compute shader find out which lights reach which part of the screen, so that each fragment loops over a handful of lights instead of all of them.

---

## Introduction

In **Chapter 44**, we made the number of point lights unlimited. In **Chapter 45**, we stopped shading hidden fragments. One waste is left: every visible fragment still loops over every light. With 1000 lights that is 1000 rounds of PBR math per pixel, and most of those lights are too far away to matter.

**This chapter's solution**: divide the screen into tiles of 16x16 pixels. Before the main pass, find the lights that can reach each tile and write them down. In the main pass, a fragment looks up its tile and loops over those lights only.

This is **Forward+**, also called tiled forward rendering. The name is honest: it is the forward path plus one step. Materials, shadows, IBL and transparency stay as they are.

The culling step is not a drawing job. There are no triangles, only a grid of tiles and a list of lights. For such work the GPU has **compute shaders**, and this chapter introduces them.

---

## What We're Building

| Class / File | Description |
|---|---|
| **PointLight**, **LightManager** update | A range for each light, sent to the GPU in `Position.w`. |
| **Shader** update | Files with a `#shader compute` section. |
| **Renderer** update | `Dispatch()` and `IssueMemoryBarrier()`. |
| **ShaderStorageBuffer** update | `Reserve()`, for buffers that the GPU fills. |
| **light_culling.shader** | The compute shader that writes the light lists. |
| **defaultlit.shader** update | Loops over the lights of its tile. |
| **ForwardPlusRenderPath** | `ForwardRenderPath` plus the culling step. |
| **RenderPath** update | A path can ask for the prepass, and draw a debug panel. |
| **SceneRenderer** update | `SetRenderPath()` switches between the two paths while the program runs. |
| **SandboxApp** update | A path selector and up to 1024 small lights. |

---

## Background

### Compute shaders

A vertex shader runs once per vertex, a fragment shader once per fragment. A compute shader runs as often as you tell it to. You start it with `glDispatchCompute(x, y, z)`, which launches a grid of **work groups**. Each work group consists of many **invocations**, and the shader itself says how many:

```glsl
layout(local_size_x = 16, local_size_y = 16) in;
```

A compute shader has no inputs and no outputs in the usual sense. It finds its job through built-in variables, and it writes its result to a buffer or an image:

| Variable | Meaning |
|---|---|
| `gl_WorkGroupID` | Which work group is this? For us: which tile. |
| `gl_GlobalInvocationID` | Position in the whole grid. For us: which pixel. |
| `gl_LocalInvocationIndex` | Number of the invocation inside its group, 0 to 255 for us. |

The invocations of one group can work together. They can use `shared` variables, change them safely with atomic functions, and wait for each other with `barrier()`.

One work group of 16x16 invocations per tile fits our problem exactly: one invocation for each pixel.

### Which lights reach a tile?

Seen from the camera, a tile is a thin pyramid. A light is a sphere around its position. We keep a light if its sphere touches the pyramid.

The pyramid goes from the camera to the far plane, but the surfaces in the tile fill only a small part of it. The depth prepass tells us which part. The minimum and maximum depth of the tile cut off the rest:

```
camera          min depth      max depth                 far plane
   <----------------|██████████████|-----------------------|
         light A          light B           light C
         too near         keep              too far
```

A tile at the edge of an object contains near and far pixels. Its depth range is long, and it keeps more lights than it needs. That costs time, but the image is still correct.

**Transparent objects** are not in the depth buffer. They can be anywhere between the camera and the farthest opaque surface, so light A in the picture may shine on a glass in front. We therefore write two lists per tile: one for opaque objects, and one without the near limit for transparent objects.

### A light needs an end

Our attenuation from **Chapter 44** is `1 / (Kc + Kl*d + Kq*d²)`. It gets smaller and smaller but never becomes zero, so strictly every light reaches every tile. We need a **range** at which a light stops.

If we just cut the light off there, you would see a circle on the floor. So we also multiply by a fade that is almost 1 near the light and goes smoothly to 0 at the range:

```
fade = (1 - (d / range)⁴)²
```

Both paths use this fade. That makes Forward and Forward+ show the same image, and it gives us a simple test for this chapter.

### One bit per light

How do we store the lists? A common way is a list of light numbers per tile. It needs a maximum length, and a tile with more lights than that loses some, which you see as dark squares.

We store one **bit** per light instead. Bit 5 is set if light 5 reaches the tile. One `uint` has room for 32 lights, so 1000 lights need 32 words per tile and list.

| | List of numbers | One bit per light |
|---|---|---|
| Can overflow | Yes | No |
| Writing | Needs a shared counter | Each invocation fills its own words |
| Order of the lights | Can change every frame | Always the same |
| Memory | Fixed | Grows with the number of lights |

The last row is the price. For a few thousand lights it is fine: at 1920x1080 with 1000 lights, both lists together take about 2 MB.

---

## Step 1: Give Lights a Range

`Range` is 0 by default, which means "work it out". `GetRange()` then solves the attenuation formula for the distance at which the light has dropped to 0.01. For the lights in our demo that is far away, so the scene looks the same as before.

**Update `VizEngine/src/VizEngine/Core/Light.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Light.h
+// Chapter 46: Forward+ Rendering — PointLight has a range, beyond which it adds nothing.

 #pragma once

 #include "VizEngine/Core.h"
 #include "glm.hpp"
+#include <algorithm>
+#include <cmath>

 namespace VizEngine
 {
...
         float Linear    = 0.09f;
         float Quadratic = 0.032f;

+        // Distance at which the light has faded to nothing (Chapter 46).
+        // 0 = derive it from the brightness and the attenuation factors
+        float Range = 0.0f;
+
         PointLight() = default;
         PointLight(const glm::vec3& position, const glm::vec3& color)
             : Position(position), Diffuse(color) {}
+
+        // Range for the shader: the explicit one, or the distance where the light drops below 0.01
+        float GetRange() const
+        {
+            if (Range > 0.0f) return Range;
+
+            const float brightness = std::max({ Diffuse.r, Diffuse.g, Diffuse.b });
+            if (brightness <= 0.0f) return 0.0f;
+
+            // Solve Constant + Linear * d + Quadratic * d^2 = brightness / 0.01 for d
+            const float c = Constant - brightness / 0.01f;
+            if (c >= 0.0f) return 0.0f;
+            if (Quadratic > 0.0f)
+                return (-Linear + std::sqrt(Linear * Linear - 4.0f * Quadratic * c)) / (2.0f * Quadratic);
+            if (Linear > 0.0f)
+                return -c / Linear;
+            return 1.0e6f;  // No falloff at all: reaches everything
+        }
     };

 }  // namespace VizEngine
```

`GPUPointLight::Position` has an unused fourth component since Chapter 44. The range goes there, and the size of the struct does not change.

**Update `VizEngine/src/VizEngine/Renderer/LightManager.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/LightManager.h
 // Chapter 44: Light Management & SSBOs — owns scene lights and streams point lights
 // to the GPU via a Shader Storage Buffer Object.
+// Chapter 46: Position.w carries the range of the light.

 #pragma once

...
      */
     struct GPUPointLight
     {
-        glm::vec4 Position;   // xyz = world position, w unused
+        glm::vec4 Position;   // xyz = world position, w = range (Chapter 46)
         glm::vec4 Color;      // xyz = diffuse radiance,  w unused
         float Constant;
         float Linear;
```

**Update `VizEngine/src/VizEngine/Renderer/LightManager.cpp`:**

```diff
             for (const auto& pl : m_PointLights)
             {
                 GPUPointLight g;
-                g.Position  = glm::vec4(pl.Position,  0.0f);
+                g.Position  = glm::vec4(pl.Position,  pl.GetRange());
                 g.Color     = glm::vec4(pl.Diffuse,   0.0f);  // PBR uses diffuse as radiance
                 g.Constant  = pl.Constant;
                 g.Linear    = pl.Linear;
```

---

## Step 2: Teach Shader About Compute

A compute shader is a program with a single stage. It cannot be combined with vertex and fragment shaders. Everything else in our `Shader` class works for it too: compiling, error messages, `Bind()` and the uniform functions.

**Update `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Shader.h
+// Chapter 46: Forward+ Rendering — compute shaders (#shader compute).

 #pragma once

...
 namespace VizEngine
 {
+    // Sources from one .shader file: either vertex and fragment, or compute alone (Chapter 46).
     struct ShaderPrograms
     {
         std::string VertexProgram;
         std::string FragmentProgram;
+        std::string ComputeProgram;
     };
...
         unsigned int CompileShader(unsigned int type, const std::string& source);
         unsigned int CreateShader(const std::string& vert, const std::string& frag);
+        // Creates a program with a single compute stage (Chapter 46)
+        unsigned int CreateComputeShader(const std::string& comp);
         int GetUniformLocation(const std::string& name);
```

The parser gets a third section. If it finds one, the constructor builds a compute program.

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
         ShaderPrograms sources = ShaderParser(shaderFile);
-        if (sources.VertexProgram.empty() || sources.FragmentProgram.empty())
+        const bool isCompute = !sources.ComputeProgram.empty();
+        if (!isCompute && (sources.VertexProgram.empty() || sources.FragmentProgram.empty()))
         {
             VP_CORE_ERROR("Failed to parse shader file: {}", shaderFile);
             throw std::runtime_error("Failed to parse shader: " + shaderFile);
         }
         
         // Compile and link
-        m_program = CreateShader(sources.VertexProgram, sources.FragmentProgram);
+        m_program = isCompute
+            ? CreateComputeShader(sources.ComputeProgram)
+            : CreateShader(sources.VertexProgram, sources.FragmentProgram);
         if (m_program == 0)
         {
...
-        enum class ShaderType { None = -1, Vertex = 0, Fragment = 1 };
+        enum class ShaderType { None = -1, Vertex = 0, Fragment = 1, Compute = 2 };
         ShaderType type = ShaderType::None;

-        std::stringstream ss[2];
+        std::stringstream ss[3];
         std::string line;

         while (std::getline(file, line))
         {
...
                 else if (line.find("fragment") != std::string::npos)
                     type = ShaderType::Fragment;
+                else if (line.find("compute") != std::string::npos)
+                    type = ShaderType::Compute;
             }
             else if (type != ShaderType::None)
             {
                 ss[int(type)] << line << '\n';
             }
         }

-        return { ss[0].str(), ss[1].str() };
+        return { ss[0].str(), ss[1].str(), ss[2].str() };
     }
...
         return program;
     }

+    unsigned int Shader::CreateComputeShader(const std::string& comp)
+    {
+        unsigned int cs = CompileShader(GL_COMPUTE_SHADER, comp);
+        if (!CheckCompileErrors(cs, "COMPUTE"))
+        {
+            glDeleteShader(cs);
+            return 0;
+        }
+
+        unsigned int program = glCreateProgram();
+        glAttachShader(program, cs);
+        glLinkProgram(program);
+        glDeleteShader(cs);
+
+        if (!CheckCompileErrors(program, "PROGRAM"))
+        {
+            glDeleteProgram(program);
+            return 0;
+        }
+
+        return program;
+    }
+
     int Shader::GetUniformLocation(const std::string& name)
     {
```

---

## Step 3: Dispatch and Memory Barriers

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Renderer.h
 // Chapter 45: Depth & Normal Prepass — ClearColor added.
+// Chapter 46: Forward+ Rendering — Dispatch and IssueMemoryBarrier added.

 #pragma once

...
         // Viewport stack for safe state management
         void PushViewport();
         void PopViewport();

+        // =====================================================================
+        // Chapter 46: Compute Shaders
+        // =====================================================================
+
+        // Run a compute shader with the given number of work groups
+        void Dispatch(const Shader& shader, unsigned int groupsX, unsigned int groupsY, unsigned int groupsZ) const;
+        // Make shader writes visible to later commands. GL_SHADER_STORAGE_BARRIER_BIT, etc.
+        // (Not "MemoryBarrier": the Windows headers define a macro of that name)
+        void IssueMemoryBarrier(unsigned int barriers) const;
+
     private:
         std::vector<std::array<int, 4>> m_ViewportStack;
     };
```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff

         glDrawElementsInstanced(GL_TRIANGLES, ib.GetCount(), GL_UNSIGNED_INT, nullptr, instanceCount);
     }

+    // =========================================================================
+    // Chapter 46: Compute Shaders
+    // =========================================================================
+
+    void Renderer::Dispatch(const Shader& shader, unsigned int groupsX, unsigned int groupsY, unsigned int groupsZ) const
+    {
+        shader.Bind();
+        glDispatchCompute(groupsX, groupsY, groupsZ);
+    }
+
+    void Renderer::IssueMemoryBarrier(unsigned int barriers) const
+    {
+        glMemoryBarrier(barriers);
+    }
+
 }  // namespace VizEngine
```

Why do we need the barrier? When a draw call writes to a framebuffer and a later one reads the texture, OpenGL keeps the order for you. When a *shader* writes to a storage buffer, it does not. The next draw call may start while the compute shader is still writing. `glMemoryBarrier` says: whatever comes after this line must see the writes from before it.

The parameter names how the data will be **read**. We read the lists as a storage buffer, so we pass `GL_SHADER_STORAGE_BARRIER_BIT`.

> [!NOTE]
> `barrier()` in GLSL and `glMemoryBarrier()` in C++ are different things. The first makes the invocations of one work group wait for each other. The second orders whole GPU commands.

---

## Step 4: A Buffer the GPU Fills

`SetData()` uploads data from the CPU. The light lists come from the GPU, so we only need memory of the right size.

**Update `VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.h
 // Chapter 44: Light Management & SSBOs — RAII wrapper for GL_SHADER_STORAGE_BUFFER.
 // Mirrors VertexBuffer (Chapter 9): construct, SetData, Bind to a binding point, destroy.
+// Chapter 46: Forward+ Rendering — Reserve added for buffers that a shader fills.

 #pragma once

...
          */
         void SetData(const void* data, size_t size);

+        /**
+         * Make room for at least `size` bytes without uploading anything (Chapter 46).
+         * For buffers that a compute shader fills. The contents are undefined after growing.
+         */
+        void Reserve(size_t size);
+
         /**
          * Bind this SSBO to a numbered binding point.
          * Must match `layout(std430, binding = N)` in the GLSL shader.
```

**Update `VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.cpp`:**

```diff
         glBindBuffer(GL_SHADER_STORAGE_BUFFER, 0);
     }

+    void ShaderStorageBuffer::Reserve(size_t size)
+    {
+        if (size <= m_allocatedSize) return;
+
+        // GL_DYNAMIC_COPY: written by the GPU, read by the GPU
+        glBindBuffer(GL_SHADER_STORAGE_BUFFER, m_ssbo);
+        glBufferData(GL_SHADER_STORAGE_BUFFER, (GLsizeiptr)size, nullptr, GL_DYNAMIC_COPY);
+        glBindBuffer(GL_SHADER_STORAGE_BUFFER, 0);
+        m_allocatedSize = size;
+    }
+
     void ShaderStorageBuffer::Bind(unsigned int bindingPoint) const
     {
         glBindBufferBase(GL_SHADER_STORAGE_BUFFER, bindingPoint, m_ssbo);
```

---

## Step 5: The Culling Shader

The shader has three parts: find the depth range of the tile, build its side planes, test the lights.

**Create `VizEngine/src/resources/shaders/light_culling.shader`:**

```glsl
#shader compute
#version 460 core

// Chapter 46: tile-based light culling for Forward+.
// One work group handles one screen tile, one invocation handles one pixel of it.
// TILE_SIZE must match ForwardPlusRenderPath::TileSize and defaultlit.shader.
#define TILE_SIZE 16
layout(local_size_x = TILE_SIZE, local_size_y = TILE_SIZE) in;

// Same layout as GPUPointLight in LightManager.h
struct PointLight
{
    vec4 Position;   // xyz = world position, w = range
    vec4 Color;
    float Constant;
    float Linear;
    float Quadratic;
    float _pad;
};

layout(std430, binding = 0) readonly buffer LightBuffer
{
    PointLight lights[];
};

// One bit per light. Every tile owns u_WordsPerTile words in each of two lists:
// first the lists for opaque objects of all tiles, then the lists for transparent objects.
layout(std430, binding = 1) writeonly buffer LightTileBuffer
{
    uint tileMasks[];
};

layout(binding = 12) uniform sampler2D u_DepthTexture;

uniform mat4 u_View;
uniform mat4 u_Projection;
uniform mat4 u_InvProjection;
uniform int u_PointLightCount;
uniform int u_WordsPerTile;
uniform int u_TransparentOffset;   // First word of the lists for transparent objects

// Shared by the invocations of one work group. Depth is never negative, and for such floats
// the bit patterns sort like the values, so the integer atomics find the right minimum and maximum
shared uint s_MinDepth;
shared uint s_MaxDepth;

// Positive distance in front of the camera for a depth buffer value
float LinearDepth(float depth)
{
    return u_Projection[3][2] / (depth * 2.0 - 1.0 + u_Projection[2][2]);
}

// View-space point on the far plane behind a pixel corner
vec3 FarPoint(vec2 pixel, vec2 screenSize)
{
    vec4 p = u_InvProjection * vec4(pixel / screenSize * 2.0 - 1.0, 1.0, 1.0);
    return p.xyz / p.w;
}

void main()
{
    ivec2 screenSize = textureSize(u_DepthTexture, 0);
    ivec2 pixel = ivec2(gl_GlobalInvocationID.xy);

    // ------------------------------------------------------------------------
    // 1. Depth range of the tile
    // ------------------------------------------------------------------------
    if (gl_LocalInvocationIndex == 0u)
    {
        s_MinDepth = floatBitsToUint(1.0);
        s_MaxDepth = 0u;
    }
    barrier();

    // The last row and column of tiles can reach past the screen
    if (all(lessThan(pixel, screenSize)))
    {
        float depth = texelFetch(u_DepthTexture, pixel, 0).r;
        // The background needs no light
        if (depth < 1.0)
        {
            atomicMin(s_MinDepth, floatBitsToUint(depth));
            atomicMax(s_MaxDepth, floatBitsToUint(depth));
        }
        else
        {
            // Glass can hang in front of it, though: mark the tile as open to the far plane.
            // 2.0 is larger than any depth
            atomicMax(s_MaxDepth, floatBitsToUint(2.0));
        }
    }
    barrier();

    float minDepth = uintBitsToFloat(s_MinDepth);
    float maxDepth = min(uintBitsToFloat(s_MaxDepth), 1.0);
    bool hasOpaque = minDepth < 1.0;

    float nearZ = LinearDepth(0.0);
    float minZ = LinearDepth(minDepth);
    float maxZ = LinearDepth(maxDepth);

    // ------------------------------------------------------------------------
    // 2. Side planes of the tile. They all pass through the camera, so a normal is enough
    // ------------------------------------------------------------------------
    vec2 tileMin = vec2(gl_WorkGroupID.xy) * float(TILE_SIZE);
    vec2 tileMax = tileMin + float(TILE_SIZE);
    vec2 size = vec2(screenSize);

    vec3 bottomLeft  = FarPoint(tileMin, size);
    vec3 bottomRight = FarPoint(vec2(tileMax.x, tileMin.y), size);
    vec3 topLeft     = FarPoint(vec2(tileMin.x, tileMax.y), size);
    vec3 topRight    = FarPoint(tileMax, size);

    // Normals point into the tile
    vec3 planes[4] = vec3[4](
        normalize(cross(bottomLeft, topLeft)),       // left
        normalize(cross(topRight, bottomRight)),     // right
        normalize(cross(bottomRight, bottomLeft)),   // bottom
        normalize(cross(topLeft, topRight))          // top
    );

    // ------------------------------------------------------------------------
    // 3. Test the lights. One invocation fills whole words, so no two write to the same one
    // ------------------------------------------------------------------------
    int tileIndex = int(gl_WorkGroupID.y * gl_NumWorkGroups.x + gl_WorkGroupID.x);
    int groupSize = TILE_SIZE * TILE_SIZE;

    for (int word = int(gl_LocalInvocationIndex); word < u_WordsPerTile; word += groupSize)
    {
        uint opaqueMask = 0u;
        uint transparentMask = 0u;

        int first = word * 32;
        int last = min(first + 32, u_PointLightCount);
        for (int i = first; i < last; ++i)
        {
            vec3 center = (u_View * vec4(lights[i].Position.xyz, 1.0)).xyz;
            float range = lights[i].Position.w;

            bool inside = true;
            for (int p = 0; p < 4; ++p)
                inside = inside && dot(planes[p], center) >= -range;

            // The camera looks along -Z
            float z = -center.z;
            inside = inside && z - range <= maxZ;
            if (!inside)
                continue;

            uint bit = 1u << uint(i - first);

            // Transparent objects are not in the depth buffer: they can be anywhere from the
            // near plane to the farthest opaque surface
            if (z + range >= nearZ)
                transparentMask |= bit;
            if (hasOpaque && z + range >= minZ)
                opaqueMask |= bit;
        }

        int index = tileIndex * u_WordsPerTile + word;
        tileMasks[index] = opaqueMask;
        tileMasks[u_TransparentOffset + index] = transparentMask;
    }
}
```

**Part 1** uses all 256 invocations. Each reads the depth of one pixel, and `atomicMin` and `atomicMax` combine them. GLSL has these functions for integers only, but the bits of a positive float, read as an integer, sort in the same order as the floats. The first `barrier()` makes sure the start values are set before anyone uses them. The second waits until every pixel has been counted.

**Background pixels** have depth 1. They need no light themselves, so they do not change the minimum. But a glass may float in front of the sky, so they open the tile up to the far plane.

**Part 2** works in view space, where the camera is at the origin. Every side plane of the tile goes through the origin, so a normal describes it completely. `dot(normal, center)` is the distance of the light from the plane. If it is below `-range`, the whole sphere is outside.

**Part 3** splits the lights among the invocations. Invocation 0 tests lights 0 to 31 and writes word 0, invocation 1 tests lights 32 to 63 and writes word 1, and so on. No two invocations write to the same word, so we need no atomics here. It also writes every word in every frame, so nobody has to clear the buffer.

---

## Step 6: Use the Lists in the Lit Shader

The light loop exists twice now, once over the tile and once over all lights. We move its body into a function, `ShadePointLight()`. In the function, only the range check and the fade are new.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 // ============================================================================
 struct PointLight
 {
-    vec4 Position;   // xyz = world position, w unused
+    vec4 Position;   // xyz = world position, w = range (Chapter 46)
     vec4 Color;      // xyz = diffuse radiance, w unused
     float Constant;
     float Linear;
...
 };
 uniform int u_PointLightCount;

+// ============================================================================
+// Light tiles — Chapter 46: Forward+.
+// light_culling.shader writes one bit per light for every screen tile.
+// ============================================================================
+#define TILE_SIZE 16   // Must match ForwardPlusRenderPath::TileSize
+
+layout(std430, binding = 1) readonly buffer LightTileBuffer
+{
+    uint tileMasks[];
+};
+uniform bool u_UseLightTiles;     // false = plain forward, loop over all lights
+uniform int u_TileCountX;
+uniform int u_WordsPerTile;       // 32 lights per word
+uniform int u_TileListOffset;     // First word of the opaque or the transparent lists
+uniform bool u_ShowLightHeatmap;  // Show the number of lights per tile
+
 // ============================================================================
 // Directional Light (optional, for unified lighting with existing scene)
 // ============================================================================
...
     return mix(irrColor, fallbackColor, blendFactor);
 }

+// ============================================================================
+// Point Light Contribution
+// Chapter 44: reads from the SSBO. Chapter 46: a function, since two loops call it
+// ============================================================================
+vec3 ShadePointLight(int i, vec3 N, vec3 V, vec3 albedo, float metallic, float roughness, vec3 F0)
+{
+    // Light direction and distance
+    vec3 lightPos = lights[i].Position.xyz;
+    float dist = length(lightPos - v_WorldPos);
+    float range = lights[i].Position.w;
+    if (dist >= range)
+        return vec3(0.0);
+
+    vec3 L = normalize(lightPos - v_WorldPos);
+    vec3 H = normalize(V + L);  // Halfway vector
+
+    // Attenuation — tri-factor model (Chapter 44) replaces inverse-square.
+    // 1 / (Kc + Kl*d + Kq*d²) gives artist-controllable falloff.
+    float attenuation = 1.0 / (lights[i].Constant
+                              + lights[i].Linear    * dist
+                              + lights[i].Quadratic * dist * dist);
+
+    // Chapter 46: the tri-factor model never reaches zero. Fade it out smoothly up to the range,
+    // so a tile that leaves the light out looks the same as one that includes it
+    float fade = 1.0 - pow(dist / range, 4.0);
+    attenuation *= fade * fade;
+    vec3 radiance = lights[i].Color.xyz * attenuation;
+
+    // ====================================================================
+    // Cook-Torrance BRDF
+    // ====================================================================
+
+    // D: Normal Distribution Function (microfacet alignment)
+    float D = DistributionGGX(N, H, roughness);
+
+    // F: Fresnel (angle-dependent reflectivity)
+    float cosTheta = max(dot(H, V), 0.0);
+    vec3 F = FresnelSchlick(cosTheta, F0);
+
+    // G: Geometry (self-shadowing/masking)
+    float G = GeometrySmith(N, V, L, roughness);
+
+    // Specular BRDF: (D * F * G) / (4 * NdotV * NdotL)
+    vec3 numerator = D * F * G;
+    float NdotV = max(dot(N, V), 0.0);
+    float NdotL = max(dot(N, L), 0.0);
+    float denominator = 4.0 * NdotV * NdotL + 0.0001;  // Avoid divide by zero
+    vec3 specular = numerator / denominator;
+
+    // ====================================================================
+    // Diffuse Component (Lambertian)
+    // ====================================================================
+
+    // kS = Fresnel (specular contribution)
+    // kD = 1 - kS (diffuse contribution, energy conservation)
+    vec3 kS = F;
+    vec3 kD = vec3(1.0) - kS;
+
+    // Metals have no diffuse (all energy goes to specular)
+    kD *= (1.0 - metallic);
+
+    // Lambertian diffuse: albedo / π
+    vec3 diffuse = kD * albedo / PI;
+
+    // ====================================================================
+    // Combine and Accumulate
+    // ====================================================================
+    return (diffuse + specular) * radiance * NdotL;
+}
+
 // ============================================================================
 // Main Fragment Shader
 // ============================================================================
...
     // Accumulate radiance from all lights
     vec3 Lo = vec3(0.0);
     
-    for (int i = 0; i < u_PointLightCount; ++i)
+    // Chapter 46: with Forward+ only the lights of our tile, otherwise all of them
+    int tileLightCount = 0;
+    if (u_UseLightTiles)
     {
-        // ====================================================================
-        // Per-Light Calculations (Chapter 44: reads from SSBO, not uniform array)
-        // ====================================================================
-
-        // Light direction and distance
-        vec3 lightPos = lights[i].Position.xyz;
-        vec3 L = normalize(lightPos - v_WorldPos);
-        vec3 H = normalize(V + L);  // Halfway vector
-        float dist = length(lightPos - v_WorldPos);
-
-        // Attenuation — tri-factor model (Chapter 44) replaces inverse-square.
-        // 1 / (Kc + Kl*d + Kq*d²) gives artist-controllable falloff.
-        float attenuation = 1.0 / (lights[i].Constant
-                                  + lights[i].Linear    * dist
-                                  + lights[i].Quadratic * dist * dist);
-        vec3 radiance = lights[i].Color.xyz * attenuation;
-        
-        // ====================================================================
-        // Cook-Torrance BRDF
-        // ====================================================================
-        
-        // D: Normal Distribution Function (microfacet alignment)
-        float D = DistributionGGX(N, H, roughness);
-        
-        // F: Fresnel (angle-dependent reflectivity)
-        float cosTheta = max(dot(H, V), 0.0);
-        vec3 F = FresnelSchlick(cosTheta, F0);
-        
-        // G: Geometry (self-shadowing/masking)
-        float G = GeometrySmith(N, V, L, roughness);
-        
-        // Specular BRDF: (D * F * G) / (4 * NdotV * NdotL)
-        vec3 numerator = D * F * G;
-        float NdotV = max(dot(N, V), 0.0);
-        float NdotL = max(dot(N, L), 0.0);
-        float denominator = 4.0 * NdotV * NdotL + 0.0001;  // Avoid divide by zero
-        vec3 specular = numerator / denominator;
-        
-        // ====================================================================
-        // Diffuse Component (Lambertian)
-        // ====================================================================
-        
-        // kS = Fresnel (specular contribution)
-        // kD = 1 - kS (diffuse contribution, energy conservation)
-        vec3 kS = F;
-        vec3 kD = vec3(1.0) - kS;
-        
-        // Metals have no diffuse (all energy goes to specular)
-        kD *= (1.0 - metallic);
-        
-        // Lambertian diffuse: albedo / π
-        vec3 diffuse = kD * albedo / PI;
-        
-        // ====================================================================
-        // Combine and Accumulate
-        // ====================================================================
-        Lo += (diffuse + specular) * radiance * NdotL;
+        ivec2 tile = ivec2(gl_FragCoord.xy) / TILE_SIZE;
+        int firstWord = u_TileListOffset + (tile.y * u_TileCountX + tile.x) * u_WordsPerTile;
+
+        for (int word = 0; word < u_WordsPerTile; ++word)
+        {
+            uint mask = tileMasks[firstWord + word];
+            tileLightCount += bitCount(mask);
+
+            // Visit the set bits from low to high, clearing each one
+            while (mask != 0u)
+            {
+                int i = word * 32 + findLSB(mask);
+                mask &= mask - 1u;
+                Lo += ShadePointLight(i, N, V, albedo, metallic, roughness, F0);
+            }
+        }
     }
-    
+    else
+    {
+        for (int i = 0; i < u_PointLightCount; ++i)
+            Lo += ShadePointLight(i, N, V, albedo, metallic, roughness, F0);
+    }
+
     // ========================================================================
     // Directional Light Contribution (if enabled)
     // ========================================================================
...
     }
     
     // Emissive light needs no light source, so neither shadows nor occlusion reduce it
     vec3 color = ambient + Lo + emissive;
+
+    // Chapter 46: blue = 1 light, green = 16, red = 32 or more, black = none
+    if (u_UseLightTiles && u_ShowLightHeatmap)
+    {
+        float t = clamp(float(tileLightCount) / 32.0, 0.0, 1.0);
+        vec3 heat = t < 0.5 ? mix(vec3(0.0, 0.0, 1.0), vec3(0.0, 1.0, 0.0), t * 2.0)
+                            : mix(vec3(0.0, 1.0, 0.0), vec3(1.0, 0.0, 0.0), t * 2.0 - 1.0);
+        color = tileLightCount > 0 ? heat : vec3(0.0);
+    }
     
     // ========================================================================
     // Output HDR Color (Chapter 39: Tone mapping moved to separate pass)
```

The inner loop visits only the bits that are set:

- `findLSB(mask)` returns the position of the lowest set bit, which is the number of the next light in this word.
- `mask &= mask - 1u` clears that bit. For example, `1100 & 1011 = 1000`.

The lights come in the same order as in the plain loop. Adding floats in a different order can change the last digits, so this is what makes the two paths match exactly.

`u_UseLightTiles` is `false` unless somebody sets it, so the forward path needs no change.

> [!NOTE]
> `instanced.shader` does not change either. It has used only the directional light since Chapter 35, so there are no point lights to cull.

---

## Step 7: Two Paths Behind One Interface

Until now there was one render path, so nobody had to ask which one is active. With a second one, three questions come up:

- **Which one is it?** `SceneRenderer` and the UI need a name for the choice that the compiler can check: the enum `RenderPathType`.
- **Does it need the prepass?** The culling uses the depth of the scene before the main pass. For Forward+ the prepass is not a switch anymore, it has to run. `NeedsDepthPrepass()` lets the path say so.
- **Does it have something to show?** Forward+ has tiles that we want to look at. `OnImGuiDebug()` is the place for that. It does nothing unless a path overrides it.

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 		bool Valid = false;
 	};

+	/**
+	 * Render path type enumeration for runtime switching.
+	 */
+	enum class RenderPathType
+	{
+		Forward,
+		ForwardPlus
+	};
+
 	/**
 	 * All data needed by a render path to execute its main pass.
```

**Update `VizEngine/src/VizEngine/Renderer/RenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/RenderPath.h
 // Chapter 43: Abstract base class for rendering strategies.
+// Chapter 46: A type for each path, the request for a prepass, and a debug UI.

 #pragma once

...
 		 * Execute the main rendering pass (opaque objects).
 		 * For Forward: renders all opaque objects with full lighting.
+		 * For Forward+: dispatches light culling, then renders with per-tile lights.
 		 * @param data All data needed for rendering (scene, camera, lights, etc.)
 		 */
...
 		virtual void ExecuteTransparent(const RenderPassData& data) = 0;

+		/**
+		 * Whether this path requires a depth/normal prepass.
+		 * Forward: false (it works without one)
+		 * Forward+: true (always, for tile-based light culling)
+		 */
+		virtual bool NeedsDepthPrepass() const = 0;
+
 		/**
 		 * Handle framebuffer resize.
...
 		virtual void OnResize(int width, int height) = 0;

+		/**
+		 * Render path-specific debug UI (e.g., a tile heatmap).
+		 */
+		virtual void OnImGuiDebug() {}
+
 		/**
 		 * Get a human-readable name for this path (for UI display and logging).
 		 */
 		virtual const char* GetName() const = 0;

 		/**
 		 * Check if the path is properly initialized and ready for rendering.
```

The forward path answers the two questions that have no default:

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 		void ExecuteTransparent(const RenderPassData& data) override;
+		bool NeedsDepthPrepass() const override { return false; }
 		void OnResize(int width, int height) override;
 		const char* GetName() const override { return "Forward"; }

 	private:
```

---

## Step 8: ForwardPlusRenderPath

The class inherits from `ForwardRenderPath` and calls it for the drawing. It only adds the culling before.

**Create `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h
// Chapter 46: Forward rendering with tile-based light culling in a compute shader.

#pragma once

#include "ForwardRenderPath.h"
#include <memory>

namespace VizEngine
{
	class ShaderStorageBuffer;

	/**
	 * Forward+ rendering path.
	 *
	 * A compute shader splits the screen into tiles and finds the point lights that reach each one.
	 * The lit shader then loops over the lights of its tile instead of all lights.
	 * Everything else is the forward path, and the image is the same.
	 *
	 * Without a depth prepass there is nothing to cull against, and the path shades like Forward.
	 */
	class VizEngine_API ForwardPlusRenderPath : public ForwardRenderPath
	{
	public:
		// Tile edge in pixels. Must match TILE_SIZE in light_culling.shader and defaultlit.shader
		static constexpr int TileSize = 16;

		ForwardPlusRenderPath();
		~ForwardPlusRenderPath() override;

		void OnAttach(int width, int height) override;
		void OnDetach() override;
		void Execute(const RenderPassData& data) override;
		void ExecuteTransparent(const RenderPassData& data) override;
		bool NeedsDepthPrepass() const override { return true; }
		void OnResize(int width, int height) override;
		void OnImGuiDebug() override;
		const char* GetName() const override { return "Forward+"; }

	private:
		/**
		 * Fill the light list of every tile.
		 * @return False when there is no prepass depth to cull against
		 */
		bool CullLights(const RenderPassData& data);

		std::unique_ptr<Shader> m_CullingShader;
		std::unique_ptr<ShaderStorageBuffer> m_TileBuffer;

		int m_Width = 0;
		int m_Height = 0;
		int m_TileCountX = 0;
		int m_WordsPerTile = 0;       // 32 lights per word
		int m_TransparentOffset = 0;  // First word of the lists for transparent objects
		bool m_LightsCulled = false;  // This frame
		bool m_ShowHeatmap = false;   // Color each pixel by the number of lights in its tile
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.cpp

#include "ForwardPlusRenderPath.h"
#include "LightManager.h"
#include "PBRMaterial.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/ShaderStorageBuffer.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Log.h"

#include "imgui.h"
#include <glad/glad.h>
#include <algorithm>
#include <exception>

namespace VizEngine
{
	// Binding 0 holds the lights (Chapter 44)
	static constexpr unsigned int kTileBufferBinding = 1;

	ForwardPlusRenderPath::ForwardPlusRenderPath() = default;
	ForwardPlusRenderPath::~ForwardPlusRenderPath() = default;

	void ForwardPlusRenderPath::OnAttach(int width, int height)
	{
		m_Width = width;
		m_Height = height;

		try
		{
			m_CullingShader = std::make_unique<Shader>("resources/shaders/light_culling.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("ForwardPlusRenderPath: Failed to load culling shader: {}", e.what());
			m_IsValid = false;
			return;
		}

		m_TileBuffer = std::make_unique<ShaderStorageBuffer>();
		m_IsValid = true;
		VP_CORE_INFO("ForwardPlusRenderPath attached");
	}

	void ForwardPlusRenderPath::OnDetach()
	{
		m_CullingShader.reset();
		m_TileBuffer.reset();
		m_IsValid = false;
		VP_CORE_INFO("ForwardPlusRenderPath detached");
	}

	void ForwardPlusRenderPath::OnResize(int width, int height)
	{
		// The tile buffer follows in the next CullLights()
		m_Width = width;
		m_Height = height;
	}

	void ForwardPlusRenderPath::Execute(const RenderPassData& data)
	{
		if (!data.CameraPtr || !data.RendererPtr || !data.Material) return;

		m_LightsCulled = CullLights(data);

		auto shader = data.Material->GetShader();
		shader->Bind();
		shader->SetBool("u_UseLightTiles", m_LightsCulled);
		if (m_LightsCulled)
		{
			m_TileBuffer->Bind(kTileBufferBinding);
			shader->SetInt("u_TileCountX", m_TileCountX);
			shader->SetInt("u_WordsPerTile", m_WordsPerTile);
			shader->SetInt("u_TileListOffset", 0);
			shader->SetBool("u_ShowLightHeatmap", m_ShowHeatmap);
		}

		ForwardRenderPath::Execute(data);
	}

	void ForwardPlusRenderPath::ExecuteTransparent(const RenderPassData& data)
	{
		if (!m_LightsCulled)
		{
			ForwardRenderPath::ExecuteTransparent(data);
			return;
		}

		auto shader = data.Material->GetShader();
		shader->Bind();
		shader->SetInt("u_TileListOffset", m_TransparentOffset);

		ForwardRenderPath::ExecuteTransparent(data);

		// The material is shared. Whoever draws with it next (another path, an offscreen view)
		// has other tiles or none, so leave the shader in its plain forward state
		shader->Bind();
		shader->SetBool("u_UseLightTiles", false);
		shader->SetBool("u_ShowLightHeatmap", false);
		m_LightsCulled = false;
	}

	bool ForwardPlusRenderPath::CullLights(const RenderPassData& data)
	{
		if (!data.Lights || !data.Prepass || !data.Prepass->Valid) return false;

		const int lightCount = data.Lights->GetPointLightCount();
		const int tileCountY = (m_Height + TileSize - 1) / TileSize;
		m_TileCountX = (m_Width + TileSize - 1) / TileSize;
		m_WordsPerTile = std::max((lightCount + 31) / 32, 1);
		m_TransparentOffset = m_TileCountX * tileCountY * m_WordsPerTile;

		// Two lists per tile: opaque and transparent
		m_TileBuffer->Reserve(static_cast<size_t>(m_TransparentOffset) * 2 * sizeof(unsigned int));

		const glm::mat4& projection = data.CameraPtr->GetProjectionMatrix();

		m_CullingShader->Bind();
		m_CullingShader->SetMatrix4fv("u_View", data.CameraPtr->GetViewMatrix());
		m_CullingShader->SetMatrix4fv("u_Projection", projection);
		m_CullingShader->SetMatrix4fv("u_InvProjection", glm::inverse(projection));
		m_CullingShader->SetInt("u_PointLightCount", lightCount);
		m_CullingShader->SetInt("u_WordsPerTile", m_WordsPerTile);
		m_CullingShader->SetInt("u_TransparentOffset", m_TransparentOffset);

		// The lights are still bound to binding 0 by SceneRenderer
		m_TileBuffer->Bind(kTileBufferBinding);
		data.Prepass->DepthTexture->Bind(TextureSlots::Custom0);

		data.RendererPtr->Dispatch(*m_CullingShader, m_TileCountX, tileCountY, 1);

		// The fragment shader must not read the lists before the compute shader has written them
		data.RendererPtr->IssueMemoryBarrier(GL_SHADER_STORAGE_BARRIER_BIT);

		// This depth texture is attached to the framebuffer of the main pass, so take it off the texture unit
		data.Prepass->DepthTexture->Unbind();
		return true;
	}

	void ForwardPlusRenderPath::OnImGuiDebug()
	{
		ImGui::Begin("Forward+");
		ImGui::Text("Tiles: %d x %d", m_TileCountX, (m_Height + TileSize - 1) / TileSize);
		ImGui::Text("Tile lists: %.1f KB", m_TransparentOffset * 2 * sizeof(unsigned int) / 1024.0f);
		ImGui::Checkbox("Light Heatmap", &m_ShowHeatmap);
		if (m_ShowHeatmap)
			ImGui::Text("Blue: 1 light, green: 16, red: 32 or more");
		ImGui::End();
	}
}
```

Follow one frame through the class:

1. `NeedsDepthPrepass()` returns `true`, so `SceneRenderer` runs the prepass from Chapter 45 first.
2. `Execute()` runs the compute shader and tells the lit shader to use the opaque lists. Then the forward path draws as always.
3. `ExecuteTransparent()` switches to the second set of lists. The offset is all it takes.
4. At the end it sets `u_UseLightTiles` back to `false`. The F2 preview of our Sandbox draws with the same shader from another framebuffer size. With the lists still on, it would read the lights of the wrong tiles.

Two more details:

- **The size is rounded up.** `(width + 15) / 16` gives the last, incomplete column its own tile. Without it, the right and top edges would have no list.
- **The depth texture is unbound after the dispatch.** It is also the depth attachment of the main pass. Chapter 45 warned about sampling a texture you are drawing to.

If there is no prepass, because its shaders failed to load, `CullLights()` returns `false` and the path shades like Forward. The image is right, just not faster.

---

## Step 9: Wire SceneRenderer

`SceneRenderer` creates one path in its constructor and keeps it. Now it has to exchange it while the program runs.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 44: Light ownership moved to LightManager (SSBO-backed, no fixed light cap).
 // Chapter 45: Optional depth/normal prepass before the main render path.
+// Chapter 46: The render path can be changed while the program runs.

 #pragma once

...
 	 * SceneRenderer orchestrates the full rendering pipeline:
 	 *   1. Shadow pass (shared)
-	 *   2. Depth/normal prepass (when the application asks for it)
-	 *   3. Main render path
+	 *   2. Depth/normal prepass (when the path or the application asks for it)
+	 *   3. Main render path (Forward / Forward+)
 	 *   4. Skybox
 	 *   5. Transparent objects
...
 		void Render(Scene& scene, Camera& camera, Renderer& renderer);

+		/**
+		 * Switch the active rendering path at runtime.
+		 */
+		void SetRenderPath(RenderPathType type);
+		RenderPathType GetRenderPathType() const { return m_CurrentPathType; }
 		const char* GetRenderPathName() const;

 		/**
 		 * Handle window resize.
 		 */
 		void OnResize(int width, int height);

+		/**
+		 * Render path-specific debug UI.
+		 */
+		void OnImGuiDebug();
+
 		// =====================================================================
 		// External resource setters (called by SandboxApp during OnCreate)
...
-		// Depth/normal prepass (Chapter 45)
+		// Depth/normal prepass (Chapter 45). It always runs for a path that needs it;
+		// this switch turns it on for the other paths too
 		void SetEnableDepthPrepass(bool enable) { m_EnableDepthPrepass = enable; }
...
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;

+		RenderPathType m_CurrentPathType = RenderPathType::Forward;
+
 		// HDR framebuffer (shared across all paths)
 		std::shared_ptr<Framebuffer> m_HDRFramebuffer;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "SceneRenderer.h"
 #include "RenderPath.h"
 #include "ForwardRenderPath.h"
+#include "ForwardPlusRenderPath.h"
 #include "ShadowPass.h"
 #include "DepthNormalPrepass.h"
 #include "PostProcessPipeline.h"
...
 		PrepassOutput prepassOutput;
-		if (pathReady && m_EnableDepthPrepass
+		if (pathReady && (m_EnableDepthPrepass || m_ActivePath->NeedsDepthPrepass())
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
...
+	void SceneRenderer::SetRenderPath(RenderPathType type)
+	{
+		if (m_CurrentPathType == type && m_ActivePath)
+			return;
+
+		if (m_ActivePath)
+			m_ActivePath->OnDetach();
+
+		switch (type)
+		{
+		case RenderPathType::Forward:
+			m_ActivePath = std::make_unique<ForwardRenderPath>();
+			break;
+		case RenderPathType::ForwardPlus:
+			m_ActivePath = std::make_unique<ForwardPlusRenderPath>();
+			break;
+		}
+
+		m_ActivePath->OnAttach(m_Width, m_Height);
+
+		// A path whose shaders failed to load would draw nothing (Chapter 46)
+		if (!m_ActivePath->IsValid() && type != RenderPathType::Forward)
+		{
+			VP_CORE_WARN("{} is not available, falling back to Forward", m_ActivePath->GetName());
+			m_ActivePath = std::make_unique<ForwardRenderPath>();
+			m_ActivePath->OnAttach(m_Width, m_Height);
+			type = RenderPathType::Forward;
+		}
+
+		m_CurrentPathType = type;
+		VP_CORE_INFO("Render path switched to: {}", m_ActivePath->GetName());
+	}
+
 	const char* SceneRenderer::GetRenderPathName() const
 	{
...
+	void SceneRenderer::OnImGuiDebug()
+	{
+		if (m_ActivePath)
+			m_ActivePath->OnImGuiDebug();
+	}
+
 	void SceneRenderer::SetIBLMaps(std::shared_ptr<Texture> irradiance,
```

`SetRenderPath()` is all that a switch takes, because a path keeps nothing that the rest of the frame needs. The old one frees its resources, the new one creates its own, and the next frame uses it.

The new path is the first one that can fail to start: its shader may be missing or may not compile. `SceneRenderer` skips a path that is not valid, which would leave only the sky on the screen. So we check after `OnAttach()` and go back to Forward.

---

## Step 10: Try It in SandboxApp

Four lights are not enough to see a difference. We add up to 1024 small ones, spread over the ground, and a panel to switch the path.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/PostProcessPipeline.h>
 #include <VizEngine/Renderer/ShadowPass.h>
 #include <VizEngine/Renderer/DepthNormalPrepass.h>
+#include <VizEngine/Renderer/RenderPath.h>

 #include <algorithm>
 #include <chrono>
+#include <cmath>
...
 			m_SceneRenderer->SetDirectionalLight(m_Light);
 		}
 		uiManager.Separator();
-		uiManager.Text("Point Lights (4x)");
+		uiManager.Text("Point Lights (4x + %d small)", m_SmallLightCount);

 		auto rebuildPointLights = [&]()
 		{
...
 				pl.Diffuse  = m_PBRLightColors[i];
 				m_SceneRenderer->AddPointLight(pl);
 			}
+
+			// Chapter 46: many small lights spread over the ground in a spiral
+			for (int i = 0; i < m_SmallLightCount; ++i)
+			{
+				const float t = (i + 0.5f) / static_cast<float>(m_SmallLightCount);
+				const float angle = i * 2.39996f;  // Golden angle: even spacing
+				const float radius = 12.0f * std::sqrt(t);
+
+				VizEngine::PointLight pl;
+				pl.Position = glm::vec3(radius * std::cos(angle), -0.5f, radius * std::sin(angle));
+				pl.Diffuse  = 2.0f * (0.5f + 0.5f * glm::cos(glm::vec3(0.0f, 2.1f, 4.2f) + i * 1.7f));
+				pl.Range    = m_SmallLightRange;
+				m_SceneRenderer->AddPointLight(pl);
+			}
 		};

 		if (uiManager.SliderFloat("Intensity", &m_PBRLightIntensity, 0.0f, 100.0f))
...
 				m_PBRLightColors[i] = m_PBRLightColor * m_PBRLightIntensity;
 			rebuildPointLights();
 		}
+
+		bool smallLightsChanged = uiManager.SliderInt("Small Lights", &m_SmallLightCount, 0, 1024);
+		smallLightsChanged |= uiManager.SliderFloat("Small Light Range", &m_SmallLightRange, 0.5f, 10.0f);
+		if (smallLightsChanged)
+			rebuildPointLights();
 		uiManager.EndWindow();

 		// =========================================================================
...
 				m_SceneRenderer->SetEnableDepthPrepass(enablePrepass);

 			auto* prepass = m_SceneRenderer->GetDepthPrepass();
-			if (enablePrepass && prepass && prepass->IsValid())
+			const bool pathNeedsPrepass = m_SceneRenderer->GetRenderPathType() == VizEngine::RenderPathType::ForwardPlus;
+			if (pathNeedsPrepass)
+				uiManager.Text("Always on: Forward+ needs it");
+			if ((enablePrepass || pathNeedsPrepass) && prepass && prepass->IsValid())
 			{
 				auto normals = prepass->GetNormalTexture();
 				float aspect = static_cast<float>(normals->GetWidth()) / static_cast<float>(normals->GetHeight());
...
 			uiManager.EndWindow();
 		}
+
+		// =========================================================================
+		// Render Path Panel (Chapter 46)
+		// =========================================================================
+		if (m_SceneRenderer)
+		{
+			uiManager.StartWindow("Render Path");
+			const char* const paths[] = { "Forward", "Forward+" };
+			int path = static_cast<int>(m_SceneRenderer->GetRenderPathType());
+			if (uiManager.Combo("Path", &path, paths, 2))
+				m_SceneRenderer->SetRenderPath(static_cast<VizEngine::RenderPathType>(path));
+			uiManager.EndWindow();
+
+			m_SceneRenderer->OnImGuiDebug();
+		}
 	}

 	// Copies a preset of the factory into the surface of an object (Chapter 42)
...
 		glm::vec3(3.0f), glm::vec3(3.0f), glm::vec3(3.0f), glm::vec3(3.0f)
 	};
 	float m_PBRLightIntensity = 3.0f;
+	int m_SmallLightCount = 0;         // Chapter 46: stress test for Forward+
+	float m_SmallLightRange = 2.5f;
 	glm::vec3 m_PBRLightColor = glm::vec3(1.0f);

 	// Directional light: m_Light.Diffuse = color * intensity
```

The small lights set `Range` themselves. This is the normal way to use many lights: a short range means few tiles, and few tiles mean less work.

---

## Step 11: Update Build Files

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/DepthNormalPrepass.cpp
     src/VizEngine/Renderer/PostProcessPipeline.cpp
     src/VizEngine/Renderer/ForwardRenderPath.cpp
+    src/VizEngine/Renderer/ForwardPlusRenderPath.cpp
     src/VizEngine/Renderer/SceneRenderer.cpp
     src/VizEngine/Renderer/LightManager.cpp
...
     src/VizEngine/Renderer/DepthNormalPrepass.h
     src/VizEngine/Renderer/PostProcessPipeline.h
     src/VizEngine/Renderer/ForwardRenderPath.h
+    src/VizEngine/Renderer/ForwardPlusRenderPath.h
     src/VizEngine/Renderer/SceneRenderer.h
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

1. **Set Small Lights to 300** in the **Lighting** panel. Colored spots cover the ground.
2. **Switch Path to Forward+** in the **Render Path** panel. The image does not change. That is the goal. The display on the Water Bottle glows as before: both paths use the same shader, and emissive light does not depend on the light lists.
3. **Turn on Light Heatmap** in the **Forward+** panel. You see the tiles, colored by their number of lights. Objects have a red outline: those are the tiles with a long depth range from the Background section.
4. **Raise Small Light Range.** The heatmap turns red. When every light reaches every tile, there is nothing left to cull.
5. **Lower the alpha of an object.** It is still lit correctly, by the second set of lists.
6. **Resize the window.** No dark tiles appear at the right or top edge.

| 300 small lights | Light Heatmap |
|---|---|
| ![Many small colored lights on the marble ground, with a row of colored dots reflected in the gold sphere](../images/46-small-lights.png) | ![The same view as square tiles in green, yellow and orange, with red lines around the objects](../images/46-heatmap.png) |

Both pictures use Forward+ and the same camera. **Sun Intensity** is 0 in the left one, so that the small lights are easy to see. In the heatmap, most tiles are between green and red, which means 16 to 32 of the 304 lights. Each fragment skips all the others. The red lines follow the outlines of the objects.

If you compare with the plain forward path pixel by pixel, turn on **Enable Depth Prepass** for it. Otherwise you see the few pixels with equal depth that Chapter 45 explained.

### Is it faster?

With many lights, yes. We measured the GPU time of a whole frame at 1920x1080 on an NVIDIA RTX 5080, from the start position of the camera:

| Point lights | Forward | Forward+ |
|---|---|---|
| 4 | 0.27 ms | 0.33 ms |
| 304 | 1.05 ms | 0.46 ms |
| 1028 | 3.09 ms | 0.81 ms |

The GPU had other work between the measured frames, because an idle GPU lowers its clock.

With four lights, the prepass and the culling cost more than they save. Your numbers will differ, but the pattern should be the same: Forward grows with the number of lights in the scene, Forward+ mostly with the number of lights *per tile*.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Flickering tiles | The main pass reads the lists too early | Call `IssueMemoryBarrier()` after the dispatch |
| Squares with hard edges in the light | The light does not fade to zero at its range | Multiply by the fade in `ShadePointLight()` |
| Lights in the wrong place, in a grid pattern | `TILE_SIZE` differs between the files | Keep both shaders and `TileSize` in C++ equal |
| Glass is darker than with Forward | It uses the lists for opaque objects | Set `u_TileListOffset` before the transparent pass |
| Dark strip at the right or top edge | The number of tiles was rounded down | Round up |
| No tile has any lights | The side planes point outward | Check the order in `cross()` |

---

## Milestone

**Chapter 46 Complete — Forward+ Rendering**

At this point, your engine has:

**Compute shaders**, with `#shader compute`, `Dispatch()` and memory barriers.

**Lights with a range**, which fade to exactly zero.

**ForwardPlusRenderPath**, which culls the lights for each tile and shows the same image as Forward.

**Two render paths**, which you can switch while the program runs with `SetRenderPath()`.

---

## What's Next

Forward+ reduces the lights per fragment, but it still draws the scene twice: once for depth, once for color.

**Chapter 47: Deferred Rendering** draws it once. The geometry pass stores the material of every pixel in several textures, the **G-buffer**, and the lighting happens afterwards in screen space. It will need the range from this chapter too.

> **Next:** [Chapter 47: Deferred Rendering](47_DeferredRendering.md)

> **Previous:** [Chapter 45: Depth & Normal Prepass](45_DepthNormalPrepass.md)

> **Index:** [Table of Contents](INDEX.md)
