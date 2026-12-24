\newpage

# Chapter 11: Texture System

Add texture support by integrating **stb_image** and creating a `Texture` class. This is the first time we add a new library since Chapter 3.

---

## Adding stb_image

stb_image is a single-header library for loading images.

### Step 1: Create Vendor Directory

```bash
mkdir VizEngine/vendor/stb_image
```

### Step 2: Download stb_image.h

Download from: https://raw.githubusercontent.com/nothings/stb/master/stb_image.h

Save to: `VizEngine/vendor/stb_image/stb_image.h`

### Step 3: Create Implementation File

**Create `VizEngine/vendor/stb_image/stb_image.cpp`:**

```cpp
// VizEngine/vendor/stb_image/stb_image.cpp

// This file contains the implementation of stb_image.
// Only ONE file in the project should define this.

#define STB_IMAGE_IMPLEMENTATION
#include "stb_image.h"
```

### Step 4: Update CMakeLists.txt

Third-party sources get their own list, which we pass to `add_library`.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     include/KHR/khrplatform.h
 )
+
+# Vendor sources
+set(VENDOR_SOURCES
+    vendor/stb_image/stb_image.cpp
+)
...
     ${VIZENGINE_SOURCES}
     ${VIZENGINE_HEADERS}
+    ${VENDOR_SOURCES}
 )
...
         ${CMAKE_CURRENT_SOURCE_DIR}/vendor/glfw/include
+        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/stb_image
 )
```

---

## Step 5: Create Texture.h

**Create `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Texture.h

#pragma once

#include <iostream>
#include <string>
#include <glad/glad.h>
#include "VizEngine/Core.h"

namespace VizEngine
{
    class VizEngine_API Texture
    {
    public:
        // Load from file
        Texture(const std::string& path);
        ~Texture();

        // No copying
        Texture(const Texture&) = delete;
        Texture& operator=(const Texture&) = delete;

        // Allow moving
        Texture(Texture&& other) noexcept;
        Texture& operator=(Texture&& other) noexcept;

        void Bind(unsigned int slot = 0) const;
        void Unbind() const;

        inline int GetWidth() const { return m_Width; }
        inline int GetHeight() const { return m_Height; }
        inline unsigned int GetID() const { return m_texture; }

    private:
        unsigned int m_texture;
        std::string m_FilePath;
        unsigned char* m_LocalBuffer;
        int m_Width, m_Height, m_BPP;
    };

}  // namespace VizEngine
```

---

## Step 6: Create Texture.cpp

**Create `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Texture.cpp

#include "Texture.h"
#include "VizEngine/Log.h"
#include "stb_image.h"

namespace VizEngine
{
    Texture::Texture(const std::string& path)
        : m_texture(0), m_FilePath(path), m_LocalBuffer(nullptr),
          m_Width(0), m_Height(0), m_BPP(0)
    {
        // Flip texture vertically (OpenGL expects bottom-left origin)
        stbi_set_flip_vertically_on_load(1);
        
        // Load image (force 4 channels - RGBA)
        m_LocalBuffer = stbi_load(path.c_str(), &m_Width, &m_Height, &m_BPP, 4);

        // The flip flag is global in stb_image: reset it, or later glTF images would be flipped too
        stbi_set_flip_vertically_on_load(0);

        if (!m_LocalBuffer)
        {
            VP_CORE_ERROR("Failed to load texture: {}", path);
            return;
        }

        // Create texture
        glGenTextures(1, &m_texture);
        glBindTexture(GL_TEXTURE_2D, m_texture);

        // Set parameters
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);

