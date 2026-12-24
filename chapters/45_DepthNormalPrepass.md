\newpage

# Chapter 45: Depth & Normal Prepass

Draw the opaque scene once with a tiny shader that writes only depth and normals. The expensive PBR shader then runs only for the surfaces you can see, and later passes get the depth and the normal of every pixel.

---

## Introduction

In **Chapter 44**, we removed the cap of four point lights. Every light now costs time in every shaded fragment, because `defaultlit.shader` loops over all of them.

Some of that work is wasted. `ForwardRenderPath` draws objects in scene order. If the ground is drawn first and the cube second, the pixels under the cube are shaded twice, and the first result is thrown away. This is called **overdraw**.

The GPU can already avoid some of it. When a fragment is behind the depth in the buffer, the depth test rejects it, and for shaders like ours that happens *before* the fragment shader runs. This is **early-Z**. But it only helps when the front object was drawn first.

**This chapter's solution**: draw the scene twice. The first pass, the **prepass**, uses a shader that does almost nothing and fills the depth buffer. When the second pass starts, the depth of the nearest surface is known for every pixel, so early-Z rejects everything behind it, whatever the draw order.

While we draw the geometry anyway, we also store its normals. Chapter 43 already reserved a place for both in `RenderPassData`:

```cpp
struct PrepassOutput
{
	std::shared_ptr<Texture> DepthTexture;
	std::shared_ptr<Texture> NormalTexture;
	bool Valid = false;
};
```

It also gave every `RenderPath` a `NeedsDepthPrepass()` method. So far nothing calls it. We change that now.

---

## What We're Building

| Class / File | Description |
|---|---|
| **depth_normal.shader** | Writes depth and world-space normals, with normal mapping. |
| **depth_normal_instanced.shader** | The same for instanced objects. |
| **DepthNormalPrepass** | Owns the framebuffer, the normal texture and both shaders. `Process()` returns a `PrepassOutput`. |
| **defaultlit.shader**, **instanced.shader** update | `invariant gl_Position`, so both passes compute the same depth. |
| **Renderer** update | `ClearColor()`, which keeps depth and stencil. |
| **ForwardRenderPath** update | Uses the finished depth when a prepass ran. |
| **SceneRenderer** update | Runs the prepass between the shadow pass and the main pass. |
| **SandboxApp** update | A panel to turn it on and look at the normals. |

---

## Background: Four Decisions

### One depth texture, two framebuffers

The prepass writes depth and the main pass tests against it. We could give each pass its own depth texture and copy one into the other. But a texture can be attached to more than one framebuffer, so we need no copy:

```
Prepass framebuffer              HDR framebuffer
├── Color 0: normals (RGBA16F)   ├── Color 0: HDR color (RGB16F)
└── Depth-stencil ──────┐        └── Depth-stencil ──────┐
                        └── same texture ────────────────┘
```

The prepass owns only the normal texture. The depth-stencil texture is the one `SceneRenderer` created in Chapter 43.

> [!WARNING]
> Never sample a texture while you write to it as an attachment. That is a **feedback loop**, and the result is undefined. A pass that wants to read this depth texture should draw into a framebuffer that does not have it attached.

### GL_LEQUAL instead of GL_LESS

After the prepass, the buffer holds the depth of the nearest surface. The main pass draws that surface again, at *equal* depth. The default `GL_LESS` would reject it and the screen would stay empty. We met the same problem with the outlines in Chapter 32, and the answer is the same: `GL_LEQUAL`.

The main pass also turns depth writes off. The depth is final, so there is nothing left to write.

### Equal must mean equal

This only works if both passes compute exactly the same depth. They use two different shader programs, and a GLSL compiler may optimize the same math in two different ways. A difference in the last bit is enough to make surfaces flicker with holes.

GLSL has a keyword for this:

```glsl
invariant gl_Position;
```

It guarantees the same result in different programs, on two conditions: every shader involved declares it, and the math that leads to `gl_Position` is the same in all of them. So we add it to the existing shaders too, and we copy their position math exactly.

### What goes into the normal texture

