\newpage

# Chapter 71b: Viewport Helpers

You can click on everything that has triangles. A light has none, and a camera neither. In this chapter, they get an icon that you can click. Components of the game can have one too, and draw their own lines. And a grid on the ground shows how large things are.

---

## Introduction

Open the third level of DuckDuckRun in the editor:

![A room at night in the viewport, with books, chess pieces and a yellow duck. The tree lists six lanes, but nothing in the picture shows where they are](../images/71b-before.png)

There are six lanes in the tree. In the picture there is nothing, because a lane creates its cars when the game starts (**Chapter 70d**). To see where a lane is, you have to read its position. You cannot click on it, and you do not see how long it is or in which direction the cars go.

We have a tool for such things: the debug lines of **Chapter 61**. But all pictures share one list of them. If the editor draws a line, each view shows it. That is fine as long as there is one viewport. It is wrong as soon as a view should show what the player sees.

**This chapter's solution** gives each view a list of its own, with lines, icons and a grid. Whoever owns the view fills it. The scene does not know anything about it, and neither do the other views.

The idea to keep from this chapter:

> **What helps the editor belongs to the view, not to the scene.**

---

## What We're Building

![The same room. A white road icon stands at each of the six lanes, and an orange light bulb at the oil lamp. Thin lines on the floor form a grid, with a red and a blue line that cross](../images/71b-after.png)

| Class / File | Description |
|---|---|
| **LineList** | The lines and shapes of `DebugDraw`, as an object that can belong to somebody. |
| **RenderView** update | Has lines, icons and a grid of its own. |
| **ComponentBuilder** update | `Shape()` and `Icon()`: how an editor shows a component. |
| **IconPass** | Draws icons with a constant size on the screen, and their numbers for clicks. |
| **GridPass** | Draws an endless grid without any lines in memory. |
| **IconImage** | Makes an image from letters of the icon font that stays sharp in any size. |
| **ViewportIcons** | Which entity has which icon. |
| **ViewportPanel** update | Fills the lists, with options for icons and grid. |
| **DuckDuckRun** update | Lanes and cars draw themselves. |

New keys: **G** switches the grid on and off. **Ctrl+L** switched the lines of all lights and cameras. It now does the same for everything that has a shape, and it is off at first.

---

## Background

### An icon with a constant size

An icon is a square that faces the camera. If it were an object in the scene, it would be tiny at the end of the street, and cover everything close to us. An icon should have the same size everywhere, for example 32 pixels.

For that, we bring only its middle into clip space. Then we move the four corners on the screen. The GPU divides x and y by w after the vertex shader (**Chapter 7**), so we multiply by w first, and the distance has no effect:

$$x' = x + \frac{\text{pixels}}{\text{width of the picture}} \cdot w$$

The whole screen is 2 wide, from -1 to 1. An icon with the width of the picture goes from -1 to 1 too, so each corner is moved by a full $w$ then.

### An image that is always sharp

A picture of a light bulb with 64 pixels is blurry at 96, and at 16 its thin lines disappear. Text has the same problem, and games solve it with a **distance field**. A pixel does not say "black" or "white". It says how far it is from the edge of the letter:

![Seven gray shapes on black: a road, a camera, a light bulb, a puzzle piece, a sun, a car, and a sun behind a cloud. They are bright inside and fade to black around their edges](../images/71b-field.png)

A distance changes evenly from pixel to pixel. So the filter of the texture can calculate correct values between two pixels, and that is exactly what it cannot do at a hard edge. The shader then asks: is the distance above the one of the edge? The result is a sharp edge in each size.

And there is something for free. If the shader asks for a distance a bit outside of the edge, it gets a slightly larger shape. We draw it dark below the icon. So each icon has a dark border, and you can see it on a white wall and in the night.

### A grid without lines

A grid of lines has an end. If we make it larger, it has a lot of lines, and far away many of them share one pixel and flicker.

We turn the question around, as for the sky in **Chapter 58c**. Each pixel looks along a ray into the scene. Where does this ray hit the ground? The eye is at the height $h$ above the ground, and the direction of the ray is $\vec{d}$. With each unit along the ray, the height changes by $d_y$. So the ray reaches the ground after

$$t = \frac{-h}{d_y}$$

If $t$ is negative, the ray goes up into the sky. Otherwise we know the point on the ground, in meters. With `fract()` we get its distance to the next whole meter. If that is less than one pixel, there is a line.

How large is a pixel on the ground? The GPU always runs the fragment shader for blocks of 2 x 2 pixels, and `fwidth()` gives the difference to the neighbors.

---

## Step 1: Lines That Belong to Somebody

The functions of `DebugDraw` move into a class. `DebugDraw` has two objects of it: one for the frame, and one for the last fixed step (**Chapter 63b**). Nobody who uses it has to change anything.

**Create `VizEngine/src/VizEngine/Renderer/LineList.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/LineList.h
// Chapter 71b: Viewport Helpers — the lines and shapes of Chapter 61 in a list that can belong to somebody.

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include <vector>

namespace VizEngine
{
	// Must match Line in debug_line.shader. Only vec4, so C++ and std430 agree about the padding
	struct DebugLine
	{
		glm::vec4 From;  // World space, w = 1
		glm::vec4 To;
		glm::vec4 Color;
	};

	/**
	 * DebugDraw has one for all pictures, and each RenderView has one of its own. Works without OpenGL.
	 */
	class VizEngine_API LineList
	{
	public:
		void Line(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color);

		/** A line with a tip at its end. */
		void Arrow(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color);

		/** The cube from -0.5 to 0.5, moved by the matrix. The matrix can also be a projection. */
		void Box(const glm::mat4& matrix, const glm::vec4& color);

		/** Three circles around the center. */
		void Sphere(const glm::vec3& center, float radius, const glm::vec4& color);

		/** Everything that a camera or a shadow map with this matrix sees. */
		void Frustum(const glm::mat4& viewProjection, const glm::vec4& color);

		/** X in red, Y in green, Z in blue. The scale of the matrix has no effect. */
		void Axes(const glm::mat4& matrix, float length = 1.0f);

		/** The lines of another list too. */
		void Add(const LineList& other);

		const std::vector<DebugLine>& GetLines() const { return m_Lines; }
		void Clear() { m_Lines.clear(); }

	private:
		std::vector<DebugLine> m_Lines;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/LineList.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/LineList.cpp

#include "LineList.h"

#include "gtc/constants.hpp"
#include "gtc/matrix_transform.hpp"
#include <cmath>

namespace VizEngine
{
	void LineList::Line(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
	{
		m_Lines.push_back({ glm::vec4(from, 1.0f), glm::vec4(to, 1.0f), color });
	}

	void LineList::Arrow(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
	{
		const float length = glm::length(to - from);
		if (length == 0.0f) return;

		// Two directions across the arrow. The helper must not be parallel to it
		const glm::vec3 forward = (to - from) / length;
		const glm::vec3 helper = std::abs(forward.y) < 0.9f ? glm::vec3(0.0f, 1.0f, 0.0f) : glm::vec3(1.0f, 0.0f, 0.0f);
		const glm::vec3 right = glm::normalize(glm::cross(forward, helper));
		const glm::vec3 up = glm::cross(right, forward);

		Line(from, to, color);
		const float tip = 0.1f * length;
		for (const glm::vec3& side : { right, -right, up, -up })
			Line(to, to + (0.5f * side - forward) * tip, color);
	}

	void LineList::Box(const glm::mat4& matrix, const glm::vec4& color)
	{
		// Bit 0 of the number of a corner is its x, bit 1 its y, bit 2 its z
		glm::vec3 corners[8];
		for (int i = 0; i < 8; i++)
		{
			const glm::vec4 corner = matrix * glm::vec4((i & 1) - 0.5f, ((i >> 1) & 1) - 0.5f, ((i >> 2) & 1) - 0.5f, 1.0f);
			corners[i] = glm::vec3(corner) / corner.w;  // Only a projection has a w that is not 1
		}

		// An edge connects two corners that differ in one bit
		for (int i = 0; i < 8; i++)
		{
			for (int bit : { 1, 2, 4 })
			{
				if (!(i & bit))
					Line(corners[i], corners[i | bit], color);
			}
		}
	}

	void LineList::Sphere(const glm::vec3& center, float radius, const glm::vec4& color)
	{
		const int parts = 32;
		for (int i = 0; i < parts; i++)
		{
			const float angle = i * glm::two_pi<float>() / parts;
			const float next = (i + 1) * glm::two_pi<float>() / parts;
			const glm::vec2 a = radius * glm::vec2(std::cos(angle), std::sin(angle));
			const glm::vec2 b = radius * glm::vec2(std::cos(next), std::sin(next));

			Line(center + glm::vec3(a.x, a.y, 0.0f), center + glm::vec3(b.x, b.y, 0.0f), color);
			Line(center + glm::vec3(a.x, 0.0f, a.y), center + glm::vec3(b.x, 0.0f, b.y), color);
			Line(center + glm::vec3(0.0f, a.x, a.y), center + glm::vec3(0.0f, b.x, b.y), color);
		}
	}

	void LineList::Frustum(const glm::mat4& viewProjection, const glm::vec4& color)
	{
		// The matrix turns what is visible into a cube from -1 to 1. Its inverse goes the other way
		Box(glm::inverse(viewProjection) * glm::scale(glm::mat4(1.0f), glm::vec3(2.0f)), color);
	}

	void LineList::Axes(const glm::mat4& matrix, float length)
	{
		const glm::vec3 center(matrix[3]);
		for (int i = 0; i < 3; i++)
		{
			const glm::vec3 axis(matrix[i]);
			if (glm::length(axis) == 0.0f) continue;  // Scale 0 leaves no direction

			glm::vec4 color(0.15f, 0.15f, 0.15f, 1.0f);
			color[i] = 1.0f;
			Line(center, center + glm::normalize(axis) * length, color);
		}
	}

	void LineList::Add(const LineList& other)
	{
		m_Lines.insert(m_Lines.end(), other.m_Lines.begin(), other.m_Lines.end());
	}
}
```

The shapes are the ones from **Chapter 61**, without a change.

**Update `VizEngine/src/VizEngine/Renderer/DebugDraw.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include "LineList.h"
 #include "glm.hpp"
 #include <vector>

 namespace VizEngine
 {
-	// Must match Line in debug_line.shader. Only vec4, so C++ and std430 agree about the padding
-	struct DebugLine
-	{
-		glm::vec4 From;  // World space, w = 1
-		glm::vec4 To;
-		glm::vec4 Color;
-	};
-
 	/**
 	 * Collects lines from anywhere in the program. SceneRenderer draws them on top of the finished picture.
 	 *
```

**Update `VizEngine/src/VizEngine/Renderer/DebugDraw.cpp`:**

```diff

 #include "DebugDraw.h"

-#include "gtc/constants.hpp"
-#include "gtc/matrix_transform.hpp"
-#include <cmath>
-
 namespace VizEngine
 {
-	static std::vector<DebugLine> s_Lines;
-	static std::vector<DebugLine> s_StepLines;  // Of the last fixed step (Chapter 63b)
+	static LineList s_Lines;
+	static LineList s_StepLines;  // Of the last fixed step (Chapter 63b)
 	static bool s_IsInStep = false;

-	void DebugDraw::Line(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
-	{
-		(s_IsInStep ? s_StepLines : s_Lines).push_back({ glm::vec4(from, 1.0f), glm::vec4(to, 1.0f), color });
-	}
+	static LineList& GetList() { return s_IsInStep ? s_StepLines : s_Lines; }

-	void DebugDraw::Arrow(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
-	{
-		const float length = glm::length(to - from);
-		if (length == 0.0f) return;
-
-		// Two directions across the arrow. The helper must not be parallel to it
-		const glm::vec3 forward = (to - from) / length;
-		const glm::vec3 helper = std::abs(forward.y) < 0.9f ? glm::vec3(0.0f, 1.0f, 0.0f) : glm::vec3(1.0f, 0.0f, 0.0f);
-		const glm::vec3 right = glm::normalize(glm::cross(forward, helper));
-		const glm::vec3 up = glm::cross(right, forward);
-
-		Line(from, to, color);
-		const float tip = 0.1f * length;
-		for (const glm::vec3& side : { right, -right, up, -up })
-			Line(to, to + (0.5f * side - forward) * tip, color);
-	}
-
-	void DebugDraw::Box(const glm::mat4& matrix, const glm::vec4& color)
-	{
-		// Bit 0 of the number of a corner is its x, bit 1 its y, bit 2 its z
-		glm::vec3 corners[8];
-		for (int i = 0; i < 8; i++)
-		{
-			const glm::vec4 corner = matrix * glm::vec4((i & 1) - 0.5f, ((i >> 1) & 1) - 0.5f, ((i >> 2) & 1) - 0.5f, 1.0f);
-			corners[i] = glm::vec3(corner) / corner.w;  // Only a projection has a w that is not 1
-		}
-
-		// An edge connects two corners that differ in one bit
-		for (int i = 0; i < 8; i++)
-		{
-			for (int bit : { 1, 2, 4 })
-			{
-				if (!(i & bit))
-					Line(corners[i], corners[i | bit], color);
-			}
-		}
-	}
-
-	void DebugDraw::Sphere(const glm::vec3& center, float radius, const glm::vec4& color)
-	{
-		const int parts = 32;
-		for (int i = 0; i < parts; i++)
-		{
-			const float angle = i * glm::two_pi<float>() / parts;
-			const float next = (i + 1) * glm::two_pi<float>() / parts;
-			const glm::vec2 a = radius * glm::vec2(std::cos(angle), std::sin(angle));
-			const glm::vec2 b = radius * glm::vec2(std::cos(next), std::sin(next));
-
-			Line(center + glm::vec3(a.x, a.y, 0.0f), center + glm::vec3(b.x, b.y, 0.0f), color);
-			Line(center + glm::vec3(a.x, 0.0f, a.y), center + glm::vec3(b.x, 0.0f, b.y), color);
-			Line(center + glm::vec3(0.0f, a.x, a.y), center + glm::vec3(0.0f, b.x, b.y), color);
-		}
-	}
-
-	void DebugDraw::Frustum(const glm::mat4& viewProjection, const glm::vec4& color)
-	{
-		// The matrix turns what is visible into a cube from -1 to 1. Its inverse goes the other way
-		Box(glm::inverse(viewProjection) * glm::scale(glm::mat4(1.0f), glm::vec3(2.0f)), color);
-	}
-
-	void DebugDraw::Axes(const glm::mat4& matrix, float length)
-	{
-		const glm::vec3 center(matrix[3]);
-		for (int i = 0; i < 3; i++)
-		{
-			const glm::vec3 axis(matrix[i]);
-			if (glm::length(axis) == 0.0f) continue;  // Scale 0 leaves no direction
-
-			glm::vec4 color(0.15f, 0.15f, 0.15f, 1.0f);
-			color[i] = 1.0f;
-			Line(center, center + glm::normalize(axis) * length, color);
-		}
-	}
+	void DebugDraw::Line(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color) { GetList().Line(from, to, color); }
+	void DebugDraw::Arrow(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color) { GetList().Arrow(from, to, color); }
+	void DebugDraw::Box(const glm::mat4& matrix, const glm::vec4& color) { GetList().Box(matrix, color); }
+	void DebugDraw::Sphere(const glm::vec3& center, float radius, const glm::vec4& color) { GetList().Sphere(center, radius, color); }
+	void DebugDraw::Frustum(const glm::mat4& viewProjection, const glm::vec4& color) { GetList().Frustum(viewProjection, color); }
+	void DebugDraw::Axes(const glm::mat4& matrix, float length) { GetList().Axes(matrix, length); }

 	const std::vector<DebugLine>& DebugDraw::GetLines()
 	{
-		return s_Lines;
+		return s_Lines.GetLines();
 	}

 	void DebugDraw::Clear()
 	{
-		s_Lines.clear();
+		s_Lines.Clear();
 	}

 	void DebugDraw::BeginStep()
 	{
-		s_StepLines.clear();
+		s_StepLines.Clear();
 		s_IsInStep = true;
 	}

 	void DebugDraw::EndSteps()
 	{
 		s_IsInStep = false;
-		s_Lines.insert(s_Lines.end(), s_StepLines.begin(), s_StepLines.end());
+		s_Lines.Add(s_StepLines);
 	}
 }
```

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "DeferredRenderPath.h"
 #include "DepthNormalPrepass.h"
 #include "ForwardPlusRenderPath.h"
