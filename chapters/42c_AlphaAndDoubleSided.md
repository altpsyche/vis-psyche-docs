\newpage

# Chapter 42c: Alpha and Double-Sided Surfaces

Read the last two parts of a glTF material: how it uses alpha, and whether its surfaces have a back. Leaves get their shape from a texture, thin surfaces are lit from both sides, and glass no longer throws the shadow of a brick.

---

## Introduction

A leaf has a complicated outline. Nobody builds it from triangles. Instead, an artist makes a simple card with a few triangles and puts a picture of the leaf on it. The alpha channel of the picture says which parts of the card are leaf and which are nothing.

Load a plant with the engine from **Chapter 42b**, and you see the cards:

- **The nothing is drawn.** The shader never looks at the alpha of the texture.
- **The back is wrong.** A leaf is one layer thick, and you can see it from both sides. The normal always points away from the front, so the back is lit as if it were the front.

A glTF file says for each material what to do in both cases. In this chapter we read it and make every pass follow it: the main pass, the shadow map and the outline.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Material**, **Model** update | Load the alpha mode, the cutoff and the double-sided flag. |
| **SceneObject** update | The same three values, and `BindAlpha()`, `IsTransparent()` and `GetCutoff()`. |
| **PBRMaterial** update | The cutoff as a parameter. |
| Three shaders update | Discard fragments below the cutoff, and turn the normal on the back. |
| **SandboxApp** update | Shadow pass, main pass and outline follow the material. Flowers in a glass vase. New controls in the panel. |

---

## Background

### Three ways to use alpha

glTF gives each material one of three modes:

| Mode | A fragment is... | Drawn | Used for |
|---|---|---|---|
| `Opaque` | always there | with the opaque objects | stone, metal |
| `Mask` | there or not, decided by a **cutoff** | with the opaque objects | leaves, fences, hair |
| `Blend` | mixed with what is behind it | after them, sorted (**Chapter 33**) | glass, smoke |

`Mask` is the interesting one. It has no in-between values, so there is nothing to mix and nothing to sort. A masked object can write depth like any other. It costs almost nothing extra, and this is why nearly all plants in games use it.

### Discard

In GLSL, `discard` ends the fragment shader without a result. The fragment writes no color, no depth and no stencil value. For the picture it is as if the triangle had a hole there.

### All passes must agree

We draw an object more than once: into the shadow map, into the HDR framebuffer, and twice for its outline. If one pass draws the whole card and another one only the leaf, you see it at once. The leaf gets a square shadow, or a square border.

So every pass needs the alpha test, with the same texture and the same cutoff.

### The back of a surface

A triangle has a front and a back (**Chapter 32**). For a closed object like our duck, the backs are inside and nobody sees them. The GPU can skip them, which is called back-face culling.

For a leaf, a sheet of paper or a flag, both sides are visible. glTF marks such a material with `doubleSided`. Then two things change: the back is not culled, and its normal is turned around, so that light from behind arrives on the back.

---

## Step 1: Read Them from the File

**Update `VizEngine/src/VizEngine/Core/Material.h`:**

```diff
         // Emissive
         glm::vec3 EmissiveFactor = glm::vec3(0.0f);

+        // Alpha mode
+        enum class AlphaMode { Opaque, Mask, Blend };
+        AlphaMode Alpha = AlphaMode::Opaque;
+        float     AlphaCutoff = 0.5f;
+
+        // Double-sided rendering
+        bool DoubleSided = false;
+
         Material() = default;
```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
                 static_cast<float>(gltfMat.emissiveFactor[2])
             );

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
+
             m_Model->m_Materials.push_back(std::move(material));
