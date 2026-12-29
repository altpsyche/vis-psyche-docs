\newpage

# Chapter 71e: Placing

The handles move an object in the air. In this chapter, objects meet the world: they stand on what is below the mouse, they fall to the ground with one key, and they leave copies behind while you drag them. When the mouse is not exact enough, you type the number.

---

## Introduction

In the last chapter, you could put the duck back on its box. You pulled the green arrow and looked if it stands. Then you looked from the side, because from above, 5 centimeters too low look like nothing. Close to the ground, they do not:

![The duck on the pavement, seen from close to the ground. Its lower part is missing, because it is sunk into the stone](../images/71e-before.png)

An arrow knows nothing about the scene. It moves the duck through the box, into the ground and out again, and only your eyes say when to stop.

**This chapter's solution** asks the scene. The mouse is already a ray (**Chapter 71d**). We let it go on until it meets a triangle. There we get a place and a direction, and both together are enough to put an object on a floor, a table, a slope or a wall.

The idea to keep from this chapter:

> **A ray into the scene ends at a triangle. The triangle gives a place and a direction, and the box of the object has to touch it.**

---

## What We're Building

![The duck stands on the utility box. The square in the middle of its handles is white, and a label shows the way in x, y and z](../images/71e-surface.png)

| Class / File | Description |
|---|---|
| **Triangles** | The triangles of a mesh in main memory. A ray can meet them. |
| **Mesh** update | Keeps its triangles. |
| **SurfaceFinder** | What a ray meets first in a whole scene. |
| **DropEntities()** | Lets objects fall until they stand. |
| **Gizmo** update | Puts objects on a surface, and reads typed numbers. |
| **ViewportPanel** update | Finds the surface below the mouse, and makes copies. |

The new keys:

| Key | What it does |
|---|---|
| **V** | On surfaces: the square in the middle follows what is below the mouse |
| **End** | Drop what is selected |
| **Shift**, held when a drag begins | Move a copy, and leave the original |
| **0** to **9**, **.**, **+ - * /** and brackets, during a drag | Type how far |
| **Tab** | Type for the next axis |
| **Enter** | Keep it |

---

## Background

### Who knows where the surface is?

Two places in our engine could answer.

The **graphics card** knows it for each pixel: it is the depth. In **Chapter 71**, we read the number of the entity below the mouse from it, and a depth would come with it. But the answer comes one frame later. A depth is only a distance, so the direction of the surface has to be guessed from the pixels around it. And the card knows only what the camera sees. For an object that falls, we need what is below the object.

The **processor** can calculate where a ray meets a triangle. This is exact, it is done at once, and it works in every direction. It needs the triangles in main memory, and `Mesh` does not keep them there so far.

Editors usually take the second way. Unity, for example, sends a ray against the colliders of a scene, the simple shapes that its physics uses. We have no physics, so our ray meets the triangles themselves.

This costs memory. All models of the Sandbox together have 901,046 vertices and 1,398,297 triangles. We keep 12 bytes for each vertex and 12 for each triangle, and this makes 27.6 MB.

### Where a ray meets a triangle

A triangle has the corners $a$, $b$ and $c$. From $a$, we go a part $u$ of the way to $b$ and a part $v$ of the way to $c$. Each point of the plane has its own $u$ and $v$, and it is inside of the triangle if

$$u \ge 0 \qquad v \ge 0 \qquad u + v \le 1$$

The ray is at $o + t\,d$. Both have to be the same point:

$$o + t\,d = a + u\,(b - a) + v\,(c - a)$$

These are three equations, for x, y and z, with three unknown numbers $t$, $u$ and $v$. The solution can be written with cross products and dot products, and it is known as the **Möller-Trumbore algorithm**. All three numbers share one denominator:

$$D = (b - a) \cdot (d \times (c - a))$$

It is 0 if the ray is parallel to the triangle.

### Boxes first

The street has hundreds of meshes, and most of them are nowhere near the ray. Each mesh knows its box since **Chapter 62**, and a ray against a box is only a few divisions. So we test all boxes, sort those that the ray meets by their distance, and look at triangles only then. As soon as the next box is farther away than the best triangle, we stop:

```mermaid
flowchart LR
    A[Ray] --> B[Boxes that it meets]
    B --> C[Nearest box first]
    C --> D[Its triangles]
    D --> E{Next box behind the hit?}
    E -- no --> C
    E -- yes --> F[Place and direction]
```

### Touching

We have a point on the surface and its direction $n$, the normal. If we put the origin of the object there, a duck stands well, because its origin is at its feet. A cube would be in the ground up to its middle.

So we look for the corner of the object's box that is deepest in the surface. How deep a corner is, says $n \cdot (\text{corner} - \text{origin})$. The object moves along $n$ until this corner is on the surface. We never say "down" or "below", so the same line works for a floor, a wall and a ceiling.

---

## Step 1: Triangles in Main Memory

**Create `VizEngine/src/VizEngine/Core/Triangles.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Triangles.h
// Chapter 71e: Placing — the triangles of a mesh in main memory, for rays.

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"

#include <optional>
#include <vector>

namespace VizEngine
{
	struct Vertex;

	struct TriangleHit
	{
		float Distance = 0.0f;  // In lengths of the direction of the ray
		glm::vec3 Normal = glm::vec3(0.0f, 1.0f, 0.0f);  // Of the flat triangle, length 1
	};

	/**
	 * The graphics card has the vertices, but it does not answer in the same frame. So the processor keeps a copy,
	 * of the positions only.
	 */
	struct VizEngine_API Triangles
	{
		std::vector<glm::vec3> Points;
		std::vector<unsigned int> Indices;  // Three for each triangle

		static Triangles FromVertices(const std::vector<Vertex>& vertices, const std::vector<unsigned int>& indices);

		/** The first triangle on the way, from both sides. The direction can have any length. */
		std::optional<TriangleHit> Meet(const glm::vec3& origin, const glm::vec3& direction) const;
	};
}
```

**Create `VizEngine/src/VizEngine/Core/Triangles.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Triangles.cpp

#include "Triangles.h"
#include "Mesh.h"

#include <algorithm>

namespace VizEngine
{
	Triangles Triangles::FromVertices(const std::vector<Vertex>& vertices, const std::vector<unsigned int>& indices)
	{
		Triangles triangles;
		triangles.Points.reserve(vertices.size());
		for (const Vertex& vertex : vertices)
			triangles.Points.push_back(glm::vec3(vertex.Position));

		// The graphics card survives a wrong index in a file. We would read memory that is not ours
		triangles.Indices.reserve(indices.size());
		for (size_t i = 0; i + 2 < indices.size(); i += 3)
		{
			if (std::max({ indices[i], indices[i + 1], indices[i + 2] }) < vertices.size())
				triangles.Indices.insert(triangles.Indices.end(), { indices[i], indices[i + 1], indices[i + 2] });
		}
		return triangles;
	}

	std::optional<TriangleHit> Triangles::Meet(const glm::vec3& origin, const glm::vec3& direction) const
	{
		std::optional<TriangleHit> best;
		for (size_t i = 0; i < Indices.size(); i += 3)
		{
			// Each point of the triangle is a + u * ab + v * ac. We look for the u and v that are on the ray
			const glm::vec3& a = Points[Indices[i]];
			const glm::vec3 ab = Points[Indices[i + 1]] - a, ac = Points[Indices[i + 2]] - a;
			const glm::vec3 across = glm::cross(direction, ac);
			const float slope = glm::dot(ab, across);
			if (slope == 0.0f) continue;  // Parallel to the ray, or without an area

			const glm::vec3 way = origin - a;
			const float u = glm::dot(way, across) / slope;
			if (u < 0.0f || u > 1.0f) continue;
			const glm::vec3 other = glm::cross(way, ab);
			const float v = glm::dot(direction, other) / slope;
			if (v < 0.0f || u + v > 1.0f) continue;
			const float distance = glm::dot(ac, other) / slope;
			if (distance >= 0.0f && (!best || distance < best->Distance))
				best = TriangleHit{ distance, glm::cross(ab, ac) };
		}
		if (best)
			best->Normal = glm::normalize(best->Normal);
		return best;
	}
}
```

**`Meet()`** is the formula from above. `across` is $d \times (c - a)$, and `slope` is $D$. We give up as early as possible, because almost every triangle is a miss.

**Both sides count.** A plane that you see from below is a ceiling.

**The direction can have any length**, and `Distance` counts in this length. In the next step, we will see what this is good for.

**`FromVertices()` leaves out triangles with a wrong index.** The graphics card forgives such a file. Our loop would read memory that belongs to somebody else.

Each mesh gets such a copy when it is made:

**Update `VizEngine/src/VizEngine/Core/Mesh.h`:**

```diff
 #include "VizEngine/Core.h"
 #include "glm.hpp"
 #include "Bounds.h"
+#include "Triangles.h"
 #include "VizEngine/OpenGL/VertexArray.h"
 #include "VizEngine/OpenGL/VertexBuffer.h"
 #include "VizEngine/OpenGL/IndexBuffer.h"
...
         // The box around all vertices, in the space of the mesh (Chapter 62)
         const Bounds& GetBounds() const { return m_Bounds; }

+        // For rays (Chapter 71e)
+        const Triangles& GetTriangles() const { return m_Triangles; }
+
         // It is a cube in the place of a mesh that could not be loaded (Chapter 59)
         bool IsMissing() const { return m_IsMissing; }
         void MarkAsMissing() { m_IsMissing = true; }
...
         std::unique_ptr<VertexBuffer> m_VertexBuffer;
         std::unique_ptr<IndexBuffer> m_IndexBuffer;
         Bounds m_Bounds;  // Chapter 62
+        Triangles m_Triangles;  // Chapter 71e
         bool m_IsMissing = false;
     };

```

**Update `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```diff
     }

     Mesh::Mesh(const std::vector<Vertex>& vertices, const std::vector<unsigned int>& indices)
-        : m_Bounds(Bounds::FromVertices(vertices))
+        : m_Bounds(Bounds::FromVertices(vertices)), m_Triangles(Triangles::FromVertices(vertices, indices))
     {
         // Create the VAO and the vertex buffer
         m_VertexArray = std::make_unique<VertexArray>();
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Log.cpp
     src/VizEngine/Core/Mesh.cpp
     src/VizEngine/Core/Bounds.cpp
+    src/VizEngine/Core/Triangles.cpp
     src/VizEngine/Core/CPUTimer.cpp
     src/VizEngine/Core/GameClock.cpp
     src/VizEngine/Core/TimeAverages.cpp
...
     src/VizEngine/Log.h
     src/VizEngine/Core/Mesh.h
     src/VizEngine/Core/Bounds.h
+    src/VizEngine/Core/Triangles.h
     src/VizEngine/Core/CPUTimer.h
     src/VizEngine/Core/TimeAverages.h
     src/VizEngine/Core/Transform.h
...
     VizEngine/Core/Task.h
     VizEngine/Core/TimeAverages.h
     VizEngine/Core/Transform.h
+    VizEngine/Core/Triangles.h
     VizEngine/Core/UUID.h
     VizEngine/Engine.h
     VizEngine/GUI/UIManager.h
```

`Triangles.h` is in the list `GAME_HEADERS` (**Chapter 68**) too. `Mesh.h` includes it, and games include `Mesh.h`.

---

## Step 2: What Is Below the Mouse

A surface is a place and a direction. `Gizmo` will work with it, so it stands next to the ray:

**Update `Editor/src/Core/Gizmo.h`:**

