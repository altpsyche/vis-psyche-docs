\newpage

# Chapter 42b: glTF Material Maps

Bind a glTF material's normal, metallic-roughness and occlusion maps per object, and decode color textures from sRGB before lighting.

---

## Introduction

In **Chapter 42**, `PBRMaterial` gained setters for every map in the metallic-roughness workflow:

```cpp
void SetNormalTexture(std::shared_ptr<Texture> texture);
void SetMetallicRoughnessTexture(std::shared_ptr<Texture> texture);
void SetAOTexture(std::shared_ptr<Texture> texture);
```

Nothing calls the last two yet. The render loop passes only the albedo texture and the normal map, and `defaultlit.shader` has no samplers for the other two maps.

The duck hides this, because its material has one texture and a metallic factor of 0. Most glTF models are not like that. The Khronos **Flight Helmet** stores all its detail in textures and sets no scalar factors. glTF's default for both `metallicFactor` and `roughnessFactor` is **1.0**, because the maps are expected to scale them down. Our loader reads the roughness factor but not the metallic one, so every part is drawn as fully rough and non-metallic, even the metal ones.

There is a second problem in the albedo path. Color textures are stored gamma-encoded, we light with the encoded values, and the tone mapping pass from **Chapter 39** encodes the result again. Every textured surface comes out pale.

| Problem | Consequence |
|---------|-------------|
| **Maps not loaded or bound** | Textured metal, leather and rubber all look the same |
| **Shader ignores two maps** | `PBRMaterial` can set `u_UseMetallicRoughnessTexture` and `u_UseAOTexture`, but the shader has no such uniforms |
| **Albedo lit in gamma space** | Textured objects look washed out |

---

## What We're Building

| File | Change |
|------|--------|
| **Material.h / Model.cpp** | Load the metallic factor, the metallic-roughness and occlusion maps, and the remaining glTF properties |
| **SceneObject.h** | Two more optional texture pointers |
| **defaultlit.shader** | Sample the maps, decode albedo from sRGB |
| **SandboxApp.cpp** | Copy the maps from the glTF material, set or clear them per object |

No new classes. This chapter connects parts that already exist.

---

## Background: How glTF Packs Its Maps

glTF puts several values in one texture. Each channel **multiplies** the matching scalar factor:

| Map | Channel | Multiplies | Color space |
|-----|---------|------------|-------------|
| Base color | RGB | `u_Albedo` | sRGB |
| Metallic-roughness | G | `u_Roughness` | Linear |
| Metallic-roughness | B | `u_Metallic` | Linear |
| Occlusion | R | `u_AO` | Linear |
| Normal | RGB | Replaces the vertex normal | Linear |

Occlusion uses R, and metallic-roughness uses G and B, so one image can hold all three. The Flight Helmet does this: its `OcclusionRoughMetal` images are referenced as both maps. The texture cache from **Chapter 20** means each one is still uploaded only once.

> [!NOTE]
> Only base color is a color. The other maps hold numbers, so they must never be gamma-decoded.

---

## Step 1: Load the Maps

**Chapter 20** loads the base color and roughness, and **Chapter 34** added the normal map. Metallic, metallic-roughness and occlusion are still missing. A glTF material also has an emissive color, an alpha mode and a double-sided flag. We read these too, so that the struct describes the whole material. The renderer does not use them yet.

**Update `VizEngine/src/VizEngine/Core/Material.h`:**