+#include "LineList.h"
 #include "RenderPassData.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
...
 		 */
 		void ForgetLastFrame() { LastFrame.IsValid = false; }

+		// Helpers that no other picture shows (Chapter 71b)
+		LineList Lines;                 // Engine::Run() empties it after each frame, like DebugDraw
+
 		// =====================================================================
 		// What the renderer keeps here
 		// =====================================================================
...
 		BloomTargets Glow;
 		PickTargets Picking;  // Chapter 71

+		// Where the lists of this view begin in the buffers of their passes (Chapter 71b)
+		int FirstLine = 0;
+
 		// Must survive until the next frame
 		SSRHistory LastFrame;
 		glm::mat4 CullingView = glm::mat4(1.0f);      // View and projection of the camera. Frozen, it stays
```

**Update `VizEngine/src/VizEngine/Renderer/DebugLinePass.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include "DebugDraw.h"
 #include "VizEngine/OpenGL/IndexBuffer.h"
 #include "VizEngine/OpenGL/ShaderStorageBuffer.h"
 #include "VizEngine/OpenGL/VertexArray.h"
 #include "glm.hpp"
 #include <memory>
+#include <vector>

 namespace VizEngine
 {
 	class Camera;
 	class Renderer;
 	class Shader;
-	class Texture;
+	struct RenderView;

 	/**
 	 * Draws each line as two triangles, so that it has a width in pixels and soft edges.
...
 		DebugLinePass();

 		/**
-		 * Take the lines of this frame. Call it once, before the first picture (Chapter 67).
+		 * Take the lines of this frame, the shared ones and those of the views (Chapter 71b).
+		 * Call it once, before the first picture (Chapter 67).
 		 */
-		void Upload();
+		void Upload(const std::vector<RenderView*>& views);

 		/**
-		 * Draw the lines into the framebuffer that is bound. It must have the size of the depth texture.
-		 * @param depth Depth of the scene. What is behind it is drawn weaker
+		 * Draw the lines into the framebuffer that is bound. It must have the size of the view.
+		 * What is behind the scene is drawn weaker.
 		 */
-		void Render(const Camera& camera, Renderer& renderer, const Texture& depth);
+		void Render(const RenderView& view, const Camera& camera, Renderer& renderer);

 		void SetWidth(float pixels) { m_Width = glm::clamp(pixels, 1.0f, 10.0f); }
 		void SetHiddenOpacity(float opacity) { m_HiddenOpacity = glm::clamp(opacity, 0.0f, 1.0f); }
...
 		bool IsValid() const { return m_Shader != nullptr; }

 	private:
+		void Draw(int first, int count, Renderer& renderer);
+
 		std::shared_ptr<Shader> m_Shader;
+		std::vector<DebugLine> m_AllLines;  // The shared ones first
 		ShaderStorageBuffer m_Lines;
-		int m_LineCount = 0;
+		int m_SharedCount = 0;
 		VertexArray m_VertexArray;  // Empty: the vertex shader reads m_Lines. OpenGL wants one anyway
 		IndexBuffer m_Indices;

```

The header includes `DebugDraw.h`, although it only names `DebugLine`. The class is exported, so on Windows a compiler may create its destructor right here. For the list of lines, it must know how large one is.

**Update `VizEngine/src/VizEngine/Renderer/DebugLinePass.cpp`:**

```diff

 #include "DebugLinePass.h"
 #include "DebugDraw.h"
+#include "RenderView.h"
 #include "VizEngine/OpenGL/Commons.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
...
 		}
 	}

-	void DebugLinePass::Upload()
+	void DebugLinePass::Upload(const std::vector<RenderView*>& views)
 	{
-		const auto& lines = DebugDraw::GetLines();
-		m_LineCount = static_cast<int>(lines.size());
-		if (!lines.empty())
-			m_Lines.SetData(lines.data(), lines.size() * sizeof(DebugLine));
+		// One buffer for all of them. It must not change between two pictures, because the GPU
+		// may not have drawn the first one yet
+		m_AllLines = DebugDraw::GetLines();
+		m_SharedCount = static_cast<int>(m_AllLines.size());
+		for (RenderView* view : views)
+		{
+			const auto& own = view->Lines.GetLines();
+			view->FirstLine = static_cast<int>(m_AllLines.size());
+			m_AllLines.insert(m_AllLines.end(), own.begin(), own.end());
+		}
+		if (!m_AllLines.empty())
+			m_Lines.SetData(m_AllLines.data(), m_AllLines.size() * sizeof(DebugLine));
 	}

-	void DebugLinePass::Render(const Camera& camera, Renderer& renderer, const Texture& depth)
+	void DebugLinePass::Render(const RenderView& view, const Camera& camera, Renderer& renderer)
 	{
-		if (!m_Shader || m_LineCount == 0) return;
+		const int ownCount = static_cast<int>(view.Lines.GetLines().size());
+		if (!m_Shader || m_SharedCount + ownCount == 0) return;

+		const Texture& depth = *view.HDRDepth;
 		m_Lines.Bind(2);  // 0 and 1 are the lights and the tiles
 		depth.Bind(TextureSlots::Custom0);

...
 		renderer.EnableBlending();
 		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

-		renderer.DrawInstanced(m_VertexArray, m_Indices, *m_Shader, m_LineCount);
+		Draw(0, m_SharedCount, renderer);
+		Draw(view.FirstLine, ownCount, renderer);

 		renderer.DisableBlending();
 		renderer.DisableDepthClamp();
...
 		glActiveTexture(GL_TEXTURE0 + TextureSlots::Custom0);
 		glBindTexture(GL_TEXTURE_2D, 0);
 	}
+
+	void DebugLinePass::Draw(int first, int count, Renderer& renderer)
+	{
+		if (count == 0) return;
+		m_Shader->SetInt("u_First", first);
+		renderer.DrawInstanced(m_VertexArray, m_Indices, *m_Shader, count);
+	}
 }
```

**Update `VizEngine/src/resources/shaders/debug_line.shader`:**

```diff

 // Chapter 61: turns each line of DebugDraw into two triangles that are some pixels wide

-// Must match DebugLine in DebugDraw.h
+// Must match DebugLine in LineList.h
 struct Line
 {
     vec4 From;
...
     Line lines[];
 };

+uniform int u_First;    // Where the list begins in the buffer (Chapter 71b)
 uniform mat4 u_View;
 uniform mat4 u_Projection;
 uniform vec2 u_ScreenSize;
...

 void main()
 {
-    Line line = lines[gl_InstanceID];
+    Line line = lines[u_First + gl_InstanceID];
     vec4 from = ToClipSpace(line.From);
     vec4 to = ToClipSpace(line.To);

```

**One buffer for everybody.** We could write the lines of a view into the buffer right before we draw it, and then those of the next view into the same buffer. But the GPU works later than the CPU. It may not have drawn the first view yet when we overwrite its lines. OpenGL notices that and makes a hidden copy, or waits. So we put all lists behind each other, write once, and each view only says where its part begins.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		// =====================================================================
 		// The rest of the frame, once per view (Chapter 67)
 		// =====================================================================
-		m_DebugLines->Upload();
+		m_DebugLines->Upload(pictures);
 		for (RenderView* view : pictures)
 		{
 			// Around all passes of the view, so that a tool shows which picture they belong to
...
 		// =====================================================================
 		{
 			GPUTimer::Scope scope(&view.Timer, "Debug lines");
-			m_DebugLines->Render(camera, renderer, *view.HDRDepth);
+			m_DebugLines->Render(view, camera, renderer);
 		}
 		if (view.PictureTarget)
 			view.PictureTarget->Unbind();
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 			sceneRenderer.SetTime(m_Clock.GetTime());
 			sceneRenderer.Render(scene, views, *m_Renderer);
 		}
+		// Also those of a view that had no picture, or they would become more and more (Chapter 71b)
+		for (RenderView* view : views)
+			view->Lines.Clear();
 		return hasCamera;
 	}

```

**Why does the engine empty the lists?** The renderer visits only views with a camera. If you close the viewport, the editor adds lines in each frame, but nobody draws them. After an hour, there would be millions.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/DebugLinePass.cpp
     src/VizEngine/Renderer/SelectionPass.cpp
     src/VizEngine/Renderer/EntityShapes.cpp
+    src/VizEngine/Renderer/LineList.cpp
 )

 set(VIZENGINE_HEADERS
...
     src/VizEngine/Renderer/DebugLinePass.h
     src/VizEngine/Renderer/SelectionPass.h
     src/VizEngine/Renderer/EntityShapes.h
+    src/VizEngine/Renderer/LineList.h
 )

 # Vendor sources
...
     VizEngine/OpenGL/VertexBuffer.h
     VizEngine/OpenGL/VertexBufferLayout.h
     VizEngine/Renderer/DebugDraw.h
+    VizEngine/Renderer/LineList.h
     VizEngine/Renderer/RenderPassData.h
     VizEngine/Renderer/Sky.h
 )
```

A game includes `DebugDraw.h`, which includes `LineList.h` now. So the installed engine needs it too (**Chapter 68**).

---

## Step 2: Components That Draw Themselves

`DrawEntityShapes()` knows three components: point light, camera and sun. For a lane it would need a fourth case, but the engine does not know lanes. The registry can help. It knows the fields of each type already (**Chapter 58**), so it can also know a function that draws it:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 {
 	class Mesh;
 	class Sky;
+	struct ShapeInput;

 	// For each type, a pointer to one value and a pointer to a list of them (Chapter 70d).
 	// Not for bool: std::vector<bool> stores bits, and there is no pointer to a bit
...
 		void (*Copy)(const entt::registry& from, entt::entity source, entt::registry& to, entt::entity target) = nullptr;
 		void (*ConnectHook)(entt::registry& registry) = nullptr;  // Only with OnRemoved() (Chapter 65)

+		// How an editor shows it in the viewport (Chapter 71b)
+		void (*DrawShape)(const entt::registry& registry, entt::entity entity, const ShapeInput& input) = nullptr;
+		std::string Icon;  // A letter of "Font Awesome 6 Free"
+
 		// Only for a class that inherits from Behaviour (Chapter 66)
 		Behaviour* (*FindBehaviour)(entt::registry& registry, entt::entity entity) = nullptr;  // nullptr if there is none, or if the entity is gone
 		bool HasFixedUpdate = false;  // The engine does not visit a class for a function that it does not have
...
 			{
 				registry.on_destroy<Component>().template connect<Function>();
 			};
+			return *this;
+		}
+
+		// A function that adds lines for this component to the viewport of an editor (Chapter 71b):
+		// void DrawShape(const ShapeInput& input) const, or void DrawLane(const Lane& lane, const ShapeInput& input).
+		// No game runs then, so a behaviour has not started, and only its fields have values
+		template <auto Function>
+		ComponentBuilder& Shape()
+		{
+			static_assert(!std::is_empty_v<Component>, "A type without data has nothing to draw");
+			m_Type.DrawShape = [](const entt::registry& registry, entt::entity entity, const ShapeInput& input)
+			{
+				std::invoke(Function, registry.get<Component>(entity), input);
+			};
+			return *this;
+		}
+
+		// A letter of "Font Awesome 6 Free" in UTF-8, for the viewport and the tree of an editor (Chapter 71b)
+		ComponentBuilder& Icon(const std::string& letter)
+		{
+			m_Type.Icon = letter;
 			return *this;
 		}

```

**`std::invoke()`** calls both kinds of functions: `DrawShape()` as a member of the component, and a free function that gets the component. A small `struct` without functions can stay like that.

**`Icon()` is a letter**, not a file. The editor has a font with 1400 icons (**Chapter 69**), so a game needs no images and no import. The engine only keeps the text.

Our own components use the same way:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 #include "ComponentRegistry.h"
 #include "Components.h"
 #include "Light.h"
+#include "VizEngine/Renderer/EntityShapes.h"
 #include "VizEngine/Log.h"

 #include <algorithm>
...
 			.Field("Constant", &PointLight::Constant, { 0.0f, 2.0f })
 			.Field("Linear", &PointLight::Linear, { 0.0f, 1.0f })
 			.Field("Quadratic", &PointLight::Quadratic, { 0.0f, 1.0f })
-			.Field("Range", &PointLight::Range, { 0.0f, 50.0f });
+			.Field("Range", &PointLight::Range, { 0.0f, 50.0f })
+			.Shape<&DrawPointLight>();  // Chapter 71b
 		ComponentRegistry::Register<DirectionalLight>("DirectionalLight")
 			.Field("Direction", &DirectionalLight::Direction, { -1.0f, 1.0f, 0.01f })
-			.Field("Diffuse", &DirectionalLight::Diffuse, { 0.0f, 100.0f, 0.05f });
+			.Field("Diffuse", &DirectionalLight::Diffuse, { 0.0f, 100.0f, 0.05f })
+			.Shape<&DrawSun>();
 		ComponentRegistry::Register<CameraLens>("CameraLens")
 			.Field("FOV", &CameraLens::FOV, { 10.0f, 90.0f })
 			.Field("NearPlane", &CameraLens::NearPlane, { 0.01f, 5.0f })
-			.Field("FarPlane", &CameraLens::FarPlane, { 10.0f, 1000.0f });
+			.Field("FarPlane", &CameraLens::FarPlane, { 10.0f, 1000.0f })
+			.Shape<&DrawCamera>();

 		ComponentRegistry::Register<SmoothMotion>("SmoothMotion");  // Its values are only for the next picture (Chapter 63b)