| Choice | Reason |
|---|---|
| World space | `defaultlit.shader` lights in world space. A pass that needs view space multiplies by `mat3(view)`. |
| `GL_RGBA16F` | Stores negative numbers, so the normals need no `* 0.5 + 0.5` encoding. |
| Alpha 1 on objects, 0 on the background | Tells a reader whether there is a surface at all. |
| `GL_NEAREST` | At the edge of an object, a blend of two normals belongs to neither surface. |

---

## Step 1: The Prepass Shader

The vertex shader is a short version of `defaultlit.shader`. The fragment shader has only the alpha test and the normal mapping part of it.

**Create `VizEngine/src/resources/shaders/depth_normal.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 45: writes the depth and the world-space normal of opaque objects before the main pass
layout(location = 0) in vec4 aPos;
layout(location = 1) in vec3 aNormal;
layout(location = 3) in vec2 aTexCoords;
layout(location = 4) in vec3 aTangent;
layout(location = 5) in vec3 aBitangent;

out vec3 v_Normal;
out vec2 v_TexCoords;
out mat3 v_TBN;

uniform mat4 u_Model;
uniform mat3 u_NormalMatrix;
uniform mat4 u_View;
uniform mat4 u_Projection;

// The main pass compares its depth with ours, so both must compute the same position bit for bit.
// Keep the position math identical to defaultlit.shader
invariant gl_Position;

void main()
{
    vec4 worldPos = u_Model * aPos;

    v_Normal = u_NormalMatrix * aNormal;
    v_TexCoords = aTexCoords;

    // Same TBN as defaultlit.shader (Chapter 34)
    vec3 T = normalize(mat3(u_Model) * aTangent);
    vec3 B = normalize(mat3(u_Model) * aBitangent);
    vec3 N = normalize(u_NormalMatrix * aNormal);
    v_TBN = mat3(T, B, N);

    gl_Position = u_Projection * u_View * vec4(worldPos.xyz, 1.0);
}


#shader fragment
#version 460 core

// xyz = world-space normal in [-1, 1], w = 1 where an object was drawn (0 = background)
out vec4 NormalOut;

in vec3 v_Normal;
in vec2 v_TexCoords;
in mat3 v_TBN;

// Same texture units as TextureSlots in Commons.h
layout(binding = 1) uniform sampler2D u_NormalTexture;
uniform bool u_UseNormalMap;

layout(binding = 0) uniform sampler2D u_AlbedoTexture;
uniform bool u_UseAlbedoTexture;
uniform float u_Alpha;
uniform float u_AlphaCutoff;

// Same function as in defaultlit.shader (Chapter 42c)
float TestAlpha(vec2 texCoords)
{
    float alpha = u_Alpha;
    if (u_UseAlbedoTexture)
        alpha *= texture(u_AlbedoTexture, texCoords).a;

    if (alpha < u_AlphaCutoff)
        discard;
    return alpha;
}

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

    NormalOut = vec4(N, 1.0);
}
```

There is no code for depth. The GPU writes it, as in `shadow_depth.shader`.

The normal map matters. The main pass lights the bumps, so a pass that reads our normals should see the same bumps and not a flat face. For the same reason we turn the normal on the back of a surface (**Chapter 42c**).

The alpha test matters even more. If the prepass drew the whole card of a leaf, its depth would hide everything behind the empty parts, and the main pass would leave holes there.

---

## Step 2: The Instanced Variant

Instanced objects keep their model matrices in vertex attributes 6 to 9. They need their own vertex shader, as they did for shadows in Chapter 35.

**Create `VizEngine/src/resources/shaders/depth_normal_instanced.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 45: depth_normal.shader for instanced draws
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

// Keep the position math identical to instanced.shader, see depth_normal.shader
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

// Same layout as depth_normal.shader
out vec4 NormalOut;

in vec3 v_Normal;

void main()
{
    NormalOut = vec4(normalize(v_Normal), 1.0);
}
```

It has no normal map, because `instanced.shader` does not use one either. The prepass must describe what the main pass draws.

---

## Step 3: Make the Main Shaders Invariant

Add the same declaration to the two shaders of the main pass. Nothing else changes in them.

**Update `VizEngine/src/resources/shaders/defaultlit.shader`:**

