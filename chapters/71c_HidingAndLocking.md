\newpage

# Chapter 71c: Hiding and Locking

A large scene is full of things that are in your way. In this chapter, you can hide them in the editor, or let your clicks go through them. The game does not notice either. At the end, a new panel tells you what a picture consists of, and what it costs.

---

## Introduction

Set the **Hour** of the street to 12, and look at it from behind its left side:

![The dark back of a house fills the viewport. The icons of the street lamps show weakly through it, and each line of the tree has an eye](../images/71c-before.png)

The duck is on the other side of the house. You can fly around the house. Or you can switch the house off with the eye in the tree, which we have since **Chapter 69**. Then you see the duck. And if you forget the eye and save, the player gets a street with a gap in it.

There is a second problem. Drag a rectangle over the ducks of DuckDuckRun, and the floor below them is selected too. A floor is almost always below something, and you rarely want to click on it.

**This chapter's solution** separates two questions that had the same answer until now: does it exist, and do I want to see it?

The idea to keep from this chapter:

> **The scene says what exists. The view says what you see of it.**

---

## What We're Building

![The same place without the house. Behind the gap are the street, the lamps and a duck on a box. The pavement around the duck lies in the shade. In the tree, only Left House 2 has an eye, and it is crossed out](../images/71c-hidden.png)

| Class / File | Description |
|---|---|
| **RenderView** update | Two sets of entities: what this picture leaves out, and what a click does not find. |
| **Visibility** | What the user has hidden and locked, for whole branches. Remembers it for each scene. |
| **HierarchyPanel** update | An eye and a lock in each line. |
| **EntityCommands** update | A menu **Visibility** with keys. |
| **Renderer** update | Counts draw calls and triangles. |
| **StatisticsPanel** | Times of all passes, draw calls, triangles, and what the scene has. |

The new keys:

| Key | What it does |
|---|---|
| **H** | Hide what is selected, or show it |
| **Shift+H** | Show only what is selected, and again: show the rest |
| **Alt+H** | Show everything |
| **L** | Lock or unlock |
| **Alt+L** | Unlock everything |
| **Alt+Shift+A** | Switch it off or on in the game |

The last one is what the eye did before. The check box in the inspector (**Chapter 70**) still does it too.

---

## Background

### Where does "hidden" belong?

We could give each hidden entity a component, like `Inactive` (**Chapter 53**). The renderer would skip it, and we would be done. But a component belongs to the scene:

- Every view would hide the entity, not only the viewport of the editor.
- The file of the scene would contain it, or we would need a special case to leave it out.
- Undo (**Chapter 70e**) would see a change of the scene. You press Ctrl+Z to take back a move, and a house appears.

So we put it where lines, icons and the grid are since **Chapter 71b**: into the view. The renderer gets a set of entities and leaves them out. It does not know why.

### A set that is quick to ask

The renderer asks "is it in the set?" once for each object in each frame. EnTT has the right thing for that, and uses it for all of its components: `entt::sparse_set`. It is made of two arrays. One is indexed by the number of the entity, and says at which place of the other one the entity is. A question is two reads from memory, no matter how large the set is.

It has one rule. An entity can be in the set only once, and you have to check that yourself before `push()`.

### What about the shadow?

A hidden house still throws its shadow, and a hidden lamp still gives light. This looks like a mistake at first, but there are two reasons for it.

The first one is about you. You hide the house to work on what is behind it. If the light changed, you would choose colors for a street that the player never sees.

The second one is the way the frame works. Shadow map and lights are made once for all views (**Chapter 67**). A shadow without the house would need a second shadow map, only for this view.

### Marks and branches

You hide a house, not its 30 parts. So the mark is at one entity, and everything below it follows. The tree has to tell you which of these it is:

| In the tree | Meaning |
|---|---|
| Strong, crossed-out eye | This entity has the mark |
| Weak, crossed-out eye | Something above it has the mark |
| Weak, open eye | It is visible, but something below it is hidden |
| Nothing | Visible, with everything below it |

The lock works in the same way.

---

## Step 1: What a View Leaves Out

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "SSREffect.h"
 #include "SelectionPass.h"
 #include <entt/entity/entity.hpp>
+#include <entt/entity/sparse_set.hpp>
 #include <memory>
 #include <optional>
 #include <string>
...
 		std::vector<ViewIcon> Icons;    // Stay until somebody changes them
 		std::optional<GridLook> Grid;   // None: no grid

+		// Only single entities count, so whoever hides a branch adds everything below it too (Chapter 71c)
+		entt::sparse_set Hidden;        // Not in this picture. They still throw shadows and give light
+		entt::sparse_set Locked;        // The answer to a question leaves them out, as if they were made of air
+
 		// =====================================================================
 		// What the renderer keeps here
 		// =====================================================================
...

 		// The objects in the view, without instanced ones (Chapter 62). Made again in each frame
 		std::vector<entt::entity> VisibleObjects;
+		std::vector<entt::entity> VisibleInstances;   // The instanced ones, which nobody tests (Chapter 71c)

 		/**
 		 * Makes the textures for the size, if there are none yet. False if there is nothing to draw into.
```

The view has a list of its visible objects since **Chapter 62**. Instanced objects were not in it: each render path, the prepass and the clicks searched the scene for them. We would have to check the set in all of these places. With a second list, the renderer checks it in one place, and everybody uses the result:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 		 */
 		std::vector<entt::entity> CollectVisible(const Scene& scene, const Frustum& frustum);

+		/**
+		 * The lists of a view, without what it hides (Chapter 71c).
+		 */
+		void CollectObjects(RenderView& view, const Scene& scene, const Frustum& frustum);
+
 		void DrawCullingShapes(const RenderView& view, const Scene& scene, const Frustum& frustum) const;

 		/**
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 				if (!view->FreezeCulling)
 					view->CullingView = view->ActiveCamera->GetProjectionMatrix() * view->ActiveCamera->GetViewMatrix();
 				const Frustum cameraView(view->CullingView);
-				view->VisibleObjects = CollectVisible(scene, cameraView);
+				CollectObjects(*view, scene, cameraView);
 				DrawCullingShapes(*view, scene, cameraView);
 			}

...
 		// =====================================================================
 		// 1. Shadow Pass (shared across all render paths and views)
 		// =====================================================================
-		// Without an instanced shader the main pass skips instanced objects, so no other pass may draw them
+		// Without an instanced shader the main pass skips instanced objects, so they throw no shadow either
 		const bool drawInstanced = m_InstancedShader != nullptr;

 		ShadowData shadowData;
...
 				visible.push_back(entity);
 		}
 		return visible;
+	}
+
+	void SceneRenderer::CollectObjects(RenderView& view, const Scene& scene, const Frustum& frustum)
+	{
+		view.VisibleObjects = CollectVisible(scene, frustum);
+		std::erase_if(view.VisibleObjects, [&view](entt::entity entity) { return view.Hidden.contains(entity); });
+
+		// Without a shader for them, no pass may draw them, or they would leave depth without a color
+		view.VisibleInstances.clear();
+		if (!m_InstancedShader) return;
+		for (auto [entity, object, instances] :
+			scene.GetRegistry().view<const MeshRenderer, const Instances>(entt::exclude<Inactive>).each())
+		{
+			if (object.MeshPtr && !view.Hidden.contains(entity))
+				view.VisibleInstances.push_back(entity);
+		}
 	}

 	void SceneRenderer::DrawCullingShapes(const RenderView& view, const Scene& scene, const Frustum& frustum) const
...
 		RenderPath& path = GetPath(view);
 		if (!path.ProvidesGBufferDepth())
 			view.Geometry = {};  // From another path. It is large, so do not keep it
-		const bool drawInstanced = m_InstancedShader != nullptr;

 		// =====================================================================
 		// 2. Depth/Normal Prepass (Chapter 45)
...
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
 			GPUTimer::Scope scope(&view.Timer, "Prepass");
-			prepassOutput = m_DepthPrepass->Process(view.Prepass, view.HDRDepth, scene, view.VisibleObjects, camera, renderer, drawInstanced, m_EnableNormalMaps);
+			prepassOutput = m_DepthPrepass->Process(view.Prepass, view.HDRDepth, scene, view.VisibleObjects, view.VisibleInstances, camera, renderer, m_EnableNormalMaps);
 		}

 		// =====================================================================
```

**The objects for shadows** come from another list, `m_ShadowCasters`. We do not touch it, so the shadow stays.

**If there is no shader for instanced objects**, the list is empty. So the prepass needs no `drawInstanced` any more:

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h`:**

```diff
 		 * @param targets Of the view (Chapter 67)
 		 * @param depth Depth-stencil texture shared with the main pass (Chapter 67)
 		 * @param objects The objects in the view, all with a mesh (Chapter 62)
-		 * @param drawInstanced False when the main pass does not draw instanced objects
+		 * @param instances The instanced objects in the view. Empty when the main pass does not draw them (Chapter 71c)
 		 * @param useNormalMaps As in the main pass (Chapter 65)
 		 * @return Depth and normal textures. Normals are in world space, alpha is 0 for the background
 		 */
 		PrepassOutput Process(PrepassTargets& targets, const std::shared_ptr<Texture>& depth,
-			Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
-			Renderer& renderer, bool drawInstanced = true, bool useNormalMaps = true);
+			Scene& scene, const std::vector<entt::entity>& objects, const std::vector<entt::entity>& instances,
+			Camera& camera, Renderer& renderer, bool useNormalMaps = true);

 		bool IsValid() const { return m_IsValid; }

```

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 	}

 	PrepassOutput DepthNormalPrepass::Process(PrepassTargets& targets, const std::shared_ptr<Texture>& depth,
-		Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
-		Renderer& renderer, bool drawInstanced, bool useNormalMaps)
+		Scene& scene, const std::vector<entt::entity>& objects, const std::vector<entt::entity>& instances,
+		Camera& camera, Renderer& renderer, bool useNormalMaps)
 	{
 		PrepassOutput result;

...
 		}
 		renderer.DisableFaceCulling();

-		if (drawInstanced)
+		if (!instances.empty())
 		{
 			m_InstancedShader->Bind();
 			m_InstancedShader->SetMatrix4fv("u_View", view);
 			m_InstancedShader->SetMatrix4fv("u_Projection", projection);

-			for (auto [entity, object, instances] :
-				scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Inactive>).each())
+			for (entt::entity entity : instances)
 			{
-				if (!object.MeshPtr) continue;
-
+				const auto& object = registry.get<MeshRenderer>(entity);
 				object.MeshPtr->Bind();
 				renderer.DrawInstanced(
 					object.MeshPtr->GetVertexArray(),
 					object.MeshPtr->GetIndexBuffer(),
 					*m_InstancedShader,
-					instances.Count
+					registry.get<Instances>(entity).Count
 				);
 			}
 		}
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff

 	void ForwardRenderPath::RenderInstancedObjects(const RenderPassData& data)
 	{
-		for (auto [entity, object, instances] :
-			data.ScenePtr->GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Inactive>).each())
-		{
-			if (object.MeshPtr)
-				RenderInstancedObject(object, instances.Count, data);
-		}
+		const entt::registry& registry = data.ScenePtr->GetRegistry();
+		for (entt::entity entity : data.View->VisibleInstances)  // Chapter 71c
+			RenderInstancedObject(registry.get<MeshRenderer>(entity), registry.get<Instances>(entity).Count, data);
 	}

 	void ForwardRenderPath::ExecuteTransparent(const RenderPassData& data)
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 		}
 		renderer.DisableFaceCulling();

-		// Without an instanced shader nobody draws their color, so they must not leave depth either
-		if (!data.InstancedShader) return;
+		if (data.View->VisibleInstances.empty()) return;  // Chapter 71c

 		m_GeometryInstancedShader->Bind();
 		m_GeometryInstancedShader->SetMatrix4fv("u_View", view);
 		m_GeometryInstancedShader->SetMatrix4fv("u_Projection", projection);

-		for (auto [entity, object, instances] :
-			scene.GetRegistry().view<MeshRenderer, Instances>(entt::exclude<Inactive>).each())
-		{
-			if (!object.MeshPtr) continue;
-
+		for (entt::entity entity : data.View->VisibleInstances)
+		{
+			const auto& object = registry.get<MeshRenderer>(entity);
 			object.MeshPtr->Bind();
 			renderer.DrawInstanced(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(),
-				*m_GeometryInstancedShader, instances.Count);
+				*m_GeometryInstancedShader, registry.get<Instances>(entity).Count);
 		}
 	}

```

Forward+ inherits this function from Forward, so it needs no change.

Next, the clicks and the outline from **Chapter 71**:

**Update `VizEngine/src/VizEngine/Renderer/SelectionPass.h`:**