        // Upload to GPU
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, m_Width, m_Height, 0, GL_RGBA, GL_UNSIGNED_BYTE, m_LocalBuffer);
        glGenerateMipmap(GL_TEXTURE_2D);
        glBindTexture(GL_TEXTURE_2D, 0);

        // Free CPU-side data
        stbi_image_free(m_LocalBuffer);
        m_LocalBuffer = nullptr;
    }

    Texture::~Texture()
    {
        if (m_texture != 0)
        {
            glDeleteTextures(1, &m_texture);
        }
    }

    Texture::Texture(Texture&& other) noexcept
        : m_texture(other.m_texture)
        , m_FilePath(std::move(other.m_FilePath))
        , m_LocalBuffer(other.m_LocalBuffer)
        , m_Width(other.m_Width)
        , m_Height(other.m_Height)
        , m_BPP(other.m_BPP)
    {
        other.m_texture = 0;
        other.m_LocalBuffer = nullptr;
    }

    Texture& Texture::operator=(Texture&& other) noexcept
    {
        if (this != &other)
        {
            if (m_texture != 0)
                glDeleteTextures(1, &m_texture);

            m_texture = other.m_texture;
            m_FilePath = std::move(other.m_FilePath);
            m_LocalBuffer = other.m_LocalBuffer;
            m_Width = other.m_Width;
            m_Height = other.m_Height;
            m_BPP = other.m_BPP;

            other.m_texture = 0;
            other.m_LocalBuffer = nullptr;
        }
        return *this;
    }

    void Texture::Bind(unsigned int slot) const
    {
        glActiveTexture(GL_TEXTURE0 + slot);
        glBindTexture(GL_TEXTURE_2D, m_texture);
    }

    void Texture::Unbind() const
    {
        glBindTexture(GL_TEXTURE_2D, 0);
    }

}  // namespace VizEngine
```

---

## Step 7: Update CMakeLists.txt Sources

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/OpenGL/Shader.cpp
+    src/VizEngine/OpenGL/Texture.cpp
...
     src/VizEngine/OpenGL/Shader.h
+    src/VizEngine/OpenGL/Texture.h
```

---

## Texture Concepts

### Texture Coordinates (UV)

Vertices need UV coordinates (0-1 range) to map texture pixels:

| Quad corner | UV |
|-------------|----|
| Bottom-left | (0, 0) |
| Bottom-right | (1, 0) |
| Top-right | (1, 1) |
| Top-left | (0, 1) |

These are the last two columns of the vertex data in `Application.cpp`. The shader receives them as `aTexCoord`.

### Texture Slots

OpenGL has multiple texture slots (typically 16-32):

```cpp
texture1.Bind(0);  // GL_TEXTURE0
texture2.Bind(1);  // GL_TEXTURE1

shader.SetInt("u_Texture1", 0);  // Tell shader which slot
shader.SetInt("u_Texture2", 1);
```

### Filtering

| Mode | Use Case |
|------|----------|
| `GL_NEAREST` | Pixel art, sharp edges |
| `GL_LINEAR` | Smooth scaling |
| `GL_LINEAR_MIPMAP_LINEAR` | Best quality with mipmaps |

**Mipmaps** are smaller copies of the image. Each one has half the width and height of the one before, down to a single pixel. `glGenerateMipmap` makes them when the texture is loaded. When a surface is far away, many texture pixels fall on one screen pixel. Reading only one of them flickers when the camera moves. The GPU then reads a smaller copy instead, where the pixels are already averaged.

### Wrapping

| Mode | Effect |
|------|--------|
| `GL_REPEAT` | Tile the texture |
| `GL_CLAMP_TO_EDGE` | Stretch edge pixels |
| `GL_MIRRORED_REPEAT` | Tile with mirroring |

---

## Step 8: Add a Texture File

