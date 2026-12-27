\newpage

# Chapter 62: Bounds and Frustum Culling

In this chapter, the engine stops drawing what nobody can see. Each mesh gets a box, each camera gets six planes, and an object is only drawn if its box is at least partly between them. We also learn to measure the CPU, because that is where we save the time.

---

## Introduction

Turn the camera until the whole scene is behind you. The picture is empty, but the engine has the same work as before. For each object it sets the material, uploads the matrices, and asks the GPU to draw. The GPU moves all the vertices, and only then finds out that every triangle is outside of the screen.

With the 145 objects of our scene, you do not notice. With 10,000 more, one frame takes 46 ms, and it makes no difference where you look.

**This chapter's solution**: before we draw, we ask for each object whether the camera can see it. The question must be much cheaper than drawing. So we do not ask about the triangles, but about a box around them.

| All objects are drawn | Only what the camera can see |
|---|---|
| ![A wide field of brick cubes behind the terrace and the houses. The table shows 21 frames per second](../images/62-grid-off.png) | ![Exactly the same picture. The table shows 94 frames per second](../images/62-grid-on.png) |

The two pictures are the same. That is the goal, and also the problem: if we make a mistake, how do we notice? So this chapter also builds a way to look at the result from outside.

The idea to keep from this chapter: **a cheap test may be wrong in one direction only.** If it says "visible" for an object that is not, we draw one object too many. If it says "outside" for an object that is visible, there is a hole in the picture.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Bounds.h / Bounds.cpp** | `Bounds` is the box around a mesh, `Frustum` the six planes of a view. |
| **Mesh** update | Calculates its box in the constructor. |
| **SceneRenderer** update | Makes two lists in each frame: what the camera sees, and what the sun sees. |
| **ShadowPass**, **DepthNormalPrepass**, render paths update | Draw a list instead of the whole scene. |
| **TimeAverages.h / .cpp**, **CPUTimer.h / .cpp** | Measure the stages of a frame on the CPU. |
| **Engine** update | Measures each part of the game loop. |
| **SandboxApp.cpp** update | The section **Culling**, the key **F7**, up to 10,000 cubes, and new lines in the table. |
| **CullingTests.cpp** | 6 tests. |

---

## Background

### Six planes from a matrix

In **Chapter 61**, we made the view of a camera visible: a cube, sent backwards through the matrix. Now we want to know if something is inside of it.

After the multiplication with view and projection matrix, a point has the coordinates $x$, $y$, $z$ and $w$. OpenGL keeps it if

$$-w \le x \le w \qquad -w \le y \le w \qquad -w \le z \le w$$

These are six conditions. Look at the first one, $-w \le x$, or $x + w \ge 0$. Where does $x$ come from? It is the first row of the matrix times the point. And $w$ is the fourth row times the point. So

$$x + w = (\text{row}_1 + \text{row}_4) \cdot \text{point} \ge 0$$

The sum of two rows is a vector with four numbers $(a, b, c, d)$, and the condition says $ax + by + cz + d \ge 0$. **That is a plane in the world**, with the inside on its positive side. The other five planes come from the other rows in the same way. We need no angle and no aspect ratio, and it works for the orthographic box of the sun too.

### A box and a plane

A box has eight corners. We could put all of them into the formula of the plane. If all eight are negative, the box is outside.

There is a shorter way. Take the center of the box, and ask how far the box *reaches* from there towards the plane. If the center is farther outside than the box can reach, the whole box is outside.

How far does it reach? From the center, three arrows go to the middle of three sides: $\vec{x}$, $\vec{y}$ and $\vec{z}$. You come to every corner by going along each arrow, forwards or backwards. The corner that is nearest to the inside takes for each arrow the better of the two directions. That is what the absolute value does:

$$\text{reach} = |\vec{n} \cdot \vec{x}| + |\vec{n} \cdot \vec{y}| + |\vec{n} \cdot \vec{z}|$$

$\vec{n}$ is the direction of the plane. The three arrows are the columns of the world matrix, multiplied by half the size of the box. So **the box turns with the object**. It may even be mirrored or skewed by its parents (**Chapter 53**).

Many engines do it differently: they put a second box around the turned box, along the axes of the world. Then each plane needs only one product. But a long pole that stands diagonally gets a big box that is nearly empty. We compared both with 20,000 random poles. About 3,020 of them were in the view. Our box drew 6 too many, the one along the axes 129.

### Six too many?

The test asks each plane alone. A big box near a corner of the view can be outside, without being completely behind any *single* plane. Then it counts as visible. This is the harmless direction, so we do not care.

### The sun sees something else

There are two views in each frame. The shadow map shows the scene from the sun, and an object behind you can still throw a shadow in front of you. So the shadow pass needs a list of its own, for the box of the sun.

And one plane of that box must not count. In **Chapter 35**, we switched on **depth clamping**: an object between the sun and the box is moved onto the near plane, so it throws its shadow although it is outside. If we tested the near plane, this object would never reach the GPU.

---

## Step 1: Boxes and Planes

**Create `VizEngine/src/VizEngine/Core/Bounds.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Bounds.h
// Chapter 62: Bounds and Frustum Culling — the box around a mesh, and the volume that a camera sees.

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include <vector>

namespace VizEngine
{
	struct Vertex;

	/**
	 * The smallest box around a mesh, along the axes of the mesh. It turns with its object.
	 */
	struct VizEngine_API Bounds
	{
		glm::vec3 Center = glm::vec3(0.0f);
		glm::vec3 HalfSize = glm::vec3(0.0f);

		static Bounds FromVertices(const std::vector<Vertex>& vertices);

		/** Moves the cube of DebugDraw::Box() onto the box of an object. */
		glm::mat4 GetMatrix(const glm::mat4& world) const;
	};

	/**
	 * Six planes around everything that a camera or a shadow map sees.
	 */
	class VizEngine_API Frustum
	{
	public:
		/**
		 * @param hasNearPlane False to count what is in front of the near plane as inside
		 */
		explicit Frustum(const glm::mat4& viewProjection, bool hasNearPlane = true);

		/**
		 * False only if the box is completely outside. A few boxes near the corners count as inside
		 * although they are not. They cost a draw call, but never a hole in the picture.
		 */
		bool Intersects(const Bounds& bounds, const glm::mat4& world) const;

	private:
		glm::vec4 m_Planes[6];  // dot(plane, vec4(point, 1)) is positive inside
	};
}
```

**Create `VizEngine/src/VizEngine/Core/Bounds.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Bounds.cpp

#include "Bounds.h"
#include "Mesh.h"
#include "gtc/matrix_transform.hpp"

namespace VizEngine
{
	Bounds Bounds::FromVertices(const std::vector<Vertex>& vertices)
	{
		if (vertices.empty()) return {};

		glm::vec3 min(vertices[0].Position);
		glm::vec3 max = min;
		for (const Vertex& vertex : vertices)
		{
			min = glm::min(min, glm::vec3(vertex.Position));
			max = glm::max(max, glm::vec3(vertex.Position));
		}
		return { (min + max) * 0.5f, (max - min) * 0.5f };
	}

	glm::mat4 Bounds::GetMatrix(const glm::mat4& world) const
	{
		return glm::scale(glm::translate(world, Center), HalfSize * 2.0f);
	}

	Frustum::Frustum(const glm::mat4& viewProjection, bool hasNearPlane)
	{
		// A point is inside if -w <= x <= w, and the same for y and z. Each of these is a sum of two
		// rows of the matrix. glm stores columns, so transpose first
		const glm::mat4 rows = glm::transpose(viewProjection);
		for (int i = 0; i < 3; i++)
		{
			m_Planes[i * 2] = rows[3] + rows[i];
			m_Planes[i * 2 + 1] = rows[3] - rows[i];
		}

		if (!hasNearPlane)
			m_Planes[4] = glm::vec4(0.0f, 0.0f, 0.0f, 1.0f);  // Every point is inside
	}

	bool Frustum::Intersects(const Bounds& bounds, const glm::mat4& world) const
	{
		const glm::vec4 center = world * glm::vec4(bounds.Center, 1.0f);

		// From the center to three sides of the box, in the world
		const glm::vec3 x = glm::vec3(world[0]) * bounds.HalfSize.x;
		const glm::vec3 y = glm::vec3(world[1]) * bounds.HalfSize.y;
		const glm::vec3 z = glm::vec3(world[2]) * bounds.HalfSize.z;

		for (const glm::vec4& plane : m_Planes)
		{
			// How far the box reaches towards the plane. The planes have no unit length, but both
			// numbers contain the same factor
			const glm::vec3 normal(plane);
			const float reach = glm::abs(glm::dot(normal, x)) + glm::abs(glm::dot(normal, y)) + glm::abs(glm::dot(normal, z));

			// Written so that a broken matrix (NaN) counts as inside
			if (glm::dot(plane, center) < -reach) return false;
		}
		return true;
	}
}
```

