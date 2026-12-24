\newpage

# Chapter 29: Shadow Mapping

Implement realistic shadows using depth maps and two-pass rendering, building on Chapters 27 (Framebuffers) and 28 (Advanced Texture Configuration).

---

## Introduction

Shadows are essential for realistic 3D rendering. They provide:
- **Depth perception** - where objects are in 3D space
- **Spatial relationships** - which objects are above/below others
- **Realism** - scenes without shadows look flat and artificial

Until now, our lighting model has calculated diffuse and specular components, but every surface receives light equally—there are no shadows.

### The Shadow Problem

In the real world, shadows occur when an object blocks light from reaching another surface. To render shadows, we need to answer: **"Can this fragment see the light source?"**

If the fragment is blocked by another object, it's in shadow and shouldn't receive direct lighting (only ambient).

### Shadow Mapping Solution

**Shadow mapping** is a two-pass technique:

1. **Pass 1 (Depth Pass)**: Render scene from light's perspective, storing depth values
2. **Pass 2 (Shading Pass)**: Render scene normally, compare fragment depth to shadow map

```
Light's Perspective              Camera's Perspective
     (Pass 1)                         (Pass 2)
         
   ┌─────────┐                    ┌─────────┐
   │ Depth   │                    │ Compare │
   │  Map    │─────────────────>  │ & Shade │
   └─────────┘                    └─────────┘
   
Render to texture              Use texture in shader
```

This chapter builds on **Chapter 27's framebuffers** and uses the texture configuration methods from **Chapter 28**.

---

## Shadow Mapping Theory

### Two-Pass Rendering Workflow

```mermaid
flowchart TD
    subgraph pass1["Pass 1: light"]
        matrix["ComputeLightSpaceMatrix()"] --> bind["Bind m_ShadowMapFramebuffer and clear its depth"]
        bind --> depth["Draw the scene with m_ShadowDepthShader"]
    end
    subgraph pass2["Pass 2: camera"]
        lit["Draw the scene with m_DefaultLitShader"] --> compare{"CalculateShadow(): is something closer to the light?"}
        compare -->|yes| shadow["Ambient light only"]
        compare -->|no| full["Ambient, diffuse and specular light"]
    end
    depth --> map[("m_ShadowMapDepth")]
    map --> compare
```

Pass 1 writes only depth. Pass 2 runs `CalculateShadow()` for each fragment, which compares the distance to the light with the depth stored in `m_ShadowMapDepth`.

### Light-Space Transformation

To render from the light's perspective, we need two matrices:

**1. Light View Matrix**

For a directional light (like the sun), create a view matrix **looking from the light toward the scene**:

```cpp
glm::vec3 lightDir = glm::normalize(light.Direction);
glm::vec3 lightPos = -lightDir * 15.0f;  // Position light "behind" scene
glm::mat4 lightView = glm::lookAt(
    lightPos,                   // Light position
    glm::vec3(0.0f),           // Look at origin (scene center)
    glm::vec3(0.0f, 1.0f, 0.0f) // Up vector
);
```

> [!NOTE]
> Directional lights don't have a real position (they're infinitely far away), but `glm::lookAt()` requires a position. We place it far back along the light direction.

**2. Light Projection Matrix**

Use **orthographic projection** (not perspective) for directional lights:

```cpp
float orthoSize = 15.0f;  // How much of the scene to cover
glm::mat4 lightProjection = glm::ortho(
    -orthoSize, orthoSize,   // left, right
    -orthoSize, orthoSize,   // bottom, top
    0.1f, 30.0f              // near, far
);
```

> [!IMPORTANT]
> **Why orthographic?** Directional light rays are parallel (sun is infinitely far away). Perspective projection would make rays converge to a point, which is incorrect for directional lights. Point lights and spotlights use perspective projection (not covered in this chapter).

**Light-Space Matrix**

Combine projection and view:

```cpp
glm::mat4 lightSpaceMatrix = lightProjection * lightView;
```

This transforms world-space positions to **light's NDC space** (normalized device coordinates from the light's perspective).

### Depth Comparison

In the shading pass, for each fragment:

