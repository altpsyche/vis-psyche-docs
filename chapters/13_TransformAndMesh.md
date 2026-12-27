\newpage

# Chapter 13: Transform & Mesh

Create `Transform` and `Mesh` classes to represent 3D objects with position, rotation, scale, and geometry.

---

## What We're Building

| Class | Purpose |
|-------|---------|
| `Transform` | Position, rotation, scale → model matrix |
| `Vertex` | Vertex data structure (vec4 position) |
| `Mesh` | Geometry with VAO/VBO/IBO and factory methods |

---

## Background

### One shape, many places

The vertices of a mesh are in **local space**, around the origin of the object. To put the object somewhere, we could change all its vertices and upload them again. But they are on the GPU already, and moving a million vertices costs time. So the vertices stay as they are, and we send one matrix with 16 numbers. The vertex shader multiplies each vertex with it.

That is why we need two classes. The `Mesh` says what an object looks like, and the `Transform` says where it is. Ten cubes need one mesh and ten transforms.

### The order matters

A model matrix contains three steps: scale, rotate, move. Let us follow the point (1, 0, 0), with a scale of 2, a quarter turn around the y axis, and a move by (5, 0, 0):

| Order | After step 1 | After step 2 | After step 3 |
|---|---|---|---|
| Scale, rotate, move | (2, 0, 0) | (0, 0, -2) | **(5, 0, -2)** |
| Move, scale, rotate | (6, 0, 0) | (12, 0, 0) | **(0, 0, -12)** |

In the first row, the object grows and turns around its own center, and lands at (5, 0, 0) plus a little. That is what we expect if we say "it is at x = 5". In the second row, the scale also doubles the way, and the turn swings the object around the origin of the world. So the first order is the one that we use.

With matrices, the step that happens first is written last: `move * rotate * scale * point`. The point is on the right, so the matrix next to it acts first.

---

## Step 1: Create Transform.h

These classes do not wrap OpenGL, so they go in a new folder, `VizEngine/src/VizEngine/Core/`.

**Create `VizEngine/src/VizEngine/Core/Transform.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Transform.h

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include "gtc/matrix_transform.hpp"

namespace VizEngine
{
    struct VizEngine_API Transform
    {
        glm::vec3 Position = glm::vec3(0.0f);
        glm::vec3 Rotation = glm::vec3(0.0f);  // Euler angles in radians
        glm::vec3 Scale = glm::vec3(1.0f);

        Transform() = default;

        Transform(const glm::vec3& position)
            : Position(position) {}

        Transform(const glm::vec3& position, const glm::vec3& rotation)
            : Position(position), Rotation(rotation) {}

        Transform(const glm::vec3& position, const glm::vec3& rotation, const glm::vec3& scale)
            : Position(position), Rotation(rotation), Scale(scale) {}

        glm::mat4 GetModelMatrix() const
        {
            glm::mat4 model = glm::mat4(1.0f);

            // A vertex is scaled first, then rotated, then translated (read the calls bottom to top).
            // Among the rotations, roll (z) comes first, then pitch (x), then yaw (y)
            model = glm::translate(model, Position);
            model = glm::rotate(model, Rotation.y, glm::vec3(0.0f, 1.0f, 0.0f));
            model = glm::rotate(model, Rotation.x, glm::vec3(1.0f, 0.0f, 0.0f));
            model = glm::rotate(model, Rotation.z, glm::vec3(0.0f, 0.0f, 1.0f));
            model = glm::scale(model, Scale);

            return model;
        }

        void SetRotationDegrees(const glm::vec3& degrees)
        {
            Rotation = glm::radians(degrees);
        }

        glm::vec3 GetRotationDegrees() const
        {
            return glm::degrees(Rotation);
        }
    };

}  // namespace VizEngine
```

> [!NOTE]
> Rotation is stored in **radians** internally. Use `GetRotationDegrees()` and `SetRotationDegrees()` for UI.

**Why this order of rotations?** With more than one angle, the result depends on the order. Turn your head to the right, then look up. You nod around the axis through your ears, and this axis has turned together with your head. To get the same with fixed axes, the nod must come first and the turn last. If the nod came last, it would always go around the x axis of the world, and after a quarter turn you would tilt your head to the side instead of looking up. The same holds for an object on the ground: whatever its pitch and roll are, changing the yaw turns it around the vertical axis.

Three angles have a weak point. If the pitch is exactly 90 degrees, yaw and roll turn the object around the same axis, and one direction is lost. This is called **gimbal lock**. For our objects and our camera, which never looks straight up, that is no problem.

