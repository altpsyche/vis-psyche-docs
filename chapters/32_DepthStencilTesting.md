\newpage

# Chapter 32: Depth & Stencil Testing

Control which fragments survive the pipeline with depth testing, stencil masking, and face culling -- then use them to render object outlines.

---

## Introduction

Every frame, your GPU rasterizes thousands of fragments. But not all of them should end up on screen. Two objects might overlap. A back face might be invisible. You might want to highlight a selected object with a glowing outline. The mechanisms that decide which fragments survive are **depth testing**, **stencil testing**, and **face culling**.

Until now, we have relied on OpenGL's default depth function (`GL_LESS`). `glEnable(GL_DEPTH_TEST)` in `Engine::Init` turns the test on. That works for basic scenes, but advanced rendering demands finer control:

- **Skyboxes** need `GL_LEQUAL` so the box at depth 1.0 passes the test (Chapter 31).
- **Transparent objects** must disable depth *writing* while keeping depth *testing* (Chapter 33).
- **Object outlines** require the stencil buffer to mask where a selected object was drawn.
- **Double-sided geometry** (foliage, cloth) needs face culling disabled selectively.

In this chapter, you will add depth function control, stencil buffer operations, and face culling to the `Renderer` class. Then you will use the depth and stencil methods to implement **stencil-based object outlines** -- a technique used in almost every 3D editor and many games for selection highlighting.

### What You Will Learn

| Concept | Why It Matters |
|---------|----------------|
| **Depth functions** | Control which fragments pass based on their Z value |
| **Depth mask** | Selectively disable depth writes (transparency, decals) |
| **Stencil buffer** | Per-pixel integer mask for advanced fragment tests |
| **Stencil function & operations** | Define how the stencil test passes and what happens to the buffer |
| **Face culling** | Skip invisible back-facing triangles for performance |
| **Stencil outlines** | Practical technique that combines depth and stencil state |

---

## Theory

### The Depth Buffer

The depth buffer (also called the Z-buffer) stores a depth value between 0.0 (near) and 1.0 (far) for every pixel on screen. When a fragment is rasterized, OpenGL compares its depth against the value already in the buffer. The **depth function** determines whether the fragment passes or is discarded.

```
Fragment depth: 0.45
Depth buffer:   0.60
Depth func:     GL_LESS   →  0.45 < 0.60  →  PASS (fragment is closer)
```

#### Depth Test Functions

| Function | Passes When | Typical Use |
|----------|-------------|-------------|
| `GL_LESS` | fragment < buffer | **Default.** Standard 3D rendering |
| `GL_LEQUAL` | fragment <= buffer | Skyboxes (depth = 1.0 must pass) |
| `GL_GREATER` | fragment > buffer | Reverse-Z depth buffers |
| `GL_GEQUAL` | fragment >= buffer | Reverse-Z with equal pass |
| `GL_EQUAL` | fragment == buffer | Multi-pass rendering on exact same geometry |
| `GL_NOTEQUAL` | fragment != buffer | Rarely used |
| `GL_ALWAYS` | always | Disable depth test without disabling the buffer |
| `GL_NEVER` | never | Debug: discard all fragments |

#### Depth Mask

The depth mask controls whether passing fragments actually *write* their depth to the buffer:

```cpp
glDepthMask(GL_TRUE);   // Depth writes ON (default)
glDepthMask(GL_FALSE);  // Depth writes OFF — test still runs, but buffer is read-only
```

This is critical for transparent objects: you want them to be occluded by opaque geometry (depth test ON), but you do not want them to occlude each other (depth write OFF).

### The Stencil Buffer

The stencil buffer is an 8-bit integer buffer (per pixel) that sits alongside the color and depth buffers. It acts as a **programmable mask** -- you can write values into it, then test against those values to accept or reject fragments.

```
Stencil Buffer (8-bit per pixel):
┌───┬───┬───┬───┬───┐
│ 0 │ 0 │ 1 │ 1 │ 0 │  ← Row of pixels
└───┴───┴───┴───┴───┘
          ↑   ↑
      Stencil = 1 where the selected object was drawn
```

The stencil test is configured with three OpenGL calls:

#### `glStencilFunc(func, ref, mask)`

Defines the **test condition**. A fragment passes the stencil test when:

```
(ref & mask) func (stencil & mask)
```

| Parameter | Meaning |
|-----------|---------|
| `func` | Comparison function (`GL_ALWAYS`, `GL_EQUAL`, `GL_NOTEQUAL`, etc.) |
| `ref` | Reference value to compare against |
| `mask` | Bitmask applied to both ref and stencil value before comparison |

#### `glStencilOp(sfail, dpfail, dppass)`

Defines what **happens to the stencil buffer** based on test results:

| Parameter | When It Fires |
|-----------|---------------|
| `sfail` | Stencil test **fails** |
| `dpfail` | Stencil test passes but depth test **fails** |
| `dppass` | Both stencil and depth tests **pass** |

Each parameter takes one of these operations:

| Operation | Effect |
|-----------|--------|
| `GL_KEEP` | Keep the current stencil value (do nothing) |
| `GL_ZERO` | Set the stencil value to 0 |
| `GL_REPLACE` | Set the stencil value to `ref` (from `glStencilFunc`) |
| `GL_INCR` | Increment (clamp at max 255) |
| `GL_INCR_WRAP` | Increment (wrap to 0 at overflow) |
| `GL_DECR` | Decrement (clamp at 0) |
| `GL_DECR_WRAP` | Decrement (wrap to 255 at underflow) |
| `GL_INVERT` | Bitwise invert the current value |

#### `glStencilMask(mask)`

Controls which bits of the stencil buffer are **writable**:

```cpp
glStencilMask(0xFF);  // All bits writable (default)
glStencilMask(0x00);  // No bits writable — stencil buffer is read-only
```

> [!NOTE]
> The stencil mask set via `glStencilMask()` is separate from the `mask` parameter in `glStencilFunc()`. The function mask filters the *comparison*; the write mask filters *writes* to the buffer.

### Face Culling

Every triangle has a **winding order** -- the order in which its vertices appear on screen. By convention, counter-clockwise (CCW) winding means the triangle is front-facing. OpenGL can skip back-facing triangles entirely. In a closed mesh that is about half of all triangles, and none of them would be visible anyway.

```
Front face (CCW):        Back face (CW):
    v0                       v0
   / \                      / \
  /   \                    /   \
 v1───v2                  v2───v1
  → visible                → culled
```

| Function | Effect |
|----------|--------|
| `glEnable(GL_CULL_FACE)` | Enable face culling |
| `glDisable(GL_CULL_FACE)` | Disable face culling |
| `glCullFace(GL_BACK)` | Cull back faces (**default**) |
| `glCullFace(GL_FRONT)` | Cull front faces (shadow mapping trick) |
| `glCullFace(GL_FRONT_AND_BACK)` | Cull everything (debug) |

> [!TIP]
> Disable face culling for thin geometry like leaves, cloth, or decals that are visible from both sides. Enable it for solid meshes (cubes, characters, buildings) to improve performance.

> [!NOTE]
> Culling is off by default, and nothing in this chapter turns it on. It only works if every mesh has the correct winding. All our own meshes are counter-clockwise when seen from outside, but a loaded model may not be. Chapter 33 uses culling for transparent objects, where drawing the back faces gives a wrong result.

---

## Architecture Overview

In this chapter, we build these pieces:

```
Renderer (state management)
├── SetDepthFunc()          — Choose comparison function
├── SetDepthMask()          — Enable/disable depth writes
├── SetColorMask()          — Enable/disable color writes
├── EnableStencilTest()     — Turn on stencil testing
├── DisableStencilTest()    — Turn off stencil testing
├── SetStencilFunc()        — Configure stencil comparison
├── SetStencilOp()          — Configure stencil write operations
├── SetStencilMask()        — Configure stencil write mask
├── ClearStencil()          — Clear the stencil buffer
├── EnableFaceCulling()     — Turn on face culling
├── DisableFaceCulling()    — Turn off face culling
└── SetCullFace()           — Choose which face to cull

Framebuffer (depth-stencil attachment)
└── AttachDepthStencilTexture()  — GL_DEPTH24_STENCIL8 combined format

Outline Shader
└── outline.shader           — Minimal solid-color shader

UIManager (widget)
└── CollapsingHeader()       — Foldable section for the new controls

SandboxApp (integration)
├── RenderSingleObject()     — Draw one object with the lit shader
├── RenderSceneObjects()     — Draw all objects
└── RenderStencilOutline()   — Two-pass stencil outline algorithm
```

These wrap the raw OpenGL calls behind the engine's `Renderer` interface, keeping all `gl*` calls inside VizEngine and away from client code.

---

## Step 1: Renderer State Methods

