\newpage

# Chapter 71d: Gizmos

You can select an object with a click, but to move it, you still drag numbers. In this chapter, you take the object itself. Handles in the viewport move, turn and scale one object or many. All of it comes from one idea about the mouse.

---

## Introduction

The duck of the street has fallen from its box:

![The viewport shows a duck on the pavement next to a gray utility box. The inspector on the right shows three numbers for its position](../images/71d-before.png)

You want to put it back. Which of the three numbers in the inspector is "up"? How high is the box? And if you look from the other side of the street, does a larger x mean left or right? You find out by trying, and for a second object you try again.

**This chapter's solution** draws handles at the selected object. You take the green arrow, and the duck goes up. We write them ourselves. There is a well-known library for it, ImGuizmo, but the mathematics fits on one page, and with our own handles we decide how they look, when they take a click, and what they write into the scene.

The idea to keep from this chapter:

> **The mouse is a ray, a handle is a line or a plane. Dragging asks where they meet.**

---

## What We're Building

![The same place with the handles. A red, a green and a blue arrow start at the duck, and above the picture is a row of tools](../images/71d-move.png)

| Class / File | Description |
|---|---|
| **Gizmo** | Where the handles are, which one is below the mouse, and what a drag does. No ImGui, no OpenGL. |
| **ViewportPanel** update | Draws the handles over the picture, and gives them the mouse. |
| **Command** update | A command can have an icon. Then a menu can be a toolbar too. |
| **Theme** update | Colors for the three axes. |

The new keys:

| Key | What it does |
|---|---|
| **Q** | No handles, only selecting |
| **W** | Move |
| **E** | Turn |
| **R** | Scale |
| **Y** | All at once |
| **X** | Axes of the world, or those of the object |
| **C** | The middle: a common one, each for itself, or the one of the main entity |
| **Ctrl**, held | Go in steps |
| **Escape** or the right button | Take the drag back |

---

## Background

### The mouse is a ray

A point on the screen is not a place in the world. It is all the places that we see at this point: a ray that starts at the camera and goes on forever. **Chapter 14** went from the world to the screen, with the view matrix and then the projection matrix. The ray is the same way backwards.

So "the mouse is here" says too little to move an object. Something has to say where on the ray we are. This is what a handle does.

### Where a ray meets a plane

A square between two arrows stands for a plane, such as the ground. With the origin of the ray $o$, its direction $d$, a point of the plane $p$ and its normal $n$:

$$t = \frac{(p - o) \cdot n}{d \cdot n}$$

This is a distance divided by a speed: how far the plane is away along its normal, and how fast the ray comes closer to it. The place is $o + t\,d$.

### Where a ray meets a line

An arrow stands for a line. A ray and a line in space almost never meet. They pass each other, like two roads at a bridge. So we ask for the point of the line that is closest to the ray. The shortest way between both is at a right angle to the ray and to the line. From these two conditions follows:

$$s = \frac{a \cdot w - (a \cdot d)(d \cdot w)}{1 - (a \cdot d)^2} \qquad w = o - p$$

Here $a$ is the direction of the arrow, and $s$ says how far along the arrow the point is. Both $a$ and $d$ must have the length 1.

### When there is no answer

Look at the denominators. If the arrow points at us, $a \cdot d$ is 1, and we divide by zero. A little beside it, one pixel of the mouse is many meters. The same happens with a plane that we see from the side.

We do two things about it. A handle fades when the angle gets small, and below 10 degrees it is gone. And if a drag that has begun gets into such a place, the object waits at the last good one.

### Always from the start

It sounds natural to add in each frame what the mouse has moved. But then each frame adds its small rounding error, and with steps of half a meter, no single frame would ever be a whole step.

So a drag remembers the start: the place on the handle where you took it, and the transform of each object. In each frame, we calculate the whole way anew:

```mermaid
flowchart LR
    A[Mouse] --> B[Ray]
    B --> C[Place on the handle]
    C --> D[Way since the start]
    D --> E[Round to steps]
    E --> F[Start of each object + way]
```

This also gives us Escape for free. It writes the start back.

---

## Step 1: Rays, Lines and Planes

This is the mathematics from above, and nothing else:

**Create `Editor/src/Core/Gizmo.h`:**

```cpp
// Editor/src/Core/Gizmo.h
// Chapter 71d: Gizmos — handles that move, turn and scale the selected entities with the mouse.

#pragma once

#include <VizEngine/Core/Camera.h>

#include <optional>

namespace Editor
{
	// =========================================================================
	// The mouse is a ray, a handle is a line or a plane
	// =========================================================================

	struct Ray
	{
		glm::vec3 Origin = glm::vec3(0.0f);
		glm::vec3 Direction = glm::vec3(0.0f, 0.0f, 1.0f);  // Length 1
	};

	/** Between points of the world and points of the screen. */
	struct GizmoView
	{
		VizEngine::Camera Camera;
		glm::vec2 Corner = glm::vec2(0.0f);  // Of the picture on the screen, at the top left
		glm::vec2 Size = glm::vec2(1.0f);

		Ray GetRay(const glm::vec2& mouse) const;

		/** Empty if the point is behind the camera. */
		std::optional<glm::vec2> ToScreen(const glm::vec3& point) const;

		/** How many meters one pixel has at this place. 0 or less behind the camera. */
		float GetMetersPerPixel(const glm::vec3& point) const;
	};

	/** How far along the line the point is that is closest to the ray. Empty if it is behind the ray, or almost parallel. */
	std::optional<float> MeetLine(const Ray& ray, const glm::vec3& point, const glm::vec3& direction);

	/** Where the ray meets the plane. Empty if it is behind the ray, or almost parallel. */
	std::optional<glm::vec3> MeetPlane(const Ray& ray, const glm::vec3& point, const glm::vec3& normal);
}
```

**Create `Editor/src/Core/Gizmo.cpp`:**

```cpp
// Editor/src/Core/Gizmo.cpp

#include "Gizmo.h"

#include <cmath>

namespace Editor
{
	// ----- Rays, lines and planes -----

	Ray GizmoView::GetRay(const glm::vec2& mouse) const
	{
		// The way of a vertex to the screen, backwards (Chapter 14)
		const glm::vec2 part = (mouse - Corner) / Size;
		const glm::vec4 end = glm::inverse(Camera.GetProjectionMatrix()) * glm::vec4(2.0f * part.x - 1.0f, 1.0f - 2.0f * part.y, 1.0f, 1.0f);
		const glm::mat3 toWorld = glm::transpose(glm::mat3(Camera.GetViewMatrix()));  // Only a rotation, so this is the inverse
		return { Camera.GetPosition(), glm::normalize(toWorld * (glm::vec3(end) / end.w)) };
	}

	std::optional<glm::vec2> GizmoView::ToScreen(const glm::vec3& point) const
	{
		const glm::vec4 clip = Camera.GetViewProjectionMatrix() * glm::vec4(point, 1.0f);
		if (clip.w < 1e-4f) return {};
		return Corner + Size * glm::vec2(0.5f + 0.5f * clip.x / clip.w, 0.5f - 0.5f * clip.y / clip.w);
	}

	float GizmoView::GetMetersPerPixel(const glm::vec3& point) const
	{
		const float depth = glm::dot(point - Camera.GetPosition(), Camera.GetForward());
		return 2.0f * depth * std::tan(0.5f * glm::radians(Camera.GetFOV())) / Size.y;
	}

	std::optional<float> MeetLine(const Ray& ray, const glm::vec3& point, const glm::vec3& direction)
	{
		// The shortest way between two lines is at a right angle to both
		const glm::vec3 between = ray.Origin - point;
		const float same = glm::dot(direction, ray.Direction);
		const float rest = 1.0f - same * same;
		if (rest < 1e-3f) return {};  // Less than 2 degrees
		const float onLine = (glm::dot(direction, between) - same * glm::dot(ray.Direction, between)) / rest;
		const float onRay = onLine * same - glm::dot(ray.Direction, between);
		if (onRay <= 0.0f) return {};
		return onLine;
	}

	std::optional<glm::vec3> MeetPlane(const Ray& ray, const glm::vec3& point, const glm::vec3& normal)
	{
		const float slope = glm::dot(ray.Direction, normal);
		if (std::abs(slope) < 0.02f) return {};  // About 1 degree
		const float distance = glm::dot(point - ray.Origin, normal) / slope;
		if (distance <= 0.0f) return {};
		return ray.Origin + distance * ray.Direction;
	}
}
```

**`GetRay()` multiplies with the inverse of the projection** and gets a point far away in front of the camera. The view matrix without its last column is only a rotation, so its inverse is its transpose (**Chapter 14**).

**`1.0f - 2.0f * part.y`** turns y around. ImGui counts from the top, and OpenGL from the bottom.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/EditorCamera.h
     src/Core/FieldEditing.cpp
     src/Core/FieldEditing.h
+    src/Core/Gizmo.cpp
+    src/Core/Gizmo.h
     src/Core/HierarchyLines.cpp
     src/Core/HierarchyLines.h
     src/Core/History.cpp
```

---

## Step 2: Handles That Move

A handle needs a shape. The panel will draw it, and a click has to know if it is on it. If both use the same points, they can never disagree. So `Gizmo` makes a list of lines and areas on the screen:

**Update `Editor/src/Core/Gizmo.h`:**

```diff

 #pragma once

+#include "Selection.h"
+
 #include <VizEngine/Core/Camera.h>
+#include <VizEngine/Core/Scene.h>
+#include <VizEngine/Core/Transform.h>

 #include <optional>
+#include <string>
+#include <vector>

 namespace Editor
 {
...

 	/** Where the ray meets the plane. Empty if it is behind the ray, or almost parallel. */
 	std::optional<glm::vec3> MeetPlane(const Ray& ray, const glm::vec3& point, const glm::vec3& normal);
+
+	// =========================================================================
+	// Handles
+	// =========================================================================
+
+	struct GizmoOptions
+	{
+		enum { Select, Move };
+		enum { World, Own };
+		enum { Common, Main };
+
+		int Tool = Move;
+		int Axes = World;
+		int Middle = Common;
+
+		bool Steps = false;       // Ctrl does the opposite
+		float MoveStep = 0.5f;    // Meters
+		bool OnGrid = false;      // To multiples of the step, instead of steps from the start
+
+		float Size = 90.0f;       // Pixels
+		float Thickness = 3.0f;
+		bool ShowNumbers = true;
+	};
+
+	struct GizmoHandle
+	{
+		enum class Kind { MoveAxis, MovePlane, MoveView };
+		Kind What = Kind::MoveAxis;
+		int Axis = 0;  // 0 to 2: x, y, z. Of a plane, the axis that is not in it
+
+		bool operator==(const GizmoHandle&) const = default;
+	};
+
+	/** A handle on the screen. The panel draws it, and a click tests the same points. */
+	struct GizmoShape
+	{
+		GizmoHandle Handle;
+		std::vector<glm::vec2> Line;
+		std::vector<glm::vec2> Area;  // Filled, such as the head of an arrow. Clockwise
+		float Opacity = 1.0f;         // Weaker if it is hard to use from here
+	};
+
+	class Gizmo
+	{
+	public:
+		GizmoOptions Options;
+
+		/** Once per frame: where the handles are now. Hidden entities have none (Chapter 71c). */
+		void Update(const VizEngine::Scene& scene, const Selection& selection, const entt::sparse_set& hidden, const GizmoView& view);
+
+		/** The first one is on top. */
+		const std::vector<GizmoShape>& GetShapes() const { return m_Shapes; }
+		std::optional<GizmoHandle> Find(const glm::vec2& mouse) const;
+
+		/** From here on, the mouse moves this handle. */
+		void Begin(const GizmoHandle& handle, const glm::vec2& mouse);
+
+		/** Everything is calculated from the start, so no error adds up. */
+		void Drag(VizEngine::Scene& scene, const GizmoView& view, const glm::vec2& mouse, bool useSteps);
+		void Cancel(VizEngine::Scene& scene);  // Everything goes back
+		void End() { m_Dragged.reset(); }
+		const std::optional<GizmoHandle>& GetDragged() const { return m_Dragged; }
+
+		/** What the drag has done so far, such as "X 1.50 m". */
+		const std::string& GetNumbers() const { return m_Numbers; }
+
+		/** A line from the start to now, on the screen. */
+		std::vector<glm::vec2> GetTrace() const;
+
+	private:
+		// A selected entity, at the start of the drag
+		struct Target
+		{
+			entt::entity Entity = entt::null;
+			VizEngine::Transform Start;
+			glm::vec3 Place = glm::vec3(0.0f);         // In the world
+			glm::mat3 ToParent = glm::mat3(1.0f);      // From a way in the world to one in its parent
+		};
+
+		struct Placement
+		{
+			glm::vec3 Middle = glm::vec3(0.0f);
+			glm::mat3 Axes = glm::mat3(1.0f);     // World, or those of the main entity
+			float Size = 0.0f;                    // Meters. It has the same size in pixels everywhere
+		};
+
+		void AddShapes();
+		void AddShape(const GizmoHandle& handle, const std::vector<glm::vec3>& line, const std::vector<glm::vec3>& area, float opacity = 1.0f);
+		void Write(VizEngine::Scene& scene, const Target& target, const VizEngine::Transform& value) const;
+
+		void DragWay(VizEngine::Scene& scene, const Ray& ray, bool useSteps);
+
+		std::vector<Target> m_Targets;
+		Placement m_Start;
+		Placement m_Now;
+		GizmoView m_View;
+		std::vector<GizmoShape> m_Shapes;
+
+		std::optional<GizmoHandle> m_Dragged;
+		glm::vec2 m_StartMouse = glm::vec2(0.0f);
+		glm::vec3 m_StartPoint = glm::vec3(0.0f);        // On the handle
+		glm::vec3 m_Normal = glm::vec3(0.0f);            // Of the plane
+		std::string m_Numbers;
+	};
 }
```

**Update `Editor/src/Core/Gizmo.cpp`:**

```diff

 #include "Gizmo.h"

+#include <spdlog/fmt/fmt.h>
+
+#include <algorithm>
+#include <array>
 #include <cmath>

 namespace Editor
 {
+	using VizEngine::Scene;
+	using VizEngine::Transform;
+	using Kind = GizmoHandle::Kind;
+
 	// ----- Rays, lines and planes -----

 	Ray GizmoView::GetRay(const glm::vec2& mouse) const
...
 		if (distance <= 0.0f) return {};
 		return ray.Origin + distance * ray.Direction;
 	}