```diff
 	{
 		glm::vec3 Origin = glm::vec3(0.0f);
 		glm::vec3 Direction = glm::vec3(0.0f, 0.0f, 1.0f);  // Length 1
+	};
+
+	/** A place on an object, and the direction away from it, of length 1 (Chapter 71e). */
+	struct Surface
+	{
+		glm::vec3 Point = glm::vec3(0.0f);
+		glm::vec3 Normal = glm::vec3(0.0f, 1.0f, 0.0f);
 	};

 	/** Between points of the world and points of the screen. */
```

**Create `Editor/src/Core/Surfaces.h`:**

```cpp
// Editor/src/Core/Surfaces.h
// Chapter 71e: Placing — what is below the mouse, and what is below an object.

#pragma once

#include "Gizmo.h"

#include <VizEngine/Core/Bounds.h>
#include <VizEngine/Core/Scene.h>
#include <VizEngine/Core/Triangles.h>

#include <optional>
#include <vector>

namespace Editor
{
	/** The meshes that a ray can meet. It keeps pointers to them, so use it at once. */
	class SurfaceFinder
	{
	public:
		SurfaceFinder() = default;

		/**
		 * @param ignored These entities and everything below them are made of air
		 * @param hidden As in the picture (Chapter 71c). A locked floor is still a floor
		 */
		SurfaceFinder(const VizEngine::Scene& scene, const std::vector<entt::entity>& ignored, const entt::sparse_set& hidden);

		void Add(const VizEngine::Triangles& triangles, const VizEngine::Bounds& bounds, const glm::mat4& world);

		/** The first surface on the way. Its direction points to the side from which the ray comes. */
		std::optional<Surface> Find(const Ray& ray) const;

	private:
		struct Object
		{
			const VizEngine::Triangles* Shape;
			VizEngine::Bounds Box;
			glm::mat4 ToMesh;  // From the world
		};
		std::vector<Object> m_Objects;
	};
}
```

**Create `Editor/src/Core/Surfaces.cpp`:**

```cpp
// Editor/src/Core/Surfaces.cpp

#include "Surfaces.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Mesh.h>

#include <algorithm>
#include <cmath>
#include <functional>
#include <limits>
#include <utility>

namespace Editor
{
	using VizEngine::Bounds;
	using VizEngine::Scene;

	// The places of instances are only on the GPU (Chapter 35)
	static const VizEngine::Mesh* GetMesh(const Scene& scene, entt::entity entity)
	{
		const entt::registry& registry = scene.GetRegistry();
		const auto* object = registry.try_get<VizEngine::MeshRenderer>(entity);
		return object && !registry.all_of<VizEngine::Instances>(entity) ? object->MeshPtr.get() : nullptr;
	}

	static void ForBranch(const Scene& scene, entt::entity entity, const std::function<void(entt::entity)>& visit)
	{
		visit(entity);
		for (entt::entity child : scene.GetChildren(entity))
			ForBranch(scene, child, visit);
	}

	// ----- Rays into the scene -----

	SurfaceFinder::SurfaceFinder(const Scene& scene, const std::vector<entt::entity>& ignored, const entt::sparse_set& hidden)
	{
		entt::sparse_set air;
		for (entt::entity entity : ignored)
			ForBranch(scene, entity, [&](entt::entity part) { if (!air.contains(part)) air.push(part); });

		for (entt::entity entity : scene.GetRegistry().view<const VizEngine::MeshRenderer>())
		{
			if (const VizEngine::Mesh* mesh = GetMesh(scene, entity); mesh && !air.contains(entity) && !hidden.contains(entity))
				Add(mesh->GetTriangles(), mesh->GetBounds(), scene.ComputeWorldMatrix(entity));
		}
	}

	void SurfaceFinder::Add(const VizEngine::Triangles& triangles, const Bounds& bounds, const glm::mat4& world)
	{
		if (std::abs(glm::determinant(glm::mat3(world))) < 1e-20f) return;  // A scale of 0. There is no way back
		m_Objects.push_back({ &triangles, bounds, glm::inverse(world) });
	}

	// Where the ray enters the box. 0 if it starts inside
	static std::optional<float> MeetBox(const Bounds& box, const glm::vec3& origin, const glm::vec3& direction)
	{
		float enter = 0.0f, leave = std::numeric_limits<float>::max();
		for (int i = 0; i < 3; i++)
		{
			const float half = box.HalfSize[i] + 1e-4f;  // The box of a plane has no height
			const float way = box.Center[i] - origin[i];
			if (direction[i] == 0.0f)
			{
				if (std::abs(way) > half) return {};
				continue;
			}
			const float a = (way - half) / direction[i], b = (way + half) / direction[i];
			enter = std::max(enter, std::min(a, b));
			leave = std::min(leave, std::max(a, b));
		}
		if (enter > leave) return {};
		return enter;
	}

	std::optional<Surface> SurfaceFinder::Find(const Ray& ray) const
	{
		// The direction keeps the length that the matrix gives it. So a distance is the same in the mesh and in the world
		struct Candidate { float Distance; const Object* Target; glm::vec3 Origin, Direction; };
		std::vector<Candidate> candidates;
		for (const Object& object : m_Objects)
		{
			const glm::vec3 origin(object.ToMesh * glm::vec4(ray.Origin, 1.0f)), direction(glm::mat3(object.ToMesh) * ray.Direction);
			if (const auto distance = MeetBox(object.Box, origin, direction))
				candidates.push_back({ *distance, &object, origin, direction });
		}
		std::sort(candidates.begin(), candidates.end(), [](const Candidate& a, const Candidate& b) { return a.Distance < b.Distance; });

		std::optional<Surface> best;
		float bestDistance = std::numeric_limits<float>::max();
		for (const Candidate& candidate : candidates)
		{
			if (candidate.Distance > bestDistance) break;  // All others are behind it
			const auto hit = candidate.Target->Shape->Meet(candidate.Origin, candidate.Direction);
			if (!hit || hit->Distance >= bestDistance) continue;
			bestDistance = hit->Distance;
			// Like a normal in a shader: the inverse, transposed (Chapter 17)
			glm::vec3 normal = glm::normalize(glm::transpose(glm::mat3(candidate.Target->ToMesh)) * hit->Normal);
			if (glm::dot(normal, ray.Direction) > 0.0f)
				normal = -normal;
			best = Surface{ ray.Origin + hit->Distance * ray.Direction, normal };
		}
		return best;
	}
}
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Selection.h
     src/Core/Style.cpp
     src/Core/Style.h
+    src/Core/Surfaces.cpp
+    src/Core/Surfaces.h
     src/Core/Theme.cpp
     src/Core/Theme.h
     src/Core/ViewportIcons.cpp
```

**The ray goes to the mesh**, not the mesh to the ray. We would have to move thousands of corners into the world. The inverse of the matrix moves the ray instead, with two multiplications.

**The direction is not normalized.** If an object is twice as large as its mesh, the direction in the mesh gets half as long. So "3 lengths of the direction" is the same place in both spaces, and distances of different objects can be compared.

**The normal needs the inverse, transposed.** An object that is flattened makes its slopes flatter, and a normal that went the same way would lean to the wrong side. It is the same matrix as in the shaders (**Chapter 17**).

**A dragged object is made of air**, with everything below it in the tree. Otherwise, the duck would be on top of the duck in the next frame, and climb towards the camera.

**What is hidden is not there** (**Chapter 71c**). What is locked is. A lock keeps clicks away from the ground, but the ground still carries.

**The box gets a tenth of a millimeter more.** The box of a plane has no height, and a ray could slip past it by rounding.

---

## Step 3: Standing on It

`GetCorners()` collects the corners of all boxes of the dragged objects:

**Update `Editor/src/Core/Surfaces.h`:**

```diff
 		};
 		std::vector<Object> m_Objects;
 	};
+
+	/** The corners of the boxes of all meshes in these branches, in the world. An entity without a mesh is one point. */
+	std::vector<glm::vec3> GetCorners(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
 }
```

**Update `Editor/src/Core/Surfaces.cpp`:**

```diff
 		}
 		return best;
 	}
+
+	// ----- Corners -----
+
+	std::vector<glm::vec3> GetCorners(const Scene& scene, const std::vector<entt::entity>& entities)
+	{
+		std::vector<glm::vec3> corners;
+		for (entt::entity entity : entities)
+		{
+			const size_t before = corners.size();
+			ForBranch(scene, entity, [&](entt::entity part)
+			{
+				const VizEngine::Mesh* mesh = GetMesh(scene, part);
+				if (!mesh) return;
+				const Bounds& box = mesh->GetBounds();
+				const glm::mat4 world = scene.ComputeWorldMatrix(part);
+				for (int i = 0; i < 8; i++)
+				{
+					const glm::vec3 side(i & 1 ? 1.0f : -1.0f, i & 2 ? 1.0f : -1.0f, i & 4 ? 1.0f : -1.0f);
+					corners.push_back(glm::vec3(world * glm::vec4(box.Center + side * box.HalfSize, 1.0f)));
+				}
+			});
+			if (corners.size() == before)
+				corners.push_back(glm::vec3(scene.ComputeWorldMatrix(entity)[3]));
+		}
+		return corners;
+	}
 }
```

We take the corners of each part, and not those of one box around everything. A turned object would get a box that is too large, and would float.

**Update `Editor/src/Core/Gizmo.h`:**

```diff
 		enum { Select, Move, Turn, Scale, All };
 		enum { World, Own };
 		enum { Common, Each, Main };
+		enum { Box, Pivot };

 		int Tool = Move;
 		int Axes = World;
...
 		float ScaleStep = 0.1f;
 		bool OnGrid = false;      // To multiples of the step, instead of steps from the start

+		// Chapter 71e
+		bool Surfaces = false;    // The square in the middle follows what is below the mouse
+		int Touching = Box;
+		float Distance = 0.0f;    // Meters between the surface and the object
+		bool TurnToSurface = false;
+
 		float Size = 90.0f;       // Pixels
 		float Thickness = 3.0f;
 		bool ShowNumbers = true;
...
 		const std::vector<GizmoShape>& GetShapes() const { return m_Shapes; }
 		std::optional<GizmoHandle> Find(const glm::vec2& mouse) const;

-		/** From here on, the mouse moves this handle. */
-		void Begin(const GizmoHandle& handle, const glm::vec2& mouse);
+		/**
+		 * From here on, the mouse moves this handle.
+		 * @param corners Of the boxes of what is dragged, in the world. They stay outside of a surface (Chapter 71e)
+		 */
+		void Begin(const GizmoHandle& handle, const glm::vec2& mouse, std::vector<glm::vec3> corners = {});

 		/** Everything is calculated from the start, so no error adds up. */
-		void Drag(VizEngine::Scene& scene, const GizmoView& view, const glm::vec2& mouse, bool useSteps);
+		void Drag(VizEngine::Scene& scene, const GizmoView& view, const glm::vec2& mouse, bool useSteps,
+			const std::optional<Surface>& surface = {});
 		void Cancel(VizEngine::Scene& scene);  // Everything goes back
 		void End() { m_Dragged.reset(); }
 		const std::optional<GizmoHandle>& GetDragged() const { return m_Dragged; }
+
+		// Chapter 71e
+
+		/** Then Drag() needs the surface below the mouse. Without one, the last good place stays. */
+		bool NeedsSurface() const;

 		/** What the drag has done so far, such as "X 1.50 m". */
 		const std::string& GetNumbers() const { return m_Numbers; }
...
 		void DragAngle(VizEngine::Scene& scene, const Ray& ray, const glm::vec2& mouse, bool useSteps);
 		void DragFactor(VizEngine::Scene& scene, const Ray& ray, const glm::vec2& mouse, bool useSteps);

+		// Chapter 71e
+		void DragOnSurface(VizEngine::Scene& scene, const Surface& surface, bool useSteps);
+
 		std::vector<Target> m_Targets;
 		Placement m_Start;
 		Placement m_Now;
...
 		float m_LastAngle = 0.0f;
 		float m_Angle = 0.0f;                            // Added up, because it can be more than half a turn
 		std::string m_Numbers;
+
+		// Chapter 71e
+		std::vector<glm::vec3> m_Corners;    // At the start
 	};
 }
```