Add depth, stencil, and face culling control methods to the `Renderer` class. These are thin wrappers around OpenGL state calls, but they serve an important purpose: client applications (like `SandboxApp`) link against VizEngine as a DLL and cannot call `gl*` functions directly because GLAD symbols are not exported.

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```diff
         void DisablePolygonOffset();

+        // =====================================================================
+        // Chapter 32: Depth & Stencil Testing
+        // =====================================================================
+
+        // Depth function control
+        void SetDepthFunc(unsigned int func);  // GL_LESS, GL_LEQUAL, GL_ALWAYS, etc.
+        void SetDepthMask(bool write);         // Enable/disable depth writing
+        void SetColorMask(bool write);         // Enable/disable color writing
+
+        // Stencil testing
+        void EnableStencilTest();
+        void DisableStencilTest();
+        void SetStencilFunc(unsigned int func, int ref, unsigned int mask);
+        void SetStencilOp(unsigned int sfail, unsigned int dpfail, unsigned int dppass);
+        void SetStencilMask(unsigned int mask);
+        void ClearStencil();
+
+        // Face culling
+        void EnableFaceCulling();
+        void DisableFaceCulling();
+        void SetCullFace(unsigned int face);   // GL_BACK, GL_FRONT
+
         // Viewport stack for safe state management
         void PushViewport();
```

The methods are grouped into three logical sections: **depth control**, **stencil testing**, and **face culling**. Each takes OpenGL enum values directly (`GL_LESS`, `GL_ALWAYS`, etc.) so that the caller has full control without VizEngine needing to define its own enum wrappers.

**Update `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```diff
     {
         glClearColor(clearColor[0], clearColor[1], clearColor[2], clearColor[3]);
-        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
+        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT);
     }
...
     }

+    // =========================================================================
+    // Chapter 32: Depth & Stencil Testing
+    // =========================================================================
+
+    void Renderer::SetDepthFunc(unsigned int func)
+    {
+        glDepthFunc(func);
+    }
+
+    void Renderer::SetDepthMask(bool write)
+    {
+        glDepthMask(write ? GL_TRUE : GL_FALSE);
+    }
+
+    void Renderer::SetColorMask(bool write)
+    {
+        const GLboolean w = write ? GL_TRUE : GL_FALSE;
+        glColorMask(w, w, w, w);
+    }
+
+    void Renderer::EnableStencilTest()
+    {
+        glEnable(GL_STENCIL_TEST);
+    }
+
+    void Renderer::DisableStencilTest()
+    {
+        glDisable(GL_STENCIL_TEST);
+    }
+
+    void Renderer::SetStencilFunc(unsigned int func, int ref, unsigned int mask)
+    {
+        glStencilFunc(func, ref, mask);
+    }
+
+    void Renderer::SetStencilOp(unsigned int sfail, unsigned int dpfail, unsigned int dppass)
+    {
+        glStencilOp(sfail, dpfail, dppass);
+    }
+
+    void Renderer::SetStencilMask(unsigned int mask)
+    {
+        glStencilMask(mask);
+    }
+
+    void Renderer::ClearStencil()
+    {
+        glClear(GL_STENCIL_BUFFER_BIT);
+    }
+
+    void Renderer::EnableFaceCulling()
+    {
+        glEnable(GL_CULL_FACE);
+    }
+
+    void Renderer::DisableFaceCulling()
+    {
+        glDisable(GL_CULL_FACE);
+    }
+
+    void Renderer::SetCullFace(unsigned int face)
+    {
+        glCullFace(face);
+    }
+
 }  // namespace VizEngine
```

> [!NOTE]
> Notice that `SetDepthMask()` and `SetColorMask()` take a `bool` instead of a raw `GL_TRUE`/`GL_FALSE`. This is a deliberate ergonomic choice -- booleans are clearer at the call site than magic OpenGL constants. The implementation converts to the GL type internally.

Each function is a single OpenGL call. The value of wrapping them is not abstraction for its own sake -- it is **DLL boundary safety**. Without these wrappers, `SandboxApp` would need to link GLAD directly, which creates duplicate OpenGL function pointer state and leads to subtle crashes.

> [!IMPORTANT]
> `Clear()` now clears all three buffers (`GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT`). A clear obeys the write masks, so `SetDepthMask(true)` and `SetStencilMask(0xFF)` must be restored before the next frame starts. The `ClearStencil()` method clears *only* the stencil buffer, which is needed mid-frame when you want to reset the stencil mask without affecting color or depth.

---

## Step 2: Depth-Stencil Framebuffer Attachment

In Chapter 27, we attached separate depth textures using `AttachDepthTexture()`. For stencil outlines, we need a **combined depth-stencil texture** using the `GL_DEPTH24_STENCIL8` format. This packs 24 bits of depth and 8 bits of stencil into a single texture.

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.h`:**

```diff
 		/**
+		 * Attach a combined depth-stencil texture (Chapter 32).
+		 * @param texture The texture to attach (format must be GL_DEPTH24_STENCIL8 or GL_DEPTH32F_STENCIL8)
+		 */
+		void AttachDepthStencilTexture(std::shared_ptr<Texture> texture);
+
+		/**
 		 * Check if the framebuffer is complete and ready for rendering.
 		 * Call this after adding all attachments.
```

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp`:**

```diff
 	}

