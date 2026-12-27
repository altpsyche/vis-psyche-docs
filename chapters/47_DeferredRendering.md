\newpage

# Chapter 47: Deferred Rendering

Separate the question "what is visible here?" from the question "how is it lit?". The geometry pass stores the material of every pixel in a set of textures. The lighting pass then reads them and lights each pixel exactly once.

---

## Introduction

In **Chapter 46**, Forward+ reduced the lights per fragment. To do that, it draws the scene twice: once for depth and once for color.

**This chapter's solution**: draw the scene once, but do not light it. The fragment shader writes down everything the lighting will need: albedo, normal, roughness, metallic, AO and emissive light. These textures together are the **G-buffer**, short for geometry buffer. After that, the scene is no longer needed. A fullscreen quad runs the lighting shader for every pixel, with the G-buffer as its input.

This is **deferred rendering**, because the lighting is put off until later.

It has two advantages. Hidden surfaces cost almost nothing, because only cheap fragments are overdrawn. And after the geometry pass, the depth, the normal and the material of every pixel are there, so an effect that needs them does not have to draw the scene again.

It also has a limit. The G-buffer has room for one surface per pixel, so it cannot store a glass *and* the wall behind it. Transparent objects still need a forward pass. Luckily, we have one.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Shader** update | `#include "file"` in shader files. |
| **pbr_lighting.glsl** | The lighting code from `defaultlit.shader`, in a file of its own. |
| **alpha_test.glsl** | The alpha test, in place of the copies in four shaders. |
| **gbuffer.shader**, **gbuffer_instanced.shader** | Write the G-buffer. |
| **deferred_lighting.shader** | Reads the G-buffer and lights the pixel. |
| **ForwardRenderPath**, **ForwardPlusRenderPath** update | Make the parts we reuse available to derived classes. |
| **Framebuffer** update | `SetDrawBuffers()` for several outputs at once. |
| **DeferredRenderPath** | Geometry pass, light culling, lighting pass, forward pass. |
| **SceneRenderer** update | Creates the new path and hands over the HDR textures. |
| **SandboxApp** update | "Deferred" in the path selector. |

---

## Background

### Several outputs at once

So far, every framebuffer had one color texture. A framebuffer can have up to eight, and a fragment shader can write to all of them in one run. This is called **MRT**, multiple render targets. The shader numbers its outputs:

```glsl
layout(location = 0) out vec4 AlbedoOut;
layout(location = 1) out vec4 NormalOut;
```

On the C++ side, `glDrawBuffers` says which attachments are in use. We add a function `SetDrawBuffers()` to `Framebuffer` for this. Without the call, only output 0 is written.

### The G-buffer layout

| Texture | Format | R, G, B | A |
|---|---|---|---|
| Albedo | `RGBA8` | Albedo, gamma-encoded | 1 |
| Normal | `RGBA16F` | World-space normal | 1 on objects |
| Material | `RGBA8` | Roughness, AO, metallic | 1 = light this pixel |
| Emissive | `RGBA16F` | Emissive light, linear | 1 on objects |
| Depth | `DEPTH24_STENCIL8` | The one of the HDR framebuffer | |

- **Albedo is gamma-encoded.** Eight bits give 256 steps. For linear values that is too coarse in dark colors, and you would see bands. Gamma encoding puts more steps there. Our color textures are stored the same way.
- **The normal has the format of the prepass** from Chapter 45. A later effect can use either one without knowing where it came from.
- **Emissive light is stored as floats.** It can be brighter than 1, and the bloom depends on that. Eight bits would cut it off at 1. Many engines write it straight into the HDR color instead and add the lighting on top. That saves a texture, but then the lighting pass must blend and must not clear. We take the simpler way.
- **There is no position.** It would need three floats per pixel. We calculate it from the depth instead.
- **Depth is shared again.** The skybox, the transparent objects and the outlines need it after the lighting.

All of this has to be written and read for every pixel: 24 bytes plus depth. That is the price of deferred rendering, and the reason to keep the G-buffer small.

### From depth back to a position

The vertex shader turned a world position into a screen position by multiplying with the view and the projection matrix. The inverse matrix goes the other way:

```glsl
vec4 worldPos = u_InvViewProjection * vec4(vec3(uv, depth) * 2.0 - 1.0, 1.0);
worldPos /= worldPos.w;
```

`uv` and `depth` are in the range 0 to 1, and `* 2.0 - 1.0` brings them to normalized device coordinates, the range from -1 to 1 (**Chapter 7**). The division by `w` undoes the perspective.

### Reading depth without a feedback loop

The lighting pass reads the depth texture and writes the HDR color. But the HDR framebuffer has this depth texture attached, and Chapter 45 warned about that case. So the lighting pass gets a second framebuffer, with the same color texture and no depth:

```
G-buffer                  Lighting framebuffer      HDR framebuffer
├── Color 0: albedo       └── Color 0: HDR color    ├── Color 0: HDR color
├── Color 1: normal                                 └── Depth-stencil
├── Color 2: material
├── Color 3: emissive
└── Depth-stencil
```

### What about the lights?

Classic deferred renderers draw a sphere for each light and light the pixels inside. We already have something better: the tiles from Chapter 46. The compute shader only needs a depth texture, and the G-buffer has one. So `DeferredRenderPath` culls the lights with the same code as Forward+.

---

## Step 1: Includes for Shaders

The lighting pass needs the same BRDF, shadows, IBL and light loops as `defaultlit.shader`. That is more than 300 lines. A copy would work today, but the first change to only one of them would make the paths look different. GLSL has no `#include`, so we add it to our parser.

**Update `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Shader.h
 // Chapter 46: Forward+ Rendering — compute shaders (#shader compute).
+// Chapter 47: Deferred Rendering — #include "file" pastes a shared GLSL file.

 #pragma once

```

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
                 else if (line.find("compute") != std::string::npos)
                     type = ShaderType::Compute;
             }
