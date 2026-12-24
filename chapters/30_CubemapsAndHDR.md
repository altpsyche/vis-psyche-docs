\newpage

# Chapter 30: Cubemaps and HDR Environment Maps

Convert equirectangular HDR images to cubemap textures using modern shader-based workflow.

---

## Introduction

Every 3D scene needs a background. Until now, we've rendered against a solid color (the clear color). This works for simple demos, but real 3D environments need **context**—a sense of place.

**Skyboxes** solve this by wrapping the scene in an environment that gives the illusion of infinite space. Look in any direction, and you see the environment extending to the horizon.

A skybox needs a **cubemap**: a texture with six faces, one for each direction. This chapter builds that cubemap from an HDR image. **Chapter 31** then draws it around the scene.

### Why Skyboxes Matter

| Benefit | Impact |
|---------|--------|
| **Immersion** | Outdoor scenes feel vast; indoor scenes feel enclosed |
| **Visual context** | Establishes time of day, weather, location |
| **Lighting reference** | Provides ambient environment (preview of IBL in Chapter 38) |
| **Fills gaps** | No empty space where geometry ends |
| **Professionalism** | Every modern game uses skyboxes |

### Real-World Examples

- **Outdoor scenes**: Sky, clouds, mountains, sun
- **Indoor scenes**: Ceiling, walls, distant architecture  
- **Space games**: Stars, nebulae, planets
- **Abstract environments**: Procedural patterns, artistic designs

---

## What We're Building

By the end of this chapter, you'll have:

| Feature | Description |
|---------|-------------|
| **HDR Loading** | Load `.hdr` equirectangular environment maps with `stbi_loadf()` |
| **Cubemap Conversion** | Convert equirectangular maps to cubemaps using shaders and framebuffers |
| **Asset Integration** | Load a free HDRI asset from polyhaven.com |
| **ImGui Panel** | Show the size of the converted cubemap |

**End result**: A cubemap in GPU memory, ready for the skybox in Chapter 31. The picture on the screen does not change yet.

---

## Cubemap Theory

### What is a Cubemap?

A **cubemap** is a special OpenGL texture type (`GL_TEXTURE_CUBE_MAP`) consisting of **6 square 2D textures** arranged as the faces of a cube:

```
        +---+
        | Y+|  Top
    +---+---+---+---+
    | X-| Z+| X+| Z-|  Left, Front, Right, Back
    +---+---+---+---+
        | Y-|  Bottom
        +---+
```

**OpenGL Face Constants:**
- `GL_TEXTURE_CUBE_MAP_POSITIVE_X` (+X, right)
- `GL_TEXTURE_CUBE_MAP_NEGATIVE_X` (-X, left)
- `GL_TEXTURE_CUBE_MAP_POSITIVE_Y` (+Y, top)
- `GL_TEXTURE_CUBE_MAP_NEGATIVE_Y` (-Y, bottom)
- `GL_TEXTURE_CUBE_MAP_POSITIVE_Z` (+Z, front)
- `GL_TEXTURE_CUBE_MAP_NEGATIVE_Z` (-Z, back)

### Cubemap Sampling

Unlike regular 2D textures (sampled with UV coordinates), cubemaps are sampled with a **3D direction vector**:

```glsl
// 2D texture sampling (regular textures)
vec4 color = texture(u_Texture2D, vec2(u, v));

// Cubemap sampling (direction vector)
vec4 color = texture(u_Cubemap, vec3(x, y, z));
```

**How it works:**
1. Start at the cube's center
2. Cast a ray in the direction `(x, y, z)`
3. Sample the texel where the ray hits a cube face

This makes cubemaps perfect for **environment mapping**—use the view direction to sample the environment.

---

## Equirectangular to Cubemap Conversion

### Why Not Load 6 Images?

**Traditional approach** (not used in this chapter):
- Load 6 separate image files (`right.png`, `left.png`, etc.)
- Manually match them to cube faces
- Hard to find matching sets
- Cumbersome asset management

**Modern approach** (used in this chapter):
- Load 1 equirectangular HDR image (`.hdr` file)
- Convert to cubemap using a shader
- Industry standard (Unreal, Unity, Blender all use this)
- Abundant free HDR assets (polyhaven.com)
- Preserves HDR data for PBR lighting (Part XI, Chapters 36-42)

### Equirectangular Projection

An **equirectangular map** is a 2D image that represents a 360° sphere, like a world map:

```
Equirectangular (2D image)        Sphere (3D)           Cubemap (6 faces)
┌─────────────────────┐              ╭─╮                  +---+
│                     │             │   │                 | Y+|
│    Environment      │    →       │  ●  │        →   +---+---+---+---+
│     (360° × 180°)   │             │   │           | X-| Z+| X+| Z-|
└─────────────────────┘              ╰─╯            +---+---+---+---+
   2:1 aspect ratio               Lat/Long              | Y-|
                                                         +---+
```