```glsl
// 1. Transform fragment position to light space
vec4 fragPosLightSpace = u_LightSpaceMatrix * vec4(fragWorldPos, 1.0);

// 2. Convert to NDC (perspective divide)
vec3 projCoords = fragPosLightSpace.xyz / fragPosLightSpace.w;

// 3. Transform from [-1, 1] to [0, 1] (texture coordinate space)
projCoords = projCoords * 0.5 + 0.5;

// 4. Sample shadow map (stored depth from light's perspective)
float closestDepth = texture(u_ShadowMap, projCoords.xy).r;

// 5. Get current fragment's depth (how far from light)
float currentDepth = projCoords.z;

// 6. Compare: if current depth > stored depth, fragment is in shadow
float shadow = currentDepth > closestDepth ? 1.0 : 0.0;

// 7. Apply to lighting (shadow = 1.0 means in shadow, so invert)
vec3 lighting = (ambient + (1.0 - shadow) * (diffuse + specular)) * color;
```

### Shadow Artifacts

Shadow mapping has three common artifacts:

#### 1. Shadow Acne

**Problem**: Self-shadowing creates stripes/dots on surfaces facing the light.

**Cause**: Limited resolution. One shadow map texel covers a patch of the surface, but it stores only one depth. On a surface tilted to the light, part of the patch lies farther from the light than the stored depth, so the surface shadows itself.

```
Surface        Shadow Map Grid
  |              ┌─┬─┬─┐
  |   Light      │ │ │ │  <- Stored depth
  | /            ├─┼─┼─┤
  |/             │▓│ │ │  <- Some fragments fail comparison
  +──────        └─┴─┴─┘
```

**Solution**: Add a small **depth bias** to push the comparison threshold:

```glsl
float shadow = (currentDepth - bias) > closestDepth ? 1.0 : 0.0;
```

Or use OpenGL's `glPolygonOffset()` to offset depth during rendering.

#### 2. Peter Panning

**Problem**: Objects appear detached from the ground (shadows start away from the object).

**Cause**: Depth bias is too large, causing shadows to disappear near the object.

**Solution**: Tune bias carefully (typically 0.001 - 0.005).

#### 3. Aliasing (Jagged Shadow Edges)

**Problem**: Shadow edges appear jagged/pixelated.

**Cause**: Shadow map resolution is too low for the scene scale.

**Solution**:
- Increase shadow map resolution (1024 → 2048 → 4096)
- Use Percentage Closer Filtering (PCF) to soften edges
- Consider cascaded shadow maps for large scenes

> [!NOTE]
> **Performance vs Quality Tradeoff**: Shadow map resolution directly impacts both quality and performance. A 2048x2048 shadow map requires 4x more memory and fill-rate than 1024x1024. Start with 2048 for most scenes, and profile before increasing to 4096.

---

## Architecture Overview

We'll add to the existing VizEngine framework:

```cpp
// New member variables in SandboxApp
std::shared_ptr<Framebuffer> m_ShadowMapFramebuffer;
std::shared_ptr<Texture> m_ShadowMapDepth;
std::shared_ptr<Shader> m_ShadowDepthShader;
glm::mat4 m_LightSpaceMatrix;
bool m_ShowShadowMap = false;
```

---

> [!NOTE]
> This chapter uses the `SetWrap()` and `SetBorderColor()` methods added in Chapter 28. Make sure you have completed that chapter first.

## Step 0: Extend the Renderer

The shadow map has its own size, so the shadow pass needs its own viewport. The viewport is global state: whoever changes it must set it back, but the shadow pass does not know what it was before. So `Renderer` gets a small stack. `PushViewport()` saves the current viewport, and `PopViewport()` restores the last one that was saved. We use both in Step 5.

Shadow acne correction requires OpenGL's polygon offset feature. The two methods for it are used in Step 6.

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
 #include "VizEngine/Core.h"
+#include <array>
+#include <vector>

 namespace VizEngine
...
         void Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader) const;
+
+        // Shadow mapping helpers
+        void EnablePolygonOffset(float factor, float units);
+        void DisablePolygonOffset();
+
+        // Viewport stack for safe state management
+        void PushViewport();
+        void PopViewport();
+
+    private:
+        std::vector<std::array<int, 4>> m_ViewportStack;
     };
