\newpage

# Chapter 51: ECS with EnTT

Until now, everything an object can be is a field in `SceneObject`. In this chapter, an object becomes a number, and what it is and does depends on the components we attach to it. The library **EnTT** stores them. At the end you give objects new behavior while the program runs.

---

## Introduction

Look at how the Sandbox makes its objects turn:

```cpp
for (auto& obj : m_Scene)
{
	if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
	if (obj.Name == "Flowers" || obj.Name == "Vase") continue;
	obj.ObjectTransform.Rotation.y += m_RotationSpeed * deltaTime;
}
```

It compares names. If you rename the ground, it starts to spin. And the list grows: the vase of **Chapter 42c** needed a second line. We could add a field `bool Spins` to `SceneObject` instead. Then every object has that field, also those that never turn. The next behavior adds another one, and it is already a long list: a mesh, a transform, a color, five textures, a number for instancing.

A second problem is in the panel **Scene Objects**. Our scene is a `std::vector`, and the Sandbox remembers objects by their index. If you delete object 2, object 3 becomes object 2. That is why the code behind **Delete Object** repairs `m_InstancedSceneIndex` by hand. Every index that we store in the future needs the same repair, and nothing warns us if we forget one.

**This chapter's solution** is an **entity-component system**, or **ECS**. It answers both problems:

- **Behavior is data that you attach.** An object that should turn gets a `Spin` component. The others do not have one.
- **An object has a handle instead of an index.** The handle stays correct when other objects are deleted, and it can tell you that its own object is gone.

We do not take `SceneObject` apart yet. It moves into the new storage as it is, as one large component.

---

## What We're Building

| Class / File | Description |
|---|---|
| **EnTT** | A library with only header files that stores entities and components. |
| **Scene** update | Owns an `entt::registry` instead of a vector. |
| **ShadowPass**, **DepthNormalPrepass**, all render paths update | Loop over a view of the registry. |
| **SceneRenderer** update | Knows the selected object by its handle. |
| **SandboxApp** update | Handles instead of indices, and two components of its own: `Spin` and `Hover`. |

---

## Background

### Entity, component, system

| Word | What it is | In our code |
|---|---|---|
| **Entity** | A number that stands for one object. It has no data and no functions | `entt::entity` |
| **Component** | A plain struct with data for one purpose | `SceneObject`, `Spin`, `Hover` |
| **System** | A function that goes through all entities with certain components | `UpdateSpin()`, the loops in the render passes |

The **registry** holds everything together. It hands out entities and stores their components.

With classes, you would ask: "What *is* this object?" A spinning object, a hovering object, or one that does both, and each answer is a class. With an ECS you ask: "What does it *have*?" An object that spins and hovers has both components, and nobody had to write a class for the combination.

### Where the components live

EnTT keeps one storage for each type of component. All `SceneObject` components are in one, all `Spin` components in another. A storage has two parts: a list of components without any gaps, and a table that says at which place of the list an entity has its component.

Here are five entities with a `SceneObject`, added in the order A to E:

| Place | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| After adding five | A | B | C | D | E |
| After deleting B | A | E | C | D | |

When B goes, E moves into its place. No other component has to move, and the list has no gaps. A vector would move C, D and E instead. The table is updated as well, so whoever asks for the component of E still gets the right one.

Three rules follow from this:

- **There is no fixed order.** A delete changes it. And EnTT goes through a list from the back to the front, so a loop sees the newest component first: E, D, C, B, A before the delete, and D, C, E, A after it.
- **Do not store pointers to components.** After the delete, a pointer to place 1 shows E, although you meant B. Store the entity, and ask for its component when you need it.
- **Adding is harmless.** EnTT allocates memory in pages and never moves a component to make room. A reference stays correct while you add more objects. With `std::vector`, `push_back()` could move everything.

### What a handle knows

An `entt::entity` has 32 bits. 20 of them are the number of the entity, and 12 are its **version**. When you delete an entity, EnTT uses its number again for a later one, but with the next version. The old handle and the new one are different values, and `registry.valid(handle)` tells you if yours is still alive.

The version has only 12 bits. After the same number was used again 4095 times, an old handle would seem valid. That is not a problem for a selection in a panel, but you should know that the limit exists.

---

## Step 1: Add EnTT

```bash
git submodule add https://github.com/skypjack/entt.git VizEngine/vendor/entt
git -C VizEngine/vendor/entt checkout v4.0.0
git add VizEngine/vendor/entt
```

As in **Chapter 16**, the second command selects a release, and the third one records it.

EnTT has only headers, so there is nothing to compile. The compiler has to find them, also when it compiles the Sandbox, because `Scene.h` will include one.

**Update `VizEngine/CMakeLists.txt`:**

```diff
         $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
         $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/vendor/glm/glm>
         $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/vendor/spdlog/include>  # NEW
+        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/vendor/entt/src>
     PRIVATE
         ${CMAKE_CURRENT_SOURCE_DIR}/vendor/glfw/include
         ${CMAKE_CURRENT_SOURCE_DIR}/vendor/stb_image
```

Build once now. Nothing has changed, but you see that CMake accepts the new path.

---

## Step 2: A Scene on a Registry

`Scene` loses everything that takes an index, and the loop with `begin()` and `end()`. What replaces it is access to the registry.

**Replace `VizEngine/src/VizEngine/Core/Scene.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Scene.h
// Chapter 51: ECS with EnTT — an entt::registry replaces the vector, handles replace indices.

#pragma once

#include "VizEngine/Core.h"
#include "SceneObject.h"
#include <entt/entity/registry.hpp>
#include <memory>
#include <string>

namespace VizEngine
{
    /**
     * Scene owns the entities of the scene and their components (Chapter 51).
     *
     * An entity is only a number. Everything the renderer draws has a SceneObject component,
     * and an application can add components of its own.
     */
    class VizEngine_API Scene
    {
    public:
        Scene() = default;
        ~Scene() = default;

        // Prevent copying
        Scene(const Scene&) = delete;
        Scene& operator=(const Scene&) = delete;

        // Allow moving
        Scene(Scene&&) noexcept = default;
        Scene& operator=(Scene&&) noexcept = default;

        // Add an entity with a SceneObject. The handle stays correct when other entities are removed
        entt::entity Add(std::shared_ptr<Mesh> mesh, const std::string& name = "Object");

        // Remove an entity with all its components. Does nothing if it is already gone
        void Remove(entt::entity entity);
        void Clear();

        // All entities and their components, for views, get(), emplace() and so on
        entt::registry& GetRegistry() { return m_Registry; }
        const entt::registry& GetRegistry() const { return m_Registry; }

        // Number of entities with a SceneObject
        size_t Size() const { return m_Registry.view<const SceneObject>().size(); }

    private:
        entt::registry m_Registry;
    };

}  // namespace VizEngine
```

