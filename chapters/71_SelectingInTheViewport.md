\newpage

# Chapter 71: Selecting in the Viewport

Until now, the viewport only shows the scene. To select a lamp, you have to find its name in the tree. In this chapter, you click on the lamp. What is selected gets a clean line around it, also if it is a whole house with 40 parts. F brings the camera to it, and Alt with the left mouse button turns the camera around it.

---

## Introduction

Open `street.scene`, and select **Right Lamp 1** in the tree:

![A street at night in the viewport. Right Lamp 1 is selected in the tree, but in the picture only three small colored axes show where it is](../images/71-before.png)

The lamp gets three axes and no outline. The outline of **Chapter 32** draws one mesh a second time, a bit larger. The lamp has no mesh. It is an empty entity with four parts below it. And a line made by scaling has other problems: it is thick for a large object, thin for a small one, and it is in the wrong place if the center of the mesh is not in its middle.

The bigger problem is the way to this lamp. You see it in the picture, but you have to know its name. The picture consists of colors, and no color tells us which entity it comes from.

**This chapter's solution** draws the scene once more, and each object writes the number of its entity instead of a color. Then a click is a question with a simple answer: which number is at this pixel?

The idea to keep from this chapter:

> **A picture can contain names instead of colors.**

---

## What We're Building

![The same lamp with an orange line around all of its parts, from the ground to the tip](../images/71-outline.png)

| Class / File | Description |
|---|---|
| **SelectionPass** | Draws the picture of numbers, reads it, and draws the outline from it. |
| **RenderView** update | A list of selected entities, and a question about pixels with an answer. |
| **Framebuffer**, **Renderer**, **ShaderStorageBuffer** update | Clear, copy and read whole numbers. |
| **Bounds** update | A box around several objects. |
| **Picking** | What a click means for the selection. |
| **EditorCamera** update | Goes to an object, and turns around it. |
| **ViewportPanel** update | Click, rectangle, list, highlight, and their options. |
| **Theme** update | The colors of the outlines. |

With the mouse in the viewport:

| Input | Effect |
|---|---|
| Click | Selects the whole copy of a prefab. Another click selects the part |
| Shift + click, Ctrl + click | Adds. Adds or removes |
| Drag with the left button | Selects everything in a rectangle |
| Ctrl + right button | Lists everything at this pixel, also what is hidden |
| F | Brings the camera to the selection |
| Alt + drag with the left button | Turns the camera around the selection |
| Alt + wheel | Gets closer to the selection |

---

## Background

### Two ways to find the object

There are two common ways to find what is below the mouse:

| | Ray | Picture of numbers |
|---|---|---|
| How | A line from the camera through the pixel, tested against all triangles | Draw all objects with a number as their color, and read the pixel |
| Needs | All triangles in main memory | One more pass on the GPU |
| Holes in leaves or a fence | Hit, although you see through them | Not hit |
| A rectangle | A test of its own | The same picture, only more pixels |
| Without a picture | Works, for example for bullets | Does not work |

Our triangles are only on the GPU. And the picture has an advantage that is hard to get in another way: the answer is always what you see. It uses the same triangles, the same matrices and the same alpha test as the real picture.

Here is this picture for the street. A number is not visible, so for this capture each one got a color:

![The street, but each object has one flat color: every wall, window and door of the houses, the road, the pavement and each part of the lamps. The sky is black](../images/71-ids.png)

It is not drawn in every frame. We only need it if somebody asks.

### Reading it back

The CPU gives orders, and the GPU carries them out later. If we want to read a pixel right after drawing, the CPU has to wait until the GPU is done with everything before it. In **Chapter 50**, we had the same problem with the times of the GPU, and the solution is the same: we ask now, and read the answer in the next frame.

```mermaid
graph TD
    A[Mouse button is let go] --> B[The view gets a question]
    B --> C[The next picture also draws the numbers]
    C --> D[The GPU copies the pixels into a buffer]
    D --> E[One frame later: read the buffer]
    E --> F[Select the entity]
```

One frame later is about 16 ms after the click. Nobody notices that.

### An outline from the same picture

If we draw only the selected objects into the picture of numbers, we have their shape. All parts of a lamp get the same number, so together they are one shape. The line is easy then. For each pixel **outside** of the shape, we look at the pixels around it. If one of them is **inside**, and not further away than the width of the line, the pixel belongs to the line.

The width is a number of pixels. So the line is the same for a house and for a duck, near and far.

The picture has a depth buffer too. At the edge, we compare it with the depth of the scene. If they are equal, we see the object. If the scene is closer, something is in front of it, and the line gets weaker.

---

## Step 1: Whole Numbers

An entity is a number with 32 bits. A color with 8 bits per channel could hold it only in four pieces. But a texture can also contain whole numbers: the format `GL_R32UI` has one `uint` per pixel. Three small functions are missing for it.

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
 #include "IndexBuffer.h"
 #include "VizEngine/Core.h"
 #include <array>
+#include <cstdint>
 #include <string>
 #include <vector>

...
         void Clear(const float clearColor[4]);
         void ClearDepth();
         void ClearColor(const float clearColor[4]);  // Color only, keeps depth and stencil (Chapter 45)
+        void ClearNumbers(uint32_t number);          // The color of a texture with whole numbers (Chapter 71)
         void SetViewport(int x, int y, int width, int height);
         void Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader) const;

```

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
     {
         glClearColor(clearColor[0], clearColor[1], clearColor[2], clearColor[3]);
         glClear(GL_COLOR_BUFFER_BIT);
+    }
+
+    void Renderer::ClearNumbers(uint32_t number)
+    {
+        // glClearColor() has only floats, and those have no exact value for every large number
+        const GLuint values[4] = { number, number, number, number };
+        glClearBufferuiv(GL_COLOR, 0, values);
     }

     void Renderer::SetViewport(int x, int y, int width, int height)
```

**`glClear()` does not work here.** For a texture with whole numbers, its result is undefined.

**Update `VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.h`:**

```diff
         void Reserve(size_t size);

         /**
+         * Copy the contents back into the program (Chapter 71). Waits until the GPU has written them.
+         */
+        void Read(void* data, size_t size, size_t offset = 0) const;
+
+        /**
          * Bind this SSBO to a numbered binding point.
          * Must match `layout(std430, binding = N)` in the GLSL shader.
          */
```

**Update `VizEngine/src/VizEngine/OpenGL/ShaderStorageBuffer.cpp`:**

```diff
         m_allocatedSize = size;
     }

+    void ShaderStorageBuffer::Read(void* data, size_t size, size_t offset) const
+    {
+        if (size == 0) return;
+        glGetNamedBufferSubData(m_ssbo, (GLintptr)offset, (GLsizeiptr)size, data);
+    }
+
     void ShaderStorageBuffer::Bind(unsigned int bindingPoint) const
     {
         glBindBufferBase(GL_SHADER_STORAGE_BUFFER, bindingPoint, m_ssbo);
```

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.h`:**

```diff

 namespace VizEngine
 {
+	class ShaderStorageBuffer;
 	class Texture;

 	/**
...
 		void SetDrawBuffers(int attachmentCount);

 		/**
+		 * Copy pixels of the first color texture, which has whole numbers, into a buffer (Chapter 71).
+		 * The GPU does it when it gets there. ShaderStorageBuffer::Read() waits for that, so call it a frame later.
+		 */
+		void CopyNumbers(int x, int y, int width, int height, ShaderStorageBuffer& buffer) const;
+
+		/**
 		 * Get the width of the framebuffer.
 		 */
 		int GetWidth() const { return m_Width; }
```

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp

 #include "Framebuffer.h"
+#include "ShaderStorageBuffer.h"
 #include "Texture.h"
 #include "ErrorHandling.h"
 #include "VizEngine/Log.h"
...

 		return true;
 	}
+
+	void Framebuffer::CopyNumbers(int x, int y, int width, int height, ShaderStorageBuffer& buffer) const
+	{
+		buffer.Reserve(static_cast<size_t>(width) * height * sizeof(GLuint));
+		glBindFramebuffer(GL_READ_FRAMEBUFFER, m_fbo);
+		// With a buffer here, glReadPixels() writes into it, and the program does not wait
+		glBindBuffer(GL_PIXEL_PACK_BUFFER, buffer.GetID());
+		glReadPixels(x, y, width, height, GL_RED_INTEGER, GL_UNSIGNED_INT, nullptr);
+		glBindBuffer(GL_PIXEL_PACK_BUFFER, 0);
+	}
 }
```

**A buffer is only memory.** It has no fixed purpose in OpenGL, only the place where we bind it says what it is for. So `CopyNumbers()` can bind a shader storage buffer as `GL_PIXEL_PACK_BUFFER`. We need this type anyway in the next step, and one buffer is enough for both.

---

## Step 2: The Shaders

**Create `VizEngine/src/resources/shaders/entity_id.glsl`:**

```glsl
// Chapter 71: the end of both entity_id shaders

layout(location = 0) out uint NumberOut;

uniform int u_Number;
uniform bool u_ListAll;  // Everything that is drawn at a pixel, also what is behind something else

// Must match the size in SelectionPass.cpp
const uint MaxHits = 1024u;

layout(std430, binding = 2) buffer HitBuffer
{
    uint count;
    uint unused;
    uvec2 hits[];  // Number and depth, in no order
};

void WriteNumber()
{
    if (u_ListAll)
    {
        // Many fragments run at the same time. Each one gets a place of its own
        uint place = atomicAdd(count, 1u);
        if (place < MaxHits)
            hits[place] = uvec2(uint(u_Number), floatBitsToUint(gl_FragCoord.z));
    }
    NumberOut = uint(u_Number);
}
```

**`u_ListAll` is for the list of hidden objects.** Usually, the depth test keeps one fragment per pixel. For the list, we want all of them. So each fragment writes its number and its depth into a buffer, as the light culling did with its lists (**Chapter 46**). `atomicAdd()` returns the old value and adds 1, and no other fragment can come in between. So no two fragments write to the same place.

**The order in the buffer is random**, because the GPU works on many fragments at the same time. That is why the depth is stored too. We sort on the CPU.

**Create `VizEngine/src/resources/shaders/entity_id.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 71: draws numbers instead of colors, for clicks in the viewport and for the outline
layout(location = 0) in vec4 aPos;
layout(location = 3) in vec2 aTexCoords;

out vec2 v_TexCoords;

uniform mat4 u_Model;
uniform mat4 u_View;
uniform mat4 u_Projection;

// The outline compares our depth with the one of the scene, see depth_normal.shader
invariant gl_Position;

void main()
{
    vec4 worldPos = u_Model * aPos;
    v_TexCoords = aTexCoords;
    gl_Position = u_Projection * u_View * vec4(worldPos.xyz, 1.0);
}


#shader fragment
#version 460 core

in vec2 v_TexCoords;

#include "alpha_test.glsl"
#include "entity_id.glsl"

void main()
{
    TestAlpha(v_TexCoords);  // A click between the leaves goes through
    WriteNumber();
}
```

**Create `VizEngine/src/resources/shaders/entity_id_instanced.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 71: entity_id.shader for instanced draws
layout(location = 0) in vec4 aPos;

// Per-instance model matrix, same locations as instanced.shader (Chapter 35)
layout(location = 6) in vec4 aInstanceModel0;
layout(location = 7) in vec4 aInstanceModel1;
layout(location = 8) in vec4 aInstanceModel2;
layout(location = 9) in vec4 aInstanceModel3;

uniform mat4 u_View;
uniform mat4 u_Projection;

// Keep the position math identical to instanced.shader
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
    gl_Position = u_Projection * u_View * worldPos;
}


#shader fragment
#version 460 core

#include "entity_id.glsl"

void main()
{
    WriteNumber();  // One number for all instances, because they are one entity
}
```

**`invariant gl_Position`** and the same calculation as in the main pass give exactly the same depth (**Chapter 45**). The outline needs that to know what is hidden.

**Create `VizEngine/src/resources/shaders/selection_outline.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 71: a line around everything that is selected, with the same width everywhere
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

// Same texture units as TextureSlots in Commons.h
layout(binding = 12) uniform usampler2D u_Marks;       // 0 = nothing, see MakeMark() in SelectionPass.cpp
layout(binding = 13) uniform sampler2D u_MarksDepth;
layout(binding = 14) uniform sampler2D u_SceneDepth;

uniform vec4 u_Colors[3];
uniform float u_Width;          // In pixels
uniform float u_HiddenOpacity;

void main()
{
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    ivec2 last = textureSize(u_Marks, 0) - 1;
    uint own = texelFetch(u_Marks, pixel, 0).r;

    // The nearest pixel around us with a higher mark. So the line is outside of the object
    int reach = int(ceil(u_Width));
    float nearest = u_Width + 1.0;
    uint mark = own;
    ivec2 from = pixel;
    for (int y = -reach; y <= reach; y++)
    {
        for (int x = -reach; x <= reach; x++)
        {
            ivec2 other = pixel + ivec2(x, y);
            if (any(lessThan(other, ivec2(0))) || any(greaterThan(other, last))) continue;
            uint found = texelFetch(u_Marks, other, 0).r;
            float away = length(vec2(x, y));
            if (found > own && away < nearest)
            {
                nearest = away;
                mark = found;
                from = other;
            }
        }
    }

    float opacity = clamp(u_Width + 0.5 - nearest, 0.0, 1.0);  // Soft at the outer side
    if (mark == own || opacity == 0.0)
        discard;

    // We are next to the object, so we ask for the depth of its pixel. If it is visible, both are the same
    if (texelFetch(u_MarksDepth, from, 0).r > texelFetch(u_SceneDepth, from, 0).r + 1e-6)
        opacity *= u_HiddenOpacity;

    vec4 color = u_Colors[(mark >> 24) - 1u];
    FragColor = vec4(color.rgb, color.a * opacity);
}
```

**The line is outside of the object**, so it does not cover any part of it. A pixel inside of the shape has the highest number itself, and finds nothing higher.

**`from` is the pixel of the object**, and we compare the depth there. At our own pixel, there is only what is behind the object.

**The last half pixel is soft.** `u_Width + 0.5 - nearest` is 1 up to the width, and falls to 0 after it.

---

## Step 3: The Pass

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Renderer/LightManager.cpp
     src/VizEngine/Renderer/DebugDraw.cpp
     src/VizEngine/Renderer/DebugLinePass.cpp
+    src/VizEngine/Renderer/SelectionPass.cpp
     src/VizEngine/Renderer/EntityShapes.cpp
 )