**Update `Editor/src/Core/Gizmo.cpp`:**

```diff
 #include <algorithm>
 #include <array>
 #include <cmath>
+#include <limits>
+#include <utility>

 namespace Editor
 {
...
 		return step > 0.0f ? std::round(value / step) * step : value;
 	}

+	// Nobody wants to read "-0.00" (Chapter 71e)
+	static std::string ToText(float meters)
+	{
+		return fmt::format("{:.2f}", std::round(100.0f * meters) / 100.0f + 0.0f);
+	}
+
 	// The same way for the parent. Along its axes, a rounded 0 stays a 0, so the other two numbers do not change
 	static glm::vec3 ToParent(const glm::mat3& toParent, const glm::vec3& way)
 	{
...
 		// Gone at 10 degrees, where one pixel is many meters. Whole at 20 degrees
 		const auto getOpacity = [](float sine) { return glm::smoothstep(0.17f, 0.34f, sine); };

-		if (isScaling)
+		if (isMoving && Options.Surfaces)
+			AddShape({ Kind::MoveView }, {}, getSquare(middle, 0.08f));  // Also with all tools (Chapter 71e)
+		else if (isScaling)
 			AddShape({ Kind::ScaleAll }, {}, getSquare(middle, 0.08f));
 		else if (isMoving)
 			AddShape({ Kind::MoveView }, {}, getSquare(middle, 0.08f));
...

 	// ----- Dragging -----

-	void Gizmo::Begin(const GizmoHandle& handle, const glm::vec2& mouse)
+	void Gizmo::Begin(const GizmoHandle& handle, const glm::vec2& mouse, std::vector<glm::vec3> corners)
 	{
 		const Ray ray = m_View.GetRay(mouse);
 		const glm::vec3 toEye = glm::normalize(m_View.Camera.GetPosition() - m_Start.Middle);
 		m_StartMouse = mouse;
 		m_Numbers.clear();
 		m_LastAngle = m_Angle = 0.0f;
+		m_Corners = std::move(corners);  // Chapter 71e
 		m_PixelsPerRadian = glm::vec2(0.0f);

 		std::optional<glm::vec3> point;
...
 		End();
 	}

-	void Gizmo::Drag(Scene& scene, const GizmoView& view, const glm::vec2& mouse, bool useSteps)
+	void Gizmo::Drag(Scene& scene, const GizmoView& view, const glm::vec2& mouse, bool useSteps, const std::optional<Surface>& surface)
 	{
 		if (!m_Dragged || (mouse == m_StartMouse && m_Numbers.empty())) return;  // A click alone changes nothing
 		m_View = view;
 		const Ray ray = view.GetRay(mouse);
+		if (NeedsSurface())  // Chapter 71e
+		{
+			if (surface)
+				DragOnSurface(scene, *surface, useSteps);
+			return;
+		}
 		switch (m_Dragged->What)
 		{
 			case Kind::MoveAxis:
...
 			if (!isFree[i]) continue;
 			if (useSteps)
 				way[i] = Round(start[i] + way[i], Options.MoveStep) - start[i];
-			m_Numbers += fmt::format("{} {:.2f}  ", "XYZ"[i], way[i]);
+			m_Numbers += fmt::format("{} {}  ", "XYZ"[i], ToText(way[i]));
 		}
 		m_Numbers.back() = 'm';

...
 			const glm::vec3 arm = glm::transpose(m_Start.OwnAxes) * (target.Place - m_Start.Middle);
 			if (Options.Middle != GizmoOptions::Each && arm != glm::vec3(0.0f))
 				value.Position += ToParent(target.ToParent, m_Start.OwnAxes * (arm * (factors - 1.0f)));
+			Write(scene, target, value);
+		}
+	}
+
+	// ----- Placing (Chapter 71e) -----
+
+	bool Gizmo::NeedsSurface() const
+	{
+		return Options.Surfaces && m_Dragged && m_Dragged->What == Kind::MoveView;
+	}
+
+	// The shortest one. Several are possible only if the directions are opposite, then around the axis that we get
+	static glm::mat3 GetTurn(const glm::vec3& from, const glm::vec3& to, const glm::vec3& spare)
+	{
+		glm::vec3 axis = glm::cross(from, to);
+		const float sine = glm::length(axis), cosine = glm::dot(from, to);
+		if (sine < 1e-5f && cosine > 0.0f) return glm::mat3(1.0f);
+		axis = sine < 1e-5f ? spare : axis / sine;
+		return glm::mat3(glm::rotate(glm::mat4(1.0f), std::atan2(sine, cosine), axis));
+	}
+
+	void Gizmo::DragOnSurface(Scene& scene, const Surface& surface, bool useSteps)
+	{
+		const glm::vec3 normal = surface.Normal;
+		glm::vec3 point = surface.Point;
+		if (useSteps)
+		{
+			// Steps along the two axes that fit the surface best. The third one follows, so the point stays on a slope
+			const glm::vec3 size = glm::abs(normal);
+			const int up = size.y >= size.x && size.y >= size.z ? 1 : size.x >= size.z ? 0 : 2;
+			const glm::vec3 start = Options.OnGrid ? glm::vec3(0.0f) : m_Start.Middle;
+			for (int i = 0; i < 3; i++)
+			{
+				if (i == up) continue;
+				point[i] = start[i] + Round(surface.Point[i] - start[i], Options.MoveStep);
+				point[up] -= normal[i] * (point[i] - surface.Point[i]) / normal[up];
+			}
+		}
+
+		// Always from the start, so the way of the mouse over other surfaces does not count
+		const glm::mat3 turn = Options.TurnToSurface ? GetTurn(m_Start.OwnAxes[1], normal, m_Start.OwnAxes[0]) : glm::mat3(1.0f);
+		float lowest = 0.0f;
+		if (Options.Touching == GizmoOptions::Box && !m_Corners.empty())
+		{
+			lowest = std::numeric_limits<float>::max();
+			for (const glm::vec3& corner : m_Corners)
+				lowest = std::min(lowest, glm::dot(normal, turn * (corner - m_Start.Middle)));
+		}
+		const glm::vec3 way = point + (Options.Distance - lowest) * normal - m_Start.Middle;
+		m_Numbers = fmt::format("X {}  Y {}  Z {} m", ToText(way.x), ToText(way.y), ToText(way.z));
+
+		for (const Target& target : m_Targets)
+		{
+			Transform value = target.Start;
+			const glm::vec3 arm = target.Place - m_Start.Middle;
+			if (Options.TurnToSurface)
+				value.Rotation = GetClosestAngles(glm::transpose(target.ParentAxes) * turn * target.Axes, target.Start.Rotation);
+			value.Position += ToParent(target.ToParent, way + (turn * arm - arm));
 			Write(scene, target, value);
 		}
 	}
...
 			.Field("Step for Turning", &GizmoOptions::TurnStep, { 1.0f, 90.0f }).Help("Degrees")
 			.Field("Step for Scaling", &GizmoOptions::ScaleStep, { 0.01f, 1.0f }).Help("0.1 is 10 percent of the size at the start")
 			.Field("Steps on a Grid", &GizmoOptions::OnGrid).Help("Move to places that are multiples of the step. Otherwise the steps count from where the drag starts")
+			.Field("On Surfaces", &GizmoOptions::Surfaces).Help("The square in the middle puts the object on what is below the mouse")
+			.Choice("Touching", &GizmoOptions::Touching, { "Box", "Pivot" }).Help("What touches the surface: the box around the object, or its place, which can be in its middle")
+			.Field("Distance", &GizmoOptions::Distance, { -10.0f, 10.0f }).Help("Meters between the surface and the object. Less than 0: inside of it")
+			.Field("Turn to the Surface", &GizmoOptions::TurnToSurface).Help("The Y axis of the object points away from the surface, such as on a slope or a wall")
 			.Field("Size", &GizmoOptions::Size, { 40.0f, 250.0f }).Help("Pixels")
 			.Field("Thickness", &GizmoOptions::Thickness, { 1.0f, 8.0f }).Help("Pixels")
 			.Field("Numbers", &GizmoOptions::ShowNumbers).Help("Next to the mouse during a drag: way, angle or size")
```

**`Gizmo` receives a surface and searches for nothing.** It knows no meshes, and its tests can invent a wall.

**`DragOnSurface()`** calculates from the start, like all drags. The corners are those of the start too. That is enough, because we only need where they are around the middle.

**`GetTurn()`** is for the option **Turn to the Surface**. It finds the shortest rotation from the Y axis of the object to the normal. If both are opposite, every axis is as short as any other, and we take the X axis of the object. Without the option, nothing touches the rotation.

**Steps are a small puzzle.** If we rounded all three numbers, an object on a slope would leave it. So we round only the two axes that lie best along the surface. The third number follows from the plane: when the point moves by $\Delta$ along x, it has to go $n_x \Delta / n_y$ down.

**`ToText()`** turns `-0.00` into `0.00`. A duck that moves along a flat pavement has a height of minus a millionth of a meter, and nobody wants to read this minus.

**With all tools at once**, the square in the middle scales (**Chapter 71d**). When surfaces are switched on, it places.

Now the panel. It has the scene, so it asks for the surface:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff

 		// Chapter 71
 		enum class Reason { None, Click, Rectangle, List, Pointed };
-		void HandleMouse(const ImVec2& corner, const ImVec2& size);
+		void HandleMouse(const VizEngine::Scene& scene, const Selection& selection, const ImVec2& corner, const ImVec2& size);
 		void DrawList(VizEngine::Scene& scene, Selection& selection);
 		void Ask(Reason reason, const VizEngine::PickArea& area, glm::ivec2 pixel);
 		bool ApplyAnswer(VizEngine::Scene& scene, Selection& selection);
...
 		glm::vec2 m_Size = glm::vec2(1.0f);
 		std::optional<GizmoHandle> m_PointedHandle;
 		bool m_WasDragging = false;  // Then letting go of the button is no click
+
+		// Chapter 71e
+		void UpdateDrag(VizEngine::Scene& scene, const Selection& selection);
 	};
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 #include "Commands.h"
 #include "Core/IconImage.h"
 #include "Core/SceneStatistics.h"
+#include "Core/Surfaces.h"
 #include "HierarchyPanel.h"
 #include "Icons.h"

...
 		m_Camera.Update(ReadInput(scene, selection), Engine::Get().GetClock().GetUnscaledDelta());

 		// Before the picture, or the object would be one frame behind its handles (Chapter 71d)
-		if (!m_IsVisible)
-			Handles.End();
-		else if (Handles.GetDragged() && (ImGui::IsKeyPressed(ImGuiKey_Escape) || ImGui::IsMouseClicked(ImGuiMouseButton_Right)))
-			Handles.Cancel(scene);
-		else
-			Handles.Drag(scene, GetGizmoView(), ToGlm(ImGui::GetMousePos()), Handles.Options.Steps != ImGui::GetIO().KeyCtrl);
+		UpdateDrag(scene, selection);

 		// Without a camera, the engine draws no picture for this view (Chapter 67)
 		if (m_IsVisible)
