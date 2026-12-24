\newpage

# Chapter 37: PBR Implementation

Upgrade `defaultlit.shader` from Blinn-Phong to Cook-Torrance PBR for physically accurate material rendering.

---

## Introduction

In **Chapter 36**, we explored the mathematical foundation of Physically Based Rendering: the rendering equation, microfacet theory, and the Cook-Torrance BRDF with its D, F, and G components. Now we'll upgrade our existing `defaultlit.shader` and material system to use these physically-based calculations.

**What we're upgrading:**

| Element | Before (Blinn-Phong, Ch17) | After (Cook-Torrance, Ch37) |
|---------|---------------------------|----------------------------|
| `u_Roughness` math | `mix(256.0, 8.0, u_Roughness)` → shininess | Direct input to GGX/Smith BRDF |
| Normal transform | `mat3(transpose(inverse(u_Model)))` per-vertex | `u_NormalMatrix` pre-computed on CPU |
| TBN / `u_UseNormalMap` | Inherited from Ch34 | Unchanged |
| SceneObject fields | `Roughness` (from Ch15) | `Roughness` + `Metallic` (Metallic is new) |
| Specular model | `pow(dot(N,H), shininess)` | Cook-Torrance BRDF (D × F × G) |
| Base color | `u_ObjectColor` × `u_MainTex` × vertex color | `u_Albedo` × `u_AlbedoTexture` × vertex color, with `u_Alpha` for opacity |
| Color textures | Used as they are stored | Decoded from sRGB to linear values |
| New uniforms | — | `u_Metallic`, `u_AO`, and one set per light |
| Shadows | Inherited from Ch29 | Unchanged |
| Energy conservation | None | Fresnel-based (kS + kD = 1) |
| Lights | Single directional | Directional + 4 point lights |
| Color of the sun | Ambient, diffuse and specular | One color, `Diffuse` |

> [!NOTE]
> The `u_Roughness` uniform name, range [0,1], and `SceneObject::Roughness` field are **unchanged** — only the shader math changes. The `u_NormalMatrix` optimization is the improvement promised in Chapter 17's WARNING note.

---

## Step 0: Update SceneObject

Add `Metallic` to `SceneObject`. `Roughness` was already introduced in Chapter 15 — no change needed there:

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
         // Material
         glm::vec4 Color = glm::vec4(1.0f);          // Per-object tint color
-        float Roughness = 0.5f;                      // 0 = smooth, 1 = rough (used by the lighting in Chapter 17)
+        float Roughness = 0.5f;                      // 0 = smooth, 1 = rough
+        float Metallic = 0.0f;                       // 0 = dielectric (plastic/wood), 1 = metal
         std::shared_ptr<Texture> TexturePtr;        // Optional texture
         std::shared_ptr<Texture> NormalTexturePtr;  // Optional normal map (Chapter 34)
```

---

## Step 0.5: Update Material Struct

Give the `Material` struct from Chapter 20 a metallic value too:

**Update `VizEngine/src/VizEngine/Core/Material.h`:**

```diff
         glm::vec4 BaseColor = glm::vec4(1.0f);  // RGBA albedo tint
+        float     Metallic = 0.0f;               // 0 = dielectric, 1 = metal
         float     Roughness = 0.5f;              // 0 = smooth/mirror, 1 = rough/matte
```

> [!NOTE]
> glTF models already store PBR properties. Until now the shader converted `roughness → shininess`. From now on it uses roughness directly. The loader reads the metallic value and the other PBR maps in **Chapter 42b**.

---

## What We're Building

By the end of this chapter, you'll have:

| Feature | Description |
|---------|-------------|
| **PBR Shader** | Complete implementation of Cook-Torrance specular + Lambertian diffuse |
| **GGX Distribution** | Normal distribution function for specular highlight shape |
| **Fresnel-Schlick** | Angle-dependent reflectivity with metallic workflow |
| **Smith Geometry** | Self-shadowing/masking for energy conservation |
| **Multi-Light Support** | Directional light + 4 point lights |
| **Texture Support** | Albedo texture, decoded from sRGB and tinted with the object color |
| **Material Controls** | Per-object metallic/roughness editing via ImGui |

---

## Step 1: Upgrade the Shader

We'll upgrade our existing `defaultlit.shader` to implement Cook-Torrance PBR. The file already exists from Chapter 17—we're replacing the Blinn-Phong lighting with physically-based calculations.

**Key uniform changes:**
- Keep: `u_Roughness` (from Ch17 — same name, different math)
- Keep: everything for shadows (Ch29) and normal mapping (Ch34)
- Replace: `u_ObjectColor`, `u_MainTex` and `u_UseTexture` with `u_Albedo`, `u_Alpha`, `u_AlbedoTexture` and `u_UseAlbedoTexture`
- Replace: `u_MVP` with `u_View` and `u_Projection`
- Replace: the `u_Light...` uniforms with `u_DirLight...`, and add arrays for four point lights
- Add: `u_Metallic`, `u_AO`
- Add: `u_NormalMatrix` (replaces per-vertex `transpose(inverse(u_Model))` from Ch17)

So much changes that we replace the whole file:

**Replace `VizEngine/src/resources/shaders/defaultlit.shader`:**

```glsl
#shader vertex
#version 460 core

