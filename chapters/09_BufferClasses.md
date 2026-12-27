\newpage

# Chapter 9: Buffer Classes

Apply the RAII patterns from Chapter 8 to create OpenGL buffer wrappers. By the end, you'll have `VertexBuffer`, `IndexBuffer`, `VertexArray`, and `VertexBufferLayout` classes.

---

## What We're Building

| Class | Purpose |
|-------|---------|
| `VertexBuffer` | Wraps VBO, stores vertex data |
| `IndexBuffer` | Wraps IBO/EBO, stores indices |
| `VertexBufferLayout` | Describes vertex attribute layout |
| `VertexArray` | Wraps VAO, links buffers to layout |

---

## Background

### One vertex in memory

In **Chapter 2** and **Chapter 7**, a vertex had a position and a color. In this book, a vertex has four attributes. They stand next to each other in one long array of floats:

| Attribute | Floats | Starts at byte |
|---|---|---|
| Position (x, y, z, w) | 4 | 0 |
| Normal (x, y, z) | 3 | 16 |
| Color (r, g, b, a) | 4 | 28 |
| Texture coordinates (u, v) | 2 | 44 |

That makes 13 floats, or 52 bytes. The next vertex begins at byte 52, the one after it at byte 104. This distance is the **stride**.

The GPU sees only bytes. For each attribute, `glVertexAttribPointer` has to say how many floats it has, where it starts and how large the stride is. By hand, that is six numbers per attribute. If you add an attribute in front, all the numbers after it change, and a wrong one gives no error, only a broken picture. So `VertexBufferLayout` calculates them: you say which attributes there are, and in which order.

### Why four classes?

Each class has one job. A buffer owns memory on the GPU, and does not know what its bytes mean. The layout knows the meaning, and owns nothing. The vertex array connects the two. So a buffer class can hold any kind of vertex, and only the layout has to change.

---

## Step 1: Create VertexBuffer

**Create `VizEngine/src/VizEngine/OpenGL/VertexBuffer.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/VertexBuffer.h

#pragma once

#include <cstddef>
#include "VizEngine/Core.h"

namespace VizEngine
{
    class VizEngine_API VertexBuffer
    {
    public:
        VertexBuffer(const void* data, size_t size);
        ~VertexBuffer();

        // No copying
        VertexBuffer(const VertexBuffer&) = delete;
        VertexBuffer& operator=(const VertexBuffer&) = delete;

        // Allow moving
        VertexBuffer(VertexBuffer&& other) noexcept;
        VertexBuffer& operator=(VertexBuffer&& other) noexcept;

        void Bind() const;
        void Unbind() const;

        unsigned int GetID() const { return m_vbo; }

    private:
        unsigned int m_vbo = 0;
    };

}  // namespace VizEngine
```

**Create `VizEngine/src/VizEngine/OpenGL/VertexBuffer.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/VertexBuffer.cpp

#include "VertexBuffer.h"
#include "VizEngine/Log.h"
#include <glad/glad.h>

namespace VizEngine
{
    VertexBuffer::VertexBuffer(const void* data, size_t size)
    {
        glGenBuffers(1, &m_vbo);
        glBindBuffer(GL_ARRAY_BUFFER, m_vbo);
        glBufferData(GL_ARRAY_BUFFER, size, data, GL_STATIC_DRAW);
        VP_CORE_TRACE("VertexBuffer created: ID={}", m_vbo);
    }

    VertexBuffer::~VertexBuffer()
    {
        if (m_vbo != 0)
        {
            glDeleteBuffers(1, &m_vbo);
            VP_CORE_TRACE("VertexBuffer deleted: ID={}", m_vbo);
        }
    }

    VertexBuffer::VertexBuffer(VertexBuffer&& other) noexcept
        : m_vbo(other.m_vbo)
    {
        other.m_vbo = 0;
    }

    VertexBuffer& VertexBuffer::operator=(VertexBuffer&& other) noexcept
    {
        if (this != &other)
        {
            if (m_vbo != 0)
                glDeleteBuffers(1, &m_vbo);
            m_vbo = other.m_vbo;
            other.m_vbo = 0;
        }
        return *this;
    }

    void VertexBuffer::Bind() const
    {
        glBindBuffer(GL_ARRAY_BUFFER, m_vbo);
    }

    void VertexBuffer::Unbind() const
    {
        glBindBuffer(GL_ARRAY_BUFFER, 0);
    }

}  // namespace VizEngine
```

