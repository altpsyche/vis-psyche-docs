\newpage

# Chapter 67: Views

Our renderer can draw one picture: the one in the window. In this chapter, we take everything that belongs to one picture out of it, and put it into an object of its own. Then we draw the street from two cameras in the same frame.

---

## Introduction

We have already drawn two pictures in one frame. In **Chapter 50**, the window had a seam, with one render path on each side. Open **Comparison** in the Sandbox once more, and think about what the two sides had in common. The camera was the same. The size was the same. They even used the same textures, one after the other, because nobody needed the first one any more when the second side began.

Now imagine a second camera. Where should its picture go? Which size do its textures have? And what do its reflections show? They look at the last frame, but the last picture that the renderer has drawn came from the *other* camera.

The comparison gave its side B a second `SSREffect` and a second timer, because these two could not be shared. It was a view already, but a very small one, and only for one trick.

**This chapter's solution**: a **view** owns all that belongs to one picture. The renderer gets a list of views, and keeps only what is the same for all of them.

The idea to keep from this chapter is a question. You can ask it about every variable of a renderer:

> **If there were two pictures, would this need to be there twice?**

---

## What We're Building

![The street of the Sandbox from the ground, and a panel in front of it with the same street from above](../images/67-second-view.png)

| Class / File | Description |
|---|---|
| **RenderView** | New. Camera, size, textures, last frame and GPU times of one picture. |
| **SceneRenderer** update | Draws a list of views. The comparison goes. |
| **PrepassTargets**, **SSAOTargets**, **SSRTargets**, **SSRHistory**, **BloomTargets**, **LightTiles**, **GBuffer** | New. The part of a view that belongs to one pass. |
| **Engine** update | Owns the view of the window, and all others. |
| **Renderer** update | Names for groups of commands in RenderDoc. |
| **SandboxApp.cpp** update | A panel with a second view. |

---

## Background

### Four kinds of things

`SceneRenderer` has more than 40 members. We ask our question about each of them, and a second one: how long does it have to live? There are four answers.

| Kind | Members of `SceneRenderer` and its passes | How many? |
|---|---|---|
| **Shared** | Shaders, materials, the table for IBL, the fullscreen quad, all settings and switches | One |
| **Per scene** | Lights, shadow map and the list of objects in it, the computed sky | One, made once per frame |
| **Per view** | HDR textures, normals, G-buffer, light tiles, SSAO, reflections, bloom, the list of visible objects | One per view, written again in each frame |
| **History** | The last frame and its matrix, the frozen view of **Chapter 62**, the averages of the timer | One per view, and must survive the frame |

Some of these are not obvious:

- **The shadow map belongs to the scene.** It is a picture from the sun, and the sun does not care who is looking. That works because the box of our shadow map stands still. If it followed a camera, each view would need its own.
- **SSAO has both.** The number of samples is a setting, and the gray texture is a part of one picture. This is true for every effect, so we have to cut through the middle of each class.
- **The selected object belongs to the view.** An outline helps you in one picture, and disturbs in another.
- **A switch such as "SSR on" is shared.** We could have put it into the view. But no picture needs that, and each switch in two places is a question: which one counts?

### Why the history is a kind of its own

You could throw away the bloom textures after each frame, and nobody would notice. The next frame fills them again before it reads them. The last frame for the reflections is different. It is *old on purpose*. If you lose it or mix it up, there is an error on the screen.

So when you are about to add a texture to a renderer, ask who wrote what you read. If the answer is "this frame", it is a temporary thing. If the answer is "the last frame", it is history, and belongs to exactly one view.

### How others do it

This is not our idea. Unreal has the same parts under other names: an `FSceneView` is what we look through, an `FSceneViewState` keeps the history of one view, and an `FSceneViewFamily` is the list of views that are drawn together from one scene.

### The order of a frame

```mermaid
flowchart TB
    A[Lights and sky<br/>of the scene] --> B[Culling<br/>for every view]
    B --> C[Shadow map]
    C --> D[Second view:<br/>all passes]
    D --> E[Picture<br/>in a texture]
    C --> F[View of the window:<br/>all passes, last]
    F --> G[Window]
    E --> H[The UI shows<br/>the texture]
    G --> H
```

---

## Step 1: The View

We start with the parts that every picture has: a camera, a size, the lit scene with its depth, and the list of visible objects.

The prepass comes along at once, because it draws into the *same* depth texture. It is our first example of a cut through a class. This is what it looked like before:

| `DepthNormalPrepass` | Kind |
|---|---|
| `m_Shader`, `m_InstancedShader` | Shared |
| `m_NormalTexture`, `m_DepthTexture`, `m_Framebuffer` | Per view |

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h`:**

```diff
 // Chapter 45: Writes depth and world-space normals of opaque objects before the main pass.
 // Chapter 62: Draws only the objects that it gets, instead of the whole scene.
 // Chapter 65: Can leave out normal maps.
+// Chapter 67: Draws into the textures of a view.

 #pragma once

...

 namespace VizEngine
 {
+	/**
+	 * What each view has of its own (Chapter 67).
+	 */
+	struct VizEngine_API PrepassTargets
+	{
+		std::shared_ptr<Texture> Normals;
+		std::shared_ptr<Texture> Depth;  // Shared with the HDR framebuffer
+		std::shared_ptr<Framebuffer> Target;
+		bool IsComplete = false;
+
+		// Makes the normals, if they do not belong to this depth texture yet
+		void Follow(const std::shared_ptr<Texture>& depth);
+	};
+
 	/**
 	 * Draws all opaque and instanced objects into a depth and a normal texture.
 	 *
...
 	class VizEngine_API DepthNormalPrepass
 	{
 	public:
-		/**
-		 * @param width Framebuffer width
-		 * @param height Framebuffer height
-		 * @param depthTexture Depth-stencil texture shared with the main pass (same size)
-		 */
-		DepthNormalPrepass(int width, int height, std::shared_ptr<Texture> depthTexture);
+		DepthNormalPrepass();
 		~DepthNormalPrepass() = default;

 		/**
 		 * Render the scene from the camera. Clears depth, stencil and normals first.
+		 * @param targets Of the view (Chapter 67)
+		 * @param depth Depth-stencil texture shared with the main pass (Chapter 67)
 		 * @param objects The objects in the view, all with a mesh (Chapter 62)
 		 * @param drawInstanced False when the main pass does not draw instanced objects
 		 * @param useNormalMaps As in the main pass (Chapter 65)
 		 * @return Depth and normal textures. Normals are in world space, alpha is 0 for the background
 		 */
-		PrepassOutput Process(Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
+		PrepassOutput Process(PrepassTargets& targets, const std::shared_ptr<Texture>& depth,
+			Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
 			Renderer& renderer, bool drawInstanced = true, bool useNormalMaps = true);

-		/**
-		 * Recreate the size-dependent resources.
-		 * @param depthTexture The new shared depth-stencil texture
-		 */
-		void OnResize(int width, int height, std::shared_ptr<Texture> depthTexture);
-
 		bool IsValid() const { return m_IsValid; }
-		std::shared_ptr<Texture> GetNormalTexture() const { return m_NormalTexture; }

 	private:
-		bool CreateFramebuffer(int width, int height, std::shared_ptr<Texture> depthTexture);
-
-		std::shared_ptr<Framebuffer> m_Framebuffer;
-		std::shared_ptr<Texture> m_DepthTexture;   // Shared with the HDR framebuffer
-		std::shared_ptr<Texture> m_NormalTexture;
 		std::shared_ptr<Shader> m_Shader;
 		std::shared_ptr<Shader> m_InstancedShader;

```

**`PrepassTargets` is in the header of the prepass**, and not in the view. Only this pass knows which textures it needs, and in which format. The view just holds the struct. If you change the pass one day, you change one file.

**`Process()` gets the targets as a parameter.** That is the whole trick, and we repeat it for every pass: what used to be a member is now an argument.

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff

 namespace VizEngine
 {
-	DepthNormalPrepass::DepthNormalPrepass(int width, int height, std::shared_ptr<Texture> depthTexture)
+	DepthNormalPrepass::DepthNormalPrepass()
 	{
 		// Both shaders are required. The main pass does not write depth after a prepass,
 		// so an object that is missing here would have no depth at all
...
 			return;
 		}

-		m_IsValid = CreateFramebuffer(width, height, depthTexture);
-		if (m_IsValid)
-			VP_CORE_INFO("DepthNormalPrepass created: {}x{}", width, height);
+		m_IsValid = true;
+		VP_CORE_INFO("DepthNormalPrepass created");
 	}

-	bool DepthNormalPrepass::CreateFramebuffer(int width, int height, std::shared_ptr<Texture> depthTexture)
+	void PrepassTargets::Follow(const std::shared_ptr<Texture>& depth)
 	{
-		m_DepthTexture = depthTexture;
+		if (Depth == depth) return;
+		Depth = depth;
+		const int width = depth->GetWidth();
+		const int height = depth->GetHeight();

 		// 16-bit float stores negative components, so the normals need no [0, 1] encoding
-		m_NormalTexture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
+		Normals = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);

 		// A blend of two normals across an object edge is the normal of neither
-		m_NormalTexture->SetFilter(GL_NEAREST, GL_NEAREST);
+		Normals->SetFilter(GL_NEAREST, GL_NEAREST);

-		m_Framebuffer = std::make_shared<Framebuffer>(width, height);
-		m_Framebuffer->AttachColorTexture(m_NormalTexture, 0);
-		m_Framebuffer->AttachDepthStencilTexture(m_DepthTexture);
-		m_NormalTexture->SetName("Prepass normals");
-		m_Framebuffer->SetName("Prepass");
+		Target = std::make_shared<Framebuffer>(width, height);
+		Target->AttachColorTexture(Normals, 0);
+		Target->AttachDepthStencilTexture(Depth);
+		Normals->SetName("Prepass normals");
+		Target->SetName("Prepass");

-		const bool complete = m_Framebuffer->IsComplete();
-		m_Framebuffer->Unbind();
+		IsComplete = Target->IsComplete();
+		Target->Unbind();

-		if (!complete)
+		if (!IsComplete)
 			VP_CORE_ERROR("DepthNormalPrepass: Framebuffer not complete!");
-		return complete;
 	}

-	void DepthNormalPrepass::OnResize(int width, int height, std::shared_ptr<Texture> depthTexture)
-	{
-		if (!m_Shader || !m_InstancedShader) return;
-		m_IsValid = CreateFramebuffer(width, height, depthTexture);
-	}
-
-	PrepassOutput DepthNormalPrepass::Process(Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
+	PrepassOutput DepthNormalPrepass::Process(PrepassTargets& targets, const std::shared_ptr<Texture>& depth,
+		Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
 		Renderer& renderer, bool drawInstanced, bool useNormalMaps)
 	{
 		PrepassOutput result;
...
 			return result;
 		}

-		m_Framebuffer->Bind();
+		targets.Follow(depth);
+		if (!targets.IsComplete) return result;
+
+		targets.Target->Bind();

 		// Zero normal and zero alpha mark the background
 		const float background[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
...
 			}
 		}

-		m_Framebuffer->Unbind();
+		targets.Target->Unbind();

-		result.DepthTexture = m_DepthTexture;
-		result.NormalTexture = m_NormalTexture;
+		result.DepthTexture = targets.Depth;
+		result.NormalTexture = targets.Normals;
 		result.Valid = true;
 		return result;
 	}
```

**There is no `OnResize()` any more.** `Follow()` looks at the depth texture that it gets. If it is another one than last time, the view has a new size, and the normals are made again. Nobody has to remember to call something. With one window, somebody could. With a list of views that come and go, a forgotten call would be the next bug.

Now the view itself:

**Create `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/RenderView.h
// Chapter 67: Views — everything that belongs to one picture: its camera, its size, its textures, its last frame.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/OpenGL/GPUTimer.h"
#include "DepthNormalPrepass.h"
#include "RenderPassData.h"
#include <entt/entity/entity.hpp>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace VizEngine
{
	/**
	 * One picture of a scene. SceneRenderer has the shaders and the settings, which are the same for
	 * all pictures. Here is what each of them needs for itself.
	 *
	 * The engine has one for the window.
	 */
	struct VizEngine_API RenderView
	{
		RenderView(const std::string& name, int width, int height);

		// The queries of the timer have one owner
		RenderView(const RenderView&) = delete;
		RenderView& operator=(const RenderView&) = delete;

		// =====================================================================
		// What the owner of the view decides
		// =====================================================================

		std::string Name;     // For tools such as RenderDoc

		// Can change at any time. The next frame makes new textures
		int Width;
		int Height;

		// Where we look from, in this frame only. Set it in each frame, or there is no new picture
		std::optional<Camera> ActiveCamera;

		std::optional<RenderPathType> Path;           // Instead of the one from the settings
		entt::entity SelectedObject = entt::null;     // Gets the outline (Chapter 51)

		// Keep testing against the view of this moment, while the camera moves on (Chapter 62)
		bool FreezeCulling = false;
		// Boxes of all objects: green in the list of the camera, red outside of it (Chapter 62)
		bool ShowObjectBoxes = false;

		// =====================================================================
		// What the renderer keeps here
		// =====================================================================

		// The lit scene, before the post-processing (Chapter 39)
		std::shared_ptr<Texture> HDRColor;
		std::shared_ptr<Texture> HDRDepth;
		std::shared_ptr<Framebuffer> HDRTarget;

		// Written again in each frame. Each pass makes its own when it needs them
		PrepassTargets Prepass;

		// Must survive until the next frame
		glm::mat4 CullingView = glm::mat4(1.0f);      // View and projection of the camera. Frozen, it stays
		GPUTimer Timer;

		// The objects in the view, without instanced ones (Chapter 62). Made again in each frame
		std::vector<entt::entity> VisibleObjects;

		/**
		 * Makes the textures for the size, if there are none yet. False if there is nothing to draw into.
		 */
		bool Prepare();

	private:
		bool m_IsComplete = false;
	};
}
```

The struct has two halves. The first one is for the owner of the view, who sets the camera and the size, and maybe a path. The second half is for the renderer. All of it is public, because it is what the debug panels want to show.

**`ActiveCamera` is only valid for one frame.** The renderer takes it out after drawing. So whoever wants a picture has to say so in each frame. A panel that is closed sets no camera, and its view costs nothing.

**`Path` is a `std::optional`.** Empty means "as in the settings". Without it, we would need a fourth render path called "none".

**The copy constructor is deleted**, because the timer owns queries of the GPU. Two copies would delete the same queries.

**Create `VizEngine/src/VizEngine/Renderer/RenderView.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/RenderView.cpp

#include "RenderView.h"
#include "VizEngine/OpenGL/Framebuffer.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>

namespace VizEngine
{
	RenderView::RenderView(const std::string& name, int width, int height)
		: Name(name), Width(width), Height(height)
	{
	}

	bool RenderView::Prepare()
	{
		if (Width <= 0 || Height <= 0) return false;  // Such as a minimized window
		if (HDRColor && HDRColor->GetWidth() == Width && HDRColor->GetHeight() == Height) return m_IsComplete;

		HDRColor = std::make_shared<Texture>(Width, Height, GL_RGB16F, GL_RGB, GL_FLOAT);
		HDRDepth = std::make_shared<Texture>(Width, Height, GL_DEPTH24_STENCIL8, GL_DEPTH_STENCIL, GL_UNSIGNED_INT_24_8);
		HDRColor->SetName(Name + ": HDR color");
		HDRDepth->SetName(Name + ": HDR depth");

		HDRTarget = std::make_shared<Framebuffer>(Width, Height);
		HDRTarget->AttachColorTexture(HDRColor, 0);
		HDRTarget->AttachDepthStencilTexture(HDRDepth);
		HDRTarget->SetName(Name + ": HDR");
		m_IsComplete = HDRTarget->IsComplete();

		HDRTarget->Unbind();

		if (!m_IsComplete)
			VP_CORE_ERROR("RenderView: The framebuffer of \"{}\" is not complete!", Name);
		return m_IsComplete;
	}
}
```

`Prepare()` works like `Follow()`: it compares the size with that of its texture, and does something only if they differ. It also answers the question whether there is anything to draw into. A minimized window has the size 0, so for this view the answer is no.

---

## Step 2: The Renderer Draws Views

This is the big step. The renderer loses everything that has moved into the view, and with it goes the comparison. `Side` from **Chapter 50** was a list of the things that differ between two pictures. That is what `RenderView` is now. We will get a better comparison in the last step.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 65: Can leave out normal maps, and forget the last frame.
 // Chapter 65b: Loads its own shaders. The engine owns the one for the window.
 // Chapter 66e: Can be moved, so that the engine can exchange its contents.
+// Chapter 67: Draws a list of views. What belongs to one picture is in the view, and the comparison is gone.

 #pragma once

 #include "VizEngine/Core.h"
 #include "RenderPassData.h"
 #include <entt/entity/entity.hpp>
+#include <array>
 #include <memory>
 #include <vector>

...
 	class GPUTimer;
 	class CPUTimer;
 	class Frustum;
-	struct ScreenRegion;
 	class Scene;
 	class Camera;
 	class Renderer;
...
 	struct Environment;
 	struct Atmosphere;
 	struct PostProcessing;
+	struct RenderView;

 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
-	 *   0. Lights, and the lists of visible objects (Chapter 62)
-	 *   1. Shadow pass (shared)
+	 *   0. Lights and sky, and the lists of visible objects of all views (Chapter 62)
+	 *   1. Shadow pass
+	 * And then for each view (Chapter 67):
 	 *   2. Depth/normal prepass (when the path or the application asks for it)
 	 *   3. Main render path (Forward / Forward+ / Deferred), including SSAO and SSR before the lighting
 	 *   4. Skybox, then store the color for the SSR of the next frame
...
 	 *   7. Post-processing (Bloom -> Tone Mapping -> Color Grading)
 	 *   8. Debug lines (Chapter 61)
 	 *
-	 * The engine has one for the window and calls Render() in each frame, see Engine::GetSceneRenderer()
+	 * The engine has one and calls Render() in each frame, see Engine::GetSceneRenderer()
 	 * (Chapter 65b). It works without any setup.
 	 */
 	class VizEngine_API SceneRenderer
...

 		/**
 		 * Execute the full rendering pipeline for one frame.
+		 * @param views The pictures to draw. One without a camera is left out. The last one leaves its target
+		 *              bound, so the window belongs at the end (Chapter 67)
 		 */
-		void Render(Scene& scene, Camera& camera, Renderer& renderer);
+		void Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer);

 		/**
 		 * Switch the active rendering path at runtime.
 		 */
 		void SetRenderPath(RenderPathType type);
 		RenderPathType GetRenderPathType() const { return m_CurrentPathType; }
-		const char* GetRenderPathName() const;
+		const char* GetRenderPathName(const RenderView& view);  // Chapter 67

 		/**
 		 * Use the graphics settings of the user (Chapter 55b). Call it at the start and when they change.
...
 		/**
 		 * Render path-specific debug UI.
 		 */
-		void OnImGuiDebug();
+		void OnImGuiDebug(const RenderView& view);

 		// =====================================================================
 		// Setters for resources and switches. The shaders are there from the start (Chapter 65b), so an
...
 		void SetEnableOutlines(bool enable) { m_EnableOutlines = enable; }
 		void SetOutlineColor(const glm::vec4& color) { m_OutlineColor = color; }
 		void SetOutlineScale(float scale) { m_OutlineScale = scale; }
-		void SetSelectedObject(entt::entity entity) { m_SelectedObject = entity; }  // entt::null = none

 		bool GetEnableOutlines() const { return m_EnableOutlines; }
 		glm::vec4 GetOutlineColor() const { return m_OutlineColor; }
...
 		void SetEnableCulling(bool enable) { m_EnableCulling = enable; }
 		bool GetEnableCulling() const { return m_EnableCulling; }

-		// Keep testing against the view of this moment, while the camera moves on. Shows what is left out
-		void SetFreezeCulling(bool freeze) { m_FreezeCulling = freeze; }
-		bool GetFreezeCulling() const { return m_FreezeCulling; }
-
-		// Boxes of all objects: green in the list of the camera, red outside of it
-		void SetShowObjectBoxes(bool show) { m_ShowObjectBoxes = show; }
-		bool GetShowObjectBoxes() const { return m_ShowObjectBoxes; }
-
 		// In the last frame, without instanced objects
 		size_t GetObjectCount() const { return m_ObjectCount; }
-		size_t GetVisibleCount() const { return m_VisibleObjects.size(); }
 		size_t GetShadowCasterCount() const { return m_ShadowCasters.size(); }

 		// The timer of the engine. May be null
...
 		bool GetEnableSSR() const { return m_EnableSSR; }
 		SSREffect* GetSSR() { return m_SSR.get(); }

-		// =====================================================================
-		// Comparison (Chapter 50): one picture, side A left of the seam and side B right of it.
-		// Everything above controls side A. Side B has its own path and its own switches for SSAO and SSR,
-		// and shares all other settings. The whole frame is drawn once per side
-		// =====================================================================
-
-		void SetEnableComparison(bool enable);
-		bool GetEnableComparison() const { return m_ComparePath != nullptr; }
-
-		void SetComparePath(RenderPathType type);
-		RenderPathType GetComparePathType() const { return m_ComparePathType; }
-		const char* GetComparePathName() const;
-
-		void SetCompareSSAO(bool enable) { m_CompareEnableSSAO = enable; }
-		void SetCompareSSR(bool enable) { m_CompareEnableSSR = enable; }
-		bool GetCompareSSAO() const { return m_CompareEnableSSAO; }
-		bool GetCompareSSR() const { return m_CompareEnableSSR; }
-
-		// 0 is the left edge of the window, 1 the right one
-		void SetSeam(float seam) { m_Seam = glm::clamp(seam, 0.0f, 1.0f); }
-		float GetSeam() const { return m_Seam; }
-
-		// GPU times of each side. Side B has none while the comparison is off
+		// GPU times of what all views share: shadows and the computed sky. The rest is in RenderView::Timer (Chapter 67)
 		const GPUTimer* GetTimer() const { return m_Timer.get(); }
-		const GPUTimer* GetCompareTimer() const { return m_CompareTimer.get(); }
-
-		// HDR state
-		std::shared_ptr<Texture> GetHDRColorTexture() const { return m_HDRColorTexture; }
-		std::shared_ptr<Framebuffer> GetHDRFramebuffer() const { return m_HDRFramebuffer; }
-		bool IsHDREnabled() const { return m_HDREnabled; }

 	private:
-		void CreateHDRFramebuffer(int width, int height);
-
 		/**
-		 * What differs between the two sides of a comparison (Chapter 50).
+		 * Everything after the shadow pass, for one view (Chapter 67).
 		 */
-		struct Side
-		{
-			RenderPath* Path = nullptr;
-			SSREffect* SSR = nullptr;
-			bool EnableSSAO = true;
-			bool EnableSSR = true;
-			GPUTimer* Timer = nullptr;
-			const ScreenRegion* Region = nullptr;  // Null for the whole window
-		};
-
-		/**
-		 * Everything in a frame after the shadow pass, for one side.
-		 */
-		void RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData,
+		void RenderPicture(RenderView& view, Scene& scene, Renderer& renderer, const ShadowData& shadowData,
 			const Environment& environment, const PostProcessing& look);

 		/**
...
 		 */
 		std::vector<entt::entity> CollectVisible(const Scene& scene, const Frustum& frustum);

-		void DrawCullingShapes(const Scene& scene, const Frustum& frustum) const;
+		void DrawCullingShapes(const RenderView& view, const Scene& scene, const Frustum& frustum) const;

 		/**
 		 * The entity that decides how the picture looks, or entt::null (Chapter 58b).
...
 		void ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, Renderer& renderer);

 		/**
-		 * Create a path that works. Changes the type to Forward if the wanted path does not load.
+		 * Get a path that works, and create it the first time. Changes the type to Forward if the
+		 * wanted path does not load.
 		 */
-		std::unique_ptr<RenderPath> CreatePath(RenderPathType& type) const;
+		RenderPath& GetPath(RenderPathType& type);
+		RenderPath& GetPath(const RenderView& view);  // Chapter 67

-		void RenderStencilOutline(Scene& scene, Camera& camera, Renderer& renderer);
+		void RenderStencilOutline(const RenderView& view, Scene& scene, Renderer& renderer);

 		// Rendering pipeline components
-		std::unique_ptr<RenderPath> m_ActivePath;
+		std::array<std::unique_ptr<RenderPath>, 3> m_Paths;  // One per type, for all views (Chapter 67)
 		std::unique_ptr<ShadowPass> m_ShadowPass;
 		std::unique_ptr<DepthNormalPrepass> m_DepthPrepass;  // Chapter 45
 		bool m_EnableDepthPrepass = false;
...
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 		std::unique_ptr<DebugLinePass> m_DebugLines;         // Chapter 61

-		// Culling (Chapter 62). The lists are made again in each frame
-		std::vector<entt::entity> m_VisibleObjects;  // In the view of the camera
+		// Culling (Chapter 62). The list is made again in each frame
 		std::vector<entt::entity> m_ShadowCasters;   // In the box of the sun
 		size_t m_ObjectCount = 0;
-		glm::mat4 m_CullingView = glm::mat4(1.0f);   // View and projection of the camera. Frozen, it stays
 		bool m_EnableCulling = true;
-		bool m_FreezeCulling = false;
-		bool m_ShowObjectBoxes = false;
 		CPUTimer* m_CPUTimer = nullptr;

 		RenderPathType m_CurrentPathType = RenderPathType::ForwardPlus;  // Chapter 50
 		std::unique_ptr<GPUTimer> m_Timer;                             // Chapter 50

-		// Side B of the comparison (Chapter 50). The pointers are null while it is off
-		std::unique_ptr<RenderPath> m_ComparePath;
-		std::unique_ptr<SSREffect> m_CompareSSR;  // Its own, because it keeps the last frame
-		std::unique_ptr<GPUTimer> m_CompareTimer;
-		RenderPathType m_ComparePathType = RenderPathType::Forward;
-		bool m_CompareEnableSSAO = true;
-		bool m_CompareEnableSSR = true;
-		float m_Seam = 0.5f;
-
-		// HDR framebuffer (shared across all paths)
-		std::shared_ptr<Framebuffer> m_HDRFramebuffer;
-		std::shared_ptr<Texture> m_HDRColorTexture;
-		std::shared_ptr<Texture> m_HDRDepthTexture;
-		bool m_HDREnabled = true;
-
 		// Shared rendering resources
 		std::shared_ptr<PBRMaterial> m_PBRMaterial;
 		std::shared_ptr<FullscreenQuad> m_FullscreenQuad;
...
 		bool m_EnableOutlines = true;
 		glm::vec4 m_OutlineColor = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);
 		float m_OutlineScale = 1.05f;