```diff
 	private:
 		void Begin(const Camera& camera, bool listAll);
 		void Draw(const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer);
-		void DrawBranch(const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer);
+		void DrawBranch(const RenderView& view, const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer);

 		std::shared_ptr<Shader> m_Shader;
 		std::shared_ptr<Shader> m_InstancedShader;
```

**Update `VizEngine/src/VizEngine/Renderer/SelectionPass.cpp`:**

```diff
 		renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_Shader);
 	}

-	void SelectionPass::DrawBranch(const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer)
-	{
-		Draw(scene, entity, number, renderer);
+	void SelectionPass::DrawBranch(const RenderView& view, const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer)
+	{
+		if (!view.Hidden.contains(entity))  // Chapter 71c
+			Draw(scene, entity, number, renderer);
 		for (entt::entity child : scene.GetChildren(entity))
-			DrawBranch(scene, child, number, renderer);
+			DrawBranch(view, scene, child, number, renderer);
 	}

 	void SelectionPass::Pick(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer, IconPass& icons)
...
 			renderer.DisableDepthTest();

 		Begin(camera, area.All);
-		for (entt::entity entity : view.VisibleObjects)
-			Draw(scene, entity, entt::to_integral(entity), renderer);
-		for (entt::entity entity : scene.GetRegistry().view<const MeshRenderer, const Instances>(entt::exclude<Inactive>))
-			Draw(scene, entity, entt::to_integral(entity), renderer);
+		for (const std::vector<entt::entity>* objects : { &view.VisibleObjects, &view.VisibleInstances })
+			for (entt::entity entity : *objects)
+				if (!view.Locked.contains(entity))  // Chapter 71c
+					Draw(scene, entity, entt::to_integral(entity), renderer);
 		for (size_t i = 0; i < view.Icons.size(); i++)  // Chapter 71b
-			icons.DrawNumber(view, i, entt::to_integral(view.Icons[i].Entity), area.All, camera, renderer);
+			if (!view.Locked.contains(view.Icons[i].Entity))
+				icons.DrawNumber(view, i, entt::to_integral(view.Icons[i].Entity), area.All, camera, renderer);

 		renderer.DisableFaceCulling();
 		renderer.EnableDepthTest();
...
 		const auto mark = [&](entt::entity entity, uint32_t number)
 		{
 			if (!isThere(entity)) return;
-			DrawBranch(scene, entity, number, renderer);
+			DrawBranch(view, scene, entity, number, renderer);
 			for (size_t i = 0; i < view.Icons.size(); i++)  // Chapter 71b
 			{
 				const entt::entity owner = view.Icons[i].Entity;
```

**A locked object writes no number.** So the pixel keeps the number of whatever is behind it. That is all a lock is. The rectangle and the list of a right click read the same numbers, and they work too.

**`DrawBranch()` goes on below a hidden entity.** You will see in Step 2 that a parent can be hidden while its child is visible.

**The outline ignores the lock.** You can still select a locked entity in the tree, and then you want to see where it is.

At last, the shapes. The function got only the list of lines. Now it gets the view, which has the lines and the set:

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.h`:**

```diff
 {
 	class Scene;
 	class SceneRenderer;
+	struct RenderView;
 	struct CameraLens;
 	struct DirectionalLight;
 	struct PointLight;
...
 	};

 	/**
-	 * Adds lines to a list: the shapes of all components that have one, such as the range of a point light,
+	 * Adds lines to a view: the shapes of all components that have one, such as the range of a point light,
 	 * and axes for a selected entity if nothing in its branch has a mesh.
 	 * Call it once per frame, after Scene::UpdateWorldTransforms().
 	 * @param selected Everything below them counts too. An entity can be gone
...
 	 * @param renderer nullptr: no shape for the sun
 	 * @param activeCameraToo For a picture that another camera takes (Chapter 67b)
 	 */
-	VizEngine_API void DrawEntityShapes(LineList& lines, const Scene& scene, const std::vector<entt::entity>& selected,
+	VizEngine_API void DrawEntityShapes(RenderView& view, const Scene& scene, const std::vector<entt::entity>& selected,
 		bool all, float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo = false);

 	// The shapes of our own components (Chapter 71b)
```

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.cpp`:**

```diff

 #include "EntityShapes.h"
 #include "LightManager.h"
+#include "RenderView.h"
 #include "SceneRenderer.h"
 #include "ShadowPass.h"
 #include "VizEngine/Core/ComponentRegistry.h"
...
 			|| std::any_of(children.begin(), children.end(), [&](entt::entity child) { return HasMesh(scene, child); });
 	}

-	void DrawEntityShapes(LineList& lines, const Scene& scene, const std::vector<entt::entity>& selected,
+	void DrawEntityShapes(RenderView& view, const Scene& scene, const std::vector<entt::entity>& selected,
 		bool all, float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo)
 	{
 		const auto& registry = scene.GetRegistry();
+		LineList& lines = view.Lines;
 		// We are inside the view of the active camera, so there is nothing to see. Unless we use another one (Chapter 67b)
-		const entt::entity hidden = activeCameraToo ? entt::entity(entt::null) : scene.GetActiveCamera();
+		const entt::entity ours = activeCameraToo ? entt::entity(entt::null) : scene.GetActiveCamera();
 		const auto isSelected = [&](entt::entity entity)
 		{
 			return std::any_of(selected.begin(), selected.end(), [&](entt::entity each)
...
 			if (!entities) continue;
 			for (entt::entity entity : *entities)
 			{
-				if (entity == hidden || registry.all_of<Inactive>(entity) || !(all || isSelected(entity))) continue;
+				if (entity == ours || view.Hidden.contains(entity) || registry.all_of<Inactive>(entity) || !(all || isSelected(entity))) continue;
 				const auto* world = registry.try_get<WorldTransform>(entity);
 				type.DrawShape(registry, entity, { scene, entity, world ? world->Matrix : glm::mat4(1.0f), aspectRatio, renderer, lines });
 			}
...
 		// A selected entity can be gone. With a mesh, also in one of its children, it has an outline already
 		for (entt::entity entity : selected)
 		{
-			if (registry.valid(entity) && entity != hidden && registry.all_of<WorldTransform>(entity) && !HasMesh(scene, entity))
+			if (registry.valid(entity) && entity != ours && !view.Hidden.contains(entity) && registry.all_of<WorldTransform>(entity) && !HasMesh(scene, entity))
 				lines.Axes(registry.get<WorldTransform>(entity).Matrix);
 		}
 	}
```

Everybody who calls it changes one word:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 				// Chapter 61. Only in the window, not in the second view (Chapter 71b)
 				VizEngine::RenderView& window = VizEngine::Engine::Get().GetWindowView();
 				const std::vector<entt::entity> selected = m_ShowShapes ? std::vector{ m_SelectedObject } : std::vector<entt::entity>{};
-				VizEngine::DrawEntityShapes(window.Lines, scene, selected, m_ShowAllShapes, GetAspectRatio(), m_SceneRenderer);
+				VizEngine::DrawEntityShapes(window, scene, selected, m_ShowAllShapes, GetAspectRatio(), m_SceneRenderer);
 			}, RunWhenStopped);
 		runtime.AddSystem("Picture", Phase::LateUpdate, [this](Scene&, float) { UpdatePicture(); }, RunWhenStopped);
 		runtime.AddSystem("Second View", Phase::LateUpdate, [this](Scene&, float) { UpdateSecondView(); }, RunWhenStopped);  // Chapter 67
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff

 	void ViewportPanel::AddHelpers(const VizEngine::Scene& scene, const Theme& theme)
 	{
-		VizEngine::DrawEntityShapes(m_View->Lines, scene, m_View->Selected, Options.ShowShapes, 16.0f / 9.0f,
+		VizEngine::DrawEntityShapes(*m_View, scene, m_View->Selected, Options.ShowShapes, 16.0f / 9.0f,
 			&Engine::Get().GetSceneRenderer(), true);
 		UpdateIcons(scene, theme);
 		m_View->Grid.reset();
```

**Update `Tests/src/DebugDrawTests.cpp`:**

```diff
 #include <VizEngine/Core/Scene.h>
 #include <VizEngine/Renderer/DebugDraw.h>
 #include <VizEngine/Renderer/EntityShapes.h>
+#include <VizEngine/Renderer/RenderView.h>

 #include <gtc/matrix_transform.hpp>

...
 	}
 	scene.SetActiveCamera(eye);

-	VizEngine::LineList lines;
+	VizEngine::RenderView view("Test", 1, 1, false);  // Without a picture, it needs no window (Chapter 71c)
+	VizEngine::LineList& lines = view.Lines;
 	auto count = [&](entt::entity selected, bool all)
 	{
 		lines.Clear();
 		scene.UpdateWorldTransforms();
-		VizEngine::DrawEntityShapes(lines, scene, { selected }, all, 1.5f, nullptr);
+		VizEngine::DrawEntityShapes(view, scene, { selected }, all, 1.5f, nullptr);
 		return lines.GetLines().size();
 	};

...
 	registry.emplace<VizEngine::Transform>(copy);
 	REQUIRE(scene.SetParent(lamp, copy));
 	CHECK(count(copy, false) == 96);        // The light is a part of it
-	VizEngine::DrawEntityShapes(lines, scene, { copy, lamp }, false, 1.5f, nullptr);
+	VizEngine::DrawEntityShapes(view, scene, { copy, lamp }, false, 1.5f, nullptr);
 	CHECK(lines.GetLines().size() == 2 * 96);  // Once for both, after the ones from before
 	CHECK(DebugDraw::GetLines().empty());
+
+	// Chapter 71c
+	view.Hidden.push(lamp);
+	CHECK(count(copy, false) == 0);
 }
```

**Update `Tests/src/ViewportIconTests.cpp`:**

```diff
 #include <VizEngine/Core/ComponentRegistry.h>
 #include <VizEngine/Core/Light.h>
 #include <VizEngine/Renderer/EntityShapes.h>
+#include <VizEngine/Renderer/RenderView.h>

 #include <algorithm>
 #include <string>
...
 	registry.emplace<Gate>(gate);
 	scene.UpdateWorldTransforms();

-	LineList lines;
-	DrawEntityShapes(lines, scene, { fence }, false, 1.0f, nullptr);
+	RenderView view("Test", 1, 1, false);
+	const LineList& lines = view.Lines;
+	DrawEntityShapes(view, scene, { fence }, false, 1.0f, nullptr);
 	REQUIRE(lines.GetLines().size() == 1 + 3);  // And its axes, because there is no mesh
 	CHECK(lines.GetLines()[0].To == glm::vec4(3.0f, 0.0f, 5.0f, 1.0f));

-	lines.Clear();
-	DrawEntityShapes(lines, scene, {}, true, 1.0f, nullptr);
+	view.Lines.Clear();
+	DrawEntityShapes(view, scene, {}, true, 1.0f, nullptr);
 	CHECK(lines.GetLines().size() == 1 + 96);
 }
```

Nobody fills the sets yet, so all pictures look as before.

---

## Step 2: What the User Has Hidden

Now the editor. This class knows nothing about pictures, so we can test it:

**Create `Editor/src/Core/Visibility.h`:**

```cpp
// Editor/src/Core/Visibility.h
// Chapter 71c: Hiding and Locking — what the viewport does not show, and what a click does not find.

#pragma once

#include <VizEngine/Core/Scene.h>

#include <entt/entity/sparse_set.hpp>