The Khronos Group publishes a collection of free [sample models](https://github.com/KhronosGroup/glTF-Sample-Assets) for testing renderers. We load whole models from it in Part VI. Until then, we borrow their textures. The first one is a wicker weave. Download it from the folder of your project:

```bash
# Windows (PowerShell)
curl.exe -L --create-dirs -o VizEngine/assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/ClearcoatWicker/glTF/wicker_basecolor.png

# Linux
curl -L --create-dirs -o VizEngine/assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/ClearcoatWicker/glTF/wicker_basecolor.png
```

`--create-dirs` makes the folders that do not exist yet. The long number in the address is a fixed version of the collection. It is the version that our Sandbox and all pictures in this book use.

> [!NOTE]
> Later chapters use more files from this collection, and show the command each time. You can instead add the whole repository as a submodule now, at the same path. Then you already have every file, but it is a very large download:
>
> `git submodule add https://github.com/KhronosGroup/glTF-Sample-Assets.git VizEngine/assets/gltf-samples`
>
> `git -C VizEngine/assets/gltf-samples checkout 5109ab2`

The program looks for files next to the executable, so the build must copy the texture there, as it does with the resources.

**Update `Sandbox/CMakeLists.txt`:**

```diff
         "${CMAKE_SOURCE_DIR}/VizEngine/src/resources"
         "${SANDBOX_OUTPUT_DIR}/resources"
+    # Copy glTF sample assets (only the ones we use, to save space)
+    COMMAND ${CMAKE_COMMAND} -E copy_directory
+        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/ClearcoatWicker/glTF"
+        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/ClearcoatWicker/glTF"
     VERBATIM
 )
```

---

## Step 9: Update the Shader

The fragment shader now samples the texture and multiplies it with the two colors.

**Update `VizEngine/src/resources/shaders/unlit.shader`:**

```diff
 uniform vec4 u_ObjectColor;
+uniform sampler2D u_MainTex;

 void main()
 {
-    // Multiply vertex color with object color
-    FragColor = v_Color * u_ObjectColor;
+    // Sample texture and multiply with vertex color and object color
+    vec4 texColor = texture(u_MainTex, v_TexCoord);
+    vec3 combinedColor = v_Color.rgb * u_ObjectColor.rgb * texColor.rgb;
+    FragColor = vec4(combinedColor, texColor.a * u_ObjectColor.a);
 }
```

---

## Step 10: Use the Texture

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "OpenGL/IndexBuffer.h"
 #include "OpenGL/Shader.h"
+#include "OpenGL/Texture.h"

 namespace VizEngine
...
         Shader shader("resources/shaders/unlit.shader");

+        // Load the texture
+        Texture texture("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");
+
         // Main loop
         while (!window.WindowShouldClose())
...
             shader.SetVec4("u_ObjectColor", glm::vec4(1.0f));

+            // Bind the texture to slot 0 and tell the shader to read slot 0
+            texture.Bind(0);
+            shader.SetInt("u_MainTex", 0);
+
             // Draw the quad
             vao.Bind();
```

---

## Step 11: Build and Run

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

The quad shows the wicker weave, tinted by the four corner colors. Each corner has its vertex color from Chapter 9, and the strands come from the image.

The strong colors hide most of the texture. To see it alone, set the color of all four vertices in `Application.cpp` to white for a moment. The color is the group of four numbers after the position and the normal:

```cpp
1.0f, 1.0f, 1.0f, 1.0f,
```

| Vertex colors from Chapter 9 | White vertex colors |
|---|---|
| ![A rectangle with the brown strands of the wicker texture, colored red, green, blue and yellow at its corners](../images/11-textured-quad.png) | ![The same rectangle in the natural brown of the wicker, with the woven strands clearly visible](../images/11-white-quad.png) |

The shader multiplies the texture with the vertex color, and multiplying with white changes nothing. Set the four colors back before you continue.

---

## Project Structure After This Chapter

```
VizEngine/
├── assets/
│   └── gltf-samples/       # NEW
├── vendor/
│   ├── glfw/
│   ├── glm/
│   ├── spdlog/
│   └── stb_image/          # NEW
│       ├── stb_image.h
│       └── stb_image.cpp
└── src/
    ├── resources/
    │   └── shaders/
    │       └── unlit.shader
    └── VizEngine/OpenGL/
        ├── Texture.cpp     # NEW
        └── Texture.h       # NEW
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Texture upside down | Different coordinate origin | Call `stbi_set_flip_vertically_on_load(1)` before the load |
| Black quad | Texture not loaded or not bound | Look for "Failed to load texture" in the log, and call `texture.Bind()` before draw |
| Wrong texture shows | Slot mismatch | Ensure `Bind(N)` matches `SetInt("u_MainTex", N)` |
| Blurry texture | Linear filtering on pixel art | Use `GL_NEAREST` filter |

---

## Milestone

**Texture System Complete**

You have:
- stb_image integrated
- RAII-compliant `Texture` class
- Texture slot support
- Proper filtering and wrapping

---

## What's Next

In **Chapter 12**, we'll create a `Renderer` class to centralize draw calls.

> **Next:** [Chapter 12: Renderer Class](12_Renderer.md)

> **Previous:** [Chapter 10: Shader System](10_ShaderAndRenderer.md)