+            else if (line.rfind("#include", 0) == 0)
+            {
+                // Chapter 47: #include "file", relative to this file. Not nested
+                const size_t open = line.find('"');
+                const size_t close = line.rfind('"');
+                const std::string name = (open < close) ? line.substr(open + 1, close - open - 1) : "";
+                const size_t slash = shaderFile.find_last_of("/\\");
+                const std::string path = (slash == std::string::npos ? "" : shaderFile.substr(0, slash + 1)) + name;
+
+                std::ifstream included(path, std::ios::binary);
+                if (name.empty() || !included)
+                {
+                    VP_CORE_ERROR("Failed to open '{}', included by {}", path, shaderFile);
+                    return {};
+                }
+                if (type != ShaderType::None)
+                {
+                    ss[int(type)] << included.rdbuf() << '\n';
+                }
+            }
             else if (type != ShaderType::None)
             {
```

The parser pastes the text of the file into the current stage. The path is relative to the shader file. An included file cannot include another one, which is enough for us.

> [!NOTE]
> The GLSL compiler sees only the pasted text. After an include, the line numbers in its error messages no longer match your file.

---

## Step 2: Move the Lighting Out of defaultlit.shader

The new file has three parts:

1. The uniforms for camera, lights, tiles, shadows and IBL, and all helper functions. They are moved, not changed, except that `ShadePointLight()` now gets the world position as a parameter.
2. A struct `Surface` with everything the lighting must know about a point.
3. `ComputeLighting()`, which is the second half of the old `main()`.

**Create `VizEngine/src/resources/shaders/pbr_lighting.glsl`:**

```glsl
// Chapter 47: PBR lighting shared by defaultlit.shader (forward) and deferred_lighting.shader.
// Moved out of defaultlit.shader. The includer brings the #version line and fills a Surface.

// ============================================================================
// Camera
// ============================================================================
uniform vec3 u_ViewPos;

// ============================================================================
// Lights — Chapter 44: SSBO replaces fixed uniform arrays (no 4-light cap).
//
// GPUPointLight must match the C++ GPUPointLight struct in LightManager.h.
// std430 packs vec4 at 16-byte alignment, float at 4-byte — 48 bytes total.
// ============================================================================
struct PointLight
{
    vec4 Position;   // xyz = world position, w = range (Chapter 46)
    vec4 Color;      // xyz = diffuse radiance, w unused
    float Constant;
    float Linear;
    float Quadratic;
    float _pad;
};

layout(std430, binding = 0) readonly buffer LightBuffer
{
    PointLight lights[];
};
uniform int u_PointLightCount;

// ============================================================================
// Light tiles — Chapter 46: Forward+.
// light_culling.shader writes one bit per light for every screen tile.
// ============================================================================
#define TILE_SIZE 16   // Must match ForwardPlusRenderPath::TileSize

layout(std430, binding = 1) readonly buffer LightTileBuffer
{
    uint tileMasks[];
};
uniform bool u_UseLightTiles;     // false = plain forward, loop over all lights
uniform int u_TileCountX;
uniform int u_WordsPerTile;       // 32 lights per word
uniform int u_TileListOffset;     // First word of the opaque or the transparent lists
uniform bool u_ShowLightHeatmap;  // Show the number of lights per tile

// ============================================================================
// Directional Light (optional, for unified lighting with existing scene)
// ============================================================================
uniform vec3 u_DirLightDirection;   // Direction FROM light (normalized)
uniform vec3 u_DirLightColor;       // Radiance (intensity baked in)
uniform bool u_UseDirLight;         // Enable directional light

// ============================================================================
// Shadow Mapping
// ============================================================================
layout(binding = 8) uniform sampler2D u_ShadowMap;

// ============================================================================
// Image-Based Lighting (Chapter 38)
// ============================================================================
layout(binding = 5) uniform samplerCube u_IrradianceMap;
layout(binding = 6) uniform samplerCube u_PrefilteredMap;
layout(binding = 7) uniform sampler2D u_BRDF_LUT;
uniform float u_MaxReflectionLOD;
uniform bool u_UseIBL;
uniform float u_IBLIntensity;  // Controls strength of environment lighting (default 1.0)

// Lower hemisphere fallback (prevents black reflections on flat surfaces)
uniform vec3 u_LowerHemisphereColor;  // Color for reflections pointing below horizon
uniform float u_LowerHemisphereIntensity;  // Blend intensity (0 = off, 1 = full)

// ============================================================================
// Constants
// ============================================================================
const float PI = 3.14159265359;

// ============================================================================
// Shadow Calculation (PCF)
// ============================================================================

// Calculate shadow with PCF (Percentage Closer Filtering)
// Returns 0.0 = fully lit, 1.0 = fully in shadow
float CalculateShadow(vec4 fragPosLightSpace, vec3 normal, vec3 lightDir)
{
    // Perspective divide to get NDC coordinates
    vec3 projCoords = fragPosLightSpace.xyz / fragPosLightSpace.w;

    // Transform from [-1, 1] to [0, 1] range for texture sampling
    projCoords = projCoords * 0.5 + 0.5;

    // Outside shadow map bounds = no shadow
    if (projCoords.z > 1.0)
        return 0.0;
    if (projCoords.x < 0.0 || projCoords.x > 1.0 || projCoords.y < 0.0 || projCoords.y > 1.0)
        return 0.0;

    float currentDepth = projCoords.z;

    // Slope-scaled bias to prevent shadow acne
    float bias = max(0.005 * (1.0 - dot(normal, lightDir)), 0.001);

    // PCF: Sample 3x3 kernel and average for soft shadows
    float shadow = 0.0;
    vec2 texelSize = 1.0 / textureSize(u_ShadowMap, 0);

    for (int x = -1; x <= 1; ++x)
    {
        for (int y = -1; y <= 1; ++y)
        {
            vec2 offset = vec2(x, y) * texelSize;
            float closestDepth = texture(u_ShadowMap, projCoords.xy + offset).r;
            shadow += currentDepth - bias > closestDepth ? 1.0 : 0.0;
        }
    }

    shadow /= 9.0;
    return shadow;
}

// ============================================================================
// PBR Helper Functions
// ============================================================================

// ----------------------------------------------------------------------------
// Normal Distribution Function: GGX/Trowbridge-Reitz
// Approximates the proportion of microfacets aligned with halfway vector H.
//
// Formula: D = α² / (π * ((n·h)²(α² - 1) + 1)²)
// Where α = roughness²
// ----------------------------------------------------------------------------
float DistributionGGX(vec3 N, vec3 H, float roughness)
{
    float a = roughness * roughness;        // α = roughness² (perceptual mapping)
    float a2 = a * a;                       // α²
    float NdotH = max(dot(N, H), 0.0);
    float NdotH2 = NdotH * NdotH;

    float nom = a2;
    float denom = (NdotH2 * (a2 - 1.0) + 1.0);
    denom = PI * denom * denom;

    return nom / denom;
}

// ----------------------------------------------------------------------------
// Geometry Function: Schlick-GGX (single direction)
// Models self-shadowing of microfacets.
//
// Formula: G1 = (n·v) / ((n·v)(1 - k) + k)
// Where k = (roughness + 1)² / 8 for direct lighting
// ----------------------------------------------------------------------------
float GeometrySchlickGGX(float NdotV, float roughness)
{
    float r = (roughness + 1.0);
    float k = (r * r) / 8.0;    // k for direct lighting

    float nom = NdotV;
    float denom = NdotV * (1.0 - k) + k;

    return nom / denom;
}

// ----------------------------------------------------------------------------
// Geometry Function: Smith (combined shadowing and masking)
// Combines view and light direction geometry terms.
//
// Formula: G = G1(n, v) * G1(n, l)
// ----------------------------------------------------------------------------
float GeometrySmith(vec3 N, vec3 V, vec3 L, float roughness)
{
    float NdotV = max(dot(N, V), 0.0);
    float NdotL = max(dot(N, L), 0.0);
    float ggx2 = GeometrySchlickGGX(NdotV, roughness);  // View direction (masking)
    float ggx1 = GeometrySchlickGGX(NdotL, roughness);  // Light direction (shadowing)

    return ggx1 * ggx2;
}

// ----------------------------------------------------------------------------
// Fresnel Equation: Schlick Approximation
// Models how reflectivity increases at grazing angles.
//
// Formula: F = F0 + (1 - F0)(1 - cosθ)^5
// Where F0 = reflectance at normal incidence
// ----------------------------------------------------------------------------
vec3 FresnelSchlick(float cosTheta, vec3 F0)
{
    return F0 + (1.0 - F0) * pow(clamp(1.0 - cosTheta, 0.0, 1.0), 5.0);
}

// Fresnel-Schlick with roughness for IBL (accounts for rough surfaces)
vec3 FresnelSchlickRoughness(float cosTheta, vec3 F0, float roughness)
{
    return F0 + (max(vec3(1.0 - roughness), F0) - F0) * pow(clamp(1.0 - cosTheta, 0.0, 1.0), 5.0);
}

// ----------------------------------------------------------------------------
// Environment Reflection Fallback
// Provides a minimum reflection floor to prevent pure black reflections on
// flat metallic surfaces. Blends in a fallback color in two cases:
// 1. The direction points below the horizon
// 2. The environment is dark there, whatever the direction
// It can only add light: a channel where the environment is brighter stays as it is.
// ----------------------------------------------------------------------------
vec3 SampleEnvironmentWithFallback(samplerCube envMap, vec3 direction, float lod)
{
    vec3 envColor = textureLod(envMap, direction, lod).rgb;

    // Calculate luminance of the environment sample
    float envLuminance = dot(envColor, vec3(0.2126, 0.7152, 0.0722));

    // Fallback color, only where it is brighter than the environment
    vec3 fallbackColor = max(envColor, u_LowerHemisphereColor);

    // Factor 1: How much the direction points below horizon
    // direction.y < 0 means pointing below horizon
    float downFactor = max(-direction.y, 0.0);  // 0 at horizon, 1 pointing straight down
    downFactor = smoothstep(0.0, 0.5, downFactor);

    // Factor 2: How dark is the environment sample (inverse luminance)
    // This ensures even horizontal reflections into dark areas get some color
    float darknessFactor = 1.0 - smoothstep(0.0, 0.1, envLuminance);

    // Combine factors: use whichever is stronger. Above 1, mix() would overshoot
    float blendFactor = clamp(max(downFactor, darknessFactor * 0.7) * u_LowerHemisphereIntensity, 0.0, 1.0);

    return mix(envColor, fallbackColor, blendFactor);
}

vec3 SampleIrradianceWithFallback(samplerCube irrMap, vec3 normal)
{
    vec3 irrColor = texture(irrMap, normal).rgb;

    // Calculate luminance
    float irrLuminance = dot(irrColor, vec3(0.2126, 0.7152, 0.0722));

    // Fallback color (dimmer for diffuse), only where it is brighter
    vec3 fallbackColor = max(irrColor, u_LowerHemisphereColor * 0.5);

    // Factor 1: Normals pointing down
    float downFactor = max(-normal.y, 0.0);
    downFactor = smoothstep(0.0, 0.5, downFactor);

    // Factor 2: Dark irradiance samples
    float darknessFactor = 1.0 - smoothstep(0.0, 0.05, irrLuminance);

    // Combine factors
    float blendFactor = clamp(max(downFactor, darknessFactor * 0.5) * u_LowerHemisphereIntensity, 0.0, 1.0);

    return mix(irrColor, fallbackColor, blendFactor);
}

// ============================================================================
// Point Light Contribution
// Chapter 44: reads from the SSBO. Chapter 46: a function, since two loops call it
// ============================================================================
vec3 ShadePointLight(int i, vec3 worldPos, vec3 N, vec3 V, vec3 albedo, float metallic, float roughness, vec3 F0)
{
    // Light direction and distance
    vec3 lightPos = lights[i].Position.xyz;
    float dist = length(lightPos - worldPos);
    float range = lights[i].Position.w;
    if (dist >= range)
        return vec3(0.0);

    vec3 L = normalize(lightPos - worldPos);
    vec3 H = normalize(V + L);  // Halfway vector

    // Attenuation — tri-factor model (Chapter 44) replaces inverse-square.
    // 1 / (Kc + Kl*d + Kq*d²) gives artist-controllable falloff.
    float attenuation = 1.0 / (lights[i].Constant
                              + lights[i].Linear    * dist
                              + lights[i].Quadratic * dist * dist);

    // Chapter 46: the tri-factor model never reaches zero. Fade it out smoothly up to the range,
    // so a tile that leaves the light out looks the same as one that includes it
    float fade = 1.0 - pow(dist / range, 4.0);
    attenuation *= fade * fade;
    vec3 radiance = lights[i].Color.xyz * attenuation;

    // ====================================================================
    // Cook-Torrance BRDF
    // ====================================================================

    // D: Normal Distribution Function (microfacet alignment)
    float D = DistributionGGX(N, H, roughness);

    // F: Fresnel (angle-dependent reflectivity)
    float cosTheta = max(dot(H, V), 0.0);
    vec3 F = FresnelSchlick(cosTheta, F0);

    // G: Geometry (self-shadowing/masking)
    float G = GeometrySmith(N, V, L, roughness);

    // Specular BRDF: (D * F * G) / (4 * NdotV * NdotL)
    vec3 numerator = D * F * G;
    float NdotV = max(dot(N, V), 0.0);
    float NdotL = max(dot(N, L), 0.0);
    float denominator = 4.0 * NdotV * NdotL + 0.0001;  // Avoid divide by zero
    vec3 specular = numerator / denominator;

    // ====================================================================
    // Diffuse Component (Lambertian)
    // ====================================================================

    // kS = Fresnel (specular contribution)
    // kD = 1 - kS (diffuse contribution, energy conservation)
    vec3 kS = F;
    vec3 kD = vec3(1.0) - kS;

    // Metals have no diffuse (all energy goes to specular)
    kD *= (1.0 - metallic);

    // Lambertian diffuse: albedo / π
    vec3 diffuse = kD * albedo / PI;

    // ====================================================================
    // Combine and Accumulate
    // ====================================================================
    return (diffuse + specular) * radiance * NdotL;
}

// ============================================================================
// Shared entry point
// ============================================================================

// Everything the lighting needs to know about one point on a surface
struct Surface
{
    vec3 WorldPos;
    vec3 Normal;              // World space, normalized
    vec3 Albedo;              // Linear
    float Metallic;
    float Roughness;
    float AO;
    vec3 Emissive;            // Linear, added after the lighting
    vec4 FragPosLightSpace;   // For the shadow map
};

// Light leaving the surface towards the camera, in linear HDR
vec3 ComputeLighting(Surface s)
{
    vec3 N = s.Normal;
    vec3 V = normalize(u_ViewPos - s.WorldPos);
    vec3 albedo = s.Albedo;
    float metallic = s.Metallic;
    float roughness = s.Roughness;
    float ao = s.AO;

    // Calculate F0 (base reflectivity)
    // Dielectrics: 0.04 (approximately 4% reflectivity)
    // Metals: use albedo as F0 (tinted reflections)
    vec3 F0 = vec3(0.04);
    F0 = mix(F0, albedo, metallic);

    // Accumulate radiance from all lights
    vec3 Lo = vec3(0.0);

    // Chapter 46: with Forward+ only the lights of our tile, otherwise all of them
    int tileLightCount = 0;
    if (u_UseLightTiles)
    {
        ivec2 tile = ivec2(gl_FragCoord.xy) / TILE_SIZE;
        int firstWord = u_TileListOffset + (tile.y * u_TileCountX + tile.x) * u_WordsPerTile;

        for (int word = 0; word < u_WordsPerTile; ++word)
        {
            uint mask = tileMasks[firstWord + word];
            tileLightCount += bitCount(mask);

            // Visit the set bits from low to high, clearing each one
            while (mask != 0u)
            {
                int i = word * 32 + findLSB(mask);
                mask &= mask - 1u;
                Lo += ShadePointLight(i, s.WorldPos, N, V, albedo, metallic, roughness, F0);
            }
        }
    }
    else
    {
        for (int i = 0; i < u_PointLightCount; ++i)
            Lo += ShadePointLight(i, s.WorldPos, N, V, albedo, metallic, roughness, F0);
    }

    // ========================================================================
    // Directional Light Contribution (if enabled)
    // ========================================================================
    if (u_UseDirLight)
    {
        // Direction TO light (negate the uniform which is FROM light)
        vec3 L = normalize(-u_DirLightDirection);
        vec3 H = normalize(V + L);

        // No attenuation for directional lights (infinitely far)
        vec3 radiance = u_DirLightColor;

        // Cook-Torrance BRDF (same as point lights)
        float D = DistributionGGX(N, H, roughness);
        float cosTheta = max(dot(H, V), 0.0);
        vec3 F = FresnelSchlick(cosTheta, F0);
        float G = GeometrySmith(N, V, L, roughness);

        vec3 numerator = D * F * G;
        float NdotV = max(dot(N, V), 0.0);
        float NdotL = max(dot(N, L), 0.0);
        float denominator = 4.0 * NdotV * NdotL + 0.0001;
        vec3 specular = numerator / denominator;

        vec3 kS = F;
        vec3 kD = (vec3(1.0) - kS) * (1.0 - metallic);
        vec3 diffuse = kD * albedo / PI;

        // Calculate shadow for directional light
        float shadow = CalculateShadow(s.FragPosLightSpace, N, L);

        // Apply shadow to directional light contribution
        Lo += (1.0 - shadow) * (diffuse + specular) * radiance * NdotL;
    }

    // ========================================================================
    // Ambient Lighting (IBL or fallback)
    // ========================================================================
    vec3 ambient;

    if (u_UseIBL)
    {
        // ----- Diffuse IBL -----
        // Use Fresnel with roughness for IBL to account for surface roughness
        vec3 kS_IBL = FresnelSchlickRoughness(max(dot(N, V), 0.0), F0, roughness);
        vec3 kD_IBL = (vec3(1.0) - kS_IBL) * (1.0 - metallic);

        // Sample irradiance with lower hemisphere fallback
        vec3 irradiance = SampleIrradianceWithFallback(u_IrradianceMap, N);
        vec3 diffuseIBL = irradiance * albedo;

        // ----- Specular IBL -----
        vec3 R = reflect(-V, N);

        // Sample pre-filtered environment
        float mipLevel = roughness * u_MaxReflectionLOD;
        vec3 prefilteredColor = SampleEnvironmentWithFallback(u_PrefilteredMap, R, mipLevel);

        // Look up BRDF integration
        vec2 envBRDF = texture(u_BRDF_LUT, vec2(max(dot(N, V), 0.0), roughness)).rg;

        // Reconstruct specular: F0 * scale + bias
        vec3 specularIBL = prefilteredColor * (F0 * envBRDF.x + envBRDF.y);

        // ----- Minimum Metallic Reflection Floor -----
        // For highly metallic surfaces, ensure a minimum reflection based on the fallback color
        // This prevents pure black even when environment and BRDF combine to near-zero
        float metallicFactor = metallic * (1.0 - roughness);  // Strongest for shiny metals
        vec3 minReflection = u_LowerHemisphereColor * F0 * metallicFactor * u_LowerHemisphereIntensity;
        specularIBL = max(specularIBL, minReflection);

        // ----- Combine -----
        ambient = (kD_IBL * diffuseIBL + specularIBL) * ao * u_IBLIntensity;
    }
    else
    {
        // Fallback to simple ambient (Chapter 37 style)
        ambient = vec3(0.03) * albedo * ao;
    }

    // Emissive light needs no light source, so neither shadows nor occlusion reduce it
    vec3 color = ambient + Lo + s.Emissive;

    // Chapter 46: blue = 1 light, green = 16, red = 32 or more, black = none
    if (u_UseLightTiles && u_ShowLightHeatmap)
    {
        float t = clamp(float(tileLightCount) / 32.0, 0.0, 1.0);
        vec3 heat = t < 0.5 ? mix(vec3(0.0, 0.0, 1.0), vec3(0.0, 1.0, 0.0), t * 2.0)
                            : mix(vec3(0.0, 1.0, 0.0), vec3(1.0, 0.0, 0.0), t * 2.0 - 1.0);
        color = tileLightCount > 0 ? heat : vec3(0.0);
    }

    return color;
}
```

The file ends in `.glsl`, because it is not a complete shader. It has no `#shader` line and no `#version`.

In `defaultlit.shader`, `main()` now only collects the material and calls `ComputeLighting()`. The long red block is the code that moved.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 layout(binding = 4) uniform sampler2D u_EmissiveTexture;
 uniform bool u_UseEmissiveTexture;
 uniform vec3 u_EmissiveFactor;   // Linear, can be brighter than 1

-// ============================================================================
-// Camera
-// ============================================================================
-uniform vec3 u_ViewPos;
-
-// ============================================================================
-// Lights — Chapter 44: SSBO replaces fixed uniform arrays (no 4-light cap).
-//
-// GPUPointLight must match the C++ GPUPointLight struct in LightManager.h.
-// std430 packs vec4 at 16-byte alignment, float at 4-byte — 48 bytes total.
-// ============================================================================
-struct PointLight
-{
-    vec4 Position;   // xyz = world position, w = range (Chapter 46)
-    vec4 Color;      // xyz = diffuse radiance, w unused
-    float Constant;
-    float Linear;
-    float Quadratic;
-    float _pad;
-};
-
-layout(std430, binding = 0) readonly buffer LightBuffer
-{
-    PointLight lights[];
-};
-uniform int u_PointLightCount;
-
-// ============================================================================
-// Light tiles — Chapter 46: Forward+.
-// light_culling.shader writes one bit per light for every screen tile.
-// ============================================================================
-#define TILE_SIZE 16   // Must match ForwardPlusRenderPath::TileSize
-
-layout(std430, binding = 1) readonly buffer LightTileBuffer
-{
-    uint tileMasks[];
-};
-uniform bool u_UseLightTiles;     // false = plain forward, loop over all lights
-uniform int u_TileCountX;
-uniform int u_WordsPerTile;       // 32 lights per word
-uniform int u_TileListOffset;     // First word of the opaque or the transparent lists
-uniform bool u_ShowLightHeatmap;  // Show the number of lights per tile
-
-// ============================================================================
-// Directional Light (optional, for unified lighting with existing scene)
-// ============================================================================
-uniform vec3 u_DirLightDirection;   // Direction FROM light (normalized)
-uniform vec3 u_DirLightColor;       // Radiance (intensity baked in)
-uniform bool u_UseDirLight;         // Enable directional light
-
-// ============================================================================
-// Shadow Mapping
-// ============================================================================
-layout(binding = 8) uniform sampler2D u_ShadowMap;
-
-// ============================================================================
-// Image-Based Lighting (Chapter 38)
-// ============================================================================
-layout(binding = 5) uniform samplerCube u_IrradianceMap;
-layout(binding = 6) uniform samplerCube u_PrefilteredMap;
-layout(binding = 7) uniform sampler2D u_BRDF_LUT;
-uniform float u_MaxReflectionLOD;
-uniform bool u_UseIBL;
-uniform float u_IBLIntensity;  // Controls strength of environment lighting (default 1.0)
-
-// Lower hemisphere fallback (prevents black reflections on flat surfaces)
-uniform vec3 u_LowerHemisphereColor;  // Color for reflections pointing below horizon
-uniform float u_LowerHemisphereIntensity;  // Blend intensity (0 = off, 1 = full)
-
-// ============================================================================
-// Constants
-// ============================================================================
-const float PI = 3.14159265359;
-
-// ============================================================================
-// Shadow Calculation (PCF)
-// ============================================================================
-
-// Calculate shadow with PCF (Percentage Closer Filtering)
-// Returns 0.0 = fully lit, 1.0 = fully in shadow
-float CalculateShadow(vec4 fragPosLightSpace, vec3 normal, vec3 lightDir)
-{
-    // Perspective divide to get NDC coordinates
-    vec3 projCoords = fragPosLightSpace.xyz / fragPosLightSpace.w;
-    
-    // Transform from [-1, 1] to [0, 1] range for texture sampling
-    projCoords = projCoords * 0.5 + 0.5;
-    
-    // Outside shadow map bounds = no shadow
-    if (projCoords.z > 1.0)
-        return 0.0;
-    if (projCoords.x < 0.0 || projCoords.x > 1.0 || projCoords.y < 0.0 || projCoords.y > 1.0)
-        return 0.0;
-    
-    float currentDepth = projCoords.z;
-    
-    // Slope-scaled bias to prevent shadow acne
-    float bias = max(0.005 * (1.0 - dot(normal, lightDir)), 0.001);
-    
-    // PCF: Sample 3x3 kernel and average for soft shadows
-    float shadow = 0.0;
-    vec2 texelSize = 1.0 / textureSize(u_ShadowMap, 0);
-    
-    for (int x = -1; x <= 1; ++x)
-    {
-        for (int y = -1; y <= 1; ++y)
-        {
-            vec2 offset = vec2(x, y) * texelSize;
-            float closestDepth = texture(u_ShadowMap, projCoords.xy + offset).r;
-            shadow += currentDepth - bias > closestDepth ? 1.0 : 0.0;
-        }
-    }
-    
-    shadow /= 9.0;
-    return shadow;
-}
-
-// ============================================================================
-// PBR Helper Functions
-// ============================================================================
-
-// ----------------------------------------------------------------------------
-// Normal Distribution Function: GGX/Trowbridge-Reitz
-// Approximates the proportion of microfacets aligned with halfway vector H.
-// 
-// Formula: D = α² / (π * ((n·h)²(α² - 1) + 1)²)
-// Where α = roughness²
-// ----------------------------------------------------------------------------
-float DistributionGGX(vec3 N, vec3 H, float roughness)
-{
-    float a = roughness * roughness;        // α = roughness² (perceptual mapping)
-    float a2 = a * a;                       // α²
-    float NdotH = max(dot(N, H), 0.0);
-    float NdotH2 = NdotH * NdotH;
-    
-    float nom = a2;
-    float denom = (NdotH2 * (a2 - 1.0) + 1.0);
-    denom = PI * denom * denom;
-    
-    return nom / denom;
-}
-
-// ----------------------------------------------------------------------------
-// Geometry Function: Schlick-GGX (single direction)
-// Models self-shadowing of microfacets.
-// 
-// Formula: G1 = (n·v) / ((n·v)(1 - k) + k)
-// Where k = (roughness + 1)² / 8 for direct lighting
-// ----------------------------------------------------------------------------
-float GeometrySchlickGGX(float NdotV, float roughness)
-{
-    float r = (roughness + 1.0);
-    float k = (r * r) / 8.0;    // k for direct lighting
-    
-    float nom = NdotV;
-    float denom = NdotV * (1.0 - k) + k;
-    
-    return nom / denom;
-}
-
-// ----------------------------------------------------------------------------
-// Geometry Function: Smith (combined shadowing and masking)
-// Combines view and light direction geometry terms.
-// 
-// Formula: G = G1(n, v) * G1(n, l)
-// ----------------------------------------------------------------------------
-float GeometrySmith(vec3 N, vec3 V, vec3 L, float roughness)
-{
-    float NdotV = max(dot(N, V), 0.0);
-    float NdotL = max(dot(N, L), 0.0);
-    float ggx2 = GeometrySchlickGGX(NdotV, roughness);  // View direction (masking)
-    float ggx1 = GeometrySchlickGGX(NdotL, roughness);  // Light direction (shadowing)
-    
-    return ggx1 * ggx2;
-}
-
-// ----------------------------------------------------------------------------
-// Fresnel Equation: Schlick Approximation
-// Models how reflectivity increases at grazing angles.
-// 
-// Formula: F = F0 + (1 - F0)(1 - cosθ)^5
-// Where F0 = reflectance at normal incidence
-// ----------------------------------------------------------------------------
-vec3 FresnelSchlick(float cosTheta, vec3 F0)
-{
-    return F0 + (1.0 - F0) * pow(clamp(1.0 - cosTheta, 0.0, 1.0), 5.0);
-}
-
-// Fresnel-Schlick with roughness for IBL (accounts for rough surfaces)
-vec3 FresnelSchlickRoughness(float cosTheta, vec3 F0, float roughness)
-{
-    return F0 + (max(vec3(1.0 - roughness), F0) - F0) * pow(clamp(1.0 - cosTheta, 0.0, 1.0), 5.0);
-}
-
-// ----------------------------------------------------------------------------
-// Environment Reflection Fallback
-// Provides a minimum reflection floor to prevent pure black reflections on
-// flat metallic surfaces. Blends in a fallback color in two cases:
-// 1. The direction points below the horizon
-// 2. The environment is dark there, whatever the direction
-// It can only add light: a channel where the environment is brighter stays as it is.
-// ----------------------------------------------------------------------------
-vec3 SampleEnvironmentWithFallback(samplerCube envMap, vec3 direction, float lod)
-{
-    vec3 envColor = textureLod(envMap, direction, lod).rgb;
-
-    // Calculate luminance of the environment sample
-    float envLuminance = dot(envColor, vec3(0.2126, 0.7152, 0.0722));
-
-    // Fallback color, only where it is brighter than the environment
-    vec3 fallbackColor = max(envColor, u_LowerHemisphereColor);
-
-    // Factor 1: How much the direction points below horizon
-    // direction.y < 0 means pointing below horizon
-    float downFactor = max(-direction.y, 0.0);  // 0 at horizon, 1 pointing straight down
-    downFactor = smoothstep(0.0, 0.5, downFactor);
-
-    // Factor 2: How dark is the environment sample (inverse luminance)
-    // This ensures even horizontal reflections into dark areas get some color
-    float darknessFactor = 1.0 - smoothstep(0.0, 0.1, envLuminance);
-
-    // Combine factors: use whichever is stronger. Above 1, mix() would overshoot
-    float blendFactor = clamp(max(downFactor, darknessFactor * 0.7) * u_LowerHemisphereIntensity, 0.0, 1.0);
-
-    return mix(envColor, fallbackColor, blendFactor);
-}
-
-vec3 SampleIrradianceWithFallback(samplerCube irrMap, vec3 normal)
-{
-    vec3 irrColor = texture(irrMap, normal).rgb;
-
-    // Calculate luminance
-    float irrLuminance = dot(irrColor, vec3(0.2126, 0.7152, 0.0722));
-
-    // Fallback color (dimmer for diffuse), only where it is brighter
-    vec3 fallbackColor = max(irrColor, u_LowerHemisphereColor * 0.5);
-
-    // Factor 1: Normals pointing down
-    float downFactor = max(-normal.y, 0.0);
-    downFactor = smoothstep(0.0, 0.5, downFactor);
-
-    // Factor 2: Dark irradiance samples
-    float darknessFactor = 1.0 - smoothstep(0.0, 0.05, irrLuminance);
-
-    // Combine factors
-    float blendFactor = clamp(max(downFactor, darknessFactor * 0.5) * u_LowerHemisphereIntensity, 0.0, 1.0);
-
-    return mix(irrColor, fallbackColor, blendFactor);
-}
-
-// ============================================================================
-// Point Light Contribution
-// Chapter 44: reads from the SSBO. Chapter 46: a function, since two loops call it
-// ============================================================================
-vec3 ShadePointLight(int i, vec3 N, vec3 V, vec3 albedo, float metallic, float roughness, vec3 F0)
-{
-    // Light direction and distance
-    vec3 lightPos = lights[i].Position.xyz;
-    float dist = length(lightPos - v_WorldPos);
-    float range = lights[i].Position.w;
-    if (dist >= range)
-        return vec3(0.0);
-
-    vec3 L = normalize(lightPos - v_WorldPos);
-    vec3 H = normalize(V + L);  // Halfway vector
-
-    // Attenuation — tri-factor model (Chapter 44) replaces inverse-square.
-    // 1 / (Kc + Kl*d + Kq*d²) gives artist-controllable falloff.
-    float attenuation = 1.0 / (lights[i].Constant
-                              + lights[i].Linear    * dist
-                              + lights[i].Quadratic * dist * dist);
-
-    // Chapter 46: the tri-factor model never reaches zero. Fade it out smoothly up to the range,
-    // so a tile that leaves the light out looks the same as one that includes it
-    float fade = 1.0 - pow(dist / range, 4.0);
-    attenuation *= fade * fade;
-    vec3 radiance = lights[i].Color.xyz * attenuation;
-
-    // ====================================================================
-    // Cook-Torrance BRDF
-    // ====================================================================
-
-    // D: Normal Distribution Function (microfacet alignment)
-    float D = DistributionGGX(N, H, roughness);
-
-    // F: Fresnel (angle-dependent reflectivity)
-    float cosTheta = max(dot(H, V), 0.0);
-    vec3 F = FresnelSchlick(cosTheta, F0);
-
-    // G: Geometry (self-shadowing/masking)
-    float G = GeometrySmith(N, V, L, roughness);
-
-    // Specular BRDF: (D * F * G) / (4 * NdotV * NdotL)
-    vec3 numerator = D * F * G;
-    float NdotV = max(dot(N, V), 0.0);
-    float NdotL = max(dot(N, L), 0.0);
-    float denominator = 4.0 * NdotV * NdotL + 0.0001;  // Avoid divide by zero
-    vec3 specular = numerator / denominator;
-
-    // ====================================================================
-    // Diffuse Component (Lambertian)
-    // ====================================================================
-
-    // kS = Fresnel (specular contribution)
-    // kD = 1 - kS (diffuse contribution, energy conservation)
-    vec3 kS = F;
-    vec3 kD = vec3(1.0) - kS;
-
-    // Metals have no diffuse (all energy goes to specular)
-    kD *= (1.0 - metallic);
-
-    // Lambertian diffuse: albedo / π
-    vec3 diffuse = kD * albedo / PI;
-
-    // ====================================================================
-    // Combine and Accumulate
-    // ====================================================================
-    return (diffuse + specular) * radiance * NdotL;
-}
+// Camera, lights, shadows, IBL and the BRDF (Chapter 47)
+#include "pbr_lighting.glsl"

 // ============================================================================
 // Main Fragment Shader
...
         N = normalize(v_TBN * normalMap);    // Transform to world space via TBN
     }

     // The normal points away from the front. Seen from behind, it has to point the other way (Chapter 42c)
     if (!gl_FrontFacing)
         N = -N;

