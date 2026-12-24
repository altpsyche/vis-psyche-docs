\newpage

# Chapter 31: Skybox Rendering

Render immersive environment backgrounds using cubemap textures and specialized shader techniques.

---

## Introduction

In **Chapter 30**, you created a cubemap texture by converting an equirectangular HDR image. Now we'll use that cubemap to create a **skybox**—an environment cube that wraps around your scene, providing an immersive background.

**What is a Skybox?**
A skybox is a large cube textured with an environment map that:
- Surrounds the camera at all times
- Rotates with camera rotation (but not translation)
- Renders at infinite distance (always behind geometry)
- Provides visual context for the scene

This chapter focuses on the **rendering technique**, building directly on the cubemap you already created.

---

## What We're Building

By the end of this chapter, you'll have:

| Feature | Description |
|---------|-------------|
| **Skybox Shader** | Specialized vertex/fragment shader with depth trick |
| **Skybox Class** | Reusable renderer for cubemap backgrounds |
| **Camera Integration** | View matrix transformation for infinite distance illusion |
| **SandboxApp Integration** | Render the skybox with toggle controls |
| **Environment Mapping Preview** | Understanding how skyboxes enable reflections |

**End result**: A scene surrounded by a photorealistic environment that enhances immersion.

---

## Skybox Rendering Theory

### The Challenge

We want a textured cube that:
- **Surrounds** the camera (infinite distance illusion)
- **Rotates** with camera rotation (not translation)
- **Never gets closer** when you move forward

If we placed a normal cube in the scene, you would walk towards its walls—breaking the illusion of an infinite environment.

### The Solution: Two Key Techniques

#### 1. Remove Translation from View Matrix

**Normal view matrix** includes both rotation and translation:
```cpp
glm::mat4 view = camera.GetViewMatrix();  // Translation + Rotation
```

**Skybox view matrix** (rotation only):
```cpp
glm::mat4 viewNoTranslation = glm::mat4(glm::mat3(view));
```

**How this works:**
- `glm::mat3(view)` extracts the upper-left 3×3 matrix (rotation only)
- `glm::mat4(...)` converts back to 4×4 with translation = (0, 0, 0)
- Result: Skybox rotates with camera but never moves in space

#### 2. Render at Maximum Depth

We want the skybox to render **behind** all geometry. The depth trick forces it to the far plane:

```glsl
// In vertex shader
vec4 pos = u_Projection * viewNoTranslation * vec4(aPos, 1.0);
gl_Position = pos.xyww;  // Swizzle to set z = w
```

**Why `z = w`?**
- After perspective divide: `z/w = w/w = 1.0`
- Depth = 1.0 is the maximum depth value (far plane)
- All geometry (depth < 1.0) renders in front

### Render Order

**Option 1: Render Last** (used in this chapter):
```cpp
// Scene first
RenderScene();

// Skybox last, with depth writes disabled
glDepthMask(GL_FALSE);
RenderSkybox();
glDepthMask(GL_TRUE);
```

**Option 2: Render First**:
```cpp
RenderSkybox();
glClear(GL_DEPTH_BUFFER_BIT);  // Clear depth after skybox
RenderScene();
```

Option 1 is more common and efficient—skybox only renders where no geometry exists.

### Depth Function 

`Clear()` fills the depth buffer with 1.0. The skybox also has depth 1.0, and the default `GL_LESS` would reject it everywhere. We use `glDepthFunc(GL_LEQUAL)` to allow depth = 1.0 to pass the depth test:

```cpp
glDepthFunc(GL_LEQUAL);  // Allow z = 1.0 (skybox)
RenderSkybox();
glDepthFunc(GL_LESS);     // Restore default
```

---

## Step 1: Create Skybox Rendering Shader

This shader samples the cubemap and implements the depth trick.

**Create `VizEngine/src/resources/shaders/skybox.shader`:**