`glBufferData` does two things: it reserves memory on the GPU, and copies our data into it. After the constructor, nobody needs the array in our own memory any more. `GL_STATIC_DRAW` is a hint for the driver: we write the data once and draw it often.

The constructor takes `const void*` and a number of bytes, because the class does not care what is inside. The other functions follow the pattern of **Chapter 8**: copying is forbidden, and a move leaves the ID 0 behind, so that only one object deletes the buffer.

---

## Step 2: Create IndexBuffer

**Create `VizEngine/src/VizEngine/OpenGL/IndexBuffer.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/IndexBuffer.h

#pragma once

#include "VizEngine/Core.h"

namespace VizEngine
{
    class VizEngine_API IndexBuffer
    {
    public:
        IndexBuffer(const unsigned int* data, unsigned int count);
        ~IndexBuffer();

        // No copying
        IndexBuffer(const IndexBuffer&) = delete;
        IndexBuffer& operator=(const IndexBuffer&) = delete;

        // Allow moving
        IndexBuffer(IndexBuffer&& other) noexcept;
        IndexBuffer& operator=(IndexBuffer&& other) noexcept;

        void Bind() const;
        void Unbind() const;

        unsigned int GetCount() const { return m_Count; }
        unsigned int GetID() const { return m_ibo; }

    private:
        unsigned int m_ibo = 0;
        unsigned int m_Count = 0;
    };

}  // namespace VizEngine
```

**Create `VizEngine/src/VizEngine/OpenGL/IndexBuffer.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/IndexBuffer.cpp

#include "IndexBuffer.h"
#include "VizEngine/Log.h"
#include <glad/glad.h>

namespace VizEngine
{
    IndexBuffer::IndexBuffer(const unsigned int* data, unsigned int count)
        : m_Count(count)
    {
        glGenBuffers(1, &m_ibo);
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, m_ibo);
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, count * sizeof(unsigned int), data, GL_STATIC_DRAW);
        VP_CORE_TRACE("IndexBuffer created: ID={}, Count={}", m_ibo, m_Count);
    }

    IndexBuffer::~IndexBuffer()
    {
        if (m_ibo != 0)
        {
            glDeleteBuffers(1, &m_ibo);
            VP_CORE_TRACE("IndexBuffer deleted: ID={}", m_ibo);
        }
    }

    IndexBuffer::IndexBuffer(IndexBuffer&& other) noexcept
        : m_ibo(other.m_ibo), m_Count(other.m_Count)
    {
        other.m_ibo = 0;
        other.m_Count = 0;
    }

    IndexBuffer& IndexBuffer::operator=(IndexBuffer&& other) noexcept
    {
        if (this != &other)
        {
            if (m_ibo != 0)
                glDeleteBuffers(1, &m_ibo);
            m_ibo = other.m_ibo;
            m_Count = other.m_Count;
            other.m_ibo = 0;
            other.m_Count = 0;
        }
        return *this;
    }

    void IndexBuffer::Bind() const
    {
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, m_ibo);
    }

    void IndexBuffer::Unbind() const
    {
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0);
    }

}  // namespace VizEngine
```

This class looks almost the same, with one difference. It takes a number of indices, not of bytes, and remembers it. The draw call has to know how many indices it should read, and OpenGL does not remember that for us.

---

## Step 3: Create VertexBufferLayout

Describes vertex attributes without needing OpenGL calls.