...
     src/VizEngine/Renderer/LightManager.h
     src/VizEngine/Renderer/DebugDraw.h
     src/VizEngine/Renderer/DebugLinePass.h
+    src/VizEngine/Renderer/SelectionPass.h
     src/VizEngine/Renderer/EntityShapes.h
 )

```

**Create `VizEngine/src/VizEngine/Renderer/SelectionPass.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SelectionPass.h
// Chapter 71: Selecting in the Viewport — finds the entities below the mouse, and draws a line around the selected ones.

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include <entt/entity/entity.hpp>
#include <memory>
#include <optional>
#include <vector>

namespace VizEngine
{
	class Camera;
	class Framebuffer;
	class FullscreenQuad;
	class Renderer;
	class Scene;
	class Shader;
	class ShaderStorageBuffer;
	class Texture;
	struct RenderView;

	/** Which pixels of a picture. As in OpenGL, y = 0 is at the bottom. */
	struct PickArea
	{
		int X = 0;
		int Y = 0;
		int Width = 1;
		int Height = 1;
		// Everything at the pixel X, Y, also what is behind something else
		bool All = false;
	};

	struct PickAnswer
	{
		PickArea Area;
		// One for each pixel, line by line. With PickArea::All, each entity once, the closest first.
		// entt::null where nothing is. An entity can be gone since then
		std::vector<entt::entity> Entities;
	};

	/** What a view needs for this pass (Chapter 67). */
	struct PickTargets
	{
		std::shared_ptr<Texture> Numbers;
		std::shared_ptr<Texture> Depth;
		std::shared_ptr<Framebuffer> Target;
		std::shared_ptr<ShaderStorageBuffer> Buffer;  // The answer, on its way to us
		std::optional<PickArea> Waiting;

		bool Prepare(int width, int height);
	};

	struct OutlineLook
	{
		glm::vec4 Main = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);     // The last one of RenderView::Selected
		glm::vec4 Others = glm::vec4(0.8f, 0.35f, 0.0f, 1.0f);
		glm::vec4 Pointed = glm::vec4(1.0f, 1.0f, 1.0f, 0.7f);  // RenderView::Pointed
		float Width = 2.0f;          // Pixels
		float HiddenOpacity = 0.3f;  // Of the parts behind something else
	};

	/**
	 * Both jobs begin with the same picture: each object is drawn with a number instead of a color.
	 */
	class VizEngine_API SelectionPass
	{
	public:
		OutlineLook Look;

		SelectionPass();

		/** Answer RenderView::Question. RenderView::TakeAnswer() has the answer in the next frame. */
		void Pick(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer);

		/** Mark the pixels of the selected entities. False if there are none. */
		bool Mark(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer);

		/** After Mark(): draw the line into the framebuffer that is bound. */
		void DrawOutline(const RenderView& view, Renderer& renderer, FullscreenQuad& quad);

		bool IsValid() const { return m_Shader && m_InstancedShader && m_OutlineShader; }

	private:
		void Begin(const Camera& camera, bool listAll);
		void Draw(const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer);
		void DrawBranch(const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer);

		std::shared_ptr<Shader> m_Shader;
		std::shared_ptr<Shader> m_InstancedShader;
		std::shared_ptr<Shader> m_OutlineShader;
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/SelectionPass.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SelectionPass.cpp

#include "SelectionPass.h"
#include "RenderView.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Core/Mesh.h"
#include "VizEngine/Core/Scene.h"
#include "VizEngine/OpenGL/Commons.h"
#include "VizEngine/OpenGL/Framebuffer.h"
#include "VizEngine/OpenGL/FullscreenQuad.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/ShaderStorageBuffer.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <algorithm>
#include <exception>
#include <string>
#include <utility>

namespace VizEngine
{
	// Must match entity_id.glsl: two numbers at the start, and two for each hit
	static constexpr size_t s_MaxHits = 1024;
	static constexpr size_t s_ListSize = (2 + 2 * s_MaxHits) * sizeof(uint32_t);

	SelectionPass::SelectionPass()
	{
		try
		{
			m_Shader = std::make_shared<Shader>("resources/shaders/entity_id.shader");
			m_InstancedShader = std::make_shared<Shader>("resources/shaders/entity_id_instanced.shader");
			m_OutlineShader = std::make_shared<Shader>("resources/shaders/selection_outline.shader");
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("SelectionPass: No outline, and nothing can be clicked: {}", e.what());
		}
	}

	bool PickTargets::Prepare(int width, int height)
	{
		if (Numbers && Numbers->GetWidth() == width && Numbers->GetHeight() == height) return Target->IsComplete();

		// Whole numbers. There is nothing between two of them, so a filter would make the texture unusable
		Numbers = std::make_shared<Texture>(width, height, GL_R32UI, GL_RED_INTEGER, GL_UNSIGNED_INT);
		Numbers->SetFilter(GL_NEAREST, GL_NEAREST);
		Numbers->SetName("Entity numbers");

		// The same format as the depth of the scene, or equal surfaces would have different values
		Depth = std::make_shared<Texture>(width, height, GL_DEPTH24_STENCIL8, GL_DEPTH_STENCIL, GL_UNSIGNED_INT_24_8);
		Depth->SetFilter(GL_NEAREST, GL_NEAREST);
		Depth->SetName("Entity numbers: depth");

		Target = std::make_shared<Framebuffer>(width, height);
		Target->AttachColorTexture(Numbers, 0);
		Target->AttachDepthStencilTexture(Depth);
		Target->SetName("Entity numbers");
		const bool isComplete = Target->IsComplete();
		Target->Unbind();
		if (!isComplete)
			VP_CORE_ERROR("SelectionPass: Framebuffer not complete!");
		return isComplete;
	}

	void SelectionPass::Begin(const Camera& camera, bool listAll)
	{
		for (Shader* shader : { m_Shader.get(), m_InstancedShader.get() })
		{
			shader->Bind();
			shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
			shader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
			shader->SetBool("u_ListAll", listAll);
		}
	}

	void SelectionPass::Draw(const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer)
	{
		const entt::registry& registry = scene.GetRegistry();
		if (!registry.all_of<MeshRenderer>(entity) || registry.all_of<Inactive>(entity)) return;
		const auto& object = registry.get<MeshRenderer>(entity);
		if (!object.MeshPtr) return;
		object.MeshPtr->Bind();

		if (const auto* instances = registry.try_get<Instances>(entity))
		{
			m_InstancedShader->Bind();
			m_InstancedShader->SetInt("u_Number", static_cast<int>(number));
			renderer.DisableFaceCulling();
			renderer.DrawInstanced(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_InstancedShader, instances->Count);
			return;
		}

		// Instances need none, because each one has its own matrix (Chapter 35)
		const auto* world = registry.try_get<WorldTransform>(entity);
		if (!world) return;

		// The same faces and fragments as in the main pass (Chapter 42c)
		const Material& surface = object.GetSurface();
		m_Shader->Bind();
		m_Shader->SetInt("u_Number", static_cast<int>(number));
		m_Shader->SetMatrix4fv("u_Model", world->Matrix);
		surface.BindAlpha(*m_Shader);
		surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
		renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_Shader);
	}

	void SelectionPass::DrawBranch(const Scene& scene, entt::entity entity, uint32_t number, Renderer& renderer)
	{
		Draw(scene, entity, number, renderer);
		for (entt::entity child : scene.GetChildren(entity))
			DrawBranch(scene, child, number, renderer);
	}
```

**The depth of its own has the format of the scene.** Another format would round the values in another way, and equal surfaces would not be equal any more.

**Why not use the depth of the scene?** Glass is not in it (**Chapter 33**). A click on a window would find the wall behind it.

**`Draw()` uses the same faces and the same alpha test as the main pass.** What you do not see, you cannot hit.

**Continue `VizEngine/src/VizEngine/Renderer/SelectionPass.cpp`:**

```cpp
	void SelectionPass::Pick(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer)
	{
		if (!view.Question) return;
		PickArea area = *view.Question;
		view.Question.reset();

		// The mouse can be a bit outside of the picture
		const int left = std::clamp(area.X, 0, view.Width), bottom = std::clamp(area.Y, 0, view.Height);
		area.Width = area.All ? 1 : std::clamp(area.X + area.Width, 0, view.Width) - left;
		area.Height = area.All ? 1 : std::clamp(area.Y + area.Height, 0, view.Height) - bottom;
		area.X = left;
		area.Y = bottom;
		PickTargets& targets = view.Picking;
		if (!IsValid() || area.Width <= 0 || area.Height <= 0 || !targets.Prepare(view.Width, view.Height)) return;

		if (!targets.Buffer)
			targets.Buffer = std::make_shared<ShaderStorageBuffer>();
		if (area.All)
		{
			const uint32_t empty[2] = {};
			targets.Buffer->Reserve(s_ListSize);
			targets.Buffer->SetData(empty, sizeof(empty));
			targets.Buffer->Bind(2);
		}

		targets.Target->Bind();
		renderer.SetViewport(0, 0, view.Width, view.Height);
		renderer.EnableScissorTest(area.X, area.Y, area.Width, area.Height);  // Nobody asks about the other pixels
		renderer.ClearNumbers(entt::to_integral(entt::entity(entt::null)));
		renderer.ClearDepth();
		if (area.All)
			renderer.DisableDepthTest();

		Begin(camera, area.All);
		for (entt::entity entity : view.VisibleObjects)
			Draw(scene, entity, entt::to_integral(entity), renderer);
		for (entt::entity entity : scene.GetRegistry().view<const MeshRenderer, const Instances>(entt::exclude<Inactive>))
			Draw(scene, entity, entt::to_integral(entity), renderer);

		renderer.DisableFaceCulling();
		renderer.EnableDepthTest();
		renderer.DisableScissorTest();
		if (area.All)
		{
			renderer.IssueMemoryBarrier(GL_BUFFER_UPDATE_BARRIER_BIT);
			targets.Buffer->Unbind(2);
		}
		else
			targets.Target->CopyNumbers(area.X, area.Y, area.Width, area.Height, *targets.Buffer);
		targets.Target->Unbind();
		targets.Waiting = area;
	}

	std::optional<PickAnswer> RenderView::TakeAnswer()
	{
		if (!Picking.Waiting) return {};
		PickAnswer answer{ *Picking.Waiting, {} };
		Picking.Waiting.reset();

		if (!answer.Area.All)
		{
			answer.Entities.resize(static_cast<size_t>(answer.Area.Width) * answer.Area.Height);
			Picking.Buffer->Read(answer.Entities.data(), answer.Entities.size() * sizeof(entt::entity));
			return answer;
		}

		struct Hit { entt::entity Entity; float Depth; };
		uint32_t count[2] = {};
		Picking.Buffer->Read(count, sizeof(count));
		std::vector<Hit> hits(std::min<size_t>(count[0], s_MaxHits));
		Picking.Buffer->Read(hits.data(), hits.size() * sizeof(Hit), sizeof(count));
		std::sort(hits.begin(), hits.end(), [](const Hit& a, const Hit& b) { return a.Depth < b.Depth; });
		for (const Hit& hit : hits)  // The front and the back of an object are two
			if (std::find(answer.Entities.begin(), answer.Entities.end(), hit.Entity) == answer.Entities.end())
				answer.Entities.push_back(hit.Entity);
		return answer;
	}
```

**The scissor test** cuts away everything outside of the question. For a click, the GPU fills only a few pixels, although all objects are drawn.

**The number is the whole `entt::entity`**, and not only its index. A part of it counts how often the index was used again. If the entity is deleted before the answer arrives, `valid()` says so, also if a new entity has the same index.

**For the list, there is no depth test.** An object has a front and a back, so it can be in the buffer twice. We keep the first one.

**Continue `VizEngine/src/VizEngine/Renderer/SelectionPass.cpp`:**

```cpp
	// The color in the upper bits. The rest differs for each entity, so two of them have a line between them
	static uint32_t MakeMark(uint32_t color, uint32_t index)
	{
		return color << 24 | index;
	}

	bool SelectionPass::Mark(RenderView& view, const Scene& scene, const Camera& camera, Renderer& renderer)
	{
		// They can be gone since they were selected (Chapter 51)
		const auto isThere = [&](entt::entity entity) { return scene.GetRegistry().valid(entity); };
		if (!isThere(view.Pointed) && std::none_of(view.Selected.begin(), view.Selected.end(), isThere)) return false;
		if (!IsValid() || !view.Picking.Prepare(view.Width, view.Height)) return false;

		view.Picking.Target->Bind();
		renderer.SetViewport(0, 0, view.Width, view.Height);
		renderer.ClearNumbers(0);
		renderer.ClearDepth();
		renderer.SetDepthFunc(GL_LEQUAL);  // An entity below another selected one is drawn twice. The later mark counts

		Begin(camera, false);
		if (isThere(view.Pointed))
			DrawBranch(scene, view.Pointed, MakeMark(1, 0), renderer);
		for (uint32_t i = 0; i < view.Selected.size(); i++)
			if (isThere(view.Selected[i]))
				DrawBranch(scene, view.Selected[i], MakeMark(i + 1 == view.Selected.size() ? 3 : 2, i), renderer);

		renderer.SetDepthFunc(GL_LESS);
		renderer.DisableFaceCulling();
		view.Picking.Target->Unbind();
		return true;
	}

	void SelectionPass::DrawOutline(const RenderView& view, Renderer& renderer, FullscreenQuad& quad)
	{
		const std::pair<Texture*, int> inputs[] = { { view.Picking.Numbers.get(), TextureSlots::Custom0 },
			{ view.Picking.Depth.get(), TextureSlots::Custom1 }, { view.HDRDepth.get(), TextureSlots::Custom2 } };
		for (const auto& [texture, slot] : inputs)
			texture->Bind(slot);

		m_OutlineShader->Bind();
		const glm::vec4 colors[] = { Look.Pointed, Look.Others, Look.Main };  // 1, 2 and 3 in MakeMark()
		for (int i = 0; i < 3; i++)
			m_OutlineShader->SetVec4("u_Colors[" + std::to_string(i) + "]", colors[i]);
		m_OutlineShader->SetFloat("u_Width", glm::clamp(Look.Width, 1.0f, 8.0f));
		m_OutlineShader->SetFloat("u_HiddenOpacity", Look.HiddenOpacity);

		renderer.SetViewport(0, 0, view.Width, view.Height);
		renderer.DisableDepthTest();
		renderer.EnableBlending();
		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
		quad.Render();
		renderer.DisableBlending();
		renderer.EnableDepthTest();

		// All three are attachments of other passes
		for (const auto& [texture, slot] : inputs)
		{
			texture->Bind(slot);  // Unbind() works on the slot of the last Bind()
			texture->Unbind();
		}
	}
}
```

**Each selected entity has a mark of its own.** Imagine two houses next to each other with the same mark. The shader would see one big shape, and there would be no line between them. The upper 8 bits of the mark say which color it gets, and the lower 24 bits are different for each entity. Where two marks meet, the higher one draws the line.

**`GL_LEQUAL`**: you can select a house and one of its doors. The door is drawn twice then, with the same depth. The second time has to win, or the door would have no line.

### The view

**Update `VizEngine/src/VizEngine/Renderer/RenderView.h`:**

```diff
 #include "RenderPassData.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