...
 				input.Pivot = box->Center;
 		}
 		return input;
+	}
+
+	// ----- Dragging (Chapter 71e) -----
+
+	static bool IsCancelled()
+	{
+		return ImGui::IsKeyPressed(ImGuiKey_Escape) || ImGui::IsMouseClicked(ImGuiMouseButton_Right);
+	}
+
+	void ViewportPanel::UpdateDrag(VizEngine::Scene& scene, const Selection& selection)
+	{
+		if (!m_IsVisible)
+			Handles.End();
+		if (!Handles.GetDragged()) return;
+		if (IsCancelled())
+			return Handles.Cancel(scene);
+		const GizmoView view = GetGizmoView();
+		const glm::vec2 mouse = ToGlm(ImGui::GetMousePos());
+		std::optional<Surface> surface;
+		if (Handles.NeedsSurface())
+			surface = SurfaceFinder(scene, selection.GetOutermost(scene), m_View->Hidden).Find(view.GetRay(mouse));
+		Handles.Drag(scene, view, mouse, Handles.Options.Steps != ImGui::GetIO().KeyCtrl, surface);
 	}

 	// ----- Helpers (Chapter 71b) -----
...
 		return false;
 	}

-	void ViewportPanel::HandleMouse(const ImVec2& corner, const ImVec2& size)
+	void ViewportPanel::HandleMouse(const VizEngine::Scene& scene, const Selection& selection, const ImVec2& corner, const ImVec2& size)
 	{
 		// ImGui counts from the top, OpenGL from the bottom. And the picture can have fewer pixels than the panel
 		const auto toPixel = [&](ImVec2 point)
...
 		if (ImGui::IsItemActivated())
 		{
 			if (m_PointedHandle)
-				Handles.Begin(*m_PointedHandle, ToGlm(io.MousePos));
+				Handles.Begin(*m_PointedHandle, ToGlm(io.MousePos), GetCorners(scene, selection.GetOutermost(scene)));
 			m_WasDragging = Handles.GetDragged().has_value();
 		}

...
 				m_Corner = ToGlm(corner);
 				m_Size = ToGlm(size);
 				Handles.Update(scene, selection, m_View->Hidden, GetGizmoView());  // Chapter 71d
-				HandleMouse(corner, size);  // Chapter 71
+				HandleMouse(scene, selection, corner, size);  // Chapter 71
 				DrawHandles(theme);
 				DrawIsolation(corner, size, visibility);
 			}
```

**`UpdateDrag()`** takes the lines that were in `Update()`, because there will be more of them.

**The list of meshes is new in each frame.** This sounds like waste, but it takes a tenth of a millisecond for the street, and no pointer can be old.

The switch is a command with an icon, so it is in the menu and in the toolbar:

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* Select = "\xEF\x89\x85";      // f245 arrow-pointer
 	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
 	inline constexpr const char* Sun = "\xEF\x86\x85";         // f185 sun
+	inline constexpr const char* Surface = "\xEF\x97\xBD";     // f5fd layer-group
 	inline constexpr const char* Target = "\xEF\x81\x9B";      // f05b crosshairs
 	inline constexpr const char* Turn = "\xEF\x8B\xB1";        // f2f1 rotate
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		addChoice("Middle", "C", options.Middle, { { Icons::Common, "Common" }, { Icons::Component, "Each" }, { Icons::Circle, "Main" } });
 		m_Commands.push_back({ "Tool", "Steps", "", [&options] { options.Steps = !options.Steps; }, [&options] { return options.Steps; } });
 		m_Commands.back().Icon = [] { return Icons::Magnet; };
+
+		// Chapter 71e
+		m_Commands.push_back({ "Tool", "On Surfaces", "V", [&options] { options.Surfaces = !options.Surfaces; }, [&options] { return options.Surfaces; } });
+		m_Commands.back().Icon = [] { return Icons::Surface; };
 	}

 	// Chapter 67c
```

Build and start the editor. Press **V**, and drag the white square in the middle of the duck over the street. It climbs over the sidewalk, up the box, and along the walls.

Here is a ramp, first without **Turn to the Surface**, then with it:

![A duck stands upright on a white ramp. Only the edge of its box touches the ramp](../images/71e-upright.png)

![The same duck leans with the ramp, and its feet are flat on it](../images/71e-turned.png)

---

## Step 4: Falling

A mouse is not always needed. If an object is somewhere above its place, "down" is enough:

**Update `Editor/src/Core/Surfaces.h`:**

```diff
 #include <VizEngine/Core/Triangles.h>

 #include <optional>
+#include <string>
 #include <vector>

 namespace Editor
...

 	/** The corners of the boxes of all meshes in these branches, in the world. An entity without a mesh is one point. */
 	std::vector<glm::vec3> GetCorners(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
+
+	/** How far these corners have to move along Y until they stand. Empty if there is nothing below them. */
+	std::optional<float> GetFall(const SurfaceFinder& finder, const std::vector<glm::vec3>& corners);
+
+	/** Each one falls by itself, the lowest first. Returns the names of those with nothing below them. */
+	std::vector<std::string> DropEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, const entt::sparse_set& hidden);
 }
```

**Update `Editor/src/Core/Surfaces.cpp`:**

```diff
 		return best;
 	}

-	// ----- Corners -----
+	// ----- Falling -----

 	std::vector<glm::vec3> GetCorners(const Scene& scene, const std::vector<entt::entity>& entities)
 	{
...
 		}
 		return corners;
 	}
+
+	std::optional<float> GetFall(const SurfaceFinder& finder, const std::vector<glm::vec3>& corners)
+	{
+		if (corners.empty()) return {};
+		glm::vec3 low = corners[0], high = corners[0];
+		for (const glm::vec3& corner : corners)
+		{
+			low = glm::min(low, corner);
+			high = glm::max(high, corner);
+		}
+
+		// From the middle of its height, so an object that is sunk up to half comes up again.
+		// Many rays, because one in the middle could fall through a gap
+		std::optional<float> floor;
+		constexpr int count = 5;
+		for (int x = 0; x < count; x++)
+		{
+			for (int z = 0; z < count; z++)
+			{
+				// Not exactly at the edge, or a box beside a wall would stand on top of the wall
+				const glm::vec2 part = 0.5f + 0.98f * (glm::vec2(x, z) / (count - 1.0f) - 0.5f);
+				const glm::vec3 start(glm::mix(low.x, high.x, part.x), 0.5f * (low.y + high.y) + 0.001f, glm::mix(low.z, high.z, part.y));
+				const auto surface = finder.Find({ start, { 0.0f, -1.0f, 0.0f } });
+				if (surface && (!floor || surface->Point.y > *floor))
+					floor = surface->Point.y;
+			}
+		}
+		if (!floor) return {};
+		return *floor - low.y;
+	}
+
+	std::vector<std::string> DropEntities(Scene& scene, const std::vector<entt::entity>& entities, const entt::sparse_set& hidden)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		std::vector<std::pair<float, entt::entity>> order;  // A box on another one falls after it
+		for (entt::entity entity : entities)
+		{
+			if (!registry.all_of<VizEngine::Transform>(entity) || hidden.contains(entity)) continue;
+			float low = std::numeric_limits<float>::max();
+			for (const glm::vec3& corner : GetCorners(scene, { entity }))
+				low = std::min(low, corner.y);
+			order.push_back({ low, entity });
+		}
+		std::sort(order.begin(), order.end());
+
+		std::vector<std::string> left;
+		for (const auto& [low, entity] : order)
+		{
+			const auto fall = GetFall(SurfaceFinder(scene, { entity }, hidden), GetCorners(scene, { entity }));
+			if (!fall)
+			{
+				const auto* name = registry.try_get<VizEngine::Name>(entity);
+				left.push_back(name ? name->Value : "Entity");
+				continue;
+			}
+			if (std::abs(*fall) < 1e-5f) continue;  // It stands already
+			const entt::entity parent = scene.GetParent(entity);
+			const glm::mat3 toWorld = parent != entt::null ? glm::mat3(scene.ComputeWorldMatrix(parent)) : glm::mat3(1.0f);
+			if (std::abs(glm::determinant(toWorld)) < 1e-20f) continue;
+			registry.get<VizEngine::Transform>(entity).Position += glm::inverse(toWorld) * glm::vec3(0.0f, *fall, 0.0f);
+		}
+		return left;
+	}
 }
```

**25 rays go down**, spread over the area of the box, and the highest hit counts. A single ray in the middle would fall through the gap between two boxes. Rays only at the corners would miss a stone in the middle.

**They start in the middle of the height**, not at the lower side. Often an object is not above the ground but a little in it, and then it has to come up.

**The lowest object falls first.** If you select a box and the duck on it, the box falls, and then the duck falls on the box.

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* Component = "\xEF\x84\xAE";   // f12e puzzle-piece
 	inline constexpr const char* Cube = "\xEF\x86\xB2";        // f1b2 cube
 	inline constexpr const char* Cubes = "\xEF\x86\xB3";       // f1b3 cubes
+	inline constexpr const char* Drop = "\xEE\x92\xB8";        // e4b8 arrows-down-to-line
 	inline constexpr const char* Eye = "\xEF\x81\xAE";         // f06e eye
 	inline constexpr const char* EyeOff = "\xEF\x81\xB0";      // f070 eye-slash
 	inline constexpr const char* Globe = "\xEF\x82\xAC";       // f0ac globe
```

**Update `Editor/src/EditorApp.h`:**

```diff
 	private:
 		void AddCommands();
 		void AddTools();  // Chapter 71d
+		void DropSelection();  // Chapter 71e
 		void LoadPreferences();
 		void ApplyRendering();
 		void UpdateIdle();
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 // Editor/src/EditorApp.cpp

 #include "EditorApp.h"
+#include "Core/Surfaces.h"
 #include "Icons.h"

 #include <VizEngine/Core/Input.h>
...
 		// Chapter 71e
 		m_Commands.push_back({ "Tool", "On Surfaces", "V", [&options] { options.Surfaces = !options.Surfaces; }, [&options] { return options.Surfaces; } });
 		m_Commands.back().Icon = [] { return Icons::Surface; };
+		m_Commands.push_back({ "Tool", "Drop", "End", [this] { DropSelection(); }, {}, [this] { return m_Selection.GetCount() > 0; } });
+		m_Commands.back().Icon = [] { return Icons::Drop; };
+	}
+
+	// Chapter 71e
+	void EditorApp::DropSelection()
+	{
+		VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
+		std::string names;
+		for (const std::string& name : DropEntities(scene, m_Selection.GetOutermost(scene), m_Visibility.GetEntities(Mark::Hidden)))
+			names += "\n" + name;
+		if (!names.empty())
+			m_SceneFiles.ShowMessage("There is nothing below:" + names);
 	}

 	// Chapter 67c
