\newpage

# Chapter 72b: Previews

The asset browser shows what is in your files: a duck looks like a duck, and brick like brick. For that, the engine learns to draw more than one scene in a frame, and the editor gets a small photo studio.

---

## Introduction

Open the folder `materials` in the asset browser:

![The folder materials before this chapter: every tile has the same icon, a palette](../images/72b-before.png)

Which of them is the light plaster? You know it only if the author has chosen a good name. For models it is the same. You drag one after the other into the scene, look at it, and press Escape.

A picture in each tile would help. But who draws it? The object of the picture is in no scene, and it must not be in yours. It needs a scene of its own, with its own light. And our renderer draws one scene per frame.

**This chapter's solution** has two halves. In the engine, we go through `SceneRenderer` and take out everything that belongs to a single scene. In the editor, we build a studio: an empty scene with a sun, a sky and a camera. One asset after the other goes in, and we keep a picture of each.

The idea to keep from this chapter:

> **What belongs to one scene is kept with that scene, not in the renderer.**

It is the sentence of **Chapter 67** again. There, it was about one picture.

---

## What We're Building

![The editor with a search for all models. The tiles show a duck, two vases with flowers, a bottle and spheres of stone](../images/72b-models.png)

| Class / File | Description |
|---|---|
| **SceneState** | Lights, shadow map, computed sky and counts of one scene. |
| **ExtraScene** | A scene that the engine draws besides the active one. |
| **ShadowPass**, **SceneRenderer** update | Work with the state that they get. |
| **RenderView** update | Knows its scene, and can have a plain background. |
| **Engine** update | `AddScene()`, `RemoveScene()`, and a view of another scene. |
| **Studio** | Puts one asset into a scene, always in the same size and light, and finds the place for the camera. |
| **PreviewList** | Which pictures we have, and which one is next. |
| **Previews** | Makes one picture after the other while you do nothing. |
| **Texture** update | `ReadPixels()`. |
| **AssetPanel** update | Pictures in the tiles, two options, and a mode to turn an object. |

---

## Background

### One renderer or two?

The simple way would be a second `SceneRenderer`. It has everything it needs, and it does not know the first one. But it would also load all shaders again, and have settings of its own. If you switch the quality to "Low", which one do you mean?

What does the renderer really need once per scene? Let us sort its members:

| Members of `SceneRenderer` | Kind |
|---|---|
| Shaders, render paths, effects, settings | Once for everything |
| Depth, colors, last frame, times of the GPU | Once per picture. In `RenderView` since **Chapter 67** |
| List of lights, shadow map, tables of the computed sky, counts | Once per scene |

The last row is the work of this chapter. Large engines have the same three groups. The Unreal Editor has an `FScene` for each preview window, and Godot calls it a scenario.

### Why not overwrite it?

We could also draw the first scene, then write the lights of the second one over it. In OpenGL, this even works most of the time, because the driver makes copies in secret when we change a buffer that the GPU still needs. We do not want to rely on it. The driver has to guess, and newer interfaces do not help you at all: there, the GPU would read the new lights for the old picture. The computed sky would also be slow, since it calculates its tables again each time the sun changes.

### When is a picture made?

Drawing one is fast. Loading the file is not. Measured with a Sandbox that has all sample models, together 64 models, prefabs and materials:

| | All 64 | The slowest one |
|---|---|---|
| Loading | 2.1 s | 497 ms, `FlightHelmet.gltf` |
| Drawing at 256 x 256 | 42 ms | 1.6 ms |

A file is loaded on the main thread, so the editor stands still in that time. We make this as rare as possible with three rules. Only assets that you *see* get a picture. Only one is made per frame. And only while you do nothing.

```mermaid
flowchart LR
    A[Tile is visible] --> B{Picture there<br/>and not too old?}
    B -- yes --> C[Show it]
    B -- no --> D[Show icon,<br/>remember the wish]
    D --> E{Quiet for 0.3 s?}
    E -- yes --> F[Studio: load,<br/>place, draw]
    F --> G[Copy the picture<br/>in the next frame]
    G --> C
```

---

## Step 1: What Belongs to One Scene

We begin with the shadow map. `ShadowPass` had a shader, which is good for all scenes, and a map, which is not. The map goes into a struct, and the pass gets it with each call:

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.h`:**

```diff
 	struct DirectionalLight;

 	/**
+	 * The shadow map of one scene (Chapter 72b).
+	 */
+	struct ShadowTargets
+	{
+		std::shared_ptr<Texture> Map;
+		std::shared_ptr<Framebuffer> Target;
+		ShadowData Last;  // What Process() returned last. Not valid before the first shadow map (Chapter 61)
+	};
+
+	/**
 	 * Generates a shadow map from a directional light's perspective.
 	 * Produces a ShadowData struct containing the depth texture and light-space matrix.
 	 */
...

 		/**
 		 * Render the scene from the light's perspective to generate shadow map.
+		 * @param targets Of this scene. Process() makes the textures when it needs them (Chapter 72b)
 		 * @param scene The scene to render
 		 * @param casters The objects that can throw a shadow into the map, all with a mesh (Chapter 62)
 		 * @param light The directional light to cast shadows from
...
 		 * @param drawInstanced False when instanced objects are not drawn, so they cast no shadow
 		 * @return ShadowData with the depth texture and light-space matrix
 		 */
-		ShadowData Process(Scene& scene, const std::vector<entt::entity>& casters,
+		ShadowData Process(ShadowTargets& targets, Scene& scene, const std::vector<entt::entity>& casters,
 		                   const DirectionalLight& light, Renderer& renderer, bool drawInstanced = true);

 		/**
...
 		 */
 		void SetResolution(int resolution) { m_Resolution = resolution; }
 		int GetResolution() const { return m_Resolution; }
-		std::shared_ptr<Texture> GetShadowMap() const { return m_ShadowMapDepth; }
-
-		/**
-		 * What Process() returned last. Not valid before the first shadow map (Chapter 61).
-		 */
-		const ShadowData& GetLastResult() const { return m_LastResult; }

 	private:
-		bool CreateShadowMap();
+		bool CreateShadowMap(ShadowTargets& targets) const;

-		std::shared_ptr<Framebuffer> m_ShadowMapFramebuffer;
-		std::shared_ptr<Texture> m_ShadowMapDepth;
 		std::shared_ptr<Shader> m_ShadowDepthShader;
 		std::shared_ptr<Shader> m_InstancedShadowDepthShader;  // Chapter 35

-		ShadowData m_LastResult;  // Chapter 61
 		int m_Resolution;
 		bool m_IsValid = false;
 	};
```

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 	ShadowPass::ShadowPass(int resolution)
 		: m_Resolution(resolution)
 	{
-		if (!CreateShadowMap())
-			return;
-
 		// Load shadow depth shader. The Shader constructor throws on failure, so catch it here:
 		// without it the scene still renders, just without shadows.
 		try
...
 		VP_CORE_INFO("ShadowPass created: {}x{}", resolution, resolution);
 	}

-	bool ShadowPass::CreateShadowMap()
+	bool ShadowPass::CreateShadowMap(ShadowTargets& targets) const
 	{
 		// Create depth texture for shadow map
-		m_ShadowMapDepth = std::make_shared<Texture>(
+		targets.Map = std::make_shared<Texture>(
 			m_Resolution, m_Resolution,
 			GL_DEPTH_COMPONENT24,
 			GL_DEPTH_COMPONENT,
...
 		);

 		// Configure for shadow sampling
-		m_ShadowMapDepth->SetWrap(GL_CLAMP_TO_BORDER, GL_CLAMP_TO_BORDER);
+		targets.Map->SetWrap(GL_CLAMP_TO_BORDER, GL_CLAMP_TO_BORDER);
 		float borderColor[] = { 1.0f, 1.0f, 1.0f, 1.0f };
-		m_ShadowMapDepth->SetBorderColor(borderColor);
+		targets.Map->SetBorderColor(borderColor);

 		// Create depth-only framebuffer
-		m_ShadowMapFramebuffer = std::make_shared<Framebuffer>(m_Resolution, m_Resolution);
-		m_ShadowMapFramebuffer->AttachDepthTexture(m_ShadowMapDepth);
-		m_ShadowMapDepth->SetName("Shadow map");
-		m_ShadowMapFramebuffer->SetName("Shadow");
+		targets.Target = std::make_shared<Framebuffer>(m_Resolution, m_Resolution);
+		targets.Target->AttachDepthTexture(targets.Map);
+		targets.Map->SetName("Shadow map");
+		targets.Target->SetName("Shadow");

-		if (!m_ShadowMapFramebuffer->IsComplete())
+		if (!targets.Target->IsComplete())
 		{
 			VP_CORE_ERROR("ShadowPass: Framebuffer not complete!");
 			return false;
...
 		return true;
 	}

-	ShadowData ShadowPass::Process(Scene& scene, const std::vector<entt::entity>& casters,
+	ShadowData ShadowPass::Process(ShadowTargets& targets, Scene& scene, const std::vector<entt::entity>& casters,
 	                               const DirectionalLight& light, Renderer& renderer, bool drawInstanced)
 	{
 		ShadowData result;
...
 		}

 		// Here and not in SetResolution(), so that no pass and no debug view sees an empty map (Chapter 55b)
-		if (m_ShadowMapDepth->GetWidth() != m_Resolution && !CreateShadowMap())
+		if ((!targets.Map || targets.Map->GetWidth() != m_Resolution) && !CreateShadowMap(targets))
 		{
 			m_IsValid = false;
 			return result;
...

 		renderer.PushViewport();

-		m_ShadowMapFramebuffer->Bind();
+		targets.Target->Bind();
 		renderer.SetViewport(0, 0, m_Resolution, m_Resolution);
 		renderer.ClearDepth();

...

 		renderer.DisableDepthClamp();
 		renderer.DisablePolygonOffset();
-		m_ShadowMapFramebuffer->Unbind();
+		targets.Target->Unbind();
 		renderer.PopViewport();

-		result.ShadowMap = m_ShadowMapDepth;
+		result.ShadowMap = targets.Map;
 		result.LightSpaceMatrix = lightSpaceMatrix;
 		result.Valid = true;
-		m_LastResult = result;
+		targets.Last = result;
 		return result;
 	}

```

The map is now made when the first shadow is drawn. A scene without a sun never has one.

Next to it come the other members from the last row of our table:

**Create `VizEngine/src/VizEngine/Renderer/SceneState.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SceneState.h
// Chapter 72b: Previews — everything that belongs to one scene: its lights, its shadow map, its computed sky.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/OpenGL/GPUTimer.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "LightManager.h"
#include "ShadowPass.h"
#include "SkyAtmosphere.h"
#include <entt/entity/entity.hpp>
#include <memory>
#include <vector>

namespace VizEngine
{
	/**
	 * What SceneRenderer keeps for one scene. RenderView does the same for one picture (Chapter 67).
	 * With only one for all scenes, the lights of the second scene would replace those of the first one,
	 * before the GPU has drawn it.
	 */
	struct VizEngine_API SceneState
	{
		SceneState() = default;
		SceneState(const SceneState&) = delete;
		SceneState& operator=(const SceneState&) = delete;

		LightManager Lights;
		ShadowTargets Shadow;
		std::unique_ptr<SkyAtmosphere> Atmosphere;  // Only for a scene that computes its sky

		// Of the last frame
		std::vector<entt::entity> ShadowCasters;    // In the box of the sun
		size_t ObjectCount = 0;
		DrawCount ShadowDrawn;
		bool IsUsingIBL = false;
		size_t EnvironmentCount = 0;                // Active ones

		GPUTimer Timer;                             // Shadows and the computed sky
	};
}
```

`EnvironmentCount` looks harmless. The renderer warns if a scene has two active environments, and it remembers the number so that it does so only once. With two scenes and one number, the warning would come in every frame.

`Atmosphere` is a pointer, because the class creates its textures and loads its shaders at once. A scene without a computed sky should not pay for that.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/ForwardPlusRenderPath.h
     src/VizEngine/Renderer/DeferredRenderPath.h
     src/VizEngine/Renderer/RenderView.h
+    src/VizEngine/Renderer/SceneState.h
     src/VizEngine/Renderer/SceneRenderer.h
     src/VizEngine/Renderer/LightManager.h
     src/VizEngine/Renderer/DebugDraw.h