+	void Framebuffer::AttachDepthStencilTexture(std::shared_ptr<Texture> texture)
+	{
+		if (!texture)
+		{
+			VP_CORE_ERROR("Framebuffer: Cannot attach null depth-stencil texture");
+			return;
+		}
+
+		if (texture->GetWidth() != m_Width || texture->GetHeight() != m_Height)
+		{
+			VP_CORE_WARN("Framebuffer: Depth-stencil texture dimensions ({}x{}) don't match framebuffer ({}x{})",
+				texture->GetWidth(), texture->GetHeight(), m_Width, m_Height);
+		}
+
+		Bind();
+		glFramebufferTexture2D(
+			GL_FRAMEBUFFER,
+			GL_DEPTH_STENCIL_ATTACHMENT,
+			GL_TEXTURE_2D,
+			texture->GetID(),
+			0
+		);
+
+		m_DepthAttachment = texture;
+
+		VP_CORE_INFO("Framebuffer {}: Attached depth-stencil texture {}", m_fbo, texture->GetID());
+	}
+
 	bool Framebuffer::IsComplete() const
 	{
```

The key difference from `AttachDepthTexture()` is the attachment point: `GL_DEPTH_STENCIL_ATTACHMENT` instead of `GL_DEPTH_ATTACHMENT`. This tells OpenGL to use the texture for **both** depth and stencil operations simultaneously.

### Creating the Depth-Stencil Texture

The offscreen framebuffer from Chapter 27 needs the combined format:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		);

-		// Create depth attachment (Depth24)
+		// Create depth-stencil attachment (depth + stencil for outlines)
 		m_FramebufferDepth = std::make_shared<VizEngine::Texture>(
 			fbWidth, fbHeight,
-			GL_DEPTH_COMPONENT24,   // Internal format
-			GL_DEPTH_COMPONENT,     // Format
-			GL_FLOAT                // Data type
+			GL_DEPTH24_STENCIL8,    // Internal format: 24-bit depth + 8-bit stencil
+			GL_DEPTH_STENCIL,       // Format
+			GL_UNSIGNED_INT_24_8    // Data type: packed 24+8
 		);
...
 		m_Framebuffer = std::make_shared<VizEngine::Framebuffer>(fbWidth, fbHeight);
 		m_Framebuffer->AttachColorTexture(m_FramebufferColor, 0);
-		m_Framebuffer->AttachDepthTexture(m_FramebufferDepth);
+		m_Framebuffer->AttachDepthStencilTexture(m_FramebufferDepth);

 		// Verify framebuffer is complete
```

The window needs a stencil buffer too. GLFW asks for 8 stencil bits by default, so the default framebuffer already has one.

> [!IMPORTANT]
> A `GL_DEPTH24_STENCIL8` texture on `GL_DEPTH_ATTACHMENT` (the old method) gives the framebuffer no stencil buffer. The stencil test then always passes, and stencil operations silently do nothing.

### Depth-Stencil Format Reference

| Internal Format | Depth Bits | Stencil Bits | Data Type | Notes |
|-----------------|------------|--------------|-----------|-------|
| `GL_DEPTH24_STENCIL8` | 24 | 8 | `GL_UNSIGNED_INT_24_8` | **Most common.** Good balance of precision and size |
| `GL_DEPTH32F_STENCIL8` | 32 (float) | 8 | `GL_FLOAT_32_UNSIGNED_INT_24_8_REV` | High-precision depth with stencil |

> [!TIP]
> `GL_DEPTH24_STENCIL8` is the standard choice. The 24-bit depth is identical to what most default framebuffers provide, and 8 bits of stencil gives you 256 possible stencil values per pixel -- more than enough for outlines, portals, mirrors, and multi-pass masking.

---

## Step 3: Outline Shader

The stencil outline technique needs a shader that outputs a **solid color** with no lighting, no textures -- just a flat color uniform. This is what gets drawn in the "scaled-up silhouette" pass.

**Create `VizEngine/src/resources/shaders/outline.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 32: Simple solid-color shader for stencil outlines
layout(location = 0) in vec4 aPos;

uniform mat4 u_Model;
uniform mat4 u_View;
uniform mat4 u_Projection;

void main()
{
    gl_Position = u_Projection * u_View * u_Model * aPos;
}


#shader fragment
#version 460 core

out vec4 FragColor;

uniform vec4 u_OutlineColor;

void main()
{
    FragColor = u_OutlineColor;
}
```

A few things to note about this shader:

- The **vertex shader** declares only the position. The VAO of our meshes also provides normals, colors and texture coordinates, but a shader may ignore attributes it does not need.
- The **fragment shader** outputs a single `u_OutlineColor` uniform. This color (typically a bright orange or yellow) is configurable from the ImGui panel.
- There is no lighting calculation -- the outline should be a flat, unshaded color that stands out clearly against the rendered scene.

> [!NOTE]
> The outline shader uses the same `#shader vertex` / `#shader fragment` preprocessor format as all other VizEngine shaders. The `Shader` class parser splits on these markers when loading the file (see Chapter 10).

---

## Step 4: SandboxApp Integration -- Stencil Outline Algorithm

Now we combine the depth and stencil methods into a practical rendering technique. The **stencil outline algorithm** highlights a selected object by drawing a colored border around it. It works in two passes:

### The Algorithm

```mermaid
flowchart TD
    subgraph mark["Pass 1: mark the object"]
        setup1["ClearStencil(), EnableStencilTest()"] --> func1["SetStencilFunc(GL_ALWAYS, 1, 0xFF), GL_REPLACE writes the 1"]
        func1 --> depth1["SetDepthFunc(GL_LEQUAL), color and depth writes off"]
        depth1 --> draw1["RenderSingleObject()"]
    end
    subgraph border["Pass 2: draw the outline"]
        func2["SetStencilFunc(GL_NOTEQUAL, 1, 0xFF)"] --> mask2["Stencil and depth writes off, color writes on"]
        mask2 --> draw2["Draw the object scaled up, with m_OutlineShader"]
        draw2 --> restore["Restore all state"]
    end
    draw1 --> func2
```

Pass 1 writes a 1 for each visible pixel of the object. It draws the object once more in the same place, so the depth test must accept equal depth. The object is already on screen, so color and depth stay as they are. Pass 2 draws a larger copy of the object, but only where the stencil is not 1. It does not write depth, so the outline hides nothing that is drawn later.

| Stencil buffer after Pass 1 | Result after Pass 2 |
|---|---|
| ![Black window with one white area in the shape of the cube](../images/32-stencil.png) | ![The cube with an orange border, next to the duck and the pyramid](../images/32-outline.png) |

On the left, white stands for a stencil value of 1 and black for 0. The Sandbox cannot show this buffer, so a temporary change paints it after Pass 1. On the right, the larger cube is visible only outside the white area. This is the orange border.

The border width is controlled by the scale factor -- a scale of `1.05` produces a thin outline, while `1.3` produces a thick one. The depth test stays on, so an object in front of the selected one also covers its outline.

### Implementation

Add the member variables, and load the outline shader in `OnCreate()`. `m_SelectedObject` already exists: it is the selection of the **Scene Objects** panel from Chapter 24.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_DefaultLitShader = std::make_shared<VizEngine::Shader>("resources/shaders/defaultlit.shader");
 		m_ShadowDepthShader = std::make_shared<VizEngine::Shader>("resources/shaders/shadow_depth.shader");
+		m_OutlineShader = std::make_shared<VizEngine::Shader>("resources/shaders/outline.shader");
 		m_DefaultTexture = m_Marble.BaseColorTexture;
...
 	// Assets
 	std::shared_ptr<VizEngine::Shader> m_DefaultLitShader;
+	std::shared_ptr<VizEngine::Shader> m_OutlineShader;
 	std::shared_ptr<VizEngine::Texture> m_DefaultTexture;
 	VizEngine::Material m_Marble;
...
 	std::unique_ptr<VizEngine::Skybox> m_Skybox;
 	bool m_ShowSkybox = true;
+
+	// Stencil outlines
+	bool m_EnableOutlines = true;
+	glm::vec4 m_OutlineColor = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);  // Orange
+	float m_OutlineScale = 1.05f;

 	// Duck model assets (for spawning)