-    vec3 V = normalize(u_ViewPos - v_WorldPos);
-
     // Get albedo from texture or uniform
     vec3 albedo = u_Albedo * v_Color;
     if (u_UseAlbedoTexture)
...
     if (u_UseEmissiveTexture)
         emissive *= pow(texture(u_EmissiveTexture, v_TexCoords).rgb, vec3(2.2));

-    // Calculate F0 (base reflectivity)
-    // Dielectrics: 0.04 (approximately 4% reflectivity)
-    // Metals: use albedo as F0 (tinted reflections)
-    vec3 F0 = vec3(0.04);
-    F0 = mix(F0, albedo, metallic);
-    
-    // Accumulate radiance from all lights
-    vec3 Lo = vec3(0.0);
-    
-    // Chapter 46: with Forward+ only the lights of our tile, otherwise all of them
-    int tileLightCount = 0;
-    if (u_UseLightTiles)
-    {
-        ivec2 tile = ivec2(gl_FragCoord.xy) / TILE_SIZE;
-        int firstWord = u_TileListOffset + (tile.y * u_TileCountX + tile.x) * u_WordsPerTile;
-
-        for (int word = 0; word < u_WordsPerTile; ++word)
-        {
-            uint mask = tileMasks[firstWord + word];
-            tileLightCount += bitCount(mask);
-
-            // Visit the set bits from low to high, clearing each one
-            while (mask != 0u)
-            {
-                int i = word * 32 + findLSB(mask);
-                mask &= mask - 1u;
-                Lo += ShadePointLight(i, N, V, albedo, metallic, roughness, F0);
-            }
-        }
-    }
-    else
-    {
-        for (int i = 0; i < u_PointLightCount; ++i)
-            Lo += ShadePointLight(i, N, V, albedo, metallic, roughness, F0);
-    }
+    // Chapter 47: the lighting itself is shared with the deferred path
+    Surface surface;
+    surface.WorldPos = v_WorldPos;
+    surface.Normal = N;
+    surface.Albedo = albedo;
+    surface.Metallic = metallic;
+    surface.Roughness = roughness;
+    surface.AO = ao;
+    surface.Emissive = emissive;
+    surface.FragPosLightSpace = v_FragPosLightSpace;
+    vec3 color = ComputeLighting(surface);