```

The renderer keeps the state of the active scene, and its functions get a reference to it. That is most of the change below: `m_LightManager->` becomes `state.Lights.`

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class FullscreenQuad;
 	class PBRMaterial;
 	class Skybox;
-	class SkyAtmosphere;
 	struct GraphicsSettings;
 	struct Environment;
 	struct Atmosphere;
 	struct PostProcessing;
 	struct RenderView;
+	struct SceneState;

 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
...
 		bool GetEnableNormalMaps() const { return m_EnableNormalMaps; }

 		// In the last frame. The switch alone is not enough, the scene also needs a sky (Chapter 58b)
-		bool IsUsingIBL() const { return m_IsUsingIBL; }
+		bool IsUsingIBL() const;

 		// Game time in seconds. Without it, the stars do not twinkle (Chapter 63)
 		void SetTime(double seconds) { m_Time = seconds; }

-		// Lights of the last frame. To change a light, change its components in the scene (Chapter 52)
-		LightManager* GetLightManager() { return m_LightManager.get(); }
-		const LightManager* GetLightManager() const { return m_LightManager.get(); }  // Chapter 61
+		// Lights of the active scene in the last frame. To change a light, change its components in the scene (Chapter 52)
+		LightManager* GetLightManager();
+		const LightManager* GetLightManager() const;  // Chapter 61
+		const ShadowData& GetShadow() const;          // Chapter 72b

 		// Outlines (Chapter 71). Colors and width are in SelectionPass::Look
 		void SetEnableOutlines(bool enable) { m_EnableOutlines = enable; }
...

 		// Shadow pass access
 		ShadowPass* GetShadowPass() { return m_ShadowPass.get(); }
-		const ShadowPass* GetShadowPass() const { return m_ShadowPass.get(); }  // Chapter 61

 		// Debug lines (Chapter 61). What they show comes from DebugDraw
 		DebugLinePass* GetDebugLines() { return m_DebugLines.get(); }
...
 		void SetEnableCulling(bool enable) { m_EnableCulling = enable; }
 		bool GetEnableCulling() const { return m_EnableCulling; }

-		// In the last frame, without instanced objects
-		size_t GetObjectCount() const { return m_ObjectCount; }
-		size_t GetShadowCasterCount() const { return m_ShadowCasters.size(); }
-		const DrawCount& GetShadowDrawn() const { return m_ShadowDrawn; }  // For all views together (Chapter 71c)
+		// Of the active scene in the last frame, without instanced objects
+		size_t GetObjectCount() const;
+		size_t GetShadowCasterCount() const;
+		const DrawCount& GetShadowDrawn() const;  // For all views together (Chapter 71c)

 		// The timer of the engine. May be null
 		void SetCPUTimer(CPUTimer* timer) { m_CPUTimer = timer; }
...
 		bool GetEnableSSR() const { return m_EnableSSR; }
 		SSREffect* GetSSR() { return m_SSR.get(); }

-		// GPU times of what all views share: shadows and the computed sky. The rest is in RenderView::Timer (Chapter 67)
-		const GPUTimer* GetTimer() const { return m_Timer.get(); }
+		// GPU times of what all views of the active scene share: shadows and the computed sky. The rest is in RenderView::Timer (Chapter 67)
+		const GPUTimer* GetTimer() const;

 	private:
 		/**
 		 * Everything after the shadow pass, for one view (Chapter 67).
 		 */
-		void RenderPicture(RenderView& view, Scene& scene, Renderer& renderer, const ShadowData& shadowData,
+		void RenderPicture(RenderView& view, Scene& scene, SceneState& state, Renderer& renderer, const ShadowData& shadowData,
 			const Environment& environment, const PostProcessing& look);

 		/**
 		 * All objects with a mesh whose box is at least partly inside (Chapter 62).
 		 */
-		std::vector<entt::entity> CollectVisible(const Scene& scene, const Frustum& frustum);
+		std::vector<entt::entity> CollectVisible(const Scene& scene, SceneState& state, const Frustum& frustum);

 		/**
 		 * The lists of a view, without what it hides (Chapter 71c).
 		 */
-		void CollectObjects(RenderView& view, const Scene& scene, const Frustum& frustum);
+		void CollectObjects(RenderView& view, const Scene& scene, SceneState& state, const Frustum& frustum);

 		void DrawCullingShapes(const RenderView& view, const Scene& scene, const Frustum& frustum) const;

 		/**
 		 * The entity that decides how the picture looks, or entt::null (Chapter 58b).
 		 */
-		entt::entity FindEnvironment(const Scene& scene);
+		entt::entity FindEnvironment(const Scene& scene, SceneState& state);

 		/**
 		 * Replace the sky of the environment by a computed one, and change the light of the sun
 		 * to what arrives at the ground (Chapter 58c).
 		 */
-		void ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, Renderer& renderer);
+		void ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, SceneState& state, Renderer& renderer);

 		/**
 		 * Get a path that works, and create it the first time. Changes the type to Forward if the
...
 		std::unique_ptr<GridPass> m_Grid;                    // Chapter 71b
 		std::unique_ptr<IconPass> m_Icons;

-		// Culling (Chapter 62). The list is made again in each frame
-		std::vector<entt::entity> m_ShadowCasters;   // In the box of the sun
-		size_t m_ObjectCount = 0;
-		DrawCount m_ShadowDrawn;                     // Chapter 71c
-		bool m_EnableCulling = true;
+		std::unique_ptr<SceneState> m_ActiveState;           // Chapter 72b
+
+		bool m_EnableCulling = true;                         // Chapter 62
 		CPUTimer* m_CPUTimer = nullptr;

 		RenderPathType m_CurrentPathType = RenderPathType::ForwardPlus;  // Chapter 50
-		std::unique_ptr<GPUTimer> m_Timer;                             // Chapter 50

 		// Shared rendering resources
 		std::shared_ptr<PBRMaterial> m_PBRMaterial;
...
 		std::shared_ptr<Texture> m_BRDFLut;
 		bool m_UseIBL = true;
 		bool m_EnableNormalMaps = true;
-		bool m_IsUsingIBL = false;
-
-		// Lights (Chapter 44: owned by LightManager)
-		std::unique_ptr<LightManager> m_LightManager;

 		std::unique_ptr<Skybox> m_Skybox;  // Chapter 58b
-		std::unique_ptr<SkyAtmosphere> m_SkyAtmosphere;  // Chapter 58c
 		bool m_ShowSkybox = true;
 		double m_Time = 0.0;               // Chapter 63
-		size_t m_EnvironmentCount = 0;     // Active ones in the last frame

 		// Outlines and clicks (Chapter 71)
 		std::unique_ptr<SelectionPass> m_Selection;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "PostProcessPipeline.h"
 #include "PBRMaterial.h"
 #include "LightManager.h"
+#include "SceneState.h"
 #include "Sky.h"
 #include "Skybox.h"
-#include "SkyAtmosphere.h"
 #include "VizEngine/OpenGL/CubemapUtils.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/FullscreenQuad.h"
-#include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/Bounds.h"
 #include "VizEngine/Core/Camera.h"
...
 		// Create the outline of the selected entities (Chapter 71)
 		m_Selection = std::make_unique<SelectionPass>();

-		// Create light manager (Chapter 44)
-		m_LightManager = std::make_unique<LightManager>();
-
-		// Create GPU timer (Chapter 50)
-		m_Timer = std::make_unique<GPUTimer>();
+		// Create what belongs to the active scene, such as its lights (Chapter 72b)
+		m_ActiveState = std::make_unique<SceneState>();

 		// Create the skybox and the table for IBL (Chapter 58b)
 		m_BRDFLut = CubemapUtils::GenerateBRDFLUT(512);
...
 		{
 			VP_CORE_ERROR("SceneRenderer: The sky stays invisible: {}", e.what());
 		}
-
-		// Create the computed sky (Chapter 58c)
-		m_SkyAtmosphere = std::make_unique<SkyAtmosphere>();

 		// Load the shaders for objects (Chapter 65b)
 		if (auto shader = LoadShader("resources/shaders/defaultlit.shader"))
...
 	SceneRenderer::SceneRenderer(SceneRenderer&&) noexcept = default;
 	SceneRenderer& SceneRenderer::operator=(SceneRenderer&&) noexcept = default;

+	// These answer for the active scene (Chapter 72b)
+	bool SceneRenderer::IsUsingIBL() const { return m_ActiveState->IsUsingIBL; }
+	LightManager* SceneRenderer::GetLightManager() { return &m_ActiveState->Lights; }
+	const LightManager* SceneRenderer::GetLightManager() const { return &m_ActiveState->Lights; }
+	const ShadowData& SceneRenderer::GetShadow() const { return m_ActiveState->Shadow.Last; }
+	size_t SceneRenderer::GetObjectCount() const { return m_ActiveState->ObjectCount; }
+	size_t SceneRenderer::GetShadowCasterCount() const { return m_ActiveState->ShadowCasters.size(); }
+	const DrawCount& SceneRenderer::GetShadowDrawn() const { return m_ActiveState->ShadowDrawn; }
+	const GPUTimer* SceneRenderer::GetTimer() const { return &m_ActiveState->Timer; }
+
 	void SceneRenderer::Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer)
 	{
 		// Without a camera or an area there is no picture in this frame. The last one is too old then (Chapter 67)
...
 				view->ForgetLastFrame();
 		}
 		if (pictures.empty()) return;
+		SceneState& state = *m_ActiveState;  // Chapter 72b

 		// =====================================================================
 		// 0. Collect the lights of the scene (Chapter 52), upload them before any pass (Chapter 44)
 		// =====================================================================
-		m_LightManager->Collect(scene);
-		m_LightManager->Upload();
-		m_LightManager->Bind(0);
+		state.Lights.Collect(scene);
+		state.Lights.Upload();
+		state.Lights.Bind(0);

 		// Without an environment: black, no light from a sky, and the default values (Chapter 58b)
 		Environment environment;
 		environment.Background = glm::vec3(0.0f);
 		PostProcessing look;
 		const auto& registry = scene.GetRegistry();
-		if (const entt::entity entity = FindEnvironment(scene); entity != entt::null)
+		if (const entt::entity entity = FindEnvironment(scene, state); entity != entt::null)
 		{
 			environment = registry.get<Environment>(entity);
 			if (const auto* found = registry.try_get<PostProcessing>(entity))
 				look = *found;
-			if (const auto* atmosphere = registry.try_get<Atmosphere>(entity); atmosphere && m_SkyAtmosphere->IsValid())
-				ApplyAtmosphere(*atmosphere, environment, renderer);
+			if (const auto* atmosphere = registry.try_get<Atmosphere>(entity))
+				ApplyAtmosphere(*atmosphere, environment, state, renderer);
 		}
 		const Sky* sky = environment.SkyPtr.get();
-		m_IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();
+		state.IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();

 		// =====================================================================
 		// Find the objects that the cameras and the sun can see (Chapter 62). This comes before the first
 		// picture, because the debug lines are the same for all of them (Chapter 67)
 		// =====================================================================
-		const bool drawShadows = m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight();
+		const bool drawShadows = m_ShadowPass && m_ShadowPass->IsValid() && state.Lights.HasDirectionalLight();
 		{
 			CPUTimer::Scope scope(m_CPUTimer, "Object culling");

...
 				if (!view->FreezeCulling)
 					view->CullingView = view->ActiveCamera->GetProjectionMatrix() * view->ActiveCamera->GetViewMatrix();
 				const Frustum cameraView(view->CullingView);
-				CollectObjects(*view, scene, cameraView);
+				CollectObjects(*view, scene, state, cameraView);
 				DrawCullingShapes(*view, scene, cameraView);
 			}

 			// An object between the sun and the box still throws a shadow into it (Chapter 35), so no near plane
-			m_ShadowCasters.clear();
+			state.ShadowCasters.clear();
 			if (drawShadows)
-				m_ShadowCasters = CollectVisible(scene, Frustum(m_ShadowPass->ComputeLightSpaceMatrix(m_LightManager->GetDirectionalLight()), false));
+				state.ShadowCasters = CollectVisible(scene, state, Frustum(m_ShadowPass->ComputeLightSpaceMatrix(state.Lights.GetDirectionalLight()), false));
 		}

 		// =====================================================================
...
 		const DrawCount before = renderer.GetDrawn();
 		if (drawShadows)
 		{
-			GPUTimer::Scope scope(m_Timer.get(), "Shadow");
-			shadowData = m_ShadowPass->Process(scene, m_ShadowCasters, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
-		}
-		m_ShadowDrawn = renderer.GetDrawn() - before;
+			GPUTimer::Scope scope(&state.Timer, "Shadow");
+			shadowData = m_ShadowPass->Process(state.Shadow, scene, state.ShadowCasters, state.Lights.GetDirectionalLight(), renderer, drawInstanced);
+		}
+		state.ShadowDrawn = renderer.GetDrawn() - before;

 		// =====================================================================
 		// The rest of the frame, once per view (Chapter 67)
...
 			// Around all passes of the view, so that a tool shows which picture they belong to
 			renderer.PushDebugGroup(view->Name);
 			const DrawCount start = renderer.GetDrawn();
-			RenderPicture(*view, scene, renderer, shadowData, environment, look);
+			RenderPicture(*view, scene, state, renderer, shadowData, environment, look);
 			view->Drawn = renderer.GetDrawn() - start;
 			renderer.PopDebugGroup();

 			view->Timer.EndFrame();
 			view->ActiveCamera.reset();
 		}
-		m_Timer->EndFrame();
-	}
-
-	std::vector<entt::entity> SceneRenderer::CollectVisible(const Scene& scene, const Frustum& frustum)
+		state.Timer.EndFrame();
+	}
+
+	std::vector<entt::entity> SceneRenderer::CollectVisible(const Scene& scene, SceneState& state, const Frustum& frustum)
 	{
 		std::vector<entt::entity> visible;
-		m_ObjectCount = 0;
+		state.ObjectCount = 0;
 		for (auto [entity, world, object] :
 			scene.GetRegistry().view<const WorldTransform, const MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
 			if (!object.MeshPtr) continue;
-			m_ObjectCount++;
+			state.ObjectCount++;
 			if (!m_EnableCulling || frustum.Intersects(object.MeshPtr->GetBounds(), world.Matrix))
 				visible.push_back(entity);
 		}
 		return visible;
 	}

-	void SceneRenderer::CollectObjects(RenderView& view, const Scene& scene, const Frustum& frustum)
-	{
-		view.VisibleObjects = CollectVisible(scene, frustum);
+	void SceneRenderer::CollectObjects(RenderView& view, const Scene& scene, SceneState& state, const Frustum& frustum)
+	{
+		view.VisibleObjects = CollectVisible(scene, state, frustum);
 		std::erase_if(view.VisibleObjects, [&view](entt::entity entity) { return view.Hidden.contains(entity); });

 		// Without a shader for them, no pass may draw them, or they would leave depth without a color
...
 		}
 	}

-	void SceneRenderer::ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, Renderer& renderer)
-	{
+	void SceneRenderer::ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, SceneState& state, Renderer& renderer)
+	{
+		// Most scenes that are not the active one never need it (Chapter 72b)
+		if (!state.Atmosphere)
+			state.Atmosphere = std::make_unique<SkyAtmosphere>();
+		if (!state.Atmosphere->IsValid()) return;
+
 		// Without a sun it is night, as if the sun were straight below us
 		glm::vec3 toSun(0.0f, -1.0f, 0.0f);
 		glm::vec3 color(0.0f);
 		DirectionalLight light;  // A copy. The light in the scene keeps its values
-		if (m_LightManager->HasDirectionalLight())
-		{
-			light = m_LightManager->GetDirectionalLight();
+		if (state.Lights.HasDirectionalLight())
+		{
+			light = state.Lights.GetDirectionalLight();
 			if (atmosphere.UseTime)  // Chapter 58d
 				light.Direction = -SkyAtmosphere::GetSunDirection(atmosphere);
 			if (glm::length(light.Direction) > 0.0f)
...

 		// No light needs no shadows either
 		if (light.Diffuse == glm::vec3(0.0f))
-			m_LightManager->ClearDirectionalLight();
+			state.Lights.ClearDirectionalLight();
 		else
-			m_LightManager->SetDirectionalLight(light);
-
-		{
-			GPUTimer::Scope scope(m_Timer.get(), "Atmosphere");
-			m_SkyAtmosphere->Update(atmosphere, toSun, color, renderer, *m_FullscreenQuad);
-		}
-		environment.SkyPtr = m_SkyAtmosphere->GetSky();
+			state.Lights.SetDirectionalLight(light);
+
+		{
+			GPUTimer::Scope scope(&state.Timer, "Atmosphere");
+			state.Atmosphere->Update(atmosphere, toSun, color, renderer, *m_FullscreenQuad);
+		}
+		environment.SkyPtr = state.Atmosphere->GetSky();
 		environment.GroundIntensity = 0.0f;  // The computed sky has a ground of its own
 	}

-	entt::entity SceneRenderer::FindEnvironment(const Scene& scene)
+	entt::entity SceneRenderer::FindEnvironment(const Scene& scene, SceneState& state)
 	{
 		// EnTT visits the newest first, so a copy replaces its original
 		const auto environments = scene.GetRegistry().view<const Environment>(entt::exclude<Inactive>);
 		const auto count = static_cast<size_t>(std::distance(environments.begin(), environments.end()));
 		const entt::entity entity = count > 0 ? *environments.begin() : entt::null;

-		if (count > 1 && count != m_EnvironmentCount)
+		if (count > 1 && count != state.EnvironmentCount)
 		{
 			const auto* name = scene.GetRegistry().try_get<Name>(entity);
 			VP_CORE_WARN("{} environments are active, the picture uses only \"{}\"", count, name ? name->Value : "");
 		}
-		m_EnvironmentCount = count;
+		state.EnvironmentCount = count;
 		return entity;
 	}

-	void SceneRenderer::RenderPicture(RenderView& view, Scene& scene, Renderer& renderer, const ShadowData& shadowData,
+	void SceneRenderer::RenderPicture(RenderView& view, Scene& scene, SceneState& state, Renderer& renderer, const ShadowData& shadowData,
 		const Environment& environment, const PostProcessing& look)
 	{
 		Camera& camera = *view.ActiveCamera;
...
 		// A path with a G-buffer writes its own depth and normals (Chapter 47)
 		// SSAO and SSR need depth and normals from one of the two (Chapters 48, 49)
 		const bool useSSAO = m_EnableSSAO && m_SSAO && m_SSAO->IsValid();
-		const bool useSSR = m_EnableSSR && m_IsUsingIBL && m_SSR && m_SSR->IsValid();
+		const bool useSSR = m_EnableSSR && state.IsUsingIBL && m_SSR && m_SSR->IsValid();
 		const bool wantsPrepass = pathReady && (path.NeedsDepthPrepass()
 			|| ((m_EnableDepthPrepass || useSSAO || useSSR) && !path.ProvidesGBufferDepth()));
 		if (wantsPrepass
...
 				passData.PrefilteredMap = environment.SkyPtr->GetPrefilteredMap();
 			}
 			passData.BRDFLut = m_BRDFLut;
-			passData.UseIBL = m_IsUsingIBL;
+			passData.UseIBL = state.IsUsingIBL;
 			passData.IBLIntensity = environment.IBLIntensity;
-			passData.Lights = m_LightManager.get();
+			passData.Lights = &state.Lights;
 			passData.SSAO = useSSAO ? m_SSAO.get() : nullptr;
 			passData.SSR = useSSR ? m_SSR.get() : nullptr;
 			passData.UseNormalMaps = m_EnableNormalMaps;
...
 		if (m_ShowSkybox && environment.SkyPtr)
 		{
 			GPUTimer::Scope scope(&view.Timer, "Sky");
-			if (environment.SkyPtr == m_SkyAtmosphere->GetSky())  // Chapter 58c
-				m_SkyAtmosphere->Render(camera, renderer, *m_FullscreenQuad, m_Time);
+			if (state.Atmosphere && environment.SkyPtr == state.Atmosphere->GetSky())  // Chapter 58c
+				state.Atmosphere->Render(camera, renderer, *m_FullscreenQuad, m_Time);
 			else if (m_Skybox)
 				m_Skybox->Render(camera, *environment.SkyPtr->GetCubemap());
 		}
```

