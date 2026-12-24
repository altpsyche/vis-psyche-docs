\newpage

# Chapter 12: Renderer Class

Create a `Renderer` class to centralize drawing operations and OpenGL state management.

---

## What We're Building

| Method | Purpose |
|--------|---------|
| `Clear(float*)` | Clear screen with color |
| `ClearDepth()` | Clear depth buffer only |
| `SetViewport(x, y, w, h)` | Set OpenGL viewport |
| `PushViewport()` | Save current viewport to stack |
| `PopViewport()` | Restore viewport from stack |
| `Draw(VAO, IBO, Shader)` | Issue draw call |

---

## Step 1: Create Renderer.h

**Create `VizEngine/src/VizEngine/OpenGL/Renderer.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Renderer.h

#pragma once

#include "Shader.h"
#include "VertexArray.h"
#include "VertexBuffer.h"
#include "IndexBuffer.h"
#include "VizEngine/Core.h"
#include <vector>
#include <array>

namespace VizEngine
{
    class VizEngine_API Renderer
    {
    public:
        void Clear(float clearColor[4]);
        void ClearDepth();
        void SetViewport(int x, int y, int width, int height);
        void Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader) const;

        // Viewport stack for safe state management
        void PushViewport();
        void PopViewport();
        void GetViewport(int& x, int& y, int& width, int& height) const;

    private:
        std::vector<std::array<int, 4>> m_ViewportStack;
    };
}
```

> [!TIP]
> The viewport stack (`PushViewport`/`PopViewport`) is essential for multi-pass rendering. When rendering to a shadow map at a different resolution, save the current viewport, render to the shadow map, then restore—preventing hard-coded viewport restoration bugs.

---

## Step 2: Create Renderer.cpp

**Create `VizEngine/src/VizEngine/OpenGL/Renderer.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Renderer.cpp

#include "Renderer.h"
#include "VizEngine/Log.h"
#include <glad/glad.h>

namespace VizEngine
{
    void Renderer::Clear(float clearColor[4])
    {
        glClearColor(clearColor[0], clearColor[1], clearColor[2], clearColor[3]);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    }

    void Renderer::ClearDepth()
    {
        glClear(GL_DEPTH_BUFFER_BIT);
    }

    void Renderer::SetViewport(int x, int y, int width, int height)
    {
        glViewport(x, y, width, height);
    }

    void Renderer::PushViewport()
    {
        std::array<int, 4> viewport;
        glGetIntegerv(GL_VIEWPORT, viewport.data());
        m_ViewportStack.push_back(viewport);
    }

    void Renderer::PopViewport()
    {
        if (m_ViewportStack.empty())
        {
            VP_CORE_WARN("Renderer::PopViewport() called with empty stack");
            return;
        }

        auto& vp = m_ViewportStack.back();
        glViewport(vp[0], vp[1], vp[2], vp[3]);
        m_ViewportStack.pop_back();
    }

    void Renderer::GetViewport(int& x, int& y, int& width, int& height) const
    {
        GLint viewport[4];
        glGetIntegerv(GL_VIEWPORT, viewport);
        x = viewport[0];
        y = viewport[1];
        width = viewport[2];
        height = viewport[3];
    }

    void Renderer::Draw(const VertexArray& va, const IndexBuffer& ib, const Shader& shader) const
    {
        shader.Bind();
        va.Bind();
        ib.Bind();
        glDrawElements(GL_TRIANGLES, ib.GetCount(), GL_UNSIGNED_INT, nullptr);
    }

}  // namespace VizEngine
```

---

## Step 3: Update CMakeLists.txt

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/OpenGL/Shader.cpp
+    src/VizEngine/OpenGL/Renderer.cpp
...
     src/VizEngine/OpenGL/Shader.h