```

Until now, `m_Scene.Render()` drew all objects in one call. The outline needs to draw **one** object, exactly as the main pass draws it. So the Sandbox gets its own two helpers:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// Helpers
 	// =========================================================================
+	// Draw one object with the lit shader
+	void RenderSingleObject(VizEngine::SceneObject& obj, VizEngine::Renderer& renderer)
+	{
+		m_DefaultLitShader->Bind();
+
+		// Matrices
+		glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
+		glm::mat4 mvp = m_Camera.GetViewProjectionMatrix() * model;
+		m_DefaultLitShader->SetMatrix4fv("u_MVP", mvp);
+		m_DefaultLitShader->SetMatrix4fv("u_Model", model);
+
+		// Material
+		m_DefaultLitShader->SetVec4("u_ObjectColor", obj.Color);
+		m_DefaultLitShader->SetFloat("u_Roughness", obj.Roughness);
+
+		auto& texture = obj.TexturePtr ? obj.TexturePtr : m_DefaultTexture;
+		texture->Bind(0);
+		m_DefaultLitShader->SetInt("u_MainTex", 0);
+
+		renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_DefaultLitShader);
+	}
+
+	// Draw all objects with the lit shader
+	void RenderSceneObjects()
+	{
+		auto& renderer = VizEngine::Engine::Get().GetRenderer();
+
+		for (auto& obj : m_Scene)
+		{
+			if (!obj.Active || !obj.MeshPtr) continue;
+			RenderSingleObject(obj, renderer);
+		}
+	}
+
 	glm::mat4 ComputeLightSpaceMatrix(const VizEngine::DirectionalLight& light)
 	{
```