`GetLightManager()`, `GetObjectCount()` and their neighbors keep their names, and speak of the active scene. So the statistics, the Sandbox and the games need no change. Only the shadow map has moved. Two places have asked the pass for it, and now they ask the renderer:

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.cpp`:**

```diff
 		const glm::vec4 color = GetLightColor(sun.Diffuse);
 		input.Lines.Arrow(-5.0f * sun.GetDirection(), glm::vec3(0.0f), color);

-		const ShadowData& shadow = input.Renderer->GetShadowPass()->GetLastResult();
+		const ShadowData& shadow = input.Renderer->GetShadow();
 		if (shadow.Valid)
 			input.Lines.Frustum(shadow.LightSpaceMatrix, color);
 	}
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		const auto& window = VizEngine::Engine::Get().GetWindowView();
 		// Without a sun, the shadow map is the one of an earlier frame
 		if (m_SceneRenderer->GetLightManager()->HasDirectionalLight())
-			show("Shadow map", m_SceneRenderer->GetShadowPass()->GetShadowMap());
+			show("Shadow map", m_SceneRenderer->GetShadow().ShadowMap);
 		// Negative components show black. Deferred has its own normals, see below
 		if (m_SceneRenderer->GetRenderPathType() != VizEngine::RenderPathType::Deferred)
 			show("World normals", window.Prepass.Normals);
```

Build it and start the Sandbox. It must look exactly as before.

---

## Step 2: Several Scenes in One Frame

A second scene is the scene itself, a name and a state:

**Update `VizEngine/src/VizEngine/Renderer/SceneState.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include "VizEngine/Core/Scene.h"
 #include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "LightManager.h"
...
 #include "SkyAtmosphere.h"
 #include <entt/entity/entity.hpp>
 #include <memory>
+#include <string>
 #include <vector>

 namespace VizEngine
...

 		GPUTimer Timer;                             // Shadows and the computed sky
 	};
+
+	/**
+	 * A scene that the engine draws besides the active one, see Engine::AddScene(). No system and no behaviour
+	 * runs in it. Its owner fills Contents, and a view of it shows them.
+	 */
+	struct VizEngine_API ExtraScene
+	{
+		explicit ExtraScene(const std::string& name) : Name(name) {}
+		ExtraScene(const ExtraScene&) = delete;
+		ExtraScene& operator=(const ExtraScene&) = delete;
+
+		std::string Name;
+
+		// It becomes empty when the library of the game is unloaded, because it can contain components of the game
+		Scene Contents;
+
+		SceneState State;
+	};
 }
```

A view now says which scene it shows. It can also have a **backdrop**, a plain color instead of the sky. Why not just leave the sky out? Because metal shows only what is around it. Without a sky, gold is black. So the sky stays and gives its light, and only the background of the picture is replaced:

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff

 namespace VizEngine
 {
+	struct ExtraScene;
+
 	/**
 	 * One picture of a scene. SceneRenderer has the shaders and the settings, which are the same for
 	 * all pictures. Here is what each of them needs for itself.
...
 		int Width;
 		int Height;

+		// Null: the active scene (Chapter 72b)
+		ExtraScene* Source = nullptr;
+
 		// Where we look from, in this frame only. Set it in each frame, or there is no new picture
 		std::optional<Camera> ActiveCamera;

 		std::optional<RenderPathType> Path;           // Instead of the one from the settings
+
+		// Instead of the sky, which still gives its light (Chapter 72b)
+		std::optional<glm::vec3> Backdrop;

 		// These get an outline, together with everything below them (Chapter 71)
 		std::vector<entt::entity> Selected;           // The last one is the main one
```

The lines from `DebugDraw` are meant for the active scene. In the studio, they would go right through the duck:

**Update `VizEngine/src/VizEngine/Renderer/DebugLinePass.h`:**

```diff
 		/**
 		 * Take the lines of this frame, the shared ones and those of the views (Chapter 71b).
 		 * Call it once, before the first picture (Chapter 67).
+		 * @param withShared False for a scene that is not the active one (Chapter 72b)
 		 */
-		void Upload(const std::vector<RenderView*>& views);
+		void Upload(const std::vector<RenderView*>& views, bool withShared);

 		/**
 		 * Draw the lines into the framebuffer that is bound. It must have the size of the view.
```

**Update `VizEngine/src/VizEngine/Renderer/DebugLinePass.cpp`:**

```diff
 		}
 	}

-	void DebugLinePass::Upload(const std::vector<RenderView*>& views)
+	void DebugLinePass::Upload(const std::vector<RenderView*>& views, bool withShared)
 	{
 		// One buffer for all of them. It must not change between two pictures, because the GPU
 		// may not have drawn the first one yet
-		m_AllLines = DebugDraw::GetLines();
+		m_AllLines.clear();
+		if (withShared)
+			m_AllLines = DebugDraw::GetLines();
 		m_SharedCount = static_cast<int>(m_AllLines.size());
 		for (RenderView* view : views)
 		{
```

The renderer takes the state as its last argument:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 		 * Execute the full rendering pipeline for one frame.
 		 * @param views The pictures to draw. One without a camera is left out. The last one leaves its target
 		 *              bound, so the window belongs at the end (Chapter 67)