```glsl
#shader vertex
#version 460 core

layout(location = 0) in vec3 aPos;

out vec3 v_TexCoords;

uniform mat4 u_Projection;
uniform mat4 u_View;

void main()
{
    v_TexCoords = aPos;
    
    // Remove translation from view matrix (keep rotation only)
    mat4 viewNoTranslation = mat4(mat3(u_View));
    
    vec4 pos = u_Projection * viewNoTranslation * vec4(aPos, 1.0);
    
    // Set depth to maximum (far plane) so skybox renders behind everything
    gl_Position = pos.xyww;  // Equivalent to setting z = w
}


#shader fragment
#version 460 core

out vec4 FragColor;

in vec3 v_TexCoords;

uniform samplerCube u_Skybox;

void main()
{
    // Sample cubemap using 3D direction vector
    vec3 color = texture(u_Skybox, v_TexCoords).rgb;
    
    FragColor = vec4(color, 1.0);
}
```

> [!NOTE]
> **Depth Trick Explained**: `gl_Position = pos.xyww` swizzles the position to set `z = w`. After perspective divide (`z/w`), depth becomes 1.0 (maximum depth).

---

## Step 2: Update Build Configuration

Before implementing the Skybox class, add the new files to the build system.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/OpenGL/Texture.cpp
     src/VizEngine/OpenGL/glad.c
+    # Renderer
+    src/VizEngine/Renderer/Skybox.cpp
     src/VizEngine/OpenGL/Framebuffer.cpp
     src/VizEngine/OpenGL/CubemapUtils.cpp
...
     include/glad/glad.h
     include/KHR/khrplatform.h
+    # Renderer headers
+    src/VizEngine/Renderer/Skybox.h
     src/VizEngine/OpenGL/Framebuffer.h
     src/VizEngine/OpenGL/CubemapUtils.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/CubemapUtils.h"
+#include "VizEngine/Renderer/Skybox.h"

 // Core types
```

> [!NOTE]
> This creates a new `Renderer` category in the build system for rendering-related classes (as opposed to low-level OpenGL wrappers).

---

## Step 3: Create Skybox Class

Encapsulate skybox rendering logic in a reusable class.

**Create `VizEngine/src/VizEngine/Renderer/Skybox.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/Skybox.h

#pragma once

#include <memory>
#include "VizEngine/Core.h"

namespace VizEngine
{
	class Texture;
	class Shader;
	class VertexArray;
	class VertexBuffer;
	class Camera;

	/**
	 * Skybox renderer using cubemap textures.
	 * Renders an environment cube that follows camera rotation but not translation.
	 */
	class VizEngine_API Skybox
	{
	public:
		/**
		 * Create skybox from cubemap texture.
		 * @param cubemap Cubemap texture (must be GL_TEXTURE_CUBE_MAP)
		 */
		Skybox(std::shared_ptr<Texture> cubemap);
		~Skybox() = default;

		/**
		 * Render the skybox.
		 * Call this after rendering the opaque scene. It sets and restores the depth state itself.
		 * @param camera Camera for view/projection matrices
		 */
		void Render(const Camera& camera);

	private:
		std::shared_ptr<Texture> m_Cubemap;
		std::unique_ptr<VertexArray> m_VAO;
		std::unique_ptr<VertexBuffer> m_VBO;
		std::shared_ptr<Shader> m_Shader;

		void SetupMesh();
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/Skybox.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/Skybox.cpp

#include "Skybox.h"
#include "VizEngine/OpenGL/Texture.h"
#include "VizEngine/OpenGL/Shader.h"
#include "VizEngine/OpenGL/VertexArray.h"
#include "VizEngine/OpenGL/VertexBuffer.h"
#include "VizEngine/Core/Camera.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <glm.hpp>

#include <stdexcept>

namespace VizEngine
{
	Skybox::Skybox(std::shared_ptr<Texture> cubemap)
		: m_Cubemap(cubemap)
	{
		if (!m_Cubemap)
		{
			VP_CORE_ERROR("Skybox: Cubemap texture is null!");
			throw std::runtime_error("Skybox: Cannot create skybox with null cubemap");
		}

		if (!m_Cubemap->IsCubemap())
		{
			VP_CORE_ERROR("Skybox: Texture is not a cubemap!");
			throw std::runtime_error("Skybox: Cannot create skybox from non-cubemap texture");
		}

		// Load skybox shader
		m_Shader = std::make_shared<Shader>("resources/shaders/skybox.shader");

		// Setup cube mesh
		SetupMesh();

		VP_CORE_INFO("Skybox created");
	}