-    // ========================================================================
-    // Directional Light Contribution (if enabled)
-    // ========================================================================
-    if (u_UseDirLight)
-    {
-        // Direction TO light (negate the uniform which is FROM light)
-        vec3 L = normalize(-u_DirLightDirection);
-        vec3 H = normalize(V + L);
-        
-        // No attenuation for directional lights (infinitely far)
-        vec3 radiance = u_DirLightColor;
-        
-        // Cook-Torrance BRDF (same as point lights)
-        float D = DistributionGGX(N, H, roughness);
-        float cosTheta = max(dot(H, V), 0.0);
-        vec3 F = FresnelSchlick(cosTheta, F0);
-        float G = GeometrySmith(N, V, L, roughness);
-        
-        vec3 numerator = D * F * G;
-        float NdotV = max(dot(N, V), 0.0);
-        float NdotL = max(dot(N, L), 0.0);
-        float denominator = 4.0 * NdotV * NdotL + 0.0001;
-        vec3 specular = numerator / denominator;
-        
-        vec3 kS = F;
-        vec3 kD = (vec3(1.0) - kS) * (1.0 - metallic);
-        vec3 diffuse = kD * albedo / PI;
-        
-        // Calculate shadow for directional light
-        float shadow = CalculateShadow(v_FragPosLightSpace, N, L);
-        
-        // Apply shadow to directional light contribution
-        Lo += (1.0 - shadow) * (diffuse + specular) * radiance * NdotL;
-    }
-    
-    // ========================================================================
-    // Ambient Lighting (IBL or fallback)
-    // ========================================================================
-    vec3 ambient;
-    
-    if (u_UseIBL)
-    {
-        // ----- Diffuse IBL -----
-        // Use Fresnel with roughness for IBL to account for surface roughness
-        vec3 kS_IBL = FresnelSchlickRoughness(max(dot(N, V), 0.0), F0, roughness);
-        vec3 kD_IBL = (vec3(1.0) - kS_IBL) * (1.0 - metallic);
-
-        // Sample irradiance with lower hemisphere fallback
-        vec3 irradiance = SampleIrradianceWithFallback(u_IrradianceMap, N);
-        vec3 diffuseIBL = irradiance * albedo;
-
-        // ----- Specular IBL -----
-        vec3 R = reflect(-V, N);
-
-        // Sample pre-filtered environment
-        float mipLevel = roughness * u_MaxReflectionLOD;
-        vec3 prefilteredColor = SampleEnvironmentWithFallback(u_PrefilteredMap, R, mipLevel);
-
-        // Look up BRDF integration
-        vec2 envBRDF = texture(u_BRDF_LUT, vec2(max(dot(N, V), 0.0), roughness)).rg;
-
-        // Reconstruct specular: F0 * scale + bias
-        vec3 specularIBL = prefilteredColor * (F0 * envBRDF.x + envBRDF.y);
-
-        // ----- Minimum Metallic Reflection Floor -----
-        // For highly metallic surfaces, ensure a minimum reflection based on the fallback color
-        // This prevents pure black even when environment and BRDF combine to near-zero
-        float metallicFactor = metallic * (1.0 - roughness);  // Strongest for shiny metals
-        vec3 minReflection = u_LowerHemisphereColor * F0 * metallicFactor * u_LowerHemisphereIntensity;
-        specularIBL = max(specularIBL, minReflection);
-
-        // ----- Combine -----
-        ambient = (kD_IBL * diffuseIBL + specularIBL) * ao * u_IBLIntensity;
-    }
-    else
-    {
-        // Fallback to simple ambient (Chapter 37 style)
-        ambient = vec3(0.03) * albedo * ao;
-    }
-    
-    // Emissive light needs no light source, so neither shadows nor occlusion reduce it
-    vec3 color = ambient + Lo + emissive;
-
-    // Chapter 46: blue = 1 light, green = 16, red = 32 or more, black = none
-    if (u_UseLightTiles && u_ShowLightHeatmap)
-    {
-        float t = clamp(float(tileLightCount) / 32.0, 0.0, 1.0);
-        vec3 heat = t < 0.5 ? mix(vec3(0.0, 0.0, 1.0), vec3(0.0, 1.0, 0.0), t * 2.0)
-                            : mix(vec3(0.0, 1.0, 0.0), vec3(1.0, 0.0, 0.0), t * 2.0 - 1.0);
-        color = tileLightCount > 0 ? heat : vec3(0.0);
-    }
-    
     // ========================================================================
     // Output HDR Color (Chapter 39: Tone mapping moved to separate pass)
     // ========================================================================
```

This is a good moment to build and run. Forward and Forward+ must look exactly as before.

### One more shared file

The alpha test from **Chapter 42c** has the same problem on a smaller scale: four shaders have a copy of `TestAlpha()`, and the G-buffer would need a fifth. It gets its own file:

**Create `VizEngine/src/resources/shaders/alpha_test.glsl`:**

```glsl
// Chapter 47: the opacity of a surface, for every pass that must agree on its shape

layout(binding = 0) uniform sampler2D u_AlbedoTexture;  // Its alpha channel is the opacity
uniform bool u_UseAlbedoTexture;
uniform float u_Alpha;           // Opacity of the whole object (Chapter 33: Blending)
uniform float u_AlphaCutoff;     // Below this there is no surface. 0 = keep everything

float TestAlpha(vec2 texCoords)
{
    float alpha = u_Alpha;
    if (u_UseAlbedoTexture)
        alpha *= texture(u_AlbedoTexture, texCoords).a;

    if (alpha < u_AlphaCutoff)
        discard;
    return alpha;
}
```

The file also declares the albedo texture, because that is where the alpha comes from. A shader that includes it must not declare the texture again.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 uniform float u_Roughness;       // 0 = smooth, 1 = rough
 uniform float u_AO;              // Ambient occlusion
-uniform float u_Alpha;           // Opacity (Chapter 33: Blending)
-uniform float u_AlphaCutoff;     // Below this there is no surface. 0 = keep everything

 // Every sampler gets its own fixed texture unit (same numbers as TextureSlots in Commons.h).
 // Without this they all default to unit 0, and a samplerCube and a sampler2D on one unit is a GL error at draw time.

-// Albedo/Base color texture
-layout(binding = 0) uniform sampler2D u_AlbedoTexture;
-uniform bool u_UseAlbedoTexture;
+// Albedo/Base color texture, opacity and cutoff
+#include "alpha_test.glsl"

...
 // ============================================================================
 // Main Fragment Shader
 // ============================================================================
-// Opacity of the surface. Discards the fragment below the cutoff (Chapter 42c)
-float TestAlpha(vec2 texCoords)
-{
-    float alpha = u_Alpha;
-    if (u_UseAlbedoTexture)
-        alpha *= texture(u_AlbedoTexture, texCoords).a;
-
-    if (alpha < u_AlphaCutoff)
-        discard;
-    return alpha;
-}
-
 void main()
```

The other three get the include in place of their copy:

**Update `VizEngine/src/resources/shaders/shadow_depth.shader`:**

```diff
-layout(binding = 0) uniform sampler2D u_AlbedoTexture;
-uniform bool u_UseAlbedoTexture;
-uniform float u_Alpha;
-uniform float u_AlphaCutoff;
-
-// Same function as in defaultlit.shader (Chapter 42c)
-float TestAlpha(vec2 texCoords)
-{
-    float alpha = u_Alpha;
-    if (u_UseAlbedoTexture)
-        alpha *= texture(u_AlbedoTexture, texCoords).a;
-
-    if (alpha < u_AlphaCutoff)
-        discard;
-    return alpha;
-}
+#include "alpha_test.glsl"

 void main()
```

**Update `VizEngine/src/resources/shaders/outline.shader`:**