```

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include "LineList.h"
+#include "glm.hpp"
 #include <entt/entity/entity.hpp>
+#include <vector>

 namespace VizEngine
 {
 	class Scene;
 	class SceneRenderer;
+	struct CameraLens;
+	struct DirectionalLight;
+	struct PointLight;
+
+	/** What the function of ComponentBuilder::Shape() gets (Chapter 71b). */
+	struct ShapeInput
+	{
+		const Scene& World;
+		entt::entity Entity;
+		glm::mat4 Matrix;               // Of the entity in the world. Does nothing if it has no Transform
+		float AspectRatio;              // Of the window, for the view of a camera
+		const SceneRenderer* Renderer;  // Knows where the sunlight really comes from. Can be nullptr
+		LineList& Lines;                // Draw here, not into DebugDraw
+	};

 	/**
-	 * Adds lines to DebugDraw: the range of a point light, the view of a camera, the direction of the sun
-	 * and the box of its shadow map, and axes for the selected entity if nothing in its branch has a mesh.
+	 * Adds lines to a list: the shapes of all components that have one, such as the range of a point light,
+	 * and axes for a selected entity if nothing in its branch has a mesh.
 	 * Call it once per frame, after Scene::UpdateWorldTransforms().
-	 * @param selected Can be entt::null, or gone
-	 * @param all The lights and cameras that are not selected too
+	 * @param selected Everything below them counts too. An entity can be gone
+	 * @param all Also what is not selected
 	 * @param aspectRatio Of the window, for the views of the cameras
-	 * @param renderer Knows where the sunlight really comes from. nullptr: no shape for the sun
+	 * @param renderer nullptr: no shape for the sun
 	 * @param activeCameraToo For a picture that another camera takes (Chapter 67b)
 	 */
-	VizEngine_API void DrawEntityShapes(const Scene& scene, entt::entity selected, bool all,
-		float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo = false);
+	VizEngine_API void DrawEntityShapes(LineList& lines, const Scene& scene, const std::vector<entt::entity>& selected,
+		bool all, float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo = false);
+
+	// The shapes of our own components (Chapter 71b)
+	void DrawPointLight(const PointLight& light, const ShapeInput& input);
+	void DrawSun(const DirectionalLight& sun, const ShapeInput& input);
+	void DrawCamera(const CameraLens& lens, const ShapeInput& input);
 }
```

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.cpp`:**

```diff
 // VizEngine/src/VizEngine/Renderer/EntityShapes.cpp

 #include "EntityShapes.h"
-#include "DebugDraw.h"
 #include "LightManager.h"
 #include "SceneRenderer.h"
 #include "ShadowPass.h"
+#include "VizEngine/Core/ComponentRegistry.h"
 #include "VizEngine/Core/Scene.h"

 #include <algorithm>
...
 		return glm::vec4(brightness > 0.0f ? diffuse / brightness : glm::vec3(1.0f), 1.0f);
 	}

-	static void DrawSun(const SceneRenderer& renderer)
+	void DrawPointLight(const PointLight& light, const ShapeInput& input)
 	{
+		input.Lines.Sphere(glm::vec3(input.Matrix[3]), light.GetRange(), GetLightColor(light.Diffuse));
+	}
+
+	void DrawCamera(const CameraLens&, const ShapeInput& input)
+	{
+		if (input.World.GetRegistry().all_of<WorldTransform>(input.Entity))
+			input.Lines.Frustum(input.World.GetCamera(input.Entity, input.AspectRatio).GetViewProjectionMatrix(), glm::vec4(1.0f));
+	}
+
+	void DrawSun(const DirectionalLight&, const ShapeInput& input)
+	{
+		// The renderer uses only the first one, see LightManager::Collect()
+		const auto suns = input.World.GetRegistry().view<const DirectionalLight>(entt::exclude<Inactive>);
+		if (!input.Renderer || *suns.begin() != input.Entity) return;
+
 		// Not the component: the hour of the day can decide about the direction, and at night
 		// the light comes from the moon (Chapter 58d)
-		const LightManager& lights = *renderer.GetLightManager();
+		const LightManager& lights = *input.Renderer->GetLightManager();
 		if (!lights.HasDirectionalLight()) return;

 		// It has no place. The arrow ends in the middle of the world, where the box is too
 		const DirectionalLight& sun = lights.GetDirectionalLight();
 		const glm::vec4 color = GetLightColor(sun.Diffuse);
-		DebugDraw::Arrow(-5.0f * sun.GetDirection(), glm::vec3(0.0f), color);
+		input.Lines.Arrow(-5.0f * sun.GetDirection(), glm::vec3(0.0f), color);

-		const ShadowData& shadow = renderer.GetShadowPass()->GetLastResult();
+		const ShadowData& shadow = input.Renderer->GetShadowPass()->GetLastResult();
 		if (shadow.Valid)
-			DebugDraw::Frustum(shadow.LightSpaceMatrix, color);
+			input.Lines.Frustum(shadow.LightSpaceMatrix, color);
 	}

 	// Then it has an outline (Chapter 71)
...
 			|| std::any_of(children.begin(), children.end(), [&](entt::entity child) { return HasMesh(scene, child); });
 	}

-	void DrawEntityShapes(const Scene& scene, entt::entity selected, bool all,
-		float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo)
+	void DrawEntityShapes(LineList& lines, const Scene& scene, const std::vector<entt::entity>& selected,
+		bool all, float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo)
 	{
 		const auto& registry = scene.GetRegistry();
 		// We are inside the view of the active camera, so there is nothing to see. Unless we use another one (Chapter 67b)
 		const entt::entity hidden = activeCameraToo ? entt::entity(entt::null) : scene.GetActiveCamera();
+		const auto isSelected = [&](entt::entity entity)
+		{
+			return std::any_of(selected.begin(), selected.end(), [&](entt::entity each)
+				{ return each == entity || (registry.valid(each) && scene.IsBelow(entity, each)); });
+		};

-		for (auto [entity, world, light] :
-			registry.view<const WorldTransform, const PointLight>(entt::exclude<Inactive>).each())
+		for (const ComponentType& type : ComponentRegistry::GetAll())
 		{
-			if (all || entity == selected)
-				DebugDraw::Sphere(world.GetPosition(), light.GetRange(), GetLightColor(light.Diffuse));
+			// EnTT keeps the components of each type in a storage, which has the number of the type
+			const auto* entities = type.DrawShape ? registry.storage(type.ID) : nullptr;
+			if (!entities) continue;
+			for (entt::entity entity : *entities)
+			{
+				if (entity == hidden || registry.all_of<Inactive>(entity) || !(all || isSelected(entity))) continue;
+				const auto* world = registry.try_get<WorldTransform>(entity);
+				type.DrawShape(registry, entity, { scene, entity, world ? world->Matrix : glm::mat4(1.0f), aspectRatio, renderer, lines });
+			}
 		}

-		for (auto [entity, world, lens] :
-			registry.view<const WorldTransform, const CameraLens>(entt::exclude<Inactive>).each())
+		// A selected entity can be gone. With a mesh, also in one of its children, it has an outline already
+		for (entt::entity entity : selected)
 		{
-			if ((all || entity == selected) && entity != hidden)
-				DebugDraw::Frustum(scene.GetCamera(entity, aspectRatio).GetViewProjectionMatrix(), glm::vec4(1.0f));
-		}
-
-		// The renderer uses only the first one, see LightManager::Collect()
-		const auto suns = registry.view<const DirectionalLight>(entt::exclude<Inactive>);
-		if (renderer && suns.begin() != suns.end() && (all || *suns.begin() == selected))
-			DrawSun(*renderer);
-
-		// The selected entity can be gone. With a mesh, also in one of its children, it has an outline already
-		if (registry.valid(selected) && selected != hidden
-			&& registry.all_of<WorldTransform>(selected) && !HasMesh(scene, selected))
-		{
-			DebugDraw::Axes(registry.get<WorldTransform>(selected).Matrix);
+			if (registry.valid(entity) && entity != hidden && registry.all_of<WorldTransform>(entity) && !HasMesh(scene, entity))
+				lines.Axes(registry.get<WorldTransform>(entity).Matrix);
 		}
 	}
 }
```

**EnTT finds a storage by the number of its type.** `registry.view<Lane>()` needs the type `Lane`, which only the game has. `registry.storage(type.ID)` needs only the number, and gives us all entities that have this component.

**The whole branch counts.** In **Chapter 71**, a click on a lamp selects the copy of the prefab. The light is a child of it. The old function compared only the selected entity itself, so the range of the light stayed invisible.

**Update `VizEngine/src/VizEngine/Game.h`:**

```diff
 // Text and lines on the screen
 #include "VizEngine/GUI/UIManager.h"
 #include "VizEngine/Renderer/DebugDraw.h"
+#include "VizEngine/Renderer/EntityShapes.h"
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     VizEngine/OpenGL/VertexBuffer.h
     VizEngine/OpenGL/VertexBufferLayout.h
     VizEngine/Renderer/DebugDraw.h
+    VizEngine/Renderer/EntityShapes.h
     VizEngine/Renderer/LineList.h
     VizEngine/Renderer/RenderPassData.h
     VizEngine/Renderer/Sky.h
```

The function has a new parameter, so everybody who calls it changes. The Sandbox puts the lines into the view of its window. The second view (**Chapter 67**) does not show them any more:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Tools that need the world transforms, or the result of the hotkeys
 		runtime.AddSystem("Shapes", Phase::LateUpdate, [this](Scene& scene, float)
 			{
-				VizEngine::DrawEntityShapes(scene, m_ShowShapes ? m_SelectedObject : entt::null, m_ShowAllShapes,
-					GetAspectRatio(), m_SceneRenderer);  // Chapter 61
+				// Chapter 61. Only in the window, not in the second view (Chapter 71b)
+				VizEngine::RenderView& window = VizEngine::Engine::Get().GetWindowView();
+				const std::vector<entt::entity> selected = m_ShowShapes ? std::vector{ m_SelectedObject } : std::vector<entt::entity>{};
+				VizEngine::DrawEntityShapes(window.Lines, scene, selected, m_ShowAllShapes, GetAspectRatio(), m_SceneRenderer);
 			}, RunWhenStopped);
 		runtime.AddSystem("Picture", Phase::LateUpdate, [this](Scene&, float) { UpdatePicture(); }, RunWhenStopped);
 		runtime.AddSystem("Second View", Phase::LateUpdate, [this](Scene&, float) { UpdateSecondView(); }, RunWhenStopped);  // Chapter 67
```

**Update `Tests/src/DebugDrawTests.cpp`:**

```diff
 static const glm::vec4 White(1.0f);

 // True if a line starts or ends there
-static bool HasPoint(const glm::vec3& point, float tolerance = 0.01f)
+static bool HasPoint(const glm::vec3& point, const std::vector<VizEngine::DebugLine>& lines = DebugDraw::GetLines())
 {
-	for (const auto& line : DebugDraw::GetLines())
+	const float tolerance = 0.01f;
+	for (const auto& line : lines)
 	{
 		if (glm::distance(glm::vec3(line.From), point) < tolerance || glm::distance(glm::vec3(line.To), point) < tolerance)
 			return true;
...

 TEST_CASE("Which entities have a shape")
 {
+	DebugDraw::Clear();
 	VizEngine::Scene scene;
 	auto& registry = scene.GetRegistry();

...
 	}
 	scene.SetActiveCamera(eye);

+	VizEngine::LineList lines;
 	auto count = [&](entt::entity selected, bool all)
 	{
-		DebugDraw::Clear();
+		lines.Clear();
 		scene.UpdateWorldTransforms();
-		VizEngine::DrawEntityShapes(scene, selected, all, 1.5f, nullptr);
-		return DebugDraw::GetLines().size();
+		VizEngine::DrawEntityShapes(lines, scene, { selected }, all, 1.5f, nullptr);
+		return lines.GetLines().size();
 	};

 	CHECK(count(entt::null, false) == 0);
 	CHECK(count(lamp, false) == 96);        // It has a mesh, so no axes
-	CHECK(HasPoint(glm::vec3(0.0f, 11.0f, 0.0f)));
+	CHECK(HasPoint(glm::vec3(0.0f, 11.0f, 0.0f), lines.GetLines()));
 	CHECK(count(camera, false) == 12 + 3);
 	CHECK(count(eye, false) == 0);          // We look through it
 	CHECK(count(entt::null, true) == 96 + 12);
...

 	scene.Remove(camera);
 	CHECK(count(camera, false) == 0);
-	DebugDraw::Clear();
+
+	// Chapter 71b
+	scene.SetEnabled(lamp, true);
+	const entt::entity copy = scene.Create("Copy");
+	registry.emplace<VizEngine::Transform>(copy);
+	REQUIRE(scene.SetParent(lamp, copy));
+	CHECK(count(copy, false) == 96);        // The light is a part of it
+	VizEngine::DrawEntityShapes(lines, scene, { copy, lamp }, false, 1.5f, nullptr);
+	CHECK(lines.GetLines().size() == 2 * 96);  // Once for both, after the ones from before
+	CHECK(DebugDraw::GetLines().empty());
 }
```

In the editor, the panel of the viewport does it, because the view belongs to it:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 	struct ViewportOptions
 	{
 		int Resolution = 100;  // Percent
-		bool ShowShapes = true;
+		bool ShowShapes = false;  // Of everything. The selected ones always have them (Chapter 71b)
 		bool ShowOverlay = false;
 		bool ShowFrameTime = true;  // The lines of the overlay
 		bool ShowGPUTime = true;
...
 		 * @return True if a click has changed the selection (Chapter 71)
 		 */
 		bool Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme);
+
+		/** After Scene::UpdateWorldTransforms(): shapes for the next picture (Chapter 71b). */
+		void AddHelpers(const VizEngine::Scene& scene);

 		/** The panel itself. It also notes how large the next picture has to be. */
 		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection);
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/UIManager.h>
 #include <VizEngine/OpenGL/Texture.h>
+#include <VizEngine/Renderer/EntityShapes.h>
 #include <VizEngine/Renderer/SceneRenderer.h>

 #define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
...
 				input.Pivot = box->Center;
 		}
 		return input;
+	}
+
+	// ----- Helpers (Chapter 71b) -----
+
+	void ViewportPanel::AddHelpers(const VizEngine::Scene& scene)
+	{
+		VizEngine::DrawEntityShapes(m_View->Lines, scene, m_View->Selected, Options.ShowShapes, 16.0f / 9.0f,
+			&Engine::Get().GetSceneRenderer(), true);
 	}

 	// ----- Selecting (Chapter 71) -----
...
 		m_Camera.DescribeOptions(file);
 		file.AddGroup("Viewport", Options)
 			.Field("Resolution", &ViewportOptions::Resolution, { 50.0f, 100.0f }).Help("Percent. Fewer pixels are faster, but less sharp")
-			.Field("Lights and Cameras", &ViewportOptions::ShowShapes).Help("Draw lines for objects without a mesh")
+			.Field("All Shapes", &ViewportOptions::ShowShapes).Help("Lines for all lights, cameras and components that can draw themselves. Otherwise only for what is selected")
 			.Field("Overlay", &ViewportOptions::ShowOverlay).Help("Numbers in the corner of the viewport")
 			.Field("Overlay: Frame Time", &ViewportOptions::ShowFrameTime)
 			.Field("Overlay: GPU Time", &ViewportOptions::ShowGPUTime).Help("Of the picture of the scene, without the panels")
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		auto& runtime = Engine::Get().GetSceneRuntime();
 		runtime.SetRunning(false);