#include <array>
#include <filesystem>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace Editor
{
	enum class Mark { Hidden, Locked };

	/** How a mark concerns an entity. */
	enum class MarkState
	{
		None,
		Own,
		Above,  // Something above it has the mark, so it counts here too
		Below,   // Only something below it has the mark
		Outside  // Of the branches that Isolate() shows
	};

	inline bool IsMarked(MarkState state) { return state != MarkState::None && state != MarkState::Below; }

	/**
	 * The user marks an entity, and everything below it follows. The scene does not know anything about it.
	 * Like the selection, it remembers IDs, because the entities are others after loading (Chapter 69).
	 */
	class Visibility
	{
	public:
		/** @param file Has the marks of all scenes */
		explicit Visibility(std::filesystem::path file) : m_File(std::move(file)) {}

		/** Another scene is open. @param path Empty: a new one, without marks. Nothing is saved for it */
		void Load(const std::string& path);
		/** After Save As. The marks stay, and belong to the new path too. */
		void SetPath(const std::string& path);

		/** Once per frame, before anybody asks. */
		void Update(const VizEngine::Scene& scene);

		// As of the last Update()
		MarkState GetState(Mark mark, entt::entity entity) const;
		/** All entities with the mark, with their branches. During isolation, also everything outside of it. */
		const entt::sparse_set& GetEntities(Mark mark) const { return Get(mark).Entities; }

		/**
		 * If the first one has the mark, take it from all of them and from everything above them. Otherwise, mark them all.
		 * If the first one is outside of the isolated branches, all of them join in.
		 */
		void Switch(Mark mark, VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
		/** For the hidden ones, isolation ends too. */
		void Clear(Mark mark);
		bool HasAny(Mark mark) const { return !Get(mark).IDs.empty() || (mark == Mark::Hidden && m_IsIsolated); }

		/**
		 * Show only these branches. Until StopIsolating(), all changes to the hidden entities are temporary.
		 * What comes into the scene later is visible.
		 */
		void Isolate(VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
		void StopIsolating();
		bool IsIsolated() const { return m_IsIsolated; }

	private:
		struct Marked
		{
			std::set<VizEngine::UUID> IDs;
			entt::sparse_set Entities;
			entt::sparse_set Own;
			entt::sparse_set Above;  // Everything that has a marked entity below it
		};
		const Marked& Get(Mark mark) const { return m_Marks[static_cast<size_t>(mark)]; }
		Marked& Get(Mark mark) { return m_Marks[static_cast<size_t>(mark)]; }
		void Save() const;

		std::filesystem::path m_File;
		std::string m_Path;
		std::array<Marked, 2> m_Marks;

		bool m_IsIsolated = false;
		std::set<VizEngine::UUID> m_Outside;  // Of the isolated branches
		entt::sparse_set m_OutsideEntities;
		std::set<VizEngine::UUID> m_Kept;     // What was hidden before
	};
}
```

**It remembers IDs, not entities**, as the selection does (**Chapter 69**). After loading or undo, the entities are new, but their IDs are the same. So a hidden house that you delete and bring back with Ctrl+Z is still hidden.

**Create `Editor/src/Core/Visibility.cpp`:**

```cpp
// Editor/src/Core/Visibility.cpp

#include "Visibility.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <utility>

namespace Editor
{
	using VizEngine::Scene;
	using VizEngine::UUID;

	// One group of the file. A field cannot be a set of IDs, but a list of texts (Chapter 70d)
	struct SavedMarks
	{
		std::vector<std::string> Hidden;
		std::vector<std::string> Locked;
	};

	static void Describe(VizEngine::FieldFile& file, const std::string& path, SavedMarks& marks)
	{
		// The whole path, as for the place of the camera (Chapter 67c)
		file.AddGroup(VizEngine::Paths::ToUtf8(VizEngine::Paths::Resolve(path)), marks)
			.Field("Hidden", &SavedMarks::Hidden)
			.Field("Locked", &SavedMarks::Locked);
	}

	static std::set<UUID> ToIDs(const std::vector<std::string>& texts)
	{
		std::set<UUID> ids;
		for (const std::string& text : texts)
			if (const auto id = UUID::FromText(text))  // People can edit the file
				ids.insert(*id);
		return ids;
	}

	static std::vector<std::string> ToTexts(const std::set<UUID>& ids)
	{
		std::vector<std::string> texts;
		for (const UUID& id : ids)
			texts.push_back(id.ToText());
		return texts;
	}

	static void AddBranch(const Scene& scene, entt::entity entity, entt::sparse_set& entities)
	{
		if (entities.contains(entity)) return;  // With everything below it
		entities.push(entity);
		for (entt::entity child : scene.GetChildren(entity))
			AddBranch(scene, child, entities);
	}

	void Visibility::Load(const std::string& path)
	{
		m_IsIsolated = false;
		m_Path = path;
		SavedMarks saved;
		if (!path.empty())
		{
			VizEngine::FieldFile file(m_File);
			Describe(file, path, saved);
			file.Read();
		}
		Get(Mark::Hidden).IDs = ToIDs(saved.Hidden);
		Get(Mark::Locked).IDs = ToIDs(saved.Locked);
	}

	void Visibility::SetPath(const std::string& path)
	{
		if (path == m_Path) return;
		m_Path = path;
		Save();
	}

	// At each change, so a crash loses nothing
	void Visibility::Save() const
	{
		if (m_Path.empty()) return;
		SavedMarks saved{ ToTexts(m_IsIsolated ? m_Kept : Get(Mark::Hidden).IDs), ToTexts(Get(Mark::Locked).IDs) };
		VizEngine::FieldFile file(m_File);
		Describe(file, m_Path, saved);
		file.Save();
	}

	void Visibility::Update(const Scene& scene)
	{
		const auto identities = scene.GetRegistry().view<const VizEngine::Identity>();
		for (Marked& marked : m_Marks)
		{
			for (entt::sparse_set* entities : { &marked.Entities, &marked.Own, &marked.Above })
				entities->clear();
			if (marked.IDs.empty()) continue;
			for (auto [entity, identity] : identities.each())  // One way through all of them, as in Selection
			{
				if (!marked.IDs.contains(identity.ID)) continue;
				marked.Own.push(entity);
				AddBranch(scene, entity, marked.Entities);
				for (entt::entity above = scene.GetParent(entity); above != entt::null && !marked.Above.contains(above); above = scene.GetParent(above))
					marked.Above.push(above);
			}
		}
		m_OutsideEntities.clear();
		if (!m_IsIsolated) return;
		entt::sparse_set& hidden = Get(Mark::Hidden).Entities;
		for (auto [entity, identity] : identities.each())
		{
			if (!m_Outside.contains(identity.ID)) continue;
			m_OutsideEntities.push(entity);
			if (!hidden.contains(entity))
				hidden.push(entity);
		}
	}

	MarkState Visibility::GetState(Mark mark, entt::entity entity) const
	{
		const Marked& marked = Get(mark);
		if (marked.Own.contains(entity)) return MarkState::Own;
		if (mark == Mark::Hidden && m_OutsideEntities.contains(entity)) return MarkState::Outside;
		if (marked.Entities.contains(entity)) return MarkState::Above;
		return marked.Above.contains(entity) ? MarkState::Below : MarkState::None;
	}

	void Visibility::Switch(Mark mark, Scene& scene, const std::vector<entt::entity>& entities)
	{
		if (entities.empty()) return;
		if (mark == Mark::Hidden && m_IsIsolated && m_Outside.contains(scene.GetID(entities.front())))
		{
			entt::sparse_set shown;
			for (entt::entity entity : entities)
				AddBranch(scene, entity, shown);
			for (entt::entity entity : shown)
				m_Outside.erase(scene.GetID(entity));
			return;
		}
		std::set<UUID>& ids = Get(mark).IDs;
		const auto isMarked = [&](entt::entity entity) { return ids.contains(scene.GetID(entity)); };
		bool wasMarked = false;
		for (entt::entity entity = entities.front(); entity != entt::null; entity = scene.GetParent(entity))
			wasMarked |= isMarked(entity);

		for (entt::entity entity : entities)
		{
			if (!wasMarked)
				ids.insert(scene.GetID(entity));
			for (; wasMarked && entity != entt::null; entity = scene.GetParent(entity))
				ids.erase(scene.GetID(entity));
		}
		Save();
	}

	void Visibility::Clear(Mark mark)
	{
		if (mark == Mark::Hidden)
			m_IsIsolated = false;
		Get(mark).IDs.clear();
		Save();
	}

	void Visibility::Isolate(Scene& scene, const std::vector<entt::entity>& entities)
	{
		entt::sparse_set inside;
		for (entt::entity entity : entities)
			AddBranch(scene, entity, inside);
		m_Outside.clear();
		for (auto [entity, identity] : scene.GetRegistry().view<const VizEngine::Identity>().each())
			if (!inside.contains(entity))
				m_Outside.insert(identity.ID);

		std::set<UUID>& hidden = Get(Mark::Hidden).IDs;
		if (!m_IsIsolated)
			m_Kept = std::move(hidden);
		hidden.clear();  // Whoever wants to see only the lamp also wants to see its hidden parts
		m_IsIsolated = true;
	}

	void Visibility::StopIsolating()
	{
		if (!m_IsIsolated) return;
		m_IsIsolated = false;
		Get(Mark::Hidden).IDs = std::move(m_Kept);
	}
}
```

There is a lot in this file, so let us go through it.

**`Update()`** makes the sets anew in each frame. We could do it only after a change, but then we would have to notice every change: a new child, another parent, undo, a new build of the game. A set that is made anew cannot be out of date. We measure later what it costs.

**`Switch()` looks at the first entity** and does the same for all others. If you have selected a hidden and a visible house, you do not want them to change places. You want both of them gone, or both back.

**A click on a weak eye takes the mark from above.** The chimney is hidden because the house is. If a click only gave the chimney a mark or took one, nothing would change in the picture. So it goes up to the entity with the mark.

**`Isolate()`** shows only what is selected. It does not hide everything else with marks, because then nobody could tell them from your own marks afterwards. It keeps a second set, `m_Outside`. Your marks go into `m_Kept` and come back at the end. An entity that did not exist at the start is not in `m_Outside`, so what you create is visible.

**`MarkState::Outside`** looks unnecessary: such an entity is hidden, and so is one with `Above`. But `Above` promises that something above it has a mark. The first version of this code had no `Outside`. The tooltip went up in the tree to find the name of that entity, passed the root, and the editor crashed.

**Nobody removes the IDs of deleted entities.** You may bring them back with undo. And if the file of a prefab is missing (**Chapter 69d**), its parts are gone only until it is back. An ID in the file does no harm.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Theme.h
     src/Core/ViewportIcons.cpp
     src/Core/ViewportIcons.h
+    src/Core/Visibility.cpp
+    src/Core/Visibility.h
 )
 target_link_libraries(EditorCore PUBLIC VizEngineImGui)  # Only Style.cpp needs it, and draws nothing (Chapter 67d)
 target_include_directories(EditorCore PUBLIC src)
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/HistoryTests.cpp
     src/PickingTests.cpp
     src/ViewportIconTests.cpp
+    src/VisibilityTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/VisibilityTests.cpp`:**

```cpp
// Tests/src/VisibilityTests.cpp
// Chapter 71c: Hiding and Locking — marks of branches, showing only some of them, and the file.

#include <doctest.h>

#include "Core/Visibility.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Paths.h>

#include <filesystem>

using namespace VizEngine;
using Editor::Mark;
using Editor::MarkState;
using Editor::Visibility;

// With the drive on Windows. Without it, the path would not be a whole one
static std::string GetPath(const std::string& name)
{
	return Paths::ToUtf8(std::filesystem::temp_directory_path() / name);
}

namespace
{
	struct Street
	{
		Scene World;
		entt::entity House = World.Create("House");
		entt::entity Roof = World.Create("Roof");
		entt::entity Chimney = World.Create("Chimney");
		entt::entity Lamp = World.Create("Lamp");
		std::filesystem::path File = std::filesystem::temp_directory_path() / "VisibilityTests.json";
		Visibility Marks{ File };

		Street()
		{
			for (entt::entity entity : { House, Roof, Chimney, Lamp })
				World.GetRegistry().emplace<Transform>(entity);
			World.SetParent(Roof, House);
			World.SetParent(Chimney, Roof);
			std::filesystem::remove(File);
			Marks.Load(GetPath("street.scene"));
		}
		~Street() { std::filesystem::remove(File); }

		MarkState Get(entt::entity entity, Mark mark = Mark::Hidden)
		{
			Marks.Update(World);
			return Marks.GetState(mark, entity);
		}
		bool IsHidden(entt::entity entity)
		{
			Marks.Update(World);
			return Marks.GetEntities(Mark::Hidden).contains(entity);
		}
	};
}

TEST_CASE("Visibility: a mark counts for everything below it")
{
	Street street;
	street.Marks.Switch(Mark::Hidden, street.World, { street.Roof });
	CHECK(street.Get(street.House) == MarkState::Below);
	CHECK(street.Get(street.Roof) == MarkState::Own);
	CHECK(street.Get(street.Chimney) == MarkState::Above);
	CHECK(street.Get(street.Lamp) == MarkState::None);
	CHECK(street.Marks.GetEntities(Mark::Hidden).size() == 2);
	CHECK(street.Get(street.Roof, Mark::Locked) == MarkState::None);  // The two do not touch each other

	// A click on the dim eye of the chimney shows the roof too
	street.Marks.Switch(Mark::Hidden, street.World, { street.Chimney });
	CHECK(street.Get(street.Roof) == MarkState::None);
	CHECK_FALSE(street.Marks.HasAny(Mark::Hidden));
}

TEST_CASE("Visibility: the first of several entities decides")
{
	Street street;
	street.Marks.Switch(Mark::Locked, street.World, { street.Lamp });
	street.Marks.Switch(Mark::Locked, street.World, { street.Roof, street.Lamp });
	CHECK(street.Get(street.Roof, Mark::Locked) == MarkState::Own);
	CHECK(street.Get(street.Lamp, Mark::Locked) == MarkState::Own);
	street.Marks.Switch(Mark::Locked, street.World, { street.Lamp, street.Roof });
	CHECK_FALSE(street.Marks.HasAny(Mark::Locked));
}

TEST_CASE("Visibility: only the selection, and back")
{
	Street street;
	street.Marks.Switch(Mark::Hidden, street.World, { street.Chimney });
	street.Marks.Isolate(street.World, { street.Roof });
	CHECK(street.IsHidden(street.House));
	CHECK(street.IsHidden(street.Lamp));
	CHECK_FALSE(street.IsHidden(street.Roof));
	CHECK_FALSE(street.IsHidden(street.Chimney));  // It was hidden, but now we want to see all of the roof
	CHECK_FALSE(street.IsHidden(street.World.Create("New")));

	// What is outside can join
	CHECK(street.Get(street.Lamp) == MarkState::Outside);
	CHECK(street.Get(street.House) == MarkState::Outside);
	street.Marks.Switch(Mark::Hidden, street.World, { street.Lamp });
	CHECK_FALSE(street.IsHidden(street.Lamp));
	CHECK(street.IsHidden(street.House));

	street.Marks.Switch(Mark::Hidden, street.World, { street.Roof });  // Only until we go back
	CHECK(street.IsHidden(street.Roof));
	street.Marks.Isolate(street.World, { street.Lamp });
	street.Marks.StopIsolating();
	CHECK_FALSE(street.IsHidden(street.House));
	CHECK(street.Get(street.Roof) == MarkState::Below);
	CHECK(street.Get(street.Chimney) == MarkState::Own);

	street.Marks.Isolate(street.World, { street.Lamp });
	street.Marks.Clear(Mark::Hidden);
	CHECK_FALSE(street.Marks.IsIsolated());
	CHECK_FALSE(street.IsHidden(street.Chimney));
}

TEST_CASE("Visibility: each scene has its own marks in the file")
{
	Street street;
	street.Marks.Switch(Mark::Hidden, street.World, { street.Roof });
	street.Marks.Isolate(street.World, { street.Lamp });
	street.Marks.Switch(Mark::Locked, street.World, { street.House });  // Writes the file, but not what is only for now

	Visibility other(street.File);
	other.Load(GetPath("street.scene"));
	other.Update(street.World);
	CHECK(other.GetState(Mark::Hidden, street.Roof) == MarkState::Own);
	CHECK(other.GetState(Mark::Locked, street.House) == MarkState::Own);
	CHECK_FALSE(other.GetEntities(Mark::Hidden).contains(street.House));

	other.Load(GetPath("forest.scene"));
	CHECK_FALSE(other.HasAny(Mark::Hidden));
	other.Load("");
	other.Switch(Mark::Hidden, street.World, { street.Lamp });
	other.SetPath(GetPath("saved.scene"));  // The new scene gets a file
	other.Load(GetPath("street.scene"));
	CHECK(other.HasAny(Mark::Locked));
	other.Load(GetPath("saved.scene"));
	other.Update(street.World);
	CHECK(other.GetState(Mark::Hidden, street.Lamp) == MarkState::Own);
}
```

---

## Step 3: Eyes, Locks and Keys

First the tree. The column with the switch goes away, and two new ones take its place:

**Update `Editor/src/Panels/HierarchyPanel.h`:**

```diff
 #include "Core/SceneDocument.h"
 #include "Core/Selection.h"
 #include "Core/Theme.h"
+#include "Core/Visibility.h"

 #include <VizEngine/Core/FieldFile.h>
 #include <VizEngine/Core/Scene.h>
...
 		bool ShowGuides = true;
 		bool Stripes = false;
 		bool ShowChanges = true;  // Chapter 69c
+		bool AlwaysMarks = false;  // Eyes and locks, also in lines that have none (Chapter 71c)
 		float RowHeight = 1.3f;  // In letters

 		bool Follow = true;
...

 		static constexpr const char* Name = "Hierarchy";

-		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, const Theme& theme, const PartChangeMap& changes);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility, const Theme& theme, const PartChangeMap& changes);
 		void DescribeOptions(VizEngine::FieldFile& file);

 		// Chapter 69b
...
 		void DrawTop(VizEngine::Scene& scene, const Selection& selection);
 		void DrawLines(VizEngine::Scene& scene, Selection& selection, const Theme& theme);
 		void DrawLine(VizEngine::Scene& scene, Selection& selection, const Theme& theme, int index);
-		void DrawSwitch(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity);
+		void DrawVisibility(Mark mark, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity, bool isLineHovered);
 		void DrawNameField(VizEngine::Scene& scene, entt::entity entity);
 		void CountChanges(VizEngine::Scene& scene, const PartChangeMap& changes);
 		void DrawMark(const Theme& theme, const HierarchyLine& line) const;
...

 		// Chapter 69c
 		const PartChangeMap* m_Changes = nullptr;   // Only while it draws
+		Visibility* m_Visibility = nullptr;         // The same (Chapter 71c)
 		std::map<entt::entity, int> m_ChangesInside;  // For each copy, how many of its parts are changed or gone
 	};
 }
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 	// The Panel
 	// =========================================================================

-	void HierarchyPanel::Draw(bool& isOpen, Scene& scene, Selection& selection, const Theme& theme, const PartChangeMap& changes)
+	void HierarchyPanel::Draw(bool& isOpen, Scene& scene, Selection& selection, Visibility& visibility, const Theme& theme, const PartChangeMap& changes)
 	{
 		if (!isOpen) return;
 		if (!ImGui::Begin(Name, &isOpen))
...
 		const float bottom = ImGui::GetTextLineHeightWithSpacing();
 		m_Hovered = entt::null;
 		m_Changes = &changes;
+		m_Visibility = &visibility;
 		CountChanges(scene, changes);
 		DrawLines(scene, selection, theme);

...
 		if (Options.ShowKind)
 			flags |= ImGuiTableFlags_Resizable;
 		const ImVec2 size(0.0f, -ImGui::GetTextLineHeightWithSpacing());
-		if (!ImGui::BeginTable("Entities", 3, flags, size)) return;
+		if (!ImGui::BeginTable("Entities", 4, flags, size)) return;

 		ImGui::TableSetupColumn("Name", ImGuiTableColumnFlags_WidthStretch);
 		ImGui::TableSetupColumn("Kind", ImGuiTableColumnFlags_WidthFixed | (Options.ShowKind ? 0 : ImGuiTableColumnFlags_Disabled),
-			6.0f * ImGui::GetFontSize());
-		ImGui::TableSetupColumn("On", ImGuiTableColumnFlags_WidthFixed | ImGuiTableColumnFlags_NoResize, 1.6f * ImGui::GetFontSize());
+			4.2f * ImGui::GetFontSize());
+		for (const char* name : { "Eye", "Lock" })  // Chapter 71c
+			ImGui::TableSetupColumn(name, ImGuiTableColumnFlags_WidthFixed | ImGuiTableColumnFlags_NoResize, 1.2f * ImGui::GetFontSize());

 		// ImGui knows the rules for mouse and keyboard, we have the selection. Both sides only exchange requests
 		const ImGuiMultiSelectIO* io = ImGui::BeginMultiSelect(ImGuiMultiSelectFlags_ClearOnEscape | ImGuiMultiSelectFlags_ClearOnClickVoid
...
 		ImGui::SetNextItemSelectionUserData(ToUserData(line.Entity));
 		ImGui::TreeNodeEx("##Line", flags);

-		if (ImGui::IsItemHovered())
+		const bool isHovered = ImGui::IsItemHovered();
+		if (isHovered)
 			m_Hovered = line.Entity;

 		// A search opens its branches itself
...
 			ImGui::AlignTextToFramePadding();
 			ImGui::TextDisabled("%s", GetKindName(scene, line.Entity).c_str());
 		}
-		ImGui::TableNextColumn();
-		DrawSwitch(scene, selection, theme, line.Entity);
+		for (Mark mark : { Mark::Hidden, Mark::Locked })
+		{
+			ImGui::TableNextColumn();
+			DrawVisibility(mark, scene, selection, theme, line.Entity, isHovered);
+		}
 		ImGui::PopID();
 	}

...
 		}
 	}

-	void HierarchyPanel::DrawSwitch(Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity)
-	{
-		const bool isOn = scene.IsEnabled(entity);
+	// Chapter 71c
+	void HierarchyPanel::DrawVisibility(Mark mark, Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity, bool isLineHovered)
+	{
+		const MarkState state = m_Visibility->GetState(mark, entity);
+		const bool isMarked = IsMarked(state);
+		const bool isHiding = mark == Mark::Hidden;

 		// The arrow keys should stay in the tree
 		ImGui::PushItemFlag(ImGuiItemFlags_NoNav, true);
-		const bool isPressed = ImGui::InvisibleButton("Switch", ImVec2(1.6f * ImGui::GetFontSize(), ImGui::GetFrameHeight()));
+		const bool isPressed = ImGui::InvisibleButton(isHiding ? "Eye" : "Lock", ImVec2(1.2f * ImGui::GetFontSize(), ImGui::GetFrameHeight()));
 		ImGui::PopItemFlag();
 		const bool isHovered = ImGui::IsItemHovered();
-		ImGui::SetItemTooltip("%s", isOn ? "Switch off, with everything below" : "Switch on");
-
-		const char* icon = isOn ? Icons::Eye : Icons::EyeOff;
 		const ImVec2 min = ImGui::GetItemRectMin();
 		const ImVec2 max = ImGui::GetItemRectMax();
-		const ImVec2 size = ImGui::CalcTextSize(icon);
-		const float alpha = isHovered || !isOn ? 1.0f : 0.6f;
-		ImGui::GetWindowDrawList()->AddText(ImVec2(0.5f * (min.x + max.x - size.x), 0.5f * (min.y + max.y - size.y)),
-			ImGui::GetColorU32(ToColor(isHovered ? theme.Text : theme.DimText, alpha)), icon);
-
+
+		if (isHovered && ImGui::BeginTooltip())
+		{
+			if (state == MarkState::Above)
+			{
+				entt::entity above = scene.GetParent(entity);
+				while (m_Visibility->GetState(mark, above) != MarkState::Own)
+					above = scene.GetParent(above);
+				ImGui::Text("%s with \"%s\". A click changes both", isHiding ? "Hidden" : "Locked", GetName(scene, above).c_str());
+			}
+			else if (state == MarkState::Outside)
+				ImGui::TextUnformatted("Hidden, because only the selection is visible. Show it too");
+			else if (isHiding)
+				ImGui::TextUnformatted(isMarked ? "Show it in the viewport" : "Hide it in the viewport. The game does not change");
+			else
+				ImGui::TextUnformatted(isMarked ? "Let clicks in the viewport find it" : "Clicks in the viewport go through it");
+			if (state == MarkState::Below)
+				ImGui::TextDisabled(isHiding ? "Something below it is hidden" : "Something below it is locked");
+			ImGui::EndTooltip();
+		}
+
+		// Nothing in most lines, or the few that matter would be hard to find
+		if (state != MarkState::None || isLineHovered || isHovered || Options.AlwaysMarks)
+		{
+			const char* icon = isHiding ? (isMarked ? Icons::EyeOff : Icons::Eye) : (isMarked ? Icons::Lock : Icons::LockOpen);
+			const ImVec2 size = ImGui::CalcTextSize(icon);
+			const float alpha = isHovered || state == MarkState::Own ? 1.0f : state == MarkState::None ? 0.4f : 0.6f;
+			ImGui::GetWindowDrawList()->AddText(ImVec2(0.5f * (min.x + max.x - size.x), 0.5f * (min.y + max.y - size.y)),
+				ImGui::GetColorU32(ToColor(isHovered || state == MarkState::Own ? theme.Text : theme.DimText, alpha)), icon);
+		}
 		if (!isPressed) return;

-		// One of the selected lines switches all of them
-		if (!selection.Contains(scene.GetID(entity)))
-		{
-			scene.SetEnabled(entity, !isOn);
-			return;
-		}
-		for (entt::entity each : selection.GetEntities(scene))
-			scene.SetEnabled(each, !isOn);
+		// One of the selected lines changes all of them
+		std::vector<entt::entity> entities = { entity };
+		if (selection.Contains(scene.GetID(entity)))
+			for (entt::entity each : selection.GetEntities(scene))
+				if (each != entity)
+					entities.push_back(each);
+		m_Visibility->Switch(mark, scene, entities);
 	}

 	// =========================================================================
...
 			.Field("Guides", &HierarchyOptions::ShowGuides).Help("Lines from a parent down to its last child")
 			.Field("Stripes", &HierarchyOptions::Stripes)
 			.Field("Changes", &HierarchyOptions::ShowChanges).Help("A dot at each part of a prefab copy that is different from the prefab")
+			.Field("Always Eyes and Locks", &HierarchyOptions::AlwaysMarks).Help("Otherwise only in the line below the mouse, and where something is hidden or locked")
 			.Field("Row Height", &HierarchyOptions::RowHeight, { 1.0f, 2.5f })
 			.Field("Parts of Prefabs", &HierarchyOptions::ShowParts)
 			.Field("Switched Off", &HierarchyOptions::ShowDisabled)
```

**Most lines are empty.** With an eye and a lock in each of 468 lines, you would not find the three that matter. So both icons show up in the line below the mouse, and wherever they say something. If you prefer to see them always, there is an option.

**Two columns need more room than one.** So the column with the type gets narrower, and long names are not cut off more than before.

**The tooltip says what a click does**, and that the game stays as it is. Someone who knows the old eye finds out here.

The commands get a menu of their own:

**Update `Editor/src/EntityCommands.h`:**

```diff
 		EditingOptions Options;

 		/** @param showFault Tells the user why something is impossible */
-		EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, History& history,
+		EntityCommands(Selection& selection, Visibility& visibility, HierarchyPanel& hierarchy, const ViewportPanel& viewport, History& history,
 			std::function<void(const std::string&)> showFault);

 		void AddCommands(std::vector<Command>& commands);
...
 		void SaveAsPrefab();
 		void DrawSaveAsPrefab();

+		// Chapter 71c
+		void AddVisibilityCommands(std::vector<Command>& commands);
+		std::vector<entt::entity> GetMainFirst() const;
+
 		Selection& m_Selection;
+		Visibility& m_Visibility;
 		HierarchyPanel& m_Hierarchy;
 		const ViewportPanel& m_Viewport;
 		History& m_History;  // Chapter 70e
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 #include <VizEngine/Engine.h>
 #include <VizEngine/Log.h>

+#include <algorithm>
 #include <utility>

 namespace Editor
 {
 	static VizEngine::Scene& GetScene() { return VizEngine::Engine::Get().GetSceneRuntime().GetScene(); }

-	EntityCommands::EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, History& history,
+	EntityCommands::EntityCommands(Selection& selection, Visibility& visibility, HierarchyPanel& hierarchy, const ViewportPanel& viewport, History& history,
 		std::function<void(const std::string&)> showFault)
-		: m_Selection(selection), m_Hierarchy(hierarchy), m_Viewport(viewport), m_History(history), m_ShowFault(std::move(showFault))
+		: m_Selection(selection), m_Visibility(visibility), m_Hierarchy(hierarchy), m_Viewport(viewport), m_History(history), m_ShowFault(std::move(showFault))
 	{
 	}

...
 		commands.push_back({ "Prefab", "Revert Part", "", [this] { RevertParts(); }, {}, isPart });
 		commands.push_back({ "Prefab", "Revert Whole Copy", "", [this] { VizEngine::RevertPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
 		commands.push_back({ "Prefab", "Unpack", "", [this] { VizEngine::UnpackPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
+		AddVisibilityCommands(commands);
+	}
+
+	// Chapter 71c
+	std::vector<entt::entity> EntityCommands::GetMainFirst() const
+	{
+		std::vector<entt::entity> entities = m_Selection.GetEntities(GetScene());
+		if (const auto main = std::find(entities.begin(), entities.end(), m_Selection.GetMain()); main != entities.end())
+			std::iter_swap(main, entities.begin());
+		return entities;
+	}
+
+	void EntityCommands::AddVisibilityCommands(std::vector<Command>& commands)
+	{
+		const auto isSelected = [this] { return m_Selection.GetMain() != entt::null; };
+		const auto addMark = [&](Mark mark, const char* name, const char* opposite, const char* keys)
+		{
+			Command command{ "Visibility", name, keys, [this, mark] { m_Visibility.Switch(mark, GetScene(), GetMainFirst()); }, {}, isSelected };
+			command.Label = [this, mark, name, opposite]
+			{
+				return IsMarked(m_Visibility.GetState(mark, m_Selection.GetMain())) ? opposite : name;
+			};
+			commands.push_back(std::move(command));
+		};
+		addMark(Mark::Hidden, "Hide", "Show", "H");
+		commands.push_back({ "Visibility", "Only the Selection", "Shift+H", [this]
+		{
+			if (m_Visibility.IsIsolated())
+				m_Visibility.StopIsolating();
+			else
+				m_Visibility.Isolate(GetScene(), m_Selection.GetEntities(GetScene()));
+		}, [this] { return m_Visibility.IsIsolated(); }, [this, isSelected] { return m_Visibility.IsIsolated() || isSelected(); } });
+		commands.push_back({ "Visibility", "Show Everything", "Alt+H", [this] { m_Visibility.Clear(Mark::Hidden); }, {}, [this] { return m_Visibility.HasAny(Mark::Hidden); } });
+		addMark(Mark::Locked, "Lock", "Unlock", "L");
+		commands.push_back({ "Visibility", "Unlock Everything", "Alt+L", [this] { m_Visibility.Clear(Mark::Locked); }, {}, [this] { return m_Visibility.HasAny(Mark::Locked); } });
+
+		// The only one of them that changes the scene. The eye in the tree did it from Chapter 69 on
+		Command off{ "Visibility", "Switch Off in the Game", "Alt+Shift+A", [this]
+		{
+			const bool isOn = GetScene().IsEnabled(m_Selection.GetMain());
+			for (entt::entity entity : m_Selection.GetEntities(GetScene()))
+				GetScene().SetEnabled(entity, !isOn);
+		}, {}, isSelected };
+		off.Label = [this, isSelected] { return isSelected() && !GetScene().IsEnabled(m_Selection.GetMain()) ? "Switch On in the Game" : "Switch Off in the Game"; };
+		commands.push_back(std::move(off));
 	}

 	void EntityCommands::DescribeOptions(VizEngine::FieldFile& file)
...
 		m_IsBelow = false;
 		ImGui::Separator();
 		DrawMenuItems(commands, "Edit");
+		ImGui::Separator();
+		if (ImGui::BeginMenu("Visibility##Menu"))  // Chapter 71c
+		{
+			DrawMenuItems(commands, "Visibility");
+			ImGui::EndMenu();
+		}
 		const entt::entity main = m_Selection.GetMain();
 		if (main == entt::null) return;
 		ImGui::Separator();
```

**`GetMainFirst()`** exists because `Switch()` looks at the first entity. The menu says "Hide" or "Show" for the main entity, so that one has to come first.

**H in a text field writes an H.** `RunShortcuts()` takes care of this since **Chapter 69b**. While you fly with the right mouse button, it does not run at all.

Icons of hidden entities have to disappear, or you could still click on a lamp that is not there:

**Update `Editor/src/Core/ViewportIcons.h`:**

```diff
 	 * Call it after Scene::UpdateWorldTransforms().
 	 * @param color Of all icons but the lights, which have their own
 	 */
-	std::vector<EntityIcon> ListIcons(const VizEngine::Scene& scene, const IconOptions& options, const glm::vec3& color);
+	std::vector<EntityIcon> ListIcons(const VizEngine::Scene& scene, const IconOptions& options, const glm::vec3& color,
+		const entt::sparse_set& hidden);

 	/** All letters that ListIcons() can use with the components that are registered now. */
 	std::set<std::string> ListIconLetters();
```

**Update `Editor/src/Core/ViewportIcons.cpp`:**

```diff
 		return brightness > 0.0f ? diffuse / brightness : glm::vec3(1.0f);
 	}

-	std::vector<EntityIcon> ListIcons(const VizEngine::Scene& scene, const IconOptions& options, const glm::vec3& color)
+	std::vector<EntityIcon> ListIcons(const VizEngine::Scene& scene, const IconOptions& options, const glm::vec3& color,
+		const entt::sparse_set& hidden)
 	{
 		std::vector<EntityIcon> icons;
 		if (!options.Show) return icons;
...
 		const entt::registry& registry = scene.GetRegistry();
 		for (auto [entity, world] : registry.view<const VizEngine::WorldTransform>(entt::exclude<VizEngine::Inactive>).each())
 		{
+			if (hidden.contains(entity)) continue;  // Chapter 71c
 			const auto add = [&, place = world.GetPosition()](const glm::vec3& tint, const std::string& letter)
 			{
 				icons.push_back({ entity, place, tint, letter });
```

**Update `Tests/src/ViewportIconTests.cpp`:**

```diff

 	const glm::vec3 white(1.0f);
 	Editor::IconOptions options;
+	entt::sparse_set hidden;  // Chapter 71c
 	const auto list = [&]
 	{
 		scene.UpdateWorldTransforms();
-		return Editor::ListIcons(scene, options, white);
+		return Editor::ListIcons(scene, options, white, hidden);
 	};
 	const auto find = [&](entt::entity entity) -> std::string
 	{
...
 	options = {};
 	scene.SetEnabled(lamp, false);
 	CHECK(find(lamp).empty());
+	options.Show = true;
+	hidden.push(fence);
+	CHECK(find(fence).empty());
+	CHECK(list().size() == 1);
+	hidden.clear();
 	options.Show = false;
 	CHECK(list().empty());

```

The viewport takes the sets over into its view:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 #include "Core/Picking.h"
 #include "Core/Theme.h"
 #include "Core/ViewportIcons.h"
+#include "Core/Visibility.h"

 #include <VizEngine/Core/Scene.h>
 #include <VizEngine/Renderer/RenderView.h>
...
 		 */
 		bool Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme);

-		/** After Scene::UpdateWorldTransforms(): shapes, icons and the grid for the next picture (Chapter 71b). */
-		void AddHelpers(const VizEngine::Scene& scene, const Theme& theme);
+		/** After Scene::UpdateWorldTransforms(): shapes, icons and the grid for the next picture (Chapter 71b), without what is hidden. */
+		void AddHelpers(const VizEngine::Scene& scene, const Visibility& visibility, const Theme& theme);

 		/** The panel itself. It also notes how large the next picture has to be. */
-		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility);

 		// Chapter 71
 		void Focus(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
...
 	private:
 		CameraInput ReadInput(const VizEngine::Scene& scene, const Selection& selection);
 		void DrawOverlay() const;
+		void DrawIsolation(const ImVec2& corner, const ImVec2& size, Visibility& visibility);  // Chapter 71c
 		void UpdateIcons(const VizEngine::Scene& scene, const Theme& theme);  // Chapter 71b

 		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff

 	// ----- Helpers (Chapter 71b) -----

-	void ViewportPanel::AddHelpers(const VizEngine::Scene& scene, const Theme& theme)
-	{
+	void ViewportPanel::AddHelpers(const VizEngine::Scene& scene, const Visibility& visibility, const Theme& theme)
+	{
+		// Chapter 71c
+		for (auto [mine, theirs] : { std::pair{ &m_View->Hidden, Mark::Hidden }, std::pair{ &m_View->Locked, Mark::Locked } })
+		{
+			const entt::sparse_set& entities = visibility.GetEntities(theirs);
+			mine->clear();
+			mine->push(entities.begin(), entities.end());
+		}
 		VizEngine::DrawEntityShapes(*m_View, scene, m_View->Selected, Options.ShowShapes, 16.0f / 9.0f,
 			&Engine::Get().GetSceneRenderer(), true);
 		UpdateIcons(scene, theme);
...
 		}

 		m_View->Icons.clear();
-		for (const EntityIcon& icon : ListIcons(scene, Icons, theme.Text))
+		for (const EntityIcon& icon : ListIcons(scene, Icons, theme.Text, m_View->Hidden))
 		{
 			auto area = m_IconAreas.find(icon.Letter);
 			if (area == m_IconAreas.end())
...
 		// A button keeps the mouse until it is let go, also outside of the panel. The keyboard does not reach it
 		ImGui::SetCursorScreenPos(corner);
 		ImGui::PushItemFlag(ImGuiItemFlags_NoNav, true);
+		ImGui::SetNextItemAllowOverlap();  // For the button of DrawIsolation() (Chapter 71c)
 		ImGui::InvisibleButton("Picture", size);
 		ImGui::PopItemFlag();
 		m_IsHovered = ImGui::IsItemHovered();
...
 		ImGui::EndPopup();
 	}

-	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection)
+	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility)
 	{
 		m_IsVisible = m_IsHovered = false;
 		if (!isOpen) return;
...
 				Engine::Get().GetUIManager().Image(
 					reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), size.x, size.y);
 				HandleMouse(corner, size);  // Chapter 71