**Conversion process:**

```mermaid
flowchart TD
    hdr["HDR file"] --> source["Texture(filepath, true)"]
    source --> attach
    subgraph convert["CubemapUtils::EquirectangularToCubemap(), for each of the 6 faces"]
        attach["Attach the face to the framebuffer"] --> draw["Draw a cube from its center, looking in the direction of the face"]
        draw --> uv["Fragment shader: turn the direction of the pixel into UV coordinates"]
        uv --> sample["Sample the HDR texture and write the color to the face"]
    end
    sample --> mips["After the last face: glGenerateMipmap()"]
    mips --> cubemap[("m_SkyboxCubemap")]
```

This is a **one-time** operation done at load time, not every frame.

---

## Step 1: Add HDR Texture Loading Support

Standard image loading (`stbi_load()`) gives 8 bits per channel, so colors stay in [0, 1]. **HDR images** store floating-point values beyond 1.0 (bright light sources, sky).

### Update Texture.h

Add support for HDR loading.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
          */
         Texture(int width, int height, unsigned int internalFormat, unsigned int format, unsigned int dataType);
+
+        /**
+         * Load HDR equirectangular image (for environment maps).
+         * Uses stbi_loadf for floating-point data.
+         * @param filepath Path to .hdr file
+         * @param isHDR Set to true to load as HDR (GL_RGB16F)
+         */
+        Texture(const std::string& filepath, bool isHDR);

         ~Texture();
...
         inline int GetHeight() const { return m_Height; }
         inline unsigned int GetID() const { return m_texture; }
+        inline bool IsCubemap() const { return m_IsCubemap; }
+        inline bool IsHDR() const { return m_IsHDR; }

     private:
...
         unsigned char* m_LocalBuffer;
         int m_Width, m_Height, m_BPP;
+        bool m_IsCubemap = false;
+        bool m_IsHDR = false;
     };
```

### Update Texture.cpp

Implement HDR loading.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     }

+    Texture::Texture(const std::string& filepath, bool isHDR)
+        : m_texture(0), m_FilePath(filepath), m_LocalBuffer(nullptr),
+          m_Width(0), m_Height(0), m_BPP(0), m_IsHDR(isHDR)
+    {
+        // stb_image loads the top row first, OpenGL expects the bottom row first (flag reset at the end)
+        stbi_set_flip_vertically_on_load(1);
+
+        if (m_IsHDR)
+        {
+            // Load HDR image (floating-point data)
+            float* hdrData = stbi_loadf(filepath.c_str(), &m_Width, &m_Height, &m_BPP, 0);
+
+            if (hdrData)
+            {
+                glGenTextures(1, &m_texture);
+                glBindTexture(GL_TEXTURE_2D, m_texture);
+
+                // Upload as 16-bit float texture (GL_RGB16F)
+                glTexImage2D(
+                    GL_TEXTURE_2D,
+                    0,                  // Mipmap level
+                    GL_RGB16F,          // Internal format (HDR)
+                    m_Width,
+                    m_Height,
+                    0,                  // Border
+                    GL_RGB,             // Format
+                    GL_FLOAT,           // Data type
+                    hdrData
+                );
+
+                // Set texture parameters
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
+
+                VP_CORE_INFO("HDR Texture loaded: {} ({}x{}, {} channels)", filepath, m_Width, m_Height, m_BPP);
+
+                stbi_image_free(hdrData);
+            }
+            else
+            {
+                VP_CORE_ERROR("Failed to load HDR texture: {}", filepath);
+            }
+        }
+        else
+        {
+            // Regular LDR loading (delegate to existing logic)
+            // Unlike Texture(filepath): no mipmaps, and clamped at the edges
+            unsigned char* data = stbi_load(filepath.c_str(), &m_Width, &m_Height, &m_BPP, 4);
+
+            if (data)
+            {
+                glGenTextures(1, &m_texture);
+                glBindTexture(GL_TEXTURE_2D, m_texture);
+
+                glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, m_Width, m_Height, 0, GL_RGBA, GL_UNSIGNED_BYTE, data);
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
+                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
+
+                VP_CORE_INFO("LDR Texture loaded: {} ({}x{}, {} channels)", filepath, m_Width, m_Height, m_BPP);
+
+                stbi_image_free(data);
+            }
+            else
+            {
+                VP_CORE_ERROR("Failed to load LDR texture: {}", filepath);
+            }
+        }
+
+        stbi_set_flip_vertically_on_load(0);
+        glBindTexture(GL_TEXTURE_2D, 0);
+    }
+
     Texture::~Texture()
     {
```

With `isHDR` set to `false`, this constructor loads a normal image, but not with the same settings as `Texture(filepath)`: it creates no mipmaps, and it clamps the texture at its edges. Use `Texture(filepath)` for the surfaces of objects.

As in the other file constructor, the flip flag goes back to 0 at the end. It is global in stb_image, and glTF images must not be flipped.

