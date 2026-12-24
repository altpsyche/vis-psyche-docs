\newpage

# Chapter 4: DLL Architecture

Create a reusable DLL engine with export macros and an Application base class.

---

## Why a DLL?

| Benefit | Explanation |
|---------|-------------|
| **Separation** | Engine vs. game code are distinct |
| **Fast iteration** | Rebuild only what changed |
| **Reusability** | Multiple apps can use same engine |
| **Clear API** | Only exported symbols are public |

---

## Step 1: Create VizEngine CMakeLists.txt

**Create `VizEngine/CMakeLists.txt`:**

```cmake
project(VizEngine)

# Source Files
set(VIZENGINE_SOURCES
    src/VizEngine/Application.cpp
    src/glad.c
)

set(VIZENGINE_HEADERS
    src/VizEngine.h
    src/VizEngine/Application.h
    src/VizEngine/Core.h
    src/VizEngine/EntryPoint.h
    include/glad/glad.h
    include/KHR/khrplatform.h
)

# DLL Target
add_library(VizEngine SHARED
    ${VIZENGINE_SOURCES}
    ${VIZENGINE_HEADERS}
)

# Hide every symbol without VizEngine_API, as a Windows DLL does
set_target_properties(VizEngine PROPERTIES
    C_VISIBILITY_PRESET hidden
    CXX_VISIBILITY_PRESET hidden
)

# Include Directories
target_include_directories(VizEngine
    PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/src>
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/vendor/glm/glm>
    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/glfw/include
)

# Export Macros
target_compile_definitions(VizEngine
    PUBLIC
        $<$<PLATFORM_ID:Windows>:VP_PLATFORM_WINDOWS>
    PRIVATE
        VP_BUILD_DLL
        _CRT_SECURE_NO_WARNINGS
)

# Warnings
if(MSVC)
    target_compile_options(VizEngine PRIVATE /W4 /utf-8 /wd4251 /wd4275)
endif()

# Link Libraries
target_link_libraries(VizEngine
    PRIVATE
        glfw
        $<$<PLATFORM_ID:Windows>:opengl32>
        $<$<PLATFORM_ID:Linux>:GL>
)
```

`SHARED` makes a DLL on Windows and a `.so` shared library on Linux. The book says "DLL" for both.

> [!NOTE]
> The GLM include path ends in `glm/glm`, not `glm`. The repository keeps its headers in an inner `glm` folder, and pointing at that folder lets us write `#include "glm.hpp"`.

---

## Step 2: Create Core.h (Export Macros)

**Create `VizEngine/src/VizEngine/Core.h`:**

```cpp
// VizEngine/src/VizEngine/Core.h

#pragma once

#ifdef VP_PLATFORM_WINDOWS
    #ifdef VP_BUILD_DLL
        #define VizEngine_API __declspec(dllexport)
    #else
        #define VizEngine_API __declspec(dllimport)
    #endif
#elif defined(__GNUC__) || defined(__clang__)
    #define VizEngine_API __attribute__((visibility("default")))
#else
    #define VizEngine_API  // Fallback for unknown compilers
#endif
```

On Windows, a DLL exports only what we mark with `__declspec(dllexport)`. GCC and Clang do the opposite by default: they export every symbol. The two `VISIBILITY_PRESET` lines in `CMakeLists.txt` switch this off, and `visibility("default")` exports a class again. So a missing `VizEngine_API` gives a linker error on every platform, not only on Windows.

---

## Step 3: Create Application Class

**Create `VizEngine/src/VizEngine/Application.h`:**

```cpp
// VizEngine/src/VizEngine/Application.h

#pragma once

#include <memory>
#include "Core.h"

namespace VizEngine
{
    class VizEngine_API Application
    {
    public:
        Application();
        virtual ~Application();
        int Run();
    };

    // Users implement this factory function
    std::unique_ptr<Application> CreateApplication();

}  // namespace VizEngine
```

**Create `VizEngine/src/VizEngine/Application.cpp`:**

```cpp
// VizEngine/src/VizEngine/Application.cpp

#include "Application.h"
#include <glad/glad.h>
#include <GLFW/glfw3.h>
#include <iostream>

namespace VizEngine
{
    Application::Application()
    {
        std::cout << "[VizEngine] Application created" << std::endl;
    }

    Application::~Application()
    {
        std::cout << "[VizEngine] Application destroyed" << std::endl;
    }

    int Application::Run()
    {
        std::cout << "[VizEngine] Running..." << std::endl;

        if (!glfwInit())
        {
            std::cerr << "[VizEngine] Failed to initialize GLFW" << std::endl;
            return -1;
        }

        glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 4);
        glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 6);
        glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);

        GLFWwindow* window = glfwCreateWindow(1280, 720, "VizEngine", nullptr, nullptr);
        if (!window)
        {
            std::cerr << "[VizEngine] Failed to create window" << std::endl;
            glfwTerminate();
            return -1;
        }
        glfwMakeContextCurrent(window);

        if (!gladLoadGLLoader((GLADloadproc)glfwGetProcAddress))
        {
            std::cerr << "[VizEngine] Failed to initialize GLAD" << std::endl;
            return -1;
        }

        std::cout << "[VizEngine] OpenGL " << glGetString(GL_VERSION) << std::endl;

        while (!glfwWindowShouldClose(window))
        {
            if (glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS)
                glfwSetWindowShouldClose(window, true);

            glClearColor(0.1f, 0.1f, 0.15f, 1.0f);
            glClear(GL_COLOR_BUFFER_BIT);

            glfwSwapBuffers(window);
            glfwPollEvents();
        }

        glfwTerminate();
        std::cout << "[VizEngine] Shutdown complete" << std::endl;
        return 0;
    }

}  // namespace VizEngine
```