```diff
-layout(binding = 0) uniform sampler2D u_AlbedoTexture;
-uniform bool u_UseAlbedoTexture;
-uniform float u_Alpha;
-uniform float u_AlphaCutoff;
-
-// Same function as in defaultlit.shader (Chapter 42c)
-float TestAlpha(vec2 texCoords)
-{
-    float alpha = u_Alpha;
-    if (u_UseAlbedoTexture)
-        alpha *= texture(u_AlbedoTexture, texCoords).a;
-
-    if (alpha < u_AlphaCutoff)
-        discard;
-    return alpha;
-}
+#include "alpha_test.glsl"

 void main()
```

**Update `VizEngine/src/resources/shaders/depth_normal.shader`:**

```diff
-layout(binding = 0) uniform sampler2D u_AlbedoTexture;
-uniform bool u_UseAlbedoTexture;
-uniform float u_Alpha;
-uniform float u_AlphaCutoff;
-
-// Same function as in defaultlit.shader (Chapter 42c)
-float TestAlpha(vec2 texCoords)
-{
-    float alpha = u_Alpha;
-    if (u_UseAlbedoTexture)
-        alpha *= texture(u_AlbedoTexture, texCoords).a;
-
-    if (alpha < u_AlphaCutoff)
-        discard;
-    return alpha;
-}
+#include "alpha_test.glsl"

 void main()
```

---

## Step 3: The Geometry Pass Shaders

The vertex shader is the one from the prepass. The fragment shader is the first half of `defaultlit.shader`, and it writes its result down instead of lighting it.

**Create `VizEngine/src/resources/shaders/gbuffer.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 47: writes the material of opaque objects into the G-buffer
layout(location = 0) in vec4 aPos;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in vec4 aColor;
layout(location = 3) in vec2 aTexCoords;
layout(location = 4) in vec3 aTangent;
layout(location = 5) in vec3 aBitangent;

out vec3 v_Normal;
out vec2 v_TexCoords;
out vec3 v_Color;
out mat3 v_TBN;

uniform mat4 u_Model;
uniform mat3 u_NormalMatrix;
uniform mat4 u_View;
uniform mat4 u_Projection;

// The outlines draw the object again with defaultlit.shader and compare depths (Chapter 32),
// so both must compute the same position bit for bit (Chapter 45)
invariant gl_Position;

void main()
{
    vec4 worldPos = u_Model * aPos;

    v_Normal = u_NormalMatrix * aNormal;
    v_TexCoords = aTexCoords;
    v_Color = aColor.rgb;

    // Same TBN as defaultlit.shader (Chapter 34)
    vec3 T = normalize(mat3(u_Model) * aTangent);
    vec3 B = normalize(mat3(u_Model) * aBitangent);
    vec3 N = normalize(u_NormalMatrix * aNormal);
    v_TBN = mat3(T, B, N);

    gl_Position = u_Projection * u_View * vec4(worldPos.xyz, 1.0);
}


#shader fragment
#version 460 core

// Must match the reads in deferred_lighting.shader
layout(location = 0) out vec4 AlbedoOut;    // rgb = albedo (gamma-encoded), a = 1
layout(location = 1) out vec4 NormalOut;    // xyz = world-space normal, w = 1 (same as the prepass)
layout(location = 2) out vec4 MaterialOut;  // r = roughness, g = AO, b = metallic, a = 1: light this pixel
layout(location = 3) out vec4 EmissiveOut;  // rgb = emissive (linear), a = 1

in vec3 v_Normal;
in vec2 v_TexCoords;
in vec3 v_Color;
in mat3 v_TBN;

// Same uniforms and texture units as defaultlit.shader
uniform vec3 u_Albedo;
uniform float u_Metallic;
uniform float u_Roughness;
uniform float u_AO;
uniform vec3 u_EmissiveFactor;

#include "alpha_test.glsl"  // Also has the albedo texture
layout(binding = 1) uniform sampler2D u_NormalTexture;
uniform bool u_UseNormalMap;
layout(binding = 2) uniform sampler2D u_MetallicRoughnessTexture;
uniform bool u_UseMetallicRoughnessTexture;
layout(binding = 3) uniform sampler2D u_AOTexture;
uniform bool u_UseAOTexture;
layout(binding = 4) uniform sampler2D u_EmissiveTexture;
uniform bool u_UseEmissiveTexture;

void main()
{
    TestAlpha(v_TexCoords);

    vec3 N = normalize(v_Normal);
    if (u_UseNormalMap)
    {
        vec3 normalMap = texture(u_NormalTexture, v_TexCoords).rgb * 2.0 - 1.0;
        N = normalize(v_TBN * normalMap);
    }
    if (!gl_FrontFacing)
        N = -N;

    vec3 albedo = u_Albedo * v_Color;
    if (u_UseAlbedoTexture)
        albedo *= pow(texture(u_AlbedoTexture, v_TexCoords).rgb, vec3(2.2));

    float metallic = u_Metallic;
    float roughness = u_Roughness;
    if (u_UseMetallicRoughnessTexture)
    {
        vec3 mr = texture(u_MetallicRoughnessTexture, v_TexCoords).rgb;
        roughness = max(roughness * mr.g, 0.05);
        metallic *= mr.b;
    }

    float ao = u_AO;
    if (u_UseAOTexture)
        ao *= texture(u_AOTexture, v_TexCoords).r;

    vec3 emissive = u_EmissiveFactor;
    if (u_UseEmissiveTexture)
        emissive *= pow(texture(u_EmissiveTexture, v_TexCoords).rgb, vec3(2.2));

    // 8 bits are too few for dark linear colors. Gamma encoding spends more of them there
    AlbedoOut = vec4(pow(albedo, vec3(1.0 / 2.2)), 1.0);
    NormalOut = vec4(N, 1.0);
    MaterialOut = vec4(roughness, ao, metallic, 1.0);
    EmissiveOut = vec4(emissive, 1.0);
}
```

Instanced objects are a special case. `instanced.shader` has its own simple lighting, which the G-buffer cannot describe. We keep drawing them forward. But they should be in the depth and normal textures, because those must describe everything opaque. So they write a normal, and an alpha of 0 in the material tells the lighting pass to skip them. The shader still writes zeros to the other outputs, because an enabled output that is not written has an undefined value.

**Create `VizEngine/src/resources/shaders/gbuffer_instanced.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 47: G-buffer pass for instanced objects
layout(location = 0) in vec4 aPos;
layout(location = 1) in vec3 aNormal;

// Per-instance model matrix, same locations as instanced.shader (Chapter 35)
layout(location = 6) in vec4 aInstanceModel0;
layout(location = 7) in vec4 aInstanceModel1;
layout(location = 8) in vec4 aInstanceModel2;
layout(location = 9) in vec4 aInstanceModel3;

out vec3 v_Normal;

uniform mat4 u_View;
uniform mat4 u_Projection;

// Keep the position math identical to instanced.shader, their forward pass compares depths
invariant gl_Position;

void main()
{
    mat4 instanceModel = mat4(
        aInstanceModel0,
        aInstanceModel1,
        aInstanceModel2,
        aInstanceModel3
    );

    vec4 worldPos = instanceModel * aPos;

    // Same normal as instanced.shader (sufficient for uniform scaling)
    v_Normal = normalize(mat3(instanceModel) * aNormal);

    gl_Position = u_Projection * u_View * worldPos;
}


#shader fragment
#version 460 core

// Same layout as gbuffer.shader
layout(location = 0) out vec4 AlbedoOut;
layout(location = 1) out vec4 NormalOut;
layout(location = 2) out vec4 MaterialOut;
layout(location = 3) out vec4 EmissiveOut;

in vec3 v_Normal;

void main()
{
    // Instanced objects have a lighting model of their own (instanced.shader), so they are drawn forward
    // after the lighting pass. Here they only leave their depth and normal: alpha 0 means "do not light"
    AlbedoOut = vec4(0.0);
    NormalOut = vec4(normalize(v_Normal), 1.0);
    MaterialOut = vec4(0.0);
    EmissiveOut = vec4(0.0);
}
```

---

## Step 4: The Lighting Shader

**Create `VizEngine/src/resources/shaders/deferred_lighting.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 47: lights every G-buffer pixel once, in screen space
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

// Units 0-4 hold the material textures in the forward shader. Here they hold the G-buffer, 3 stays free
layout(binding = 0) uniform sampler2D u_GAlbedo;
layout(binding = 1) uniform sampler2D u_GNormal;
layout(binding = 2) uniform sampler2D u_GMaterial;
layout(binding = 4) uniform sampler2D u_GEmissive;
layout(binding = 12) uniform sampler2D u_DepthTexture;

uniform mat4 u_InvViewProjection;
uniform mat4 u_LightSpaceMatrix;

// Camera, lights, shadows, IBL and the BRDF
#include "pbr_lighting.glsl"

void main()
{
    ivec2 pixel = ivec2(gl_FragCoord.xy);

    // Background, or an object that is drawn forward later
    vec4 material = texelFetch(u_GMaterial, pixel, 0);
    if (material.a < 0.5)
        discard;

    // World position from the pixel and its depth
    float depth = texelFetch(u_DepthTexture, pixel, 0).r;
    vec2 uv = gl_FragCoord.xy / vec2(textureSize(u_DepthTexture, 0));
    vec4 worldPos = u_InvViewProjection * vec4(vec3(uv, depth) * 2.0 - 1.0, 1.0);
    worldPos /= worldPos.w;

    Surface surface;
    surface.WorldPos = worldPos.xyz;
    surface.Normal = normalize(texelFetch(u_GNormal, pixel, 0).xyz);
    surface.Albedo = pow(texelFetch(u_GAlbedo, pixel, 0).rgb, vec3(2.2));
    surface.Metallic = material.b;
    surface.Roughness = material.r;
    surface.AO = material.g;
    surface.Emissive = texelFetch(u_GEmissive, pixel, 0).rgb;
    surface.FragPosLightSpace = u_LightSpaceMatrix * worldPos;

    FragColor = vec4(ComputeLighting(surface), 1.0);
}
```

`texelFetch` reads one exact texel, without filtering. The G-buffer has the size of the screen, so each fragment reads its own pixel.

`discard` leaves the clear color in place for the background. The skybox is drawn over it later.

The light tiles work without any change: `ComputeLighting()` finds the tile with `gl_FragCoord`, which means the same thing in a fullscreen pass.

---

## Step 5: Open Up the Forward Paths

`DeferredRenderPath` will do four things that exist already: set the lighting uniforms, draw instanced objects, cull lights and pass the tiles to a shader. We make them `protected`, and split two functions so that each part can be called alone.

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h
 // Chapter 43: Forward rendering strategy (refactored from SandboxApp).
 // Chapter 45: Uses the depth of the prepass when one ran.
+// Chapter 47: Helpers are protected, the deferred path draws some objects forward.

 #pragma once

...
 		const char* GetName() const override { return "Forward"; }

-	private:
+	protected:
 		/**
 		 * Setup the default lit shader with camera, lights, shadows, and IBL.
 		 */
 		void SetupLighting(const RenderPassData& data);

+		/**
+		 * Set the uniforms of pbr_lighting.glsl that do not go through a material (Chapter 47).
+		 */
+		void UploadLighting(Shader& shader, const RenderPassData& data);
+
+		/**
+		 * Render all instanced objects (Chapter 47: split from RenderOpaqueObjects).
+		 */
+		void RenderInstancedObjects(const RenderPassData& data);
+
+	private:
+
 		/**
 		 * Render opaque and instanced scene objects.
 		 */