+#include "SelectionPass.h"
 #include <entt/entity/entity.hpp>
 #include <memory>
 #include <optional>
...
 		std::optional<Camera> ActiveCamera;

 		std::optional<RenderPathType> Path;           // Instead of the one from the settings
-		entt::entity SelectedObject = entt::null;     // Gets the outline (Chapter 51)
+
+		// These get an outline, together with everything below them (Chapter 71)
+		std::vector<entt::entity> Selected;           // The last one is the main one
+		entt::entity Pointed = entt::null;            // Below the mouse
+
+		// Which entities are at these pixels? The next picture takes the question, and after it
+		// TakeAnswer() has the answer, once (Chapter 71)
+		std::optional<PickArea> Question;
+		std::optional<PickAnswer> TakeAnswer();
+		bool IsWaiting() const { return Question || Picking.Waiting; }
+
+		/** The entities of the last question belong to another scene now. */
+		void ForgetQuestion() { Question.reset(); Picking.Waiting.reset(); }

 		// Keep testing against the view of this moment, while the camera moves on (Chapter 62)
 		bool FreezeCulling = false;
...
 		LightTiles Tiles;
 		GBuffer Geometry;
 		BloomTargets Glow;
+		PickTargets Picking;  // Chapter 71

 		// Must survive until the next frame
 		SSRHistory LastFrame;
```

**The question belongs to the view**, because a pixel means something only together with a camera and a size (**Chapter 67**). Two viewports could ask at the same time.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class DepthNormalPrepass;
 	class SSAOEffect;
 	class SSREffect;
+	class SelectionPass;
 	class PostProcessPipeline;
 	class LightManager;
 	class GPUTimer;
...
 	 *   3. Main render path (Forward / Forward+ / Deferred), including SSAO and SSR before the lighting
 	 *   4. Skybox, then store the color for the SSR of the next frame
 	 *   5. Transparent objects
-	 *   6. Stencil outlines
-	 *   7. Post-processing (Bloom -> Tone Mapping -> Color Grading)
+	 *   6. Post-processing (Bloom -> Tone Mapping -> Color Grading)
+	 *   7. The outline of the selected entities (Chapter 71)
 	 *   8. Debug lines (Chapter 61)
 	 *
 	 * The engine has one and calls Render() in each frame, see Engine::GetSceneRenderer()
...

 		// =====================================================================
 		// Setters for resources and switches. The shaders are there from the start (Chapter 65b), so an
-		// application calls SetPBRMaterial(), SetOutlineShader() or SetInstancedShader() only to replace one
+		// application calls SetPBRMaterial() or SetInstancedShader() only to replace one
 		// =====================================================================

 		void SetPBRMaterial(std::shared_ptr<PBRMaterial> material) { m_PBRMaterial = material; }
...
 		LightManager* GetLightManager() { return m_LightManager.get(); }
 		const LightManager* GetLightManager() const { return m_LightManager.get(); }  // Chapter 61

-		// Stencil outlines
-		void SetOutlineShader(std::shared_ptr<Shader> shader) { m_OutlineShader = shader; }
+		// Outlines (Chapter 71). Colors and width are in SelectionPass::Look
 		void SetEnableOutlines(bool enable) { m_EnableOutlines = enable; }
-		void SetOutlineColor(const glm::vec4& color) { m_OutlineColor = color; }
-		void SetOutlineScale(float scale) { m_OutlineScale = scale; }
-
 		bool GetEnableOutlines() const { return m_EnableOutlines; }
-		glm::vec4 GetOutlineColor() const { return m_OutlineColor; }
-		float GetOutlineScale() const { return m_OutlineScale; }
+		SelectionPass* GetSelection() { return m_Selection.get(); }

 		// Instancing (Chapter 35)
 		void SetInstancedShader(std::shared_ptr<Shader> shader) { m_InstancedShader = shader; }
...
 		 */
 		RenderPath& GetPath(RenderPathType& type);
 		RenderPath& GetPath(const RenderView& view);  // Chapter 67
-
-		void RenderStencilOutline(const RenderView& view, Scene& scene, Renderer& renderer);

 		// Rendering pipeline components
 		std::array<std::unique_ptr<RenderPath>, 3> m_Paths;  // One per type, for all views (Chapter 67)
...
 		double m_Time = 0.0;               // Chapter 63
 		size_t m_EnvironmentCount = 0;     // Active ones in the last frame

-		// Stencil outlines
-		std::shared_ptr<Shader> m_OutlineShader;
+		// Outlines and clicks (Chapter 71)
+		std::unique_ptr<SelectionPass> m_Selection;
 		bool m_EnableOutlines = true;
-		glm::vec4 m_OutlineColor = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);
-		float m_OutlineScale = 1.05f;

 		// Instancing
 		std::shared_ptr<Shader> m_InstancedShader;
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "DepthNormalPrepass.h"
 #include "SSAOEffect.h"
 #include "SSREffect.h"
+#include "SelectionPass.h"
 #include "PostProcessPipeline.h"
 #include "PBRMaterial.h"
 #include "LightManager.h"
...
 		// Create the pass for debug lines (Chapter 61)
 		m_DebugLines = std::make_unique<DebugLinePass>();

+		// Create the outline of the selected entities (Chapter 71)
+		m_Selection = std::make_unique<SelectionPass>();
+
 		// Create light manager (Chapter 44)
 		m_LightManager = std::make_unique<LightManager>();

...
 		if (auto shader = LoadShader("resources/shaders/defaultlit.shader"))
 			m_PBRMaterial = std::make_shared<PBRMaterial>(shader, "Scene PBR Material");
 		m_InstancedShader = LoadShader("resources/shaders/instanced.shader");
-		m_OutlineShader = LoadShader("resources/shaders/outline.shader");

 		// Create the default render path
 		const RenderPath& path = GetPath(m_CurrentPathType);
...
 			path.Execute(passData);
 		}

-		// Re-bind HDR framebuffer to ensure skybox, transparents and outlines render to correct target
+		// Re-bind HDR framebuffer to ensure skybox and transparents render to correct target
 		// (in case Execute() unbound it or the main pass was skipped)
 		view.HDRTarget->Bind();

...
 				m_Skybox->Render(camera, *environment.SkyPtr->GetCubemap());
 		}

-		// Keep this picture for the reflections of the next frame (Chapter 49). Glass and outlines are not
-		// in the depth buffer, so their color would stick to the surfaces behind them
+		// Keep this picture for the reflections of the next frame (Chapter 49). Glass is not
+		// in the depth buffer, so its color would stick to the surfaces behind it
 		if (useSSR && pathReady)
 		{
 			GPUTimer::Scope scope(&view.Timer, "SSR");
...
 			path.ExecuteTransparent(passData);
 		}

-		// =====================================================================
-		// 6. Stencil Outlines (rendered into HDR framebuffer)
-		// =====================================================================
-		{
-			GPUTimer::Scope scope(&view.Timer, "Outline");
-			RenderStencilOutline(view, scene, renderer);
-		}
-
 		// Unbind HDR framebuffer
 		view.HDRTarget->Unbind();

 		// =====================================================================
-		// 7. Post-Processing (Bloom -> Tone Mapping -> to the window or a texture)
+		// 6. Post-Processing (Bloom -> Tone Mapping -> to the window or a texture)
 		// =====================================================================
 		if (m_PostProcess && m_PostProcess->IsValid())
 		{
...

 		// Re-enable depth test (post-processing disables it)
 		renderer.EnableDepthTest();
+
+		// =====================================================================
+		// 7. What is at a pixel, and the outline of the selected entities (Chapter 71).
+		//    After the tone mapping, so its color arrives as it is
+		// =====================================================================
+		{
+			GPUTimer::Scope scope(&view.Timer, "Outline");
+			m_Selection->Pick(view, scene, camera, renderer);
+			if (m_EnableOutlines && m_Selection->Mark(view, scene, camera, renderer))
+			{
+				if (view.PictureTarget)
+					view.PictureTarget->Bind();
+				m_Selection->DrawOutline(view, renderer, *m_FullscreenQuad);
+			}
+			else if (view.PictureTarget)
+				view.PictureTarget->Bind();
+		}

 		// =====================================================================
 		// 8. Debug lines, into the same target (Chapter 61)
...
 	{
 		GetPath(view).OnImGuiDebug(view);
 	}
-
-	void SceneRenderer::RenderStencilOutline(const RenderView& view, Scene& scene, Renderer& renderer)
-	{
-		if (!m_EnableOutlines || !m_OutlineShader) return;
-
-		// The object may be gone since it was selected (Chapter 51)
-		auto& registry = scene.GetRegistry();
-		if (!registry.valid(view.SelectedObject)) return;
-
-		// Lights and cameras have no mesh to outline (Chapter 52).
-		// Instanced objects get no outline: both passes place the mesh with u_Model, but an instanced
-		// object's transforms live in its instance buffer, so we would outline a mesh that is not there
-		if (!registry.all_of<WorldTransform, MeshRenderer>(view.SelectedObject)) return;
-		if (registry.any_of<Instances, Inactive>(view.SelectedObject)) return;
-
-		const glm::mat4 model = registry.get<WorldTransform>(view.SelectedObject).Matrix;
-		const auto& mesh = registry.get<MeshRenderer>(view.SelectedObject).MeshPtr;
-		const Material& surface = registry.get<MeshRenderer>(view.SelectedObject).GetSurface();
-		if (!mesh) return;
-
-		const Camera& camera = *view.ActiveCamera;
-
-		// The same faces and fragments as in the main pass (Chapter 42c)
-		surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
-
-		// Pass 1: Fill stencil buffer only. The object is already on screen, so color and depth stay untouched
-		renderer.ClearStencil();
-		renderer.EnableStencilTest();
-		renderer.SetStencilFunc(GL_ALWAYS, 1, 0xFF);
-		renderer.SetStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE);
-		renderer.SetStencilMask(0xFF);
-		renderer.SetDepthFunc(GL_LEQUAL);
-		renderer.SetColorMask(false);
-		renderer.SetDepthMask(false);
-
-		// Same shader as the main pass, so the depth values match exactly and GL_LEQUAL passes.
-		// Only the matrices and the alpha matter: the color it computes is masked out
-		if (m_PBRMaterial)
-		{
-			auto shader = m_PBRMaterial->GetShader();
-			shader->Bind();
-			shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
-			shader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
-			shader->SetMatrix4fv("u_Model", model);
-			surface.BindAlpha(*shader);
-
-			mesh->Bind();
-			renderer.Draw(mesh->GetVertexArray(), mesh->GetIndexBuffer(), *shader);
-		}
-
-		renderer.SetColorMask(true);
-		renderer.SetDepthFunc(GL_LESS);
-
-		// Pass 2: Render scaled-up outline where stencil != 1 (blended, the outline color has an alpha)
-		renderer.SetStencilFunc(GL_NOTEQUAL, 1, 0xFF);
-		renderer.SetStencilMask(0x00);
-		renderer.EnableBlending();
-		renderer.SetBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
-
-		m_OutlineShader->Bind();
-		m_OutlineShader->SetMatrix4fv("u_View", camera.GetViewMatrix());
-		m_OutlineShader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());
-		m_OutlineShader->SetVec4("u_OutlineColor", m_OutlineColor);
-		surface.BindAlpha(*m_OutlineShader);
-
-		glm::mat4 scaledModel = glm::scale(model, glm::vec3(m_OutlineScale));
-		m_OutlineShader->SetMatrix4fv("u_Model", scaledModel);
-
-		mesh->Bind();
-		renderer.Draw(mesh->GetVertexArray(), mesh->GetIndexBuffer(), *m_OutlineShader);
-
-		// Restore state
-		renderer.DisableFaceCulling();
-		renderer.DisableBlending();
-		renderer.SetDepthMask(true);
-		renderer.SetStencilMask(0xFF);
-		renderer.DisableStencilTest();
-	}
 }
```