> [!IMPORTANT]
> **Monolithic Design (Intentional)**
>
> Currently, `Application::Run()` contains everything: window creation, OpenGL setup, the game loop, rendering, and cleanup. This is intentional for learning—you see the complete pipeline in one place without jumping between files.
>
> **Why this changes later:** As engines grow, mixing infrastructure (window, OpenGL context) with game logic (your code) creates problems:
> - Can't reuse the engine for different games
> - Hard to test pieces independently
> - Difficult to maintain as complexity grows
>
> In a later chapter, we'll refactor to separate concerns:
> - **Engine** owns the game loop and infrastructure
> - **Application** provides virtual hooks (`OnCreate`, `OnUpdate`, `OnRender`) that the engine calls
>
> For now, focus on understanding the complete flow. The current design is correct for this learning stage.

---

## Step 4: Create EntryPoint.h

**Create `VizEngine/src/VizEngine/EntryPoint.h`:**

```cpp
// VizEngine/src/VizEngine/EntryPoint.h

#pragma once

#include "Application.h"

int main()
{
    auto app = VizEngine::CreateApplication();
    int result = app->Run();
    // No delete needed - unique_ptr handles cleanup automatically

    return result;
}
```

---

## Step 5: Create VizEngine.h (Public Header)

**Create `VizEngine/src/VizEngine.h`:**

```cpp
// VizEngine/src/VizEngine.h

#pragma once

#include "VizEngine/Application.h"

// EntryPoint defines main() - include LAST
#include "VizEngine/EntryPoint.h"
```

---

## Step 6: Create Sandbox CMakeLists.txt

**Create `Sandbox/CMakeLists.txt`:**

```cmake
project(Sandbox)

set(SANDBOX_SOURCES src/SandboxApp.cpp)

add_executable(Sandbox ${SANDBOX_SOURCES})

target_link_libraries(Sandbox PRIVATE VizEngine)
```

Windows looks for a DLL next to the program that needs it. We don't have to copy anything, because `CMAKE_RUNTIME_OUTPUT_DIRECTORY` in the root `CMakeLists.txt` already puts `VizEngine.dll` and `Sandbox.exe` in the same folder.

---

## Step 7: Create SandboxApp.cpp

**Create `Sandbox/src/SandboxApp.cpp`:**

```cpp
// Sandbox/src/SandboxApp.cpp

#include <VizEngine.h>

class Sandbox : public VizEngine::Application
{
public:
    Sandbox() {}
    ~Sandbox() {}
};

std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication()
{
    return std::make_unique<Sandbox>();
}
```

---

## Step 8: Build and Run

```bash
# Windows
cmake -B build -G "Visual Studio 17 2022"
cmake --build build --config Debug
.\build\bin\Debug\Sandbox.exe

# Linux
cmake -B build -DCMAKE_BUILD_TYPE=Debug
cmake --build build
./build/bin/Sandbox
```

The last lines of the first command show that the project configures again:

![Terminal with the end of the CMake output: the VizPsyche Configuration block, Configuring done, Generating done](../images/04-configure.png)

Expected output:

```
[VizEngine] Application created
[VizEngine] Running...
[VizEngine] OpenGL 4.6.0 ...
```

An empty dark window opens. Press Escape to close it.

![Terminal listing Sandbox in build/bin and libVizEngine.so in build/lib, then the messages of the running Sandbox](../images/04-run.png)

The build made two files: the program `Sandbox`, and the engine library `libVizEngine.so`. All the `[VizEngine]` messages come from the library. The last two appear after you press Escape. On Windows, both files are in `build\bin\Debug`, and the library is called `VizEngine.dll`.

---

## Architecture Diagram

```mermaid
flowchart TB
    subgraph exe["Sandbox.exe"]
        main["main() from EntryPoint.h"]
        create["CreateApplication()"]
        sandbox["class Sandbox"]
    end
    subgraph dll["VizEngine.dll"]
        app["class Application (exported)"]
        run["Application::Run()"]
        loop["Window, OpenGL and render loop"]
    end
    main -->|"1. calls"| create
    create -->|"creates"| sandbox
    sandbox -->|"inherits from"| app
    main -->|"2. calls"| run
    run --> loop
```

`main()` is written in an engine header, but `SandboxApp.cpp` includes that header. So `main()` is compiled into `Sandbox.exe`, and only the exported class comes from `VizEngine.dll`.

---

## Common Issues

| Problem | Solution |
|---------|----------|
| "VizEngine.dll not found" | Check `CMAKE_RUNTIME_OUTPUT_DIRECTORY` in the root `CMakeLists.txt` |
| "unresolved external" or "undefined reference" | Add `VizEngine_API` to class |
| Submodule empty | `git submodule update --init` |

---

## Milestone

**Engine Architecture Established**

You have:
- VizEngine as a DLL
- Export/import macros
- Application base class
- EntryPoint abstraction
- Sandbox linking to engine

---

## What's Next

In **Chapter 5**, we'll add a proper logging system with spdlog.

> **Next:** [Chapter 5: Logging System](05_LoggingSystem.md)

> **Previous:** [Chapter 3: Project Structure](03_ProjectStructure.md)