```

`SetupLighting()` did two jobs: it set uniforms on the shader, and it gave textures to the material. The first job works for any shader that includes `pbr_lighting.glsl`, so it becomes `UploadLighting()`.

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 		// Camera matrices — set directly on shader (not through material parameter map)
 		shader->SetMatrix4fv("u_View", data.CameraPtr->GetViewMatrix());
 		shader->SetMatrix4fv("u_Projection", data.CameraPtr->GetProjectionMatrix());
-		shader->SetVec3("u_ViewPos", data.CameraPtr->GetPosition());
+		UploadLighting(*shader, data);
+
+		// Shadow map and IBL textures go through the material (texture slots)
+		if (data.Shadow.Valid && data.Shadow.ShadowMap)
+			material.SetShadowMap(data.Shadow.ShadowMap);
+
+		const bool iblValid = data.UseIBL && data.IrradianceMap && data.PrefilteredMap && data.BRDFLut;
+		material.SetUseIBL(iblValid);
+		if (iblValid)
+		{
+			material.SetIrradianceMap(data.IrradianceMap);
+			material.SetPrefilteredMap(data.PrefilteredMap);
+			material.SetBRDFLUT(data.BRDFLut);
+		}
+
+		// Lower hemisphere fallback — via material (stored as vec3/float, no matrix risk)
+		material.SetLowerHemisphereColor(data.LowerHemisphereColor);
+		material.SetLowerHemisphereIntensity(data.LowerHemisphereIntensity);
+	}
+
+	void ForwardRenderPath::UploadLighting(Shader& shader, const RenderPassData& data)
+	{
+		shader.SetVec3("u_ViewPos", data.CameraPtr->GetPosition());

 		// Point lights — SSBO already uploaded + bound by SceneRenderer before Execute().
 		// Just tell the shader how many entries are valid.
 		if (data.Lights)
 		{
-			shader->SetInt("u_PointLightCount", data.Lights->GetPointLightCount());
+			shader.SetInt("u_PointLightCount", data.Lights->GetPointLightCount());
 		}
 		else
 		{
-			shader->SetInt("u_PointLightCount", 0);
+			shader.SetInt("u_PointLightCount", 0);
 		}

 		// Directional light — single light, cheap to upload as uniforms.
 		if (data.Lights && data.Lights->HasDirectionalLight())
 		{
 			const auto& dl = data.Lights->GetDirectionalLight();
-			shader->SetBool("u_UseDirLight", true);
-			shader->SetVec3("u_DirLightDirection", dl.GetDirection());
-			shader->SetVec3("u_DirLightColor", dl.Diffuse);
+			shader.SetBool("u_UseDirLight", true);
+			shader.SetVec3("u_DirLightDirection", dl.GetDirection());
+			shader.SetVec3("u_DirLightColor", dl.Diffuse);
 		}
 		else
 		{
-			shader->SetBool("u_UseDirLight", false);
+			shader.SetBool("u_UseDirLight", false);
 		}

-		// Shadow mapping — lightSpaceMatrix directly on shader, texture via material
+		// Shadow mapping
 		if (data.Shadow.Valid && data.Shadow.ShadowMap)
-		{
-			shader->SetMatrix4fv("u_LightSpaceMatrix", data.Shadow.LightSpaceMatrix);
-			material.SetShadowMap(data.Shadow.ShadowMap);
-		}
+			shader.SetMatrix4fv("u_LightSpaceMatrix", data.Shadow.LightSpaceMatrix);

-		// IBL — textures via material (texture slots), scalar uniforms directly on shader
-		bool iblValid = data.UseIBL && data.IrradianceMap && data.PrefilteredMap && data.BRDFLut;
-		material.SetUseIBL(iblValid);
+		// IBL
+		const bool iblValid = data.UseIBL && data.IrradianceMap && data.PrefilteredMap && data.BRDFLut;
+		shader.SetFloat("u_IBLIntensity", iblValid ? data.IBLIntensity : 0.0f);
 		if (iblValid)
-		{
-			material.SetIrradianceMap(data.IrradianceMap);
-			material.SetPrefilteredMap(data.PrefilteredMap);
-			material.SetBRDFLUT(data.BRDFLut);
-			shader->SetFloat("u_MaxReflectionLOD", 4.0f);
-			shader->SetFloat("u_IBLIntensity", data.IBLIntensity);
-		}
-		else
-		{
-			shader->SetFloat("u_IBLIntensity", 0.0f);
-		}
-
-		// Lower hemisphere fallback — via material (stored as vec3/float, no matrix risk)
-		material.SetLowerHemisphereColor(data.LowerHemisphereColor);
-		material.SetLowerHemisphereIntensity(data.LowerHemisphereIntensity);
+			shader.SetFloat("u_MaxReflectionLOD", 4.0f);
 	}

 	void ForwardRenderPath::RenderOpaqueObjects(const RenderPassData& data)
 	{
 		auto& scene = *data.ScenePtr;

-		// Separate opaque and instanced objects (transparent ones wait for ExecuteTransparent)
+		// Opaque objects first (transparent ones wait for ExecuteTransparent)
 		std::vector<size_t> opaqueIndices;
-		std::vector<size_t> instancedIndices;

 		for (size_t i = 0; i < scene.Size(); i++)
 		{
 			auto& obj = scene[i];
 			if (!obj.Active || !obj.MeshPtr) continue;

-			if (obj.InstanceCount > 0)
-				instancedIndices.push_back(i);
-			else if (!obj.IsTransparent())
+			if (obj.InstanceCount <= 0 && !obj.IsTransparent())
 				opaqueIndices.push_back(i);
 		}

...
 			RenderSingleObject(scene[idx], data);
 		}
 		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 42c)

-		// Render instanced objects
-		for (size_t idx : instancedIndices)
+		RenderInstancedObjects(data);
+	}
+
+	void ForwardRenderPath::RenderInstancedObjects(const RenderPassData& data)
+	{
+		for (auto& obj : *data.ScenePtr)
 		{
-			RenderInstancedObject(scene[idx], data);
+			if (obj.Active && obj.MeshPtr && obj.InstanceCount > 0)
+				RenderInstancedObject(obj, data);
 		}
 	}

```

In the Forward+ path, `CullLights()` gets the depth texture as a parameter:

**Update `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h
 // Chapter 46: Forward rendering with tile-based light culling in a compute shader.
+// Chapter 47: Culling takes any depth texture, so the deferred path can use it too.

 #pragma once

...
 		const char* GetName() const override { return "Forward+"; }

-	private:
+	protected:
 		/**
 		 * Fill the light list of every tile.
-		 * @return False when there is no prepass depth to cull against
+		 * @param depthTexture Finished depth of the opaque objects, may be null
+		 * @return False when there is no depth to cull against
+		 */
+		bool CullLights(const RenderPassData& data, const std::shared_ptr<Texture>& depthTexture);
+
+		/**
+		 * Tell a shader that includes pbr_lighting.glsl to use the lists for opaque objects.
 		 */
-		bool CullLights(const RenderPassData& data);
+		void UploadTiles(Shader& shader);

+		bool m_LightsCulled = false;  // This frame
+
+	private:
 		std::unique_ptr<Shader> m_CullingShader;
 		std::unique_ptr<ShaderStorageBuffer> m_TileBuffer;

...
 		int m_TileCountX = 0;
 		int m_WordsPerTile = 0;       // 32 lights per word
 		int m_TransparentOffset = 0;  // First word of the lists for transparent objects
-		bool m_LightsCulled = false;  // This frame
 		bool m_ShowHeatmap = false;   // Color each pixel by the number of lights in its tile
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.cpp`:**

```diff
 	{
 		if (!data.CameraPtr || !data.RendererPtr || !data.Material) return;

-		m_LightsCulled = CullLights(data);
+		const bool hasPrepass = data.Prepass && data.Prepass->Valid;
+		m_LightsCulled = CullLights(data, hasPrepass ? data.Prepass->DepthTexture : nullptr);

 		auto shader = data.Material->GetShader();
 		shader->Bind();
-		shader->SetBool("u_UseLightTiles", m_LightsCulled);
+		UploadTiles(*shader);
+
+		ForwardRenderPath::Execute(data);
+	}
+
+	void ForwardPlusRenderPath::UploadTiles(Shader& shader)
+	{
+		shader.SetBool("u_UseLightTiles", m_LightsCulled);
 		if (m_LightsCulled)
 		{
 			m_TileBuffer->Bind(kTileBufferBinding);
-			shader->SetInt("u_TileCountX", m_TileCountX);
-			shader->SetInt("u_WordsPerTile", m_WordsPerTile);
-			shader->SetInt("u_TileListOffset", 0);
-			shader->SetBool("u_ShowLightHeatmap", m_ShowHeatmap);
+			shader.SetInt("u_TileCountX", m_TileCountX);
+			shader.SetInt("u_WordsPerTile", m_WordsPerTile);
+			shader.SetInt("u_TileListOffset", 0);
+			shader.SetBool("u_ShowLightHeatmap", m_ShowHeatmap);
 		}
-
-		ForwardRenderPath::Execute(data);
 	}

 	void ForwardPlusRenderPath::ExecuteTransparent(const RenderPassData& data)
...
 		m_LightsCulled = false;
 	}

-	bool ForwardPlusRenderPath::CullLights(const RenderPassData& data)
+	bool ForwardPlusRenderPath::CullLights(const RenderPassData& data, const std::shared_ptr<Texture>& depthTexture)
 	{
-		if (!data.Lights || !data.Prepass || !data.Prepass->Valid) return false;
+		if (!data.Lights || !depthTexture) return false;

 		const int lightCount = data.Lights->GetPointLightCount();
 		const int tileCountY = (m_Height + TileSize - 1) / TileSize;
...

 		// The lights are still bound to binding 0 by SceneRenderer
 		m_TileBuffer->Bind(kTileBufferBinding);
-		data.Prepass->DepthTexture->Bind(TextureSlots::Custom0);
+		depthTexture->Bind(TextureSlots::Custom0);

 		data.RendererPtr->Dispatch(*m_CullingShader, m_TileCountX, tileCountY, 1);

...
 		data.RendererPtr->IssueMemoryBarrier(GL_SHADER_STORAGE_BARRIER_BIT);

 		// This depth texture is attached to the framebuffer of the main pass, so take it off the texture unit
-		data.Prepass->DepthTexture->Unbind();
+		depthTexture->Unbind();
 		return true;
 	}

```

---

## Step 6: Hand Over the HDR Textures

The new path builds framebuffers around the HDR textures. `Framebuffer` does not give its attachments away, so `SceneRenderer` passes them along. The lighting pass also needs a `FullscreenQuad`, which `SceneRenderer` will own. And the enum gets its third path.

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/RenderPassData.h
 // Chapter 43: Shared data structures for the multi-pass rendering pipeline.
 // Chapter 44: Light data replaced with LightManager pointer (SSBO-backed).
+// Chapter 47: The textures of the target framebuffer, for paths that build framebuffers of their own.

 #pragma once

...
 	class Skybox;
+	class FullscreenQuad;
 	class LightManager;
...
 		Forward,
-		ForwardPlus
+		ForwardPlus,
+		Deferred
 	};
...

 		// Target framebuffer for HDR output
 		std::shared_ptr<Framebuffer> TargetFramebuffer;
+		std::shared_ptr<Texture> TargetColor;         // Its color attachment (Chapter 47)
+		std::shared_ptr<Texture> TargetDepthStencil;  // Its depth-stencil attachment (Chapter 47)

 		// Shared rendering resources
 		std::shared_ptr<PBRMaterial> Material;
 		std::shared_ptr<Shader> InstancedShader;      // For instanced objects (Chapter 35)
+		std::shared_ptr<FullscreenQuad> Quad;
```

`RenderPath` needs one more question. The G-buffer contains depth and normals, the same things that the prepass writes. So a path with a G-buffer never needs a prepass, not even when the application turned it on.

**Update `VizEngine/src/VizEngine/Renderer/RenderPath.h`:**

```diff
 // Chapter 43: Abstract base class for rendering strategies.
 // Chapter 46: A type for each path, the request for a prepass, and a debug UI.
+// Chapter 47: A path can bring its own depth.

 #pragma once

...
 		 * For Forward: renders all opaque objects with full lighting.
 		 * For Forward+: dispatches light culling, then renders with per-tile lights.
+		 * For Deferred: fills G-buffer, then runs lighting pass.
 		 * @param data All data needed for rendering (scene, camera, lights, etc.)
 		 */
...
 		 * Forward: false (it works without one)
 		 * Forward+: true (always, for tile-based light culling)
+		 * Deferred: false (G-buffer provides depth/normals)
 		 */
 		virtual bool NeedsDepthPrepass() const = 0;

+		/**
+		 * Whether this path provides G-buffer depth (avoiding redundant prepass).
+		 * Only Deferred returns true.
+		 */
+		virtual bool ProvidesGBufferDepth() const { return false; }
+
 		/**
 		 * Handle framebuffer resize.
...
 		/**
-		 * Render path-specific debug UI (e.g., a tile heatmap).
+		 * Render path-specific debug UI (e.g., G-buffer visualization, tile heatmap).
 		 */
 		virtual void OnImGuiDebug() {}
```

---

## Step 7: DeferredRenderPath

### Several outputs in Framebuffer

A new framebuffer writes only to its first color texture (**Chapter 27**). `SetDrawBuffers()` tells OpenGL how many of the attached textures receive an output of the shader:

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.h`:**

