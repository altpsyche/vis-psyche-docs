\newpage

# Chapter 61: Debug Drawing

In this chapter, the engine learns to draw lines that are not part of the scene. Any code can ask for a line, a box or a sphere, and it is in the picture for one frame. We use it to show what has no shape of its own: how far a lamp reaches, what a camera sees, and which part of the world has shadows.

---

## Introduction

Start the Sandbox and select **Lamp Pivot**. Where is it? The numbers in **Transform** tell you, but in the picture there is nothing. It has no mesh, so it does not even have an outline.

The more we put into the scene, the more often we have this problem:

- **Range** of the lamp is 7. Does its light reach the duck?
- An object has no shadow. Is it outside of the shadow map?
- You add a second camera. Which way does it look?

We could make a mesh for each of these. But then the range of a light would be an entity. It would cast a shadow, it would be saved with the scene, and somebody would have to move it when the light moves.

**This chapter's solution**: a list of lines that starts empty in every frame. Whoever wants to show something adds lines to it. At the end of the frame, we draw them on top of the finished picture and throw them away.

| The lamp is selected in Chapter 60b | In this chapter |
|---|---|
| ![The scene from farther away, without any lines](../images/61-before.png) | ![The same scene. Three orange circles form a large sphere around the lamp](../images/61-after.png) |

The idea to keep from this chapter: **what a camera sees is a cube, sent backwards through its matrix.** The same few lines of code show the view of a camera and the box of the shadow map.

---

## What We're Building

| Class / File | Description |
|---|---|
| **DebugDraw.h / DebugDraw.cpp** | Collects lines: `Line()`, `Arrow()`, `Box()`, `Sphere()`, `Frustum()`, `Axes()`. Knows nothing about OpenGL. |
| **debug_line.shader** | Makes two triangles from each line. |
| **DebugLinePass.h / DebugLinePass.cpp** | Draws the lines after the tone mapping. |
| **EntityShapes.h / EntityShapes.cpp** | Which entity has which shape. |
| **Engine**, **ShadowPass**, **SceneRenderer** update | Clear the list, show the matrix of the shadow map, run the new pass. |
| **SandboxApp.cpp** update | The section **Debug Drawing**, the key **F6**, and the button **Add Camera**. |
| **DebugDrawTests.cpp** | 7 tests. |

---

## Background

### Why not GL_LINES?

OpenGL can draw lines. You give it two points, and it colors the pixels between them. But it only promises a width of one pixel. On a 4K screen you hardly see that, and without multisampling the line has steps.

So we do it ourselves. A line that is two pixels wide is a long, thin rectangle, and a rectangle is two triangles:

1. Bring both ends to the screen.
2. Find the direction of the line there, in pixels.
3. Go half a width to each side. That gives four corners.

The rectangle always faces us, because we make it on the screen and not in the world.

### Where in the frame?

There are two places where we could draw the lines:

| | Before the tone mapping | After it |
|---|---|---|
| Color | Changes with the exposure. With ACES, pure red is dark (0.2) at an exposure of 0.1, and orange at 5 | What we write is what we see |
| Depth test | Works, the depth is attached | The window does not have the depth of the scene |

A line that says "this is red" should be red at noon and at night. So we draw after the tone mapping. The depth of the scene is still there as a texture, and all three render paths write the same one. The line shader reads it and compares by itself.

That even has an advantage. A depth test can only keep a pixel or throw it away. Our shader can draw a hidden pixel *weaker*. You see where a line goes, and also that it is behind something.

### The cube behind the camera

View and projection matrix turn a point of the world into clip space. After the division by $w$, everything that the camera sees is inside of a cube from -1 to 1. **Chapter 14** used that to bring the world onto the screen.

Now we go the other way. The corners of the cube are easy to write down. The inverse matrix tells us where they are in the world:

$$\text{corner in the world} = \frac{(P \cdot V)^{-1} \cdot \text{corner of the cube}}{w}$$

For a perspective camera, this gives the pyramid without its tip that is called the **view frustum**. For the shadow map of the sun, whose projection is orthographic (**Chapter 29**), it gives a box. We do not need to know the angle, the near plane or the far plane. All of it is in the matrix.

---

## Step 1: Collect Lines

**Create `VizEngine/src/VizEngine/Renderer/DebugDraw.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DebugDraw.h
// Chapter 61: Debug Drawing — lines and shapes that are in the picture for one frame.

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
	 * Collects lines from anywhere in the program. SceneRenderer draws them on top of the finished picture.
	 *
	 * A line exists for one frame. Whoever wants to see it for longer draws it in every frame,
	 * so nobody has to delete it. Works without OpenGL.
	 */
	class VizEngine_API DebugDraw
	{
	public:
		static void Line(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color);

		/** A line with a tip at its end. */
		static void Arrow(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color);

		/** The cube from -0.5 to 0.5, moved by the matrix. The matrix can also be a projection. */
		static void Box(const glm::mat4& matrix, const glm::vec4& color);

		/** Three circles around the center. */
		static void Sphere(const glm::vec3& center, float radius, const glm::vec4& color);

		/** Everything that a camera or a shadow map with this matrix sees. */
		static void Frustum(const glm::mat4& viewProjection, const glm::vec4& color);

		/** X in red, Y in green, Z in blue. The scale of the matrix has no effect. */
		static void Axes(const glm::mat4& matrix, float length = 1.0f);

		static const std::vector<DebugLine>& GetLines();

		/** Engine::Run() calls this after OnRender(). */
		static void Clear();
	};
}
```