-		 */
-		void Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer);
+		 * @param state Of this scene. Null for the active one, whose state is here (Chapter 72b)
+		 */
+		void Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer, SceneState* state = nullptr);

 		/**
 		 * Switch the active rendering path at runtime.
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 	const DrawCount& SceneRenderer::GetShadowDrawn() const { return m_ActiveState->ShadowDrawn; }
 	const GPUTimer* SceneRenderer::GetTimer() const { return &m_ActiveState->Timer; }

-	void SceneRenderer::Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer)
+	void SceneRenderer::Render(Scene& scene, const std::vector<RenderView*>& views, Renderer& renderer, SceneState* other)
 	{
 		// Without a camera or an area there is no picture in this frame. The last one is too old then (Chapter 67)
 		std::vector<RenderView*> pictures;
...
 				view->ForgetLastFrame();
 		}
 		if (pictures.empty()) return;
-		SceneState& state = *m_ActiveState;  // Chapter 72b
+		SceneState& state = other ? *other : *m_ActiveState;  // Chapter 72b

 		// =====================================================================
 		// 0. Collect the lights of the scene (Chapter 52), upload them before any pass (Chapter 44)
...
 		// =====================================================================
 		// The rest of the frame, once per view (Chapter 67)
 		// =====================================================================
-		m_DebugLines->Upload(pictures);
+		m_DebugLines->Upload(pictures, other == nullptr);
 		m_Icons->Upload(pictures);
 		for (RenderView* view : pictures)
 		{
...
 			passData.Timer = &view.Timer;
 			passData.LowerHemisphereColor = environment.GroundColor;
 			passData.LowerHemisphereIntensity = environment.GroundIntensity;
+			const glm::vec3 background = view.Backdrop.value_or(environment.Background);  // Chapter 72b
 			for (int i = 0; i < 3; i++)
-				passData.ClearColor[i] = environment.Background[i];
+				passData.ClearColor[i] = background[i];

 			path.Execute(passData);
 		}
...
 		// =====================================================================
 		// 4. Skybox (after opaque so hidden sky is skipped, before transparent so glass blends over it)
 		// =====================================================================
-		if (m_ShowSkybox && environment.SkyPtr)
+		if (m_ShowSkybox && environment.SkyPtr && !view.Backdrop)
 		{
 			GPUTimer::Scope scope(&view.Timer, "Sky");
 			if (state.Atmosphere && environment.SkyPtr == state.Atmosphere->GetSky())  // Chapter 58c
```

The engine owns the scenes, as it owns the views:

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 	class Renderer;
 	class SceneRenderer;
 	struct RenderView;
+	struct ExtraScene;
 	class UIManager;
 	class Event;

...
 		/**
 		 * One more picture of the active scene, which ends in a texture (Chapter 67).
 		 * It belongs to the engine. Give it a camera in each frame, from OnUpdate() or a system.
-		 */
-		RenderView& AddView(const std::string& name, int width, int height);
+		 * @param source Another scene than the active one (Chapter 72b)
+		 */
+		RenderView& AddView(const std::string& name, int width, int height, ExtraScene* source = nullptr);

 		/**
 		 * The reference is invalid after this. A game that has added a view removes it at its end.
 		 */
 		void RemoveView(RenderView& view);
+
+		/**
+		 * An empty scene besides the active one, for a picture of something that is not in the game (Chapter 72b).
+		 * It belongs to the engine. Only views show it, see AddView().
+		 */
+		ExtraScene& AddScene(const std::string& name);
+
+		/** Its views go too. */
+		void RemoveScene(ExtraScene& scene);

 		/**
 		 * Get the measured time (seconds) since the last frame. It ignores pause, scale and limit.
...
 		// What the views remember belongs to a scene that is gone (Chapter 67)
 		void ForgetLastFrames();

-		// A new renderer at the same address, because somebody can have a pointer to it (Chapter 66e)
+		// Nothing from the game may be left when its library goes. A new renderer at the same address, because somebody can have a pointer to it (Chapter 66e)
 		void RenewSceneRenderer();

 		// Settings (Chapter 55b)
...
 		std::unique_ptr<RenderView> m_WindowView;
 		std::vector<std::unique_ptr<RenderView>> m_Views;
 		std::vector<std::unique_ptr<RenderView>> m_RemovedViews;  // Until the UI has drawn their pictures
+		std::vector<std::unique_ptr<ExtraScene>> m_ExtraScenes;   // Chapter 72b

 		CPUTimer m_CPUTimer;  // Chapter 62
 		GameClock m_Clock;    // Chapter 63
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Renderer/MaterialFactory.h"
 #include "Renderer/RenderView.h"
 #include "Renderer/SceneRenderer.h"
+#include "Renderer/SceneState.h"

 #include <glad/glad.h>
 #include <GLFW/glfw3.h>
...
 		return *m_WindowView;
 	}

-	RenderView& Engine::AddView(const std::string& name, int width, int height)
+	RenderView& Engine::AddView(const std::string& name, int width, int height, ExtraScene* source)
 	{
 		VP_CORE_ASSERT(m_Window, "Engine not initialized or already shut down!");
-		return *m_Views.emplace_back(std::make_unique<RenderView>(name, width, height, false));
+		RenderView& view = *m_Views.emplace_back(std::make_unique<RenderView>(name, width, height, false));
+		view.Source = source;
+		return view;
 	}

 	void Engine::RemoveView(RenderView& view)
...
 		// Not at once: a panel of this frame can still show the picture, and ImGui draws it at the end
 		m_RemovedViews.push_back(std::move(*found));
 		m_Views.erase(found);
+	}
+
+	ExtraScene& Engine::AddScene(const std::string& name)
+	{
+		VP_CORE_ASSERT(m_Window, "Engine not initialized or already shut down!");
+		return *m_ExtraScenes.emplace_back(std::make_unique<ExtraScene>(name));
+	}
+
+	void Engine::RemoveScene(ExtraScene& scene)
+	{
+		std::vector<RenderView*> views;
+		for (const auto& view : m_Views)
+			if (view->Source == &scene) views.push_back(view.get());
+		for (RenderView* view : views)
+			RemoveView(*view);
+		std::erase_if(m_ExtraScenes, [&](const auto& other) { return other.get() == &scene; });
 	}

 	void Engine::ForgetLastFrames()
...
 	void Engine::RenewSceneRenderer()
 	{
 		ForgetLastFrames();  // They show the old game (Chapter 67)
+		for (const auto& extra : m_ExtraScenes)  // Also the lists for components of the game (Chapter 72b)
+		{
+			extra->Contents.Clear();
+			extra->Contents.Renew();
+		}
 		if (!m_SceneRenderer) return;

 		// Only mistakes: more than 50 lines on textures and framebuffers would hide what happens to the game
...
 			window.ActiveCamera = scene.GetCamera(camera, static_cast<float>(window.Width) / static_cast<float>(window.Height));

 		// The window last, so that OnRender() finds its framebuffer and its viewport (Chapter 67)
-		std::vector<RenderView*> views;
-		for (const auto& view : m_Views)
-			views.push_back(view.get());
+		const auto getViews = [this](const ExtraScene* source)
+		{
+			std::vector<RenderView*> views;
+			for (const auto& view : m_Views)
+				if (view->Source == source) views.push_back(view.get());
+			return views;
+		};
+		const auto hasCameras = [](const std::vector<RenderView*>& views)
+		{
+			return std::any_of(views.begin(), views.end(), [](const RenderView* view) { return view->ActiveCamera.has_value(); });
+		};
+
+		// The other scenes before the active one (Chapter 72b)
+		for (const auto& extra : m_ExtraScenes)
+		{
+			const std::vector<RenderView*> views = getViews(extra.get());
+			if (!hasCameras(views)) continue;
+			extra->Contents.UpdateWorldTransforms();
+			GetSceneRenderer().Render(extra->Contents, views, *m_Renderer, &extra->State);
+		}
+
+		std::vector<RenderView*> views = getViews(nullptr);
 		views.push_back(&window);

 		// An application that draws everything itself needs no renderer from us
-		if (m_SceneRenderer || std::any_of(views.begin(), views.end(), [](const RenderView* view) { return view->ActiveCamera.has_value(); }))
+		if (m_SceneRenderer || hasCameras(views))
 		{
 			SceneRenderer& sceneRenderer = GetSceneRenderer();
 			sceneRenderer.SetTime(m_Clock.GetTime());
...
 		m_WindowView.reset();
 		m_Views.clear();
 		m_RemovedViews.clear();
+		m_ExtraScenes.clear();
 		m_SceneRenderer.reset();
 		m_Renderer.reset();
 		m_UIManager.reset();
```

**The order in `DrawScene()`** matters. The other scenes come first and the active one last, because the window has to be the last picture of the frame (**Chapter 67**).

**`UpdateWorldTransforms()`** is called for the extra scenes here. For the active one, the runtime of the scene does it (**Chapter 59**).

**`RenewSceneRenderer()`** runs before the library of the game is unloaded (**Chapter 66e**). A prefab can have a component of the game. Its memory is managed by code in the library, and after the unloading, this code is gone. If the studio still had such a component then, the editor would crash at the next `Clear()`. So the engine empties each extra scene itself. The owner of the scene has to accept that it is suddenly empty.

---

## Step 3: The Studio

Now to the editor. The studio has three questions to answer: what goes into the scene, how large is it, and where is the camera?

**Create `Editor/src/Core/Studio.h`:**

```cpp
// Editor/src/Core/Studio.h
// Chapter 72b: Previews — a small scene with light and a camera, for the picture of a single asset.

#pragma once

#include <VizEngine/Core/Camera.h>
#include <VizEngine/Core/Scene.h>

#include <memory>
#include <string>
#include <vector>

namespace VizEngine
{
	struct ExtraScene;
	struct RenderView;
	class Sky;
	class Texture;
}

namespace Editor
{
	/** Where we look from, in degrees. 0 and 0: at the front. */
	struct StudioAngle
	{
		float Yaw = 35.0f;
		float Pitch = 20.0f;

		bool operator==(const StudioAngle&) const = default;
	};

	/** The camera for a square picture: as close as possible, with all these points in it. */
	VizEngine::Camera FitCamera(const std::vector<glm::vec3>& points, const StudioAngle& angle);

	/**
	 * Puts a model, a prefab, a mesh or a material into an empty scene, in the middle and always in the same size.
	 * Lights and skies of a prefab do not come along.
	 * @param points Gets all points of its meshes, for FitCamera()
	 * @return Why there is nothing to see, or an empty text
	 */
	std::string FillStudio(VizEngine::Scene& scene, const std::string& id, std::vector<glm::vec3>& points);

	class Studio
	{
	public:
		glm::vec3 Background{ 0.07f };  // Before the tone mapping, like the background of a scene

		/** Loads the asset if nobody has done it yet. */
		std::string Fill(const std::string& id);

		/** For the next frame. False if the scene is empty. It also loses its contents when the game is loaded again. */
		bool Look(const StudioAngle& angle);

		/** Also after Look(), as long as the scene has its contents. */
		bool IsFilled() const;
		void Clear();

		/** The picture of the last Look(), or of the frame before it. Null before the first one. */
		const std::shared_ptr<VizEngine::Texture>& GetPicture() const;

	private:
		VizEngine::ExtraScene* m_Scene = nullptr;  // They belong to the engine
		VizEngine::RenderView* m_View = nullptr;
		std::shared_ptr<VizEngine::Sky> m_Sky;
		std::vector<glm::vec3> m_Points;
		entt::entity m_Sun = entt::null;
	};
}
```

**Create `Editor/src/Core/Studio.cpp`:**

```cpp
// Editor/src/Core/Studio.cpp

#include "Studio.h"
#include "AssetList.h"
#include "SceneEditing.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Mesh.h>
#include <VizEngine/Engine.h>
#include <VizEngine/OpenGL/CubemapUtils.h>
#include <VizEngine/Renderer/RenderView.h>
#include <VizEngine/Renderer/SceneState.h>

#include <algorithm>
#include <cfloat>
#include <cmath>

namespace Editor
{
	using VizEngine::Assets;
	using VizEngine::Engine;
	using VizEngine::Scene;

	static constexpr int s_Size = 256;        // Pixels
	static constexpr float s_Radius = 10.0f;  // The shadow map reaches 15 m to each side (Chapter 62)
	static constexpr float s_ViewAngle = 30.0f;

	VizEngine::Camera FitCamera(const std::vector<glm::vec3>& points, const StudioAngle& angle)
	{
		VizEngine::Camera camera(s_ViewAngle, 1.0f, 0.5f, 10.0f * s_Radius);
		camera.SetRotation(glm::radians(-angle.Pitch), glm::radians(angle.Yaw + 180.0f));  // It looks back at us

		// How far the picture reaches to each side at a distance of 1, with a small border
		const float reach = std::tan(glm::radians(0.5f * s_ViewAngle)) / 1.08f;
		const glm::vec3 axes[] = { camera.GetRight(), camera.GetUp() };

		// A camera that sees everything on one side can stand on any line along this side. Two sides give a cross,
		// and there both touch the edge of the picture
		glm::vec3 place(0.0f);
		float distance = 0.0f;
		for (const glm::vec3& axis : axes)
		{
			float low = -FLT_MAX, high = -FLT_MAX;
			for (const glm::vec3& point : points)
			{
				const float side = glm::dot(point, axis), depth = glm::dot(point, camera.GetForward());
				low = std::max(low, -side - reach * depth);
				high = std::max(high, side - reach * depth);
			}
			place += 0.5f * (high - low) * axis;
			distance = std::max(distance, 0.5f * (high + low) / reach);
		}
		camera.SetPosition(place - distance * camera.GetForward());
		return camera;
	}

