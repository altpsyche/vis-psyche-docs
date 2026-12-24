\newpage

# Chapter 27: Framebuffers

Implement offscreen rendering with framebuffers, enabling render-to-texture workflows for advanced effects.

---

## Introduction

Until now, we've rendered directly to the **default framebuffer** (the screen). OpenGL always writes to *some* framebuffer—the default one is created automatically by the windowing system (GLFW).

**Limitation of default framebuffer:**
- Can only render to the window
- No way to capture render output as a texture
- Can't do post-processing effects
- Can't implement shadow mapping or screen-space effects

**Framebuffers solve this** by letting you create **custom framebuffers** and render to textures instead of the screen.

### Use Cases

| Technique | Why Framebuffers? |
|-----------|-------------------|
| **Shadow Mapping** | Render depth from light's perspective to a texture (Chapter 29) |
| **Post-Processing** | Render scene to texture, apply effects like bloom or blur (Part XI) |
| **Portals/Mirrors** | Render scene from different camera to texture |
| **Deferred Rendering** | Multiple render targets for G-buffer (Part XII) |
| **Cubemap Rendering** | 6 renders for environment maps (Chapter 30) |

---

## Framebuffer Theory

### Framebuffer Structure

A framebuffer is a collection of **attachments**:

```
Framebuffer Object (FBO)
├── Color Attachment 0   (RGBA texture or renderbuffer)
├── Color Attachment 1   (optional, for MRT)
├── ...
├── Color Attachment N   (up to GL_MAX_COLOR_ATTACHMENTS)
├── Depth Attachment     (depth texture or renderbuffer)
└── Stencil Attachment   (stencil texture or renderbuffer)
```

Each attachment is either:
- **Texture**: Can sample in shaders (most common)
- **Renderbuffer**: Shaders can't sample it, but the driver can optimize it (e.g., the depth buffer of a pass where you only need the color). A shadow map must be a texture, because the lighting shader reads its depth

### Default vs Custom Framebuffer

| Aspect | Default Framebuffer | Custom Framebuffer |
|--------|---------------------|---------------------|
| **ID** | `0` | Generated with `glGenFramebuffers()` |
| **Binding** | Bound automatically | Must `glBindFramebuffer()` before use |
| **Attachments** | Created by GLFW | You attach textures/renderbuffers |
| **Output** | Window/screen | Textures (can be sampled later) |

### Render-to-Texture Workflow

```
1. Create Framebuffer
   ↓
2. Create Texture (same size as desired render resolution)
   ↓
3. Attach Texture to Framebuffer
   ↓
4. Bind Framebuffer
   ↓
5. Render Scene → Output goes to texture
   ↓
6. Unbind Framebuffer (bind default FBO 0)
   ↓
7. Use Texture (e.g., in ImGui, post-processing, etc.)
```

> [!TIP]
> **Automatic Viewport Management**: When you call `Framebuffer::Bind()`, the viewport is automatically set to match the framebuffer's dimensions. `Unbind()` does not restore the old viewport, so set it back to the window size yourself before you draw to the screen.

---

## Architecture Overview

We'll create a `Framebuffer` class following RAII principles:

```cpp
class Framebuffer {
    // Create/Destroy
    Framebuffer(int width, int height);
    ~Framebuffer();  // Deletes FBO

    // Bind/Unbind
    void Bind();
    void Unbind();

    // Attachments
    void AttachColorTexture(std::shared_ptr<Texture> texture, int slot = 0);
    void AttachDepthTexture(std::shared_ptr<Texture> texture);

    // Validation
    bool IsComplete();
};
```

---

## Step 1: Create Framebuffer.h