---

## Step 2: Create Mesh.h

**Create `VizEngine/src/VizEngine/Core/Mesh.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Mesh.h

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include "VizEngine/OpenGL/VertexArray.h"
#include "VizEngine/OpenGL/VertexBuffer.h"
#include "VizEngine/OpenGL/IndexBuffer.h"
#include "VizEngine/OpenGL/VertexBufferLayout.h"
#include <vector>
#include <memory>

namespace VizEngine
{
    // Vertex with vec4 Position for homogeneous coordinates
    struct Vertex
    {
        glm::vec4 Position;   // w=1 for points
        glm::vec3 Normal;
        glm::vec4 Color;
        glm::vec2 TexCoords;

        Vertex() = default;

        Vertex(const glm::vec4& pos, const glm::vec3& norm, const glm::vec4& col, const glm::vec2& tex)
            : Position(pos), Normal(norm), Color(col), TexCoords(tex) {}

        // Convenience: vec3 position (w defaults to 1)
        Vertex(const glm::vec3& pos, const glm::vec3& norm, const glm::vec4& col, const glm::vec2& tex)
            : Position(glm::vec4(pos, 1.0f)), Normal(norm), Color(col), TexCoords(tex) {}
    };

    class VizEngine_API Mesh
    {
    public:
        Mesh(const std::vector<Vertex>& vertices, const std::vector<unsigned int>& indices);
        ~Mesh() = default;

        // No copying
        Mesh(const Mesh&) = delete;
        Mesh& operator=(const Mesh&) = delete;

        // Allow moving
        Mesh(Mesh&&) noexcept = default;
        Mesh& operator=(Mesh&&) noexcept = default;

        void Bind() const;
        void Unbind() const;

        // Accessors for Renderer.Draw()
        const VertexArray& GetVertexArray() const { return *m_VertexArray; }
        const IndexBuffer& GetIndexBuffer() const { return *m_IndexBuffer; }

        // Factory methods
        static std::unique_ptr<Mesh> CreatePyramid();
        static std::unique_ptr<Mesh> CreateCube();
        static std::unique_ptr<Mesh> CreatePlane(float size = 1.0f, float uvRepeat = 1.0f);

    private:
        std::unique_ptr<VertexArray> m_VertexArray;
        std::unique_ptr<VertexBuffer> m_VertexBuffer;
        std::unique_ptr<IndexBuffer> m_IndexBuffer;
    };

}  // namespace VizEngine
```

> [!IMPORTANT]
> - `Position` is `vec4` (homogeneous coordinates from Chapter 7, w=1 for points)
> - `GetVertexArray()` and `GetIndexBuffer()` are used by `Renderer::Draw()`
> - Internal buffers use `unique_ptr` for RAII

---

The four members of `Vertex` are the table of **Chapter 9**: 13 floats in the same order, 52 bytes without a gap. This is why the constructor of `Mesh` can upload the whole array with `vertices.size() * sizeof(Vertex)`.

A mesh returns `unique_ptr` from its factory functions. The caller owns it, and can turn it into a `shared_ptr` if several objects should use it.

---

## Step 3: Create Mesh.cpp