```

**An object with nothing below it stays**, and a message says so. It would be easy to put it at height 0, but there may be a hole on purpose.

![Three ducks hang in the air around a utility box, one of them above it](../images/71e-air.png)

![After the key End, two ducks stand on the pavement and one on the box](../images/71e-dropped.png)

---

## Step 5: Copies While You Drag

A row of lamps is one lamp and a few copies. With Ctrl+D (**Chapter 69b**), the copy is in the same place as the original, and you have to pull it out. With Shift, both become one movement:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 #include "Core/EditorCamera.h"
 #include "Core/Gizmo.h"
 #include "Core/Picking.h"
+#include "Core/SceneEditing.h"
 #include "Core/Theme.h"
 #include "Core/ViewportIcons.h"
 #include "Core/Visibility.h"
...
 #include <VizEngine/Core/Scene.h>
 #include <VizEngine/Renderer/RenderView.h>

+#include <functional>
 #include <map>
 #include <optional>
 #include <set>
...

 		static constexpr const char* Name = "Viewport";

-		void Create();
+		/**
+		 * @param editing For copies while dragging (Chapter 71e)
+		 * @param showFault Tells the user why something is impossible
+		 */
+		void Create(const EditingOptions& editing, std::function<void(const std::string&)> showFault);
 		void OnSceneLoaded(VizEngine::Scene& scene, const std::string& path);

 		/**
...
 		bool m_WasDragging = false;  // Then letting go of the button is no click

 		// Chapter 71e
+		bool UpdateCopy(VizEngine::Scene& scene, Selection& selection);
 		void UpdateDrag(VizEngine::Scene& scene, const Selection& selection);
+		const EditingOptions* m_Editing = nullptr;
+		std::function<void(const std::string&)> m_ShowFault;
+		bool m_WantsCopy = false;                   // Shift was down, and the mouse has not moved yet
+		std::vector<VizEngine::UUID> m_Originals;   // What was selected before the copies
 	};
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		return { point.x, point.y };
 	}

-	void ViewportPanel::Create()
-	{
+	void ViewportPanel::Create(const EditingOptions& editing, std::function<void(const std::string&)> showFault)
+	{
+		m_Editing = &editing;  // Chapter 71e
+		m_ShowFault = std::move(showFault);
 		m_View = &Engine::Get().AddView(Name, 0, 0);  // Draw() knows the size
 	}

...
 	bool ViewportPanel::Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme)
 	{
 		// Chapter 71
-		const bool isChanged = std::exchange(m_WasListUsed, false) | ApplyAnswer(scene, selection);
+		const bool isChanged = std::exchange(m_WasListUsed, false) | ApplyAnswer(scene, selection) | UpdateCopy(scene, selection);
 		if (isChanged)
 			selection.Update(scene);
 		m_View->Selected = selection.GetEntities(scene);
...
 		if (!Handles.GetDragged()) return;
 		if (IsCancelled())
 			return Handles.Cancel(scene);
+		if (m_WantsCopy) return;  // Or the original would move
+
 		const GizmoView view = GetGizmoView();
 		const glm::vec2 mouse = ToGlm(ImGui::GetMousePos());
 		std::optional<Surface> surface;
 		if (Handles.NeedsSurface())
 			surface = SurfaceFinder(scene, selection.GetOutermost(scene), m_View->Hidden).Find(view.GetRay(mouse));
 		Handles.Drag(scene, view, mouse, Handles.Options.Steps != ImGui::GetIO().KeyCtrl, surface);
+	}
+
+	// Copies stand where the originals are, so the same drag goes on with them. Returns true after the drag, because the
+	// hierarchy takes the keyboard when it shows the selection, and ImGui would let go of the handle
+	bool ViewportPanel::UpdateCopy(VizEngine::Scene& scene, Selection& selection)
+	{
+		const auto select = [&](const std::vector<VizEngine::UUID>& ids)
+		{
+			selection.Clear();
+			for (const VizEngine::UUID& id : ids)
+				selection.Add(id);
+			selection.Update(scene);
+		};
+		if (!Handles.GetDragged())
+		{
+			m_WantsCopy = false;
+			return !std::exchange(m_Originals, {}).empty();
+		}
+		if (IsCancelled())
+		{
+			if (m_Originals.empty()) return false;
+			DeleteEntities(scene, selection.GetOutermost(scene));
+			Handles.End();
+			select(std::exchange(m_Originals, {}));
+			return true;
+		}
+
+		// Not after a click that has moved nothing. Nobody would see that there are two now
+		if (!m_WantsCopy || !ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f))
+			return false;
+		m_WantsCopy = false;
+		const GizmoHandle handle = *Handles.GetDragged();
+		Handles.End();
+		const std::vector<entt::entity> entities = selection.GetOutermost(scene);
+		const entt::entity main = selection.GetMain();
+		const EditResult result = DuplicateEntities(scene, entities, *m_Editing);
+		if (!result.Fault.empty())
+		{
+			m_ShowFault(result.Fault);
+			return false;
+		}
+
+		// The copy of the main entity becomes the main one. The last one counts
+		std::vector<VizEngine::UUID> copies;
+		for (entt::entity copy : result.Entities)
+			copies.push_back(scene.GetID(copy));
+		const auto place = std::find(entities.begin(), entities.end(), main) - entities.begin();
+		if (place < static_cast<std::ptrdiff_t>(copies.size()))
+			std::swap(copies[place], copies.back());
+		m_Originals.clear();
+		for (entt::entity entity : selection.GetEntities(scene))
+		{
+			if (entity != main)
+				m_Originals.push_back(scene.GetID(entity));
+		}
+		m_Originals.push_back(scene.GetID(main));
+
+		select(copies);
+		Handles.Update(scene, selection, m_View->Hidden, GetGizmoView());
+		Handles.Begin(handle, ToGlm(ImGui::GetIO().MouseClickedPos[ImGuiMouseButton_Left]), GetCorners(scene, selection.GetOutermost(scene)));
+		return false;
 	}

 	// ----- Helpers (Chapter 71b) -----
...
 		m_List.clear();
 		m_Pointed = entt::null;
 		Handles.End();  // Chapter 71d
+		m_Originals.clear();  // Chapter 71e
 	}

 	void ViewportPanel::Ask(Reason reason, const VizEngine::PickArea& area, glm::ivec2 pixel)
...
 			if (m_PointedHandle)
 				Handles.Begin(*m_PointedHandle, ToGlm(io.MousePos), GetCorners(scene, selection.GetOutermost(scene)));
 			m_WasDragging = Handles.GetDragged().has_value();
+			m_WantsCopy = m_WasDragging && io.KeyShift;  // Chapter 71e
 		}

 		const ImVec2 start = io.MouseClickedPos[ImGuiMouseButton_Left];
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 			m_Viewport.AddHelpers(scene, m_Visibility, m_Appearance.GetTheme());  // Chapter 71b
 		}, VizEngine::RunWhenStopped);

-		m_Viewport.Create();
+		m_Viewport.Create(m_Entities.Options, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); });
 		m_Appearance.LoadFonts();
 		AddCommands();
 		LoadPreferences();
```

**`Gizmo` knows nothing about copies.** They stand exactly where the originals stand. So we make them, select them, and begin the same drag again at the place where the button went down.

**We wait for 4 pixels.** A click with Shift that moves nothing must not leave a copy, because it would be invisible inside of the original.

**Escape** deletes the copies and selects the originals again. The history compares the scene before and after (**Chapter 70e**), finds no difference, and has no new step. If you let go, the copy and its way are one step.

**`UpdateCopy()` returns true only when the drag is over.** The editor then shows the selection in the hierarchy (**Chapter 71**). The hierarchy takes the keyboard for that, and ImGui knows only one active widget: the button of the picture would be let go, and the drag would end after one frame.

![A row of utility boxes. The one on the right is held by its blue arrow, and a label says how far it is from the one it was copied from](../images/71e-copy.png)

---

## Step 6: Typed Numbers

"The next lamp is 2.35 meters away." With the mouse, you would hunt this number for a while. So while you hold a handle, you can type:

**Update `Editor/src/Core/Gizmo.h`:**

```diff
 #include <VizEngine/Core/Scene.h>
 #include <VizEngine/Core/Transform.h>

+#include <array>
 #include <optional>
 #include <string>
 #include <vector>
...

 		/** Then Drag() needs the surface below the mouse. Without one, the last good place stays. */
 		bool NeedsSurface() const;
+
+		/** A digit, a dot, + - * / or a bracket. From then on, the text counts and not the mouse (Chapter 70). */
+		void Type(char letter);
+		void EraseLetter();  // After the last one, the mouse counts again
+		void TypeNextAxis();
+		bool IsTyping() const;

 		/** What the drag has done so far, such as "X 1.50 m". */
 		const std::string& GetNumbers() const { return m_Numbers; }
...

 		// Chapter 71e
 		void DragOnSurface(VizEngine::Scene& scene, const Surface& surface, bool useSteps);
+		std::array<bool, 3> GetFreeAxes() const;
+		void ReadTyped();
+		std::string GetTypedText(int axis) const;

 		std::vector<Target> m_Targets;
 		Placement m_Start;
...
 		glm::vec2 m_PixelsPerRadian = glm::vec2(0.0f);   // Only of a ring that we see from the side
 		float m_LastAngle = 0.0f;
 		float m_Angle = 0.0f;                            // Added up, because it can be more than half a turn
+		float m_ShownAngle = 0.0f;                       // After steps or typing (Chapter 71e)
 		std::string m_Numbers;

 		// Chapter 71e
+		struct TypedNumber
+		{
+			std::string Text;
+			float Value = 0.0f;  // Of the last text that made sense
+		};
+		std::array<TypedNumber, 3> m_Typed;  // x, y and z of a way. An angle and a factor are the first one
+		int m_TypedAxis = 0;
 		std::vector<glm::vec3> m_Corners;    // At the start
 	};
 }
```

**Update `Editor/src/Core/Gizmo.cpp`:**