**Create `VizEngine/src/VizEngine/OpenGL/Framebuffer.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Framebuffer.h

#pragma once

#include <memory>
#include "VizEngine/Core.h"

namespace VizEngine
{
	class Texture;

	/**
	 * RAII wrapper for OpenGL framebuffer objects.
	 * Allows rendering to textures instead of the default framebuffer (screen).
	 */
	class VizEngine_API Framebuffer
	{
	public:
		/**
		 * Create a framebuffer with the specified dimensions.
		 * Note: Framebuffer is incomplete until attachments are added.
		 * @param width Width in pixels
		 * @param height Height in pixels
		 */
		Framebuffer(int width, int height);

		/**
		 * Destructor. Deletes the OpenGL framebuffer object.
		 */
		~Framebuffer();

		// Non-copyable
		Framebuffer(const Framebuffer&) = delete;
		Framebuffer& operator=(const Framebuffer&) = delete;

		// Movable (allows storing in std::vector and returning from functions)
		Framebuffer(Framebuffer&& other) noexcept;
		Framebuffer& operator=(Framebuffer&& other) noexcept;

		/**
		 * Bind this framebuffer for rendering.
		 * Subsequent draw calls will render to this framebuffer's attachments.
		 */
		void Bind() const;

		/**
		 * Unbind this framebuffer and return to the default framebuffer.
		 */
		void Unbind() const;

		/**
		 * Attach a color texture to a specific color attachment slot.
		 * @param texture The texture to attach (must match framebuffer dimensions)
		 * @param slot Attachment slot (0 for GL_COLOR_ATTACHMENT0, etc.)
		 */
		void AttachColorTexture(std::shared_ptr<Texture> texture, int slot = 0);

		/**
		 * Attach a depth texture.
		 * @param texture The depth texture to attach (format must be GL_DEPTH_COMPONENT*)
		 */
		void AttachDepthTexture(std::shared_ptr<Texture> texture);

		/**
		 * Check if the framebuffer is complete and ready for rendering.
		 * Call this after adding all attachments.
		 * @return true if complete, false otherwise
		 */
		bool IsComplete() const;

		/**
		 * Get the width of the framebuffer.
		 */
		int GetWidth() const { return m_Width; }

		/**
		 * Get the height of the framebuffer.
		 */
		int GetHeight() const { return m_Height; }

		/**
		 * Get the OpenGL framebuffer ID.
		 */
		unsigned int GetID() const { return m_fbo; }

	private:
		unsigned int m_fbo = 0;
		int m_Width = 0;
		int m_Height = 0;

		// Store references to attached textures to keep them alive
		std::shared_ptr<Texture> m_ColorAttachments[8];  // Slots 0-7; only slot 0 is drawn to until glDrawBuffers selects more
		std::shared_ptr<Texture> m_DepthAttachment;
	};
}
```

> [!NOTE]
> We store `shared_ptr<Texture>` to keep textures alive while attached. If we destroyed an attached texture, the framebuffer would be left without an attachment we can use.

> [!NOTE]
> The class has room for 8 color textures, but for now only slot 0 receives colors. A new framebuffer draws to `GL_COLOR_ATTACHMENT0` only. To fill several slots in one pass (**multiple render targets**, MRT), OpenGL needs a call to `glDrawBuffers()`. Our class does not make this call yet, because nothing in this chapter needs it.

---

## Step 2: Create Framebuffer.cpp