**Create `VizEngine/src/VizEngine/Core/Mesh.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Mesh.cpp

#include "Mesh.h"
#include "VizEngine/Log.h"

namespace VizEngine
{
    Mesh::Mesh(const std::vector<Vertex>& vertices, const std::vector<unsigned int>& indices)
    {
        // Create the VAO and the vertex buffer
        m_VertexArray = std::make_unique<VertexArray>();
        m_VertexBuffer = std::make_unique<VertexBuffer>(
            vertices.data(), vertices.size() * sizeof(Vertex));

        // Configure the layout. This also binds the VAO
        VertexBufferLayout layout;
        layout.Push<float>(4);  // Position (vec4)
        layout.Push<float>(3);  // Normal
        layout.Push<float>(4);  // Color
        layout.Push<float>(2);  // TexCoords

        m_VertexArray->LinkVertexBuffer(*m_VertexBuffer, layout);

        // The index buffer comes last, because the bound VAO remembers it.
        // Created earlier, it would replace the index buffer of another mesh's VAO
        m_IndexBuffer = std::make_unique<IndexBuffer>(
            indices.data(), static_cast<unsigned int>(indices.size()));

        VP_CORE_TRACE("Mesh created: {} vertices, {} indices",
            vertices.size(), indices.size());
    }

    void Mesh::Bind() const
    {
        m_VertexArray->Bind();
        m_IndexBuffer->Bind();
    }

    void Mesh::Unbind() const
    {
        m_VertexArray->Unbind();
    }

    std::unique_ptr<Mesh> Mesh::CreateCube()
    {
        // 6 faces × 4 vertices = 24 vertices, each face has its own normal
        // Index pattern per face: { base+0, base+1, base+2,  base+2, base+3, base+0 }
        std::vector<Vertex> vertices = {
            // Front face (z = +0.5, normal = (0, 0, 1))
            {{-0.5f, -0.5f,  0.5f, 1.0f}, { 0,  0,  1}, {1, 1, 1, 1}, {0, 0}},
            {{ 0.5f, -0.5f,  0.5f, 1.0f}, { 0,  0,  1}, {1, 1, 1, 1}, {1, 0}},
            {{ 0.5f,  0.5f,  0.5f, 1.0f}, { 0,  0,  1}, {1, 1, 1, 1}, {1, 1}},
            {{-0.5f,  0.5f,  0.5f, 1.0f}, { 0,  0,  1}, {1, 1, 1, 1}, {0, 1}},

            // Back face (z = -0.5, normal = (0, 0, -1))
            {{ 0.5f, -0.5f, -0.5f, 1.0f}, { 0,  0, -1}, {1, 1, 1, 1}, {0, 0}},
            {{-0.5f, -0.5f, -0.5f, 1.0f}, { 0,  0, -1}, {1, 1, 1, 1}, {1, 0}},
            {{-0.5f,  0.5f, -0.5f, 1.0f}, { 0,  0, -1}, {1, 1, 1, 1}, {1, 1}},
            {{ 0.5f,  0.5f, -0.5f, 1.0f}, { 0,  0, -1}, {1, 1, 1, 1}, {0, 1}},

            // Top face (y = +0.5, normal = (0, 1, 0))
            {{-0.5f,  0.5f,  0.5f, 1.0f}, { 0,  1,  0}, {1, 1, 1, 1}, {0, 0}},
            {{ 0.5f,  0.5f,  0.5f, 1.0f}, { 0,  1,  0}, {1, 1, 1, 1}, {1, 0}},
            {{ 0.5f,  0.5f, -0.5f, 1.0f}, { 0,  1,  0}, {1, 1, 1, 1}, {1, 1}},
            {{-0.5f,  0.5f, -0.5f, 1.0f}, { 0,  1,  0}, {1, 1, 1, 1}, {0, 1}},

            // Bottom face (y = -0.5, normal = (0, -1, 0))
            {{-0.5f, -0.5f, -0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {0, 0}},
            {{ 0.5f, -0.5f, -0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {1, 0}},
            {{ 0.5f, -0.5f,  0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {1, 1}},
            {{-0.5f, -0.5f,  0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {0, 1}},

            // Right face (x = +0.5, normal = (1, 0, 0))
            {{ 0.5f, -0.5f,  0.5f, 1.0f}, { 1,  0,  0}, {1, 1, 1, 1}, {0, 0}},
            {{ 0.5f, -0.5f, -0.5f, 1.0f}, { 1,  0,  0}, {1, 1, 1, 1}, {1, 0}},
            {{ 0.5f,  0.5f, -0.5f, 1.0f}, { 1,  0,  0}, {1, 1, 1, 1}, {1, 1}},
            {{ 0.5f,  0.5f,  0.5f, 1.0f}, { 1,  0,  0}, {1, 1, 1, 1}, {0, 1}},

            // Left face (x = -0.5, normal = (-1, 0, 0))
            {{-0.5f, -0.5f, -0.5f, 1.0f}, {-1,  0,  0}, {1, 1, 1, 1}, {0, 0}},
            {{-0.5f, -0.5f,  0.5f, 1.0f}, {-1,  0,  0}, {1, 1, 1, 1}, {1, 0}},
            {{-0.5f,  0.5f,  0.5f, 1.0f}, {-1,  0,  0}, {1, 1, 1, 1}, {1, 1}},
            {{-0.5f,  0.5f, -0.5f, 1.0f}, {-1,  0,  0}, {1, 1, 1, 1}, {0, 1}},
        };

        std::vector<unsigned int> indices;
        for (unsigned int i = 0; i < 6; i++)
        {
            unsigned int base = i * 4;
            indices.push_back(base + 0);
            indices.push_back(base + 1);
            indices.push_back(base + 2);
            indices.push_back(base + 2);
            indices.push_back(base + 3);
            indices.push_back(base + 0);
        }

        return std::make_unique<Mesh>(vertices, indices);
    }

    std::unique_ptr<Mesh> Mesh::CreatePlane(float size, float uvRepeat)
    {
        float half = size / 2.0f;
        // UVs above 1 repeat the texture (GL_REPEAT, Chapter 11), so it stays sharp on a large plane
        // U grows towards -X. Seen from above, with +Z at the top, that is left to right
        std::vector<Vertex> vertices = {
            {{-half, 0.0f, -half, 1.0f}, {0, 1, 0}, {1, 1, 1, 1}, {uvRepeat, 0}},
            {{ half, 0.0f, -half, 1.0f}, {0, 1, 0}, {1, 1, 1, 1}, {0, 0}},
            {{ half, 0.0f,  half, 1.0f}, {0, 1, 0}, {1, 1, 1, 1}, {0, uvRepeat}},
            {{-half, 0.0f,  half, 1.0f}, {0, 1, 0}, {1, 1, 1, 1}, {uvRepeat, uvRepeat}},
        };
        // Counter-clockwise when seen from above
        std::vector<unsigned int> indices = { 0, 3, 2, 2, 1, 0 };
        return std::make_unique<Mesh>(vertices, indices);
    }

    std::unique_ptr<Mesh> Mesh::CreatePyramid()
    {
        // Square pyramid: base at y=0, apex at y=0.8
        // Base corners: (±0.5, 0, ±0.5), Apex: (0, 0.8, 0)
        // Side normals: outward-facing, pre-normalized
        // For a 1×1 base and height=0.8: normal = (0, 0.5, 0.8) / sqrt(0.89)
        //   s = 0.5300 (Y component), c = 0.8480 (XZ component)
        const float s = 0.5300f;
        const float c = 0.8480f;

        std::vector<Vertex> vertices = {
            // Front face (facing +Z)
            {{-0.5f, 0.0f,  0.5f, 1.0f}, { 0,  s,  c}, {1, 1, 1, 1}, {0.0f, 0.0f}},
            {{ 0.5f, 0.0f,  0.5f, 1.0f}, { 0,  s,  c}, {1, 1, 1, 1}, {1.0f, 0.0f}},
            {{ 0.0f, 0.8f,  0.0f, 1.0f}, { 0,  s,  c}, {1, 1, 1, 1}, {0.5f, 1.0f}},

            // Back face (facing -Z)
            {{ 0.5f, 0.0f, -0.5f, 1.0f}, { 0,  s, -c}, {1, 1, 1, 1}, {0.0f, 0.0f}},
            {{-0.5f, 0.0f, -0.5f, 1.0f}, { 0,  s, -c}, {1, 1, 1, 1}, {1.0f, 0.0f}},
            {{ 0.0f, 0.8f,  0.0f, 1.0f}, { 0,  s, -c}, {1, 1, 1, 1}, {0.5f, 1.0f}},

            // Right face (facing +X)
            {{ 0.5f, 0.0f,  0.5f, 1.0f}, { c,  s,  0}, {1, 1, 1, 1}, {0.0f, 0.0f}},
            {{ 0.5f, 0.0f, -0.5f, 1.0f}, { c,  s,  0}, {1, 1, 1, 1}, {1.0f, 0.0f}},
            {{ 0.0f, 0.8f,  0.0f, 1.0f}, { c,  s,  0}, {1, 1, 1, 1}, {0.5f, 1.0f}},

            // Left face (facing -X)
            {{-0.5f, 0.0f, -0.5f, 1.0f}, {-c,  s,  0}, {1, 1, 1, 1}, {0.0f, 0.0f}},
            {{-0.5f, 0.0f,  0.5f, 1.0f}, {-c,  s,  0}, {1, 1, 1, 1}, {1.0f, 0.0f}},
            {{ 0.0f, 0.8f,  0.0f, 1.0f}, {-c,  s,  0}, {1, 1, 1, 1}, {0.5f, 1.0f}},

            // Base face (facing -Y, quad)
            {{-0.5f, 0.0f, -0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {0.0f, 0.0f}},
            {{ 0.5f, 0.0f, -0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {1.0f, 0.0f}},
            {{ 0.5f, 0.0f,  0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {1.0f, 1.0f}},
            {{-0.5f, 0.0f,  0.5f, 1.0f}, { 0, -1,  0}, {1, 1, 1, 1}, {0.0f, 1.0f}},
        };

        std::vector<unsigned int> indices = {
            0, 1, 2,      // Front
            3, 4, 5,      // Back
            6, 7, 8,      // Right
            9, 10, 11,    // Left
            12, 13, 14,   14, 15, 12,  // Base quad
        };

        return std::make_unique<Mesh>(vertices, indices);
    }

}  // namespace VizEngine
```