The functions are static, as in `Input` and `Assets`. A line is something that you want to add quickly in the middle of other code, and take out again. If you first had to pass an object to that place, you would not do it.

**Create `VizEngine/src/VizEngine/Renderer/DebugDraw.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DebugDraw.cpp

#include "DebugDraw.h"

#include "gtc/constants.hpp"
#include "gtc/matrix_transform.hpp"
#include <cmath>

namespace VizEngine
{
	static std::vector<DebugLine> s_Lines;

	void DebugDraw::Line(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
	{
		s_Lines.push_back({ glm::vec4(from, 1.0f), glm::vec4(to, 1.0f), color });
	}

	void DebugDraw::Arrow(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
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

	void DebugDraw::Box(const glm::mat4& matrix, const glm::vec4& color)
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

	void DebugDraw::Sphere(const glm::vec3& center, float radius, const glm::vec4& color)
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

	void DebugDraw::Frustum(const glm::mat4& viewProjection, const glm::vec4& color)
	{
		// The matrix turns what is visible into a cube from -1 to 1. Its inverse goes the other way
		Box(glm::inverse(viewProjection) * glm::scale(glm::mat4(1.0f), glm::vec3(2.0f)), color);
	}

	void DebugDraw::Axes(const glm::mat4& matrix, float length)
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

	const std::vector<DebugLine>& DebugDraw::GetLines()
	{
		return s_Lines;
	}

	void DebugDraw::Clear()
	{
		s_Lines.clear();
	}
}
```

**`Box()`** numbers the corners from 0 to 7. In binary, each number has three digits, and each digit stands for one axis. An edge of a cube goes along one axis, so its two corners differ in one digit. That gives the 12 edges without a table.

**`Frustum()`** is a single line. `Box()` takes the cube from -0.5 to 0.5, so we first make it twice as large. Then the inverse matrix does the rest. The only thing that `Box()` needs for it is the division by `w`. For a normal matrix, `w` is 1 and the division changes nothing.

**`Sphere()`** draws three circles, one around each axis. A sphere with all its lines would hide what is inside.

When do we empty the list?

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Core/Input.h"
 #include "Core/Paths.h"
 #include "Events/ApplicationEvent.h"
+#include "Renderer/DebugDraw.h"
 #include "Renderer/MaterialFactory.h"

 #include <glad/glad.h>
...
 				// Application hooks
 				app->OnUpdate(m_DeltaTime);
 				app->OnRender();
+				DebugDraw::Clear();  // Not at the end: lines from OnImGuiRender() wait for the next picture (Chapter 61)
 				app->OnImGuiRender();

 				// Present phase
```

The end of the loop looks like the natural place. But `OnImGuiRender()` runs after `OnRender()`. Lines from a panel would be thrown away before anybody has drawn them. Here, they wait for the next picture. And because the engine calls `OnRender()` for a minimized window too, the list cannot grow without end.

---

## Step 2: Draw Them

### The vertex shader

Each line is one instance (**Chapter 35**) with four corners. There is no vertex buffer. The shader takes its line out of a storage buffer (**Chapter 44**) with the number of the instance.

**Create `VizEngine/src/resources/shaders/debug_line.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 61: turns each line of DebugDraw into two triangles that are some pixels wide

// Must match DebugLine in DebugDraw.h
struct Line
{
    vec4 From;
    vec4 To;
    vec4 Color;
};

layout(std430, binding = 2) readonly buffer LineBuffer
{
    Line lines[];
};

uniform mat4 u_View;
uniform mat4 u_Projection;
uniform vec2 u_ScreenSize;
uniform float u_Width;  // In pixels

out vec4 v_Color;
out float v_Across;     // Distance from the middle of the line, in pixels
flat out float v_HalfWidth;