**Create `VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp

#include "Framebuffer.h"
#include "Texture.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>

namespace VizEngine
{
	Framebuffer::Framebuffer(int width, int height)
		: m_Width(width), m_Height(height)
	{
		// Generate framebuffer object
		glGenFramebuffers(1, &m_fbo);
		VP_CORE_INFO("Framebuffer created: ID={}, Size={}x{}", m_fbo, m_Width, m_Height);
	}

	Framebuffer::~Framebuffer()
	{
		if (m_fbo != 0)
		{
			VP_CORE_INFO("Framebuffer destroyed: ID={}", m_fbo);
			glDeleteFramebuffers(1, &m_fbo);
			m_fbo = 0;
		}
	}

	Framebuffer::Framebuffer(Framebuffer&& other) noexcept
		: m_fbo(other.m_fbo)
		, m_Width(other.m_Width)
		, m_Height(other.m_Height)
	{
		// Move texture attachments
		for (int i = 0; i < 8; ++i)
		{
			m_ColorAttachments[i] = std::move(other.m_ColorAttachments[i]);
		}
		m_DepthAttachment = std::move(other.m_DepthAttachment);

		// Nullify moved-from object
		other.m_fbo = 0;
		other.m_Width = 0;
		other.m_Height = 0;
	}

	Framebuffer& Framebuffer::operator=(Framebuffer&& other) noexcept
	{
		if (this != &other)
		{
			// Delete current FBO
			if (m_fbo != 0)
			{
				glDeleteFramebuffers(1, &m_fbo);
			}

			// Move data
			m_fbo = other.m_fbo;
			m_Width = other.m_Width;
			m_Height = other.m_Height;

			// Move texture attachments
			for (int i = 0; i < 8; ++i)
			{
				m_ColorAttachments[i] = std::move(other.m_ColorAttachments[i]);
			}
			m_DepthAttachment = std::move(other.m_DepthAttachment);

			// Nullify moved-from object
			other.m_fbo = 0;
			other.m_Width = 0;
			other.m_Height = 0;
		}
		return *this;
	}

	void Framebuffer::Bind() const
	{
		glBindFramebuffer(GL_FRAMEBUFFER, m_fbo);
		// Set viewport to match framebuffer size
		glViewport(0, 0, m_Width, m_Height);
	}

	void Framebuffer::Unbind() const
	{
		// Bind default framebuffer (the screen)
		glBindFramebuffer(GL_FRAMEBUFFER, 0);
	}

	void Framebuffer::AttachColorTexture(std::shared_ptr<Texture> texture, int slot)
	{
		if (slot < 0 || slot >= 8)
		{
			VP_CORE_ERROR("Framebuffer: Color attachment slot {} out of range [0-7]", slot);
			return;
		}

		if (!texture)
		{
			VP_CORE_ERROR("Framebuffer: Cannot attach null texture to color slot {}", slot);
			return;
		}

		// Verify texture dimensions match framebuffer
		if (texture->GetWidth() != m_Width || texture->GetHeight() != m_Height)
		{
			VP_CORE_WARN("Framebuffer: Texture dimensions ({}x{}) don't match framebuffer ({}x{})",
				texture->GetWidth(), texture->GetHeight(), m_Width, m_Height);
		}

		// Bind framebuffer and attach texture
		Bind();
		glFramebufferTexture2D(
			GL_FRAMEBUFFER,
			GL_COLOR_ATTACHMENT0 + slot,
			GL_TEXTURE_2D,
			texture->GetID(),
			0  // mipmap level
		);

		// Store reference to keep texture alive
		m_ColorAttachments[slot] = texture;

		VP_CORE_INFO("Framebuffer {}: Attached color texture {} to slot {}", m_fbo, texture->GetID(), slot);
	}

	void Framebuffer::AttachDepthTexture(std::shared_ptr<Texture> texture)
	{
		if (!texture)
		{
			VP_CORE_ERROR("Framebuffer: Cannot attach null depth texture");
			return;
		}

		// Verify texture dimensions match framebuffer
		if (texture->GetWidth() != m_Width || texture->GetHeight() != m_Height)
		{
			VP_CORE_WARN("Framebuffer: Depth texture dimensions ({}x{}) don't match framebuffer ({}x{})",
				texture->GetWidth(), texture->GetHeight(), m_Width, m_Height);
		}

		// Bind framebuffer and attach depth texture
		Bind();
		glFramebufferTexture2D(
			GL_FRAMEBUFFER,
			GL_DEPTH_ATTACHMENT,
			GL_TEXTURE_2D,
			texture->GetID(),
			0  // mipmap level
		);

		// Store reference
		m_DepthAttachment = texture;

		VP_CORE_INFO("Framebuffer {}: Attached depth texture {}", m_fbo, texture->GetID());
	}

	bool Framebuffer::IsComplete() const
	{
		// Temporarily bind framebuffer to check status
		// Save current binding to restore later (avoid side effects)
		GLint previousFBO = 0;
		glGetIntegerv(GL_FRAMEBUFFER_BINDING, &previousFBO);

		glBindFramebuffer(GL_FRAMEBUFFER, m_fbo);
		GLenum status = glCheckFramebufferStatus(GL_FRAMEBUFFER);

		// Restore previous binding
		glBindFramebuffer(GL_FRAMEBUFFER, previousFBO);

		if (status != GL_FRAMEBUFFER_COMPLETE)
		{
			const char* errorMsg = "Unknown error";
			switch (status)
			{
			case GL_FRAMEBUFFER_UNDEFINED:
				errorMsg = "Framebuffer undefined (target is default framebuffer)";
				break;
			case GL_FRAMEBUFFER_INCOMPLETE_ATTACHMENT:
				errorMsg = "Incomplete attachment (texture parameters invalid)";
				break;
			case GL_FRAMEBUFFER_INCOMPLETE_MISSING_ATTACHMENT:
				errorMsg = "Missing attachment (no color or depth attached)";
				break;
			case GL_FRAMEBUFFER_INCOMPLETE_DRAW_BUFFER:
				errorMsg = "Incomplete draw buffer";
				break;
			case GL_FRAMEBUFFER_INCOMPLETE_READ_BUFFER:
				errorMsg = "Incomplete read buffer";
				break;
			case GL_FRAMEBUFFER_UNSUPPORTED:
				errorMsg = "Framebuffer format combination not supported";
				break;
			case GL_FRAMEBUFFER_INCOMPLETE_MULTISAMPLE:
				errorMsg = "Incomplete multisample (attachment sample counts don't match)";
				break;
			case GL_FRAMEBUFFER_INCOMPLETE_LAYER_TARGETS:
				errorMsg = "Incomplete layer targets";
				break;
			}

			VP_CORE_ERROR("Framebuffer {}: Not complete - {}", m_fbo, errorMsg);
			return false;
		}

		return true;
	}
}
```