**Create `VizEngine/src/VizEngine/OpenGL/VertexBufferLayout.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/VertexBufferLayout.h

#pragma once

#include "VizEngine/Core.h"
#include <vector>
#include <glad/glad.h>

namespace VizEngine
{
    struct VertexBufferElement
    {
        unsigned int type;
        unsigned int count;
        unsigned char normalised;

        static unsigned int GetSizeOfType(unsigned int type)
        {
            switch (type)
            {
                case GL_FLOAT: return sizeof(float);
            }
            return 0;
        }
    };

    class VizEngine_API VertexBufferLayout
    {
    public:
        VertexBufferLayout() : m_Stride(0) {}

        template<typename T>
        void Push(unsigned int count);

        const std::vector<VertexBufferElement>& GetElements() const { return m_Elements; }
        unsigned int GetStride() const { return m_Stride; }

    private:
        std::vector<VertexBufferElement> m_Elements;
        unsigned int m_Stride;
    };

    // Template specialization for float, the only type our vertices use
    template<>
    inline void VertexBufferLayout::Push<float>(unsigned int count)
    {
        m_Elements.push_back({ GL_FLOAT, count, GL_FALSE });
        m_Stride += count * sizeof(float);
    }

}  // namespace VizEngine
```

We define `Push` only for `float`. With any other type, the linker reports an error. This is on purpose: `VertexArray` uses `glVertexAttribPointer`, and that function turns every attribute into floats for the shader. Real integers would need another function.

---

## Step 4: Create VertexArray

**Create `VizEngine/src/VizEngine/OpenGL/VertexArray.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/VertexArray.h

#pragma once

#include "VizEngine/Core.h"
#include "VertexBuffer.h"
#include "VertexBufferLayout.h"

namespace VizEngine
{
    class VizEngine_API VertexArray
    {
    public:
        VertexArray();
        ~VertexArray();

        // No copying
        VertexArray(const VertexArray&) = delete;
        VertexArray& operator=(const VertexArray&) = delete;

        // Allow moving
        VertexArray(VertexArray&& other) noexcept;
        VertexArray& operator=(VertexArray&& other) noexcept;

        void Bind() const;
        void Unbind() const;

        void LinkVertexBuffer(const VertexBuffer& vb, const VertexBufferLayout& layout) const;

        unsigned int GetID() const { return m_vao; }

    private:
        unsigned int m_vao = 0;
    };

}  // namespace VizEngine
```

**Create `VizEngine/src/VizEngine/OpenGL/VertexArray.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/VertexArray.cpp

#include "VertexArray.h"
#include "VizEngine/Log.h"
#include <glad/glad.h>

namespace VizEngine
{
    VertexArray::VertexArray()
    {
        glGenVertexArrays(1, &m_vao);
        VP_CORE_TRACE("VertexArray created: ID={}", m_vao);
    }

    VertexArray::~VertexArray()
    {
        if (m_vao != 0)
        {
            glDeleteVertexArrays(1, &m_vao);
            VP_CORE_TRACE("VertexArray deleted: ID={}", m_vao);
        }
    }

    VertexArray::VertexArray(VertexArray&& other) noexcept
        : m_vao(other.m_vao)
    {
        other.m_vao = 0;
    }

    VertexArray& VertexArray::operator=(VertexArray&& other) noexcept
    {
        if (this != &other)
        {
            if (m_vao != 0)
                glDeleteVertexArrays(1, &m_vao);
            m_vao = other.m_vao;
            other.m_vao = 0;
        }
        return *this;
    }

    void VertexArray::Bind() const
    {
        glBindVertexArray(m_vao);
    }

    void VertexArray::Unbind() const
    {
        glBindVertexArray(0);
    }

    void VertexArray::LinkVertexBuffer(const VertexBuffer& vb, const VertexBufferLayout& layout) const
    {
        Bind();
        vb.Bind();

        const auto& elements = layout.GetElements();
        size_t offset = 0;

        for (unsigned int i = 0; i < elements.size(); i++)
        {
            const auto& element = elements[i];
            glEnableVertexAttribArray(i);
            glVertexAttribPointer(
                i,
                element.count,
                element.type,
                element.normalised,
                layout.GetStride(),
                reinterpret_cast<const void*>(offset)
            );
            offset += element.count * VertexBufferElement::GetSizeOfType(element.type);
        }
    }

}  // namespace VizEngine
```