---

**Why does a cube have 24 vertices, and not 8?** It has 8 corners, but a vertex is more than a corner. Three sides meet in each corner, and each side has a normal of its own. The texture coordinates are different too. If one of the attributes differs, it is another vertex. So we need 3 vertices per corner, or 4 per side. The index buffer still saves something: without it, the 6 sides with 2 triangles each would need 36.

**Why do the corners go around counter-clockwise?** Seen from outside, the three corners of each triangle follow each other against the direction of a clock. OpenGL uses this order to tell the front of a triangle from its back. It draws both, so a mistake would not be visible now. We keep to the rule, because a mesh that breaks it is hard to repair later.

---

## Step 4: Update CMakeLists.txt

Add the new `Mesh.cpp` to the build system.

**Modify `VizEngine/CMakeLists.txt`:**

In the `VIZENGINE_SOURCES` section (Core subsection), add:

```cmake
    src/VizEngine/Core/Mesh.cpp
```

In the `VIZENGINE_HEADERS` section (Core headers subsection), add:

```cmake
    src/VizEngine/Core/Mesh.h
    src/VizEngine/Core/Transform.h
```

> [!NOTE]
> `Transform.h` is header-only (no `.cpp` file), so it only needs to be in `VIZENGINE_HEADERS`.

---

