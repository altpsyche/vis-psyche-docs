\newpage

# Chapter 52b: Finishing the Material

`Material` has fields that no render pass reads. We found them at the end of **Chapter 52**: the alpha mode, the cutoff, the double-sided flag and the occlusion factor. In this chapter all of them reach the screen. Leaves get their shape from a texture, thin surfaces get a back, and glass no longer throws the shadow of a brick.

---

## Introduction

A leaf has a complicated outline. Nobody builds it from triangles. Instead, an artist makes a simple card with a few triangles and puts a picture of the leaf on it. The alpha channel of the picture says which parts of the card are leaf and which are nothing.

Our loader reads all this since **Chapter 42b**. The renderer does not use it. Load a plant today, and you see the cards:

- **The nothing is drawn.** The shader never looks at the alpha of the texture.
- **The back is wrong.** A leaf is one layer thick, and you can see it from both sides. The normal always points away from the front, so the back is lit as if it were the front.

**This chapter's solution** is one small shader file that decides whether a fragment exists. Every pass that draws a shape uses it: the main pass, the prepass, the G-buffer, the shadow map and the outline.

---

## What We're Building

| Class / File | Description |
|---|---|
| **alpha_test.glsl** | Opacity of a fragment. Discards it below the cutoff. |
| **Material** update | `BindAlpha()`, `IsTransparent()` and `GetCutoff()`. |
| Five shaders update | Use the new file, and turn the normal on the back. |
| Shadow pass, prepass, render paths, outline update | Read the alpha mode and the double-sided flag. |
| **Light.h** update | Loses `Ambient` and `Specular`, which nothing reads. |
| **SandboxApp** update | Flowers in a glass vase. The panel edits the new fields and offers the presets of the `MaterialFactory`. |

---

## Background

### Three ways to use alpha

glTF gives each material one of three modes:

| Mode | A fragment is... | Drawn | Used for |
|---|---|---|---|
| `Opaque` | always there | with the opaque objects | stone, metal |
| `Mask` | there, or not there | with the opaque objects | leaves, fences, lace |
| `Blend` | there to a part | after them, sorted | glass, smoke |

`Mask` compares the alpha with a cutoff, usually 0.5. What is left is fully opaque. It writes depth like any other opaque surface, so it needs no sorting, works in the G-buffer and hides what is behind it. That is why games use it for plants wherever they can. The price is a hard edge.

### Discard

In GLSL, `discard` ends a fragment without writing anything, neither color nor depth. That is all we need for a mask.

It has a cost. Usually the GPU tests and writes the depth before the fragment shader runs. With `discard` it cannot write the depth that early, because it does not know yet whether the fragment exists.

### All passes must agree

In **Chapter 45**, the prepass writes the depth, and the main pass draws only what matches it. Suppose that only the main pass cuts out the leaf. The prepass then has the depth of the whole card, and everything behind the card is hidden. You would look through the holes at the background color.

So the decision has to be the same everywhere. We write it once and include it.

### The back of a surface

A closed object never shows its back faces. The front is always in the way, so the GPU can skip them. This is **back-face culling**, which we know from the glass in **Chapter 33**. glTF expects it for every material that is not marked as double-sided.

For a double-sided material we draw both sides. In the fragment shader, `gl_FrontFacing` tells us which one we have. On the back, we turn the normal around. The rest of the lighting stays as it is.

---

## Step 1: One Place That Decides

**Create `VizEngine/src/resources/shaders/alpha_test.glsl`:**

```glsl
// Chapter 52b: the opacity of a surface, for every pass that must agree on its shape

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

With a cutoff of 0, no fragment is discarded: alpha is never below 0. So the same shader serves all three modes, and a uniform that nobody has set, which is 0, does no harm.

**Update `VizEngine/src/VizEngine/Core/Material.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Material.h
+// Chapter 52b: Finishing the Material — the render passes read all fields. BindAlpha() replaces Bind().
 
 #pragma once
 
...
         Material(const glm::vec4& baseColor, float metallic, float roughness)
             : BaseColor(baseColor), Metallic(metallic), Roughness(roughness) {}
 
-        // Upload the scalar values to a PBR shader
-        void Bind(Shader& shader) const;
+        // Upload what decides about the shape: opacity, cutoff and the texture with the alpha channel.
+        // For the passes that need no other part of the material (Chapter 52b)
+        void BindAlpha(Shader& shader) const;
+
+        // Blended over the picture, after all opaque objects. An alpha below 1 is enough,
+        // except for a mask, where it only moves the cutoff
+        bool IsTransparent() const
+        {
+            return Alpha == AlphaMode::Blend || (Alpha == AlphaMode::Opaque && BaseColor.a < 1.0f);
+        }
+
+        // Opacity below which there is no surface. 0 = keep everything
+        float GetCutoff() const { return Alpha == AlphaMode::Mask ? AlphaCutoff : 0.0f; }
 
         // Helper methods
         bool HasBaseColorTexture() const { return BaseColorTexture != nullptr; }