+
+	// ----- Where the handles are -----
+
+	static float Round(float value, float step)
+	{
+		return step > 0.0f ? std::round(value / step) * step : value;
+	}
+
+	// The same way for the parent. Along its axes, a rounded 0 stays a 0, so the other two numbers do not change
+	static glm::vec3 ToParent(const glm::mat3& toParent, const glm::vec3& way)
+	{
+		glm::vec3 result = toParent * way;
+		const float smallest = 1e-6f * glm::length(result);
+		for (int i = 0; i < 3; i++)
+		{
+			if (std::abs(result[i]) < smallest)
+				result[i] = 0.0f;
+		}
+		return result;
+	}
+
+	// Without scale, which would bring shear into the angles (Chapter 53)
+	static glm::mat3 GetWorldAxes(const Scene& scene, entt::entity entity)
+	{
+		glm::mat3 axes(1.0f);
+		for (; entity != entt::null; entity = scene.GetParent(entity))
+		{
+			if (const auto* transform = scene.GetRegistry().try_get<Transform>(entity))
+				axes = glm::mat3(Transform(glm::vec3(0.0f), transform->Rotation).GetModelMatrix()) * axes;
+		}
+		return axes;
+	}
+
+	void Gizmo::Update(const Scene& scene, const Selection& selection, const entt::sparse_set& hidden, const GizmoView& view)
+	{
+		m_View = view;
+		m_Shapes.clear();
+		const entt::registry& registry = scene.GetRegistry();
+		const auto isUsable = [&](entt::entity entity)
+		{
+			return registry.valid(entity) && registry.all_of<Transform>(entity) && !hidden.contains(entity);
+		};
+
+		std::vector<Target> targets;
+		for (entt::entity entity : selection.GetOutermost(scene))
+		{
+			if (!isUsable(entity)) continue;
+			const entt::entity parent = scene.GetParent(entity);
+			const glm::mat3 parentWorld = parent != entt::null ? glm::mat3(scene.ComputeWorldMatrix(parent)) : glm::mat3(1.0f);
+			if (std::abs(glm::determinant(parentWorld)) < 1e-20f) continue;  // A scale of 0. There is no way back
+			targets.push_back({ entity, registry.get<Transform>(entity), glm::vec3(scene.ComputeWorldMatrix(entity)[3]),
+				glm::inverse(parentWorld) });
+		}
+		if (targets.empty())
+		{
+			m_Dragged.reset();
+			return;
+		}
+
+		const entt::entity main = isUsable(selection.GetMain()) ? selection.GetMain() : targets.back().Entity;
+		m_Now.Axes = Options.Axes == GizmoOptions::Own ? GetWorldAxes(scene, main) : glm::mat3(1.0f);
+		m_Now.Middle = glm::vec3(scene.ComputeWorldMatrix(main)[3]);
+		if (Options.Middle == GizmoOptions::Common)
+		{
+			m_Now.Middle = glm::vec3(0.0f);
+			for (const Target& target : targets)
+				m_Now.Middle += target.Place;
+			m_Now.Middle /= static_cast<float>(targets.size());
+		}
+		m_Now.Size = Options.Size * view.GetMetersPerPixel(m_Now.Middle);
+		if (!m_Dragged)
+		{
+			m_Start = m_Now;
+			m_Targets = std::move(targets);
+		}
+		if (m_Now.Size > 0.0f)
+			AddShapes();
+	}
+
+	// Of a line from a to b, on the screen. More than 0: to the right
+	static float GetSide(const glm::vec2& point, const glm::vec2& a, const glm::vec2& b)
+	{
+		return (b.x - a.x) * (point.y - a.y) - (b.y - a.y) * (point.x - a.x);
+	}
+
+	void Gizmo::AddShape(const GizmoHandle& handle, const std::vector<glm::vec3>& line, const std::vector<glm::vec3>& area, float opacity)
+	{
+		if (m_Dragged == handle)
+			opacity = 1.0f;  // The user holds it
+		if (opacity <= 0.0f) return;
+		GizmoShape shape{ handle, {}, {}, opacity };
+		for (auto [from, to] : { std::pair{ &line, &shape.Line }, std::pair{ &area, &shape.Area } })
+		{
+			for (const glm::vec3& point : *from)
+			{
+				const auto place = m_View.ToScreen(point);
+				if (!place) return;
+				to->push_back(*place);
+			}
+		}
+		// The order depends on the side from which we see it. ImGui needs the same one for soft edges
+		if (shape.Area.size() > 2 && GetSide(shape.Area[2], shape.Area[0], shape.Area[1]) < 0.0f)
+			std::reverse(shape.Area.begin(), shape.Area.end());
+		m_Shapes.push_back(std::move(shape));
+	}
+
+	void Gizmo::AddShapes()
+	{
+		if (Options.Tool != GizmoOptions::Move) return;
+
+		const glm::vec3 middle = m_Now.Middle;
+		const float size = m_Now.Size;
+		const glm::vec3 toEye = glm::normalize(m_View.Camera.GetPosition() - middle);
+		const glm::vec3 right = size * m_View.Camera.GetRight(), up = size * m_View.Camera.GetUp();
+		const auto getSquare = [&](const glm::vec3& place, float half)
+		{
+			return std::vector<glm::vec3>{ place - half * right - half * up, place + half * right - half * up,
+				place + half * right + half * up, place - half * right + half * up };
+		};
+		// Gone at 10 degrees, where one pixel is many meters. Whole at 20 degrees
+		const auto getOpacity = [](float sine) { return glm::smoothstep(0.17f, 0.34f, sine); };
+
+		AddShape({ Kind::MoveView }, {}, getSquare(middle, 0.08f));
+
+		for (int i = 0; i < 3; i++)
+		{
+			const glm::vec3 a = size * m_Now.Axes[(i + 1) % 3], b = size * m_Now.Axes[(i + 2) % 3];
+			const float from = 0.3f, to = 0.5f;
+			AddShape({ Kind::MovePlane, i }, {}, { middle + from * a + from * b, middle + to * a + from * b, middle + to * a + to * b,
+				middle + from * a + to * b }, getOpacity(std::abs(glm::dot(toEye, m_Now.Axes[i]))));
+		}
+
+		for (int i = 0; i < 3; i++)
+		{
+			const glm::vec3 axis = size * m_Now.Axes[i];
+			const glm::vec3 neck = middle + 0.8f * axis;
+			const glm::vec3 across = glm::cross(m_Now.Axes[i], toEye);
+			const float sine = glm::length(across);
+			const glm::vec3 width = sine > 0.0f ? 0.07f * size / sine * across : glm::vec3(0.0f);
+			AddShape({ Kind::MoveAxis, i }, { middle + 0.15f * axis, neck }, { neck - width, middle + axis, neck + width }, getOpacity(sine));
+		}
+	}
+
+	// ----- Below the mouse -----
+
+	static float GetDistance(const glm::vec2& point, const glm::vec2& a, const glm::vec2& b)
+	{
+		const glm::vec2 line = b - a;
+		const float length = glm::dot(line, line);
+		const float part = length > 0.0f ? glm::clamp(glm::dot(point - a, line) / length, 0.0f, 1.0f) : 0.0f;
+		return glm::distance(point, a + part * line);
+	}
+
+	// Of a shape without dents: the point is to the right of all edges
+	static bool IsInside(const glm::vec2& point, const std::vector<glm::vec2>& area)
+	{
+		for (size_t i = 0; i < area.size(); i++)
+		{
+			if (GetSide(point, area[i], area[(i + 1) % area.size()]) <= 0.0f) return false;
+		}
+		return !area.empty();
+	}
+
+	std::optional<GizmoHandle> Gizmo::Find(const glm::vec2& mouse) const
+	{
+		std::optional<GizmoHandle> found;
+		float best = 6.0f + 0.5f * Options.Thickness;  // Nobody hits a thin line exactly
+		for (const GizmoShape& shape : m_Shapes)
+		{
+			if (IsInside(mouse, shape.Area)) return shape.Handle;
+			for (size_t i = 1; i < shape.Line.size(); i++)
+			{
+				if (const float distance = GetDistance(mouse, shape.Line[i - 1], shape.Line[i]); distance < best)
+				{
+					best = distance;
+					found = shape.Handle;
+				}
+			}
+		}
+		return found;
+	}
+
+	// ----- Dragging -----
+
+	void Gizmo::Begin(const GizmoHandle& handle, const glm::vec2& mouse)
+	{
+		const Ray ray = m_View.GetRay(mouse);
+		m_StartMouse = mouse;
+		m_Numbers.clear();
+
+		std::optional<glm::vec3> point;
+		switch (handle.What)
+		{
+			case Kind::MoveAxis:
+			{
+				const glm::vec3 axis = m_Start.Axes[handle.Axis];
+				if (const auto way = MeetLine(ray, m_Start.Middle, axis))
+					point = m_Start.Middle + *way * axis;
+				break;
+			}
+			case Kind::MovePlane:
+			case Kind::MoveView:
+				m_Normal = handle.What == Kind::MovePlane ? m_Start.Axes[handle.Axis] : m_View.Camera.GetForward();
+				point = MeetPlane(ray, m_Start.Middle, m_Normal);
+				break;
+		}
+		if (!point) return;
+		m_StartPoint = *point;
+		m_Dragged = handle;
+	}
+
+	void Gizmo::Write(Scene& scene, const Target& target, const Transform& value) const
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (registry.valid(target.Entity) && registry.all_of<Transform>(target.Entity))
+			registry.get<Transform>(target.Entity) = value;
+	}
+
+	void Gizmo::Cancel(Scene& scene)
+	{
+		for (const Target& target : m_Targets)
+			Write(scene, target, target.Start);
+		End();
+	}
+
+	void Gizmo::Drag(Scene& scene, const GizmoView& view, const glm::vec2& mouse, bool useSteps)
+	{
+		if (!m_Dragged || (mouse == m_StartMouse && m_Numbers.empty())) return;  // A click alone changes nothing
+		m_View = view;
+		const Ray ray = view.GetRay(mouse);
+		switch (m_Dragged->What)
+		{
+			case Kind::MoveAxis:
+			case Kind::MovePlane:
+			case Kind::MoveView:
+				return DragWay(scene, ray, useSteps);
+		}
+	}
+
+	void Gizmo::DragWay(Scene& scene, const Ray& ray, bool useSteps)
+	{
+		// Along each axis of the handles. If the ray does not meet them, the last good place stays
+		const glm::mat3 toAxes = glm::transpose(m_Start.Axes);
+		const int axis = m_Dragged->Axis;
+		std::array<bool, 3> isFree = { true, true, true };
+		glm::vec3 way(0.0f);
+		if (m_Dragged->What == Kind::MoveAxis)
+		{
+			isFree = { axis == 0, axis == 1, axis == 2 };
+			const auto place = MeetLine(ray, m_Start.Middle, m_Start.Axes[axis]);
+			if (!place) return;
+			way[axis] = *place - glm::dot(m_StartPoint - m_Start.Middle, m_Start.Axes[axis]);
+		}
+		else
+		{
+			const auto place = MeetPlane(ray, m_StartPoint, m_Normal);
+			if (!place) return;
+			way = toAxes * (*place - m_StartPoint);
+			if (m_Dragged->What == Kind::MovePlane)
+			{
+				isFree[axis] = false;
+				way[axis] = 0.0f;
+			}
+		}
+
+		const glm::vec3 start = Options.OnGrid ? toAxes * m_Start.Middle : glm::vec3(0.0f);
+		m_Numbers.clear();
+		for (int i = 0; i < 3; i++)
+		{
+			if (!isFree[i]) continue;
+			if (useSteps)
+				way[i] = Round(start[i] + way[i], Options.MoveStep) - start[i];
+			m_Numbers += fmt::format("{} {:.2f}  ", "XYZ"[i], way[i]);
+		}
+		m_Numbers.back() = 'm';
+
+		for (const Target& target : m_Targets)
+		{
+			Transform value = target.Start;
+			value.Position += ToParent(target.ToParent, m_Start.Axes * way);
+			Write(scene, target, value);
+		}
+	}
+
+	std::vector<glm::vec2> Gizmo::GetTrace() const
+	{
+		if (!m_Dragged) return {};
+		std::vector<glm::vec2> trace;
+		for (const glm::vec3& point : { m_Start.Middle, m_Now.Middle })
+		{
+			if (const auto pixel = m_View.ToScreen(point))
+				trace.push_back(*pixel);
+		}
+		return trace;
+	}
 }
```

This is the largest part of the chapter, so let us go through it.

**`Update()` runs once per frame** and finds what the handles belong to. `GetOutermost()` (**Chapter 69**) leaves out a child whose parent is selected too. It goes along with the parent, and would move twice otherwise.

**`m_Start` and `m_Now`** are the same until a drag begins. Then `m_Start` stays, and `m_Now` follows the object, because the handles have to be drawn where it is now.

**`GetMetersPerPixel()`** makes the handles as large as `Size` says, whether the object is near or far.

**`ToParent`** is needed for each entity with a parent. The mouse moves in the world, but a transform counts in the space of the parent (**Chapter 53**). The inverse of its matrix takes the way there. We take only 3 of the 4 columns, because a way has a direction and a length, but no place. If the parent has a scale of 0, there is no inverse, and the entity gets no handles.

**The function `ToParent()`** removes tiny numbers. Below a parent that is turned by 90 degrees, x of the world is z of the parent. But the sine and cosine of the matrix are rounded, and the x of the parent changes by a ten millionth of a meter. In a copy of a prefab, this would be a difference to the file (**Chapter 69c**), and the inspector would show `-0.000`.

**`DragWay()` treats all handles alike.** It calculates the way along the three axes, of which the handle leaves some free. An arrow has one, a square has two, and the small square in the middle has all three. Its plane is the one of the screen.

**`OnGrid`** decides what a step is. An object at 0.2 with steps of 0.5 goes to 0.7, 1.2 and so on. With `OnGrid`, it goes to 0.5 and 1.

**A click without moving changes nothing.** `m_Numbers` is empty until the mouse moves for the first time. Without this test, a single click with `OnGrid` would move the object to the next multiple.

---

## Step 3: Into the Viewport

First the colors. Red, green and blue for x, y and z are the same in almost every editor:

**Update `Editor/src/Core/Theme.h`:**

```diff
 		glm::vec3 Outline{ 1.0f, 0.6f, 0.0f };           // Around what is selected in the viewport (Chapter 71)
 		glm::vec3 Pointed{ 1.0f, 1.0f, 1.0f };           // Around what is below the mouse
 		glm::vec3 Grid{ 0.75f, 0.75f, 0.75f };             // On the ground (Chapter 71b)
+		glm::vec3 AxisX{ 0.93f, 0.27f, 0.32f };          // Handles (Chapter 71d)
+		glm::vec3 AxisY{ 0.47f, 0.78f, 0.25f };
+		glm::vec3 AxisZ{ 0.27f, 0.53f, 0.96f };

 		bool operator==(const Theme&) const = default;
 	};
```

**Update `Editor/src/Core/Theme.cpp`:**

```diff
 			.Color("Error", &Theme::Error)
 			.Color("Outline", &Theme::Outline).Help("Around what is selected in the viewport")
 			.Color("Pointed", &Theme::Pointed).Help("Around what is below the mouse in the viewport")
-			.Color("Grid", &Theme::Grid).Help("On the ground in the viewport");
+			.Color("Grid", &Theme::Grid).Help("On the ground in the viewport")
+			.Color("X Axis", &Theme::AxisX).Help("Of the handles in the viewport")
+			.Color("Y Axis", &Theme::AxisY)
+			.Color("Z Axis", &Theme::AxisZ);
 	}

 	bool ReadTheme(const std::filesystem::path& file, Theme& theme)
```

**Update `VizEngine/src/resources/editor/themes/dark.theme.json`:**

```diff
 		"Error": [1.0, 0.4, 0.349],
 		"Outline": [1.0, 0.6, 0.0],
 		"Pointed": [1.0, 1.0, 1.0],
-		"Grid": [0.75, 0.75, 0.75]
+		"Grid": [0.75, 0.75, 0.75],
+		"X Axis": [0.93, 0.27, 0.32],
+		"Y Axis": [0.47, 0.78, 0.25],
+		"Z Axis": [0.27, 0.53, 0.96]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/light.theme.json`:**

```diff
 		"Error": [0.702, 0.149, 0.118],
 		"Outline": [1.0, 0.6, 0.0],
 		"Pointed": [1.0, 1.0, 1.0],
-		"Grid": [0.75, 0.75, 0.75]
+		"Grid": [0.75, 0.75, 0.75],
+		"X Axis": [0.93, 0.27, 0.32],
+		"Y Axis": [0.47, 0.78, 0.25],
+		"Z Axis": [0.27, 0.53, 0.96]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/high contrast.theme.json`:**

```diff
 		"Error": [1.0, 0.541, 0.502],
 		"Outline": [1.0, 1.0, 0.0],
 		"Pointed": [1.0, 1.0, 1.0],