**The planes are not normalized.** The value of a plane is only a distance in meters if $(a, b, c)$ has the length 1. Ours has some other length. But `dot(plane, center)` and `reach` are both too large by the same factor, so the comparison gives the same answer.

**No near plane** means a plane that says 1 for every point. The loop needs no special case.

**A broken matrix.** If a matrix contains NaN, every comparison with it is false. We ask "is it outside?", so the answer is no, and the object is drawn. If we asked "is it inside?", it would vanish without a message.

**`GetMatrix()`** is for `DebugDraw::Box()`, which draws a cube of size 1 around the origin. We bring that cube to the place and size of our box.

The mesh calculates its box while it still has the vertices. After the constructor, they are only on the GPU.

**Update `VizEngine/src/VizEngine/Core/Mesh.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Mesh.h
 // Chapter 59: Scene Files — a mesh can stand for one that is missing.
+// Chapter 62: Bounds and Frustum Culling — a mesh knows the box around it.

 #pragma once

 #include "VizEngine/Core.h"
 #include "glm.hpp"
+#include "Bounds.h"
 #include "VizEngine/OpenGL/VertexArray.h"
 #include "VizEngine/OpenGL/VertexBuffer.h"
 #include "VizEngine/OpenGL/IndexBuffer.h"
...
         const VertexArray& GetVertexArray() const { return *m_VertexArray; }
         const IndexBuffer& GetIndexBuffer() const { return *m_IndexBuffer; }

+        // The box around all vertices, in the space of the mesh (Chapter 62)
+        const Bounds& GetBounds() const { return m_Bounds; }
+
         // It is a cube in the place of a mesh that could not be loaded (Chapter 59)
         bool IsMissing() const { return m_IsMissing; }
         void MarkAsMissing() { m_IsMissing = true; }
...
         std::unique_ptr<VertexArray> m_VertexArray;
         std::unique_ptr<VertexBuffer> m_VertexBuffer;
         std::unique_ptr<IndexBuffer> m_IndexBuffer;
+        Bounds m_Bounds;  // Chapter 62
         bool m_IsMissing = false;
     };

```

**Update `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```diff
     }

     Mesh::Mesh(const std::vector<Vertex>& vertices, const std::vector<unsigned int>& indices)