`RenderSingleObject()` sets the same uniforms as `Scene::Render()`. The one difference: an object without a texture gets the default texture.

Now add the outline pass below them:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	}

+	// Draw a colored border around the selected object
+	void RenderStencilOutline(VizEngine::Renderer& renderer)
+	{
+		if (!m_EnableOutlines || !m_OutlineShader) return;
+		if (m_SelectedObject < 0 || m_SelectedObject >= static_cast<int>(m_Scene.Size())) return;
+
+		auto& obj = m_Scene[static_cast<size_t>(m_SelectedObject)];
+		if (!obj.Active || !obj.MeshPtr) return;
+
+		// Pass 1: Fill stencil buffer only. The object is already on screen, so color and depth stay untouched
+		renderer.ClearStencil();
+		renderer.EnableStencilTest();
+		renderer.SetStencilFunc(GL_ALWAYS, 1, 0xFF);
+		renderer.SetStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE);
+		renderer.SetStencilMask(0xFF);
+		renderer.SetDepthFunc(GL_LEQUAL);  // Allow re-rendering at same depth
+		renderer.SetColorMask(false);
+		renderer.SetDepthMask(false);
+
+		// Same shader and matrices as the main pass, so the depth values match exactly
+		RenderSingleObject(obj, renderer);
+
+		renderer.SetColorMask(true);
+		renderer.SetDepthFunc(GL_LESS);
+
+		// Pass 2: Render scaled-up outline where stencil != 1
+		renderer.SetStencilFunc(GL_NOTEQUAL, 1, 0xFF);
+		renderer.SetStencilMask(0x00);     // Don't write to stencil
+
+		m_OutlineShader->Bind();
+		m_OutlineShader->SetMatrix4fv("u_View", m_Camera.GetViewMatrix());
+		m_OutlineShader->SetMatrix4fv("u_Projection", m_Camera.GetProjectionMatrix());
+		m_OutlineShader->SetVec4("u_OutlineColor", m_OutlineColor);
+
+		glm::mat4 scaledModel = glm::scale(
+			obj.ObjectTransform.GetModelMatrix(),
+			glm::vec3(m_OutlineScale)
+		);
+		m_OutlineShader->SetMatrix4fv("u_Model", scaledModel);
+
+		renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), *m_OutlineShader);
+
+		// Restore state
+		renderer.SetDepthMask(true);
+		renderer.SetStencilMask(0xFF);
+		renderer.DisableStencilTest();
+	}
+
 	glm::mat4 ComputeLightSpaceMatrix(const VizEngine::DirectionalLight& light)
 	{
```

Let's walk through the critical lines:

1. **`ClearStencil()`** -- Resets the stencil buffer to all zeros. `Clear()` already does this at frame start. The explicit clear here ensures a clean slate even if other stencil operations ran earlier in the frame.

2. **`SetStencilFunc(GL_ALWAYS, 1, 0xFF)`** -- Every fragment that passes the depth test will pass the stencil test. The reference value `1` is what gets written to the stencil buffer (via `GL_REPLACE` in the next call).

3. **`SetStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE)`** -- Only when *both* stencil and depth tests pass (`dppass`) do we replace the stencil value with `ref` (1). If a fragment is behind something else (depth fail), we keep the stencil value unchanged.

4. **`SetDepthFunc(GL_LEQUAL)`** -- The selected object was already drawn during the main scene pass. Its fragments are in the depth buffer at their exact depth values. Using `GL_LESS` would fail (same depth is not less than itself), so we switch to `GL_LEQUAL` to allow the re-render to pass.

5. **`SetColorMask(false)`** and **`SetDepthMask(false)`** -- The object is already on screen with its final color. Pass 1 may only change the stencil buffer. This matters most for transparent objects (Chapter 33): drawn twice, they would look twice as opaque.

6. **`SetStencilFunc(GL_NOTEQUAL, 1, 0xFF)`** -- For Pass 2, only draw where the stencil is *not* 1. This means the outline only appears **outside** the original object silhouette.

7. **Depth writes stay off in Pass 2** -- The outline is a visual aid, not scene geometry, so it does not write to the depth buffer.

8. **`glm::scale(..., glm::vec3(m_OutlineScale))`** -- The outline geometry is a slightly larger version of the original mesh. The scale factor controls the outline thickness. Values between `1.01` and `1.3` work well for most objects.

### Calling the Outline Pass

In `OnRender()`, use the helpers in both passes, and call `RenderStencilOutline()` after the skybox:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			m_Framebuffer->Bind();
 			renderer.Clear(m_ClearColor);
-			m_Scene.Render(renderer, *m_DefaultLitShader, m_Camera);
+			RenderSceneObjects();

 			// Skybox after the scene, before Unbind()
...
 				m_Skybox->Render(m_Camera);
 			}
+
+			// Outline last, so nothing draws over it
+			RenderStencilOutline(renderer);

 			m_Framebuffer->Unbind();
...
 		// Render scene to screen (same as framebuffer for demonstration)
 		renderer.Clear(m_ClearColor);
-		m_Scene.Render(renderer, *m_DefaultLitShader, m_Camera);
+		RenderSceneObjects();

 		// Skybox after the scene
...
 			m_Skybox->Render(m_Camera);
 		}
+
+		// Outline last, so nothing draws over it
+		RenderStencilOutline(renderer);
 	}
```