```

**Update `VizEngine/src/VizEngine/Core/Material.cpp`:**

```diff
 // VizEngine/src/VizEngine/Core/Material.cpp
 
 #include "VizEngine/Core/Material.h"
+#include "VizEngine/OpenGL/Commons.h"
 #include "VizEngine/OpenGL/Shader.h"
 
 namespace VizEngine
 {
-    void Material::Bind(Shader& shader) const
+    void Material::BindAlpha(Shader& shader) const
     {
-        // Upload PBR material uniforms to shader
-        shader.SetVec3("u_Albedo", glm::vec3(BaseColor));
-        shader.SetFloat("u_Metallic", Metallic);
-        shader.SetFloat("u_Roughness", Roughness);
-        shader.SetFloat("u_AO", AO);
-        shader.SetVec3("u_EmissiveFactor", EmissiveFactor);
+        shader.SetFloat("u_Alpha", BaseColor.a);
+        shader.SetFloat("u_AlphaCutoff", GetCutoff());
+        shader.SetBool("u_UseAlbedoTexture", BaseColorTexture != nullptr);
+        if (BaseColorTexture)
+            BaseColorTexture->Bind(TextureSlots::Albedo);
     }
 }
```

**`BindAlpha()`** is for the passes that only want to know the shape. The shadow pass has no use for metalness. It replaces `Bind()` from **Chapter 42b**, which no pass ever called.

**`IsTransparent()`** replaces the test `BaseColor.a < 1`, which was written in four places. The old rule still holds: lower the alpha of an opaque object in the panel, and it becomes glass. glTF is stricter here and ignores the alpha of an opaque material. For a mask, a lower alpha does not make the object transparent. It is multiplied with the texture, so more of the surface falls below the cutoff.

---

## Step 2: The Shaders

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 // Match existing Mesh vertex layout (see Mesh.cpp)
 layout(location = 0) in vec4 aPos;       // Position (vec4)
 layout(location = 1) in vec3 aNormal;    // Normal (vec3)
-layout(location = 2) in vec4 aColor;     // Color (vec4) - unused in PBR but must be declared
+layout(location = 2) in vec4 aColor;     // Color (vec4) - tints the albedo (Chapter 52b)
 layout(location = 3) in vec2 aTexCoords; // TexCoords (vec2)
 layout(location = 4) in vec3 aTangent;   // Tangent (vec3) - Chapter 34: Normal Mapping
 layout(location = 5) in vec3 aBitangent; // Bitangent (vec3) - Chapter 34: Normal Mapping
...
 out vec3 v_WorldPos;
 out vec3 v_Normal;
 out vec2 v_TexCoords;
+out vec3 v_Color;
 out vec4 v_FragPosLightSpace;  // Position in light space for shadow mapping
 out mat3 v_TBN;                // Tangent-Bitangent-Normal matrix (Chapter 34)
 
...
 
     // Pass through texture coordinates
     v_TexCoords = aTexCoords;
+    v_Color = aColor.rgb;
 
     // Transform position to light space for shadow mapping
     v_FragPosLightSpace = u_LightSpaceMatrix * worldPos;
...
 in vec3 v_WorldPos;
 in vec3 v_Normal;
 in vec2 v_TexCoords;
+in vec3 v_Color;
 in vec4 v_FragPosLightSpace;
 in mat3 v_TBN;  // Tangent-Bitangent-Normal matrix (Chapter 34)
 
...
 uniform float u_Metallic;        // 0 = dielectric, 1 = metal
 uniform float u_Roughness;       // 0 = smooth, 1 = rough
 uniform float u_AO;              // Ambient occlusion
-uniform float u_Alpha;           // Opacity (Chapter 33: Blending)
 
 // Every sampler gets its own fixed texture unit (same numbers as TextureSlots in Commons.h).
 // Without this they all default to unit 0, and a samplerCube and a sampler2D on one unit is a GL error at draw time.
 
-// Albedo/Base color texture
-layout(binding = 0) uniform sampler2D u_AlbedoTexture;
-uniform bool u_UseAlbedoTexture;
+// Albedo/Base color texture, opacity and cutoff (Chapter 52b)
+#include "alpha_test.glsl"
 
 // Normal map (Chapter 34: Normal Mapping)
 layout(binding = 1) uniform sampler2D u_NormalTexture;
...
 // ============================================================================
 void main()
 {
+    float alpha = TestAlpha(v_TexCoords);
+
     // Normalize interpolated vectors
     vec3 N = normalize(v_Normal);
 
...
         N = normalize(v_TBN * normalMap);    // Transform to world space via TBN
     }
 
+    // The normal points away from the front. Seen from behind, it has to point the other way (Chapter 52b)
+    if (!gl_FrontFacing)
+        N = -N;
+
     // Get albedo from texture or uniform
-    vec3 albedo = u_Albedo;
+    vec3 albedo = u_Albedo * v_Color;
     if (u_UseAlbedoTexture)
     {
-        vec4 texColor = texture(u_AlbedoTexture, v_TexCoords);
+        vec3 texColor = texture(u_AlbedoTexture, v_TexCoords).rgb;
         // sRGB decode: colour textures are stored gamma-encoded and uploaded as GL_RGBA8, and the tone-mapping pass gamma-encodes again
-        albedo = pow(texColor.rgb, vec3(2.2)) * u_Albedo;
+        albedo *= pow(texColor, vec3(2.2));
     }
 
     // Metallic-roughness: glTF packs roughness in G and metalness in B, each a multiplier on the scalar factor
...
 
     // Output raw linear HDR values (no tone mapping, no gamma correction)
     // These will be processed by the tone mapping shader
-    // Alpha from u_Alpha uniform (Chapter 33: Blending & Transparency)
-    FragColor = vec4(color, u_Alpha);
+    // Alpha only matters while blending is on (Chapter 33: Blending & Transparency)
+    FragColor = vec4(color, alpha);
 }
```