+    src/VizEngine/OpenGL/Renderer.h
```

---

## Step 4: Use the Renderer

Replace the raw OpenGL calls in the main loop.

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "OpenGL/GLFWManager.h"
 #include "OpenGL/ErrorHandling.h"
+#include "OpenGL/Renderer.h"
 #include "OpenGL/VertexArray.h"
 #include "OpenGL/VertexBuffer.h"
...
         Texture texture("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");

+        Renderer renderer;
+        float clearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
+
         // Main loop
         while (!window.WindowShouldClose())
...
             // Clear the screen
-            glClearColor(0.1f, 0.1f, 0.15f, 1.0f);
-            glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
+            renderer.Clear(clearColor);

             // Set uniforms
...
             // Draw the quad
-            vao.Bind();
-            ibo.Bind();
-            glDrawElements(GL_TRIANGLES, ibo.GetCount(), GL_UNSIGNED_INT, nullptr);
+            renderer.Draw(vao, ibo, shader);

             window.SwapBuffers();
```

> [!NOTE]
> `Draw()` takes the vertex array and the index buffer separately. Set the uniforms before you call it.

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

The picture is the same as in Chapter 11. Only the code changed.

To see `Clear()` at work, change `clearColor` for a moment, for example to `float clearColor[4] = { 0.1f, 0.35f, 0.4f, 1.0f };`:

![The textured quad from Chapter 11 on a blue-green background](../images/12-clear-color.png)

The background has the new color, and the quad is the same as before. Set the old color again before you continue.

### Look Inside a Frame

RenderDoc is a free program that records all OpenGL calls of one frame. You can then stop at each call and see what was on the screen. It is not needed for this book, but it helps a lot when a picture is black or wrong.

1. Install it from [renderdoc.org](https://renderdoc.org), or with the package `renderdoc` of your Linux distribution.
2. Start RenderDoc. If your Linux desktop uses Wayland, start it with `XDG_SESSION_TYPE=x11 qrenderdoc`, because it cannot record Wayland windows.
3. Open the tab **Launch Application**. For **Executable Path**, choose the `Sandbox` program in your build folder, and click **Launch**.
4. Press **F12** in the Sandbox window to record a frame, and close the Sandbox.
5. Double-click the small picture of the frame in RenderDoc.

This is a frame of our program, still with the blue-green color:

![RenderDoc with four events of one frame on the left. glDrawElements is selected, and the right side shows the quad on the blue-green background](../images/12-draw-call.png)

The **Event Browser** on the left lists the frame. `glClear` comes from `Clear()`, `glDrawElements(6)` from `Draw()`, and `glXSwapBuffers` shows the picture on the screen. On Windows, the last one has another name. Click on `glClear`, and the **Texture Viewer** shows only the background. Click on `glDrawElements(6)`, and the quad appears. The **API Inspector** at the bottom lists the smaller calls before the draw call, such as the uniforms and the texture.

---

## Why Separate Draw Method?

| Approach | Pros | Cons |
|----------|------|------|
| `glDrawElements` everywhere | Simple | Scattered OpenGL calls |
| `Renderer::Draw()` | Centralized, easy to extend | Extra abstraction |

Benefits of centralized Draw:
- Easy to add instanced drawing later
- Statistics tracking (draw call count)
- Debug rendering hooks

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Nothing renders | Uniforms not set | `Draw()` binds the shader, but you must set its uniforms first |
| Objects overlap | Depth not cleared | Use `Clear()` which clears depth |
| Wrong indices | IBO mismatch | Ensure IBO matches VAO |

---

## Milestone

**Renderer Class Complete**

You have:
- `Clear(float[4])` for screen clearing
- `ClearDepth()` for depth-only clear
- `SetViewport()` for viewport control
- `PushViewport()`/`PopViewport()` for safe multi-pass rendering
- `Draw(VAO, IBO, Shader)` for draw calls
- Centralized OpenGL draw logic

---

## What's Next

In **Chapter 13**, we'll create `Transform` and `Mesh` classes.

> **Next:** [Chapter 13: Transform & Mesh](13_TransformAndMesh.md)

> **Previous:** [Chapter 11: Texture System](11_Textures.md)