-		entt::entity m_SelectedObject = entt::null;  // Chapter 51

 		// Instancing
 		std::shared_ptr<Shader> m_InstancedShader;
```

Look at how much is gone. The functions for freezing, for boxes, for the selection and for the number of visible objects had one job: to pass a value on. Now you set it in the view.

Next, the source file. First the constructor and the beginning of a frame:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff

 #include "SceneRenderer.h"
 #include "RenderPath.h"
+#include "RenderView.h"
 #include "ForwardRenderPath.h"
 #include "ForwardPlusRenderPath.h"
 #include "DeferredRenderPath.h"
...
 #include "VizEngine/Core/Settings.h"
 #include "VizEngine/Log.h"

-#include "imgui.h"
 #include <glad/glad.h>
 #include <algorithm>
 #include <exception>
...
 	SceneRenderer::SceneRenderer(int width, int height)
 		: m_Width(width), m_Height(height)
 	{
-		// Create HDR framebuffer
-		CreateHDRFramebuffer(width, height);
-
 		// Create shared fullscreen quad
 		m_FullscreenQuad = std::make_shared<FullscreenQuad>();

 		// Create shadow pass
 		m_ShadowPass = std::make_unique<ShadowPass>(2048);

-		// Create depth/normal prepass (Chapter 45), it shares the depth texture of the HDR framebuffer
-		m_DepthPrepass = std::make_unique<DepthNormalPrepass>(width, height, m_HDRDepthTexture);
+		// Create depth/normal prepass (Chapter 45)
+		m_DepthPrepass = std::make_unique<DepthNormalPrepass>();

 		// Create ambient occlusion (Chapter 48)
 		m_SSAO = std::make_unique<SSAOEffect>(width, height);
...
 		m_OutlineShader = LoadShader("resources/shaders/outline.shader");

 		// Create the default render path
-		m_ActivePath = CreatePath(m_CurrentPathType);
+		const RenderPath& path = GetPath(m_CurrentPathType);

-		VP_CORE_INFO("SceneRenderer created: {}x{}, path={}", width, height, m_ActivePath->GetName());
+		VP_CORE_INFO("SceneRenderer created: {}x{}, path={}", width, height, path.GetName());
 	}

 	SceneRenderer::~SceneRenderer()
 	{
-		if (m_ActivePath)
-			m_ActivePath->OnDetach();
-		if (m_ComparePath)
-			m_ComparePath->OnDetach();
+		for (auto& path : m_Paths)
+		{
+			if (path)
+				path->OnDetach();
+		}
 	}

 	// Not in the header, which does not know the classes behind the pointers (Chapter 66e)
...
 	void SceneRenderer::ForgetLastFrame()
 	{
 		m_SSR->ForgetFrame();
-		if (m_CompareSSR) m_CompareSSR->ForgetFrame();
 	}

-	void SceneRenderer::Render(Scene& scene, Camera& camera, Renderer& renderer)
+	void SceneRenderer::Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer)
 	{
-		if (!m_HDREnabled || !m_HDRFramebuffer || !m_PBRMaterial)
-			return;
+		// Without a camera or an area there is no picture in this frame. The last one is too old then (Chapter 67)
+		std::vector<RenderView*> pictures;
+		for (RenderView* view : views)
+		{
+			if (m_PBRMaterial && view->ActiveCamera && view->Prepare())
+				pictures.push_back(view);
+			else
+				ForgetLastFrame();
+		}
+		if (pictures.empty()) return;

 		// =====================================================================
 		// 0. Collect the lights of the scene (Chapter 52), upload them before any pass (Chapter 44)
...
 		m_IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();

 		// =====================================================================
-		// Find the objects that the camera and the sun can see (Chapter 62)
+		// Find the objects that the cameras and the sun can see (Chapter 62). This comes before the first
+		// picture, because the debug lines are the same for all of them (Chapter 67)
 		// =====================================================================
 		const bool drawShadows = m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight();
 		{
 			CPUTimer::Scope scope(m_CPUTimer, "Object culling");

-			if (!m_FreezeCulling)
-				m_CullingView = camera.GetProjectionMatrix() * camera.GetViewMatrix();
-			const Frustum cameraView(m_CullingView);
-			m_VisibleObjects = CollectVisible(scene, cameraView);
-			DrawCullingShapes(scene, cameraView);
+			for (RenderView* view : pictures)
+			{
+				if (!view->FreezeCulling)
+					view->CullingView = view->ActiveCamera->GetProjectionMatrix() * view->ActiveCamera->GetViewMatrix();
+				const Frustum cameraView(view->CullingView);
+				view->VisibleObjects = CollectVisible(scene, cameraView);
+				DrawCullingShapes(*view, scene, cameraView);
+			}

 			// An object between the sun and the box still throws a shadow into it (Chapter 35), so no near plane
 			m_ShadowCasters.clear();
...
 		}

 		// =====================================================================
-		// 1. Shadow Pass (shared across all render paths)
+		// 1. Shadow Pass (shared across all render paths and views)
 		// =====================================================================
 		// Without an instanced shader the main pass skips instanced objects, so no other pass may draw them
 		const bool drawInstanced = m_InstancedShader != nullptr;
...
 		ShadowData shadowData;
 		if (drawShadows)
 		{
-			// Both sides use this shadow map, so it counts for both (Chapter 50)
 			GPUTimer::Scope scope(m_Timer.get(), "Shadow");
-			GPUTimer::Scope compareScope(m_CompareTimer.get(), "Shadow");
 			shadowData = m_ShadowPass->Process(scene, m_ShadowCasters, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
 		}

 		// =====================================================================
-		// The rest of the frame, once per side (Chapter 50)
+		// The rest of the frame, once per view (Chapter 67)
 		// =====================================================================
-		Side side;
-		side.Path = m_ActivePath.get();
-		side.SSR = m_SSR.get();
-		side.EnableSSAO = m_EnableSSAO;
-		side.EnableSSR = m_EnableSSR;
-		side.Timer = m_Timer.get();
-
-		ScreenRegion left, right;
-		if (m_ComparePath)
+		for (RenderView* view : pictures)
 		{
-			// The sides leave two pixels between them. What we clear here shows as a black line
-			const float black[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
-			m_HDRFramebuffer->Unbind();
-			renderer.ClearColor(black);
-
-			const int seam = static_cast<int>(m_Seam * m_Width);
-			left = { 0, std::max(seam - 1, 0) };
-			right = { seam + 1, std::max(m_Width - seam - 1, 0) };
-			side.Region = &left;
-
-			m_CompareSSR->SetStepCount(m_SSR->GetStepCount());
-			m_CompareSSR->SetMaxDistance(m_SSR->GetMaxDistance());
-			m_CompareSSR->SetThickness(m_SSR->GetThickness());
-
-			Side compareSide;
-			compareSide.Path = m_ComparePath.get();
-			compareSide.SSR = m_CompareSSR.get();
-			compareSide.EnableSSAO = m_CompareEnableSSAO;
-			compareSide.EnableSSR = m_CompareEnableSSR;
-			compareSide.Timer = m_CompareTimer.get();
-			compareSide.Region = &right;
-
-			// Side B first: the sides share their framebuffers, and debug views should show side A
-			RenderSide(compareSide, scene, camera, renderer, shadowData, environment, look);
+			RenderPicture(*view, scene, renderer, shadowData, environment, look);
+			view->Timer.EndFrame();
+			view->ActiveCamera.reset();
 		}
-
-		RenderSide(side, scene, camera, renderer, shadowData, environment, look);
-
-		// =====================================================================
-		// 8. Debug lines, once for both sides: each side fills the whole depth texture (Chapter 61)
-		// =====================================================================
-		{
-			GPUTimer::Scope scope(m_Timer.get(), "Debug lines");
-			GPUTimer::Scope compareScope(m_CompareTimer.get(), "Debug lines");
-			m_DebugLines->Render(camera, renderer, *m_HDRDepthTexture);
-		}
-
 		m_Timer->EndFrame();
-		if (m_CompareTimer)
-			m_CompareTimer->EndFrame();
 	}

 	std::vector<entt::entity> SceneRenderer::CollectVisible(const Scene& scene, const Frustum& frustum)
```

**All views are culled before the first one is drawn.** This looks like a detail, but it has a reason. The frozen view and the boxes of **Chapter 62** are debug lines, and there is only one list of lines for the whole program. If we did one view after the other, the first picture would miss the lines of the second one.

**`Render()` has no return value for a missing picture.** A view without a camera just stays as it is. But it has to forget its last frame. When it comes back after ten seconds, those reflections would be ten seconds old.

**The shadow map and the sky are measured by `m_Timer`**, and all else by the timer of the view. In the comparison we counted the shadows on both sides, to make each side look like a whole frame. This was a small lie. The shadow map is made only once.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		return visible;
 	}

-	void SceneRenderer::DrawCullingShapes(const Scene& scene, const Frustum& frustum) const
+	void SceneRenderer::DrawCullingShapes(const RenderView& view, const Scene& scene, const Frustum& frustum) const
 	{
-		if (m_FreezeCulling)
-			DebugDraw::Frustum(m_CullingView, glm::vec4(1.0f, 1.0f, 0.0f, 1.0f));
-		if (!m_ShowObjectBoxes) return;
+		if (view.FreezeCulling)
+			DebugDraw::Frustum(view.CullingView, glm::vec4(1.0f, 1.0f, 0.0f, 1.0f));
+		if (!view.ShowObjectBoxes) return;

 		const glm::vec4 green(0.1f, 1.0f, 0.1f, 1.0f);
 		const glm::vec4 red(1.0f, 0.1f, 0.1f, 1.0f);
...
 			m_LightManager->SetDirectionalLight(light);

 		{
-			// Both sides use this sky, so it counts for both (Chapter 50)
 			GPUTimer::Scope scope(m_Timer.get(), "Atmosphere");
-			GPUTimer::Scope compareScope(m_CompareTimer.get(), "Atmosphere");
 			m_SkyAtmosphere->Update(atmosphere, toSun, color, renderer, *m_FullscreenQuad);
 		}
 		environment.SkyPtr = m_SkyAtmosphere->GetSky();
...
 		return entity;
 	}

-	void SceneRenderer::RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData,
+	void SceneRenderer::RenderPicture(RenderView& view, Scene& scene, Renderer& renderer, const ShadowData& shadowData,
 		const Environment& environment, const PostProcessing& look)
 	{
+		Camera& camera = *view.ActiveCamera;
+		RenderPath& path = GetPath(view);
 		const bool drawInstanced = m_InstancedShader != nullptr;

 		// =====================================================================
 		// 2. Depth/Normal Prepass (Chapter 45)
 		// =====================================================================
-		const bool pathReady = side.Path && side.Path->IsValid();
+		const bool pathReady = path.IsValid();
 		PrepassOutput prepassOutput;
 		// A path with a G-buffer writes its own depth and normals (Chapter 47)
 		// SSAO and SSR need depth and normals from one of the two (Chapters 48, 49)
-		const bool useSSAO = side.EnableSSAO && m_SSAO && m_SSAO->IsValid();
-		const bool useSSR = side.EnableSSR && m_IsUsingIBL && side.SSR && side.SSR->IsValid();
-		const bool wantsPrepass = pathReady && (side.Path->NeedsDepthPrepass()
-			|| ((m_EnableDepthPrepass || useSSAO || useSSR) && !side.Path->ProvidesGBufferDepth()));
+		const bool useSSAO = m_EnableSSAO && m_SSAO && m_SSAO->IsValid();
+		const bool useSSR = m_EnableSSR && m_IsUsingIBL && m_SSR && m_SSR->IsValid();
+		const bool wantsPrepass = pathReady && (path.NeedsDepthPrepass()
+			|| ((m_EnableDepthPrepass || useSSAO || useSSR) && !path.ProvidesGBufferDepth()));
 		if (wantsPrepass
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
-			GPUTimer::Scope scope(side.Timer, "Prepass");
-			prepassOutput = m_DepthPrepass->Process(scene, m_VisibleObjects, camera, renderer, drawInstanced, m_EnableNormalMaps);
+			GPUTimer::Scope scope(&view.Timer, "Prepass");
+			prepassOutput = m_DepthPrepass->Process(view.Prepass, view.HDRDepth, scene, view.VisibleObjects, camera, renderer, drawInstanced, m_EnableNormalMaps);
 		}

 		// =====================================================================
...
 			passData.ScenePtr = &scene;
 			passData.CameraPtr = &camera;
 			passData.RendererPtr = &renderer;
-			passData.VisibleObjects = &m_VisibleObjects;
+			passData.VisibleObjects = &view.VisibleObjects;
 			passData.Shadow = shadowData;
 			passData.Prepass = prepassOutput.Valid ? &prepassOutput : nullptr;
-			passData.TargetFramebuffer = m_HDRFramebuffer;
-			passData.TargetColor = m_HDRColorTexture;
-			passData.TargetDepthStencil = m_HDRDepthTexture;
+			passData.TargetFramebuffer = view.HDRTarget;
+			passData.TargetColor = view.HDRColor;
+			passData.TargetDepthStencil = view.HDRDepth;
 			passData.Material = m_PBRMaterial;
 			passData.InstancedShader = m_InstancedShader;
 			passData.Quad = m_FullscreenQuad;
...
 			passData.IBLIntensity = environment.IBLIntensity;
 			passData.Lights = m_LightManager.get();
 			passData.SSAO = useSSAO ? m_SSAO.get() : nullptr;
-			passData.SSR = useSSR ? side.SSR : nullptr;
+			passData.SSR = useSSR ? m_SSR.get() : nullptr;
 			passData.UseNormalMaps = m_EnableNormalMaps;
-			passData.Timer = side.Timer;
+			passData.Timer = &view.Timer;
 			passData.LowerHemisphereColor = environment.GroundColor;
 			passData.LowerHemisphereIntensity = environment.GroundIntensity;
 			for (int i = 0; i < 3; i++)
 				passData.ClearColor[i] = environment.Background[i];

-			side.Path->Execute(passData);
+			path.Execute(passData);
 		}

 		// Re-bind HDR framebuffer to ensure skybox, transparents and outlines render to correct target
 		// (in case Execute() unbound it or the main pass was skipped)
-		m_HDRFramebuffer->Bind();
+		view.HDRTarget->Bind();

 		// =====================================================================
 		// 4. Skybox (after opaque so hidden sky is skipped, before transparent so glass blends over it)
 		// =====================================================================
 		if (m_ShowSkybox && environment.SkyPtr)
 		{
-			GPUTimer::Scope scope(side.Timer, "Sky");
+			GPUTimer::Scope scope(&view.Timer, "Sky");
 			if (environment.SkyPtr == m_SkyAtmosphere->GetSky())  // Chapter 58c
 				m_SkyAtmosphere->Render(camera, renderer, *m_FullscreenQuad, m_Time);
 			else if (m_Skybox)
...
 		// in the depth buffer, so their color would stick to the surfaces behind them
 		if (useSSR && pathReady)
 		{
-			GPUTimer::Scope scope(side.Timer, "SSR");
-			side.SSR->StoreFrame(*m_HDRColorTexture, camera);
+			GPUTimer::Scope scope(&view.Timer, "SSR");
+			m_SSR->StoreFrame(*view.HDRColor, camera);
 		}
-		else if (side.SSR)
+		else
 		{
-			side.SSR->ForgetFrame();
+			ForgetLastFrame();
 		}

 		// =====================================================================
...
 		// =====================================================================
 		if (pathReady)
 		{
-			GPUTimer::Scope scope(side.Timer, "Transparent");
-			side.Path->ExecuteTransparent(passData);
+			GPUTimer::Scope scope(&view.Timer, "Transparent");
+			path.ExecuteTransparent(passData);
 		}

 		// =====================================================================
 		// 6. Stencil Outlines (rendered into HDR framebuffer)
 		// =====================================================================
 		{
-			GPUTimer::Scope scope(side.Timer, "Outline");
-			RenderStencilOutline(scene, camera, renderer);
+			GPUTimer::Scope scope(&view.Timer, "Outline");
+			RenderStencilOutline(view, scene, renderer);
 		}

 		// Unbind HDR framebuffer
-		m_HDRFramebuffer->Unbind();
+		view.HDRTarget->Unbind();

 		// =====================================================================
 		// 7. Post-Processing (Bloom -> Tone Mapping -> to screen)
 		// =====================================================================
-		if (m_PostProcess && m_PostProcess->IsValid() && m_HDRColorTexture)
+		if (m_PostProcess && m_PostProcess->IsValid())
 		{
-			m_PostProcess->Process(m_HDRColorTexture, look, renderer, m_Width, m_Height, side.Region, side.Timer);
+			m_PostProcess->Process(view.HDRColor, look, renderer, view.Width, view.Height, nullptr, &view.Timer);
 		}

 		// Re-enable depth test (post-processing disables it)
 		renderer.EnableDepthTest();
+
+		// =====================================================================
+		// 8. Debug lines (Chapter 61)
+		// =====================================================================
+		{
+			GPUTimer::Scope scope(&view.Timer, "Debug lines");
+			m_DebugLines->Render(camera, renderer, *view.HDRDepth);
+		}
 	}

 	void SceneRenderer::SetRenderPath(RenderPathType type)
 	{
-		if (m_CurrentPathType == type && m_ActivePath)
+		if (m_CurrentPathType == type)
 			return;

-		if (m_ActivePath)
-			m_ActivePath->OnDetach();
+		// Somebody may have repaired a shader since the last try (Chapter 67)
+		auto& wanted = m_Paths[static_cast<size_t>(type)];
+		if (wanted && !wanted->IsValid())
+			wanted.reset();

-		m_ActivePath = CreatePath(type);
+		const RenderPath& path = GetPath(type);
 		m_CurrentPathType = type;
-		VP_CORE_INFO("Render path switched to: {}", m_ActivePath->GetName());
+		VP_CORE_INFO("Render path switched to: {}", path.GetName());
 	}

 	void SceneRenderer::ApplyGraphics(const GraphicsSettings& settings)