	void Skybox::SetupMesh()
	{
		// Cube vertices (positions only)
		// Skybox cube is centered at origin
		float skyboxVertices[] = {
			// Positions
			-1.0f,  1.0f, -1.0f,
			-1.0f, -1.0f, -1.0f,
			 1.0f, -1.0f, -1.0f,
			 1.0f, -1.0f, -1.0f,
			 1.0f,  1.0f, -1.0f,
			-1.0f,  1.0f, -1.0f,

			-1.0f, -1.0f,  1.0f,
			-1.0f, -1.0f, -1.0f,
			-1.0f,  1.0f, -1.0f,
			-1.0f,  1.0f, -1.0f,
			-1.0f,  1.0f,  1.0f,
			-1.0f, -1.0f,  1.0f,

			 1.0f, -1.0f, -1.0f,
			 1.0f, -1.0f,  1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f,  1.0f, -1.0f,
			 1.0f, -1.0f, -1.0f,

			-1.0f, -1.0f,  1.0f,
			-1.0f,  1.0f,  1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f, -1.0f,  1.0f,
			-1.0f, -1.0f,  1.0f,

			-1.0f,  1.0f, -1.0f,
			 1.0f,  1.0f, -1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f,  1.0f,  1.0f,
			-1.0f,  1.0f,  1.0f,
			-1.0f,  1.0f, -1.0f,

			-1.0f, -1.0f, -1.0f,
			-1.0f, -1.0f,  1.0f,
			 1.0f, -1.0f, -1.0f,
			 1.0f, -1.0f, -1.0f,
			-1.0f, -1.0f,  1.0f,
			 1.0f, -1.0f,  1.0f
		};

		// Create VBO
		m_VBO = std::make_unique<VertexBuffer>(skyboxVertices, sizeof(skyboxVertices));

		// Create VAO with layout
		VertexBufferLayout layout;
		layout.Push<float>(3);  // Position only

		m_VAO = std::make_unique<VertexArray>();
		m_VAO->LinkVertexBuffer(*m_VBO, layout);
	}

	void Skybox::Render(const Camera& camera)
	{
		glDepthFunc(GL_LEQUAL);  // Allow depth = 1.0 to pass
		glDepthMask(GL_FALSE);   // Skybox should not block other objects

		m_Shader->Bind();

		// Set uniforms
		m_Shader->SetMatrix4fv("u_View", camera.GetViewMatrix());
		m_Shader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());

		// Bind cubemap
		m_Cubemap->Bind(0);
		m_Shader->SetInt("u_Skybox", 0);

		// Render cube
		m_VAO->Bind();
		glDrawArrays(GL_TRIANGLES, 0, 36);

		// Restore depth settings
		glDepthMask(GL_TRUE);
		glDepthFunc(GL_LESS);
	}
}
```

> [!IMPORTANT]
> **Depth Function**: We set `glDepthFunc(GL_LEQUAL)` to allow fragments at exactly depth = 1.0 to pass the depth test. Then restore `GL_LESS` after rendering.

---

## Step 4: Integrate Skybox in SandboxApp

The Sandbox already converts the HDRI into `m_SkyboxCubemap` (Chapter 30). Now it creates a `Skybox` from it.

Add the member variables:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// Skybox
 	std::shared_ptr<VizEngine::Texture> m_SkyboxCubemap;
+	std::unique_ptr<VizEngine::Skybox> m_Skybox;
+	bool m_ShowSkybox = true;

 	// Duck model assets (for spawning)
```

In `OnCreate()`, create the skybox after the conversion. The constructor throws if the cubemap is null, so the check stays in front of it.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
-		// Create Cubemap from HDRI
+		// Create Skybox from HDRI
 		// =========================================================================
 		VP_INFO("Loading environment HDRI...");
...
 		if (!m_SkyboxCubemap)
 		{
-			VP_ERROR("Failed to create skybox cubemap");
+			VP_ERROR("Failed to create skybox cubemap - disabling skybox");
+			m_ShowSkybox = false;
+		}
+		else
+		{
+			m_Skybox = std::make_unique<VizEngine::Skybox>(m_SkyboxCubemap);
+			VP_INFO("Skybox ready!");
 		}
 	}