```

`tinygltf` fills in the defaults of the format: `OPAQUE`, a cutoff of 0.5, and one side.

The object needs the values too, and three small functions that all passes share:

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
 #include "VizEngine/Core/Transform.h"
 #include "VizEngine/Core/Mesh.h"
+#include "VizEngine/Core/Material.h"
 #include "VizEngine/OpenGL/Texture.h"
...
 namespace VizEngine
 {
+    class Shader;
+
     /**
...
         glm::vec3 EmissiveFactor = glm::vec3(0.0f);

+        // How the alpha is used, and whether the back is visible (Chapter 42c)
+        Material::AlphaMode Alpha = Material::AlphaMode::Opaque;
+        float AlphaCutoff = 0.5f;
+        bool DoubleSided = false;
+
         // Instancing (Chapter 35)
...
         bool Active = true;                          // Enable/disable rendering
         std::string Name = "Object";                 // Display name for UI
+
+        // Upload what decides about the shape: opacity, cutoff and the texture with the alpha channel.
+        // For the passes that need no other part of the material
+        void BindAlpha(Shader& shader) const;
+
+        // Blended over the picture, after all opaque objects. An alpha below 1 is enough,
+        // except for a mask, where it only moves the cutoff
+        bool IsTransparent() const
+        {
+            return Alpha == Material::AlphaMode::Blend || (Alpha == Material::AlphaMode::Opaque && Color.a < 1.0f);
+        }
+
+        // Opacity below which there is no surface. 0 = keep everything
+        float GetCutoff() const { return Alpha == Material::AlphaMode::Mask ? AlphaCutoff : 0.0f; }
     };
```

**Create `VizEngine/src/VizEngine/Core/SceneObject.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/SceneObject.cpp

#include "VizEngine/Core/SceneObject.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Shader.h"

namespace VizEngine
{
    void SceneObject::BindAlpha(Shader& shader) const
    {
        shader.SetFloat("u_Alpha", Color.a);
        shader.SetFloat("u_AlphaCutoff", GetCutoff());
        shader.SetBool("u_UseAlbedoTexture", TexturePtr != nullptr);
        if (TexturePtr)
            TexturePtr->Bind(TextureSlots::Albedo);
    }
}
```

In the `VIZENGINE_SOURCES` section (Core subsection), add:

```cmake
    src/VizEngine/Core/SceneObject.cpp
```

**`BindAlpha()`** is for the passes that only want to know the shape. The shadow pass has no use for metalness.

**`IsTransparent()`** replaces the test `Color.a < 1`. The old rule still holds: lower the alpha of an opaque object in the panel, and it becomes glass. glTF is stricter here and ignores the alpha of an opaque material. For a mask, a lower alpha does not make the object transparent. It is multiplied with the texture, so more of the surface falls below the cutoff.

---

## Step 2: The Shaders

The test is one function. GLSL has no `#include`, so each of the three shaders gets its own copy.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 uniform float u_AO;              // Ambient occlusion
 uniform float u_Alpha;           // Opacity (Chapter 33: Blending)
+uniform float u_AlphaCutoff;     // Below this there is no surface. 0 = keep everything

 // Every sampler gets its own fixed texture unit (same numbers as TextureSlots in Commons.h).
...
 // ============================================================================
 // Main Fragment Shader
 // ============================================================================
+// Opacity of the surface. Discards the fragment below the cutoff (Chapter 42c)
+float TestAlpha(vec2 texCoords)
+{
+    float alpha = u_Alpha;
+    if (u_UseAlbedoTexture)
+        alpha *= texture(u_AlbedoTexture, texCoords).a;
+
+    if (alpha < u_AlphaCutoff)
+        discard;
+    return alpha;
+}
+
 void main()
 {
+    float alpha = TestAlpha(v_TexCoords);
+
     // Normalize interpolated vectors
     vec3 N = normalize(v_Normal);
...
         N = normalize(v_TBN * normalMap);    // Transform to world space via TBN
     }

+    // The normal points away from the front. Seen from behind, it has to point the other way (Chapter 42c)
+    if (!gl_FrontFacing)
+        N = -N;
+
     vec3 V = normalize(u_ViewPos - v_WorldPos);