vec4 ToClipSpace(vec4 world)
{
    // A bit closer to the eye, so that a line on a surface is in front of it.
    // Scaling around the eye does not move the point on the screen
    vec3 view = (u_View * world).xyz * 0.995;
    return u_Projection * vec4(view, 1.0);
}
```

A line on the ground has the same depth as the ground. Because of small errors, some of its pixels would be in front and some behind. So we bring the line a bit closer. In view space, the eye is at the origin. If we multiply a position by 0.995, the point moves half a percent towards the eye. It moves along the ray through its pixel, so it stays at the same place on the screen.

**Continue `VizEngine/src/resources/shaders/debug_line.shader`:**

```glsl
void main()
{
    Line line = lines[gl_InstanceID];
    vec4 from = ToClipSpace(line.From);
    vec4 to = ToClipSpace(line.To);

    // Cut off what is behind the near plane, where z + w < 0. Behind the eye, w is negative,
    // and the division below would put the point on the wrong side of the screen
    float fromDistance = from.z + from.w;
    float toDistance = to.z + to.w;
    if (fromDistance < 0.0 && toDistance < 0.0)
    {
        gl_Position = vec4(2.0, 2.0, 0.0, 1.0);  // Outside of the screen
        return;
    }
    if (fromDistance < 0.0)
        from = mix(from, to, fromDistance / (fromDistance - toDistance));
    if (toDistance < 0.0)
        to = mix(to, from, toDistance / (toDistance - fromDistance));

    // Divide here and not later. Then everything below, and v_Across too, is linear on the screen
    from.xyz /= from.w;
    to.xyz /= to.w;

    // A line that points at the eye has no direction on the screen. It becomes a dot
    vec2 pixels = (to.xy - from.xy) * 0.5 * u_ScreenSize;
    float len = length(pixels);
    vec2 along = len > 0.01 ? pixels / len : vec2(1.0, 0.0);
    vec2 across = vec2(-along.y, along.x);

    // Corners 0 and 1 are at the start, 2 and 3 at the end. Half a pixel more on each side for the soft edge
    float end = gl_VertexID < 2 ? -1.0 : 1.0;
    float side = gl_VertexID % 2 == 0 ? -1.0 : 1.0;
    v_HalfWidth = 0.5 * u_Width + 0.5;
    v_Across = side * v_HalfWidth;
    v_Color = line.Color;

    // Half a width longer at both ends, so that the corners of a box are closed
    vec3 point = end < 0.0 ? from.xyz : to.xyz;
    vec2 offset = along * end * 0.5 * u_Width + across * v_Across;
    gl_Position = vec4(point.xy + offset * 2.0 / u_ScreenSize, point.z, 1.0);
}
```

There are three traps in here.

**The near plane.** For normal triangles, OpenGL cuts off what is behind us. It does that after the vertex shader, and we need the direction of the line on the screen *before*. A point behind the eye has a negative `w`. Dividing by it mirrors the point to the other side of the screen, and the line runs across the picture in a wrong direction. So we cut the line at the near plane first. `z + w` is 0 there, so the two distances also say at which part of the line to cut.

**The division.** Normally we give OpenGL a position with its `w`, and it interpolates all outputs with perspective. For `v_Across` that is wrong. The soft edge is something on the screen, not in the world. A line from 0.1 to 95 m away would have its middle at the edge. We have already divided, so we give OpenGL a `w` of 1, and everything is linear in pixels.

**A line that points at us.** Both ends are on the same pixel, and there is no direction. `0 / 0` can give anything. We take a fixed direction, and the line becomes a dot.

### The fragment shader

**Continue `VizEngine/src/resources/shaders/debug_line.shader`:**

```glsl
#shader fragment
#version 460 core

out vec4 FragColor;

in vec4 v_Color;
in float v_Across;
flat in float v_HalfWidth;

layout(binding = 12) uniform sampler2D u_DepthTexture;

uniform float u_HiddenOpacity;

void main()
{
    float opacity = clamp(v_HalfWidth - abs(v_Across), 0.0, 1.0);

    // Behind the far plane, z is above 1. The sky has the depth 1, and nothing is behind the sky
    float depth = min(gl_FragCoord.z, 1.0);
    if (depth > texelFetch(u_DepthTexture, ivec2(gl_FragCoord.xy), 0).r)
        opacity *= u_HiddenOpacity;

    FragColor = vec4(v_Color.rgb, v_Color.a * opacity);
}
```

`v_Across` is the distance from the middle in pixels. In the last pixel at each side, the opacity falls from 1 to 0. This is all we need for a smooth line.

`texelFetch()` reads one pixel by its position, without a filter. That works because the depth texture has the size of the window.

This is what we will get at the end. The picture shows a `Box()` with the world matrix of the cube. Its lines lie exactly on the edges of the mesh, and still have no gaps:

![A box around the cube. Its front edges are bright green, the edges behind the cube are weak](../images/61-hidden.png)

### The pass

**Create `VizEngine/src/VizEngine/Renderer/DebugLinePass.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DebugLinePass.h
// Chapter 61: Debug Drawing — draws the lines of DebugDraw on top of the finished picture.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/OpenGL/IndexBuffer.h"
#include "VizEngine/OpenGL/ShaderStorageBuffer.h"
#include "VizEngine/OpenGL/VertexArray.h"
#include "glm.hpp"
#include <memory>

namespace VizEngine
{
	class Camera;
	class Renderer;
	class Shader;
	class Texture;

	/**
	 * Draws each line as two triangles, so that it has a width in pixels and soft edges.
	 * Runs after the tone mapping, so a color arrives on the screen as it is.
	 */
	class VizEngine_API DebugLinePass
	{
	public:
		DebugLinePass();

		/**
		 * Draw the lines into the framebuffer that is bound. It must have the size of the depth texture.
		 * @param depth Depth of the scene. What is behind it is drawn weaker
		 */
		void Render(const Camera& camera, Renderer& renderer, const Texture& depth);

		void SetWidth(float pixels) { m_Width = glm::clamp(pixels, 1.0f, 10.0f); }
		void SetHiddenOpacity(float opacity) { m_HiddenOpacity = glm::clamp(opacity, 0.0f, 1.0f); }

		float GetWidth() const { return m_Width; }
		float GetHiddenOpacity() const { return m_HiddenOpacity; }

		bool IsValid() const { return m_Shader != nullptr; }

	private:
		std::shared_ptr<Shader> m_Shader;
		ShaderStorageBuffer m_Lines;
		VertexArray m_VertexArray;  // Empty: the vertex shader reads m_Lines. OpenGL wants one anyway
		IndexBuffer m_Indices;

		float m_Width = 2.0f;
		float m_HiddenOpacity = 0.25f;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/DebugLinePass.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/DebugLinePass.cpp

#include "DebugLinePass.h"
#include "DebugDraw.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <exception>

namespace VizEngine
{
	// The four corners of one line, as two triangles
	static const unsigned int s_Indices[] = { 0, 1, 2, 2, 1, 3 };