-		// Lights and cameras have no mesh (Chapter 61). The long name, because the game may have a system "Shapes"
-		runtime.AddSystem("Editor: Shapes", VizEngine::Phase::LateUpdate, [this](VizEngine::Scene& scene, float)
-		{
-			// The selected one always, the others only if somebody wants to see them (Chapter 69)
-			VizEngine::DrawEntityShapes(scene, m_Selection.GetMain(), m_Viewport.Options.ShowShapes, 16.0f / 9.0f,
-				&Engine::Get().GetSceneRenderer(), true);
+		// Lights and cameras have no mesh (Chapter 61). The long name, because the game may have a system "Helpers"
+		runtime.AddSystem("Editor: Helpers", VizEngine::Phase::LateUpdate, [this](VizEngine::Scene& scene, float)
+		{
+			m_Viewport.AddHelpers(scene);  // Chapter 71b
 		}, VizEngine::RunWhenStopped);

 		m_Viewport.Create();
...
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
 		m_Entities.AddCommands(m_Commands);
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
-		addSwitch("View", "Lights and Cameras", "Ctrl+L", m_Viewport.Options.ShowShapes);
+		addSwitch("View", "All Shapes", "Ctrl+L", m_Viewport.Options.ShowShapes);
 		addSwitch("View", "Overlay", "", m_Viewport.Options.ShowOverlay);
 		m_Commands.push_back({ "View", "Focus the Selection", "F", [this]
 		{
```

**The option has a new name in the file.** With the old name, your preferences would still say "on", and you would not see the new default.

Build and start the editor now. Click on a lamp in the street, and you see how far its light reaches.

---

## Step 3: Icons in the Engine

**Create `VizEngine/src/VizEngine/Renderer/IconPass.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/IconPass.h
// Chapter 71b: Viewport Helpers — icons for what has no triangles.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/OpenGL/IndexBuffer.h"
#include "VizEngine/OpenGL/ShaderStorageBuffer.h"
#include "VizEngine/OpenGL/VertexArray.h"
#include "glm.hpp"
#include <entt/entity/entity.hpp>
#include <memory>
#include <vector>

namespace VizEngine
{
	class Camera;
	class Renderer;
	class Shader;
	class Texture;
	struct RenderView;

	// Must match Icon in icon.glsl. The entity fills the gap that std430 leaves after a vec3
	struct ViewIcon
	{
		glm::vec3 Position;
		entt::entity Entity = entt::null;  // Whom a click on it selects
		glm::vec4 Color;
		glm::vec4 Area;                    // In the image: the corner with the smallest u and v, then the opposite one
	};

	struct IconLook
	{
		// How far each pixel is from the edge of its icon: 0.5 on the edge, more inside.
		// Whoever puts icons into a view supplies it. The first row is the top
		std::shared_ptr<Texture> Image;
		float Size = 32.0f;           // Pixels
		float HiddenOpacity = 0.3f;   // Behind something else
	};

	/**
	 * Draws RenderView::Icons: squares that always face the camera and keep their size on the screen.
	 */
	class VizEngine_API IconPass
	{
	public:
		IconLook Look;

		IconPass();

		/** Take the icons of this frame, once and before the first picture. */
		void Upload(const std::vector<RenderView*>& views);

		/** Draw the icons into the framebuffer that is bound. */
		void Render(const RenderView& view, const Camera& camera, Renderer& renderer);

		/** For SelectionPass: draw one of the icons with a number instead of a color (Chapter 71). */
		void DrawNumber(const RenderView& view, size_t index, uint32_t number, bool listAll, const Camera& camera, Renderer& renderer);

	private:
		bool IsReady(const RenderView& view) const;
		void Begin(Shader& shader, const RenderView& view, const Camera& camera);

		std::shared_ptr<Shader> m_Shader;
		std::shared_ptr<Shader> m_NumberShader;
		std::vector<ViewIcon> m_AllIcons;
		ShaderStorageBuffer m_Icons;
		VertexArray m_VertexArray;  // Empty, as for the lines (Chapter 61)
		IndexBuffer m_Indices;
	};
}
```

**The entity is in the gap.** In the layout `std430`, a `vec3` begins at a multiple of 16 bytes, but has only 12. A `uint` after it fits into the remaining 4. The structure has no hole then, and is the same in C++ and in GLSL. `static_assert` in the next file checks its size.

**Create `VizEngine/src/VizEngine/Renderer/IconPass.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/IconPass.cpp

#include "IconPass.h"
#include "RenderView.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <algorithm>
#include <exception>

namespace VizEngine
{
	static_assert(sizeof(ViewIcon) == 48, "icon.glsl expects this size");

	static const unsigned int s_Corners[] = { 0, 1, 2, 2, 1, 3 };

	IconPass::IconPass()
		: m_Indices(s_Corners, 6)
	{
		try
		{
			m_Shader = std::make_shared<Shader>("resources/shaders/icon.shader");
			m_NumberShader = std::make_shared<Shader>("resources/shaders/icon_id.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("IconPass: Icons stay invisible: {}", e.what());
		}
	}

	void IconPass::Upload(const std::vector<RenderView*>& views)
	{
		m_AllIcons.clear();
		for (RenderView* view : views)
		{
			// The closest one last, on top of the others
			const glm::vec3 eye = view->ActiveCamera->GetPosition();
			std::sort(view->Icons.begin(), view->Icons.end(), [&](const ViewIcon& a, const ViewIcon& b)
			{
				return glm::distance(a.Position, eye) > glm::distance(b.Position, eye);
			});
			view->FirstIcon = static_cast<int>(m_AllIcons.size());
			m_AllIcons.insert(m_AllIcons.end(), view->Icons.begin(), view->Icons.end());
		}
		if (!m_AllIcons.empty())
			m_Icons.SetData(m_AllIcons.data(), m_AllIcons.size() * sizeof(ViewIcon));
	}

	bool IconPass::IsReady(const RenderView& view) const
	{
		return m_Shader && m_NumberShader && Look.Image && !view.Icons.empty();
	}

	void IconPass::Begin(Shader& shader, const RenderView& view, const Camera& camera)
	{
		m_Icons.Bind(3);  // 2 is the list of hits (Chapter 71)
		Look.Image->Bind(TextureSlots::Custom1);
		shader.Bind();
		shader.SetMatrix4fv("u_View", camera.GetViewMatrix());
		shader.SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
		shader.SetVec2("u_ScreenSize", glm::vec2(view.Width, view.Height));
		shader.SetFloat("u_Size", Look.Size);
	}

	void IconPass::Render(const RenderView& view, const Camera& camera, Renderer& renderer)
	{
		if (!IsReady(view)) return;
		Begin(*m_Shader, view, camera);
		m_Shader->SetInt("u_First", view.FirstIcon);
		m_Shader->SetFloat("u_HiddenOpacity", Look.HiddenOpacity);
		view.HDRDepth->Bind(TextureSlots::Custom0);

		renderer.SetViewport(0, 0, view.Width, view.Height);
		renderer.DisableDepthTest();  // The shader compares with the depth of the scene
		renderer.DisableFaceCulling();
		renderer.EnableBlending();
		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
		renderer.DrawInstanced(m_VertexArray, m_Indices, *m_Shader, static_cast<int>(view.Icons.size()));
		renderer.DisableBlending();
		renderer.EnableDepthTest();
		view.HDRDepth->Unbind();  // It is an attachment of other passes
	}

	void IconPass::DrawNumber(const RenderView& view, size_t index, uint32_t number, bool listAll, const Camera& camera, Renderer& renderer)
	{
		if (!IsReady(view)) return;
		Begin(*m_NumberShader, view, camera);
		m_NumberShader->SetInt("u_First", view.FirstIcon + static_cast<int>(index));
		m_NumberShader->SetInt("u_Number", static_cast<int>(number));
		m_NumberShader->SetBool("u_ListAll", listAll);
		renderer.DisableFaceCulling();
		renderer.DrawInstanced(m_VertexArray, m_Indices, *m_NumberShader, 1);
	}
}
```

**The closest icon comes last.** There is no depth test between icons, so the last one is on top. A click takes the closest one, and that should be the one you see.

Both shaders have the same vertex shader:

**Create `VizEngine/src/resources/shaders/icon.glsl`:**

```glsl
// Chapter 71b: the vertex shader of both icon shaders

// Must match ViewIcon in IconPass.h
struct Icon
{
    vec3 Position;
    uint Entity;
    vec4 Color;
    vec4 Area;
};

layout(std430, binding = 3) readonly buffer IconBuffer
{
    Icon icons[];
};

uniform int u_First;  // Where the list begins in the buffer
uniform mat4 u_View;
uniform mat4 u_Projection;
uniform vec2 u_ScreenSize;
uniform float u_Size;  // In pixels

out vec2 v_TexCoords;
flat out vec4 v_Color;

void main()
{
    Icon icon = icons[u_First + gl_InstanceID];
    vec3 view = (u_View * vec4(icon.Position, 1.0)).xyz;

    // An icon right in front of the eye would only be in the way
    float distance = -view.z;
    float opacity = smoothstep(0.5, 1.0, distance);
    v_Color = vec4(icon.Color.rgb, icon.Color.a * opacity);
    if (opacity < 0.1)
    {
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);  // Outside of the screen
        return;
    }

    // It counts as a ball, and we see its front. Otherwise a lamp would hide the icon of the light in it.
    // Moving it towards the eye changes the depth, but not the place on the screen
    float radius = max(0.3, u_Size * distance / (u_ScreenSize.y * u_Projection[1][1]));
    vec4 clip = u_Projection * vec4(view * max(1.0 - radius / distance, 0.1), 1.0);

    // Corner 0 is at the bottom left, 1 at the bottom right, 2 at the top left. In the image, v goes down
    vec2 corner = vec2(gl_VertexID % 2, gl_VertexID / 2);
    v_TexCoords = mix(icon.Area.xw, icon.Area.zy, corner);
    clip.xy += (2.0 * corner - 1.0) * u_Size / u_ScreenSize * clip.w;
    gl_Position = clip;
}
```

**An icon counts as a ball.** The light of a street lamp is in the middle of its glass. With the exact depth, the glass and the metal around it would always hide the icon. So we use the front of a ball around the place. Its radius is the one that the icon has on the screen, but at least 0.3 m, or it would be too small for a lamp close to us. The ball is moved towards the eye, and a point that moves along its ray stays at the same pixel.

**In front of the eye**, there is nothing. The editor starts at the place of the camera of the scene (**Chapter 67b**). Its icon would stand in the middle of the picture. Below one meter it fades away, and at half a meter it is gone.

**Create `VizEngine/src/resources/shaders/icon.shader`:**

```glsl
#shader vertex
#version 460 core

#include "icon.glsl"


#shader fragment
#version 460 core

out vec4 FragColor;

in vec2 v_TexCoords;
flat in vec4 v_Color;

layout(binding = 12) uniform sampler2D u_DepthTexture;
layout(binding = 13) uniform sampler2D u_Image;

uniform float u_HiddenOpacity;

void main()
{
    // 0.5 is the edge of the icon. Everything up to 0.3 is a dark border, so it is visible on any background
    float field = texture(u_Image, v_TexCoords).r;
    float soft = 0.7 * fwidth(field);
    float inside = smoothstep(0.5 - soft, 0.5 + soft, field);
    float opacity = smoothstep(0.3 - soft, 0.3 + soft, field) * v_Color.a;

    if (gl_FragCoord.z > texelFetch(u_DepthTexture, ivec2(gl_FragCoord.xy), 0).r)
        opacity *= u_HiddenOpacity;
    FragColor = vec4(v_Color.rgb * inside, opacity);
}
```

**`fwidth(field)`** is again the difference to the neighbor. A small icon needs a soft edge that is wide in the image, and a large one a narrow edge. With this value, the edge is always about one pixel on the screen.

**Create `VizEngine/src/resources/shaders/icon_id.shader`:**

```glsl
#shader vertex
#version 460 core

#include "icon.glsl"


#shader fragment
#version 460 core

in vec2 v_TexCoords;

layout(binding = 13) uniform sampler2D u_Image;

#include "entity_id.glsl"

void main()
{
    if (texture(u_Image, v_TexCoords).r < 0.3)
        discard;  // Outside of the border
    WriteNumber();
}
```

**This shader writes the number of the entity**, as the ones for objects do (**Chapter 71**). The border belongs to the icon, so you do not have to hit a thin line.

**Update `VizEngine/src/VizEngine/Renderer/SelectionPass.h`:**

```diff
 	class Camera;
 	class Framebuffer;
 	class FullscreenQuad;
+	class IconPass;
 	class Renderer;
 	class Scene;
 	class Shader;
...
 		SelectionPass();

 		/** Answer RenderView::Question. RenderView::TakeAnswer() has the answer in the next frame. */
-		void Pick(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer);
+		void Pick(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer, IconPass& icons);

 		/** Mark the pixels of the selected entities. False if there are none. */
-		bool Mark(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer);
+		bool Mark(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer, IconPass& icons);

 		/** After Mark(): draw the line into the framebuffer that is bound. */
 		void DrawOutline(const RenderView& view, Renderer& renderer, FullscreenQuad& quad);
```

**Update `VizEngine/src/VizEngine/Renderer/SelectionPass.cpp`:**

```diff
 // VizEngine/src/VizEngine/Renderer/SelectionPass.cpp

 #include "SelectionPass.h"
+#include "IconPass.h"
 #include "RenderView.h"
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Mesh.h"
...
 			DrawBranch(scene, child, number, renderer);
 	}

-	void SelectionPass::Pick(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer)
+	void SelectionPass::Pick(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer, IconPass& icons)
 	{
 		if (!view.Question) return;
 		PickArea area = *view.Question;
...
 			Draw(scene, entity, entt::to_integral(entity), renderer);
 		for (entt::entity entity : scene.GetRegistry().view<const MeshRenderer, const Instances>(entt::exclude<Inactive>))
 			Draw(scene, entity, entt::to_integral(entity), renderer);
+		for (size_t i = 0; i < view.Icons.size(); i++)  // Chapter 71b
+			icons.DrawNumber(view, i, entt::to_integral(view.Icons[i].Entity), area.All, camera, renderer);

 		renderer.DisableFaceCulling();
 		renderer.EnableDepthTest();
...
 		return color << 24 | index;
 	}

-	bool SelectionPass::Mark(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer)
+	bool SelectionPass::Mark(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer, IconPass& icons)
 	{
 		// They can be gone since they were selected (Chapter 51)
 		const auto isThere = [&](entt::entity entity) { return scene.GetRegistry().valid(entity); };
...
 		renderer.SetDepthFunc(GL_LEQUAL);  // An entity below another selected one is drawn twice. The later mark counts

 		Begin(camera, false);
-		if (isThere(view.Pointed))
-			DrawBranch(scene, view.Pointed, MakeMark(1, 0), renderer);
+		const auto mark = [&](entt::entity entity, uint32_t number)
+		{
+			if (!isThere(entity)) return;
+			DrawBranch(scene, entity, number, renderer);
+			for (size_t i = 0; i < view.Icons.size(); i++)  // Chapter 71b
+			{
+				const entt::entity owner = view.Icons[i].Entity;
+				if (isThere(owner) && (owner == entity || scene.IsBelow(owner, entity)))
+					icons.DrawNumber(view, i, number, false, camera, renderer);
+			}
+		};
+		mark(view.Pointed, MakeMark(1, 0));
 		for (uint32_t i = 0; i < view.Selected.size(); i++)
-			if (isThere(view.Selected[i]))
-				DrawBranch(scene, view.Selected[i], MakeMark(i + 1 == view.Selected.size() ? 3 : 2, i), renderer);
+			mark(view.Selected[i], MakeMark(i + 1 == view.Selected.size() ? 3 : 2, i));

 		renderer.SetDepthFunc(GL_LESS);
 		renderer.DisableFaceCulling();
```

This is all that clicks need. The panel asks which entity is at a pixel, and does not care whether an object or an icon has written the answer. The rectangle, the list, the highlight and the outline work too.

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "DeferredRenderPath.h"
 #include "DepthNormalPrepass.h"
 #include "ForwardPlusRenderPath.h"
+#include "IconPass.h"
 #include "LineList.h"
 #include "RenderPassData.h"
 #include "SSAOEffect.h"
...

 		// Helpers that no other picture shows (Chapter 71b)
 		LineList Lines;                 // Engine::Run() empties it after each frame, like DebugDraw
+		std::vector<ViewIcon> Icons;    // Stay until somebody changes them

 		// =====================================================================
 		// What the renderer keeps here
...

 		// Where the lists of this view begin in the buffers of their passes (Chapter 71b)
 		int FirstLine = 0;
+		int FirstIcon = 0;

 		// Must survive until the next frame
 		SSRHistory LastFrame;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class RenderPath;
 	class ShadowPass;
 	class DebugLinePass;
+	class IconPass;
 	class DepthNormalPrepass;
 	class SSAOEffect;
 	class SSREffect;
...
 	 *   5. Transparent objects
 	 *   6. Post-processing (Bloom -> Tone Mapping -> Color Grading)
 	 *   7. The outline of the selected entities (Chapter 71)
-	 *   8. Debug lines (Chapter 61)
+	 *   8. Debug lines (Chapter 61) and icons (Chapter 71b)
 	 *
 	 * The engine has one and calls Render() in each frame, see Engine::GetSceneRenderer()
 	 * (Chapter 65b). It works without any setup.
...
 		// Debug lines (Chapter 61). What they show comes from DebugDraw
 		DebugLinePass* GetDebugLines() { return m_DebugLines.get(); }

+		// Icons (Chapter 71b). Which ones is in RenderView::Icons, their image and size in IconPass::Look
+		IconPass* GetIcons() { return m_Icons.get(); }
+
 		// Frustum culling (Chapter 62)
 		void SetEnableCulling(bool enable) { m_EnableCulling = enable; }
 		bool GetEnableCulling() const { return m_EnableCulling; }
...
 		bool m_EnableSSR = true;
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 		std::unique_ptr<DebugLinePass> m_DebugLines;         // Chapter 61
+		std::unique_ptr<IconPass> m_Icons;                   // Chapter 71b

 		// Culling (Chapter 62). The list is made again in each frame
 		std::vector<entt::entity> m_ShadowCasters;   // In the box of the sun
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "DebugDraw.h"
 #include "DebugLinePass.h"
 #include "DepthNormalPrepass.h"
+#include "IconPass.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
 #include "SelectionPass.h"
...
 		// Create the pass for debug lines (Chapter 61)
 		m_DebugLines = std::make_unique<DebugLinePass>();

+		// Create the helpers of a viewport (Chapter 71b)
+		m_Icons = std::make_unique<IconPass>();
+
 		// Create the outline of the selected entities (Chapter 71)
 		m_Selection = std::make_unique<SelectionPass>();

...
 		// The rest of the frame, once per view (Chapter 67)
 		// =====================================================================
 		m_DebugLines->Upload(pictures);
+		m_Icons->Upload(pictures);
 		for (RenderView* view : pictures)
 		{
 			// Around all passes of the view, so that a tool shows which picture they belong to
...
 		// =====================================================================
 		{
 			GPUTimer::Scope scope(&view.Timer, "Outline");
-			m_Selection->Pick(view, scene, camera, renderer);
-			if (m_EnableOutlines && m_Selection->Mark(view, scene, camera, renderer))
+			m_Selection->Pick(view, scene, camera, renderer, *m_Icons);
+			if (m_EnableOutlines && m_Selection->Mark(view, scene, camera, renderer, *m_Icons))
 			{
 				if (view.PictureTarget)
 					view.PictureTarget->Bind();
...
 		{
 			GPUTimer::Scope scope(&view.Timer, "Debug lines");
 			m_DebugLines->Render(view, camera, renderer);
+		}
+		if (!view.Icons.empty())  // Chapter 71b
+		{
+			GPUTimer::Scope scope(&view.Timer, "Icons");
+			m_Icons->Render(view, camera, renderer);
 		}
 		if (view.PictureTarget)
 			view.PictureTarget->Unbind();
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/SelectionPass.cpp
     src/VizEngine/Renderer/EntityShapes.cpp
     src/VizEngine/Renderer/LineList.cpp
+    src/VizEngine/Renderer/IconPass.cpp
 )

 set(VIZENGINE_HEADERS
...
     src/VizEngine/Renderer/SelectionPass.h
     src/VizEngine/Renderer/EntityShapes.h
     src/VizEngine/Renderer/LineList.h
+    src/VizEngine/Renderer/IconPass.h
 )

 # Vendor sources
```

---

## Step 4: Icons in the Editor

The engine draws icons, but it has none. The editor makes the image from its font:

**Create `Editor/src/Core/IconImage.h`:**

```cpp
// Editor/src/Core/IconImage.h
// Chapter 71b: Viewport Helpers — letters of the icon font as an image for IconPass.

#pragma once

#include <glm.hpp>

#include <filesystem>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace Editor
{
	struct IconImage
	{
		int Width = 0;
		int Height = 0;
		// One byte for each pixel: how far it is from the edge of the letter. 128 is the edge, inside is more.
		// Unlike a picture of the letter, it can be drawn in any size and stays sharp
		std::vector<unsigned char> Pixels;
		std::map<std::string, glm::vec4> Areas;  // As in ViewIcon. A letter that the font does not have is missing
	};

	/** Empty if the font cannot be read. */
	IconImage MakeIconImage(const std::filesystem::path& font, const std::set<std::string>& letters);
}
```

**Create `Editor/src/Core/IconImage.cpp`:**

```cpp
// Editor/src/Core/IconImage.cpp

#include "IconImage.h"

// ImGui brings this library along, and keeps its own copy to itself. So do we
#define STBTT_STATIC
#define STB_TRUETYPE_IMPLEMENTATION
#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#elif defined(_MSC_VER)
#pragma warning(push)
#pragma warning(disable : 4505)  // Functions that nobody calls
#endif
#include <imstb_truetype.h>
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#elif defined(_MSC_VER)
#pragma warning(pop)
#endif

#include <algorithm>
#include <fstream>
#include <iterator>

namespace Editor
{
	// Each letter gets a square, and a border around it in which the distance goes down to 0
	static constexpr int s_Letter = 48;
	static constexpr int s_Border = 8;
	static constexpr int s_Cell = s_Letter + 2 * s_Border;

	// The number of the letter in Unicode. All icons are in a range that takes three bytes in UTF-8
	static int GetCode(const std::string& letter)
	{
		if (letter.size() != 3) return 0;
		return (letter[0] & 0x0F) << 12 | (letter[1] & 0x3F) << 6 | (letter[2] & 0x3F);
	}

	IconImage MakeIconImage(const std::filesystem::path& font, const std::set<std::string>& letters)
	{
		std::ifstream stream(font, std::ios::binary);
		const std::vector<unsigned char> bytes{ std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>() };
		stbtt_fontinfo info;
		if (letters.empty() || bytes.empty() || !stbtt_InitFont(&info, bytes.data(), 0)) return {};

		IconImage image;
		image.Width = s_Cell * static_cast<int>(letters.size());
		image.Height = s_Cell;
		image.Pixels.resize(static_cast<size_t>(image.Width) * image.Height);
		int left = 0;
		for (const std::string& letter : letters)
		{
			const int glyph = stbtt_FindGlyphIndex(&info, GetCode(letter));
			int x0, y0, x1, y1;
			if (glyph == 0 || !stbtt_GetGlyphBox(&info, glyph, &x0, &y0, &x1, &y1)) continue;

			// A wide letter such as the camera should not be larger than the others
			const float scale = static_cast<float>(s_Letter) / std::max(x1 - x0, y1 - y0);
			int width, height, offsetX, offsetY;
			unsigned char* field = stbtt_GetGlyphSDF(&info, scale, glyph, s_Border, 128, 128.0f / s_Border,
				&width, &height, &offsetX, &offsetY);
			if (!field) continue;
			const int shownWidth = std::min(width, s_Cell), shownHeight = std::min(height, s_Cell);
			const int x = left + (s_Cell - shownWidth) / 2, y = (s_Cell - shownHeight) / 2;
			for (int row = 0; row < shownHeight; row++)
				std::copy_n(field + row * width, shownWidth, image.Pixels.begin() + (y + row) * image.Width + x);
			stbtt_FreeSDF(field, nullptr);

			image.Areas[letter] = glm::vec4(static_cast<float>(left) / image.Width, 0.0f,
				static_cast<float>(left + s_Cell) / image.Width, 1.0f);
			left += s_Cell;
		}
		return image;
	}
}
```

**`imstb_truetype.h`** reads fonts, and comes with ImGui. `stbtt_GetGlyphSDF()` returns the distance field of a letter. SDF is short for *signed distance field*: inside the letter, the distance counts as positive, and outside as negative. Here, 128 stands for 0.

**The largest side gets 48 pixels.** In the font, the camera is wider than the light bulb. In the viewport, all icons should look equally large.

Which entity gets which icon?

**Update `Editor/src/Core/HierarchyLines.h`:**

```diff

 	/** The same as a word. For Other, it is the name of a component, such as "Door". */
 	std::string GetKindName(const VizEngine::Scene& scene, entt::entity entity);
+
+	/** The icon that a component of the game brings (Chapter 71b). nullptr if none does. */
+	const char* FindGameIcon(const VizEngine::Scene& scene, entt::entity entity);

 	/** "(no name)" if it has none, because a file can leave it out (Chapter 59). */
 	std::string GetName(const VizEngine::Scene& scene, entt::entity entity);
```

**Update `Editor/src/Core/HierarchyLines.cpp`:**

```diff
 			case EntityKind::Empty: break;
 		}
 		return "Empty";
+	}
+
+	const char* FindGameIcon(const Scene& scene, entt::entity entity)
+	{
+		for (const ComponentType& type : ComponentRegistry::GetAll())
+		{
+			if (!type.Icon.empty() && type.Has(scene.GetRegistry(), entity)) return type.Icon.c_str();
+		}
+		return nullptr;
 	}

 	std::string GetName(const Scene& scene, entt::entity entity)
```

**Create `Editor/src/Core/ViewportIcons.h`:**

```cpp
// Editor/src/Core/ViewportIcons.h
// Chapter 71b: Viewport Helpers — which entities have an icon in the viewport.

#pragma once

#include <VizEngine/Core/Scene.h>

#include <set>
#include <string>
#include <vector>

namespace Editor
{
	struct IconOptions
	{
		bool Show = true;
		bool Lights = true;
		bool Cameras = true;
		bool Sky = true;    // Sun and sky
		bool Game = true;   // Components that bring an icon
		float Size = 32.0f;            // Pixels of the screen
		float HiddenOpacity = 0.3f;    // Behind other objects
	};

	struct EntityIcon
	{
		entt::entity Entity = entt::null;
		glm::vec3 Position;
		glm::vec3 Color;
		std::string Letter;  // See Icons.h
	};

	/**
	 * One icon for each entity at most, and only if it has a place in the world and is switched on.
	 * Call it after Scene::UpdateWorldTransforms().
	 * @param color Of all icons but the lights, which have their own
	 */
	std::vector<EntityIcon> ListIcons(const VizEngine::Scene& scene, const IconOptions& options, const glm::vec3& color);

	/** All letters that ListIcons() can use with the components that are registered now. */
	std::set<std::string> ListIconLetters();
}
```

**Create `Editor/src/Core/ViewportIcons.cpp`:**

```cpp
// Editor/src/Core/ViewportIcons.cpp

#include "ViewportIcons.h"
#include "HierarchyLines.h"
#include "Icons.h"

#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>

#include <algorithm>

namespace Editor
{
	using VizEngine::ComponentRegistry;
	using VizEngine::ComponentType;

	// Without its brightness, which can be far above 1
	static glm::vec3 GetLightColor(const glm::vec3& diffuse)
	{
		const float brightness = std::max({ diffuse.r, diffuse.g, diffuse.b });
		return brightness > 0.0f ? diffuse / brightness : glm::vec3(1.0f);
	}

	std::vector<EntityIcon> ListIcons(const VizEngine::Scene& scene, const IconOptions& options, const glm::vec3& color)
	{
		std::vector<EntityIcon> icons;
		if (!options.Show) return icons;

		const entt::registry& registry = scene.GetRegistry();
		for (auto [entity, world] : registry.view<const VizEngine::WorldTransform>(entt::exclude<VizEngine::Inactive>).each())
		{
			const auto add = [&, place = world.GetPosition()](const glm::vec3& tint, const std::string& letter)
			{
				icons.push_back({ entity, place, tint, letter });
			};
			if (const char* icon = FindGameIcon(scene, entity); options.Game && icon)
				add(color, icon);
			else if (options.Cameras && registry.all_of<VizEngine::CameraLens>(entity))
				add(color, Icons::Camera);
			else if (const auto* sun = registry.try_get<VizEngine::DirectionalLight>(entity); options.Sky && sun)
				add(GetLightColor(sun->Diffuse), Icons::Sun);
			else if (const auto* light = registry.try_get<VizEngine::PointLight>(entity); options.Lights && light)
				add(GetLightColor(light->Diffuse), Icons::Bulb);
			else if (options.Sky && registry.all_of<VizEngine::Environment>(entity))
				add(color, Icons::Sky);
		}
		return icons;
	}

	std::set<std::string> ListIconLetters()
	{
		std::set<std::string> letters = { Icons::Camera, Icons::Sun, Icons::Bulb, Icons::Sky, Icons::Component };
		for (const ComponentType& type : ComponentRegistry::GetAll())
		{
			if (!type.Icon.empty())
				letters.insert(type.Icon);
		}
		return letters;
	}
}
```

**Only what has a place gets an icon.** The moon of DuckDuckRun is a direction, without a `Transform`. An icon for it would have to stand somewhere, and each place would be wrong. If you give it a `Transform`, it gets an icon there. The light does not change.

The tree used a puzzle piece for each component of a game. It shows the same icon as the viewport now:

**Update `Editor/src/Panels/HierarchyPanel.h`:**

```diff
 namespace Editor
 {
 	// Chapter 70
-	const char* GetIcon(EntityKind kind);
+	const char* GetIcon(const VizEngine::Scene& scene, entt::entity entity);
 	inline constexpr const char* EntityPayload = "Entities";  // While they are dragged: a list of entt::entity

 	struct HierarchyOptions : LineOptions
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 		return ImVec4(color.x, color.y, color.z, alpha);
 	}

-	const char* GetIcon(EntityKind kind)
-	{
+	const char* GetIcon(const Scene& scene, entt::entity entity)
+	{
+		// What the game says about an entity is more special than what we know. But a copy should look like one
+		const EntityKind kind = GetKind(scene, entity);
+		if (const char* icon = FindGameIcon(scene, entity); icon && kind != EntityKind::Prefab) return icon;
 		switch (kind)
 		{
 			case EntityKind::Prefab: return Icons::Cubes;
...
 		if (Options.ShowIcons)
 		{
 			// The icons are not equally wide, but the names begin at the same place
-			const char* icon = GetIcon(GetKind(scene, line.Entity));
+			const char* icon = GetIcon(scene, line.Entity);
 			const float width = 1.5f * ImGui::GetFontSize();
 			ImGui::SameLine(0.0f, 0.0f);
 			const ImVec2 place = ImGui::GetCursorScreenPos();
```

**Update `Editor/src/Panels/FieldWidgets.cpp`:**

```diff
 		if (m_IsMixed)
 			preview = s_Mixed;
 		else if (isValid)
-			preview = std::string(GetIcon(GetKind(*m_Scene, *value))) + "  " + GetName(*m_Scene, *value);
+			preview = std::string(GetIcon(*m_Scene, *value)) + "  " + GetName(*m_Scene, *value);
 		else if (const auto* kept = registry.try_get<VizEngine::KeptReferences>(m_Entities->front()); kept && kept->IDs.contains(VizEngine::KeptReferences::GetKey(m_Place.Type->Name, m_Place.Field->Name, m_Place.Element)))
 			preview = "Missing";  // Chapter 69d

...
 		{
 			std::vector<PickerItem> items = { { "None" } };
 			for (auto [entity, name] : m_Scene->GetRegistry().view<VizEngine::Name>().each())
-				items.push_back({ name.Value, "", GetIcon(GetKind(*m_Scene, entity)), entity });
+				items.push_back({ name.Value, "", GetIcon(*m_Scene, entity), entity });
 			std::stable_sort(items.begin() + 1, items.end(), [](const PickerItem& a, const PickerItem& b) { return a.Name < b.Name; });
 			return items;
 		});
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 		}

 		// The name counts at the end, because an entity needs one while somebody types too
-		ImGui::TextUnformatted(GetIcon(GetKind(scene, main)));
+		ImGui::TextUnformatted(GetIcon(scene, main));
 		ImGui::SameLine();
 		if (!m_IsNaming)
 			m_NewName = GetName(scene, main);
...
 				if (i == 0 || lines[i - 1].Entity != change.Entity)
 				{
 					ImGui::AlignTextToFramePadding();
-					if (ImGui::Selectable((std::string(GetIcon(GetKind(scene, change.Entity))) + "  " + GetName(scene, change.Entity)).c_str()))
+					if (ImGui::Selectable((std::string(GetIcon(scene, change.Entity)) + "  " + GetName(scene, change.Entity)).c_str()))
 						m_Next = [this, change] { m_Widgets.Show(change.Entity); };
 				}
 				ImGui::Indent();
```

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 #include "Core/EditorCamera.h"
 #include "Core/Picking.h"
 #include "Core/Theme.h"
+#include "Core/ViewportIcons.h"

 #include <VizEngine/Core/Scene.h>
 #include <VizEngine/Renderer/RenderView.h>

+#include <map>
+#include <set>
 #include <string>
 #include <vector>

...
 	public:
 		ViewportOptions Options;
 		SelectingOptions Selecting;  // Chapter 71
+		IconOptions Icons;           // Chapter 71b

 		static constexpr const char* Name = "Viewport";

...
 		 */
 		bool Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme);

-		/** After Scene::UpdateWorldTransforms(): shapes for the next picture (Chapter 71b). */
-		void AddHelpers(const VizEngine::Scene& scene);
+		/** After Scene::UpdateWorldTransforms(): shapes and icons for the next picture (Chapter 71b). */
+		void AddHelpers(const VizEngine::Scene& scene, const Theme& theme);

 		/** The panel itself. It also notes how large the next picture has to be. */
 		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection);
...
 	private:
 		CameraInput ReadInput(const VizEngine::Scene& scene, const Selection& selection);
 		void DrawOverlay() const;
+		void UpdateIcons(const VizEngine::Scene& scene, const Theme& theme);  // Chapter 71b

 		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
 		EditorCamera m_Camera;
...
 		bool m_OpenList = false;
 		bool m_WasListUsed = false;
 		entt::entity m_Pointed = entt::null;
+
+		// Chapter 71b
+		std::set<std::string> m_Letters;  // In the image of the icons
+		std::map<std::string, glm::vec4> m_IconAreas;
 	};
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 // Editor/src/Panels/ViewportPanel.cpp

 #include "ViewportPanel.h"
+#include "Core/IconImage.h"
 #include "HierarchyPanel.h"
+#include "Icons.h"

 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Input.h>
...

 	// ----- Helpers (Chapter 71b) -----

-	void ViewportPanel::AddHelpers(const VizEngine::Scene& scene)
+	void ViewportPanel::AddHelpers(const VizEngine::Scene& scene, const Theme& theme)
 	{
 		VizEngine::DrawEntityShapes(m_View->Lines, scene, m_View->Selected, Options.ShowShapes, 16.0f / 9.0f,
 			&Engine::Get().GetSceneRenderer(), true);
+		UpdateIcons(scene, theme);
+	}
+
+	void ViewportPanel::UpdateIcons(const VizEngine::Scene& scene, const Theme& theme)
+	{
+		VizEngine::IconLook& look = Engine::Get().GetSceneRenderer().GetIcons()->Look;
+		look.Size = Icons.Size * ImGui::GetIO().DisplayFramebufferScale.y * Options.Resolution / 100.0f;
+		look.HiddenOpacity = Icons.HiddenOpacity;
+
+		// A new build of the game can bring new icons, and the engine makes a new renderer for it, without our image
+		const bool isLost = !look.Image && !m_IconAreas.empty();
+		if (std::set<std::string> letters = ListIconLetters(); isLost || letters != m_Letters)
+		{
+			const IconImage image = MakeIconImage(VizEngine::Paths::Resolve("resources/editor/fonts/FontAwesome6-Solid.ttf"), letters);
+			m_Letters = std::move(letters);
+			m_IconAreas = image.Areas;
+			look.Image.reset();
+			if (!image.Areas.empty())
+			{
+				look.Image = std::make_shared<VizEngine::Texture>(image.Pixels.data(), image.Width, image.Height, 1);
+				look.Image->SetName("Icons");
+			}
+		}
+
+		m_View->Icons.clear();
+		for (const EntityIcon& icon : ListIcons(scene, Icons, theme.Text))
+		{
+			auto area = m_IconAreas.find(icon.Letter);
+			if (area == m_IconAreas.end())
+				area = m_IconAreas.find(Editor::Icons::Component);  // The font does not have this letter
+			if (area != m_IconAreas.end())
+				m_View->Icons.push_back({ icon.Position, icon.Entity, glm::vec4(icon.Color, 1.0f), area->second });
+		}
 	}

 	// ----- Selecting (Chapter 71) -----
...
 			if (!scene.GetRegistry().valid(entity)) continue;
 			const entt::entity copy = FindClickTarget(scene, entity, {});
 			ImGui::PushID(static_cast<int>(entt::to_integral(entity)));
-			std::string name = fmt::format("{}  {}", GetIcon(GetKind(scene, entity)), GetName(scene, entity));
+			std::string name = fmt::format("{}  {}", GetIcon(scene, entity), GetName(scene, entity));
 			if (ImGui::MenuItem(name.c_str(), copy != entity ? GetName(scene, copy).c_str() : nullptr, selection.Contains(scene.GetID(entity))))
 			{
 				if (!ImGui::GetIO().KeyShift)
...
 			.Field("Outline Width", &SelectingOptions::OutlineWidth, { 1.0f, 8.0f }).Help("Pixels")
 			.Field("Outline behind Objects", &SelectingOptions::HiddenOpacity, { 0.0f, 1.0f }).Help("How strong the outline is where something hides the object. 0: not visible")
 			.Field("Reach", &SelectingOptions::Reach, { 0.0f, 20.0f }).Help("Pixels. A click finds thin objects at this distance too");
+		file.AddGroup("Icons", Icons)
+			.Field("Show", &IconOptions::Show).Help("Icons for what has no mesh. A click selects it")
+			.Field("Lights", &IconOptions::Lights)
+			.Field("Cameras", &IconOptions::Cameras)
+			.Field("Sun and Sky", &IconOptions::Sky).Help("If they have a Transform. Otherwise they have no place")
+			.Field("Components of the Game", &IconOptions::Game).Help("Those that bring an icon")
+			.Field("Size", &IconOptions::Size, { 12.0f, 96.0f }).Help("Pixels")
+			.Field("Behind Objects", &IconOptions::HiddenOpacity, { 0.0f, 1.0f }).Help("How strong an icon is where something hides it. 0: not visible");
 	}
 }
```

**A new build of the game can bring a new icon** (**Chapter 66e**). So the panel compares the letters in each frame, which are only a few. The image is made again when they are different. It is also made again when the renderer has none: after a new build, the engine has a new renderer (**Chapter 66e**).

**The size is in pixels of the screen.** With a resolution of 50 percent, the picture has only half as many pixels, and is made larger afterwards. So the icon gets half the size too.

**`Editor::Icons::Component`** needs its full name here. Inside of the panel, `Icons` is the member with the options.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		// Lights and cameras have no mesh (Chapter 61). The long name, because the game may have a system "Helpers"
 		runtime.AddSystem("Editor: Helpers", VizEngine::Phase::LateUpdate, [this](VizEngine::Scene& scene, float)
 		{
-			m_Viewport.AddHelpers(scene);  // Chapter 71b
+			m_Viewport.AddHelpers(scene, m_Appearance.GetTheme());  // Chapter 71b
 		}, VizEngine::RunWhenStopped);

 		m_Viewport.Create();
...
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
 		m_Entities.AddCommands(m_Commands);
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
+		addSwitch("View", "Icons", "", m_Viewport.Icons.Show);
 		addSwitch("View", "All Shapes", "Ctrl+L", m_Viewport.Options.ShowShapes);
 		addSwitch("View", "Overlay", "", m_Viewport.Options.ShowOverlay);
 		m_Commands.push_back({ "View", "Focus the Selection", "F", [this]
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/HierarchyLines.h
     src/Core/History.cpp
     src/Core/History.h
+    src/Core/IconImage.cpp
+    src/Core/IconImage.h
     src/Core/IdleTimer.h
     src/Core/Layout.cpp
     src/Core/Layout.h
...
     src/Core/Style.h
     src/Core/Theme.cpp
     src/Core/Theme.h
+    src/Core/ViewportIcons.cpp
+    src/Core/ViewportIcons.h
 )
 target_link_libraries(EditorCore PUBLIC VizEngineImGui)  # Only Style.cpp needs it, and draws nothing (Chapter 67d)
 target_include_directories(EditorCore PUBLIC src)
```

---

## Step 5: The Grid

**Create `VizEngine/src/VizEngine/Renderer/GridPass.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/GridPass.h
// Chapter 71b: Viewport Helpers — an endless grid on the ground.

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include <memory>

namespace VizEngine
{
	class Camera;
	class FullscreenQuad;
	class Renderer;
	class Shader;
	struct RenderView;

	struct GridLook
	{
		glm::vec3 Color = glm::vec3(0.75f);
		float Opacity = 0.6f;
		float Step = 1.0f;        // Meters between two lines. From far away, only every tenth line stays
		int LinesPerStep = 10;    // Until the next stronger line
		float Height = 0.0f;
		float Distance = 100.0f;  // Where it ends. Further away, if the camera is high above it
	};

	/**
	 * Has no lines at all. For each pixel, the shader calculates which point of the ground is there,
	 * and how far it is from the next line.
	 */
	class VizEngine_API GridPass
	{
	public:
		GridPass();

		/** Draw RenderView::Grid into the framebuffer that is bound. */
		void Render(const RenderView& view, const Camera& camera, Renderer& renderer, FullscreenQuad& quad);

	private:
		std::shared_ptr<Shader> m_Shader;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/GridPass.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/GridPass.cpp

#include "GridPass.h"
#include "RenderView.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/FullscreenQuad.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <algorithm>
#include <exception>

namespace VizEngine
{
	GridPass::GridPass()
	{
		try
		{
			m_Shader = std::make_shared<Shader>("resources/shaders/grid.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("GridPass: The grid stays invisible: {}", e.what());
		}
	}

	void GridPass::Render(const RenderView& view, const Camera& camera, Renderer& renderer, FullscreenQuad& quad)
	{
		if (!m_Shader || !view.Grid) return;
		const GridLook& look = *view.Grid;
		view.HDRDepth->Bind(TextureSlots::Custom0);

		m_Shader->Bind();
		m_Shader->SetMatrix4fv("u_ViewProjection", camera.GetViewProjectionMatrix());
		m_Shader->SetMatrix4fv("u_InvViewProjection", glm::inverse(camera.GetViewProjectionMatrix()));
		m_Shader->SetVec3("u_Eye", camera.GetPosition());
		m_Shader->SetVec4("u_Color", glm::vec4(look.Color, look.Opacity));
		m_Shader->SetFloat("u_Step", std::max(look.Step, 0.001f));
		m_Shader->SetFloat("u_LinesPerStep", static_cast<float>(std::max(look.LinesPerStep, 2)));
		m_Shader->SetFloat("u_Height", look.Height);
		m_Shader->SetFloat("u_Distance", std::max(look.Distance, 1.0f));

		renderer.SetViewport(0, 0, view.Width, view.Height);
		renderer.DisableDepthTest();  // The shader compares with the depth of the scene
		renderer.EnableBlending();
		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
		quad.Render();
		renderer.DisableBlending();
		renderer.EnableDepthTest();
		view.HDRDepth->Unbind();  // It is an attachment of other passes
	}
}
```

**Create `VizEngine/src/resources/shaders/grid.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 71b: a grid on the ground, without any lines in a buffer
layout(location = 0) in vec3 aPos;

out vec2 v_Place;

void main()
{
    v_Place = aPos.xy;
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

in vec2 v_Place;  // From -1 to 1

layout(binding = 12) uniform sampler2D u_DepthTexture;

uniform mat4 u_ViewProjection;
uniform mat4 u_InvViewProjection;
uniform vec3 u_Eye;
uniform vec4 u_Color;
uniform float u_Step;
uniform float u_LinesPerStep;
uniform float u_Height;
uniform float u_Distance;

// 1 on a line, 0 one pixel away from it. The size of a pixel is in meters
float Lines(vec2 ground, vec2 pixel, float step)
{
    vec2 away = abs(fract(ground / step - 0.5) - 0.5) * step / pixel;
    return 1.0 - min(min(away.x, away.y), 1.0);
}

void main()
{
    // Where does the ray through this pixel hit the ground?
    vec4 end = u_InvViewProjection * vec4(v_Place, 1.0, 1.0);
    vec3 direction = normalize(end.xyz / end.w - u_Eye);
    float above = u_Eye.y - u_Height;
    float along = -above / direction.y;
    vec2 ground = u_Eye.xz + along * direction.xz;
    vec2 pixel = max(fwidth(ground), 1e-6);  // Before the first discard, because it needs the neighbors
    if (direction.y == 0.0 || along <= 0.0)
        discard;  // The sky

    // A bit closer to the eye, so that it is in front of a floor at the same height (Chapter 61)
    vec4 clip = u_ViewProjection * vec4(u_Eye + 0.995 * along * direction, 1.0);
    if (clip.w <= 0.0 || clip.z < -clip.w)
        discard;  // In front of the near plane
    float depth = min(clip.z / clip.w * 0.5 + 0.5, 1.0);
    if (depth > texelFetch(u_DepthTexture, ivec2(gl_FragCoord.xy), 0).r)
        discard;

    // Lines need some pixels between them. If the step is too small for that, the next one takes over
    float level = max(0.0, log(max(pixel.x, pixel.y) * 10.0 / u_Step) / log(u_LinesPerStep));
    float step = u_Step * pow(u_LinesPerStep, floor(level));
    float fade = fract(level);
    float strength = 0.5 * (1.0 - fade) * Lines(ground, pixel, step);
    step *= u_LinesPerStep;
    strength = max(strength, mix(1.0, 0.5, fade) * Lines(ground, pixel, step));
    step *= u_LinesPerStep;
    strength = max(strength, Lines(ground, pixel, step));

    // The axes, X in red and Z in blue
    vec3 color = u_Color.rgb;
    vec2 axes = 1.0 - min(abs(ground) / (1.5 * pixel), 1.0);
    if (max(axes.x, axes.y) > 0.0)
    {
        color = axes.y > axes.x ? vec3(0.9, 0.25, 0.25) : vec3(0.3, 0.45, 1.0);
        strength = max(strength, 2.0 * max(axes.x, axes.y));
    }

    // It fades away before the horizon, where all lines are in one pixel
    float reach = max(u_Distance, 10.0 * abs(above));
    strength *= 1.0 - smoothstep(0.3 * reach, reach, length(ground - u_Eye.xz));
    FragColor = vec4(color, min(u_Color.a * strength, 1.0));
}
```

**Three steps at the same time.** `level` says how often the step has to grow, until there are 10 pixels between two lines. It is 0 near the camera, and 1 where the lines of 10 m have to take over. Between the two, the thin lines fade away, and the next ones become thin. You never see a line disappear.

**`fwidth()` stands before the first `discard`.** A pixel can only be compared with a neighbor that has calculated the same value.

**A bit closer to the eye**, as the lines in **Chapter 61**. Most floors are at the height 0, and so is the grid. Without this, floor and grid would have the same depth, and rounding would decide about each pixel.

**The end of the grid** is at the horizon, where hundreds of lines meet in one pixel. So it fades away before. From high above we see further, so its end moves with the height.

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "DeferredRenderPath.h"
 #include "DepthNormalPrepass.h"
 #include "ForwardPlusRenderPath.h"
+#include "GridPass.h"
 #include "IconPass.h"
 #include "LineList.h"
 #include "RenderPassData.h"
...
 		// Helpers that no other picture shows (Chapter 71b)
 		LineList Lines;                 // Engine::Run() empties it after each frame, like DebugDraw
 		std::vector<ViewIcon> Icons;    // Stay until somebody changes them
+		std::optional<GridLook> Grid;   // None: no grid

 		// =====================================================================
 		// What the renderer keeps here
```

**`std::optional`**: a view without a grid has no value here. This is how every view begins, so nobody has to remember to switch the grid off.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class RenderPath;
 	class ShadowPass;
 	class DebugLinePass;
+	class GridPass;
 	class IconPass;
 	class DepthNormalPrepass;
 	class SSAOEffect;
...
 	 *   4. Skybox, then store the color for the SSR of the next frame
 	 *   5. Transparent objects
 	 *   6. Post-processing (Bloom -> Tone Mapping -> Color Grading)
-	 *   7. The outline of the selected entities (Chapter 71)
+	 *   7. The grid (Chapter 71b), and the outline of the selected entities (Chapter 71)
 	 *   8. Debug lines (Chapter 61) and icons (Chapter 71b)
 	 *
 	 * The engine has one and calls Render() in each frame, see Engine::GetSceneRenderer()
...
 		bool m_EnableSSR = true;
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
 		std::unique_ptr<DebugLinePass> m_DebugLines;         // Chapter 61
-		std::unique_ptr<IconPass> m_Icons;                   // Chapter 71b
+		std::unique_ptr<GridPass> m_Grid;                    // Chapter 71b
+		std::unique_ptr<IconPass> m_Icons;

 		// Culling (Chapter 62). The list is made again in each frame
 		std::vector<entt::entity> m_ShadowCasters;   // In the box of the sun
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "DebugDraw.h"
 #include "DebugLinePass.h"
 #include "DepthNormalPrepass.h"
+#include "GridPass.h"
 #include "IconPass.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
...
 		m_DebugLines = std::make_unique<DebugLinePass>();

 		// Create the helpers of a viewport (Chapter 71b)
+		m_Grid = std::make_unique<GridPass>();
 		m_Icons = std::make_unique<IconPass>();

 		// Create the outline of the selected entities (Chapter 71)
...
 		// Re-enable depth test (post-processing disables it)
 		renderer.EnableDepthTest();

+		// Below the outline, the lines and the icons (Chapter 71b)
+		if (view.Grid)
+		{
+			GPUTimer::Scope scope(&view.Timer, "Grid");
+			if (view.PictureTarget)
+				view.PictureTarget->Bind();
+			m_Grid->Render(view, camera, renderer, *m_FullscreenQuad);
+		}
+
 		// =====================================================================
 		// 7. What is at a pixel, and the outline of the selected entities (Chapter 71).
 		//    After the tone mapping, so its color arrives as it is
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/EntityShapes.cpp
     src/VizEngine/Renderer/LineList.cpp
     src/VizEngine/Renderer/IconPass.cpp
+    src/VizEngine/Renderer/GridPass.cpp
 )

 set(VIZENGINE_HEADERS
...
     src/VizEngine/Renderer/EntityShapes.h
     src/VizEngine/Renderer/LineList.h
     src/VizEngine/Renderer/IconPass.h
+    src/VizEngine/Renderer/GridPass.h
 )

 # Vendor sources
```

The grid is the first of the helpers, so the outline and the icons are on top of it.

In the Sandbox, it gets a check box:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 		// The names that the engine gives to its passes, in the order of a frame
 		for (const char* name : { "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
-			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping", "Debug lines" })
+			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping", "Grid", "Debug lines" })
 		{
 			row(name, window.Timer.GetMilliseconds(name), m_SecondView ? m_SecondView->Timer.GetMilliseconds(name) : 0.0f);
 		}
...
 			lines->SetWidth(width);
 		if (uiManager.SliderFloat("Hidden Parts", &hidden, 0.0f, 1.0f))
 			lines->SetHiddenOpacity(hidden);
+
+		// Chapter 71b
+		auto& grid = VizEngine::Engine::Get().GetWindowView().Grid;
+		bool showGrid = grid.has_value();
+		if (uiManager.Checkbox("Grid on the Ground", &showGrid))
+			grid = showGrid ? std::optional(VizEngine::GridLook{}) : std::nullopt;
 	}

 	// What the renderer leaves out (Chapter 62)
```

In the editor, it gets options, a key, and a color in the theme:

**Update `Editor/src/Core/Theme.h`:**

```diff
 		glm::vec3 Error{ 1.0f, 0.4f, 0.349f };
 		glm::vec3 Outline{ 1.0f, 0.6f, 0.0f };           // Around what is selected in the viewport (Chapter 71)
 		glm::vec3 Pointed{ 1.0f, 1.0f, 1.0f };           // Around what is below the mouse
+		glm::vec3 Grid{ 0.75f, 0.75f, 0.75f };             // On the ground (Chapter 71b)

 		bool operator==(const Theme&) const = default;
 	};
```

**Update `Editor/src/Core/Theme.cpp`:**

```diff
 			.Color("Warning", &Theme::Warning)
 			.Color("Error", &Theme::Error)
 			.Color("Outline", &Theme::Outline).Help("Around what is selected in the viewport")
-			.Color("Pointed", &Theme::Pointed).Help("Around what is below the mouse in the viewport");
+			.Color("Pointed", &Theme::Pointed).Help("Around what is below the mouse in the viewport")
+			.Color("Grid", &Theme::Grid).Help("On the ground in the viewport");
 	}

 	bool ReadTheme(const std::filesystem::path& file, Theme& theme)