	std::string FillStudio(Scene& scene, const std::string& id, std::vector<glm::vec3>& points)
	{
		entt::registry& registry = scene.GetRegistry();
		entt::entity object = entt::null;
		if (GetAssetKind(id) == AssetKind::Material)
		{
			object = scene.Add(Assets::GetMesh("builtin/sphere/1/64"), "Material");
			registry.get<VizEngine::MeshRenderer>(object).Surface = Assets::GetMaterial(id);
			if (Assets::GetBrokenFiles().contains(id)) return id + " cannot be loaded. The console says why.";
		}
		else
		{
			const EditResult result = CreateFromAsset(scene, id, entt::null, glm::vec3(0.0f), {});
			if (result.Entities.empty()) return result.Fault;
			object = result.Entities.front();
		}

		// The studio has its own light. With a lamp or a sun inside, a prefab would look different from its neighbors
		registry.clear<VizEngine::DirectionalLight, VizEngine::PointLight, VizEngine::Environment>();

		// All points of the meshes (Chapter 71e). The corners of a box around a ball are far outside of it
		points.clear();
		scene.UpdateWorldTransforms();
		for (auto [entity, world, mesh] :
			registry.view<const VizEngine::WorldTransform, const VizEngine::MeshRenderer>(entt::exclude<VizEngine::Inactive, VizEngine::Instances>).each())
		{
			if (!mesh.MeshPtr) continue;
			for (const glm::vec3& point : mesh.MeshPtr->GetTriangles().Points)
				points.push_back(glm::vec3(world.Matrix * glm::vec4(point, 1.0f)));
		}
		glm::vec3 low(FLT_MAX), high(-FLT_MAX);
		for (const glm::vec3& point : points)
		{
			low = glm::min(low, point);
			high = glm::max(high, point);
		}
		const glm::vec3 middle = 0.5f * (low + high);
		const float radius = 0.5f * glm::length(high - low);
		if (points.empty() || radius == 0.0f || !registry.all_of<VizEngine::Transform>(object)) return "There is nothing to see in " + id + ".";

		// The shadow map has a fixed size. A house would be larger, and the shadow of a bottle a few pixels
		const float scale = s_Radius / radius;
		const entt::entity stage = scene.Create("Stage");
		VizEngine::Transform& transform = registry.emplace<VizEngine::Transform>(stage);
		transform.Scale = glm::vec3(scale);
		transform.Position = -scale * middle;
		scene.SetParent(object, stage, false);
		for (glm::vec3& point : points)
			point = scale * (point - middle);
		return "";
	}

	// Grey, with two bright areas as the lamps of a photographer. Metal shows only what is around it
	static std::shared_ptr<VizEngine::Sky> CreateSky()
	{
		constexpr int width = 128, height = 64;  // All directions. The lowest row looks down
		std::vector<unsigned char> pixels;
		for (int y = 0; y < height; y++)
		{
			for (int x = 0; x < width; x++)
			{
				const float up = (static_cast<float>(y) + 0.5f) / height;
				const int turn = x % (width / 2);  // The same in front and at the back, or one side of an object would be dark
				const bool isLamp = y > 34 && y < 54 && turn > 4 && turn < 22;
				const auto grey = static_cast<unsigned char>(isLamp ? 255.0f : 90.0f + 80.0f * up);
				pixels.insert(pixels.end(), 3, grey);
			}
		}
		const auto photo = std::make_shared<VizEngine::Texture>(pixels.data(), width, height, 3, VizEngine::TextureUse::Color);
		const auto cubemap = VizEngine::CubemapUtils::EquirectangularToCubemap(photo, 128);
		return cubemap ? std::make_shared<VizEngine::Sky>(cubemap) : nullptr;
	}

	std::string Studio::Fill(const std::string& id)
	{
		if (!m_Scene)
		{
			m_Scene = &Engine::Get().AddScene("Studio");
			m_View = &Engine::Get().AddView("Studio", s_Size, s_Size, m_Scene);
			m_Sky = CreateSky();
		}
		Clear();
		Scene& scene = m_Scene->Contents;
		if (const std::string fault = FillStudio(scene, id, m_Points); !fault.empty())
		{
			Clear();
			return fault;
		}

		m_Sun = scene.Create("Sun");
		scene.GetRegistry().emplace<VizEngine::DirectionalLight>(m_Sun).Diffuse = glm::vec3(4.0f);
		auto& environment = scene.GetRegistry().emplace<VizEngine::Environment>(scene.Create("Sky"));
		environment.SkyPtr = m_Sky;
		environment.IBLIntensity = 2.0f;
		environment.GroundIntensity = 0.0f;  // Our sky goes all around
		m_View->ForgetLastFrame();
		return "";
	}

	bool Studio::Look(const StudioAngle& angle)
	{
		if (!IsFilled()) return false;
		const VizEngine::Camera camera = FitCamera(m_Points, angle);
		// From the upper left, wherever we stand. Otherwise, the back of an object would be dark
		m_Scene->Contents.GetRegistry().get<VizEngine::DirectionalLight>(m_Sun).Direction =
			glm::normalize(camera.GetForward() + 0.7f * camera.GetRight() - camera.GetUp());
		m_View->Backdrop = Background;
		m_View->ActiveCamera = camera;
		return true;
	}

	bool Studio::IsFilled() const
	{
		return m_Scene && m_Scene->Contents.GetRegistry().valid(m_Sun);
	}

	void Studio::Clear()
	{
		if (m_Scene) m_Scene->Contents.Clear();
	}

	const std::shared_ptr<VizEngine::Texture>& Studio::GetPicture() const
	{
		static const std::shared_ptr<VizEngine::Texture> s_None;
		return m_View ? m_View->Picture : s_None;
	}
}
```

### Always the same size

Our shadow map reaches 15 meters to each side of the origin (**Chapter 29**). A house does not fit into it. A bottle does, but it is only a few pixels large there, and its shadow has blocks. So `FillStudio()` puts the object below an entity "Stage", which scales it to a radius of 10 meters and moves it into the middle. This is what the scaling does:

| Real size | On the stage |
|---|---|
| ![Two vases with flowers. The white vase has no shadow on it](../images/72b-size-off.png) | ![The same vases. The flowers throw a shadow on the white vase](../images/72b-size-on.png) |

### As close as possible

The first idea for the camera is a sphere around the object: go back until the sphere is in the picture. But for a street lamp, this sphere is almost empty. `FitCamera()` finds the closest place that still shows everything.

Think of one direction only, from left to right. The camera looks along a line, and its picture opens by `reach` to each side for each meter of depth. A point with the coordinate $s$ to the side and $d$ in depth is inside on the right if

$$s - s_c \le \text{reach} \cdot (d - d_c)$$

where $s_c$ and $d_c$ belong to the camera. In words: the point may be as far to the side as the picture is wide at its depth. Move everything that belongs to the camera to one side:

$$s - \text{reach} \cdot d \le s_c - \text{reach} \cdot d_c$$

So of all points, only the one with the largest $s - \text{reach} \cdot d$ counts. That is `high`. The left side gives `low` in the same way. Two limits, two unknowns: half their difference is the place to the side, and half their sum divided by `reach` is the distance. We do this once for the width and once for the height, and take the larger distance.

It uses *all* points of the meshes and not the corners of their boxes. The corners of a box around a ball are far outside of the ball, and it would look small.

### The light

The studio has a sun with a shadow, and it comes from the upper left of the *camera*. If you look at an object from behind, it is as bright as from the front.

The sky is made by code, so every project has the same one without a file. It is grey, darker at the bottom, with a bright area like the lamp of a photographer. This area is what you see as a reflection on gold and on glass:

| Only the sun | Sun and sky |
|---|---|
| ![A black sphere with one bright point and thin golden scratches](../images/72b-sky-off.png) | ![A golden sphere, in which a bright area is reflected](../images/72b-sky-on.png) |

Lights and skies of a prefab are removed. A lamp shows its shape, and does not light its own picture.

### Tests

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/SceneStatistics.h
     src/Core/Selection.cpp
     src/Core/Selection.h
+    src/Core/Studio.cpp
+    src/Core/Studio.h
     src/Core/Style.cpp
     src/Core/Style.h
     src/Core/Surfaces.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/PlayModeTests.cpp
     src/GameScreenTests.cpp
     src/AssetBrowserTests.cpp
+    src/PreviewTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/PreviewTests.cpp`:**

```cpp
// Tests/src/PreviewTests.cpp
// Chapter 72b: Previews — the camera of the studio and what comes into it.

#include <doctest.h>

#include <Core/Studio.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

TEST_CASE("The camera sees all points, and none closer would do")
{
	// Long, flat and far away from the middle of the world
	const std::vector<glm::vec3> points = { { 10, 0, 0 }, { 14, 0, 0 }, { 10, 1, 0 }, { 14, 1, 2 }, { 12, 0, -3 } };
	for (const StudioAngle angle : { StudioAngle(), StudioAngle{ 0, 0 }, StudioAngle{ 200, -40 }, StudioAngle{ -90, 85 } })
	{
		const glm::mat4 view = FitCamera(points, angle).GetViewProjectionMatrix();
		glm::vec2 low(9.0f), high(-9.0f);
		for (const glm::vec3& point : points)
		{
			const glm::vec4 clip = view * glm::vec4(point, 1.0f);
			CHECK(clip.w > 0.0f);
			low = glm::min(low, glm::vec2(clip) / clip.w);
			high = glm::max(high, glm::vec2(clip) / clip.w);
		}
		// The border is 1 / 1.08. The longer side touches it at both ends
		const glm::vec2 far = glm::max(-low, high);
		CHECK(std::max(far.x, far.y) == doctest::Approx(1.0f / 1.08f).epsilon(0.001));
		const int side = far.x > far.y ? 0 : 1;
		CHECK(-low[side] == doctest::Approx(high[side]).epsilon(0.001));
	}
}

TEST_CASE("The camera stands where the angle says")
{
	const std::vector<glm::vec3> points = { { -1, -1, -1 }, { 1, 1, 1 } };
	CHECK(FitCamera(points, { 0, 0 }).GetPosition().z > 2.0f);
	CHECK(FitCamera(points, { 90, 0 }).GetPosition().x > 2.0f);
	CHECK(FitCamera(points, { 0, 80 }).GetPosition().y > 2.0f);
}

struct PreviewFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsychePreviewTests";
	PreviewFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "assets");
		fs::create_directories(Folder / "resources/shaders");
		std::ofstream(Folder / "Game.vizproject") << R"({ "name": "VizPsyche Tests", "assets": "assets" })";
		std::ofstream(Folder / "paths.json") << R"({ "engine": "resources", "project": "Game.vizproject" })";
		REQUIRE(Paths::Init(Folder / "paths.json").empty());
	}
	~PreviewFixture()
	{
		Assets::Clear();
		fs::remove_all(Folder);
	}
};

TEST_CASE_FIXTURE(PreviewFixture, "What has no mesh has no picture, and its lights do not stay in the studio")
{
	Scene model;
	const entt::entity lamp = model.Create("Lamp");
	model.GetRegistry().emplace<Transform>(lamp);
	model.GetRegistry().emplace<PointLight>(lamp);
	REQUIRE(SaveAsPrefab(model, lamp, "assets/lamp.prefab"));

	Scene studio;
	std::vector<glm::vec3> points;
	CHECK(FillStudio(studio, "assets/lamp.prefab", points) == "There is nothing to see in assets/lamp.prefab.");
	CHECK(studio.GetRegistry().view<PointLight>().empty());
	CHECK_FALSE(FillStudio(studio, "assets/none.prefab", points).empty());
	studio.Clear();
}
```

The first test does not compare the camera with numbers that somebody has written down. It checks what we want: all points are inside, and the longer side touches the border at both ends.

---

## Step 4: One Picture After the Other

The picture of the view will belong to the next asset soon. We need a copy, and `Texture` gets a function that reads the pixels back:

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff

 #include <memory>
 #include <string>
+#include <vector>
 #include <glad/glad.h>
 #include "VizEngine/Core.h"

...
          */
         unsigned int GetPictureID() const;

+        /**
+         * Four bytes for each pixel, from the lowest row of a finished picture to the highest one (Chapter 72b).
+         * Waits until the GPU has drawn everything before it, so ask for the picture of the last frame.
+         */
+        std::vector<unsigned char> ReadPixels() const;
+
         inline bool IsCubemap() const { return m_IsCubemap; }
         inline bool IsHDR() const { return m_IsHDR; }

```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
             glTextureParameteri(m_Picture, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
         }
         return m_Picture;
+    }
+
+    std::vector<unsigned char> Texture::ReadPixels() const
+    {
+        std::vector<unsigned char> pixels(static_cast<size_t>(m_Width) * m_Height * 4);
+        glGetTextureImage(m_texture, 0, GL_RGBA, GL_UNSIGNED_BYTE, static_cast<GLsizei>(pixels.size()), pixels.data());
+        return pixels;
     }

     Texture::Texture(int width, int height, unsigned int internalFormat, unsigned int format, unsigned int dataType)
```

The class below has two parts. `PreviewList` knows which pictures we have and which are missing. It needs neither files nor a window, so the tests can use it. `Previews` does the work:

**Create `Editor/src/Core/Previews.h`:**