```

In `OnRender()`, draw the skybox after the scene, in the offscreen pass and in the screen pass:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			renderer.Clear(m_ClearColor);
 			m_Scene.Render(renderer, *m_DefaultLitShader, m_Camera);
+
+			// Skybox after the scene, before Unbind()
+			if (m_ShowSkybox && m_Skybox)
+			{
+				m_Skybox->Render(m_Camera);
+			}
+
 			m_Framebuffer->Unbind();
...
 		renderer.Clear(m_ClearColor);
 		m_Scene.Render(renderer, *m_DefaultLitShader, m_Camera);
+
+		// Skybox after the scene
+		if (m_ShowSkybox && m_Skybox)
+		{
+			m_Skybox->Render(m_Camera);
+		}
 	}
```

> [!NOTE]
> **Intentional Double Rendering:** The skybox is rendered **twice per frame**:
> 1. In the offscreen pass → appears in framebuffer texture (F2 preview)
> 2. In the screen pass → appears on screen
> 
> This ensures the skybox is visible in both the main window and the ImGui framebuffer preview.
> 
> **Performance Impact:** Negligible for a cube (12 triangles, 24 for both passes). The skybox shader is extremely lightweight. When the preview is hidden, the offscreen pass does not run at all.

In `OnImGuiRender()`, add a checkbox to the Skybox panel:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
-		// Skybox Panel
+		// Skybox Panel (toggle skybox with F4)
 		// =========================================================================
 		uiManager.StartWindow("Skybox");
+		uiManager.Checkbox("Show Skybox", &m_ShowSkybox);

 		if (m_SkyboxCubemap)
```

In `OnEvent()`, add an F4 toggle to the key handler, as for F1-F3:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		);

-		// Panel hotkeys
+		// Hotkeys
 		dispatcher.Dispatch<VizEngine::KeyPressedEvent>(
 			[this](VizEngine::KeyPressedEvent& event) {
...
 					m_ShowShadowMap = !m_ShowShadowMap;
 					VP_INFO("Shadow Map Preview: {}", m_ShowShadowMap ? "ON" : "OFF");
+					return true;  // Consumed
+				}
+				// F4 toggles Skybox
+				if (event.GetKeyCode() == VizEngine::KeyCode::F4 && !event.IsRepeat())
+				{
+					m_ShowSkybox = !m_ShowSkybox;
+					VP_INFO("Skybox: {}", m_ShowSkybox ? "ON" : "OFF");
 					return true;  // Consumed
 				}
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|-------------|
| **Black/white skybox** | HDR not loaded | Use `stbi_loadf()` not `stbi_load()`, check `GL_RGB16F` format |
| **Bright areas look flat and white** | HDR values above 1.0 are clipped on the screen | This is expected; tone mapping in Chapter 39 will fix this |
| **You can walk up to the skybox** | Translation not removed | Verify `mat4(mat3(u_View))` in shader |
| **Skybox missing** | Depth function wrong | Use `glDepthFunc(GL_LEQUAL)` during skybox render |
| **Seams between faces** | No filtering across the edges | Enable `GL_TEXTURE_CUBE_MAP_SEAMLESS` in `Engine::Init` (Chapter 30) |
| **Distorted conversion** | UV formula wrong | Check `atan(v.z, v.x)` and `asin(v.y)` order |
| **Slow conversion** | Converting every frame | Convert once in `OnCreate()`, cache result |
| **Compilation error** | Missing includes | Add `#include "VizEngine/Renderer/Skybox.h"` to `VizEngine.h` |
| **Cubemap shows solid color** | Face ordering wrong | Check `captureViews[]` matrices match face constants |

---

## Best Practices

