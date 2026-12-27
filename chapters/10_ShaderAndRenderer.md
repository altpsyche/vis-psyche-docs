\newpage

# Chapter 10: Shader System

Create a `Shader` class that handles loading, compiling, and using GLSL shader programs.

---

## What We're Building

| Feature | Purpose |
|---------|---------|
| File parsing | Load vertex/fragment shaders from one file |
| Compilation | Compile and link shader program |
| Error reporting | Log detailed shader errors |
| Uniform caching | Cache uniform locations for performance |

---

## Background

### A compiler inside of the driver

Our C++ code is compiled once, before the program starts. A shader is different: the program carries its source code as text, and the graphics driver compiles it while the program runs. Each GPU has its own machine code, and only the driver knows it.

So the work of our class has these stages, and each of them can fail:

```mermaid
flowchart LR
    file["Shader file"] -->|parse| source["Two texts"]
    source -->|compile| objects["Two shader objects"]
    objects -->|link| program["One program"]
```

Compiling finds mistakes inside of one shader, such as a missing semicolon. Linking connects the two, and finds what does not fit together, such as an `in` of the fragment shader for which the vertex shader has no `out`. OpenGL does not report either on its own. We have to ask after each stage, and the text with the reason comes from the driver.

### Uniforms have numbers

A uniform has a name in the shader, but OpenGL sets it by a number, its **location**. `glGetUniformLocation` translates the name. It has to search for it, and we set several uniforms for each object in every frame. So the class remembers each answer in a map.

The answer is -1 if there is no such uniform. There are two reasons for that: a typing mistake, or a uniform that the shader declares but does not use. The compiler removes the second kind. OpenGL ignores a value for location -1 without an error, so we write a warning ourselves.

---

## Shader File Format

Both shaders of a program live in one file. A `#shader` line marks where each one starts:

```glsl
#shader vertex
// ... vertex shader code ...

#shader fragment
// ... fragment shader code ...
```

`#shader` is our own marker, not GLSL. Our `Shader` class removes these lines before it compiles the code.

---

## Step 1: Create unlit.shader

**Create `VizEngine/src/resources/shaders/unlit.shader`:**

```glsl
#shader vertex
#version 460 core

layout (location = 0) in vec4 aPos;       // Position (w=1)
layout (location = 1) in vec3 aNormal;    // Normal (unused in unlit)
layout (location = 2) in vec4 aColor;     // Vertex color
layout (location = 3) in vec2 aTexCoord;  // Texture coords (used in Chapter 11)

out vec4 v_Color;
out vec2 v_TexCoord;

uniform mat4 u_MVP;

void main()
{
    gl_Position = u_MVP * aPos;
    v_Color = aColor;
    v_TexCoord = aTexCoord;
}

#shader fragment
#version 460 core

in vec4 v_Color;
in vec2 v_TexCoord;
out vec4 FragColor;

uniform vec4 u_ObjectColor;

void main()
{
    // Multiply vertex color with object color
    FragColor = v_Color * u_ObjectColor;
}
```

The `layout (location = ...)` numbers match the order of the `Push` calls in Chapter 9.

---

## Step 2: Create Shader.h

**Create `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Shader.h

#pragma once

#include <glad/glad.h>
#include <string>
#include <fstream>
#include <sstream>
#include <unordered_map>
#include "glm.hpp"
#include "VizEngine/Core.h"

namespace VizEngine
{
    struct ShaderPrograms
    {
        std::string VertexProgram;
        std::string FragmentProgram;
    };

    class VizEngine_API Shader
    {
    public:
        Shader(const std::string& shaderFile);
        ~Shader();

        // No copying
        Shader(const Shader&) = delete;
        Shader& operator=(const Shader&) = delete;

        // Allow moving
        Shader(Shader&& other) noexcept;
        Shader& operator=(Shader&& other) noexcept;

        void Bind() const;
        void Unbind() const;

        // Uniform setters
        void SetBool(const std::string& name, bool value);
        void SetInt(const std::string& name, int value);
        void SetFloat(const std::string& name, float value);
        void SetVec2(const std::string& name, const glm::vec2& value);
        void SetVec3(const std::string& name, const glm::vec3& value);
        void SetVec4(const std::string& name, const glm::vec4& value);
        void SetMatrix3fv(const std::string& name, const glm::mat3& matrix);
        void SetMatrix4fv(const std::string& name, const glm::mat4& matrix);

    private:
        std::string m_shaderPath;
        unsigned int m_program;
        std::unordered_map<std::string, int> m_LocationCache;

        ShaderPrograms ShaderParser(const std::string& shaderFile);
        unsigned int CompileShader(unsigned int type, const std::string& source);
        unsigned int CreateShader(const std::string& vert, const std::string& frag);
        int GetUniformLocation(const std::string& name);
        // Returns true on success, false on error
        bool CheckCompileErrors(unsigned int shader, std::string type);
    };
}
```

