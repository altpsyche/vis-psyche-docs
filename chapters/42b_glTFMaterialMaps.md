\newpage

# Chapter 42b: glTF Material Maps

Bind a glTF material's normal, metallic-roughness, occlusion and emissive maps per object, and decode color textures from sRGB.

---

## Introduction

In **Chapter 42**, `PBRMaterial` gained setters for every map in the metallic-roughness workflow:

```cpp
void SetNormalTexture(std::shared_ptr<Texture> texture);
void SetMetallicRoughnessTexture(std::shared_ptr<Texture> texture);
void SetAOTexture(std::shared_ptr<Texture> texture);
void SetEmissiveTexture(std::shared_ptr<Texture> texture);
```

Nothing calls the last three yet. The render loop passes only the albedo texture and the normal map, and `defaultlit.shader` has no samplers for the other three maps.

The duck hides this, because its material has one texture and a metallic factor of 0. Most glTF models are not like that. The Khronos **Water Bottle** stores all its detail in textures and sets neither a metallic nor a roughness factor. glTF's default for both `metallicFactor` and `roughnessFactor` is **1.0**, because the maps are expected to scale them down. Our loader reads the roughness factor but not the metallic one, so the whole bottle would be drawn as fully rough and non-metallic, even its metal parts.

There is a second problem in the albedo path. Color textures are stored gamma-encoded, we light with the encoded values, and the tone mapping pass from **Chapter 39** encodes the result again. Every textured surface comes out pale.

| Problem | Consequence |
|---------|-------------|
| **Maps not loaded or bound** | Textured metal, plastic and rubber all look the same, and nothing glows |
| **Shader ignores three maps** | `PBRMaterial` can set `u_UseMetallicRoughnessTexture`, `u_UseAOTexture` and `u_UseEmissiveTexture`, but the shader has no such uniforms |
| **Albedo lit in gamma space** | Textured objects look washed out |

---

## What We're Building

| File | Change |
|------|--------|
| **Material.h / Model.cpp** | Load the metallic factor, the three missing maps, and the remaining glTF properties |
| **SceneObject.h** | Three more optional texture pointers and an emissive factor |
| **PBRMaterial** | A setter for the emissive factor |
| **defaultlit.shader** | Sample the maps, decode colors from sRGB, add emissive light |
| **SandboxApp.cpp** | Copy the maps from the glTF material, set or clear them per object, add a water bottle to the scene |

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
| Emissive | RGB | `u_EmissiveFactor` | sRGB |
| Normal | RGB | Replaces the vertex normal | Linear |

Occlusion uses R, and metallic-roughness uses G and B, so one image can hold all three. The Water Bottle does this: both maps refer to the same image. The texture cache from **Chapter 20** means it is still uploaded only once.

> [!NOTE]
> Base color and emissive are colors. The other maps hold numbers, so they must never be gamma-decoded.

### Emissive light

An emissive surface gives off light itself, like a display or a warning lamp. It needs no light source and has no BRDF. The shader adds `map * factor` to the finished lighting, so neither shadows nor occlusion make it darker.

The factor is a linear color without an upper limit. With a factor above 1, the surface becomes brighter than white, and the bloom from **Chapter 40** makes it glow. It does not light the objects around it. That would need a real light in the same place.

---

## Step 1: Load the Maps

**Chapter 20** loads the base color and roughness, and **Chapter 34** added the normal map. Metallic, metallic-roughness, occlusion and emissive are still missing. A glTF material also has an alpha mode and a double-sided flag. We read these too, so that the struct describes the whole material. The renderer does not use them yet.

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

`Bind()` uploads the plain numbers without a `PBRMaterial`. This is handy for a small tool or a test. Nothing in this book calls it. It does not touch the textures or the `u_Use...` flags, so set these yourself. The shader type is only declared in the header, so the function goes into its own file:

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
        shader.SetVec3("u_EmissiveFactor", EmissiveFactor);
    }
}
```

In the `VIZENGINE_SOURCES` section (Core subsection), add:

```cmake
    src/VizEngine/Core/Material.cpp