`LinkVertexBuffer()` is the heart of this chapter. It goes through the attributes in the order of the `Push` calls:

- `i` is the location, the number that a shader uses for this attribute. The first `Push` gets location 0, the second one location 1.
- `offset` grows by the size of each attribute. For our vertex, it takes the values 0, 16, 28 and 44 from the table.
- The stride is the same for all of them.

The order of the first two lines matters. The vertex array must be bound, because it stores the settings. The vertex buffer must be bound too, because `glVertexAttribPointer` has no parameter for it and takes the one that is bound (**Chapter 7**).

---

## Step 5: Update CMakeLists.txt

**Update both file lists in `VizEngine/CMakeLists.txt`:**

```cmake
set(VIZENGINE_SOURCES
    # Core
    src/VizEngine/Application.cpp
    src/VizEngine/Log.cpp
    # OpenGL
    src/VizEngine/OpenGL/ErrorHandling.cpp
    src/VizEngine/OpenGL/GLFWManager.cpp
    src/VizEngine/OpenGL/VertexBuffer.cpp    # NEW
    src/VizEngine/OpenGL/IndexBuffer.cpp     # NEW
    src/VizEngine/OpenGL/VertexArray.cpp     # NEW
    src/VizEngine/OpenGL/glad.c
)

set(VIZENGINE_HEADERS
    # Core headers
    src/VizEngine.h
    src/VizEngine/Application.h
    src/VizEngine/Core.h
    src/VizEngine/EntryPoint.h
    src/VizEngine/Log.h
    # OpenGL headers
    src/VizEngine/OpenGL/ErrorHandling.h
    src/VizEngine/OpenGL/GLFWManager.h
    src/VizEngine/OpenGL/VertexBuffer.h       # NEW
    src/VizEngine/OpenGL/IndexBuffer.h        # NEW
    src/VizEngine/OpenGL/VertexArray.h        # NEW
    src/VizEngine/OpenGL/VertexBufferLayout.h # NEW
    include/glad/glad.h
    include/KHR/khrplatform.h
)
```

---

## Step 6: Create a Quad in Application.cpp

Every vertex in this book has the same four attributes, in this order: position, normal, color, and texture coordinates. A layout is awkward to change once meshes exist, so we describe all four from the start, even though we use only position and color at first.

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "OpenGL/GLFWManager.h"
 #include "OpenGL/ErrorHandling.h"
+#include "OpenGL/VertexArray.h"
+#include "OpenGL/VertexBuffer.h"
+#include "OpenGL/IndexBuffer.h"

 namespace VizEngine
...
         ErrorHandling::HandleErrors();

+        // Vertex data for a quad
+        float vertices[] = {
+            // Position (x, y, z, w)      Normal             Color (r, g, b, a)        TexCoord
+            -0.5f, -0.5f, 0.0f, 1.0f,     0.0f, 0.0f, 1.0f,  1.0f, 0.0f, 0.0f, 1.0f,   0.0f, 0.0f,
+             0.5f, -0.5f, 0.0f, 1.0f,     0.0f, 0.0f, 1.0f,  0.0f, 1.0f, 0.0f, 1.0f,   1.0f, 0.0f,
+             0.5f,  0.5f, 0.0f, 1.0f,     0.0f, 0.0f, 1.0f,  0.0f, 0.0f, 1.0f, 1.0f,   1.0f, 1.0f,
+            -0.5f,  0.5f, 0.0f, 1.0f,     0.0f, 0.0f, 1.0f,  1.0f, 1.0f, 0.0f, 1.0f,   0.0f, 1.0f,
+        };
+
+        unsigned int indices[] = {
+            0, 1, 2,
+            2, 3, 0
+        };
+
+        // Create the vertex buffer
+        VertexBuffer vbo(vertices, sizeof(vertices));
+
+        // Define layout (same order as the columns above)
+        VertexBufferLayout layout;
+        layout.Push<float>(4);  // Position
+        layout.Push<float>(3);  // Normal
+        layout.Push<float>(4);  // Color
+        layout.Push<float>(2);  // TexCoord
+
+        // Create and configure VAO
+        VertexArray vao;
+        vao.LinkVertexBuffer(vbo, layout);
+
+        // The index buffer comes last. OpenGL stores its binding in the VAO, so a VAO must be bound
+        IndexBuffer ibo(indices, 6);
+
         // Main loop
         while (!window.WindowShouldClose())