> [!IMPORTANT]
> Always call `IsComplete()` after attaching textures. Drawing to an incomplete framebuffer draws nothing. OpenGL only reports the error `GL_INVALID_FRAMEBUFFER_OPERATION`.

---

## Step 3: Update CMakeLists.txt

Add the new `Framebuffer.cpp` to the build system.

In `VizEngine/CMakeLists.txt`, two lists change.

In the `VIZENGINE_SOURCES` section (OpenGL subsection), add:

```cmake
    src/VizEngine/OpenGL/Framebuffer.cpp
```

In the `VIZENGINE_HEADERS` section (OpenGL headers subsection), add:

```cmake
    src/VizEngine/OpenGL/Framebuffer.h
```

Applications will create framebuffers, so the class also belongs in the public header.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
+#include "VizEngine/OpenGL/Framebuffer.h"

 // Core types
```

---

## Step 4: Update Texture for Framebuffer Usage

Our `Texture` class needs a constructor that creates empty textures suitable for framebuffer attachments.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
         // Create from raw pixel data (for embedded textures in glTF)
         Texture(const unsigned char* data, int width, int height, int channels = 4);
+
+        /**
+         * Create an empty texture for use as a framebuffer attachment.
+         * @param width Texture width
+         * @param height Texture height
+         * @param internalFormat OpenGL internal format (e.g., GL_RGBA8, GL_DEPTH_COMPONENT24)
+         * @param format OpenGL format (e.g., GL_RGBA, GL_DEPTH_COMPONENT)
+         * @param dataType Data type (e.g., GL_UNSIGNED_BYTE, GL_FLOAT)
+         */
+        Texture(int width, int height, unsigned int internalFormat, unsigned int format, unsigned int dataType);

         ~Texture();
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     }

+    Texture::Texture(int width, int height, unsigned int internalFormat, unsigned int format, unsigned int dataType)
+        : m_texture(0), m_FilePath("framebuffer"),
+          m_Width(width), m_Height(height), m_BPP(4)
+    {
+        glGenTextures(1, &m_texture);
+        glBindTexture(GL_TEXTURE_2D, m_texture);
+
+        // Allocate texture storage (data = nullptr for empty texture)
+        glTexImage2D(
+            GL_TEXTURE_2D,
+            0,                    // mipmap level
+            internalFormat,       // e.g., GL_RGBA8 or GL_DEPTH_COMPONENT24
+            m_Width,
+            m_Height,
+            0,                    // border (must be 0)
+            format,               // e.g., GL_RGBA or GL_DEPTH_COMPONENT
+            dataType,             // e.g., GL_UNSIGNED_BYTE or GL_FLOAT
+            nullptr               // no pixel data (allocate empty)
+        );
+
+        // Set texture parameters suitable for framebuffer attachments
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
+
+        glBindTexture(GL_TEXTURE_2D, 0);
+
+        VP_CORE_INFO("Empty texture created: ID={}, Size={}x{}", m_texture, m_Width, m_Height);
+    }
+
     Texture::~Texture()
     {
```

> [!NOTE]
> Passing `nullptr` as the last argument to `glTexImage2D` allocates GPU memory but doesn't upload any data. This is perfect for framebuffer attachments, which will be filled by rendering.

---

## Step 5: Create Render-to-Texture Demo