**The line is drawn after tone mapping.** Before, it was a part of the HDR picture. The exposure changed its color, and bloom made it glow. An orange from the theme should be exactly this orange.

**The function with the stencil buffer is gone**, and its shader too:

```bash
rm VizEngine/src/resources/shaders/outline.shader
```

In the Windows Command Prompt, use `del` and backslashes. The functions for the stencil test in `Renderer` stay. They are still the right tool if you want to draw only inside of a shape, such as in a mirror.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		const auto forget = [](RenderView& view)
 		{
 			view.ForgetLastFrame();
-			view.SelectedObject = entt::null;
+			view.Selected.clear();
+			view.Pointed = entt::null;
+			view.ForgetQuestion();
 		};
 		forget(*m_WindowView);
 		for (const auto& view : m_Views)
```

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.h`:**

```diff

 	/**
 	 * Adds lines to DebugDraw: the range of a point light, the view of a camera, the direction of the sun
-	 * and the box of its shadow map, and axes for the selected entity if it has no mesh.
+	 * and the box of its shadow map, and axes for the selected entity if nothing in its branch has a mesh.
 	 * Call it once per frame, after Scene::UpdateWorldTransforms().
 	 * @param selected Can be entt::null, or gone
 	 * @param all The lights and cameras that are not selected too
```

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.cpp`:**

```diff
 			DebugDraw::Frustum(shadow.LightSpaceMatrix, color);
 	}

+	// Then it has an outline (Chapter 71)
+	static bool HasMesh(const Scene& scene, entt::entity entity)
+	{
+		const std::vector<entt::entity> children = scene.GetChildren(entity);
+		return scene.GetRegistry().all_of<MeshRenderer>(entity)
+			|| std::any_of(children.begin(), children.end(), [&](entt::entity child) { return HasMesh(scene, child); });
+	}
+
 	void DrawEntityShapes(const Scene& scene, entt::entity selected, bool all,
 		float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo)
 	{
...
 		if (renderer && suns.begin() != suns.end() && (all || *suns.begin() == selected))
 			DrawSun(*renderer);

-		// The selected entity can be gone. With a mesh, it has an outline already
+		// The selected entity can be gone. With a mesh, also in one of its children, it has an outline already
 		if (registry.valid(selected) && selected != hidden
-			&& registry.all_of<WorldTransform>(selected) && !registry.all_of<MeshRenderer>(selected))
+			&& registry.all_of<WorldTransform>(selected) && !HasMesh(scene, selected))
 		{
 			DebugDraw::Axes(registry.get<WorldTransform>(selected).Matrix);
 		}
```

The axes were a replacement for the missing outline. A lamp does not need them any more. An entity without any mesh in its branch still does.

### The programs

The Sandbox gets a slider for the width instead of the scale:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 		uiManager.Text("Outline of the selected object (F5)");
 		uiManager.Checkbox("Enable Outlines", &m_EnableOutlines);
-		uiManager.ColorEdit4("Outline Color", &m_OutlineColor.x);
-		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
+		uiManager.ColorEdit4("Outline Color", &m_Outline.Main.x);
+		uiManager.SliderFloat("Outline Width", &m_Outline.Width, 1.0f, 8.0f);
+		uiManager.SliderFloat("Outline Behind Objects", &m_Outline.HiddenOpacity, 0.0f, 1.0f);
 	}

 	// The scenes of the project as files (Chapters 59, 65)
...
 		m_SceneRenderer->SetUseIBL(m_UseIBL);
 		m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
 		m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
-		m_SceneRenderer->SetOutlineColor(m_OutlineColor);
-		m_SceneRenderer->SetOutlineScale(m_OutlineScale);
-		VizEngine::Engine::Get().GetWindowView().SelectedObject = m_SelectedObject;  // Chapter 67
+		m_SceneRenderer->GetSelection()->Look = m_Outline;
+		VizEngine::Engine::Get().GetWindowView().Selected = { m_SelectedObject };  // Chapter 71
 	}

 	// The camera of the second view, and its size (Chapter 67)
...
 	bool m_ShowSkybox = true;
 	bool m_UseIBL = true;

-	// Stencil outlines
+	// Outlines
 	bool m_EnableOutlines = true;
-	glm::vec4 m_OutlineColor = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);  // Orange
-	float m_OutlineScale = 1.05f;
+	VizEngine::OutlineLook m_Outline;  // Chapter 71

 	// Runtime state
 	float m_LongFrame = 0.0f;          // Seconds, for the panel Time (Chapter 63)
```

And one line in the editor:

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff

 	void ViewportPanel::Update(entt::entity selected)
 	{
-		m_View->SelectedObject = selected;
+		m_View->Selected = { selected };

 		// Not the time of the game, which can stand still (Chapter 63)
 		m_Camera.Update(ReadInput(), Engine::Get().GetClock().GetUnscaledDelta());
```

Build and start the editor now. Select a lamp in the tree, and it has a line around it.

---

## Step 4: What Does a Click Mean?

You click on the glass of a lamp. The picture of numbers says "Glass". But most of the time, you want the whole lamp, to move it or to copy it. Sometimes you do want the glass. There is no way to know, so we need a rule:

1. The first click selects the whole copy of the prefab.
2. Another click at the same place selects one level deeper, until it is the part itself. After that, it begins at the top again.
3. If a part is selected and you click on its neighbor, it is a part too. So you can go from window to window.

For this, we need the way from the whole copy down to the part. A copy can also be inside of another one (**Chapter 60b**), and then it is one of the levels.

The camera will need a box around everything that is selected. An object can be turned, so its own box is not along the axes of the world:

**Update `VizEngine/src/VizEngine/Core/Bounds.h`:**

```diff
 		glm::vec3 HalfSize = glm::vec3(0.0f);

 		static Bounds FromVertices(const std::vector<Vertex>& vertices);
+
+		/** A box along the axes of the world, around the one of an object (Chapter 71). */
+		Bounds GetWorldBox(const glm::mat4& world) const;
+
+		/** The smallest box around both (Chapter 71). */
+		static Bounds Join(const Bounds& a, const Bounds& b);

 		/** Moves the cube of DebugDraw::Box() onto the box of an object. */
 		glm::mat4 GetMatrix(const glm::mat4& world) const;
```

**Update `VizEngine/src/VizEngine/Core/Bounds.cpp`:**

```diff
 			min = glm::min(min, glm::vec3(vertex.Position));
 			max = glm::max(max, glm::vec3(vertex.Position));
 		}
+		return { (min + max) * 0.5f, (max - min) * 0.5f };
+	}
+
+	Bounds Bounds::GetWorldBox(const glm::mat4& world) const
+	{
+		// How far the three sides of the turned box reach along each axis of the world
+		const glm::mat3 sides(world);
+		return { glm::vec3(world * glm::vec4(Center, 1.0f)),
+			glm::abs(sides[0]) * HalfSize.x + glm::abs(sides[1]) * HalfSize.y + glm::abs(sides[2]) * HalfSize.z };
+	}
+
+	Bounds Bounds::Join(const Bounds& a, const Bounds& b)
+	{
+		const glm::vec3 min = glm::min(a.Center - a.HalfSize, b.Center - b.HalfSize);
+		const glm::vec3 max = glm::max(a.Center + a.HalfSize, b.Center + b.HalfSize);
 		return { (min + max) * 0.5f, (max - min) * 0.5f };
 	}

```

**`GetWorldBox()`**: each column of the matrix is one side of the box in the world. The part of it along the x axis can be negative, but it still makes the box wider. So we add the absolute values.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/NamedFiles.h
     src/Core/MaterialEditing.cpp
     src/Core/MaterialEditing.h
+    src/Core/Picking.cpp
+    src/Core/Picking.h
     src/Core/Recovery.cpp
     src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
```

**Create `Editor/src/Core/Picking.h`:**

```cpp
// Editor/src/Core/Picking.h
// Chapter 71: Selecting in the Viewport — what a click means for the selection.

#pragma once

#include "Selection.h"

#include <VizEngine/Core/Bounds.h>
#include <VizEngine/Core/Scene.h>
#include <VizEngine/Renderer/SelectionPass.h>

#include <optional>
#include <vector>

namespace Editor
{
	/** The keys that the user holds. */
	enum class PickMode
	{
		Replace,
		Add,     // Shift
		Toggle   // Ctrl
	};

	/** The entity closest to a pixel, so that nobody has to hit a thin object exactly. entt::null if there is none. */
	entt::entity FindNearest(const VizEngine::PickAnswer& answer, int x, int y);

	/**
	 * What a click on this entity selects. First the whole copy of a prefab. If something above the entity is
	 * selected, one level deeper, and at the end from the top again. If a neighbor is selected, the same level.
	 */
	entt::entity FindClickTarget(const VizEngine::Scene& scene, entt::entity hit, const Selection& selection);

	/** A click on nothing is entt::null. */
	void Click(VizEngine::Scene& scene, entt::entity hit, PickMode mode, bool partsAtOnce, Selection& selection);

	/** Everything that a rectangle touches. */
	void SelectAll(VizEngine::Scene& scene, const std::vector<entt::entity>& hits, PickMode mode, bool partsAtOnce, Selection& selection);

	/** The box around these entities and everything below them. An entity without a mesh counts as a box of 1 m. */
	std::optional<VizEngine::Bounds> GetWorldBox(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
}
```

**Create `Editor/src/Core/Picking.cpp`:**

```cpp
// Editor/src/Core/Picking.cpp

#include "Picking.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Mesh.h>

#include <algorithm>
#include <set>

namespace Editor
{
	using VizEngine::Bounds;
	using VizEngine::Scene;

	entt::entity FindNearest(const VizEngine::PickAnswer& answer, int x, int y)
	{
		entt::entity nearest = entt::null;
		int best = 0;
		for (size_t i = 0; i < answer.Entities.size(); i++)
		{
			if (answer.Entities[i] == entt::null) continue;
			const int dx = answer.Area.X + static_cast<int>(i) % answer.Area.Width - x;
			const int dy = answer.Area.Y + static_cast<int>(i) / answer.Area.Width - y;
			if (nearest != entt::null && dx * dx + dy * dy >= best) continue;
			nearest = answer.Entities[i];
			best = dx * dx + dy * dy;
		}
		return nearest;
	}

	// From the whole copy down to the entity. A copy can be inside of another one (Chapter 60b)
	static std::vector<entt::entity> ListLevels(const Scene& scene, entt::entity entity)
	{
		entt::entity top = entity;
		for (entt::entity next = entity; next != entt::null; next = scene.GetParent(top))
		{
			const entt::entity root = scene.GetPrefabRoot(next);
			if (root == entt::null) break;
			top = root;
		}
		std::vector<entt::entity> levels = { entity };
		while (levels.back() != top)
			levels.push_back(scene.GetParent(levels.back()));
		std::reverse(levels.begin(), levels.end());
		return levels;
	}

	entt::entity FindClickTarget(const Scene& scene, entt::entity hit, const Selection& selection)
	{
		const std::vector<entt::entity> levels = ListLevels(scene, hit);
		const entt::entity main = selection.GetMain();
		if (main == entt::null || main == hit) return levels.front();
		if (scene.IsBelow(main, hit)) return hit;
		for (entt::entity above : { main, scene.GetParent(main) })  // One level deeper, or next to it
		{
			const auto found = std::find(levels.begin(), levels.end() - 1, above);
			if (found != levels.end() - 1) return *(found + 1);
		}
		return levels.front();
	}

	void Click(Scene& scene, entt::entity hit, PickMode mode, bool partsAtOnce, Selection& selection)
	{
		if (hit == entt::null)
		{
			if (mode == PickMode::Replace) selection.Clear();
			return;
		}
		if (mode == PickMode::Toggle)
		{
			// Whatever is selected at this place goes away
			const std::vector<entt::entity> levels = ListLevels(scene, hit);
			const auto isSelected = [&](entt::entity entity) { return selection.Contains(scene.GetID(entity)); };
			if (const auto found = std::find_if(levels.rbegin(), levels.rend(), isSelected); found != levels.rend())
			{
				selection.Remove(scene.GetID(*found));
				return;
			}
		}
		const entt::entity target = partsAtOnce ? hit : FindClickTarget(scene, hit, selection);
		if (mode == PickMode::Replace) selection.Clear();
		selection.Add(scene.GetID(target));
	}

	void SelectAll(Scene& scene, const std::vector<entt::entity>& hits, PickMode mode, bool partsAtOnce, Selection& selection)
	{
		if (mode == PickMode::Replace) selection.Clear();
		std::set<entt::entity> found;
		entt::entity last = entt::null;
		for (entt::entity hit : hits)
		{
			// Most pixels have the same entity as the one before
			if (hit == last || !scene.GetRegistry().valid(hit)) continue;
			last = hit;
			found.insert(partsAtOnce ? hit : ListLevels(scene, hit).front());
		}
		for (entt::entity entity : found)
		{
			const VizEngine::UUID id = scene.GetID(entity);
			if (mode == PickMode::Toggle && selection.Contains(id)) selection.Remove(id);
			else selection.Add(id);
		}
	}

	std::optional<Bounds> GetWorldBox(const Scene& scene, const std::vector<entt::entity>& entities)
	{
		std::optional<Bounds> box;
		const entt::registry& registry = scene.GetRegistry();
		const auto add = [&](const Bounds& other) { box = box ? Bounds::Join(*box, other) : other; };
		const auto addMeshes = [&](const auto& self, entt::entity entity) -> bool
		{
			// The places of instances are only on the GPU (Chapter 35)
			const auto* object = registry.try_get<VizEngine::MeshRenderer>(entity);
			bool hasMesh = object && object->MeshPtr && !registry.all_of<VizEngine::Instances>(entity);
			if (hasMesh)
				add(object->MeshPtr->GetBounds().GetWorldBox(scene.ComputeWorldMatrix(entity)));
			for (entt::entity child : scene.GetChildren(entity))
				hasMesh |= self(self, child);
			return hasMesh;
		};
		for (entt::entity entity : entities)
		{
			if (!addMeshes(addMeshes, entity) && registry.all_of<VizEngine::Transform>(entity))
				add({ glm::vec3(scene.ComputeWorldMatrix(entity)[3]), glm::vec3(0.5f) });
		}
		return box;
	}
}
```