	DebugLinePass::DebugLinePass()
		: m_Indices(s_Indices, 6)
	{
		try
		{
			m_Shader = std::make_shared<Shader>("resources/shaders/debug_line.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("DebugLinePass: Debug lines stay invisible: {}", e.what());
		}
	}

	void DebugLinePass::Render(const Camera& camera, Renderer& renderer, const Texture& depth)
	{
		const auto& lines = DebugDraw::GetLines();
		if (!m_Shader || lines.empty()) return;

		m_Lines.SetData(lines.data(), lines.size() * sizeof(DebugLine));
		m_Lines.Bind(2);  // 0 and 1 are the lights and the tiles
		depth.Bind(TextureSlots::Custom0);

		m_Shader->Bind();
		m_Shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
		m_Shader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
		m_Shader->SetVec2("u_ScreenSize", glm::vec2(depth.GetWidth(), depth.GetHeight()));
		m_Shader->SetFloat("u_Width", m_Width);
		m_Shader->SetFloat("u_HiddenOpacity", m_HiddenOpacity);

		renderer.SetViewport(0, 0, depth.GetWidth(), depth.GetHeight());
		renderer.DisableDepthTest();     // The shader compares with the depth of the scene
		renderer.DisableFaceCulling();   // A line has no front
		renderer.EnableDepthClamp();     // Keep what is behind the far plane, such as the end of another camera's view
		renderer.EnableBlending();
		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

		renderer.DrawInstanced(m_VertexArray, m_Indices, *m_Shader, static_cast<int>(lines.size()));

		renderer.DisableBlending();
		renderer.DisableDepthClamp();
		renderer.EnableDepthTest();

		// The depth is an attachment of other passes
		glActiveTexture(GL_TEXTURE0 + TextureSlots::Custom0);
		glBindTexture(GL_TEXTURE_2D, 0);
	}
}
```

**`EnableDepthClamp()`** is from **Chapter 35**. There it kept objects in the shadow map that are too close to the sun. Here it keeps lines that are too far away. A second camera also sees 100 m far. If it stands in front of us, the end of its view is behind our own far plane, and without the clamp the largest part of the shape would be missing. We do not lose anything at the near plane, because the shader has already cut the line there.

**The pass does not bind a framebuffer.** It draws into what is bound, and that is the window.

Storage buffers in a vertex shader are not guaranteed by OpenGL, but the drivers for desktop computers have them.

### At the end of the frame

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 55b: Takes the graphics settings of the user.
 // Chapter 58b: The sky and the post-processing come from the scene. Owns the skybox and the BRDF table.
 // Chapter 58c: Owns the computed sky, which also decides about the color of the sunlight.
+// Chapter 61: Draws the debug lines on top of the finished picture.

 #pragma once

...
 {
 	class RenderPath;
 	class ShadowPass;
+	class DebugLinePass;
 	class DepthNormalPrepass;
 	class SSAOEffect;
 	class SSREffect;
...
 	 *   5. Transparent objects
 	 *   6. Stencil outlines
 	 *   7. Post-processing (Bloom -> Tone Mapping -> Color Grading)
+	 *   8. Debug lines (Chapter 61)
 	 *
 	 * SandboxApp creates a SceneRenderer and calls Render() each frame,
 	 * reducing the application to scene setup and UI code.
...
 		// Shadow pass access
 		ShadowPass* GetShadowPass() { return m_ShadowPass.get(); }

+		// Debug lines (Chapter 61). What they show comes from DebugDraw
+		DebugLinePass* GetDebugLines() { return m_DebugLines.get(); }
+
 		// Depth/normal prepass (Chapter 45). It always runs for a path that needs it;
 		// this switch turns it on for the other paths too
 		void SetEnableDepthPrepass(bool enable) { m_EnableDepthPrepass = enable; }
...
 		std::unique_ptr<SSREffect> m_SSR;                    // Chapter 49
 		bool m_EnableSSR = true;
 		std::unique_ptr<PostProcessPipeline> m_PostProcess;
+		std::unique_ptr<DebugLinePass> m_DebugLines;         // Chapter 61

 		RenderPathType m_CurrentPathType = RenderPathType::ForwardPlus;  // Chapter 50
 		std::unique_ptr<GPUTimer> m_Timer;                             // Chapter 50
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "ForwardPlusRenderPath.h"
 #include "DeferredRenderPath.h"
 #include "ShadowPass.h"
+#include "DebugLinePass.h"
 #include "DepthNormalPrepass.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
...
 		// Create post-processing pipeline
 		m_PostProcess = std::make_unique<PostProcessPipeline>(width, height);

+		// Create the pass for debug lines (Chapter 61)
+		m_DebugLines = std::make_unique<DebugLinePass>();
+
 		// Create light manager (Chapter 44)
 		m_LightManager = std::make_unique<LightManager>();

...

 			// Side B first: the sides share their framebuffers, and debug views should show side A
 			RenderSide(compareSide, scene, camera, renderer, shadowData, environment, look);
-			m_CompareTimer->EndFrame();
 		}

 		RenderSide(side, scene, camera, renderer, shadowData, environment, look);
+
+		// =====================================================================
+		// 8. Debug lines, once for both sides: each side fills the whole depth texture (Chapter 61)
+		// =====================================================================
+		{
+			GPUTimer::Scope scope(m_Timer.get(), "Debug lines");
+			GPUTimer::Scope compareScope(m_CompareTimer.get(), "Debug lines");
+			m_DebugLines->Render(camera, renderer, *m_HDRDepthTexture);
+		}
+
 		m_Timer->EndFrame();
+		if (m_CompareTimer)
+			m_CompareTimer->EndFrame();
 	}

 	void SceneRenderer::ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, Renderer& renderer)
```

The comparison (**Chapter 50**) draws the frame twice, once for each side. But each side fills the *whole* depth texture, and only the tone mapping cuts the picture at the seam. So we can draw the lines once, over both sides. The timer of side B has to wait for that. Before, its frame ended too early.

---

## Step 3: Shapes for Entities

Which entity has which shape?

| Entity | Shape |
|---|---|
| **PointLight** | Sphere with the radius of its range |
| **CameraLens** | The view, except for the camera that we look through |
| **DirectionalLight** | An arrow, and the box of the shadow map |
| Selected, and without a mesh | Three axes. With a mesh, it has an outline already |

The sun is special. It has no `Transform`, so it is nowhere. And the numbers in its **Direction** can be wrong: with **UseTime**, the hour decides (**Chapter 58d**), and at night the light comes from the moon. Only the renderer knows the result. So we ask `LightManager` for the direction, and `ShadowPass` for its matrix.

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/ShadowPass.h
 // Chapter 43: Encapsulates shadow map generation (extracted from SandboxApp).
 // Chapter 55b: The resolution can change at runtime.
+// Chapter 61: Keeps its last result, so that debug drawing can show the box of the shadow map.