**The normal is turned after normal mapping.** A bump that comes out of the front goes into the back. Turning the final normal does both at once.

**The output has the alpha of the texture now.** Before, only `u_Alpha` counted. This matters for blended materials, such as a label with soft edges.

**Vertex colors** are the last part of a glTF material that we loaded and ignored. They are linear and simply multiply the albedo. The meshes that we build ourselves are white, so nothing changes for them. We leave out the alpha of the vertex colors: the passes that only draw depth would need it too.

**Update `VizEngine/src/resources/shaders/gbuffer.shader`:**

```diff
 // Chapter 47: writes the material of opaque objects into the G-buffer
 layout(location = 0) in vec4 aPos;
 layout(location = 1) in vec3 aNormal;
+layout(location = 2) in vec4 aColor;
 layout(location = 3) in vec2 aTexCoords;
 layout(location = 4) in vec3 aTangent;
 layout(location = 5) in vec3 aBitangent;
 
 out vec3 v_Normal;
 out vec2 v_TexCoords;
+out vec3 v_Color;
 out mat3 v_TBN;
 
 uniform mat4 u_Model;
...
 
     v_Normal = u_NormalMatrix * aNormal;
     v_TexCoords = aTexCoords;
+    v_Color = aColor.rgb;
 
     // Same TBN as defaultlit.shader (Chapter 34)
     vec3 T = normalize(mat3(u_Model) * aTangent);
...
 
 in vec3 v_Normal;
 in vec2 v_TexCoords;
+in vec3 v_Color;
 in mat3 v_TBN;
 
 // Same uniforms and texture units as defaultlit.shader
...
 uniform float u_AO;
 uniform vec3 u_EmissiveFactor;
 
-layout(binding = 0) uniform sampler2D u_AlbedoTexture;
-uniform bool u_UseAlbedoTexture;
+#include "alpha_test.glsl"  // Also has the albedo texture
 layout(binding = 1) uniform sampler2D u_NormalTexture;
 uniform bool u_UseNormalMap;
 layout(binding = 2) uniform sampler2D u_MetallicRoughnessTexture;
...
 
 void main()
 {
+    TestAlpha(v_TexCoords);
+
     vec3 N = normalize(v_Normal);
     if (u_UseNormalMap)
     {
         vec3 normalMap = texture(u_NormalTexture, v_TexCoords).rgb * 2.0 - 1.0;
         N = normalize(v_TBN * normalMap);
     }
+    if (!gl_FrontFacing)
+        N = -N;
 
-    vec3 albedo = u_Albedo;
+    vec3 albedo = u_Albedo * v_Color;
     if (u_UseAlbedoTexture)
         albedo *= pow(texture(u_AlbedoTexture, v_TexCoords).rgb, vec3(2.2));
 
```

**Update `VizEngine/src/resources/shaders/depth_normal.shader`:**

```diff
 layout(binding = 1) uniform sampler2D u_NormalTexture;
 uniform bool u_UseNormalMap;
 
+#include "alpha_test.glsl"
+
 void main()
 {
+    TestAlpha(v_TexCoords);
+
     vec3 N = normalize(v_Normal);
 
     if (u_UseNormalMap)
...
         vec3 normalMap = texture(u_NormalTexture, v_TexCoords).rgb * 2.0 - 1.0;
         N = normalize(v_TBN * normalMap);
     }
+    if (!gl_FrontFacing)
+        N = -N;
 
     NormalOut = vec4(N, 1.0);
 }
```

The prepass turns its normal too. SSAO and SSR read it, and they should see the same surface as the lighting.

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
+#include "alpha_test.glsl"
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
 
