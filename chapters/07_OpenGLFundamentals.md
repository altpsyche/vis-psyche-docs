\newpage

# Chapter 7: OpenGL Fundamentals

Before we abstract OpenGL into clean C++ classes, we need to understand what's happening at the GPU level. This chapter explains the core concepts that power everything we'll build.

> [!NOTE]
> This chapter is conceptual. No new files are created—we're building understanding. Implementation starts in Chapter 9.

---

## The CPU-GPU Divide

Your computer has two processors:

| Processor | Good At | Memory |
|-----------|---------|--------|
| **CPU** | Sequential tasks, branching, complex logic | RAM (fast access) |
| **GPU** | Parallel tasks, same operation on many items | VRAM (separate from RAM) |

Rendering means:
1. CPU prepares data and commands
2. Data is uploaded to GPU memory (VRAM)
3. GPU processes data in parallel
4. Result appears on screen

**Key insight:** Data transfer between CPU and GPU is slow. Minimize it by uploading once, then referencing.

---

## The Graphics Pipeline

When you call `glDrawArrays()` or `glDrawElements()`, data flows through this pipeline:

```mermaid
flowchart TB
    data["Vertex data in VRAM"]
    vs["Vertex Shader<br/>runs once per vertex (programmable)"]
    pa["Primitive Assembly<br/>groups vertices into triangles"]
    ra["Rasterization<br/>converts triangles to fragments (pixels)"]
    fs["Fragment Shader<br/>runs once per fragment (programmable)"]
    tb["Tests and Blending<br/>depth test, stencil test, blending"]
    fb["Framebuffer (screen)"]
    data --> vs --> pa --> ra --> fs --> tb --> fb
```

### What You Control

- **Vertex Shader** — Written in GLSL, transforms vertex positions
- **Fragment Shader** — Written in GLSL, determines pixel colors

Everything else is handled by the GPU hardware.

### See the Stages

These pictures come from the program of **Chapter 2**, with small temporary changes. The three corners are red, green, and blue, as in the vertex data in the next section.

| Vertices | Triangle | Fragments |
|---|---|---|
| ![Three small squares on a dark background: red, green and blue](../images/07-vertices.png) | ![Thin outline of a triangle whose color changes along each edge](../images/07-wireframe.png) | ![Filled triangle that blends from red, green and blue corners](../images/07-interpolated.png) |

On the left, `glDrawArrays` draws `GL_POINTS` with a large `glPointSize`, so we see only the three vertices. In the middle, `glPolygonMode(GL_FRONT_AND_BACK, GL_LINE)` shows the outline of the triangle that primitive assembly built from them. On the right is the normal result: rasterization filled the triangle with fragments, and each fragment got a mix of the three corner colors.