...
     // Output raw linear HDR values (no tone mapping, no gamma correction)
     // These will be processed by the tone mapping shader
-    // Alpha from u_Alpha uniform (Chapter 33: Blending & Transparency)
-    FragColor = vec4(color, u_Alpha);
+    // Alpha only matters while blending is on (Chapter 33: Blending & Transparency)
+    FragColor = vec4(color, alpha);
 }
```

With a cutoff of 0, no fragment is discarded: alpha is never below 0. So the same shader serves all three modes.

**The normal is turned after normal mapping.** A bump that comes out of the front goes into the back. Turning the final normal does both at once.

**The output has the alpha of the texture now.** Before, only `u_Alpha` counted. This matters for blended materials, such as a label with soft edges.

**Update `VizEngine/src/resources/shaders/shadow_depth.shader`:**

```diff
 #version 460 core

 layout(location = 0) in vec4 aPos;
+layout(location = 3) in vec2 aTexCoords;
+
+out vec2 v_TexCoords;

 uniform mat4 u_LightSpaceMatrix;  // Light's projection * view
 uniform mat4 u_Model;              // Model matrix
...
 {
     // Transform vertex to light's clip space
     gl_Position = u_LightSpaceMatrix * u_Model * aPos;
+    v_TexCoords = aTexCoords;
 }


 #shader fragment
 #version 460 core

+in vec2 v_TexCoords;
+
+layout(binding = 0) uniform sampler2D u_AlbedoTexture;
+uniform bool u_UseAlbedoTexture;
+uniform float u_Alpha;
+uniform float u_AlphaCutoff;
+
+// Same function as in defaultlit.shader (Chapter 42c)
+float TestAlpha(vec2 texCoords)
+{
+    float alpha = u_Alpha;
+    if (u_UseAlbedoTexture)
+        alpha *= texture(u_AlbedoTexture, texCoords).a;
+
+    if (alpha < u_AlphaCutoff)
+        discard;
+    return alpha;
+}
+
 void main()
 {
-    // Fragment shader can be empty
-    // Depth is written automatically to GL_DEPTH_ATTACHMENT
-    // No color output needed for depth-only pass
+    // Depth is written automatically, but not for a discarded fragment
+    TestAlpha(v_TexCoords);
 }
```

**Update `VizEngine/src/resources/shaders/outline.shader`:**

```diff

 // Chapter 32: Simple solid-color shader for stencil outlines
 layout(location = 0) in vec4 aPos;
+layout(location = 3) in vec2 aTexCoords;
+
+out vec2 v_TexCoords;

 uniform mat4 u_Model;
 uniform mat4 u_View;
...
 void main()
 {
     gl_Position = u_Projection * u_View * u_Model * aPos;
+    v_TexCoords = aTexCoords;
 }


...

 out vec4 FragColor;

+in vec2 v_TexCoords;
+
 uniform vec4 u_OutlineColor;

+layout(binding = 0) uniform sampler2D u_AlbedoTexture;
+uniform bool u_UseAlbedoTexture;
+uniform float u_Alpha;
+uniform float u_AlphaCutoff;
+
+// Same function as in defaultlit.shader (Chapter 42c)
+float TestAlpha(vec2 texCoords)
+{
+    float alpha = u_Alpha;
+    if (u_UseAlbedoTexture)
+        alpha *= texture(u_AlbedoTexture, texCoords).a;
+
+    if (alpha < u_AlphaCutoff)
+        discard;
+    return alpha;
+}
+
 void main()
 {
+    TestAlpha(v_TexCoords);  // The outline of a leaf, not of the card it is painted on
     FragColor = u_OutlineColor;
 }
```

`shadow_depth_instanced.shader` stays as it is. The instanced cubes have no texture.

---

## Step 3: The Main Pass

**Update `VizEngine/src/VizEngine/Renderer/PBRMaterial.h`:**

```diff
         void SetAlpha(float alpha);
         float GetAlpha() const;