+				DrawIsolation(corner, size, visibility);
 			}
 			DrawOverlay();
 			ImGui::PopStyleVar();  // Not for the popup
...
 		}
 		ImGui::End();
 		ImGui::PopStyleVar();
+	}
+
+	// Nobody should look for objects that are gone only because of a key (Chapter 71c)
+	void ViewportPanel::DrawIsolation(const ImVec2& corner, const ImVec2& size, Visibility& visibility)
+	{
+		if (!visibility.IsIsolated()) return;
+		const char* text = "Only the selection is visible. Show the rest";
+		const float width = ImGui::CalcTextSize(text).x + 2.0f * ImGui::GetStyle().FramePadding.x;
+		ImGui::SetCursorScreenPos(corner + ImVec2(0.5f * (size.x - width), size.y - 1.5f * ImGui::GetFrameHeight()));
+		if (ImGui::Button(text))
+			visibility.StopIsolating();
 	}

 	void ViewportPanel::DrawOverlay() const
```

**A `sparse_set` cannot be copied**, so we empty ours and push all entities.

**The button in the picture** is there for the day when you press Shift+H by mistake. Without it, your whole scene would be gone, and nothing would tell you why. The picture itself is a large invisible button (**Chapter 71**). `SetNextItemAllowOverlap()` lets another one lie on top of it.

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/LogHistory.h"
 #include "Core/RenderingOptions.h"
 #include "Core/Selection.h"
+#include "Core/Visibility.h"
 #include "EntityCommands.h"
 #include "Layouts.h"
 #include "Panels/ConsolePanel.h"
...
 		unsigned int m_Hook = 0;

 		Selection m_Selection;  // All panels share it (Chapter 69)
+		Visibility m_Visibility{ VizEngine::Paths::GetUserFile(".visibility.json") };  // Chapter 71c
 		SceneFiles m_SceneFiles{ m_Selection };  // Chapter 67e
 		bool m_IsSameScene = false;  // It comes again after a new build of the game (Chapter 67f)

 		HierarchyPanel m_Hierarchy;  // Chapter 69
-		EntityCommands m_Entities{ m_Selection, m_Hierarchy, m_Viewport, m_SceneFiles.GetHistory(), [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
+		EntityCommands m_Entities{ m_Selection, m_Visibility, m_Hierarchy, m_Viewport, m_SceneFiles.GetHistory(), [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
 		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); },  // Chapter 70
 			[this](const ChangeLine& change, entt::entity copy) { m_Entities.Apply(change, copy); } };  // Chapter 70b
 		void SelectEntity(entt::entity entity);
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		// Lights and cameras have no mesh (Chapter 61). The long name, because the game may have a system "Helpers"
 		runtime.AddSystem("Editor: Helpers", VizEngine::Phase::LateUpdate, [this](VizEngine::Scene& scene, float)
 		{
-			m_Viewport.AddHelpers(scene, m_Appearance.GetTheme());  // Chapter 71b
+			m_Visibility.Update(scene);  // Chapter 71c
+			m_Viewport.AddHelpers(scene, m_Visibility, m_Appearance.GetTheme());  // Chapter 71b
 		}, VizEngine::RunWhenStopped);

 		m_Viewport.Create();
...
 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
 	{
 		if (!m_IsSameScene && !m_SceneFiles.GetHistory().IsRestoring())  // Chapter 70e
+		{
 			m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
+			m_Visibility.Load(Engine::Get().GetSceneRuntime().GetScenePath());  // Chapter 71c
+		}
 		m_Viewport.ForgetEntities();  // Chapter 71
 		m_SceneFiles.OnSceneLoaded();
 		m_Selection.Update(scene);  // The entities are new, also if it is the same scene (Chapter 69)
...
 		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal())
 			RunShortcuts(m_Commands);
 		PlacePanels();
-		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
+		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
 		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
-		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection);
+		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility);
 		m_Console.Draw(m_Open.Console, m_Appearance);
 		m_History.Draw(m_Open.History, m_SceneFiles);

...
 			isWidgetActive = false;
 		m_SceneFiles.Draw(m_Appearance.GetTheme(), hasInput, isWidgetActive || VizEngine::Input::IsCursorCaptured());
 		m_Viewport.SetScenePath(Engine::Get().GetSceneRuntime().GetScenePath());  // Save As changes it
+		m_Visibility.SetPath(Engine::Get().GetSceneRuntime().GetScenePath());
 	}

 	void EditorApp::ApplyRendering()
```