**`entt/entity/registry.hpp`** is only the part of EnTT that we need. There is also `entt/entt.hpp` with the whole library, but `Scene.h` is included in many files, and each of them would take longer to compile.

**Why do we not hide the registry?** We could write a class `Entity` with functions such as `Add<Spin>()`. It would repeat functions that EnTT already has, and you would learn our names instead of the ones in its documentation.

**`Size()`** counts components, not entities. An entity without a `SceneObject` is allowed, but it is nothing that the renderer draws.

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 
 namespace VizEngine
 {
-    SceneObject& Scene::Add(std::shared_ptr<Mesh> mesh, const std::string& name)
+    entt::entity Scene::Add(std::shared_ptr<Mesh> mesh, const std::string& name)
     {
-        SceneObject obj;
+        const entt::entity entity = m_Registry.create();
+        auto& obj = m_Registry.emplace<SceneObject>(entity);
         obj.MeshPtr = mesh;
-        obj.ObjectTransform = Transform{};
-        obj.Color = glm::vec4(1.0f);
-        obj.Active = true;
         obj.Name = name;
-
-        m_Objects.push_back(std::move(obj));
-        return m_Objects.back();
+        return entity;
     }
 
-    void Scene::Remove(size_t index)
+    void Scene::Remove(entt::entity entity)
     {
-        if (index < m_Objects.size())
-        {
-            m_Objects.erase(m_Objects.begin() + static_cast<std::ptrdiff_t>(index));
-        }
+        if (m_Registry.valid(entity))
+            m_Registry.destroy(entity);
     }
 
     void Scene::Clear()
     {
-        m_Objects.clear();
+        // Not m_Registry = {}: a new registry would count from the start, and old handles would seem valid again
+        m_Registry.clear();
     }
```

These are the basic operations of the registry:

- **`create()`** makes a new entity. It has no components yet.
- **`emplace<SceneObject>(entity)`** creates a component for it, with the default values from `SceneObject.h`. It returns a reference to the new component.
- **`valid()`** checks a handle, and **`destroy()`** deletes the entity with all its components. `destroy()` must not get a handle that is already dead, so we ask first.
- **`clear()`** destroys all entities, but it remembers their versions. The comment in the code names the trap: a new registry starts to count from the beginning.

`SceneObject` itself needs no change to be a component. Any struct can be one. Only its comments are new:

**Update `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```diff
 // VizEngine/src/VizEngine/Core/SceneObject.h
+// Chapter 51: ECS with EnTT — a component of an entity instead of an element of a vector.
 
 #pragma once
 
...
 
     /**
      * SceneObject bundles everything needed to render an object in the scene.
+     * Since Chapter 51 this is a component: an entity with a SceneObject is drawn.
      */
     struct VizEngine_API SceneObject
     {
```

The project does not build now, because the rest still expects the old `Scene`. The engine builds again after Step 4, and the Sandbox after Step 5.

---

## Step 3: Views in the Render Passes

In three passes, only the loops change. The code inside them stays the same.

**`view<SceneObject>()`** is the most important function of the registry. A view goes through all entities that have the components between the angle brackets. `each()` gives us the entity and a reference to each component.

> [!NOTE]
> `auto [entity, obj]` has no `&`, but nothing is copied. `each()` returns a small tuple, and the reference is inside it. If you write to `obj`, you change the component in the registry.

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);
 
 		// Regular objects: one u_Model per draw
-		for (auto& obj : scene)
+		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
 		{
 			if (!obj.Active || !obj.MeshPtr) continue;
 			if (obj.InstanceCount > 0) continue;
...
 			m_InstancedShadowDepthShader->Bind();
 			m_InstancedShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);
 
