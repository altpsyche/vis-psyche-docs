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

Nothing calls them yet. The render loop passes only the albedo texture, and `defaultlit.shader` has no samplers for the other two.

The duck hides this, because its material has one texture and a metallic factor of 0. Most glTF models are not like that. The Khronos **Flight Helmet** stores all its detail in textures and sets no scalar factors. glTF's default for both `metallicFactor` and `roughnessFactor` is **1.0**, because the maps are expected to scale them down. Our loader reads the roughness factor but not the metallic one, so every part is drawn as fully rough and non-metallic, even the metal ones.

There is a second problem in the albedo path. Color textures are stored gamma-encoded, we light with the encoded values, and the tone mapping pass from **Chapter 39** encodes the result again. Every textured surface comes out pale.

| Problem | Consequence |
|---------|-------------|
| **Maps not loaded or bound** | Textured metal, leather and rubber all look the same |
| **Shader ignores two maps** | `u_UseMetallicRoughnessTexture` and `u_UseAOTexture` are set, but the shader never reads them |
| **Albedo lit in gamma space** | Textured objects look washed out |

---

## What We're Building

| File | Change |
|------|--------|
| **Material.h / Model.cpp** | Load the metallic factor, metallic-roughness map and occlusion map |
| **SceneObject.h** | Three optional texture pointers |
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

**Chapter 20** loads the base color and roughness, and **Chapter 34** added the normal map. Metallic, metallic-roughness and occlusion are still missing.

**Modify** `VizEngine/src/VizEngine/Core/Material.h` so the struct has all four maps:

```cpp
// Textures (nullptr if not present)
std::shared_ptr<Texture> BaseColorTexture = nullptr;
std::shared_ptr<Texture> MetallicRoughnessTexture = nullptr;  // G=roughness, B=metallic
std::shared_ptr<Texture> NormalTexture = nullptr;
std::shared_ptr<Texture> OcclusionTexture = nullptr;          // R=occlusion
```

**Modify** `VizEngine/src/VizEngine/Core/Model.cpp`. In `LoadMaterials()`, read the metallic factor next to the roughness factor:

```cpp
material.Metallic = static_cast<float>(pbr.metallicFactor);
material.Roughness = static_cast<float>(pbr.roughnessFactor);
```

Then load the two maps, next to the base color and normal textures:

```cpp
if (pbr.metallicRoughnessTexture.index >= 0)
{
    material.MetallicRoughnessTexture = LoadTexture(gltfModel, pbr.metallicRoughnessTexture.index);
}

if (gltfMat.occlusionTexture.index >= 0)
{
    material.OcclusionTexture = LoadTexture(gltfModel, gltfMat.occlusionTexture.index);
}
```

Metallic-roughness belongs to the `pbrMetallicRoughness` block (`pbr`). Occlusion and normal sit on the material itself (`gltfMat`).

---

## Step 2: Extend SceneObject

**Modify** `VizEngine/src/VizEngine/Core/SceneObject.h`, below `TexturePtr`:

```cpp
std::shared_ptr<Texture> TexturePtr;        // Optional albedo texture

// glTF material maps: each one left null falls back to the scalar or interpolated value above
std::shared_ptr<Texture> NormalTexturePtr;
std::shared_ptr<Texture> MetallicRoughnessTexturePtr;
std::shared_ptr<Texture> OcclusionTexturePtr;
```

All three default to null, so existing objects do not change.

---

## Step 3: Update the Shader

All edits are in `VizEngine/src/resources/shaders/defaultlit.shader`.

### Check that normal mapping is still there

The shader listing in **Chapter 37** leaves out the tangent-space code from **Chapter 34**. If you replaced the whole file with that listing, put these lines back.

Vertex shader:

```glsl
layout(location = 4) in vec3 aTangent;   // Tangent (vec3) - Chapter 34: Normal Mapping
layout(location = 5) in vec3 aBitangent; // Bitangent (vec3) - Chapter 34: Normal Mapping

out mat3 v_TBN;                // Tangent-Bitangent-Normal matrix (Chapter 34)

// In main():
vec3 T = normalize(u_NormalMatrix * aTangent);
vec3 B = normalize(u_NormalMatrix * aBitangent);
vec3 N = normalize(u_NormalMatrix * aNormal);
v_TBN = mat3(T, B, N);
```

Fragment shader:

```glsl
in mat3 v_TBN;  // Tangent-Bitangent-Normal matrix (Chapter 34)

uniform sampler2D u_NormalTexture;
uniform bool u_UseNormalMap;

// In main(), right after N is normalized:
if (u_UseNormalMap)
{
    vec3 normalMap = texture(u_NormalTexture, v_TexCoords).rgb;
    normalMap = normalMap * 2.0 - 1.0;  // [0,1] -> [-1,1] (tangent space)
    N = normalize(v_TBN * normalMap);    // Transform to world space via TBN
}
```

### Declare the new samplers

Add these below the normal map uniforms. The names match what `PBRMaterial` already sets:

```glsl
// glTF material maps: roughness in G and metalness in B scale u_Roughness and u_Metallic, occlusion in R scales u_AO
uniform sampler2D u_MetallicRoughnessTexture;
uniform bool u_UseMetallicRoughnessTexture;
uniform sampler2D u_AOTexture;
uniform bool u_UseAOTexture;
```