The class has two new members, so the move constructor and the move assignment must carry them too. Without this, a moved cubemap would be bound as a 2D texture.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
         , m_Height(other.m_Height)
         , m_BPP(other.m_BPP)
+        , m_IsCubemap(other.m_IsCubemap)
+        , m_IsHDR(other.m_IsHDR)
     {
         other.m_texture = 0;
         other.m_LocalBuffer = nullptr;
+        other.m_IsCubemap = false;
+        other.m_IsHDR = false;
     }
...
             m_Height = other.m_Height;
             m_BPP = other.m_BPP;
+            m_IsCubemap = other.m_IsCubemap;
+            m_IsHDR = other.m_IsHDR;

             other.m_texture = 0;
             other.m_LocalBuffer = nullptr;
+            other.m_IsCubemap = false;
+            other.m_IsHDR = false;
         }
         return *this;
```

> [!NOTE]
> **HDR Format Choice**: `GL_RGB16F` is 16-bit floating-point per channel. This preserves HDR range while using less memory than `GL_RGB32F`. For skyboxes, 16-bit is sufficient.

---

## Step 2: Create Empty Cubemap Texture Constructor

We need to create empty cubemap textures for the conversion target.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
          */
         Texture(const std::string& filepath, bool isHDR);
+
+        /**
+         * Create an empty cubemap texture.
+         * @param resolution Resolution per face (e.g., 512, 1024)
+         * @param isHDR Use HDR format (GL_RGB16F) or LDR (GL_RGB8)
+         */
+        Texture(int resolution, bool isHDR);

         ~Texture();
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     }

+    Texture::Texture(int resolution, bool isHDR)
+        : m_texture(0), m_FilePath("cubemap"), m_LocalBuffer(nullptr),
+          m_Width(resolution), m_Height(resolution), m_BPP(3),
+          m_IsCubemap(true), m_IsHDR(isHDR)
+    {
+        glGenTextures(1, &m_texture);
+        glBindTexture(GL_TEXTURE_CUBE_MAP, m_texture);
+
+        // Allocate storage for all 6 faces
+        GLenum internalFormat = isHDR ? GL_RGB16F : GL_RGB8;
+        GLenum format = GL_RGB;
+        GLenum type = isHDR ? GL_FLOAT : GL_UNSIGNED_BYTE;
+
+        for (unsigned int i = 0; i < 6; ++i)
+        {
+            glTexImage2D(
+                GL_TEXTURE_CUBE_MAP_POSITIVE_X + i,  // Face target
+                0,                                    // Mipmap level
+                internalFormat,
+                m_Width,
+                m_Height,
+                0,                                    // Border
+                format,
+                type,
+                nullptr                               // No data (allocate empty)
+            );
+        }
+
+        // Set texture parameters
+        glTexParameteri(GL_TEXTURE_CUBE_MAP, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
+        glTexParameteri(GL_TEXTURE_CUBE_MAP, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
+        glTexParameteri(GL_TEXTURE_CUBE_MAP, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
+        glTexParameteri(GL_TEXTURE_CUBE_MAP, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
+        glTexParameteri(GL_TEXTURE_CUBE_MAP, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE);
+
+        glBindTexture(GL_TEXTURE_CUBE_MAP, 0);
+
+        VP_CORE_INFO("Empty cubemap created: {}x{} per face ({})",
+            m_Width, m_Height, isHDR ? "HDR" : "LDR");
+    }
+
     Texture::~Texture()
     {
```

> [!IMPORTANT]
> Cubemaps use `GL_TEXTURE_CUBE_MAP` as the target and have a **wrap mode for R** (third texture coordinate). Always set all three wrap modes (S, T, R).

### Update Bind() and Unbind() for Cubemaps

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     {
         glActiveTexture(GL_TEXTURE0 + slot);
-        glBindTexture(GL_TEXTURE_2D, m_texture);
+
+        if (m_IsCubemap)
+            glBindTexture(GL_TEXTURE_CUBE_MAP, m_texture);
+        else
+            glBindTexture(GL_TEXTURE_2D, m_texture);
     }

     void Texture::Unbind() const
     {
-        glBindTexture(GL_TEXTURE_2D, 0);
+        if (m_IsCubemap)
+            glBindTexture(GL_TEXTURE_CUBE_MAP, 0);
+        else
+            glBindTexture(GL_TEXTURE_2D, 0);
     }