**`Load()` stands inside of the condition.** After undo or a new build of the game, the same scene comes again. Nothing should change for you then, so isolation goes on too.

Build and start the editor. Everything from the table of keys works now.

---

## Step 4: Counting

You have hidden half of the street. Is the picture faster now? The overlay (**Chapter 67c**) shows only the time of the whole frame. We want to know more, and most of it is already there. Somebody only has to count:

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff

 namespace VizEngine
 {
+    // What Draw() and DrawInstanced() have done (Chapter 71c)
+    struct DrawCount
+    {
+        uint64_t Calls = 0;
+        uint64_t Triangles = 0;
+
+        DrawCount operator-(const DrawCount& other) const { return { Calls - other.Calls, Triangles - other.Triangles }; }
+    };
+
     class VizEngine_API Renderer
     {
     public:
...
         void ClearColor(const float clearColor[4]);  // Color only, keeps depth and stencil (Chapter 45)
         void ClearNumbers(uint32_t number);          // The color of a texture with whole numbers (Chapter 71)
         void SetViewport(int x, int y, int width, int height);
-        void Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader) const;
+        void Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader);

         // Shadow mapping helpers
         void EnablePolygonOffset(float factor, float units);
...
         // =====================================================================

         void DrawInstanced(const VertexArray& va, const IndexBuffer& ib,
-                           const Shader& shader, int instanceCount) const;
+                           const Shader& shader, int instanceCount);

         // Chapter 67: Tools such as RenderDoc show everything between the two below this name
         void PushDebugGroup(const std::string& name);