> For HDR resolution guidelines, cubemap face resolution, memory calculations, and asset sources, see [Chapter 30: Best Practices](30_CubemapsAndHDR.md#best-practices).

### Skybox-Specific Tips

1. **Convert once**: Do equirect→cubemap conversion at load time, not every frame
2. **Cache converted cubemaps**: Save converted cubemaps to disk as binary or `.dds` files to avoid re-converting the HDRI on every launch
3. **Use mipmaps**: Generate mipmaps for cubemaps with `glGenerateMipmap(GL_TEXTURE_CUBE_MAP)`
4. **Resolution rule of thumb**: Use 512 for distant skyboxes, 1024 for normal use, 2048 only if the skybox is prominent
5. **Render last**: Rendering the skybox after scene geometry avoids overdraw on covered pixels

---

## Environment Mapping Preview

While this chapter focuses on skyboxes, cubemaps have another major use: **environment reflections**.

### Reflection on Surfaces

A metallic surface mirrors its surroundings. A shader can imitate that with one more cubemap lookup (a sketch, not a step for this chapter):

```glsl
// Calculate reflection direction
vec3 I = normalize(v_WorldPos - u_ViewPos);  // View direction
vec3 R = reflect(I, normal);                 // Reflection vector

// Sample environment map
vec3 reflection = texture(u_EnvironmentMap, R).rgb;

// Apply to metallic materials
vec3 color = mix(baseColor, reflection, metallic);
```

This reflects the sky, but not the other objects in the scene. It is also always perfectly sharp, even on a rough surface.

### Image-Based Lighting (IBL)

In **Chapter 38 (Image-Based Lighting)**, we'll use the HDRI to compute:
- **Diffuse irradiance**: Ambient lighting from environment
- **Specular pre-filtering**: Blurry reflections based on roughness

This makes objects lit by the environment itself, creating photorealistic lighting.

> **For now**: Just know that the HDRI and cubemap you created will be reused in upcoming chapters. That's why we use HDR format—it preserves lighting information.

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

1. **Build and run** the application
2. **Verify console logs**:
   - "HDR Texture loaded: ..."
   - "Converting equirectangular map to cubemap..."
   - "Cubemap conversion complete (with mipmaps)!"
   - "Skybox created"
3. **Observe skybox**: Should surround the scene with the environment
4. **Rotate camera**: Skybox rotates but never moves closer
5. **Move camera**: Skybox stays at infinite distance
6. **Toggle with F4**: Skybox appears/disappears
7. **Check ImGui**: The Skybox panel shows the cubemap resolution
8. **Check the preview**: The skybox also appears in the Offscreen Render panel (F2)
9. **Performance**: Conversion should happen once at startup (< 1 second)

| Before (Chapter 30) | After |
|---|---|
| ![Duck, cube and pyramid on the marble floor in front of a plain dark blue background](../images/31-no-skybox.png) | ![The same view with the skybox: a pink and purple evening sky behind the objects](../images/31-skybox.png) |

The plain clear color is gone, and the evening sky fills the background. It gets white on the left, near the sun. These values are above 1.0, and the screen cannot show them yet.

![The scene from the other side: the duck looks toward the camera, in front of a purple sky with a few dark clouds](../images/31-skybox-other-side.png)

This is the same scene from the opposite side. The camera looks away from the sun here, so another part of the sky appears, with a few clouds.

---

## Milestone

**Chapter 31 Complete - Skybox Rendering**

You have:
- Created specialized skybox shader with view matrix transformation
- Implemented depth trick for far-plane rendering
- Built reusable `Skybox` class for environment rendering
- Integrated skybox in SandboxApp with toggle controls
- Rendered immersive environments with cubemap textures
- Understood how cubemaps enable reflections and IBL
- Applied camera-following technique (rotation only, no translation)

Your scenes now have **immersive skybox backgrounds** that establish atmosphere and prepare for PBR reflections. The cubemap you created in Chapter 30 is now actively rendering!

---

## What's Next

In **Chapter 32: Depth & Stencil Testing**, we'll explore depth functions, stencil buffers, and techniques like object outlines and mirrors—foundational OpenGL techniques for production rendering.

> **Next:** [Chapter 32: Depth & Stencil Testing](32_DepthStencilTesting.md)

> **Previous:** [Chapter 30: Cubemaps and HDR](30_CubemapsAndHDR.md)

> **Index:** [Table of Contents](INDEX.md)