```

Now the loader. In `LoadMaterials()`, read the metallic factor next to the roughness factor. Then load the three maps next to the base color and normal textures, and read the other properties:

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
+        return SIZE_MAX;  // No material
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

## Step 2: Extend SceneObject and PBRMaterial

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
         std::shared_ptr<Texture> NormalTexturePtr;  // Optional normal map (Chapter 34)

+        // glTF material maps: each one left null falls back to the scalar value above
+        std::shared_ptr<Texture> MetallicRoughnessTexturePtr;
+        std::shared_ptr<Texture> OcclusionTexturePtr;
+
+        // Light the surface gives off itself: factor * map. No upper limit, black = none
+        std::shared_ptr<Texture> EmissiveTexturePtr;
+        glm::vec3 EmissiveFactor = glm::vec3(0.0f);
+
         // Optional reference to a material of its own (Chapter 42)
         std::shared_ptr<RenderMaterial> MaterialRef;
```

The textures default to null and the emissive factor to black, so existing objects do not change.

`PBRMaterial` can already set the emissive map, but not the factor. Add a setter for it:

**Update `VizEngine/src/VizEngine/Renderer/PBRMaterial.h`:**

```diff
         void SetAlpha(float alpha);
         float GetAlpha() const;

+        // Light the surface gives off itself, in linear color. No upper limit, black = none
+        void SetEmissiveFactor(const glm::vec3& factor);
+        glm::vec3 GetEmissiveFactor() const;
+
         // =====================================================================
         // Texture Maps
...
         float m_Alpha = 1.0f;
+        glm::vec3 m_EmissiveFactor = glm::vec3(0.0f);

         bool m_UseIBL = false;
```

**Update `VizEngine/src/VizEngine/Renderer/PBRMaterial.cpp`:**

```diff
         SetFloat("u_Alpha", m_Alpha);
+        SetVec3("u_EmissiveFactor", m_EmissiveFactor);
         SetBool("u_UseIBL", false);
...
     float PBRMaterial::GetAlpha() const
     {
         return m_Alpha;
     }

+    void PBRMaterial::SetEmissiveFactor(const glm::vec3& factor)
+    {
+        m_EmissiveFactor = glm::max(factor, glm::vec3(0.0f));
+        SetVec3("u_EmissiveFactor", m_EmissiveFactor);
+    }
+
+    glm::vec3 PBRMaterial::GetEmissiveFactor() const
+    {
+        return m_EmissiveFactor;
+    }
+
     // =========================================================================
     // Texture Maps (using TextureSlots constants from Commons.h)
```

Metallic and roughness are clamped to 1. The emissive factor only has a lower limit, because a surface cannot give off negative light.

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
+
+// Emissive: light the surface gives off itself
+layout(binding = 4) uniform sampler2D u_EmissiveTexture;
+uniform bool u_UseEmissiveTexture;
+uniform vec3 u_EmissiveFactor;   // Linear, can be brighter than 1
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
+    // Emissive: the map is a color, so it is decoded like the albedo. The factor is linear already
+    vec3 emissive = u_EmissiveFactor;
+    if (u_UseEmissiveTexture)
+        emissive *= pow(texture(u_EmissiveTexture, v_TexCoords).rgb, vec3(2.2));
+
     // Calculate F0 (base reflectivity)
```

`PBRMaterial::SetRoughness()` clamps the scalar to 0.05, but a black texel can take the product back to 0. `DistributionGGX` then divides 0 by 0 where N and H line up, and one NaN pixel spreads through the bloom blur. That is why the floor is applied again here.

An object without an emissive map glows evenly in the color of its factor. This is what glTF asks for: a missing texture counts as white.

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

### Add the emissive light

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
-    vec3 color = ambient + Lo;
+    // Emissive light needs no light source, so neither shadows nor occlusion reduce it
+    vec3 color = ambient + Lo + emissive;
```

---

## Step 4: Bind the Maps per Object

`RenderSingleObject()` already sets or clears the albedo texture and the normal map for each object. Add the three new maps and the emissive factor:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_PBRMaterial->SetAlbedoTexture(obj.TexturePtr);
 		m_PBRMaterial->SetNormalTexture(m_EnableNormalMaps ? obj.NormalTexturePtr : nullptr);