...
         void EnableScissorTest(int x, int y, int width, int height);
         void DisableScissorTest();

+        // Since the start of the program. The cost of a pass is the difference between before and after it (Chapter 71c)
+        const DrawCount& GetDrawn() const { return m_Drawn; }
+
     private:
+        DrawCount m_Drawn;
         std::vector<std::array<int, 4>> m_ViewportStack;
     };
 }
```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
         glViewport(x, y, width, height);
     }

-    void Renderer::Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader) const
+    void Renderer::Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader)
     {
         shader.Bind();
         va.Bind();
         ib.Bind();
         glDrawElements(GL_TRIANGLES, ib.GetCount(), GL_UNSIGNED_INT, nullptr);
+        m_Drawn.Calls++;
+        m_Drawn.Triangles += ib.GetCount() / 3;
     }

     void Renderer::PushDebugGroup(const std::string& name)
...
     // =========================================================================

     void Renderer::DrawInstanced(const VertexArray& va, const IndexBuffer& ib,
-                                 const Shader& shader, int instanceCount) const
+                                 const Shader& shader, int instanceCount)
     {
         shader.Bind();
         va.Bind();
         ib.Bind();

         glDrawElementsInstanced(GL_TRIANGLES, ib.GetCount(), GL_UNSIGNED_INT, nullptr, instanceCount);
+        m_Drawn.Calls++;
+        m_Drawn.Triangles += static_cast<uint64_t>(ib.GetCount() / 3) * instanceCount;
     }

     // =========================================================================
```

**The numbers only grow.** So nobody has to set them to zero at the right moment. Whoever wants to know the cost of something takes the number before and after it:

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "VizEngine/Core.h"
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/OpenGL/GPUTimer.h"
+#include "VizEngine/OpenGL/Renderer.h"
 #include "Bloom.h"
 #include "DeferredRenderPath.h"
 #include "DepthNormalPrepass.h"
...
 		// The objects in the view, without instanced ones (Chapter 62). Made again in each frame
 		std::vector<entt::entity> VisibleObjects;
 		std::vector<entt::entity> VisibleInstances;   // The instanced ones, which nobody tests (Chapter 71c)
+		DrawCount Drawn;                              // For this picture, without the shadow map

 		/**
 		 * Makes the textures for the size, if there are none yet. False if there is nothing to draw into.
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include "VizEngine/OpenGL/Renderer.h"
 #include "RenderPassData.h"
 #include <entt/entity/entity.hpp>
 #include <array>
...
 		// In the last frame, without instanced objects
 		size_t GetObjectCount() const { return m_ObjectCount; }
 		size_t GetShadowCasterCount() const { return m_ShadowCasters.size(); }
+		const DrawCount& GetShadowDrawn() const { return m_ShadowDrawn; }  // For all views together (Chapter 71c)

 		// The timer of the engine. May be null
 		void SetCPUTimer(CPUTimer* timer) { m_CPUTimer = timer; }
...
 		// Culling (Chapter 62). The list is made again in each frame
 		std::vector<entt::entity> m_ShadowCasters;   // In the box of the sun
 		size_t m_ObjectCount = 0;
+		DrawCount m_ShadowDrawn;                     // Chapter 71c
 		bool m_EnableCulling = true;
 		CPUTimer* m_CPUTimer = nullptr;

```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		const bool drawInstanced = m_InstancedShader != nullptr;

 		ShadowData shadowData;
+		const DrawCount before = renderer.GetDrawn();
 		if (drawShadows)
 		{
 			GPUTimer::Scope scope(m_Timer.get(), "Shadow");
 			shadowData = m_ShadowPass->Process(scene, m_ShadowCasters, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
 		}
+		m_ShadowDrawn = renderer.GetDrawn() - before;

 		// =====================================================================
 		// The rest of the frame, once per view (Chapter 67)
...
 		{
 			// Around all passes of the view, so that a tool shows which picture they belong to
 			renderer.PushDebugGroup(view->Name);
+			const DrawCount start = renderer.GetDrawn();
 			RenderPicture(*view, scene, renderer, shadowData, environment, look);
+			view->Drawn = renderer.GetDrawn() - start;
 			renderer.PopDebugGroup();

 			view->Timer.EndFrame();
```

**Passes that fill the whole picture are not in it**, such as SSAO and bloom. They draw a single triangle without going through `Draw()`. Their cost is in their pixels, and you see it in their times.

The timers (**Chapter 50**) answer only if you know the name of a pass. The Sandbox has a list of names, and with each new pass we had to add one. Now they return everything they have:

**Update `VizEngine/src/VizEngine/Core/TimeAverages.h`:**

```diff
 		float Get(const std::string& name) const;
 		float GetTotal() const;

-	private:
 		struct Time
 		{
 			std::string Name;
 			double Milliseconds = 0.0;
 		};

+		/** All of them, in the order in which they were added (Chapter 71c). */
+		const std::vector<Time>& GetAll() const { return m_Averages; }
+
+	private:
 		std::vector<Time> m_Sums;      // Since m_Start
 		std::vector<Time> m_Averages;  // Of the last finished half second
 		int m_FrameCount = 0;
```

**Update `VizEngine/src/VizEngine/OpenGL/GPUTimer.h`:**

```diff
 		 * The sum of all passes.
 		 */
 		float GetTotalMilliseconds() const { return m_Averages.GetTotal(); }
+		const std::vector<TimeAverages::Time>& GetTimes() const { return m_Averages.GetAll(); }  // Chapter 71c

 	private:
 		struct Pass
```

**Update `VizEngine/src/VizEngine/Core/CPUTimer.h`:**

```diff
 		 */
 		float GetMilliseconds(const std::string& name) const { return m_Averages.Get(name); }
 		float GetTotalMilliseconds() const { return m_Averages.GetTotal(); }
+		const std::vector<TimeAverages::Time>& GetTimes() const { return m_Averages.GetAll(); }  // Chapter 71c

 	private:
 		void AddTimeSinceLast();
```

---

## Step 5: The Statistics Panel

What a scene has is a question for the scene, not for the renderer:

**Create `Editor/src/Core/SceneStatistics.h`:**

```cpp
// Editor/src/Core/SceneStatistics.h
// Chapter 71c: Hiding and Locking — what a scene consists of, in numbers.

#pragma once

#include <VizEngine/Core/Scene.h>

#include <cstdint>
#include <string>
#include <vector>

namespace Editor
{
	/** Without what is switched off, except for the first and the last number. */
	struct SceneStatistics
	{
		size_t Entities = 0;
		size_t Objects = 0;    // With a mesh
		size_t Copies = 0;     // Of single objects that are drawn many times (Chapter 35)
		size_t Lights = 0;     // Without the sun
		size_t Cameras = 0;
		size_t Off = 0;        // With everything below them
	};

	SceneStatistics CountScene(const VizEngine::Scene& scene);

	/** Of these entities and everything below them. Nothing counts twice. */
	uint64_t CountTriangles(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);

	/** "1 234 567" is easier to read than "1234567". */
	std::string FormatCount(uint64_t count);
}
```

**Create `Editor/src/Core/SceneStatistics.cpp`:**

```cpp
// Editor/src/Core/SceneStatistics.cpp

#include "SceneStatistics.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Mesh.h>

#include <algorithm>
#include <iterator>
#include <set>

namespace Editor
{
	using VizEngine::Inactive;

	template <typename... Components>
	static size_t Count(const entt::registry& registry)
	{
		const auto view = registry.view<const Components...>(entt::exclude<Inactive>);
		return static_cast<size_t>(std::distance(view.begin(), view.end()));
	}