+        // Fragments with a lower opacity are not drawn. 0 = draw all
+        void SetAlphaCutoff(float cutoff);
+        float GetAlphaCutoff() const;
+
         // Light the surface gives off itself, in linear color. No upper limit, black = none
         void SetEmissiveFactor(const glm::vec3& factor);
         glm::vec3 GetEmissiveFactor() const;
...
         float m_Roughness = 0.5f;
         float m_AO = 1.0f;
         float m_Alpha = 1.0f;
+        float m_AlphaCutoff = 0.0f;
         glm::vec3 m_EmissiveFactor = glm::vec3(0.0f);

         // Lower hemisphere fallback
```

**Update `VizEngine/src/VizEngine/Renderer/PBRMaterial.cpp`:**

```diff
         SetBool("u_UseAlbedoTexture", false);
         SetBool("u_UseNormalMap", false);
         SetFloat("u_Alpha", m_Alpha);
+        SetFloat("u_AlphaCutoff", m_AlphaCutoff);
         SetVec3("u_EmissiveFactor", m_EmissiveFactor);
         SetBool("u_UseIBL", false);

...
         return m_Alpha;
     }

+    void PBRMaterial::SetAlphaCutoff(float cutoff)
+    {
+        m_AlphaCutoff = glm::clamp(cutoff, 0.0f, 1.0f);
+        SetFloat("u_AlphaCutoff", m_AlphaCutoff);
+    }
+
+    float PBRMaterial::GetAlphaCutoff() const
+    {
+        return m_AlphaCutoff;
+    }
+
     void PBRMaterial::SetEmissiveFactor(const glm::vec3& factor)
     {
         m_EmissiveFactor = glm::max(factor, glm::vec3(0.0f));
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		obj.EmissiveTexturePtr = material.EmissiveTexture;
 		obj.EmissiveFactor = material.EmissiveFactor;
+		obj.Alpha = material.Alpha;
+		obj.AlphaCutoff = material.AlphaCutoff;
+		obj.DoubleSided = material.DoubleSided;
 	}
...
 		m_PBRMaterial->SetAlbedo(glm::vec3(obj.Color));
 		m_PBRMaterial->SetAlpha(obj.Color.a);
+		m_PBRMaterial->SetAlphaCutoff(obj.GetCutoff());
 		m_PBRMaterial->SetMetallic(obj.Metallic);
...
 		m_DefaultLitShader->SetMatrix4fv("u_Model", model);
 		m_DefaultLitShader->SetMatrix3fv("u_NormalMatrix", normalMatrix);

+		// Without the back faces, glass has one layer per object (Chapter 33)
+		obj.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+
 		renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_DefaultLitShader);
 	}
...
 			if (obj.InstanceCount > 0)
 			{
+				renderer.DisableFaceCulling();  // RenderSingleObject() may leave it on
 				RenderInstancedObject(obj, renderer);
 				continue;
 			}
-			if (obj.Color.a < 1.0f) continue;  // Drawn by RenderTransparentObjects()
+			if (obj.IsTransparent()) continue;  // Drawn by RenderTransparentObjects()
 			RenderSingleObject(obj, renderer);
 		}
+		renderer.DisableFaceCulling();
 	}
...
 			auto& obj = m_Scene[i];
 			if (!obj.Active || !obj.MeshPtr) continue;
-			if (obj.InstanceCount <= 0 && obj.Color.a < 1.0f)
+			if (obj.InstanceCount <= 0 && obj.IsTransparent())
 				transparentIndices.push_back(i);
 		}
...
 		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
 		renderer.SetDepthMask(false);  // Test depth, but do not write it
-		renderer.EnableFaceCulling();  // One layer per object: skip the faces on the far side

 		for (size_t idx : transparentIndices)