 #pragma once

...
 		int GetResolution() const { return m_Resolution; }
 		std::shared_ptr<Texture> GetShadowMap() const { return m_ShadowMapDepth; }

+		/**
+		 * What Process() returned last. Not valid before the first shadow map (Chapter 61).
+		 */
+		const ShadowData& GetLastResult() const { return m_LastResult; }
+
 	private:
 		bool CreateShadowMap();
 		glm::mat4 ComputeLightSpaceMatrix(const DirectionalLight& light) const;
...
 		std::shared_ptr<Shader> m_ShadowDepthShader;
 		std::shared_ptr<Shader> m_InstancedShadowDepthShader;  // Chapter 35

+		ShadowData m_LastResult;  // Chapter 61
 		int m_Resolution;
 		bool m_IsValid = false;
 	};
```

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 		result.ShadowMap = m_ShadowMapDepth;
 		result.LightSpaceMatrix = lightSpaceMatrix;
 		result.Valid = true;
+		m_LastResult = result;
 		return result;
 	}

```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff

 		// Lights of the last frame. To change a light, change its components in the scene (Chapter 52)
 		LightManager* GetLightManager() { return m_LightManager.get(); }
+		const LightManager* GetLightManager() const { return m_LightManager.get(); }  // Chapter 61

 		// Stencil outlines
 		void SetOutlineShader(std::shared_ptr<Shader> shader) { m_OutlineShader = shader; }
...

 		// Shadow pass access
 		ShadowPass* GetShadowPass() { return m_ShadowPass.get(); }
+		const ShadowPass* GetShadowPass() const { return m_ShadowPass.get(); }  // Chapter 61

 		// Debug lines (Chapter 61). What they show comes from DebugDraw
 		DebugLinePass* GetDebugLines() { return m_DebugLines.get(); }
```

The new functions are `const`. Who only wants to look at the renderer gets a `const SceneRenderer*`, and can then call only these.

**Create `VizEngine/src/VizEngine/Renderer/EntityShapes.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/EntityShapes.h
// Chapter 61: Debug Drawing — shows what an entity without a mesh is, and how far it reaches.

#pragma once

#include "VizEngine/Core.h"
#include <entt/entity/entity.hpp>

namespace VizEngine
{
	class Scene;
	class SceneRenderer;

	/**
	 * Adds lines to DebugDraw: the range of a point light, the view of a camera, the direction of the sun
	 * and the box of its shadow map, and axes for the selected entity if it has no mesh.
	 * Call it once per frame, after Scene::UpdateWorldTransforms().
	 * @param selected Can be entt::null, or gone
	 * @param all The lights and cameras that are not selected too
	 * @param aspectRatio Of the window, for the views of the cameras
	 * @param renderer Knows where the sunlight really comes from. nullptr: no shape for the sun
	 */
	VizEngine_API void DrawEntityShapes(const Scene& scene, entt::entity selected, bool all,
		float aspectRatio, const SceneRenderer* renderer);
}
```

**Create `VizEngine/src/VizEngine/Renderer/EntityShapes.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/EntityShapes.cpp

#include "EntityShapes.h"
#include "DebugDraw.h"
#include "LightManager.h"
#include "SceneRenderer.h"
#include "ShadowPass.h"
#include "VizEngine/Core/Scene.h"

#include <algorithm>

namespace VizEngine
{
	// The color of a light without its brightness, which can be far above 1
	static glm::vec4 GetLightColor(const glm::vec3& diffuse)
	{
		const float brightness = std::max({ diffuse.r, diffuse.g, diffuse.b });
		return glm::vec4(brightness > 0.0f ? diffuse / brightness : glm::vec3(1.0f), 1.0f);
	}