-			for (auto& obj : scene)
+			for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
 			{
 				if (!obj.Active || !obj.MeshPtr) continue;
 				if (obj.InstanceCount <= 0) continue;
```

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 		m_Shader->SetMatrix4fv("u_Projection", projection);
 
 		// Transparent objects are left out: they would hide the opaque objects behind them
-		for (auto& obj : scene)
+		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
 		{
 			if (!obj.Active || !obj.MeshPtr) continue;
 			if (obj.InstanceCount > 0 || obj.IsTransparent()) continue;
...
 			m_InstancedShader->SetMatrix4fv("u_View", view);
 			m_InstancedShader->SetMatrix4fv("u_Projection", projection);
 
-			for (auto& obj : scene)
+			for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
 			{
 				if (!obj.Active || !obj.MeshPtr) continue;
 				if (obj.InstanceCount <= 0) continue;
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 				texture->Bind(slot);
 		};
 
-		for (auto& obj : scene)
+		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
 		{
 			if (!obj.Active || !obj.MeshPtr) continue;
 			if (obj.InstanceCount > 0 || obj.IsTransparent()) continue;
...
 		m_GeometryInstancedShader->SetMatrix4fv("u_View", view);
 		m_GeometryInstancedShader->SetMatrix4fv("u_Projection", projection);
 
-		for (auto& obj : scene)
+		for (auto [entity, obj] : scene.GetRegistry().view<SceneObject>().each())
 		{
 			if (!obj.Active || !obj.MeshPtr || obj.InstanceCount <= 0) continue;
 
```

The forward path is different. It collected the indices of the opaque and of the transparent objects, and now there are none.

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 
 	void ForwardRenderPath::RenderOpaqueObjects(const RenderPassData& data)
 	{
-		auto& scene = *data.ScenePtr;
-
 		// Opaque objects first (transparent ones wait for ExecuteTransparent)
-		std::vector<size_t> opaqueIndices;
+		// Nothing is added or removed during a pass, so pointers to components are safe here
+		std::vector<SceneObject*> opaqueObjects;
 
-		for (size_t i = 0; i < scene.Size(); i++)
+		for (auto [entity, obj] : data.ScenePtr->GetRegistry().view<SceneObject>().each())
 		{
-			auto& obj = scene[i];
 			if (!obj.Active || !obj.MeshPtr) continue;
 
 			if (obj.InstanceCount <= 0 && !obj.IsTransparent())
-				opaqueIndices.push_back(i);
+				opaqueObjects.push_back(&obj);
 		}
 
 		// Render opaque objects
-		for (size_t idx : opaqueIndices)
+		for (SceneObject* obj : opaqueObjects)
 		{
-			RenderSingleObject(scene[idx], data);
+			RenderSingleObject(*obj, data);
 		}
 		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 42c)
 
 		RenderInstancedObjects(data);
...
 
 	void ForwardRenderPath::RenderInstancedObjects(const RenderPassData& data)
 	{
-		for (auto& obj : *data.ScenePtr)
+		for (auto [entity, obj] : data.ScenePtr->GetRegistry().view<SceneObject>().each())
 		{
 			if (obj.Active && obj.MeshPtr && obj.InstanceCount > 0)
 				RenderInstancedObject(obj, data);
...
 	{
 		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material) return;
 
-		auto& scene = *data.ScenePtr;
 		auto& renderer = *data.RendererPtr;
 
 		// Occlusion and reflections belong to the opaque surface behind the glass, not to the glass
...
 		shader->SetBool("u_UseSSAO", false);
 		shader->SetBool("u_UseSSR", false);
 
-		std::vector<size_t> transparentIndices;
-		for (size_t i = 0; i < scene.Size(); i++)
+		std::vector<SceneObject*> transparentObjects;
+		for (auto [entity, obj] : data.ScenePtr->GetRegistry().view<SceneObject>().each())
 		{
-			auto& obj = scene[i];
 			if (!obj.Active || !obj.MeshPtr) continue;
 			if (obj.InstanceCount <= 0 && obj.IsTransparent())
-				transparentIndices.push_back(i);
+				transparentObjects.push_back(&obj);
 		}
 
 		// The other lighting uniforms are still set from Execute()
 		// Sort and render transparent objects back-to-front
-		if (!transparentIndices.empty())
+		if (!transparentObjects.empty())
 		{
 			glm::vec3 camPos = data.CameraPtr->GetPosition();
-			std::sort(transparentIndices.begin(), transparentIndices.end(),
-				[&scene, &camPos](size_t a, size_t b) {
-					float distA = glm::length(scene[a].ObjectTransform.Position - camPos);
-					float distB = glm::length(scene[b].ObjectTransform.Position - camPos);
+			std::sort(transparentObjects.begin(), transparentObjects.end(),
+				[&camPos](const SceneObject* a, const SceneObject* b) {
+					float distA = glm::length(a->ObjectTransform.Position - camPos);
+					float distB = glm::length(b->ObjectTransform.Position - camPos);
 					return distA > distB;
 				});
 
...
 			renderer.SetDepthMask(false);
 
-			for (size_t idx : transparentIndices)
+			for (SceneObject* obj : transparentObjects)
 			{
-				RenderSingleObject(scene[idx], data);
+				RenderSingleObject(*obj, data);
 			}
 
 			renderer.DisableFaceCulling();
```

We said that you should not store pointers to components. Here we do it, because these lists live only until the end of the function. In that time, nobody deletes an object. A member variable of this type would be a mistake.

Forward+ has no loop of its own. It inherits this one.

---

## Step 4: The Selected Object

The outline of **Chapter 32** needs to know which object is selected.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 48: Owns the SSAO effect. The render paths run it when their depth and normals are ready.
 // Chapter 49: Owns the SSR effect too, and stores the lit scene for its next frame.
 // Chapter 50: Can draw two render paths next to each other, and measures the passes of both.
+// Chapter 51: The selected object is an entity instead of an index.
 
 #pragma once
 
 #include "VizEngine/Core.h"
 #include "RenderPassData.h"
+#include <entt/entity/entity.hpp>
 #include <memory>
 
 namespace VizEngine
...
 		void SetEnableOutlines(bool enable) { m_EnableOutlines = enable; }
 		void SetOutlineColor(const glm::vec4& color) { m_OutlineColor = color; }
 		void SetOutlineScale(float scale) { m_OutlineScale = scale; }
-		void SetSelectedObject(int index) { m_SelectedObject = index; }
+		void SetSelectedObject(entt::entity entity) { m_SelectedObject = entity; }  // entt::null = none
 
 		bool GetEnableOutlines() const { return m_EnableOutlines; }
 		glm::vec4 GetOutlineColor() const { return m_OutlineColor; }
...
 		bool m_EnableOutlines = true;
 		glm::vec4 m_OutlineColor = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);
 		float m_OutlineScale = 1.05f;
-		int m_SelectedObject = 0;
+		entt::entity m_SelectedObject = entt::null;  // Chapter 51
 
 		// Instancing
 		std::shared_ptr<Shader> m_InstancedShader;
```

**`entt::null`** is the handle that is never valid. Always use it as the start value. `entt::entity{}` is not empty: it is entity 0, the first one that you created.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 	void SceneRenderer::RenderStencilOutline(Scene& scene, Camera& camera, Renderer& renderer)
 	{
 		if (!m_EnableOutlines || !m_OutlineShader) return;
-		if (m_SelectedObject < 0 || m_SelectedObject >= static_cast<int>(scene.Size())) return;
 
-		auto& obj = scene[static_cast<size_t>(m_SelectedObject)];
+		// The object may be gone since it was selected (Chapter 51)
+		auto& registry = scene.GetRegistry();
+		if (!registry.valid(m_SelectedObject) || !registry.all_of<SceneObject>(m_SelectedObject)) return;
+
+		auto& obj = registry.get<SceneObject>(m_SelectedObject);
 		if (!obj.Active || !obj.MeshPtr) return;
 
 		// Instanced objects get no outline: both passes place the mesh with u_Model, but an instanced
```

We check two things. `valid()` says that the entity exists. `all_of<SceneObject>()` says that it has this component. `get()` does not check: if the component is missing, a debug build stops with an assertion, and a release build reads memory that does not belong to it.

The engine is complete. Build it alone, because the Sandbox still uses indices:

```bash
cmake --build build --config Debug --target VizEngine
```

---

## Step 5: Handles in the Sandbox

`Add()` returns a handle now, but the lines after it need the `SceneObject`. So each call becomes two lines: one for the entity, one for the reference. The reference keeps its old name, and the code below it does not change.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/SSREffect.h>
 #include <VizEngine/Renderer/RenderPath.h>
 
-#include <algorithm>
 #include <chrono>
 #include <cmath>
 #include <cstdint>
...
 		// =========================================================================
 		// Build Scene
 		// =========================================================================
+		auto& registry = m_Scene.GetRegistry();
+
 		// Add a ground plane
-		auto& ground = m_Scene.Add(m_PlaneMesh, "Ground");
+		const entt::entity groundEntity = m_Scene.Add(m_PlaneMesh, "Ground");
+		auto& ground = registry.get<VizEngine::SceneObject>(groundEntity);
 		ground.ObjectTransform.Position = glm::vec3(0.0f, -1.0f, 0.0f);
 		ApplyMaterial(ground, m_Marble);
 		ground.Roughness = 0.3f;  // Polished, so that it reflects the objects (Chapter 49)
 
+		m_SelectedObject = groundEntity;
+
 		// Add a pyramid
-		auto& pyramid = m_Scene.Add(m_PyramidMesh, "Pyramid");
+		const entt::entity pyramidEntity = m_Scene.Add(m_PyramidMesh, "Pyramid");
+		auto& pyramid = registry.get<VizEngine::SceneObject>(pyramidEntity);
 		pyramid.ObjectTransform.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
 		pyramid.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
 		ApplyMaterial(pyramid, m_Damask);
 
 		// Add a cube
-		auto& cube = m_Scene.Add(m_CubeMesh, "Cube");
+		const entt::entity cubeEntity = m_Scene.Add(m_CubeMesh, "Cube");
+		auto& cube = registry.get<VizEngine::SceneObject>(cubeEntity);
 		cube.ObjectTransform.Position = glm::vec3(3.0f, 0.0f, 0.0f);
 		cube.ObjectTransform.Scale = glm::vec3(2.0f);
 		ApplyMaterial(cube, m_Wicker);
...
 			// Add initial duck to scene
 			for (size_t i = 0; i < duckModel->GetMeshCount(); i++)
 			{
-				auto& duckObj = m_Scene.Add(duckModel->GetMeshes()[i], "Duck");
+				const entt::entity duckEntity = m_Scene.Add(duckModel->GetMeshes()[i], "Duck");
+				auto& duckObj = registry.get<VizEngine::SceneObject>(duckEntity);
 				duckObj.ObjectTransform.Position = glm::vec3(0.0f, -1.2f, 3.0f);  // Its lowest point is 0.2 above its origin
 				duckObj.ObjectTransform.Scale = glm::vec3(0.02f);
 
...
 		auto bottleModel = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb");
 		if (bottleModel && bottleModel->GetMeshCount() > 0)
 		{
-			auto& bottle = m_Scene.Add(bottleModel->GetMeshes()[0], "Water Bottle");
+			const entt::entity bottleEntity = m_Scene.Add(bottleModel->GetMeshes()[0], "Water Bottle");
+			auto& bottle = registry.get<VizEngine::SceneObject>(bottleEntity);
 			bottle.ObjectTransform.Position = glm::vec3(1.5f, 0.042f, -5.0f);
 			bottle.ObjectTransform.Scale = glm::vec3(8.0f);
 			bottle.ObjectTransform.Rotation.y = glm::radians(-80.0f);  // Logo and display towards the camera
...
 		}
 
 		// Add a sphere
-		auto& sphere = m_Scene.Add(m_SphereMesh, "Sphere");
+		const entt::entity sphereEntity = m_Scene.Add(m_SphereMesh, "Sphere");
+		auto& sphere = registry.get<VizEngine::SceneObject>(sphereEntity);
 		sphere.ObjectTransform.Position = glm::vec3(-1.5f, 0.0f, -4.0f);
 		ApplyMaterial(sphere, m_Gold);
 
 		// Add a transparent glass pane
-		auto& glass = m_Scene.Add(m_CubeMesh, "Glass Pane");
+		const entt::entity glassEntity = m_Scene.Add(m_CubeMesh, "Glass Pane");
+		auto& glass = registry.get<VizEngine::SceneObject>(glassEntity);
 		glass.ObjectTransform.Position = glm::vec3(0.0f, 3.0f, -2.0f);
 		glass.ObjectTransform.Scale = glm::vec3(4.0f, 4.0f, 0.1f);
 		glass.Color = glm::vec4(0.3f, 0.6f, 0.9f, 0.4f);  // Blue tint, 40% opacity
```

The ground is selected at the start, as before. With an index, 0 was enough. Now we say it.

`<algorithm>` was there for `std::min()`, which goes away further below.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		// Object Rotation
 		// =========================================================================
-		for (auto& obj : m_Scene)
+		for (auto [entity, obj] : m_Scene.GetRegistry().view<VizEngine::SceneObject>().each())
 		{
 			if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
 			if (obj.Name == "Flowers" || obj.Name == "Vase") continue;
 			obj.ObjectTransform.Rotation.y += m_RotationSpeed * deltaTime;
...
 		// =========================================================================
 		// Sync the instancing controls to the scene object
 		// =========================================================================
-		if (m_InstancedSceneIndex >= 0 && m_InstancedSceneIndex < static_cast<int>(m_Scene.Size()))
+		auto& registry = m_Scene.GetRegistry();
+		if (registry.valid(m_InstancedObject))
 		{
-			auto& instancedObj = m_Scene[static_cast<size_t>(m_InstancedSceneIndex)];
+			auto& instancedObj = registry.get<VizEngine::SceneObject>(m_InstancedObject);
 			instancedObj.Active = m_ShowInstancingDemo;
 			instancedObj.Color = glm::vec4(m_InstanceColor, 1.0f);
 		}
```

The first loop still compares names. We get to it in the next step.

Now the panel:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 
 	void DrawSceneObjects(VizEngine::UIManager& uiManager)
 	{
+		auto& registry = m_Scene.GetRegistry();
+
 		uiManager.Text("Objects (%zu)", m_Scene.Size());
 		uiManager.Separator();
 
-		for (size_t i = 0; i < m_Scene.Size(); i++)
+		// A view starts with the newest entity, so go backwards to see the oldest first
+		auto objects = registry.view<VizEngine::SceneObject>();
+		for (auto it = objects.rbegin(); it != objects.rend(); ++it)
 		{
-			bool isSelected = (m_SelectedObject == static_cast<int>(i));
-			if (uiManager.Selectable(m_Scene[i].Name.c_str(), isSelected))
+			const entt::entity entity = *it;
+			if (uiManager.Selectable(objects.get<VizEngine::SceneObject>(entity).Name.c_str(), entity == m_SelectedObject))
 			{
-				m_SelectedObject = static_cast<int>(i);
+				m_SelectedObject = entity;
 			}
 		}
 
 		uiManager.Separator();
 
 		// Edit selected object
-		if (m_SelectedObject >= 0 && m_SelectedObject < static_cast<int>(m_Scene.Size()))
+		if (registry.valid(m_SelectedObject))
 		{
-			auto& obj = m_Scene[static_cast<size_t>(m_SelectedObject)];
+			auto& obj = registry.get<VizEngine::SceneObject>(m_SelectedObject);
 
 			uiManager.Text("Selected: %s", obj.Name.c_str());
 			uiManager.Checkbox("Active", &obj.Active);
...
 			uiManager.Separator();
 			if (uiManager.Button("Delete Object"))
 			{
-				m_Scene.Remove(static_cast<size_t>(m_SelectedObject));
-
-				// Objects after the removed one moved down by one, so keep our stored index on the same object
-				if (m_InstancedSceneIndex == m_SelectedObject)
-					m_InstancedSceneIndex = -1;
-				else if (m_InstancedSceneIndex > m_SelectedObject)
-					m_InstancedSceneIndex--;
-
-				m_SelectedObject = std::min(m_SelectedObject, static_cast<int>(m_Scene.Size()) - 1);
-				if (m_SelectedObject < 0) m_SelectedObject = 0;
+				m_Scene.Remove(m_SelectedObject);
+				m_SelectedObject = entt::null;
 			}
 		}
 
```

**The list** goes through the view with `rbegin()` and `rend()`, which is the oldest object first. A plain loop would show Ground at the bottom.

**The delete** is where this chapter pays off. The repair of the indices is gone. `m_InstancedObject` needs no attention at all: either its entity still exists, or `valid()` returns `false`.

The buttons for new objects follow the same pattern as above:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Add new objects
 		if (uiManager.Button("Add Pyramid"))
 		{
-			auto& newObj = m_Scene.Add(m_PyramidMesh, "Pyramid " + std::to_string(m_NextObjectID++));
+			const entt::entity newEntity = m_Scene.Add(m_PyramidMesh, "Pyramid " + std::to_string(m_NextObjectID++));
+			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 			newObj.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
 			ApplyMaterial(newObj, m_Damask);
 		}
 		uiManager.SameLine();
 		if (uiManager.Button("Add Cube"))
 		{
-			auto& newObj = m_Scene.Add(m_CubeMesh, "Cube " + std::to_string(m_NextObjectID++));
+			const entt::entity newEntity = m_Scene.Add(m_CubeMesh, "Cube " + std::to_string(m_NextObjectID++));
+			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 			newObj.ObjectTransform.Scale = glm::vec3(2.0f);
 			ApplyMaterial(newObj, m_Wicker);
 		}
...
 			uiManager.SameLine();
 			if (uiManager.Button("Add Duck"))
 			{
-				auto& newObj = m_Scene.Add(m_DuckMesh, "Duck " + std::to_string(m_NextObjectID++));
+				const entt::entity newEntity = m_Scene.Add(m_DuckMesh, "Duck " + std::to_string(m_NextObjectID++));
+				auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 				newObj.ObjectTransform.Scale = glm::vec3(0.02f);
 				ApplyMaterial(newObj, m_DuckMaterial);
 			}
...
 		uiManager.SameLine();
 		if (uiManager.Button("Add Sphere"))
 		{
-			auto& newObj = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
+			const entt::entity newEntity = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
+			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
 			newObj.Color = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
 			newObj.Metallic = 0.5f;
 			newObj.Roughness = 0.3f;
```

The remaining places are the normal maps, the instancing controls, the vase and the members:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		if (uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps))
 		{
 			// The renderer draws what the scene says, so change the scene
-			for (auto& obj : m_Scene)
+			for (auto [entity, obj] : m_Scene.GetRegistry().view<VizEngine::SceneObject>().each())
 			{
 				for (const auto* material : { &m_Marble, &m_Damask, &m_Wicker, &m_Gold })
 				{
...
 		}
 
 		// No controls after the instanced object was deleted
-		if (m_InstancedSceneIndex >= 0)
+		if (m_Scene.GetRegistry().valid(m_InstancedObject))
 		{
 			uiManager.Separator();
 			uiManager.Text("Instancing");
...
 			return;
 		}
 
+		auto& registry = m_Scene.GetRegistry();
 		const glm::vec3 position(4.2f, -1.0f, -5.5f);
 		const float scale = 16.0f;
 
 		// The file places its meshes with nodes, which our loader does not read. These are their values
-		auto& flowers = m_Scene.Add(model->GetMeshes()[0], "Flowers");
+		const entt::entity flowersEntity = m_Scene.Add(model->GetMeshes()[0], "Flowers");
+		auto& flowers = registry.get<VizEngine::SceneObject>(flowersEntity);
 		flowers.ObjectTransform.Position = position + scale * glm::vec3(0.0016f, 0.0380f, -0.0022f);
 		flowers.ObjectTransform.Scale = glm::vec3(scale);
 		ApplyMaterial(flowers, model->GetMaterialForMesh(0));
 
-		auto& vase = m_Scene.Add(model->GetMeshes()[1], "Vase");
+		const entt::entity vaseEntity = m_Scene.Add(model->GetMeshes()[1], "Vase");
+		auto& vase = registry.get<VizEngine::SceneObject>(vaseEntity);
 		vase.ObjectTransform.Position = position;
 		vase.ObjectTransform.Rotation.x = glm::radians(90.0f);
...
 		m_InstancedCubeMesh->GetVertexArray().LinkInstanceBuffer(*m_InstanceVBO, instanceLayout, 6);
 
 		// Add instanced mesh to the scene so it renders through the main pipeline
-		auto& instancedObj = m_Scene.Add(m_InstancedCubeMesh, "Instanced Cubes");
+		m_InstancedObject = m_Scene.Add(m_InstancedCubeMesh, "Instanced Cubes");
+		auto& instancedObj = m_Scene.GetRegistry().get<VizEngine::SceneObject>(m_InstancedObject);
 		instancedObj.InstanceCount = m_InstanceCount;
 		instancedObj.Color = glm::vec4(m_InstanceColor, 1.0f);
 		instancedObj.Active = m_ShowInstancingDemo;
-		m_InstancedSceneIndex = static_cast<int>(m_Scene.Size()) - 1;
 
 		VP_INFO("Instancing demo ready: {} instances ({}x{} grid)", m_InstanceCount, gridSize, gridSize);
 	}
...
 	std::shared_ptr<VizEngine::Mesh> m_InstancedCubeMesh;
 	std::unique_ptr<VizEngine::VertexBuffer> m_InstanceVBO;
 	int m_InstanceCount = 0;
-	int m_InstancedSceneIndex = -1;  // Index into m_Scene for the instanced object
+	entt::entity m_InstancedObject = entt::null;
 	bool m_ShowInstancingDemo = false;
 	glm::vec3 m_InstanceColor = glm::vec3(0.4f, 0.7f, 0.9f);  // Light blue
 
...
 	// Runtime state
 	float m_ClearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
 	float m_RotationSpeed = 0.5f;
-	int m_SelectedObject = 0;
+	entt::entity m_SelectedObject = entt::null;
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique
 
 	// Engine stats
```

Build and run. The Sandbox looks as it did at the end of **Chapter 50**.

It is almost the same picture, to be exact. The passes draw the newest object first now, and that decides who wins where two surfaces have the same depth. In our scene, the lower face of the cube lies in the plane of the ground. In a test at 1280x720 with the animation stopped, at most 25 of 921,600 pixels were different, all at one corner of the cube. Neither picture is more correct than the other.

Open **Scene Objects**, select **Cube**, and press **Delete Object**:

| Before | After |
|---|---|
| ![The list of the scene objects: Ground, Pyramid, Cube, Duck, Water Bottle, Sphere, Glass Pane, Instanced Cubes, Flowers, Vase. Cube is selected](../images/51-list-before.png) | ![The list after the delete: Ground, Pyramid, Vase, Duck, Water Bottle, Sphere, Glass Pane, Instanced Cubes, Flowers. Nothing is selected](../images/51-list-after.png) |

**Vase** has jumped to the place of the cube. This is the table from the background section, on your screen. The handle of the vase is still the same. Select it, and the outline appears around the right object.

---

## Step 6: Spin

The first component of our own. It lives in the Sandbox, not in the engine. Spinning is an idea of this program, and the engine does not have to know about it.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <string>
 #include <vector>
 
+// Components of the Sandbox (Chapter 51). The engine does not know them, and does not need to
+
+// Turns an object around its vertical axis
+struct Spin
+{
+	float Speed = 0.5f;  // Radians per second
+};
+
 class Sandbox : public VizEngine::Application
 {
 public:
```

A component is only data. There is no base class, no macro, and no list where we have to register it. EnTT creates a storage for `Spin` when we use it for the first time.

Every object that turned before gets one:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Add a pyramid
 		const entt::entity pyramidEntity = m_Scene.Add(m_PyramidMesh, "Pyramid");
 		auto& pyramid = registry.get<VizEngine::SceneObject>(pyramidEntity);
+		registry.emplace<Spin>(pyramidEntity);
 		pyramid.ObjectTransform.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
 		pyramid.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
 		ApplyMaterial(pyramid, m_Damask);
...
 		// Add a cube
 		const entt::entity cubeEntity = m_Scene.Add(m_CubeMesh, "Cube");
 		auto& cube = registry.get<VizEngine::SceneObject>(cubeEntity);
+		registry.emplace<Spin>(cubeEntity);
 		cube.ObjectTransform.Position = glm::vec3(3.0f, 0.0f, 0.0f);
 		cube.ObjectTransform.Scale = glm::vec3(2.0f);
 		ApplyMaterial(cube, m_Wicker);
...
 			{
 				const entt::entity duckEntity = m_Scene.Add(duckModel->GetMeshes()[i], "Duck");
 				auto& duckObj = registry.get<VizEngine::SceneObject>(duckEntity);
+				registry.emplace<Spin>(duckEntity);
 				duckObj.ObjectTransform.Position = glm::vec3(0.0f, -1.2f, 3.0f);  // Its lowest point is 0.2 above its origin
 				duckObj.ObjectTransform.Scale = glm::vec3(0.02f);
 
...
 		{
 			const entt::entity bottleEntity = m_Scene.Add(bottleModel->GetMeshes()[0], "Water Bottle");
 			auto& bottle = registry.get<VizEngine::SceneObject>(bottleEntity);
+			registry.emplace<Spin>(bottleEntity);
 			bottle.ObjectTransform.Position = glm::vec3(1.5f, 0.042f, -5.0f);
 			bottle.ObjectTransform.Scale = glm::vec3(8.0f);
 			bottle.ObjectTransform.Rotation.y = glm::radians(-80.0f);  // Logo and display towards the camera
...
 		// Add a sphere
 		const entt::entity sphereEntity = m_Scene.Add(m_SphereMesh, "Sphere");
 		auto& sphere = registry.get<VizEngine::SceneObject>(sphereEntity);
+		registry.emplace<Spin>(sphereEntity);
 		sphere.ObjectTransform.Position = glm::vec3(-1.5f, 0.0f, -4.0f);
 		ApplyMaterial(sphere, m_Gold);
 
```

The ground, the glass pane and the vase with its flowers get none, and neither do the instanced cubes. Their transforms are in the instance buffer of **Chapter 35**, so a rotation of the `SceneObject` changes nothing there.

The system replaces the loop with the names:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		}
 
 		// =========================================================================
-		// Object Rotation
+		// Systems (Chapter 51)
 		// =========================================================================
-		for (auto [entity, obj] : m_Scene.GetRegistry().view<VizEngine::SceneObject>().each())
-		{
-			if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
-			if (obj.Name == "Flowers" || obj.Name == "Vase") continue;
-			obj.ObjectTransform.Rotation.y += m_RotationSpeed * deltaTime;
-		}
+		UpdateSpin(deltaTime * m_AnimationSpeed);
 
 		// =========================================================================
 		// Sync settings to SceneRenderer (in case ImGui changed them)
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	}
 
 private:
+	// =========================================================================
+	// Systems (Chapter 51)
+	// =========================================================================
+	// Each one visits the entities that have all the components in its view, in no special order
+	void UpdateSpin(float deltaTime)
+	{
+		for (auto [entity, obj, spin] : m_Scene.GetRegistry().view<VizEngine::SceneObject, Spin>().each())
+			obj.ObjectTransform.Rotation.y += spin.Speed * deltaTime;
+	}
+
 	// =========================================================================
 	// Helpers
 	// =========================================================================
```

**A view with two components** finds only entities that have both. An object without `Spin` is not skipped by an `if`. It never comes up. EnTT goes through the shorter of the two lists and looks up each entity in the other one. This is also why you should not expect a certain order: it depends on which list is shorter.

The speed belongs to each object now. The old slider becomes a factor on the time of all systems. At 0 everything stands still, which you need for measurements as in Chapter 50.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		uiManager.Separator();
 
 		uiManager.Text("Animation");
-		uiManager.SliderFloat("Rotation Speed", &m_RotationSpeed, 0.0f, 5.0f);
+		uiManager.SliderFloat("Animation Speed", &m_AnimationSpeed, 0.0f, 5.0f);
 		uiManager.Separator();
 
 		uiManager.Text("Camera");
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 
 	// Runtime state
 	float m_ClearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
-	float m_RotationSpeed = 0.5f;
+	float m_AnimationSpeed = 1.0f;  // Factor for the time of all systems
 	entt::entity m_SelectedObject = entt::null;
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique
 
```

Finally, the panel can add and remove the component:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 				uiManager.SliderFloat("Alpha Cutoff", &obj.AlphaCutoff, 0.0f, 1.0f);
 			uiManager.Checkbox("Double-Sided", &obj.DoubleSided);
 
+			// Instances take their transforms from the instance buffer, so these would do nothing there
+			if (obj.InstanceCount == 0)
+			{
+				uiManager.Separator();
+				DrawComponents(uiManager, m_SelectedObject);
+			}
+
 			uiManager.Separator();
 			if (uiManager.Button("Delete Object"))
 			{
...
 		{
 			const entt::entity newEntity = m_Scene.Add(m_PyramidMesh, "Pyramid " + std::to_string(m_NextObjectID++));
 			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
+			registry.emplace<Spin>(newEntity);
 			newObj.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
 			ApplyMaterial(newObj, m_Damask);
 		}
...
 		{
 			const entt::entity newEntity = m_Scene.Add(m_CubeMesh, "Cube " + std::to_string(m_NextObjectID++));
 			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
+			registry.emplace<Spin>(newEntity);
 			newObj.ObjectTransform.Scale = glm::vec3(2.0f);
 			ApplyMaterial(newObj, m_Wicker);
 		}
...
 			{
 				const entt::entity newEntity = m_Scene.Add(m_DuckMesh, "Duck " + std::to_string(m_NextObjectID++));
 				auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
+				registry.emplace<Spin>(newEntity);
 				newObj.ObjectTransform.Scale = glm::vec3(0.02f);
 				ApplyMaterial(newObj, m_DuckMaterial);
 			}
...
 		{
 			const entt::entity newEntity = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
 			auto& newObj = registry.get<VizEngine::SceneObject>(newEntity);
+			registry.emplace<Spin>(newEntity);
 			newObj.Color = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
 			newObj.Metallic = 0.5f;
 			newObj.Roughness = 0.3f;
...
 		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
 	}
 
+	// Add, change and remove the components of the Sandbox (Chapter 51)
+	void DrawComponents(VizEngine::UIManager& uiManager, entt::entity entity)
+	{
+		auto& registry = m_Scene.GetRegistry();
+		uiManager.Text("Components");
+
+		bool spins = registry.all_of<Spin>(entity);
+		if (uiManager.Checkbox("Spin", &spins))
+		{
+			if (spins)
+				registry.emplace<Spin>(entity);
+			else
+				registry.remove<Spin>(entity);
+		}
+		if (auto* spin = registry.try_get<Spin>(entity))
+			uiManager.SliderFloat("Spin Speed", &spin->Speed, 0.0f, 5.0f);
+	}
+
 	void DrawLighting(VizEngine::UIManager& uiManager)
 	{
 		uiManager.Text("Directional Light");
```

**`try_get()`** returns a pointer to the component, or `nullptr` if the entity has none. It combines `all_of()` and `get()`.

**`remove()`** takes one component away. The entity and its other components stay.

Build and run. The same objects turn as before, but now you can select the ground and make it spin too.

---

## Step 7: Hover

One component could have been a `bool`. The idea shows its strength with the second one, because now there are combinations.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float Speed = 0.5f;  // Radians per second
 };
 
+// Moves an object up and down
+struct Hover
+{
+	float Height = 0.5f;
+	float Speed = 2.0f;  // Radians per second, one up and down is 2 * pi
+
+	float Time = 0.0f;    // Starts when the component is added, so the object does not jump
+	float Offset = 0.0f;  // What Hover has added to the height of the object so far
+};
+
 class Sandbox : public VizEngine::Application
 {
 public:
...
 		// Systems (Chapter 51)
 		// =========================================================================
 		UpdateSpin(deltaTime * m_AnimationSpeed);
+		UpdateHover(deltaTime * m_AnimationSpeed);
 
 		// =========================================================================
 		// Sync settings to SceneRenderer (in case ImGui changed them)
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			obj.ObjectTransform.Rotation.y += spin.Speed * deltaTime;
 	}
 
+	void UpdateHover(float deltaTime)
+	{
+		for (auto [entity, obj, hover] : m_Scene.GetRegistry().view<VizEngine::SceneObject, Hover>().each())
+		{
+			hover.Time += hover.Speed * deltaTime;
+
+			// From 0 up to Height and back, never below the start
+			const float offset = hover.Height * (0.5f - 0.5f * std::cos(hover.Time));
+
+			// Add only the change, so that the panel can still move the object
+			obj.ObjectTransform.Position.y += offset - hover.Offset;
+			hover.Offset = offset;
+		}
+	}
+
 	// =========================================================================
 	// Helpers
 	// =========================================================================
```

`Spin` only adds to the rotation. `Hover` is more careful, for three reasons:

**Each component has its own time.** `cos(0)` is 1, so the offset starts at 0. If all objects used one clock, an object would jump to the middle of the movement when you switch `Hover` on.

**The offset is never negative.** The movement goes from 0 to `Height`. With a plain sine, the objects would sink into the ground:

$$offset = height \cdot \left(\tfrac{1}{2} - \tfrac{1}{2}\cos(t)\right)$$

**We add only the change.** The simple version stores the starting height and sets `Position.y` in every frame. Then you could no longer move the object up or down in the panel, because the next frame would overwrite it. So `Hover` remembers what it has added so far, and adds the difference.

The panel gets a second checkbox:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		}
 		if (auto* spin = registry.try_get<Spin>(entity))
 			uiManager.SliderFloat("Spin Speed", &spin->Speed, 0.0f, 5.0f);
+
+		bool hovers = registry.all_of<Hover>(entity);
+		if (uiManager.Checkbox("Hover", &hovers))
+		{
+			if (hovers)
+			{
+				registry.emplace<Hover>(entity);
+			}
+			else
+			{
+				// Put the object back to the height it has without Hover
+				registry.get<VizEngine::SceneObject>(entity).ObjectTransform.Position.y -= registry.get<Hover>(entity).Offset;
+				registry.remove<Hover>(entity);
+			}
+		}
+		if (auto* hover = registry.try_get<Hover>(entity))
+		{
+			uiManager.SliderFloat("Hover Height", &hover->Height, 0.0f, 2.0f);
+			uiManager.SliderFloat("Hover Speed", &hover->Speed, 0.0f, 5.0f);
+		}
 	}
 
 	void DrawLighting(VizEngine::UIManager& uiManager)
```

When we remove `Hover`, we subtract its offset first. Otherwise the object would stay in the air at the height where it was.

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

1. **Select Sphere** in **Scene Objects**. **Spin** is on, **Hover** is off.
2. **Switch Hover on.** The sphere rises by half a unit and comes back, in about three seconds.
3. **Drag the second value of Position** while it hovers. The sphere follows, and goes on hovering.
4. **Switch Hover off** while the sphere is up. It goes back down to the height that it has without `Hover`.
5. **Try the combinations** on the duck: only **Spin**, only **Hover**, both, none.
6. **Select Instanced Cubes.** The two checkboxes are not there.
7. **Delete some objects and add new ones.** The outline is always around the object that you selected, or there is none.
8. **Set Animation Speed to 0** in **Scene Controls**. Everything stops.

![The section Scene Objects with Sphere selected. Below its material are the checkboxes Spin and Hover, both on, with sliders for the speed of Spin and the height and speed of Hover](../images/51-components.png)

| Without Hover | With Hover |
|---|---|
| ![The gold sphere stands on the marble floor and touches its shadow](../images/51-hover-off.png) | ![The gold sphere floats above the floor. Its shadow lies on the floor below it, with a gap between them](../images/51-hover-on.png) |

The right picture shows the highest point of the movement. The shadow follows without any new code: the systems change the `SceneObject`, and every pass draws what it finds there.

---

## Limits of the Method

- **`SceneObject` is still too large.** A light or an invisible trigger cannot use a part of it. We have the storage for small components, but not all the small components yet.
- **It is not faster.** You may have read that an ECS is fast because the data lies close together. That works when a loop reads small components one after the other. Our renderer still reads one component of 232 bytes per object, and there are ten objects.
- **The list has no order of its own.** The panel shows the order of the storage. A program that needs a fixed order must store one.
- **`valid()` does not know your intention.** It says that the entity exists, not that it has a certain component.
- **The systems run where we call them.** `UpdateSpin()` and `UpdateHover()` do not depend on each other. With more systems, their order starts to matter.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `entt/entity/registry.hpp` not found while compiling the Sandbox | The include path is under `PRIVATE` | Put it under `PUBLIC` in `VizEngine/CMakeLists.txt` |
| The first object is selected, although nothing should be | The handle was initialized with `{}`, which is entity 0 | Use `entt::null` |
| Assertion in `sparse_set.hpp`, or a crash in a release build | `get()` for an entity without that component, or with a dead handle | Check `valid()` and `all_of()`, or use `try_get()` |
| Assertion "Slot not available" | `emplace()` for a component that the entity already has | Check with `all_of()`, or use `emplace_or_replace()` |
| Data of another object appears after a delete | A pointer or reference to a component was stored | Store the `entt::entity` |
| An old handle is valid again after you emptied the scene | The registry was replaced, for example with `m_Scene = VizEngine::Scene{}` | Use `Clear()`, which keeps the versions |
| The list of objects is upside down | A view starts with the newest entity | Go from `rbegin()` to `rend()` |
| Windows: crashes when objects with `Spin` are added or deleted | The engine and the Sandbox use different copies of the C++ runtime (`/MT`). The storage of `Spin` is created in one and used in the other | Keep the default of CMake, `/MD`, for all targets |

---

## Milestone

**Chapter 51 Complete — ECS with EnTT**

At this point, your engine has:

**Entities instead of indices**, with handles that know when their object is gone.

**A registry in the scene** that every render pass reads through a view.

**Components that the engine does not know**, defined by the application.

**Two systems** that you can combine on any object while the program runs.

---

## Exercises

1. **A component that ends.** Write `Lifetime` with a number of seconds, and a system that counts down and removes the entity at 0. You must not destroy anything in the middle of a loop that you still need. *Check:* add it to the selected object. When the object disappears, the panel must not show old data, and nothing may crash.
2. **Is it faster now?** Create 100000 entities in a registry of their own, with a `SceneObject` and a `Spin` each. Measure with `std::chrono` how long it takes to add up `Speed` of all `Spin`, and then one number of all `SceneObject`. Use a release build. *Check:* the results of both loops must be printed, or the compiler removes the loops. Explain the difference with the sizes of the two components.

---

## What's Next

The new storage is ready, but its largest component is still the old `SceneObject`: transform, mesh, material and instancing in one struct. The camera and the lights are not in the scene at all.

**Chapter 52: Core Components** takes `SceneObject` apart and moves the camera and the lights into the registry.

> **Next:** [Chapter 52: Core Components](52_CoreComponents.md)

> **Previous:** [Chapter 50: Render Path Comparison](50_RenderPathComparison.md)

> **Index:** [Table of Contents](INDEX.md)