```

### Update Parameter Methods for Cubemaps

Since cubemaps use `GL_TEXTURE_CUBE_MAP` instead of `GL_TEXTURE_2D`, we must update our configuration methods to bind the correct target.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     void Texture::SetFilter(unsigned int minFilter, unsigned int magFilter)
     {
-        glBindTexture(GL_TEXTURE_2D, m_texture);
-        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, minFilter);
-        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, magFilter);
-        glBindTexture(GL_TEXTURE_2D, 0);
+        GLenum target = m_IsCubemap ? GL_TEXTURE_CUBE_MAP : GL_TEXTURE_2D;
+        glBindTexture(target, m_texture);
+        glTexParameteri(target, GL_TEXTURE_MIN_FILTER, minFilter);
+        glTexParameteri(target, GL_TEXTURE_MAG_FILTER, magFilter);
+        glBindTexture(target, 0);
     }

     void Texture::SetWrap(unsigned int sWrap, unsigned int tWrap)
     {
-        glBindTexture(GL_TEXTURE_2D, m_texture);
-        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, sWrap);
-        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, tWrap);
-        glBindTexture(GL_TEXTURE_2D, 0);
+        GLenum target = m_IsCubemap ? GL_TEXTURE_CUBE_MAP : GL_TEXTURE_2D;
+        glBindTexture(target, m_texture);
+        glTexParameteri(target, GL_TEXTURE_WRAP_S, sWrap);
+        glTexParameteri(target, GL_TEXTURE_WRAP_T, tWrap);
+        glBindTexture(target, 0);
     }

     void Texture::SetBorderColor(const float color[4])
     {
-        glBindTexture(GL_TEXTURE_2D, m_texture);
-        glTexParameterfv(GL_TEXTURE_2D, GL_TEXTURE_BORDER_COLOR, color);
-        glBindTexture(GL_TEXTURE_2D, 0);
+        GLenum target = m_IsCubemap ? GL_TEXTURE_CUBE_MAP : GL_TEXTURE_2D;
+        glBindTexture(target, m_texture);
+        glTexParameterfv(target, GL_TEXTURE_BORDER_COLOR, color);
+        glBindTexture(target, 0);
     }
```

### Filter Across the Face Edges

`GL_LINEAR` blends neighboring texels, but by default it stops at the edge of a cube face. That leaves a visible line between two faces. OpenGL can filter across the edges for all cubemaps; the engine turns this on once, at startup.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
 		glEnable(GL_DEPTH_TEST);
+		glEnable(GL_TEXTURE_CUBE_MAP_SEAMLESS);  // Filter across cubemap face edges

 		// Wire event callback
```

---

## Step 3: Create Equirectangular-to-Cubemap Shader

We draw a cube around the origin. For each pixel, this shader takes the direction from the center to that pixel, turns it into UV coordinates of the equirectangular image, and reads the color there.

**Create `VizEngine/src/resources/shaders/equirect_to_cube.shader`:**

```glsl
#shader vertex
#version 460 core

layout(location = 0) in vec3 aPos;

out vec3 v_WorldPos;

uniform mat4 u_Projection;
uniform mat4 u_View;