	static void DrawSun(const SceneRenderer& renderer)
	{
		// Not the component: the hour of the day can decide about the direction, and at night
		// the light comes from the moon (Chapter 58d)
		const LightManager& lights = *renderer.GetLightManager();
		if (!lights.HasDirectionalLight()) return;

		// It has no place. The arrow ends in the middle of the world, where the box is too
		const DirectionalLight& sun = lights.GetDirectionalLight();
		const glm::vec4 color = GetLightColor(sun.Diffuse);
		DebugDraw::Arrow(-5.0f * sun.GetDirection(), glm::vec3(0.0f), color);

		const ShadowData& shadow = renderer.GetShadowPass()->GetLastResult();
		if (shadow.Valid)
			DebugDraw::Frustum(shadow.LightSpaceMatrix, color);
	}

	void DrawEntityShapes(const Scene& scene, entt::entity selected, bool all,
		float aspectRatio, const SceneRenderer* renderer)
	{
		const auto& registry = scene.GetRegistry();
		const entt::entity activeCamera = scene.GetActiveCamera();

		for (auto [entity, world, light] :
			registry.view<const WorldTransform, const PointLight>(entt::exclude<Inactive>).each())
		{
			if (all || entity == selected)
				DebugDraw::Sphere(world.GetPosition(), light.GetRange(), GetLightColor(light.Diffuse));
		}

		// We are inside the view of the active camera, so there is nothing to see
		for (auto [entity, world, lens] :
			registry.view<const WorldTransform, const CameraLens>(entt::exclude<Inactive>).each())
		{
			if ((all || entity == selected) && entity != activeCamera)
				DebugDraw::Frustum(scene.GetCamera(entity, aspectRatio).GetViewProjectionMatrix(), glm::vec4(1.0f));
		}

		// The renderer uses only the first one, see LightManager::Collect()
		const auto suns = registry.view<const DirectionalLight>(entt::exclude<Inactive>);
		if (renderer && suns.begin() != suns.end() && (all || *suns.begin() == selected))
			DrawSun(*renderer);

		// The selected entity can be gone. With a mesh, it has an outline already
		if (registry.valid(selected) && selected != activeCamera
			&& registry.all_of<WorldTransform>(selected) && !registry.all_of<MeshRenderer>(selected))
		{
			DebugDraw::Axes(registry.get<WorldTransform>(selected).Matrix);
		}
	}
}
```

**The arrow ends at the origin** and does not start there. Our ground is one meter below the origin. Late in the day, an arrow that starts at the origin would be under the ground after five meters, and at noon much earlier.

**The range** comes from `GetRange()` (**Chapter 46**). If **Range** is 0, that is the distance at which the light falls below 0.01.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Renderer/RenderPath.h"
 #include "VizEngine/Renderer/SceneRenderer.h"

+// Debug drawing (Chapter 61)
+#include "VizEngine/Renderer/DebugDraw.h"
+#include "VizEngine/Renderer/EntityShapes.h"
+
 // Core types
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Transform.h"
```

---

## Step 4: The Sandbox

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/OpenGL/Texture3D.h>
 #include <VizEngine/OpenGL/GPUTimer.h>
 #include <VizEngine/Renderer/SceneRenderer.h>
+#include <VizEngine/Renderer/DebugLinePass.h>
 #include <VizEngine/Renderer/PostProcessPipeline.h>
 #include <VizEngine/Renderer/LightManager.h>
 #include <VizEngine/Renderer/ShadowPass.h>
...
 		if (m_EnableNormalMaps)                        // Changed prefabs. They wait while their materials have no maps (Chapter 60b)
 			VizEngine::UpdatePrefabs(m_Scene);
 		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes
+		VizEngine::DrawEntityShapes(m_Scene, m_ShowShapes ? m_SelectedObject : entt::null, m_ShowAllShapes,
+			GetAspectRatio(), m_SceneRenderer.get());  // Chapter 61

 		// =========================================================================
 		// Sync settings to SceneRenderer (in case ImGui changed them)
...
 		section("Depth Prepass", &Sandbox::DrawDepthPrepass);
 		section("SSAO", &Sandbox::DrawSSAO);
 		section("SSR", &Sandbox::DrawSSR);
+		section("Debug Drawing", &Sandbox::DrawDebugDrawing);
 		uiManager.EndWindow();

 		if (m_ShowDebugViews)
...