	SceneStatistics CountScene(const VizEngine::Scene& scene)
	{
		const entt::registry& registry = scene.GetRegistry();
		SceneStatistics result;
		result.Entities = registry.view<const VizEngine::Identity>().size();
		result.Objects = Count<VizEngine::MeshRenderer>(registry);
		for (auto [entity, instances] : registry.view<const VizEngine::Instances>(entt::exclude<Inactive>).each())
			result.Copies += instances.Count;
		result.Lights = Count<VizEngine::PointLight>(registry);
		result.Cameras = Count<VizEngine::CameraLens>(registry);
		result.Off = registry.view<const Inactive>().size();
		return result;
	}

	uint64_t CountTriangles(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities)
	{
		const entt::registry& registry = scene.GetRegistry();
		std::set<entt::entity> visited;
		const auto count = [&](const auto& self, entt::entity entity) -> uint64_t
		{
			if (!visited.insert(entity).second) return 0;
			uint64_t triangles = 0;
			if (const auto* object = registry.try_get<VizEngine::MeshRenderer>(entity); object && object->MeshPtr)
			{
				const auto* instances = registry.try_get<VizEngine::Instances>(entity);
				triangles = static_cast<uint64_t>(object->MeshPtr->GetIndexBuffer().GetCount() / 3) * (instances ? instances->Count : 1);
			}
			for (entt::entity child : scene.GetChildren(entity))
				triangles += self(self, child);
			return triangles;
		};
		uint64_t triangles = 0;
		for (entt::entity entity : entities)
			triangles += count(count, entity);
		return triangles;
	}

	std::string FormatCount(uint64_t count)
	{
		std::string text = std::to_string(count);
		for (size_t place = text.size(); place > 3; place -= 3)
			text.insert(place - 3, " ");
		return text;
	}
}
```

**`visited`** is needed if you select a house and also its door. The door is a part of the house, and must not count twice.

**Create `Editor/src/Panels/StatisticsPanel.h`:**

```cpp
// Editor/src/Panels/StatisticsPanel.h
// Chapter 71c: Hiding and Locking — what the scene and its picture consist of, and how long each step takes.

#pragma once

#include <VizEngine/Core/Scene.h>
#include <VizEngine/Renderer/RenderView.h>

#include <vector>

namespace Editor
{
	class Visibility;

	class StatisticsPanel
	{
	public:
		static constexpr const char* Name = "Statistics";

		/** @param view nullptr: the viewport is closed, so there is no picture */
		void Draw(bool& isOpen, const VizEngine::Scene& scene, const VizEngine::RenderView* view, const Visibility& visibility,
			const std::vector<entt::entity>& selected);
	};
}
```

**Create `Editor/src/Panels/StatisticsPanel.cpp`:**

```cpp
// Editor/src/Panels/StatisticsPanel.cpp

#include "StatisticsPanel.h"
#include "Core/SceneStatistics.h"
#include "Core/Visibility.h"

#include <VizEngine/Engine.h>
#include <VizEngine/Renderer/SceneRenderer.h>

#include <imgui.h>

#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <string>

namespace Editor
{
	using Times = std::vector<VizEngine::TimeAverages::Time>;

	// A name on the left and a number on the right, so that the digits are below each other
	static void DrawRow(const char* name, const std::string& value)
	{
		ImGui::TableNextRow();
		ImGui::TableNextColumn();
		ImGui::TextUnformatted(name);
		ImGui::TableNextColumn();
		ImGui::SetCursorPosX(ImGui::GetCursorPosX() + ImGui::GetContentRegionAvail().x - ImGui::CalcTextSize(value.c_str()).x);
		ImGui::TextUnformatted(value.c_str());
	}

	static void DrawTime(const char* name, double milliseconds)
	{
		DrawRow(name, fmt::format("{:.3f} ms", milliseconds));
	}

	static bool StartSection(const char* name)
	{
		return ImGui::CollapsingHeader(name, ImGuiTreeNodeFlags_DefaultOpen)
			// In a wide panel, the number would be far away from its name
			&& ImGui::BeginTable(name, 2, ImGuiTableFlags_RowBg, ImVec2(std::min(ImGui::GetContentRegionAvail().x, 28.0f * ImGui::GetFontSize()), 0.0f));
	}

	void StatisticsPanel::Draw(bool& isOpen, const VizEngine::Scene& scene, const VizEngine::RenderView* view, const Visibility& visibility,
		const std::vector<entt::entity>& selected)
	{
		if (!isOpen) return;
		if (!ImGui::Begin(Name, &isOpen))
		{
			ImGui::End();
			return;
		}
		VizEngine::Engine& engine = VizEngine::Engine::Get();
		VizEngine::SceneRenderer& renderer = engine.GetSceneRenderer();

		if (!view)
			ImGui::TextDisabled("The viewport is not visible");
		else
		{
			if (StartSection("Picture"))
			{
				DrawRow("Size", fmt::format("{} x {}", view->Width, view->Height));
				DrawRow("Objects in view", FormatCount(view->VisibleObjects.size() + view->VisibleInstances.size()));
				DrawRow("Draw calls", FormatCount(view->Drawn.Calls));
				DrawRow("Triangles", FormatCount(view->Drawn.Triangles));
				DrawRow("Objects in the shadow map", FormatCount(renderer.GetShadowCasterCount()));
				DrawRow("Draw calls for shadows", FormatCount(renderer.GetShadowDrawn().Calls));
				DrawRow("Triangles for shadows", FormatCount(renderer.GetShadowDrawn().Triangles));
				ImGui::EndTable();
			}
			if (StartSection("GPU"))
			{
				// What all views share comes first, as in the frame (Chapter 67)
				for (const Times* times : { &renderer.GetTimer()->GetTimes(), &view->Timer.GetTimes() })
					for (const auto& time : *times)
						DrawTime(time.Name.c_str(), time.Milliseconds);
				DrawTime("Total", renderer.GetTimer()->GetTotalMilliseconds() + view->Timer.GetTotalMilliseconds());
				ImGui::EndTable();
			}
		}
		if (StartSection("CPU"))
		{
			for (const auto& time : engine.GetCPUTimer().GetTimes())
				DrawTime(time.Name.c_str(), time.Milliseconds);
			DrawTime("Total", engine.GetCPUTimer().GetTotalMilliseconds());
			ImGui::EndTable();
		}
		if (StartSection("Scene"))
		{
			const SceneStatistics statistics = CountScene(scene);
			DrawRow("Entities", FormatCount(statistics.Entities));
			DrawRow("Objects", FormatCount(statistics.Objects));
			if (statistics.Copies > 0)
				DrawRow("Copies of instanced objects", FormatCount(statistics.Copies));
			DrawRow("Lights", FormatCount(statistics.Lights));
			DrawRow("Cameras", FormatCount(statistics.Cameras));
			DrawRow("Switched off", FormatCount(statistics.Off));
			DrawRow("Hidden", FormatCount(visibility.GetEntities(Mark::Hidden).size()));
			DrawRow("Locked", FormatCount(visibility.GetEntities(Mark::Locked).size()));
			DrawRow("Selected", FormatCount(selected.size()));
			DrawRow("Triangles of the selection", FormatCount(CountTriangles(scene, selected)));
			ImGui::EndTable();
		}
		ImGui::End();
	}
}
```

**No pass has its name in this file.** A pass from a later chapter, or a system of your game, shows up here without a change.

**If the viewport is closed**, there is no new picture. The view would still have the numbers of its last one. So the panel says that nothing is there.

The panel needs a place, and an entry in the layouts (**Chapter 67d**):

**Update `Editor/src/Core/Layout.h`:**

```diff
 		bool Hierarchy = true;  // Chapter 69
 		bool Inspector = true;  // Chapter 70
 		bool History = true;    // Chapter 70e
+		bool Statistics = false;  // Chapter 71c
 	};

 	struct Layout
```

**Update `Editor/src/Core/Layout.cpp`:**

```diff
 			.Field("Console", &OpenPanels::Console)
 			.Field("Hierarchy", &OpenPanels::Hierarchy)
 			.Field("Inspector", &OpenPanels::Inspector)
-			.Field("History", &OpenPanels::History);
+			.Field("History", &OpenPanels::History)
+			.Field("Statistics", &OpenPanels::Statistics);
 	}

 	static void DescribeLayout(VizEngine::FieldFile& file, Layout& layout)
...
 	bool ReadLayout(const std::filesystem::path& file, Layout& layout)
 	{
 		Layout read;
-		read.Open = { false, false, false, false, false };
+		read.Open = { false, false, false, false, false, false };
 		VizEngine::FieldFile fields(file);
 		DescribeLayout(fields, read);
 		if (!fields.Read() || read.Places.empty()) return false;
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Panels/HistoryPanel.h"
 #include "Panels/InspectorPanel.h"
 #include "Panels/PreferencesPanel.h"
+#include "Panels/StatisticsPanel.h"
 #include "Panels/ViewportPanel.h"
 #include "SceneFiles.h"

...
 			[this](const ChangeLine& change, entt::entity copy) { m_Entities.Apply(change, copy); } };  // Chapter 70b
 		void SelectEntity(entt::entity entity);
 		HistoryPanel m_History;  // Chapter 70e
+		StatisticsPanel m_Statistics;  // Chapter 71c
 		unsigned int m_TypedField = 0;

 		OpenPanels m_Open;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
 		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
 		addSwitch("Window", HistoryPanel::Name, "", m_Open.History);
+		addSwitch("Window", StatisticsPanel::Name, "", m_Open.Statistics);  // Chapter 71c
 		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
 	}

...
 		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility);
 		m_Console.Draw(m_Open.Console, m_Appearance);
 		m_History.Draw(m_Open.History, m_SceneFiles);
+		const VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
+		m_Statistics.Draw(m_Open.Statistics, scene, m_Viewport.GetView(), m_Visibility, m_Selection.GetEntities(scene));  // Chapter 71c

 		m_Rendering.Read(Engine::Get().GetSettings());
 		m_Preferences.Draw(m_ShowPreferences, m_File, m_Appearance.GetTheme());
...
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

-	// If the layout is older than the panel, it gets a place next to the viewport (Chapter 69) or to another panel (Chapter 70e)
+	// If the layout is older than the panel, it gets a place next to the viewport (Chapter 69) or to another panel (Chapter 70e).
+	// Without a side, it becomes a tab of its neighbor (Chapter 71c)
 	static void PlaceNewPanel(ImGuiID space, const char* name, const char* neighbor, ImGuiDir side)
 	{
 		if (ImGui::FindWindowSettingsByID(ImHashStr(name))) return;
...
 		const ImGuiDockNode* node = settings ? ImGui::DockBuilderGetNode(settings->DockId) : nullptr;
 		if (!node) return;
 		ImGui::DockBuilderSetNodeSize(node->ID, node->SizeRef);  // The one in the file. It has no other before the first frame
-		ImGuiID place = 0, rest = 0;
-		ImGui::DockBuilderSplitNode(settings->DockId, side, 0.25f, &place, &rest);
+		ImGuiID place = settings->DockId, rest = 0;
+		if (side != ImGuiDir_None)
+			ImGui::DockBuilderSplitNode(settings->DockId, side, 0.25f, &place, &rest);
 		ImGui::DockBuilderDockWindow(name, place);
 		ImGui::DockBuilderFinish(space);
 	}
...
 			ImGui::DockBuilderDockWindow(ViewportPanel::Name, rest);
 			ImGui::DockBuilderDockWindow(ConsolePanel::Name, bottom);
 			ImGui::DockBuilderDockWindow(HistoryPanel::Name, history);
+			ImGui::DockBuilderDockWindow(StatisticsPanel::Name, bottom);  // A tab next to the console (Chapter 71c)
 			ImGui::DockBuilderFinish(space);
 		}
 		else
...
 			PlaceNewPanel(space, HierarchyPanel::Name, ViewportPanel::Name, ImGuiDir_Left);
 			PlaceNewPanel(space, InspectorPanel::Name, ViewportPanel::Name, ImGuiDir_Right);
 			PlaceNewPanel(space, HistoryPanel::Name, ConsolePanel::Name, ImGuiDir_Right);
+			PlaceNewPanel(space, StatisticsPanel::Name, ConsolePanel::Name, ImGuiDir_None);
 		}
 		ImGui::DockSpaceOverViewport(space);
 	}