```

**Update `VizEngine/src/resources/editor/themes/dark.theme.json`:**

```diff
 		"Warning": [1.0, 0.8, 0.302],
 		"Error": [1.0, 0.4, 0.349],
 		"Outline": [1.0, 0.6, 0.0],
-		"Pointed": [1.0, 1.0, 1.0]
+		"Pointed": [1.0, 1.0, 1.0],
+		"Grid": [0.75, 0.75, 0.75]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/light.theme.json`:**

```diff
 		"Warning": [0.498, 0.322, 0.0],
 		"Error": [0.702, 0.149, 0.118],
 		"Outline": [1.0, 0.6, 0.0],
-		"Pointed": [1.0, 1.0, 1.0]
+		"Pointed": [1.0, 1.0, 1.0],
+		"Grid": [0.75, 0.75, 0.75]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/high contrast.theme.json`:**

```diff
 		"Warning": [1.0, 0.843, 0.369],
 		"Error": [1.0, 0.541, 0.502],
 		"Outline": [1.0, 1.0, 0.0],
-		"Pointed": [1.0, 1.0, 1.0]
+		"Pointed": [1.0, 1.0, 1.0],
+		"Grid": [1.0, 1.0, 1.0]
 	}
 }
```

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		int Reach = 3;                // Pixels around the mouse
 	};

+	// Chapter 71b
+	struct GridOptions
+	{
+		bool Show = true;
+		float Step = 1.0f;
+		int LinesPerStep = 10;
+		float Height = 0.0f;
+		float Opacity = 0.6f;
+		float Distance = 100.0f;
+	};
+
 	class ViewportPanel
 	{
 	public:
 		ViewportOptions Options;
 		SelectingOptions Selecting;  // Chapter 71
 		IconOptions Icons;           // Chapter 71b
+		GridOptions Grid;

 		static constexpr const char* Name = "Viewport";

...
 		 */
 		bool Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme);

-		/** After Scene::UpdateWorldTransforms(): shapes and icons for the next picture (Chapter 71b). */
+		/** After Scene::UpdateWorldTransforms(): shapes, icons and the grid for the next picture (Chapter 71b). */
 		void AddHelpers(const VizEngine::Scene& scene, const Theme& theme);

 		/** The panel itself. It also notes how large the next picture has to be. */
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		VizEngine::DrawEntityShapes(m_View->Lines, scene, m_View->Selected, Options.ShowShapes, 16.0f / 9.0f,
 			&Engine::Get().GetSceneRenderer(), true);
 		UpdateIcons(scene, theme);
+		m_View->Grid.reset();
+		if (Grid.Show)
+			m_View->Grid = VizEngine::GridLook{ theme.Grid, Grid.Opacity, Grid.Step, Grid.LinesPerStep, Grid.Height, Grid.Distance };
 	}

 	void ViewportPanel::UpdateIcons(const VizEngine::Scene& scene, const Theme& theme)
...
 			.Field("Components of the Game", &IconOptions::Game).Help("Those that bring an icon")
 			.Field("Size", &IconOptions::Size, { 12.0f, 96.0f }).Help("Pixels")
 			.Field("Behind Objects", &IconOptions::HiddenOpacity, { 0.0f, 1.0f }).Help("How strong an icon is where something hides it. 0: not visible");
+		file.AddGroup("Grid", Grid)
+			.Field("Show", &GridOptions::Show)
+			.Field("Step", &GridOptions::Step, { 0.1f, 10.0f }).Help("Meters between two lines. From far away, only the stronger ones stay")
+			.Field("Lines per Step", &GridOptions::LinesPerStep, { 2.0f, 16.0f }).Help("After so many lines, there is a stronger one")
+			.Field("Height", &GridOptions::Height, { -10.0f, 10.0f })
+			.Field("Opacity", &GridOptions::Opacity, { 0.05f, 1.0f })
+			.Field("Distance", &GridOptions::Distance, { 10.0f, 1000.0f }).Help("Meters from the camera to the end of the grid");
 	}
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
 		m_Entities.AddCommands(m_Commands);
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
+		addSwitch("View", "Grid", "G", m_Viewport.Grid.Show);  // Chapter 71b
 		addSwitch("View", "Icons", "", m_Viewport.Icons.Show);
 		addSwitch("View", "All Shapes", "Ctrl+L", m_Viewport.Options.ShowShapes);
 		addSwitch("View", "Overlay", "", m_Viewport.Options.ShowOverlay);
```