```

**Culling** is set for each object now. `RenderTransparentObjects()` loses its own call, because `RenderSingleObject()` covers it. After the loops we switch culling off again: the instanced objects, the sky and the fullscreen passes were written without it.

---

## Step 4: Shadow and Outline

`Scene::Render()` knows nothing about alpha, and the shadow pass is the last place that calls it. The pass gets its own loop, which uploads only what it needs:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Render scene geometry (only need depth, no lighting)
 		m_ShadowDepthShader->Bind();
 		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", m_LightSpaceMatrix);
-		m_Scene.Render(renderer, *m_ShadowDepthShader, m_Camera);
+		for (auto& obj : m_Scene)
+		{
+			if (!obj.Active || !obj.MeshPtr) continue;
+			if (obj.InstanceCount > 0) continue;
+
+			m_ShadowDepthShader->SetMatrix4fv("u_Model", obj.ObjectTransform.GetModelMatrix());
+
+			// Depth is all or nothing, so a blended surface casts a shadow from half opacity on (Chapter 42c)
+			obj.BindAlpha(*m_ShadowDepthShader);
+			if (obj.IsTransparent())
+				m_ShadowDepthShader->SetFloat("u_AlphaCutoff", 0.5f);
+
+			renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_ShadowDepthShader);
+		}

 		// Instanced objects: model matrices come from vertex attributes, not u_Model
...
 		m_OutlineShader->SetMatrix4fv("u_View", m_Camera.GetViewMatrix());
 		m_OutlineShader->SetMatrix4fv("u_Projection", m_Camera.GetProjectionMatrix());
 		m_OutlineShader->SetVec4("u_OutlineColor", m_OutlineColor);
+		obj.BindAlpha(*m_OutlineShader);

 		glm::mat4 scaledModel = glm::scale(
...
 		// Restore state
+		renderer.DisableFaceCulling();
 		renderer.DisableBlending();
 		renderer.SetDepthMask(true);
 		renderer.SetStencilMask(0xFF);
```

**The shadow pass treats blended surfaces as a mask.** A shadow map stores one depth, so a surface is either in it or not (**Chapter 33**). Until now, all glass was in it and threw the shadow of a solid wall. Now an opacity of 0.5 is the limit. Our glass pane has 0.4, so its shadow disappears. Real glass is between the two: it throws a faint shadow.

There is no culling in the shadow pass. The ground is a single layer, and a wall like that should block the sun from both sides.

**The outline** needs little. Its first pass uses `RenderSingleObject()`, so it already has the right fragments and faces. The second pass keeps the culling of the first one.

Nothing calls `Scene::Render()` any more, so remove it:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 #include "VizEngine/Core.h"
 #include "SceneObject.h"
-#include "Camera.h"
-#include "VizEngine/OpenGL/Renderer.h"
-#include "VizEngine/OpenGL/Shader.h"
 #include <vector>
 #include <memory>
...
         auto begin() const { return m_Objects.begin(); }
         auto end() const { return m_Objects.end(); }

-        // Render all active objects
-        void Render(Renderer& renderer, Shader& shader, const Camera& camera);
-
     private:
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
     void Scene::Clear()
     {
         m_Objects.clear();
     }

-    void Scene::Render(Renderer& renderer, Shader& shader, const Camera& camera)
-    {
-        shader.Bind();
-
-        // Explicitly set texture slot for main texture
-        shader.SetInt("u_MainTex", 0);
-
-        for (auto& obj : m_Objects)
-        {
-            if (!obj.Active) continue;
-            if (!obj.MeshPtr) continue;
-            if (obj.InstanceCount > 0) continue;  // Needs a shader that reads the instance buffer (Chapter 35)
-
-            // Matrices
-            glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
-            glm::mat4 mvp = camera.GetViewProjectionMatrix() * model;
-
-            // Uniforms
-            shader.SetMatrix4fv("u_MVP", mvp);
-            shader.SetMatrix4fv("u_Model", model);
-            shader.SetVec4("u_ObjectColor", obj.Color);
-            shader.SetFloat("u_Roughness", obj.Roughness);
-
-            // Texture
-            shader.SetBool("u_UseTexture", obj.TexturePtr != nullptr);
-            if (obj.TexturePtr)
-                obj.TexturePtr->Bind();
-
-            // Draw using renderer
-            renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), shader);
-        }
-    }
-
 }  // namespace VizEngine