void main()
{
    v_WorldPos = aPos;
    gl_Position = u_Projection * u_View * vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

in vec3 v_WorldPos;

uniform sampler2D u_EquirectangularMap;

// Constants for spherical coordinate normalization
const float INV_TWO_PI = 0.1591549;  // 1 / (2π)
const float INV_PI = 0.3183099;      // 1 / π

// Convert 3D direction vector to equirectangular UV coordinates
vec2 SampleSphericalMap(vec3 v)
{
    // Inverse of spherical coordinates
    // atan(z, x) gives angle in XZ plane (longitude)
    // asin(y) gives angle from equator (latitude)
    vec2 uv = vec2(atan(v.z, v.x), asin(v.y));
    
    // Normalize from [-π, π] × [-π/2, π/2] to [0, 1] × [0, 1]
    uv *= vec2(INV_TWO_PI, INV_PI);
    uv += 0.5;
    
    return uv;
}

void main()
{
    // Convert fragment's 3D position to spherical UV
    vec2 uv = SampleSphericalMap(normalize(v_WorldPos));
    
    // Sample equirectangular map
    vec3 color = texture(u_EquirectangularMap, uv).rgb;
    
    FragColor = vec4(color, 1.0);
}
```

> [!NOTE]
> **Spherical coordinate math**:
> - `atan(z, x)` gives horizontal angle (longitude): [-π, π]
> - `asin(y)` gives vertical angle (latitude): [-π/2, π/2]
> - We normalize these ranges to [0, 1] for texture sampling

---

## Step 4: Update Build Configuration

Add the new files to the build system.

In the `VIZENGINE_SOURCES` section (OpenGL subsection), add:

```cmake
    src/VizEngine/OpenGL/CubemapUtils.cpp
```

In the `VIZENGINE_HEADERS` section (OpenGL headers subsection), add:

```cmake
    src/VizEngine/OpenGL/CubemapUtils.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/OpenGL/Framebuffer.h"
+#include "VizEngine/OpenGL/CubemapUtils.h"

 // Core types
```

> [!IMPORTANT]
> **Build System Integration**: Every new `.cpp` file must be added to `CMakeLists.txt` for the build to succeed. Every public header should be added to `VizEngine.h` for easy access by applications.

---

## Step 5: Create Cubemap Conversion Utility

This utility renders the equirectangular map to each cubemap face.

**Create `VizEngine/src/VizEngine/OpenGL/CubemapUtils.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/CubemapUtils.h

#pragma once

#include <memory>
#include "VizEngine/Core.h"

namespace VizEngine
{
	class Texture;

	/**
	 * Utilities for cubemap texture operations.
	 */
	class VizEngine_API CubemapUtils
	{
	public:
		/**
		 * Convert equirectangular HDR texture to cubemap.
		 * Renders the equirectangular map to 6 cubemap faces using a shader.
		 * This is a one-time conversion operation.
		 * @param equirectangularMap Source HDR texture (2:1 aspect ratio)
		 * @param resolution Resolution per cubemap face (e.g., 512, 1024)
		 * @return Cubemap texture ready for use in skybox or IBL
		 */
		static std::shared_ptr<Texture> EquirectangularToCubemap(
			std::shared_ptr<Texture> equirectangularMap,
			int resolution
		);
	};
}
```

**Create `VizEngine/src/VizEngine/OpenGL/CubemapUtils.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/CubemapUtils.cpp

#include "CubemapUtils.h"
#include "Texture.h"
#include "Shader.h"
#include "Framebuffer.h"
#include "VertexArray.h"
#include "VertexBuffer.h"
#include "VizEngine/Log.h"

#include <glad/glad.h>
#include <glm.hpp>
#include <gtc/matrix_transform.hpp>

#include <exception>

namespace
{
	// The Shader constructor throws on failure. Return null instead, so the caller can continue without a cubemap
	std::shared_ptr<VizEngine::Shader> LoadShader(const char* path)
	{
		try
		{
			return std::make_shared<VizEngine::Shader>(path);
		}
		catch (const std::exception& e)
		{
			VP_CORE_ERROR("CubemapUtils: {}", e.what());
			return nullptr;
		}
	}
}

namespace VizEngine
{
	std::shared_ptr<Texture> CubemapUtils::EquirectangularToCubemap(
		std::shared_ptr<Texture> equirectangularMap,
		int resolution)
	{
		if (!equirectangularMap)
		{
			VP_CORE_ERROR("Cubemap conversion: Input texture is null!");
			return nullptr;
		}

		// A Texture whose file failed to load still exists, but has no OpenGL texture
		if (equirectangularMap->GetID() == 0)
		{
			VP_CORE_ERROR("Cubemap conversion: Input texture failed to load!");
			return nullptr;
		}

		// Validate resolution bounds
		if (resolution <= 0 || resolution > 8192)
		{
			VP_CORE_ERROR("Cubemap conversion: Invalid resolution {} (must be 1-8192)", resolution);
			return nullptr;
		}

		VP_CORE_INFO("Converting equirectangular map to cubemap ({}x{} per face)...", resolution, resolution);

		// Create empty cubemap texture
		auto cubemap = std::make_shared<Texture>(resolution, equirectangularMap->IsHDR());
		if (!cubemap)
		{
			VP_CORE_ERROR("Cubemap conversion: Failed to create cubemap texture (resolution: {}x{})", resolution, resolution);
			return nullptr;
		}

		// Create framebuffer for rendering to cubemap faces
		auto framebuffer = std::make_shared<Framebuffer>(resolution, resolution);

		if (!framebuffer)
		{
			VP_CORE_ERROR("Cubemap conversion: Failed to create framebuffer");
			return nullptr;
		}

		// Create depth renderbuffer (we don't need to sample it)
		unsigned int rbo;
		glGenRenderbuffers(1, &rbo);
		if (rbo == 0)
		{
			VP_CORE_ERROR("Cubemap conversion: Failed to generate renderbuffer");
			return nullptr;
		}

		glBindRenderbuffer(GL_RENDERBUFFER, rbo);
		glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, resolution, resolution);
		glBindRenderbuffer(GL_RENDERBUFFER, 0);

		// Save the current viewport first, because Bind() changes it
		GLint prevViewport[4];
		glGetIntegerv(GL_VIEWPORT, prevViewport);

		// Attach depth renderbuffer to framebuffer
		framebuffer->Bind();
		glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, rbo);

		// Verify framebuffer usability (at least depth attached)
		if (!framebuffer->IsComplete())
		{
			VP_CORE_ERROR("Cubemap conversion: Framebuffer incomplete after depth attachment");
			glDeleteRenderbuffers(1, &rbo);
			glViewport(prevViewport[0], prevViewport[1], prevViewport[2], prevViewport[3]);
			return nullptr;
		}

		// Load conversion shader
		auto shader = LoadShader("resources/shaders/equirect_to_cube.shader");
		if (!shader)
		{
			VP_CORE_ERROR("Cubemap conversion: Failed to load shader 'resources/shaders/equirect_to_cube.shader'");
			glDeleteRenderbuffers(1, &rbo);
			glViewport(prevViewport[0], prevViewport[1], prevViewport[2], prevViewport[3]);
			return nullptr;
		}

		// Projection matrix (90° FOV to cover each face exactly)
		glm::mat4 captureProjection = glm::perspective(glm::radians(90.0f), 1.0f, 0.1f, 10.0f);

		// View matrices for each cubemap face
		glm::mat4 captureViews[] = {
			glm::lookAt(glm::vec3(0.0f), glm::vec3( 1.0f,  0.0f,  0.0f), glm::vec3(0.0f, -1.0f,  0.0f)),  // +X
			glm::lookAt(glm::vec3(0.0f), glm::vec3(-1.0f,  0.0f,  0.0f), glm::vec3(0.0f, -1.0f,  0.0f)),  // -X
			glm::lookAt(glm::vec3(0.0f), glm::vec3( 0.0f,  1.0f,  0.0f), glm::vec3(0.0f,  0.0f,  1.0f)),  // +Y
			glm::lookAt(glm::vec3(0.0f), glm::vec3( 0.0f, -1.0f,  0.0f), glm::vec3(0.0f,  0.0f, -1.0f)),  // -Y
			glm::lookAt(glm::vec3(0.0f), glm::vec3( 0.0f,  0.0f,  1.0f), glm::vec3(0.0f, -1.0f,  0.0f)),  // +Z
			glm::lookAt(glm::vec3(0.0f), glm::vec3( 0.0f,  0.0f, -1.0f), glm::vec3(0.0f, -1.0f,  0.0f))   // -Z
		};

		// Cube vertices (positions only, triangles are counter-clockwise seen from the outside)
		float cubeVertices[] = {
			// Positions
			-1.0f, -1.0f, -1.0f,
			 1.0f,  1.0f, -1.0f,
			 1.0f, -1.0f, -1.0f,
			 1.0f,  1.0f, -1.0f,
			-1.0f, -1.0f, -1.0f,
			-1.0f,  1.0f, -1.0f,

			-1.0f, -1.0f,  1.0f,
			 1.0f, -1.0f,  1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f,  1.0f,  1.0f,
			-1.0f,  1.0f,  1.0f,
			-1.0f, -1.0f,  1.0f,

			-1.0f,  1.0f,  1.0f,
			-1.0f,  1.0f, -1.0f,
			-1.0f, -1.0f, -1.0f,
			-1.0f, -1.0f, -1.0f,
			-1.0f, -1.0f,  1.0f,
			-1.0f,  1.0f,  1.0f,

			 1.0f,  1.0f,  1.0f,
			 1.0f, -1.0f, -1.0f,
			 1.0f,  1.0f, -1.0f,
			 1.0f, -1.0f, -1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f, -1.0f,  1.0f,

			-1.0f, -1.0f, -1.0f,
			 1.0f, -1.0f, -1.0f,
			 1.0f, -1.0f,  1.0f,
			 1.0f, -1.0f,  1.0f,
			-1.0f, -1.0f,  1.0f,
			-1.0f, -1.0f, -1.0f,

			-1.0f,  1.0f, -1.0f,
			 1.0f,  1.0f,  1.0f,
			 1.0f,  1.0f, -1.0f,
			 1.0f,  1.0f,  1.0f,
			-1.0f,  1.0f, -1.0f,
			-1.0f,  1.0f,  1.0f
		};

		// Setup cube VAO/VBO
		auto cubeVBO = std::make_shared<VertexBuffer>(cubeVertices, static_cast<unsigned int>(sizeof(cubeVertices)));
		VertexBufferLayout layout;
		layout.Push<float>(3);  // Position

		auto cubeVAO = std::make_shared<VertexArray>();
		cubeVAO->LinkVertexBuffer(*cubeVBO, layout);

		// Bind shader and equirectangular map
		shader->Bind();
		shader->SetMatrix4fv("u_Projection", captureProjection);
		equirectangularMap->Bind(0);
		shader->SetInt("u_EquirectangularMap", 0);

		glViewport(0, 0, resolution, resolution);
		framebuffer->Bind();

		// Render to each cubemap face
		for (unsigned int i = 0; i < 6; ++i)
		{
			shader->SetMatrix4fv("u_View", captureViews[i]);

			// Attach current cubemap face to framebuffer
			glFramebufferTexture2D(
				GL_FRAMEBUFFER,
				GL_COLOR_ATTACHMENT0,
				GL_TEXTURE_CUBE_MAP_POSITIVE_X + i,
				cubemap->GetID(),
				0  // Mipmap level
			);

			// Verify framebuffer is complete after attachment
			if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE)
			{
				VP_CORE_ERROR("Cubemap conversion: FBO incomplete for face {}", i);
				glDeleteRenderbuffers(1, &rbo);
				glViewport(prevViewport[0], prevViewport[1], prevViewport[2], prevViewport[3]);
				return nullptr;
			}

			glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);

			// Render cube
			cubeVAO->Bind();
			glDrawArrays(GL_TRIANGLES, 0, 36);
		}

		framebuffer->Unbind();

		// Restore previous viewport
		glViewport(prevViewport[0], prevViewport[1], prevViewport[2], prevViewport[3]);

		// Generate mipmaps for the cubemap (improves quality and required for IBL)
		glBindTexture(GL_TEXTURE_CUBE_MAP, cubemap->GetID());
		glTexParameteri(GL_TEXTURE_CUBE_MAP, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
		glGenerateMipmap(GL_TEXTURE_CUBE_MAP);
		glBindTexture(GL_TEXTURE_CUBE_MAP, 0);

		// Cleanup
		glDeleteRenderbuffers(1, &rbo);

		VP_CORE_INFO("Cubemap conversion complete (with mipmaps)!");

		return cubemap;
	}
}
```

> [!IMPORTANT]
> **View Matrix Setup**: Each `lookAt()` matrix faces a cube direction:
> - First parameter: origin (always vec3(0))
> - Second parameter: look direction (+X, -X, +Y, -Y, +Z, -Z)
> - Third parameter: up vector. OpenGL stores each cubemap face with its own orientation, and these up vectors match it. For +Y and -Y it also must not be parallel to the look direction

---

## Step 6: Get an HDRI

We use **"Qwantani Dusk 2 Puresky"** from Poly Haven, in the 2K HDR version. It is free (CC0). Download it from the engine repository:

```bash
# Windows (PowerShell)
mkdir VizEngine\src\resources\textures\environments
curl.exe -L -o VizEngine\src\resources\textures\environments\qwantani_dusk_2_puresky_2k.hdr https://github.com/altpsyche/vis-psyche/raw/main/VizEngine/src/resources/textures/environments/qwantani_dusk_2_puresky_2k.hdr

