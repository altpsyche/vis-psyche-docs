\newpage

# Chapter 17: Lighting

Add realistic lighting with the Blinn-Phong illumination model.

---

## Lighting Components

| Component | Effect |
|-----------|--------|
| **Ambient** | Base illumination everywhere |
| **Diffuse** | Light scattered from matte surfaces |
| **Specular** | Shiny highlights on glossy surfaces |

> [!NOTE]
> **Shader Transition**: Until now we've been using `unlit.shader` from Chapter 10. This chapter introduces `defaultlit.shader` with lighting calculations, and we'll switch to using it.

---

## How Blinn-Phong Works

The shader calculates the three components for each fragment. It needs four directions, all with length 1:

- The **normal** N points straight away from the surface. It comes from the mesh.
- The **light direction** L points from the fragment to the light.
- The **view direction** V points from the fragment to the camera.
- The **half vector** H lies in the middle between L and V. It is `normalize(L + V)`.

The **dot product** of two directions with length 1 is the cosine of the angle between them. It is 1 when they point the same way, 0 at 90 degrees, and negative beyond that.

**Ambient** is a constant. It stands for the light that bounces around in a scene and reaches every side a little.

**Diffuse** is `max(dot(N, L), 0)`. A surface that faces the light gets all of it. When the surface turns away, the same light spreads over a larger area, so each point gets less. At 90 degrees nothing is left, and `max` keeps the sides that face away at 0.

**Specular** is `max(dot(N, H), 0)` raised to a power. A mirror sends the light to the camera only where N lies exactly in the middle between L and V, which means where N and H are the same. The exponent says how exact that must be. The dot product is at most 1, and a high power makes every value below 1 fall quickly: `0.95` to the power of 8 is 0.66, but to the power of 256 it is almost 0. So a high exponent gives a small highlight, and a low one gives a wide highlight. We calculate the exponent from the roughness.

The next pictures show each part alone. They are from the end of this chapter, with the roughness of the cube at 0. To make them yourself, finish the chapter first. Then change the line that adds the parts in `defaultlit.shader`, and build again so that the shader is copied:

```glsl
vec3 result = ambient;  // or diffuse, or specular
```

| Ambient | Diffuse |
|---|---|
| ![The cube and the floor from above, very dark, with all sides of the cube equally dark](../images/17-ambient.png) | ![The same view: the top of the cube and the floor are bright, and the two visible sides of the cube are black](../images/17-diffuse.png) |

| Specular | All three together |
|---|---|
| ![A white spot on the top of the cube and a wider, dimmer glow on the floor around it, everything else black](../images/17-specular.png) | ![The cube with a bright top, a white highlight on it and dark sides, on a bright floor with a glow behind the cube](../images/17-combined.png) |

Ambient has the color of the texture, but no shape. Diffuse shows which sides face the light. The sides we see here face away from it, so they are black, and only the ambient part keeps them visible in the last picture. Specular has the color of the light and not of the texture. The floor has a higher roughness than the cube, so its glow is wider. Set the line back to `ambient + diffuse + specular` when you are done.

---

## Step 1: Create Light.h

**Create `VizEngine/src/VizEngine/Core/Light.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Light.h

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"

namespace VizEngine
{
    struct VizEngine_API DirectionalLight
    {
        glm::vec3 Direction = glm::vec3(-0.2f, -1.0f, -0.3f);

        glm::vec3 Ambient  = glm::vec3(0.2f, 0.2f, 0.2f);
        glm::vec3 Diffuse  = glm::vec3(0.8f, 0.8f, 0.8f);
        glm::vec3 Specular = glm::vec3(1.0f, 1.0f, 1.0f);

        DirectionalLight() = default;

        DirectionalLight(const glm::vec3& direction)
            : Direction(glm::normalize(direction)) {}

        DirectionalLight(const glm::vec3& direction, const glm::vec3& color)
            : Direction(glm::normalize(direction))
            , Ambient(color * 0.2f)
            , Diffuse(color * 0.8f)
            , Specular(color) {}

        glm::vec3 GetDirection() const { return glm::normalize(Direction); }
    };

    struct VizEngine_API PointLight
    {
        glm::vec3 Position = glm::vec3(0.0f, 5.0f, 0.0f);

        glm::vec3 Ambient  = glm::vec3(0.1f, 0.1f, 0.1f);
        glm::vec3 Diffuse  = glm::vec3(0.8f, 0.8f, 0.8f);
        glm::vec3 Specular = glm::vec3(1.0f, 1.0f, 1.0f);

        float Constant  = 1.0f;
        float Linear    = 0.09f;
        float Quadratic = 0.032f;

        PointLight() = default;
        PointLight(const glm::vec3& position) : Position(position) {}
    };

}  // namespace VizEngine
```

`PointLight` is a light with a position, such as a lamp. We define it here next to the directional light, but nothing uses it until **Chapter 44**.