```diff
 // Editor/src/Core/Gizmo.cpp

 #include "Gizmo.h"
+#include "Calculation.h"

 #include <VizEngine/Core/FieldFile.h>

...
 		const glm::vec3 toEye = glm::normalize(m_View.Camera.GetPosition() - m_Start.Middle);
 		m_StartMouse = mouse;
 		m_Numbers.clear();
-		m_LastAngle = m_Angle = 0.0f;
-		m_Corners = std::move(corners);  // Chapter 71e
+		m_LastAngle = m_Angle = m_ShownAngle = 0.0f;
+		m_Typed = {};  // Chapter 71e
+		m_Corners = std::move(corners);
 		m_PixelsPerRadian = glm::vec2(0.0f);

 		std::optional<glm::vec3> point;
...
 		if (!point) return;
 		m_StartPoint = *point;
 		m_Dragged = handle;
+		const std::array<bool, 3> isFree = GetFreeAxes();
+		m_TypedAxis = static_cast<int>(std::find(isFree.begin(), isFree.end(), true) - isFree.begin());  // Chapter 71e
 	}

 	void Gizmo::Write(Scene& scene, const Target& target, const Transform& value) const
...

 	void Gizmo::Drag(Scene& scene, const GizmoView& view, const glm::vec2& mouse, bool useSteps, const std::optional<Surface>& surface)
 	{
-		if (!m_Dragged || (mouse == m_StartMouse && m_Numbers.empty())) return;  // A click alone changes nothing
+		if (!m_Dragged || (mouse == m_StartMouse && m_Numbers.empty() && !IsTyping())) return;  // A click alone changes nothing
 		m_View = view;
 		const Ray ray = view.GetRay(mouse);
 		if (NeedsSurface())  // Chapter 71e
...
 		// Along each axis of the handles. If the ray does not meet them, the last good place stays
 		const glm::mat3 toAxes = glm::transpose(m_Start.Axes);
 		const int axis = m_Dragged->Axis;
-		std::array<bool, 3> isFree = { true, true, true };
+		const std::array<bool, 3> isFree = GetFreeAxes();
 		glm::vec3 way(0.0f);
-		if (m_Dragged->What == Kind::MoveAxis)
-		{
-			isFree = { axis == 0, axis == 1, axis == 2 };
+		if (IsTyping())  // Chapter 71e
+		{
+			for (int i = 0; i < 3; i++)
+				way[i] = m_Typed[i].Value;
+		}
+		else if (m_Dragged->What == Kind::MoveAxis)
+		{
 			const auto place = MeetLine(ray, m_Start.Middle, m_Start.Axes[axis]);
 			if (!place) return;
 			way[axis] = *place - glm::dot(m_StartPoint - m_Start.Middle, m_Start.Axes[axis]);
...
 			if (!place) return;
 			way = toAxes * (*place - m_StartPoint);
 			if (m_Dragged->What == Kind::MovePlane)
-			{
-				isFree[axis] = false;
 				way[axis] = 0.0f;
-			}
 		}

 		const glm::vec3 start = Options.OnGrid ? toAxes * m_Start.Middle : glm::vec3(0.0f);
...
 		for (int i = 0; i < 3; i++)
 		{
 			if (!isFree[i]) continue;
-			if (useSteps)
+			if (useSteps && !IsTyping())
 				way[i] = Round(start[i] + way[i], Options.MoveStep) - start[i];
-			m_Numbers += fmt::format("{} {}  ", "XYZ"[i], ToText(way[i]));
+			m_Numbers += fmt::format("{} {}  ", "XYZ"[i], IsTyping() ? GetTypedText(i) : ToText(way[i]));
 		}
 		m_Numbers.back() = 'm';

...
 		else
 		{
 			const auto place = MeetPlane(ray, m_Start.Middle, m_Normal);
-			if (!place) return;
-			const glm::vec3 from = m_StartPoint - m_Start.Middle, to = *place - m_Start.Middle;
-			const float angle = std::atan2(glm::dot(m_Normal, glm::cross(from, to)), glm::dot(from, to));
+			if (!place && !IsTyping()) return;
+			const glm::vec3 from = m_StartPoint - m_Start.Middle, to = place ? *place - m_Start.Middle : from;
+			const float angle = place ? std::atan2(glm::dot(m_Normal, glm::cross(from, to)), glm::dot(from, to)) : m_LastAngle;
 			m_Angle += std::remainder(angle - m_LastAngle, glm::two_pi<float>());  // From 179 to -179 degrees are only 2
 			m_LastAngle = angle;
 		}
-		const float angle = useSteps ? Round(m_Angle, glm::radians(Options.TurnStep)) : m_Angle;
-		m_Numbers = fmt::format("{:.1f}\xC2\xB0", glm::degrees(angle));
+		// Chapter 71e: a typed number is exact, without steps
+		const float angle = IsTyping() ? glm::radians(m_Typed[0].Value) : useSteps ? Round(m_Angle, glm::radians(Options.TurnStep)) : m_Angle;
+		m_ShownAngle = angle;
+		m_Numbers = (IsTyping() ? GetTypedText(0) : fmt::format("{:.1f}", glm::degrees(angle))) + "\xC2\xB0";

 		const bool isEach = Options.Middle == GizmoOptions::Each;
 		const bool isOwn = isEach && Options.Axes == GizmoOptions::Own && m_Dragged->What == Kind::TurnAxis;
...
 		const int axis = m_Dragged->Axis;
 		const bool isAll = m_Dragged->What == Kind::ScaleAll;
 		float factor = 1.0f;
-		if (isAll)
+		if (IsTyping())
+			factor = m_Typed[0].Value > 0.0f ? m_Typed[0].Value : 1.0f;  // Chapter 71e. 0 is the beginning of 0.5
+		else if (isAll)
 			factor += (mouse.x - m_StartMouse.x - (mouse.y - m_StartMouse.y)) / Options.Size;  // To the right or up
 		else
 		{
...
 			factor = *place / std::max(glm::dot(m_StartPoint - m_Start.Middle, m_Start.OwnAxes[axis]), 0.1f * m_Start.Size);
 		}
 		// At 0, the object is flat, and nothing brings it back
-		factor = useSteps ? std::max(Round(factor, Options.ScaleStep), Options.ScaleStep) : std::max(factor, 0.001f);
-		m_Numbers = fmt::format("{:.0f} %", 100.0f * factor);
+		factor = useSteps && !IsTyping() ? std::max(Round(factor, Options.ScaleStep), Options.ScaleStep) : std::max(factor, 0.001f);
+		m_Numbers = (IsTyping() ? GetTypedText(0) + " = " : "") + fmt::format("{:.0f} %", 100.0f * factor);

 		glm::vec3 factors(factor);
 		for (int i = 0; i < 3 && !isAll; i++)
...

 	bool Gizmo::NeedsSurface() const
 	{
-		return Options.Surfaces && m_Dragged && m_Dragged->What == Kind::MoveView;
+		return Options.Surfaces && m_Dragged && m_Dragged->What == Kind::MoveView && !IsTyping();
 	}

 	// The shortest one. Several are possible only if the directions are opposite, then around the axis that we get
...
 		}
 	}

+	std::array<bool, 3> Gizmo::GetFreeAxes() const
+	{
+		std::array<bool, 3> isFree = { true, false, false };  // An angle or a factor
+		for (int i = 0; i < 3 && m_Dragged; i++)
+		{
+			switch (m_Dragged->What)
+			{
+				case Kind::MoveAxis: isFree[i] = i == m_Dragged->Axis; break;
+				case Kind::MovePlane: isFree[i] = i != m_Dragged->Axis; break;
+				case Kind::MoveView: isFree[i] = true; break;
+				default: break;
+			}
+		}
+		return isFree;
+	}
+
+	void Gizmo::Type(char letter)
+	{
+		if (!m_Dragged || std::string("0123456789.+-*/()").find(letter) == std::string::npos) return;
+		m_Typed[m_TypedAxis].Text += letter;
+		ReadTyped();
+	}
+
+	void Gizmo::EraseLetter()
+	{
+		if (std::string& text = m_Typed[m_TypedAxis].Text; !text.empty())
+			text.pop_back();
+		ReadTyped();
+	}
+
+	void Gizmo::TypeNextAxis()
+	{
+		const std::array<bool, 3> isFree = GetFreeAxes();
+		do
+			m_TypedAxis = (m_TypedAxis + 1) % 3;
+		while (!isFree[m_TypedAxis]);
+	}
+
+	bool Gizmo::IsTyping() const
+	{
+		return std::any_of(m_Typed.begin(), m_Typed.end(), [](const TypedNumber& number) { return !number.Text.empty(); });
+	}
+
+	void Gizmo::ReadTyped()
+	{
+		TypedNumber& number = m_Typed[m_TypedAxis];
+		if (number.Text.empty())
+			number.Value = 0.0f;
+		else if (const auto result = ReadCalculation(number.Text))
+			number.Value = static_cast<float>(result->Number);  // "3*" makes no sense yet. Then the 3 stays
+	}
+
+	std::string Gizmo::GetTypedText(int axis) const
+	{
+		const TypedNumber& number = m_Typed[axis];
+		return axis == m_TypedAxis ? number.Text + "|" : ToText(number.Value);
+	}
+
 	std::vector<glm::vec2> Gizmo::GetTrace() const
 	{
 		if (!m_Dragged) return {};
...
 			case Kind::TurnView:
 			{
 				const glm::vec3 arm = m_Start.Size * glm::normalize(m_StartPoint - m_Start.Middle);
-				const glm::mat3 turn(glm::rotate(glm::mat4(1.0f), m_Angle, m_Normal));
+				const glm::mat3 turn(glm::rotate(glm::mat4(1.0f), m_ShownAngle, m_Normal));
 				points = { m_Start.Middle + arm, m_Start.Middle, m_Start.Middle + turn * arm };
 				break;
 			}
```

**One text for each axis.** An arrow uses one of them, a square two, and the small square in the middle all three. **Tab** goes to the next one that is free. An angle and a factor have only one.

**The text is read by `ReadCalculation()`**, which we have since **Chapter 70**. So `3*0.25` works. After `3*`, the text makes no sense, and the object waits at 3.

**A factor of 0** is ignored. Everybody who types `0.5` begins with a 0.

**The mouse still counts while you type an angle**, but nobody sees it. If you erase the text, the object goes to where the mouse is now, with all the turns in between.

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		// Chapter 71e
 		bool UpdateCopy(VizEngine::Scene& scene, Selection& selection);
 		void UpdateDrag(VizEngine::Scene& scene, const Selection& selection);
+		void ReadTyping();
 		const EditingOptions* m_Editing = nullptr;
 		std::function<void(const std::string&)> m_ShowFault;
 		bool m_WantsCopy = false;                   // Shift was down, and the mouse has not moved yet
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 			return Handles.Cancel(scene);
 		if (m_WantsCopy) return;  // Or the original would move

+		ReadTyping();
 		const GizmoView view = GetGizmoView();
 		const glm::vec2 mouse = ToGlm(ImGui::GetMousePos());
 		std::optional<Surface> surface;
 		if (Handles.NeedsSurface())
 			surface = SurfaceFinder(scene, selection.GetOutermost(scene), m_View->Hidden).Find(view.GetRay(mouse));
 		Handles.Drag(scene, view, mouse, Handles.Options.Steps != ImGui::GetIO().KeyCtrl, surface);
+		if (ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false))
+			Handles.End();  // Whatever the mouse does until the button is up
+	}
+
+	void ViewportPanel::ReadTyping()
+	{
+		for (const ImWchar letter : ImGui::GetIO().InputQueueCharacters)
+		{
+			if (letter < 128)
+				Handles.Type(static_cast<char>(letter));
+		}
+		if (ImGui::IsKeyPressed(ImGuiKey_Backspace))
+			Handles.EraseLetter();
+		if (ImGui::IsKeyPressed(ImGuiKey_Tab, false))
+			Handles.TypeNextAxis();
 	}

 	// Copies stand where the originals are, so the same drag goes on with them. Returns true after the drag, because the
...
 		}

 		// Not after a click that has moved nothing. Nobody would see that there are two now
-		if (!m_WantsCopy || !ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f))
+		if (!m_WantsCopy || (!ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f) && ImGui::GetIO().InputQueueCharacters.empty()))
 			return false;
 		m_WantsCopy = false;
 		const GizmoHandle handle = *Handles.GetDragged();
...
 				Handles.Begin(*m_PointedHandle, ToGlm(io.MousePos), GetCorners(scene, selection.GetOutermost(scene)));
 			m_WasDragging = Handles.GetDragged().has_value();
 			m_WantsCopy = m_WasDragging && io.KeyShift;  // Chapter 71e
+		}
+		if (Handles.GetDragged())
+		{
+			// They belong to the number that somebody types, not to the way through the panels (Chapter 71e)
+			for (const ImGuiKey key : { ImGuiKey_Tab, ImGuiKey_Enter, ImGuiKey_KeypadEnter })
+				ImGui::SetKeyOwner(key, ImGui::GetItemID());
 		}

 		const ImVec2 start = io.MouseClickedPos[ImGuiMouseButton_Left];
```

**`InputQueueCharacters`** has the letters of this frame, as the keyboard layout of the user makes them.

**`SetKeyOwner()`** says that Tab and Enter belong to the button of the picture. Otherwise, Tab would also go to the next field of the inspector, because the editor lets the keyboard walk through its panels (**Chapter 69**).

**All other keys** are no problem. During a drag, no command runs (**Chapter 71d**).

![The utility box during a drag. The label next to the mouse says Z 2.35 with a cursor behind it, and a thin line leads to where the box was](../images/71e-typed.png)

---

## Step 7: Tests

A test has no window, and without a window there is no `Mesh`. But `Triangles` has no OpenGL in it, and a square is made of two of them. For the handles, the tests invent the surface:

**Update `Tests/CMakeLists.txt`:**

```diff
     src/VisibilityTests.cpp
     src/StatisticsTests.cpp
     src/GizmoTests.cpp