# Linux
mkdir -p VizEngine/src/resources/textures/environments
curl -L -o VizEngine/src/resources/textures/environments/qwantani_dusk_2_puresky_2k.hdr https://github.com/altpsyche/vis-psyche/raw/main/VizEngine/src/resources/textures/environments/qwantani_dusk_2_puresky_2k.hdr
```

You can also get it from its [Poly Haven page](https://polyhaven.com/a/qwantani_dusk_2_puresky): choose **2K** and **HDR**. The build copies it with the other resources.

![The HDRI as one wide picture: evening sky above, dark blue ground below, and a large white area around the sun](../images/30-hdri.png)

This is the loaded HDRI, shown in a panel that a temporary change adds to the Sandbox of Step 7. The picture covers all directions: the left and the right edge meet, and the top edge is the point straight above you. The area around the sun is white, because its values are above 1.0 and the screen cannot show them. The texture still holds the real values.

---

## Step 7: Convert It in the Sandbox

The conversion runs once, at the end of `OnCreate()`. A small panel shows the result.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		{
 			VP_INFO("Shadow map framebuffer created: {}x{}", shadowMapResolution, shadowMapResolution);
+		}
+
+		// =========================================================================
+		// Create Cubemap from HDRI
+		// =========================================================================
+		VP_INFO("Loading environment HDRI...");
+
+		// Load HDR equirectangular map
+		auto environmentHDRI = std::make_shared<VizEngine::Texture>(
+			"resources/textures/environments/qwantani_dusk_2_puresky_2k.hdr",
+			true  // isHDR
+		);
+
+		// Convert to cubemap (one-time operation)
+		int cubemapResolution = 512;  // 512x512 per face
+		m_SkyboxCubemap = VizEngine::CubemapUtils::EquirectangularToCubemap(
+			environmentHDRI,
+			cubemapResolution
+		);
+
+		// Release the original HDRI (12.6 MB of GPU memory for a 2K image)
+		// The cubemap now contains all the data we need
+		environmentHDRI.reset();
+
+		if (!m_SkyboxCubemap)
+		{
+			VP_ERROR("Failed to create skybox cubemap");
 		}
 	}
...
 		uiManager.EndWindow();
+
+		// =========================================================================
+		// Skybox Panel
+		// =========================================================================
+		uiManager.StartWindow("Skybox");
+
+		if (m_SkyboxCubemap)
+		{
+			uiManager.Text("Cubemap: %dx%d per face", m_SkyboxCubemap->GetWidth(), m_SkyboxCubemap->GetHeight());
+		}
+		else
+		{
+			uiManager.Text("Cubemap: Not loaded");
+		}
+
+		uiManager.EndWindow();
 	}
...
 	bool m_ShowShadowMap = false;

+	// Skybox
+	std::shared_ptr<VizEngine::Texture> m_SkyboxCubemap;
+
 	// Duck model assets (for spawning)
 	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
```