The shadow pass keeps its `m_Scene.Render()` call with the depth shader.

> [!TIP]
> Render outlines **after** the skybox. The outline does not write depth. Where it stands in front of the sky, the depth buffer still holds 1.0, so a skybox drawn later would pass the depth test and paint over it.

### ImGui Controls

The next chapters add more controls to the same panel, so we group them in foldable sections. Add a wrapper for that:

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 		bool ColorEdit3(const char* label, float* color);
 		bool ColorEdit4(const char* label, float* color);
+
+		// Layout
+		bool CollapsingHeader(const char* label);

 		// Selection
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 	}

+	bool UIManager::CollapsingHeader(const char* label)
+	{
+		return ImGui::CollapsingHeader(label);
+	}
+
 	bool UIManager::Selectable(const char* label, bool selected)
 	{
```

Then add a panel that controls the outline parameters:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		uiManager.EndWindow();
+
+		// =========================================================================
+		// OpenGL Essentials Panel
+		// =========================================================================
+		uiManager.StartWindow("OpenGL Essentials");
+
+		if (uiManager.CollapsingHeader("Stencil Outlines (Ch 32)"))
+		{
+			uiManager.Checkbox("Enable Outlines", &m_EnableOutlines);
+			uiManager.ColorEdit4("Outline Color", &m_OutlineColor.x);
+			uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
+			uiManager.Text("Outline drawn on: %s",
+				(m_SelectedObject >= 0 && m_SelectedObject < static_cast<int>(m_Scene.Size()))
+					? m_Scene[static_cast<size_t>(m_SelectedObject)].Name.c_str()
+					: "None");
+			uiManager.Text("Toggle: F5");
+		}
+
+		uiManager.EndWindow();
 	}
```

Finally, add a keyboard toggle to the key handler in `OnEvent()`:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 					return true;  // Consumed
 				}
+				// F5 toggles Stencil Outlines
+				if (event.GetKeyCode() == VizEngine::KeyCode::F5 && !event.IsRepeat())
+				{
+					m_EnableOutlines = !m_EnableOutlines;
+					VP_INFO("Stencil Outlines: {}", m_EnableOutlines ? "ON" : "OFF");
+					return true;  // Consumed
+				}
 				return false;
 			}
```

---

## Step 5: Build and Run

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

1. Click **Cube** in the Scene Objects panel. An orange outline appears around the cube, in the window and in the offscreen preview.
2. Select the other objects. The outline moves with the selection. At first the ground is selected, so its outline runs along its outer edge.
3. Move the camera so that another object covers part of the selected one. The outline is hidden there too.
4. Change the outline color and the scale in **OpenGL Essentials**.
5. Press **F5**. The outline turns off and on.
6. Shadows and skybox look the same as before.

![The cube is selected and has an orange border. The duck stands in front of it, and the border stops at the head of the duck](../images/32-outline-covered.png)

This is step 3. The cube is selected, and the duck stands in front of it. The border stops where the head of the duck begins.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Outline color covers the whole object** | Framebuffer has no stencil buffer | Use `GL_DEPTH24_STENCIL8` format and `AttachDepthStencilTexture()` |
| **Outline color covers the whole object** | Pass 1 fails the depth test, so it writes no 1s | Use `GL_LEQUAL` and the same shader and matrices as the main pass |
| **Selected object disappears** | Color or depth writes still off after Pass 1 | Restore `SetColorMask(true)` before Pass 2, `SetDepthMask(true)` at the end |
| **Outline hidden by other objects** | The depth test is on in Pass 2 | This is expected. For an outline that shows through, use `SetDepthFunc(GL_ALWAYS)` in Pass 2 |
| **Outline too thick or thin** | Scale factor too high or low | Adjust `m_OutlineScale` (1.01 = thin, 1.3 = thick) |
| **Outline thicker on one side** | Mesh scales from its origin, not from its center | The duck shows this, because its origin is at its feet. Use meshes with a centered origin |
| **Stencil test does nothing** | Stencil test not enabled | Call `EnableStencilTest()` before stencil operations |
| **Black screen after stencil pass** | Forgot to restore state | Always restore `SetDepthMask(true)`, `SetStencilMask(0xFF)`, and `DisableStencilTest()` |
| **Stencil works on screen but not in FBO** | FBO uses depth-only attachment | Use `AttachDepthStencilTexture()` with `GL_DEPTH24_STENCIL8` |
| **Face culling breaks thin geometry** | Back faces culled on two-sided mesh | Call `DisableFaceCulling()` for foliage, cloth, etc. |

---

## Best Practices

### 1. Always Restore State

Stencil and depth state is global. If you change it and forget to restore it, every subsequent draw call in the frame will be affected:

```cpp
// BAD — state leak
renderer.EnableStencilTest();
renderer.SetDepthMask(false);
// ... draw outline ...
// Forgot to restore! Everything after this has no depth writes.