-		"Grid": [1.0, 1.0, 1.0]
+		"Grid": [1.0, 1.0, 1.0],
+		"X Axis": [1.0, 0.3, 0.3],
+		"Y Axis": [0.4, 1.0, 0.2],
+		"Z Axis": [0.35, 0.65, 1.0]
 	}
 }
```

Then the panel:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 #pragma once

 #include "Core/EditorCamera.h"
+#include "Core/Gizmo.h"
 #include "Core/Picking.h"
 #include "Core/Theme.h"
 #include "Core/ViewportIcons.h"
...
 #include <VizEngine/Renderer/RenderView.h>

 #include <map>
+#include <optional>
 #include <set>
 #include <string>
 #include <vector>
...
 		SelectingOptions Selecting;  // Chapter 71
 		IconOptions Icons;           // Chapter 71b
 		GridOptions Grid;
+		Gizmo Handles;               // Chapter 71d

 		static constexpr const char* Name = "Viewport";

...
 		void AddHelpers(const VizEngine::Scene& scene, const Visibility& visibility, const Theme& theme);

 		/** The panel itself. It also notes how large the next picture has to be. */
-		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility, const Theme& theme);

 		/** nullptr if nobody sees it (Chapter 71c). */
 		const VizEngine::RenderView* GetView() const { return m_IsVisible ? m_View : nullptr; }
...
 		// Chapter 71b
 		std::set<std::string> m_Letters;  // In the image of the icons
 		std::map<std::string, glm::vec4> m_IconAreas;
+
+		// Chapter 71d
+		GizmoView GetGizmoView() const;
+		void DrawHandles(const Theme& theme) const;
+		glm::vec2 m_Corner = glm::vec2(0.0f);  // Of the picture, in the last frame
+		glm::vec2 m_Size = glm::vec2(1.0f);
+		std::optional<GizmoHandle> m_PointedHandle;
+		bool m_WasDragging = false;  // Then letting go of the button is no click
 	};
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 	static std::string GetPlaceName(const std::string& scene)
 	{
 		return VizEngine::Paths::ToUtf8(VizEngine::Paths::Resolve(scene));
+	}
+
+	// Chapter 71d
+	static glm::vec2 ToGlm(const ImVec2& point)
+	{
+		return { point.x, point.y };
 	}

 	void ViewportPanel::Create()
...
 		// Not the time of the game, which can stand still (Chapter 63)
 		m_Camera.Update(ReadInput(scene, selection), Engine::Get().GetClock().GetUnscaledDelta());

+		// Before the picture, or the object would be one frame behind its handles (Chapter 71d)
+		if (!m_IsVisible)
+			Handles.End();
+		else if (Handles.GetDragged() && (ImGui::IsKeyPressed(ImGuiKey_Escape) || ImGui::IsMouseClicked(ImGuiMouseButton_Right)))
+			Handles.Cancel(scene);
+		else
+			Handles.Drag(scene, GetGizmoView(), ToGlm(ImGui::GetMousePos()), Handles.Options.Steps != ImGui::GetIO().KeyCtrl);
+
 		// Without a camera, the engine draws no picture for this view (Chapter 67)
 		if (m_IsVisible)
 			m_View->ActiveCamera = m_Camera.GetCamera(static_cast<float>(m_View->Width) / m_View->Height);
...
 	{
 		// It begins with a press on the picture, and ends when the button is up, wherever the cursor is
 		const ImGuiIO& io = ImGui::GetIO();
-		if (m_IsHovered && !m_IsShifting && !m_IsOrbiting && !io.KeyCtrl && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
+		const bool canBegin = m_IsHovered && !Handles.GetDragged();  // Chapter 71d
+		if (canBegin && !m_IsShifting && !m_IsOrbiting && !io.KeyCtrl && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
 		{
 			m_IsFlying = true;
 			ImGui::SetWindowFocus(Name);  // Or a text field would get the keys too
 		}
-		if (m_IsHovered && !m_IsFlying && !m_IsOrbiting && ImGui::IsMouseClicked(ImGuiMouseButton_Middle))
+		if (canBegin && !m_IsFlying && !m_IsOrbiting && ImGui::IsMouseClicked(ImGuiMouseButton_Middle))
 			m_IsShifting = true;
-		if (m_IsHovered && !m_IsFlying && !m_IsShifting && io.KeyAlt && ImGui::IsMouseClicked(ImGuiMouseButton_Left))
+		if (canBegin && !m_IsFlying && !m_IsShifting && io.KeyAlt && ImGui::IsMouseClicked(ImGuiMouseButton_Left))
 			m_IsOrbiting = true;  // Chapter 71
 		m_IsFlying = m_IsFlying && ImGui::IsMouseDown(ImGuiMouseButton_Right);
 		m_IsShifting = m_IsShifting && ImGui::IsMouseDown(ImGuiMouseButton_Middle);
...
 		m_Reason = Reason::None;
 		m_List.clear();
 		m_Pointed = entt::null;
+		Handles.End();  // Chapter 71d
 	}

 	void ViewportPanel::Ask(Reason reason, const VizEngine::PickArea& area, glm::ivec2 pixel)
...
 		ImGui::PopItemFlag();
 		m_IsHovered = ImGui::IsItemHovered();

+		// A handle comes before the object behind it (Chapter 71d)
+		m_PointedHandle = Handles.GetDragged();
+		if (!m_PointedHandle && m_IsHovered && !io.KeyAlt && !ImGui::IsMouseDown(ImGuiMouseButton_Right) && !Input::IsCursorCaptured())
+			m_PointedHandle = Handles.Find(ToGlm(io.MousePos));
+		if (ImGui::IsItemActivated())
+		{
+			if (m_PointedHandle)
+				Handles.Begin(*m_PointedHandle, ToGlm(io.MousePos));
+			m_WasDragging = Handles.GetDragged().has_value();
+		}
+
 		const ImVec2 start = io.MouseClickedPos[ImGuiMouseButton_Left];
-		const bool isRectangle = !m_IsOrbiting && ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f);
+		const bool isRectangle = !m_IsOrbiting && !m_WasDragging && ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f);
 		if (ImGui::IsItemActive() && isRectangle)
 		{
 			const ImVec2 end = ImClamp(io.MousePos, corner, corner + size);
...
 		}
 		if (ImGui::IsItemActivated())
 			m_WasOrbiting = m_IsOrbiting || io.KeyAlt;
-		if (ImGui::IsItemDeactivated() && !m_WasOrbiting)
+		if (ImGui::IsItemDeactivated() && m_WasDragging)
+			Handles.End();
+		else if (ImGui::IsItemDeactivated() && !m_WasOrbiting)
 		{
 			if (ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f))
 			{
...
 			else
 				Ask(Reason::Click, around(pixel), pixel);
 		}
-		else if (m_IsHovered && io.KeyCtrl && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
+		else if (m_IsHovered && io.KeyCtrl && ImGui::IsMouseClicked(ImGuiMouseButton_Right) && !ImGui::IsItemActive())
 			Ask(Reason::List, { pixel.x, pixel.y, 1, 1, true }, pixel);

 		// While the mouse moves, and nobody waits for something else
-		const bool isPointing = Selecting.ShowPointed && m_IsHovered && !ImGui::IsAnyMouseDown() && !Input::IsCursorCaptured();
+		const bool isPointing = Selecting.ShowPointed && m_IsHovered && !m_PointedHandle && !ImGui::IsAnyMouseDown() && !Input::IsCursorCaptured();
 		if (!isPointing)
 			m_Pointed = entt::null;
 		else if (!m_View->IsWaiting() && (io.MouseDelta.x != 0.0f || io.MouseDelta.y != 0.0f || pixel != m_Pixel))
...
 		ImGui::EndPopup();
 	}

-	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility)
+	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility, const Theme& theme)
 	{
 		m_IsVisible = m_IsHovered = false;
 		if (!isOpen) return;
...
 				const ImVec2 corner = ImGui::GetCursorScreenPos();
 				Engine::Get().GetUIManager().Image(
 					reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), size.x, size.y);
+				m_Corner = ToGlm(corner);
+				m_Size = ToGlm(size);
+				Handles.Update(scene, selection, m_View->Hidden, GetGizmoView());  // Chapter 71d
 				HandleMouse(corner, size);  // Chapter 71
+				DrawHandles(theme);
 				DrawIsolation(corner, size, visibility);
 			}
 			DrawOverlay(scene);
...
 		}
 		ImGui::End();
 		ImGui::PopStyleVar();
+	}
+
+	// ----- Handles (Chapter 71d) -----
+
+	GizmoView ViewportPanel::GetGizmoView() const
+	{
+		return { m_Camera.GetCamera(m_Size.x / m_Size.y), m_Corner, m_Size };
+	}
+
+	// Into the list of ImGui, over the picture. So nothing hides them, and they are sharp at each resolution
+	void ViewportPanel::DrawHandles(const Theme& theme) const
+	{
+		const auto toColor = [](const glm::vec3& color, float opacity)
+		{
+			return ImGui::ColorConvertFloat4ToU32(ImVec4(color.r, color.g, color.b, opacity));
+		};
+		const std::vector<GizmoShape>& shapes = Handles.GetShapes();
+		ImDrawList* list = ImGui::GetWindowDrawList();
+		const ImVec2 corner(m_Corner.x, m_Corner.y), end(m_Corner.x + m_Size.x, m_Corner.y + m_Size.y);
+		list->PushClipRect(corner, end, true);
+		for (auto shape = shapes.rbegin(); shape != shapes.rend(); ++shape)
+		{
+			using Kind = GizmoHandle::Kind;
+			const Kind kind = shape->Handle.What;
+			const bool hasAxis = kind != Kind::MoveView;
+			const bool isPointed = m_PointedHandle == shape->Handle;
+			const glm::vec3 axes[] = { theme.AxisX, theme.AxisY, theme.AxisZ };
+			const glm::vec3 color = isPointed ? theme.Pointed : hasAxis ? axes[shape->Handle.Axis] : glm::vec3(0.7f);
+			float opacity = shape->Opacity;
+			if (Handles.GetDragged() && !isPointed)
+				opacity *= 0.25f;
+
+			list->AddPolyline(reinterpret_cast<const ImVec2*>(shape->Line.data()), static_cast<int>(shape->Line.size()),
+				toColor(color, opacity), ImDrawFlags_None, Handles.Options.Thickness);
+			list->AddConvexPolyFilled(reinterpret_cast<const ImVec2*>(shape->Area.data()), static_cast<int>(shape->Area.size()),
+				toColor(color, kind == Kind::MovePlane ? 0.5f * opacity : opacity));
+		}
+
+		if (Handles.GetDragged() && !Handles.GetNumbers().empty())
+		{
+			const std::vector<glm::vec2> trace = Handles.GetTrace();
+			list->AddPolyline(reinterpret_cast<const ImVec2*>(trace.data()), static_cast<int>(trace.size()), IM_COL32(255, 255, 255, 180), ImDrawFlags_None, 1.0f);
+			if (Handles.Options.ShowNumbers)
+			{
+				const std::string& text = Handles.GetNumbers();
+				const ImVec2 padding = ImGui::GetStyle().FramePadding;
+				const ImVec2 size = ImGui::CalcTextSize(text.c_str()) + 2.0f * padding;
+				const float em = ImGui::GetFontSize();
+				const ImVec2 place = ImClamp(ImGui::GetMousePos() + ImVec2(em, em), corner, ImMax(corner, end - size));
+				list->AddRectFilled(place, place + size, IM_COL32(0, 0, 0, 170), 4.0f);
+				list->AddText(place + padding, IM_COL32_WHITE, text.c_str());
+			}
+		}
+		list->PopClipRect();
 	}

 	// Nobody should look for objects that are gone only because of a key (Chapter 71c)
```

**The drag happens in `Update()`, the drawing in `Draw()`.** `Update()` runs before the picture of the scene is made. If the drag were in `Draw()`, the picture would show the object where it was one frame ago, and its handles where it is now. With a fast mouse, you would see a gap between them.

**ImGui draws the handles**, not our renderer. So they lie over the picture and nothing hides them. They are sharp even if the picture has only half of the pixels (**Chapter 67c**).

**The handle comes first.** The picture is a large invisible button (**Chapter 71**). When it is pressed, we look for a handle there. If there is one, `m_WasDragging` makes sure that letting go is neither a click nor the end of a rectangle.

**The history needs no change.** It waits as long as a widget is active (**Chapter 70e**), and our button is active until you let go. So each drag is one step, however long it takes.

**`Handles.End()`** stands in `ForgetEntities()` too. After a new build of the game, the scene comes again with new entities, and nobody may drag the old ones.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_ResetLayout |= m_Layouts.DrawMenu(m_Open);
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c).
 		// ImGui would also run it behind a popup that waits for an answer (Chapter 67e)
-		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal())
+		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal()
+			&& !m_Viewport.Handles.GetDragged())  // Chapter 71d
 			RunShortcuts(m_Commands);
 		PlacePanels();
 		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
 		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
-		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility);
+		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Appearance.GetTheme());
 		m_Console.Draw(m_Open.Console, m_Appearance);
 		m_History.Draw(m_Open.History, m_SceneFiles);
 		const VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
```

**No keys during a drag.** Delete would remove the object that you hold.

Build and start the editor. Click on an object, and take one of its arrows. The row of buttons in the picture comes in the next step:

![The duck floats beside the box. The green arrow is white, the other handles are weak, a thin line leads down to where the duck was, and a label at the mouse says how far it is](../images/71d-drag.png)

---

## Step 4: Tools and a Toolbar

There are two choices now, World or Own axes and the place of the middle, and more tools will come. They need keys, a menu, and buttons above the picture. That sounds like three lists. But since **Chapter 67b**, a command knows its name, its key, what it does and if it is on. A button needs only one more thing:

**Update `Editor/src/Commands.h`:**

```diff
 		// Chapter 70e
 		std::function<std::string()> Label = {};  // For the menu, instead of the name
 		bool Repeats = false;             // While the keys are held. Never while the user holds something else
+
+		std::function<std::string()> Icon = {};  // For the toolbar (Chapter 71d)
 	};

 	/** The keys for a text such as "Ctrl+Shift+S", or 0 if it makes no sense (Chapter 67c). */
...
 	/** All commands of one menu, inside of a menu or popup that is open (Chapter 69b). */
 	void DrawMenuItems(const std::vector<Command>& commands, const std::string& menu);

+	/** The commands of one menu that have an icon, as buttons in a row (Chapter 71d). */
+	void DrawToolbar(const std::vector<Command>& commands, const std::string& menu);
+
 	/** Run the commands whose keys were pressed, whichever panel has the focus. */
 	void RunShortcuts(const std::vector<Command>& commands);
 }
```

**Update `Editor/src/Commands.cpp`:**

```diff
 		ImGui::EndMainMenuBar();
 	}