Let's create a simple demo in Sandbox that renders the scene to a texture. The GL constants (`GL_RGBA8` and others) reach the Sandbox through `VizEngine.h`, because `Texture.h` includes glad.

First add the member variables.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	std::shared_ptr<VizEngine::Mesh> m_PlaneMesh;

+	// Framebuffer for offscreen rendering
+	std::shared_ptr<VizEngine::Framebuffer> m_Framebuffer;
+	std::shared_ptr<VizEngine::Texture> m_FramebufferColor;
+	std::shared_ptr<VizEngine::Texture> m_FramebufferDepth;
+	bool m_ShowFramebufferTexture = true;
+
 	// Duck model assets (for spawning)
 	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
```

Create the framebuffer at the end of `OnCreate()`:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_DefaultLitShader = std::make_shared<VizEngine::Shader>("resources/shaders/defaultlit.shader");
+
+		// =========================================================================
+		// Create Framebuffer for offscreen rendering
+		// =========================================================================
+		int fbWidth = 800;
+		int fbHeight = 800;
+
+		// Create color attachment (RGBA8)
+		m_FramebufferColor = std::make_shared<VizEngine::Texture>(
+			fbWidth, fbHeight,
+			GL_RGBA8,           // Internal format
+			GL_RGBA,            // Format
+			GL_UNSIGNED_BYTE    // Data type
+		);
+
+		// Create depth attachment (Depth24)
+		m_FramebufferDepth = std::make_shared<VizEngine::Texture>(
+			fbWidth, fbHeight,
+			GL_DEPTH_COMPONENT24,   // Internal format
+			GL_DEPTH_COMPONENT,     // Format
+			GL_FLOAT                // Data type
+		);
+
+		// Create framebuffer and attach textures
+		m_Framebuffer = std::make_shared<VizEngine::Framebuffer>(fbWidth, fbHeight);
+		m_Framebuffer->AttachColorTexture(m_FramebufferColor, 0);
+		m_Framebuffer->AttachDepthTexture(m_FramebufferDepth);
+
+		// Verify framebuffer is complete
+		if (!m_Framebuffer->IsComplete())
+		{
+			VP_ERROR("Framebuffer is not complete!");
+			m_Framebuffer.reset();
+			m_ShowFramebufferTexture = false;
+		}
+		else
+		{
+			VP_INFO("Framebuffer created successfully: {}x{}", fbWidth, fbHeight);
+		}
 	}
```

In `OnRender()`, render to the framebuffer first, then to the screen:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		auto& renderer = engine.GetRenderer();

+		// A minimized window has no area, so there is nothing to draw
+		if (m_WindowWidth <= 0 || m_WindowHeight <= 0) return;
+
 		// Set light uniforms
 		m_DefaultLitShader->Bind();
...
 		m_DefaultLitShader->SetVec3("u_ViewPos", m_Camera.GetPosition());

-		// Clear and render
+		// =========================================================================
+		// Render to Framebuffer (offscreen)
+		// =========================================================================
+		if (m_Framebuffer && m_ShowFramebufferTexture)
+		{
+			// Use 1:1 aspect ratio for the 800x800 framebuffer
+			float windowAspect = static_cast<float>(m_WindowWidth) / static_cast<float>(m_WindowHeight);
+			m_Camera.SetAspectRatio(1.0f);
+
+			m_Framebuffer->Bind();
+			renderer.Clear(m_ClearColor);
+			m_Scene.Render(renderer, *m_DefaultLitShader, m_Camera);
+			m_Framebuffer->Unbind();
+
+			// Restore camera to window aspect ratio
+			m_Camera.SetAspectRatio(windowAspect);
+		}
+
+		// =========================================================================
+		// Render to Screen (default framebuffer)
+		// =========================================================================
+		// Restore viewport to window size
+		renderer.SetViewport(0, 0, m_WindowWidth, m_WindowHeight);
+
+		// Render scene to screen (same as framebuffer for demonstration)
 		renderer.Clear(m_ClearColor);
 		m_Scene.Render(renderer, *m_DefaultLitShader, m_Camera);