```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
 #include "Renderer.h"
+#include "VizEngine/Log.h"
 #include <glad/glad.h>
...
     }

+    void Renderer::PushViewport()
+    {
+        std::array<int, 4> viewport;
+        glGetIntegerv(GL_VIEWPORT, viewport.data());
+        m_ViewportStack.push_back(viewport);
+    }
+
+    void Renderer::PopViewport()
+    {
+        if (m_ViewportStack.empty())
+        {
+            VP_CORE_WARN("Renderer::PopViewport() called with empty stack");
+            return;
+        }
+
+        auto& vp = m_ViewportStack.back();
+        glViewport(vp[0], vp[1], vp[2], vp[3]);
+        m_ViewportStack.pop_back();
+    }
+
+    void Renderer::EnablePolygonOffset(float factor, float units)
+    {
+        glEnable(GL_POLYGON_OFFSET_FILL);
+        glPolygonOffset(factor, units);
+    }
+
+    void Renderer::DisablePolygonOffset()
+    {
+        glDisable(GL_POLYGON_OFFSET_FILL);
+    }
+
 }  // namespace VizEngine
```

> [!NOTE]
> `glPolygonOffset(factor, units)` shifts depth values during rasterization. `factor` scales by the polygon's slope; `units` adds a constant offset. Both together prevent shadow acne on angled surfaces. `GL_POLYGON_OFFSET_FILL` applies this to filled polygons (not lines or points).

---

## Step 1: Create Shadow Map Framebuffer

The shadow map is a **depth-only framebuffer** (no color attachment).

First add the member variables.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	bool m_ShowFramebufferTexture = true;

+	// Shadow mapping
+	std::shared_ptr<VizEngine::Framebuffer> m_ShadowMapFramebuffer;
+	std::shared_ptr<VizEngine::Texture> m_ShadowMapDepth;
+	std::shared_ptr<VizEngine::Shader> m_ShadowDepthShader;
+	glm::mat4 m_LightSpaceMatrix = glm::mat4(1.0f);
+	bool m_ShowShadowMap = false;
+
 	// Duck model assets (for spawning)
 	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
```

Then create the framebuffer at the end of `OnCreate()`.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		{
 			VP_INFO("Framebuffer created successfully: {}x{}", fbWidth, fbHeight);
+		}
+
+		// =========================================================================
+		// Create Shadow Map Framebuffer (for depth rendering from light's POV)
+		// =========================================================================
+		int shadowMapResolution = 2048;  // Common: 1024, 2048, 4096
+
+		// Create depth texture (GL_DEPTH_COMPONENT24 for 24-bit precision)
+		m_ShadowMapDepth = std::make_shared<VizEngine::Texture>(
+			shadowMapResolution, shadowMapResolution,
+			GL_DEPTH_COMPONENT24,   // Internal format (24-bit depth)
+			GL_DEPTH_COMPONENT,     // Format
+			GL_FLOAT                // Data type
+		);
+
+		// Configure shadow map texture sampling
+		// Use GL_CLAMP_TO_BORDER so areas outside the shadow map aren't shadowed
+		m_ShadowMapDepth->SetWrap(GL_CLAMP_TO_BORDER, GL_CLAMP_TO_BORDER);
+		float borderColor[] = { 1.0f, 1.0f, 1.0f, 1.0f };  // White = max depth = no shadow
+		m_ShadowMapDepth->SetBorderColor(borderColor);
+
+		// Create framebuffer and attach depth texture
+		m_ShadowMapFramebuffer = std::make_shared<VizEngine::Framebuffer>(
+			shadowMapResolution, shadowMapResolution
+		);
+		m_ShadowMapFramebuffer->AttachDepthTexture(m_ShadowMapDepth);
+
+		// Verify framebuffer is complete
+		if (!m_ShadowMapFramebuffer->IsComplete())
+		{
+			VP_ERROR("Shadow map framebuffer is not complete!");
+		}
+		else
+		{
+			VP_INFO("Shadow map framebuffer created: {}x{}", shadowMapResolution, shadowMapResolution);
 		}
 	}
```