---

## Step 2: Create Default Lit Shader

**Create `VizEngine/src/resources/shaders/defaultlit.shader`:**

```glsl
#shader vertex
#version 460 core

layout (location = 0) in vec4 aPos;      // vec4 for homogeneous coords
layout (location = 1) in vec3 aNormal;
layout (location = 2) in vec4 aColor;
layout (location = 3) in vec2 aTexCoord;

out vec3 v_FragPos;
out vec3 v_Normal;
out vec4 v_Color;
out vec2 v_TexCoord;

uniform mat4 u_Model;
uniform mat4 u_MVP;

void main()
{
    // Fragment position in world space
    v_FragPos = vec3(u_Model * aPos);

    // Transform normal to world space
    // Note: For non-uniform scaling, use inverse transpose
    v_Normal = mat3(transpose(inverse(u_Model))) * aNormal;

    v_Color = aColor;
    v_TexCoord = aTexCoord;

    gl_Position = u_MVP * aPos;
}

#shader fragment
#version 460 core

out vec4 FragColor;

in vec3 v_FragPos;
in vec3 v_Normal;
in vec4 v_Color;
in vec2 v_TexCoord;

// Light
uniform vec3 u_LightDirection;
uniform vec3 u_LightAmbient;
uniform vec3 u_LightDiffuse;
uniform vec3 u_LightSpecular;

// Camera
uniform vec3 u_ViewPos;

// Object
uniform vec4 u_ObjectColor;
uniform sampler2D u_MainTex;

// Material
uniform float u_Roughness;  // 0 = smooth/mirror-like, 1 = rough/matte

void main()
{
    // Sample texture
    vec4 texColor = texture(u_MainTex, v_TexCoord);

    // Base color: texture * vertex color * object color
    vec3 baseColor = texColor.rgb * v_Color.rgb * u_ObjectColor.rgb;

    // Normalize normal (interpolation can denormalize)
    vec3 norm = normalize(v_Normal);

    // Direction from the fragment towards the light (opposite of the light's direction)
    vec3 lightDir = normalize(-u_LightDirection);

    // === AMBIENT ===
    vec3 ambient = u_LightAmbient * baseColor;

    // === DIFFUSE ===
    float diff = max(dot(norm, lightDir), 0.0);
    vec3 diffuse = u_LightDiffuse * diff * baseColor;

    // === SPECULAR (Blinn-Phong) ===
    vec3 viewDir = normalize(u_ViewPos - v_FragPos);
    vec3 halfDir = normalize(lightDir + viewDir);

    // Convert roughness to Blinn-Phong shininess exponent.
    // Rough (1.0) → soft wide highlight (low shininess).
    // Smooth (0.0) → tight sharp highlight (high shininess).
    float shininess = mix(256.0, 8.0, u_Roughness);
    // A surface that faces away from the light (diff is 0) has no highlight.
    float spec = diff > 0.0 ? pow(max(dot(norm, halfDir), 0.0), shininess) : 0.0;
    vec3 specular = u_LightSpecular * spec;

    // Combine
    vec3 result = ambient + diffuse + specular;

    FragColor = vec4(result, texColor.a * u_ObjectColor.a);
}
```

> [!IMPORTANT]
> **Key differences from basic Phong:**
> - Uses `vec4 aPos` for homogeneous coordinates (matches Vertex struct)
> - Normal matrix computed **in-shader** for simplicity: `mat3(transpose(inverse(u_Model)))`
> - Uses `u_Roughness` (0 = smooth, 1 = rough) — same field as on `SceneObject`. The shader converts it to a Blinn-Phong shininess exponent via `mix(256.0, 8.0, u_Roughness)`.
>
> **Chapter 37** replaces this Blinn-Phong specular calculation with Cook-Torrance PBR equations. The `u_Roughness` uniform stays — only the shader math changes.

> [!WARNING]
> **Performance Note**: Computing `inverse(u_Model)` per-vertex is expensive. For learning, this in-shader approach works fine. In production, precompute the normal matrix on the CPU and pass it as a `u_NormalMatrix` uniform. **Chapter 37** implements this optimization with a `mat3 u_NormalMatrix` uniform computed as `transpose(inverse(mat3(model)))` once per object on the CPU.

---

## Step 3: Set the Per-Object Uniforms

The new shader needs two more values for each object: the model matrix, for world-space positions and normals, and the roughness.

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
             shader.SetMatrix4fv("u_MVP", mvp);
+            shader.SetMatrix4fv("u_Model", model);
             shader.SetVec4("u_ObjectColor", obj.Color);
+            shader.SetFloat("u_Roughness", obj.Roughness);
```

---

## Step 4: Update CMakeLists.txt

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/SceneObject.h
+    src/VizEngine/Core/Light.h
     # GUI headers
```

---

## Step 5: Set Light Uniforms