```

`RenderSide()` has become `RenderPicture()`. Read the removed lines and the new ones side by side: nearly all of them say `view.` where they said `side.` or `m_HDR`. The passes and their order are the same.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 			&& m_ShadowPass->GetResolution() == settings.ShadowMapSize;
 	}

-	std::unique_ptr<RenderPath> SceneRenderer::CreatePath(RenderPathType& type) const
+	RenderPath& SceneRenderer::GetPath(RenderPathType& type)
 	{
-		std::unique_ptr<RenderPath> path;
-		switch (type)
+		auto& path = m_Paths[static_cast<size_t>(type)];
+		if (!path)
 		{
-		case RenderPathType::Forward:
-			path = std::make_unique<ForwardRenderPath>();
-			break;
-		case RenderPathType::ForwardPlus:
-			path = std::make_unique<ForwardPlusRenderPath>();
-			break;
-		case RenderPathType::Deferred:
-			path = std::make_unique<DeferredRenderPath>();
-			break;
+			switch (type)
+			{
+			case RenderPathType::Forward:
+				path = std::make_unique<ForwardRenderPath>();
+				break;
+			case RenderPathType::ForwardPlus:
+				path = std::make_unique<ForwardPlusRenderPath>();
+				break;
+			case RenderPathType::Deferred:
+				path = std::make_unique<DeferredRenderPath>();
+				break;
+			}
+			path->OnAttach(m_Width, m_Height);
+			if (!path->IsValid())
+				VP_CORE_WARN("{} is not available, falling back to Forward", path->GetName());
 		}
-
-		path->OnAttach(m_Width, m_Height);
+		if (path->IsValid() || type == RenderPathType::Forward)
+			return *path;

 		// A path whose shaders failed to load would draw nothing (Chapter 46)
-		if (!path->IsValid() && type != RenderPathType::Forward)
-		{
-			VP_CORE_WARN("{} is not available, falling back to Forward", path->GetName());
-			path = std::make_unique<ForwardRenderPath>();
-			path->OnAttach(m_Width, m_Height);
-			type = RenderPathType::Forward;
-		}
-		return path;
+		type = RenderPathType::Forward;
+		return GetPath(type);
 	}

-	void SceneRenderer::SetEnableComparison(bool enable)
+	RenderPath& SceneRenderer::GetPath(const RenderView& view)
 	{
-		if (enable == GetEnableComparison()) return;
-
-		if (enable)
-		{
-			m_ComparePath = CreatePath(m_ComparePathType);
-			m_CompareSSR = std::make_unique<SSREffect>(m_Width, m_Height);
-			m_CompareTimer = std::make_unique<GPUTimer>();
-		}
-		else
-		{
-			m_ComparePath->OnDetach();
-			m_ComparePath.reset();
-			m_CompareSSR.reset();
-			m_CompareTimer.reset();
-		}
+		RenderPathType type = view.Path.value_or(m_CurrentPathType);
+		return GetPath(type);
 	}

-	void SceneRenderer::SetComparePath(RenderPathType type)
+	const char* SceneRenderer::GetRenderPathName(const RenderView& view)
 	{
-		if (m_ComparePathType == type) return;
-
-		m_ComparePathType = type;
-		if (m_ComparePath)
-		{
-			m_ComparePath->OnDetach();
-			m_ComparePath = CreatePath(m_ComparePathType);
-		}
-	}
-
-	const char* SceneRenderer::GetComparePathName() const
-	{
-		return m_ComparePath ? m_ComparePath->GetName() : "None";
-	}
-
-	const char* SceneRenderer::GetRenderPathName() const
-	{
-		return m_ActivePath ? m_ActivePath->GetName() : "None";
+		return GetPath(view).GetName();
 	}

 	void SceneRenderer::OnResize(int width, int height)
 	{
 		if (width <= 0 || height <= 0) return;

-		int oldWidth = m_Width;
-		int oldHeight = m_Height;
-
 		m_Width = width;
 		m_Height = height;

-		// Recreate HDR framebuffer
-		auto oldFB = m_HDRFramebuffer;
-		auto oldColor = m_HDRColorTexture;
-		auto oldDepth = m_HDRDepthTexture;
-
-		CreateHDRFramebuffer(width, height);
-
-		if (!m_HDREnabled)
-		{
-			// Restore old resources and dimensions on failure
-			m_HDRFramebuffer = oldFB;
-			m_HDRColorTexture = oldColor;
-			m_HDRDepthTexture = oldDepth;
-			m_HDREnabled = (m_HDRFramebuffer != nullptr);
-			m_Width = oldWidth;
-			m_Height = oldHeight;
-			return;
-		}
-
-		// Resize prepass: it must follow the new HDR depth texture (Chapter 45)
-		if (m_DepthPrepass)
-			m_DepthPrepass->OnResize(width, height, m_HDRDepthTexture);
-
 		// Resize ambient occlusion (Chapter 48)
 		if (m_SSAO)
 			m_SSAO->OnResize(width, height);
...
 		if (m_SSR)
 			m_SSR->OnResize(width, height);

-		// Resize render path
-		if (m_ActivePath)
-			m_ActivePath->OnResize(width, height);
-
-		// Resize side B of the comparison (Chapter 50)
-		if (m_ComparePath)
+		// Resize render paths
+		for (auto& path : m_Paths)
 		{
-			m_ComparePath->OnResize(width, height);
-			m_CompareSSR->OnResize(width, height);
+			if (path)
+				path->OnResize(width, height);
 		}

 		// Resize post-processing
...
 			m_PostProcess->OnResize(width, height);
 	}

-	void SceneRenderer::OnImGuiDebug()
+	void SceneRenderer::OnImGuiDebug(const RenderView& view)
 	{
-		// Both sides can show the same widgets, so each side gets IDs of its own (Chapter 50)
-		auto show = [](const char* name, RenderPath* path)
-		{
-			if (!path) return;
-			ImGui::PushID(name);
-			ImGui::SeparatorText(name);
-			path->OnImGuiDebug();
-			ImGui::PopID();
-		};
-		show("Side A", m_ActivePath.get());
-		show("Side B", m_ComparePath.get());
+		GetPath(view).OnImGuiDebug();
 	}

-	void SceneRenderer::CreateHDRFramebuffer(int width, int height)
-	{
-		m_HDRColorTexture = std::make_shared<Texture>(
-			width, height, GL_RGB16F, GL_RGB, GL_FLOAT
-		);
-
-		m_HDRDepthTexture = std::make_shared<Texture>(
-			width, height, GL_DEPTH24_STENCIL8, GL_DEPTH_STENCIL, GL_UNSIGNED_INT_24_8
-		);
-
-		m_HDRFramebuffer = std::make_shared<Framebuffer>(width, height);
-		m_HDRFramebuffer->AttachColorTexture(m_HDRColorTexture, 0);
-		m_HDRFramebuffer->AttachDepthStencilTexture(m_HDRDepthTexture);
-		m_HDRColorTexture->SetName("HDR color");
-		m_HDRDepthTexture->SetName("HDR depth");
-		m_HDRFramebuffer->SetName("HDR");
-
-		if (!m_HDRFramebuffer->IsComplete())
-		{
-			VP_CORE_ERROR("SceneRenderer: HDR Framebuffer not complete!");
-			m_HDREnabled = false;
-			return;
-		}
-
-		m_HDREnabled = true;
-	}
-
-	void SceneRenderer::RenderStencilOutline(Scene& scene, Camera& camera, Renderer& renderer)
+	void SceneRenderer::RenderStencilOutline(const RenderView& view, Scene& scene, Renderer& renderer)
 	{
 		if (!m_EnableOutlines || !m_OutlineShader) return;

 		// The object may be gone since it was selected (Chapter 51)
 		auto& registry = scene.GetRegistry();
-		if (!registry.valid(m_SelectedObject)) return;
+		if (!registry.valid(view.SelectedObject)) return;

 		// Lights and cameras have no mesh to outline (Chapter 52).
 		// Instanced objects get no outline: both passes place the mesh with u_Model, but an instanced
 		// object's transforms live in its instance buffer, so we would outline a mesh that is not there
-		if (!registry.all_of<WorldTransform, MeshRenderer>(m_SelectedObject)) return;
-		if (registry.any_of<Instances, Inactive>(m_SelectedObject)) return;
+		if (!registry.all_of<WorldTransform, MeshRenderer>(view.SelectedObject)) return;
+		if (registry.any_of<Instances, Inactive>(view.SelectedObject)) return;

-		const glm::mat4 model = registry.get<WorldTransform>(m_SelectedObject).Matrix;
-		const auto& mesh = registry.get<MeshRenderer>(m_SelectedObject).MeshPtr;
-		const Material& surface = registry.get<MeshRenderer>(m_SelectedObject).GetSurface();
+		const glm::mat4 model = registry.get<WorldTransform>(view.SelectedObject).Matrix;
+		const auto& mesh = registry.get<MeshRenderer>(view.SelectedObject).MeshPtr;
+		const Material& surface = registry.get<MeshRenderer>(view.SelectedObject).GetSurface();
 		if (!mesh) return;

+		const Camera& camera = *view.ActiveCamera;
+
 		// The same faces and fragments as in the main pass (Chapter 42c)
 		surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();

```

**One object per render path is enough**, because a path is mostly shaders. `GetPath()` makes it the first time that somebody asks. So a program that never uses Deferred does not compile its shaders.

**`GetPath(RenderPathType&)` changes its parameter** if the path does not load, as `CreatePath()` did. A path that has failed stays in the array, so the error is in the log once and not in every frame. But then a repaired shader would never get a second chance. This is why `SetRenderPath()` throws away a path that is not valid, before it asks again.

**`OnResize()` is still there**, for the passes that we have not moved yet. Watch how it gets shorter in the next step.

### The view of the window

Somebody has to own the first view. The engine knows the window, the scene and its camera, so it is the engine.

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 66: Behaviours — starts them before the fixed steps, and ends them before the application.
 // Chapter 66d: The Game as a Library — loads the game before the first scene, and unloads it after the last frame.
 // Chapter 66e: Reloading the Game — looks for a new build of the game too.
+// Chapter 67: Views — owns the view of the window and all others, and draws them.

 #pragma once

...
 	class GLFWManager;
 	class Renderer;
 	class SceneRenderer;
+	struct RenderView;
 	class UIManager;
 	class Event;

...
 		 */
 		SceneRenderer& GetSceneRenderer();

+		/**
+		 * The picture in the window (Chapter 67). The engine sets its camera and its size.
+		 */
+		RenderView& GetWindowView();
+
 		/**
 		 * Get the measured time (seconds) since the last frame. It ignores pause, scale and limit.
 		 * For the time of the game, use GetClock() (Chapter 63).
...
 		std::unique_ptr<Renderer> m_Renderer;
 		std::unique_ptr<UIManager> m_UIManager;
 		std::unique_ptr<SceneRenderer> m_SceneRenderer;  // Chapter 65b
+		std::unique_ptr<RenderView> m_WindowView;  // Chapter 67

 		CPUTimer m_CPUTimer;  // Chapter 62
 		GameClock m_Clock;    // Chapter 63
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Events/ApplicationEvent.h"
 #include "Renderer/DebugDraw.h"
 #include "Renderer/MaterialFactory.h"
+#include "Renderer/RenderView.h"
 #include "Renderer/SceneRenderer.h"

 #include <glad/glad.h>
...
 		return *m_SceneRenderer;
 	}

+	RenderView& Engine::GetWindowView()
+	{
+		VP_CORE_ASSERT(m_WindowView, "Engine not initialized or already shut down!");
+		return *m_WindowView;
+	}
+
 	void Engine::RenewSceneRenderer()
 	{
 		if (!m_SceneRenderer) return;
...
 		const float black[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
 		m_Renderer->Clear(black);

+		// A minimized window has no area, so there is nothing to draw
+		RenderView& window = *m_WindowView;
+		glfwGetFramebufferSize(m_Window->GetWindow(), &window.Width, &window.Height);
+
 		Scene& scene = m_SceneRuntime.GetScene();
 		const entt::entity camera = scene.GetActiveCamera();
-		if (camera == entt::null || !scene.GetRegistry().all_of<WorldTransform, CameraLens>(camera))
+		const bool hasCamera = camera != entt::null && scene.GetRegistry().all_of<WorldTransform, CameraLens>(camera);
+		if (hasCamera && window.Width > 0 && window.Height > 0)
+			window.ActiveCamera = scene.GetCamera(camera, static_cast<float>(window.Width) / static_cast<float>(window.Height));
+
+		// An application that draws everything itself needs no renderer from us
+		if (m_SceneRenderer || window.ActiveCamera)
 		{
-			if (m_SceneRenderer)
-				m_SceneRenderer->ForgetLastFrame();
-			return false;
+			SceneRenderer& sceneRenderer = GetSceneRenderer();
+			sceneRenderer.SetTime(m_Clock.GetTime());
+			sceneRenderer.Render(scene, { &window }, *m_Renderer);
 		}
-
-		// A minimized window has no area, so there is nothing to draw
-		int width = 0, height = 0;
-		glfwGetFramebufferSize(m_Window->GetWindow(), &width, &height);
-		if (width <= 0 || height <= 0) return true;
-
-		SceneRenderer& sceneRenderer = GetSceneRenderer();
-		sceneRenderer.SetTime(m_Clock.GetTime());
-		Camera view = scene.GetCamera(camera, static_cast<float>(width) / static_cast<float>(height));
-		sceneRenderer.Render(scene, view, *m_Renderer);
-		return true;
+		return hasCamera;
 	}

 	void Engine::Quit()
...
 		// Create subsystems
 		m_UIManager = std::make_unique<UIManager>(m_Window->GetWindow());
 		m_Renderer = std::make_unique<Renderer>();
+		m_WindowView = std::make_unique<RenderView>("Window", 0, 0);  // DrawScene() sets the size (Chapter 67)
 		m_Actions.Load(Paths::Resolve("assets/input.json"));  // Chapter 64

 		VP_CORE_INFO("Engine initialized successfully");
...
 		Assets::Clear();

 		// Reset subsystems in reverse order of creation
+		m_WindowView.reset();
 		m_SceneRenderer.reset();
 		m_Renderer.reset();
 		m_UIManager.reset();
```

**`DrawScene()` no longer calculates and draws in one go.** It fills in the view, and hands it over. When the scene has no camera, `ActiveCamera` stays empty, and the renderer knows what to do.

**The size comes from the window in each frame.** It costs nothing to ask.

Add the new files to the engine:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/ForwardRenderPath.cpp
     src/VizEngine/Renderer/ForwardPlusRenderPath.cpp
     src/VizEngine/Renderer/DeferredRenderPath.cpp
+    src/VizEngine/Renderer/RenderView.cpp
     src/VizEngine/Renderer/SceneRenderer.cpp
     src/VizEngine/Renderer/LightManager.cpp
     src/VizEngine/Renderer/DebugDraw.cpp
...
     src/VizEngine/Renderer/ForwardRenderPath.h
     src/VizEngine/Renderer/ForwardPlusRenderPath.h
     src/VizEngine/Renderer/DeferredRenderPath.h
+    src/VizEngine/Renderer/RenderView.h
     src/VizEngine/Renderer/SceneRenderer.h
     src/VizEngine/Renderer/LightManager.h
     src/VizEngine/Renderer/DebugDraw.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 // Scene Renderer Architecture (Chapter 43)
 #include "VizEngine/Renderer/RenderPassData.h"
 #include "VizEngine/Renderer/RenderPath.h"
+#include "VizEngine/Renderer/RenderView.h"
 #include "VizEngine/Renderer/SceneRenderer.h"

 // Debug drawing (Chapter 61)
```

### The Sandbox

The panels of the Sandbox asked the renderer for many things that are now in the view. And the section **Comparison** goes.

**Delete these functions from `Sandbox/src/SandboxApp.cpp`:**

- `DrawComparison()`

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 		uiManager.SetNextWindowPlace(10.0f, 10.0f, 380.0f, 700.0f);
 		uiManager.StartWindow("Settings");
-		uiManager.Text("F1 stats, F2 compare, F3 debug views");
+		uiManager.Text("F1 stats, F3 debug views");
 		uiManager.SameLine();
 		if (uiManager.Button("Quit"))  // Escape lets go of the selected object instead (Chapter 64)
 			VizEngine::Engine::Get().Quit();
...
 		section("Systems", &Sandbox::DrawSystems);
 		section("Time", &Sandbox::DrawTime);
 		section("Input", &Sandbox::DrawInput);
-		section("Comparison", &Sandbox::DrawComparison);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
 		section("Assets", &Sandbox::DrawAssets);
 		section("Lighting", &Sandbox::DrawLighting);
...
 			VizEngine::Engine::Get().HasDebugContext() ? "yes" : "no");
 		uiManager.Separator();

-		const auto* timer = m_SceneRenderer->GetTimer();
-		const auto* compareTimer = m_SceneRenderer->GetCompareTimer();  // Null without a comparison
-
-		auto row = [&](const char* name, float time, float compareTime)
+		// What all views share, and what this one costs (Chapter 67)
+		const auto& shared = *m_SceneRenderer->GetTimer();
+		const auto& window = VizEngine::Engine::Get().GetWindowView();
+		auto row = [&](const char* name, float time)
 		{
-			if (compareTimer)
-				uiManager.Text("%-13s %8.3f %8.3f", name, time, compareTime);
-			else
-				uiManager.Text("%-13s %8.3f", name, time);
+			uiManager.Text("%-13s %8.3f", name, time);
 		};

-		if (compareTimer)
-			uiManager.Text("%-13s %8s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName(), m_SceneRenderer->GetComparePathName());
-		else
-			uiManager.Text("%-13s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName());
+		uiManager.Text("%-13s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName(window));

 		// The names that the engine gives to its passes, in the order of a frame
-		for (const char* name : { "Atmosphere", "Shadow", "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
+		for (const char* name : { "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
 			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping", "Debug lines" })
 		{
-			row(name, timer->GetMilliseconds(name), compareTimer ? compareTimer->GetMilliseconds(name) : 0.0f);
+			row(name, window.Timer.GetMilliseconds(name));
 		}
 		uiManager.Separator();
-		row("Total", timer->GetTotalMilliseconds(), compareTimer ? compareTimer->GetTotalMilliseconds() : 0.0f);
+		row("View", window.Timer.GetTotalMilliseconds());
+		for (const char* name : { "Atmosphere", "Shadow" })
+			row(name, shared.GetMilliseconds(name));
+		row("Total", shared.GetTotalMilliseconds() + window.Timer.GetTotalMilliseconds());
 		uiManager.Separator();

-		// The stages of the whole frame. A comparison counts both sides (Chapter 62)
+		// The stages of the whole frame. It counts all views (Chapter 62)
 		const auto& cpuTimer = VizEngine::Engine::Get().GetCPUTimer();
 		uiManager.Text("%-18s %8s", "CPU ms", "");
 		for (const char* name : { "Fixed steps", "Update", "Object culling", "Drawing", "Interface", "Waiting for screen" })
...
 		uiManager.Separator();

 		const size_t count = m_SceneRenderer->GetObjectCount();
-		uiManager.Text("Camera draws %zu of %zu objects", m_SceneRenderer->GetVisibleCount(), count);
+		uiManager.Text("Camera draws %zu of %zu objects", window.VisibleObjects.size(), count);
 		uiManager.Text("Sun draws %zu of %zu objects", m_SceneRenderer->GetShadowCasterCount(), count);
 	}

-	// The textures between the passes (Chapter 50). With a comparison they belong to side A
+	// The textures between the passes (Chapter 50). They belong to the view of the window (Chapter 67)
 	void DrawDebugViews(VizEngine::UIManager& uiManager)
 	{
 		auto show = [&](const char* label, const std::shared_ptr<VizEngine::Texture>& texture)
...
 			uiManager.EndSection();
 		};

+		const auto& window = VizEngine::Engine::Get().GetWindowView();
 		// Without a sun, the shadow map is the one of an earlier frame
 		if (m_SceneRenderer->GetLightManager()->HasDirectionalLight())
 			show("Shadow map", m_SceneRenderer->GetShadowPass()->GetShadowMap());
 		// Negative components show black. Deferred has its own normals, see below
 		if (m_SceneRenderer->GetRenderPathType() != VizEngine::RenderPathType::Deferred)
-			show("World normals", m_SceneRenderer->GetDepthPrepass()->GetNormalTexture());
+			show("World normals", window.Prepass.Normals);
 		if (m_SceneRenderer->GetEnableSSAO())
 			show("SSAO (red: open, black: occluded)", m_SceneRenderer->GetSSAO()->GetTexture());
 		if (m_SceneRenderer->GetEnableSSR() && m_SceneRenderer->IsUsingIBL())
 			show("SSR (what a mirror would show)", m_SceneRenderer->GetSSR()->GetTexture());

 		// Tiles, heatmap and G-buffer
-		m_SceneRenderer->OnImGuiDebug();
+		m_SceneRenderer->OnImGuiDebug(window);
 	}

 	void DrawSceneObjects(VizEngine::UIManager& uiManager)
...
 		if (uiManager.SliderFloat("Gamma", &gamma, 1.8f, 2.6f))
 			postProcess->SetGamma(gamma);

-		if (auto hdrFB = m_SceneRenderer->GetHDRFramebuffer())
+		if (auto hdrFB = VizEngine::Engine::Get().GetWindowView().HDRTarget)
 		{
 			uiManager.Text("HDR Buffer: %dx%d RGB16F", hdrFB->GetWidth(), hdrFB->GetHeight());
 			uiManager.Text("Memory: ~%.2f MB",
...
 		bool enable = m_SceneRenderer->GetEnableCulling();
 		if (uiManager.Checkbox("Enable Culling", &enable))
 			m_SceneRenderer->SetEnableCulling(enable);
-		bool freeze = m_SceneRenderer->GetFreezeCulling();
-		if (uiManager.Checkbox("Freeze the View (F7)", &freeze))
-			m_SceneRenderer->SetFreezeCulling(freeze);
-		bool boxes = m_SceneRenderer->GetShowObjectBoxes();
-		if (uiManager.Checkbox("Object Boxes", &boxes))
-			m_SceneRenderer->SetShowObjectBoxes(boxes);
+		auto& window = VizEngine::Engine::Get().GetWindowView();  // Chapter 67
+		uiManager.Checkbox("Freeze the View (F7)", &window.FreezeCulling);
+		uiManager.Checkbox("Object Boxes", &window.ShowObjectBoxes);

 		if (uiManager.SliderInt("Grid of Cubes", &m_GridCubeCount, 0, 10000))
 			UpdateGrid();
...
 		m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
 		m_SceneRenderer->SetOutlineColor(m_OutlineColor);
 		m_SceneRenderer->SetOutlineScale(m_OutlineScale);
-		m_SceneRenderer->SetSelectedObject(m_SelectedObject);
+		VizEngine::Engine::Get().GetWindowView().SelectedObject = m_SelectedObject;  // Chapter 67
 	}

 	// What used to be in OnEvent(). The keys are in assets/input.json (Chapter 64)
...
 		toggle("ShowOutlines", m_EnableOutlines);
 		toggle("ShowShapes", m_ShowAllShapes);

-		bool compare = m_SceneRenderer->GetEnableComparison();
-		toggle("Compare", compare);
-		m_SceneRenderer->SetEnableComparison(compare);
-
-		bool freeze = m_SceneRenderer->GetFreezeCulling();
-		toggle("FreezeCulling", freeze);
-		m_SceneRenderer->SetFreezeCulling(freeze);
+		toggle("FreezeCulling", engine.GetWindowView().FreezeCulling);

 		bool paused = engine.GetClock().IsPaused();
 		toggle("Pause", paused);
```

A checkbox can now write directly into `window.FreezeCulling`. Before, there was a getter, a copy and a setter.

The table of GPU times has a new order: first the passes of the view, then the work for the whole scene, and at the end the sum of both.

Build and start. The street looks as before, also after you change the path in **Quality** or pull at the window.


---

## Step 3: The Passes Move, One at a Time

Four passes still keep textures of the window inside. We repeat what we did with the prepass. The program works after each of them, so if something looks wrong, you know where to look.

### SSAO

**Update `VizEngine/src/VizEngine/Renderer/SSAOEffect.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/SSAOEffect.h
 // Chapter 48: Screen-space ambient occlusion from the depth and normals of the opaque objects.
+// Chapter 67: Draws into the textures of a view.

 #pragma once

...
 	class Shader;
 	class Texture;

+	/**
+	 * What each view has of its own (Chapter 67).
+	 */
+	struct VizEngine_API SSAOTargets
+	{
+		std::shared_ptr<Texture> Raw;
+		std::shared_ptr<Texture> Blurred;
+		std::shared_ptr<Framebuffer> RawFramebuffer;
+		std::shared_ptr<Framebuffer> BlurFramebuffer;
+		bool IsComplete = false;
+
+		// Makes the textures, if there are none of this size yet
+		void Resize(int width, int height);
+	};
+
 	/**
 	 * Estimates how much ambient light reaches each pixel.
 	 *
...
 		// Must match MAX_SAMPLES in ssao.shader
 		static constexpr int MaxSamples = 64;

-		SSAOEffect(int width, int height);
+		SSAOEffect();
 		~SSAOEffect() = default;

 		/**
+		 * @param targets Of the view (Chapter 67)
 		 * @param depth Finished depth of the opaque objects
 		 * @param normals World-space normals, alpha 0 for the background
-		 * @return One channel, 1 = open and 0 = occluded, or null on failure. Belongs to this object
+		 * @return One channel, 1 = open and 0 = occluded, or null on failure. Belongs to the view
 		 */