+        : m_Bounds(Bounds::FromVertices(vertices))
     {
         // Create the VAO and the vertex buffer
         m_VertexArray = std::make_unique<VertexArray>();
```

All shapes and all models go through this constructor, so there is nothing else to do. The pink cube for a missing mesh (**Chapter 59**) has a box too.

---

## Step 2: Lists Instead of the Scene

At the moment, five loops go through the whole scene: the shadow pass, the prepass, the opaque and the transparent objects in Forward, and the G-buffer in Deferred. We could put the test into each of them. But four of the five use the same camera, and would ask the same question again.

So we ask once, before the first pass, and give everybody the answer.

```mermaid
flowchart LR
    A[Lights and sky] --> B[Object culling]
    B --> C[List of the sun]
    B --> D[List of the camera]
    C --> E[Shadow pass]
    D --> F[Prepass]
    D --> G[Render path]
    D --> H[Transparent objects]
```

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // Chapter 48: SSAO, which each path runs as soon as it has depth and normals.
 // Chapter 49: SSR, at the same moment.
 // Chapter 50: A timer, so that the paths can measure their passes.
+// Chapter 62: The list of the objects in the view.

 #pragma once

 #include "VizEngine/Core.h"
 #include "glm.hpp"
+#include <entt/entity/entity.hpp>
 #include <memory>
+#include <vector>

 namespace VizEngine
 {
...
 		Camera* CameraPtr = nullptr;
 		Renderer* RendererPtr = nullptr;

+		// The objects in the view of the camera, all with a mesh. Without the instanced ones (Chapter 62)
+		const std::vector<entt::entity>* VisibleObjects = nullptr;
+
 		// Shared resources
 		ShadowData Shadow;
 		PrepassOutput* Prepass = nullptr;  // Null when no prepass ran this frame (Chapter 45)
```

### The passes

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.h`:**

```diff
 // Chapter 43: Encapsulates shadow map generation (extracted from SandboxApp).
 // Chapter 55b: The resolution can change at runtime.
 // Chapter 61: Keeps its last result, so that debug drawing can show the box of the shadow map.
+// Chapter 62: Draws only the objects that it gets, instead of the whole scene.

 #pragma once

 #include "VizEngine/Core.h"
 #include "RenderPassData.h"
+#include <entt/entity/entity.hpp>
 #include <memory>
+#include <vector>

 namespace VizEngine
 {
...
 		/**
 		 * Render the scene from the light's perspective to generate shadow map.
 		 * @param scene The scene to render
+		 * @param casters The objects that can throw a shadow into the map, all with a mesh (Chapter 62)
 		 * @param light The directional light to cast shadows from
 		 * @param renderer The renderer for draw calls
 		 * @param drawInstanced False when instanced objects are not drawn, so they cast no shadow
 		 * @return ShadowData with the depth texture and light-space matrix
 		 */
-		ShadowData Process(Scene& scene, const DirectionalLight& light, Renderer& renderer,
-		                   bool drawInstanced = true);
+		ShadowData Process(Scene& scene, const std::vector<entt::entity>& casters,
+		                   const DirectionalLight& light, Renderer& renderer, bool drawInstanced = true);
+
+		/**
+		 * What the shadow map of this light will see (Chapter 62).
+		 */
+		glm::mat4 ComputeLightSpaceMatrix(const DirectionalLight& light) const;

 		bool IsValid() const { return m_IsValid; }

...

 	private:
 		bool CreateShadowMap();
-		glm::mat4 ComputeLightSpaceMatrix(const DirectionalLight& light) const;

 		std::shared_ptr<Framebuffer> m_ShadowMapFramebuffer;
 		std::shared_ptr<Texture> m_ShadowMapDepth;
```

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 		return true;
 	}

-	ShadowData ShadowPass::Process(Scene& scene, const DirectionalLight& light, Renderer& renderer,
-	                               bool drawInstanced)
+	ShadowData ShadowPass::Process(Scene& scene, const std::vector<entt::entity>& casters,
+	                               const DirectionalLight& light, Renderer& renderer, bool drawInstanced)
 	{
 		ShadowData result;

...
 		m_ShadowDepthShader->SetMatrix4fv("u_LightSpaceMatrix", lightSpaceMatrix);

 		// Regular objects: one u_Model per draw
-		for (auto [entity, world, object] :
-			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
+		const entt::registry& registry = scene.GetRegistry();
+		for (entt::entity entity : casters)
 		{
-			if (!object.MeshPtr) continue;
+			const auto [world, object] = registry.get<WorldTransform, MeshRenderer>(entity);
 			const Material& surface = object.GetSurface();  // Pink for a missing mesh (Chapter 59)

 			const glm::mat4& model = world.Matrix;
```

`ComputeLightSpaceMatrix()` is public now, because we need the box of the sun before the pass begins. The loop no longer asks for a mesh. An object without one is not in the list.

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h
 // Chapter 45: Writes depth and world-space normals of opaque objects before the main pass.
+// Chapter 62: Draws only the objects that it gets, instead of the whole scene.

 #pragma once

 #include "VizEngine/Core.h"
 #include "RenderPassData.h"
+#include <entt/entity/entity.hpp>
 #include <memory>
+#include <vector>

 namespace VizEngine
 {
...

 		/**
 		 * Render the scene from the camera. Clears depth, stencil and normals first.
+		 * @param objects The objects in the view, all with a mesh (Chapter 62)
 		 * @param drawInstanced False when the main pass does not draw instanced objects
 		 * @return Depth and normal textures. Normals are in world space, alpha is 0 for the background
 		 */
-		PrepassOutput Process(Scene& scene, Camera& camera, Renderer& renderer, bool drawInstanced = true);
+		PrepassOutput Process(Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
+			Renderer& renderer, bool drawInstanced = true);

 		/**
 		 * Recreate the size-dependent resources.
```

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 		m_IsValid = CreateFramebuffer(width, height, depthTexture);
 	}

-	PrepassOutput DepthNormalPrepass::Process(Scene& scene, Camera& camera, Renderer& renderer, bool drawInstanced)
+	PrepassOutput DepthNormalPrepass::Process(Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
+		Renderer& renderer, bool drawInstanced)
 	{
 		PrepassOutput result;

...
 		m_Shader->SetMatrix4fv("u_Projection", projection);

 		// Transparent objects are left out: they would hide the opaque objects behind them
-		for (auto [entity, world, object] :
-			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
+		const entt::registry& registry = scene.GetRegistry();
+		for (entt::entity entity : objects)
 		{
+			const auto [world, object] = registry.get<WorldTransform, MeshRenderer>(entity);
 			const Material& surface = object.GetSurface();  // Pink for a missing mesh (Chapter 59)
-			if (!object.MeshPtr || surface.IsTransparent()) continue;
+			if (surface.IsTransparent()) continue;

 			const glm::mat4& model = world.Matrix;
 			m_Shader->SetMatrix4fv("u_Model", model);
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff

 	void ForwardRenderPath::Execute(const RenderPassData& data)
 	{
-		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material) return;
+		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material || !data.VisibleObjects) return;
 		if (!data.TargetFramebuffer) return;

 		// SSAO and SSR draw into framebuffers of their own, so they come before we bind ours (Chapters 48, 49)
...
 	void ForwardRenderPath::RenderOpaqueObjects(const RenderPassData& data)
 	{
 		// Opaque objects first (transparent ones wait for ExecuteTransparent)
-		for (auto [entity, world, object] :
-			data.ScenePtr->GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
+		const entt::registry& registry = data.ScenePtr->GetRegistry();
+		for (entt::entity entity : *data.VisibleObjects)
 		{
-			if (object.MeshPtr && !object.GetSurface().IsTransparent())
+			const auto [world, object] = registry.get<WorldTransform, MeshRenderer>(entity);
+			if (!object.GetSurface().IsTransparent())
 				RenderSingleObject(world.Matrix, object, data);
 		}
 		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 42c)
...

 	void ForwardRenderPath::ExecuteTransparent(const RenderPassData& data)
 	{
-		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material) return;
+		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material || !data.VisibleObjects) return;

 		auto& renderer = *data.RendererPtr;

...

 		auto& registry = data.ScenePtr->GetRegistry();
 		std::vector<entt::entity> transparentObjects;
-		for (auto [entity, world, object] :
-			registry.view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
+		for (entt::entity entity : *data.VisibleObjects)
 		{
-			if (object.MeshPtr && object.GetSurface().IsTransparent())
+			if (registry.get<MeshRenderer>(entity).GetSurface().IsTransparent())
 				transparentObjects.push_back(entity);
 		}

```

Forward+ uses the same two functions, so it needs no change.

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff

 	void DeferredRenderPath::Execute(const RenderPassData& data)
 	{
-		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material || !data.Quad) return;
+		if (!data.ScenePtr || !data.CameraPtr || !data.RendererPtr || !data.Material || !data.Quad || !data.VisibleObjects) return;

 		if (!UpdateFramebuffers(data))
 		{
...
 				texture->Bind(slot);
 		};

-		for (auto [entity, world, object] :
-			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
+		const entt::registry& registry = scene.GetRegistry();
+		for (entt::entity entity : *data.VisibleObjects)
 		{
+			const auto [world, object] = registry.get<WorldTransform, MeshRenderer>(entity);
 			const Material& material = object.GetSurface();
-			if (!object.MeshPtr || material.IsTransparent()) continue;
+			if (material.IsTransparent()) continue;

 			// Same limits as PBRMaterial
 			shader.SetVec3("u_Albedo", glm::vec3(material.BaseColor));
```

The loops for instanced objects stay as they are. Their matrices are only on the GPU (**Chapter 35**), so the CPU does not know where the copies are.

### The scene renderer

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 58b: The sky and the post-processing come from the scene. Owns the skybox and the BRDF table.
 // Chapter 58c: Owns the computed sky, which also decides about the color of the sunlight.
 // Chapter 61: Draws the debug lines on top of the finished picture.
+// Chapter 62: Leaves out the objects that the camera or the sun does not see.

 #pragma once

...
 #include "RenderPassData.h"
 #include <entt/entity/entity.hpp>
 #include <memory>
+#include <vector>

 namespace VizEngine
 {
...
 	class PostProcessPipeline;
 	class LightManager;
 	class GPUTimer;
+	class Frustum;
 	struct ScreenRegion;
 	class Scene;
 	class Camera;
...

 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
+	 *   0. Lights, and the lists of visible objects (Chapter 62)
 	 *   1. Shadow pass (shared)
 	 *   2. Depth/normal prepass (when the path or the application asks for it)
 	 *   3. Main render path (Forward / Forward+ / Deferred), including SSAO and SSR before the lighting
...
 		// Debug lines (Chapter 61). What they show comes from DebugDraw
 		DebugLinePass* GetDebugLines() { return m_DebugLines.get(); }

+		// Frustum culling (Chapter 62)
+		void SetEnableCulling(bool enable) { m_EnableCulling = enable; }
+		bool GetEnableCulling() const { return m_EnableCulling; }
+
+		// Keep testing against the view of this moment, while the camera moves on. Shows what is left out
+		void SetFreezeCulling(bool freeze) { m_FreezeCulling = freeze; }
+		bool GetFreezeCulling() const { return m_FreezeCulling; }
+
+		// Boxes of all objects: green in the list of the camera, red outside of it
+		void SetShowObjectBoxes(bool show) { m_ShowObjectBoxes = show; }
+		bool GetShowObjectBoxes() const { return m_ShowObjectBoxes; }
+
+		// In the last frame, without instanced objects
+		size_t GetObjectCount() const { return m_ObjectCount; }
+		size_t GetVisibleCount() const { return m_VisibleObjects.size(); }
+		size_t GetShadowCasterCount() const { return m_ShadowCasters.size(); }
+
 		// Depth/normal prepass (Chapter 45). It always runs for a path that needs it;
 		// this switch turns it on for the other paths too
 		void SetEnableDepthPrepass(bool enable) { m_EnableDepthPrepass = enable; }
...
 		void RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData,
 			const Environment& environment, const PostProcessing& look);

+		/**
+		 * All objects with a mesh whose box is at least partly inside (Chapter 62).
+		 */
+		std::vector<entt::entity> CollectVisible(const Scene& scene, const Frustum& frustum);
+
+		void DrawCullingShapes(const Scene& scene, const Frustum& frustum) const;
+
 		/**
 		 * The entity that decides how the picture looks, or entt::null (Chapter 58b).
 		 */
...
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 		std::unique_ptr<DebugLinePass> m_DebugLines;         // Chapter 61

+		// Culling (Chapter 62). The lists are made again in each frame
+		std::vector<entt::entity> m_VisibleObjects;  // In the view of the camera
+		std::vector<entt::entity> m_ShadowCasters;   // In the box of the sun
+		size_t m_ObjectCount = 0;
+		glm::mat4 m_CullingView = glm::mat4(1.0f);   // View and projection of the camera. Frozen, it stays
+		bool m_EnableCulling = true;
+		bool m_FreezeCulling = false;
+		bool m_ShowObjectBoxes = false;
+
 		RenderPathType m_CurrentPathType = RenderPathType::ForwardPlus;  // Chapter 50
 		std::unique_ptr<GPUTimer> m_Timer;                             // Chapter 50

```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "ForwardPlusRenderPath.h"
 #include "DeferredRenderPath.h"
 #include "ShadowPass.h"
+#include "DebugDraw.h"
 #include "DebugLinePass.h"
 #include "DepthNormalPrepass.h"
 #include "SSAOEffect.h"
...
 #include "VizEngine/OpenGL/FullscreenQuad.h"
 #include "VizEngine/OpenGL/GPUTimer.h"
 #include "VizEngine/Core/Scene.h"
+#include "VizEngine/Core/Bounds.h"
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Mesh.h"
...
 		const Sky* sky = environment.SkyPtr.get();
 		m_IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();

+		// =====================================================================
+		// Find the objects that the camera and the sun can see (Chapter 62)
+		// =====================================================================
+		const bool drawShadows = m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight();
+		{
+			if (!m_FreezeCulling)
+				m_CullingView = camera.GetProjectionMatrix() * camera.GetViewMatrix();
+			const Frustum cameraView(m_CullingView);
+			m_VisibleObjects = CollectVisible(scene, cameraView);
+			DrawCullingShapes(scene, cameraView);
+
+			// An object between the sun and the box still throws a shadow into it (Chapter 35), so no near plane
+			m_ShadowCasters.clear();
+			if (drawShadows)
+				m_ShadowCasters = CollectVisible(scene, Frustum(m_ShadowPass->ComputeLightSpaceMatrix(m_LightManager->GetDirectionalLight()), false));
+		}
+
 		// =====================================================================
 		// 1. Shadow Pass (shared across all render paths)
 		// =====================================================================
...
 		const bool drawInstanced = m_InstancedShader != nullptr;

 		ShadowData shadowData;
-		if (m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight())
+		if (drawShadows)
 		{
 			// Both sides use this shadow map, so it counts for both (Chapter 50)
 			GPUTimer::Scope scope(m_Timer.get(), "Shadow");
 			GPUTimer::Scope compareScope(m_CompareTimer.get(), "Shadow");
-			shadowData = m_ShadowPass->Process(scene, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
+			shadowData = m_ShadowPass->Process(scene, m_ShadowCasters, m_LightManager->GetDirectionalLight(), renderer, drawInstanced);
 		}

 		// =====================================================================
...
 			m_CompareTimer->EndFrame();
 	}

+	std::vector<entt::entity> SceneRenderer::CollectVisible(const Scene& scene, const Frustum& frustum)
+	{
+		std::vector<entt::entity> visible;
+		m_ObjectCount = 0;
+		for (auto [entity, world, object] :
+			scene.GetRegistry().view<const WorldTransform, const MeshRenderer>(entt::exclude<Instances, Inactive>).each())
+		{
+			if (!object.MeshPtr) continue;
+			m_ObjectCount++;
+			if (!m_EnableCulling || frustum.Intersects(object.MeshPtr->GetBounds(), world.Matrix))
+				visible.push_back(entity);
+		}
+		return visible;
+	}
+
+	void SceneRenderer::DrawCullingShapes(const Scene& scene, const Frustum& frustum) const
+	{
+		if (m_FreezeCulling)
+			DebugDraw::Frustum(m_CullingView, glm::vec4(1.0f, 1.0f, 0.0f, 1.0f));
+		if (!m_ShowObjectBoxes) return;
+
+		const glm::vec4 green(0.1f, 1.0f, 0.1f, 1.0f);
+		const glm::vec4 red(1.0f, 0.1f, 0.1f, 1.0f);
+		for (auto [entity, world, object] :
+			scene.GetRegistry().view<const WorldTransform, const MeshRenderer>(entt::exclude<Instances, Inactive>).each())
+		{
+			if (!object.MeshPtr) continue;
+			const Bounds& bounds = object.MeshPtr->GetBounds();
+			const bool isVisible = !m_EnableCulling || frustum.Intersects(bounds, world.Matrix);
+			DebugDraw::Box(bounds.GetMatrix(world.Matrix), isVisible ? green : red);
+		}
+	}
+
 	void SceneRenderer::ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, Renderer& renderer)
 	{
 		// Without a sun it is night, as if the sun were straight below us
...
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
 			GPUTimer::Scope scope(side.Timer, "Prepass");
-			prepassOutput = m_DepthPrepass->Process(scene, camera, renderer, drawInstanced);
+			prepassOutput = m_DepthPrepass->Process(scene, m_VisibleObjects, camera, renderer, drawInstanced);
 		}

 		// =====================================================================
...
 			passData.ScenePtr = &scene;
 			passData.CameraPtr = &camera;
 			passData.RendererPtr = &renderer;
+			passData.VisibleObjects = &m_VisibleObjects;
 			passData.Shadow = shadowData;
 			passData.Prepass = prepassOutput.Valid ? &prepassOutput : nullptr;
 			passData.TargetFramebuffer = m_HDRFramebuffer;
```

**Why there?** The list of the sun needs the final direction of the light. With an `Atmosphere`, the hour decides about it, and at night the moon takes over (**Chapter 58d**). So the lists come after the sky and before the shadow map.

**Freezing** keeps the *matrix*, not the list. The list is new in each frame. If you delete an object or load another scene, nobody has a dead entity in the hand.

**The boxes** are drawn here and not in the Sandbox. The Sandbox adds its lines in `OnUpdate()`, before this frame has a list.

**A comparison** (**Chapter 50**) draws both sides with the same camera, so one list is enough.

---

## Step 3: A Timer for the CPU

`GPUTimer` tells us how long the GPU needs. Now we want to know what the CPU does in a frame. The two timers have one thing in common: a single frame says little, so both show the average of half a second. We take this part out of `GPUTimer`, and both use it.

**Create `VizEngine/src/VizEngine/Core/TimeAverages.h`:**

```cpp
// VizEngine/src/VizEngine/Core/TimeAverages.h
// Chapter 50: Averages of named times, as a part of GPUTimer.
// Chapter 62: A class of its own, because CPUTimer needs the same.

#pragma once

#include "VizEngine/Core.h"
#include <chrono>
#include <string>
#include <vector>

namespace VizEngine
{
	/**
	 * Adds up named times and gives the average per frame. Single frames vary too much to read.
	 */
	class VizEngine_API TimeAverages
	{
	public:
		using Clock = std::chrono::steady_clock;

		/** Two times with the same name in one frame are added up. */
		void Add(const std::string& name, double milliseconds);

		/** Call this when all times of a frame are in. */
		void EndFrame(Clock::time_point now = Clock::now());

		/** Average of the last finished half second. 0 for an unknown name. */
		float Get(const std::string& name) const;
		float GetTotal() const;

	private:
		struct Time
		{
			std::string Name;
			double Milliseconds = 0.0;
		};

		std::vector<Time> m_Sums;      // Since m_Start
		std::vector<Time> m_Averages;  // Of the last finished half second
		int m_FrameCount = 0;
		Clock::time_point m_Start = Clock::now();
	};
}
```

**Create `VizEngine/src/VizEngine/Core/TimeAverages.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/TimeAverages.cpp

#include "TimeAverages.h"

namespace VizEngine
{
	void TimeAverages::Add(const std::string& name, double milliseconds)
	{
		for (Time& time : m_Sums)
		{
			if (time.Name == name)
			{
				time.Milliseconds += milliseconds;
				return;
			}
		}
		m_Sums.push_back({ name, milliseconds });
	}

	void TimeAverages::EndFrame(Clock::time_point now)
	{
		m_FrameCount++;
		if (now - m_Start < std::chrono::milliseconds(500)) return;

		for (Time& time : m_Sums)
			time.Milliseconds /= m_FrameCount;

		m_Averages = std::move(m_Sums);
		m_Sums.clear();
		m_FrameCount = 0;
		m_Start = now;
	}

	float TimeAverages::Get(const std::string& name) const
	{
		for (const Time& time : m_Averages)
		{
			if (time.Name == name)
				return static_cast<float>(time.Milliseconds);
		}
		return 0.0f;
	}

	float TimeAverages::GetTotal() const
	{
		double total = 0.0;
		for (const Time& time : m_Averages)
			total += time.Milliseconds;
		return static_cast<float>(total);
	}
}
```

**Update `VizEngine/src/VizEngine/OpenGL/GPUTimer.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/GPUTimer.h
 // Chapter 50: Render Path Comparison — measures how long the GPU needs for each pass.
 // Chapter 54: Debug and Release Builds — the passes are also groups in tools such as RenderDoc.
+// Chapter 62: Bounds and Frustum Culling — the averages are a class of their own.

 #pragma once

 #include "VizEngine/Core.h"
-#include <chrono>
+#include "VizEngine/Core/TimeAverages.h"
 #include <deque>
 #include <string>
 #include <vector>
...
 		/**
 		 * Average time per frame over the last half second. 0 for a pass that did not run.
 		 */
-		float GetMilliseconds(const std::string& name) const;
+		float GetMilliseconds(const std::string& name) const { return m_Averages.Get(name); }

 		/**
 		 * The sum of all passes.
 		 */
-		float GetTotalMilliseconds() const;
+		float GetTotalMilliseconds() const { return m_Averages.GetTotal(); }

 	private:
 		struct Pass
...
 			unsigned int EndQuery = 0;
 		};

-		struct Time
-		{
-			std::string Name;
-			double Milliseconds = 0.0;
-		};
-
 		unsigned int WriteTimestamp();
 		double ReadTimestamp(unsigned int query);
-		void AddTime(const std::string& name, double milliseconds);

 		std::vector<Pass> m_CurrentFrame;
 		std::deque<std::vector<Pass>> m_WaitingFrames;  // Sent to the GPU, oldest first
...
 		std::vector<unsigned int> m_Queries;      // All of them, for the destructor
 		std::vector<unsigned int> m_FreeQueries;  // Already read, so they can be used again

-		std::vector<Time> m_Sums;      // Since m_AverageStart
-		std::vector<Time> m_Averages;  // Of the last finished half second
-		int m_FrameCount = 0;
-		std::chrono::steady_clock::time_point m_AverageStart = std::chrono::steady_clock::now();
+		TimeAverages m_Averages;  // Chapter 62
 	};
 }
```

**Update `VizEngine/src/VizEngine/OpenGL/GPUTimer.cpp`:**

```diff
 			{
 				const double begin = ReadTimestamp(pass.BeginQuery);
 				const double end = ReadTimestamp(pass.EndQuery);
-				AddTime(pass.Name, end - begin);
+				m_Averages.Add(pass.Name, end - begin);
 			}
 			m_WaitingFrames.pop_front();
-			m_FrameCount++;
+			m_Averages.EndFrame();
 		}
-
-		// Single frames vary too much to read, so show an average
-		const auto now = std::chrono::steady_clock::now();
-		if (m_FrameCount > 0 && now - m_AverageStart >= std::chrono::milliseconds(500))
-		{
-			for (Time& time : m_Sums)
-				time.Milliseconds /= m_FrameCount;
-
-			m_Averages = std::move(m_Sums);
-			m_Sums.clear();
-			m_FrameCount = 0;
-			m_AverageStart = now;
-		}
-	}
-
-	void GPUTimer::AddTime(const std::string& name, double milliseconds)
-	{
-		for (Time& time : m_Sums)
-		{
-			if (time.Name == name)
-			{
-				time.Milliseconds += milliseconds;
-				return;
-			}
-		}
-		m_Sums.push_back({ name, milliseconds });
-	}
-
-	float GPUTimer::GetMilliseconds(const std::string& name) const
-	{
-		for (const Time& time : m_Averages)
-		{
-			if (time.Name == name)
-				return static_cast<float>(time.Milliseconds);
-		}
-		return 0.0f;
-	}
-
-	float GPUTimer::GetTotalMilliseconds() const
-	{
-		double total = 0.0;
-		for (const Time& time : m_Averages)
-			total += time.Milliseconds;
-		return static_cast<float>(total);
 	}
 }
```

The timer for the CPU is short, because there is nothing to wait for. We look at the clock, and that is it.

**Create `VizEngine/src/VizEngine/Core/CPUTimer.h`:**

```cpp
// VizEngine/src/VizEngine/Core/CPUTimer.h
// Chapter 62: Bounds and Frustum Culling — measures the stages of a frame on the CPU.

#pragma once

#include "VizEngine/Core.h"
#include "TimeAverages.h"
#include <string>
#include <vector>

namespace VizEngine
{
	/**
	 * CPUTimer measures how long the CPU works on each stage of a frame.
	 *
	 * Unlike the passes of GPUTimer, stages can be nested. The time of the inner stage does not
	 * count for the outer one, so the sum of all stages is never more than the frame.
	 */
	class VizEngine_API CPUTimer
	{
	public:
		/**
		 * Measures from its construction to the end of the block. Does nothing without a timer.
		 */
		class Scope
		{
		public:
			Scope(CPUTimer* timer, const char* name) : m_Timer(timer) { if (m_Timer) m_Timer->Begin(name); }
			~Scope() { if (m_Timer) m_Timer->End(); }

			Scope(const Scope&) = delete;
			Scope& operator=(const Scope&) = delete;

		private:
			CPUTimer* m_Timer;
		};

		void Begin(const char* name);
		void End();

		/**
		 * Call this once per frame, after the last stage.
		 */
		void EndFrame() { m_Averages.EndFrame(); }

		/**
		 * Average time per frame over the last half second. 0 for a stage that did not run.
		 */
		float GetMilliseconds(const std::string& name) const { return m_Averages.Get(name); }
		float GetTotalMilliseconds() const { return m_Averages.GetTotal(); }

	private:
		void AddTimeSinceLast();

		std::vector<const char*> m_Open;  // The innermost stage is the last one
		TimeAverages::Clock::time_point m_Last;
		TimeAverages m_Averages;
	};
}
```

**Create `VizEngine/src/VizEngine/Core/CPUTimer.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/CPUTimer.cpp

#include "CPUTimer.h"

namespace VizEngine
{
	void CPUTimer::Begin(const char* name)
	{
		AddTimeSinceLast();  // For the stage around this one
		m_Open.push_back(name);
	}

	void CPUTimer::End()
	{
		AddTimeSinceLast();
		m_Open.pop_back();
	}

	void CPUTimer::AddTimeSinceLast()
	{
		const auto now = TimeAverages::Clock::now();
		if (!m_Open.empty())
			m_Averages.Add(m_Open.back(), std::chrono::duration<double, std::milli>(now - m_Last).count());
		m_Last = now;
	}
}
```

The engine measures "Drawing", and in the middle of it the renderer measures "Object culling". Whose time is that? If both count it, the sum is longer than the frame. So the timer has a stack. Whenever a stage begins or ends, the time since the last look at the clock goes to the innermost open stage. Each moment belongs to exactly one stage.

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 54: Debug and Release Builds — result of Run(), debug context.
 // Chapter 55b: Settings and Quality Levels — loads the settings before the window, saves them at the end.
 // Chapter 57: Hot Reload — looks for changed files a few times per second.
+// Chapter 62: Bounds and Frustum Culling — measures the stages of a frame on the CPU.

 #pragma once

...
 #include <cstdint>
 #include "Core.h"
 #include "Core/Settings.h"
+#include "Core/CPUTimer.h"

 namespace VizEngine
 {
...
 		GLFWManager& GetWindow();
 		Renderer& GetRenderer();
 		UIManager& GetUIManager();
+		CPUTimer& GetCPUTimer() { return m_CPUTimer; }  // Chapter 62

 		/**
 		 * Get the delta time (seconds) since the last frame.
...
 		std::unique_ptr<Renderer> m_Renderer;
 		std::unique_ptr<UIManager> m_UIManager;

+		CPUTimer m_CPUTimer;  // Chapter 62
+
 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
 		bool m_Running = false;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				m_DeltaTime = static_cast<float>(currentTime - prevTime);
 				prevTime = currentTime;

+				m_CPUTimer.Begin("Update");  // Chapter 62
+
 				// Poll events first (fresh input for this frame)
 				m_Window->PollEvents();

...

 				// Input phase
 				m_Window->ProcessInput();
+				m_CPUTimer.End();
+
+				m_CPUTimer.Begin("Interface");
 				m_UIManager->BeginFrame();
+				m_CPUTimer.End();

 				// Application hooks
+				m_CPUTimer.Begin("Update");
 				app->OnUpdate(m_DeltaTime);
+				m_CPUTimer.End();
+
+				m_CPUTimer.Begin("Drawing");
 				app->OnRender();
+				m_CPUTimer.End();
 				DebugDraw::Clear();  // Not at the end: lines from OnImGuiRender() wait for the next picture (Chapter 61)
+
+				m_CPUTimer.Begin("Interface");
 				app->OnImGuiRender();

 				// Present phase
 				m_UIManager->Render();
+				m_CPUTimer.End();
+
+				m_CPUTimer.Begin("Waiting for screen");
 				m_Window->SwapBuffers();
+				m_CPUTimer.End();
 				Input::EndFrame();  // Reset scroll delta for next frame
+				m_CPUTimer.EndFrame();
 			}
 		}
 		catch (const std::exception& e)
```

"Update" and "Interface" appear twice. Times with the same name are added up.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class PostProcessPipeline;
 	class LightManager;
 	class GPUTimer;
+	class CPUTimer;
 	class Frustum;
 	struct ScreenRegion;
 	class Scene;
...
 		size_t GetVisibleCount() const { return m_VisibleObjects.size(); }
 		size_t GetShadowCasterCount() const { return m_ShadowCasters.size(); }

+		// The timer of the engine. May be null
+		void SetCPUTimer(CPUTimer* timer) { m_CPUTimer = timer; }
+
 		// Depth/normal prepass (Chapter 45). It always runs for a path that needs it;
 		// this switch turns it on for the other paths too
 		void SetEnableDepthPrepass(bool enable) { m_EnableDepthPrepass = enable; }
...
 		bool m_EnableCulling = true;
 		bool m_FreezeCulling = false;
 		bool m_ShowObjectBoxes = false;
+		CPUTimer* m_CPUTimer = nullptr;

 		RenderPathType m_CurrentPathType = RenderPathType::ForwardPlus;  // Chapter 50
 		std::unique_ptr<GPUTimer> m_Timer;                             // Chapter 50
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/Bounds.h"
 #include "VizEngine/Core/Camera.h"
+#include "VizEngine/Core/CPUTimer.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Settings.h"
...
 		// =====================================================================
 		const bool drawShadows = m_ShadowPass && m_ShadowPass->IsValid() && m_LightManager->HasDirectionalLight();
 		{
+			CPUTimer::Scope scope(m_CPUTimer, "Object culling");
+
 			if (!m_FreezeCulling)
 				m_CullingView = camera.GetProjectionMatrix() * camera.GetViewMatrix();
 			const Frustum cameraView(m_CullingView);
```

The renderer gets the timer from outside, and works without one.

---

## Step 4: The Sandbox

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Application.h"
 #include "VizEngine/Engine.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/CPUTimer.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Core/Settings.h"

...
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneFile.h"
 #include "VizEngine/Core/Prefab.h"
+#include "VizEngine/Core/Bounds.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Input.h"
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 struct MainLight {};
 struct SmallLight {};

+// One of the many cubes of the grid (Chapter 62)
+struct GridCube {};
+
 // Switches an object off and on again (Chapter 58)
 struct Blink
 {
...
 		m_SceneRenderer->SetOutlineScale(m_OutlineScale);
 		m_SceneRenderer->SetSelectedObject(m_SelectedObject);
 		m_SceneRenderer->SetInstancedShader(m_InstancedShader);
+		m_SceneRenderer->SetCPUTimer(&VizEngine::Engine::Get().GetCPUTimer());  // Chapter 62

 		// Color grading LUT (Chapter 41)
 		if (auto* postProcess = m_SceneRenderer->GetPostProcess())
...
 		section("SSAO", &Sandbox::DrawSSAO);
 		section("SSR", &Sandbox::DrawSSR);
 		section("Debug Drawing", &Sandbox::DrawDebugDrawing);
+		section("Culling", &Sandbox::DrawCulling);
 		uiManager.EndWindow();

 		if (m_ShowDebugViews)
...
 		}
 		uiManager.Separator();
 		row("Total", timer->GetTotalMilliseconds(), compareTimer ? compareTimer->GetTotalMilliseconds() : 0.0f);
+		uiManager.Separator();
+
+		// The stages of the whole frame. A comparison counts both sides (Chapter 62)
+		const auto& cpuTimer = VizEngine::Engine::Get().GetCPUTimer();
+		uiManager.Text("%-18s %8s", "CPU ms", "");
+		for (const char* name : { "Update", "Object culling", "Drawing", "Interface", "Waiting for screen" })
+			uiManager.Text("%-18s %8.3f", name, cpuTimer.GetMilliseconds(name));
+		uiManager.Text("%-18s %8.3f", "Total", cpuTimer.GetTotalMilliseconds());
+		uiManager.Separator();
+
+		const size_t count = m_SceneRenderer->GetObjectCount();
+		uiManager.Text("Camera draws %zu of %zu objects", m_SceneRenderer->GetVisibleCount(), count);
+		uiManager.Text("Sun draws %zu of %zu objects", m_SceneRenderer->GetShadowCasterCount(), count);
 	}

 	// The textures between the passes (Chapter 50). With a comparison they belong to side A
...
 			lines->SetHiddenOpacity(hidden);
 	}

+	// What the renderer leaves out (Chapter 62)
+	void DrawCulling(VizEngine::UIManager& uiManager)
+	{
+		bool enable = m_SceneRenderer->GetEnableCulling();
+		if (uiManager.Checkbox("Enable Culling", &enable))
+			m_SceneRenderer->SetEnableCulling(enable);
+		bool freeze = m_SceneRenderer->GetFreezeCulling();
+		if (uiManager.Checkbox("Freeze the View (F7)", &freeze))
+			m_SceneRenderer->SetFreezeCulling(freeze);
+		bool boxes = m_SceneRenderer->GetShowObjectBoxes();
+		if (uiManager.Checkbox("Object Boxes", &boxes))
+			m_SceneRenderer->SetShowObjectBoxes(boxes);
+
+		if (uiManager.SliderInt("Grid of Cubes", &m_GridCubeCount, 0, 10000))
+			UpdateGrid();
+	}
+
 	// The settings that the engine saves (Chapter 55b). The other sections are for experiments
 	void DrawQuality(VizEngine::UIManager& uiManager)
 	{
...
 					VP_INFO("Shapes of all lights and cameras: {}", m_ShowAllShapes ? "ON" : "OFF");
 					return true;  // Consumed
 				}
+				// F7 freezes the view that the culling tests against
+				if (event.GetKeyCode() == VizEngine::KeyCode::F7 && !event.IsRepeat() && m_SceneRenderer)
+				{
+					m_SceneRenderer->SetFreezeCulling(!m_SceneRenderer->GetFreezeCulling());
+					VP_INFO("Frozen culling: {}", m_SceneRenderer->GetFreezeCulling() ? "ON" : "OFF");
+					return true;  // Consumed
+				}
 				return false;
 			}
 		);
...
 			.Field("Front", &LookAt::Front, { -180.0f, 180.0f });
 		ComponentRegistry::Register<MainLight>("MainLight");
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
+		ComponentRegistry::Register<GridCube>("GridCube").NotInInspector();      // The slider in Culling too
 	}

 	// Put the object back to the height it has without Hover (Chapter 58).
...
 	{
 		SetupInstancingDemo();
 		UpdateSmallLights();
+		UpdateGrid();

 		// A pink cube shows where the file of a prefab is missing (Chapter 60)
 		std::vector<entt::entity> missing;
...
 		}
 	}

+	// Chapter 62: many separate objects with the same mesh and material, around the scene
+	void UpdateGrid()
+	{
+		auto& registry = m_Scene.GetRegistry();
+		auto cubes = registry.view<GridCube>();
+		const auto wanted = static_cast<size_t>(m_GridCubeCount);
+		while (cubes.size() > wanted)
+			registry.destroy(cubes.front());
+		while (cubes.size() < wanted)
+		{
+			// Like the small lights: without a Name and an ID, so they are in no list and in no file
+			const entt::entity entity = registry.create();
+			registry.emplace<GridCube>(entity);
+			registry.emplace<VizEngine::Transient>(entity);
+			registry.emplace<VizEngine::Transform>(entity);
+			registry.emplace<VizEngine::MeshRenderer>(entity, VizEngine::Assets::GetMesh("builtin/cube")).Surface = GetMaterial("brick");
+		}
+
+		const int side = static_cast<int>(std::ceil(std::sqrt(static_cast<float>(m_GridCubeCount))));
+		int i = 0;
+		for (auto [entity, transform] : registry.view<VizEngine::Transform, GridCube>().each())
+		{
+			const float x = static_cast<float>(i % side) - (side - 1) * 0.5f;
+			const float z = static_cast<float>(i / side) - (side - 1) * 0.5f;
+			transform.Position = glm::vec3(3.0f * x, -1.6f, 3.0f * z);  // Out of the sea, but below the terrace
+			i++;
+		}
+	}
+
 	// Create a grid of instanced cubes
 	void SetupInstancingDemo()
 	{
...

 	int m_SmallLightCount = 0;         // Chapter 46: stress test for Forward+
 	float m_SmallLightRange = 2.5f;
+	int m_GridCubeCount = 0;           // Chapter 62

 	// Assets
 	std::shared_ptr<VizEngine::Shader> m_DefaultLitShader;
```

**The grid** is made like the small lights of **Chapter 46**. Its cubes are normal entities, but without a `Name` and an `Identity`. All of them share one mesh and one material. Each cube is still a draw call of its own, and that is what we want to measure.

Why not `m_Scene.Add()`? It gives each entity a random ID (**Chapter 59**), and asks the operating system for it. On our computer, 10,000 IDs take 1.2 seconds. Without them, the cubes are there in less than a millisecond, and the slider does not stop.

There is one more trap. `SaveScene()` gives an ID to *every* entity. After the first save, all cubes would have one, and would show up in the object list. Transient entities are not saved, so they need no ID.

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 	bool SaveScene(const fs::path& file, Scene& scene)
 	{
 		entt::registry& registry = scene.GetRegistry();
-		for (entt::entity entity : registry.view<entt::entity>())
-			scene.GetID(entity);  // Every entity needs one from here on
+		for (entt::entity entity : registry.view<entt::entity>(entt::exclude<Transient>))
+			scene.GetID(entity);  // Every entity that we save needs one from here on (Chapter 62)

 		std::vector<entt::entity> saved;
 		for (entt::entity root : scene.GetRoots())
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		}
 		if (old.empty()) return;

-		for (entt::entity entity : registry.view<entt::entity>())
+		for (entt::entity entity : registry.view<entt::entity>(entt::exclude<Transient>))  // Chapter 62
 			scene.GetID(entity);  // The roots can point to all of them
 		FileContext context = MakeSceneContext(registry);
 		for (entt::entity root : old)
```

The small lights had the same mistake since **Chapter 59**.

---

## Step 5: Build Files and Tests

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Application.cpp
     src/VizEngine/Log.cpp
     src/VizEngine/Core/Mesh.cpp
+    src/VizEngine/Core/Bounds.cpp
+    src/VizEngine/Core/CPUTimer.cpp
+    src/VizEngine/Core/TimeAverages.cpp
     src/VizEngine/Core/Camera.cpp
     src/VizEngine/Core/Scene.cpp
     src/VizEngine/Core/TinyGLTF.cpp
...
     src/VizEngine/EntryPoint.h
     src/VizEngine/Log.h
     src/VizEngine/Core/Mesh.h
+    src/VizEngine/Core/Bounds.h
+    src/VizEngine/Core/CPUTimer.h
+    src/VizEngine/Core/TimeAverages.h
     src/VizEngine/Core/Transform.h
     src/VizEngine/Core/Camera.h
     src/VizEngine/Core/Scene.h
```

Boxes, planes and averages know nothing about OpenGL. Download the tests:

```bash
# Windows
curl.exe -L -o Tests\src\CullingTests.cpp https://github.com/altpsyche/vis-psyche/raw/3830e83a344d0d83b5ed645fc3c14c05f3a8b892/Tests/src/CullingTests.cpp

# Linux
curl -L -o Tests/src/CullingTests.cpp https://github.com/altpsyche/vis-psyche/raw/3830e83a344d0d83b5ed645fc3c14c05f3a8b892/Tests/src/CullingTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/PrefabTests.cpp
     src/PrefabEditingTests.cpp
     src/DebugDrawTests.cpp
+    src/CullingTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

This one is about the sun:

```cpp
TEST_CASE("Without a near plane, everything towards the sun is inside")
{
	const glm::mat4 sun = glm::ortho(-5.0f, 5.0f, -5.0f, 5.0f, 1.0f, 30.0f);
	const glm::mat4 behind = At(0, 0, 50);  // The sun looks along -Z
	CHECK_FALSE(Frustum(sun).Intersects(Cube, behind));
	CHECK(Frustum(sun, false).Intersects(Cube, behind));
	CHECK_FALSE(Frustum(sun, false).Intersects(Cube, At(6, 0, 50)));
	CHECK_FALSE(Frustum(sun, false).Intersects(Cube, At(0, 0, -31)));
}
```

And one test for the ID that nobody should get:

**Update `Tests/src/SceneFileTests.cpp`:**

```diff
 	CHECK(Registry.get<TestPointer>(Find("Kept")).Target == entt::entity(entt::null));
 }

+TEST_CASE_FIXTURE(SceneFileFixture, "Saving does not put generated entities into the object list")
+{
+	Add("Kept");
+	const entt::entity made = Registry.create();  // No name, no ID, like the grid (Chapter 62)
+	Registry.emplace<Transient>(made);
+
+	REQUIRE(SaveScene(File, TestScene));
+	CHECK(TestScene.GetRoots().size() == 1);
+	CHECK_FALSE(Registry.all_of<Identity>(made));
+}
+
 TEST_CASE_FIXTURE(SceneFileFixture, "Entities still share a material after loading")
 {
 	auto shared = std::make_shared<Material>(glm::vec4(0.1f, 0.2f, 0.3f, 1.0f), 0.6f, 0.7f);
```

---

## Build and Run

The times of a debug build say little (**Chapter 54**), so build a release version too:

```bash
# Windows
cmake -B build
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
build\bin\Release\Sandbox.exe

# Linux
cmake -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release
ctest --test-dir build-release --output-on-failure
./build-release/bin/Sandbox
```

### Check it

1. **Switch VSync off** in **Quality**, and press **F1**. The table has a new part: **CPU ms**, and the number of objects.
2. **Look away.** Turn the camera until the scene is behind you. "Camera draws" goes down to 0. "Sun draws" does not change.
3. **Many cubes.** Open **Culling**, and set **Grid of Cubes** to 10,000. Fly up, and you see them around the terrace. They stand in the sea, a little lower than the stones. Switch **Enable Culling** off and on. The picture stays the same, the frame rate does not.
4. **Look from outside.** Set the grid to 900. Press **F7**, and fly up and back. The yellow lines are the view that you had. Around it, everything is missing.
5. **Boxes.** Switch **Object Boxes** on. Green objects are in the list of the camera, red ones are not.
6. **Look at the list.** Open **Scene Objects**. The cubes are not in it, and **Save Scene** does not write them.

| The frozen view, from the side | With boxes |
|---|---|
| ![Yellow lines start at one point on the terrace and open to one side. Only between them there are cubes in the sea, and only one piece of the houses is left](../images/62-frozen.png) | ![The same view with green boxes around the objects and cubes between the lines, and red boxes in the empty places of the other cubes and houses](../images/62-boxes.png) |

Fly along the border of the view and look closely. No red box reaches into it. That is the proof we wanted.

Now delete the grid, and freeze the view while you look at one corner of the scene. The objects outside vanish, but their shadows stay:

![The shadows of the bottle, the cube and the flowers lie on the terrace, but the objects that throw them are missing](../images/62-shadows.png)

The shadow map has its own list, and it still contains them.

---

## What does it save?

Measured in a release build with an RTX 5080 at 1920 x 1080, without VSync. The grid has 10,000 cubes, and the camera stands low in the middle of it. The camera sees 1812 of 10,145 objects, the sun 264.

| CPU ms | Forward, all | Forward, culled | Deferred, all | Deferred, culled |
|---|---|---|---|---|
| Update | 0.23 | 0.21 | 0.22 | 0.21 |
| Object culling | 0.09 | 0.30 | 0.09 | 0.30 |
| Drawing | 45.7 | 7.1 | 24.0 | 3.1 |
| Interface | 0.05 | 0.04 | 0.04 | 0.04 |
| Waiting for screen | 0.00 | 0.00 | 0.00 | 0.00 |
| **Whole frame** | **46.1** | **7.6** | **24.3** | **3.7** |

The test costs 0.2 ms, and saves 38 ms. Forward is slower than Deferred here, because it draws each object twice: first in the prepass, then with light.

In our normal scene, the camera sees 134 of 145 objects from the place where the program starts. There, culling makes no difference that you would notice: 1.36 instead of 1.38 ms.

### Who is the slow one?

Look at the GPU times of the same frame. In Forward they are 45.6 ms without culling, and 7.0 ms with it. Did we save so much work on the GPU?

No. The cubes outside of the picture cost the GPU nearly nothing. But a timestamp is only a clock. If the CPU needs 46 ms to send all the commands, the GPU spends most of this time *waiting* for the next one, and the wait is between our timestamps. **When the CPU is slow, the GPU times grow with it.**

So the GPU times cannot tell us who is to blame. The last stage can. `SwapBuffers()` hands over the finished picture. If the GPU cannot keep up, the CPU has to wait there.

| "Waiting for screen", VSync off | Meaning |
|---|---|
| Nearly 0 | The CPU is the slow one. Fewer objects help |
| Most of the frame | The GPU is the slow one. Fewer pixels or simpler effects help |

We tested this with a scene that has few objects, but a lot of work for the GPU. The wait was 13.0 of 13.5 ms.

This is a strong hint and not a law. With VSync on, the wait has another reason, and a part of it moves into "Drawing". Another driver may wait in another call.

---

## Limits of the Method

- **Instanced objects are always drawn.** We would need their matrices on the CPU, or a box around the whole group.
- **Objects behind a wall are drawn.** They are in the view, only covered. Finding them is called **occlusion culling**, and it is a much harder question.
- **An object is in or out as a whole.** If one corner of a huge mesh is in the view, we draw all of it.
- **The box is made once.** If a shader moved the vertices, they could leave their box.
- **Every object is tested in every frame.** For 10,000 objects that is 0.2 ms. For a million, you would group them first.
- **The sun draws more than it needs.** Its box is around the origin and does not know where you look.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Objects vanish at the edge of the picture | Only the center was tested | Compare with the reach of the box |
| Everything vanishes, or nothing does | Rows and columns are mixed up | `glm::transpose()` first |
| Turned or stretched objects vanish too early | The box did not get the world matrix | Take the three arrows from its columns |
| A high object loses its shadow | The near plane of the sun was tested | Leave it out, as the depth clamp does |
| Shadows vanish when you turn around | The shadow pass got the list of the camera | One list for each view |
| The slider for the grid stops the program | Each cube got a random ID | Create plain entities |
| The CPU stages are longer than the frame | A stage inside another one is counted twice | Give the time to the innermost stage |

This is the fourth line. A cube hangs 40 meters away from the scene, in the direction of the sun:

| With the near plane | Without it |
|---|---|
| ![The objects throw their own shadows, but there is none of the high cube](../images/62-near-wrong.png) | ![A large shadow lies across the terrace and the objects](../images/62-near-right.png) |

---

## Milestone

**Chapter 62 Complete — Bounds and Frustum Culling**

At this point, your engine has:

**A box for each mesh**, which turns with its object.

**A list for each view**: the camera and the sun draw only what they can see.

**A timer for the CPU**, whose stages add up to the whole frame.

---

## Exercises

1. **Too small to see.** Leave out objects that cover less than two pixels. The box, the distance and the angle of the camera are enough for an estimate. *Check:* the picture must not change where you can see it. Count the objects that you save in a scene with many small ones. Then think about shadows: may you use the same test for the sun?
2. **The instanced cubes.** Put one box around the whole group when its matrices are made, and test this box. *Check:* 100 cubes are too few to measure, so set `gridSize` to 300 and `spacing` to 0.1. Look away from the cubes, and watch the times on the GPU. What happens if you see a single cube at the edge, and why does the time of the shadow stay?

---

## What's Next

Do you remember the slider? When the frame took 46 ms, everything that moves still had the right speed, because we multiply by `deltaTime`. But what happens if one frame takes a whole second, because you moved the window? The sphere jumps. And how do we pause?

**Chapter 63: Time** gives the engine a clock of its own.

> **Next:** [Chapter 63: Time](63_Time.md)

> **Previous:** [Chapter 61: Debug Drawing](61_DebugDrawing.md)

> **Index:** [Table of Contents](INDEX.md)