```diff
 namespace VizEngine
 {
+    class Shader;
+
     struct VizEngine_API Material
     {
         std::string Name = "Unnamed";

+        // PBR base properties
         glm::vec4 BaseColor = glm::vec4(1.0f);  // RGBA albedo tint
         float     Metallic = 0.0f;               // 0 = dielectric, 1 = metal
         float     Roughness = 0.5f;              // 0 = smooth/mirror, 1 = rough/matte
+        float     AO = 1.0f;                     // Ambient occlusion (1.0 = no occlusion)

-        std::shared_ptr<Texture> BaseColorTexture = nullptr;  // nullptr = use solid color
-        std::shared_ptr<Texture> NormalTexture = nullptr;     // Chapter 34: Normal Mapping
+        // Textures (nullptr if not present)
+        std::shared_ptr<Texture> BaseColorTexture = nullptr;
+        std::shared_ptr<Texture> MetallicRoughnessTexture = nullptr;  // G=roughness, B=metallic
+        std::shared_ptr<Texture> NormalTexture = nullptr;
+        std::shared_ptr<Texture> OcclusionTexture = nullptr;          // R=occlusion
+        std::shared_ptr<Texture> EmissiveTexture = nullptr;
+
+        // Emissive
+        glm::vec3 EmissiveFactor = glm::vec3(0.0f);
+
+        // Alpha mode
+        enum class AlphaMode { Opaque, Mask, Blend };
+        AlphaMode Alpha = AlphaMode::Opaque;
+        float     AlphaCutoff = 0.5f;
+
+        // Double-sided rendering
+        bool DoubleSided = false;

         Material() = default;
...
         Material(const glm::vec4& baseColor, float metallic, float roughness)
             : BaseColor(baseColor), Metallic(metallic), Roughness(roughness) {}
+
+        // Upload the scalar values to a PBR shader
+        void Bind(Shader& shader) const;
+
+        // Helper methods
+        bool HasBaseColorTexture() const { return BaseColorTexture != nullptr; }
+        bool HasMetallicRoughnessTexture() const { return MetallicRoughnessTexture != nullptr; }
+        bool HasNormalTexture() const { return NormalTexture != nullptr; }
+        bool HasOcclusionTexture() const { return OcclusionTexture != nullptr; }
+        bool HasEmissiveTexture() const { return EmissiveTexture != nullptr; }
+        bool HasAnyTexture() const
+        {
+            return HasBaseColorTexture() || HasMetallicRoughnessTexture() ||
+                   HasNormalTexture() || HasOcclusionTexture() || HasEmissiveTexture();
+        }
     };
```

`Bind()` uploads the plain numbers without a `PBRMaterial`. This is handy for a small tool or a test. The shader type is only declared in the header, so the function goes into its own file:

**Create `VizEngine/src/VizEngine/Core/Material.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Material.cpp

#include "VizEngine/Core/Material.h"
#include "VizEngine/OpenGL/Shader.h"

namespace VizEngine
{
    void Material::Bind(Shader& shader) const
    {
        // Upload PBR material uniforms to shader
        shader.SetVec3("u_Albedo", glm::vec3(BaseColor));
        shader.SetFloat("u_Metallic", Metallic);
        shader.SetFloat("u_Roughness", Roughness);
        shader.SetFloat("u_AO", AO);
    }
}
```

In the `VIZENGINE_SOURCES` section (Core subsection), add:

```cmake
    src/VizEngine/Core/Material.cpp
```

Now the loader. In `LoadMaterials()`, read the metallic factor next to the roughness factor. Then load the two maps next to the base color and normal textures, and read the other properties:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
             );

-            // glTF roughnessFactor maps directly to our u_Roughness uniform.
-            // The shader converts roughness → shininess internally.
+            // glTF factors map directly to our u_Metallic and u_Roughness uniforms.
+            material.Metallic = static_cast<float>(pbr.metallicFactor);
             material.Roughness = static_cast<float>(pbr.roughnessFactor);
...
                 material.BaseColorTexture = LoadTexture(gltfModel, pbr.baseColorTexture.index);

+            // Metallic-roughness texture
+            if (pbr.metallicRoughnessTexture.index >= 0)
+                material.MetallicRoughnessTexture = LoadTexture(gltfModel, pbr.metallicRoughnessTexture.index);
+
             // Normal texture
             if (gltfMat.normalTexture.index >= 0)
                 material.NormalTexture = LoadTexture(gltfModel, gltfMat.normalTexture.index);
+
+            // Occlusion texture
+            if (gltfMat.occlusionTexture.index >= 0)
+                material.OcclusionTexture = LoadTexture(gltfModel, gltfMat.occlusionTexture.index);
+
+            // Emissive texture and color
+            if (gltfMat.emissiveTexture.index >= 0)
+                material.EmissiveTexture = LoadTexture(gltfModel, gltfMat.emissiveTexture.index);
+            material.EmissiveFactor = glm::vec3(
+                static_cast<float>(gltfMat.emissiveFactor[0]),
+                static_cast<float>(gltfMat.emissiveFactor[1]),
+                static_cast<float>(gltfMat.emissiveFactor[2])
+            );
+
+            // Alpha mode
+            if (gltfMat.alphaMode == "MASK")
+            {
+                material.Alpha = Material::AlphaMode::Mask;
+                material.AlphaCutoff = static_cast<float>(gltfMat.alphaCutoff);
+            }
+            else if (gltfMat.alphaMode == "BLEND")
+            {
+                material.Alpha = Material::AlphaMode::Blend;
+            }
+
+            material.DoubleSided = gltfMat.doubleSided;

             m_Model->m_Materials.push_back(std::move(material));