---

## Step 6: Lanes You Can See

Now the game. A lane shows the way of its cars, their direction and speed, and the smallest and the largest gap. A car shows the box that hits the duck:

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 				Messages::Send(GetScene(), entity, Hit{ Speed }, GetEntity());
 		}
 	}
+
+	// For the editor: what hits the duck
+	void DrawShape(const ShapeInput& input) const
+	{
+		const glm::mat4 place = glm::translate(glm::mat4(1.0f), glm::vec3(input.Matrix[3]));
+		input.Lines.Box(glm::scale(place, 2.0f * HalfSize), glm::vec4(1.0f, 0.3f, 0.2f, 1.0f));
+	}
 };

 // Creates the cars of one row when the level starts. They come at random, from a list of prefabs
...
 			GetScene().GetRegistry().emplace<Transient>(entity);  // Not in a file, or the lane would create them twice
 		}
 	}
+
+	// For the editor, where the lane has no cars: the way of the cars, and the smallest and the largest gap
+	void DrawShape(const ShapeInput& input) const
+	{
+		const glm::vec3 center(input.Matrix[3]);
+		const float range = Car().Range;
+		const float direction = Speed < 0.0f ? -1.0f : 1.0f;
+		const glm::vec3 start = center - glm::vec3(direction * range, 0.0f, 0.0f);
+		const glm::vec4 yellow(1.0f, 0.8f, 0.2f, 1.0f);
+		input.Lines.Line(start, start + glm::vec3(direction * 2.0f * range, 0.0f, 0.0f), yellow);
+		input.Lines.Arrow(center, center + glm::vec3(0.5f * Speed, 0.0f, 0.0f), yellow);  // So far in half a second
+		for (float gap : { MinGap, MaxGap })
+		{
+			const glm::vec3 place = start + glm::vec3(direction * gap, 0.0f, 0.0f);
+			input.Lines.Line(place - glm::vec3(0.0f, 0.0f, 0.4f), place + glm::vec3(0.0f, 0.0f, 0.4f), yellow);
+		}
+	}
 };

 // Waits on the rug for the duck, and is happy when it comes