```diff
 		/**
+		 * Configure which color attachments are active for rendering (MRT).
+		 * Must be called after attaching multiple color textures.
+		 * @param attachmentCount Number of color attachments to enable (1-8)
+		 */
+		void SetDrawBuffers(int attachmentCount);
+
+		/**
 		 * Get the width of the framebuffer.
```

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp`:**

```diff
+	void Framebuffer::SetDrawBuffers(int attachmentCount)
+	{
+		if (attachmentCount < 1 || attachmentCount > 8)
+		{
+			VP_CORE_ERROR("Framebuffer: Draw buffer count {} out of range [1-8]", attachmentCount);
+			return;
+		}
+
+		GLenum attachments[8] = {
+			GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1,
+			GL_COLOR_ATTACHMENT2, GL_COLOR_ATTACHMENT3,
+			GL_COLOR_ATTACHMENT4, GL_COLOR_ATTACHMENT5,
+			GL_COLOR_ATTACHMENT6, GL_COLOR_ATTACHMENT7
+		};
+
+		Bind();
+		glDrawBuffers(attachmentCount, attachments);
+
+		VP_CORE_INFO("Framebuffer {}: Set {} draw buffers", m_fbo, attachmentCount);
+	}
+
 	bool Framebuffer::IsComplete() const
```

OpenGL wants a list with one entry for each output of the shader. We always use the attachments in order, so output 0 goes to color texture 0, output 1 to color texture 1, and so on. The setting belongs to the framebuffer object, so one call after attaching the textures is enough.

### The render path

**Create `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h
// Chapter 47: Deferred rendering. Materials go into a G-buffer, lighting happens in screen space.

#pragma once

#include "ForwardPlusRenderPath.h"
#include <memory>

namespace VizEngine
{
	/**
	 * Deferred rendering path.
	 *
	 *   1. Geometry pass: every opaque object writes its material, normal and depth, no lighting
	 *   2. Light culling: the tiles of Forward+, with the depth of the G-buffer
	 *   3. Lighting pass: one fullscreen quad lights each pixel once
	 *   4. Forward pass: instanced objects, and later the transparent ones
	 *
	 * It extends ForwardPlusRenderPath because steps 2 and 4 are the ones from there.
	 */
	class VizEngine_API DeferredRenderPath : public ForwardPlusRenderPath
	{
	public:
		DeferredRenderPath();
		~DeferredRenderPath() override;

		void OnAttach(int width, int height) override;
		void OnDetach() override;
		void Execute(const RenderPassData& data) override;
		bool NeedsDepthPrepass() const override { return false; }
		bool ProvidesGBufferDepth() const override { return true; }
		void OnImGuiDebug() override;
		const char* GetName() const override { return "Deferred"; }

	private:
		/**
		 * (Re)create both framebuffers when the target textures have changed, e.g. after a resize.
		 */
		bool UpdateFramebuffers(const RenderPassData& data);

		void GeometryPass(const RenderPassData& data);
		void LightingPass(const RenderPassData& data);

		std::unique_ptr<Shader> m_GeometryShader;
		std::unique_ptr<Shader> m_GeometryInstancedShader;
		std::unique_ptr<Shader> m_LightingShader;

		// G-buffer
		std::unique_ptr<Framebuffer> m_GBuffer;
		std::shared_ptr<Texture> m_AlbedoTexture;
		std::shared_ptr<Texture> m_NormalTexture;     // Same format as in the prepass (Chapter 45)
		std::shared_ptr<Texture> m_MaterialTexture;   // Roughness, AO, metallic, and whether to light the pixel
		std::shared_ptr<Texture> m_EmissiveTexture;   // Linear, can be brighter than 1
		std::shared_ptr<Texture> m_DepthTexture;      // Shared with the HDR framebuffer

		// HDR color without depth: the lighting pass reads the depth texture, so it must not be attached
		std::unique_ptr<Framebuffer> m_LightingFramebuffer;
		std::shared_ptr<Texture> m_TargetColor;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp

#include "DeferredRenderPath.h"
#include "PBRMaterial.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Framebuffer.h"
#include "VizEngine/OpenGL/FullscreenQuad.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Core/Mesh.h"
#include "VizEngine/Core/Scene.h"
#include "VizEngine/Core/SceneObject.h"
#include "VizEngine/Log.h"

#include "imgui.h"
#include <glad/glad.h>
#include <exception>
#include <utility>

namespace VizEngine
{
	DeferredRenderPath::DeferredRenderPath() = default;
	DeferredRenderPath::~DeferredRenderPath() = default;

	void DeferredRenderPath::OnAttach(int width, int height)
	{
		// Loads the culling shader and sets m_IsValid
		ForwardPlusRenderPath::OnAttach(width, height);
		if (!m_IsValid) return;

		try
		{
			m_GeometryShader = std::make_unique<Shader>("resources/shaders/gbuffer.shader");
			m_GeometryInstancedShader = std::make_unique<Shader>("resources/shaders/gbuffer_instanced.shader");
			m_LightingShader = std::make_unique<Shader>("resources/shaders/deferred_lighting.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("DeferredRenderPath: Failed to load shaders: {}", e.what());
			m_IsValid = false;
			return;
		}

		VP_CORE_INFO("DeferredRenderPath attached");
	}

	void DeferredRenderPath::OnDetach()
	{
		m_GeometryShader.reset();
		m_GeometryInstancedShader.reset();
		m_LightingShader.reset();
		m_GBuffer.reset();
		m_LightingFramebuffer.reset();
		m_AlbedoTexture.reset();
		m_NormalTexture.reset();
		m_MaterialTexture.reset();
		m_EmissiveTexture.reset();
		m_DepthTexture.reset();
		m_TargetColor.reset();

		ForwardPlusRenderPath::OnDetach();
	}

	bool DeferredRenderPath::UpdateFramebuffers(const RenderPassData& data)
	{
		if (!data.TargetColor || !data.TargetDepthStencil) return false;
		if (m_GBuffer && m_TargetColor == data.TargetColor && m_DepthTexture == data.TargetDepthStencil)
			return true;

		m_TargetColor = data.TargetColor;
		m_DepthTexture = data.TargetDepthStencil;
		const int width = m_TargetColor->GetWidth();
		const int height = m_TargetColor->GetHeight();

		m_AlbedoTexture = std::make_shared<Texture>(width, height, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
		m_NormalTexture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
		m_MaterialTexture = std::make_shared<Texture>(width, height, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
		m_EmissiveTexture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
		// As in the prepass: a blend of two normals belongs to neither surface
		m_NormalTexture->SetFilter(GL_NEAREST, GL_NEAREST);

		m_GBuffer = std::make_unique<Framebuffer>(width, height);
		m_GBuffer->AttachColorTexture(m_AlbedoTexture, 0);
		m_GBuffer->AttachColorTexture(m_NormalTexture, 1);
		m_GBuffer->AttachColorTexture(m_MaterialTexture, 2);
		m_GBuffer->AttachColorTexture(m_EmissiveTexture, 3);
		m_GBuffer->AttachDepthStencilTexture(m_DepthTexture);
		m_GBuffer->SetDrawBuffers(4);

		m_LightingFramebuffer = std::make_unique<Framebuffer>(width, height);
		m_LightingFramebuffer->AttachColorTexture(m_TargetColor, 0);

		if (!m_GBuffer->IsComplete() || !m_LightingFramebuffer->IsComplete())
		{
			VP_CORE_ERROR("DeferredRenderPath: Framebuffer not complete!");
			m_GBuffer.reset();
			m_LightingFramebuffer.reset();
			return false;
		}
		return true;
	}

	void DeferredRenderPath::Execute(const RenderPassData& data)
	{
		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material || !data.Quad) return;

		if (!UpdateFramebuffers(data))
		{
			// Without a G-buffer the forward path still gives the right image
			ForwardPlusRenderPath::Execute(data);
			return;
		}

		auto& renderer = *data.RendererPtr;

		GeometryPass(data);
		m_LightsCulled = CullLights(data, m_DepthTexture);
		LightingPass(data);

		// From here on everything is drawn forward, on top of the lit image.
		// The instanced objects are in the depth buffer already, as after a prepass (Chapter 45)
		data.TargetFramebuffer->Bind();
		renderer.SetDepthFunc(GL_LEQUAL);
		renderer.SetDepthMask(false);
		RenderInstancedObjects(data);
		renderer.SetDepthMask(true);
		renderer.SetDepthFunc(GL_LESS);

		// ExecuteTransparent() expects these from Execute()
		SetupLighting(data);
		UploadTiles(*data.Material->GetShader());
	}

	void DeferredRenderPath::GeometryPass(const RenderPassData& data)
	{
		auto& scene = *data.ScenePtr;
		auto& renderer = *data.RendererPtr;
		auto& shader = *m_GeometryShader;

		m_GBuffer->Bind();

		// Clears all four color textures. Alpha 0 in the material texture marks the background
		const float empty[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
		renderer.Clear(empty);

		const glm::mat4& view = data.CameraPtr->GetViewMatrix();
		const glm::mat4& projection = data.CameraPtr->GetProjectionMatrix();

		shader.Bind();
		shader.SetMatrix4fv("u_View", view);
		shader.SetMatrix4fv("u_Projection", projection);

		auto bindMap = [&shader](const char* toggle, const std::shared_ptr<Texture>& texture, int slot)
		{
			shader.SetBool(toggle, texture != nullptr);
			if (texture)
				texture->Bind(slot);
		};

		for (auto& obj : scene)
		{
			if (!obj.Active || !obj.MeshPtr) continue;
			if (obj.InstanceCount > 0 || obj.IsTransparent()) continue;

			// Same limits as PBRMaterial
			shader.SetVec3("u_Albedo", glm::vec3(obj.Color));
			shader.SetFloat("u_Metallic", glm::clamp(obj.Metallic, 0.0f, 1.0f));
			shader.SetFloat("u_Roughness", glm::clamp(obj.Roughness, 0.05f, 1.0f));
			shader.SetFloat("u_AO", glm::clamp(obj.AO, 0.0f, 1.0f));
			shader.SetVec3("u_EmissiveFactor", glm::max(obj.EmissiveFactor, glm::vec3(0.0f)));

			obj.BindAlpha(shader);  // Also binds the albedo texture (Chapter 42c)
			bindMap("u_UseNormalMap", obj.NormalTexturePtr, TextureSlots::Normal);
			bindMap("u_UseMetallicRoughnessTexture", obj.MetallicRoughnessTexturePtr, TextureSlots::MetallicRoughness);
			bindMap("u_UseAOTexture", obj.OcclusionTexturePtr, TextureSlots::AO);
			bindMap("u_UseEmissiveTexture", obj.EmissiveTexturePtr, TextureSlots::Emissive);

			const glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
			shader.SetMatrix4fv("u_Model", model);
			shader.SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));

			obj.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
			obj.MeshPtr->Bind();
			renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), shader);
		}
		renderer.DisableFaceCulling();

		// Without an instanced shader nobody draws their color, so they must not leave depth either
		if (!data.InstancedShader) return;

		m_GeometryInstancedShader->Bind();
		m_GeometryInstancedShader->SetMatrix4fv("u_View", view);
		m_GeometryInstancedShader->SetMatrix4fv("u_Projection", projection);

		for (auto& obj : scene)
		{
			if (!obj.Active || !obj.MeshPtr || obj.InstanceCount <= 0) continue;

			obj.MeshPtr->Bind();
			renderer.DrawInstanced(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(),
				*m_GeometryInstancedShader, obj.InstanceCount);
		}
	}

	void DeferredRenderPath::LightingPass(const RenderPassData& data)
	{
		auto& renderer = *data.RendererPtr;
		auto& shader = *m_LightingShader;

		m_LightingFramebuffer->Bind();
		renderer.ClearColor(data.ClearColor);
		renderer.DisableDepthTest();

		shader.Bind();
		shader.SetMatrix4fv("u_InvViewProjection", glm::inverse(data.CameraPtr->GetViewProjectionMatrix()));
		UploadLighting(shader, data);
		UploadTiles(shader);

		// What PBRMaterial does for the forward shader
		const bool iblValid = data.UseIBL && data.IrradianceMap && data.PrefilteredMap && data.BRDFLut;
		shader.SetBool("u_UseIBL", iblValid);
		if (iblValid)
		{
			data.IrradianceMap->Bind(TextureSlots::Irradiance);
			data.PrefilteredMap->Bind(TextureSlots::Prefiltered);
			data.BRDFLut->Bind(TextureSlots::BRDF_LUT);
		}
		if (data.Shadow.Valid && data.Shadow.ShadowMap)
			data.Shadow.ShadowMap->Bind(TextureSlots::ShadowMap);
		shader.SetVec3("u_LowerHemisphereColor", data.LowerHemisphereColor);
		shader.SetFloat("u_LowerHemisphereIntensity", glm::clamp(data.LowerHemisphereIntensity, 0.0f, 1.0f));

		const std::pair<const Texture*, int> gBuffer[] = {
			{ m_AlbedoTexture.get(), TextureSlots::Albedo },
			{ m_NormalTexture.get(), TextureSlots::Normal },
			{ m_MaterialTexture.get(), TextureSlots::MetallicRoughness },
			{ m_EmissiveTexture.get(), TextureSlots::Emissive },
			{ m_DepthTexture.get(), TextureSlots::Custom0 }
		};
		for (const auto& [texture, slot] : gBuffer)
			texture->Bind(slot);

		data.Quad->Render();

		// All five are attachments of the passes that follow, now or in the next frame
		for (const auto& [texture, slot] : gBuffer)
		{
			glActiveTexture(GL_TEXTURE0 + slot);
			texture->Unbind();
		}

		renderer.EnableDepthTest();
	}