**`FindNearest()`** helps with thin objects. We do not ask for one pixel, but for a small square around the mouse. If there is something at the pixel itself, it wins, because its distance is 0. If not, the closest one does.

**The order in `FindClickTarget()` is important.** We look for the main entity in the levels first, and only then for its parent. In one common loop, the parent would be found before the entity itself, and a click could never go deeper.

**Shift and Ctrl with a miss do nothing.** Without a key, a click into the sky clears the selection. But if you have collected ten objects with Ctrl, one bad click should not cost you all of them.

**A rectangle takes what is visible in it.** That comes from the picture, too. What is hidden behind a house does not get selected by accident.

---

## Step 5: The Camera

**Update `Editor/src/Core/EditorCamera.h`:**

```diff

 #pragma once

+#include <VizEngine/Core/Bounds.h>
 #include <VizEngine/Core/Camera.h>
 #include <VizEngine/Core/FieldFile.h>
 #include <VizEngine/Core/Scene.h>
+
+#include <optional>

 namespace Editor
 {
...
 	struct CameraInput
 	{
 		bool Flying = false;
+		bool Orbiting = false;                  // Around the pivot (Chapter 71)
 		glm::vec3 Direction = glm::vec3(0.0f);  // To the right, up and forward, each from -1 to 1. Only while flying
 		bool Fast = false;
-		glm::vec2 Turn = glm::vec2(0.0f);       // Pixels of the mouse. Only while flying
+		glm::vec2 Turn = glm::vec2(0.0f);       // Pixels of the mouse. Only while flying or orbiting
 		glm::vec2 Shift = glm::vec2(0.0f);      // Pixels of the mouse
 		float Wheel = 0.0f;
+		bool WheelToPivot = false;              // Closer to the pivot instead of forward (Chapter 71)
+		std::optional<glm::vec3> Pivot;         // Without one, it is in the middle of the picture (Chapter 71)
 	};

 	// Chapter 67c
...
 		float Sensitivity = 1.0f;
 		bool InvertMouse = false;
 		float Smoothing = 0.1f;     // Seconds. 0: at once
+		float FocusTime = 0.2f;     // Seconds. 0: at once (Chapter 71)
 		bool SceneLens = true;      // The values below count only without it
 		float FOV = 60.0f;          // Degrees
 		float NearPlane = 0.1f;
...
 		/** Take the place, the direction and the lens of another camera. */
 		void MoveTo(const VizEngine::Camera& camera, float nearPlane, float farPlane);

+		/** Go to where the whole box is in the picture, and look at its middle from the same side as now (Chapter 71). */
+		void Focus(const VizEngine::Bounds& box, float aspectRatio);
+
 		VizEngine::Camera GetCamera(float aspectRatio) const;

 		/** In meters per second. */
 		float GetSpeed() const { return Options.Speed; }

 		/** Also after the last key is up, until it has come to rest (Chapter 67c). */
-		bool IsMoving() const { return m_Velocity != glm::vec3(0.0f); }
+		bool IsMoving() const { return m_Velocity != glm::vec3(0.0f) || m_FocusLeft > 0.0f; }

 		/** Give the options and their limits to a file (Chapter 67c). */
 		void DescribeOptions(VizEngine::FieldFile& file);
...
 		float m_FarPlane = 100.0f;

 		glm::vec3 m_Velocity = glm::vec3(0.0f);  // Meters per second (Chapter 67c)
+
+		// Chapter 71
+		void Turn(const glm::vec2& pixels, float turn);  // Radians per pixel
+		void Orbit(const CameraInput& input, float turn);
+		float m_PivotDistance = 10.0f;  // Without a selection
+		glm::vec3 m_FocusFrom = glm::vec3(0.0f);
+		glm::vec3 m_FocusTo = glm::vec3(0.0f);
+		float m_FocusLeft = 0.0f;       // Seconds
 	};
 }
```

**Update `Editor/src/Core/EditorCamera.cpp`:**

```diff

 	void EditorCamera::Update(const CameraInput& input, float deltaTime)
 	{
+		// Whoever moves the camera does not want to be moved (Chapter 71)
+		if (input.Flying || input.Orbiting || input.Wheel != 0.0f || input.Shift != glm::vec2(0.0f))
+			m_FocusLeft = 0.0f;
+		if (m_FocusLeft > 0.0f)
+		{
+			m_FocusLeft = std::max(m_FocusLeft - deltaTime, 0.0f);
+			const float t = 1.0f - m_FocusLeft / std::max(Options.FocusTime, 0.001f);
+			Place.Position = glm::mix(m_FocusFrom, m_FocusTo, t * t * (3.0f - 2.0f * t));  // Slow at both ends
+		}
+
+		const float turn = 0.003f * Options.Sensitivity;
+		if (input.Orbiting || input.WheelToPivot)
+			Orbit(input, turn);
 		if (input.Flying)
 		{
-			const float turn = 0.003f * Options.Sensitivity;
-			Place.Yaw -= input.Turn.x * turn;  // Our right side is -X, see Chapter 53
-			// Straight up, left and right would have no meaning any more
-			Place.Pitch = std::clamp(Place.Pitch - input.Turn.y * (Options.InvertMouse ? -turn : turn), -1.5f, 1.5f);
+			Turn(input.Turn, turn);

 			// In steps of some percent, so that slow and fast ones feel the same
 			Options.Speed = std::clamp(Options.Speed * std::pow(1.0f + Options.SpeedStep / 100.0f, input.Wheel), MinSpeed, MaxSpeed);
...
 			// Two keys together are not faster than one
 			wanted = way / std::max(glm::length(way), 1.0f) * Options.Speed * (input.Fast ? Options.FastFactor : 1.0f);
 		}
-		else
+		else if (!input.WheelToPivot)
 		{
 			Place.Position += forward * input.Wheel * Options.Speed * 0.2f;
 		}
...

 		// The scene follows the mouse, so the camera goes the other way
 		Place.Position += (up * input.Shift.y - right * input.Shift.x) * Options.Speed * 0.002f;
+	}
+
+	// Chapter 71
+	void EditorCamera::Orbit(const CameraInput& input, float turn)
+	{
+		const VizEngine::Camera before = GetCamera(1.0f);
+		const glm::vec3 pivot = input.Pivot.value_or(Place.Position + before.GetForward() * m_PivotDistance);
+
+		// Where the pivot is, seen from the camera. That stays the same, so it does not move in the picture
+		const glm::vec3 way = pivot - Place.Position;
+		glm::vec3 seen(glm::dot(way, before.GetRight()), glm::dot(way, before.GetUp()), glm::dot(way, before.GetForward()));
+
+		// In percent of the distance, so nobody gets past it
+		const float closer = input.WheelToPivot ? std::pow(0.85f, input.Wheel) : 1.0f;
+		seen *= closer;
+		if (!input.Pivot)
+			m_PivotDistance = std::clamp(m_PivotDistance * closer, 0.1f, 1000.0f);
+
+		if (input.Orbiting)
+			Turn(input.Turn, turn);
+		const VizEngine::Camera after = GetCamera(1.0f);
+		Place.Position = pivot - after.GetRight() * seen.x - after.GetUp() * seen.y - after.GetForward() * seen.z;
+	}
+
+	void EditorCamera::Turn(const glm::vec2& pixels, float turn)
+	{
+		Place.Yaw -= pixels.x * turn;  // Our right side is -X, see Chapter 53
+		// Straight up, left and right would have no meaning any more
+		Place.Pitch = std::clamp(Place.Pitch - pixels.y * (Options.InvertMouse ? -turn : turn), -1.5f, 1.5f);
+	}
+
+	void EditorCamera::Focus(const VizEngine::Bounds& box, float aspectRatio)
+	{
+		// The ball around the box has to fit into the smaller side of the picture
+		const VizEngine::Camera camera = GetCamera(aspectRatio);
+		const float up = std::tan(glm::radians(camera.GetFOV()) * 0.5f);
+		const float angle = std::atan(up * std::min(aspectRatio, 1.0f));
+		const float radius = std::max(glm::length(box.HalfSize), 0.05f);
+		m_PivotDistance = std::max(radius / std::sin(angle) * 1.1f, (Options.SceneLens ? m_NearPlane : Options.NearPlane) + radius);
+
+		m_FocusFrom = Place.Position;
+		m_FocusTo = box.Center - camera.GetForward() * m_PivotDistance;
+		m_Velocity = glm::vec3(0.0f);
+		m_FocusLeft = Options.FocusTime;
+		if (m_FocusLeft <= 0.0f)
+			Place.Position = m_FocusTo;
 	}

 	std::string MoveSceneCamera(VizEngine::Scene& scene, const CameraPlace& place)
...
 	{
 		Place = { camera.GetPosition(), std::clamp(camera.GetPitch(), -1.5f, 1.5f), camera.GetYaw() };
 		m_Velocity = glm::vec3(0.0f);
+		m_FocusLeft = 0.0f;  // Chapter 71
 		m_FOV = camera.GetFOV();
 		m_NearPlane = nearPlane;
 		m_FarPlane = farPlane;
...
 			.Field("Mouse Sensitivity", &CameraOptions::Sensitivity, { 0.1f, 5.0f }).Help("How far the camera turns with the mouse")
 			.Field("Invert Mouse", &CameraOptions::InvertMouse).Help("Pull the mouse towards you to look up")
 			.Field("Smoothing", &CameraOptions::Smoothing, { 0.0f, 0.5f }).Help("Seconds until the camera has almost reached its speed, or stands still. 0: at once")
+			.Field("Focus Time", &CameraOptions::FocusTime, { 0.0f, 2.0f }).Help("Seconds until the camera is at the object that you focus. 0: at once")
 			.Field("Lens of the Scene", &CameraOptions::SceneLens).Help("Take the field of view and the planes from the camera of the scene")
 			.Field("Field of View", &CameraOptions::FOV, { 10.0f, 120.0f }).Help("Degrees from top to bottom. Only without the lens of the scene")
 			.Field("Near Plane", &CameraOptions::NearPlane, { 0.01f, 1.0f }).Help("Nothing closer is visible. Only without the lens of the scene")
```

**`Focus()`** keeps the direction and changes only the place. We put a ball around the box. It has the radius *r*, and the camera sees half of the angle *a* to each side. The ball fits into the picture at the distance

$$d = \frac{r}{\sin a}$$

It is the sine and not the tangent, because the border of the picture touches the ball at its side, and does not go through its center. We add 10 percent for some space at the edges.

**The smaller side counts.** In a narrow panel, the angle to the left and right is smaller than the one up and down.

**`Orbit()`** could simply look at the pivot. But then the picture would jump at the first movement, if the lamp was not in the middle. So we remember where the pivot is, seen from the camera: how far to the right, up and forward. After turning, we go to the place from which it looks the same.

**Alt and the wheel** go by 15 percent of the distance. Near the object the steps get smaller, and you can never get past it.

---

## Step 6: The Viewport

First the colors. They belong into the theme, because an orange line is hard to see in a scene with a lot of orange:

**Update `Editor/src/Core/Theme.h`:**