+	void DrawToolbar(const std::vector<Command>& commands, const std::string& menu)
+	{
+		for (const Command& command : commands)
+		{
+			if (command.Menu != menu || !command.Icon) continue;
+			const bool isOn = command.IsOn && command.IsOn();
+			ImGui::PushStyleColor(ImGuiCol_Button, isOn ? ImGui::GetStyleColorVec4(ImGuiCol_ButtonActive) : ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
+			if (ImGui::Button((command.Icon() + "###" + command.Name).c_str()))
+				command.Run();
+			ImGui::PopStyleColor();
+			const std::string name = command.Label ? command.Label() : command.Name;
+			ImGui::SetItemTooltip("%s", (command.Keys.empty() ? name : name + " (" + command.Keys + ")").c_str());
+			ImGui::SameLine(0.0f, 0.25f * ImGui::GetStyle().ItemSpacing.x);
+		}
+	}
+
 	void RunShortcuts(const std::vector<Command>& commands)
 	{
 		for (const Command& command : commands)
```

**A new command with an icon is in the menu and in the toolbar**, and its key can be changed in the preferences. You will see in the next two steps that a new tool is one line.

**`###`** separates what a button shows from its name inside of ImGui. The icon can change, and it is still the same button.

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* Bulb = "\xEF\x83\xAB";        // f0eb lightbulb
 	inline constexpr const char* Camera = "\xEF\x80\xBD";      // f03d video
 	inline constexpr const char* Circle = "\xEF\x86\x92";      // f192 circle-dot
+	inline constexpr const char* Common = "\xEF\x89\x87";      // f247 object-group
 	inline constexpr const char* Component = "\xEF\x84\xAE";   // f12e puzzle-piece
 	inline constexpr const char* Cube = "\xEF\x86\xB2";        // f1b2 cube
 	inline constexpr const char* Cubes = "\xEF\x86\xB3";       // f1b3 cubes
 	inline constexpr const char* Eye = "\xEF\x81\xAE";         // f06e eye
 	inline constexpr const char* EyeOff = "\xEF\x81\xB0";      // f070 eye-slash
+	inline constexpr const char* Globe = "\xEF\x82\xAC";       // f0ac globe
 	inline constexpr const char* Grip = "\xEF\x96\x8E";        // f58e grip-vertical
 	inline constexpr const char* Link = "\xEF\x83\x81";        // f0c1 link
 	inline constexpr const char* Lock = "\xEF\x80\xA3";        // f023 lock
 	inline constexpr const char* LockOpen = "\xEF\x8F\x81";    // f3c1 lock-open
+	inline constexpr const char* Magnet = "\xEF\x81\xB6";      // f076 magnet
 	inline constexpr const char* Menu = "\xEF\x85\x82";        // f142 ellipsis-vertical
+	inline constexpr const char* Move = "\xEF\x82\xB2";        // f0b2 up-down-left-right
 	inline constexpr const char* Options = "\xEF\x87\x9E";     // f1de sliders
 	inline constexpr const char* Remove = "\xEF\x80\x8D";      // f00d xmark
 	inline constexpr const char* Reset = "\xEF\x83\xA2";       // f0e2 arrow-rotate-left
+	inline constexpr const char* Scale = "\xEF\x90\xA4";       // f424 up-right-and-down-left-from-center
+	inline constexpr const char* Select = "\xEF\x89\x85";      // f245 arrow-pointer
 	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
 	inline constexpr const char* Sun = "\xEF\x86\x85";         // f185 sun
 	inline constexpr const char* Target = "\xEF\x81\x9B";      // f05b crosshairs
+	inline constexpr const char* Turn = "\xEF\x8B\xB1";        // f2f1 rotate
 }
```

**Update `Editor/src/EditorApp.h`:**

```diff

 	private:
 		void AddCommands();
+		void AddTools();  // Chapter 71d
 		void LoadPreferences();
 		void ApplyRendering();
 		void UpdateIdle();
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 // Editor/src/EditorApp.cpp

 #include "EditorApp.h"
+#include "Icons.h"

 #include <VizEngine/Core/Input.h>
 #include <VizEngine/Core/SceneRuntime.h>
...
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
 		m_Entities.AddCommands(m_Commands);
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
+		AddTools();  // Chapter 71d
 		addSwitch("View", "Grid", "G", m_Viewport.Grid.Show);  // Chapter 71b
 		addSwitch("View", "Icons", "", m_Viewport.Icons.Show);
 		addSwitch("View", "All Shapes", "Ctrl+L", m_Viewport.Options.ShowShapes);
...
 		addSwitch("Window", HistoryPanel::Name, "", m_Open.History);
 		addSwitch("Window", StatisticsPanel::Name, "", m_Open.Statistics);  // Chapter 71c
 		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
+	}
+
+	// Chapter 71d
+	void EditorApp::AddTools()
+	{
+		GizmoOptions& options = m_Viewport.Handles.Options;
+		const auto addTool = [&](const char* name, const char* keys, const char* icon, int tool)
+		{
+			m_Commands.push_back({ "Tool", name, keys, [&options, tool] { options.Tool = tool; }, [&options, tool] { return options.Tool == tool; } });
+			m_Commands.back().Icon = [icon] { return icon; };
+		};
+		addTool("Select", "Q", Icons::Select, GizmoOptions::Select);
+		addTool("Move", "W", Icons::Move, GizmoOptions::Move);
+
+		// Each time, the next one. The button says which one it is
+		const auto addChoice = [&](const char* name, const char* keys, int& value, std::vector<std::pair<const char*, const char*>> choices)
+		{
+			Command command{ "Tool", name, keys, [&value, count = static_cast<int>(choices.size())] { value = (value + 1) % count; } };
+			command.Label = [&value, name, choices] { return std::string(name) + ": " + choices[value].second; };
+			command.Icon = [&value, choices] { return std::string(choices[value].first) + " " + choices[value].second; };
+			m_Commands.push_back(std::move(command));
+		};
+		addChoice("Axes", "X", options.Axes, { { Icons::Globe, "World" }, { Icons::Cube, "Own" } });
+		addChoice("Middle", "C", options.Middle, { { Icons::Common, "Common" }, { Icons::Circle, "Main" } });
+		m_Commands.push_back({ "Tool", "Steps", "", [&options] { options.Steps = !options.Steps; }, [&options] { return options.Steps; } });
+		m_Commands.back().Icon = [] { return Icons::Magnet; };
 	}

 	// Chapter 67c
...
 		PlacePanels();
 		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
 		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
-		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Appearance.GetTheme());
+		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Commands, m_Appearance.GetTheme());
 		m_Console.Draw(m_Open.Console, m_Appearance);
 		m_History.Draw(m_Open.History, m_SceneFiles);
 		const VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
```

**`addChoice()`** goes to the next value each time. The menu shows the current one, with `Label` from **Chapter 70e**.

The options get their names for the preferences:

**Update `Editor/src/Core/Gizmo.h`:**

```diff
 #include <optional>
 #include <string>
 #include <vector>
+
+namespace VizEngine { class FieldFile; }

 namespace Editor
 {
...
 		float Size = 90.0f;       // Pixels
 		float Thickness = 3.0f;
 		bool ShowNumbers = true;
+		bool ShowToolbar = true;
 	};
+
+	void DescribeGizmoOptions(VizEngine::FieldFile& file, GizmoOptions& options);

 	struct GizmoHandle
 	{
```

**Update `Editor/src/Core/Gizmo.cpp`:**

```diff
 // Editor/src/Core/Gizmo.cpp

 #include "Gizmo.h"
+
+#include <VizEngine/Core/FieldFile.h>

 #include <spdlog/fmt/fmt.h>

...
 		}
 		return trace;
 	}
+
+	void DescribeGizmoOptions(VizEngine::FieldFile& file, GizmoOptions& options)
+	{
+		file.AddGroup("Handles", options)
+			.Choice("Tool", &GizmoOptions::Tool, { "Select", "Move" })
+			.Choice("Axes", &GizmoOptions::Axes, { "World", "Own" }).Help("Own: those of the entity that was selected last.")
+			.Choice("Middle", &GizmoOptions::Middle, { "Common", "Main" }).Help("Where the handles of several entities are: in their common middle, or at the one that was selected last")
+			.Field("Steps", &GizmoOptions::Steps).Help("Ctrl does the opposite while you drag")
+			.Field("Step for Moving", &GizmoOptions::MoveStep, { 0.01f, 10.0f }).Help("Meters")
+			.Field("Steps on a Grid", &GizmoOptions::OnGrid).Help("Move to places that are multiples of the step. Otherwise the steps count from where the drag starts")
+			.Field("Size", &GizmoOptions::Size, { 40.0f, 250.0f }).Help("Pixels")
+			.Field("Thickness", &GizmoOptions::Thickness, { 1.0f, 8.0f }).Help("Pixels")
+			.Field("Numbers", &GizmoOptions::ShowNumbers).Help("Next to the mouse during a drag")
+			.Field("Toolbar", &GizmoOptions::ShowToolbar).Help("Above the picture");
+	}
 }
```

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff

 namespace Editor
 {
+	struct Command;
+
 	// Chapter 67c
 	struct ViewportOptions
 	{
...
 		void AddHelpers(const VizEngine::Scene& scene, const Visibility& visibility, const Theme& theme);

 		/** The panel itself. It also notes how large the next picture has to be. */
-		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility, const Theme& theme);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility,
+			const std::vector<Command>& commands, const Theme& theme);

 		/** nullptr if nobody sees it (Chapter 71c). */
 		const VizEngine::RenderView* GetView() const { return m_IsVisible ? m_View : nullptr; }
...

 	private:
 		CameraInput ReadInput(const VizEngine::Scene& scene, const Selection& selection);
-		void DrawOverlay(const VizEngine::Scene& scene) const;
+		void DrawOverlay(const VizEngine::Scene& scene, const ImVec2& place) const;
 		void DrawIsolation(const ImVec2& corner, const ImVec2& size, Visibility& visibility);  // Chapter 71c
 		void UpdateIcons(const VizEngine::Scene& scene, const Theme& theme);  // Chapter 71b

...

 		// Chapter 71d
 		GizmoView GetGizmoView() const;
+		void DrawTools(const std::vector<Command>& commands);
 		void DrawHandles(const Theme& theme) const;
 		glm::vec2 m_Corner = glm::vec2(0.0f);  // Of the picture, in the last frame
 		glm::vec2 m_Size = glm::vec2(1.0f);
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 // Editor/src/Panels/ViewportPanel.cpp

+#define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
 #include "ViewportPanel.h"
+#include "Commands.h"
 #include "Core/IconImage.h"
 #include "Core/SceneStatistics.h"
 #include "HierarchyPanel.h"
...
 #include <VizEngine/Core/Input.h>
 #include <VizEngine/Core/Paths.h>
 #include <VizEngine/Engine.h>
+#include <VizEngine/GUI/Inspector.h>
 #include <VizEngine/GUI/UIManager.h>
 #include <VizEngine/OpenGL/Texture.h>
 #include <VizEngine/Renderer/EntityShapes.h>
 #include <VizEngine/Renderer/SceneRenderer.h>

-#define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
 #include <imgui.h>
 #include <imgui_internal.h>  // Items without keyboard
 #include <spdlog/fmt/fmt.h>
...
 		ImGui::EndPopup();
 	}

-	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility, const Theme& theme)
+	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility,
+		const std::vector<Command>& commands, const Theme& theme)
 	{
 		m_IsVisible = m_IsHovered = false;
 		if (!isOpen) return;

 		// The picture goes up to the edge
 		ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0.0f, 0.0f));
-		if (ImGui::Begin(Name, &isOpen, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse))
-		{
+		const bool isShown = ImGui::Begin(Name, &isOpen, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
+		ImGui::PopStyleVar();  // Not for popups and help
+		if (isShown)
+		{
+			if (Handles.Options.ShowToolbar)
+				DrawTools(commands);  // Chapter 71d
+			const ImVec2 corner = ImGui::GetCursorScreenPos();
+
 			// ImGui has its own unit of length. On some systems, it is several pixels
 			const ImVec2 size = ImGui::GetContentRegionAvail();
 			const ImVec2 pixels = ImGui::GetIO().DisplayFramebufferScale;
...
 			// It was made for the size of the last frame, and there is none in the first one
 			if (m_IsVisible && m_View->Picture)
 			{
-				const ImVec2 corner = ImGui::GetCursorScreenPos();
 				Engine::Get().GetUIManager().Image(
 					reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), size.x, size.y);
 				m_Corner = ToGlm(corner);
...
 				DrawHandles(theme);
 				DrawIsolation(corner, size, visibility);
 			}
-			DrawOverlay(scene);
-			ImGui::PopStyleVar();  // Not for the popup
+			DrawOverlay(scene, corner);
 			DrawList(scene, selection);
-			ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0.0f, 0.0f));
 		}
 		ImGui::End();
+	}
+
+	// ----- Handles (Chapter 71d) -----
+
+	GizmoView ViewportPanel::GetGizmoView() const
+	{
+		return { m_Camera.GetCamera(m_Size.x / m_Size.y), m_Corner, m_Size };
+	}
+
+	void ViewportPanel::DrawTools(const std::vector<Command>& commands)
+	{
+		// The panel has no padding, and the picture begins right below the row
+		const ImVec2 padding = 0.5f * ImGui::GetStyle().FramePadding;
+		ImGui::SetCursorPos(ImGui::GetCursorPos() + padding);
+		ImGui::PushStyleVarY(ImGuiStyleVar_ItemSpacing, padding.y);
+		DrawToolbar(commands, "Tool");
+		const bool isClicked = ImGui::Button(Editor::Icons::Options);
 		ImGui::PopStyleVar();
-	}
-
-	// ----- Handles (Chapter 71d) -----
-
-	GizmoView ViewportPanel::GetGizmoView() const
-	{
-		return { m_Camera.GetCamera(m_Size.x / m_Size.y), m_Corner, m_Size };
+		if (isClicked)
+			ImGui::OpenPopup("Handles");
+		ImGui::SetItemTooltip("Options, also in the preferences");
+		if (ImGui::BeginPopup("Handles"))
+		{
+			VizEngine::FieldFile fields{ std::filesystem::path() };  // Only for the names, as in the hierarchy
+			DescribeGizmoOptions(fields, Handles.Options);
+			for (const VizEngine::ComponentField& field : fields.GetGroups()[0].Type.Fields)
+			{
+				ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
+				VizEngine::DrawField(Engine::Get().GetUIManager(), field, field.Get(&Handles.Options));
+			}
+			ImGui::EndPopup();
+		}
 	}

 	// Into the list of ImGui, over the picture. So nothing hides them, and they are sharp at each resolution
...
 			visibility.StopIsolating();
 	}

-	void ViewportPanel::DrawOverlay(const VizEngine::Scene& scene) const
+	void ViewportPanel::DrawOverlay(const VizEngine::Scene& scene, const ImVec2& place) const
 	{
 		std::string text;
 		if (Options.ShowOverlay)
 		{
 			const float rate = ImGui::GetIO().Framerate;
-			const glm::vec3& place = m_Camera.Place.Position;
+			const glm::vec3& camera = m_Camera.Place.Position;
 			if (Options.ShowFrameTime) text += fmt::format("Frame {:.1f} ms, {:.0f} per second\n", 1000.0f / rate, rate);
 			if (Options.ShowGPUTime) text += fmt::format("GPU {:.2f} ms\n", m_View->Timer.GetTotalMilliseconds());
 			if (Options.ShowSize) text += fmt::format("Picture {} x {}\n", m_View->Width, m_View->Height);
-			if (Options.ShowCamera) text += fmt::format("Camera {:.1f}, {:.1f}, {:.1f}\n", place.x, place.y, place.z);
+			if (Options.ShowCamera) text += fmt::format("Camera {:.1f}, {:.1f}, {:.1f}\n", camera.x, camera.y, camera.z);
 			// Chapter 71c
 			if (Options.ShowDrawn) text += fmt::format("{} draw calls, {} triangles\n", FormatCount(m_View->Drawn.Calls), FormatCount(m_View->Drawn.Triangles));
 			if (Options.ShowObjects) text += fmt::format("{} of {} objects\n", FormatCount(m_View->VisibleObjects.size()), FormatCount(Engine::Get().GetSceneRenderer().GetObjectCount()));
...
 		if (text.empty()) return;
 		text.pop_back();  // The last end of a line

-		// Below the title of the panel, on a dark ground, because the scene can have any color
+		// At the corner of the picture, on a dark ground, because the scene can have any color
 		const float padding = 0.5f * ImGui::GetFontSize();
-		const ImVec2 corner = ImGui::GetWindowPos() + ImVec2(padding, ImGui::GetFrameHeight() + padding);
+		const ImVec2 corner = place + ImVec2(padding, padding);
 		const ImVec2 size = ImGui::CalcTextSize(text.c_str());
 		ImDrawList* list = ImGui::GetWindowDrawList();
 		list->AddRectFilled(corner, corner + size + ImVec2(2.0f * padding, 2.0f * padding), IM_COL32(0, 0, 0, 150), 4.0f);
...
 			.Field("Height", &GridOptions::Height, { -10.0f, 10.0f })
 			.Field("Opacity", &GridOptions::Opacity, { 0.05f, 1.0f })
 			.Field("Distance", &GridOptions::Distance, { 10.0f, 1000.0f }).Help("Meters from the camera to the end of the grid");
+		DescribeGizmoOptions(file, Handles.Options);  // Chapter 71d
 	}
 }
```