```

> [!NOTE]
> Nothing is drawn yet. The quad needs a shader, and we build that class in Chapter 10.

---

## Step 7: Build and Run

```bash
# Windows
cmake --build build --config Debug
.\build\bin\Debug\Sandbox.exe

# Linux
cmake --build build
./build/bin/Sandbox
```

The window is still empty, but the log shows the new objects:

```
[HH:MM:SS] [VizPsyche] [trace] VertexBuffer created: ID=1
[HH:MM:SS] [VizPsyche] [trace] VertexArray created: ID=1
[HH:MM:SS] [VizPsyche] [trace] IndexBuffer created: ID=2, Count=6
```

Press Escape. The three "deleted" messages prove that the destructors run.

![Terminal with the log: three created lines for the buffers, then a key press and three deleted lines](../images/09-log.png)

Compare the order. C++ destroys local objects in the reverse order of their creation, so the index buffer is created last and deleted first. All three are gone before `GLFW terminated`, because `window` is the first object that `Run()` creates and the last one it destroys.

---

## Check it

There is no picture yet, but we can test the classes. Make each change for a moment, and take it back after that.

1. **The stride.** Add this line after the four `Push` calls. The log must say 52, as in the table:

   ```cpp
   VP_CORE_INFO("Stride: {} bytes", layout.GetStride());
   ```

2. **No copies.** Add `VertexBuffer copy = vbo;` after the index buffer. The program must not compile: `use of deleted function`. Without this rule, two objects would delete the same buffer.
3. **A move.** Now write `VertexBuffer moved = std::move(vbo);` instead. The log still shows one `VertexBuffer deleted: ID=1`, and not two. But the line comes first now, before the index buffer. Can you say why? `moved` owns the buffer, and it was created last.
4. **A wrong type.** Change the last `Push<float>(2)` to `Push<int>(2)`. The compiler accepts it, but the linker does not find `Push<int>`.

---

## Project Structure After This Chapter

```
VizEngine/src/VizEngine/OpenGL/
├── ErrorHandling.cpp
├── ErrorHandling.h
├── GLFWManager.cpp
├── GLFWManager.h
├── glad.c
├── IndexBuffer.cpp      # NEW
├── IndexBuffer.h        # NEW
├── VertexArray.cpp      # NEW
├── VertexArray.h        # NEW
├── VertexBuffer.cpp     # NEW
├── VertexBuffer.h       # NEW
└── VertexBufferLayout.h # NEW
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Nothing renders | VAO not bound | Call `vao.Bind()` before draw |
| Crash after move | Using moved-from object | Don't use object after `std::move` |
| Attributes wrong | Layout doesn't match data | Verify Push order matches vertex struct |

---

## Milestone

**Buffer Classes Complete**

You have:
- RAII-compliant `VertexBuffer`
- RAII-compliant `IndexBuffer`
- `VertexBufferLayout` for describing attributes
- `VertexArray` that links them together

---

## What's Next

In **Chapter 10**, we'll create a `Shader` class for compiling and managing GLSL programs.

> **Next:** [Chapter 10: Shader System](10_ShaderAndRenderer.md)

> **Previous:** [Chapter 8: RAII & Resource Management](08_RAIIAndResourceManagement.md)