```diff
 		glm::vec3 Accent{ 0.69f, 0.561f, 0.753f };       // What is selected, switched on or moved
 		glm::vec3 Warning{ 1.0f, 0.8f, 0.302f };
 		glm::vec3 Error{ 1.0f, 0.4f, 0.349f };
+		glm::vec3 Outline{ 1.0f, 0.6f, 0.0f };           // Around what is selected in the viewport (Chapter 71)
+		glm::vec3 Pointed{ 1.0f, 1.0f, 1.0f };           // Around what is below the mouse

 		bool operator==(const Theme&) const = default;
 	};
```

**Update `Editor/src/Core/Theme.cpp`:**

```diff
 			.Color("Dim Text", &Theme::DimText)
 			.Color("Accent", &Theme::Accent).Help("What is selected, switched on or moved. The shades of it are calculated")
 			.Color("Warning", &Theme::Warning)
-			.Color("Error", &Theme::Error);
+			.Color("Error", &Theme::Error)
+			.Color("Outline", &Theme::Outline).Help("Around what is selected in the viewport")
+			.Color("Pointed", &Theme::Pointed).Help("Around what is below the mouse in the viewport");
 	}

 	bool ReadTheme(const std::filesystem::path& file, Theme& theme)
```

**Update `VizEngine/src/resources/editor/themes/dark.theme.json`:**

```diff
 		"Dim Text": [0.604, 0.588, 0.631],
 		"Accent": [0.69, 0.561, 0.753],
 		"Warning": [1.0, 0.8, 0.302],
-		"Error": [1.0, 0.4, 0.349]
+		"Error": [1.0, 0.4, 0.349],
+		"Outline": [1.0, 0.6, 0.0],
+		"Pointed": [1.0, 1.0, 1.0]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/light.theme.json`:**

```diff
 		"Dim Text": [0.373, 0.353, 0.408],
 		"Accent": [0.494, 0.333, 0.588],
 		"Warning": [0.498, 0.322, 0.0],
-		"Error": [0.702, 0.149, 0.118]
+		"Error": [0.702, 0.149, 0.118],
+		"Outline": [1.0, 0.6, 0.0],
+		"Pointed": [1.0, 1.0, 1.0]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/high contrast.theme.json`:**

```diff
 		"Dim Text": [0.812, 0.812, 0.812],
 		"Accent": [0.878, 0.659, 1.0],
 		"Warning": [1.0, 0.843, 0.369],
-		"Error": [1.0, 0.541, 0.502]
+		"Error": [1.0, 0.541, 0.502],
+		"Outline": [1.0, 1.0, 0.0],
+		"Pointed": [1.0, 1.0, 1.0]
 	}
 }
```

If you have a theme of your own, its file does not have these colors. It gets the ones of the dark theme, as for every missing value.

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 #pragma once

 #include "Core/EditorCamera.h"
+#include "Core/Picking.h"
+#include "Core/Theme.h"

 #include <VizEngine/Core/Scene.h>
 #include <VizEngine/Renderer/RenderView.h>

 #include <string>
+#include <vector>
+
+struct ImVec2;

 namespace Editor
 {
...
 		bool ShowCamera = true;
 	};

+	// Chapter 71
+	struct SelectingOptions
+	{
+		bool PartsAtOnce = false;
+		bool ShowPointed = false;
+		float OutlineWidth = 2.0f;    // Pixels
+		float HiddenOpacity = 0.3f;   // Behind other objects
+		int Reach = 3;                // Pixels around the mouse
+	};
+
 	class ViewportPanel
 	{
 	public:
 		ViewportOptions Options;
+		SelectingOptions Selecting;  // Chapter 71

 		static constexpr const char* Name = "Viewport";

 		void Create();
 		void OnSceneLoaded(VizEngine::Scene& scene, const std::string& path);

-		/** Before the picture: move the camera and give it to the view. The selected entity gets the outline (Chapter 69). */
-		void Update(entt::entity selected);
+		/**
+		 * Before the picture: move the camera and give it to the view. What is selected gets the outline (Chapter 69).
+		 * @return True if a click has changed the selection (Chapter 71)
+		 */
+		bool Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme);

 		/** The panel itself. It also notes how large the next picture has to be. */
-		void Draw(bool& isOpen);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection);
+
+		// Chapter 71
+		void Focus(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
+		void ForgetEntities();  // The scene is another one now

 		// Chapter 67c
 		void DescribeOptions(VizEngine::FieldFile& file);
 		void SavePlace();  // Of the camera, in the scene that is open
 		void GoToSceneCamera(VizEngine::Scene& scene);
-		bool IsMoving() const { return m_Camera.IsMoving(); }
+		bool IsMoving() const { return m_Camera.IsMoving() || m_View->IsWaiting(); }

 		// Chapter 67e
 		const CameraPlace& GetCameraPlace() const { return m_Camera.Place; }
 		void SetScenePath(const std::string& path) { m_ScenePath = path; }  // After saving. The camera stays

 	private:
-		CameraInput ReadInput();
+		CameraInput ReadInput(const VizEngine::Scene& scene, const Selection& selection);
 		void DrawOverlay() const;

 		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
...
 		bool m_IsHovered = false;
 		bool m_IsFlying = false;
 		bool m_IsShifting = false;
+
+		// Chapter 71
+		enum class Reason { None, Click, Rectangle, List, Pointed };
+		void HandleMouse(const ImVec2& corner, const ImVec2& size);
+		void DrawList(VizEngine::Scene& scene, Selection& selection);
+		void Ask(Reason reason, const VizEngine::PickArea& area, glm::ivec2 pixel);
+		bool ApplyAnswer(VizEngine::Scene& scene, Selection& selection);
+
+		bool m_IsOrbiting = false;
+		bool m_WasOrbiting = false;  // Then letting go of the button is no click
+		Reason m_Reason = Reason::None;  // Of the question that is on its way
+		glm::ivec2 m_Pixel = glm::ivec2(0);
+		PickMode m_Mode = PickMode::Replace;
+		std::vector<entt::entity> m_List;
+		bool m_OpenList = false;
+		bool m_WasListUsed = false;
+		entt::entity m_Pointed = entt::null;
 	};
 }
```

**`struct ImVec2;`** is enough for a reference. If this header included `imgui.h`, it would come before the line `#define IMGUI_DEFINE_MATH_OPERATORS` in the source files, and the define would have no effect.

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 // Editor/src/Panels/ViewportPanel.cpp

 #include "ViewportPanel.h"
+#include "HierarchyPanel.h"

 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Input.h>
...
 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/UIManager.h>
 #include <VizEngine/OpenGL/Texture.h>
+#include <VizEngine/Renderer/SceneRenderer.h>

 #define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
 #include <imgui.h>
+#include <imgui_internal.h>  // Items without keyboard
 #include <spdlog/fmt/fmt.h>
+
+#include <algorithm>
+#include <cmath>
+#include <utility>

 namespace Editor
 {
...
 		m_Camera.MoveTo(scene.GetCamera(entity, 1.0f), lens->NearPlane, lens->FarPlane);
 	}

-	void ViewportPanel::Update(entt::entity selected)
-	{
-		m_View->Selected = { selected };
+	bool ViewportPanel::Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme)
+	{
+		// Chapter 71
+		const bool isChanged = std::exchange(m_WasListUsed, false) | ApplyAnswer(scene, selection);
+		if (isChanged)
+			selection.Update(scene);
+		m_View->Selected = selection.GetEntities(scene);
+		if (const auto main = std::find(m_View->Selected.begin(), m_View->Selected.end(), selection.GetMain()); main != m_View->Selected.end())
+			std::iter_swap(main, m_View->Selected.end() - 1);
+		m_View->Pointed = m_Pointed;
+		VizEngine::OutlineLook& look = Engine::Get().GetSceneRenderer().GetSelection()->Look;
+		look.Main = glm::vec4(theme.Outline, 1.0f);
+		look.Others = glm::vec4(0.65f * theme.Outline, 1.0f);
+		look.Pointed = glm::vec4(theme.Pointed, 0.7f);
+		look.Width = Selecting.OutlineWidth;
+		look.HiddenOpacity = Selecting.HiddenOpacity;

 		// Not the time of the game, which can stand still (Chapter 63)
-		m_Camera.Update(ReadInput(), Engine::Get().GetClock().GetUnscaledDelta());
+		m_Camera.Update(ReadInput(scene, selection), Engine::Get().GetClock().GetUnscaledDelta());

 		// Without a camera, the engine draws no picture for this view (Chapter 67)
 		if (m_IsVisible)
 			m_View->ActiveCamera = m_Camera.GetCamera(static_cast<float>(m_View->Width) / m_View->Height);
-	}
-
-	CameraInput ViewportPanel::ReadInput()
+		return isChanged;
+	}
+
+	CameraInput ViewportPanel::ReadInput(const VizEngine::Scene& scene, const Selection& selection)
 	{
 		// It begins with a press on the picture, and ends when the button is up, wherever the cursor is
-		if (m_IsHovered && !m_IsShifting && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
+		const ImGuiIO& io = ImGui::GetIO();
+		if (m_IsHovered && !m_IsShifting && !m_IsOrbiting && !io.KeyCtrl && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
 		{
 			m_IsFlying = true;
 			ImGui::SetWindowFocus(Name);  // Or a text field would get the keys too
 		}
-		if (m_IsHovered && !m_IsFlying && ImGui::IsMouseClicked(ImGuiMouseButton_Middle))
+		if (m_IsHovered && !m_IsFlying && !m_IsOrbiting && ImGui::IsMouseClicked(ImGuiMouseButton_Middle))
 			m_IsShifting = true;
+		if (m_IsHovered && !m_IsFlying && !m_IsShifting && io.KeyAlt && ImGui::IsMouseClicked(ImGuiMouseButton_Left))
+			m_IsOrbiting = true;  // Chapter 71
 		m_IsFlying = m_IsFlying && ImGui::IsMouseDown(ImGuiMouseButton_Right);
 		m_IsShifting = m_IsShifting && ImGui::IsMouseDown(ImGuiMouseButton_Middle);
-		Input::SetCursorCaptured(m_IsFlying || m_IsShifting);
+		m_IsOrbiting = m_IsOrbiting && ImGui::IsMouseDown(ImGuiMouseButton_Left);
+		Input::SetCursorCaptured(m_IsFlying || m_IsShifting || m_IsOrbiting);

 		CameraInput input;
 		input.Flying = m_IsFlying;
...
 		}
 		if (m_IsShifting)
 			input.Shift = Input::GetMouseDelta();
-		if (m_IsHovered || m_IsFlying)
-			input.Wheel = ImGui::GetIO().MouseWheel;
+		if (m_IsHovered || m_IsFlying || m_IsOrbiting)
+			input.Wheel = io.MouseWheel;
+
+		// Chapter 71
+		input.Orbiting = m_IsOrbiting;
+		if (m_IsOrbiting)
+			input.Turn = Input::GetMouseDelta();
+		input.WheelToPivot = !m_IsFlying && io.KeyAlt && input.Wheel != 0.0f;
+		if (input.Orbiting || input.WheelToPivot)
+		{
+			if (const auto box = GetWorldBox(scene, selection.GetEntities(scene)))
+				input.Pivot = box->Center;
+		}
 		return input;
 	}

-	void ViewportPanel::Draw(bool& isOpen)
+	// ----- Selecting (Chapter 71) -----
+
+	void ViewportPanel::Focus(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities)
+	{
+		if (const auto box = GetWorldBox(scene, entities); box && m_View->Height > 0)
+			m_Camera.Focus(*box, static_cast<float>(m_View->Width) / m_View->Height);
+	}
+
+	void ViewportPanel::ForgetEntities()
+	{
+		m_View->ForgetQuestion();
+		m_View->Selected.clear();
+		m_Reason = Reason::None;
+		m_List.clear();
+		m_Pointed = entt::null;
+	}
+
+	void ViewportPanel::Ask(Reason reason, const VizEngine::PickArea& area, glm::ivec2 pixel)
+	{
+		m_Reason = reason;
+		m_Pixel = pixel;
+		m_View->ForgetQuestion();  // Only the last click counts
+		m_View->Question = area;
+		const ImGuiIO& io = ImGui::GetIO();
+		m_Mode = io.KeyCtrl ? PickMode::Toggle : io.KeyShift ? PickMode::Add : PickMode::Replace;
+	}
+
+	bool ViewportPanel::ApplyAnswer(VizEngine::Scene& scene, Selection& selection)
+	{
+		const auto answer = m_View->TakeAnswer();
+		if (!answer) return false;
+
+		const Reason reason = std::exchange(m_Reason, Reason::None);
+		entt::entity hit = reason == Reason::Rectangle || reason == Reason::List ? entt::null : FindNearest(*answer, m_Pixel.x, m_Pixel.y);
+		if (!scene.GetRegistry().valid(hit))
+			hit = entt::null;
+		switch (reason)
+		{
+			case Reason::Click:
+				Click(scene, hit, m_Mode, Selecting.PartsAtOnce, selection);
+				return true;
+			case Reason::Rectangle:
+				SelectAll(scene, answer->Entities, m_Mode, Selecting.PartsAtOnce, selection);
+				return true;
+			case Reason::List:
+				m_List = answer->Entities;
+				m_OpenList = !m_List.empty();
+				return false;
+			case Reason::Pointed:
+				m_Pointed = hit == entt::null || Selecting.PartsAtOnce ? hit : FindClickTarget(scene, hit, selection);
+				return false;
+			case Reason::None:
+				return false;
+		}
+		return false;
+	}
+
+	void ViewportPanel::HandleMouse(const ImVec2& corner, const ImVec2& size)
+	{
+		// ImGui counts from the top, OpenGL from the bottom. And the picture can have fewer pixels than the panel
+		const auto toPixel = [&](ImVec2 point)
+		{
+			return glm::ivec2(std::floor((point.x - corner.x) / size.x * m_View->Width),
+				std::floor((1.0f - (point.y - corner.y) / size.y) * m_View->Height));
+		};
+		const auto around = [&](glm::ivec2 pixel)
+		{
+			const int reach = Selecting.Reach;
+			return VizEngine::PickArea{ pixel.x - reach, pixel.y - reach, 2 * reach + 1, 2 * reach + 1 };
+		};
+		const ImGuiIO& io = ImGui::GetIO();
+		const glm::ivec2 pixel = toPixel(io.MousePos);
+
+		// A button keeps the mouse until it is let go, also outside of the panel. The keyboard does not reach it
+		ImGui::SetCursorScreenPos(corner);
+		ImGui::PushItemFlag(ImGuiItemFlags_NoNav, true);
+		ImGui::InvisibleButton("Picture", size);
+		ImGui::PopItemFlag();
+		m_IsHovered = ImGui::IsItemHovered();
+
+		const ImVec2 start = io.MouseClickedPos[ImGuiMouseButton_Left];
+		const bool isRectangle = !m_IsOrbiting && ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f);
+		if (ImGui::IsItemActive() && isRectangle)
+		{
+			const ImVec2 end = ImClamp(io.MousePos, corner, corner + size);
+			ImDrawList* list = ImGui::GetWindowDrawList();
+			list->AddRectFilled(ImMin(start, end), ImMax(start, end), ImGui::GetColorU32(ImGuiCol_TextSelectedBg, 0.4f));
+			list->AddRect(ImMin(start, end), ImMax(start, end), ImGui::GetColorU32(ImGuiCol_CheckMark));
+		}
+		if (ImGui::IsItemActivated())
+			m_WasOrbiting = m_IsOrbiting || io.KeyAlt;
+		if (ImGui::IsItemDeactivated() && !m_WasOrbiting)
+		{
+			if (ImGui::IsMouseDragPastThreshold(ImGuiMouseButton_Left, 4.0f))
+			{
+				const glm::ivec2 a = toPixel(start), b = toPixel(io.MousePos);
+				const glm::ivec2 from = glm::min(a, b), to = glm::max(a, b);
+				Ask(Reason::Rectangle, { from.x, from.y, to.x - from.x + 1, to.y - from.y + 1 }, pixel);
+			}
+			else
+				Ask(Reason::Click, around(pixel), pixel);
+		}
+		else if (m_IsHovered && io.KeyCtrl && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
+			Ask(Reason::List, { pixel.x, pixel.y, 1, 1, true }, pixel);
+
+		// While the mouse moves, and nobody waits for something else
+		const bool isPointing = Selecting.ShowPointed && m_IsHovered && !ImGui::IsAnyMouseDown() && !Input::IsCursorCaptured();
+		if (!isPointing)
+			m_Pointed = entt::null;
+		else if (!m_View->IsWaiting() && (io.MouseDelta.x != 0.0f || io.MouseDelta.y != 0.0f || pixel != m_Pixel))
+			Ask(Reason::Pointed, around(pixel), pixel);
+	}
+
+	void ViewportPanel::DrawList(VizEngine::Scene& scene, Selection& selection)
+	{
+		if (std::exchange(m_OpenList, false))
+			ImGui::OpenPopup("Objects");
+		if (!ImGui::BeginPopup("Objects")) return;
+		m_Pointed = entt::null;
+		ImGui::TextDisabled("From front to back");
+		for (entt::entity entity : m_List)
+		{
+			if (!scene.GetRegistry().valid(entity)) continue;
+			const entt::entity copy = FindClickTarget(scene, entity, {});
+			ImGui::PushID(static_cast<int>(entt::to_integral(entity)));
+			std::string name = fmt::format("{}  {}", GetIcon(GetKind(scene, entity)), GetName(scene, entity));
+			if (ImGui::MenuItem(name.c_str(), copy != entity ? GetName(scene, copy).c_str() : nullptr, selection.Contains(scene.GetID(entity))))
+			{
+				if (!ImGui::GetIO().KeyShift)
+					selection.Clear();
+				selection.Add(scene.GetID(entity));
+				m_WasListUsed = true;
+			}
+			if (ImGui::IsItemHovered())
+				m_Pointed = entity;  // So that everybody sees what the name means
+			ImGui::PopID();
+		}
+		ImGui::EndPopup();
+	}
+
+	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection)
 	{
 		m_IsVisible = m_IsHovered = false;
 		if (!isOpen) return;
...
 			// It was made for the size of the last frame, and there is none in the first one
 			if (m_IsVisible && m_View->Picture)
 			{
+				const ImVec2 corner = ImGui::GetCursorScreenPos();
 				Engine::Get().GetUIManager().Image(
 					reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), size.x, size.y);
-				m_IsHovered = ImGui::IsItemHovered();
+				HandleMouse(corner, size);  // Chapter 71
 			}
 			DrawOverlay();