 		// The names that the engine gives to its passes, in the order of a frame
 		for (const char* name : { "Atmosphere", "Shadow", "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
-			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping" })
+			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping", "Debug lines" })
 		{
 			row(name, timer->GetMilliseconds(name), compareTimer ? compareTimer->GetMilliseconds(name) : 0.0f);
 		}
...
 			surface.Metallic = 0.5f;
 			surface.Roughness = 0.3f;
 		}
+
+		// A second camera, where the active one is (Chapter 61). The inspector can take components away
+		const entt::entity activeCamera = m_Scene.GetActiveCamera();
+		if (registry.valid(activeCamera) && registry.all_of<VizEngine::Transform, VizEngine::CameraLens>(activeCamera)
+			&& uiManager.Button("Add Camera"))
+		{
+			// Copies first: emplace() can move the originals
+			const VizEngine::Transform transform = registry.get<VizEngine::Transform>(activeCamera);
+			const VizEngine::CameraLens lens = registry.get<VizEngine::CameraLens>(activeCamera);
+
+			m_SelectedObject = m_Scene.Create("Camera " + std::to_string(m_NextObjectID++));
+			registry.emplace<VizEngine::Transform>(m_SelectedObject, transform);
+			registry.emplace<VizEngine::CameraLens>(m_SelectedObject, lens);
+			m_Scene.SetParent(m_SelectedObject, m_Scene.GetParent(activeCamera), false);
+		}
 		uiManager.Separator();

 		// Copies of a prefab (Chapter 60). The button above, at the selected object, uses the same path
...
 			ssr->SetThickness(thickness);
 	}

+	// What an entity without a mesh is, and how far it reaches (Chapter 61)
+	void DrawDebugDrawing(VizEngine::UIManager& uiManager)
+	{
+		uiManager.Checkbox("Selected Entity", &m_ShowShapes);
+		uiManager.Checkbox("All Lights and Cameras (F6)", &m_ShowAllShapes);
+
+		auto* lines = m_SceneRenderer->GetDebugLines();
+		float width = lines->GetWidth();
+		float hidden = lines->GetHiddenOpacity();
+		if (uiManager.SliderFloat("Line Width", &width, 1.0f, 10.0f))
+			lines->SetWidth(width);
+		if (uiManager.SliderFloat("Hidden Parts", &hidden, 0.0f, 1.0f))
+			lines->SetHiddenOpacity(hidden);
+	}
+
 	// The settings that the engine saves (Chapter 55b). The other sections are for experiments
 	void DrawQuality(VizEngine::UIManager& uiManager)
 	{
...
 					VP_INFO("Stencil Outlines: {}", m_EnableOutlines ? "ON" : "OFF");
 					return true;  // Consumed
 				}
+				// F6 toggles the shapes of all lights and cameras
+				if (event.GetKeyCode() == VizEngine::KeyCode::F6 && !event.IsRepeat())
+				{
+					m_ShowAllShapes = !m_ShowAllShapes;
+					VP_INFO("Shapes of all lights and cameras: {}", m_ShowAllShapes ? "ON" : "OFF");
+					return true;  // Consumed
+				}
 				return false;
 			}
 		);
...
 	// Shadow map, normals, occlusion and other textures (Chapter 50)
 	bool m_ShowDebugViews = false;

+	// Debug drawing (Chapter 61)
+	bool m_ShowShapes = true;      // Of the selected entity
+	bool m_ShowAllShapes = false;  // Of all lights and cameras
+
 	// Switches for experiments. What the sky looks like is in the scene (Chapter 58b)
 	bool m_ShowSkybox = true;
 	bool m_UseIBL = true;
```

**After `UpdateWorldTransforms()`**: the shapes are at the places of this frame, like everything else in the picture. For the sun, we get the values of the last frame, because the renderer has not started yet. Nobody sees that.

**Add Camera** puts the new camera exactly where we are. It copies the two components and not the whole entity, because `Duplicate()` would also copy everything that is below the camera. The local `Transform` is only right below the same parent, so the new camera gets that too.

---

## Step 5: Build Files and Tests

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/DeferredRenderPath.cpp
     src/VizEngine/Renderer/SceneRenderer.cpp
     src/VizEngine/Renderer/LightManager.cpp
+    src/VizEngine/Renderer/DebugDraw.cpp
+    src/VizEngine/Renderer/DebugLinePass.cpp
+    src/VizEngine/Renderer/EntityShapes.cpp
 )

 set(VIZENGINE_HEADERS
...
     src/VizEngine/Renderer/DeferredRenderPath.h
     src/VizEngine/Renderer/SceneRenderer.h
     src/VizEngine/Renderer/LightManager.h
+    src/VizEngine/Renderer/DebugDraw.h
+    src/VizEngine/Renderer/DebugLinePass.h
+    src/VizEngine/Renderer/EntityShapes.h
 )

 # Vendor sources
```

`DebugDraw` knows nothing about OpenGL, so we can test it without a window. Download the tests:

```bash
# Windows
curl.exe -L -o Tests\src\DebugDrawTests.cpp https://github.com/altpsyche/vis-psyche/raw/43ca78b8d5384158804bbc4d384f5d41f71c6c9f/Tests/src/DebugDrawTests.cpp

# Linux
curl -L -o Tests/src/DebugDrawTests.cpp https://github.com/altpsyche/vis-psyche/raw/43ca78b8d5384158804bbc4d384f5d41f71c6c9f/Tests/src/DebugDrawTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/SceneFileTests.cpp
     src/PrefabTests.cpp
     src/PrefabEditingTests.cpp
+    src/DebugDrawTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

This one checks the idea of the chapter:

```cpp
TEST_CASE("The frustum of a camera lies between its near and its far plane")
{
	DebugDraw::Clear();
	// Looks along +Z from (0, 0, 5). 90 degrees: at the distance d, the view is 2 * d high
	VizEngine::Camera camera(90.0f, 2.0f, 1.0f, 10.0f);
	camera.SetWorldMatrix(glm::translate(glm::mat4(1.0f), glm::vec3(0.0f, 0.0f, 5.0f)));
	DebugDraw::Frustum(camera.GetViewProjectionMatrix(), White);

	CHECK(DebugDraw::GetLines().size() == 12);
	CHECK(HasPoint(glm::vec3(2.0f, 1.0f, 6.0f)));
	CHECK(HasPoint(glm::vec3(-2.0f, -1.0f, 6.0f)));
	CHECK(HasPoint(glm::vec3(20.0f, 10.0f, 15.0f)));
	CHECK(HasPoint(glm::vec3(-20.0f, 10.0f, 15.0f)));
}
```

With 90 degrees, the view at a distance of 1 is 2 high, and because of the aspect ratio 4 wide. The camera stands at a z of 5, so the near plane is at 6 and the far plane at 15. Nothing in `Frustum()` knows these numbers.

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

### Check it

1. **A lamp.** Select **Lamp**. Three orange circles show its range. Change **Range** in **PointLight**, and they follow.
2. **A pivot.** Select **Lamp Pivot**. Red, green and blue are its X, Y and Z axis. They turn, and they are weaker where the sphere hides them.
3. **The sun.** Select **Sun**, and fly back until you see the whole box. Only what is inside gets shadows from the sun. Now change **Hour** in **Lighting**: arrow and box turn. After sunset, they belong to the moon.
4. **A second camera.** Press **Add Camera**. You see nothing new except the edges of the window, because you look exactly along the edges of its view. Fly back and to the side. Set **FarPlane** of the new camera to 20, so that you see the end of its view. Then press **Look Through This Camera**.
5. **Everything.** Press **F6**. Now all lights and cameras have their shapes.
6. **An own line.** Write `VizEngine::DebugDraw::Line(glm::vec3(0.0f), glm::vec3(0.0f, 5.0f, 0.0f), glm::vec4(1.0f));` at the end of `OnUpdate()`.

| The sun | A second camera |
|---|---|
| ![The scene from far away. A large box of lines goes through the terrace and the houses, and a small arrow points down to the middle](../images/61-sun.png) | ![A pyramid of white lines starts at three small colored axes and contains the objects on the terrace](../images/61-camera.png) |

In the left picture, **Hour** is 13, so that the sun is higher and you see the arrow from the side.

![All shapes are on. Many curves cross the picture, and the settings show the section Debug Drawing](../images/61-all.png)

Step 5 tells us something that we did not know. The four main lights have no **Range**, so the engine calculates one. It is 95 m. We are deep inside of these four spheres, and so is every object of our scene. You see only a few long curves of them.

---

## What does it cost?

Measured on the GPU in a release build, with an RTX 5080 at 1920 x 1080:

| | Lines | Time |
|---|---|---|
| Shapes of one entity | up to 96 | 0.007 ms |
| **F6** with 1024 **Small Lights** | 98,000 | 0.27 ms |

Collecting these 98,000 lines takes 1.1 ms on the processor. For one shape, you cannot measure it.

Without any lines, the pass returns at once.

---

## Limits of the Method

- **Lines behind glass are not weaker.** Transparent objects are not in the depth texture.
- **Flat lines far away get gaps.** The factor of 0.995 covers about one pixel of the ground at 20 m, if the camera is 5 m above it. Farther away or lower, the ground falls behind the line faster than that.
- **Lines shortly behind a surface are not weaker** for the same reason. At 20 m, "shortly" is 10 cm.
- **There is one list for the whole program.** If two views are drawn in one frame, both show all lines.
- **The shadow box shows who *gets* shadows.** An object between the box and the sun is outside, but its shadow still falls into the box (**Chapter 35**).
- **No text and no filled shapes.**

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Lines run across the picture when you fly through a shape | A point behind the eye was divided by a negative `w` | Cut the line at the near plane before the division |
| A line looks like a dotted line on the ground | Line and ground have the same depth | Bring the line closer to the eye |
| The end of a camera's view is weak against the sky, although nothing is in front | Behind the far plane, `gl_FragCoord.z` is above 1, and the sky is 1 | `min(gl_FragCoord.z, 1.0)` |
| A long line gets thinner towards one end | The soft edge was interpolated with perspective | Divide in the vertex shader, and give OpenGL a `w` of 1 |
| Lines from a panel never appear | The list was cleared at the end of the frame | Clear it after `OnRender()` |
| Lines appear for one moment and are gone | They were drawn once, for example in `OnCreate()` | Draw them in every frame |
| The arrow of the sun does not fit its **Direction** | The hour decides, not the component | Ask the renderer |

| Without cutting at the near plane | With it |
|---|---|
| ![From inside the view of the second camera, two lines run across the picture in a wrong direction](../images/61-no-clip.png) | ![The same place. Only the edges of the view that are in front of us are visible](../images/61-clip.png) |

---

## Milestone

**Chapter 61 Complete — Debug Drawing**

At this point, your engine has:

**Lines from anywhere**: one call, one frame, nothing to delete.

**Shapes for what has no mesh**: lights, cameras, pivots and the shadow map.

**One function for each view**, no matter which projection it has.

---

## Exercises

1. **Lines that stay.** Something that happens in a single frame is too short to see. Give `DebugDraw` a second kind of line that stays for a number of seconds. `Clear()` then has to know how much time has passed. *Check:* write a test, because this class works without OpenGL: a line for one second is there after half a second, and gone after one and a half.
2. **A grid.** Write a function that draws a grid on the ground, with one line per meter and a stronger one every ten meters. *Check:* use it to measure the pyramid. Then set **Hidden Parts** to 0, and fly close to the ground. Find out from where on the lines get gaps, at a height of 1 m and of 5 m.

---

## What's Next

The view of a camera is now something that we can see. Look at it from the side, and you find objects outside of it. The engine draws them anyway.

**Chapter 62: Bounds and Frustum Culling** puts a box around each mesh, and leaves out what the camera cannot see.

> **Next:** [Chapter 62: Bounds and Frustum Culling](62_BoundsAndFrustumCulling.md)

> **Previous:** [Chapter 60b: Editing Prefabs](60b_EditingPrefabs.md)

> **Index:** [Table of Contents](INDEX.md)