...
 		.Receives<&Duck::OnHit>();
 	ComponentRegistry::Register<Car>("Car")
 		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
-		.Field("Range", &Car::Range, { 1.0f, 50.0f });
+		.Field("Range", &Car::Range, { 1.0f, 50.0f })
+		.Shape<&Car::DrawShape>()
+		.Icon("\xEF\x86\xB9");  // f1b9 car
 	ComponentRegistry::Register<Lane>("Lane")
 		.Field("Cars", &Lane::Cars)
 		.Field("Speed", &Lane::Speed, { -10.0f, 10.0f })
 		.Field("MinGap", &Lane::MinGap, { 2.0f, 20.0f })
-		.Field("MaxGap", &Lane::MaxGap, { 2.0f, 20.0f });
+		.Field("MaxGap", &Lane::MaxGap, { 2.0f, 20.0f })
+		.Shape<&Lane::DrawShape>()
+		.Icon("\xEF\x80\x98");  // f018 road
 	ComponentRegistry::Register<Duckling>("Duckling");
 	ComponentRegistry::Register<Sway>("Sway")
 		.Field("Move", &Sway::Move)
```

**`OnStart()` has not run in the editor.** So `DrawShape()` must not use anything that it prepares. The fields have the values from the file. And `Get<Transform>()` would work, but the matrix in `ShapeInput` is right for a child of another entity too.

**A mistake here closes the editor.** `DrawShape()` is code of the game, and it runs inside of the editor.

Where do the letters come from? Search for an icon on [fontawesome.com](https://fontawesome.com/v6/search?o=r&ic=free&s=solid), and take its number, such as `f018`. In UTF-8, a number between `0800` and `ffff` has three bytes: `1110xxxx 10xxxxxx 10xxxxxx`. The 16 bits of `f018` are `1111 000000 011000`, so the bytes are `EF 80 98`.

Install the engine again, and build the game with it, as in **Chapter 70d**:

```bash
# Windows
cmake -B build
cmake --build build --config RelWithDebInfo
cmake --install build --config RelWithDebInfo --prefix ../VizPsycheEngine
cd ..\DuckDuckRun
cmake --build build --config Debug
..\VizPsycheEngine\bin\Editor.exe build\Debug\DuckDuckRun.paths.json