> [!NOTE]
> We only attach a depth texture, no color attachment. OpenGL allows depth-only framebuffers. The fragment shader in Pass 1 can be empty—depth is written automatically by the GPU.

> [!IMPORTANT]
> **Shadow map texture configuration is critical:**
> - `GL_CLAMP_TO_BORDER` prevents shadow "streaking" at edges of the light's view
> - Border color of white (1.0) means areas outside the shadow map are treated as "at maximum depth" (not in shadow)
> - Without this, you'll see artifacts at the edges of your scene

---

## Step 2: Compute Light-Space Matrix

Create a helper function to compute the light-space transformation matrix.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	}

 private:
+	// =========================================================================
+	// Helpers
+	// =========================================================================
+	glm::mat4 ComputeLightSpaceMatrix(const VizEngine::DirectionalLight& light)
+	{
+		// Step 1: Create view matrix looking from light toward scene
+		glm::vec3 lightDir = light.GetDirection();  // Normalized direction
+
+		// Position light "behind" the scene (directional lights are infinitely far)
+		glm::vec3 lightPos = -lightDir * 15.0f;
+
+		// Handle degenerate up vector (when light direction is vertical)
+		glm::vec3 up = glm::vec3(0.0f, 1.0f, 0.0f);
+		if (glm::abs(glm::dot(lightDir, up)) > 0.999f)
+		{
+			up = glm::vec3(0.0f, 0.0f, 1.0f);
+		}
+
+		glm::mat4 lightView = glm::lookAt(
+			lightPos,                      // Light position (behind scene)
+			glm::vec3(0.0f, 0.0f, 0.0f),   // Look at origin (scene center)
+			up                             // Up vector
+		);
+
+		// Step 2: Create orthographic projection
+		// Coverage determines how much of the scene gets shadows
+		float orthoSize = 15.0f;  // Adjust based on scene size
+
+		glm::mat4 lightProjection = glm::ortho(
+			-orthoSize, orthoSize,   // Left, right
+			-orthoSize, orthoSize,   // Bottom, top
+			0.1f, 30.0f              // Near, far planes
+		);
+
+		// Step 3: Combine into light-space matrix
+		return lightProjection * lightView;
+	}
+
 	// Scene
 	VizEngine::Scene m_Scene;
 	VizEngine::Camera m_Camera;
```

> [!TIP]
> The `orthoSize` parameter controls shadow coverage. If shadows disappear at scene edges, increase this value. If shadow quality is low, decrease it (but ensure scene fits within bounds).

---

## Step 3: Create Shadow Depth Shader

This shader renders scene geometry from the light's perspective, outputting only depth.

**Create `VizEngine/src/resources/shaders/shadow_depth.shader`:**

```glsl
#shader vertex
#version 460 core

layout(location = 0) in vec4 aPos;

uniform mat4 u_LightSpaceMatrix;  // Light's projection * view
uniform mat4 u_Model;              // Model matrix

void main()
{
    // Transform vertex to light's clip space
    gl_Position = u_LightSpaceMatrix * u_Model * aPos;
}


#shader fragment
#version 460 core

void main()
{
    // Fragment shader can be empty
    // Depth is written automatically to GL_DEPTH_ATTACHMENT
    // No color output needed for depth-only pass
}
```

> [!IMPORTANT]
> The fragment shader is intentionally empty. When rendering to a depth-only framebuffer, OpenGL automatically writes `gl_FragCoord.z` to the depth attachment. We don't need to output anything manually.

Load the shader in `OnCreate()`.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		m_DefaultLitShader = std::make_shared<VizEngine::Shader>("resources/shaders/defaultlit.shader");
+		m_ShadowDepthShader = std::make_shared<VizEngine::Shader>("resources/shaders/shadow_depth.shader");
```

---

## Step 4: Update Lit Shader to Receive Shadows

Modify the existing lit shader to sample the shadow map and apply shadows to lighting.

The vertex shader passes the light-space position on.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 out vec4 v_Color;
 out vec2 v_TexCoord;
+out vec4 v_FragPosLightSpace;  // Position in light space for shadow mapping

 uniform mat4 u_Model;
 uniform mat4 u_MVP;