-		std::shared_ptr<Texture> Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
+		std::shared_ptr<Texture> Process(SSAOTargets& targets, const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
 			const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals);

-		void OnResize(int width, int height);
-
 		// Settings
 		void SetRadius(float radius) { m_Radius = glm::max(radius, 0.01f); }
 		void SetBias(float bias) { m_Bias = glm::max(bias, 0.0f); }
...
 		bool GetEnableBlur() const { return m_EnableBlur; }

 		/**
-		 * The texture Process() returned last (for debug views).
+		 * The texture Process() returned last for this view (for debug views).
 		 */
-		std::shared_ptr<Texture> GetTexture() const { return m_EnableBlur ? m_BlurTexture : m_RawTexture; }
+		std::shared_ptr<Texture> GetTexture(const SSAOTargets& targets) const { return m_EnableBlur ? targets.Blurred : targets.Raw; }

 		bool IsValid() const { return m_IsValid; }

 	private:
-		bool CreateFramebuffers(int width, int height);
-
 		/**
 		 * Compute the sample points and send them to the shader.
 		 */
...
 		std::shared_ptr<Shader> m_Shader;
 		std::shared_ptr<Shader> m_BlurShader;

-		std::shared_ptr<Framebuffer> m_RawFramebuffer;
-		std::shared_ptr<Framebuffer> m_BlurFramebuffer;
-		std::shared_ptr<Texture> m_RawTexture;
-		std::shared_ptr<Texture> m_BlurTexture;
-
 		float m_Radius = 1.0f;    // World units
 		float m_Bias = 0.02f;     // World units
 		float m_Power = 1.5f;     // Above 1 makes the occlusion stronger
```

**Update `VizEngine/src/VizEngine/Renderer/SSAOEffect.cpp`:**

```diff

 namespace VizEngine
 {
-	SSAOEffect::SSAOEffect(int width, int height)
+	SSAOEffect::SSAOEffect()
 	{
 		try
 		{
...

 		UploadSamples();

-		m_IsValid = CreateFramebuffers(width, height);
-		if (m_IsValid)
-			VP_CORE_INFO("SSAOEffect created: {}x{}, {} samples", width, height, m_SampleCount);
+		m_IsValid = true;
+		VP_CORE_INFO("SSAOEffect created: {} samples", m_SampleCount);
 	}

-	bool SSAOEffect::CreateFramebuffers(int width, int height)
+	void SSAOTargets::Resize(int width, int height)
 	{
+		if (Raw && Raw->GetWidth() == width && Raw->GetHeight() == height) return;
+
 		// One value between 0 and 1 per pixel, so 8 bits in one channel are enough
-		m_RawTexture = std::make_shared<Texture>(width, height, GL_R8, GL_RED, GL_UNSIGNED_BYTE);
-		m_BlurTexture = std::make_shared<Texture>(width, height, GL_R8, GL_RED, GL_UNSIGNED_BYTE);
+		Raw = std::make_shared<Texture>(width, height, GL_R8, GL_RED, GL_UNSIGNED_BYTE);
+		Blurred = std::make_shared<Texture>(width, height, GL_R8, GL_RED, GL_UNSIGNED_BYTE);

-		m_RawFramebuffer = std::make_shared<Framebuffer>(width, height);
-		m_RawFramebuffer->AttachColorTexture(m_RawTexture, 0);
-		m_BlurFramebuffer = std::make_shared<Framebuffer>(width, height);
-		m_BlurFramebuffer->AttachColorTexture(m_BlurTexture, 0);
-		m_RawTexture->SetName("SSAO raw");
-		m_RawFramebuffer->SetName("SSAO raw");
-		m_BlurTexture->SetName("SSAO blurred");
-		m_BlurFramebuffer->SetName("SSAO blurred");
+		RawFramebuffer = std::make_shared<Framebuffer>(width, height);
+		RawFramebuffer->AttachColorTexture(Raw, 0);
+		BlurFramebuffer = std::make_shared<Framebuffer>(width, height);
+		BlurFramebuffer->AttachColorTexture(Blurred, 0);
+		Raw->SetName("SSAO raw");
+		RawFramebuffer->SetName("SSAO raw");
+		Blurred->SetName("SSAO blurred");
+		BlurFramebuffer->SetName("SSAO blurred");

-		const bool complete = m_RawFramebuffer->IsComplete() && m_BlurFramebuffer->IsComplete();
-		m_BlurFramebuffer->Unbind();
+		IsComplete = RawFramebuffer->IsComplete() && BlurFramebuffer->IsComplete();
+		BlurFramebuffer->Unbind();

-		if (!complete)
+		if (!IsComplete)
 			VP_CORE_ERROR("SSAOEffect: Framebuffers not complete!");
-		return complete;
-	}
-
-	void SSAOEffect::OnResize(int width, int height)
-	{
-		if (!m_Shader || !m_BlurShader) return;
-		m_IsValid = CreateFramebuffers(width, height);
 	}

 	void SSAOEffect::SetSampleCount(int count)
...
 		}
 	}

-	std::shared_ptr<Texture> SSAOEffect::Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
+	std::shared_ptr<Texture> SSAOEffect::Process(SSAOTargets& targets, const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
 		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
 	{
 		if (!m_IsValid || !depth || !normals) return nullptr;
+		targets.Resize(depth->GetWidth(), depth->GetHeight());
+		if (!targets.IsComplete) return nullptr;

 		const glm::mat4 projection = camera.GetProjectionMatrix();
 		const glm::mat4 inverseProjection = glm::inverse(projection);
...
 		depth->Bind(TextureSlots::Custom0);

 		// Pass 1: occlusion, with a different rotation in each pixel of a 4x4 block
-		m_RawFramebuffer->Bind();
+		targets.RawFramebuffer->Bind();
 		m_Shader->Bind();
 		m_Shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
 		m_Shader->SetMatrix4fv("u_Projection", projection);
...
 		// Pass 2: average each 4x4 block, but only over pixels of the same surface
 		if (m_EnableBlur)
 		{
-			m_BlurFramebuffer->Bind();
+			targets.BlurFramebuffer->Bind();
 			m_BlurShader->Bind();
 			m_BlurShader->SetMatrix4fv("u_View", camera.GetViewMatrix());
 			m_BlurShader->SetMatrix4fv("u_InvProjection", inverseProjection);
 			m_BlurShader->SetFloat("u_MaxDistance", 0.2f * m_Radius);
-			m_RawTexture->Bind(TextureSlots::Albedo);
+			targets.Raw->Bind(TextureSlots::Albedo);
 			quad.Render();
-			m_RawTexture->Unbind();
+			targets.Raw->Unbind();
 		}

 		// Both are attachments of other passes
...
 			glBindTexture(GL_TEXTURE_2D, 0);
 		}

-		m_RawFramebuffer->Unbind();
+		targets.RawFramebuffer->Unbind();
 		renderer.EnableDepthTest();
-		return GetTexture();
+		return GetTexture(targets);
 	}
 }
```

`Process()` calls `Resize()` with the size of the depth texture. So SSAO gets its textures the first time that it runs. A program that never switches it on does not pay for them any more. Before, the memory was gone from the start.

The render paths call SSAO, so they have to know the view:

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // Chapter 50: A timer, so that the paths can measure their passes.
 // Chapter 62: The list of the objects in the view.
 // Chapter 65: The switch for normal maps.
+// Chapter 67: The view, where the passes find the textures that they draw into.

 #pragma once

...
 	class SSAOEffect;
 	class SSREffect;
 	class GPUTimer;
+	struct RenderView;

 	/**
 	 * Output from the shadow mapping pass.
...
 		Camera* CameraPtr = nullptr;
 		Renderer* RendererPtr = nullptr;

+		// What belongs to this picture (Chapter 67)
+		RenderView* View = nullptr;
+
 		// The objects in the view of the camera, all with a mesh. Without the instanced ones (Chapter 62)
 		const std::vector<entt::entity>* VisibleObjects = nullptr;

```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff

 #include "ForwardRenderPath.h"
 #include "LightManager.h"
+#include "RenderView.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
 #include "VizEngine/OpenGL/Commons.h"