**The toolbar stands above the picture, not on it.** On the picture, it would cover the overlay (**Chapter 67c**), and a handle below it could not be taken.

**`PopStyleVar()`** comes right after `Begin()` now. Only the panel should be without a border, not the popups and the help that open from it.

**`#define IMGUI_DEFINE_MATH_OPERATORS`** has to stand before the first `imgui.h`. `Commands.h` includes it, so the line moves to the top.

---

## Step 5: Turning

A ring stands for a plane again. The mouse meets it at some place, and the angle between this place and the start is the rotation:

**Update `Editor/src/Core/Gizmo.h`:**

```diff
 	/** Where the ray meets the plane. Empty if it is behind the ray, or almost parallel. */
 	std::optional<glm::vec3> MeetPlane(const Ray& ray, const glm::vec3& point, const glm::vec3& normal);

+	/** The angles of a rotation. One rotation has many, so these are the ones closest to the others (Chapter 53). */
+	glm::vec3 GetClosestAngles(const glm::mat3& rotation, const glm::vec3& others);
+
 	// =========================================================================
 	// Handles
 	// =========================================================================

 	struct GizmoOptions
 	{
-		enum { Select, Move };
+		enum { Select, Move, Turn };
 		enum { World, Own };
-		enum { Common, Main };
+		enum { Common, Each, Main };

 		int Tool = Move;
 		int Axes = World;
...

 		bool Steps = false;       // Ctrl does the opposite
 		float MoveStep = 0.5f;    // Meters
+		float TurnStep = 15.0f;   // Degrees
 		bool OnGrid = false;      // To multiples of the step, instead of steps from the start

 		float Size = 90.0f;       // Pixels
...

 	struct GizmoHandle
 	{
-		enum class Kind { MoveAxis, MovePlane, MoveView };
+		enum class Kind { MoveAxis, MovePlane, MoveView, TurnAxis, TurnView };
 		Kind What = Kind::MoveAxis;
 		int Axis = 0;  // 0 to 2: x, y, z. Of a plane, the axis that is not in it

...
 			entt::entity Entity = entt::null;
 			VizEngine::Transform Start;
 			glm::vec3 Place = glm::vec3(0.0f);         // In the world
+			glm::mat3 Axes = glm::mat3(1.0f);          // In the world
 			glm::mat3 ToParent = glm::mat3(1.0f);      // From a way in the world to one in its parent
+			glm::mat3 ParentAxes = glm::mat3(1.0f);
+			glm::vec3 Angles = glm::vec3(0.0f);        // Of the last frame. The next ones are close to them
 		};

 		struct Placement
...

 		void AddShapes();
 		void AddShape(const GizmoHandle& handle, const std::vector<glm::vec3>& line, const std::vector<glm::vec3>& area, float opacity = 1.0f);
+		std::vector<glm::vec3> GetRing(const glm::vec3& normal, float radius) const;
 		void Write(VizEngine::Scene& scene, const Target& target, const VizEngine::Transform& value) const;

 		void DragWay(VizEngine::Scene& scene, const Ray& ray, bool useSteps);
+		void DragAngle(VizEngine::Scene& scene, const Ray& ray, const glm::vec2& mouse, bool useSteps);

 		std::vector<Target> m_Targets;
 		Placement m_Start;
...
 		std::optional<GizmoHandle> m_Dragged;
 		glm::vec2 m_StartMouse = glm::vec2(0.0f);
 		glm::vec3 m_StartPoint = glm::vec3(0.0f);        // On the handle
-		glm::vec3 m_Normal = glm::vec3(0.0f);            // Of the plane
+		glm::vec3 m_Normal = glm::vec3(0.0f);            // Of the plane, or of the ring
+		glm::vec2 m_PixelsPerRadian = glm::vec2(0.0f);   // Only of a ring that we see from the side
+		float m_LastAngle = 0.0f;
+		float m_Angle = 0.0f;                            // Added up, because it can be more than half a turn
 		std::string m_Numbers;
 	};
 }
```

**Update `Editor/src/Core/Gizmo.cpp`:**

```diff

 #include <VizEngine/Core/FieldFile.h>

+#include <gtc/constants.hpp>
+#include <gtc/matrix_transform.hpp>
 #include <spdlog/fmt/fmt.h>

 #include <algorithm>
...
 		return ray.Origin + distance * ray.Direction;
 	}

+	glm::vec3 GetClosestAngles(const glm::mat3& rotation, const glm::vec3& others)
+	{
+		glm::vec3 first = Transform::FromMatrix(glm::mat4(rotation)).Rotation;
+		// Straight up or down, yaw and roll turn around the same axis. Then the roll stays as it is
+		if (std::abs(rotation[2].y) > 1.0f - 1e-7f)
+		{
+			first.y += (first.x > 0.0f ? 1.0f : -1.0f) * (others.z - first.z);
+			first.z = others.z;
+		}
+		// Look over the top, turn around and roll back: the same rotation again
+		const float half = glm::pi<float>(), full = glm::two_pi<float>();
+		glm::vec3 second(half - first.x, first.y + half, first.z + half);
+		for (glm::vec3* angles : { &first, &second })
+			*angles += full * glm::round((others - *angles) / full);
+
+		glm::vec3 closest = glm::distance(first, others) <= glm::distance(second, others) ? first : second;
+		for (int i = 0; i < 3; i++)
+		{
+			if (std::abs(closest[i] - others[i]) < 1e-5f)
+				closest[i] = others[i];  // Only rounded
+		}
+		return closest;
+	}
+
 	// ----- Where the handles are -----

 	static float Round(float value, float step)
...
 			const glm::mat3 parentWorld = parent != entt::null ? glm::mat3(scene.ComputeWorldMatrix(parent)) : glm::mat3(1.0f);
 			if (std::abs(glm::determinant(parentWorld)) < 1e-20f) continue;  // A scale of 0. There is no way back
 			targets.push_back({ entity, registry.get<Transform>(entity), glm::vec3(scene.ComputeWorldMatrix(entity)[3]),
-				glm::inverse(parentWorld) });
+				GetWorldAxes(scene, entity), glm::inverse(parentWorld), GetWorldAxes(scene, parent),
+				registry.get<Transform>(entity).Rotation });
 		}
 		if (targets.empty())
 		{
...
 		m_Shapes.push_back(std::move(shape));
 	}

+	// Only the half towards us, or the back would hide the front. From straight above, it is the whole ring
+	std::vector<glm::vec3> Gizmo::GetRing(const glm::vec3& normal, float radius) const
+	{
+		const glm::vec3 toEye = glm::normalize(m_View.Camera.GetPosition() - m_Now.Middle);
+		glm::vec3 front = toEye - glm::dot(toEye, normal) * normal;
+		const float tilt = glm::length(front);
+		front = tilt > 1e-3f ? front / tilt
+			: glm::normalize(glm::cross(normal, std::abs(normal.y) < 0.9f ? glm::vec3(0.0f, 1.0f, 0.0f) : glm::vec3(1.0f, 0.0f, 0.0f)));
+		const glm::vec3 side = glm::cross(normal, front);
+		const float end = tilt > 0.1f ? std::acos(-0.1f / tilt) : glm::pi<float>();
+
+		std::vector<glm::vec3> points;
+		constexpr int count = 64;
+		for (int i = 0; i <= count; i++)
+		{
+			const float angle = end * (2.0f * i / count - 1.0f);
+			points.push_back(m_Now.Middle + radius * (std::cos(angle) * front + std::sin(angle) * side));
+		}
+		return points;
+	}
+
 	void Gizmo::AddShapes()
 	{
-		if (Options.Tool != GizmoOptions::Move) return;
+		const bool isMoving = Options.Tool == GizmoOptions::Move;
+		const bool isTurning = Options.Tool == GizmoOptions::Turn;

 		const glm::vec3 middle = m_Now.Middle;
 		const float size = m_Now.Size;
...
 		// Gone at 10 degrees, where one pixel is many meters. Whole at 20 degrees
 		const auto getOpacity = [](float sine) { return glm::smoothstep(0.17f, 0.34f, sine); };

-		AddShape({ Kind::MoveView }, {}, getSquare(middle, 0.08f));
-
-		for (int i = 0; i < 3; i++)
+		if (isMoving)
+			AddShape({ Kind::MoveView }, {}, getSquare(middle, 0.08f));
+
+		for (int i = 0; i < 3 && isMoving; i++)
 		{
 			const glm::vec3 a = size * m_Now.Axes[(i + 1) % 3], b = size * m_Now.Axes[(i + 2) % 3];
 			const float from = 0.3f, to = 0.5f;
...
 				middle + from * a + to * b }, getOpacity(std::abs(glm::dot(toEye, m_Now.Axes[i]))));
 		}

-		for (int i = 0; i < 3; i++)
+		for (int i = 0; i < 3 && isMoving; i++)
 		{
 			const glm::vec3 axis = size * m_Now.Axes[i];
 			const glm::vec3 neck = middle + 0.8f * axis;
...
 			const glm::vec3 width = sine > 0.0f ? 0.07f * size / sine * across : glm::vec3(0.0f);
 			AddShape({ Kind::MoveAxis, i }, { middle + 0.15f * axis, neck }, { neck - width, middle + axis, neck + width }, getOpacity(sine));
 		}
+		for (int i = 0; i < 3 && isTurning; i++)
+			AddShape({ Kind::TurnAxis, i }, GetRing(m_Now.Axes[i], size), {});
+		if (isTurning)
+			AddShape({ Kind::TurnView }, GetRing(toEye, 1.2f * size), {});
 	}

 	// ----- Below the mouse -----
...
 	void Gizmo::Begin(const GizmoHandle& handle, const glm::vec2& mouse)
 	{
 		const Ray ray = m_View.GetRay(mouse);
+		const glm::vec3 toEye = glm::normalize(m_View.Camera.GetPosition() - m_Start.Middle);
 		m_StartMouse = mouse;
 		m_Numbers.clear();
+		m_LastAngle = m_Angle = 0.0f;
+		m_PixelsPerRadian = glm::vec2(0.0f);

 		std::optional<glm::vec3> point;
 		switch (handle.What)
...
 				m_Normal = handle.What == Kind::MovePlane ? m_Start.Axes[handle.Axis] : m_View.Camera.GetForward();
 				point = MeetPlane(ray, m_Start.Middle, m_Normal);
 				break;
+			case Kind::TurnAxis:
+			case Kind::TurnView:
+			{
+				m_Normal = handle.What == Kind::TurnAxis ? m_Start.Axes[handle.Axis] : toEye;
+				if (std::abs(glm::dot(m_Normal, toEye)) >= 0.25f)
+				{
+					point = MeetPlane(ray, m_Start.Middle, m_Normal);
+					break;
+				}
+				// Almost from the side, the ring is a line on the screen. Then the way along this line counts
+				float best = 0.0f;
+				for (const glm::vec3& place : GetRing(m_Normal, m_Start.Size))
+				{
+					const auto pixel = m_View.ToScreen(place);
+					if (!pixel || (point && glm::distance(*pixel, mouse) >= best)) continue;
+					best = glm::distance(*pixel, mouse);
+					point = place;
+				}
+				if (!point) break;
+				const float little = 0.01f;  // Radians
+				const auto from = m_View.ToScreen(*point);
+				const auto to = m_View.ToScreen(*point + little * glm::cross(m_Normal, *point - m_Start.Middle));
+				if (to)
+					m_PixelsPerRadian = (*to - *from) / little;
+				break;
+			}
 		}
 		if (!point) return;
 		m_StartPoint = *point;
...
 			case Kind::MovePlane:
 			case Kind::MoveView:
 				return DragWay(scene, ray, useSteps);
+			case Kind::TurnAxis:
+			case Kind::TurnView:
+				return DragAngle(scene, ray, mouse, useSteps);
 		}
 	}

...
 		}
 	}

+	void Gizmo::DragAngle(Scene& scene, const Ray& ray, const glm::vec2& mouse, bool useSteps)
+	{
+		if (m_PixelsPerRadian != glm::vec2(0.0f))
+			m_Angle = glm::dot(mouse - m_StartMouse, m_PixelsPerRadian) / glm::dot(m_PixelsPerRadian, m_PixelsPerRadian);
+		else
+		{
+			const auto place = MeetPlane(ray, m_Start.Middle, m_Normal);
+			if (!place) return;
+			const glm::vec3 from = m_StartPoint - m_Start.Middle, to = *place - m_Start.Middle;
+			const float angle = std::atan2(glm::dot(m_Normal, glm::cross(from, to)), glm::dot(from, to));
+			m_Angle += std::remainder(angle - m_LastAngle, glm::two_pi<float>());  // From 179 to -179 degrees are only 2
+			m_LastAngle = angle;
+		}
+		const float angle = useSteps ? Round(m_Angle, glm::radians(Options.TurnStep)) : m_Angle;
+		m_Numbers = fmt::format("{:.1f}\xC2\xB0", glm::degrees(angle));
+
+		const bool isEach = Options.Middle == GizmoOptions::Each;
+		const bool isOwn = isEach && Options.Axes == GizmoOptions::Own && m_Dragged->What == Kind::TurnAxis;
+		for (Target& target : m_Targets)
+		{
+			Transform value = target.Start;
+			if (angle != 0.0f)
+			{
+				const glm::vec3 axis = isOwn ? target.Axes[m_Dragged->Axis] : m_Normal;
+				const glm::mat3 turn(glm::rotate(glm::mat4(1.0f), angle, axis));
+				value.Rotation = GetClosestAngles(glm::transpose(target.ParentAxes) * turn * target.Axes, target.Angles);
+				if (const glm::vec3 arm = target.Place - m_Start.Middle; !isEach && arm != glm::vec3(0.0f))
+					value.Position += ToParent(target.ToParent, turn * arm - arm);
+			}
+			target.Angles = value.Rotation;
+			Write(scene, target, value);
+		}
+	}
+
 	std::vector<glm::vec2> Gizmo::GetTrace() const
 	{
 		if (!m_Dragged) return {};
+		std::vector<glm::vec3> points;
+		switch (m_Dragged->What)
+		{
+			case Kind::MoveAxis:
+			case Kind::MovePlane:
+			case Kind::MoveView:
+				points = { m_Start.Middle, m_Now.Middle };
+				break;
+			case Kind::TurnAxis:
+			case Kind::TurnView:
+			{
+				const glm::vec3 arm = m_Start.Size * glm::normalize(m_StartPoint - m_Start.Middle);
+				const glm::mat3 turn(glm::rotate(glm::mat4(1.0f), m_Angle, m_Normal));
+				points = { m_Start.Middle + arm, m_Start.Middle, m_Start.Middle + turn * arm };
+				break;
+			}
+		}
 		std::vector<glm::vec2> trace;
-		for (const glm::vec3& point : { m_Start.Middle, m_Now.Middle })
+		for (const glm::vec3& point : points)
 		{
 			if (const auto pixel = m_View.ToScreen(point))
 				trace.push_back(*pixel);
...
 	void DescribeGizmoOptions(VizEngine::FieldFile& file, GizmoOptions& options)
 	{
 		file.AddGroup("Handles", options)
-			.Choice("Tool", &GizmoOptions::Tool, { "Select", "Move" })
+			.Choice("Tool", &GizmoOptions::Tool, { "Select", "Move", "Turn" })
 			.Choice("Axes", &GizmoOptions::Axes, { "World", "Own" }).Help("Own: those of the entity that was selected last.")
-			.Choice("Middle", &GizmoOptions::Middle, { "Common", "Main" }).Help("Where the handles of several entities are: in their common middle, or at the one that was selected last")
+			.Choice("Middle", &GizmoOptions::Middle, { "Common", "Each", "Main" }).Help("What several entities turn around: their common middle, each around itself, or the one that was selected last")
 			.Field("Steps", &GizmoOptions::Steps).Help("Ctrl does the opposite while you drag")
 			.Field("Step for Moving", &GizmoOptions::MoveStep, { 0.01f, 10.0f }).Help("Meters")
+			.Field("Step for Turning", &GizmoOptions::TurnStep, { 1.0f, 90.0f }).Help("Degrees")
 			.Field("Steps on a Grid", &GizmoOptions::OnGrid).Help("Move to places that are multiples of the step. Otherwise the steps count from where the drag starts")
 			.Field("Size", &GizmoOptions::Size, { 40.0f, 250.0f }).Help("Pixels")
 			.Field("Thickness", &GizmoOptions::Thickness, { 1.0f, 8.0f }).Help("Pixels")
-			.Field("Numbers", &GizmoOptions::ShowNumbers).Help("Next to the mouse during a drag")
+			.Field("Numbers", &GizmoOptions::ShowNumbers).Help("Next to the mouse during a drag: way or angle")
 			.Field("Toolbar", &GizmoOptions::ShowToolbar).Help("Above the picture");
 	}
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		{
 			using Kind = GizmoHandle::Kind;
 			const Kind kind = shape->Handle.What;
-			const bool hasAxis = kind != Kind::MoveView;
+			const bool hasAxis = kind != Kind::MoveView && kind != Kind::TurnView;
 			const bool isPointed = m_PointedHandle == shape->Handle;
 			const glm::vec3 axes[] = { theme.AxisX, theme.AxisY, theme.AxisZ };
 			const glm::vec3 color = isPointed ? theme.Pointed : hasAxis ? axes[shape->Handle.Axis] : glm::vec3(0.7f);
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		};
 		addTool("Select", "Q", Icons::Select, GizmoOptions::Select);
 		addTool("Move", "W", Icons::Move, GizmoOptions::Move);
+		addTool("Turn", "E", Icons::Turn, GizmoOptions::Turn);

 		// Each time, the next one. The button says which one it is
 		const auto addChoice = [&](const char* name, const char* keys, int& value, std::vector<std::pair<const char*, const char*>> choices)
...
 			m_Commands.push_back(std::move(command));
 		};
 		addChoice("Axes", "X", options.Axes, { { Icons::Globe, "World" }, { Icons::Cube, "Own" } });
-		addChoice("Middle", "C", options.Middle, { { Icons::Common, "Common" }, { Icons::Circle, "Main" } });
+		addChoice("Middle", "C", options.Middle, { { Icons::Common, "Common" }, { Icons::Component, "Each" }, { Icons::Circle, "Main" } });
 		m_Commands.push_back({ "Tool", "Steps", "", [&options] { options.Steps = !options.Steps; }, [&options] { return options.Steps; } });
 		m_Commands.back().Icon = [] { return Icons::Magnet; };
 	}
```