```diff
 uniform mat4 u_Projection;
 uniform mat4 u_LightSpaceMatrix;  // Light's projection * view

+// Chapter 45: the depth prepass draws the same position, and its depth must match ours bit for bit
+invariant gl_Position;
+
 void main()
 {
     // Transform position to world space
```

**Update `VizEngine/src/resources/shaders/instanced.shader`:**

```diff
 uniform mat4 u_View;
 uniform mat4 u_Projection;

+// Chapter 45: the depth prepass draws the same position, and its depth must match ours bit for bit
+invariant gl_Position;
+
 void main()
 {
     // Reconstruct model matrix from per-instance attributes
```

> [!NOTE]
> From now on the position math exists twice. If you change it in `defaultlit.shader` or `instanced.shader`, change it in the prepass shader as well.

---

## Step 4: DepthNormalPrepass

The class follows `ShadowPass`: create the resources in the constructor, do the work in `Process()`, return a small struct. The difference is the depth texture, which comes in as a parameter.

**Create `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h
// Chapter 45: Writes depth and world-space normals of opaque objects before the main pass.

#pragma once

#include "VizEngine/Core.h"
#include "RenderPassData.h"
#include <memory>

namespace VizEngine
{
	/**
	 * Draws all opaque and instanced objects into a depth and a normal texture.
	 *
	 * The depth texture is not our own: it is the one of the HDR framebuffer. The main pass then
	 * starts with finished depth, and the GPU rejects hidden fragments before shading them (early-Z).
	 */
	class VizEngine_API DepthNormalPrepass
	{
	public:
		/**
		 * @param width Framebuffer width
		 * @param height Framebuffer height
		 * @param depthTexture Depth-stencil texture shared with the main pass (same size)
		 */
		DepthNormalPrepass(int width, int height, std::shared_ptr<Texture> depthTexture);
		~DepthNormalPrepass() = default;

		/**
		 * Render the scene from the camera. Clears depth, stencil and normals first.
		 * @param drawInstanced False when the main pass does not draw instanced objects
		 * @return Depth and normal textures. Normals are in world space, alpha is 0 for the background
		 */
		PrepassOutput Process(Scene& scene, Camera& camera, Renderer& renderer, bool drawInstanced = true);

		/**
		 * Recreate the size-dependent resources.
		 * @param depthTexture The new shared depth-stencil texture
		 */
		void OnResize(int width, int height, std::shared_ptr<Texture> depthTexture);

		bool IsValid() const { return m_IsValid; }
		std::shared_ptr<Texture> GetNormalTexture() const { return m_NormalTexture; }

	private:
		bool CreateFramebuffer(int width, int height, std::shared_ptr<Texture> depthTexture);

		std::shared_ptr<Framebuffer> m_Framebuffer;
		std::shared_ptr<Texture> m_DepthTexture;   // Shared with the HDR framebuffer
		std::shared_ptr<Texture> m_NormalTexture;
		std::shared_ptr<Shader> m_Shader;
		std::shared_ptr<Shader> m_InstancedShader;

		bool m_IsValid = false;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp

#include "DepthNormalPrepass.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Framebuffer.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Core/Mesh.h"
#include "VizEngine/Core/Scene.h"
#include "VizEngine/Core/SceneObject.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <exception>

namespace VizEngine
{
	DepthNormalPrepass::DepthNormalPrepass(int width, int height, std::shared_ptr<Texture> depthTexture)
	{
		// Both shaders are required. The main pass does not write depth after a prepass,
		// so an object that is missing here would have no depth at all
		try
		{
			m_Shader = std::make_shared<Shader>("resources/shaders/depth_normal.shader");
			m_InstancedShader = std::make_shared<Shader>("resources/shaders/depth_normal_instanced.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("DepthNormalPrepass: Failed to load shaders: {}", e.what());
			return;
		}

		m_IsValid = CreateFramebuffer(width, height, depthTexture);
		if (m_IsValid)
			VP_CORE_INFO("DepthNormalPrepass created: {}x{}", width, height);
	}

	bool DepthNormalPrepass::CreateFramebuffer(int width, int height, std::shared_ptr<Texture> depthTexture)
	{
		m_DepthTexture = depthTexture;

		// 16-bit float stores negative components, so the normals need no [0, 1] encoding
		m_NormalTexture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);

		// A blend of two normals across an object edge is the normal of neither
		m_NormalTexture->SetFilter(GL_NEAREST, GL_NEAREST);

		m_Framebuffer = std::make_shared<Framebuffer>(width, height);
		m_Framebuffer->AttachColorTexture(m_NormalTexture, 0);
		m_Framebuffer->AttachDepthStencilTexture(m_DepthTexture);

		const bool complete = m_Framebuffer->IsComplete();
		m_Framebuffer->Unbind();

		if (!complete)
			VP_CORE_ERROR("DepthNormalPrepass: Framebuffer not complete!");
		return complete;
	}

	void DepthNormalPrepass::OnResize(int width, int height, std::shared_ptr<Texture> depthTexture)
	{
		if (!m_Shader || !m_InstancedShader) return;
		m_IsValid = CreateFramebuffer(width, height, depthTexture);
	}

	PrepassOutput DepthNormalPrepass::Process(Scene& scene, Camera& camera, Renderer& renderer, bool drawInstanced)
	{
		PrepassOutput result;

		if (!m_IsValid)
		{
			VP_CORE_ERROR("DepthNormalPrepass::Process called on invalid instance");
			return result;
		}

		m_Framebuffer->Bind();

		// Zero normal and zero alpha mark the background
		const float background[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
		renderer.Clear(background);

		const glm::mat4 view = camera.GetViewMatrix();
		const glm::mat4 projection = camera.GetProjectionMatrix();

		m_Shader->Bind();
		m_Shader->SetMatrix4fv("u_View", view);
		m_Shader->SetMatrix4fv("u_Projection", projection);

		// Transparent objects are left out: they would hide the opaque objects behind them
		for (auto& obj : scene)
		{
			if (!obj.Active || !obj.MeshPtr) continue;
			if (obj.InstanceCount > 0 || obj.IsTransparent()) continue;

			const glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
			m_Shader->SetMatrix4fv("u_Model", model);
			m_Shader->SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));

			m_Shader->SetBool("u_UseNormalMap", obj.NormalTexturePtr != nullptr);
			if (obj.NormalTexturePtr)
				obj.NormalTexturePtr->Bind(TextureSlots::Normal);

			// The main pass draws the same fragments and faces (Chapter 42c)
			obj.BindAlpha(*m_Shader);
			obj.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();

			obj.MeshPtr->Bind();
			renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_Shader);
		}
		renderer.DisableFaceCulling();

		if (drawInstanced)
		{
			m_InstancedShader->Bind();
			m_InstancedShader->SetMatrix4fv("u_View", view);
			m_InstancedShader->SetMatrix4fv("u_Projection", projection);

			for (auto& obj : scene)
			{
				if (!obj.Active || !obj.MeshPtr) continue;
				if (obj.InstanceCount <= 0) continue;

				obj.MeshPtr->Bind();
				renderer.DrawInstanced(
					obj.MeshPtr->GetVertexArray(),
					obj.MeshPtr->GetIndexBuffer(),
					*m_InstancedShader,
					obj.InstanceCount
				);
			}
		}

		m_Framebuffer->Unbind();

		result.DepthTexture = m_DepthTexture;
		result.NormalTexture = m_NormalTexture;
		result.Valid = true;
		return result;
	}
}
```