...
 		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
 	{
 		m_AmbientOcclusion = nullptr;
-		if (!data.SSAO || !data.Quad || !depth || !normals) return;
+		if (!data.View || !data.SSAO || !data.Quad || !depth || !normals) return;

 		GPUTimer::Scope scope(data.Timer, "SSAO");
-		m_AmbientOcclusion = data.SSAO->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
+		m_AmbientOcclusion = data.SSAO->Process(data.View->SSAO, *data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
 	}

 	void ForwardRenderPath::ComputeReflections(const RenderPassData& data,
```

Put the part into the view, and use it:

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "VizEngine/OpenGL/GPUTimer.h"
 #include "DepthNormalPrepass.h"
 #include "RenderPassData.h"
+#include "SSAOEffect.h"
 #include <entt/entity/entity.hpp>
 #include <memory>
 #include <optional>
...

 		// Written again in each frame. Each pass makes its own when it needs them
 		PrepassTargets Prepass;
+		SSAOTargets SSAO;

 		// Must survive until the next frame
 		glm::mat4 CullingView = glm::mat4(1.0f);      // View and projection of the camera. Frozen, it stays
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		m_DepthPrepass = std::make_unique<DepthNormalPrepass>();

 		// Create ambient occlusion (Chapter 48)
-		m_SSAO = std::make_unique<SSAOEffect>(width, height);
+		m_SSAO = std::make_unique<SSAOEffect>();

 		// Create screen-space reflections (Chapter 49)
 		m_SSR = std::make_unique<SSREffect>(width, height);
...
 			passData.ScenePtr = &scene;
 			passData.CameraPtr = &camera;
 			passData.RendererPtr = &renderer;
+			passData.View = &view;
 			passData.VisibleObjects = &view.VisibleObjects;
 			passData.Shadow = shadowData;
 			passData.Prepass = prepassOutput.Valid ? &prepassOutput : nullptr;
...
 		m_Width = width;
 		m_Height = height;

-		// Resize ambient occlusion (Chapter 48)
-		if (m_SSAO)
-			m_SSAO->OnResize(width, height);
-
 		// Resize screen-space reflections (Chapter 49)
 		if (m_SSR)
 			m_SSR->OnResize(width, height);
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		if (m_SceneRenderer->GetRenderPathType() != VizEngine::RenderPathType::Deferred)
 			show("World normals", window.Prepass.Normals);
 		if (m_SceneRenderer->GetEnableSSAO())
-			show("SSAO (red: open, black: occluded)", m_SceneRenderer->GetSSAO()->GetTexture());
+			show("SSAO (red: open, black: occluded)", m_SceneRenderer->GetSSAO()->GetTexture(window.SSAO));
 		if (m_SceneRenderer->GetEnableSSR() && m_SceneRenderer->IsUsingIBL())
 			show("SSR (what a mirror would show)", m_SceneRenderer->GetSSR()->GetTexture());

```

Three lines less in `OnResize()`. Build and look.

### Reflections

`SSREffect` has shaders, a target *and* a history. Here you see all four kinds from our table next to each other, so it gets two structs:

**Update `VizEngine/src/VizEngine/Renderer/SSREffect.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/SSREffect.h
 // Chapter 49: Screen-space reflections from the depth, the normals and the color of the last frame.
+// Chapter 67: Draws into the textures of a view, which also keeps the last frame.

 #pragma once

...
 	class Shader;
 	class Texture;

+	/**
+	 * What each view has of its own (Chapter 67). Written again in each frame.
+	 */
+	struct VizEngine_API SSRTargets
+	{
+		std::shared_ptr<Texture> Reflections;
+		std::shared_ptr<Framebuffer> Target;
+		bool IsComplete = false;
+
+		// Makes the texture, if there is none of this size yet
+		void Resize(int width, int height);
+	};
+
+	/**
+	 * What a view remembers from one frame to the next (Chapter 67).
+	 */
+	struct SSRHistory
+	{
+		std::shared_ptr<Texture> Color;
+		glm::mat4 ViewProjection = glm::mat4(1.0f);
+		bool IsValid = false;  // False: forget the picture, or the next one would reflect an old one
+	};
+
 	/**
 	 * Finds what each pixel would reflect if it were a mirror.
 	 *
 	 * The result replaces the reflection of the environment map in the lighting shaders, so it must
-	 * be ready before the lighting starts. The color of this frame does not exist then, so the
-	 * effect keeps a copy of the last one. That copy belongs to one camera: use one object per view.
+	 * be ready before the lighting starts. The color of this frame does not exist then, so
+	 * we need a copy of the last one. It belongs to one camera, so each view has its own.
 	 */
 	class VizEngine_API SSREffect
 	{
 	public:
-		SSREffect(int width, int height);
+		SSREffect();
 		~SSREffect() = default;

 		/**
 		 * @param depth Finished depth of the opaque objects
 		 * @param normals World-space normals, alpha 0 for the background
 		 * @return Color times confidence, and the confidence in alpha. The mipmaps hold blurred versions.
-		 *         Null without a last frame or on failure. Belongs to this object
+		 *         Null without a last frame or on failure. Belongs to the view
 		 */
-		std::shared_ptr<Texture> Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
+		std::shared_ptr<Texture> Process(SSRTargets& targets, const SSRHistory& last, const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
 			const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals);

 		/**
 		 * Keep the lit scene for the next frame.
-		 * @param color GL_RGB16F, with the size of this effect
+		 * @param color GL_RGB16F
 		 */
-		void StoreFrame(const Texture& color, const Camera& camera);
-
-		/**
-		 * Call this when a frame was not stored, or the next one would reflect an old picture.
-		 */
-		void ForgetFrame() { m_HasLastFrame = false; }
-
-		void OnResize(int width, int height);
+		void StoreFrame(SSRHistory& last, const Texture& color, const Camera& camera);

 		// Settings
 		void SetStepCount(int count) { m_StepCount = glm::clamp(count, 1, 256); }
...
 		float GetMaxDistance() const { return m_MaxDistance; }
 		float GetThickness() const { return m_Thickness; }

-		/**
-		 * The texture Process() returned last (for debug views).
-		 */
-		std::shared_ptr<Texture> GetTexture() const { return m_Texture; }
-
 		bool IsValid() const { return m_IsValid; }

 	private:
-		bool CreateFramebuffer(int width, int height);
-
 		std::shared_ptr<Shader> m_Shader;
-		std::shared_ptr<Framebuffer> m_Framebuffer;
-		std::shared_ptr<Texture> m_Texture;
-
-		// The last frame
-		std::shared_ptr<Texture> m_LastColor;
-		glm::mat4 m_LastViewProjection = glm::mat4(1.0f);
-		bool m_HasLastFrame = false;

 		int m_StepCount = 64;
 		float m_MaxDistance = 15.0f;  // World units
```

The old comment had already said it: "That copy belongs to one camera: use one object per view." That was the best that we could do in **Chapter 49**. Now the copy is where the camera is.

**Update `VizEngine/src/VizEngine/Renderer/SSREffect.cpp`:**

```diff

 namespace VizEngine
 {
-	SSREffect::SSREffect(int width, int height)
+	SSREffect::SSREffect()
 	{
 		try
 		{
...
 			return;
 		}

-		m_IsValid = CreateFramebuffer(width, height);
-		if (m_IsValid)
-			VP_CORE_INFO("SSREffect created: {}x{}, {} steps", width, height, m_StepCount);
+		m_IsValid = true;
+		VP_CORE_INFO("SSREffect created: {} steps", m_StepCount);
 	}

-	bool SSREffect::CreateFramebuffer(int width, int height)
+	void SSRTargets::Resize(int width, int height)
 	{
+		if (Reflections && Reflections->GetWidth() == width && Reflections->GetHeight() == height) return;
+
 		// Process() fills the mipmaps, and the lighting reads a smaller one for a rougher surface
-		m_Texture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
-		m_Texture->SetFilter(GL_LINEAR_MIPMAP_LINEAR, GL_LINEAR);
+		Reflections = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
+		Reflections->SetFilter(GL_LINEAR_MIPMAP_LINEAR, GL_LINEAR);

-		m_Framebuffer = std::make_shared<Framebuffer>(width, height);
-		m_Framebuffer->AttachColorTexture(m_Texture, 0);
+		Target = std::make_shared<Framebuffer>(width, height);
+		Target->AttachColorTexture(Reflections, 0);

-		// Same format as the HDR color, StoreFrame() copies it bit by bit
-		m_LastColor = std::make_shared<Texture>(width, height, GL_RGB16F, GL_RGB, GL_FLOAT);
-		m_HasLastFrame = false;
+		Reflections->SetName("SSR");
+		Target->SetName("SSR");

-		m_Texture->SetName("SSR");
-		m_Framebuffer->SetName("SSR");
-		m_LastColor->SetName("SSR last frame");
+		IsComplete = Target->IsComplete();
+		Target->Unbind();

-		const bool complete = m_Framebuffer->IsComplete();
-		m_Framebuffer->Unbind();
-
-		if (!complete)
+		if (!IsComplete)
 			VP_CORE_ERROR("SSREffect: Framebuffer not complete!");
-		return complete;
 	}

-	void SSREffect::OnResize(int width, int height)
-	{
-		if (!m_Shader) return;
-		m_IsValid = CreateFramebuffer(width, height);
-	}
-
-	std::shared_ptr<Texture> SSREffect::Process(const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
+	std::shared_ptr<Texture> SSREffect::Process(SSRTargets& targets, const SSRHistory& last, const Camera& camera, Renderer& renderer, FullscreenQuad& quad,
 		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
 	{
-		if (!m_IsValid || !m_HasLastFrame || !depth || !normals) return nullptr;
+		if (!m_IsValid || !last.IsValid || !depth || !normals) return nullptr;
+		targets.Resize(depth->GetWidth(), depth->GetHeight());
+		if (!targets.IsComplete) return nullptr;

 		const glm::mat4 view = camera.GetViewMatrix();
 		const glm::mat4 projection = camera.GetProjectionMatrix();

 		renderer.DisableDepthTest();
-		m_LastColor->Bind(TextureSlots::Albedo);
+		last.Color->Bind(TextureSlots::Albedo);
 		normals->Bind(TextureSlots::Normal);
 		depth->Bind(TextureSlots::Custom0);

-		m_Framebuffer->Bind();
+		targets.Target->Bind();
 		m_Shader->Bind();
 		m_Shader->SetMatrix4fv("u_View", view);
 		m_Shader->SetMatrix4fv("u_Projection", projection);
 		m_Shader->SetMatrix4fv("u_InvProjection", glm::inverse(projection));
-		m_Shader->SetMatrix4fv("u_ViewToLastClip", m_LastViewProjection * glm::inverse(view));
+		m_Shader->SetMatrix4fv("u_ViewToLastClip", last.ViewProjection * glm::inverse(view));
 		m_Shader->SetInt("u_StepCount", m_StepCount);
 		m_Shader->SetFloat("u_MaxDistance", m_MaxDistance);
 		m_Shader->SetFloat("u_Thickness", m_Thickness);
 		quad.Render();
-		m_Framebuffer->Unbind();
+		targets.Target->Unbind();

-		glGenerateTextureMipmap(m_Texture->GetID());
+		glGenerateTextureMipmap(targets.Reflections->GetID());

 		// Depth and normals are attachments of other passes
 		for (int slot : { TextureSlots::Albedo, TextureSlots::Normal, TextureSlots::Custom0 })
...
 		}

 		renderer.EnableDepthTest();
-		return m_Texture;
+		return targets.Reflections;
 	}

-	void SSREffect::StoreFrame(const Texture& color, const Camera& camera)
+	void SSREffect::StoreFrame(SSRHistory& last, const Texture& color, const Camera& camera)
 	{
 		if (!m_IsValid) return;

+		// Same format as the HDR color, because we copy it bit by bit
+		const int width = color.GetWidth();
+		const int height = color.GetHeight();
+		if (!last.Color || last.Color->GetWidth() != width || last.Color->GetHeight() != height)
+		{
+			last.Color = std::make_shared<Texture>(width, height, GL_RGB16F, GL_RGB, GL_FLOAT);
+			last.Color->SetName("SSR last frame");
+		}
+
 		glCopyImageSubData(color.GetID(), GL_TEXTURE_2D, 0, 0, 0, 0,
-			m_LastColor->GetID(), GL_TEXTURE_2D, 0, 0, 0, 0,
-			m_LastColor->GetWidth(), m_LastColor->GetHeight(), 1);
-		m_LastViewProjection = camera.GetViewProjectionMatrix();
-		m_HasLastFrame = true;
+			last.Color->GetID(), GL_TEXTURE_2D, 0, 0, 0, 0,
+			width, height, 1);
+		last.ViewProjection = camera.GetViewProjectionMatrix();
+		last.IsValid = true;
 	}
 }
```

**`StoreFrame()` makes the texture for the last frame**, because it is the one that writes to it. After a resize, `Process()` can still read the old picture, although it has another size. This is allowed: the shader does not ask for a pixel, but for a place between 0 and 1. So the reflections do not vanish for one frame while you pull at the window.

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 		const std::shared_ptr<Texture>& depth, const std::shared_ptr<Texture>& normals)
 	{
 		m_Reflections = nullptr;
-		if (!data.SSR || !data.Quad || !depth || !normals) return;
+		if (!data.View || !data.SSR || !data.Quad || !depth || !normals) return;

 		GPUTimer::Scope scope(data.Timer, "SSR");
-		m_Reflections = data.SSR->Process(*data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
+		m_Reflections = data.SSR->Process(data.View->SSR, data.View->LastFrame, *data.CameraPtr, *data.RendererPtr, *data.Quad, depth, normals);
 	}

 	void ForwardRenderPath::UploadAmbientOcclusion(Shader& shader)
```

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "DepthNormalPrepass.h"
 #include "RenderPassData.h"
 #include "SSAOEffect.h"
+#include "SSREffect.h"
 #include <entt/entity/entity.hpp>
 #include <memory>
 #include <optional>
...
 		// Boxes of all objects: green in the list of the camera, red outside of it (Chapter 62)
 		bool ShowObjectBoxes = false;

+		/**
+		 * Call it when the picture jumps to something else. Otherwise the next one reflects the old one (Chapter 65).
+		 */
+		void ForgetLastFrame() { LastFrame.IsValid = false; }
+
 		// =====================================================================
 		// What the renderer keeps here
 		// =====================================================================
...
 		// Written again in each frame. Each pass makes its own when it needs them
 		PrepassTargets Prepass;
 		SSAOTargets SSAO;
+		SSRTargets SSR;

 		// Must survive until the next frame
+		SSRHistory LastFrame;
 		glm::mat4 CullingView = glm::mat4(1.0f);      // View and projection of the camera. Frozen, it stays
 		GPUTimer Timer;

```

`ForgetLastFrame()` was a function of the renderer. Now you say it to the view that jumps, and all the others keep their reflections.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 		void SetEnableNormalMaps(bool enable) { m_EnableNormalMaps = enable; }
 		bool GetEnableNormalMaps() const { return m_EnableNormalMaps; }

-		// Call it when the picture jumps to something else. Otherwise the next one reflects the old one (Chapter 65)
-		void ForgetLastFrame();
-
 		// In the last frame. The switch alone is not enough, the scene also needs a sky (Chapter 58b)
 		bool IsUsingIBL() const { return m_IsUsingIBL; }

```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		m_SSAO = std::make_unique<SSAOEffect>();

 		// Create screen-space reflections (Chapter 49)
-		m_SSR = std::make_unique<SSREffect>(width, height);
+		m_SSR = std::make_unique<SSREffect>();

 		// Create post-processing pipeline
 		m_PostProcess = std::make_unique<PostProcessPipeline>(width, height);
...
 	SceneRenderer::SceneRenderer(SceneRenderer&&) noexcept = default;
 	SceneRenderer& SceneRenderer::operator=(SceneRenderer&&) noexcept = default;

-	void SceneRenderer::ForgetLastFrame()
-	{
-		m_SSR->ForgetFrame();
-	}
-
 	void SceneRenderer::Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer)
 	{
 		// Without a camera or an area there is no picture in this frame. The last one is too old then (Chapter 67)
...
 			if (m_PBRMaterial && view->ActiveCamera && view->Prepare())
 				pictures.push_back(view);
 			else
-				ForgetLastFrame();
+				view->ForgetLastFrame();
 		}
 		if (pictures.empty()) return;

...
 		if (useSSR && pathReady)
 		{
 			GPUTimer::Scope scope(&view.Timer, "SSR");
-			m_SSR->StoreFrame(*view.HDRColor, camera);
+			m_SSR->StoreFrame(view.LastFrame, *view.HDRColor, camera);
 		}
 		else
 		{
-			ForgetLastFrame();
+			view.ForgetLastFrame();
 		}

 		// =====================================================================
...
 		m_Width = width;
 		m_Height = height;

-		// Resize screen-space reflections (Chapter 49)
-		if (m_SSR)
-			m_SSR->OnResize(width, height);
-
 		// Resize render paths
 		for (auto& path : m_Paths)
 		{
```

The engine forgets at two moments: when a scene was loaded, and when the code of the game was replaced (**Chapter 66e**).

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 		// Draws the active scene (Chapter 65b). False without a camera
 		bool DrawScene();

+		// What the views remember belongs to a scene that is gone (Chapter 67)
+		void ForgetLastFrames();
+
 		// A new renderer at the same address, because somebody can have a pointer to it (Chapter 66e)
 		void RenewSceneRenderer();

```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		DebugDraw::BeginStep();
 		DebugDraw::EndSteps();

-		if (m_SceneRenderer)
-			m_SceneRenderer->ForgetLastFrame();  // Chapter 65b
+		ForgetLastFrames();  // Chapter 67

 		ShowMissingPrefabs(m_SceneRuntime.GetScene());
 		m_App->OnSceneLoaded(m_SceneRuntime.GetScene());
...
 		return *m_WindowView;
 	}

+	void Engine::ForgetLastFrames()
+	{
+		m_WindowView->ForgetLastFrame();
+		m_WindowView->SelectedObject = entt::null;
+	}
+
 	void Engine::RenewSceneRenderer()
 	{
+		ForgetLastFrames();  // They show the old game (Chapter 67)
 		if (!m_SceneRenderer) return;

 		// Only mistakes: more than 50 lines on textures and framebuffers would hide what happens to the game
```

The selection goes too. `entt::entity` is only a number, and in the new scene the same number can be another object.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		if (m_SceneRenderer->GetEnableSSAO())
 			show("SSAO (red: open, black: occluded)", m_SceneRenderer->GetSSAO()->GetTexture(window.SSAO));
 		if (m_SceneRenderer->GetEnableSSR() && m_SceneRenderer->IsUsingIBL())
-			show("SSR (what a mirror would show)", m_SceneRenderer->GetSSR()->GetTexture());
+			show("SSR (what a mirror would show)", window.SSR.Reflections);

 		// Tiles, heatmap and G-buffer
 		m_SceneRenderer->OnImGuiDebug(window);
```

### Bloom and post-processing

**Update `VizEngine/src/VizEngine/Renderer/Bloom.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/Bloom.h
+// Chapter 67: Draws into the textures of a view.

 #pragma once

...
     class Texture;
     class FullscreenQuad;

+    /**
+     * What each view has of its own (Chapter 67).
+     */
+    struct VizEngine_API BloomTargets
+    {
+        std::shared_ptr<Texture> Extract;
+        std::shared_ptr<Texture> Blur1;  // Ping-pong buffer 1
+        std::shared_ptr<Texture> Blur2;  // Ping-pong buffer 2
+        std::shared_ptr<Framebuffer> ExtractFB;
+        std::shared_ptr<Framebuffer> BlurFB1;
+        std::shared_ptr<Framebuffer> BlurFB2;
+        bool IsComplete = false;
+
+        // Makes the textures, if there are none of this size yet
+        void Resize(int width, int height);
+    };
+
     /**
      * Bloom post-processing effect.
      * Extracts bright regions, applies Gaussian blur, returns bloom texture.
...
     class VizEngine_API Bloom
     {
     public:
-        /**
-         * Create bloom processor.
-         * @param width Bloom buffer width (typically half of scene resolution)
-         * @param height Bloom buffer height
-         */
-        Bloom(int width, int height);
+        Bloom();
         ~Bloom() = default;

         /**
          * Process HDR texture to generate bloom.
+         * @param targets Of the view (Chapter 67)
          * @param hdrTexture Input HDR framebuffer color attachment
-         * @return Bloom texture (same resolution as bloom buffers)
+         * @return Bloom texture with half the size of the input, or null on failure
          */
-        std::shared_ptr<Texture> Process(std::shared_ptr<Texture> hdrTexture);
+        std::shared_ptr<Texture> Process(BloomTargets& targets, std::shared_ptr<Texture> hdrTexture);

         // Settings
         void SetThreshold(float threshold) { m_Threshold = threshold; }
...
         bool IsValid() const { return m_IsValid; }

     private:
-        // Framebuffers for multi-pass rendering
-        std::shared_ptr<Framebuffer> m_ExtractFB;
-        std::shared_ptr<Framebuffer> m_BlurFB1;  // Ping-pong buffer 1
-        std::shared_ptr<Framebuffer> m_BlurFB2;  // Ping-pong buffer 2
-
-        // Textures (attached to framebuffers)
-        std::shared_ptr<Texture> m_ExtractTexture;
-        std::shared_ptr<Texture> m_BlurTexture1;
-        std::shared_ptr<Texture> m_BlurTexture2;
-
         // Shaders
         std::shared_ptr<Shader> m_ExtractShader;
         std::shared_ptr<Shader> m_BlurShader;
...
         float m_Knee = 0.1f;         // Soft threshold range
         int m_BlurPasses = 5;        // Number of blur iterations (more = softer)

-        int m_Width, m_Height;
-
         // Validation flag
         bool m_IsValid = false;
     };
```

**Update `VizEngine/src/VizEngine/Renderer/Bloom.cpp`:**

```diff
 #include "VizEngine/Log.h"

 #include <glad/glad.h>
+#include <algorithm>
 #include <exception>

 namespace VizEngine
 {
-    Bloom::Bloom(int width, int height)
-        : m_Width(width), m_Height(height)
+    Bloom::Bloom()
     {
-        // ====================================================================
-        // Create Textures (RGB16F for HDR bloom)
-        // ====================================================================
-        m_ExtractTexture = std::make_shared<Texture>(
-            width, height, GL_RGB16F, GL_RGB, GL_FLOAT
-        );
-        m_BlurTexture1 = std::make_shared<Texture>(
-            width, height, GL_RGB16F, GL_RGB, GL_FLOAT
-        );
-        m_BlurTexture2 = std::make_shared<Texture>(
-            width, height, GL_RGB16F, GL_RGB, GL_FLOAT
-        );
-
-        // ====================================================================
-        // Create Framebuffers
-        // ====================================================================
-        m_ExtractFB = std::make_shared<Framebuffer>(width, height);
-        m_ExtractFB->AttachColorTexture(m_ExtractTexture, 0);
-        
-        m_BlurFB1 = std::make_shared<Framebuffer>(width, height);
-        m_BlurFB1->AttachColorTexture(m_BlurTexture1, 0);
-        
-        m_BlurFB2 = std::make_shared<Framebuffer>(width, height);
-        m_BlurFB2->AttachColorTexture(m_BlurTexture2, 0);
-        m_ExtractTexture->SetName("Bloom extract");
-        m_ExtractFB->SetName("Bloom extract");
-        m_BlurTexture1->SetName("Bloom blur 1");
-        m_BlurFB1->SetName("Bloom blur 1");
-        m_BlurTexture2->SetName("Bloom blur 2");
-        m_BlurFB2->SetName("Bloom blur 2");
-
-        // Verify framebuffers are complete
-        if (!m_ExtractFB->IsComplete() || !m_BlurFB1->IsComplete() || !m_BlurFB2->IsComplete())
-        {
-            VP_CORE_ERROR("Bloom: Framebuffers not complete!");
-            m_IsValid = false;
-            return;
-        }
-
         // ====================================================================
         // Load Shaders (the Shader constructor throws on failure)
         // ====================================================================
...
         // All validations passed - mark as valid
         m_IsValid = true;

-        VP_CORE_INFO("Bloom created: {}x{}, {} blur passes", width, height, m_BlurPasses);
+        VP_CORE_INFO("Bloom created: {} blur passes", m_BlurPasses);
     }

-    std::shared_ptr<Texture> Bloom::Process(std::shared_ptr<Texture> hdrTexture)
+    void BloomTargets::Resize(int width, int height)
+    {
+        if (Extract && Extract->GetWidth() == width && Extract->GetHeight() == height) return;
+
+        // ====================================================================
+        // Create Textures (RGB16F for HDR bloom)
+        // ====================================================================
+        Extract = std::make_shared<Texture>(
+            width, height, GL_RGB16F, GL_RGB, GL_FLOAT
+        );
+        Blur1 = std::make_shared<Texture>(
+            width, height, GL_RGB16F, GL_RGB, GL_FLOAT
+        );
+        Blur2 = std::make_shared<Texture>(
+            width, height, GL_RGB16F, GL_RGB, GL_FLOAT
+        );
+
+        // ====================================================================
+        // Create Framebuffers
+        // ====================================================================
+        ExtractFB = std::make_shared<Framebuffer>(width, height);
+        ExtractFB->AttachColorTexture(Extract, 0);
+        
+        BlurFB1 = std::make_shared<Framebuffer>(width, height);
+        BlurFB1->AttachColorTexture(Blur1, 0);
+        
+        BlurFB2 = std::make_shared<Framebuffer>(width, height);
+        BlurFB2->AttachColorTexture(Blur2, 0);
+        Extract->SetName("Bloom extract");
+        ExtractFB->SetName("Bloom extract");
+        Blur1->SetName("Bloom blur 1");
+        BlurFB1->SetName("Bloom blur 1");
+        Blur2->SetName("Bloom blur 2");
+        BlurFB2->SetName("Bloom blur 2");
+
+        // Verify framebuffers are complete
+        IsComplete = ExtractFB->IsComplete() && BlurFB1->IsComplete() && BlurFB2->IsComplete();
+        if (!IsComplete)
+            VP_CORE_ERROR("Bloom: Framebuffers not complete!");
+    }
+
+    std::shared_ptr<Texture> Bloom::Process(BloomTargets& targets, std::shared_ptr<Texture> hdrTexture)
     {
         // Early return if shaders failed to load
         if (!m_IsValid)
...

         VP_CORE_ASSERT(hdrTexture, "Bloom needs a picture");

+        // Half resolution, clamped to at least 1
+        targets.Resize(std::max(hdrTexture->GetWidth() / 2, 1), std::max(hdrTexture->GetHeight() / 2, 1));
+        if (!targets.IsComplete) return nullptr;
+
         // ====================================================================
         // Save and disable depth test (post-processing operates in 2D)
         // ====================================================================
...
         // ====================================================================
         // Pass 1: Extract Bright Regions
         // ====================================================================
-        m_ExtractFB->Bind();
+        targets.ExtractFB->Bind();
         glClear(GL_COLOR_BUFFER_BIT);

         m_ExtractShader->Bind();
...
         hdrTexture->Bind(0);
         m_Quad->Render();

-        m_ExtractFB->Unbind();
+        targets.ExtractFB->Unbind();

         // ====================================================================
         // Pass 2: Blur (Ping-Pong between two framebuffers)
         // ====================================================================
         m_BlurShader->Bind();
-        m_BlurShader->SetVec2("u_TextureSize", glm::vec2(m_Width, m_Height));
+        m_BlurShader->SetVec2("u_TextureSize", glm::vec2(targets.Extract->GetWidth(), targets.Extract->GetHeight()));

-        std::shared_ptr<Texture> sourceTexture = m_ExtractTexture;
+        std::shared_ptr<Texture> sourceTexture = targets.Extract;

         for (int i = 0; i < m_BlurPasses; ++i)
         {
             // Ping-pong between buffer pairs to avoid read/write conflicts:
             // - If source is Blur1, write horizontal to Blur2, vertical to Blur1
             // - Otherwise (Extract or Blur2), write horizontal to Blur1, vertical to Blur2
-            bool sourceIsBlur1 = (sourceTexture == m_BlurTexture1);
+            bool sourceIsBlur1 = (sourceTexture == targets.Blur1);

-            std::shared_ptr<Framebuffer> intermediateFB = sourceIsBlur1 ? m_BlurFB2 : m_BlurFB1;
-            std::shared_ptr<Texture> intermediateTex = sourceIsBlur1 ? m_BlurTexture2 : m_BlurTexture1;
-            std::shared_ptr<Framebuffer> finalFB = sourceIsBlur1 ? m_BlurFB1 : m_BlurFB2;
-            std::shared_ptr<Texture> finalTex = sourceIsBlur1 ? m_BlurTexture1 : m_BlurTexture2;
+            std::shared_ptr<Framebuffer> intermediateFB = sourceIsBlur1 ? targets.BlurFB2 : targets.BlurFB1;
+            std::shared_ptr<Texture> intermediateTex = sourceIsBlur1 ? targets.Blur2 : targets.Blur1;
+            std::shared_ptr<Framebuffer> finalFB = sourceIsBlur1 ? targets.BlurFB1 : targets.BlurFB2;
+            std::shared_ptr<Texture> finalTex = sourceIsBlur1 ? targets.Blur1 : targets.Blur2;

             // Horizontal pass: read from sourceTexture, write to intermediateFB
             intermediateFB->Bind();
```

`PostProcessPipeline` never had a texture of its own. It only knew the size to pass it on to the bloom. In exchange for this size, it now gets the targets for the bloom. The part of the window that a side could draw into, `ScreenRegion`, has no user any more.

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.h`:**

```diff
 // Chapter 43: Composes Bloom + Tone Mapping + Color Grading (extracted from SandboxApp).
 // Chapter 50: Can write to a part of the window only, and measures its passes.
 // Chapter 58b: The look comes from the scene. Only what belongs to the user or the program stays here.
+// Chapter 67: Writes to the window or to a texture. The part of the window from Chapter 50 is gone.

 #pragma once

...
 	class Texture3D;
 	class Shader;
 	class Bloom;
+	struct BloomTargets;
 	class FullscreenQuad;
 	class Renderer;
 	class GPUTimer;
 	struct PostProcessing;

-	/**
-	 * A part of the window, from its bottom to its top (Chapter 50).
-	 */
-	struct ScreenRegion
-	{
-		int X = 0;
-		int Width = 0;
-	};
-
 	/**
 	 * Post-processing pipeline: Bloom -> Tone Mapping -> Color Grading.
 	 * Reads an HDR color texture and renders the final LDR result to the screen.
...
 	class VizEngine_API PostProcessPipeline
 	{
 	public:
-		PostProcessPipeline(int width, int height);
+		PostProcessPipeline();
 		~PostProcessPipeline();

 		/**
...
 		 * @param hdrColorTexture The HDR scene color texture
 		 * @param look Exposure, bloom and colors, from the scene (Chapter 58b)
 		 * @param renderer The renderer for state management
-		 * @param windowWidth Window width for viewport
-		 * @param windowHeight Window height for viewport
-		 * @param region The part of the window to write, or null for all of it (Chapter 50)
+		 * @param bloomTargets Of the view (Chapter 67)
 		 * @param timer Measures bloom and tone mapping, may be null (Chapter 50)
 		 */
 		void Process(std::shared_ptr<Texture> hdrColorTexture, const PostProcessing& look, Renderer& renderer,
-		             int windowWidth, int windowHeight,
-		             const ScreenRegion* region = nullptr, GPUTimer* timer = nullptr);
-
-		/**
-		 * Recreate internal resources on resize.
-		 */
-		void OnResize(int width, int height);
+		             BloomTargets& bloomTargets, GPUTimer* timer = nullptr);

 		bool IsValid() const { return m_IsValid; }

...
 		bool m_EnableBloom = true;
 		float m_Gamma = 2.2f;

-		int m_Width, m_Height;
 		bool m_IsValid = false;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.cpp`:**

```diff
 {
 	PostProcessPipeline::~PostProcessPipeline() = default;

-	PostProcessPipeline::PostProcessPipeline(int width, int height)
-		: m_Width(width), m_Height(height)
+	PostProcessPipeline::PostProcessPipeline()
 	{
-		// Create Bloom processor (half resolution, clamped to at least 1)
-		int bloomWidth = std::max(width / 2, 1);
-		int bloomHeight = std::max(height / 2, 1);
-		m_Bloom = std::make_unique<Bloom>(bloomWidth, bloomHeight);
+		// Create Bloom processor
+		m_Bloom = std::make_unique<Bloom>();

 		if (!m_Bloom || !m_Bloom->IsValid())
 		{
...
 		}

 		m_IsValid = true;
-		VP_CORE_INFO("PostProcessPipeline created: {}x{}", width, height);
+		VP_CORE_INFO("PostProcessPipeline created");
 	}

 	void PostProcessPipeline::Process(std::shared_ptr<Texture> hdrColorTexture,
 	                                  const PostProcessing& look,
 	                                  Renderer& renderer,
-	                                  int windowWidth, int windowHeight,
-	                                  const ScreenRegion* region, GPUTimer* timer)
+	                                  BloomTargets& bloomTargets, GPUTimer* timer)
 	{
 		if (!m_IsValid || !hdrColorTexture) return;

...
 			m_Bloom->SetBlurPasses(std::clamp(look.BloomBlurPasses, 1, 10));

 			GPUTimer::Scope scope(timer, "Bloom");  // Chapter 50
-			bloomTexture = m_Bloom->Process(hdrColorTexture);
+			bloomTexture = m_Bloom->Process(bloomTargets, hdrColorTexture);
 		}

 		// Pass 2: Tone mapping + compositing to screen
 		GPUTimer::Scope scope(timer, "Tone mapping");  // Chapter 50

-		// Not earlier: the scissor test would also cut the framebuffers of the bloom
-		if (region)
-			renderer.EnableScissorTest(region->X, 0, region->Width, windowHeight);
-
-		renderer.SetViewport(0, 0, windowWidth, windowHeight);
+		renderer.SetViewport(0, 0, hdrColorTexture->GetWidth(), hdrColorTexture->GetHeight());
 		float clearColor[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
 		renderer.Clear(clearColor);
 		renderer.DisableDepthTest();
...

 		m_FullscreenQuad->Render();

-		if (region)
-			renderer.DisableScissorTest();
-
 		renderer.EnableDepthTest();
 	}

...
 		if (lut)
 			m_ColorGradingLUT = std::move(lut);
 	}
-
-	void PostProcessPipeline::OnResize(int width, int height)
-	{
-		m_Width = width;
-		m_Height = height;
-
-		// Recreate Bloom at half resolution (clamped to at least 1)
-		if (m_Bloom)
-		{
-			auto oldBloom = std::move(m_Bloom);
-			m_Bloom = std::make_unique<Bloom>(std::max(width / 2, 1), std::max(height / 2, 1));
-
-			if (!m_Bloom->IsValid())
-			{
-				VP_CORE_ERROR("PostProcessPipeline: Failed to recreate Bloom on resize, restoring old");
-				m_Bloom = std::move(oldBloom);
-			}
-		}
-	}
 }
```

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "VizEngine/Core.h"
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/OpenGL/GPUTimer.h"
+#include "Bloom.h"
 #include "DepthNormalPrepass.h"
 #include "RenderPassData.h"
 #include "SSAOEffect.h"
...
 		PrepassTargets Prepass;
 		SSAOTargets SSAO;
 		SSRTargets SSR;
+		BloomTargets Glow;

 		// Must survive until the next frame
 		SSRHistory LastFrame;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		m_SSR = std::make_unique<SSREffect>();

 		// Create post-processing pipeline
-		m_PostProcess = std::make_unique<PostProcessPipeline>(width, height);
+		m_PostProcess = std::make_unique<PostProcessPipeline>();

 		// Create the pass for debug lines (Chapter 61)
 		m_DebugLines = std::make_unique<DebugLinePass>();
...
 		// =====================================================================
 		if (m_PostProcess && m_PostProcess->IsValid())
 		{
-			m_PostProcess->Process(view.HDRColor, look, renderer, view.Width, view.Height, nullptr, &view.Timer);
+			m_PostProcess->Process(view.HDRColor, look, renderer, view.Glow, &view.Timer);
 		}

 		// Re-enable depth test (post-processing disables it)
...
 			if (path)
 				path->OnResize(width, height);
 		}
-
-		// Resize post-processing
-		if (m_PostProcess)
-			m_PostProcess->OnResize(width, height);
 	}

 	void SceneRenderer::OnImGuiDebug(const RenderView& view)
```

### Light tiles and G-buffer

The render paths are the last ones. A path gets its size in `OnAttach()` and `OnResize()`, so both change in the base class:

**Update `VizEngine/src/VizEngine/Renderer/RenderPath.h`:**

```diff

 		/**
 		 * Initialize path-specific resources.
-		 * Called when the path becomes active.
-		 * @param width Framebuffer width
-		 * @param height Framebuffer height
+		 * Called once, before the first use. What depends on the size is in the view (Chapter 67).
 		 */
-		virtual void OnAttach(int width, int height) = 0;
+		virtual void OnAttach() = 0;

 		/**
 		 * Clean up path-specific resources.
...
 		 */
 		virtual bool ProvidesGBufferDepth() const { return false; }

-		/**
-		 * Handle framebuffer resize.
-		 * @param width New width
-		 * @param height New height
-		 */
-		virtual void OnResize(int width, int height) = 0;
-
 		/**
 		 * Render path-specific debug UI (e.g., G-buffer visualization, tile heatmap)
 		 * into the current ImGui window (Chapter 50).
+		 * @param view Whose tiles and textures to show (Chapter 67)
 		 */
-		virtual void OnImGuiDebug() {}
+		virtual void OnImGuiDebug(const RenderView& /*view*/) {}

 		/**
 		 * Get a human-readable name for this path (for UI display and logging).
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 		ForwardRenderPath() = default;
 		~ForwardRenderPath() override = default;

-		void OnAttach(int width, int height) override;
+		void OnAttach() override;
 		void OnDetach() override;
 		void Execute(const RenderPassData& data) override;
 		void ExecuteTransparent(const RenderPassData& data) override;
 		bool NeedsDepthPrepass() const override { return false; }
-		void OnResize(int width, int height) override;
 		const char* GetName() const override { return "Forward"; }

 	protected:
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff

 namespace VizEngine
 {
-	void ForwardRenderPath::OnAttach(int /*width*/, int /*height*/)
+	void ForwardRenderPath::OnAttach()
 	{
 		m_IsValid = true;
 		VP_CORE_INFO("ForwardRenderPath attached");
...
 		if (data.Material)
 			data.Material->GetShader()->Bind();
 	}
-
-	void ForwardRenderPath::OnResize(int /*width*/, int /*height*/)
-	{
-		// Forward path has no path-specific framebuffers to resize
-	}
 }