The light and the camera position are the same for every object, so we set them once per frame, before `Scene::Render()`.

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "OpenGL/Texture.h"
 #include "Core/Camera.h"
+#include "Core/Light.h"
 #include "Core/Mesh.h"
 #include "Core/Scene.h"
...
         {
             ImGui::ColorEdit4("Color", &obj.Color.r);
+            ImGui::SliderFloat("Roughness", &obj.Roughness, 0.0f, 1.0f);
             ImGui::Checkbox("Active", &obj.Active);
         }
...
         // Load the shader
-        Shader shader("resources/shaders/unlit.shader");
+        Shader defaultLitShader("resources/shaders/defaultlit.shader");
+
+        // Create the light
+        DirectionalLight light;
+        light.Direction = glm::vec3(-0.5f, -1.0f, 0.3f);
+        light.Ambient = glm::vec3(0.2f, 0.2f, 0.25f);
+        light.Diffuse = glm::vec3(0.8f, 0.8f, 0.75f);
+        light.Specular = glm::vec3(1.0f, 1.0f, 0.95f);

         // Give the marble to every object without a texture
...
                 scene[i].ObjectTransform.Rotation.y += 0.5f * deltaTime;

+            // Set light uniforms
+            defaultLitShader.Bind();
+            defaultLitShader.SetVec3("u_LightDirection", light.GetDirection());
+            defaultLitShader.SetVec3("u_LightAmbient", light.Ambient);
+            defaultLitShader.SetVec3("u_LightDiffuse", light.Diffuse);
+            defaultLitShader.SetVec3("u_LightSpecular", light.Specular);
+            defaultLitShader.SetVec3("u_ViewPos", camera.GetPosition());
+
             // Render the scene
-            scene.Render(renderer, shader, camera);
+            scene.Render(renderer, defaultLitShader, camera);

             // UI panels, drawn on top of the scene
```

> [!NOTE]
> `Direction` is the way the light travels. Our camera looks along +Z, so a light with a positive Z shines on the sides that we see.

---

## Step 6: Build and Run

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

The sides of the cube now have different brightness, and it changes as the cube turns.

| Before (Chapter 16) | After |
|---|---|
| ![Cube and pyramid without lighting: all sides of each object are equally bright](../images/17-unlit.png) | ![The same view with lighting: the top of the cube is bright, one side is darker, and the other is almost black. The black pyramid hardly changes](../images/17-lit.png) |

Both pictures show the same scene from the same place, a little lower and closer than the start position. Look at the cube: the texture of the pyramid is almost black, so light changes it very little. On the left, all sides of the cube have the same brightness. On the right, its top is the brightest, and the side that faces away from the light is dark.

---

## Roughness Values

| `Roughness` | Shininess (shader) | Appearance |
|-------------|-------------------|------------|
| 1.0 | 8 | Very matte |
| 0.5 | 132 | Default |
| 0.2 | 206 | Glossy |
| 0.0 | 256 | Small, sharp highlight |

`SceneObject::Roughness` starts at `0.5f`. Adjust per object for the desired look.

Move the **Roughness** slider in the Inspector to change the highlight of the cube. You cannot see it from the start position, because the light travels away from the camera there. Fly past the cube, turn around, and look down at its top from close by. The camera of these pictures is at about (1.1, 4.9, 1.2):

| Roughness 0.0 | Roughness 0.6 |
|---|---|
| ![Top of the cube with a small bright highlight, next to the Inspector with Roughness at 0.000](../images/17-roughness-low.png) | ![The same view with Roughness at 0.600: the highlight covers most of the top of the cube](../images/17-roughness-high.png) |

A smooth cube has a small highlight, and a rough one has a wide highlight. Only the cube changes: the slider belongs to the cube, and the floor keeps its roughness of 0.5. So the glow on the floor around the cube is the same in both pictures.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Flat shading | Normals zero | Mesh must have valid normals |
| Dark objects | No ambient | Increase `Ambient` component |
| Harsh specular | Low roughness | Increase `Roughness` (try 0.8+) |

---

## Milestone

**Blinn-Phong Lighting Complete**

You have:
- `DirectionalLight` with Ambient/Diffuse/Specular
- `defaultlit.shader` with `u_Roughness`-driven specular (roughness → shininess conversion in shader)
- In-shader normal matrix computation (optimized in Chapter 37)

> [!TIP]
> In **Chapter 37**, we'll upgrade `defaultlit.shader` to use Cook-Torrance PBR, replacing the `mix(256.0, 8.0, u_Roughness)` conversion with physically-based equations. The `u_Roughness` uniform and `SceneObject::Roughness` field stay unchanged — only the shader math changes.

---

## What's Next

In **Chapter 18**, we'll cover glTF format and add `tinygltf`.

> **Next:** [Chapter 18: glTF Format](18_glTFFormat.md)

> **Previous:** [Chapter 16: Dear ImGui](16_DearImGui.md)