If the file is missing, `EquirectangularToCubemap` returns null. The program logs the error and runs on without a cubemap.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **"Failed to load HDR texture"** | File missing or wrong name | Check the path from Step 6, then build again so the file is copied |
| **Black/white cubemap** | HDR not loaded | Use `stbi_loadf()` not `stbi_load()`, check `GL_RGB16F` format |
| **Conversion fails** | Shader not found | Verify `equirect_to_cube.shader` path is correct |
| **Distorted cubemap** | UV formula wrong | Check `atan(v.z, v.x)` and `asin(v.y)` order in shader |
| **Slow conversion** | Converting every frame | Convert once in `OnCreate()`, cache result |
| **Seams between faces** | No filtering across the edges | Enable `GL_TEXTURE_CUBE_MAP_SEAMLESS` and use `GL_CLAMP_TO_EDGE` for S, T, R |
| **Memory issues** | Resolution too high | Start with 512, only use 1024+ if needed |
| **Compilation error** | Missing includes | Add `#include "VizEngine/OpenGL/CubemapUtils.h"` |

---

## Best Practices

### HDR Resolution Guidelines

| Source Resolution | Use Case | GPU Memory (RGB16F) |
|-------------------|----------|---------------------|
| **2048×1024** | Good quality, fast loading | ~13 MB |
| **4096×2048** | High quality, production | ~50 MB |
| **8192×4096** | Overkill for real-time | ~201 MB |