// GOOD — always restore
renderer.EnableStencilTest();
renderer.SetDepthMask(false);
// ... draw outline ...
renderer.SetDepthMask(true);
renderer.SetStencilMask(0xFF);
renderer.DisableStencilTest();
```

### 2. Clear Stencil Per-Effect, Not Per-Frame

The `Clear()` method already clears the stencil buffer at frame start. If you run multiple stencil effects per frame (outlines + portal masking, for example), clear the stencil buffer before each effect with `ClearStencil()` rather than relying on the frame-level clear:

```cpp
// Effect 1: Object outline
renderer.ClearStencil();
// ... outline pass ...

// Effect 2: Portal mask
renderer.ClearStencil();
// ... portal pass ...
```

### 3. Use GL_LEQUAL Judiciously

Switching to `GL_LEQUAL` allows fragments at the same depth to pass. This is necessary for re-rendering the selected object into the stencil buffer, but it can cause Z-fighting if left enabled. Always restore to `GL_LESS` immediately after the re-render:

```cpp
renderer.SetDepthFunc(GL_LEQUAL);
RenderSingleObject(obj, renderer);  // Re-render for stencil (color and depth writes off)
renderer.SetDepthFunc(GL_LESS);     // Restore immediately
```

### 4. Disable Depth Writes for Overlays

Outlines, wireframes, gizmos, and other overlay effects should not write to the depth buffer. They are visual aids, not scene geometry:

```cpp
renderer.SetDepthMask(false);
// ... draw outline, gizmo, debug wireframe ...
renderer.SetDepthMask(true);
```

### 5. Order Your Passes Carefully

The recommended render order for a frame with outlines:

```
1. Clear buffers (color + depth + stencil)
2. Render opaque scene objects        — depth test ON, depth write ON
3. Render skybox                      — depth func GL_LEQUAL, depth write OFF
4. Render transparent objects         — depth test ON, depth write OFF, blending ON (Chapter 33)
5. Render stencil outlines            — stencil test ON, depth write OFF
6. Post-processing                    — fullscreen quad, depth test OFF (Part XI)
```

---

## Milestone

**Chapter 32 Complete.**

You have:

- Added **depth function control** (`SetDepthFunc`, `SetDepthMask`) and a **color mask** (`SetColorMask`) to the Renderer
- Implemented **stencil buffer operations** (`EnableStencilTest`, `SetStencilFunc`, `SetStencilOp`, `SetStencilMask`, `ClearStencil`)
- Added **face culling control** (`EnableFaceCulling`, `DisableFaceCulling`, `SetCullFace`)
- Created a **combined depth-stencil framebuffer attachment** (`AttachDepthStencilTexture` with `GL_DEPTH24_STENCIL8`)
- Built a **solid-color outline shader** for the stencil highlight pass
- Implemented a **two-pass stencil outline algorithm** that highlights selected objects with a configurable colored border
- Added **ImGui controls** for outline color, thickness, and toggle (F5)

These depth and stencil operations form the foundation for many advanced techniques: transparent object sorting (Chapter 33), portal rendering, mirror reflections, shadow volumes, and decal systems.

---

## What's Next

In **Chapter 33: Blending & Transparency**, you will add blend function control to the Renderer and implement proper transparent object rendering with depth-sorted draw order.

> **Previous:** [Chapter 31: Skybox Rendering](31_SkyboxRendering.md) | **Next:** [Chapter 33: Blending & Transparency](33_BlendingTransparency.md)