```

> [!IMPORTANT]
> We switch the camera aspect ratio between passes. The framebuffer is fixed at 800×800 (1:1), while the screen matches the window dimensions. Without this, resizing the window would stretch the framebuffer preview.

> [!NOTE]
> `renderer.SetViewport()` is the wrapper from Chapter 12. The Sandbox calls it instead of `glViewport()`, because all OpenGL calls stay inside the engine library.

---

## Step 6: Display Framebuffer Texture in ImGui

ImGui can display textures using `ImGui::Image()`. As with the other widgets, the Sandbox needs wrappers in `UIManager`.

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 		// Window helpers
 		void StartWindow(const std::string& windowName);
+		void StartFixedWindow(const std::string& windowName, float width, float height);
 		void EndWindow();
...
 		bool Selectable(const char* label, bool selected);

+		// Images
+		void Image(void* textureID, float width, float height);
+
 	private:
 		void Init(GLFWwindow* window);
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 	{
 		ImGui::Begin(windowName.c_str());
+	}
+
+	void UIManager::StartFixedWindow(const std::string& windowName, float width, float height)
+	{
+		ImGui::SetNextWindowSize(ImVec2(width, height), ImGuiCond_FirstUseEver);
+		ImGui::Begin(windowName.c_str(), nullptr, ImGuiWindowFlags_NoResize);
 	}
...
 	}

+	void UIManager::Image(void* textureID, float width, float height)
+	{
+		// OpenGL textures are bottom-left origin, but ImGui expects top-left.
+		// We flip the UV coordinates: ImVec2(0, 1) to ImVec2(1, 0).
+		ImGui::Image(textureID, ImVec2(width, height), ImVec2(0, 1), ImVec2(1, 0));
+	}
+
 	// =========================================================================
 	// Private Methods
```

> [!IMPORTANT]
> - `StartFixedWindow()` creates a non-resizable ImGui window, perfect for fixed-size framebuffer previews.
> - OpenGL textures are bottom-left origin, but ImGui expects top-left. We flip the UV coordinates: `ImVec2(0, 1)` to `ImVec2(1, 0)`.

Now add a panel in `OnImGuiRender()` that shows the offscreen render.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
+		// Framebuffer Texture Preview (toggle with F2)
+		// =========================================================================
+		if (m_ShowFramebufferTexture)
+		{
+			uiManager.StartFixedWindow("Offscreen Render", 360.0f, 420.0f);
+
+			if (m_FramebufferColor && m_Framebuffer)
+			{
+				// Image() takes the texture ID and the display size
+				unsigned int texID = m_FramebufferColor->GetID();
+
+				// Display at fixed size (framebuffer is 800x800, preview is 320x320)
+				float displaySize = 320.0f;
+				uiManager.Image(
+					reinterpret_cast<void*>(static_cast<uintptr_t>(texID)),
+					displaySize,
+					displaySize  // 1:1 aspect for square framebuffer
+				);
+
+				uiManager.Separator();
+				uiManager.Text("Framebuffer: %dx%d", m_Framebuffer->GetWidth(), m_Framebuffer->GetHeight());
+			}
+
+			uiManager.Checkbox("Show Preview", &m_ShowFramebufferTexture);
+			uiManager.EndWindow();
+		}
+
+		// =========================================================================
 		// Scene Objects Panel
 		// =========================================================================