```cpp
// Editor/src/Core/Previews.h
// Chapter 72b: Previews — a picture for each asset that somebody sees, made while nobody needs the editor.

#pragma once

#include "AssetList.h"
#include "Studio.h"

#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace Editor
{
	/** Which pictures we have, and which one is next. Knows nothing about how they are made. */
	class PreviewList
	{
	public:
		struct Entry
		{
			std::shared_ptr<VizEngine::Texture> Picture;  // Null for a fault
			std::string Stamp;       // What it was made from. With another one, it is too old
			bool IsFaulty = false;
			double LastSeen = 0.0;
		};

		/** Somebody sees this asset right now. @return Null if it has no picture yet. An old one is better than none */
		const Entry* Want(const std::string& id, double time);

		/** Finds out what is missing or too old, of all that somebody has wanted in this frame. @param getStamp What an asset looks like now */
		void Check(const std::function<std::string(const std::string& id)>& getStamp);
		void EndFrame() { m_Wanted.clear(); }

		/** What Check() has found, in the order in which it was wanted. */
		const std::vector<std::string>& GetWaiting() const { return m_Waiting; }
		void ClearWaiting() { m_Waiting.clear(); }

		/** Also ends the waiting. */
		void Set(const std::string& id, Entry entry);

		/** Forgets the ones that nobody has seen for the longest time. */
		void Shrink(size_t count);

		size_t GetCount() const { return m_Entries.size(); }

	private:
		std::map<std::string, Entry> m_Entries;
		std::vector<std::string> m_Wanted;
		std::vector<std::string> m_Waiting;
	};

	struct PreviewOptions
	{
		bool Show = true;
		glm::vec3 Background{ 0.07f };
	};

	class Previews
	{
	public:
		PreviewOptions Options;

		static bool CanShow(AssetKind kind);

		/** Once per frame for each asset that is visible. Null: no picture, or not yet. The first row is the lowest one. */
		const VizEngine::Texture* Get(const std::string& id, double time);
		bool IsFaulty(const std::string& id, double time);

		/**
		 * Once per frame, also if nobody wants pictures. Does the next piece of the work.
		 * @param hasInput The user does something. Loading an asset can take half a second, so we wait for a pause
		 * @param canLoad False while a game plays
		 */
		void Update(double time, bool hasInput, bool canLoad);

		bool IsWorking() const { return m_IsQuiet && !m_List.GetWaiting().empty(); }
		size_t CountWaiting() const { return m_List.GetWaiting().size(); }

	private:
		std::string GetStamp(const std::string& id) const;
		void Take(const std::string& id, double time);
		void MakeNext(double time);

		Studio m_Studio;
		PreviewList m_List;
		std::string m_Drawn;      // Is in the studio, and in the picture after this frame

		std::map<std::string, std::string> m_Materials;  // Files with values that nobody has saved yet
		double m_LastInput = 0.0;
		double m_NextCheck = 0.0;
		bool m_IsQuiet = false;
		bool m_HasLoaded = false;
	};
}
```

**Create `Editor/src/Core/Previews.cpp`:**

```cpp
// Editor/src/Core/Previews.cpp

#include "Previews.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <utility>

namespace Editor
{
	using VizEngine::Assets;

	static constexpr double s_Pause = 0.3;       // Seconds without mouse and keys
	static constexpr size_t s_MaxPictures = 300; // 0.35 MB each

	// =========================================================================
	// The List
	// =========================================================================

	const PreviewList::Entry* PreviewList::Want(const std::string& id, double time)
	{
		if (std::find(m_Wanted.begin(), m_Wanted.end(), id) == m_Wanted.end())
			m_Wanted.push_back(id);
		const auto found = m_Entries.find(id);
		if (found == m_Entries.end()) return nullptr;
		found->second.LastSeen = time;
		return &found->second;
	}

	void PreviewList::Check(const std::function<std::string(const std::string& id)>& getStamp)
	{
		m_Waiting.clear();
		for (const std::string& id : m_Wanted)
		{
			const auto found = m_Entries.find(id);
			if (found == m_Entries.end() || found->second.Stamp != getStamp(id))
				m_Waiting.push_back(id);
		}
	}

	void PreviewList::Set(const std::string& id, Entry entry)
	{
		std::erase(m_Waiting, id);
		m_Entries[id] = std::move(entry);
	}

	void PreviewList::Shrink(size_t count)
	{
		while (m_Entries.size() > count)
			m_Entries.erase(std::min_element(m_Entries.begin(), m_Entries.end(),
				[](const auto& a, const auto& b) { return a.second.LastSeen < b.second.LastSeen; }));
	}

```

`Want()` is the only way to get a picture, and it also writes down the wish. The panel calls it for the tiles that ImGui draws, and those are the visible ones. If you scroll on, nobody wants the old tiles any more, and their pictures are not made.

**Continue `Editor/src/Core/Previews.cpp`:**

```cpp
	// =========================================================================
	// The Pictures
	// =========================================================================

	bool Previews::CanShow(AssetKind kind)
	{
		return kind == AssetKind::Model || kind == AssetKind::Prefab || kind == AssetKind::Mesh || kind == AssetKind::Material;
	}

	const VizEngine::Texture* Previews::Get(const std::string& id, double time)
	{
		if (!Options.Show) return nullptr;
		const PreviewList::Entry* entry = m_List.Want(id, time);
		return entry ? entry->Picture.get() : nullptr;
	}

	bool Previews::IsFaulty(const std::string& id, double time)
	{
		const PreviewList::Entry* entry = Options.Show ? m_List.Want(id, time) : nullptr;
		return entry && entry->IsFaulty;
	}

	std::string Previews::GetStamp(const std::string& id) const
	{
		std::error_code error;
		const std::string file = GetFile(id);
		const auto time = std::filesystem::last_write_time(VizEngine::Paths::Resolve(file), error);
		std::string stamp = std::to_string(error ? 0 : time.time_since_epoch().count());
		for (const float value : { Options.Background.x, Options.Background.y, Options.Background.z })
			stamp += " " + std::to_string(value);
		const auto values = m_Materials.find(file);
		return values != m_Materials.end() ? stamp + values->second : stamp;
	}

	// The picture of the view belongs to the next asset soon, so this one gets a texture of its own
	void Previews::Take(const std::string& id, double time)
	{
		const auto& picture = m_Studio.GetPicture();
		if (!m_Studio.IsFilled() || !picture) return;
		const std::vector<unsigned char> pixels = picture->ReadPixels();
		m_List.Set(id, { std::make_shared<VizEngine::Texture>(pixels.data(), picture->GetWidth(), picture->GetHeight()), GetStamp(id), false, time });
		m_List.Shrink(s_MaxPictures);
	}

```

**The stamp** is a text with everything that has an effect on the picture: the time of the file, the background, and the values of a material that you have changed but not saved. If the stamp is different now, the picture is too old. No part of the editor has to tell us about a change, and an undo works without any further code.

**Continue `Editor/src/Core/Previews.cpp`:**

```cpp
	void Previews::Update(double time, bool hasInput, bool canLoad)
	{
		if (hasInput)
		{
			// Somebody may see something else after this, or change a material
			m_LastInput = time;
			m_NextCheck = 0.0;
			m_List.ClearWaiting();
		}
		m_IsQuiet = canLoad && time - m_LastInput >= s_Pause;
		m_Studio.Background = Options.Background;

		if (!m_Drawn.empty())
			Take(std::exchange(m_Drawn, {}), time);
		if (m_IsQuiet)
			MakeNext(time);
		if (m_Drawn.empty())
			m_Studio.Clear();

		// Only the pictures needed them. Many models would fill the memory. But a material that no object
		// uses would also lose its unsaved values
		if (m_IsQuiet && m_List.GetWaiting().empty() && m_Drawn.empty() && m_Materials.empty() && std::exchange(m_HasLoaded, false))
			Assets::RemoveUnused();
		m_List.EndFrame();
	}

	void Previews::MakeNext(double time)
	{
		if (m_List.GetWaiting().empty())
		{
			// Files change too
			if (time < m_NextCheck) return;
			m_NextCheck = time + 1.0;
			m_Materials.clear();
			for (const std::string& path : Assets::GetChangedMaterials())
				m_Materials[path] = Assets::GetMaterialTexts()[path];
			m_List.Check([this](const std::string& id) { return GetStamp(id); });
			if (m_List.GetWaiting().empty()) return;
		}

		const std::string id = m_List.GetWaiting().front();
		m_HasLoaded = true;
		if (m_Studio.Fill(id).empty() && m_Studio.Look(StudioAngle()))
			m_Drawn = id;
		else
			m_List.Set(id, { nullptr, GetStamp(id), true, time });  // Again only after a change of the file
	}
}
```

One picture takes two frames. In the first one, `MakeNext()` fills the studio and sets the camera. The engine draws it at the end of this frame. In the next one, `Take()` copies the picture. Then `MakeNext()` can already fill the studio with the next asset.

**Each input** empties the list of what is waiting. Perhaps you have just opened another folder.

**A fault** is an entry too, with a stamp and without a picture. Otherwise, a broken file would be loaded again in every frame. When it is repaired, its time changes, and so does the stamp.

**`Assets::RemoveUnused()`** frees everything that was loaded only for a picture. It must not run while a material has unsaved values. Imagine that you change the color of a material and then delete the only object that has it. The material is unused now, and its new color would be lost. If you undo the deletion, you want it back.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Picking.h
     src/Core/PlayMode.cpp
     src/Core/PlayMode.h
+    src/Core/Previews.cpp
+    src/Core/Previews.h
     src/Core/Recovery.cpp
     src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
```

**Update `Tests/src/PreviewTests.cpp`:**

```diff
 // Tests/src/PreviewTests.cpp
-// Chapter 72b: Previews — the camera of the studio and what comes into it.
+// Chapter 72b: Previews — the camera of the studio, what comes into it, and which picture is next.

 #include <doctest.h>

+#include <Core/Previews.h>
 #include <Core/Studio.h>

 #include <VizEngine/Core/Assets.h>
...
 	CHECK_FALSE(FillStudio(studio, "assets/none.prefab", points).empty());
 	studio.Clear();
 }