**The angle is added up.** `atan2()` knows angles only from -180 to 180 degrees. If you go on at 180, the next one is -179, and the object would turn back a whole round. `std::remainder()` makes 1 degree out of -359, and this is what we add.

**A ring from the side is a line.** Its plane is of no use then: the mouse would hardly meet it. So we ask how many pixels a point of the ring moves on the screen when it turns a little. The way of the mouse along this direction gives the angle. A ball that you roll with your hand works like this.

**We draw only the half of a ring that is in front.** With three whole rings, you could not tell which line is in front, and you would take the wrong one.

**The outer ring** turns around the direction in which you look.

### Which three numbers?

A `Transform` stores a rotation as three angles, and one rotation has many sets of them. Yaw 190 is the same as yaw -170. And pitch 100 with yaw 0 and roll 0 is the same as pitch 80 with yaw 180 and roll 180: you look over the top, turn around and roll back.

`Transform::FromMatrix()` (**Chapter 53**) returns one of them. If we wrote that one, all three numbers in the inspector could jump while you turn around one axis. `GetClosestAngles()` calculates both sets, adds whole turns to each angle, and takes the set that is closest to the numbers of the last frame. So the yaw goes on to 200 and 400 degrees.

**Straight up or down** there are even more sets, because yaw and roll turn around the same axis. Then we leave the roll as it was.

**The axes of a parent come without its scale.** With an uneven scale, a turned child has shear in the world, and shear cannot be written as three angles.

### Several objects

In Step 4, the middle had two choices. A third one makes sense only now: **Each** turns every object around its own place.

Three ducks stand in a row and look in the same direction. This is what a turn does to them with **Common** and with **Each**:

![Three ducks on the street, with a white half ring in their middle. The whole row has turned, like a plank with ducks on it](../images/71d-common.png)

![The three ducks are still in their row, but each one has turned on its place. The white half ring is at one of them](../images/71d-each.png)

---

## Step 6: Scaling, and All at Once

Scaling asks the line again. How far is the mouse from the middle now, and how far was it at the start? One divided by the other is the factor:

**Update `Editor/src/Core/Gizmo.h`:**

```diff

 	struct GizmoOptions
 	{
-		enum { Select, Move, Turn };
+		enum { Select, Move, Turn, Scale, All };
 		enum { World, Own };
 		enum { Common, Each, Main };

...
 		bool Steps = false;       // Ctrl does the opposite
 		float MoveStep = 0.5f;    // Meters
 		float TurnStep = 15.0f;   // Degrees
+		float ScaleStep = 0.1f;
 		bool OnGrid = false;      // To multiples of the step, instead of steps from the start

 		float Size = 90.0f;       // Pixels
...

 	struct GizmoHandle
 	{
-		enum class Kind { MoveAxis, MovePlane, MoveView, TurnAxis, TurnView };
+		enum class Kind { MoveAxis, MovePlane, MoveView, TurnAxis, TurnView, ScaleAxis, ScaleAll };
 		Kind What = Kind::MoveAxis;
 		int Axis = 0;  // 0 to 2: x, y, z. Of a plane, the axis that is not in it

...
 		{
 			glm::vec3 Middle = glm::vec3(0.0f);
 			glm::mat3 Axes = glm::mat3(1.0f);     // World, or those of the main entity
+			glm::mat3 OwnAxes = glm::mat3(1.0f);  // Always those of the main entity, for scaling
 			float Size = 0.0f;                    // Meters. It has the same size in pixels everywhere
 		};

...

 		void DragWay(VizEngine::Scene& scene, const Ray& ray, bool useSteps);
 		void DragAngle(VizEngine::Scene& scene, const Ray& ray, const glm::vec2& mouse, bool useSteps);
+		void DragFactor(VizEngine::Scene& scene, const Ray& ray, const glm::vec2& mouse, bool useSteps);

 		std::vector<Target> m_Targets;
 		Placement m_Start;
```

**Update `Editor/src/Core/Gizmo.cpp`:**

```diff
 		}

 		const entt::entity main = isUsable(selection.GetMain()) ? selection.GetMain() : targets.back().Entity;
-		m_Now.Axes = Options.Axes == GizmoOptions::Own ? GetWorldAxes(scene, main) : glm::mat3(1.0f);
+		m_Now.OwnAxes = GetWorldAxes(scene, main);
+		m_Now.Axes = Options.Axes == GizmoOptions::Own ? m_Now.OwnAxes : glm::mat3(1.0f);
 		m_Now.Middle = glm::vec3(scene.ComputeWorldMatrix(main)[3]);
 		if (Options.Middle == GizmoOptions::Common)
 		{
...

 	void Gizmo::AddShapes()
 	{
-		const bool isMoving = Options.Tool == GizmoOptions::Move;
-		const bool isTurning = Options.Tool == GizmoOptions::Turn;
+		const int tool = Options.Tool;
+		const bool isAll = tool == GizmoOptions::All;
+		const bool isMoving = tool == GizmoOptions::Move || isAll;
+		const bool isTurning = tool == GizmoOptions::Turn || isAll;
+		const bool isScaling = tool == GizmoOptions::Scale || isAll;

 		const glm::vec3 middle = m_Now.Middle;
 		const float size = m_Now.Size;
...
 		// Gone at 10 degrees, where one pixel is many meters. Whole at 20 degrees
 		const auto getOpacity = [](float sine) { return glm::smoothstep(0.17f, 0.34f, sine); };

-		if (isMoving)
+		if (isScaling)
+			AddShape({ Kind::ScaleAll }, {}, getSquare(middle, 0.08f));
+		else if (isMoving)
 			AddShape({ Kind::MoveView }, {}, getSquare(middle, 0.08f));

 		for (int i = 0; i < 3 && isMoving; i++)
...
 				middle + from * a + to * b }, getOpacity(std::abs(glm::dot(toEye, m_Now.Axes[i]))));
 		}

+		// With all tools, the arrows end outside of the rings, and the boxes inside
+		const float arrow = isAll ? 1.35f : 1.0f, box = isAll ? 0.75f : 1.0f;
 		for (int i = 0; i < 3 && isMoving; i++)
 		{
 			const glm::vec3 axis = size * m_Now.Axes[i];
-			const glm::vec3 neck = middle + 0.8f * axis;
+			const glm::vec3 neck = middle + (arrow - 0.2f) * axis;
 			const glm::vec3 across = glm::cross(m_Now.Axes[i], toEye);
 			const float sine = glm::length(across);
 			const glm::vec3 width = sine > 0.0f ? 0.07f * size / sine * across : glm::vec3(0.0f);
-			AddShape({ Kind::MoveAxis, i }, { middle + 0.15f * axis, neck }, { neck - width, middle + axis, neck + width }, getOpacity(sine));
+			AddShape({ Kind::MoveAxis, i }, { middle + 0.15f * axis, neck }, { neck - width, middle + arrow * axis, neck + width }, getOpacity(sine));
+		}
+		for (int i = 0; i < 3 && isScaling; i++)
+		{
+			const glm::vec3 end = middle + box * size * m_Now.OwnAxes[i];
+			AddShape({ Kind::ScaleAxis, i }, { middle + 0.15f * size * m_Now.OwnAxes[i], end }, getSquare(end, 0.06f),
+				getOpacity(glm::length(glm::cross(m_Now.OwnAxes[i], toEye))));
 		}
 		for (int i = 0; i < 3 && isTurning; i++)
 			AddShape({ Kind::TurnAxis, i }, GetRing(m_Now.Axes[i], size), {});
-		if (isTurning)
+		if (isTurning && !isAll)
 			AddShape({ Kind::TurnView }, GetRing(toEye, 1.2f * size), {});
 	}

...
 		switch (handle.What)
 		{
 			case Kind::MoveAxis:
-			{
-				const glm::vec3 axis = m_Start.Axes[handle.Axis];
+			case Kind::ScaleAxis:
+			{
+				const glm::vec3 axis = (handle.What == Kind::MoveAxis ? m_Start.Axes : m_Start.OwnAxes)[handle.Axis];
 				if (const auto way = MeetLine(ray, m_Start.Middle, axis))
 					point = m_Start.Middle + *way * axis;
 				break;
...
 					m_PixelsPerRadian = (*to - *from) / little;
 				break;
 			}
+			case Kind::ScaleAll:
+				point = m_Start.Middle;
+				break;
 		}
 		if (!point) return;
 		m_StartPoint = *point;
...
 			case Kind::TurnAxis:
 			case Kind::TurnView:
 				return DragAngle(scene, ray, mouse, useSteps);
+			case Kind::ScaleAxis:
+			case Kind::ScaleAll:
+				return DragFactor(scene, ray, mouse, useSteps);
 		}
 	}

...
 					value.Position += ToParent(target.ToParent, turn * arm - arm);
 			}
 			target.Angles = value.Rotation;
+			Write(scene, target, value);
+		}
+	}
+
+	void Gizmo::DragFactor(Scene& scene, const Ray& ray, const glm::vec2& mouse, bool useSteps)
+	{
+		const int axis = m_Dragged->Axis;
+		const bool isAll = m_Dragged->What == Kind::ScaleAll;
+		float factor = 1.0f;
+		if (isAll)
+			factor += (mouse.x - m_StartMouse.x - (mouse.y - m_StartMouse.y)) / Options.Size;  // To the right or up
+		else
+		{
+			const auto place = MeetLine(ray, m_Start.Middle, m_Start.OwnAxes[axis]);
+			if (!place) return;
+			factor = *place / std::max(glm::dot(m_StartPoint - m_Start.Middle, m_Start.OwnAxes[axis]), 0.1f * m_Start.Size);
+		}
+		// At 0, the object is flat, and nothing brings it back
+		factor = useSteps ? std::max(Round(factor, Options.ScaleStep), Options.ScaleStep) : std::max(factor, 0.001f);
+		m_Numbers = fmt::format("{:.0f} %", 100.0f * factor);
+
+		glm::vec3 factors(factor);
+		for (int i = 0; i < 3 && !isAll; i++)
+			factors[i] = i == axis ? factor : 1.0f;
+		for (const Target& target : m_Targets)
+		{
+			Transform value = target.Start;
+			value.Scale *= factors;
+			const glm::vec3 arm = glm::transpose(m_Start.OwnAxes) * (target.Place - m_Start.Middle);
+			if (Options.Middle != GizmoOptions::Each && arm != glm::vec3(0.0f))
+				value.Position += ToParent(target.ToParent, m_Start.OwnAxes * (arm * (factors - 1.0f)));
 			Write(scene, target, value);
 		}
 	}
...
 				points = { m_Start.Middle + arm, m_Start.Middle, m_Start.Middle + turn * arm };
 				break;
 			}
+			default:
+				return {};
 		}
 		std::vector<glm::vec2> trace;
 		for (const glm::vec3& point : points)
...
 	void DescribeGizmoOptions(VizEngine::FieldFile& file, GizmoOptions& options)
 	{
 		file.AddGroup("Handles", options)
-			.Choice("Tool", &GizmoOptions::Tool, { "Select", "Move", "Turn" })
-			.Choice("Axes", &GizmoOptions::Axes, { "World", "Own" }).Help("Own: those of the entity that was selected last.")
-			.Choice("Middle", &GizmoOptions::Middle, { "Common", "Each", "Main" }).Help("What several entities turn around: their common middle, each around itself, or the one that was selected last")
+			.Choice("Tool", &GizmoOptions::Tool, { "Select", "Move", "Turn", "Scale", "All" })
+			.Choice("Axes", &GizmoOptions::Axes, { "World", "Own" }).Help("Own: those of the entity that was selected last. Scaling always uses them")
+			.Choice("Middle", &GizmoOptions::Middle, { "Common", "Each", "Main" }).Help("What several entities turn and grow around: their common middle, each around itself, or the one that was selected last")
 			.Field("Steps", &GizmoOptions::Steps).Help("Ctrl does the opposite while you drag")
 			.Field("Step for Moving", &GizmoOptions::MoveStep, { 0.01f, 10.0f }).Help("Meters")
 			.Field("Step for Turning", &GizmoOptions::TurnStep, { 1.0f, 90.0f }).Help("Degrees")
+			.Field("Step for Scaling", &GizmoOptions::ScaleStep, { 0.01f, 1.0f }).Help("0.1 is 10 percent of the size at the start")
 			.Field("Steps on a Grid", &GizmoOptions::OnGrid).Help("Move to places that are multiples of the step. Otherwise the steps count from where the drag starts")
 			.Field("Size", &GizmoOptions::Size, { 40.0f, 250.0f }).Help("Pixels")
 			.Field("Thickness", &GizmoOptions::Thickness, { 1.0f, 8.0f }).Help("Pixels")
-			.Field("Numbers", &GizmoOptions::ShowNumbers).Help("Next to the mouse during a drag: way or angle")
+			.Field("Numbers", &GizmoOptions::ShowNumbers).Help("Next to the mouse during a drag: way, angle or size")
 			.Field("Toolbar", &GizmoOptions::ShowToolbar).Help("Above the picture");
 	}
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		{
 			using Kind = GizmoHandle::Kind;
 			const Kind kind = shape->Handle.What;
-			const bool hasAxis = kind != Kind::MoveView && kind != Kind::TurnView;
+			const bool hasAxis = kind != Kind::MoveView && kind != Kind::TurnView && kind != Kind::ScaleAll;
 			const bool isPointed = m_PointedHandle == shape->Handle;
 			const glm::vec3 axes[] = { theme.AxisX, theme.AxisY, theme.AxisZ };
 			const glm::vec3 color = isPointed ? theme.Pointed : hasAxis ? axes[shape->Handle.Axis] : glm::vec3(0.7f);
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		addTool("Select", "Q", Icons::Select, GizmoOptions::Select);
 		addTool("Move", "W", Icons::Move, GizmoOptions::Move);
 		addTool("Turn", "E", Icons::Turn, GizmoOptions::Turn);
+		addTool("Scale", "R", Icons::Scale, GizmoOptions::Scale);
+		addTool("All at Once", "Y", Icons::Cubes, GizmoOptions::All);

 		// Each time, the next one. The button says which one it is
 		const auto addChoice = [&](const char* name, const char* keys, int& value, std::vector<std::pair<const char*, const char*>> choices)
```