```

Metallic-roughness belongs to the `pbrMetallicRoughness` block (`pbr`). The other maps sit on the material itself (`gltfMat`).

Finally, two small accessors on `Model`. They let you find out which meshes share a material:

**Update `VizEngine/src/VizEngine/Core/Model.h`:**

```diff
         // Materials
         const std::vector<Material>& GetMaterials() const { return m_Materials; }
+        size_t GetMaterialCount() const { return m_Materials.size(); }
+        size_t GetMaterialIndexForMesh(size_t meshIndex) const;
         const Material& GetMaterialForMesh(size_t meshIndex) const;
```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
     Material Model::s_DefaultMaterial = Material(glm::vec4(0.8f, 0.8f, 0.8f, 1.0f));

+    size_t Model::GetMaterialIndexForMesh(size_t meshIndex) const
+    {
+        if (meshIndex < m_MeshMaterialIndices.size())
+            return m_MeshMaterialIndices[meshIndex];
+        return 0;
+    }
+
     const Material& Model::GetMaterialForMesh(size_t meshIndex) const
     {
-        if (meshIndex < m_MeshMaterialIndices.size())
-        {
-            size_t matIdx = m_MeshMaterialIndices[meshIndex];
-            if (matIdx < m_Materials.size())
-                return m_Materials[matIdx];
-        }
+        size_t matIdx = GetMaterialIndexForMesh(meshIndex);
+        if (matIdx < m_Materials.size())
+            return m_Materials[matIdx];
         return s_DefaultMaterial;
     }
```

---

## Step 2: Extend SceneObject

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
         std::shared_ptr<Texture> NormalTexturePtr;  // Optional normal map (Chapter 34)

+        // glTF material maps: each one left null falls back to the scalar value above
+        std::shared_ptr<Texture> MetallicRoughnessTexturePtr;
+        std::shared_ptr<Texture> OcclusionTexturePtr;
+
         // Optional reference to a material of its own (Chapter 42)
         std::shared_ptr<RenderMaterial> MaterialRef;
```

Both default to null, so existing objects do not change.

---

## Step 3: Update the Shader

All edits are in the fragment shader of `defaultlit.shader`.

### Declare the new samplers

Add these below the normal map uniforms. The names match what `PBRMaterial` already sets, and the numbers match `TextureSlots`:

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 uniform bool u_UseNormalMap;
+
+// glTF material maps: roughness in G and metalness in B scale u_Roughness and u_Metallic, occlusion in R scales u_AO
+layout(binding = 2) uniform sampler2D u_MetallicRoughnessTexture;
+uniform bool u_UseMetallicRoughnessTexture;
+layout(binding = 3) uniform sampler2D u_AOTexture;
+uniform bool u_UseAOTexture;
```

### Decode albedo from sRGB

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
         vec4 texColor = texture(u_AlbedoTexture, v_TexCoords);
-        albedo = texColor.rgb * u_Albedo;  // Multiply texture with tint color
+        // sRGB decode: colour textures are stored gamma-encoded and uploaded as GL_RGBA8, and the tone-mapping pass gamma-encodes again
+        albedo = pow(texColor.rgb, vec3(2.2)) * u_Albedo;
     }
```

`u_Albedo` is already linear, so only the texture sample is decoded. A stored value of 0.5 becomes about 0.22, which is the light the artist meant.

> [!NOTE]
> **Why not a `GL_SRGB8_ALPHA8` texture?** The GPU would then decode for us, and would filter in linear space, which is more accurate. It would also need a color space flag on every `Texture` constructor and in `LoadTexture()`, which serves both color and data maps. The `pow` is one line. The filtering difference shows mostly on high-contrast textures seen from far away.

### Read the maps into local variables

Add this after the albedo block and before `F0`:

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
+    // Metallic-roughness: glTF packs roughness in G and metalness in B, each a multiplier on the scalar factor
+    float metallic = u_Metallic;
+    float roughness = u_Roughness;
+    if (u_UseMetallicRoughnessTexture)
+    {
+        vec3 mr = texture(u_MetallicRoughnessTexture, v_TexCoords).rgb;
+        roughness = max(roughness * mr.g, 0.05);  // Same floor as PBRMaterial::SetRoughness, GGX divides by zero at 0
+        metallic *= mr.b;
+    }
+    float ao = u_AO;
+    if (u_UseAOTexture)
+        ao *= texture(u_AOTexture, v_TexCoords).r;
+
     // Calculate F0 (base reflectivity)
```

`PBRMaterial::SetRoughness()` clamps the scalar to 0.05, but a black texel can take the product back to 0. `DistributionGGX` then divides 0 by 0 where N and H line up, and one NaN pixel spreads through the bloom blur. That is why the floor is applied again here.