### Decode albedo from sRGB

```glsl
// Before:
albedo = texColor.rgb * u_Albedo;

// After:
albedo = pow(texColor.rgb, vec3(2.2)) * u_Albedo;
```

`u_Albedo` is already linear, so only the texture sample is decoded. A stored value of 0.5 becomes about 0.22, which is the light the artist meant.

> [!NOTE]
> **Why not a `GL_SRGB8_ALPHA8` texture?** The GPU would then decode for us, and would filter in linear space, which is more accurate. It would also need a color space flag on every `Texture` constructor and in `LoadTexture()`, which serves both color and data maps. The `pow` is one line. The filtering difference shows mostly on high-contrast textures seen from far away.

### Read the maps into local variables

Add this after the albedo block and before `F0`:

```glsl
// Metallic-roughness: glTF packs roughness in G and metalness in B, each a multiplier on the scalar factor
float metallic = u_Metallic;
float roughness = u_Roughness;
if (u_UseMetallicRoughnessTexture)
{
    vec3 mr = texture(u_MetallicRoughnessTexture, v_TexCoords).rgb;
    roughness = max(roughness * mr.g, 0.05);  // Same floor as PBRMaterial::SetRoughness, GGX divides by zero at 0
    metallic *= mr.b;
}
float ao = u_AO;
if (u_UseAOTexture)
    ao *= texture(u_AOTexture, v_TexCoords).r;
```

`PBRMaterial::SetRoughness()` clamps the scalar to 0.05, but a black texel can take the product back to 0. `DistributionGGX` then divides 0 by 0 where N and H line up, and one NaN pixel spreads through the bloom blur. That is why the floor is applied again here.

### Use the locals everywhere

From here to the end of `main()`, replace the uniforms:

| Replace | With | Where |
|---------|------|-------|
| `u_Metallic` | `metallic` | `F0` mix, `kD` in both light blocks, `kD_IBL`, `metallicFactor` |
| `u_Roughness` | `roughness` | `DistributionGGX` and `GeometrySmith` in both light blocks, `FresnelSchlickRoughness`, prefilter mip level, BRDF LUT lookup, `metallicFactor` |
| `u_AO` | `ao` | Both ambient branches |

For example:

```glsl
F0 = mix(F0, albedo, metallic);
float D = DistributionGGX(N, H, roughness);
vec3 kD_IBL = (vec3(1.0) - kS_IBL) * (1.0 - metallic);
ambient = (kD_IBL * diffuseIBL + specularIBL) * ao * u_IBLIntensity;
```

> [!WARNING]
> Search the rest of `main()` for `u_Metallic`, `u_Roughness` and `u_AO` when you finish. A missed one compiles without an error, and part of the lighting then ignores the map.

Occlusion only affects ambient light. Direct light is already handled by the shadow map.

---

## Step 4: Bind the Maps per Object

**Modify** the render loop in `SandboxApp.cpp`, after the albedo texture and before `Bind()`:

```cpp
if (obj.TexturePtr)
    m_PBRMaterial->SetAlbedoTexture(obj.TexturePtr);
else
    m_PBRMaterial->SetAlbedoTexture(nullptr);

// Shared material: every map is set or cleared per object
m_PBRMaterial->SetNormalTexture(obj.NormalTexturePtr);
m_PBRMaterial->SetMetallicRoughnessTexture(obj.MetallicRoughnessTexturePtr);
m_PBRMaterial->SetAOTexture(obj.OcclusionTexturePtr);

m_PBRMaterial->Bind();
```

There is no `if` around these calls. The setters accept null and turn the matching `u_Use...` flag off.

> [!IMPORTANT]
> One `PBRMaterial` draws every object, so its state carries over. If you only set a map when the object has one, the next object without a map keeps the previous one. Do the same in **every** loop that draws with `m_PBRMaterial`, such as the stencil outline pass (**Chapter 32**) and the offscreen preview (**Chapter 27**), if you moved them to the material.

---

## Step 5: Copy the Maps from the Model

**Modify** the duck setup in `OnCreate()`:

```cpp
// Copy material properties from glTF
const auto& material = duckModel->GetMaterialForMesh(i);
duckObj.Color = material.BaseColor;
duckObj.Roughness = material.Roughness;
if (material.BaseColorTexture)
    duckObj.TexturePtr = material.BaseColorTexture;
duckObj.Metallic = material.Metallic;
duckObj.NormalTexturePtr = material.NormalTexture;
duckObj.MetallicRoughnessTexturePtr = material.MetallicRoughnessTexture;
duckObj.OcclusionTexturePtr = material.OcclusionTexture;
```

---

## Testing

### The duck

The duck has no extra maps and a metallic factor of 0. Its shape and highlights should not change. Its yellow should be deeper, because the albedo is now decoded.

### The Flight Helmet

The duck cannot show the maps, so load a model that uses them. The Flight Helmet is in the glTF samples submodule. The build copies only the duck, so add this command to the post-build step in `Sandbox/CMakeLists.txt`:

```cmake
COMMAND ${CMAKE_COMMAND} -E copy_directory
    "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/FlightHelmet/glTF"
    "$<TARGET_FILE_DIR:Sandbox>/assets/gltf-samples/Models/FlightHelmet/glTF"
```

Then add it to the scene in `OnCreate()`:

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