+#include "alpha_test.glsl"
+
 void main()
 {
+    TestAlpha(v_TexCoords);  // The outline of a leaf, not of the card it is painted on (Chapter 52b)
     FragColor = u_OutlineColor;
 }
```

---

## Step 3: The Main Pass

**Update `VizEngine/src/VizEngine/Renderer/PBRMaterial.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/PBRMaterial.h
+// Chapter 52b: Finishing the Material — alpha cutoff added.
 
 #pragma once
 
...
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
 
         bool m_UseIBL = false;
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

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 		for (auto [entity, transform, object] :
 			data.ScenePtr->GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (object.MeshPtr && object.Surface.BaseColor.a >= 1.0f)
+			if (object.MeshPtr && !object.Surface.IsTransparent())
 				RenderSingleObject(transform, object, data);
 		}
+		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 52b)
 
 		RenderInstancedObjects(data);
 	}
...
 		for (auto [entity, transform, object] :
 			registry.view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (object.MeshPtr && object.Surface.BaseColor.a < 1.0f)
+			if (object.MeshPtr && object.Surface.IsTransparent())
 				transparentObjects.push_back(entity);
 		}
 
...
 			renderer.EnableBlending();
 			renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
 			renderer.SetDepthMask(false);
-			renderer.EnableFaceCulling();  // One layer per object (Chapter 33)
 
 			for (entt::entity entity : transparentObjects)
 			{
...
 		// Set PBR properties via material (uploaded during material.Bind())
 		material.SetAlbedo(glm::vec3(surface.BaseColor));
 		material.SetAlpha(surface.BaseColor.a);
+		material.SetAlphaCutoff(surface.GetCutoff());
 		material.SetMetallic(surface.Metallic);
 		material.SetRoughness(surface.Roughness);
-		material.SetAO(1.0f);
+		material.SetAO(surface.AO);
 
 		// Shared material: every map is set or cleared per object, or the previous object's map would leak onto this one
 		material.SetAlbedoTexture(surface.BaseColorTexture);
...
 		shader->SetMatrix4fv("u_Model", model);
 		shader->SetMatrix3fv("u_NormalMatrix", normalMatrix);
 
+		// Without the back faces, glass has one layer per object (Chapter 33)
+		surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+
 		object.MeshPtr->Bind();
 		renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *shader);
 	}
```

**Culling** is set for each object now. `ExecuteTransparent()` loses its own call, because `RenderSingleObject()` covers it. After the loop we switch culling off again: the instanced objects and the fullscreen passes were written without it.

**`SetAO(1.0f)`** was a placeholder since **Chapter 42**. The factor of the object takes its place.

Forward+ inherits all of this from Forward.

---

## Step 4: The Other Passes

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 		for (auto [entity, transform, object] :
 			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
-			if (!object.MeshPtr || object.Surface.BaseColor.a < 1.0f) continue;
+			if (!object.MeshPtr || object.Surface.IsTransparent()) continue;
 
 			const glm::mat4 model = transform.GetModelMatrix();
 			m_Shader->SetMatrix4fv("u_Model", model);
...
 			if (object.Surface.NormalTexture)
 				object.Surface.NormalTexture->Bind(TextureSlots::Normal);
 
+			// The main pass draws the same fragments and faces (Chapter 52b)
+			object.Surface.BindAlpha(*m_Shader);
+			object.Surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+
 			object.MeshPtr->Bind();
 			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_Shader);
 		}
+		renderer.DisableFaceCulling();
 
 		if (drawInstanced)
 		{
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 		shader.Bind();
 		shader.SetMatrix4fv("u_View", view);
 		shader.SetMatrix4fv("u_Projection", projection);
-		shader.SetFloat("u_AO", 1.0f);
 
 		auto bindMap = [&shader](const char* toggle, const std::shared_ptr<Texture>& texture, int slot)
 		{
...
 			scene.GetRegistry().view<Transform, MeshRenderer>(entt::exclude<Instances, Disabled>).each())
 		{
 			const Material& material = object.Surface;
-			if (!object.MeshPtr || material.BaseColor.a < 1.0f) continue;
+			if (!object.MeshPtr || material.IsTransparent()) continue;
 
 			// Same limits as PBRMaterial
 			shader.SetVec3("u_Albedo", glm::vec3(material.BaseColor));
 			shader.SetFloat("u_Metallic", glm::clamp(material.Metallic, 0.0f, 1.0f));
 			shader.SetFloat("u_Roughness", glm::clamp(material.Roughness, 0.05f, 1.0f));
+			shader.SetFloat("u_AO", glm::clamp(material.AO, 0.0f, 1.0f));
 			shader.SetVec3("u_EmissiveFactor", glm::max(material.EmissiveFactor, glm::vec3(0.0f)));
 
-			bindMap("u_UseAlbedoTexture", material.BaseColorTexture, TextureSlots::Albedo);
+			material.BindAlpha(shader);  // Also binds the albedo texture (Chapter 52b)
 			bindMap("u_UseNormalMap", material.NormalTexture, TextureSlots::Normal);
 			bindMap("u_UseMetallicRoughnessTexture", material.MetallicRoughnessTexture, TextureSlots::MetallicRoughness);
 			bindMap("u_UseAOTexture", material.OcclusionTexture, TextureSlots::AO);
...
 			shader.SetMatrix4fv("u_Model", model);
 			shader.SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));
 
+			material.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
 			object.MeshPtr->Bind();
 			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), shader);
 		}
+		renderer.DisableFaceCulling();
 
 		// Without an instanced shader nobody draws their color, so they must not leave depth either
 		if (!data.InstancedShader) return;
```