+    src/PlacingTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/PlacingTests.cpp`:**

```cpp
// Tests/src/PlacingTests.cpp
// Chapter 71e: Placing — rays that meet triangles, objects that stand on them, and typed numbers.

#include <doctest.h>

#include <Core/Surfaces.h>

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Mesh.h>

#include <gtc/constants.hpp>
#include <gtc/matrix_transform.hpp>

#include <algorithm>
#include <cmath>
#include <deque>

using namespace VizEngine;
using namespace Editor;
using Kind = GizmoHandle::Kind;

static bool IsNear(const glm::vec3& a, const glm::vec3& b, float reach = 0.001f)
{
	return glm::all(glm::lessThan(glm::abs(a - b), glm::vec3(reach)));
}

// A square of 2 m around the origin, in the plane of x and z
static Triangles MakeSquare()
{
	return { { { -1, 0, -1 }, { 1, 0, -1 }, { 1, 0, 1 }, { -1, 0, 1 } }, { 0, 1, 2, 0, 2, 3 } };
}

static std::vector<glm::vec3> MakeCorners(const glm::vec3& center, const glm::vec3& half)
{
	std::vector<glm::vec3> corners;
	for (int i = 0; i < 8; i++)
		corners.push_back(center + half * glm::vec3(i & 1 ? 1.0f : -1.0f, i & 2 ? 1.0f : -1.0f, i & 4 ? 1.0f : -1.0f));
	return corners;
}

// ----- Triangles -----

TEST_CASE("A ray meets a triangle from both sides, but not behind itself")
{
	const Triangles square = MakeSquare();
	const auto above = square.Meet({ 0.5f, 3.0f, 0.2f }, { 0.0f, -1.0f, 0.0f });
	REQUIRE(above);
	CHECK(above->Distance == doctest::Approx(3.0f));
	CHECK(std::abs(above->Normal.y) == doctest::Approx(1.0f));
	CHECK(square.Meet({ 0.5f, -3.0f, 0.2f }, { 0.0f, 1.0f, 0.0f }));
	CHECK(square.Meet({ 0.5f, 3.0f, 0.2f }, { 0.0f, -2.0f, 0.0f })->Distance == doctest::Approx(1.5f));  // In lengths of the direction
	CHECK_FALSE(square.Meet({ 0.5f, 3.0f, 0.2f }, { 0.0f, 1.0f, 0.0f }));
	CHECK_FALSE(square.Meet({ 1.5f, 3.0f, 0.2f }, { 0.0f, -1.0f, 0.0f }));
	CHECK_FALSE(square.Meet({ 0.0f, 3.0f, 0.0f }, { 1.0f, 0.0f, 0.0f }));
}

TEST_CASE("Triangles with a wrong index are left out")
{
	const auto at = [](float x, float z) { return Vertex(glm::vec3(x, 0.0f, z), glm::vec3(0.0f), glm::vec4(1.0f), glm::vec2(0.0f)); };
	const Triangles triangles = Triangles::FromVertices({ at(0, 0), at(1, 0), at(0, 1) }, { 0, 1, 2, 0, 1, 7, 0, 1 });
	CHECK(triangles.Points.size() == 3);
	CHECK(triangles.Indices == std::vector<unsigned int>{ 0, 1, 2 });
}

// ----- Surfaces -----

struct PlacingFixture
{
	std::deque<Triangles> Shapes;  // The finder keeps pointers
	SurfaceFinder Finder;

	void Add(const glm::mat4& world)
	{
		Shapes.push_back(MakeSquare());
		Finder.Add(Shapes.back(), Bounds{ glm::vec3(0.0f), { 1.0f, 0.0f, 1.0f } }, world);
	}
	void AddFloor(float height, const glm::vec3& place = glm::vec3(0.0f), float size = 1.0f)
	{
		Add(glm::scale(glm::translate(glm::mat4(1.0f), place + glm::vec3(0.0f, height, 0.0f)), glm::vec3(size, 1.0f, size)));
	}
};

TEST_CASE_FIXTURE(PlacingFixture, "The nearest surface counts, with its direction towards us")
{
	AddFloor(0.0f, glm::vec3(0.0f), 10.0f);
	AddFloor(1.0f);
	const auto table = Finder.Find({ { 0.5f, 5.0f, 0.0f }, { 0.0f, -1.0f, 0.0f } });
	REQUIRE(table);
	CHECK(IsNear(table->Point, { 0.5f, 1.0f, 0.0f }));
	CHECK(IsNear(table->Normal, { 0.0f, 1.0f, 0.0f }));
	CHECK(IsNear(Finder.Find({ { 3.0f, 5.0f, 0.0f }, { 0.0f, -1.0f, 0.0f } })->Point, { 3.0f, 0.0f, 0.0f }));
	CHECK(IsNear(Finder.Find({ { 0.5f, 0.5f, 0.0f }, { 0.0f, 1.0f, 0.0f } })->Normal, { 0.0f, -1.0f, 0.0f }));  // From below
	CHECK_FALSE(Finder.Find({ { 0.5f, 5.0f, 0.0f }, { 0.0f, 1.0f, 0.0f } }));
}

TEST_CASE_FIXTURE(PlacingFixture, "Place and direction are right on an object with an uneven scale")
{
	// Turned by 45 degrees, then flattened to half of its height: a slope of 1 to 2
	Add(glm::scale(glm::mat4(1.0f), { 1.0f, 0.5f, 1.0f }) * glm::rotate(glm::mat4(1.0f), glm::radians(45.0f), { 0.0f, 0.0f, 1.0f }));
	const auto slope = Finder.Find({ { 0.4f, 5.0f, 0.0f }, { 0.0f, -1.0f, 0.0f } });
	REQUIRE(slope);
	CHECK(IsNear(slope->Point, { 0.4f, 0.2f, 0.0f }));
	CHECK(IsNear(slope->Normal, glm::normalize(glm::vec3(-1.0f, 2.0f, 0.0f))));

	Add(glm::scale(glm::mat4(1.0f), { 1.0f, 0.0f, 1.0f }));  // No inverse, so it is not there
	CHECK(IsNear(Finder.Find({ { 0.4f, 5.0f, 0.0f }, { 0.0f, -1.0f, 0.0f } })->Point, { 0.4f, 0.2f, 0.0f }));
}

TEST_CASE_FIXTURE(PlacingFixture, "An object falls until its box stands")
{
	AddFloor(0.0f, glm::vec3(0.0f), 10.0f);
	CHECK(*GetFall(Finder, MakeCorners({ 0.0f, 4.0f, 0.0f }, glm::vec3(0.5f))) == doctest::Approx(-3.5f));
	CHECK(*GetFall(Finder, MakeCorners({ 0.0f, 0.2f, 0.0f }, glm::vec3(0.5f))) == doctest::Approx(0.3f));  // Sunk a little
	CHECK(*GetFall(Finder, { { 0.0f, 2.0f, 0.0f } }) == doctest::Approx(-2.0f));                           // Without a mesh
	CHECK(*GetFall(Finder, { { 0.0f, 0.0f, 0.0f } }) == doctest::Approx(0.0f));
	CHECK_FALSE(GetFall(Finder, MakeCorners({ 20.0f, 4.0f, 0.0f }, glm::vec3(0.5f))));

	// Only its edge is above the table
	AddFloor(1.0f);
	CHECK(*GetFall(Finder, MakeCorners({ 1.4f, 4.0f, 0.0f }, glm::vec3(0.5f))) == doctest::Approx(-2.5f));
}

// ----- The handles on a surface -----

struct GizmoPlacingFixture
{
	Scene TestScene;
	Selection Selected;
	entt::sparse_set Hidden;
	Gizmo Handles;
	GizmoView View;
	static constexpr GizmoHandle Middle{ Kind::MoveView, 0 };

	GizmoPlacingFixture()
	{
		View.Size = { 800.0f, 600.0f };
		View.Camera = Camera(60.0f, 800.0f / 600.0f, 0.1f, 1000.0f);
		const glm::vec3 place(6.0f, 5.0f, -8.0f), way = glm::normalize(-place);
		View.Camera.SetPosition(place);
		View.Camera.SetRotation(std::asin(way.y), std::atan2(way.x, way.z));
		Handles.Options.Surfaces = true;
	}

	entt::entity Add(const Transform& transform, entt::entity parent = entt::null, bool isSelected = true)
	{
		const entt::entity entity = TestScene.Create("Entity");
		TestScene.GetRegistry().emplace<Transform>(entity, transform);
		TestScene.SetParent(entity, parent, false);
		if (isSelected)
			Selected.Add(TestScene.GetID(entity));
		return entity;
	}

	void Begin(const GizmoHandle& handle, const std::vector<glm::vec3>& corners = {})
	{
		Selected.Update(TestScene);
		Handles.Update(TestScene, Selected, Hidden, View);
		const float size = Handles.Options.Size * View.GetMetersPerPixel(glm::vec3(0.0f));
		Handles.Begin(handle, *View.ToScreen(handle.What == Kind::MoveView ? glm::vec3(0.0f) : glm::vec3(size, 0.0f, 0.0f)), corners);
		REQUIRE(Handles.GetDragged() == handle);
	}

	void Move(const std::optional<Surface>& surface = {}, bool useSteps = false)
	{
		Handles.Drag(TestScene, View, { 300.0f, 200.0f }, useSteps, surface);
	}

	void Type(const char* text)
	{
		for (; *text; text++)
			Handles.Type(*text);
		Move();
	}

	glm::vec3 GetPlace(entt::entity entity) { return glm::vec3(TestScene.ComputeWorldMatrix(entity)[3]); }
	glm::vec3 GetUp(entt::entity entity) { return glm::normalize(glm::vec3(TestScene.ComputeWorldMatrix(entity)[1])); }
};

TEST_CASE_FIXTURE(GizmoPlacingFixture, "The box touches floors, walls and ceilings")
{
	const entt::entity box = Add(Transform());
	Begin(Middle, MakeCorners(glm::vec3(0.0f), { 0.5f, 1.0f, 0.25f }));
	CHECK(Handles.NeedsSurface());
	Move(Surface{ { 3.0f, 2.0f, 1.0f }, { 0.0f, 1.0f, 0.0f } });
	CHECK(IsNear(GetPlace(box), { 3.0f, 3.0f, 1.0f }));
	Move(Surface{ { 3.0f, 2.0f, 1.0f }, { 0.0f, -1.0f, 0.0f } });
	CHECK(IsNear(GetPlace(box), { 3.0f, 1.0f, 1.0f }));
	Move(Surface{ { 3.0f, 2.0f, 1.0f }, { -1.0f, 0.0f, 0.0f } });
	CHECK(IsNear(GetPlace(box), { 2.5f, 2.0f, 1.0f }));
	Move(Surface{ { 3.0f, -0.999f, 1.0f }, { 0.0f, 1.0f, 0.0f } });
	CHECK(Handles.GetNumbers() == "X 3.00  Y 0.00  Z 1.00 m");
	Move(Surface{ { 3.0f, -1.001f, 1.0f }, { 0.0f, 1.0f, 0.0f } });
	CHECK(Handles.GetNumbers() == "X 3.00  Y 0.00  Z 1.00 m");  // Not -0.00
	Move(Surface{ { 3.0f, 2.0f, 1.0f }, { -1.0f, 0.0f, 0.0f } });
	Move();  // Nothing below the mouse
	CHECK(IsNear(GetPlace(box), { 2.5f, 2.0f, 1.0f }));

	Handles.Options.Distance = 0.1f;
	Handles.Options.Touching = GizmoOptions::Pivot;
	Move(Surface{ { 3.0f, 2.0f, 1.0f }, { 0.0f, 1.0f, 0.0f } });
	CHECK(IsNear(GetPlace(box), { 3.0f, 2.1f, 1.0f }));
	Handles.Cancel(TestScene);
	CHECK(IsNear(GetPlace(box), glm::vec3(0.0f)));
}