```

The most useful numbers go into the overlay too. Each one has an option:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		bool ShowGPUTime = true;
 		bool ShowSize = true;
 		bool ShowCamera = true;
+		bool ShowDrawn = true;      // Chapter 71c
+		bool ShowObjects = true;
+		bool ShowSelection = true;
 	};

 	// Chapter 71
...
 		/** The panel itself. It also notes how large the next picture has to be. */
 		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility);

+		/** nullptr if nobody sees it (Chapter 71c). */
+		const VizEngine::RenderView* GetView() const { return m_IsVisible ? m_View : nullptr; }
+
 		// Chapter 71
 		void Focus(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
 		void ForgetEntities();  // The scene is another one now
...

 	private:
 		CameraInput ReadInput(const VizEngine::Scene& scene, const Selection& selection);
-		void DrawOverlay() const;
+		void DrawOverlay(const VizEngine::Scene& scene) const;
 		void DrawIsolation(const ImVec2& corner, const ImVec2& size, Visibility& visibility);  // Chapter 71c
 		void UpdateIcons(const VizEngine::Scene& scene, const Theme& theme);  // Chapter 71b

```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff

 #include "ViewportPanel.h"
 #include "Core/IconImage.h"
+#include "Core/SceneStatistics.h"
 #include "HierarchyPanel.h"
 #include "Icons.h"

...
 				HandleMouse(corner, size);  // Chapter 71
 				DrawIsolation(corner, size, visibility);
 			}
-			DrawOverlay();
+			DrawOverlay(scene);
 			ImGui::PopStyleVar();  // Not for the popup
 			DrawList(scene, selection);
 			ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0.0f, 0.0f));
...
 			visibility.StopIsolating();
 	}

-	void ViewportPanel::DrawOverlay() const
+	void ViewportPanel::DrawOverlay(const VizEngine::Scene& scene) const
 	{
 		std::string text;
 		if (Options.ShowOverlay)
...
 			if (Options.ShowGPUTime) text += fmt::format("GPU {:.2f} ms\n", m_View->Timer.GetTotalMilliseconds());
 			if (Options.ShowSize) text += fmt::format("Picture {} x {}\n", m_View->Width, m_View->Height);
 			if (Options.ShowCamera) text += fmt::format("Camera {:.1f}, {:.1f}, {:.1f}\n", place.x, place.y, place.z);
+			// Chapter 71c
+			if (Options.ShowDrawn) text += fmt::format("{} draw calls, {} triangles\n", FormatCount(m_View->Drawn.Calls), FormatCount(m_View->Drawn.Triangles));
+			if (Options.ShowObjects) text += fmt::format("{} of {} objects\n", FormatCount(m_View->VisibleObjects.size()), FormatCount(Engine::Get().GetSceneRenderer().GetObjectCount()));
+			if (Options.ShowSelection && !m_View->Selected.empty())
+				text += fmt::format("{} selected, {} triangles\n", m_View->Selected.size(), FormatCount(CountTriangles(scene, m_View->Selected)));
 		}
 		if (m_IsFlying)
 			text += fmt::format("{:.1f} m/s\n", m_Camera.GetSpeed());
...
 			.Field("Overlay: Frame Time", &ViewportOptions::ShowFrameTime)
 			.Field("Overlay: GPU Time", &ViewportOptions::ShowGPUTime).Help("Of the picture of the scene, without the panels")
 			.Field("Overlay: Size", &ViewportOptions::ShowSize).Help("Pixels of the picture")
-			.Field("Overlay: Camera", &ViewportOptions::ShowCamera).Help("Its place in the scene");
+			.Field("Overlay: Camera", &ViewportOptions::ShowCamera).Help("Its place in the scene")
+			.Field("Overlay: Draw Calls", &ViewportOptions::ShowDrawn).Help("How often the graphics card gets an object to draw, and how many triangles they have. Without the shadow map")
+			.Field("Overlay: Objects", &ViewportOptions::ShowObjects).Help("In the view of the camera, and in the whole scene")
+			.Field("Overlay: Selection", &ViewportOptions::ShowSelection);
 		file.AddGroup("Selecting", Selecting)
 			.Field("Parts at Once", &SelectingOptions::PartsAtOnce).Help("A click selects the part of a prefab copy. Otherwise the whole copy first, and the part with the next click")
 			.Field("Highlight below the Mouse", &SelectingOptions::ShowPointed).Help("Show what a click would select")
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/SceneDocument.h
     src/Core/SceneEditing.cpp
     src/Core/SceneEditing.h
+    src/Core/SceneStatistics.cpp
+    src/Core/SceneStatistics.h
     src/Core/Selection.cpp
     src/Core/Selection.h
     src/Core/Style.cpp
...
     src/Panels/InspectorPanel.h
     src/Panels/Picker.cpp
     src/Panels/Picker.h
+    src/Panels/StatisticsPanel.cpp
+    src/Panels/StatisticsPanel.h
     src/Panels/ViewportPanel.cpp
     src/Panels/ViewportPanel.h
     src/Panels/ConsolePanel.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/PickingTests.cpp
     src/ViewportIconTests.cpp
     src/VisibilityTests.cpp
+    src/StatisticsTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/StatisticsTests.cpp`:**

```cpp
// Tests/src/StatisticsTests.cpp
// Chapter 71c: Hiding and Locking — what a scene consists of, and the list of times.

#include <doctest.h>

#include "Core/SceneStatistics.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/TimeAverages.h>

#include <chrono>

using namespace VizEngine;

TEST_CASE("Statistics: what a scene has")
{
	Scene scene;
	auto& registry = scene.GetRegistry();
	const entt::entity house = scene.Create("House"), roof = scene.Create("Roof"), chimney = scene.Create("Chimney"), lamp = scene.Create("Lamp");
	for (entt::entity entity : { house, roof, chimney, lamp })
		registry.emplace<Transform>(entity);
	scene.SetParent(roof, house);
	scene.SetParent(chimney, roof);
	registry.emplace<PointLight>(lamp);
	registry.emplace<MeshRenderer>(house);
	registry.emplace<MeshRenderer>(roof);
	scene.SetEnabled(roof, false);
	scene.UpdateWorldTransforms();

	const Editor::SceneStatistics statistics = Editor::CountScene(scene);
	CHECK(statistics.Entities == 4);
	CHECK(statistics.Objects == 1);
	CHECK(statistics.Lights == 1);
	CHECK(statistics.Off == 2);
	CHECK(Editor::CountTriangles(scene, { house }) == 0);  // Without a mesh, but it must not crash

	CHECK(Editor::FormatCount(0) == "0");
	CHECK(Editor::FormatCount(999) == "999");
	CHECK(Editor::FormatCount(1000) == "1 000");
	CHECK(Editor::FormatCount(1234567) == "1 234 567");
}

TEST_CASE("Statistics: all times, in the order of the frame")
{
	TimeAverages averages;
	averages.Add("Shadows", 1.0);
	averages.Add("Bloom", 2.0);
	averages.Add("Shadows", 1.0);
	CHECK(averages.GetAll().empty());  // Only finished half seconds count
	averages.EndFrame(TimeAverages::Clock::now() + std::chrono::seconds(1));
	REQUIRE(averages.GetAll().size() == 2);
	CHECK(averages.GetAll()[0].Name == "Shadows");
	CHECK(averages.GetAll()[0].Milliseconds == 2.0);
	CHECK(averages.GetAll()[1].Name == "Bloom");
}
```

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Editor.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Editor
```

### Check it

Open the scene `street.scene` of the Sandbox:

1. **Click on a house and press H.** It is gone, and its eye in the tree is crossed out. The star for changes in the menu bar does not appear. Press H again, and it is back.
2. **Set the Hour** of the entity `Environment` to 12, and hide a house again. The pavement in front of it still lies in its shade.
3. **Hide one part.** Open `Left Pavement` in the tree, and click on the eye of `Curb 1`. The pavement gets a weak eye. Then hide `Right Pavement`. All of its parts get weak crossed-out eyes, and the tooltip names the pavement:

   ![A part of the tree. Curb 1 has a strong crossed-out eye, and Left Pavement above it a weak open one. Below Right Pavement, all parts have weak crossed-out eyes](../images/71c-below.png)

   A click on one of these weak eyes shows the whole pavement again.

4. **Click on a street lamp and press Shift+H.** Only the lamp is left. Hide something, then press the button at the bottom of the picture. Everything is as it was before:

   ![A street lamp with an orange outline stands alone on the grid at night. A button at the bottom says that only the selection is visible. All other lines of the tree have a weak crossed-out eye](../images/71c-only.png)

5. **Lock the road.** Click on `Road` in the tree, and press L. Then click on the cobblestones in the viewport. Nothing happens. Drag a rectangle over the street and the box with the duck. The box and the pavement are selected, and the road is not:

   ![The street at night. The box on the pavement and the pavement itself have orange outlines, and the inspector says 2 entities. Road is not selected, and has a lock in the tree](../images/71c-lock.png)

6. **Close the editor and start it again.** What was hidden or locked still is. Start the Sandbox or the Player, and everything is there.
7. **Open Window > Statistics.** Hide a few houses, and look at **Draw calls** and **Triangles**. The numbers for shadows stay the same:

   ![The statistics panel with the sections Picture, GPU, CPU and Scene. 283 objects in view, 590 draw calls, 1 118 158 triangles. Below are the times of 15 passes, and 468 entities, of which 44 are hidden](../images/71c-statistics.png)

There are more draw calls than objects in view. Each object is drawn once in the prepass and once with its color, and a selected one also for its outline.

---

## What Does It Cost?

`Visibility::Update()` runs in each frame. Measured on an AMD Ryzen 9 7950X3D in a release build, with ten entities in each branch:

| | 1000 entities | 10 000 entities |
|---|---|---|
| Nothing is hidden | below 0.001 ms | below 0.001 ms |
| One branch is hidden | 0.002 ms | 0.02 ms |
| All branches are hidden | 0.02 ms | 0.5 ms |
| Only one branch is shown | 0.01 ms | 0.6 ms |

The street has 468 entities, so this is nothing. With 10 000 and Shift+H, it is a thirtieth of a frame at 60 frames per second. Almost all of the scene is hidden then, and drawing it would take longer.

---

## Limits of the Method

- **Shadow and light of hidden entities stay.** To work without them, use Alt+Shift+A, and do not forget to switch them on again.
- **The first reflection is old.** SSR reads the last picture (**Chapter 49**), so a hidden object can be in a reflection for one more frame.
- **A lock does not protect an entity.** You can still select it in the tree, move it and delete it.
- **Hidden and locked are yours alone.** The file is in your user folder, and nobody else in your team gets it.
- **If you move or rename a scene file** outside of the editor, its marks are lost, because the file knows the scene by its path.
- **Times grow when the editor is idle.** It makes fewer pictures then (**Chapter 67c**), and many graphics cards run slower to save power. Compare times only while you move the camera.
- **The panels are not in the GPU times.** The section shows what the scene costs, not the editor.
- **Not tried:** Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A debug build stops with an assertion of EnTT when you hide a part and its parent | The part is pushed into the set twice | `AddBranch()` returns if the entity is in the set already |
| Hidden instanced objects leave holes in the picture | The prepass draws them, and the lighting does not | Both use `VisibleInstances` |
| A hidden lamp still has an icon | Icons are not objects, and have a list of their own | `ListIcons()` gets the set too |
| The button in the viewport does nothing | The picture is a button too, and takes the click | `SetNextItemAllowOverlap()` before the picture |
| The editor crashes with the mouse over a weak eye | Nothing above it has a mark | A state of its own for what is outside of the isolated branches |
| Marks of the last scene are in the new one | They are read only at the start | `Load()` in `OnSceneLoaded()`, also with an empty path |
| Everything is visible again after undo | The marks were loaded again and isolation ended | `Load()` only if it is another scene |

---

## Milestone

**Chapter 71c Complete — Hiding and Locking**

At this point, your engine has:

**Views that leave something out**, without any change of the scene.

**An eye and a lock** for whole branches, remembered for each scene.

**One key to see only what you work on**, and one to get the rest back.

**A statistics panel** that knows every pass and system by itself.

---

## Exercises

1. **Hide the others.** Blender has a command that hides everything except the selection, with marks that stay. Add it to the menu **Visibility**. Be careful: a parent of the selected entity must not get a mark, or the selection disappears with it. *Check:* select `Curb 1` in `Left Pavement` and use your command. You see only this curb. Start the editor again, and it is still like that.
2. **Search for what is hidden.** The search of the tree finds names and components (**Chapter 69**). Let it find all hidden entities with the text `:hidden`, and all locked ones with `:locked`. *Check:* hide two houses, and type `:hidden`. The tree shows both of them.
3. **What did it save?** Show the share of objects that the view leaves out, for example "120 of 421 hidden", in the section **Picture**. *Check:* the number is 0 at first. It grows when you hide a house, and does not change when you hide a light, because a light has no mesh.

---

## What's Next

You can find, select, hide and lock everything. But to move something, you still have to drag numbers in the inspector.

**Chapter 71d: Gizmos** puts handles into the viewport that you can drag with the mouse.

> **Next:** [Chapter 71d: Gizmos](71d_Gizmos.md)

> **Previous:** [Chapter 71b: Viewport Helpers](71b_ViewportHelpers.md)

> **Index:** [Table of Contents](INDEX.md)