The program [RenderDoc](https://renderdoc.org) can show the same stages with the real numbers. This is one frame of the unchanged program of Chapter 2. **Chapter 12** explains how to record a frame of your own.

![RenderDoc with the call glDrawArrays selected: tables with the three positions before and after the vertex shader, and a red preview of the triangle](../images/07-mesh-viewer.png)

**VS Input** lists the three vertices from the vertex buffer, and **VS Output** the positions that the vertex shader wrote. They are equal, because our vertex shader does not move anything. The preview shows the triangle that primitive assembly builds from them. Its red color comes from RenderDoc.

---

## Buffers: GPU Memory

A **buffer** is a block of GPU memory. We use two types, and a third object that describes them:

### Vertex Buffer Object (VBO)

Stores vertex data: positions, colors, texture coordinates, normals.

```cpp
float vertices[] = {
    // Position (x,y,z)    Color (r,g,b)
    -0.5f, -0.5f, 0.0f,    1.0f, 0.0f, 0.0f,
     0.5f, -0.5f, 0.0f,    0.0f, 1.0f, 0.0f,
     0.0f,  0.5f, 0.0f,    0.0f, 0.0f, 1.0f,
};

unsigned int VBO;
glGenBuffers(1, &VBO);
glBindBuffer(GL_ARRAY_BUFFER, VBO);
glBufferData(GL_ARRAY_BUFFER, sizeof(vertices), vertices, GL_STATIC_DRAW);
```

### Index Buffer Object (IBO / EBO)

Stores indices that reference vertices. Avoids duplicating shared vertices.

```cpp
// A quad (two triangles) shares 2 vertices
unsigned int indices[] = {
    0, 1, 2,  // First triangle
    2, 3, 0   // Second triangle (shares vertices 0 and 2)
};

unsigned int IBO;
glGenBuffers(1, &IBO);
glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, IBO);
glBufferData(GL_ELEMENT_ARRAY_BUFFER, sizeof(indices), indices, GL_STATIC_DRAW);
```

### Vertex Array Object (VAO)

A VAO is not a buffer and holds no vertex data. It stores the *configuration* of the vertex attributes. It remembers:
- How to interpret the data of each attribute (layout)
- Which VBO each attribute reads from
- Which IBO is bound

It does not remember which VBO is bound to `GL_ARRAY_BUFFER`. `glVertexAttribPointer` takes the VBO that is bound at that moment and stores it for that one attribute.

```cpp
unsigned int VAO;
glGenVertexArrays(1, &VAO);
glBindVertexArray(VAO);

// Now configure attributes...
// VAO remembers this configuration
```

---

## Vertex Attributes

Vertices have **attributes**: position, color, normals, texture coordinates, etc.

We tell OpenGL how to interpret the raw bytes:

```cpp
// Attribute 0: Position (3 floats, offset 0)
glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 6 * sizeof(float), (void*)0);
glEnableVertexAttribArray(0);

// Attribute 1: Color (3 floats, offset 3 floats)
glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, 6 * sizeof(float), (void*)(3 * sizeof(float)));
glEnableVertexAttribArray(1);
```

**Parameters explained:**

| Parameter | Meaning |
|-----------|---------|
| Index | Attribute location (matches shader `layout(location = X)`) |
| Size | Number of components (3 for vec3) |
| Type | Data type (GL_FLOAT) |
| Normalized | Only for integer data: convert unsigned types to 0 to 1, and signed types to -1 to 1. We store floats, so `GL_FALSE` |
| Stride | Bytes between consecutive vertices |
| Offset | Byte offset to this attribute within the vertex |

---

## Shaders

Shaders are programs that run on the GPU, written in **GLSL** (OpenGL Shading Language).

### Vertex Shader

Runs once per vertex. Main job: transform position to clip space.

```glsl
#version 460 core

layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aColor;

out vec3 vertexColor;  // Pass to fragment shader

uniform mat4 u_MVP;    // Model-View-Projection matrix

void main()
{
    gl_Position = u_MVP * vec4(aPos, 1.0);
    vertexColor = aColor;
}
```

### Fragment Shader

Runs once per fragment. Main job: determine the color of that fragment. Where triangles overlap, one pixel gets several fragments.

```glsl
#version 460 core

in vec3 vertexColor;   // From vertex shader
out vec4 FragColor;    // Final output

void main()
{
    FragColor = vec4(vertexColor, 1.0);
}
```

### Shader Compilation

```cpp
// 1. Create shader
unsigned int vertexShader = glCreateShader(GL_VERTEX_SHADER);

// 2. Attach source
glShaderSource(vertexShader, 1, &vertexShaderSource, nullptr);

// 3. Compile
glCompileShader(vertexShader);

// 4. Check for errors
int success;
glGetShaderiv(vertexShader, GL_COMPILE_STATUS, &success);
if (!success) {
    char infoLog[512];
    glGetShaderInfoLog(vertexShader, 512, nullptr, infoLog);
    // Handle error
}

// 5. Create program and link
unsigned int program = glCreateProgram();
glAttachShader(program, vertexShader);
glAttachShader(program, fragmentShader);
glLinkProgram(program);

// 6. Use program
glUseProgram(program);
```

---

## Uniforms

**Uniforms** are global variables you set from C++ that all shader invocations can read.

Common uniforms:
- `u_MVP` — Transformation matrix
- `u_ObjectColor` — Object color
- `u_Time` — Animation time
- `u_MainTex` — Texture sampler

```cpp
// Get location (cache this!)
int location = glGetUniformLocation(program, "u_MVP");

// Set value
glUniformMatrix4fv(location, 1, GL_FALSE, glm::value_ptr(mvp));
```

---

## Coordinate Systems

A vertex passes through multiple coordinate spaces:

```mermaid
flowchart TB
    local["Local Space<br/>model coordinates"]
    world["World Space<br/>scene coordinates"]
    view["View Space<br/>relative to the camera"]
    clip["Clip Space<br/>what the vertex shader writes to gl_Position"]
    ndc["Normalized Device Coordinates<br/>-1 to 1 on each axis"]
    screen["Screen Space<br/>pixel coordinates"]
    local -->|"× Model Matrix"| world
    world -->|"× View Matrix"| view
    view -->|"× Projection Matrix"| clip
    clip -->|"÷ w (perspective divide, done by the GPU)"| ndc
    ndc -->|"Viewport transform (done by the GPU)"| screen
```

### The Fourth Component: w

A position has three coordinates, but the shader writes four: `vec4(aPos, 1.0)`. The fourth one is called **w**, and a position with a w is in **homogeneous coordinates**. It is there for two reasons:

- A 4x4 matrix can move a point only if the point has a w of 1. With a w of 0 the matrix rotates and scales, but does not move. That is right for directions.
- The projection matrix writes the distance in front of the camera into w. The GPU then divides x, y and z by w. A point that is twice as far away lands at half the distance from the center of the screen, so far objects look smaller.

### The MVP Matrix

The **MVP matrix** combines all three transformations:

```cpp
glm::mat4 model = glm::translate(glm::mat4(1.0f), position);
glm::mat4 view = glm::lookAt(cameraPos, target, up);
glm::mat4 projection = glm::perspective(glm::radians(45.0f), aspect, 0.1f, 100.0f);

glm::mat4 MVP = projection * view * model;  // Order matters!
```

The last two values of `glm::perspective` are the **near plane** and the **far plane**. The camera sees only what is between these two distances, here from 0.1 to 100 units. OpenGL cuts away everything closer or farther.

---

## The Draw Call

Finally, we tell OpenGL to render:

```cpp
glBindVertexArray(VAO);                    // Bind configuration
glUseProgram(shaderProgram);               // Use shader

// Non-indexed drawing
glDrawArrays(GL_TRIANGLES, 0, 3);          // 3 vertices

// Indexed drawing (preferred)
glDrawElements(GL_TRIANGLES, 6, GL_UNSIGNED_INT, 0);  // 6 indices
```

---

## State Machine

OpenGL is a **state machine**. Functions modify global state:

```cpp
glBindBuffer(GL_ARRAY_BUFFER, VBO);    // VBO is now "current"
glBindVertexArray(VAO);                // VAO is now "current"
glUseProgram(shader);                  // Shader is now "current"
```

Subsequent calls operate on whatever is currently bound. This is why we "bind before use."

---

## Summary

| Concept | Purpose |
|---------|---------|
| **VBO** | Stores vertex data in GPU memory |
| **IBO** | Stores indices to avoid vertex duplication |
| **VAO** | Stores vertex attribute configuration |
| **Vertex Shader** | Transforms vertex positions |
| **Fragment Shader** | Determines pixel colors |
| **Uniforms** | Pass data from C++ to shaders |
| **MVP Matrix** | Transforms from local to clip space |

---

## What's Next

In **Chapter 8**, we'll learn about RAII and C++ patterns for safely managing these OpenGL resources.

> **Next:** [Chapter 8: RAII & Resource Management](08_RAIIAndResourceManagement.md)

> **Previous:** [Chapter 6: Window & Context](06_WindowAndContext.md)