Three details:

1. **Transparent objects are skipped.** If a glass sphere wrote depth here, the main pass would reject everything behind it, and you would look through the glass at nothing. The test is the same as in `ForwardRenderPath`: not instanced, and alpha below 1.
2. **Both shaders are required.** In `ShadowPass` the instanced shader is optional: without it, some shadows are missing. Here an object without depth would be drawn over by the skybox. If one shader fails to load, the whole prepass is invalid, and the engine renders as it did in Chapter 44.
3. **`Clear()` also clears the stencil.** The depth-stencil texture is shared, so the main pass will not need to clear it again.

---

## Step 5: Renderer::ClearColor

`Clear()` clears color, depth and stencil together. The main pass must now clear the color and keep the depth.

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Renderer.h
+// Chapter 45: Depth & Normal Prepass — ClearColor added.

 #pragma once

...
     public:
         void Clear(const float clearColor[4]);
         void ClearDepth();
+        void ClearColor(const float clearColor[4]);  // Color only, keeps depth and stencil (Chapter 45)
         void SetViewport(int x, int y, int width, int height);
         void Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader) const;

```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
         glClear(GL_DEPTH_BUFFER_BIT);
     }

+    void Renderer::ClearColor(const float clearColor[4])
+    {
+        glClearColor(clearColor[0], clearColor[1], clearColor[2], clearColor[3]);
+        glClear(GL_COLOR_BUFFER_BIT);
+    }
+
     void Renderer::SetViewport(int x, int y, int width, int height)
     {
         glViewport(x, y, width, height);
```