**Scaling always uses the own axes** of the object, also if you have chosen those of the world. A turned box that grows along x of the world would become a slanted box. That is shear again, and a `Transform` cannot store it.

**A factor never gets to 0.** Whatever you multiply a 0 with, it stays a 0, and the object would be flat forever.

**The square in the middle scales all axes.** There is no line, so the way of the mouse to the right and up counts.

**With all tools at once**, the arrows end outside of the rings, and the boxes inside. So each handle has a place of its own:

![A duck with all handles: arrows at the outside, three half rings, small boxes on the axes inside of them, and squares between the axes](../images/71d-all.png)

---

## Step 7: Tests

All of this works without a window. The tests make a camera, take a handle where a point of the world is on the screen, and pull it to another point:

**Update `Tests/CMakeLists.txt`:**

```diff
     src/ViewportIconTests.cpp
     src/VisibilityTests.cpp
     src/StatisticsTests.cpp
+    src/GizmoTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/GizmoTests.cpp`:**

```cpp
// Tests/src/GizmoTests.cpp
// Chapter 71d: Gizmos — a mouse that takes handles, without a window.

#include <doctest.h>

#include <Core/Gizmo.h>

#include <gtc/constants.hpp>

#include <cmath>

using namespace VizEngine;
using namespace Editor;
using Kind = GizmoHandle::Kind;

static bool IsNear(const glm::vec3& a, const glm::vec3& b, float reach = 0.01f)
{
	return glm::all(glm::lessThan(glm::abs(a - b), glm::vec3(reach)));
}

static bool IsSameRotation(const glm::vec3& a, const glm::vec3& b)
{
	const glm::mat4 first = Transform(glm::vec3(0.0f), a).GetModelMatrix(), second = Transform(glm::vec3(0.0f), b).GetModelMatrix();
	for (int i = 0; i < 3; i++)
	{
		if (!IsNear(first[i], second[i], 1e-4f)) return false;
	}
	return true;
}

// A camera that looks at the origin from the front, the right and above
struct GizmoFixture
{
	Scene TestScene;
	Selection Selected;
	entt::sparse_set Hidden;
	Gizmo Handles;
	GizmoView View;

	GizmoFixture()
	{
		View.Corner = { 100.0f, 50.0f };
		View.Size = { 800.0f, 600.0f };
		View.Camera = Camera(60.0f, 800.0f / 600.0f, 0.1f, 1000.0f);
		LookFrom({ 6.0f, 5.0f, -8.0f });
	}

	void LookFrom(const glm::vec3& place)
	{
		const glm::vec3 way = glm::normalize(-place);
		View.Camera.SetPosition(place);
		View.Camera.SetRotation(std::asin(way.y), std::atan2(way.x, way.z));
	}

	entt::entity Add(const Transform& transform, entt::entity parent = entt::null, bool isSelected = true)
	{
		const entt::entity entity = TestScene.Create("Entity");
		TestScene.GetRegistry().emplace<Transform>(entity, transform);
		TestScene.SetParent(entity, parent, false);
		if (isSelected)
			Selected.Add(TestScene.GetID(entity));
		Update();
		return entity;
	}

	void Update()
	{
		Selected.Update(TestScene);
		Handles.Update(TestScene, Selected, Hidden, View);
	}

	const Transform& Get(entt::entity entity) { return TestScene.GetRegistry().get<Transform>(entity); }
	glm::vec3 GetPlace(entt::entity entity) { return glm::vec3(TestScene.ComputeWorldMatrix(entity)[3]); }

	// Take the handle where this point of the world is, and bring it to another one
	void Drag(GizmoHandle handle, const glm::vec3& from, const glm::vec3& to, bool useSteps = false, int frames = 10)
	{
		Update();
		const glm::vec2 start = *View.ToScreen(from), end = *View.ToScreen(to);
		Handles.Begin(handle, start);
		REQUIRE(Handles.GetDragged() == handle);
		for (int i = 1; i <= frames; i++)
			Handles.Drag(TestScene, View, glm::mix(start, end, static_cast<float>(i) / frames), useSteps);
	}

	bool HasShape(GizmoHandle handle) const
	{
		for (const GizmoShape& shape : Handles.GetShapes())
		{
			if (shape.Handle == handle) return true;
		}
		return false;
	}
};

TEST_CASE_FIXTURE(GizmoFixture, "The mouse is a ray through its point of the screen")
{
	for (const glm::vec3& point : { glm::vec3(0.0f), glm::vec3(1.0f, 2.0f, -3.0f), glm::vec3(-4.0f, 0.5f, 2.0f) })
	{
		const Ray ray = View.GetRay(*View.ToScreen(point));
		CHECK(IsNear(ray.Origin + glm::distance(ray.Origin, point) * ray.Direction, point, 0.001f));
	}
	CHECK(glm::distance(*View.ToScreen(glm::vec3(0.0f)), { 500.0f, 350.0f }) < 0.01f);
	CHECK_FALSE(View.ToScreen(2.0f * View.Camera.GetPosition()));
}

TEST_CASE("Where a ray meets lines and planes")
{
	const Ray down{ { 2.0f, 5.0f, 1.0f }, { 0.0f, -1.0f, 0.0f } };
	CHECK(*MeetLine(down, glm::vec3(0.0f), { 1.0f, 0.0f, 0.0f }) == doctest::Approx(2.0f));  // They pass each other at 1 meter
	CHECK_FALSE(MeetLine(down, glm::vec3(0.0f), { 0.0f, 1.0f, 0.0f }));  // Parallel
	CHECK_FALSE(MeetLine(down, { 0.0f, 6.0f, 0.0f }, { 1.0f, 0.0f, 0.0f }));  // Behind us
	CHECK(IsNear(*MeetPlane(down, glm::vec3(0.0f), { 0.0f, 1.0f, 0.0f }), { 2.0f, 0.0f, 1.0f }));
	CHECK_FALSE(MeetPlane(down, glm::vec3(0.0f), { 1.0f, 0.0f, 0.0f }));
	CHECK_FALSE(MeetPlane(down, { 0.0f, 6.0f, 0.0f }, { 0.0f, 1.0f, 0.0f }));
}

TEST_CASE("Of all angles for a rotation, we get the closest ones")
{
	const float half = glm::half_pi<float>();
	for (const glm::vec3& angles : { glm::vec3(0.0f), glm::vec3(0.3f, 2.0f, -1.0f), glm::vec3(2.0f, 0.5f, 0.2f), glm::vec3(0.1f, 9.0f, -7.0f),
		glm::vec3(half, 0.4f, 0.7f), glm::vec3(-half, 0.4f, 0.7f) })
	{
		CAPTURE(angles.x);
		const glm::mat3 rotation(Transform(glm::vec3(0.0f), angles).GetModelMatrix());
		const glm::vec3 found = GetClosestAngles(rotation, angles + 0.01f * glm::vec3(0.0f, 1.0f, 0.0f));
		CHECK(IsSameRotation(found, angles));
		CHECK(IsNear(found, angles, 0.02f));
		CHECK(GetClosestAngles(rotation, angles) == angles);  // Exactly, or each drag would change all numbers
	}
}

TEST_CASE_FIXTURE(GizmoFixture, "An arrow moves along its axis only")
{
	const entt::entity box = Add(Transform({ 1.0f, 0.0f, 0.5f }));
	const float length = 0.8f * Handles.Options.Size * View.GetMetersPerPixel({ 1.0f, 0.0f, 0.5f });
	const glm::vec3 grip = glm::vec3(1.0f, 0.0f, 0.5f) + glm::vec3(length, 0.0f, 0.0f);
	REQUIRE(Handles.Find(*View.ToScreen(grip)) == GizmoHandle{ Kind::MoveAxis, 0 });
	CHECK_FALSE(Handles.Find({ 110.0f, 60.0f }));

	Drag({ Kind::MoveAxis, 0 }, grip, grip + glm::vec3(2.0f, 0.0f, 0.0f));
	CHECK(Get(box).Position.x == doctest::Approx(3.0f).epsilon(0.001));
	CHECK(Get(box).Position.y == 0.0f);
	CHECK(Get(box).Position.z == 0.5f);
	CHECK(Handles.GetNumbers() == "X 2.00 m");
	CHECK(Handles.GetTrace().size() == 2);

	Handles.Cancel(TestScene);
	CHECK(Get(box) == Transform({ 1.0f, 0.0f, 0.5f }));
	CHECK_FALSE(Handles.GetDragged());
}

TEST_CASE_FIXTURE(GizmoFixture, "A click on a handle changes nothing")
{
	const entt::entity box = Add(Transform({ 0.3f, 0.0f, 0.0f }));
	Handles.Options.OnGrid = true;
	const glm::vec2 mouse = *View.ToScreen({ 1.0f, 0.0f, 0.0f });
	Handles.Begin({ Kind::MoveAxis, 0 }, mouse);
	Handles.Drag(TestScene, View, mouse, true);
	CHECK(Get(box) == Transform({ 0.3f, 0.0f, 0.0f }));
}

TEST_CASE_FIXTURE(GizmoFixture, "Squares move in a plane")
{
	const entt::entity box = Add({});
	Drag({ Kind::MovePlane, 1 }, { 0.5f, 0.0f, 0.5f }, { 2.0f, 0.0f, -1.0f });
	CHECK(IsNear(Get(box).Position, { 1.5f, 0.0f, -1.5f }));
	CHECK(Get(box).Position.y == 0.0f);
	CHECK(Handles.GetNumbers() == "X 1.50  Z -1.50 m");
	Handles.Cancel(TestScene);

	// The one in the middle keeps the distance to the camera
	const float depth = glm::dot(-View.Camera.GetPosition(), View.Camera.GetForward());
	Drag({ Kind::MoveView }, glm::vec3(0.0f), { 1.0f, 1.0f, 0.0f });
	CHECK(glm::length(Get(box).Position) > 1.0f);
	CHECK(glm::dot(Get(box).Position - View.Camera.GetPosition(), View.Camera.GetForward()) == doctest::Approx(depth).epsilon(0.001));
}

TEST_CASE_FIXTURE(GizmoFixture, "Moving in steps")
{
	const entt::entity box = Add(Transform({ 0.2f, 0.0f, 0.0f }));
	Drag({ Kind::MoveAxis, 0 }, { 1.0f, 0.0f, 0.0f }, { 2.6f, 0.0f, 0.0f }, true);
	CHECK(Get(box).Position.x == doctest::Approx(1.7f));  // 1.6 are 3 steps of 0.5
	Handles.Cancel(TestScene);

	Handles.Options.OnGrid = true;
	Drag({ Kind::MoveAxis, 0 }, { 1.0f, 0.0f, 0.0f }, { 2.6f, 0.0f, 0.0f }, true);
	CHECK(Get(box).Position.x == doctest::Approx(2.0f));  // 1.8 is closest to 2
}

TEST_CASE_FIXTURE(GizmoFixture, "Below a parent, the way is still the one of the mouse")
{
	const entt::entity parent = Add(Transform({ 1.0f, 0.0f, 0.0f }, { 0.0f, 0.7f, 0.0f }, { 2.0f, 1.0f, 0.5f }), entt::null, false);
	const entt::entity child = Add(Transform({ 0.5f, 0.0f, 0.5f }), parent);
	const glm::vec3 before = GetPlace(child);
	Drag({ Kind::MoveAxis, 0 }, before + glm::vec3(0.5f, 0.0f, 0.0f), before + glm::vec3(1.5f, 0.0f, 0.0f));
	CHECK(IsNear(GetPlace(child), before + glm::vec3(1.0f, 0.0f, 0.0f)));
	Handles.End();

	// The own axes are the ones that we see
	Handles.Options.Axes = GizmoOptions::Own;
	const glm::vec3 place = GetPlace(child), axis(std::cos(0.7f), 0.0f, -std::sin(0.7f));
	Drag({ Kind::MoveAxis, 0 }, place + 0.5f * axis, place + 1.5f * axis);
	CHECK(IsNear(GetPlace(child), place + axis));
	Handles.End();

	// A quarter turn: x of the world is z of the parent, and nothing else changes
	TestScene.GetRegistry().get<Transform>(parent) = Transform({}, { 0.0f, glm::half_pi<float>(), 0.0f });
	TestScene.GetRegistry().get<Transform>(child) = {};
	Handles.Options.Axes = GizmoOptions::World;
	Drag({ Kind::MoveAxis, 0 }, { 0.5f, 0.0f, 0.0f }, { 1.5f, 0.0f, 0.0f });
	CHECK(Get(child).Position.x == 0.0f);
	CHECK(Get(child).Position.y == 0.0f);
	CHECK(Get(child).Position.z == doctest::Approx(1.0f).epsilon(0.001));
	Handles.End();

	// Into a flat space, there is no way
	TestScene.GetRegistry().get<Transform>(parent).Scale.x = 0.0f;
	Update();
	CHECK(Handles.GetShapes().empty());
}

TEST_CASE_FIXTURE(GizmoFixture, "What has no handles")
{
	const entt::entity box = Add({});
	CHECK_FALSE(Handles.GetShapes().empty());
	Hidden.push(box);
	Update();
	CHECK(Handles.GetShapes().empty());
	Hidden.clear();

	Handles.Options.Tool = GizmoOptions::Select;
	Update();
	CHECK(Handles.GetShapes().empty());
	Handles.Options.Tool = GizmoOptions::Move;

	// One pixel would be many meters along an axis that points at us
	LookFrom({ 0.5f, 0.3f, -10.0f });
	Update();
	CHECK(HasShape({ Kind::MoveAxis, 0 }));
	CHECK_FALSE(HasShape({ Kind::MoveAxis, 2 }));
	CHECK(HasShape({ Kind::MovePlane, 2 }));
	CHECK_FALSE(HasShape({ Kind::MovePlane, 0 }));

	View.Camera.SetPosition({ 0.0f, 0.0f, 5.0f });  // Behind the camera
	View.Camera.SetRotation(0.0f, 0.0f);
	Update();
	CHECK(Handles.GetShapes().empty());
}

TEST_CASE_FIXTURE(GizmoFixture, "At the horizon, the last good place stays")
{
	const entt::entity box = Add({});
	Handles.Begin({ Kind::MovePlane, 1 }, *View.ToScreen({ 0.5f, 0.0f, 0.5f }));
	Handles.Drag(TestScene, View, *View.ToScreen({ 1.5f, 0.0f, 0.5f }), false);
	CHECK(IsNear(Get(box).Position, { 1.0f, 0.0f, 0.0f }));
	View.Camera.SetRotation(0.5f, 0.0f);  // Into the sky
	Handles.Drag(TestScene, View, { 500.0f, 350.0f }, false);
	CHECK(IsNear(Get(box).Position, { 1.0f, 0.0f, 0.0f }));
}

TEST_CASE_FIXTURE(GizmoFixture, "A ring turns around its axis, also further than half a turn")
{
	Handles.Options.Tool = GizmoOptions::Turn;
	const entt::entity box = Add(Transform({}, { 0.0f, 0.2f, 0.0f }));
	Handles.Begin({ Kind::TurnAxis, 1 }, *View.ToScreen({ 1.0f, 0.0f, 0.0f }));
	const auto turnTo = [&](float degrees, bool useSteps = false)
	{
		const float angle = glm::radians(degrees);  // Around y, x goes to -z
		Handles.Drag(TestScene, View, *View.ToScreen({ std::cos(angle), 0.0f, -std::sin(angle) }), useSteps);
	};
	turnTo(50.0f);
	CHECK(Get(box).Rotation.y == doctest::Approx(0.2f + glm::radians(50.0f)).epsilon(0.001));
	CHECK(Get(box).Rotation.x == 0.0f);
	CHECK(Get(box).Rotation.z == 0.0f);
	CHECK(Get(box).Position == glm::vec3(0.0f));
	CHECK(Get(box).Scale == glm::vec3(1.0f));
	turnTo(50.0f, true);
	CHECK(Handles.GetNumbers() == "45.0\xC2\xB0");

	for (float degrees = 60.0f; degrees <= 400.0f; degrees += 20.0f)
		turnTo(degrees);
	CHECK(Get(box).Rotation.y == doctest::Approx(0.2f + glm::radians(400.0f)).epsilon(0.001));
	Handles.Cancel(TestScene);
	CHECK(Get(box) == Transform({}, { 0.0f, 0.2f, 0.0f }));
}

TEST_CASE_FIXTURE(GizmoFixture, "From the side, a ring is a line")
{
	Handles.Options.Tool = GizmoOptions::Turn;
	LookFrom({ 0.0f, 0.5f, -10.0f });
	const entt::entity box = Add({});
	const float radius = Handles.Options.Size * View.GetMetersPerPixel(glm::vec3(0.0f));
	const glm::vec2 start = *View.ToScreen({ 0.0f, 0.0f, -radius });
	Handles.Begin({ Kind::TurnAxis, 1 }, start);
	REQUIRE(Handles.GetDragged());
	Handles.Drag(TestScene, View, start + glm::vec2(Handles.Options.Size, 0.0f), false);  // About as far as the radius
	CHECK(std::abs(Get(box).Rotation.y) == doctest::Approx(1.0f).epsilon(0.1));
	CHECK(Get(box).Rotation.x == 0.0f);
}

TEST_CASE_FIXTURE(GizmoFixture, "Turning below a parent")
{
	Handles.Options.Tool = GizmoOptions::Turn;
	const entt::entity parent = Add(Transform({}, { 0.5f, 0.3f, 0.0f }, glm::vec3(2.0f)), entt::null, false);
	const entt::entity child = Add(Transform({}, { 0.1f, 0.0f, 0.4f }), parent);
	const glm::mat3 before = glm::mat3(TestScene.ComputeWorldMatrix(child)) / 2.0f;
	Handles.Begin({ Kind::TurnAxis, 1 }, *View.ToScreen({ 1.0f, 0.0f, 0.0f }));
	Handles.Drag(TestScene, View, *View.ToScreen({ 0.0f, 0.0f, -1.0f }), false);
	const glm::mat3 after = glm::mat3(TestScene.ComputeWorldMatrix(child)) / 2.0f;
	const glm::mat3 turn(glm::rotate(glm::mat4(1.0f), glm::half_pi<float>(), glm::vec3(0.0f, 1.0f, 0.0f)));
	for (int i = 0; i < 3; i++)
		CHECK(IsNear(after[i], turn * before[i]));
}

TEST_CASE_FIXTURE(GizmoFixture, "The middle of several entities")
{
	Handles.Options.Tool = GizmoOptions::Turn;
	const entt::entity left = Add(Transform({ -1.0f, 0.0f, 0.0f })), right = Add(Transform({ 1.0f, 0.0f, 0.0f }));
	const auto turn = [&](const glm::vec3& middle)
	{
		Update();
		Handles.Begin({ Kind::TurnAxis, 1 }, *View.ToScreen(middle + glm::vec3(1.0f, 0.0f, 0.0f)));
		Handles.Drag(TestScene, View, *View.ToScreen(middle + glm::vec3(0.0f, 0.0f, -1.0f)), false);  // 90 degrees
		CHECK(Get(left).Rotation.y == doctest::Approx(glm::half_pi<float>()).epsilon(0.001));
		CHECK(Get(right).Rotation.y == doctest::Approx(glm::half_pi<float>()).epsilon(0.001));
	};
	turn(glm::vec3(0.0f));
	CHECK(IsNear(Get(left).Position, { 0.0f, 0.0f, 1.0f }));
	CHECK(IsNear(Get(right).Position, { 0.0f, 0.0f, -1.0f }));
	Handles.Cancel(TestScene);

	Handles.Options.Middle = GizmoOptions::Each;
	turn(Get(right).Position);
	CHECK(Get(left).Position == glm::vec3(-1.0f, 0.0f, 0.0f));
	CHECK(Get(right).Position == glm::vec3(1.0f, 0.0f, 0.0f));
	Handles.Cancel(TestScene);

	Handles.Options.Middle = GizmoOptions::Main;
	turn(Get(right).Position);
	CHECK(IsNear(Get(left).Position, { 1.0f, 0.0f, 2.0f }));
	CHECK(Get(right).Position == glm::vec3(1.0f, 0.0f, 0.0f));
}

TEST_CASE_FIXTURE(GizmoFixture, "A child of a selected entity moves only once")
{
	const entt::entity parent = Add({});
	const entt::entity child = Add(Transform({ 1.0f, 0.0f, 0.0f }), parent);
	Drag({ Kind::MoveAxis, 0 }, { 0.5f, 0.0f, 0.0f }, { 1.5f, 0.0f, 0.0f });
	CHECK(IsNear(Get(parent).Position, { 1.0f, 0.0f, 0.0f }));
	CHECK(Get(child) == Transform({ 1.0f, 0.0f, 0.0f }));
}

TEST_CASE_FIXTURE(GizmoFixture, "Scaling along the own axes")
{
	Handles.Options.Tool = GizmoOptions::Scale;
	const entt::entity box = Add(Transform({}, { 0.0f, 0.5f, 0.0f }, { 1.0f, 2.0f, 3.0f }));
	const glm::vec3 axis(std::cos(0.5f), 0.0f, -std::sin(0.5f));
	Drag({ Kind::ScaleAxis, 0 }, axis, 1.54f * axis);
	CHECK(IsNear(Get(box).Scale, { 1.54f, 2.0f, 3.0f }));
	CHECK(Get(box).Rotation == glm::vec3(0.0f, 0.5f, 0.0f));
	CHECK(Handles.GetNumbers() == "154 %");
	Handles.Cancel(TestScene);
	Drag({ Kind::ScaleAxis, 0 }, axis, 1.54f * axis, true);
	CHECK(Get(box).Scale.x == doctest::Approx(1.5f));
	Handles.Cancel(TestScene);

	Drag({ Kind::ScaleAxis, 0 }, axis, -axis);  // Not to 0, and not to the other side
	CHECK(Get(box).Scale.x > 0.0f);
	CHECK(Get(box).Scale.x < 0.01f);
	Handles.Cancel(TestScene);

	const glm::vec2 middle = *View.ToScreen(glm::vec3(0.0f));
	Handles.Begin({ Kind::ScaleAll }, middle);
	Handles.Drag(TestScene, View, middle + glm::vec2(Handles.Options.Size, 0.0f), false);
	CHECK(IsNear(Get(box).Scale, { 2.0f, 4.0f, 6.0f }));
}

TEST_CASE_FIXTURE(GizmoFixture, "Several entities grow away from their middle")
{
	Handles.Options.Tool = GizmoOptions::Scale;
	const entt::entity left = Add(Transform({ -1.0f, 0.0f, 0.0f })), right = Add(Transform({ 1.0f, 1.0f, 0.0f }));
	const glm::vec3 middle(0.0f, 0.5f, 0.0f);
	Drag({ Kind::ScaleAxis, 0 }, middle + glm::vec3(1.0f, 0.0f, 0.0f), middle + glm::vec3(2.0f, 0.0f, 0.0f));
	CHECK(IsNear(Get(left).Position, { -2.0f, 0.0f, 0.0f }));
	CHECK(IsNear(Get(right).Position, { 2.0f, 1.0f, 0.0f }));
	CHECK(IsNear(Get(right).Scale, { 2.0f, 1.0f, 1.0f }));
}

TEST_CASE_FIXTURE(GizmoFixture, "An entity that is gone during a drag")
{
	const entt::entity box = Add({});
	Handles.Begin({ Kind::MoveAxis, 0 }, *View.ToScreen({ 0.5f, 0.0f, 0.0f }));
	TestScene.Remove(box);
	Handles.Drag(TestScene, View, { 400.0f, 300.0f }, false);
	Update();
	CHECK_FALSE(Handles.GetDragged());
}

TEST_CASE_FIXTURE(GizmoFixture, "All at once: arrows, rings and boxes can be taken")
{
	Handles.Options.Tool = GizmoOptions::All;
	Add({});
	const float size = Handles.Options.Size * View.GetMetersPerPixel(glm::vec3(0.0f));
	CHECK(Handles.Find(*View.ToScreen({ 1.25f * size, 0.0f, 0.0f })) == GizmoHandle{ Kind::MoveAxis, 0 });
	CHECK(Handles.Find(*View.ToScreen({ 0.75f * size, 0.0f, 0.0f })) == GizmoHandle{ Kind::ScaleAxis, 0 });
	CHECK(Handles.Find(*View.ToScreen({ 0.7f * size, 0.0f, -0.7f * size })) == GizmoHandle{ Kind::TurnAxis, 1 });
	CHECK(Handles.Find(*View.ToScreen(glm::vec3(0.0f))) == GizmoHandle{ Kind::ScaleAll });
}
```