### Use the locals everywhere

From here to the end of `main()`, replace the uniforms:

| Replace | With | Where |
|---------|------|-------|
| `u_Metallic` | `metallic` | `F0` mix, `kD` in both light blocks, `kD_IBL`, `metallicFactor` |
| `u_Roughness` | `roughness` | `DistributionGGX` and `GeometrySmith` in both light blocks, `FresnelSchlickRoughness`, prefilter mip level, BRDF LUT lookup, `metallicFactor` |
| `u_AO` | `ao` | Both ambient branches |

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
     vec3 F0 = vec3(0.04);
-    F0 = mix(F0, albedo, u_Metallic);
+    F0 = mix(F0, albedo, metallic);
...
         // D: Normal Distribution Function (microfacet alignment)
-        float D = DistributionGGX(N, H, u_Roughness);
+        float D = DistributionGGX(N, H, roughness);
...
         // G: Geometry (self-shadowing/masking)
-        float G = GeometrySmith(N, V, L, u_Roughness);
+        float G = GeometrySmith(N, V, L, roughness);
...
         // Metals have no diffuse (all energy goes to specular)
-        kD *= (1.0 - u_Metallic);
+        kD *= (1.0 - metallic);
...
         // Cook-Torrance BRDF (same as point lights)
-        float D = DistributionGGX(N, H, u_Roughness);
+        float D = DistributionGGX(N, H, roughness);
         float cosTheta = max(dot(H, V), 0.0);
         vec3 F = FresnelSchlick(cosTheta, F0);
-        float G = GeometrySmith(N, V, L, u_Roughness);
+        float G = GeometrySmith(N, V, L, roughness);
...
         vec3 kS = F;
-        vec3 kD = (vec3(1.0) - kS) * (1.0 - u_Metallic);
+        vec3 kD = (vec3(1.0) - kS) * (1.0 - metallic);
         vec3 diffuse = kD * albedo / PI;
...
         // Use Fresnel with roughness for IBL to account for surface roughness
-        vec3 kS_IBL = FresnelSchlickRoughness(max(dot(N, V), 0.0), F0, u_Roughness);
-        vec3 kD_IBL = (vec3(1.0) - kS_IBL) * (1.0 - u_Metallic);
+        vec3 kS_IBL = FresnelSchlickRoughness(max(dot(N, V), 0.0), F0, roughness);
+        vec3 kD_IBL = (vec3(1.0) - kS_IBL) * (1.0 - metallic);
...
         // Sample pre-filtered environment
-        float mipLevel = u_Roughness * u_MaxReflectionLOD;
+        float mipLevel = roughness * u_MaxReflectionLOD;
         vec3 prefilteredColor = SampleEnvironmentWithFallback(u_PrefilteredMap, R, mipLevel);
...
         // Look up BRDF integration
-        vec2 envBRDF = texture(u_BRDF_LUT, vec2(max(dot(N, V), 0.0), u_Roughness)).rg;
+        vec2 envBRDF = texture(u_BRDF_LUT, vec2(max(dot(N, V), 0.0), roughness)).rg;
...
         // This prevents pure black even when environment and BRDF combine to near-zero
-        float metallicFactor = u_Metallic * (1.0 - u_Roughness);  // Strongest for shiny metals
+        float metallicFactor = metallic * (1.0 - roughness);  // Strongest for shiny metals
         vec3 minReflection = u_LowerHemisphereColor * F0 * metallicFactor * u_LowerHemisphereIntensity;
...
         // ----- Combine -----
-        ambient = (kD_IBL * diffuseIBL + specularIBL) * u_AO * u_IBLIntensity;
+        ambient = (kD_IBL * diffuseIBL + specularIBL) * ao * u_IBLIntensity;
     }
...
         // Fallback to simple ambient (Chapter 37 style)
-        ambient = vec3(0.03) * albedo * u_AO;
+        ambient = vec3(0.03) * albedo * ao;
     }
```

> [!WARNING]
> Search the rest of `main()` for `u_Metallic`, `u_Roughness` and `u_AO` when you finish. A missed one compiles without an error, and part of the lighting then ignores the map.

Occlusion only affects ambient light. Direct light is already handled by the shadow map.

---

## Step 4: Bind the Maps per Object

`RenderSingleObject()` already sets or clears the albedo texture and the normal map for each object. Add the two new maps:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_PBRMaterial->SetAlbedoTexture(obj.TexturePtr);
 		m_PBRMaterial->SetNormalTexture(m_EnableNormalMaps ? obj.NormalTexturePtr : nullptr);
+		m_PBRMaterial->SetMetallicRoughnessTexture(obj.MetallicRoughnessTexturePtr);
+		m_PBRMaterial->SetAOTexture(obj.OcclusionTexturePtr);

 		// Bind shader and textures, upload all parameters
```