---

## Step 6: Use the Depth in ForwardRenderPath

`PrepassOutput` is already in `RenderPassData`. Only the comments change, to say what the fields promise:

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff

 	/**
 	 * Output from the depth/normal prepass (used by Forward+ and screen-space effects).
+	 * DepthTexture is also the depth attachment of TargetFramebuffer (Chapter 45).
 	 */
 	struct PrepassOutput
 	{
...

 		// Shared resources
 		ShadowData Shadow;
-		PrepassOutput* Prepass = nullptr;
+		PrepassOutput* Prepass = nullptr;  // Null when no prepass ran this frame (Chapter 45)

 		// Target framebuffer for HDR output
 		std::shared_ptr<Framebuffer> TargetFramebuffer;
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h
 // Chapter 43: Forward rendering strategy (refactored from SandboxApp).
+// Chapter 45: Uses the depth of the prepass when one ran.

 #pragma once

```

`Execute()` checks whether a prepass ran. If so, it keeps the depth, and it restores the depth state after the opaque objects:

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff

 		// Bind HDR framebuffer
 		data.TargetFramebuffer->Bind();
-		data.RendererPtr->Clear(data.ClearColor);
+
+		// After a prepass (Chapter 45) the depth is already final: keep it, and shade only the
+		// fragments that match it. GL_LESS would reject every one of them
+		const bool hasPrepass = data.Prepass && data.Prepass->Valid;
+		if (hasPrepass)
+		{
+			data.RendererPtr->ClearColor(data.ClearColor);
+			data.RendererPtr->SetDepthFunc(GL_LEQUAL);
+			data.RendererPtr->SetDepthMask(false);
+		}
+		else
+		{
+			data.RendererPtr->Clear(data.ClearColor);
+		}

 		// Setup per-frame lighting uniforms
 		SetupLighting(data);

 		RenderOpaqueObjects(data);
+
+		if (hasPrepass)
+		{
+			data.RendererPtr->SetDepthMask(true);
+			data.RendererPtr->SetDepthFunc(GL_LESS);
+		}
 	}

 	void ForwardRenderPath::SetupLighting(const RenderPassData& data)
```

`ExecuteTransparent()` does not change. It tests against the same depth buffer as before.

---

## Step 7: Wire SceneRenderer

The prepass runs when the active path asks for it with `NeedsDepthPrepass()`. The forward path does not need one, so it returns `false`. We add a switch, `SetEnableDepthPrepass()`, to turn it on anyway. It is off by default.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 43: Central orchestrator for the rendering pipeline.
 // Composes shadow pass, render path, and post-processing into a single Render() call.
 // Chapter 44: Light ownership moved to LightManager (SSBO-backed, no fixed light cap).
+// Chapter 45: Optional depth/normal prepass before the main render path.

 #pragma once

...
 {
 	class RenderPath;
 	class ShadowPass;
+	class DepthNormalPrepass;
 	class PostProcessPipeline;
 	class LightManager;
 	class Scene;
...
 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
 	 *   1. Shadow pass (shared)
-	 *   2. Main render path (Forward / Forward+ / Deferred)
-	 *   3. Skybox
-	 *   4. Stencil outlines
-	 *   5. Post-processing (Bloom -> Tone Mapping -> Color Grading)
+	 *   2. Depth/normal prepass (when the path or the application asks for it)
+	 *   3. Main render path (Forward / Forward+ / Deferred)
+	 *   4. Skybox
+	 *   5. Transparent objects
+	 *   6. Stencil outlines
+	 *   7. Post-processing (Bloom -> Tone Mapping -> Color Grading)
 	 *
 	 * SandboxApp creates a SceneRenderer and calls Render() each frame,
 	 * reducing the application to scene setup and UI code.
...
 		// Shadow pass access
 		ShadowPass* GetShadowPass() { return m_ShadowPass.get(); }

+		// Depth/normal prepass (Chapter 45). It always runs for a path that needs it;
+		// this switch turns it on for the other paths too
+		void SetEnableDepthPrepass(bool enable) { m_EnableDepthPrepass = enable; }
+		bool GetEnableDepthPrepass() const { return m_EnableDepthPrepass; }
+		DepthNormalPrepass* GetDepthPrepass() { return m_DepthPrepass.get(); }
+
 		// HDR state
 		std::shared_ptr<Texture> GetHDRColorTexture() const { return m_HDRColorTexture; }
 		std::shared_ptr<Framebuffer> GetHDRFramebuffer() const { return m_HDRFramebuffer; }
...
 		// Rendering pipeline components
 		std::unique_ptr<RenderPath> m_ActivePath;
 		std::unique_ptr<ShadowPass> m_ShadowPass;
+		std::unique_ptr<DepthNormalPrepass> m_DepthPrepass;  // Chapter 45
+		bool m_EnableDepthPrepass = false;
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;

 		RenderPathType m_CurrentPathType = RenderPathType::Forward;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "RenderPath.h"
 #include "ForwardRenderPath.h"
 #include "ShadowPass.h"
+#include "DepthNormalPrepass.h"
 #include "PostProcessPipeline.h"
 #include "PBRMaterial.h"
 #include "LightManager.h"
...
 		// Create shadow pass
 		m_ShadowPass = std::make_unique<ShadowPass>(2048);

+		// Create depth/normal prepass (Chapter 45), it shares the depth texture of the HDR framebuffer
+		m_DepthPrepass = std::make_unique<DepthNormalPrepass>(width, height, m_HDRDepthTexture);
+
 		// Create post-processing pipeline
 		m_PostProcess = std::make_unique<PostProcessPipeline>(width, height);

...
 		// =====================================================================
 		// 1. Shadow Pass (shared across all render paths)
 		// =====================================================================
+		// Without an instanced shader the main pass skips instanced objects, so no other pass may draw them
+		const bool drawInstanced = m_InstancedShader != nullptr;
+
 		ShadowData shadowData;
 		if (m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight())
 		{
-			// Without an instanced shader the main pass skips instanced objects, so they must not cast shadows
-			const bool drawInstanced = m_InstancedShader != nullptr;
 			shadowData = m_ShadowPass->Process(scene, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
 		}

 		// =====================================================================
-		// 2. Main Render Path: opaque objects (polymorphic dispatch)
+		// 2. Depth/Normal Prepass (Chapter 45)
 		// =====================================================================
-		RenderPassData passData;
 		const bool pathReady = m_ActivePath && m_ActivePath->IsValid();
+		PrepassOutput prepassOutput;
+		if (pathReady && (m_EnableDepthPrepass || m_ActivePath->NeedsDepthPrepass())
+			&& m_DepthPrepass && m_DepthPrepass->IsValid())
+		{
+			prepassOutput = m_DepthPrepass->Process(scene, camera, renderer, drawInstanced);
+		}
+
+		// =====================================================================
+		// 3. Main Render Path: opaque objects (polymorphic dispatch)
+		// =====================================================================
+		RenderPassData passData;
 		if (pathReady)
 		{
 			passData.ScenePtr = &scene;
 			passData.CameraPtr = &camera;
 			passData.RendererPtr = &renderer;
 			passData.Shadow = shadowData;
+			passData.Prepass = prepassOutput.Valid ? &prepassOutput : nullptr;
 			passData.TargetFramebuffer = m_HDRFramebuffer;
 			passData.Material = m_PBRMaterial;
...
 		m_HDRFramebuffer->Bind();

 		// =====================================================================
-		// 3. Skybox (after opaque so hidden sky is skipped, before transparent so glass blends over it)
+		// 4. Skybox (after opaque so hidden sky is skipped, before transparent so glass blends over it)
 		// =====================================================================
 		if (m_ShowSkybox && m_Skybox)
 		{
...
 		}

 		// =====================================================================
-		// 4. Transparent objects (same render path, blended over opaque + skybox)
+		// 5. Transparent objects (same render path, blended over opaque + skybox)
 		// =====================================================================
 		if (pathReady)
 		{
...
 		}

 		// =====================================================================
-		// 5. Stencil Outlines (rendered into HDR framebuffer)
+		// 6. Stencil Outlines (rendered into HDR framebuffer)
 		// =====================================================================
 		RenderStencilOutline(scene, camera, renderer);

...
 		m_HDRFramebuffer->Unbind();

 		// =====================================================================
-		// 6. Post-Processing (Bloom -> Tone Mapping -> to screen)
+		// 7. Post-Processing (Bloom -> Tone Mapping -> to screen)
 		// =====================================================================
 		if (m_PostProcess && m_PostProcess->IsValid() && m_HDRColorTexture)
 		{
...
 			return;
 		}

+		// Resize prepass: it must follow the new HDR depth texture (Chapter 45)
+		if (m_DepthPrepass)
+			m_DepthPrepass->OnResize(width, height, m_HDRDepthTexture);
+
 		// Resize render path
 		if (m_ActivePath)
 			m_ActivePath->OnResize(width, height);
```

`drawInstanced` moves out of the `if`, because two passes need it now. Without an instanced shader the main pass skips instanced objects. If the prepass still drew them, they would leave holes in the image.

On a resize, `CreateHDRFramebuffer()` creates a new depth texture. The prepass must get that new texture, or it would fill the old one while the main pass tests against an empty buffer. That is why `OnResize()` takes the texture as a parameter.

---

## Step 8: Add a Panel to SandboxApp

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/SceneRenderer.h>
 #include <VizEngine/Renderer/PostProcessPipeline.h>
 #include <VizEngine/Renderer/ShadowPass.h>
+#include <VizEngine/Renderer/DepthNormalPrepass.h>

 #include <algorithm>
 #include <chrono>
...

 		uiManager.EndWindow();

+		// =========================================================================
+		// Depth & Normal Prepass Panel (Chapter 45)
+		// =========================================================================
+		if (m_SceneRenderer)
+		{
+			uiManager.StartWindow("Depth Prepass");
+			bool enablePrepass = m_SceneRenderer->GetEnableDepthPrepass();
+			if (uiManager.Checkbox("Enable Depth Prepass", &enablePrepass))
+				m_SceneRenderer->SetEnableDepthPrepass(enablePrepass);
+
+			auto* prepass = m_SceneRenderer->GetDepthPrepass();
+			if (enablePrepass && prepass && prepass->IsValid())
+			{
+				auto normals = prepass->GetNormalTexture();
+				float aspect = static_cast<float>(normals->GetWidth()) / static_cast<float>(normals->GetHeight());
+				uiManager.Image(
+					reinterpret_cast<void*>(static_cast<uintptr_t>(normals->GetID())),
+					320.0f, 320.0f / aspect
+				);
+				uiManager.Text("World normals (negative components show black)");
+			}
+			uiManager.EndWindow();
+		}
+
 		// =========================================================================
 		// Render Path Debug (Chapter 43)
 		// =========================================================================
```

---

## Step 9: Update Build Files

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/UnlitMaterial.cpp
     src/VizEngine/Renderer/MaterialFactory.cpp
     src/VizEngine/Renderer/ShadowPass.cpp
+    src/VizEngine/Renderer/DepthNormalPrepass.cpp
     src/VizEngine/Renderer/PostProcessPipeline.cpp
     src/VizEngine/Renderer/ForwardRenderPath.cpp
     src/VizEngine/Renderer/SceneRenderer.cpp
...
     src/VizEngine/Renderer/RenderPassData.h
     src/VizEngine/Renderer/RenderPath.h
     src/VizEngine/Renderer/ShadowPass.h
+    src/VizEngine/Renderer/DepthNormalPrepass.h
     src/VizEngine/Renderer/PostProcessPipeline.h
     src/VizEngine/Renderer/ForwardRenderPath.h
     src/VizEngine/Renderer/SceneRenderer.h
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

Open the **Depth Prepass** panel and turn on **Enable Depth Prepass**.

1. **The scene looks the same.** That is the goal: the prepass changes how much work is done, not the result.
2. **The preview shows the normals as colors.** The ground is almost pure green, because its normal is (0, 1, 0) and the bumps of the marble are very low. Faces that point along +X are red, and along +Z blue. Negative components show as black.
3. **Select the cube and lower its alpha.** It disappears from the preview, and you can see the objects behind it in the scene.
4. **Turn on Show Instancing Demo.** The grid of cubes appears in the preview.
5. **Resize the window.** The scene and the preview both follow.

![Sandbox with the Depth Prepass panel: a small picture of the same scene, with green ground and colored objects](../images/45-panel.png)

The panel shows the same view as the window behind it, but with normals instead of light. These are the two results of the prepass in full size:

| World-space normals | Depth |
|---|---|
| ![Normals as colors: green ground, a duck that changes from green to blue and red, and a purple cube with the weave of the wicker](../images/45-normals.png) | ![Distance as gray: near objects are dark, the far end of the ground is white, and the background is black](../images/45-depth.png) |

In the left picture, find the weave on the cube: it comes from the normal map. The pane of glass is missing, because transparent objects are skipped. The depth picture needs a temporary change, because the depth buffer cannot be shown directly. Here `depth_normal.shader` writes the distance to the camera into its output instead of the normal. Dark means near, and white means 25 units away. The background is black, because nothing was drawn there. To see it in the panel, replace the last line of the fragment shader:

```glsl
NormalOut = vec4(vec3(1.0 / gl_FragCoord.w / 25.0), 1.0);
```

`gl_FragCoord.w` is 1 divided by the distance along the view direction, so the first division gives the distance back. Build again, because the build copies the shader next to the program. Change the line back when you have seen the picture.

The panel is small. For the full size, capture a frame with RenderDoc (**Chapter 12**), select the last draw call of the prepass, and look at its output in the **Texture Viewer**.

If you compare the two images pixel by pixel, a few pixels can differ. Where two surfaces have exactly the same depth, `GL_LESS` keeps the one drawn first and `GL_LEQUAL` the one drawn last. You find such pixels where surfaces touch.

### Is it faster?

Not always. The prepass sends all opaque vertices to the GPU twice. It pays off when the fragment shader is expensive and objects overlap a lot, for example with many lights. In a small scene like ours it may cost more than it saves. That is why it is a switch, and why you should measure it in your own scene.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Opaque objects are missing, only the sky is visible | The main pass uses `GL_LESS` | Set `GL_LEQUAL` after a prepass |
| Surfaces flicker or have small holes | The two passes compute different depths | Use `invariant gl_Position` and the same position math in both shaders |
| Nothing behind glass is drawn | Transparent objects are in the prepass | Skip objects with alpha below 1 |
| Objects vanish after a resize | The prepass still uses the old depth texture | Pass the new texture to `OnResize()` |
| The next frame has wrong depth | Depth writes are still off, so `glClear` cannot clear the depth | Call `SetDepthMask(true)` after the opaque objects |

The last one is easy to miss: `glClear` obeys the depth mask.

---

## Milestone

**Chapter 45 Complete — Depth & Normal Prepass**

At this point, your engine has:

**DepthNormalPrepass**, which writes the depth and the world-space normal of every opaque and instanced object.

**Early-Z for the main pass**, through a depth texture shared by two framebuffers.

**Invariant positions** in the main shaders and the prepass shaders.

**A prepass that render paths can request** with `NeedsDepthPrepass()`, and that the application can turn on with `SetEnableDepthPrepass()`.

---

## What's Next

The forward path still loops over every light for every fragment it shades. The prepass reduces the number of fragments, but not the number of lights.

**Chapter 46: Forward+ Rendering** will reduce the lights. It divides the screen into tiles and uses the depth from this chapter to find the lights that reach each tile. The normals are for the screen-space effects in Chapters 48 and 49.

> **Next:** [Chapter 46: Forward+ Rendering](46_ForwardPlusRendering.md)

> **Previous:** [Chapter 44: Light Management & SSBOs](44_LightManagementSSBOs.md)

> **Index:** [Table of Contents](INDEX.md)