Here you see the advantage of a mask. The G-buffer has room for one surface per pixel, so it cannot store glass. A cut-out leaf is no problem.

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 			glm::mat4 model = transform.GetModelMatrix();
 			m_ShadowDepthShader->SetMatrix4fv("u_Model", model);
 
+			// Depth is all or nothing, so a blended surface casts a shadow from half opacity on (Chapter 52b)
+			object.Surface.BindAlpha(*m_ShadowDepthShader);
+			if (object.Surface.IsTransparent())
+				m_ShadowDepthShader->SetFloat("u_AlphaCutoff", 0.5f);
+
 			object.MeshPtr->Bind();
 			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_ShadowDepthShader);
 		}
```

**The shadow pass treats blended surfaces as a mask.** A shadow map stores one depth, so a surface is either in it or not (**Chapter 33**). Until now, all glass was in it and threw the shadow of a solid wall. Now an opacity of 0.5 is the limit. Our glass pane has 0.4, so its shadow disappears. Real glass is between the two: it throws a faint shadow.

There is no culling here. The ground is a single layer, and a wall like that should block the sun from both sides.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 
 		const glm::mat4 model = registry.get<Transform>(m_SelectedObject).GetModelMatrix();
 		const auto& mesh = registry.get<MeshRenderer>(m_SelectedObject).MeshPtr;
+		const Material& surface = registry.get<MeshRenderer>(m_SelectedObject).Surface;
 		if (!mesh) return;
 
+		// The same faces and fragments as in the main pass (Chapter 52b)
+		surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+
 		// Pass 1: Fill stencil buffer only. The object is already on screen, so color and depth stay untouched
 		renderer.ClearStencil();
 		renderer.EnableStencilTest();
...
 		renderer.SetDepthMask(false);
 
 		// Same shader as the main pass, so the depth values match exactly and GL_LEQUAL passes.
-		// Only the matrices matter: the color it computes is masked out
+		// Only the matrices and the alpha matter: the color it computes is masked out
 		if (m_PBRMaterial)
 		{
 			auto shader = m_PBRMaterial->GetShader();
...
 			shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
 			shader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
 			shader->SetMatrix4fv("u_Model", model);
+			surface.BindAlpha(*shader);
 
 			mesh->Bind();
 			renderer.Draw(mesh->GetVertexArray(), mesh->GetIndexBuffer(), *shader);
...
 		m_OutlineShader->SetMatrix4fv("u_View", camera.GetViewMatrix());
 		m_OutlineShader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
 		m_OutlineShader->SetVec4("u_OutlineColor", m_OutlineColor);
+		surface.BindAlpha(*m_OutlineShader);
 
 		glm::mat4 scaledModel = glm::scale(model, glm::vec3(m_OutlineScale));
 		m_OutlineShader->SetMatrix4fv("u_Model", scaledModel);
...
 		renderer.Draw(mesh->GetVertexArray(), mesh->GetIndexBuffer(), *m_OutlineShader);
 
 		// Restore state
+		renderer.DisableFaceCulling();
 		renderer.DisableBlending();
 		renderer.SetDepthMask(true);
 		renderer.SetStencilMask(0xFF);
```

The first pass of the outline draws the object again with the shader of the main pass. That shader still holds the values of the last object in the frame. For the matrices we took care of that in **Chapter 43**. Now the alpha counts as well, so it must come from the selected object.

Build and run now. The picture is the same as after **Chapter 52**, except that the shadow of the glass pane is gone.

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
 		// Chapter 52: An object that is also a light
 		// =========================================================================
 		CreateLamp();
+
+		// =========================================================================
+		// Chapter 52b: Cut-out leaves in a glass vase
+		// =========================================================================
+		CreateVase();
 	}
 
 	void OnUpdate(float deltaTime) override
...
 		registry.emplace<Hover>(lamp).Height = 1.5f;
 	}
 