## Step 5: Draw a Cube

The quad and its buffers go away. A `Mesh` holds the geometry, and a `Transform` places it in the world. We have no camera class yet, so we build the view and projection matrices by hand, as in Chapter 7.

**Replace `VizEngine/src/VizEngine/Application.cpp`:**

```cpp
// VizEngine/src/VizEngine/Application.cpp

#include "Application.h"
#include "Log.h"
#include "OpenGL/GLFWManager.h"
#include "OpenGL/ErrorHandling.h"
#include "OpenGL/Renderer.h"
#include "OpenGL/Shader.h"
#include "OpenGL/Texture.h"
#include "Core/Mesh.h"
#include "Core/Transform.h"

namespace VizEngine
{
    Application::Application()
    {
        VP_CORE_TRACE("Application constructor");
    }

    Application::~Application()
    {
        VP_CORE_TRACE("Application destructor");
    }

    int Application::Run()
    {
        // Create window (constructor initializes everything)
        const int windowWidth = 1280;
        const int windowHeight = 720;
        GLFWManager window(windowWidth, windowHeight, "VizPsyche Engine");

        // Load OpenGL functions (after context is current)
        if (!gladLoadGLLoader((GLADloadproc)glfwGetProcAddress))
        {
            VP_CORE_CRITICAL("Failed to initialize GLAD!");
            return -1;
        }

        VP_CORE_INFO("OpenGL {}", (const char*)glGetString(GL_VERSION));

        // Enable features
        glEnable(GL_DEPTH_TEST);

        // Enable debug output
        ErrorHandling::HandleErrors();

        // Create a cube
        std::unique_ptr<Mesh> cubeMesh = Mesh::CreateCube();
        Transform cubeTransform;
        cubeTransform.Scale = glm::vec3(2.0f);

        // View and projection matrices (Chapter 7)
        glm::mat4 view = glm::lookAt(
            glm::vec3(0.0f, 5.0f, -10.0f),  // Camera position
            glm::vec3(0.0f, 0.0f, 0.0f),    // Point to look at
            glm::vec3(0.0f, 1.0f, 0.0f));   // Up
        glm::mat4 projection = glm::perspective(
            glm::radians(45.0f), float(windowWidth) / float(windowHeight), 0.1f, 100.0f);

        // Load the shader
        Shader shader("resources/shaders/unlit.shader");

        // Load the texture
        Texture texture("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");

        Renderer renderer;
        float clearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };

        // Main loop
        while (!window.WindowShouldClose())
        {
            window.PollEvents();
            window.ProcessInput();

            // Clear the screen
            renderer.Clear(clearColor);

            // Rotate the cube
            cubeTransform.Rotation.y = static_cast<float>(glfwGetTime());
            glm::mat4 mvp = projection * view * cubeTransform.GetModelMatrix();

            // Set uniforms
            shader.Bind();
            shader.SetMatrix4fv("u_MVP", mvp);
            shader.SetVec4("u_ObjectColor", glm::vec4(1.0f));

            // Bind the texture to slot 0 and tell the shader to read slot 0
            texture.Bind(0);
            shader.SetInt("u_MainTex", 0);

            // Draw the cube
            renderer.Draw(cubeMesh->GetVertexArray(), cubeMesh->GetIndexBuffer(), shader);

            window.SwapBuffers();
        }

        return 0;
    }

}  // namespace VizEngine
```