+			ImGui::PopStyleVar();  // Not for the popup
+			DrawList(scene, selection);
+			ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0.0f, 0.0f));
 		}
 		ImGui::End();
 		ImGui::PopStyleVar();
...
 			.Field("Overlay: GPU Time", &ViewportOptions::ShowGPUTime).Help("Of the picture of the scene, without the panels")
 			.Field("Overlay: Size", &ViewportOptions::ShowSize).Help("Pixels of the picture")
 			.Field("Overlay: Camera", &ViewportOptions::ShowCamera).Help("Its place in the scene");
+		file.AddGroup("Selecting", Selecting)
+			.Field("Parts at Once", &SelectingOptions::PartsAtOnce).Help("A click selects the part of a prefab copy. Otherwise the whole copy first, and the part with the next click")
+			.Field("Highlight below the Mouse", &SelectingOptions::ShowPointed).Help("Show what a click would select")
+			.Field("Outline Width", &SelectingOptions::OutlineWidth, { 1.0f, 8.0f }).Help("Pixels")
+			.Field("Outline behind Objects", &SelectingOptions::HiddenOpacity, { 0.0f, 1.0f }).Help("How strong the outline is where something hides the object. 0: not visible")
+			.Field("Reach", &SelectingOptions::Reach, { 0.0f, 20.0f }).Help("Pixels. A click finds thin objects at this distance too");
 	}
 }
```

**`m_Reason` says what the question was for.** The renderer knows only pixels. The keys are stored at the moment of the click too, because you may have let go of Ctrl when the answer comes.

**An invisible button lies over the picture.** `Image()` is only drawn and does not react. A button is active from the press until you let go, also if the mouse leaves the panel. That is what a rectangle needs. And while it is active, the history waits (**Chapter 70e**).

**A drag begins after 4 pixels.** A hand moves a little during a click, and that should not be a rectangle.

**`toPixel()`** turns the y axis around, and takes the resolution into account. With 50 percent, the picture has only half as many pixels as the panel in each direction.

**The highlight never replaces a click.** It asks only if no other question is on its way. It is off at first, because it draws all numbers again in each frame in which the mouse moves.

**`IsMoving()`** keeps the editor awake. When nobody does anything, it draws only a few pictures per second (**Chapter 67c**), and the answer to a click would come late.

**Update `Editor/src/EditorApp.h`:**

```diff
 		IdleTimer m_Idle;
 		bool m_HasFocus = true;  // The window gets the keys
 		bool m_WasWidgetActive = false;
+		bool m_HasPicked = false;  // In the viewport, in this frame (Chapter 71)

 		// Chapter 67d
 		void BetweenFrames();
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
 		addSwitch("View", "Lights and Cameras", "Ctrl+L", m_Viewport.Options.ShowShapes);
 		addSwitch("View", "Overlay", "", m_Viewport.Options.ShowOverlay);