// Match existing Mesh vertex layout (see Mesh.cpp)
layout(location = 0) in vec4 aPos;       // Position (vec4)
layout(location = 1) in vec3 aNormal;    // Normal (vec3)
layout(location = 2) in vec4 aColor;     // Color (vec4) - tints the albedo
layout(location = 3) in vec2 aTexCoords; // TexCoords (vec2)
layout(location = 4) in vec3 aTangent;   // Tangent (vec3) - Chapter 34: Normal Mapping
layout(location = 5) in vec3 aBitangent; // Bitangent (vec3) - Chapter 34: Normal Mapping

out vec3 v_WorldPos;
out vec3 v_Normal;
out vec2 v_TexCoords;
out vec3 v_Color;
out vec4 v_FragPosLightSpace;  // Position in light space for shadow mapping
out mat3 v_TBN;                // Tangent-Bitangent-Normal matrix (Chapter 34)

uniform mat4 u_Model;
uniform mat3 u_NormalMatrix;      // Pre-computed: transpose(inverse(mat3(model)))
uniform mat4 u_View;
uniform mat4 u_Projection;
uniform mat4 u_LightSpaceMatrix;  // Light's projection * view

void main()
{
    // Transform position to world space
    vec4 worldPos = u_Model * aPos;
    v_WorldPos = worldPos.xyz;

    // Transform normal to world space (use normal matrix for non-uniform scaling)
    v_Normal = u_NormalMatrix * aNormal;

    // Pass through texture coordinates
    v_TexCoords = aTexCoords;
    v_Color = aColor.rgb;

    // Transform position to light space for shadow mapping
    v_FragPosLightSpace = u_LightSpaceMatrix * worldPos;

    // Build TBN matrix for normal mapping (Chapter 34)
    // Tangents lie in the surface, so they follow the model matrix; only the normal needs the normal matrix
    vec3 T = normalize(mat3(u_Model) * aTangent);
    vec3 B = normalize(mat3(u_Model) * aBitangent);
    vec3 N = normalize(u_NormalMatrix * aNormal);
    v_TBN = mat3(T, B, N);

    gl_Position = u_Projection * u_View * vec4(v_WorldPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

in vec3 v_WorldPos;
in vec3 v_Normal;
in vec2 v_TexCoords;
in vec3 v_Color;
in vec4 v_FragPosLightSpace;
in mat3 v_TBN;  // Tangent-Bitangent-Normal matrix (Chapter 34)

// ============================================================================
// Material Parameters
// ============================================================================
uniform vec3 u_Albedo;           // Base color (or tint if using texture)
uniform float u_Metallic;        // 0 = dielectric, 1 = metal
uniform float u_Roughness;       // 0 = smooth, 1 = rough
uniform float u_AO;              // Ambient occlusion
uniform float u_Alpha;           // Opacity (Chapter 33: Blending)

// Albedo/Base color texture
uniform sampler2D u_AlbedoTexture;
uniform bool u_UseAlbedoTexture;

// Normal map (Chapter 34: Normal Mapping)
uniform sampler2D u_NormalTexture;
uniform bool u_UseNormalMap;

// ============================================================================
// Camera
// ============================================================================
uniform vec3 u_ViewPos;

// ============================================================================
// Lights (up to 4 point lights)
// ============================================================================
uniform vec3 u_LightPositions[4];
uniform vec3 u_LightColors[4];
uniform int u_LightCount;

// ============================================================================
// Directional Light (optional, for unified lighting with existing scene)
// ============================================================================
uniform vec3 u_DirLightDirection;   // Direction FROM light (normalized)
uniform vec3 u_DirLightColor;       // Radiance (intensity baked in)
uniform bool u_UseDirLight;         // Enable directional light

// ============================================================================
// Shadow Mapping
// ============================================================================
uniform sampler2D u_ShadowMap;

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

// ============================================================================
// Main Fragment Shader
// ============================================================================
void main()
{
    // Normalize interpolated vectors
    vec3 N = normalize(v_Normal);

    // Chapter 34: Normal Mapping — perturb normal using tangent-space map
    if (u_UseNormalMap)
    {
        vec3 normalMap = texture(u_NormalTexture, v_TexCoords).rgb;
        normalMap = normalMap * 2.0 - 1.0;  // [0,1] -> [-1,1] (tangent space)
        N = normalize(v_TBN * normalMap);    // Transform to world space via TBN
    }

    vec3 V = normalize(u_ViewPos - v_WorldPos);

    // Get albedo from texture or uniform
    vec3 albedo = u_Albedo * v_Color;
    if (u_UseAlbedoTexture)
    {
        vec3 texColor = texture(u_AlbedoTexture, v_TexCoords).rgb;
        // sRGB decode: color textures are stored gamma-encoded, but lighting needs linear values
        albedo *= pow(texColor, vec3(2.2));
    }

    // Calculate F0 (base reflectivity)
    // Dielectrics: 0.04 (approximately 4% reflectivity)
    // Metals: use albedo as F0 (tinted reflections)
    vec3 F0 = vec3(0.04);
    F0 = mix(F0, albedo, u_Metallic);

    // Accumulate radiance from all lights
    vec3 Lo = vec3(0.0);

    for (int i = 0; i < u_LightCount; ++i)
    {
        // ====================================================================
        // Per-Light Calculations
        // ====================================================================

        // Light direction and distance
        vec3 L = normalize(u_LightPositions[i] - v_WorldPos);
        vec3 H = normalize(V + L);  // Halfway vector
        float dist = length(u_LightPositions[i] - v_WorldPos);

        // Attenuation (inverse square law)
        float attenuation = 1.0 / (dist * dist);
        vec3 radiance = u_LightColors[i] * attenuation;

        // ====================================================================
        // Cook-Torrance BRDF
        // ====================================================================

        // D: Normal Distribution Function (microfacet alignment)
        float D = DistributionGGX(N, H, u_Roughness);

        // F: Fresnel (angle-dependent reflectivity)
        float cosTheta = max(dot(H, V), 0.0);
        vec3 F = FresnelSchlick(cosTheta, F0);

        // G: Geometry (self-shadowing/masking)
        float G = GeometrySmith(N, V, L, u_Roughness);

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
        kD *= (1.0 - u_Metallic);

        // Lambertian diffuse: albedo / π
        vec3 diffuse = kD * albedo / PI;

        // ====================================================================
        // Combine and Accumulate
        // ====================================================================
        Lo += (diffuse + specular) * radiance * NdotL;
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
        float D = DistributionGGX(N, H, u_Roughness);
        float cosTheta = max(dot(H, V), 0.0);
        vec3 F = FresnelSchlick(cosTheta, F0);
        float G = GeometrySmith(N, V, L, u_Roughness);

        vec3 numerator = D * F * G;
        float NdotV = max(dot(N, V), 0.0);
        float NdotL = max(dot(N, L), 0.0);
        float denominator = 4.0 * NdotV * NdotL + 0.0001;
        vec3 specular = numerator / denominator;

        vec3 kS = F;
        vec3 kD = (vec3(1.0) - kS) * (1.0 - u_Metallic);
        vec3 diffuse = kD * albedo / PI;

        // Calculate shadow for directional light
        float shadow = CalculateShadow(v_FragPosLightSpace, N, L);

        // Apply shadow to directional light contribution
        Lo += (1.0 - shadow) * (diffuse + specular) * radiance * NdotL;
    }

    // ========================================================================
    // Ambient Lighting (simple constant term for now)
    // Chapter 38 will replace this with Image-Based Lighting
    // ========================================================================
    vec3 ambient = vec3(0.03) * albedo * u_AO;

    vec3 color = ambient + Lo;

    // ========================================================================
    // Tone Mapping and Gamma Correction
    // ========================================================================

    // Reinhard tone mapping (simple, will be improved in Chapter 39)
    color = color / (color + vec3(1.0));

    // Gamma correction (linear -> sRGB)
    color = pow(color, vec3(1.0 / 2.2));

    // Alpha from u_Alpha uniform (Chapter 33: Blending & Transparency)
    FragColor = vec4(color, u_Alpha);
}
```

> [!NOTE]
> **Tone Mapping**: We include basic Reinhard tone mapping and gamma correction in this shader. Chapter 39 (HDR Pipeline) will move these to a post-processing pass for more control. Until then, the skybox and the instanced cubes write their colors directly, so they do not match the other objects exactly.

> [!NOTE]
> **Two gamma steps**: The shader decodes the color texture at the start and encodes the finished color at the end. Everything between the two is linear. Step 2 explains why both are needed.

> [!NOTE]
> **What is gone**: The alpha of the texture and of the vertex color is no longer read. An object is transparent only if its own color has an alpha below 1.

---

## Step 2: Understanding the Shader Structure

Let's break down the key sections of our PBR shader.

### Vertex Shader

The vertex shader prepares data for fragment processing:

```glsl
vec4 worldPos = u_Model * aPos;
v_WorldPos = worldPos.xyz;
```
Transforms vertex position to world space for lighting calculations.

```glsl
v_Normal = u_NormalMatrix * aNormal;
```
Uses the **pre-computed normal matrix** (`u_NormalMatrix`) to correctly transform normals. This handles non-uniform scaling (e.g., stretching a sphere into an ellipsoid).

> [!TIP]
> The normal matrix is computed on the CPU as `transpose(inverse(mat3(model)))` once per object, then passed to the shader. This is much less work than computing `inverse()` for every vertex in the shader (which Chapter 17's simpler approach did). Pass it with `m_DefaultLitShader->SetMatrix3fv("u_NormalMatrix", normalMatrix)` as shown in Step 3.

### Material Uniforms

| Uniform | Type | Range | Purpose |
|---------|------|-------|---------|
| `u_Albedo` | `vec3` | [0,1] per channel | Base color |
| `u_Metallic` | `float` | [0,1] | Dielectric (0) to metal (1) |
| `u_Roughness` | `float` | [0,1] | Smooth (0) to rough (1) |
| `u_AO` | `float` | [0,1] | Ambient occlusion factor |
| `u_Alpha` | `float` | [0,1] | Opacity, for the transparent objects from Chapter 33 |

### Decoding the Color Texture

```glsl
vec3 texColor = texture(u_AlbedoTexture, v_TexCoords).rgb;
albedo *= pow(texColor, vec3(2.2));
```

A color texture does not store amounts of light. Its values are **gamma-encoded** (sRGB), the form that a monitor expects. This puts more of the 256 steps into the dark tones, where our eyes see small differences.

Lighting needs amounts of light: twice the value must mean twice the light. So we decode the sample with an exponent of 2.2 before we use it. A stored value of 0.5 becomes about 0.22. At the end, the gamma correction encodes the finished color for the monitor. Without the decoding, the texture would be encoded twice, and every textured object would look pale.

Only colors in textures need this step. `u_Albedo` and the colors of the lights are linear already. A normal map holds directions and not colors, so it must never be decoded.

> [!NOTE]
> **Why not a `GL_SRGB8_ALPHA8` texture?** The GPU would then decode for us, and would filter in linear space, which is more accurate. It would also need a color space flag on every `Texture` constructor and in `LoadTexture()`, which serves both color and data maps. The `pow` is one line. The filtering difference shows mostly on high-contrast textures seen from far away.

### F0 Calculation

```glsl
vec3 F0 = vec3(0.04);
F0 = mix(F0, albedo, u_Metallic);
```

This is the **metallic workflow** core:
- **Dielectrics** (metallic=0): F0 = 0.04 (gray, ~4% reflectivity)
- **Metals** (metallic=1): F0 = albedo (gold reflects gold, copper reflects copper)

### The Light Loop

```glsl
for (int i = 0; i < u_LightCount; ++i)
```

We iterate over all active lights, computing the BRDF contribution for each and summing the results. This matches the discrete sum approximation of the rendering equation from Chapter 36.

### Energy Conservation

```glsl
vec3 kS = F;
vec3 kD = vec3(1.0) - kS;
kD *= (1.0 - u_Metallic);
```

The Fresnel term `F` tells us how much light is reflected (specular). The rest is available for diffuse:
- `kD = 1 - kS` ensures total energy ≤ 1
- Metals absorb refracted light, so we zero out diffuse

---

## Step 3: Using the PBR Shader

The Sandbox already loads `defaultlit.shader`. It must now set the new uniforms.

### Setting Up Lights

The directional light stays. Add four point lights to the members:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	VizEngine::DirectionalLight m_Light;

+	// Point lights (Chapter 37)
+	glm::vec3 m_PBRLightPositions[4] = {
+		glm::vec3(-10.0f,  10.0f, 10.0f),
+		glm::vec3( 10.0f,  10.0f, 10.0f),
+		glm::vec3(-10.0f, -10.0f, 10.0f),
+		glm::vec3( 10.0f, -10.0f, 10.0f)
+	};
+	glm::vec3 m_PBRLightColors[4] = {  // = color * intensity
+		glm::vec3(30.0f), glm::vec3(30.0f), glm::vec3(30.0f), glm::vec3(30.0f)
+	};
+	float m_PBRLightIntensity = 30.0f;
+	glm::vec3 m_PBRLightColor = glm::vec3(1.0f);
+
 	// Assets
 	std::shared_ptr<VizEngine::Shader> m_DefaultLitShader;
```

> [!NOTE]
> **High Intensity Values**: The point lights are far away, and their light falls off with the square of the distance. At a distance of 15, an intensity of 30 becomes 30 / 225 = 0.13. The tone mapping operator compresses larger values to the displayable range.

### Rendering with PBR

Some uniforms are the same for all objects: camera, lights, shadow map. The new helper `SetupDefaultLitShader()` sets these. `RenderSingleObject()` sets the rest for each object:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// Helpers
 	// =========================================================================
+	// Set all uniforms of the lit shader that are the same for every object
+	void SetupDefaultLitShader()
+	{
+		m_DefaultLitShader->Bind();
+
+		// Camera
+		m_DefaultLitShader->SetMatrix4fv("u_View", m_Camera.GetViewMatrix());
+		m_DefaultLitShader->SetMatrix4fv("u_Projection", m_Camera.GetProjectionMatrix());
+		m_DefaultLitShader->SetVec3("u_ViewPos", m_Camera.GetPosition());
+
+		// Point lights
+		m_DefaultLitShader->SetInt("u_LightCount", 4);
+		for (int i = 0; i < 4; ++i)
+		{
+			m_DefaultLitShader->SetVec3("u_LightPositions[" + std::to_string(i) + "]", m_PBRLightPositions[i]);
+			m_DefaultLitShader->SetVec3("u_LightColors[" + std::to_string(i) + "]", m_PBRLightColors[i]);
+		}
+
+		// Directional light
+		m_DefaultLitShader->SetBool("u_UseDirLight", true);
+		m_DefaultLitShader->SetVec3("u_DirLightDirection", m_Light.GetDirection());
+		m_DefaultLitShader->SetVec3("u_DirLightColor", m_Light.Diffuse);
+
+		// Shadow mapping (shadow map in texture slot 1)
+		m_DefaultLitShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
+		m_ShadowMapDepth->Bind(1);
+		m_DefaultLitShader->SetInt("u_ShadowMap", 1);
+	}
+
 	// Draw one object with the lit shader
 	void RenderSingleObject(VizEngine::SceneObject& obj, VizEngine::Renderer& renderer)
...
 		// Matrices
 		glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
-		glm::mat4 mvp = m_Camera.GetViewProjectionMatrix() * model;
-		m_DefaultLitShader->SetMatrix4fv("u_MVP", mvp);
+		glm::mat3 normalMatrix = glm::transpose(glm::inverse(glm::mat3(model)));
 		m_DefaultLitShader->SetMatrix4fv("u_Model", model);
+		m_DefaultLitShader->SetMatrix3fv("u_NormalMatrix", normalMatrix);

 		// Material
-		m_DefaultLitShader->SetVec4("u_ObjectColor", obj.Color);
+		m_DefaultLitShader->SetVec3("u_Albedo", glm::vec3(obj.Color));
+		m_DefaultLitShader->SetFloat("u_Alpha", obj.Color.a);
+		m_DefaultLitShader->SetFloat("u_Metallic", obj.Metallic);
 		m_DefaultLitShader->SetFloat("u_Roughness", obj.Roughness);
+		m_DefaultLitShader->SetFloat("u_AO", 1.0f);

-		m_DefaultLitShader->SetBool("u_UseTexture", obj.TexturePtr != nullptr);
-		if (obj.TexturePtr)
-			obj.TexturePtr->Bind(0);
-		m_DefaultLitShader->SetInt("u_MainTex", 0);
+		// Albedo texture (texture unit 0)
+		if (obj.TexturePtr)
+		{
+			obj.TexturePtr->Bind(0);
+			m_DefaultLitShader->SetInt("u_AlbedoTexture", 0);
+		}
+		m_DefaultLitShader->SetBool("u_UseAlbedoTexture", obj.TexturePtr != nullptr);

 		// Normal map (texture unit 2)
```

In `OnRender()`, remove the old light uniforms. Call the new helper in both color passes, after `Clear()`. The two passes use a different aspect ratio, so the projection matrix must be set for each of them:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
-		// Pass 2: Render scene normally with shadows
-		// =========================================================================
-		// Set light uniforms
-		m_DefaultLitShader->Bind();
-		m_DefaultLitShader->SetVec3("u_LightDirection", m_Light.GetDirection());
-		m_DefaultLitShader->SetVec3("u_LightAmbient", m_Light.Ambient);
-		m_DefaultLitShader->SetVec3("u_LightDiffuse", m_Light.Diffuse);
-		m_DefaultLitShader->SetVec3("u_LightSpecular", m_Light.Specular);
-		m_DefaultLitShader->SetVec3("u_ViewPos", m_Camera.GetPosition());
-
-		// Set shadow mapping uniforms (shadow map in texture slot 1)
-		m_DefaultLitShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
-		m_ShadowMapDepth->Bind(1);
-		m_DefaultLitShader->SetInt("u_ShadowMap", 1);
-
-		// =========================================================================
 		// Render to Framebuffer (offscreen)
 		// =========================================================================
...
 			m_Framebuffer->Bind();
 			renderer.Clear(m_ClearColor);
+			SetupDefaultLitShader();
 			RenderSceneObjects();
...
 		// Render scene to screen (same as framebuffer for demonstration)
 		renderer.Clear(m_ClearColor);
+		SetupDefaultLitShader();
 		RenderSceneObjects();
```

The other helpers call `RenderSingleObject()`, so transparent objects and the outline work without a change.

The Blinn-Phong shader needed three colors for the sun. Now it has one color, and the material decides how much of it becomes diffuse and how much specular. Nothing reads `Ambient` and `Specular` any more, so remove them:

**Update `VizEngine/src/VizEngine/Core/Light.h`:**

```diff
         glm::vec3 Direction = glm::vec3(-0.2f, -1.0f, -0.3f);

-        glm::vec3 Ambient  = glm::vec3(0.2f, 0.2f, 0.2f);
         glm::vec3 Diffuse  = glm::vec3(0.8f, 0.8f, 0.8f);
-        glm::vec3 Specular = glm::vec3(1.0f, 1.0f, 1.0f);

         DirectionalLight() = default;
...
         DirectionalLight(const glm::vec3& direction, const glm::vec3& color)
             : Direction(glm::normalize(direction))
-            , Ambient(color * 0.2f)
-            , Diffuse(color * 0.8f)
-            , Specular(color) {}
+            , Diffuse(color) {}
```

The constructor with a color multiplied it by 0.8, to leave room for the ambient part. There is no such part any more, so the light gets the color that you pass.

The sun in the Sandbox keeps its direction and its diffuse color:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_Light.Direction = glm::vec3(-0.5f, -1.0f, 0.3f);
-		m_Light.Ambient = glm::vec3(0.2f, 0.2f, 0.25f);
 		m_Light.Diffuse = glm::vec3(0.8f, 0.8f, 0.75f);
-		m_Light.Specular = glm::vec3(1.0f, 1.0f, 0.95f);
```

### Controls

Add a slider for `Metallic`, an **Add Sphere** button, and controls for the point lights. A new sphere has no texture, which makes its material easier to judge. The sliders for the ambient and specular color of the sun go away together with the fields:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			uiManager.Separator();
-			uiManager.Text("Appearance");
+			uiManager.Text("Material");
 			uiManager.ColorEdit4("Color", &obj.Color.x);
-			uiManager.SliderFloat("Roughness", &obj.Roughness, 0.0f, 1.0f);
+			uiManager.SliderFloat("Roughness", &obj.Roughness, 0.05f, 1.0f);
+			uiManager.SliderFloat("Metallic", &obj.Metallic, 0.0f, 1.0f);

 			uiManager.Separator();
...
 				newObj.TexturePtr = m_DuckTexture;
 			}
 		}
+		uiManager.SameLine();
+		if (uiManager.Button("Add Sphere"))
+		{
+			auto& newObj = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
+			newObj.Color = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
+			newObj.Metallic = 0.5f;
+			newObj.Roughness = 0.3f;
+		}

 		uiManager.EndWindow();
...
 		uiManager.Text("Directional Light");
 		uiManager.DragFloat3("Direction", &m_Light.Direction.x, 0.01f, -1.0f, 1.0f);
-		uiManager.ColorEdit3("Ambient", &m_Light.Ambient.x);
-		uiManager.ColorEdit3("Diffuse", &m_Light.Diffuse.x);
-		uiManager.ColorEdit3("Specular", &m_Light.Specular.x);
+		uiManager.ColorEdit3("Dir Color", &m_Light.Diffuse.x);
+		uiManager.Separator();
+		uiManager.Text("Point Lights (4x)");
+
+		bool lightsChanged = uiManager.SliderFloat("Intensity", &m_PBRLightIntensity, 0.0f, 1000.0f);
+		lightsChanged |= uiManager.ColorEdit3("Point Color", &m_PBRLightColor.x);
+		if (lightsChanged)
+		{
+			for (int i = 0; i < 4; ++i)
+				m_PBRLightColors[i] = m_PBRLightColor * m_PBRLightIntensity;
+		}

 		uiManager.EndWindow();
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

The scene shows the same objects as before. The brightness changes in two directions:

- **Sunlit areas are darker.** The diffuse light is now divided by pi, and Reinhard tone mapping compresses bright values.
- **Shadows and dark sides are brighter.** The point lights cast no shadows, so their light also arrives there.

**Chapter 38** replaces the constant ambient term with light from the environment. Shadows, bumps, the glass pane, the outline and the offscreen preview work as before.

| Before (Chapter 36) | After this step |
|---|---|
| ![Duck, cube and pyramid with Blinn-Phong lighting: bright marble floor and strong highlights on the duck](../images/37-before.png) | ![The same view with the PBR shader: the sunlit floor is a dark gray-brown, the dark sides are brighter, and the highlights are soft](../images/37-after.png) |

Both pictures use the same objects, the same camera and the same sun. The sky does not change, because the skybox has its own shader.

To see what the decoding does, leave it out for a moment. Change the line in the shader to `albedo *= texColor;`:

| Texture used as it is stored | Texture decoded |
|---|---|
| ![The scene with pale colors: a light gray-brown wicker cube and a greenish yellow duck](../images/37-srgb-before.png) | ![The same view with deep colors: a brown wicker cube, a warm yellow duck with an orange beak, and clear veins in the marble](../images/37-after.png) |

The glass pane looks the same in both, because its color does not come from a texture: it has a plain white one. Change the line back before you continue.

---

## Step 4: Testing Material Variations

Use the Scene Objects panel to interactively test different material properties.

### Adding Spheres for Testing

Use the **"Add Sphere"** button in the Scene Objects panel to create test objects. New spheres appear at the origin, so move each one to a free place.

### Roughness Test (Dielectric)

Test how roughness affects specular highlights:

1. Click **"Add Sphere"** multiple times to create several spheres
2. For each sphere, select it and adjust:
   - **Metallic**: 0.0 (dielectric)
   - **Roughness**: Vary from 0.05 to 1.0
   - **Color**: Set to red (0.5, 0.0, 0.0) or any base color
3. Position spheres in a row using the Position controls

**Expected result**:
- **roughness=0.05**: Small, sharp, bright specular highlight
- **roughness=0.5**: Soft, spread-out highlight
- **roughness=1.0**: Almost no visible highlight, matte appearance

### Metallic Test (Gold)

Test how roughness affects metallic surfaces:

1. Click **"Add Sphere"** to create spheres
2. For each sphere, adjust:
   - **Metallic**: 1.0 (metal)
   - **Roughness**: Vary from 0.05 to 1.0
   - **Color**: Set to gold (1.0, 0.76, 0.33)
3. Arrange in a row

**Expected result**:
- **roughness=0.05**: Almost black, with small bright highlights. A polished metal shows only reflections, and there is no environment to reflect yet. **Chapter 38** adds it.
- **roughness=0.5**: Broad golden highlights
- **roughness=1.0**: Matte gold

### Metallic Transition Test

Test the dielectric-to-metal transition:

1. Click **"Add Sphere"** to create spheres
2. For each sphere, adjust:
   - **Metallic**: Vary from 0.0 to 1.0
   - **Roughness**: 0.3 (constant)
   - **Color**: Set to orange (0.9, 0.6, 0.2)
3. Arrange in a row

**Expected result**:
- **metallic=0.0**: Plastic-like, colorless highlights
- **metallic=0.5**: Transition (rarely used in practice)
- **metallic=1.0**: Metal-like, tinted (orange) reflections

### The Three Tests in One Picture

![Three rows of five spheres: red plastic and gold with growing roughness, and a pale orange row that changes from plastic to metal](../images/37-materials.png)

Each row is one test, from the lowest value on the left to the highest on the right:

- **Top**: red dielectric, **Roughness** from 0.05 to 1.0. The highlights grow and fade.
- **Middle**: gold, **Roughness** from 0.05 to 1.0. The left sphere is almost black between its highlights.
- **Bottom**: orange, **Metallic** from 0.0 to 1.0. The base color gets darker, and the highlights change from white to a warm yellow. The tone mapping and the gamma correction in the shader make the orange paler than the color in the panel.

Each sphere has five highlights, one for the sun and four for the point lights. The other objects are deleted here. To make the highlights easier to see, the point light **Intensity** is 100, and the sun shines from the front, with a **Direction** of (-0.2, -0.4, -1.0).

### Using the ImGui Controls

The **Scene Objects** panel provides:
- **Add Sphere** button: Creates a new sphere with default PBR properties
- **Material sliders**: Adjust Metallic (0-1) and Roughness (0.05-1)
- **Color picker**: Change albedo color
- **Transform controls**: Position, rotation, scale

The **Lighting** panel allows you to:
- Adjust directional light direction and color
- Control point light intensity (0-1000) and color
- See real-time PBR response to lighting changes

---

## Common Issues and Solutions

### Issue: Scene is Too Dark

| Symptom | Cause | Solution |
|---------|-------|----------|
| Nearly black output | Light intensity too low | Increase the point light intensity in the **Lighting** panel |
| | `SetupDefaultLitShader()` not called in this pass | Call it after `Clear()` |
| | Wrong attenuation | Check `1.0 / (distance * distance)` |
| | Missing gamma correction | Add `pow(color, vec3(1.0/2.2))` |

### Issue: Scene is Too Bright / Washed Out

| Symptom | Cause | Solution |
|---------|-------|----------|
| Clipped whites everywhere | No tone mapping | Add `color / (color + 1.0)` |
| | Light intensity too high | Reduce light colors |
| | Gamma correction applied twice | Apply `pow(color, vec3(1.0/2.2))` only once, at the end |
| Only textured objects look pale | The color texture is not decoded | Add `pow(texColor, vec3(2.2))` when you read it |

### Issue: No Specular Highlights

| Symptom | Cause | Solution |
|---------|-------|----------|
| Only diffuse visible | Roughness = 1.0 | Lower roughness value |
| | NDF returning 0 | Check `DistributionGGX()` math |
| | F0 = 0 | Verify `mix(0.04, albedo, metallic)` |

### Issue: Black Fragments / NaN

| Symptom | Cause | Solution |
|---------|-------|----------|
| Random black pixels | Division by zero | Add epsilon: `+ 0.0001` to denominator |
| | NdotV or NdotL = 0 | Clamp to `max(dot(), 0.0)` |
| | Negative sqrt input | Should not occur with correct formulas |

**Debugging tip**: Output intermediate values as colors:

```glsl
// Debug: visualize the normal
FragColor = vec4(N * 0.5 + 0.5, 1.0);

// Debug: visualize roughness effect on D
FragColor = vec4(vec3(D * 0.1), 1.0);

// Debug: visualize Fresnel
FragColor = vec4(F, 1.0);
```

### Issue: Metals Look Like Plastic

| Symptom | Cause | Solution |
|---------|-------|----------|
| No tinted reflections | F0 not using albedo | Verify `F0 = mix(0.04, albedo, metallic)` |
| | kD not zeroed | Check `kD *= (1.0 - metallic)` |
| Diffuse visible on metal | Energy not conserved | Above fix should also solve this |

---

## Performance Considerations

### Current Shader Cost

| Operation | Cost | Notes |
|-----------|------|-------|
| `u_NormalMatrix` | **Low** | Pre-computed on CPU, once per object |
| `pow(x, 5.0)` | Medium | Could use `x*x*x*x*x` (marginal gain) |
| Per-light loop | Medium | 4 lights = 4× the work |
| GGX distribution | Low | Simple arithmetic |

### Optimizations Already Applied

1. **Normal Matrix on CPU**: We pass `u_NormalMatrix` computed as `transpose(inverse(mat3(model)))` once per object instead of per-vertex in the shader. 

### Future Optimization Opportunities

1. **Early Out**: Skip back-facing fragments
2. **Light Culling**: Skip lights with zero contribution (future chapter)
3. **Deferred Rendering**: Compute lighting once per pixel regardless of mesh complexity (future chapter)

Performance is now optimized for learning while remaining production-ready.

---

## Comparison with Reference Implementations

Validate your results against known-good PBR renderers:

### LearnOpenGL PBR Demo
- **Reference**: [learnopengl.com/PBR/Lighting](https://learnopengl.com/PBR/Lighting)
- **Expected match**: Roughness and metallic sweeps on spheres without textures should look very similar. The exact picture depends on the lights and the camera

### glTF Sample Viewer
- **Reference**: [github.khronos.org/glTF-Sample-Viewer](https://github.khronos.org/glTF-Sample-Viewer)
- **Test**: Load a PBR model and compare

### Common Differences
- **Ambient**: Our simple `0.03 * albedo * AO` differs from IBL (Chapter 38)
- **Tone mapping**: Reinhard vs ACES vs other operators
- **Gamma**: Ensure both you and reference use sRGB output

---

## Integration Notes

### Current Limitations

| Limitation | Solution (Future Chapter) |
|------------|---------------------------|
| No metallic, roughness or occlusion maps | Chapter 42b: glTF Material Maps |
| Simple ambient | Chapter 38: Image-Based Lighting |
| Basic tone mapping | Chapter 39: HDR Pipeline |

### Preparing for IBL (Chapter 38)

The skybox cubemap from Chapter 30-31 will be used for:
- **Diffuse irradiance**: Replace ambient term with environment lighting
- **Specular prefiltering**: Blurred environment reflections based on roughness

Our shader structure is ready—we'll add these as additional terms.

---

## Milestone

**Chapter 37 Complete - PBR Implementation**

You have:
- Implemented the complete Cook-Torrance BRDF in GLSL
- Created helper functions for GGX, Fresnel-Schlick, and Smith geometry
- Set up multi-light support with point lights
- Kept shadows, normal mapping and transparency from the earlier chapters
- Understood the metallic-roughness workflow in practice
- Tested material variations (roughness and metallic sweeps)
- Learned debugging techniques for PBR shaders
- Decoded color textures from sRGB, and added basic tone mapping and gamma correction

Your engine now supports **physically based materials** that behave correctly under various lighting conditions—the same rendering approach used by Unreal Engine, Unity, and Blender.

---

## What's Next

In **Chapter 38: Image-Based Lighting**, we'll replace the simple ambient term with environment-based lighting using HDR cubemaps. This adds realistic diffuse irradiance and specular reflections from the environment itself.

> **Next:** [Chapter 38: Image-Based Lighting](38_ImageBasedLighting.md)

> **Previous:** [Chapter 36: PBR Theory](36_PBRTheory.md)

> **Index:** [Table of Contents](INDEX.md)