```

Forward+ has a list of lights for each tile of the picture. Another camera sees other lights in its tiles:

**Update `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h`:**

```diff
 // Chapter 46: Forward rendering with tile-based light culling in a compute shader.
 // Chapter 47: Culling takes any depth texture, so the deferred path can use it too.
 // Chapter 50: The debug UI draws into the window of the caller.
+// Chapter 67: The tiles belong to a view.

 #pragma once

...
 {
 	class ShaderStorageBuffer;

+	/**
+	 * The lights of each tile. Each view has its own (Chapter 67).
+	 */
+	struct LightTiles
+	{
+		std::shared_ptr<ShaderStorageBuffer> Buffer;
+		int CountX = 0;
+		int CountY = 0;
+		int WordsPerTile = 0;       // 32 lights per word
+		int TransparentOffset = 0;  // First word of the lists for transparent objects
+	};
+
 	/**
 	 * Forward+ rendering path.
 	 *
...
 		ForwardPlusRenderPath();
 		~ForwardPlusRenderPath() override;

-		void OnAttach(int width, int height) override;
+		void OnAttach() override;
 		void OnDetach() override;
 		void Execute(const RenderPassData& data) override;
 		void ExecuteTransparent(const RenderPassData& data) override;
 		bool NeedsDepthPrepass() const override { return true; }
-		void OnResize(int width, int height) override;
-		void OnImGuiDebug() override;
+		void OnImGuiDebug(const RenderView& view) override;
 		const char* GetName() const override { return "Forward+"; }

 	protected:
...
 		/**
 		 * Tell a shader that includes pbr_lighting.glsl to use the lists for opaque objects.
 		 */
-		void UploadTiles(Shader& shader);
+		void UploadTiles(Shader& shader, const LightTiles& tiles);

 		bool m_LightsCulled = false;  // This frame

 	private:
 		std::unique_ptr<Shader> m_CullingShader;
-		std::unique_ptr<ShaderStorageBuffer> m_TileBuffer;
-
-		int m_Width = 0;
-		int m_Height = 0;
-		int m_TileCountX = 0;
-		int m_WordsPerTile = 0;       // 32 lights per word
-		int m_TransparentOffset = 0;  // First word of the lists for transparent objects
 		bool m_ShowHeatmap = false;   // Color each pixel by the number of lights in its tile
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.cpp`:**

```diff
 #include "ForwardPlusRenderPath.h"
 #include "LightManager.h"
 #include "PBRMaterial.h"
+#include "RenderView.h"
 #include "VizEngine/OpenGL/Commons.h"
 #include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/OpenGL/Renderer.h"
...
 	ForwardPlusRenderPath::ForwardPlusRenderPath() = default;
 	ForwardPlusRenderPath::~ForwardPlusRenderPath() = default;

-	void ForwardPlusRenderPath::OnAttach(int width, int height)
+	void ForwardPlusRenderPath::OnAttach()
 	{
-		m_Width = width;
-		m_Height = height;
-
 		try
 		{
 			m_CullingShader = std::make_unique<Shader>("resources/shaders/light_culling.shader");
...
 			return;
 		}

-		m_TileBuffer = std::make_unique<ShaderStorageBuffer>();
 		m_IsValid = true;
 		VP_CORE_INFO("ForwardPlusRenderPath attached");
 	}
...
 	void ForwardPlusRenderPath::OnDetach()
 	{
 		m_CullingShader.reset();
-		m_TileBuffer.reset();
 		m_IsValid = false;
 		VP_CORE_INFO("ForwardPlusRenderPath detached");
 	}

-	void ForwardPlusRenderPath::OnResize(int width, int height)
-	{
-		// The tile buffer follows in the next CullLights()
-		m_Width = width;
-		m_Height = height;
-	}
-
 	void ForwardPlusRenderPath::Execute(const RenderPassData& data)
 	{
-		if (!data.CameraPtr || !data.RendererPtr || !data.Material) return;
+		if (!data.View || !data.CameraPtr || !data.RendererPtr || !data.Material) return;

 		const bool hasPrepass = data.Prepass && data.Prepass->Valid;
 		m_LightsCulled = CullLights(data, hasPrepass ? data.Prepass->DepthTexture : nullptr);

 		auto shader = data.Material->GetShader();
 		shader->Bind();
-		UploadTiles(*shader);
+		UploadTiles(*shader, data.View->Tiles);

 		ForwardRenderPath::Execute(data);
 	}

-	void ForwardPlusRenderPath::UploadTiles(Shader& shader)
+	void ForwardPlusRenderPath::UploadTiles(Shader& shader, const LightTiles& tiles)
 	{
 		shader.SetBool("u_UseLightTiles", m_LightsCulled);
 		if (m_LightsCulled)
 		{
-			m_TileBuffer->Bind(kTileBufferBinding);
-			shader.SetInt("u_TileCountX", m_TileCountX);
-			shader.SetInt("u_WordsPerTile", m_WordsPerTile);
+			tiles.Buffer->Bind(kTileBufferBinding);
+			shader.SetInt("u_TileCountX", tiles.CountX);
+			shader.SetInt("u_WordsPerTile", tiles.WordsPerTile);
 			shader.SetInt("u_TileListOffset", 0);
 			shader.SetBool("u_ShowLightHeatmap", m_ShowHeatmap);
 		}
...

 		auto shader = data.Material->GetShader();
 		shader->Bind();
-		shader->SetInt("u_TileListOffset", m_TransparentOffset);
+		shader->SetInt("u_TileListOffset", data.View->Tiles.TransparentOffset);

 		ForwardRenderPath::ExecuteTransparent(data);

...
 		GPUTimer::Scope scope(data.Timer, "Light culling");  // Chapter 50

 		const int lightCount = data.Lights->GetPointLightCount();
-		const int tileCountY = (m_Height + TileSize - 1) / TileSize;
-		m_TileCountX = (m_Width + TileSize - 1) / TileSize;
-		m_WordsPerTile = std::max((lightCount + 31) / 32, 1);
-		m_TransparentOffset = m_TileCountX * tileCountY * m_WordsPerTile;
+		LightTiles& tiles = data.View->Tiles;  // Chapter 67
+		tiles.CountX = (depthTexture->GetWidth() + TileSize - 1) / TileSize;
+		tiles.CountY = (depthTexture->GetHeight() + TileSize - 1) / TileSize;
+		tiles.WordsPerTile = std::max((lightCount + 31) / 32, 1);
+		tiles.TransparentOffset = tiles.CountX * tiles.CountY * tiles.WordsPerTile;

 		// Two lists per tile: opaque and transparent
-		m_TileBuffer->Reserve(static_cast<size_t>(m_TransparentOffset) * 2 * sizeof(unsigned int));
+		if (!tiles.Buffer)
+			tiles.Buffer = std::make_shared<ShaderStorageBuffer>();
+		tiles.Buffer->Reserve(static_cast<size_t>(tiles.TransparentOffset) * 2 * sizeof(unsigned int));

 		const glm::mat4& projection = data.CameraPtr->GetProjectionMatrix();

...
 		m_CullingShader->SetMatrix4fv("u_Projection", projection);
 		m_CullingShader->SetMatrix4fv("u_InvProjection", glm::inverse(projection));
 		m_CullingShader->SetInt("u_PointLightCount", lightCount);
-		m_CullingShader->SetInt("u_WordsPerTile", m_WordsPerTile);
-		m_CullingShader->SetInt("u_TransparentOffset", m_TransparentOffset);
+		m_CullingShader->SetInt("u_WordsPerTile", tiles.WordsPerTile);
+		m_CullingShader->SetInt("u_TransparentOffset", tiles.TransparentOffset);

 		// The lights are still bound to binding 0 by SceneRenderer
-		m_TileBuffer->Bind(kTileBufferBinding);
+		tiles.Buffer->Bind(kTileBufferBinding);
 		depthTexture->Bind(TextureSlots::Custom0);

-		data.RendererPtr->Dispatch(*m_CullingShader, m_TileCountX, tileCountY, 1);
+		data.RendererPtr->Dispatch(*m_CullingShader, tiles.CountX, tiles.CountY, 1);

 		// The fragment shader must not read the lists before the compute shader has written them
 		data.RendererPtr->IssueMemoryBarrier(GL_SHADER_STORAGE_BARRIER_BIT);
...
 		return true;
 	}

-	void ForwardPlusRenderPath::OnImGuiDebug()
+	void ForwardPlusRenderPath::OnImGuiDebug(const RenderView& view)
 	{
-		ImGui::Text("Tiles: %d x %d", m_TileCountX, (m_Height + TileSize - 1) / TileSize);
-		ImGui::Text("Tile lists: %.1f KB", m_TransparentOffset * 2 * sizeof(unsigned int) / 1024.0f);
+		ImGui::Text("Tiles: %d x %d", view.Tiles.CountX, view.Tiles.CountY);
+		ImGui::Text("Tile lists: %.1f KB", view.Tiles.TransparentOffset * 2 * sizeof(unsigned int) / 1024.0f);
 		ImGui::Checkbox("Light Heatmap", &m_ShowHeatmap);
 		if (m_ShowHeatmap)
 			ImGui::Text("Blue: 1 light, green: 16, red: 32 or more");
```

Deferred has the G-buffer. `UpdateFramebuffers()` was already careful, and made it again when the target was another one. With two views that take turns, this care would have been a disaster: a new G-buffer for each view in each frame.

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.h`:**

```diff
 // Chapter 48: SSAO between the geometry pass and the lighting pass.
 // Chapter 49: SSR at the same place.
 // Chapter 50: The debug UI draws into the window of the caller.
+// Chapter 67: The G-buffer belongs to a view.

 #pragma once

...

 namespace VizEngine
 {
+	/**
+	 * What the geometry pass writes. Each view that is drawn with this path has its own (Chapter 67).
+	 */
+	struct VizEngine_API GBuffer
+	{
+		std::shared_ptr<Framebuffer> Target;
+		std::shared_ptr<Texture> Albedo;
+		std::shared_ptr<Texture> Normals;    // Same format as in the prepass (Chapter 45)
+		std::shared_ptr<Texture> Surface;    // Roughness, AO, metallic, and whether to light the pixel
+		std::shared_ptr<Texture> Emissive;   // Linear, can be brighter than 1
+		std::shared_ptr<Texture> Depth;      // Shared with the HDR framebuffer
+
+		// HDR color without depth: the lighting pass reads the depth texture, so it must not be attached
+		std::shared_ptr<Framebuffer> LightingTarget;
+		std::shared_ptr<Texture> Color;
+
+		// (Re)creates both framebuffers when the textures of the view have changed, e.g. after a resize
+		bool Follow(const std::shared_ptr<Texture>& color, const std::shared_ptr<Texture>& depth);
+	};
+
 	/**
 	 * Deferred rendering path.
 	 *
...
 		DeferredRenderPath();
 		~DeferredRenderPath() override;

-		void OnAttach(int width, int height) override;
+		void OnAttach() override;
 		void OnDetach() override;
 		void Execute(const RenderPassData& data) override;
 		bool NeedsDepthPrepass() const override { return false; }
 		bool ProvidesGBufferDepth() const override { return true; }
-		void OnImGuiDebug() override;
+		void OnImGuiDebug(const RenderView& view) override;
 		const char* GetName() const override { return "Deferred"; }

 	private:
-		/**
-		 * (Re)create both framebuffers when the target textures have changed, e.g. after a resize.
-		 */
-		bool UpdateFramebuffers(const RenderPassData& data);
-
 		void GeometryPass(const RenderPassData& data);
 		void LightingPass(const RenderPassData& data);

 		std::unique_ptr<Shader> m_GeometryShader;
 		std::unique_ptr<Shader> m_GeometryInstancedShader;
 		std::unique_ptr<Shader> m_LightingShader;
-
-		// G-buffer
-		std::unique_ptr<Framebuffer> m_GBuffer;
-		std::shared_ptr<Texture> m_AlbedoTexture;
-		std::shared_ptr<Texture> m_NormalTexture;     // Same format as in the prepass (Chapter 45)
-		std::shared_ptr<Texture> m_MaterialTexture;   // Roughness, AO, metallic, and whether to light the pixel
-		std::shared_ptr<Texture> m_EmissiveTexture;   // Linear, can be brighter than 1
-		std::shared_ptr<Texture> m_DepthTexture;      // Shared with the HDR framebuffer
-
-		// HDR color without depth: the lighting pass reads the depth texture, so it must not be attached
-		std::unique_ptr<Framebuffer> m_LightingFramebuffer;
-		std::shared_ptr<Texture> m_TargetColor;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff

 #include "DeferredRenderPath.h"
 #include "PBRMaterial.h"
+#include "RenderView.h"
 #include "VizEngine/OpenGL/Commons.h"
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/FullscreenQuad.h"
...
 	DeferredRenderPath::DeferredRenderPath() = default;
 	DeferredRenderPath::~DeferredRenderPath() = default;

-	void DeferredRenderPath::OnAttach(int width, int height)
+	void DeferredRenderPath::OnAttach()
 	{
 		// Loads the culling shader and sets m_IsValid
-		ForwardPlusRenderPath::OnAttach(width, height);
+		ForwardPlusRenderPath::OnAttach();
 		if (!m_IsValid) return;

 		try
...
 		m_GeometryShader.reset();
 		m_GeometryInstancedShader.reset();
 		m_LightingShader.reset();
-		m_GBuffer.reset();
-		m_LightingFramebuffer.reset();
-		m_AlbedoTexture.reset();
-		m_NormalTexture.reset();
-		m_MaterialTexture.reset();
-		m_EmissiveTexture.reset();
-		m_DepthTexture.reset();
-		m_TargetColor.reset();

 		ForwardPlusRenderPath::OnDetach();
 	}

-	bool DeferredRenderPath::UpdateFramebuffers(const RenderPassData& data)
+	bool GBuffer::Follow(const std::shared_ptr<Texture>& color, const std::shared_ptr<Texture>& depth)
 	{
-		if (!data.TargetColor || !data.TargetDepthStencil) return false;
-		if (m_GBuffer && m_TargetColor == data.TargetColor && m_DepthTexture == data.TargetDepthStencil)
+		if (!color || !depth) return false;
+		if (Target && Color == color && Depth == depth)
 			return true;

-		m_TargetColor = data.TargetColor;
-		m_DepthTexture = data.TargetDepthStencil;
-		const int width = m_TargetColor->GetWidth();
-		const int height = m_TargetColor->GetHeight();
+		Color = color;
+		Depth = depth;
+		const int width = Color->GetWidth();
+		const int height = Color->GetHeight();

-		m_AlbedoTexture = std::make_shared<Texture>(width, height, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
-		m_NormalTexture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
-		m_MaterialTexture = std::make_shared<Texture>(width, height, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
-		m_EmissiveTexture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
+		Albedo = std::make_shared<Texture>(width, height, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
+		Normals = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
+		Surface = std::make_shared<Texture>(width, height, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
+		Emissive = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
 		// As in the prepass: a blend of two normals belongs to neither surface
-		m_NormalTexture->SetFilter(GL_NEAREST, GL_NEAREST);
+		Normals->SetFilter(GL_NEAREST, GL_NEAREST);

-		m_GBuffer = std::make_unique<Framebuffer>(width, height);
-		m_GBuffer->AttachColorTexture(m_AlbedoTexture, 0);
-		m_GBuffer->AttachColorTexture(m_NormalTexture, 1);
-		m_GBuffer->AttachColorTexture(m_MaterialTexture, 2);
-		m_GBuffer->AttachColorTexture(m_EmissiveTexture, 3);
-		m_GBuffer->AttachDepthStencilTexture(m_DepthTexture);
-		m_GBuffer->SetDrawBuffers(4);
+		Target = std::make_shared<Framebuffer>(width, height);
+		Target->AttachColorTexture(Albedo, 0);
+		Target->AttachColorTexture(Normals, 1);
+		Target->AttachColorTexture(Surface, 2);
+		Target->AttachColorTexture(Emissive, 3);
+		Target->AttachDepthStencilTexture(Depth);
+		Target->SetDrawBuffers(4);

-		m_LightingFramebuffer = std::make_unique<Framebuffer>(width, height);
-		m_LightingFramebuffer->AttachColorTexture(m_TargetColor, 0);
-		m_AlbedoTexture->SetName("G-buffer albedo");
-		m_NormalTexture->SetName("G-buffer normals");
-		m_MaterialTexture->SetName("G-buffer material");
-		m_EmissiveTexture->SetName("G-buffer emissive");
-		m_GBuffer->SetName("G-buffer");
-		m_LightingFramebuffer->SetName("Deferred lighting");
+		LightingTarget = std::make_shared<Framebuffer>(width, height);
+		LightingTarget->AttachColorTexture(Color, 0);
+		Albedo->SetName("G-buffer albedo");
+		Normals->SetName("G-buffer normals");
+		Surface->SetName("G-buffer material");
+		Emissive->SetName("G-buffer emissive");
+		Target->SetName("G-buffer");
+		LightingTarget->SetName("Deferred lighting");

-		if (!m_GBuffer->IsComplete() || !m_LightingFramebuffer->IsComplete())
+		if (!Target->IsComplete() || !LightingTarget->IsComplete())
 		{
 			VP_CORE_ERROR("DeferredRenderPath: Framebuffer not complete!");
-			m_GBuffer.reset();
-			m_LightingFramebuffer.reset();
+			Target.reset();
+			LightingTarget.reset();
 			return false;
 		}
 		return true;
...

 	void DeferredRenderPath::Execute(const RenderPassData& data)
 	{
-		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material || !data.Quad || !data.VisibleObjects) return;
+		if (!data.View || !data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material || !data.Quad || !data.VisibleObjects) return;

-		if (!UpdateFramebuffers(data))
+		GBuffer& gBuffer = data.View->Geometry;  // Chapter 67
+		if (!gBuffer.Follow(data.TargetColor, data.TargetDepthStencil))
 		{
 			// Without a G-buffer the forward path still gives the right image
 			ForwardPlusRenderPath::Execute(data);
...
 		auto& renderer = *data.RendererPtr;

 		GeometryPass(data);
-		ComputeAmbientOcclusion(data, m_DepthTexture, m_NormalTexture);  // Chapter 48
-		ComputeReflections(data, m_DepthTexture, m_NormalTexture);       // Chapter 49
-		m_LightsCulled = CullLights(data, m_DepthTexture);
+		ComputeAmbientOcclusion(data, gBuffer.Depth, gBuffer.Normals);  // Chapter 48
+		ComputeReflections(data, gBuffer.Depth, gBuffer.Normals);       // Chapter 49
+		m_LightsCulled = CullLights(data, gBuffer.Depth);
 		GPUTimer::Scope scope(data.Timer, "Lighting");  // Chapter 50
 		LightingPass(data);

...

 		// ExecuteTransparent() expects these from Execute()
 		SetupLighting(data);
-		UploadTiles(*data.Material->GetShader());
+		UploadTiles(*data.Material->GetShader(), data.View->Tiles);
 	}

 	void DeferredRenderPath::GeometryPass(const RenderPassData& data)
...
 		auto& shader = *m_GeometryShader;
 		GPUTimer::Scope scope(data.Timer, "G-buffer");  // Chapter 50

-		m_GBuffer->Bind();
+		data.View->Geometry.Target->Bind();

 		// Clears all four color textures. Alpha 0 in the material texture marks the background
 		const float empty[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
...
 		auto& renderer = *data.RendererPtr;
 		auto& shader = *m_LightingShader;

-		m_LightingFramebuffer->Bind();
+		data.View->Geometry.LightingTarget->Bind();
 		renderer.ClearColor(data.ClearColor);
 		renderer.DisableDepthTest();

 		shader.Bind();
 		shader.SetMatrix4fv("u_InvViewProjection", glm::inverse(data.CameraPtr->GetViewProjectionMatrix()));
 		UploadLighting(shader, data);
-		UploadTiles(shader);
+		UploadTiles(shader, data.View->Tiles);

 		// What PBRMaterial does for the forward shader
 		const bool iblValid = data.UseIBL && data.IrradianceMap && data.PrefilteredMap && data.BRDFLut;
...
 		shader.SetFloat("u_LowerHemisphereIntensity", glm::clamp(data.LowerHemisphereIntensity, 0.0f, 1.0f));

 		const std::pair<const Texture*, int> gBuffer[] = {
-			{ m_AlbedoTexture.get(), TextureSlots::Albedo },
-			{ m_NormalTexture.get(), TextureSlots::Normal },
-			{ m_MaterialTexture.get(), TextureSlots::MetallicRoughness },
-			{ m_EmissiveTexture.get(), TextureSlots::Emissive },
-			{ m_DepthTexture.get(), TextureSlots::Custom0 }
+			{ data.View->Geometry.Albedo.get(), TextureSlots::Albedo },
+			{ data.View->Geometry.Normals.get(), TextureSlots::Normal },
+			{ data.View->Geometry.Surface.get(), TextureSlots::MetallicRoughness },
+			{ data.View->Geometry.Emissive.get(), TextureSlots::Emissive },
+			{ data.View->Geometry.Depth.get(), TextureSlots::Custom0 }
 		};
 		for (const auto& [texture, slot] : gBuffer)
 			texture->Bind(slot);
...
 		renderer.EnableDepthTest();
 	}

-	void DeferredRenderPath::OnImGuiDebug()
+	void DeferredRenderPath::OnImGuiDebug(const RenderView& view)
 	{
-		ForwardPlusRenderPath::OnImGuiDebug();
-		if (!m_GBuffer) return;
+		ForwardPlusRenderPath::OnImGuiDebug(view);
+		if (!view.Geometry.Target) return;

 		const float width = 320.0f;
-		const float height = width * m_GBuffer->GetHeight() / m_GBuffer->GetWidth();
+		const float height = width * view.Geometry.Target->GetHeight() / view.Geometry.Target->GetWidth();
 		auto show = [&](const char* label, const Texture& texture)
 		{
 			ImGui::Text("%s", label);
...
 			ImGui::Image(reinterpret_cast<void*>(static_cast<uintptr_t>(texture.GetID())),
 				ImVec2(width, height), ImVec2(0, 1), ImVec2(1, 0));
 		};
-		show("Albedo", *m_AlbedoTexture);
-		show("World normals", *m_NormalTexture);
-		show("Roughness (red), AO (green), metallic (blue)", *m_MaterialTexture);
-		show("Emissive", *m_EmissiveTexture);
+		show("Albedo", *view.Geometry.Albedo);
+		show("World normals", *view.Geometry.Normals);
+		show("Roughness (red), AO (green), metallic (blue)", *view.Geometry.Surface);
+		show("Emissive", *view.Geometry.Emissive);
 	}
 }
```

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/OpenGL/GPUTimer.h"
 #include "Bloom.h"
+#include "DeferredRenderPath.h"
 #include "DepthNormalPrepass.h"
+#include "ForwardPlusRenderPath.h"
 #include "RenderPassData.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
...
 		PrepassTargets Prepass;
 		SSAOTargets SSAO;
 		SSRTargets SSR;
+		LightTiles Tiles;
+		GBuffer Geometry;
 		BloomTargets Glow;

 		// Must survive until the next frame
```

Now nothing in the renderer has a size:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class VizEngine_API SceneRenderer
 	{
 	public:
-		SceneRenderer(int width, int height);
+		SceneRenderer();
 		~SceneRenderer();
 		SceneRenderer(SceneRenderer&&) noexcept;
 		SceneRenderer& operator=(SceneRenderer&&) noexcept;
...
 		 */
 		bool UsesGraphics(const GraphicsSettings& settings) const;

-		/**
-		 * Handle window resize.
-		 */
-		void OnResize(int width, int height);
-
 		/**
 		 * Render path-specific debug UI.
 		 */
...

 		// Instancing
 		std::shared_ptr<Shader> m_InstancedShader;
-
-		int m_Width, m_Height;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		}
 	}

-	SceneRenderer::SceneRenderer(int width, int height)
-		: m_Width(width), m_Height(height)
+	SceneRenderer::SceneRenderer()
 	{
 		// Create shared fullscreen quad
 		m_FullscreenQuad = std::make_shared<FullscreenQuad>();
...
 		// Create the default render path
 		const RenderPath& path = GetPath(m_CurrentPathType);

-		VP_CORE_INFO("SceneRenderer created: {}x{}, path={}", width, height, path.GetName());
+		VP_CORE_INFO("SceneRenderer created: path={}", path.GetName());
 	}

 	SceneRenderer::~SceneRenderer()
...
 	{
 		Camera& camera = *view.ActiveCamera;
 		RenderPath& path = GetPath(view);
+		if (!path.ProvidesGBufferDepth())
+			view.Geometry = {};  // From another path. It is large, so do not keep it
 		const bool drawInstanced = m_InstancedShader != nullptr;

 		// =====================================================================
...
 				path = std::make_unique<DeferredRenderPath>();
 				break;
 			}
-			path->OnAttach(m_Width, m_Height);
+			path->OnAttach();
 			if (!path->IsValid())
 				VP_CORE_WARN("{} is not available, falling back to Forward", path->GetName());
 		}
...
 		return GetPath(view).GetName();
 	}

-	void SceneRenderer::OnResize(int width, int height)
-	{
-		if (width <= 0 || height <= 0) return;
-
-		m_Width = width;
-		m_Height = height;
-
-		// Resize render paths
-		for (auto& path : m_Paths)
-		{
-			if (path)
-				path->OnResize(width, height);
-		}
-	}
-
 	void SceneRenderer::OnImGuiDebug(const RenderView& view)
 	{
-		GetPath(view).OnImGuiDebug();
+		GetPath(view).OnImGuiDebug(view);
 	}

 	void SceneRenderer::RenderStencilOutline(const RenderView& view, Scene& scene, Renderer& renderer)
```

**`view.Geometry = {}`** gives the memory back when a view changes from Deferred to another path. The other parts are small, or every path uses them. The G-buffer has four textures, and only one path reads them.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		VP_CORE_ASSERT(m_Window, "Engine not initialized or already shut down!");
 		if (!m_SceneRenderer)
 		{
-			int width = 0, height = 0;
-			glfwGetFramebufferSize(m_Window->GetWindow(), &width, &height);
-			m_SceneRenderer = std::make_unique<SceneRenderer>(std::max(width, 1), std::max(height, 1));  // 0 while minimized
+			m_SceneRenderer = std::make_unique<SceneRenderer>();
 			m_SceneRenderer->SetCPUTimer(&m_CPUTimer);
 			m_SceneRenderer->ApplyGraphics(m_Settings.Graphics);
 		}
...
 		if (e.GetEventType() == EventType::WindowResize)
 		{
 			RememberWindowSize();
-			const auto& size = static_cast<const WindowResizeEvent&>(e);
-			if (m_SceneRenderer)
-				m_SceneRenderer->OnResize(size.GetWidth(), size.GetHeight());  // Chapter 65b
 		}

 		// Give ImGui first chance to handle events
```

`OnResize()` is gone, in the renderer and in every pass. The window still tells the engine about a new size, but only for the settings.

Build once more. We have changed about twenty files, and the picture is the same as at the beginning. We have compared it pixel by pixel after each of these steps, in all three paths. That is the only test that counts for such a change: **if you move things around, nothing may look better either.**


---

## Step 4: A Picture in a Texture

The window has a view. To have two of them, we need three more things: a place for the picture, an owner, and care about what happens in between.

### The target

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 	 * One picture of a scene. SceneRenderer has the shaders and the settings, which are the same for
 	 * all pictures. Here is what each of them needs for itself.
 	 *
-	 * The engine has one for the window.
+	 * The engine has one for the window. Engine::AddView() makes more, which end in a texture.
 	 */
 	struct VizEngine_API RenderView
 	{
-		RenderView(const std::string& name, int width, int height);
+		RenderView(const std::string& name, int width, int height, bool isWindow);

 		// The queries of the timer have one owner
 		RenderView(const RenderView&) = delete;
...
 		// =====================================================================

 		std::string Name;     // For tools such as RenderDoc
+		bool IsWindow;        // False: the picture ends in the texture Picture

 		// Can change at any time. The next frame makes new textures
 		int Width;
...
 		// What the renderer keeps here
 		// =====================================================================

+		// The finished picture. Null for the window
+		std::shared_ptr<Texture> Picture;
+		std::shared_ptr<Framebuffer> PictureTarget;
+
 		// The lit scene, before the post-processing (Chapter 39)
 		std::shared_ptr<Texture> HDRColor;
 		std::shared_ptr<Texture> HDRDepth;
```

**Update `VizEngine/src/VizEngine/Renderer/RenderView.cpp`:**

```diff

 namespace VizEngine
 {
-	RenderView::RenderView(const std::string& name, int width, int height)
-		: Name(name), Width(width), Height(height)
+	RenderView::RenderView(const std::string& name, int width, int height, bool isWindow)
+		: Name(name), IsWindow(isWindow), Width(width), Height(height)
 	{
 	}

...
 		HDRTarget->SetName(Name + ": HDR");
 		m_IsComplete = HDRTarget->IsComplete();

+		if (!IsWindow)
+		{
+			Picture = std::make_shared<Texture>(Width, Height, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
+			Picture->SetName(Name + ": picture");
+			PictureTarget = std::make_shared<Framebuffer>(Width, Height);
+			PictureTarget->AttachColorTexture(Picture, 0);
+			PictureTarget->SetName(Name + ": picture");
+			m_IsComplete = m_IsComplete && PictureTarget->IsComplete();
+		}
 		HDRTarget->Unbind();

 		if (!m_IsComplete)
-			VP_CORE_ERROR("RenderView: The framebuffer of \"{}\" is not complete!", Name);
+			VP_CORE_ERROR("RenderView: The framebuffers of \"{}\" are not complete!", Name);
 		return m_IsComplete;
 	}
 }
```

**The texture `Picture` has 8 bits per channel.** The post-processing has already turned the light into colors for a screen, so more would be a waste. The window has the same format.

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.h`:**

```diff
 	class Texture3D;
 	class Shader;
 	class Bloom;
+	class Framebuffer;
 	struct BloomTargets;
 	class FullscreenQuad;
 	class Renderer;
...

 	/**
 	 * Post-processing pipeline: Bloom -> Tone Mapping -> Color Grading.
-	 * Reads an HDR color texture and renders the final LDR result to the screen.
+	 * Reads an HDR color texture and renders the final LDR result to the screen or a texture.
 	 */
 	class VizEngine_API PostProcessPipeline
 	{
...
 		~PostProcessPipeline();

 		/**
-		 * Process the HDR buffer and render to the default framebuffer (screen).
+		 * Process the HDR buffer. The target stays bound.
 		 * @param hdrColorTexture The HDR scene color texture
 		 * @param look Exposure, bloom and colors, from the scene (Chapter 58b)
 		 * @param renderer The renderer for state management
 		 * @param bloomTargets Of the view (Chapter 67)
+		 * @param target With the size of the HDR texture, or null for the window (Chapter 67)
 		 * @param timer Measures bloom and tone mapping, may be null (Chapter 50)
 		 */
 		void Process(std::shared_ptr<Texture> hdrColorTexture, const PostProcessing& look, Renderer& renderer,
-		             BloomTargets& bloomTargets, GPUTimer* timer = nullptr);
+		             BloomTargets& bloomTargets, const Framebuffer* target, GPUTimer* timer = nullptr);

 		bool IsValid() const { return m_IsValid; }

```

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.cpp`:**

```diff
 #include "PostProcessPipeline.h"
 #include "Bloom.h"
 #include "VizEngine/Core/Components.h"
+#include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/OpenGL/Texture3D.h"
...
 	void PostProcessPipeline::Process(std::shared_ptr<Texture> hdrColorTexture,
 	                                  const PostProcessing& look,
 	                                  Renderer& renderer,
-	                                  BloomTargets& bloomTargets, GPUTimer* timer)
+	                                  BloomTargets& bloomTargets,
+	                                  const Framebuffer* target, GPUTimer* timer)
 	{
 		if (!m_IsValid || !hdrColorTexture) return;

...
 			bloomTexture = m_Bloom->Process(bloomTargets, hdrColorTexture);
 		}

-		// Pass 2: Tone mapping + compositing to screen
+		// Pass 2: Tone mapping + compositing to the target
 		GPUTimer::Scope scope(timer, "Tone mapping");  // Chapter 50

+		// Not earlier: the bloom has framebuffers of its own, and leaves the window bound (Chapter 67)
+		if (target)
+			target->Bind();
 		renderer.SetViewport(0, 0, hdrColorTexture->GetWidth(), hdrColorTexture->GetHeight());
 		float clearColor[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
 		renderer.Clear(clearColor);
```

**`target->Bind()` stands after the bloom.** The bloom has framebuffers of its own, and unbinds the last one when it is done. After that, the window is bound. If you bind the target at the beginning of the function, it looks right in the code, and your second picture ends up in the window.

### The debug lines

**Update `VizEngine/src/VizEngine/Renderer/DebugLinePass.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/DebugLinePass.h
 // Chapter 61: Debug Drawing — draws the lines of DebugDraw on top of the finished picture.
+// Chapter 67: Sends the lines to the GPU once, for all views.

 #pragma once

...
 	public:
 		DebugLinePass();

+		/**
+		 * Take the lines of this frame. Call it once, before the first picture (Chapter 67).
+		 */
+		void Upload();
+
 		/**
 		 * Draw the lines into the framebuffer that is bound. It must have the size of the depth texture.
 		 * @param depth Depth of the scene. What is behind it is drawn weaker
...
 	private:
 		std::shared_ptr<Shader> m_Shader;
 		ShaderStorageBuffer m_Lines;
+		int m_LineCount = 0;
 		VertexArray m_VertexArray;  // Empty: the vertex shader reads m_Lines. OpenGL wants one anyway
 		IndexBuffer m_Indices;

```

**Update `VizEngine/src/VizEngine/Renderer/DebugLinePass.cpp`:**

```diff
 		}
 	}

-	void DebugLinePass::Render(const Camera& camera, Renderer& renderer, const Texture& depth)
+	void DebugLinePass::Upload()
 	{
 		const auto& lines = DebugDraw::GetLines();
-		if (!m_Shader || lines.empty()) return;
+		m_LineCount = static_cast<int>(lines.size());
+		if (!lines.empty())
+			m_Lines.SetData(lines.data(), lines.size() * sizeof(DebugLine));
+	}
+
+	void DebugLinePass::Render(const Camera& camera, Renderer& renderer, const Texture& depth)
+	{
+		if (!m_Shader || m_LineCount == 0) return;

-		m_Lines.SetData(lines.data(), lines.size() * sizeof(DebugLine));
 		m_Lines.Bind(2);  // 0 and 1 are the lights and the tiles
 		depth.Bind(TextureSlots::Custom0);

...
 		renderer.EnableBlending();
 		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

-		renderer.DrawInstanced(m_VertexArray, m_Indices, *m_Shader, static_cast<int>(lines.size()));
+		renderer.DrawInstanced(m_VertexArray, m_Indices, *m_Shader, m_LineCount);

 		renderer.DisableBlending();
 		renderer.DisableDepthClamp();
```

`Render()` sent all lines to the GPU and drew them. For each further view, it would send the same lines again. Now it does this once per frame.

### Names for RenderDoc

With two views, a capture in RenderDoc has every pass twice. OpenGL can put commands into a group with a name:

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
 #include "IndexBuffer.h"
 #include "VizEngine/Core.h"
 #include <array>
+#include <string>
 #include <vector>

 namespace VizEngine
...
         void DrawInstanced(const VertexArray& va, const IndexBuffer& ib,
                            const Shader& shader, int instanceCount) const;

+        // Chapter 67: Tools such as RenderDoc show everything between the two below this name
+        void PushDebugGroup(const std::string& name);
+        void PopDebugGroup();
+
         // Viewport stack for safe state management
         void PushViewport();
         void PopViewport();
```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
         glDrawElements(GL_TRIANGLES, ib.GetCount(), GL_UNSIGNED_INT, nullptr);
     }

+    void Renderer::PushDebugGroup(const std::string& name)
+    {
+        glPushDebugGroup(GL_DEBUG_SOURCE_APPLICATION, 0, -1, name.c_str());
+    }
+
+    void Renderer::PopDebugGroup()
+    {
+        glPopDebugGroup();
+    }
+
     void Renderer::PushViewport()
     {
         std::array<int, 4> viewport;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		// =====================================================================
 		// The rest of the frame, once per view (Chapter 67)
 		// =====================================================================
+		m_DebugLines->Upload();
 		for (RenderView* view : pictures)
 		{
+			// Around all passes of the view, so that a tool shows which picture they belong to
+			renderer.PushDebugGroup(view->Name);
 			RenderPicture(*view, scene, renderer, shadowData, environment, look);
+			renderer.PopDebugGroup();
+
 			view->Timer.EndFrame();
 			view->ActiveCamera.reset();
 		}
...
 		view.HDRTarget->Unbind();

 		// =====================================================================
-		// 7. Post-Processing (Bloom -> Tone Mapping -> to screen)
+		// 7. Post-Processing (Bloom -> Tone Mapping -> to the window or a texture)
 		// =====================================================================
 		if (m_PostProcess && m_PostProcess->IsValid())
 		{
-			m_PostProcess->Process(view.HDRColor, look, renderer, view.Glow, &view.Timer);
+			m_PostProcess->Process(view.HDRColor, look, renderer, view.Glow, view.PictureTarget.get(), &view.Timer);
 		}

 		// Re-enable depth test (post-processing disables it)
 		renderer.EnableDepthTest();

 		// =====================================================================
-		// 8. Debug lines (Chapter 61)
+		// 8. Debug lines, into the same target (Chapter 61)
 		// =====================================================================
 		{
 			GPUTimer::Scope scope(&view.Timer, "Debug lines");
 			m_DebugLines->Render(camera, renderer, *view.HDRDepth);
 		}
+		if (view.PictureTarget)
+			view.PictureTarget->Unbind();
 	}

 	void SceneRenderer::SetRenderPath(RenderPathType type)
```

### The owner

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 #include <string>
 #include <memory>
 #include <cstdint>
+#include <vector>
 #include "Core.h"
 #include "Core/Settings.h"
 #include "Core/CPUTimer.h"
...
 		 */
 		RenderView& GetWindowView();

+		/**
+		 * One more picture of the active scene, which ends in a texture (Chapter 67).
+		 * It belongs to the engine. Give it a camera in each frame, from OnUpdate() or a system.
+		 */
+		RenderView& AddView(const std::string& name, int width, int height);
+
+		/**
+		 * The reference is invalid after this. A game that has added a view removes it at its end.
+		 */
+		void RemoveView(RenderView& view);
+
 		/**
 		 * Get the measured time (seconds) since the last frame. It ignores pause, scale and limit.
 		 * For the time of the game, use GetClock() (Chapter 63).
...
 		std::unique_ptr<Renderer> m_Renderer;
 		std::unique_ptr<UIManager> m_UIManager;
 		std::unique_ptr<SceneRenderer> m_SceneRenderer;  // Chapter 65b
-		std::unique_ptr<RenderView> m_WindowView;  // Chapter 67
+
+		// Chapter 67
+		std::unique_ptr<RenderView> m_WindowView;
+		std::vector<std::unique_ptr<RenderView>> m_Views;
+		std::vector<std::unique_ptr<RenderView>> m_RemovedViews;  // Until the UI has drawn their pictures

 		CPUTimer m_CPUTimer;  // Chapter 62
 		GameClock m_Clock;    // Chapter 63
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		return *m_WindowView;
 	}

+	RenderView& Engine::AddView(const std::string& name, int width, int height)
+	{
+		VP_CORE_ASSERT(m_Window, "Engine not initialized or already shut down!");
+		return *m_Views.emplace_back(std::make_unique<RenderView>(name, width, height, false));
+	}
+
+	void Engine::RemoveView(RenderView& view)
+	{
+		const auto found = std::find_if(m_Views.begin(), m_Views.end(), [&](const auto& other) { return other.get() == &view; });
+		if (found == m_Views.end()) return;
+
+		// Not at once: a panel of this frame can still show the picture, and ImGui draws it at the end
+		m_RemovedViews.push_back(std::move(*found));
+		m_Views.erase(found);
+	}
+
 	void Engine::ForgetLastFrames()
 	{
-		m_WindowView->ForgetLastFrame();
-		m_WindowView->SelectedObject = entt::null;
+		const auto forget = [](RenderView& view)
+		{
+			view.ForgetLastFrame();
+			view.SelectedObject = entt::null;
+		};
+		forget(*m_WindowView);
+		for (const auto& view : m_Views)
+			forget(*view);
 	}

 	void Engine::RenewSceneRenderer()
...
 		const float black[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
 		m_Renderer->Clear(black);

+		// The UI of the last frame has been drawn, so nobody shows them any more (Chapter 67)
+		m_RemovedViews.clear();
+
 		// A minimized window has no area, so there is nothing to draw
 		RenderView& window = *m_WindowView;
 		glfwGetFramebufferSize(m_Window->GetWindow(), &window.Width, &window.Height);
...
 		if (hasCamera && window.Width > 0 && window.Height > 0)
 			window.ActiveCamera = scene.GetCamera(camera, static_cast<float>(window.Width) / static_cast<float>(window.Height));

+		// The window last, so that OnRender() finds its framebuffer and its viewport (Chapter 67)
+		std::vector<RenderView*> views;
+		for (const auto& view : m_Views)
+			views.push_back(view.get());
+		views.push_back(&window);
+
 		// An application that draws everything itself needs no renderer from us
-		if (m_SceneRenderer || window.ActiveCamera)
+		if (m_SceneRenderer || std::any_of(views.begin(), views.end(), [](const RenderView* view) { return view->ActiveCamera.has_value(); }))
 		{
 			SceneRenderer& sceneRenderer = GetSceneRenderer();
 			sceneRenderer.SetTime(m_Clock.GetTime());
-			sceneRenderer.Render(scene, { &window }, *m_Renderer);
+			sceneRenderer.Render(scene, views, *m_Renderer);
 		}
 		return hasCamera;
 	}
...
 		// Create subsystems
 		m_UIManager = std::make_unique<UIManager>(m_Window->GetWindow());
 		m_Renderer = std::make_unique<Renderer>();
-		m_WindowView = std::make_unique<RenderView>("Window", 0, 0);  // DrawScene() sets the size (Chapter 67)
+		m_WindowView = std::make_unique<RenderView>("Window", 0, 0, true);  // DrawScene() sets the size (Chapter 67)
 		m_Actions.Load(Paths::Resolve("assets/input.json"));  // Chapter 64

 		VP_CORE_INFO("Engine initialized successfully");
...

 		// Reset subsystems in reverse order of creation
 		m_WindowView.reset();
+		m_Views.clear();
+		m_RemovedViews.clear();
 		m_SceneRenderer.reset();
 		m_Renderer.reset();
 		m_UIManager.reset();
```

**`RemoveView()` does not delete the view.** This is the trap of this chapter. A panel asks ImGui to show a texture, but ImGui only writes that down. It draws at the end of the frame. If the texture is gone by then, you get garbage or a crash, and it depends on the driver which one. So a removed view waits in a second list until the next `DrawScene()`. Then the UI has been drawn for sure.

**The window is the last view.** `OnRender()` of the application draws on top of the window, so it wants to find the framebuffer and the viewport of the window.

**The views are `unique_ptr`s in the vector.** The address of a view must not change when another one is added, because the application keeps a reference.


---

## Step 5: The Second View

Now the reward. The scene needs a second camera first. It stands above the corner of the terrace:

**Update `Sandbox/assets/scenes/sandbox.scene`:**

```diff
           ]
         }
       }
+    },
+    {
+      "ID": "113fbb05-ad3a-40c9-b1fd-e2c3ccc8efab",
+      "Components": {
+        "Name": {
+          "Value": "Camera Above"
+        },
+        "Transform": {
+          "Position": [
+            9.0,
+            6.0,
+            -9.0
+          ],
+          "Rotation": [
+            26.0,
+            -45.0,
+            0.0
+          ],
+          "Scale": [
+            1.0,
+            1.0,
+            1.0
+          ]
+        },
+        "CameraLens": {
+          "FOV": 45.0,
+          "NearPlane": 0.1,
+          "FarPlane": 500.0
+        }
+      }
     }
   ]
 }
```

The action of the key **F2** gets another name:

**Update `Sandbox/assets/input.json`:**

```diff
   "Cancel": { "type": "button", "bindings": [ "Escape", "GamepadB" ] },

   "ShowStats": { "type": "button", "bindings": [ "F1" ] },
-  "Compare": { "type": "button", "bindings": [ "F2" ] },
+  "ShowSecondView": { "type": "button", "bindings": [ "F2" ] },
   "ShowDebugViews": { "type": "button", "bindings": [ "F3" ] },
   "ShowSkybox": { "type": "button", "bindings": [ "F4" ] },
   "ShowOutlines": { "type": "button", "bindings": [ "F5" ] },
```

And the Sandbox:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 		// The old handles are invalid, but in the same scene the ID is the same
 		m_SelectedObject = m_Scene.Find(m_SelectedID);
+		m_SecondCamera = entt::null;  // Chapter 67
 		if (const auto roots = m_Scene.GetRoots(); m_SelectedObject == entt::null && !roots.empty())
 			m_SelectedObject = roots.front();
 	}
...

 		uiManager.SetNextWindowPlace(10.0f, 10.0f, 380.0f, 700.0f);
 		uiManager.StartWindow("Settings");
-		uiManager.Text("F1 stats, F3 debug views");
+		uiManager.Text("F1 stats, F2 second view, F3 debug views");
 		uiManager.SameLine();
 		if (uiManager.Button("Quit"))  // Escape lets go of the selected object instead (Chapter 64)
 			VizEngine::Engine::Get().Quit();
...
 		section("Systems", &Sandbox::DrawSystems);
 		section("Time", &Sandbox::DrawTime);
 		section("Input", &Sandbox::DrawInput);
+		section("Second View", &Sandbox::DrawSecondView);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
 		section("Assets", &Sandbox::DrawAssets);
 		section("Lighting", &Sandbox::DrawLighting);
...
 			DrawDebugViews(uiManager);
 			uiManager.EndWindow();
 		}
+		DrawSecondViewWindow(uiManager);

 		if (m_ShowEngineStats)
 		{
...
 			VizEngine::Engine::Get().HasDebugContext() ? "yes" : "no");
 		uiManager.Separator();

-		// What all views share, and what this one costs (Chapter 67)
+		// What all views share, and what each of them costs (Chapter 67)
 		const auto& shared = *m_SceneRenderer->GetTimer();
 		const auto& window = VizEngine::Engine::Get().GetWindowView();
-		auto row = [&](const char* name, float time)
+		auto row = [&](const char* name, float time, float secondTime)
 		{
-			uiManager.Text("%-13s %8.3f", name, time);
+			if (m_SecondView)
+				uiManager.Text("%-13s %8.3f %8.3f", name, time, secondTime);
+			else
+				uiManager.Text("%-13s %8.3f", name, time);
 		};

-		uiManager.Text("%-13s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName(window));
+		if (m_SecondView)
+			uiManager.Text("%-13s %8s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName(window), m_SceneRenderer->GetRenderPathName(*m_SecondView));
+		else
+			uiManager.Text("%-13s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName(window));

 		// The names that the engine gives to its passes, in the order of a frame
 		for (const char* name : { "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
 			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping", "Debug lines" })
 		{
-			row(name, window.Timer.GetMilliseconds(name));
+			row(name, window.Timer.GetMilliseconds(name), m_SecondView ? m_SecondView->Timer.GetMilliseconds(name) : 0.0f);
 		}
 		uiManager.Separator();
-		row("View", window.Timer.GetTotalMilliseconds());
+		const float second = m_SecondView ? m_SecondView->Timer.GetTotalMilliseconds() : 0.0f;
+		row("View", window.Timer.GetTotalMilliseconds(), second);
 		for (const char* name : { "Atmosphere", "Shadow" })
-			row(name, shared.GetMilliseconds(name));
-		row("Total", shared.GetTotalMilliseconds() + window.Timer.GetTotalMilliseconds());
+			uiManager.Text("%-13s %8.3f", name, shared.GetMilliseconds(name));
+		uiManager.Text("%-13s %8.3f", "Total", shared.GetTotalMilliseconds() + window.Timer.GetTotalMilliseconds() + second);
 		uiManager.Separator();

 		// The stages of the whole frame. It counts all views (Chapter 62)
...
 			uiManager.Text("Another section has changed the picture");
 	}

+	// The same scene in a second picture, from another camera or with another path (Chapter 67)
+	void DrawSecondView(VizEngine::UIManager& uiManager)
+	{
+		uiManager.Checkbox("Show (F2)", &m_ShowSecondView);
+
+		// The camera of the window comes first
+		const auto& registry = m_Scene.GetRegistry();
+		std::vector<entt::entity> cameras = { entt::null };
+		std::vector<const char*> names = { "As in the window" };
+		int camera = 0;
+		for (auto [entity, lens, name] : registry.view<const VizEngine::CameraLens, const VizEngine::Name>().each())
+		{
+			if (entity == m_Scene.GetActiveCamera()) continue;
+			if (entity == m_SecondCamera)
+				camera = static_cast<int>(cameras.size());
+			cameras.push_back(entity);
+			names.push_back(name.Value.c_str());
+		}
+		if (uiManager.Combo("Camera", &camera, names.data(), static_cast<int>(names.size())))
+			m_SecondCamera = cameras[camera];
+
+		const char* const paths[] = { "From the settings", "Forward", "Forward+", "Deferred" };
+		uiManager.Combo("Path", &m_SecondPath, paths, 4);
+	}
+
+	void DrawSecondViewWindow(VizEngine::UIManager& uiManager)
+	{
+		if (!m_SecondView || !m_SecondView->Picture) return;  // Not before the first picture
+
+		uiManager.SetNextWindowPlace(400.0f, 380.0f, 500.0f, 330.0f);
+		uiManager.StartWindow("Second View");
+		const float width = 480.0f;
+		uiManager.Image(reinterpret_cast<void*>(static_cast<uintptr_t>(m_SecondView->Picture->GetID())),
+			width, width * m_SecondView->Height / m_SecondView->Width);
+		uiManager.Text("%s, %d x %d", m_SceneRenderer->GetRenderPathName(*m_SecondView), m_SecondView->Width, m_SecondView->Height);
+		uiManager.EndWindow();
+	}
+
 	// Where a material comes from, and who shares it (Chapter 56b)
 	void DrawMaterialOwner(VizEngine::UIManager& uiManager, entt::entity entity, std::shared_ptr<VizEngine::Material>& surface)
 	{
...
 					GetAspectRatio(), m_SceneRenderer);  // Chapter 61
 			}, RunWhenStopped);
 		runtime.AddSystem("Picture", Phase::LateUpdate, [this](Scene&, float) { UpdatePicture(); }, RunWhenStopped);
+		runtime.AddSystem("Second View", Phase::LateUpdate, [this](Scene&, float) { UpdateSecondView(); }, RunWhenStopped);  // Chapter 67
 	}

 	// What the renderer needs to know (Chapter 43)
...
 		VizEngine::Engine::Get().GetWindowView().SelectedObject = m_SelectedObject;  // Chapter 67
 	}

+	// The camera of the second view, and its size (Chapter 67)
+	void UpdateSecondView()
+	{
+		auto& engine = VizEngine::Engine::Get();
+		if (m_ShowSecondView && !m_SecondView)
+			m_SecondView = &engine.AddView("Second view", 640, 360);
+		if (!m_ShowSecondView && m_SecondView)
+		{
+			engine.RemoveView(*m_SecondView);
+			m_SecondView = nullptr;
+		}
+		if (!m_SecondView) return;
+
+		if (m_SecondPath > 0)
+			m_SecondView->Path = static_cast<VizEngine::RenderPathType>(m_SecondPath - 1);
+		else
+			m_SecondView->Path.reset();
+
+		// With the camera of the window it also gets its size. Only then the GPU times can be compared
+		entt::entity camera = m_SecondCamera;
+		const bool isOther = m_Scene.GetRegistry().valid(camera) && m_Scene.GetRegistry().all_of<VizEngine::CameraLens>(camera);
+		if (!isOther)
+			camera = m_Scene.GetActiveCamera();
+		m_SecondView->Width = isOther ? 640 : m_WindowWidth;
+		m_SecondView->Height = isOther ? 360 : m_WindowHeight;
+		if (camera != entt::null && m_SecondView->Height > 0)
+			m_SecondView->ActiveCamera = m_Scene.GetCamera(camera, static_cast<float>(m_SecondView->Width) / m_SecondView->Height);
+	}
+
 	// What used to be in OnEvent(). The keys are in assets/input.json (Chapter 64)
 	void UpdateHotkeys()
 	{
...
 		toggle("ShowOutlines", m_EnableOutlines);
 		toggle("ShowShapes", m_ShowAllShapes);

+		toggle("ShowSecondView", m_ShowSecondView);
 		toggle("FreezeCulling", engine.GetWindowView().FreezeCulling);

 		bool paused = engine.GetClock().IsPaused();
...
 	float m_SmallLightRange = 2.5f;
 	int m_GridCubeCount = 0;           // Chapter 62

+	// Second view (Chapter 67)
+	bool m_ShowSecondView = false;
+	entt::entity m_SecondCamera = entt::null;  // Null: the one of the window
+	int m_SecondPath = 0;                      // 0: the one from the settings
+	VizEngine::RenderView* m_SecondView = nullptr;  // Belongs to the engine
+
 	// Shadow map, normals, occlusion and other textures (Chapter 50)
 	bool m_ShowDebugViews = false;

```

**The system "Second View" runs in `LateUpdate`**, like "Picture". At that time, everything has moved, and the engine is about to draw.

**The size depends on the camera.** With another camera, a small picture is enough. With the camera of the window, the view gets the size of the window too, and the panel only shows it smaller. Then both views do exactly the same work, and you can compare their times. This is the comparison of **Chapter 50** again, but now each side is a complete picture.

**`m_SecondCamera` is set to null when a scene was loaded**, because it is an entity of the old one.


---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Sandbox.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Sandbox
```

There are no new tests, because everything here needs a window.

### Check it

1. **The second view.** Press **F2**. A panel shows the street through the camera of the window. Open **Second View** in the settings, and choose **Camera Above**.
2. **Each one has its own reflections.** Fly around. The wet places on the ground reflect the houses in both pictures, and moving in the window changes nothing in the panel.
3. **Look at yourself.** With **Camera Above** in the panel, open **Culling**, and press **F7**. The panel shows the yellow lines around your view, and it still has all objects. Now fly away with the window: there, everything outside of the lines is missing.

   ![The street in the window, and the panel with the same street from above. There, yellow lines mark the part that the window sees](../images/67-frozen.png)

   In **Chapter 62**, you had to fly out of your own view to see this. And the picture that you flew with was the one with the holes.
4. **Two paths.** Choose the camera **As in the window** and the path **Deferred**. Both pictures look the same. Press **F1**, and you see the times of both:

   ![The window with Forward+, the panel with Deferred, and a table with the GPU times of both views](../images/67-two-paths.png)
5. **The size.** Pull at the window while the second view is open. With the camera of the window, its picture follows.
6. **Another scene.** Load the scene again in **Scene**. The panel stays, and shows the camera of the window.

---

## What Does It Cost?

Measured in a release build with an RTX 5080 at 1280 x 720.

**The window alone** costs as much as before. Forward+ needs 0.74 ms on the GPU after this chapter, and 0.75 ms before it. Deferred needs 0.69 ms both times. The CPU needs 0.80 ms for a frame, before and after.

**A second view of the same size costs nearly as much as the first.** Only the shadow map and the sky are free. With Deferred, it also needs 76 MB of memory for its textures. At 1920 x 1080 it would be about 170 MB, if you go by the number of pixels.

This is why the panel is small when it can be.

---

## Limits of the Method

- **All views show the active scene.** `Render()` could take another one, but the engine does not offer it.
- **All views have the same quality.** You cannot switch SSAO off in the small one only.
- **All views share the debug lines.** That is what we wanted for the frozen view. But a line that is meant for one picture is also in the others.
- **The camera of the window shows no frustum.** `DrawEntityShapes()` leaves out the active camera, because in its own picture you would only see lines at the edge. In the second view, you would like to see it.
- **The heatmap of the tiles is a switch of the path.** If two views use Forward+, both show it.
- **The panel has a fixed size.** If you pull it larger, there is empty space around the picture.
- **Every view draws at full speed.** A monitor in a corner of the screen could live with every second frame.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The panel does not appear, or its picture stands still | The view got no camera in this frame | Set `ActiveCamera` in each frame, in a system or in `OnUpdate()` |
| The second picture is in the window, and the panel is black | The target was bound before the bloom | Bind it just before tone mapping |
| Garbage or a crash when the second view is closed | The texture was deleted before ImGui has drawn it | `RemoveView()`, which waits for one frame |
| The outline is on another object after a scene was loaded | An entity from the old scene | Set it to `entt::null` in `OnSceneLoaded()` |
| The times of a new view are all 0 | The timer shows averages over half a second | Wait |
| The frame rate goes down when both views use another path | A texture is made again in each frame, because two views take turns with it | Look for a size or a texture that is still in the pass, and move it into the view |
| Reflections of things that are not there | Two views share one last frame, or nobody called `ForgetLastFrame()` | One `SSRHistory` per view |

---

## Milestone

**Chapter 67 Complete — Views**

At this point, your engine has:

**A renderer without a size.** It has shaders and settings, and draws whatever picture you give it.

**Views** with a camera, a target and a memory of their own, as many as your GPU can take.

**A clear answer for each new texture**: shared, per scene, per view, or history.

**A second picture in the Sandbox**, that shows your own camera from outside.

---

## Exercises

1. **An outline in both.** The object that you select in the settings has an outline only in the window. Give it one in the second view too, and let a checkbox decide. *Check:* select the cube, and switch the checkbox on and off. Only the panel changes.
2. **Every second frame.** Draw the second view only in every second frame. If you simply set no camera, something is missing in its picture. Find out what, and find the line that is responsible. *Check:* the row "View" in the statistics does not help you here, so look at the frame rate without VSync. It goes up, and the panel still has its reflections.
3. **A screen in the street.** `Picture` is a normal texture. Put a flat cube into the scene, give it a new `Material` without other textures, and use the picture of the second view as its `BaseColorTexture`. Choose a camera for the second view that does not see the cube, because a texture cannot be read while somebody draws into it. *Check:* the cube shows the street from above. Move the duck, and it also moves on the cube. The colors are too pale at first, and the reason is in the last lines of `tonemapping.shader`. On some sides, the picture is upside down. Find out why.

---

## What's Next

The panel in the Sandbox is a real picture of the scene, next to the settings, in one window. If you squint a little, it looks like an editor. But it is a program for showing effects, its panels lie on top of each other, and it can edit exactly one project: itself.

**Chapter 67b: The Editor Program** starts a new one, with panels that you can dock, and a viewport with a camera of its own.

> **Next:** [Chapter 67b: The Editor Program](67b_TheEditorProgram.md)

> **Previous:** [Chapter 66g: Bringing It to Life](66g_BringingItToLife.md)

> **Index:** [Table of Contents](INDEX.md)