+
+using Texts = std::vector<std::string>;
+
+TEST_CASE("Only what somebody sees is waiting, and only if it is missing or old")
+{
+	PreviewList list;
+	std::string stamp = "1";
+	const auto check = [&](const Texts& seen)
+	{
+		list.EndFrame();
+		for (const std::string& id : seen)
+			list.Want(id, 0.0);
+		list.Check([&](const std::string&) { return stamp; });
+		return list.GetWaiting();
+	};
+	CHECK(check({ "b", "a", "b" }) == Texts{ "b", "a" });
+	list.Set("b", { nullptr, "1", false, 0.0 });
+	CHECK(list.GetWaiting() == Texts{ "a" });
+	CHECK(check({ "b", "c" }) == Texts{ "c" });  // Nobody sees a any more
+
+	// An old picture stays until there is a new one
+	stamp = "2";
+	CHECK(check({ "b" }) == Texts{ "b" });
+	CHECK(list.Want("b", 0.0) != nullptr);
+
+	// A fault is an answer too
+	list.Set("b", { nullptr, "2", true, 0.0 });
+	CHECK(check({ "b" }).empty());
+	CHECK(list.Want("b", 0.0)->IsFaulty);
+}
+
+TEST_CASE("The pictures that nobody has seen for the longest time go first")
+{
+	PreviewList list;
+	for (const char* id : { "a", "b", "c" })
+		list.Set(id, { nullptr, "", false, 1.0 });
+	list.Want("a", 2.0);
+	list.Want("c", 3.0);
+	list.Shrink(2);
+	CHECK(list.GetCount() == 2);
+	CHECK(list.Want("b", 4.0) == nullptr);
+	CHECK(list.Want("a", 4.0) != nullptr);
+}
```

---

## Step 5: Pictures in the Panel

The panel owns the pictures, asks for them, and shows the icon as long as there is none:

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff

 #include "Core/AssetList.h"
 #include "Core/BrowserPlaces.h"
+#include "Core/Previews.h"
 #include "Core/Theme.h"

 #include <VizEngine/Core/FieldFile.h>
...
 #include <vector>

 struct ImGuiMultiSelectIO;
+struct ImVec2;

 namespace Editor
 {
...
 	{
 	public:
 		AssetOptions Options;
+		Previews Pictures;  // Chapter 72b

 		static constexpr const char* Name = "Assets";

...
 		void DrawTiles(const Theme& theme, const ImGuiMultiSelectIO& io);
 		void UseItem(const AssetItem& item);
 		void DrawArrow(const AssetItem& item, float x, float y);
+		void DrawPicture(const AssetItem& item, const Theme& theme, const ImVec2& corner, const ImVec2& size);
 		void DrawMenu();
 		void ApplyRequests(const ImGuiMultiSelectIO& io);
 		std::vector<std::string> GetSelected(const std::string& first) const;
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 		{
 			VizEngine::FieldFile fields{ std::filesystem::path() };  // Only for the names, as in the hierarchy
 			DescribeOptions(fields);
-			for (const VizEngine::ComponentField& field : fields.GetGroups()[0].Type.Fields)
-			{
-				ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
-				VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(&Options));
+			for (const VizEngine::FieldGroup& group : fields.GetGroups())
+			{
+				for (const VizEngine::ComponentField& field : group.Type.Fields)
+				{
+					ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
+					VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(group.Object));
+				}
 			}
 			ImGui::EndPopup();
 		}
...
 		const std::string count = std::to_string(m_Items.size()) + (m_Items.size() == 1 ? " item" : " items");
 		if (m_Selected.size() > 1)
 			ImGui::TextDisabled("%s, %zu selected", count.c_str(), m_Selected.size());
+		else if (Pictures.IsWorking())
+			ImGui::TextDisabled("%s   %zu pictures to make", count.c_str(), Pictures.CountWaiting());
 		else
 			ImGui::TextDisabled("%s%s%s", count.c_str(), m_Selected.empty() ? "" : "   ", m_Selected.empty() ? "" : m_Selected.begin()->c_str());
 		if (!Options.Tiles) return;
...
 		ImGui::SetItemTooltip(isOpen ? "Hide its parts" : "Show its meshes, materials and textures");
 	}

+	// The picture of the asset, or the icon of its kind (Chapter 72b)
+	void AssetPanel::DrawPicture(const AssetItem& item, const Theme& theme, const ImVec2& corner, const ImVec2& size)
+	{
+		ImDrawList* list = ImGui::GetWindowDrawList();
+		const bool canShow = Previews::CanShow(item.Kind);
+		if (const VizEngine::Texture* picture = canShow ? Pictures.Get(item.ID, ImGui::GetTime()) : nullptr)
+		{
+			const float side = std::min(size.x, size.y);
+			const ImVec2 place = corner + 0.5f * (size - ImVec2(side, side));
+			// OpenGL has the lowest row first
+			list->AddImageRounded(static_cast<ImTextureID>(picture->GetID()), place, place + ImVec2(side, side), ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f),
+				IM_COL32_WHITE, ImGui::GetStyle().FrameRounding);
+			return;
+		}
+		const float iconSize = 0.45f * size.x;
+		const char* icon = GetIcon(item.Kind);
+		const ImVec2 text = ImGui::GetFont()->CalcTextSizeA(iconSize, FLT_MAX, 0.0f, icon);
+		const bool isFaulty = canShow && Pictures.IsFaulty(item.ID, ImGui::GetTime());
+		list->AddText(ImGui::GetFont(), iconSize, corner + 0.5f * (size - text), isFaulty ? ImGui::GetColorU32(ImGuiCol_TextDisabled) : GetColor(item.Kind, theme), icon);
+	}
+
 	void AssetPanel::DrawList(const Theme& theme, const ImGuiMultiSelectIO& io)
 	{
 		const bool isSearch = m_Search[0] != '\0';
...
 				ImGui::SameLine(0.0f, 0.0f);
 				DrawArrow(item, corner.x, corner.y);
 				const float left = corner.x + (item.IsPart ? 2.4f : 1.2f) * letter;
-				ImDrawList* list = ImGui::GetWindowDrawList();
-				list->AddText(ImVec2(left, corner.y), GetColor(item.Kind, theme), GetIcon(item.Kind));
+				ImGui::GetWindowDrawList()->AddText(ImVec2(left, corner.y), GetColor(item.Kind, theme), GetIcon(item.Kind));
 				ImGui::SetCursorScreenPos(ImVec2(left + 1.6f * letter, corner.y));
 				ImGui::TextUnformatted(FitEnd(item.Name, ImGui::GetContentRegionAvail().x).c_str());
 				if (ImGui::TableNextColumn())
...
 		const float letter = ImGui::GetFontSize(), line = ImGui::GetTextLineHeight();
 		const float padding = 0.3f * letter;
 		const float width = Options.TileSize * letter;
-		const float picture = 0.75f * width;
+		const float picture = 0.9f * width;
 		const ImVec2 size(width, picture + (Options.ShowKind ? 3.0f : 2.0f) * line + 2.0f * padding);
 		const float gap = style.ItemSpacing.x;
 		const int columns = std::max(1, static_cast<int>((ImGui::GetContentRegionAvail().x + gap) / (width + gap)));
...
 				UseItem(item);
 				ImGui::SetItemTooltip("%s", item.ID.c_str());

-				const float big = 0.45f * width;
-				const char* icon = GetIcon(item.Kind);
-				const ImVec2 iconSize = ImGui::GetFont()->CalcTextSizeA(big, FLT_MAX, 0.0f, icon);
-				list->AddText(ImGui::GetFont(), big, corner + ImVec2(0.5f * (width - iconSize.x), 0.5f * (picture - iconSize.y)), GetColor(item.Kind, theme), icon);
+				DrawPicture(item, theme, corner, ImVec2(width, picture));

 				// Two lines. The end of a name says more than the middle, such as brick_wall_diff.jpg
 				const float space = width - 2.0f * padding;
...
 			.Field("Folder Tree", &AssetOptions::ShowFolders)
 			.Field("Kind", &AssetOptions::ShowKind).Help("Say what each file is")
 			.Field("Other Files", &AssetOptions::ShowOthers).Help("Also files that the engine does not know");
+		// Chapter 72b
+		file.AddGroup("Previews", Pictures.Options)
+			.Field("Pictures", &PreviewOptions::Show).Help("Pictures of models, prefabs and materials. Making them loads the files")
+			.Color("Background of the Pictures", &PreviewOptions::Background);
 	}
 }
```

A picture needs more space than an icon, so its part of the tile grows. The list keeps its icons. At the height of a line of text, you would not recognize anything.

The menu with the options goes through all groups now, because the pictures have a group of their own.

The application calls `Update()` once per frame, at the place where it already asks whether somebody uses the editor (**Chapter 67c**):

**Update `Editor/src/EditorApp.cpp`:**

```diff
 	{
 		// The trail has everything that ImGui got from mouse and keyboard for this frame
 		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown();
-		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying(), m_HasFocus);
+		m_Assets.Pictures.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), !m_Play.IsActive());  // Chapter 72b
+		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking(), m_HasFocus);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

```

While pictures are waiting, the editor does not slow down. Otherwise, it would draw only 10 frames per second after a while, and a picture needs two of them.

Build it now, and open the folder `materials`.

---

## Step 6: Turning an Object

From the front right is a good place for most things, but not for all. So you can turn an object, as in the Unreal Editor. It is a mode: a drag on a tile normally takes the file along, and it has to stay this way.

The angles belong to the project, but not into its folder, because they are only your view. They go into a file of the user, as the open folder of the browser does:

**Update `Editor/src/Core/Previews.h`:**

```diff
 #include "AssetList.h"
 #include "Studio.h"

+#include <VizEngine/Core/FieldFile.h>
+
+#include <filesystem>
 #include <functional>
 #include <map>
 #include <memory>
...
 		std::vector<std::string> m_Waiting;
 	};

+	/** From which side the user wants to see an asset. In a file, for each project. */
+	class PreviewAngles
+	{
+	public:
+		explicit PreviewAngles(std::filesystem::path file) : m_File(std::move(file)) {}
+
+		void Load();
+		StudioAngle Get(const std::string& id) const;
+		bool IsChanged(const std::string& id) const { return m_Angles.contains(id); }
+		void Set(const std::string& id, const StudioAngle& angle);  // Writes the file
+		void Reset(const std::string& id);
+
+	private:
+		void Save() const;
+
+		std::filesystem::path m_File;
+		std::map<std::string, StudioAngle> m_Angles;
+	};
+
 	struct PreviewOptions
 	{
 		bool Show = true;
...
 	{
 	public:
 		PreviewOptions Options;
+		PreviewAngles Angles;
+
+		explicit Previews(std::filesystem::path angles) : Angles(std::move(angles)) {}

 		static bool CanShow(AssetKind kind);

...
 		bool IsWorking() const { return m_IsQuiet && !m_List.GetWaiting().empty(); }
 		size_t CountWaiting() const { return m_List.GetWaiting().size(); }

+		// One asset can be turned, and its picture follows in each frame
+		void StartTurning(const std::string& id, double time);
+		void Turn(float yaw, float pitch);
+		void StopTurning(double time);
+		const std::string& GetTurned() const { return m_Turned; }
+
 	private:
 		std::string GetStamp(const std::string& id) const;
 		void Take(const std::string& id, double time);
...
 		Studio m_Studio;
 		PreviewList m_List;
 		std::string m_Drawn;      // Is in the studio, and in the picture after this frame
+		std::string m_Turned;
+		StudioAngle m_TurnedAngle;

 		std::map<std::string, std::string> m_Materials;  // Files with values that nobody has saved yet
 		double m_LastInput = 0.0;
```

**Update `Editor/src/Core/Previews.cpp`:**

```diff
 #include <VizEngine/Core/Paths.h>

 #include <algorithm>
+#include <cmath>
 #include <utility>

 namespace Editor
...
 	}

 	// =========================================================================
+	// The Angles
+	// =========================================================================
+
+	// Two lists of the same length, because a field cannot be a map (Chapter 70d)
+	struct SavedAngles
+	{
+		std::vector<std::string> Assets;
+		std::vector<glm::vec3> Angles;  // Yaw, pitch and 0
+	};
+
+	static void Describe(VizEngine::FieldFile& file, SavedAngles& angles)
+	{
+		// A group for each project, as in BrowserPlaces.cpp
+		file.AddGroup(VizEngine::Paths::ToUtf8(VizEngine::Paths::Resolve("assets")), angles)
+			.Field("Assets", &SavedAngles::Assets)
+			.Field("Angles", &SavedAngles::Angles);
+	}
+
+	void PreviewAngles::Load()
+	{
+		SavedAngles saved;
+		VizEngine::FieldFile file(m_File);
+		Describe(file, saved);
+		file.Read();
+		m_Angles.clear();
+		for (size_t i = 0; i < std::min(saved.Assets.size(), saved.Angles.size()); i++)
+			m_Angles[saved.Assets[i]] = { saved.Angles[i].x, saved.Angles[i].y };
+	}
+
+	void PreviewAngles::Save() const
+	{
+		SavedAngles saved;
+		for (const auto& [id, angle] : m_Angles)
+		{
+			saved.Assets.push_back(id);
+			saved.Angles.push_back({ angle.Yaw, angle.Pitch, 0.0f });
+		}
+		VizEngine::FieldFile file(m_File);
+		Describe(file, saved);
+		file.Save();
+	}
+
+	StudioAngle PreviewAngles::Get(const std::string& id) const
+	{
+		const auto found = m_Angles.find(id);
+		return found != m_Angles.end() ? found->second : StudioAngle();
+	}
+
+	void PreviewAngles::Set(const std::string& id, const StudioAngle& angle)
+	{
+		m_Angles[id] = angle;
+		Save();
+	}
+
+	void PreviewAngles::Reset(const std::string& id)
+	{
+		if (m_Angles.erase(id) > 0)
+			Save();
+	}
+
+	// =========================================================================
 	// The Pictures
 	// =========================================================================

...
 	const VizEngine::Texture* Previews::Get(const std::string& id, double time)
 	{
 		if (!Options.Show) return nullptr;
+		if (id == m_Turned && m_Studio.IsFilled() && m_Drawn == id)
+			return m_Studio.GetPicture().get();
 		const PreviewList::Entry* entry = m_List.Want(id, time);
 		return entry ? entry->Picture.get() : nullptr;
 	}
...
 		std::error_code error;
 		const std::string file = GetFile(id);
 		const auto time = std::filesystem::last_write_time(VizEngine::Paths::Resolve(file), error);
+		const StudioAngle angle = id == m_Turned ? m_TurnedAngle : Angles.Get(id);
 		std::string stamp = std::to_string(error ? 0 : time.time_since_epoch().count());
-		for (const float value : { Options.Background.x, Options.Background.y, Options.Background.z })
+		for (const float value : { angle.Yaw, angle.Pitch, Options.Background.x, Options.Background.y, Options.Background.z })
 			stamp += " " + std::to_string(value);
 		const auto values = m_Materials.find(file);
 		return values != m_Materials.end() ? stamp + values->second : stamp;
...
 		m_IsQuiet = canLoad && time - m_LastInput >= s_Pause;
 		m_Studio.Background = Options.Background;

-		if (!m_Drawn.empty())
-			Take(std::exchange(m_Drawn, {}), time);
-		if (m_IsQuiet)
-			MakeNext(time);
-		if (m_Drawn.empty())
-			m_Studio.Clear();
-
-		// Only the pictures needed them. Many models would fill the memory. But a material that no object
-		// uses would also lose its unsaved values
-		if (m_IsQuiet && m_List.GetWaiting().empty() && m_Drawn.empty() && m_Materials.empty() && std::exchange(m_HasLoaded, false))
-			Assets::RemoveUnused();
+		if (!m_Turned.empty())
+		{
+			if (m_Studio.Look(m_TurnedAngle))
+				m_Drawn = m_Turned;
+			else
+				StopTurning(time);  // The game was loaded again, and the studio is empty
+		}
+		else
+		{
+			if (!m_Drawn.empty())
+				Take(std::exchange(m_Drawn, {}), time);
+			if (m_IsQuiet)
+				MakeNext(time);
+			if (m_Drawn.empty())
+				m_Studio.Clear();
+
+			// Only the pictures needed them. Many models would fill the memory. But a material that no object
+			// uses would also lose its unsaved values
+			if (m_IsQuiet && m_List.GetWaiting().empty() && m_Drawn.empty() && m_Materials.empty() && std::exchange(m_HasLoaded, false))
+				Assets::RemoveUnused();
+		}
 		m_List.EndFrame();
 	}

...

 		const std::string id = m_List.GetWaiting().front();
 		m_HasLoaded = true;
-		if (m_Studio.Fill(id).empty() && m_Studio.Look(StudioAngle()))
+		if (m_Studio.Fill(id).empty() && m_Studio.Look(Angles.Get(id)))
 			m_Drawn = id;
 		else
 			m_List.Set(id, { nullptr, GetStamp(id), true, time });  // Again only after a change of the file
 	}
+
+	// =========================================================================
+	// Turning
+	// =========================================================================
+
+	void Previews::StartTurning(const std::string& id, double time)
+	{
+		StopTurning(time);
+		m_Drawn.clear();
+		if (!m_Studio.Fill(id).empty()) return;
+		m_HasLoaded = true;
+		m_Turned = id;
+		m_TurnedAngle = Angles.Get(id);
+	}
+
+	void Previews::Turn(float yaw, float pitch)
+	{
+		m_TurnedAngle.Yaw = std::remainder(m_TurnedAngle.Yaw + yaw, 360.0f);
+		m_TurnedAngle.Pitch = std::clamp(m_TurnedAngle.Pitch + pitch, -85.0f, 85.0f);
+	}
+
+	void Previews::StopTurning(double time)
+	{
+		if (m_Turned.empty()) return;
+		if (m_TurnedAngle != Angles.Get(m_Turned))
+			Angles.Set(m_Turned, m_TurnedAngle);
+		if (m_Drawn == m_Turned)
+			Take(m_Turned, time);
+		m_Turned.clear();
+		m_Drawn.clear();
+	}
 }
```