+uniform mat4 u_LightSpaceMatrix;  // Light's projection * view

 void main()
 {
-    // Fragment position in world space
-    v_FragPos = vec3(u_Model * aPos);
+    // World position for lighting and shadow calculations
+    vec4 worldPos = u_Model * aPos;
+    v_FragPos = worldPos.xyz;

     // Transform normal to world space
...
     v_Color = aColor;
     v_TexCoord = aTexCoord;
+
+    // Transform position to light space for shadow mapping
+    v_FragPosLightSpace = u_LightSpaceMatrix * worldPos;

     gl_Position = u_MVP * aPos;
```

The fragment shader gets the shadow map and the shadow calculation. The rest of the lighting stays as it is.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 in vec4 v_Color;
 in vec2 v_TexCoord;
+in vec4 v_FragPosLightSpace;

 // Light
...
 // Material
 uniform float u_Roughness;  // 0 = smooth/mirror-like, 1 = rough/matte
+
+// Shadow mapping
+uniform sampler2D u_ShadowMap;
+
+// Calculate shadow (0.0 = lit, 1.0 = in shadow)
+float CalculateShadow(vec4 fragPosLightSpace, vec3 normal, vec3 lightDir)
+{
+    // Perspective divide to get NDC coordinates
+    vec3 projCoords = fragPosLightSpace.xyz / fragPosLightSpace.w;
+
+    // Transform from [-1, 1] to [0, 1] range for texture sampling
+    projCoords = projCoords * 0.5 + 0.5;
+
+    // Outside shadow map bounds = no shadow
+    if (projCoords.z > 1.0)
+        return 0.0;
+    if (projCoords.x < 0.0 || projCoords.x > 1.0 || projCoords.y < 0.0 || projCoords.y > 1.0)
+        return 0.0;
+
+    float currentDepth = projCoords.z;
+
+    // Slope-scaled bias to prevent shadow acne
+    float bias = max(0.005 * (1.0 - dot(normal, lightDir)), 0.001);
+
+    // Compare with the closest depth the light can see
+    float closestDepth = texture(u_ShadowMap, projCoords.xy).r;
+    float shadow = currentDepth - bias > closestDepth ? 1.0 : 0.0;
+
+    return shadow;
+}

 void main()
...
     vec3 specular = u_LightSpecular * spec;

-    // Combine
-    vec3 result = ambient + diffuse + specular;
+    // === SHADOW ===
+    float shadow = CalculateShadow(v_FragPosLightSpace, norm, lightDir);
+
+    // Combine: the shadow removes diffuse and specular, NOT ambient
+    vec3 result = ambient + (1.0 - shadow) * (diffuse + specular);

     FragColor = vec4(result, texColor.a * u_ObjectColor.a);
```

> [!NOTE]
> We use **slope-scaled bias** in `CalculateShadow()`. Surfaces at a steep angle to the light need more bias to prevent acne. The formula `max(0.005 * (1.0 - dot(normal, lightDir)), 0.001)` adjusts bias based on surface angle.

---

## Step 5: Two-Pass Rendering in SandboxApp

Update `OnRender()` so the shadow pass runs first.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		if (m_WindowWidth <= 0 || m_WindowHeight <= 0) return;

+		// =========================================================================
+		// Pass 1: Render scene from light's perspective to shadow map
+		// =========================================================================
+		m_LightSpaceMatrix = ComputeLightSpaceMatrix(m_Light);
+
+		renderer.PushViewport();
+		m_ShadowMapFramebuffer->Bind();  // Also sets the viewport to 2048x2048
+		renderer.ClearDepth();           // Clear depth buffer (no color attachment)
+
+		// Render scene geometry (only need depth, no lighting)
+		m_ShadowDepthShader->Bind();
+		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
+		m_Scene.Render(renderer, *m_ShadowDepthShader, m_Camera);
+
+		m_ShadowMapFramebuffer->Unbind();
+		renderer.PopViewport();          // Back to the viewport from before this pass
+
+		// =========================================================================
+		// Pass 2: Render scene normally with shadows
+		// =========================================================================
 		// Set light uniforms
 		m_DefaultLitShader->Bind();
...
 		m_DefaultLitShader->SetVec3("u_LightSpecular", m_Light.Specular);
 		m_DefaultLitShader->SetVec3("u_ViewPos", m_Camera.GetPosition());
+
+		// Set shadow mapping uniforms (shadow map in texture slot 1)
+		m_DefaultLitShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
+		m_ShadowMapDepth->Bind(1);
+		m_DefaultLitShader->SetInt("u_ShadowMap", 1);

 		// =========================================================================
```

> [!NOTE]
> The console now warns once each that `u_MainTex`, `u_MVP`, `u_ObjectColor`, `u_Roughness` and `u_UseTexture` were not found. `Scene::Render()` sets them for every shader, and the depth shader does not need them. The warnings are harmless.

Everything after these lines stays: the offscreen pass and the screen pass from Chapter 27 both draw with the lit shader, so both show the shadows. Without `PopViewport()`, everything that is drawn after the shadow pass and does not set its own viewport would get the size of the shadow map.

| Before (Chapter 28) | After this step |
|---|---|
| ![Cube, duck and pyramid on the ground without shadows](../images/29-no-shadows.png) | ![The same view with shadows: each object darkens the ground next to it, and the head of the duck darkens its back](../images/29-shadows.png) |

Build and run now to see the first shadows. Each object darkens the ground next to it, and the head of the duck throws a shadow on its back.

> [!IMPORTANT]
> **Texture slot management**: The object texture uses slot 0 (`u_MainTex`). The shadow map uses slot 1 (`u_ShadowMap`). Ensure these don't conflict.

---

## Step 6: Add a Safety Margin with Polygon Offset

The bias in `CalculateShadow()` already removes the acne in our scene, so do not expect a visible change in this step. The bias is a fixed guess, though. A larger `orthoSize` or a smaller shadow map makes each texel cover more surface, and the guess can become too small. OpenGL's polygon offset moves the depth values in the shadow map itself. It takes the slope from the real triangle, so it is a good second protection.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		renderer.ClearDepth();           // Clear depth buffer (no color attachment)

+		// Enable polygon offset to reduce shadow acne
+		renderer.EnablePolygonOffset(2.0f, 4.0f);  // Factor, units
+
 		// Render scene geometry (only need depth, no lighting)
 		m_ShadowDepthShader->Bind();
...
 		m_Scene.Render(renderer, *m_ShadowDepthShader, m_Camera);

+		// Every later pass needs unshifted depth
+		renderer.DisablePolygonOffset();
 		m_ShadowMapFramebuffer->Unbind();
```

> [!TIP]
> **Tuning polygon offset:**
> - `factor`: Slope-based offset (2.0 - 4.0 typical)
> - `units`: Constant offset (4.0 - 8.0 typical)
> 
> Start with (2.0, 4.0). If shadow acne persists, increase both. If peter panning occurs, decrease them.

| Without any bias | After this step |
|---|---|
| ![Shadow acne: the duck, the cube and the ground are covered with dark lines and dots](../images/29-acne.png) | ![The same view without acne: all lit surfaces are clean](../images/29-acne-fixed.png) |

The left picture shows shadow acne on every surface that the light reaches. It needs a temporary change: `bias` set to `0.0` in `CalculateShadow()`, and no polygon offset. The right picture shows this step, with the slope-scaled bias and the polygon offset. It looks the same without the offset.

---

## Step 7: Add PCF for Soft Shadows

**Percentage Closer Filtering (PCF)** compares the fragment with multiple shadow map texels and averages the results, creating soft shadow edges.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 uniform sampler2D u_ShadowMap;

-// Calculate shadow (0.0 = lit, 1.0 = in shadow)
+// Calculate shadow with PCF (0.0 = lit, 1.0 = in shadow, in between = soft edge)
 float CalculateShadow(vec4 fragPosLightSpace, vec3 normal, vec3 lightDir)
 {
...
     float bias = max(0.005 * (1.0 - dot(normal, lightDir)), 0.001);

-    // Compare with the closest depth the light can see
-    float closestDepth = texture(u_ShadowMap, projCoords.xy).r;
-    float shadow = currentDepth - bias > closestDepth ? 1.0 : 0.0;
+    // PCF: Sample 3x3 kernel and average
+    float shadow = 0.0;
+    vec2 texelSize = 1.0 / textureSize(u_ShadowMap, 0);  // Size of one texel

-    return shadow;
+    for (int x = -1; x <= 1; ++x)
+    {
+        for (int y = -1; y <= 1; ++y)
+        {
+            // Sample neighboring texel and accumulate the comparison
+            vec2 offset = vec2(x, y) * texelSize;
+            float closestDepth = texture(u_ShadowMap, projCoords.xy + offset).r;
+            shadow += currentDepth - bias > closestDepth ? 1.0 : 0.0;
+        }
+    }
+
+    // Average over 9 samples
+    return shadow / 9.0;
 }
```

> [!NOTE]
> **PCF Tradeoff**: 3×3 kernel = 9 samples per fragment. Larger kernels (5×5, 7×7) give softer shadows but cost more performance. For real-time applications, 3×3 is a good balance.

| One sample (Step 6) | PCF with 9 samples |
|---|---|
| ![Close view of the shadow on the back of the duck: the edge is hard and jagged](../images/29-hard-edge.png) | ![The same edge with PCF: small steps from dark to bright](../images/29-pcf.png) |

This is the edge of the shadow on the back of the duck, seen from very close. With one sample it is hard and jagged. With PCF it changes from dark to bright in small steps.

---

## Step 8: Shadow Map Preview in ImGui

Add a debug panel to visualize the shadow map depth texture.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
+		// Shadow Map Preview (toggle with F3)
+		// =========================================================================
+		if (m_ShowShadowMap)
+		{
+			uiManager.StartFixedWindow("Shadow Map Debug", 360.0f, 420.0f);
+
+			unsigned int shadowTexID = m_ShadowMapDepth->GetID();
+			float displaySize = 320.0f;
+			uiManager.Image(
+				reinterpret_cast<void*>(static_cast<uintptr_t>(shadowTexID)),
+				displaySize,
+				displaySize
+			);
+
+			uiManager.Separator();
+			uiManager.Text("Shadow Map: %dx%d",
+				m_ShadowMapFramebuffer->GetWidth(),
+				m_ShadowMapFramebuffer->GetHeight()
+			);
+			uiManager.Checkbox("Show Shadow Map", &m_ShowShadowMap);
+
+			uiManager.EndWindow();
+		}
+
+		// =========================================================================
 		// Scene Objects Panel
 		// =========================================================================
```

Add an F3 toggle to the key handler in `OnEvent()`.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 					return true;  // Consumed
 				}