**`GetClosestAngles(rotation, angles) == angles`** compares floats exactly, and that is on purpose. An object that you turn around y must keep its x and z to the last bit.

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

1. **Click on the duck and drag the green arrow.** It goes up and down only. In the history is one new step, and Ctrl+Z brings the duck back.
2. **Drag an arrow and press Escape** before you let go. The duck is back, and the history has no new step.
3. **Hold Ctrl while you drag.** The duck goes in steps of half a meter. The magnet in the toolbar does the same without Ctrl.
4. **Press E and drag the green ring** around the duck more than once. The label and the second number of **Rotation** go on beyond 360. With the magnet, it goes in steps of 15 degrees:

   ![A duck inside of its rings. The one that lies flat is white. Two thin lines show the angle, and the label says -30 degrees](../images/71d-rotate.png)

5. **Press R and drag the square in the middle** to the right:

   ![A large duck with three axes that end in small boxes. A label says 183 percent](../images/71d-scale.png)

6. **Press W, then X.** The duck is turned by 25 degrees. With **World**, the arrows point along the street. With **Own**, they point where the duck looks, and to its side:

   ![The duck with the arrows of the world. The toolbar says World](../images/71d-world.png)

   ![The same duck with its own arrows, which are turned. The toolbar says Own](../images/71d-own.png)

7. **Fly so that an arrow points at you.** It fades, and then it is gone.
8. **Set Resolution to 50** in the preferences, page **Viewport**. The scene gets coarse, and the handles stay sharp.

---

## Limits of the Method

- **No typing.** You can go in steps, but you cannot type "2.35 meters" during a drag. For exact numbers, there is the inspector.
- **Nothing stops an object.** You can pull the duck through the box and into the ground.
- **Uneven scale above a turned object** gives it shear in the picture, as in **Chapter 53**. The handles calculate without it, so the object does not follow the ring exactly.
- **A parent with a negative scale** is a mirror. Its children turn in the wrong direction.
- **Several objects that are turned differently** grow along their own axes, but their places move along those of the main one.
- **One pixel is enough.** If the mouse shakes while you click on a handle, the object moves a little. Ctrl+Z takes it back.
- **"All at once" with the axes of the world** has boxes that point elsewhere than the arrows, because scaling uses the own axes.
- **Not tried:** Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The handles are one frame ahead of the object | The drag is applied while the panels are drawn | Apply it in `Update()`, before the picture |
| The object jumps to the mouse when you take a handle | The place on the handle at the start is not subtracted | Keep `m_StartPoint`, and use only the difference |
| Steps do nothing, or only with a very fast mouse | The way of each frame is rounded, and it is smaller than half a step | Calculate the way from the start, then round |
| The object turns back at 180 degrees | `atan2()` jumps from 180 to -180 | Add up the differences with `std::remainder()` |
| Letting go of a handle selects something else | The button of the picture takes it as a click | `m_WasDragging` |
| The object flies off to the horizon | The ray and the plane are almost parallel | `MeetPlane()` returns nothing below about 1 degree |
| Objects below a parent move in the wrong direction | The way in the world was added to a position in the parent | Multiply with the inverse of the matrix of the parent |
| `#error Please '#define IMGUI_DEFINE_MATH_OPERATORS'` | A header has included `imgui.h` before | Move the line to the top of the file |

---

## Milestone

**Chapter 71d Complete — Gizmos**

At this point, your engine has:

**Handles for moving, turning and scaling**, for one object or many, below any parent.

**A ray for the mouse**, and the two questions that every tool in a viewport asks: where does it meet a line, and where does it meet a plane?

**A toolbar** made of the commands that were there already.

**19 tests** that drag handles without a window.

---

## Exercises

1. **A threshold.** Let a drag begin only when the mouse has moved 3 pixels. Be careful: the object must not jump by these 3 pixels when it starts. *Check:* click on an arrow with a shaking hand. The position does not change, and the history has no new step.
2. **Squares on our side.** The squares for the planes are always on the positive side of the axes. From behind, the object is between you and them. Move each one to the side that faces the camera. *Check:* turn around the object with Alt and the left button. The squares change their corner, and stay in front.
3. **Pulling both sides.** With the option **Common**, scaling grows an object to both sides. Add an option that keeps the opposite side where it is. You need the box of the mesh from `GetBounds()` (**Chapter 62**). *Check:* select a cube on the ground and pull its green box up. The lower side stays on the ground.

---

## What's Next

You can move things, but placing them well is still work: you look from two sides to see if the duck stands on the box or floats above it.

**Chapter 71e: Placing** lets objects stand on what is below the mouse, copies them while you drag, and takes numbers that you type.

> **Next:** [Chapter 71e: Placing](71e_Placing.md)

> **Previous:** [Chapter 71c: Hiding and Locking](71c_HidingAndLocking.md)

> **Index:** [Table of Contents](INDEX.md)