There is no `if` around these calls. The setters accept null and turn the matching `u_Use...` flag off.

> [!IMPORTANT]
> One `PBRMaterial` draws every object, so its state carries over. If you only set a map when the object has one, the next object without a map keeps the previous one. Every pass that draws single objects goes through `RenderSingleObject()`, so this one place is enough.

---

## Step 5: Copy the Maps from the Model

The duck setup in `OnCreate()` copies the values of the loaded material. Add the missing ones:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 					duckObj.TexturePtr = material.BaseColorTexture;
 				}
+				duckObj.Metallic = material.Metallic;
 				duckObj.NormalTexturePtr = material.NormalTexture;
+				duckObj.MetallicRoughnessTexturePtr = material.MetallicRoughnessTexture;
+				duckObj.OcclusionTexturePtr = material.OcclusionTexture;
 			}
 		}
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

---

## Testing

### The duck

The duck has no extra maps and a metallic factor of 0. Its shape and highlights should not change. Its yellow should be deeper, because the albedo is now decoded.

### The Flight Helmet

The duck cannot show the maps, so load a model that uses them. The Flight Helmet is in the [glTF sample repository](https://github.com/KhronosGroup/glTF-Sample-Assets) from **Chapter 18**. If you downloaded only the duck there, copy the folder `Models/FlightHelmet/glTF` to `VizEngine/assets/gltf-samples/Models/FlightHelmet/glTF` in your project. This test is optional. The build copies only the duck, so add this command to the `SandboxResources` target in `Sandbox/CMakeLists.txt`, above the `VERBATIM` line:

```cmake
    COMMAND ${CMAKE_COMMAND} -E copy_directory
        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/FlightHelmet/glTF"
        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/FlightHelmet/glTF"
```

Then add it to the scene in `OnCreate()`, after the duck:

```cpp
auto helmet = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/FlightHelmet/glTF/FlightHelmet.gltf");
if (helmet)
{
    for (size_t i = 0; i < helmet->GetMeshCount(); i++)
    {
        auto& obj = m_Scene.Add(helmet->GetMeshes()[i], "Helmet");
        obj.ObjectTransform.Position = glm::vec3(0.0f, 0.0f, -4.0f);
        obj.ObjectTransform.Scale = glm::vec3(8.0f);

        const auto& material = helmet->GetMaterialForMesh(i);
        obj.Color = material.BaseColor;
        obj.Roughness = material.Roughness;
        obj.Metallic = material.Metallic;
        obj.TexturePtr = material.BaseColorTexture;
        obj.NormalTexturePtr = material.NormalTexture;
        obj.MetallicRoughnessTexturePtr = material.MetallicRoughnessTexture;
        obj.OcclusionTexturePtr = material.OcclusionTexture;
    }
}
```

Leather should look matte with visible grain, and the metal parts should reflect the environment. To see what each map adds, pass `nullptr` to one setter at a time.

### Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Everything looks like rough metal** | Metallic-roughness map not bound, so the 1.0 defaults apply | Check Step 1 loads it and Step 5 copies it |
| **Plain objects show another object's detail** | A map was set but not cleared | Call all three setters for every object |
| **Lighting looks wrong on bumpy areas** | Normal map was gamma-decoded | Decode the albedo sample only |
| **Colors still pale** | `pow` missing from the albedo sample | Check the sRGB step |
| **Black squares that flicker with bloom on** | Roughness reached 0 | Keep the `max(..., 0.05)` floor |

### Limits

- glTF's `normalTexture.scale` and `occlusionTexture.strength` are not read. Both are treated as 1.0.
- Emissive maps are not sampled by the shader yet.

---

## Milestone

**Chapter 42b Complete: glTF Material Maps**

At this point, your engine has:

- **All four main glTF maps** loaded, stored per object and bound through `PBRMaterial`
- **Per-pixel metalness, roughness and occlusion**, each scaling its scalar factor
- **Correct color handling**: albedo decoded to linear, data maps left alone

---

## What's Next

In **Chapter 43: Scene Renderer Architecture**, we'll move the render loop out of SandboxApp and into a composable SceneRenderer with swappable render paths. The map bindings from this chapter move with it.

> **Next:** [Chapter 43: Scene Renderer Architecture](43_SceneRendererArchitecture.md)

> **Previous:** [Chapter 42: Material System](42_MaterialSystem.md)

> **Index:** [Table of Contents](INDEX.md)