+	// Chapter 52b: one model with both kinds of alpha. The leaves are cut out, the glass is blended
+	void CreateVase()
+	{
+		auto model = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb");
+		if (!model || model->GetMeshCount() < 2)
+		{
+			VP_ERROR("Failed to load Glass Vase model!");
+			return;
+		}
+
+		auto& registry = m_Scene.GetRegistry();
+		const glm::vec3 position(4.2f, -1.0f, -5.5f);
+		const float scale = 16.0f;
+
+		// The file places its meshes with nodes, which our loader does not read. These are their values
+		const entt::entity flowers = m_Scene.Add(model->GetMeshes()[0], "Flowers");
+		auto& flowersTransform = registry.get<VizEngine::Transform>(flowers);
+		flowersTransform.Position = position + scale * glm::vec3(0.0016f, 0.0380f, -0.0022f);
+		flowersTransform.Scale = glm::vec3(scale);
+		registry.get<VizEngine::MeshRenderer>(flowers).Surface = model->GetMaterialForMesh(0);
+
+		const entt::entity vase = m_Scene.Add(model->GetMeshes()[1], "Vase");
+		auto& vaseTransform = registry.get<VizEngine::Transform>(vase);
+		vaseTransform.Position = position;
+		vaseTransform.Rotation.x = glm::radians(90.0f);
+		vaseTransform.Scale = glm::vec3(scale);
+		registry.get<VizEngine::MeshRenderer>(vase).Surface = model->GetMaterialForMesh(1);
+	}
+
 	// Create a grid of instanced cubes
 	void SetupInstancingDemo()
 	{
```

**Two entities**, because the two meshes have different materials and go through different passes. The flowers are drawn with the opaque objects, the vase after them. So you see the flowers through the glass without any sorting between the two.

**The positions** come from the nodes of the file, which our loader ignores. The glass was modelled lying down, and its node turns it upright. The file has a third mesh, a vase with real refraction. That needs a glTF extension that we do not read, so we leave it out.

**`CreateVase()` runs last**, like the lamp. `OnCreate()` gives a marble texture to every object without one, and the glass has none.

---

## Step 6: The Panel

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		{
 			uiManager.Separator();
 			uiManager.Text("Material");
+			DrawPresets(uiManager, object->Surface);
 			uiManager.ColorEdit4("Color", &object->Surface.BaseColor.x);
 			uiManager.SliderFloat("Roughness", &object->Surface.Roughness, 0.05f, 1.0f);
 			uiManager.SliderFloat("Metallic", &object->Surface.Metallic, 0.0f, 1.0f);
+			uiManager.SliderFloat("AO", &object->Surface.AO, 0.0f, 1.0f);
 			uiManager.DragFloat3("Emissive", &object->Surface.EmissiveFactor.x, 0.05f, 0.0f, 100.0f);
+
+			// How the alpha is used, and the back of the surface (Chapter 52b)
+			using AlphaMode = VizEngine::Material::AlphaMode;
+			const char* const alphaModes[] = { "Opaque", "Mask", "Blend" };
+			int alphaMode = static_cast<int>(object->Surface.Alpha);
+			if (uiManager.Combo("Alpha Mode", &alphaMode, alphaModes, 3))
+				object->Surface.Alpha = static_cast<AlphaMode>(alphaMode);
+			if (object->Surface.Alpha == AlphaMode::Mask)
+				uiManager.SliderFloat("Alpha Cutoff", &object->Surface.AlphaCutoff, 0.0f, 1.0f);
+			uiManager.Checkbox("Double-Sided", &object->Surface.DoubleSided);
 		}
 
 		if (auto* light = registry.try_get<VizEngine::PointLight>(entity))
...
 		}
 	}
 
+	// Copies a preset of the factory (Chapter 42) into the material of an object (Chapter 52b)
+	void DrawPresets(VizEngine::UIManager& uiManager, VizEngine::Material& surface)
+	{
+		const char* const presets[] = { "Choose...", "Gold", "Chrome", "Copper", "Plastic" };
+		int choice = 0;
+		if (!uiManager.Combo("Preset", &choice, presets, 5) || choice == 0) return;
+
+		std::shared_ptr<VizEngine::PBRMaterial> preset;
+		if (choice == 1) preset = VizEngine::MaterialFactory::CreateGold();
+		if (choice == 2) preset = VizEngine::MaterialFactory::CreateChrome();
+		if (choice == 3) preset = VizEngine::MaterialFactory::CreateCopper();
+		if (choice == 4) preset = VizEngine::MaterialFactory::CreatePlastic();
+		if (!preset) return;
+
+		// A new material, because the old maps would change the values of the preset
+		surface = VizEngine::Material(glm::vec4(preset->GetAlbedo(), 1.0f), preset->GetMetallic(), preset->GetRoughness());
+	}
+
 	// Add, change and remove the components of the Sandbox (Chapter 51)
 	void DrawComponents(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
```

**The presets** come from the `MaterialFactory` of **Chapter 42**, which had no place in the scene until now. The factory makes a `PBRMaterial`, and an entity stores a `Material`, so we copy the four values that both have. The list jumps back to "Choose..." after each choice. It is a button with several answers, not a state of the object.

This is the panel for the flowers, scrolled down:

![The panel for Flowers. The part Material has a list Preset, sliders for Roughness, Metallic and AO, the Alpha Mode Mask with a cutoff of 0.5, and a switched on Double-Sided box](../images/52b-panel.png)

`UnlitMaterial` still has no place here. It brings its own shader, and our render paths draw everything with the shared one. It remains a tool for code that draws by itself, as in the experiment of **Chapter 42**.

---

## Step 7: Lights without Leftovers

A material is not the only thing with fields that nobody reads. `Ambient` and `Specular` of both lights come from the Blinn-Phong shader of **Chapter 17**. Since **Chapter 37** a light has only one color, `Diffuse`, and the material decides what becomes of it.

**Update `VizEngine/src/VizEngine/Core/Light.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Light.h
 // Chapter 46: Forward+ Rendering — PointLight has a range, beyond which it adds nothing.
 // Chapter 52: Core Components — both are components. PointLight takes its position from a Transform.
+// Chapter 52b: Finishing the Material — Ambient and Specular removed. No shader reads them since Chapter 37.
 
 #pragma once
 
...
     {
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
 
         glm::vec3 GetDirection() const { return glm::normalize(Direction); }
     };
 
     struct VizEngine_API PointLight
     {
-        glm::vec3 Ambient  = glm::vec3(0.1f, 0.1f, 0.1f);
         glm::vec3 Diffuse  = glm::vec3(0.8f, 0.8f, 0.8f);
-        glm::vec3 Specular = glm::vec3(1.0f, 1.0f, 1.0f);
 
         float Constant  = 1.0f;
         float Linear    = 0.09f;
```

The constructor with a color multiplied it by 0.8, to leave room for the ambient part. There is no such part any more, so the light gets the color that you pass.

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

   ![Pink and red flowers with green leaves in a clear glass vase. Next to it on the marble floor lies a shadow in the shape of the leaves and flowers](../images/52b-vase.png)

2. **Select Flowers and switch Double-Sided off.** Look up at them from close to the ground. Every petal and leaf that shows you its back is missing. Switch it on again.

   | Double-sided off | On |
   |---|---|
   | ![The flowers from below. Only some leaves are there, stems end in the air](../images/52b-backs-off.png) | ![The same view with all leaves and petals. Their undersides are darker than the upper sides](../images/52b-backs-on.png) |

   The undersides are dark, because their normals point to the ground now. The red comes from the lamp.

3. **Switch through the render paths.** The picture stays the same. Look at the **World normals** in the debug views (**F3**): the leaves have their shape there too.
4. **Look at the outline** while **Flowers** is selected. It follows the leaves. It is wider at the top, because the mesh is scaled from its origin at the bottom (**Chapter 32**).

   ![The flowers with a yellow-orange outline that follows each leaf and petal](../images/52b-outline.png)

5. **Select Sphere and choose Copper** under **Preset**.

   ![The sphere as polished copper. It reflects the floor and the evening sky](../images/52b-copper.png)

6. **Select Cube and lower AO.** It gets darker, most of all on the left side, which the sun does not reach. Occlusion takes away only the light of the surroundings (**Chapter 38**).
7. **Look at the floor behind the glass pane.** Its large shadow is gone.

   | Chapter 52 | Now |
   |---|---|
   | ![The scene from above. A dark band lies on the floor from the middle to behind the pyramid](../images/52b-pane-before.png) | ![The same view without the band. Only the solid objects throw shadows](../images/52b-pane-after.png) |

### Two experiments

The flower meshes follow the shape of the leaves closely, and the mask only cuts the last bit. To see what it really does, we put the same material on a cube. Vertex colors have no example in our scene either. Add this temporarily at the end of `CreateVase()`:

```cpp
		// Temporary: the material of the flowers on a cube
		const entt::entity box = m_Scene.Add(m_CubeMesh, "Leaf Box");
		registry.get<VizEngine::Transform>(box).Position = glm::vec3(0.0f, 0.5f, -7.0f);
		registry.get<VizEngine::Transform>(box).Scale = glm::vec3(2.0f);
		registry.get<VizEngine::MeshRenderer>(box).Surface = model->GetMaterialForMesh(0);

		// Temporary: one color per corner
		const glm::vec3 normal(0.0f, 0.0f, -1.0f);
		const std::vector<VizEngine::Vertex> corners = {
			{ glm::vec4( 1.0f, 0.0f, 0.0f, 1.0f), normal, glm::vec4(1.0f, 0.0f, 0.0f, 1.0f), glm::vec2(0.0f) },
			{ glm::vec4(-1.0f, 0.0f, 0.0f, 1.0f), normal, glm::vec4(0.0f, 1.0f, 0.0f, 1.0f), glm::vec2(0.0f) },
			{ glm::vec4( 0.0f, 1.7f, 0.0f, 1.0f), normal, glm::vec4(0.0f, 0.0f, 1.0f, 1.0f), glm::vec2(0.0f) }
		};
		auto triangleMesh = std::make_shared<VizEngine::Mesh>(corners, std::vector<unsigned int>{ 0, 1, 2 });
		const entt::entity triangle = m_Scene.Add(triangleMesh, "Triangle");
		registry.get<VizEngine::Transform>(triangle).Position = glm::vec3(-3.0f, -0.9f, -7.0f);
		registry.get<VizEngine::MeshRenderer>(triangle).Surface.DoubleSided = true;
```

Select **Leaf Box** and switch **Alpha Mode** between **Opaque** and **Mask**:

| Opaque | Mask |
|---|---|
| ![A closed cube with leaves, petals and smeared colors between them. Its shadow is solid. Next to it stands a triangle that blends between red, green and blue](../images/52b-box-opaque.png) | ![Only the leaves, petals and stems float in the air in the shape of a cube, and you see the far sides through the gaps. The shadow has holes too](../images/52b-box-mask.png) |

With **Mask**, you see the back of the far sides through the gaps. Move **Alpha Cutoff** as well: a high value eats into the leaves. The triangle has no texture. Its colors come from the three corners, as in **Chapter 2**, but now with light and a shadow. Delete the lines again when you are done.

### What does it cost?

GPU time at 960x720 on an NVIDIA RTX 5080, from the start position, in milliseconds:

| | Shadow | Total, Forward | Total, Deferred |
|---|---|---|---|
| Chapter 52 | 0.011 | 0.350 | 0.368 |
| Now, without the vase | 0.017 | 0.364 | 0.384 |
| Now, with the vase | 0.018 | 0.382 | 0.395 |

The first two rows draw the same objects. The shadow pass changes most, because its fragment shader was empty before. Now it reads a texture, and the GPU can no longer write the depth early. Engines with many objects use two shaders here, one with the test and one without. For our scene, one shader is enough.

---

## Limits of the Method

- **The edges are hard.** A fragment is there or not, so masked edges show steps, and they flicker in the distance. MSAA with alpha to coverage or temporal anti-aliasing helps, and we have neither.
- **Leaves get thinner in the distance.** The mipmaps average the alpha, and small parts fall below the cutoff. Engines correct the alpha of each mip level for this.
- **Light does not pass through a leaf.** In reality, a leaf with the sun behind it glows green.
- **A double-sided blended object draws its layers in the order of its triangles.** From some directions the far side covers the near one.
- **A mirrored object shows its inside.** A negative scale swaps front and back. Use only positive values.
- **The ground cannot be seen from below.** The plane has one side. Mark it as double-sided if you want to look at it from there.
- **Instanced objects ignore all of this.** `instanced.shader` reads only one color.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Holes in the leaves show the background color, not the objects behind | The prepass draws the whole card | Call `BindAlpha()` in the prepass, and `TestAlpha()` in its shader |
| Shadow of a card instead of a leaf | The same mistake in the shadow pass | `BindAlpha()` with the shadow shader |
| Shader error: `u_AlbedoTexture` redefined | The shader still declares the texture itself | Remove the old lines, the include has them |
| Undersides are as bright as the upper sides | The normal is not turned | Check `gl_FrontFacing` after normal mapping |
| The instanced cubes lose faces, or the sky and the picture disappear | Culling stays on after the loop | Call `DisableFaceCulling()` after it |
| The vase looks like marble | It was created before `OnCreate()` assigns the default texture | Call `CreateVase()` at the end |
| "Failed to load Glass Vase model!" | The file was not copied | Check the download and `Sandbox/CMakeLists.txt`, then build again |

---

## Milestone

**Chapter 52b Complete — Finishing the Material**

At this point, your engine has:

**Cut-out surfaces** in all three render paths, with matching shadows, normals and outlines.

**Double-sided surfaces** with correct light on the back, and back-face culling for everything else.

**A `Material` without dead fields.** Alpha mode, cutoff, double-sided flag, occlusion factor and vertex colors all reach the screen.

**A panel** that edits them, with the presets of the factory.

---

## What's Next

The vase and its flowers are two entities. Move the vase, and the flowers stay where they are. In `CreateVase()` we also had to write down by hand what the nodes of the file say. Both are the same missing piece: an entity cannot belong to another one.

**Chapter 53: Systems Architecture** connects entities as parent and child, and puts the systems in order.

> **Next:** Chapter 53: Systems Architecture (planned)

> **Previous:** [Chapter 52: Core Components](52_CoreComponents.md)

> **Index:** [Table of Contents](INDEX.md)