+		m_PBRMaterial->SetMetallicRoughnessTexture(obj.MetallicRoughnessTexturePtr);
+		m_PBRMaterial->SetAOTexture(obj.OcclusionTexturePtr);
+		m_PBRMaterial->SetEmissiveTexture(obj.EmissiveTexturePtr);
+		m_PBRMaterial->SetEmissiveFactor(obj.EmissiveFactor);

 		// Bind shader and textures, upload all parameters
```

There is no `if` around these calls. The setters accept null and turn the matching `u_Use...` flag off.

> [!IMPORTANT]
> One `PBRMaterial` draws every object, so its state carries over. If you only set a map when the object has one, the next object without a map keeps the previous one. Every pass that draws single objects goes through `RenderSingleObject()`, also the offscreen preview (F2), so this one place is enough. Instanced objects use `instanced.shader`, which has no emissive light.

---

## Step 5: Copy the Maps from the Model

The Sandbox copies glTF materials field by field, once for the startup duck and once for the **Add Duck** button. The button has fallen behind: it copies only color, roughness and texture. With the new fields, and a second model in the next step, we need one function that copies everything.

It goes next to the other helpers, and the three `m_Duck...` values become one `Material`:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			{
 				m_DuckMesh = duckModel->GetMeshes()[0];
-				const auto& material = duckModel->GetMaterialForMesh(0);
-				m_DuckColor = material.BaseColor;
-				m_DuckRoughness = material.Roughness;
-				if (material.BaseColorTexture)
-				{
-					m_DuckTexture = material.BaseColorTexture;
-				}
+				m_DuckMaterial = duckModel->GetMaterialForMesh(0);
 			}
...
 				// Copy material properties from glTF
-				const auto& material = duckModel->GetMaterialForMesh(i);
-				duckObj.Color = material.BaseColor;
-				duckObj.Roughness = material.Roughness;
-				if (material.BaseColorTexture)
-				{
-					duckObj.TexturePtr = material.BaseColorTexture;
-				}
-				duckObj.NormalTexturePtr = material.NormalTexture;
+				ApplyMaterial(duckObj, duckModel->GetMaterialForMesh(i));
 			}
 		}
...
-				newObj.Color = m_DuckColor;
-				newObj.Roughness = m_DuckRoughness;
-				newObj.TexturePtr = m_DuckTexture;
+				ApplyMaterial(newObj, m_DuckMaterial);
 			}
 		}
...
 	// =========================================================================
 	// Helpers
 	// =========================================================================
+	// Copy everything a glTF material holds to an object
+	static void ApplyMaterial(VizEngine::SceneObject& obj, const VizEngine::Material& material)
+	{
+		obj.Color = material.BaseColor;
+		obj.Roughness = material.Roughness;
+		obj.Metallic = material.Metallic;
+		obj.TexturePtr = material.BaseColorTexture;
+		obj.NormalTexturePtr = material.NormalTexture;
+		obj.MetallicRoughnessTexturePtr = material.MetallicRoughnessTexture;
+		obj.OcclusionTexturePtr = material.OcclusionTexture;
+		obj.EmissiveTexturePtr = material.EmissiveTexture;
+		obj.EmissiveFactor = material.EmissiveFactor;
+	}
+
 	// Set all uniforms of the lit shader that are the same for every object
 	void SetupDefaultLitShader()
...
 	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
-	std::shared_ptr<VizEngine::Texture> m_DuckTexture;
-	glm::vec4 m_DuckColor = glm::vec4(1.0f);
-	float m_DuckRoughness = 0.5f;
+	VizEngine::Material m_DuckMaterial;
```