```

A scene now only stores objects. How they are drawn is the business of the passes.

Build and run now. The picture is the same as after **Chapter 42b**, except that the shadow of the glass pane is gone.

---

## Step 5: Flowers in a Vase

The model **Glass Vase with Flowers** from the glTF samples has what we need: flowers with a mask that are double-sided, and glass that is blended. It is one file of 1.8 MB in the public domain (CC0). If you have the whole sample repository, you have it already. Otherwise download it, from the folder of your project:

```bash
# Windows (PowerShell)
curl.exe -L --create-dirs -o VizEngine/assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb

# Linux
curl -L --create-dirs -o VizEngine/assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb
```

**Update `Sandbox/CMakeLists.txt`:**

```diff
     COMMAND ${CMAKE_COMMAND} -E copy
         "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb"
         "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/WaterBottle/glTF-Binary/"
+    COMMAND ${CMAKE_COMMAND} -E make_directory "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary"
+    COMMAND ${CMAKE_COMMAND} -E copy
+        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb"
+        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/"
     VERBATIM
 )
 add_dependencies(Sandbox SandboxResources)
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Chapter 35: Instancing Demo Setup
 		// =========================================================================
 		SetupInstancingDemo();
+
+		// =========================================================================
+		// Chapter 42c: Cut-out leaves in a glass vase
+		// =========================================================================
+		CreateVase();
 	}
...
 		for (auto& obj : m_Scene)
 		{
 			if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
+			if (obj.Name == "Flowers" || obj.Name == "Vase") continue;
 			obj.ObjectTransform.Rotation.y += m_RotationSpeed * deltaTime;
 		}