# Linux
cmake -B build-release -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build-release
cmake --install build-release --prefix ../VizPsycheEngine
cd ../DuckDuckRun
cmake --build build
../VizPsycheEngine/bin/Editor build/DuckDuckRun.paths.json
```

---

## Step 7: Tests

What an icon looks like needs a GPU. But who gets one does not, and the image is only numbers:

**Update `Tests/CMakeLists.txt`:**

```diff
     src/ListFieldTests.cpp
     src/HistoryTests.cpp
     src/PickingTests.cpp
+    src/ViewportIconTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/ViewportIconTests.cpp`:**

```cpp
// Tests/src/ViewportIconTests.cpp
// Chapter 71b: Viewport Helpers — icons, their image, and components that draw themselves.

#include <doctest.h>

#include "Core/HierarchyLines.h"
#include "Core/IconImage.h"
#include "Core/ViewportIcons.h"
#include "Icons.h"

#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Renderer/EntityShapes.h>

#include <algorithm>
#include <string>

using namespace VizEngine;

namespace
{
	struct Fence
	{
		float Length = 2.0f;
		void DrawShape(const ShapeInput& input) const
		{
			const glm::vec3 start(input.Matrix[3]);
			input.Lines.Line(start, start + glm::vec3(Length, 0.0f, 0.0f), glm::vec4(1.0f));
		}
	};

	struct Gate { float Width = 1.0f; };
	void DrawGate(const Gate& gate, const ShapeInput& input)
	{
		input.Lines.Sphere(glm::vec3(input.Matrix[3]), gate.Width, glm::vec4(1.0f));
	}

	const char* const Road = "\xEF\x80\x98";

	void RegisterOnce()
	{
		static const bool isDone = []
		{
			ComponentRegistry::Register<Fence>("Test Fence").Field("Length", &Fence::Length).Shape<&Fence::DrawShape>().Icon(Road);
			ComponentRegistry::Register<Gate>("Test Gate").Shape<&DrawGate>();
			return true;
		}();
		(void)isDone;
	}
}

TEST_CASE("Icons: which entity has which one")
{
	RegisterOnce();
	Scene scene;
	auto& registry = scene.GetRegistry();
	const auto add = [&](const char* name) { const entt::entity entity = scene.Create(name); registry.emplace<Transform>(entity); return entity; };

	const entt::entity lamp = add("Lamp");
	registry.get<Transform>(lamp).Position = glm::vec3(1.0f, 2.0f, 3.0f);
	registry.emplace<PointLight>(lamp).Diffuse = glm::vec3(40.0f, 20.0f, 0.0f);
	const entt::entity camera = add("Camera");
	registry.emplace<CameraLens>(camera);
	registry.emplace<PointLight>(camera);  // Only one icon
	const entt::entity fence = add("Fence");
	registry.emplace<Fence>(fence);
	registry.emplace<PointLight>(fence);   // The game knows better what it is
	add("Empty");
	registry.emplace<DirectionalLight>(scene.Create("Sun without a place"));

	const glm::vec3 white(1.0f);
	Editor::IconOptions options;
	const auto list = [&]
	{
		scene.UpdateWorldTransforms();
		return Editor::ListIcons(scene, options, white);
	};
	const auto find = [&](entt::entity entity) -> std::string
	{
		const auto icons = list();
		const auto found = std::find_if(icons.begin(), icons.end(), [&](const auto& icon) { return icon.Entity == entity; });
		return found != icons.end() ? found->Letter : "";
	};

	CHECK(list().size() == 3);
	CHECK(find(lamp) == Editor::Icons::Bulb);
	CHECK(find(camera) == Editor::Icons::Camera);
	CHECK(find(fence) == Road);

	const auto icons = list();
	const auto bulb = std::find_if(icons.begin(), icons.end(), [&](const auto& icon) { return icon.Entity == lamp; });
	CHECK(bulb->Position == glm::vec3(1.0f, 2.0f, 3.0f));
	CHECK(bulb->Color == glm::vec3(1.0f, 0.5f, 0.0f));  // Without its brightness

	options.Game = false;
	CHECK(find(fence) == Editor::Icons::Bulb);
	options.Lights = false;
	CHECK(list().size() == 1);
	options = {};
	scene.SetEnabled(lamp, false);
	CHECK(find(lamp).empty());
	options.Show = false;
	CHECK(list().empty());

	// The tree shows it too
	CHECK(std::string(Editor::FindGameIcon(scene, fence)) == Road);
	const entt::entity gate = add("Gate");
	registry.emplace<Gate>(gate);
	CHECK(Editor::FindGameIcon(scene, gate) == nullptr);
	CHECK(Editor::ListIconLetters().count(Road) == 1);
}

TEST_CASE("Icons: the image contains distances")
{
	const std::filesystem::path font = std::filesystem::path(TEST_EDITOR_RESOURCES) / "fonts" / "FontAwesome6-Solid.ttf";
	const std::string unknown = "\xEE\x80\x80";
	const Editor::IconImage image = Editor::MakeIconImage(font, { Editor::Icons::Circle, Editor::Icons::Camera, unknown, "x" });

	REQUIRE(image.Areas.size() == 2);
	CHECK(image.Areas.count(unknown) == 0);
	CHECK(image.Pixels.size() == static_cast<size_t>(image.Width) * image.Height);

	for (const auto& [letter, area] : image.Areas)
	{
		// The border of each square is outside of the letter, and its middle row is not
		const int left = static_cast<int>(area.x * image.Width + 0.5f), right = static_cast<int>(area.z * image.Width + 0.5f);
		CHECK(right - left == image.Height);
		unsigned char largest = 0;
		for (int y = 0; y < image.Height; y++)
		{
			CHECK(image.Pixels[y * image.Width + left] < 32);
			CHECK(image.Pixels[y * image.Width + right - 1] < 32);
			for (int x = left; x < right; x++)
				largest = std::max(largest, image.Pixels[y * image.Width + x]);
		}
		CHECK(largest > 160);
	}

	CHECK(Editor::MakeIconImage("no such file.ttf", { Editor::Icons::Camera }).Areas.empty());
}

TEST_CASE("Shapes: a component of the game draws itself")
{
	RegisterOnce();
	Scene scene;
	auto& registry = scene.GetRegistry();
	const entt::entity fence = scene.Create("Fence");
	registry.emplace<Transform>(fence).Position = glm::vec3(0.0f, 0.0f, 5.0f);
	registry.emplace<Fence>(fence).Length = 3.0f;
	const entt::entity gate = scene.Create("Gate");
	registry.emplace<Transform>(gate);
	registry.emplace<Gate>(gate);
	scene.UpdateWorldTransforms();

	LineList lines;
	DrawEntityShapes(lines, scene, { fence }, false, 1.0f, nullptr);
	REQUIRE(lines.GetLines().size() == 1 + 3);  // And its axes, because there is no mesh
	CHECK(lines.GetLines()[0].To == glm::vec4(3.0f, 0.0f, 5.0f, 1.0f));

	lines.Clear();
	DrawEntityShapes(lines, scene, {}, true, 1.0f, nullptr);
	CHECK(lines.GetLines().size() == 1 + 96);
}
```

**The test of the image** checks what the shader relies on. At the edge of each square, the distance is far outside. Otherwise two icons would touch each other in the image, and a line of one would appear at the side of the other.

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

Open DuckDuckRun with the editor, as in Step 6, and its scene `level3.scene`:

1. **Click on the icon of a lane.** You see its whole length. The arrow shows how far a car drives in half a second, and the two short lines are the gaps:

   ![A yellow line across the whole street with an arrow and two short marks. The icon in the middle has an orange outline, and the inspector shows the gaps 4 and 8](../images/71b-lane.png)

   Move the slider **Speed** to the other side, and the arrow turns around. Then change **Max Gap**.

2. **Drag a rectangle** over several icons. All these lanes are selected.
3. **Click on the oil lamp**, and go back with the camera. An orange ball shows the range of its light:

   ![The room from above. Large orange circles around the oil lamp reach far beyond the carpet. They are weak below the floor](../images/71b-light.png)

4. **Press G.** The grid is gone. Press it again, and hold the right button and S to fly away from the floor. The lines of 1 m fade, and the ones of 10 m stay:

   ![The room from high above. A grid with thin and strong lines covers the floor and goes on beyond its edge. The thin ones are hardly visible any more](../images/71b-grid.png)

5. **Press Ctrl+L.** Everything that has a shape shows it, also the view of the camera and the box of the shadow map.

Then open the project of the Sandbox with `street.scene`:

6. **Look from behind a house.** It is dark there at night, so set the **Hour** of the entity `Environment` to 12 first. The icons of the lamps are weaker behind the wall. A click hits the wall. Hold Ctrl and press the right button on an icon, and the list has the light too:

   ![The gray backs of houses at noon. The light bulbs of the street show weakly through them, and an open list names the parts of a house and a light](../images/71b-wall.png)

7. **Open the preferences**, and look at the groups **Icons** and **Grid**. Set **Size** to 96, and the edges are still sharp.

At last, start the Sandbox. Switch on **Grid on the Ground** and **All Lights and Cameras** in the section **Debug Drawing**, and open the second view with F2:

![The Sandbox with a red and a blue axis on the ground, orange circles and white lines. A small second window shows the same objects without any lines](../images/71b-views.png)

The second view shows the same scene, without any helpers.

---

## What Does It Cost?

Measured on an NVIDIA RTX 5080 in a release build, in a viewport of 838 x 631 pixels:

| | Street, 12 icons | With 1000 more lights |
|---|---|---|
| Making the list of icons, CPU | 0.015 ms | 0.054 ms |
| Drawing the icons, GPU | below 0.01 ms | below 0.01 ms |
| A click, CPU | 0.4 to 0.9 ms | 1.8 to 2.2 ms |
| Grid, GPU | below 0.02 ms | below 0.02 ms |

All icons are one draw call. Only for a click, each one is drawn alone, because each has another number. This happens in one frame, and nobody sees 2 ms.

---

## Limits of the Method

- **Without a `Transform`, there is no icon.** You find the moon and the sky of DuckDuckRun only in the tree.
- **One icon for each entity.** If it is a camera and a light, you see only the camera.
- **Icons cover each other** if many lights are in one place. A click takes the closest one. Use the list for the others.
- **On a floor with a strong pattern**, such as the cobblestones of the street, the thin lines are hard to see. Raise **Opacity**, or change the color in the theme.
- **The grid is always flat**, at one height. For a wall, there is none.
- **A shape cannot be clicked**, only the icon.
- **A letter is all that a game can choose.** Its own images would need a file for each icon.
- **Not tried:** Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The program gets slower while the viewport is closed | Lines are added in each frame, and nobody empties the list | `Engine::DrawScene()` empties the lists of all views |
| The icon of a lamp is always weak, and a click selects the lamp instead | The lamp hides the place of its light | The front of a ball, in `icon.glsl` |
| Icons have thin lines at the side | The squares in the image are too close to each other | A border around each letter |
| Icons are upside down | The first row of the image is the top, but OpenGL begins at the bottom | `icon.Area.xw` and `icon.Area.zy` |
| The compiler complains about `stbrp_node` | `imstb_truetype.h` and `imgui_internal.h` declare the same name | Do not include both in one file |
| The grid flickers on the floor | Both have the same depth | Move the grid towards the eye by 0.5 percent |
| Grid lines at the horizon become a gray area | The distance to the neighbor is larger than the step | A larger step, and an end before the horizon |
| The tree and the viewport show different icons for one entity | Each of them decides by itself | Both ask `FindGameIcon()` |

---

## Milestone

**Chapter 71b Complete — Viewport Helpers**

At this point, your engine has:

**Lines, icons and a grid for each view**, which no other view shows.

**Components that draw themselves**, also those of a game that the engine does not know.

**Icons from a distance field**, sharp in each size, which you can click like an object.

**An endless grid** that is calculated for each pixel, with larger steps in the distance.

---

## Exercises

1. **A shape for the duck.** The duck of DuckDuckRun can go 5 m to each side, and `Side` says how far. Give `Duck` a `DrawShape()` with a line on both sides, and the box `HalfSize`. *Check:* select the duck and move the slider **Side**. Both lines move with it.
2. **Icons that get smaller.** Some editors make icons smaller in the distance. Add an option that shrinks them beyond 20 m, down to half of their size. *Check:* the last lamps of the street have smaller icons than the first ones. A click on the edge of a small icon still selects it, and a click next to it does not.
3. **A grid at the height of the selection.** Add an option that puts the grid below the main entity. *Check:* select a duck on a box, and the grid goes through its feet. Select nothing, and it is back at the height of the preferences.

---

## What's Next

You can find and select everything now. But in a room, the ceiling is in the way, and a click on a small thing often hits the large floor behind it.

**Chapter 71c: Hiding and Locking** hides entities only in the editor, and locks others against clicks.

> **Next:** [Chapter 71c: Hiding and Locking](71c_HidingAndLocking.md)

> **Previous:** [Chapter 71: Selecting in the Viewport](71_SelectingInTheViewport.md)

> **Index:** [Table of Contents](INDEX.md)