+		m_Commands.push_back({ "View", "Focus the Selection", "F", [this]
+		{
+			const VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
+			m_Viewport.Focus(scene, m_Selection.GetEntities(scene));
+		}, {}, [this] { return m_Selection.GetCount() > 0; } });  // Chapter 71
 		m_Commands.push_back({ "View", "Go to the Camera of the Scene", "", [this]
 		{
 			m_Viewport.GoToSceneCamera(Engine::Get().GetSceneRuntime().GetScene());
...
 	{
 		if (!m_IsSameScene && !m_SceneFiles.GetHistory().IsRestoring())  // Chapter 70e
 			m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
+		m_Viewport.ForgetEntities();  // Chapter 71
 		m_SceneFiles.OnSceneLoaded();
 		m_Selection.Update(scene);  // The entities are new, also if it is the same scene (Chapter 69)
 		m_Inspector.OnSceneLoaded();
...
 	{
 		m_IsSameScene = false;
 		m_Selection.Update(Engine::Get().GetSceneRuntime().GetScene());
-		m_Viewport.Update(m_Selection.GetMain());
+		// Chapter 71
+		VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
+		m_HasPicked = m_Viewport.Update(scene, m_Selection, m_Appearance.GetTheme());
+		if (m_HasPicked && m_Selection.GetMain() != entt::null)
+			m_Hierarchy.ShowMain(scene, m_Selection);
 	}

 	void EditorApp::OnEvent(VizEngine::Event& event)
...
 		PlacePanels();
 		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
 		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
-		m_Viewport.Draw(m_Open.Viewport);
+		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection);
 		m_Console.Draw(m_Open.Console, m_Appearance);
 		m_History.Draw(m_Open.History, m_SceneFiles);

...
 	void EditorApp::DrawSceneFiles(bool isWidgetActive)
 	{
 		// Only what can change a scene. Moving the mouse is no reason to look at all entities
-		bool hasInput = false;
+		// The answer to a click in the viewport comes later than the click (Chapter 71)
+		bool hasInput = m_HasPicked;
 		for (const ImGuiInputEvent& event : ImGui::GetCurrentContext()->InputEventsTrail)
 			hasInput |= event.Type == ImGuiInputEventType_MouseButton || event.Type == ImGuiInputEventType_Key;

```

**`ForgetEntities()`** runs when a scene is loaded. A question from the last scene would get an answer with numbers that mean something else now.

**`m_HasPicked` is for the history.** It remembers the selection before each step, and looks at the scene when a button is let go. But our answer comes after that. If you click on a duck and press Delete at once, Ctrl+Z would bring back the duck, but not the selection. So the history looks again when the answer is there.

---

## Step 7: Tests

The picture of numbers needs a GPU. But the rules for the clicks and the way of the camera do not, because they are in `EditorCore`:

**Update `Tests/CMakeLists.txt`:**

```diff
     src/MaterialEditingTests.cpp
     src/ListFieldTests.cpp
     src/HistoryTests.cpp
+    src/PickingTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/PickingTests.cpp`:**

```cpp
// Tests/src/PickingTests.cpp
// Chapter 71: Selecting in the Viewport — what a click selects, and where the camera goes.

#include <doctest.h>

#include <Core/EditorCamera.h>
#include <Core/Picking.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>

#include <filesystem>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

// House is a copy with Door, and Door has Handle. In the house stands Lamp, a copy inside of the copy, with Bulb.
// Tree and its Leaf are no copy
struct PickingFixture
{
	Scene TestScene;
	Selection Selected;
	entt::entity House, Door, Handle, Window, Lamp, Bulb, Tree, Leaf;
	fs::path Folder = fs::temp_directory_path() / "VizPsychePickingTests";

	PickingFixture()
	{
		fs::remove_all(Folder);
		House = Add("House", entt::null);
		Door = Add("Door", House);
		Handle = Add("Handle", Door);
		Window = Add("Window", House);
		Lamp = Add("Lamp", House);
		Bulb = Add("Bulb", Lamp);
		Tree = Add("Tree", entt::null);
		Leaf = Add("Leaf", Tree);
		REQUIRE(SaveAsPrefab(TestScene, Lamp, Paths::ToUtf8(Folder / "lamp.prefab")));
		REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
	}
	~PickingFixture()
	{
		TestScene.Clear();
		Assets::Clear();
		fs::remove_all(Folder);
	}

	entt::entity Add(const char* name, entt::entity parent)
	{
		const entt::entity entity = TestScene.Create(name);
		TestScene.GetRegistry().emplace<Transform>(entity);
		TestScene.SetParent(entity, parent, false);
		return entity;
	}

	// The main entity after a click
	entt::entity ClickOn(entt::entity hit, PickMode mode = PickMode::Replace, bool partsAtOnce = false)
	{
		Click(TestScene, hit, mode, partsAtOnce, Selected);
		Selected.Update(TestScene);
		return Selected.GetMain();
	}
};

TEST_CASE_FIXTURE(PickingFixture, "Clicks on the same place go from the whole copy to the part")
{
	CHECK(ClickOn(Handle) == House);
	CHECK(ClickOn(Handle) == Door);
	CHECK(ClickOn(Handle) == Handle);
	CHECK(ClickOn(Handle) == House);  // From the top again
	CHECK(Selected.GetCount() == 1);

	// A copy inside of a copy is one of the levels
	CHECK(ClickOn(Bulb) == Lamp);
	CHECK(ClickOn(Bulb) == Bulb);

	// Without a copy, there are no levels
	CHECK(ClickOn(Leaf) == Leaf);
	CHECK(ClickOn(Leaf) == Leaf);
	CHECK(ClickOn(Handle, PickMode::Replace, true) == Handle);
	CHECK(ClickOn(entt::null) == entt::entity(entt::null));
}

TEST_CASE_FIXTURE(PickingFixture, "A click on a neighbor stays at the level")
{
	ClickOn(Handle);
	REQUIRE(ClickOn(Handle) == Door);
	CHECK(ClickOn(Window) == Window);
	CHECK(ClickOn(Bulb) == Lamp);
	CHECK(ClickOn(Leaf) == Leaf);
	CHECK(ClickOn(Window) == House);

	// The door itself, while something below it is selected
	ClickOn(Handle);
	REQUIRE(ClickOn(Handle) == Handle);
	CHECK(ClickOn(Door) == Door);
}

TEST_CASE_FIXTURE(PickingFixture, "Shift adds, and Ctrl adds or removes")
{
	ClickOn(Leaf);
	CHECK(ClickOn(Handle, PickMode::Add) == House);
	CHECK(Selected.GetCount() == 2);
	ClickOn(entt::null, PickMode::Add);  // A miss does not cost the selection
	ClickOn(entt::null, PickMode::Toggle);
	CHECK(Selected.GetCount() == 2);

	CHECK(ClickOn(Bulb, PickMode::Toggle) == Leaf);  // The house was selected there
	CHECK(ClickOn(Bulb, PickMode::Toggle) == House);
	CHECK(ClickOn(Leaf, PickMode::Toggle) == House);
	CHECK(Selected.GetCount() == 1);
}

TEST_CASE_FIXTURE(PickingFixture, "A rectangle selects whole copies")
{
	const std::vector<entt::entity> hits = { entt::null, Handle, Handle, Bulb, entt::null, Leaf };
	SelectAll(TestScene, hits, PickMode::Replace, false, Selected);
	CHECK(Selected.GetCount() == 2);
	CHECK(Selected.Contains(TestScene.GetID(House)));
	SelectAll(TestScene, { Leaf, Window }, PickMode::Toggle, true, Selected);
	CHECK(Selected.GetCount() == 2);
	CHECK(Selected.Contains(TestScene.GetID(Window)));
	CHECK_FALSE(Selected.Contains(TestScene.GetID(Leaf)));
	SelectAll(TestScene, { entt::null }, PickMode::Replace, false, Selected);
	CHECK(Selected.GetCount() == 0);
}

TEST_CASE("A click takes the closest entity around the mouse")
{
	const entt::entity none = entt::null, a = entt::entity(0), b = entt::entity(1);
	PickAnswer answer{ { 10, 20, 3, 3 }, { b, none, none, none, none, a, none, none, none } };
	CHECK(FindNearest(answer, 11, 21) == a);  // One pixel away, b is on the corner
	CHECK(FindNearest(answer, 10, 20) == b);
	answer.Entities.assign(9, none);
	CHECK(FindNearest(answer, 11, 21) == none);
}

TEST_CASE("A box in the world is around a turned object, and around two")
{
	const Bounds box{ glm::vec3(0.0f), glm::vec3(1.0f, 2.0f, 3.0f) };
	const Bounds turned = box.GetWorldBox(Transform(glm::vec3(5.0f, 0.0f, 0.0f), glm::vec3(0.0f, glm::radians(90.0f), 0.0f)).GetModelMatrix());
	CHECK(glm::distance(turned.Center, glm::vec3(5.0f, 0.0f, 0.0f)) < 0.001f);
	CHECK(glm::distance(turned.HalfSize, glm::vec3(3.0f, 2.0f, 1.0f)) < 0.001f);

	const Bounds both = Bounds::Join(box, turned);
	CHECK(glm::distance(both.Center, glm::vec3(3.5f, 0.0f, 0.0f)) < 0.001f);
	CHECK(glm::distance(both.HalfSize, glm::vec3(4.5f, 2.0f, 3.0f)) < 0.001f);
}

// Where a point is in the picture, from -1 to 1
static glm::vec3 Project(const EditorCamera& camera, const glm::vec3& point, float aspectRatio)
{
	const glm::vec4 clip = camera.GetCamera(aspectRatio).GetViewProjectionMatrix() * glm::vec4(point, 1.0f);
	return glm::vec3(clip) / clip.w;
}

TEST_CASE("Focus shows the whole box, in any picture")
{
	const Bounds box{ glm::vec3(20.0f, 3.0f, -8.0f), glm::vec3(2.0f, 5.0f, 1.0f) };
	for (const float aspectRatio : { 0.4f, 1.0f, 2.5f })
	{
		EditorCamera camera;
		camera.Options.FocusTime = 0.2f;
		const CameraPlace start = camera.Place;
		camera.Focus(box, aspectRatio);
		CHECK(camera.IsMoving());
		CHECK(camera.Place.Position == start.Position);
		for (int i = 0; i < 10; i++)
			camera.Update({}, 0.03f);
		CHECK_FALSE(camera.IsMoving());
		CHECK(camera.Place.Yaw == start.Yaw);

		const glm::vec3 middle = Project(camera, box.Center, aspectRatio);
		CHECK(glm::length(glm::vec2(middle)) < 0.001f);
		for (int corner = 0; corner < 8; corner++)
		{
			const glm::vec3 side(corner & 1 ? 1.0f : -1.0f, corner & 2 ? 1.0f : -1.0f, corner & 4 ? 1.0f : -1.0f);
			const glm::vec3 seen = Project(camera, box.Center + side * box.HalfSize, aspectRatio);
			CHECK(std::max(std::abs(seen.x), std::abs(seen.y)) < 1.0f);
			CHECK(std::abs(seen.z) < 1.0f);
		}
	}
}

TEST_CASE("Turning around a point keeps its place in the picture and its distance")
{
	EditorCamera camera;
	const glm::vec3 pivot(1.0f, 2.0f, 0.5f);
	const glm::vec3 seen = Project(camera, pivot, 1.5f);
	const float distance = glm::distance(camera.Place.Position, pivot);

	CameraInput input;
	input.Orbiting = true;
	input.Pivot = pivot;
	input.Turn = { 200.0f, -60.0f };
	const glm::vec3 before = camera.Place.Position;
	camera.Update(input, 0.01f);
	CHECK(glm::distance(before, camera.Place.Position) > 1.0f);
	CHECK(glm::distance(Project(camera, pivot, 1.5f), seen) < 0.001f);
	CHECK(glm::distance(camera.Place.Position, pivot) == doctest::Approx(distance));

	// The wheel never gets past the point
	input = {};
	input.Pivot = pivot;
	input.Wheel = 1.0f;
	input.WheelToPivot = true;
	camera.Update(input, 0.01f);
	CHECK(glm::distance(camera.Place.Position, pivot) == doctest::Approx(0.85f * distance));
	input.Wheel = 30.0f;
	camera.Update(input, 0.01f);
	CHECK(glm::distance(Project(camera, pivot, 1.5f).x, seen.x) < 0.01f);
}

TEST_CASE("Moving the camera ends the focus")
{
	EditorCamera camera;
	camera.Focus({ glm::vec3(50.0f), glm::vec3(1.0f) }, 1.0f);
	camera.Update({}, 0.05f);
	CameraInput input;
	input.Shift = { 1.0f, 0.0f };
	camera.Update(input, 0.01f);
	CHECK_FALSE(camera.IsMoving());
}
```

**The tests of the camera** do not compare positions. They look at the picture: is each corner of the box in it? Is the pivot still at the same place? That is what the user wants, and it stays right if we change the calculation.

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

Open `street.scene`. The lines of the lights are easy to confuse with an outline, so switch them off with Ctrl+L.

1. **Click on the door** of the first house on the left. The whole house has a line, and the tree shows its name. Click on the same place again. Now only the door is selected:

   ![Only the door of the house on the left has an orange line. The walls and windows around it have none](../images/71-part.png)

2. **Click into the sky.** Nothing is selected any more. Hold Ctrl and click on several objects, and on one of them again.
3. **Drag a rectangle:**

   ![A transparent rectangle in the viewport, dragged over the lamps and the houses on the right](../images/71-rectangle.png)

   When you let go, everything that is visible in it is selected. The main entity has a brighter line than the others:

   ![Several houses, lamps and the pavement each have an orange line of their own. The one of the duck is the brightest](../images/71-several.png)

4. **Hold Ctrl, and press the right button** on the same door. The list shows everything at this pixel, from front to back. Move the mouse over the names, and look at the white line:

   ![A small list in the viewport with the title From front to back: a door of Right House 2, the body of the same house, and the body of Right House 3 behind it. The mouse is on the door, and the door has a white line in the picture](../images/71-list.png)

5. **An object behind another one.** Open `sandbox.scene`, and select the pyramid in the tree. Its line is weaker where the sphere and the duck hide it:

   ![A pyramid behind a golden sphere. The orange line is strong at the visible part, and weak where it goes over the sphere and the duck](../images/71-hidden.png)

6. **Press F.** The camera goes to what is selected. Then hold Alt and drag with the left button. The object stays at its place in the picture, and the street turns around it. Alt with the wheel gets closer.
7. **Open the preferences**, and look at the group **Selecting**. Switch on **Highlight below the Mouse**, and move the mouse over the houses. Then set **Outline behind Objects** to 0, and select the pyramid again.
8. **Click on a lamp and press Delete.** Ctrl+Z brings it back, and it is selected again.
9. **Start the Sandbox.** The line around the selected object works in all three render paths.

---

## What Does It Cost?

Measured with a Release build on a Ryzen 9 7950X3D and an RTX 5080, with a picture of 838 x 631 pixels. The time of CPU and GPU together:

| | Street, 292 visible objects | Ten streets, 2920 visible objects |
|---|---|---|
| Click | 0.5 ms | 4.2 ms |
| Rectangle over the whole picture | 0.7 ms | 4.0 ms |
| List of all objects at a pixel | 0.5 ms | 3.8 ms |

Nearly all of it is the time of the CPU for the draw calls. The number of pixels hardly matters. In a frame without a question, there is no cost.

The outline is drawn in every frame in which something is selected. In the Sandbox with 1280 x 720 pixels, the GPU needs 0.04 ms for it.

---

## Limits of the Method

- **Lights and cameras have no triangles**, so there is nothing to click on. You still select them in the tree.
- **Glass is hit like a wall.** To select what is behind a window, use the list.
- **All instances are one entity** (**Chapter 35**), so a click selects all of them. F does not know where they are, because their places are only on the GPU.
- **A rectangle takes everything that it touches**, also the road and the pavement.
- **The search for the edge reads (2 * width + 1)² pixels.** With a width of 2 these are 25, and with 8 they are 289.
- **With a lower resolution**, the line is as coarse as the picture, because it is drawn before the picture is made larger.
- **A line inside of a branch does not exist.** If you select a house, its windows have no lines, because all parts have the same mark.
- **The list ends after 1024 fragments** at one pixel.
- **Not tried:** Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The texture of numbers is always 0 in the shader | It has a linear filter. There is nothing between two entities, so OpenGL calls the texture incomplete | `GL_NEAREST` |
| Reading the texture gives nonsense | The shader has a `sampler2D` | `usampler2D`, and a `uint` as the result |
| A click selects the object above or below | y counts from the bottom in OpenGL, and from the top in ImGui | `toPixel()` |
| The line flickers between strong and weak | Two shaders calculate the position in different ways, or the depth has another format | `invariant gl_Position`, the same format |
| Several selected objects have one line around all of them | They have the same mark | `MakeMark()` with an index |
| Instanced cubes cannot be clicked | They have no `WorldTransform`, and the pass leaves out entities without one | Ask for it only after the case of the instances |
| A click never gets deeper than one level | The parent of the main entity is found before the entity itself | Two passes over the levels |
| Undo brings the object back, but not the selection | The history has looked before the answer was there | `m_HasPicked` |
| The program stutters while the mouse moves | The pixels are read in the frame in which they were drawn | `TakeAnswer()` one frame later |

---

## Milestone

**Chapter 71 Complete — Selecting in the Viewport**

At this point, your engine has:

**A picture of numbers**, which knows what is at each pixel, and also what is behind it.

**Clicks, rectangles and a list** in the viewport, with rules for the parts of a prefab.

**An outline** with the same width everywhere, around whole branches and several entities, also through walls.

**A camera** that finds the selection and turns around it.

---

## Exercises

1. **Only what is completely inside.** In many programs, a rectangle selects only objects that are not cut by its border. Ask for a rectangle that is one pixel larger on each side, and leave out everything that is on the border. *Check:* drag a rectangle over the whole street. The road is not selected any more. Then add a test for a small answer that you write by hand.
2. **A filled selection.** Give the pixels inside of the shape a weak color, 15 percent for example. `own` is not 0 there. *Check:* select a house. All of it has a light orange tone, and the line is still sharp.
3. **Select the same kind.** Write a command that selects all copies of the prefab that the main entity comes from. *Check:* select one lamp in the street and run the command. All ten lamps have a line, and Ctrl+Z has nothing to undo.

---

## What's Next

You can click on everything that has triangles. But a light has none, and a camera neither. And it is hard to say how large something is, because there is nothing to compare it with.

**Chapter 71b: Viewport Helpers** gives lights and cameras an icon that you can click, and puts a grid on the ground.

> **Next:** [Chapter 71b: Viewport Helpers](71b_ViewportHelpers.md)

> **Previous:** [Chapter 70e: Undo System](70e_UndoSystem.md)

> **Index:** [Table of Contents](INDEX.md)