...
+	// Chapter 42c: one model with both kinds of alpha. The leaves are cut out, the glass is blended
+	void CreateVase()
+	{
+		auto model = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb");
+		if (!model || model->GetMeshCount() < 2)
+		{
+			VP_ERROR("Failed to load Glass Vase model!");
+			return;
+		}
+
+		const glm::vec3 position(4.2f, -1.0f, -5.5f);
+		const float scale = 16.0f;
+
+		// The file places its meshes with nodes, which our loader does not read. These are their values
+		auto& flowers = m_Scene.Add(model->GetMeshes()[0], "Flowers");
+		flowers.ObjectTransform.Position = position + scale * glm::vec3(0.0016f, 0.0380f, -0.0022f);
+		flowers.ObjectTransform.Scale = glm::vec3(scale);
+		ApplyMaterial(flowers, model->GetMaterialForMesh(0));
+
+		auto& vase = m_Scene.Add(model->GetMeshes()[1], "Vase");
+		vase.ObjectTransform.Position = position;
+		vase.ObjectTransform.Rotation.x = glm::radians(90.0f);
+		vase.ObjectTransform.Scale = glm::vec3(scale);
+		ApplyMaterial(vase, model->GetMaterialForMesh(1));
+	}
+
 	// Create a grid of instanced cubes
 	void SetupInstancingDemo()
 	{
```

**Two objects**, because the two meshes have different materials and go through different passes. The flowers are drawn with the opaque objects, the vase after them. So you see the flowers through the glass without any sorting between the two.

**The positions** come from the nodes of the file, which our loader ignores. The glass was modelled lying down, and its node turns it upright. The file has a third mesh, a vase with real refraction. That needs a glTF extension that we do not read, so we leave it out.

**The vase does not turn.** The flowers and the glass have their origins in different places. With the rotation of the other objects, each would turn around its own.

---

## Step 6: The Panel

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			uiManager.SliderFloat("AO", &obj.AO, 0.0f, 1.0f);
 			uiManager.DragFloat3("Emissive", &obj.EmissiveFactor.x, 0.05f, 0.0f, 100.0f);

+			// How the alpha is used, and the back of the surface (Chapter 42c)
+			using AlphaMode = VizEngine::Material::AlphaMode;
+			const char* const alphaModes[] = { "Opaque", "Mask", "Blend" };
+			int alphaMode = static_cast<int>(obj.Alpha);
+			if (uiManager.Combo("Alpha Mode", &alphaMode, alphaModes, 3))
+				obj.Alpha = static_cast<AlphaMode>(alphaMode);
+			if (obj.Alpha == AlphaMode::Mask)
+				uiManager.SliderFloat("Alpha Cutoff", &obj.AlphaCutoff, 0.0f, 1.0f);
+			uiManager.Checkbox("Double-Sided", &obj.DoubleSided);
+
 			uiManager.Separator();
 			if (uiManager.Button("Delete Object"))
```

The cutoff only appears for a mask, because the other two modes do not use it. This is the panel for the flowers:

![The panel for Flowers. The part Material has a list Preset, sliders for Roughness, Metallic and AO, the Alpha Mode Mask with a cutoff of 0.5, and a switched on Double-Sided box](../images/42c-panel.png)

### Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
cd build\bin\Debug
.\Sandbox.exe
cd ..\..\..

# Linux
cmake -B build
cmake --build build
cd build/bin
./Sandbox
cd ../..
```

### Check it

1. **Look at the vase.** It stands to the left of the bottle and the wicker cube. The shadow on the marble has the shape of the leaves, and the glass throws none.

   ![Pink and purple flowers with green leaves in a clear glass vase. Next to it on the marble floor lies a shadow in the shape of the leaves and flowers](../images/42c-vase.png)

2. **Select Flowers and switch Double-Sided off.** Look up at them from close to the ground. Every petal and leaf that shows you its back is missing. Switch it on again.

   | Double-sided off | On |
   |---|---|
   | ![The flowers from below. Only some leaves are there, stems end in the air](../images/42c-backs-off.png) | ![The same view with all leaves and petals. Their undersides are darker than the upper sides](../images/42c-backs-on.png) |

   The undersides are dark, because their normals point to the ground now.

3. **Look at the outline** while **Flowers** is selected. It follows the leaves. It is wider at the top, because the mesh is scaled from its origin at the bottom (**Chapter 32**).

   ![The flowers with a yellow outline that follows each leaf and petal](../images/42c-outline.png)

4. **Look at the floor behind the glass pane.** Its large shadow is gone.

   | Chapter 42b | Now |
   |---|---|
   | ![The scene from above. A dark band lies on the floor from the middle to behind the pyramid](../images/42c-pane-before.png) | ![The same view without the band. Only the solid objects throw shadows](../images/42c-pane-after.png) |

### An experiment

The flower meshes follow the shape of the leaves closely, and the mask only cuts the last bit. To see what it really does, put the same material on a cube. Add this temporarily at the end of `CreateVase()`:

```cpp
		// Temporary: the material of the flowers on a cube
		auto& box = m_Scene.Add(m_CubeMesh, "Leaf Box");
		box.ObjectTransform.Position = glm::vec3(0.0f, 0.5f, -7.0f);
		box.ObjectTransform.Scale = glm::vec3(2.0f);
		ApplyMaterial(box, model->GetMaterialForMesh(0));
```

Select **Leaf Box** and switch **Alpha Mode** between **Opaque** and **Mask**:

| Opaque | Mask |
|---|---|
| ![A closed cube with leaves, petals and smeared colors between them. Its shadow is solid](../images/42c-box-opaque.png) | ![Only the leaves, petals and stems float in the air in the shape of a cube, and you see the far sides through the gaps. The shadow has holes too](../images/42c-box-mask.png) |

With **Mask**, you see the back of the far sides through the gaps. Move **Alpha Cutoff** as well: a high value eats into the leaves. Delete the lines again when you are done.

---

## Limits of the Method

- **The edges are hard.** A fragment is there or not, so masked edges show steps, and they flicker in the distance. MSAA with alpha to coverage or temporal anti-aliasing helps, and we have neither.
- **Leaves get thinner in the distance.** The mipmaps average the alpha, and small parts fall below the cutoff. Engines correct the alpha of each mip level for this.
- **The shadow pass got slower.** Its fragment shader was empty before. Now it reads a texture, and the GPU can no longer write the depth early. Engines with many objects use two shaders here, one with the test and one without. For our scene, one shader is enough.
- **Light does not pass through a leaf.** In reality, a leaf with the sun behind it glows green.
- **A double-sided blended object draws its layers in the order of its triangles.** From some directions the far side covers the near one.
- **A mirrored object shows its inside.** A negative scale swaps front and back. Use only positive values.
- **The ground cannot be seen from below.** The plane has one side. Mark it as double-sided if you want to look at it from there.
- **The alpha of vertex colors is ignored.** Every pass would have to read it.
- **Instanced objects ignore all of this.** `instanced.shader` reads only one color.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Shadow of a card instead of a leaf | The shadow pass draws the whole card | Call `BindAlpha()` with the shadow shader, and `TestAlpha()` in it |
| Undersides are as bright as the upper sides | The normal is not turned | Check `gl_FrontFacing` after normal mapping |
| The instanced cubes lose faces, or the sky and the picture disappear | Culling stays on after the loop | Call `DisableFaceCulling()` after it |
| A square border around the flowers | The outline shader draws the whole card | Call `BindAlpha()` with the outline shader |
| "Failed to load Glass Vase model!" | The file was not copied | Check the download and `Sandbox/CMakeLists.txt`, then build again |

---

## Milestone

**Chapter 42c Complete: Alpha and Double-Sided Surfaces**

At this point, your engine has:

- **Cut-out surfaces** with matching shadows and outlines
- **Double-sided surfaces** with correct light on the back, and back-face culling for everything else
- **Blended surfaces** that no longer throw a solid shadow when they are mostly clear
- **A material without gaps**: everything our loader reads from a glTF material reaches the screen

---

## Exercises

1. **Leaves that keep their shape.** Make the alpha of cut-out surfaces a little larger for each mip level, before `TestAlpha()` compares it: `if (u_AlphaCutoff > 0.0) alpha *= 1.0 + 0.25 * textureQueryLod(u_AlbedoTexture, texCoords).x;`. *Check:* move the camera away from the flowers with and without the line, and compare how many leaves are left. Then remove the condition, move away again, and explain what happens to the glass pane.
2. **Light through a leaf.** In `defaultlit.shader`, give double-sided surfaces a part of the sunlight that falls on their other side. The angle comes from `dot(-N, L)`, and the color from the leaf. *Check:* put the sun behind the flowers. They must glow, and the cube must not change.
3. **Mirrored objects.** A negative scale swaps front and back. Find out from the determinant of the model matrix whether an object is mirrored, and tell OpenGL with `glFrontFace()`. *Check:* the duck with a scale of -1 on one axis, set in the code, looks like its mirror image, and you do not see its inside.

---

## What's Next

In **Chapter 43: Scene Renderer Architecture**, we'll move the render loop out of SandboxApp and into a SceneRenderer that belongs to the engine. The maps, the alpha test and the culling move with it.

> **Next:** [Chapter 43: Scene Renderer Architecture](43_SceneRendererArchitecture.md)

> **Previous:** [Chapter 42b: glTF Material Maps](42b_glTFMaterialMaps.md)

> **Index:** [Table of Contents](INDEX.md)