The emissive factor also gets a control in the **Scene Objects** panel:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			uiManager.SliderFloat("Metallic", &obj.Metallic, 0.0f, 1.0f);
+			uiManager.DragFloat3("Emissive", &obj.EmissiveFactor.x, 0.05f, 0.0f, 100.0f);
```

It is a drag control and not a color picker, because the values may go above 1. The end at 100 is only there to stop the mouse.

---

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

The largest change comes from decoding the color textures:

| Before (Chapter 42) | After this step |
|---|---|
| ![The scene with pale colors: a light wicker cube, a nearly white floor and a duck with a pale orange beak](../images/42b-srgb-before.png) | ![The same view with deep colors: a dark brown wicker cube, a yellow duck with an orange beak, and clear veins in the marble](../images/42b-srgb-after.png) |

The pale look that started in Chapter 37 is gone. The camera and the light are the same in both pictures.

---

## Step 6: Complete the Texture Sets

Our marble, damask, wicker and gold have a third file each, with roughness in G and metalness in B. The red channel is free, so many artists store the occlusion there. Then one file serves as metallic-roughness map and as occlusion map. It is called an **ORM map**. Download the four files:

```bash
# Windows (PowerShell)
curl.exe -L --create-dirs -o "VizEngine/assets/gltf-samples/Models/#1" "https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/{AlphaBlendModeTest/glTF/MatBed_occlusionRoughnessMetallic.jpg,ChairDamaskPurplegold/glTF/chair_damask_roughmetal.jpg,ClearcoatWicker/glTF/wicker_occlusion-rough-metal.png,IridescentDishWithOlives/glTF/goldleaf_orm.png}"

# Linux
curl -L --create-dirs -o "VizEngine/assets/gltf-samples/Models/#1" "https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/{AlphaBlendModeTest/glTF/MatBed_occlusionRoughnessMetallic.jpg,ChairDamaskPurplegold/glTF/chair_damask_roughmetal.jpg,ClearcoatWicker/glTF/wicker_occlusion-rough-metal.png,IridescentDishWithOlives/glTF/goldleaf_orm.png}"
```

A set is a material like the ones from a glTF file. So one function loads a set into a `Material`, and `ApplyMaterial()` copies it to an object:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Load Texture Sets
 		// =========================================================================
-		m_Marble.BaseColorTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/AlphaBlendModeTest/glTF/MatBed_baseColor.jpg");
-		m_Damask.BaseColorTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg");
-		m_Wicker.BaseColorTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");
-		m_Gold.BaseColorTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_col.png");
-
-		m_Marble.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/AlphaBlendModeTest/glTF/MatBed_normal.jpg");
-		m_Damask.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/ChairDamaskPurplegold/glTF/chair_damask_normal.jpg");
-		m_Wicker.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_normal.png");
-		m_Gold.NormalTexture = std::make_shared<VizEngine::Texture>("assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_nrm.png");
+		// The maps of a set belong together: every bump is where its color is.
+		// The last file of a set holds roughness in G, metalness in B and, for some sets, occlusion in R
+		m_Marble = LoadTextureSet("AlphaBlendModeTest/glTF/MatBed_baseColor.jpg",
+			"AlphaBlendModeTest/glTF/MatBed_normal.jpg",
+			"AlphaBlendModeTest/glTF/MatBed_occlusionRoughnessMetallic.jpg");
+		m_Damask = LoadTextureSet("ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg",
+			"ChairDamaskPurplegold/glTF/chair_damask_normal.jpg",
+			"ChairDamaskPurplegold/glTF/chair_damask_roughmetal.jpg");
+		m_Damask.OcclusionTexture = nullptr;  // The red channel of this file is empty
+		m_Wicker = LoadTextureSet("ClearcoatWicker/glTF/wicker_basecolor.png",
+			"ClearcoatWicker/glTF/wicker_normal.png",
+			"ClearcoatWicker/glTF/wicker_occlusion-rough-metal.png");
+		m_Gold = LoadTextureSet("IridescentDishWithOlives/glTF/goldleaf_col.png",
+			"IridescentDishWithOlives/glTF/goldleaf_nrm.png",
+			"IridescentDishWithOlives/glTF/goldleaf_orm.png");
+		m_Gold.OcclusionTexture = nullptr;  // Holds the shadows of the olives in that model

 		// =========================================================================
...
-		ground.TexturePtr = m_Marble.BaseColorTexture;
-		ground.NormalTexturePtr = m_Marble.NormalTexture;
+		ApplyMaterial(ground, m_Marble);

 		// Add a pyramid
...
-		pyramid.TexturePtr = m_Damask.BaseColorTexture;
-		pyramid.NormalTexturePtr = m_Damask.NormalTexture;
+		ApplyMaterial(pyramid, m_Damask);

 		// Add a cube
...
-		cube.TexturePtr = m_Wicker.BaseColorTexture;
-		cube.NormalTexturePtr = m_Wicker.NormalTexture;
+		ApplyMaterial(cube, m_Wicker);

 		// =========================================================================
...
-		sphere.TexturePtr = m_Gold.BaseColorTexture;
-		sphere.NormalTexturePtr = m_Gold.NormalTexture;
+		ApplyMaterial(sphere, m_Gold);

 		// Add a transparent glass pane
...
-			newObj.TexturePtr = m_Damask.BaseColorTexture;
-			newObj.NormalTexturePtr = m_Damask.NormalTexture;
+			ApplyMaterial(newObj, m_Damask);
...
-			newObj.TexturePtr = m_Wicker.BaseColorTexture;
-			newObj.NormalTexturePtr = m_Wicker.NormalTexture;
+			ApplyMaterial(newObj, m_Wicker);
...
 	// =========================================================================
 	// Helpers
 	// =========================================================================
+	// Load a set of maps from the glTF sample models
+	static VizEngine::Material LoadTextureSet(const std::string& color, const std::string& normal, const std::string& orm)
+	{
+		const std::string folder = "assets/gltf-samples/Models/";
+
+		VizEngine::Material material;
+		material.BaseColorTexture = std::make_shared<VizEngine::Texture>(folder + color);
+		material.NormalTexture = std::make_shared<VizEngine::Texture>(folder + normal);
+		material.MetallicRoughnessTexture = std::make_shared<VizEngine::Texture>(folder + orm);
+		material.OcclusionTexture = material.MetallicRoughnessTexture;
+
+		// The maps scale these factors, so 1 keeps the values of the maps
+		material.Roughness = 1.0f;
+		material.Metallic = 1.0f;
+		return material;
+	}
+
 	// Copy everything a glTF material holds to an object
```