> [!NOTE]
> The main matrix uniform setter is `SetMatrix4fv()` (not `SetMat4`). Use `SetVec3` and `SetVec4` for vectors.

---

## Step 3: Create Shader.cpp

**Create `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```cpp
// VizEngine/src/VizEngine/OpenGL/Shader.cpp

#include "Shader.h"
#include "VizEngine/Log.h"
#include <stdexcept>
#include <gtc/type_ptr.hpp>

namespace VizEngine
{
    Shader::Shader(const std::string& shaderFile)
        : m_shaderPath(shaderFile), m_program(0)
    {
        // Parse the shader file
        ShaderPrograms sources = ShaderParser(shaderFile);
        if (sources.VertexProgram.empty() || sources.FragmentProgram.empty())
        {
            VP_CORE_ERROR("Failed to parse shader file: {}", shaderFile);
            throw std::runtime_error("Failed to parse shader: " + shaderFile);
        }
        
        // Compile and link
        m_program = CreateShader(sources.VertexProgram, sources.FragmentProgram);
        if (m_program == 0)
        {
            VP_CORE_ERROR("Failed to compile/link shader: {}", shaderFile);
            throw std::runtime_error("Failed to compile shader: " + shaderFile);
        }
        
        VP_CORE_INFO("Shader created: {} (ID={})", shaderFile, m_program);
    }
```

> [!IMPORTANT]
> The Shader constructor throws `std::runtime_error` if parsing or compilation fails. This follows the RAII principle: an object should be valid if construction succeeds. Callers can use try-catch or let the exception propagate.
>
> Nothing in our program catches it yet. If a shader has an error, the log shows the reason and the program ends at once, on Linux with a message such as `terminate called after throwing an instance of 'std::runtime_error'`.

**Continue `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```cpp
    Shader::~Shader()
    {
        if (m_program != 0)
        {
            glDeleteProgram(m_program);
            VP_CORE_TRACE("Shader deleted: {}", m_shaderPath);
        }
    }

    Shader::Shader(Shader&& other) noexcept
        : m_shaderPath(std::move(other.m_shaderPath))
        , m_program(other.m_program)
        , m_LocationCache(std::move(other.m_LocationCache))
    {
        other.m_program = 0;
    }

    Shader& Shader::operator=(Shader&& other) noexcept
    {
        if (this != &other)
        {
            if (m_program != 0)
                glDeleteProgram(m_program);

            m_shaderPath = std::move(other.m_shaderPath);
            m_program = other.m_program;
            m_LocationCache = std::move(other.m_LocationCache);
            other.m_program = 0;
        }
        return *this;
    }

    void Shader::Bind() const { glUseProgram(m_program); }
    void Shader::Unbind() const { glUseProgram(0); }

    ShaderPrograms Shader::ShaderParser(const std::string& shaderFile)
    {
        std::ifstream file(shaderFile);
        if (!file.is_open())
        {
            VP_CORE_ERROR("Failed to open shader: {}", shaderFile);
            return {};
        }

        enum class ShaderType { None = -1, Vertex = 0, Fragment = 1 };
        ShaderType type = ShaderType::None;

        std::stringstream ss[2];
        std::string line;

        while (std::getline(file, line))
        {
            if (line.find("#shader") != std::string::npos)
            {
                if (line.find("vertex") != std::string::npos)
                    type = ShaderType::Vertex;
                else if (line.find("fragment") != std::string::npos)
                    type = ShaderType::Fragment;
            }
            else if (type != ShaderType::None)
            {
                ss[int(type)] << line << '\n';
            }
        }

        return { ss[0].str(), ss[1].str() };
    }

    unsigned int Shader::CompileShader(unsigned int type, const std::string& source)
    {
        unsigned int shader = glCreateShader(type);
        const char* src = source.c_str();
        glShaderSource(shader, 1, &src, nullptr);
        glCompileShader(shader);
        return shader;  // CreateShader checks for errors
    }

    unsigned int Shader::CreateShader(const std::string& vert, const std::string& frag)
    {
        unsigned int program = glCreateProgram();

        unsigned int vs = CompileShader(GL_VERTEX_SHADER, vert);
        if (!CheckCompileErrors(vs, "VERTEX"))
        {
            glDeleteShader(vs);
            glDeleteProgram(program);
            return 0;
        }

        unsigned int fs = CompileShader(GL_FRAGMENT_SHADER, frag);
        if (!CheckCompileErrors(fs, "FRAGMENT"))
        {
            glDeleteShader(vs);
            glDeleteShader(fs);
            glDeleteProgram(program);
            return 0;
        }

        glAttachShader(program, vs);
        glAttachShader(program, fs);
        glLinkProgram(program);

        // Cleanup shader objects (attached to program, no longer needed)
        glDeleteShader(vs);
        glDeleteShader(fs);

        if (!CheckCompileErrors(program, "PROGRAM"))
        {
            glDeleteProgram(program);
            return 0;
        }

        return program;
    }

    int Shader::GetUniformLocation(const std::string& name)
    {
        auto it = m_LocationCache.find(name);
        if (it != m_LocationCache.end())
            return it->second;

        int location = glGetUniformLocation(m_program, name.c_str());
        if (location == -1)
            VP_CORE_WARN("Uniform '{}' not found", name);

        m_LocationCache[name] = location;
        return location;
    }

    // Returns true on success, false on error
    bool Shader::CheckCompileErrors(unsigned int shader, std::string type)
    {
        int success;
        char infoLog[1024];
        if (type != "PROGRAM")
        {
            glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
            if (!success)
            {
                glGetShaderInfoLog(shader, 1024, NULL, infoLog);
                VP_CORE_ERROR("{} Shader Error:\n{}", type, infoLog);
                return false;
            }
        }
        else
        {
            glGetProgramiv(shader, GL_LINK_STATUS, &success);
            if (!success)
            {
                glGetProgramInfoLog(shader, 1024, NULL, infoLog);
                VP_CORE_ERROR("Shader Linking Error:\n{}", infoLog);
                return false;
            }
        }
        return true;
    }

    void Shader::SetBool(const std::string& name, bool value)
    {
        glUniform1i(GetUniformLocation(name), (int)value);
    }

    void Shader::SetInt(const std::string& name, int value)
    {
        glUniform1i(GetUniformLocation(name), value);
    }

    void Shader::SetFloat(const std::string& name, float value)
    {
        glUniform1f(GetUniformLocation(name), value);
    }

    void Shader::SetVec2(const std::string& name, const glm::vec2& value)
    {
        glUniform2fv(GetUniformLocation(name), 1, glm::value_ptr(value));
    }

    void Shader::SetVec3(const std::string& name, const glm::vec3& value)
    {
        glUniform3fv(GetUniformLocation(name), 1, glm::value_ptr(value));
    }

    void Shader::SetVec4(const std::string& name, const glm::vec4& value)
    {
        glUniform4fv(GetUniformLocation(name), 1, glm::value_ptr(value));
    }

    void Shader::SetMatrix3fv(const std::string& name, const glm::mat3& matrix)
    {
        glUniformMatrix3fv(GetUniformLocation(name), 1, GL_FALSE, glm::value_ptr(matrix));
    }

    void Shader::SetMatrix4fv(const std::string& name, const glm::mat4& matrix)
    {
        glUniformMatrix4fv(GetUniformLocation(name), 1, GL_FALSE, glm::value_ptr(matrix));
    }

}  // namespace VizEngine
```

Some details that are easy to miss:

- **`Bind()` comes before the setters.** `glUniform...` has no parameter for the program. It writes into the one that is in use. If you set a value while another shader is bound, the wrong shader gets it.
- **A program keeps its values.** A uniform stays as it is until somebody sets it again, also over several frames.
- **We delete the two shader objects after linking.** The program contains the result, as an executable contains the result of object files.
- **The map also remembers -1.** So a missing uniform gives one warning, and not one in every frame.
- **`GL_FALSE` in the matrix functions** means that OpenGL should not swap rows and columns. GLM stores its matrices column by column, exactly as OpenGL expects them.

---

## Step 4: Update CMakeLists.txt

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/OpenGL/VertexArray.cpp     # NEW
+    src/VizEngine/OpenGL/Shader.cpp
     src/VizEngine/OpenGL/glad.c
...
     src/VizEngine/OpenGL/VertexBufferLayout.h # NEW
+    src/VizEngine/OpenGL/Shader.h
     include/glad/glad.h
```

---

## Step 5: Copy the Resources

The program opens `resources/shaders/unlit.shader`. That path is relative to the folder the program runs from, but the file is in `VizEngine/src/resources/`. So the build has to copy the `resources` folder next to the executable.

**Update `Sandbox/CMakeLists.txt`:**

```diff
     target_compile_options(Sandbox PRIVATE -Wall -Wextra -Wpedantic)
 endif()
+
+# Start in the executable's folder when debugging in Visual Studio
+set_target_properties(Sandbox PROPERTIES
+    VS_DEBUGGER_WORKING_DIRECTORY "$<TARGET_FILE_DIR:Sandbox>"
+)
+
+# Folder of the executable. Visual Studio adds a folder per configuration (Debug, Release).
+set(SANDBOX_OUTPUT_DIR "${CMAKE_RUNTIME_OUTPUT_DIRECTORY}")
+get_property(IS_MULTI_CONFIG GLOBAL PROPERTY GENERATOR_IS_MULTI_CONFIG)
+if(IS_MULTI_CONFIG)
+    set(SANDBOX_OUTPUT_DIR "${CMAKE_RUNTIME_OUTPUT_DIRECTORY}/$<CONFIG>")
+endif()
+
+# Copy the resources on every build
+add_custom_target(SandboxResources
+    COMMENT "Copying resources to output directory..."
+    COMMAND ${CMAKE_COMMAND} -E make_directory "${SANDBOX_OUTPUT_DIR}/resources"
+    COMMAND ${CMAKE_COMMAND} -E copy_directory
+        "${CMAKE_SOURCE_DIR}/VizEngine/src/resources"
+        "${SANDBOX_OUTPUT_DIR}/resources"
+    VERBATIM
+)
+add_dependencies(Sandbox SandboxResources)
```

> [!NOTE]
> We use a custom target because it runs on every build. A `POST_BUILD` command would run only when the executable is linked again, so an edited shader would not be copied until some C++ code changed too.

---

## Step 6: Draw the Quad

Load the shader after the buffers, and draw in the main loop. We have no camera yet, so `u_MVP` is the identity matrix: positions go straight to the screen.

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "OpenGL/VertexBuffer.h"
 #include "OpenGL/IndexBuffer.h"
+#include "OpenGL/Shader.h"

 namespace VizEngine
...
         IndexBuffer ibo(indices, 6);

+        // Load the shader
+        Shader shader("resources/shaders/unlit.shader");
+
         // Main loop
         while (!window.WindowShouldClose())
...
             glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);

-            // Rendering goes here
+            // Set uniforms
+            shader.Bind();
+            shader.SetMatrix4fv("u_MVP", glm::mat4(1.0f));
+            shader.SetVec4("u_ObjectColor", glm::vec4(1.0f));
+
+            // Draw the quad
+            vao.Bind();
+            ibo.Bind();
+            glDrawElements(GL_TRIANGLES, ibo.GetCount(), GL_UNSIGNED_INT, nullptr);

             window.SwapBuffers();
```

> [!IMPORTANT]
> Shader paths are relative to the folder you run from. Visual Studio already starts in the right folder. In a terminal, change to the executable's folder first.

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

A quad with a different color in each corner fills the middle of the window. From now on, always run the Sandbox this way.

![Rectangle with red, green, blue and yellow corners that blend into each other](../images/10-quad.png)

Look at the diagonal from red to blue. This is the edge where the two triangles of the quad meet. Each triangle blends only the colors of its own three corners. The quad is wider than it is high because positions go straight to the screen, and the window is wider than it is high.

---

## Check it

Make each change for a moment, build, and look. Take it back after that.

1. **A uniform.** Before you start the program, predict what the quad looks like with this color:

   ```cpp
   shader.SetVec4("u_ObjectColor", glm::vec4(1.0f, 0.0f, 0.0f, 1.0f));
   ```

   ![Rectangle that is red on the left side and becomes black towards the right side](../images/10-tint.png)

   The shader multiplies, so only the red part of each corner is left. Red and yellow contain red, and both are on the left. Green and blue have none, so the right side is black.

2. **An error in the shader.** Write `u_ObjectColour` in the last line of the fragment shader. No C++ file has changed, and the build only copies the shader. The program ends at once, with a message such as this one from an NVIDIA driver:

   ```
   [HH:MM:SS] [VizPsyche] [error] FRAGMENT Shader Error:
   0(12) : error C1503: undefined variable "u_ObjectColour"
   ```

   The error is in line 12, but not of the file. Our parser gives each shader to the driver as a text of its own, so the driver counts from the line after `#shader fragment`.

3. **An error in C++.** Now write the wrong name in `Application.cpp` instead: `shader.SetVec4("u_ObjectColour", ...)`. The program runs. There is one warning, `Uniform 'u_ObjectColour' not found`, and the quad is black. Nobody has set the real uniform, and all uniforms start with 0.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| "Failed to open shader" | Started from the wrong folder | Run the Sandbox from the executable's folder |
| Uniform warning | Typo in uniform name | Check shader source matches C++ |
| Black output | Shader not bound | Call `shader.Bind()` before draw |

---

## Milestone

**Shader System Complete**

You have:
- Combined shader file format
- Shader parsing and compilation
- Uniform location caching
- `SetMatrix3fv`, `SetMatrix4fv`, `SetVec2`, `SetVec3`, `SetVec4`, etc.

---

## What's Next

In **Chapter 11**, we'll add texture support with `stb_image`.

> **Next:** [Chapter 11: Texture System](11_Textures.md)

> **Previous:** [Chapter 9: Buffer Classes](09_BufferClasses.md)