While you turn, the object stays in the studio, and `Get()` returns the picture of the view itself. It is new in each frame, and nothing has to be copied. When you stop, `Take()` makes the copy.

The angle is a part of the stamp. "Reset the Picture" only forgets the angle, and the picture is made again by itself.

`Look()` can say no. This happens if the library of the game was loaded again during the turning, and the engine has emptied the studio. Then the turning ends, and the angle is kept.

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 	{
 	public:
 		AssetOptions Options;
-		Previews Pictures;  // Chapter 72b
+		Previews Pictures{ VizEngine::Paths::GetUserFile(".angles.json") };  // Chapter 72b

 		static constexpr const char* Name = "Assets";

...
 		std::function<void(const std::string& path)> OpenScene;
 		std::function<void(const std::vector<std::string>& ids)> AddToScene;

-		void Load() { m_Places.Load(); }
+		void Load() { m_Places.Load(); Pictures.Angles.Load(); }

 		/** @param canAdd False while the game plays */
 		void Draw(bool& isOpen, bool canAdd, const Theme& theme);
...
 		void UseItem(const AssetItem& item);
 		void DrawArrow(const AssetItem& item, float x, float y);
 		void DrawPicture(const AssetItem& item, const Theme& theme, const ImVec2& corner, const ImVec2& size);
+		void TurnPicture(const AssetItem& item, const ImVec2& corner, const ImVec2& size);
 		void DrawMenu();
 		void ApplyRequests(const ImGuiMultiSelectIO& io);
 		std::vector<std::string> GetSelected(const std::string& first) const;
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 		const ImVec2 text = ImGui::GetFont()->CalcTextSizeA(iconSize, FLT_MAX, 0.0f, icon);
 		const bool isFaulty = canShow && Pictures.IsFaulty(item.ID, ImGui::GetTime());
 		list->AddText(ImGui::GetFont(), iconSize, corner + 0.5f * (size - text), isFaulty ? ImGui::GetColorU32(ImGuiCol_TextDisabled) : GetColor(item.Kind, theme), icon);
+	}
+
+	// Lies on the tile, so a drag here does not take the file along
+	void AssetPanel::TurnPicture(const AssetItem& item, const ImVec2& corner, const ImVec2& size)
+	{
+		if (Pictures.GetTurned() != item.ID) return;
+		ImGui::SetCursorScreenPos(corner);
+		ImGui::InvisibleButton("##Turn", size);
+		if (ImGui::IsItemActive())
+			Pictures.Turn(-0.7f * ImGui::GetIO().MouseDelta.x, 0.7f * ImGui::GetIO().MouseDelta.y);
+		if (ImGui::IsItemHovered())
+			ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeAll);
+		ImGui::GetWindowDrawList()->AddRect(corner, corner + size, ImGui::GetColorU32(ImGuiCol_CheckMark), ImGui::GetStyle().FrameRounding, 0, 2.0f);
+		const bool isElsewhere = ImGui::IsMouseClicked(ImGuiMouseButton_Left) && !ImGui::IsItemHovered();
+		if (isElsewhere || ImGui::IsKeyPressed(ImGuiKey_Escape, false))
+			m_Next = [this, time = ImGui::GetTime()] { Pictures.StopTurning(time); };
 	}

 	void AssetPanel::DrawList(const Theme& theme, const ImGuiMultiSelectIO& io)
...
 				ImGui::SetItemTooltip("%s", item.ID.c_str());

 				DrawPicture(item, theme, corner, ImVec2(width, picture));
+				TurnPicture(item, corner, ImVec2(width, picture));

 				// Two lines. The end of a name says more than the middle, such as brick_wall_diff.jpg
 				const float space = width - 2.0f * padding;
...
 			m_Next = [this, objects] { AddToScene(objects); };
 		if (item->Kind == AssetKind::Folder && ImGui::MenuItem(m_Places.IsFavorite(item->ID) ? "Remove from the Favorites" : "Add to the Favorites"))
 			m_Places.SwitchFavorite(item->ID);
+		// Chapter 72b
+		if (Options.Tiles && Pictures.Options.Show && Previews::CanShow(item->Kind))
+		{
+			if (ImGui::MenuItem("Turn the Picture"))
+				m_Next = [this, id = item->ID, time = ImGui::GetTime()] { Pictures.StartTurning(id, time); };
+			if (ImGui::MenuItem("Reset the Picture", nullptr, false, Pictures.Angles.IsChanged(item->ID)))
+				Pictures.Angles.Reset(item->ID);
+		}
 		if (m_Search[0] != '\0' && ImGui::MenuItem("Show in Its Folder"))
 			m_Next = [this, id = item->ID] { Show(id); };
 		if (ImGui::MenuItem("Copy the Path"))
```

The invisible button lies on top of the tile and takes the mouse. So ImGui does not begin a drag of the file.

**Update `Tests/src/PreviewTests.cpp`:**

```diff
 	studio.Clear();
 }

+TEST_CASE_FIXTURE(PreviewFixture, "The angles come back, for each asset")
+{
+	PreviewAngles angles(Folder / "angles.json");
+	angles.Set("assets/a.glb", { 120.0f, -10.0f });
+	angles.Set("assets/b.glb#mesh/0", { 5.0f, 6.0f });
+	angles.Set("assets/c.glb", { 1.0f, 1.0f });
+	angles.Reset("assets/c.glb");
+
+	PreviewAngles next(Folder / "angles.json");
+	next.Load();
+	CHECK(next.Get("assets/a.glb") == StudioAngle{ 120.0f, -10.0f });
+	CHECK(next.Get("assets/b.glb#mesh/0") == StudioAngle{ 5.0f, 6.0f });
+	CHECK(next.Get("assets/c.glb") == StudioAngle());
+	CHECK_FALSE(next.IsChanged("assets/c.glb"));
+}
+
 using Texts = std::vector<std::string>;

 TEST_CASE("Only what somebody sees is waiting, and only if it is missing or old")
```

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

### Check it

Open the scene `street.scene` in the editor:

1. **Open the folder `materials`** and take your hand off the mouse. One tile after the other gets its picture. Below the tiles, you see how many are missing:

   ![The folder materials with pictures: spheres of bricks, stones, glass and gold](../images/72b-materials.png)

2. **Search for `.gl`.** You see all models, as in the second picture of this chapter. Scroll down: the next ones come when you stop.
3. **Change a material.** Select an object, and change the color of its material in the inspector. The tile follows as soon as you let go. Press Ctrl+Z, and it goes back.
4. **Break a file.** Write a few letters at the beginning of a `.material` file with a text editor. The tile gets a grey icon, and the console says why. Repair it, and the picture is back.
5. **Turn a duck.** Search for `Duck.glb`, click on the tile with the right button, choose "Turn the Picture", and drag in the tile. Escape or a click somewhere else ends it:

   | Before | While you turn it |
   |---|---|
   | ![The tile of the duck. It looks to the right](../images/72b-turn-before.png) | ![The tile has a bright frame. We see the duck from behind](../images/72b-turn-after.png) |

6. **Play the game** with F5 and open another folder. The tiles keep their icons, because a file that loads would stop the game for a moment. They get their pictures after Stop.
7. **Choose another background** in the menu of the panel, or in the preferences:

   ![The page Previews of the preferences, with Pictures and Background of the Pictures](../images/72b-options.png)

---

## What Does It Cost?

Measured in Release on Linux, with an NVIDIA graphics card:

| What | Cost |
|---|---|
| Loading a file for its picture | 33 ms on average, 497 ms for the slowest one |
| Drawing one picture | 0.3 to 1.6 ms |
| The very first picture | 9 to 12 ms, because the GPU gets its textures and shaders ready |
| Memory of one picture | 0.35 MB. We keep up to 300, so 105 MB at most |

And the graphics memory of the whole editor, with the 35 models of the same project:

| When | Memory |
|---|---|
| Before | 735 MB |
| While the pictures are made, at the peak | 1300 MB |
| When all are ready and the files are freed | 800 MB |

---

## Limits of the Method

- **Loading stops the editor.** If you begin to work in the moment in which a large model is loaded, you wait for up to half a second.
- **The pictures are gone after the program ends.** The next time, all files are loaded again.
- **No pictures of textures, skies and scenes** yet.
- **An object can disappear in the background.** The side of `house_brick.prefab` has the same grey as the default color. Choose another one.
- **Small things far apart** give an almost empty picture, because all of them have to fit.
- **A picture shows the quality of its moment.** If you switch from "Low" to "High", the old pictures stay as they are.
- **A model shows only the time of its own file.** If you change a material or a texture that it uses, its picture stays old.
- **A model that the scene uses** is not loaded again when its file changes (**Chapter 57**). Its new picture still shows the old model, until you start the editor again.
- **Compressed models** that our loader cannot read keep their icon.
- **Not tried on Windows.** The code compiles with clang-cl and passes the tests, but nobody has looked at the window.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The lights of the scene change when a picture is made | Both scenes write into the same `LightManager` | One `SceneState` for each scene |
| Gold and chrome are black | The studio has no sky | Keep the sky, and hide it behind a `Backdrop` |
| Lines go through the pictures | `DebugDraw` belongs to the active scene | `withShared` in `DebugLinePass::Upload()` |
| Each tile shows the same object | All tiles have the texture of the view | Copy it before the next asset comes |
| The pictures are upside down | OpenGL has the lowest row first | Swap the coordinates in `AddImageRounded()` |
| The editor hangs on a broken file | It is loaded again in each frame | Remember the fault, together with the stamp |
| The editor crashes after a new build of the game | The studio still has a component from the old library | `Clear()` and `Renew()` before the library goes |
| A prefab without a mesh gives a camera at infinity | The box around no points is infinitely large | Look at `points.empty()` first |
| The color of a material is back at its old value after an undo | `RemoveUnused()` has thrown the unsaved values away | Wait until nothing is unsaved |

---

## Milestone

**Chapter 72b Complete — Previews**

At this point, your engine has:

**A renderer for several scenes**, with one state for each of them.

**A studio** that shows any object in the same size and the same light.

**Pictures in the asset browser**, made only for what you see, and only while you do nothing.

**A view of your own** for each asset.

---

## Exercises

1. **A picture with the right quality.** Put the quality settings into the stamp, so that a change of the level makes new pictures. *Check:* open `materials`, change the level in the preferences, and take your hand off the mouse. The number below the tiles counts down once.
2. **A light that you choose.** Add an option for the brightness of the sun in the studio, from 0 to 10, and put it into the stamp too. *Check:* with 0, the spheres have light from the sky only, and all bright points of the sun are gone.
3. **Follow the materials.** Let a prefab get a new picture when a material file changes that it uses. The stamp must not load anything, so remember the names of the files while the studio is filled, and put their times into the stamp. *Check:* show `prefabs`, and change the color in `plaster_cream.material` with a text editor. The houses with this plaster get new pictures.

---

## What's Next

You close the editor, open it again, and all pictures are gone. It loads two seconds of files for something that it already knew yesterday. And the folder with your textures still shows one icon forty times.

**Chapter 72c: Thumbnails** writes the pictures to the disk, and shows textures, skies and whole scenes.

> **Next:** Chapter 72c: Thumbnails *(planned)*

> **Previous:** [Chapter 72: Asset Browser](72_AssetBrowser.md)

> **Index:** [Table of Contents](INDEX.md)