Now the gold sphere is metal and reflects the sky. Until this step it was only yellow. The copper pattern on the pyramid is metal too, and the black cloth around it is not. One map decides this for each pixel.

| Before this step | After this step |
|---|---|
| ![A dull yellow ball next to the black pyramid with its copper pattern](../images/42b-sets-without-orm.png) | ![The same view: the ball is now shiny gold and reflects the sky, and the pyramid looks almost the same](../images/42b-sets-with-orm.png) |

The color textures are the same in both pictures. The sphere shows the largest change. On the pyramid the change is small in this light.

Two sets get no occlusion map. In the file of the damask, the red channel is empty. Read as occlusion, 0 means that no ambient light arrives, and the pyramid would be black in the shadow.

The gold comes from a model of a dish with olives. Its occlusion map holds the dark spots where the olives touch the dish. They make no sense on a sphere, so we leave this map out. Occlusion maps are often made for one model, while the other maps of a set can go anywhere.

---

## Step 7: Add the Water Bottle

Our texture sets have no emissive map. The Water Bottle from the [glTF sample repository](https://github.com/KhronosGroup/glTF-Sample-Assets) uses all five. It is one file of 9 MB with one mesh, and it is in the public domain (CC0).

If you added the whole sample repository as a submodule in **Chapter 11**, you already have it. Otherwise download it, from the folder of your project:

```bash
# Windows (PowerShell)
curl.exe -L --create-dirs -o VizEngine/assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/WaterBottle/glTF-Binary/WaterBottle.glb

# Linux
curl -L --create-dirs -o VizEngine/assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/WaterBottle/glTF-Binary/WaterBottle.glb
```

The build must copy it too:

**Update `Sandbox/CMakeLists.txt`:**

```diff
     COMMAND ${CMAKE_COMMAND} -E make_directory "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/Duck/glTF-Binary"
     COMMAND ${CMAKE_COMMAND} -E copy
         "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb"
         "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/Duck/glTF-Binary/"
+    COMMAND ${CMAKE_COMMAND} -E make_directory "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/WaterBottle/glTF-Binary"
+    COMMAND ${CMAKE_COMMAND} -E copy
+        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb"
+        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/WaterBottle/glTF-Binary/"
     VERBATIM
 )
```

Then put it in front of the cube:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		{
 			VP_ERROR("Failed to load Duck model!");
 		}

+		// Add a water bottle, which uses every glTF material map
+		auto bottleModel = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb");
+		if (bottleModel && bottleModel->GetMeshCount() > 0)
+		{
+			auto& bottle = m_Scene.Add(bottleModel->GetMeshes()[0], "Water Bottle");
+			bottle.ObjectTransform.Position = glm::vec3(1.5f, 0.042f, -5.0f);
+			bottle.ObjectTransform.Scale = glm::vec3(8.0f);
+			bottle.ObjectTransform.Rotation.y = glm::radians(-80.0f);  // Logo and display towards the camera
+			ApplyMaterial(bottle, bottleModel->GetMaterialForMesh(0));
+		}
+		else
+		{
+			VP_ERROR("Failed to load Water Bottle model!");
+		}
+
 		// Add a sphere
```

The model has the size of a real bottle, 0.26 units, so we scale it up. Its origin is in the middle, and half of its scaled height is 1.042. This is why it stands on the ground at y = -1 when its own y is 0.042.

The file also has a node that turns the bottle by 180 degrees. Our loader ignores nodes, so we choose the rotation here.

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

The duck has no extra maps and a metallic factor of 0. Its shape and highlights should not change. Its yellow is deeper, because the albedo is now decoded. The pictures after Step 5 show the difference.

### The Water Bottle

It stands on the ground in front of the cube, and turns like the other objects. The brass-colored body reflects the environment. The red cap and the black sleeve do not, because the map says they are not metal.

![Water bottle with a brass-colored metal body, a red cap, a red mountain logo and a black sleeve with windows](../images/42b-bottle.png)

This is the bottle with all five maps. Rotation is off, and the logo faces the camera.

The emissive map is almost completely black. The only bright part is a small display below the large logo. Set **Rotation Speed** to 0 while the logo faces you, and fly closer until you can read the time on it. The display is just as bright when it is in the shadow.

The next pictures show what each map holds. They need a temporary change in `RenderSingleObject()`: for the bottle, all other setters for maps get `nullptr`, and the emissive factor is 0. Where the metallic-roughness map is missing, metallic is 0 and roughness is 0.5.

| Base color map only | Metallic-roughness map only |
|---|---|
| ![The bottle in its colors, but like painted plastic without reflections](../images/42b-only-color.png) | ![A white bottle: the body is shiny metal, while the cap, the logo and the sleeve are dull](../images/42b-only-metal.png) |

The left bottle has the right colors, but its body looks like plastic. The right bottle has no colors, but you can see which parts are metal. Only the two maps together give a brass bottle with a painted logo.

The other three maps hold small details, so the camera is closer to the sleeve:

| Normal map only | Emissive map only |
|---|---|
| ![White sleeve with a frame for the display, a pressed logo at the side and small raised letters at the bottom](../images/42b-only-normal.png) | ![Black sleeve on which only the blue digits of the display glow](../images/42b-only-emissive.png) |

The normal map adds the frame of the display, the small logo and the letters at the bottom. For the emissive map, the factor is back at 1 and the color of the bottle is black, so the digits are the only light part.

The occlusion map is the weakest one, so compare it with a picture without any map:

| No maps | Occlusion map only |
|---|---|
| ![Plain white sleeve](../images/42b-no-maps.png) | ![The same sleeve, a little darker in the groove at the top and at the edges of the window](../images/42b-only-occlusion.png) |

It only darkens the groove under the upper rim and the edges of the window.

You can also do the opposite. Pass `nullptr` to one setter in `RenderSingleObject()` at a time:

| Setter | Without the map |
|--------|-----------------|
| `SetMetallicRoughnessTexture` | Everything is rough metal, also the cap and the sleeve, because both factors are 1.0 |
| `SetAOTexture` | The grooves around the windows of the sleeve get a little brighter |
| `SetNormalTexture` | The fine details are gone, such as the small logos pressed into the sleeve |
| `SetEmissiveTexture` | The whole bottle glows white, because the factor of 1.0 is left without a map |

### Emissive and bloom

With a factor of 1.0, the display adds less than 1.0 to the picture, and the bloom threshold is 1.5. So it does not bloom yet. Select **Water Bottle** in the **Scene Objects** panel and set the three **Emissive** values to 50. The display now has a soft glow around it. It needs such a high factor because it covers only a few pixels.

| Emissive 1 | Emissive 50 |
|---|---|
| ![Close view of the sleeve: the display shows 2:10 pm and 61 degrees in soft blue](../images/42b-display.png) | ![The same display with almost white digits and a blue glow around them](../images/42b-display-bloom.png) |

The digits on the left are bright, but nothing around them changes. On the right, the bloom spreads their light over the black frame.

Then select the pyramid and set its **Emissive** to `0, 0.5, 0`. It has no emissive map, so all of it turns green. At `0, 5, 0` it glows, and here 5 is enough, because the area is large. No other object changes.

### The Flight Helmet (optional)

The Flight Helmet is a larger test, with six meshes and leather, glass, rubber and metal. It has no emissive map. If you did not add the whole sample repository, copy the folder `Models/FlightHelmet/glTF` from there to `VizEngine/assets/gltf-samples/Models/FlightHelmet/glTF` in your project. Then add this command to the `SandboxResources` target in `Sandbox/CMakeLists.txt`, above the `VERBATIM` line:

```cmake
    COMMAND ${CMAKE_COMMAND} -E copy_directory
        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/FlightHelmet/glTF"
        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/FlightHelmet/glTF"
```

Add it to the scene in `OnCreate()`, after the water bottle:

```cpp
auto helmet = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/FlightHelmet/glTF/FlightHelmet.gltf");
if (helmet)
{
    for (size_t i = 0; i < helmet->GetMeshCount(); i++)
    {
        auto& obj = m_Scene.Add(helmet->GetMeshes()[i], "Helmet");
        obj.ObjectTransform.Position = glm::vec3(-3.5f, -1.0f, -3.5f);
        obj.ObjectTransform.Scale = glm::vec3(4.0f);
        ApplyMaterial(obj, helmet->GetMaterialForMesh(i));
    }
}
```

Leather should look matte with visible grain, and the metal parts should reflect the environment.

### Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Everything looks like rough metal** | Metallic-roughness map not bound, so the 1.0 defaults apply | Check Step 1 loads it and Step 5 copies it |
| **Plain objects show another object's detail, or glow** | A map or the emissive factor was set but not cleared | Call every setter for every object |
| **Lighting looks wrong on bumpy areas** | Normal map was gamma-decoded | Decode the albedo and emissive samples only |
| **Colors still pale** | `pow` missing from the albedo sample | Check the sRGB step |
| **The bottle does not bloom** | The default factor stays below the bloom threshold | Raise **Emissive** above the threshold |
| **Black squares that flicker with bloom on** | Roughness reached 0 | Keep the `max(..., 0.05)` floor |

### Limits

- glTF's `normalTexture.scale` and `occlusionTexture.strength` are not read. Both are treated as 1.0.
- `Alpha`, `AlphaCutoff` and `DoubleSided` are loaded but not used. Transparency still comes from the alpha of the object color only, and the alpha of the base color texture is ignored.
- All maps use the first set of texture coordinates. A material that asks for a second one (`texCoord: 1`) is drawn with the wrong mapping.
- glTF extensions are not read, such as `KHR_materials_emissive_strength`, which raises the emissive factor above 1. Set it in the panel instead.
- Emissive surfaces do not light other objects.

---

## Milestone

**Chapter 42b Complete: glTF Material Maps**

At this point, your engine has:

- **All five glTF maps** loaded, stored per object and bound through `PBRMaterial`
- **Per-pixel metalness, roughness and occlusion**, each scaling its scalar factor
- **Emissive surfaces** that glow without a light and feed the bloom pass
- **Correct color handling**: albedo and emissive decoded to linear, data maps left alone

---

## What's Next

In **Chapter 43: Scene Renderer Architecture**, we'll move the render loop out of SandboxApp and into a composable SceneRenderer with swappable render paths. The map bindings from this chapter move with it.

> **Next:** [Chapter 43: Scene Renderer Architecture](43_SceneRendererArchitecture.md)

> **Previous:** [Chapter 42: Material System](42_MaterialSystem.md)

> **Index:** [Table of Contents](INDEX.md)