The `.hdr` file itself is compressed and smaller. After the conversion, the source texture is no longer needed.

> **Recommendation**: Start with 2K (2048×1024). Only use 4K if targeting high-end systems.

### Cubemap Face Resolution

| Resolution | Quality | Memory (HDR) | Use Case |
|------------|---------|--------------|----------|
| **512×512** | Fast | ~9 MB | Mobile, low-end PCs |
| **1024×1024** | Balanced | ~38 MB | Desktop, most games |
| **2048×2048** | High | ~151 MB | High-end, close-up environments |

### Memory Calculation

```
Cubemap memory = 6 × width × height × bytes_per_pixel

Examples:
- 512²  × RGB16F: 6 × 512 × 512 × 6 bytes     =  9.4 MB
- 1024² × RGB16F: 6 × 1024 × 1024 × 6 bytes   = 37.7 MB
- 2048² × RGB16F: 6 × 2048 × 2048 × 6 bytes   = 151.0 MB
```

The mipmaps add one third to these numbers.

### Asset Sources

**Free CC0 HDRIs**: [polyhaven.com/hdris](https://polyhaven.com/hdris) has a large, curated collection, in resolutions from 1K up to 16K and more. (The older site HDRI Haven is now part of it.)

**License**: CC0 (public domain) - free for commercial use, no attribution required

---

## Step 8: Build and Run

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

1. **Verify console logs**:
   - "HDR Texture loaded: ... (2048x1024, 3 channels)"
   - "Converting equirectangular map to cubemap..."
   - "Cubemap conversion complete (with mipmaps)!"
2. **Check the Skybox panel**: it shows `Cubemap: 512x512 per face`
3. **Check performance**: Conversion should complete in < 1 second for 512×512
4. **Verify no OpenGL errors**: Check debug output
5. **Verify the scene**: it looks the same as in Chapter 29

![The six cubemap faces in the shape of a cross: sky at the top, four views of the horizon in the middle row, dark blue ground at the bottom](../images/30-cubemap-faces.png)

These are the six faces, in the same order as in the drawing at the start of the chapter. The Sandbox does not show them: a temporary change copies each face to a 2D texture and draws it in a panel. Follow the horizon through the middle row. It continues from one face to the next. The bright area around the sun is spread over the front, the right and the top face.

The five checks above show that the conversion ran, but not that the faces are correct. A wrong view matrix would pass all of them. The real test is the skybox in **Chapter 31**: there you see the sky in all directions, and a wrong face shows at once.

---

## Milestone

**Chapter 30 Complete - Cubemaps and HDR Environment Maps**

You have:
- Extended `Texture` class with HDR loading (`stbi_loadf`)
- Implemented floating-point texture support (`GL_RGB16F`)
- Created empty cubemap textures with proper OpenGL targets
- Built equirectangular-to-cubemap conversion shader
- Implemented `CubemapUtils` helper class for conversion
- Understood cubemap structure (6 faces, 3D sampling)
- Learned modern HDRI workflow (industry standard)

Your cubemap texture is ready to use for **skybox rendering** (Chapter 31) and **image-based lighting** with reflections (Chapter 38).

---

## What's Next

In **Chapter 31: Skybox Rendering**, we'll use the cubemap you created to render an immersive environment that surrounds the camera, implementing the view matrix trick and depth rendering technique.

> **Next:** [Chapter 31: Skybox Rendering](31_SkyboxRendering.md)

> **Previous:** [Chapter 29: Shadow Mapping](29_ShadowMapping.md)

> **Index:** [Table of Contents](INDEX.md)