	void DeferredRenderPath::OnImGuiDebug()
	{
		ForwardPlusRenderPath::OnImGuiDebug();
		if (!m_GBuffer) return;

		ImGui::Begin("G-Buffer");
		const float width = 320.0f;
		const float height = width * m_GBuffer->GetHeight() / m_GBuffer->GetWidth();
		auto show = [&](const char* label, const Texture& texture)
		{
			ImGui::Text("%s", label);
			// OpenGL textures start at the bottom, ImGui images at the top
			ImGui::Image(reinterpret_cast<void*>(static_cast<uintptr_t>(texture.GetID())),
				ImVec2(width, height), ImVec2(0, 1), ImVec2(1, 0));
		};
		show("Albedo", *m_AlbedoTexture);
		show("World normals", *m_NormalTexture);
		show("Roughness (red), AO (green), metallic (blue)", *m_MaterialTexture);
		show("Emissive", *m_EmissiveTexture);
		ImGui::End();
	}
}
```

`Execute()` reads like the plan from the Background section. Some details are worth a look:

- **Framebuffers are created on demand.** `UpdateFramebuffers()` compares the textures it gets with the ones it used last. After a resize, `SceneRenderer` creates new HDR textures, and the G-buffer follows in the next frame.
- **The depth test is off for the lighting pass.** The quad must cover every pixel, whatever is in the scene.
- **Every G-buffer texture is unbound after use.** In the next frame they are attachments again, while `gbuffer.shader` samples from the same texture units.
- **Instanced objects use `GL_LEQUAL`** and do not write depth, like the main pass after a prepass in Chapter 45. Their depth is already there. This works because `gbuffer_instanced.shader` declares `invariant gl_Position`.
- **Transparent objects need no new code.** `ExecuteTransparent()` is inherited from Forward+, with its own light lists. It only expects the lighting uniforms to be set, so `Execute()` sets them at the end.
- **If something is missing, the image is still right.** Without framebuffers the path shades forward. Without its shaders it is not valid, and `SceneRenderer` falls back to Forward, as we built it in Chapter 46.

---

## Step 8: Wire SceneRenderer

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class Texture;
 	class Framebuffer;
+	class FullscreenQuad;
 	class PBRMaterial;
...
-	 *   3. Main render path (Forward / Forward+)
+	 *   3. Main render path (Forward / Forward+ / Deferred)
 	 *   4. Skybox
...
 		// Shared rendering resources (set externally)
 		std::shared_ptr<PBRMaterial> m_PBRMaterial;
+		std::shared_ptr<FullscreenQuad> m_FullscreenQuad;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "RenderPath.h"
 #include "ForwardRenderPath.h"
 #include "ForwardPlusRenderPath.h"
+#include "DeferredRenderPath.h"
 #include "ShadowPass.h"
 #include "DepthNormalPrepass.h"
 #include "PostProcessPipeline.h"
...
 #include "VizEngine/OpenGL/Framebuffer.h"
+#include "VizEngine/OpenGL/FullscreenQuad.h"
 #include "VizEngine/Core/Scene.h"
...
 		CreateHDRFramebuffer(width, height);

+		// Create shared fullscreen quad
+		m_FullscreenQuad = std::make_shared<FullscreenQuad>();
+
 		// Create shadow pass
...
 		// =====================================================================
 		const bool pathReady = m_ActivePath && m_ActivePath->IsValid();
 		PrepassOutput prepassOutput;
-		if (pathReady && (m_EnableDepthPrepass || m_ActivePath->NeedsDepthPrepass())
+		// A path with a G-buffer writes its own depth and normals (Chapter 47)
+		const bool wantsPrepass = pathReady && (m_ActivePath->NeedsDepthPrepass()
+			|| (m_EnableDepthPrepass && !m_ActivePath->ProvidesGBufferDepth()));
+		if (wantsPrepass
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
 			prepassOutput = m_DepthPrepass->Process(scene, camera, renderer, drawInstanced);
...
 			passData.Shadow = shadowData;
 			passData.Prepass = prepassOutput.Valid ? &prepassOutput : nullptr;
 			passData.TargetFramebuffer = m_HDRFramebuffer;
+			passData.TargetColor = m_HDRColorTexture;
+			passData.TargetDepthStencil = m_HDRDepthTexture;
 			passData.Material = m_PBRMaterial;
 			passData.InstancedShader = m_InstancedShader;
+			passData.Quad = m_FullscreenQuad;
...
 			m_ActivePath = std::make_unique<ForwardPlusRenderPath>();
 			break;
+		case RenderPathType::Deferred:
+			m_ActivePath = std::make_unique<DeferredRenderPath>();
+			break;
 		}

```

The new condition keeps the prepass off. If the prepass switch is on and the path has a G-buffer, drawing the depth twice would be wasted work. That is why the path says so with `ProvidesGBufferDepth()`.

---

## Step 9: Update SandboxApp

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			const bool pathNeedsPrepass = m_SceneRenderer->GetRenderPathType() == VizEngine::RenderPathType::ForwardPlus;
 			if (pathNeedsPrepass)
 				uiManager.Text("Always on: Forward+ needs it");
-			if ((enablePrepass || pathNeedsPrepass) && prepass && prepass->IsValid())
+			const bool pathHasGBuffer = m_SceneRenderer->GetRenderPathType() == VizEngine::RenderPathType::Deferred;
+			if (pathHasGBuffer)
+				uiManager.Text("Not used: Deferred has a G-buffer");
+			if (((enablePrepass && !pathHasGBuffer) || pathNeedsPrepass) && prepass && prepass->IsValid())
 			{
 				auto normals = prepass->GetNormalTexture();
 				float aspect = static_cast<float>(normals->GetWidth()) / static_cast<float>(normals->GetHeight());
...
 		if (m_SceneRenderer)
 		{
 			uiManager.StartWindow("Render Path");
-			const char* const paths[] = { "Forward", "Forward+" };
+			const char* const paths[] = { "Forward", "Forward+", "Deferred" };
 			int path = static_cast<int>(m_SceneRenderer->GetRenderPathType());
-			if (uiManager.Combo("Path", &path, paths, 2))
+			if (uiManager.Combo("Path", &path, paths, 3))
 				m_SceneRenderer->SetRenderPath(static_cast<VizEngine::RenderPathType>(path));
 			uiManager.EndWindow();

```

---

## Step 10: Update Build Files

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/PostProcessPipeline.cpp
     src/VizEngine/Renderer/ForwardRenderPath.cpp
     src/VizEngine/Renderer/ForwardPlusRenderPath.cpp
+    src/VizEngine/Renderer/DeferredRenderPath.cpp
     src/VizEngine/Renderer/SceneRenderer.cpp
     src/VizEngine/Renderer/LightManager.cpp
...
     src/VizEngine/Renderer/PostProcessPipeline.h
     src/VizEngine/Renderer/ForwardRenderPath.h
     src/VizEngine/Renderer/ForwardPlusRenderPath.h
+    src/VizEngine/Renderer/DeferredRenderPath.h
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

1. **Switch Path to Deferred** in the **Render Path** panel. The scene looks the same.
2. **Look at the G-Buffer panel.** It shows the albedo without any light, the world normals, the material, and the emissive light. The last one is black except for the small display on the Water Bottle.
3. **Lower the alpha of an object.** It disappears from the G-buffer, but it is still in the scene, drawn forward.
4. **Turn on Show Instancing Demo.** The cubes show up in the normals, but not in the albedo.
5. **Set Small Lights to 300 and turn on Light Heatmap.** The tiles work as in Forward+.
6. **Select an object.** The outline is still there, because the geometry pass writes the shared depth buffer.
7. **Resize the window.** The scene and the G-Buffer panel follow.

The panel shows the four textures in a small size. RenderDoc (**Chapter 12**) shows them in full size: capture a frame, select the lighting pass, and open its inputs in the **Texture Viewer**. Here they are:

| Albedo | World normals |
|---|---|
| ![The scene in flat colors, without light or shadows, on a black background](../images/47-albedo.png) | ![The same view with normals as colors: green ground, red and purple cube](../images/47-normals.png) |

| Roughness (red), AO (green), metallic (blue) | Emissive |
|---|---|
| ![The same view in strong colors: green ground, yellow duck, turquoise sphere and bottle](../images/47-material.png) | ![Black picture with small blue digits: 2:10 pm and 61 degrees](../images/47-emissive.png) |

The glass pane and the vase are in none of them, because they are transparent. In the material texture, metal is turquoise, because its blue channel is full: the sphere, the body of the bottle and the pattern on the pyramid. The duck is yellow, which means rough, open and not metal. The emissive picture uses another camera, close to the display of the Water Bottle, and the bottle is turned to another angle. From the first camera, the digits would be only a few pixels wide.

![The finished picture from Deferred: the same scene with light, shadows, reflections, the sky and the glass pane](../images/47-final.png)

This is the result of the lighting pass and the passes after it. The light and the shadows are calculated from the four textures and the depth. The sky and the glass come later.

Unlike Forward+, this path does not match Forward to the last bit. Eight-bit colors and roughness are rounded, and the position is recalculated from the depth. In our tests, fewer than 200 of two million pixels differed by more than one step of 255.

### Which path is the fastest?

GPU time of a whole frame, measured as in **Chapter 46**:

| Point lights | Forward with prepass | Forward+ | Deferred |
|---|---|---|---|
| 4 | 0.29 ms | 0.33 ms | 0.31 ms |
| 304 | 0.99 ms | 0.47 ms | 0.47 ms |
| 1028 | 2.82 ms | 0.80 ms | 0.81 ms |

Forward+ and Deferred are equally fast here, because they use the same light culling. Our scene has few triangles, so drawing it twice is cheap for Forward+. With heavy geometry, Deferred has the advantage. On a GPU with slow memory, the large G-buffer is a disadvantage.

| | Forward | Forward+ | Deferred |
|---|---|---|---|
| Many lights | Slow | Fast | Fast |
| Geometry drawn | Once | Twice | Once |
| Memory per pixel | Low | Low + tile lists | High + tile lists |
| Transparent objects | Yes | Yes | Needs a forward pass |
| Different lighting models | Yes | Yes | Hard |
| Material available to later effects | No | No | Yes |

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Normals, material and emissive stay black | Only output 0 is enabled | Call `SetDrawBuffers(4)` |
| Everything is black or flickers in the lighting pass | The depth texture is attached and sampled at once | Draw the lighting into a framebuffer without depth |
| Lighting moves with the camera | Wrong matrix for the position | Use the inverse of `projection * view`, and divide by `w` |
| Dark colors show bands | Linear albedo in 8 bits | Gamma-encode it when writing and decode it when reading |
| Transparent objects are missing or unlit | The lighting uniforms were not set for the forward pass | Call `SetupLighting()` before `ExecuteTransparent()` |
| No outlines, or outlines on top of everything | The geometry pass uses its own depth buffer | Share the depth-stencil texture |
| `Failed to open ... included by` in the log | The `.glsl` file is not next to the shader | Build again, so the resources are copied |

---

## Milestone

**Chapter 47 Complete — Deferred Rendering**

At this point, your engine has:

**A G-buffer** with albedo, normal, material and emissive light, filled in one pass with multiple render targets.

**Lighting in screen space**, with positions calculated from the depth.

**One lighting model for all paths**, in `pbr_lighting.glsl`, through `#include`.

**Three render paths** that you can switch at runtime and that show the same image.

---

## What's Next

All three paths light the scene, but their ambient light is flat: a corner receives as much of it as an open floor.

**Chapter 48: SSAO** darkens the places where little ambient light arrives. It works in screen space from depth and normals. Every path can provide them now, either from the prepass or from the G-buffer.

> **Next:** [Chapter 48: SSAO](48_SSAO.md)

> **Previous:** [Chapter 46: Forward+ Rendering](46_ForwardPlusRendering.md)

> **Index:** [Table of Contents](INDEX.md)