```

Finally, add an **F2** toggle in `OnEvent()`. You need it to bring the panel back after you clear its **Show Preview** checkbox.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		);

-		// F1 toggles Engine Stats panel
+		// Panel hotkeys
 		dispatcher.Dispatch<VizEngine::KeyPressedEvent>(
 			[this](VizEngine::KeyPressedEvent& event) {
...
 					m_ShowEngineStats = !m_ShowEngineStats;
 					VP_INFO("Engine Stats: {}", m_ShowEngineStats ? "ON" : "OFF");
+					return true;  // Consumed
+				}
+				// F2 toggles Framebuffer Preview
+				if (event.GetKeyCode() == VizEngine::KeyCode::F2 && !event.IsRepeat())
+				{
+					m_ShowFramebufferTexture = !m_ShowFramebufferTexture;
+					VP_INFO("Framebuffer Preview: {}", m_ShowFramebufferTexture ? "ON" : "OFF");
 					return true;  // Consumed
 				}
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Framebuffer incomplete** | Missing attachment or wrong format | Call `IsComplete()` and check error message |
| **Black preview** | Scene drawn before `Bind()` | Ensure `Bind()` before rendering |
| **Black window** | Framebuffer still bound | Call `Unbind()` before the screen pass |
| **Texture not updating** | Rendering to wrong framebuffer | Verify `Bind()` is called before draw calls |
| **Scene fills only part of the window** | Viewport still has the framebuffer size | Call `SetViewport()` after `Unbind()` |
| **ImGui shows upside-down texture** | UV coordinates not flipped | Use `ImVec2(0,1)` to `ImVec2(1,0)` in `Image()` |
| **Dimensions mismatch warning** | Texture size ≠ framebuffer size | Create textures with same width/height as framebuffer |

---

## Framebuffer Formats

### Color Attachments

| Format | Channels | Bits per channel | Use Case |
|--------|----------|------------------|----------|
| `GL_RGBA8` | RGBA | 8 | Standard LDR rendering |
| `GL_RGBA16F` | RGBA | 16 (float) | HDR rendering (Part XI) |
| `GL_RGBA32F` | RGBA | 32 (float) | High precision (compute shaders) |
| `GL_RGB8` | RGB | 8 | No alpha needed |
| `GL_R32F` | R | 32 (float) | Single-channel data (e.g., distance fields) |

### Depth Attachments

| Format | Bits | Use Case |
|--------|------|----------|
| `GL_DEPTH_COMPONENT16` | 16 | Low-precision shadow maps |
| `GL_DEPTH_COMPONENT24` | 24 | Standard depth buffer |
| `GL_DEPTH_COMPONENT32F` | 32 (float) | High-precision depth (far view distances) |
| `GL_DEPTH24_STENCIL8` | 24 + 8 | Combined depth and stencil |

---

## Best Practices

### 1. Match Dimensions

Always create textures with the same dimensions as the framebuffer:

```cpp
int resolution = 1024;
auto framebuffer = std::make_shared<Framebuffer>(resolution, resolution);
auto colorTex = std::make_shared<Texture>(resolution, resolution, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE);
framebuffer->AttachColorTexture(colorTex);
```

### 2. Check Completeness

Always validate the framebuffer after attaching textures:

```cpp
if (!framebuffer->IsComplete())
{
    VP_ERROR("Framebuffer setup failed!");
    // Fall back to default framebuffer or skip offscreen pass
}
```

### 3. Unbind After Use

Always unbind the framebuffer when done rendering to it:

```cpp
framebuffer->Bind();
// ... render scene ...
framebuffer->Unbind();  // Return to default framebuffer
```

### 4. Restore Viewport

After unbinding, restore the viewport to match the window size:

```cpp
framebuffer->Unbind();
// Use tracked window dimensions (set via WindowResizeEvent - see Chapter 26)
renderer.SetViewport(0, 0, m_WindowWidth, m_WindowHeight);
```

---

## Step 7: Build and Run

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

1. **Build and run** the application
2. **Verify console** shows "Framebuffer created successfully"
3. **Check ImGui** "Offscreen Render" panel appears
4. **Observe texture** shows the same scene as the main window
5. **Resize window** → Main render adjusts, framebuffer texture stays fixed size
6. **Clear the checkbox** → Preview panel hides; **F2** brings it back

![Sandbox with the Offscreen Render panel on the left. The panel shows a small square picture of the same duck, cube and pyramid as the window behind it](../images/27-offscreen.png)

The small picture in the panel is `m_FramebufferColor`. It shows the same scene as the window, from the same camera. It is square, because the framebuffer has a size of 800x800, so it shows less at the sides than the window. The objects are not stretched in either of them.

---

## Milestone

**Chapter 27 Complete**

You have:
- Created a RAII `Framebuffer` class
- Implemented offscreen rendering to textures
- Added framebuffer completeness validation
- Displayed rendered texture in ImGui
- Established foundation for shadow mapping and post-processing

The framebuffer abstraction is the **foundation for all advanced rendering techniques**. In the next chapter, we'll extend our Texture class with configuration methods needed for advanced techniques.

---

## What's Next

In **Chapter 28: Advanced Texture Configuration**, we'll add filtering, wrap mode, and border color controls to our Texture class—essential for shadow mapping and other advanced techniques.

> **Next:** [Chapter 28: Advanced Texture Configuration](28_TextureParameters.md)

> **Previous:** [Chapter 26: Advanced Lifecycle](26_AdvancedLifecycle.md)