---

## Step 6: Build and Run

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

A cube of wicker turns in the middle of the window.

| Rotation of 0.35 radians | Rotation of 1.1 radians |
|---|---|
| ![Cube of brown wicker, turned a little to one side](../images/13-cube-early.png) | ![The same cube, turned further, so that another side faces the camera](../images/13-cube-later.png) |

Only `cubeTransform.Rotation.y` is different in the two pictures. All sides are equally bright, because the engine has no lights yet.

### The Depth Test

The cube has six sides, and at most three of them face the camera. The mesh draws them in a fixed order, so some hidden sides are drawn after the visible ones. The **depth test** keeps them hidden. Besides the color, OpenGL stores the depth of each pixel: how far away the surface is that was drawn there. A new fragment is kept only if it is closer than the stored depth. `glClear` with `GL_DEPTH_BUFFER_BIT` resets all depths at the start of each frame.

We enabled the test in **Chapter 6**. Put its line in `Application.cpp` in a comment for a moment to see what it does:

```cpp
// glEnable(GL_DEPTH_TEST);
```

| With the depth test | Without the depth test |
|---|---|
| ![Solid cube of wicker with two sides and the top visible](../images/13-depth-on.png) | ![The same cube, but the side on the right is missing, and the bottom and a rear side are visible inside it](../images/13-depth-off.png) |

Without the test, the last side that is drawn wins. `CreateCube` adds the bottom and one of the rear sides after the side on the right, so they cover it, and you look into the cube. Enable the test again before you continue.

---

## Check it

Make each change for a moment in `Application.cpp`, and take it back after that.

1. **Two cubes, one mesh.** Add this before `window.SwapBuffers();`:

   ```cpp
   Transform second = cubeTransform;
   second.Position = glm::vec3(3.0f, 0.0f, 0.0f);
   shader.SetMatrix4fv("u_MVP", projection * view * second.GetModelMatrix());
   renderer.Draw(cubeMesh->GetVertexArray(), cubeMesh->GetIndexBuffer(), shader);
   ```

   ![Two wicker cubes next to each other, turned by the same angle](../images/13-two-cubes.png)

   Each cube turns around its own center. The log still says `Mesh created: 24 vertices, 36 indices` only once. And the second cube is on the **left**, although its x is positive: our camera looks along +Z, and then +X points to the left.

2. **The wrong order.** Give the cube the scale `glm::vec3(4.0f, 1.0f, 1.0f)`. It becomes a beam, and the beam turns. Now move the line with `glm::scale` in `Transform.h` up, directly below the one with `glm::translate`, so that the scale happens after the rotation:

   | Scale first | Rotation first |
   |---|---|
   | ![Long beam of wicker with right angles, turned to one side](../images/13-scale-first.png) | ![The same object, but flat and wide, and its corners are no longer right angles](../images/13-rotation-first.png) |

   On the right, the cube turns first, and then it is stretched along the x axis of the world. Its angles are no longer right, and they change while it turns. No object in the real world does that.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Mesh distorted | Wrong layout stride | Layout must match Vertex struct |
| Can't call Draw | No GetVertexArray | Use mesh accessors |
| Position shifted | vec3 vs vec4 | Use vec4 with w=1 |

---

## Milestone

**Transform & Mesh Complete**

You have:
- `Transform` struct with radians and constructors
- `Vertex` struct with `vec4 Position`
- `Mesh` with `unique_ptr` buffers
- `GetVertexArray()`, `GetIndexBuffer()` for Renderer

---

## What's Next

In **Chapter 14**, we'll add a `Camera` class for view and projection matrices.

> **Next:** [Chapter 14: Camera System](14_CameraSystem.md)

> **Previous:** [Chapter 12: Renderer Class](12_Renderer.md)