TEST_CASE_FIXTURE(GizmoPlacingFixture, "Below a turned and scaled parent, the place is still that of the world")
{
	const entt::entity parent = Add(Transform({ 1.0f, 0.0f, 0.0f }, { 0.3f, 1.0f, 0.2f }, glm::vec3(2.0f)), entt::null, false);
	const entt::entity child = Add(Transform({ 0.0f, 1.0f, 0.0f }), parent);
	Handles.Options.TurnToSurface = true;
	Begin(Middle);
	Move(Surface{ { 3.0f, 2.0f, 1.0f }, { 0.0f, 1.0f, 0.0f } });
	CHECK(IsNear(GetPlace(child), { 3.0f, 2.0f, 1.0f }));
	CHECK(IsNear(GetUp(child), { 0.0f, 1.0f, 0.0f }));
}

TEST_CASE_FIXTURE(GizmoPlacingFixture, "The Y axis can point away from the surface")
{
	const entt::entity box = Add(Transform());
	const entt::entity other = Add(Transform({ 1.0f, 0.0f, 0.0f }));
	Selected.Remove(TestScene.GetID(box));
	Selected.Add(TestScene.GetID(box));  // The main one
	Handles.Options.Middle = GizmoOptions::Main;
	Handles.Options.TurnToSurface = true;
	Begin(Middle, MakeCorners(glm::vec3(0.0f), { 0.5f, 1.0f, 0.25f }));
	for (const glm::vec3& normal : { glm::vec3(-1.0f, 0.0f, 0.0f), glm::normalize(glm::vec3(1.0f, 2.0f, 0.5f)), glm::vec3(0.0f, -1.0f, 0.0f), glm::vec3(0.0f, 1.0f, 0.0f) })
	{
		CAPTURE(normal.x);
		CAPTURE(normal.y);
		Move(Surface{ { 3.0f, 2.0f, 1.0f }, normal });
		CHECK(IsNear(GetUp(box), normal));
		CHECK(IsNear(GetPlace(box), glm::vec3(3.0f, 2.0f, 1.0f) + normal));  // 1 m is half of its height
		CHECK(glm::distance(GetPlace(box), GetPlace(other)) == doctest::Approx(1.0f));  // One group
	}
	CHECK(TestScene.GetRegistry().get<Transform>(box).Rotation == glm::vec3(0.0f));  // Back to the start, exactly
}

TEST_CASE_FIXTURE(GizmoPlacingFixture, "Steps stay on a slope")
{
	const entt::entity box = Add(Transform());
	Handles.Options.MoveStep = 0.5f;
	Begin(Middle);
	const glm::vec3 normal = glm::normalize(glm::vec3(-1.0f, 2.0f, 0.0f)), point(1.1f, 0.55f, 2.3f);
	Move(Surface{ point, normal }, true);
	CHECK(IsNear(GetPlace(box), { 1.0f, 0.5f, 2.5f }));
	CHECK(glm::dot(GetPlace(box) - point, normal) == doctest::Approx(0.0f));
}

// ----- Typed numbers -----

TEST_CASE_FIXTURE(GizmoPlacingFixture, "A typed number takes the place of the mouse")
{
	const entt::entity box = Add(Transform());
	Begin({ Kind::MoveAxis, 0 });
	Type("2.5");
	CHECK(IsNear(GetPlace(box), { 2.5f, 0.0f, 0.0f }));
	CHECK(Handles.GetNumbers() == "X 2.5| m");
	Type("*");  // Not complete yet
	CHECK(IsNear(GetPlace(box), { 2.5f, 0.0f, 0.0f }));
	Type("2");
	CHECK(IsNear(GetPlace(box), { 5.0f, 0.0f, 0.0f }));
	Type("x");  // No letters
	CHECK(Handles.GetNumbers() == "X 2.5*2| m");
	for (int i = 0; i < 6; i++)
		Handles.EraseLetter();
	CHECK_FALSE(Handles.IsTyping());
	Move();
	CHECK_FALSE(IsNear(GetPlace(box), { 5.0f, 0.0f, 0.0f }));  // The mouse again
}

TEST_CASE_FIXTURE(GizmoPlacingFixture, "Tab goes to the next free axis")
{
	const entt::entity box = Add(Transform());
	Begin({ Kind::MovePlane, 1 });
	Type("-1");
	Handles.TypeNextAxis();
	Type("3");
	CHECK(IsNear(GetPlace(box), { -1.0f, 0.0f, 3.0f }));
	CHECK(Handles.GetNumbers() == "X -1.00  Z 3| m");
	Handles.TypeNextAxis();
	Type("5");
	CHECK(IsNear(GetPlace(box), { -15.0f, 0.0f, 3.0f }));
	Handles.End();

	// The square in the middle has all three. Typing comes before the surface
	Handles.Options.Surfaces = true;
	const glm::vec3 before = GetPlace(box);
	Begin(Middle);
	Handles.TypeNextAxis();
	Type("4");
	CHECK_FALSE(Handles.NeedsSurface());
	CHECK(IsNear(GetPlace(box), before + glm::vec3(0.0f, 4.0f, 0.0f)));
}

TEST_CASE_FIXTURE(GizmoPlacingFixture, "Angles and factors can be typed too")
{
	const entt::entity box = Add(Transform());
	Handles.Options.Tool = GizmoOptions::Turn;
	Begin({ Kind::TurnAxis, 1 });
	Type("90");
	CHECK(TestScene.GetRegistry().get<Transform>(box).Rotation.y == doctest::Approx(glm::half_pi<float>()));
	Handles.Cancel(TestScene);

	Handles.Options.Tool = GizmoOptions::Scale;
	Begin({ Kind::ScaleAxis, 0 });
	Type("0");
	CHECK(IsNear(TestScene.GetRegistry().get<Transform>(box).Scale, glm::vec3(1.0f)));
	Type(".5");
	CHECK(IsNear(TestScene.GetRegistry().get<Transform>(box).Scale, { 0.5f, 1.0f, 1.0f }));
	CHECK(Handles.GetNumbers() == "0.5| = 50 %");
}
```

**The uneven scale** has its own test. A slope of 45 degrees that is pressed to half of its height rises 1 meter on 2. If you forget the inverse in the normal, everything else still passes.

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

1. **Click on the duck, press W and then V.** In the toolbar, the button with the layers is highlighted. Drag the square in the middle to the ground, and then to the top of another utility box. The duck stands on it.
2. **Drag it over a wall.** The duck stays upright, and its box touches the wall.
3. **Open the options** at the right end of the toolbar, and switch on **Turn to the Surface**. Drag it over the same wall:

   ![A duck that stands on the wall of a house, with its feet on the plaster](../images/71e-wall.png)

4. **Switch surfaces off with V, pull the duck up, and press End.** It is back on the ground. Press End again: nothing happens, and the history has no new step.
5. **Hold Shift and pull a utility box by its blue arrow.** The original stays. Press Escape before you let go: the copy is gone.
6. **Pull the blue arrow and type `2.35`**, then press Enter. The position in the inspector has changed by exactly this number.
7. **Drag one of the squares between the arrows**, type `1`, Tab, `2`. The label shows both axes.
8. **Move something 900 meters away** with a typed number, and press End. The editor says that there is nothing below.

The options are also in the preferences, group **Handles**:

![The options of the handles, with On Surfaces, Touching, Distance and Turn to the Surface in the middle of the list](../images/71e-options.png)

---

## What Does It Cost?

Measured in the street, in Release, on the processor only:

| What | Time |
|---|---|
| Surface below the mouse, with the list of all meshes | 0.08 to 0.15 ms |
| Dropping one object, 25 rays | about 0.35 ms |
| 100,000 triangles against one ray, in a program of its own | 0.76 ms |

The boxes do most of the work. The largest mesh of the Sandbox has 107,390 triangles. If you drop something on it, 25 rays test all of them, and this is about 20 ms by calculation. For a key that you press once, nobody notices.

---

## Limits of the Method

- **The box touches, not the shape.** A ball on a slope floats above it a little, and a chair whose legs stand on a step looks right only by luck.
- **One triangle decides the direction.** On a window ledge or a molding, an object with **Turn to the Surface** leans in a way that you do not expect. Move the mouse a little.
- **A fall starts in the middle.** If another object is in the lower half of the box, the object stands on that one, or inside of it.
- **Between 25 rays is a gap.** A nail under a large carpet is not found.
- **Instances are made of air.** Their places are only on the graphics card (**Chapter 35**).
- **The game keeps the triangles too**, although it does not use them.
- **Not tried:** Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The object flies towards the camera when you drag it | The ray meets the object itself | Leave out the dragged entities and everything below them |
| On a scaled object, the place is wrong | The direction was normalized in the space of the mesh | Keep its length, or `Distance` means something else there |
| The object goes into the wall instead of in front of it | The normal points away from the ray | Turn it around if its dot product with the ray is positive |
| A plane is not found | Its box has no height, and the ray misses it by rounding | Make the box a little larger |
| The drag of a copy ends after one frame | Another widget takes the keyboard, and ImGui lets go of the button | Show the copy in the hierarchy after the drag |
| Shift with an arrow moves the original too | The drag goes on while we wait for the 4 pixels | `m_WantsCopy` |
| After typing, Tab has opened a field of the inspector | The key has no owner | `ImGui::SetKeyOwner()` |

---

## Milestone

**Chapter 71e Complete — Placing**

At this point, your engine has:

**Triangles in main memory**, and a ray that finds the first one in a whole scene.

**Objects that stand** on floors, slopes, walls and ceilings, by hand or with one key.

**Copies** in the same movement, and **exact numbers** without going to the inspector.

**12 tests** that need neither a window nor a mesh.

---

## Exercises

1. **Lying on the slope.** A dropped object stays upright. Add an option that turns it to the surface it falls on. Use the normal of the highest hit, and turn before you calculate how far it falls. *Check:* turn a cube by 20 degrees as a ramp, and drop a second cube on it. Their sides are parallel.
2. **Corner to corner.** Let the middle square jump to the nearest corner of the triangle below the mouse, if it is closer than 10 pixels. `ToScreen()` tells you how far that is. *Check:* with **Touching** set to **Pivot**, drag a light over a cube. Near a corner, its position is exactly the one of the corner.
3. **A tree of boxes.** Split the triangles of a mesh into two halves along the longest side of its box, and each half again, until 8 are left. A ray skips every half whose box it misses. *Check:* write a test with 100,000 triangles that compares the results with those of the loop, and measure both.

---

## What's Next

The street can be built without leaving the editor. But to see if the game works, you still have to start another program.

**Chapter 71f: Play Mode** runs the game inside of the editor, and brings back the scene as it was.

> **Next:** [Chapter 71f: Play Mode](71f_PlayMode.md)

> **Previous:** [Chapter 71d: Gizmos](71d_Gizmos.md)

> **Index:** [Table of Contents](INDEX.md)