+				// F3 toggles Shadow Map Preview
+				if (event.GetKeyCode() == VizEngine::KeyCode::F3 && !event.IsRepeat())
+				{
+					m_ShowShadowMap = !m_ShowShadowMap;
+					VP_INFO("Shadow Map Preview: {}", m_ShowShadowMap ? "ON" : "OFF");
+					return true;  // Consumed
+				}
 				return false;
 			}
```

> [!TIP]
> The preview is red, because a depth texture has only one channel and ImGui shows it as red. Dark areas are near the light, bright areas are far from it, and full red (1.0) means nothing was drawn there. This visualization helps debug shadow coverage and resolution issues.

![Sandbox with the Shadow Map Debug panel: a dark red square with three darker shapes on a bright red background](../images/29-shadow-map.png)

The panel shows the scene as the light sees it. The large dark square is the ground, and the three small shapes on it are the cube, the duck and the pyramid. The bright red area around it is empty. The preview in the picture is larger than yours: `displaySize` is temporarily `600.0f`.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Shadow acne** (stripes on surfaces) | One texel stores one depth for a patch of surface | Increase polygon offset or shader bias |
| **Peter panning** (shadows detached) | Bias too large | Decrease polygon offset or bias values |
| **No shadows visible** | Shadow map not bound or wrong texture slot | Verify `m_ShadowMapDepth->Bind(1)` and `SetInt("u_ShadowMap", 1)` |
| **Shadows cut off at edges** | Orthographic bounds too small | Increase `orthoSize` in light projection |
| **Blocky/pixelated shadows** | Shadow map resolution too low | Increase resolution (1024 → 2048) or use PCF |
| **Shadow map appears black** | Not clearing depth buffer | Ensure `renderer.ClearDepth()` in Pass 1 |
| **PCF samples outside bounds** | Shadow map edges | Add bounds check: `if (projCoords.x < 0.0 || projCoords.x > 1.0 ...) return 0.0;` |
| **Entire scene in shadow** | Light-space matrix incorrect | Verify `lightView` and `lightProjection` calculations |

---

## Best Practices

### 1. Shadow Map Resolution

Choose resolution based on quality needs and performance budget:

| Resolution | Use Case | Performance |
|------------|----------|-------------|
| **1024×1024** | Mobile, low-end PCs, distant shadows | Fast |
| **2048×2048** | Desktop, medium quality | Moderate |
| **4096×4096** | High-end, close-up shadows | Expensive |

> [!TIP]
> Start with 2048×2048, as in this chapter. Go down to 1024 if the shadow pass is too slow, and use 4096 only if targeting high-end systems.

### 2. Depth Bias Tuning

**Shader bias**: `max(0.005 * (1.0 - dot(normal, lightDir)), 0.001)`
- Increase `0.005` if acne persists
- Decrease `0.001` minimum to reduce peter panning

**Polygon offset**: `glPolygonOffset(factor, units)`
- Start with `(2.0, 4.0)`
- Increase if acne remains
- Decrease if peter panning occurs

### 3. PCF Kernel Size

| Kernel Size | Samples | Quality | Performance |
|-------------|---------|---------|-------------|
| **3×3** | 9 | Soft edges | Moderate |
| **5×5** | 25 | Very soft | Expensive |
| **7×7** | 49 | Ultra soft | Very expensive |

Use 3×3 for real-time applications. Larger kernels are for offline rendering or high-end GPUs.

### 4. Orthographic Bounds

The `orthoSize` parameter controls shadow coverage:

```cpp
float orthoSize = 10.0f;  // Covers [-10, 10] in X and Y
```

- **Too small**: Shadows disappear at scene edges
- **Too large**: Shadow quality decreases (fewer texels per world unit)

**Rule of thumb**: Set `orthoSize` just large enough to cover your scene with 10-20% padding.

### 5. Cascaded Shadow Maps (Preview)

For large scenes with distant views, a single shadow map wastes resolution:
- Close objects need high detail
- Distant objects need low detail

**Cascaded Shadow Maps (CSM)** use multiple shadow maps at different distances:
- Near cascade: 0-10 meters, 2048×2048
- Mid cascade: 10-50 meters, 1024×1024
- Far cascade: 50-200 meters, 512×512

This is beyond the scope of this chapter but is the industry standard for open-world games.

---

## Step 9: Build and Run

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

1. **Build and run** the application
2. **Verify Pass 1** completes without errors (check console logs)
3. **Check shadows appear** on the ground and between objects
4. **Test F3 toggle** to view shadow map depth texture
5. **Observe shadow quality**:
   - Soft edges from PCF
   - No obvious acne or peter panning
   - Shadows update as light direction changes
6. **Adjust bias** if artifacts are visible
7. **Test scene movement** - shadows should follow objects correctly

---

## Milestone

**Chapter 29 Complete - Shadow Mapping**

You have:
- Implemented two-pass shadow mapping using framebuffers
- Added a viewport stack to `Renderer`, so a pass can restore the viewport it found
- Rendered depth maps from the light's perspective
- Calculated light-space transformations with orthographic projection
- Applied shadows in shaders using depth comparison
- Fixed shadow acne with polygon offset and slope-scaled bias
- Softened shadow edges with PCF (Percentage Closer Filtering)
- Added shadow map visualization for debugging

Your scenes now have **realistic shadows** that respond to light direction and object occlusion. This is a foundational technique used in virtually all modern 3D games and renderers.

---

## What's Next

In **Chapter 30: Cubemaps and HDR Environment Maps**, we'll convert equirectangular HDR images to cubemap textures using modern shader-based workflows.

> **Next:** [Chapter 30: Cubemaps and HDR Environment Maps](30_CubemapsAndHDR.md)

> **Previous:** [Chapter 28: Advanced Texture Configuration](28_TextureParameters.md)

