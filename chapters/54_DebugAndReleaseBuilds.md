\newpage

# Chapter 54: Debug and Release Builds

Until now we built the Sandbox in one way: for us, the people who write it. In this chapter we make two programs from the same code. The debug build looks for mistakes and tells us as much as it can. The release build is for people who only want to run the program. On the way, the engine gets a log file, names for its passes in RenderDoc, and its first tests.

---

## Introduction

Open the Sandbox in RenderDoc, as in **Chapter 12**, and record a frame. Which of these calls draws the ambient occlusion?

![RenderDoc with a long list of calls, almost all of them glClear or glDrawElements(6). One is selected, and it draws into Texture 132](../images/54-events-before.png)

It is the selected one. But you only find it by clicking through the list until the picture looks right, and then it is called `glDrawElements(6)`, like ten others, and draws into "Texture 132". The engine knows the answer all the time: `GPUTimer` gives every pass a name since **Chapter 50**. It only does not tell RenderDoc.

There are more places where the engine keeps things to itself, or does the wrong thing:

- If the engine cannot start, it writes the reason to a console window and ends with the exit code 0, which means "everything went well".
- If the program crashes on the computer of somebody else, the console is gone, and the messages with it.
- `Skybox` throws an exception if you give it no texture. `Framebuffer` logs an error and goes on. `Engine` has an assertion. All three are the same kind of mistake.
- We changed the calculation of all world matrices in **Chapter 53** and checked it by looking at a vase.

**This chapter's solution** is one idea, and tools that follow from it. The idea: **a mistake in the code and a problem with a file are different things.** A mistake in the code should stop the program at once, while you are there with a debugger. A missing file can happen to anybody, and the program should go on if it can. Two builds let us treat both correctly.

---

## What We're Building

| Class / File | Description |
|---|---|
| **CMakeLists.txt** update | A build type if you give none, and a folder with tests. |
| **Core.h** update | `VP_DEBUG_BUILD`, one name that says which build this is. |
| **Skybox**, **Framebuffer** and others update | Assertions for mistakes of the caller. |
| **Engine**, **EntryPoint.h** update | A result, so the program has a correct exit code. |
| **Log** update | A second place for all messages: `VizPsyche.log`. |
| **ErrorHandling**, **GLFWManager** update | A debug context only on request, readable messages, a stop at the wrong call. |
| **GPUTimer**, **Texture**, **Framebuffer**, **Shader** update | Names that RenderDoc shows. |
| **Tests/** | A small program that checks `Transform` and `Scene`. |

---

## Background

### What is a build type?

A build type is a set of flags for the compiler. CMake knows a few of them. We need two:

| | Debug | Release |
|---|---|---|
| Optimization | None. Each line of code becomes its own instructions | Full. Lines are moved, merged and removed |
| Information for the debugger | Yes | No |
| `NDEBUG` is defined | No | Yes |

`NDEBUG` means "not debug". It is old: the C language uses it to switch off its own `assert()`. Our assertions from **Chapter 5** follow it as well. In a release build, `VP_CORE_ASSERT(texture)` leaves nothing behind, not even the comparison.

So a check that is an assertion costs nothing in the finished program. This is the good side. The bad side: nobody checks any more. That is fine for a mistake in the code, because you have already found it in the debug build. It is wrong for a missing file, because that can happen at any time.

### Three kinds of problems

This gives us a rule for the whole engine:

| What is wrong | Example | What we do |
|---|---|---|
| The caller made a mistake | Color slot 9 of a framebuffer that has 8 | `VP_CORE_ASSERT` |
| A file is missing or broken | A texture that is not there | Log an error and go on without it |
| A constructor cannot make a usable object | A shader that does not compile | Throw an exception. The caller decides what happens without the object |

The question to ask is always the same: **can this happen in a program without mistakes?** If not, it is an assertion.

The last line exists because a constructor cannot return an error. **Chapter 48** shows the other half: `SSAOEffect` catches the exception of `Shader`, and the picture is drawn without the effect.

---

## Step 1: Two Builds

### A build type for everybody

**Update `CMakeLists.txt`:**

```diff
 set(CMAKE_CXX_STANDARD_REQUIRED ON)
 set(CMAKE_CXX_EXTENSIONS OFF)

+# Build type. Without one, CMake sets no flags at all: neither optimized nor made for a debugger.
+# FORCE, because project() has already stored an empty value. Visual Studio picks the type at build time
+get_property(IS_MULTI_CONFIG GLOBAL PROPERTY GENERATOR_IS_MULTI_CONFIG)
+if(NOT IS_MULTI_CONFIG AND NOT CMAKE_BUILD_TYPE)
+    set(CMAKE_BUILD_TYPE Debug CACHE STRING "Debug or Release" FORCE)
+endif()
+
 # Output Directories
 set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)
 set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/lib)
```

On Linux, you have always written `-DCMAKE_BUILD_TYPE=Debug`. If you forget it, CMake does not choose one for you, and it does not warn you. The result has neither optimization nor information for the debugger, so it is bad for both purposes. Now it is a debug build.

**`FORCE`** looks too strong, but without it the line does nothing. `project()` has already stored a build type at this point: an empty one. A cache variable that exists is only replaced with `FORCE`. The `if` around it makes sure that we never replace a type that you gave.

**Visual Studio** is different. It creates one project for all build types, and you choose with `--config` when you build. CMake calls this a multi-config generator.

This is also why Linux needs a second folder. One folder can hold only one build type:

**Update `.gitignore`:**

```diff
 # Build directories
 build/
+build-release/
 out/
 cmake-build-*/
```

### One name

**Update `VizEngine/src/VizEngine/Core.h`:**

```diff
 // VizEngine/src/VizEngine/Core.h
+// Chapter 54: Debug and Release Builds — VP_DEBUG_BUILD.

 #pragma once

+// CMake defines NDEBUG in release builds. Our own name for the opposite is easier to read
+#ifndef NDEBUG
+    #define VP_DEBUG_BUILD
+#endif
+
 #ifdef VP_PLATFORM_WINDOWS
     #ifdef VP_BUILD_DLL
         #define VizEngine_API __declspec(dllexport)
```

**Update `VizEngine/src/VizEngine/Log.h`:**

```diff
 // VizEngine/src/VizEngine/Log.h
+// Chapter 54: Debug and Release Builds — assertions follow VP_DEBUG_BUILD. Log file.

 #pragma once

...
 // =============================================================================
 // Assertion Macros (Debug-only, stripped in release builds)
 // =============================================================================
-#ifdef NDEBUG
+#ifndef VP_DEBUG_BUILD
     #define VP_CORE_ASSERT(condition, ...)
     #define VP_ASSERT(condition, ...)
 #else
```

`#ifndef NDEBUG` means "if not not debug". You have to stop and think each time you read it, and we will need it in more places from now on. `VP_DEBUG_BUILD` says what it is.

We did not call it `VP_DEBUG`. Next to `VP_TRACE` and `VP_INFO`, everybody would read it as a macro that writes a log message.

> [!WARNING]
> The compiler does not complain about `#ifdef` with a name that it does not know. A file that uses `VP_DEBUG_BUILD` without including `Core.h` behaves like a release build, and nothing tells you.

### Which one is running?

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	void DrawStats(VizEngine::UIManager& uiManager)
 	{
 		uiManager.Text("%.0f FPS, %d x %d", m_CurrentFPS, m_WindowWidth, m_WindowHeight);
+
+		// Times of a debug build say little about the finished program (Chapter 54)
+#ifdef VP_DEBUG_BUILD
+		const char* build = "Debug";
+#else
+		const char* build = "Release";
+#endif
+		uiManager.Text("%s build", build);
 		uiManager.Separator();

 		const auto* timer = m_SceneRenderer->GetTimer();
```

This line is above the table of GPU times, because you should know which build you look at before you compare numbers.

### Build both

```bash
# Windows
cmake -B build
cmake --build build --config Debug
cmake --build build --config Release
cd build\bin\Release
.\Sandbox.exe
cd ..\..\..

# Linux
cmake --build build
cmake -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release
cd build-release/bin
./Sandbox
cd ../..
```

Press **F1**. The overlay says **Release build**.

---

## Step 2: One Rule for Errors

Most of the engine follows our rule already. We change only the places that do not.

**Update `VizEngine/src/VizEngine/Renderer/Skybox.cpp`:**

```diff
 #include <glad/glad.h>
 #include <glm.hpp>

-#include <stdexcept>
-
 namespace VizEngine
 {
 	Skybox::Skybox(std::shared_ptr<Texture> cubemap)
 		: m_Cubemap(cubemap)
 	{
-		if (!m_Cubemap)
-		{
-			VP_CORE_ERROR("Skybox: Cubemap texture is null!");
-			throw std::runtime_error("Skybox: Cannot create skybox with null cubemap");
-		}
-
-		if (!m_Cubemap->IsCubemap())
-		{
-			VP_CORE_ERROR("Skybox: Texture is not a cubemap!");
-			throw std::runtime_error("Skybox: Cannot create skybox from non-cubemap texture");
-		}
+		// Mistakes of the caller, not problems with a file (Chapter 54)
+		VP_CORE_ASSERT(m_Cubemap, "The skybox needs a texture");
+		VP_CORE_ASSERT(m_Cubemap->IsCubemap(), "The texture of the skybox is not a cubemap");

 		// Load skybox shader
 		m_Shader = std::make_shared<Shader>("resources/shaders/skybox.shader");
```

A missing `.hdr` file never gets here. The Sandbox sees earlier that there is no cubemap, and does not create a `Skybox`. So a null pointer at this place is a mistake of the caller, and an assertion says it best: the debugger stops, and the call stack shows who it was.

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp`:**

```diff

 	void Framebuffer::AttachColorTexture(std::shared_ptr<Texture> texture, int slot)
 	{
-		if (slot < 0 || slot >= 8)
-		{
-			VP_CORE_ERROR("Framebuffer: Color attachment slot {} out of range [0-7]", slot);
-			return;
-		}
-
-		if (!texture)
-		{
-			VP_CORE_ERROR("Framebuffer: Cannot attach null texture to color slot {}", slot);
-			return;
-		}
+		// Mistakes of the caller (Chapter 54)
+		VP_CORE_ASSERT(slot >= 0 && slot < 8, "A framebuffer has the color slots 0 to 7");
+		VP_CORE_ASSERT(texture, "No color texture to attach");

 		// Verify texture dimensions match framebuffer
 		if (texture->GetWidth() != m_Width || texture->GetHeight() != m_Height)
...

 	void Framebuffer::AttachDepthTexture(std::shared_ptr<Texture> texture)
 	{
-		if (!texture)
-		{
-			VP_CORE_ERROR("Framebuffer: Cannot attach null depth texture");
-			return;
-		}
+		VP_CORE_ASSERT(texture, "No depth texture to attach");

 		// Verify texture dimensions match framebuffer
 		if (texture->GetWidth() != m_Width || texture->GetHeight() != m_Height)
...

 	void Framebuffer::AttachDepthStencilTexture(std::shared_ptr<Texture> texture)
 	{
-		if (!texture)
-		{
-			VP_CORE_ERROR("Framebuffer: Cannot attach null depth-stencil texture");
-			return;
-		}
+		VP_CORE_ASSERT(texture, "No depth-stencil texture to attach");

 		if (texture->GetWidth() != m_Width || texture->GetHeight() != m_Height)
 		{
...

 	void Framebuffer::SetDrawBuffers(int attachmentCount)
 	{
-		if (attachmentCount < 1 || attachmentCount > 8)
-		{
-			VP_CORE_ERROR("Framebuffer: Draw buffer count {} out of range [1-8]", attachmentCount);
-			return;
-		}
+		VP_CORE_ASSERT(attachmentCount >= 1 && attachmentCount <= 8, "A framebuffer draws into 1 to 8 textures");

 		GLenum attachments[8] = {
 			GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1,
```

The warning about different sizes stays a warning. OpenGL allows it, so it is unusual, but not wrong.

Three more places have the same problem:

**Update `VizEngine/src/VizEngine/OpenGL/Texture3D.cpp`:**

```diff
 {
     std::unique_ptr<Texture3D> Texture3D::CreateNeutralLUT(int size)
     {
-        // Early validation to prevent division by zero
-        if (size <= 0)
-        {
-            VP_CORE_ERROR("Texture3D::CreateNeutralLUT: Invalid size {} (must be > 0)", size);
-            return nullptr;
-        }
+        VP_CORE_ASSERT(size > 0, "A LUT needs at least one entry");

         std::vector<float> data(size * size * size * 3);
```

**Update `VizEngine/src/VizEngine/Renderer/Bloom.cpp`:**

```diff
             return hdrTexture;  // Return input unchanged
         }

-        // Validate input parameter
-        if (!hdrTexture)
-        {
-            VP_CORE_ERROR("Bloom::Process called with null hdrTexture");
-            return nullptr;
-        }
+        VP_CORE_ASSERT(hdrTexture, "Bloom needs a picture");

         // ====================================================================
         // Save and disable depth test (post-processing operates in 2D)
```

**Update `VizEngine/src/VizEngine/OpenGL/CubemapUtils.cpp`:**

```diff
 			return nullptr;
 		}

-		// Validate resolution bounds
-		if (resolution <= 0 || resolution > 8192)
-		{
-			VP_CORE_ERROR("Cubemap conversion: Invalid resolution {} (must be 1-8192)", resolution);
-			return nullptr;
-		}
+		VP_CORE_ASSERT(resolution > 0 && resolution <= 8192, "Resolution of the cubemap out of range");

 		VP_CORE_INFO("Converting equirectangular map to cubemap ({}x{} per face)...", resolution, resolution);
```

Look at the lines above the change in `CubemapUtils.cpp`. The check for a texture that failed to load stays as it is. The texture comes from a file, so this can happen in a program without mistakes.

> [!WARNING]
> Never put work into an assertion. `VP_CORE_ASSERT(LoadLevel(), "...")` loads the level in a debug build and does nothing at all in a release build.

### The result of the program

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // VizEngine/src/VizEngine/Engine.h
+// Chapter 54: Debug and Release Builds — result of Run(), debug context.

 #pragma once

...
 		 * Run the game loop with the given application.
 		 * @param app The application to run (ownership transferred via unique_ptr)
 		 * @param config Engine configuration settings
+		 * @return false if the engine could not start or an exception ended it (Chapter 54)
 		 */
-		void Run(std::unique_ptr<Application> app, const EngineConfig& config = {});
+		bool Run(std::unique_ptr<Application> app, const EngineConfig& config = {});

 		/**
 		 * Request the engine to quit at the end of the current frame.
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 	}

-	void Engine::Run(std::unique_ptr<Application> app, const EngineConfig& config)
+	bool Engine::Run(std::unique_ptr<Application> app, const EngineConfig& config)
 	{
 		if (!app)
 		{
 			VP_CORE_ERROR("Engine::Run called with null application!");
-			return;
+			return false;
 		}

...
 			m_App = nullptr;
 			Shutdown();  // Frees what Init() created before it failed
-			return;
+			return false;
 		}

 		m_Running = true;
+		bool success = true;

 		bool appCreated = false;
...
 		{
 			VP_CORE_ERROR("Exception in engine loop: {}", e.what());
+			success = false;
 		}
 		catch (...)
 		{
 			VP_CORE_ERROR("Unknown exception in engine loop");
+			success = false;
 		}

...
 			{
 				VP_CORE_ERROR("Exception in OnDestroy: {}", e.what());
+				success = false;
 			}
 			catch (...)
 			{
 				VP_CORE_ERROR("Unknown exception in OnDestroy");
+				success = false;
 			}
 		}
...

 		Shutdown();
+		return success;
 	}
```

**Update `VizEngine/src/VizEngine/EntryPoint.h`:**

```diff
 // VizEngine/src/VizEngine/EntryPoint.h
+// Chapter 54: Debug and Release Builds — exit code, log file.

 #pragma once

...

 	VizEngine::EngineConfig config;
 	auto app = VizEngine::CreateApplication(config);
-	VizEngine::Engine::Get().Run(std::move(app), config);
+	const bool success = VizEngine::Engine::Get().Run(std::move(app), config);
 	// No delete needed - unique_ptr ownership transferred to Engine

-	return 0;
+	return success ? 0 : 1;  // Scripts see a failure only here
 }
```

The number that `main()` returns is the only thing that another program sees of ours. 0 means success, everything else is a failure. A script that builds and starts the Sandbox can now notice that something is wrong. The tests at the end of this chapter work in the same way.

Build and run. Nothing looks different.

---

## Step 3: A Log File

**Update `VizEngine/src/VizEngine/Log.h`:**

```diff
 #pragma once

 #include <memory>
+#include <string>
 #include "Core.h"
 #include "spdlog/spdlog.h"

...
         };

         /// @brief Initialize the logging system. Call once at startup.
-        static void Init();
+        /// @param file Also write to this file (Chapter 54). Without a name there is only the console.
+        static void Init(const std::string& file = "");

         /// @brief Set log level for core (engine) logger.
         static void SetCoreLogLevel(LogLevel level);
```

**Update `VizEngine/src/VizEngine/Log.cpp`:**

```diff
 // VizEngine/src/VizEngine/Log.cpp

 #include "Log.h"
+#include "spdlog/sinks/rotating_file_sink.h"
 #include "spdlog/sinks/stdout_color_sinks.h"
+#include <vector>

 namespace VizEngine
 {
...
     std::shared_ptr<spdlog::logger> Log::s_CoreLogger;
     std::shared_ptr<spdlog::logger> Log::s_ClientLogger;

-    void Log::Init()
+    void Log::Init(const std::string& file)
     {
-        // Set global pattern: [timestamp] [logger] [level] message
+        // Both loggers write to the same sinks: the console, and a file if we have a name (Chapter 54)
+        std::vector<spdlog::sink_ptr> sinks;
+        sinks.push_back(std::make_shared<spdlog::sinks::stdout_color_sink_mt>());
+
+        // [timestamp] [logger] [level] message
         // %^...%$ applies color to the level
-        spdlog::set_pattern("%^[%T] [%n] [%l]%$ %v");
+        sinks[0]->set_pattern("%^[%T] [%n] [%l]%$ %v");
+
+        std::string fileError;
+        if (!file.empty())
+        {
+            try
+            {
+                // Every start begins a new file and keeps the two before it. So does a file of 5 MB
+                sinks.push_back(std::make_shared<spdlog::sinks::rotating_file_sink_mt>(file, 5 * 1024 * 1024, 2, true));
+                sinks[1]->set_pattern("[%Y-%m-%d %T.%e] [%n] [%l] %v");
+            }
+            catch (const spdlog::spdlog_ex& e)
+            {
+                fileError = e.what();
+            }
+        }

-        // Create core logger (for engine messages)
-        s_CoreLogger = spdlog::stdout_color_mt("VizPsyche");
-        s_CoreLogger->set_level(spdlog::level::trace);
+        // "VizPsyche" for engine messages, "Client" for application messages
+        s_CoreLogger = std::make_shared<spdlog::logger>("VizPsyche", sinks.begin(), sinks.end());
+        s_ClientLogger = std::make_shared<spdlog::logger>("Client", sinks.begin(), sinks.end());
+
+        for (const auto& logger : { s_CoreLogger, s_ClientLogger })
+        {
+#ifdef VP_DEBUG_BUILD
+            logger->set_level(spdlog::level::trace);
+#else
+            logger->set_level(spdlog::level::info);
+#endif
+            // The last lines before a crash are the ones we need, so none may wait in memory
+            logger->flush_on(spdlog::level::trace);
+        }

-        // Create client logger (for application messages)
-        s_ClientLogger = spdlog::stdout_color_mt("Client");
-        s_ClientLogger->set_level(spdlog::level::trace);
+        if (!fileError.empty())
+            VP_CORE_WARN("No log file: {}", fileError);
     }

     spdlog::level::level_enum Log::EnumToLogLevel(LogLevel level)
```

**Sinks.** In spdlog, a logger does not know where its messages go. It has a list of sinks, and each sink writes to one place. `stdout_color_mt()` from **Chapter 5** made a logger and a sink in one call. Now we make the sinks ourselves, so that both loggers can share them. If each logger opened the file for itself, they would write into each other's lines.

**Two patterns.** The console keeps its colors and its short time. The file has the date and milliseconds, because somebody may read it days later.

**The rotating file sink** starts a new file when the old one has 5 MB, or, because of the last argument `true`, at each start of the program. The old file becomes `VizPsyche.1.log`, and the one before it `VizPsyche.2.log`. So you can crash, start the program again, and still read what happened.

**No file** is not a reason to stop. If the folder does not allow writing, spdlog throws an exception. This is a problem from outside, so we follow our rule: log it and go on. The message has to wait until the loggers exist.

**`flush_on()`** is the most important line. Normally the lines wait in memory until there are enough of them. That is faster, but if the program crashes, they are lost. We tried it: without this line, the file was empty after a crash. With it, the file was complete up to the last message.

**The level** depends on the build. A release build leaves out `trace`, for example the line for every vertex buffer.

**Update `VizEngine/src/VizEngine/EntryPoint.h`:**

```diff

 int main()
 {
-	VizEngine::Log::Init();
+	VizEngine::Log::Init("VizPsyche.log");

 	VizEngine::EngineConfig config;
 	auto app = VizEngine::CreateApplication(config);
```

Build and run, and open `VizPsyche.log` in the folder of the program.

---

## Step 4: OpenGL Messages Only When We Want Them

Since **Chapter 6**, we ask the driver for a **debug context**. In such a context, the driver explains what is wrong with a call. We also asked it to be **synchronous**: it sends the message before the wrong call returns. A player has no use for either.

### Ask for it

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/GLFWManager.h
+// Chapter 54: Debug and Release Builds — debug context on request.

 #pragma once

...
     class VizEngine_API GLFWManager
     {
     public:
-        GLFWManager(unsigned int width, unsigned int height, const std::string& title);
+        GLFWManager(unsigned int width, unsigned int height, const std::string& title, bool debugContext = false);
         ~GLFWManager();

         void PollEvents();
...
         static void WindowCloseCallback(GLFWwindow* window);
         static void WindowFocusCallback(GLFWwindow* window, int focused);
         static void CharCallback(GLFWwindow* window, unsigned int codepoint);
-        void Init(unsigned int width, unsigned int height, const std::string& title);
+        void Init(unsigned int width, unsigned int height, const std::string& title, bool debugContext);
         void Shutdown();
     };
 }
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff
 namespace VizEngine
 {
-    GLFWManager::GLFWManager(unsigned int width, unsigned int height, const std::string& title)
+    GLFWManager::GLFWManager(unsigned int width, unsigned int height, const std::string& title, bool debugContext)
         : m_Window(nullptr)
     {
-        Init(width, height, title);
+        Init(width, height, title, debugContext);
     }

...
     }

-    void GLFWManager::Init(unsigned int width, unsigned int height, const std::string& title)
+    void GLFWManager::Init(unsigned int width, unsigned int height, const std::string& title, bool debugContext)
     {
         // Initialize GLFW
...
         glfwWindowHint(GLFW_OPENGL_FORWARD_COMPAT, GL_TRUE);
 #endif
-        glfwWindowHint(GLFW_OPENGL_DEBUG_CONTEXT, GLFW_TRUE);
+        glfwWindowHint(GLFW_OPENGL_DEBUG_CONTEXT, debugContext ? GLFW_TRUE : GLFW_FALSE);

         // Create window
```

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 		uint32_t Width = 800;
 		uint32_t Height = 800;
 		bool VSync = true;
+
+		// Let OpenGL report mistakes (Chapter 54). A release build can switch it on too
+#ifdef VP_DEBUG_BUILD
+		bool GraphicsDebug = true;
+#else
+		bool GraphicsDebug = false;
+#endif
+		// Stop inside the wrong OpenGL call. Use it with a debugger, without one the program ends
+		bool BreakOnGraphicsError = false;
 	};

 	/**
...
 		 */
 		float GetDeltaTime() const { return m_DeltaTime; }

+		/**
+		 * True if the driver has given us a debug context (Chapter 54).
+		 */
+		bool HasDebugContext() const { return m_HasDebugContext; }
+
 		/**
 		 * Handle an event from the window system.
 		 * Routes to the application's OnEvent handler.
...
 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
 		bool m_Running = false;
+		bool m_HasDebugContext = false;
 	};
 }
```

The build type only sets the default. An application can write `config.GraphicsDebug = true` in a release build. This helps with a mistake that you see only there.

### Better messages

**Update `VizEngine/src/VizEngine/OpenGL/ErrorHandling.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/ErrorHandling.h
+// Chapter 54: Debug and Release Builds — break on an error, names for OpenGL objects.

 #pragma once

...
 {
     namespace ErrorHandling
     {
-        VizEngine_API void HandleErrors();
+        /**
+         * Log the messages of OpenGL.
+         * @param breakOnError Stop inside the wrong call, for a debugger (Chapter 54)
+         */
+        VizEngine_API void HandleErrors(bool breakOnError = false);
     }
 }
```

**Update `VizEngine/src/VizEngine/OpenGL/ErrorHandling.cpp`:**

```diff
 #include "VizEngine/Log.h"
 #include <glad/glad.h>

+#include <string>
+#include <unordered_map>
+
 namespace VizEngine
 {
     namespace ErrorHandling
     {
+        static bool s_BreakOnError = false;
+
         static void APIENTRY GLDebugCallback(
             GLenum source, GLenum type, GLuint id, GLenum severity,
             GLsizei length, const GLchar* message, const void* userParam)
...
                 case GL_DEBUG_SOURCE_SHADER_COMPILER: sourceStr = "Shader"; break;
             }

-            switch (severity)
+            const char* typeStr = "Other";
+            switch (type)
+            {
+                case GL_DEBUG_TYPE_ERROR: typeStr = "Error"; break;
+                case GL_DEBUG_TYPE_DEPRECATED_BEHAVIOR: typeStr = "Deprecated"; break;
+                case GL_DEBUG_TYPE_UNDEFINED_BEHAVIOR: typeStr = "Undefined behavior"; break;
+                case GL_DEBUG_TYPE_PORTABILITY: typeStr = "Portability"; break;
+                case GL_DEBUG_TYPE_PERFORMANCE: typeStr = "Performance"; break;
+            }
+
+            // A wrong call in the game loop comes back in every frame and would fill the log file
+            constexpr int maxRepeats = 3;
+            static std::unordered_map<std::string, int> s_Counts;
+            const int count = ++s_Counts[message];
+
+            if (count <= maxRepeats) switch (severity)
             {
                 case GL_DEBUG_SEVERITY_HIGH:
-                    VP_CORE_ERROR("[GL {} {}] ({}): {}", sourceStr, type, id, message);
+                    VP_CORE_ERROR("[GL {} {}] ({}): {}", sourceStr, typeStr, id, message);
                     break;
                 case GL_DEBUG_SEVERITY_MEDIUM:
-                    VP_CORE_WARN("[GL {} {}] ({}): {}", sourceStr, type, id, message);
+                    VP_CORE_WARN("[GL {} {}] ({}): {}", sourceStr, typeStr, id, message);
                     break;
                 default:
-                    VP_CORE_TRACE("[GL {} {}] ({}): {}", sourceStr, type, id, message);
+                    VP_CORE_TRACE("[GL {} {}] ({}): {}", sourceStr, typeStr, id, message);
                     break;
             }
+            if (count == maxRepeats)
+                VP_CORE_WARN("[GL] The last message is not shown again");
+
+            // Only wrong calls. An error in a shader file is no reason to stop
+            if (s_BreakOnError && source == GL_DEBUG_SOURCE_API && type == GL_DEBUG_TYPE_ERROR)
+                VP_DEBUG_BREAK();
         }

-        void HandleErrors()
+        void HandleErrors(bool breakOnError)
         {
+            s_BreakOnError = breakOnError;
             glEnable(GL_DEBUG_OUTPUT);
             glEnable(GL_DEBUG_OUTPUT_SYNCHRONOUS);
             glDebugMessageCallback(GLDebugCallback, nullptr);
```

**The type** was a number until now, such as 33356. Now it is a word.

**Three times is enough.** A wrong call in a pass is wrong in every frame. At 60 frames per second, that is more than 200,000 lines in an hour, and they hide everything else in the log file. We count each text, and after the third time we say that we stop.

**The break** is for the case where the message does not help you. "Invalid enum" is true, but which of our thousand calls was it? With `BreakOnGraphicsError`, the program stops *inside* the wrong call, and the call stack shows the line. This works only because the messages are synchronous.

It is off by default, and it looks only at wrong calls. Drivers do not agree on everything, and a message that only one of them sends should not make the debug build unusable for its owner. A shader file with a mistake is also not a wrong call.

### First of all

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 			m_Window = std::make_unique<GLFWManager>(
 				config.Width,
 				config.Height,
-				config.Title.c_str()
+				config.Title.c_str(),
+				config.GraphicsDebug
 			);
 		}
 		catch (const std::exception& e)
...
 			return false;
 		}

+		// First of all the debug output, so that it sees every call after this one (Chapter 54)
+		if (config.GraphicsDebug)
+			ErrorHandling::HandleErrors(config.BreakOnGraphicsError);
+
+		// We only asked for a debug context. This is what we got
+		GLint contextFlags = 0;
+		glGetIntegerv(GL_CONTEXT_FLAGS, &contextFlags);
+		m_HasDebugContext = (contextFlags & GL_CONTEXT_FLAG_DEBUG_BIT) != 0;
+
+		// The first thing to look at in the log of another computer
+		VP_CORE_INFO("OpenGL {}", reinterpret_cast<const char*>(glGetString(GL_VERSION)));
+		VP_CORE_INFO("GPU: {}, debug context: {}", reinterpret_cast<const char*>(glGetString(GL_RENDERER)),
+			m_HasDebugContext ? "yes" : "no");
+
 		// VSync: wait for 1 screen refresh per swap, or 0 to swap immediately
 		glfwSwapInterval(config.VSync ? 1 : 0);

...
 		m_UIManager = std::make_unique<UIManager>(m_Window->GetWindow());
 		m_Renderer = std::make_unique<Renderer>();

-		// Enable OpenGL debug output
-		ErrorHandling::HandleErrors();
-
 		VP_CORE_INFO("Engine initialized successfully");
 		return true;
 	}
```

**The new place** repairs an old mistake. `HandleErrors()` was the last line of `Init()`, so nobody saw the errors of everything above it. It can run as soon as GLAD has loaded the functions of OpenGL, and now it does.

**We do not call it at all** without `GraphicsDebug`. The driver we tested sends its messages even if the context is not a debug context, as soon as there is a function to receive them.

**`GL_CONTEXT_FLAGS`** tells us what we got. A window hint is a wish, and the driver may ignore it.

**The version and the GPU** are now at the top of every log file. When somebody sends you one, this is the first thing you want to know.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #else
 		const char* build = "Release";
 #endif
-		uiManager.Text("%s build", build);
+		uiManager.Text("%s build, debug context: %s", build,
+			VizEngine::Engine::Get().HasDebugContext() ? "yes" : "no");
 		uiManager.Separator();

 		const auto* timer = m_SceneRenderer->GetTimer();
```

Build both folders and press **F1**. These pictures were taken without VSync, and we will look at the numbers at the end of the chapter:

| Debug | Release |
|---|---|
| ![The overlay says Debug build, debug context: yes](../images/54-stats-debug.png) | ![The overlay says Release build, debug context: no](../images/54-stats-release.png) |

---

## Step 5: Names

OpenGL has two functions for tools. `glPushDebugGroup()` opens a group with a name, and all calls belong to it until `glPopDebugGroup()`. `glObjectLabel()` gives a name to a texture, a program or a framebuffer. Neither changes the picture. A tool such as RenderDoc records them and shows them.

### Passes

We need only one place for all passes, because `GPUTimer` already knows where each one begins and ends:

**Update `VizEngine/src/VizEngine/OpenGL/GPUTimer.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/GPUTimer.h
 // Chapter 50: Render Path Comparison — measures how long the GPU needs for each pass.
+// Chapter 54: Debug and Release Builds — the passes are also groups in tools such as RenderDoc.

 #pragma once
```

**Update `VizEngine/src/VizEngine/OpenGL/GPUTimer.cpp`:**

```diff

 	void GPUTimer::Begin(const char* name)
 	{
+		// The same name as a group around the calls of the pass (Chapter 54)
+		glPushDebugGroup(GL_DEBUG_SOURCE_APPLICATION, 0, -1, name);
 		m_CurrentFrame.push_back({ name, WriteTimestamp(), 0 });
 	}

 	void GPUTimer::End()
 	{
 		m_CurrentFrame.back().EndQuery = WriteTimestamp();
+		glPopDebugGroup();
 	}

 	unsigned int GPUTimer::WriteTimestamp()
```

The two pairs are nested: the group opens first and closes last. The `-1` says that the name ends with a zero, as strings in C do.

### Objects

**Update `VizEngine/src/VizEngine/OpenGL/ErrorHandling.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include <string>

 namespace VizEngine
 {
...
          * @param breakOnError Stop inside the wrong call, for a debugger (Chapter 54)
          */
         VizEngine_API void HandleErrors(bool breakOnError = false);
+
+        /**
+         * Give an OpenGL object a name that tools such as RenderDoc show (Chapter 54).
+         * @param type Kind of object, for example GL_TEXTURE or GL_PROGRAM
+         */
+        VizEngine_API void SetLabel(unsigned int type, unsigned int id, const std::string& name);
     }
 }
```

**Update `VizEngine/src/VizEngine/OpenGL/ErrorHandling.cpp`:**

```diff
 #include "VizEngine/Log.h"
 #include <glad/glad.h>

+#include <algorithm>
 #include <string>
 #include <unordered_map>

...
             glDebugMessageControl(GL_DONT_CARE, GL_DONT_CARE, GL_DEBUG_SEVERITY_NOTIFICATION, 0, nullptr, GL_FALSE);
             VP_CORE_TRACE("OpenGL debug output enabled");
         }
+
+        void SetLabel(unsigned int type, unsigned int id, const std::string& name)
+        {
+            if (id == 0) return;  // For example a texture whose file is missing
+
+            // A name that is too long is an error. The end of a path says more than its start
+            GLint maxLength = 0;
+            glGetIntegerv(GL_MAX_LABEL_LENGTH, &maxLength);
+            const size_t length = std::min(name.size(), static_cast<size_t>(maxLength - 1));
+            glObjectLabel(type, id, -1, name.c_str() + name.size() - length);
+        }
     }
 }
```

**The ID 0** is not an object. A texture whose file is missing has it, and that is not a reason for a second error.

**The length** has a limit that depends on the driver, and a name that is too long is an error. So we cut it. We keep the end, because the end of `assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png` tells you more than the start.

Now everything that comes from a file can name itself. The name is the path:

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Shader.cpp

 #include "Shader.h"
+#include "ErrorHandling.h"
 #include "VizEngine/Log.h"
 #include <stdexcept>
 #include <gtc/type_ptr.hpp>
...
             throw std::runtime_error("Failed to compile shader: " + shaderFile);
         }

+        ErrorHandling::SetLabel(GL_PROGRAM, m_program, shaderFile);
         VP_CORE_INFO("Shader created: {} (ID={})", shaderFile, m_program);
     }
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Texture.h
+// Chapter 54: Debug and Release Builds — SetName added.

 #pragma once

...
         void Bind(unsigned int slot = 0) const;
         void Unbind() const;

+        /**
+         * The name that tools such as RenderDoc show (Chapter 54). A file gives its path as the name.
+         */
+        void SetName(const std::string& name);
+
         /**
          * Set texture filtering modes.
          * @param minFilter Minification filter (GL_LINEAR, GL_LINEAR_MIPMAP_LINEAR, etc.)
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Texture.cpp

 #include "Texture.h"
+#include "ErrorHandling.h"
 #include "VizEngine/Log.h"
 #include "stb_image.h"

...

         // The GPU has its own copy now
         stbi_image_free(pixels);
+
+        SetName(path);
     }

     Texture::Texture(const unsigned char* data, int width, int height, int channels)
...
         // An empty 16-bit float texture, linear filtering, clamped at the edges (Chapter 27)
         auto texture = std::make_shared<Texture>(width, height, GL_RGB16F, GL_RGB, GL_FLOAT);
         texture->m_FilePath = filepath;
+        texture->SetName(filepath);
         texture->m_BPP = channels;
         texture->m_IsHDR = true;

...
         return *this;
     }

+    void Texture::SetName(const std::string& name)
+    {
+        ErrorHandling::SetLabel(GL_TEXTURE, m_texture, name);
+    }
+
     void Texture::Bind(unsigned int slot) const
     {
         glActiveTexture(GL_TEXTURE0 + slot);
```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
     private:
         ModelLoader(Model* model, const std::string& filepath)
             : m_Model(model)
+            , m_FilePath(filepath)
             , m_Directory(GetDirectory(filepath))
         {}

...
                                              int textureIndex);

         Model*      m_Model;
+        std::string m_FilePath;  // Names the textures inside a .glb file (Chapter 54)
         std::string m_Directory;

         // Multiple materials can reference the same texture — load each once.
...
         }

         if (tex)
+        {
+            tex->SetName(image.uri.empty() ? m_FilePath + ", texture " + std::to_string(textureIndex) : image.uri);
             m_TextureCache[textureIndex] = tex;
+        }

         return tex;
     }
```

A `.glb` file contains its textures, so they have no path of their own. They get the path of the model and their number.

**Update `VizEngine/src/VizEngine/OpenGL/Texture3D.cpp`:**

```diff
 #include "Texture3D.h"
+#include "ErrorHandling.h"
 #include "VizEngine/Log.h"
 #include <vector>

...

         glBindTexture(GL_TEXTURE_3D, 0);

+        ErrorHandling::SetLabel(GL_TEXTURE, lut->m_Texture, "Neutral LUT");
         VP_CORE_INFO("Texture3D LUT created: {}x{}x{}, ID={}", size, size, size, lut->m_Texture);

         return lut;
...
         glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE);

         glBindTexture(GL_TEXTURE_3D, 0);
+        ErrorHandling::SetLabel(GL_TEXTURE, m_Texture, "LUT");
     }

     Texture3D::~Texture3D()
```

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/Framebuffer.h
+// Chapter 54: Debug and Release Builds — SetName added.

 #pragma once

 #include <memory>
+#include <string>
 #include "VizEngine/Core.h"

 namespace VizEngine
...
 		Framebuffer(Framebuffer&& other) noexcept;
 		Framebuffer& operator=(Framebuffer&& other) noexcept;

+		/**
+		 * The name that tools such as RenderDoc show (Chapter 54).
+		 */
+		void SetName(const std::string& name);
+
 		/**
 		 * Bind this framebuffer for rendering.
 		 * Subsequent draw calls will render to this framebuffer's attachments.
```

**Update `VizEngine/src/VizEngine/OpenGL/Framebuffer.cpp`:**

```diff

 #include "Framebuffer.h"
 #include "Texture.h"
+#include "ErrorHandling.h"
 #include "VizEngine/Log.h"

 #include <glad/glad.h>
...
 	Framebuffer::Framebuffer(int width, int height)
 		: m_Width(width), m_Height(height)
 	{
-		// Generate framebuffer object
-		glGenFramebuffers(1, &m_fbo);
+		// Generate framebuffer object. Unlike glGenFramebuffers(), it exists before the first Bind(),
+		// so it can get a name at once (Chapter 54)
+		glCreateFramebuffers(1, &m_fbo);
 		VP_CORE_INFO("Framebuffer created: ID={}, Size={}x{}", m_fbo, m_Width, m_Height);
 	}

...
 		return *this;
 	}

+	void Framebuffer::SetName(const std::string& name)
+	{
+		ErrorHandling::SetLabel(GL_FRAMEBUFFER, m_fbo, name);
+	}
+
 	void Framebuffer::Bind() const
 	{
 		glBindFramebuffer(GL_FRAMEBUFFER, m_fbo);
```

**`glCreateFramebuffers()`** replaces `glGenFramebuffers()`, which only reserves a number. The object itself is created by the first `glBindFramebuffer()`. A name for something that does not exist yet is an error. The new function, which OpenGL has since version 4.5, creates the object at once.

### Render targets

A render target does not come from a file, so the code that creates it must choose the name. The names go where the textures are created, not into the constructor of the pass: after a change of the window size, these are new textures, and they have no names again.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		m_HDRFramebuffer = std::make_shared<Framebuffer>(width, height);
 		m_HDRFramebuffer->AttachColorTexture(m_HDRColorTexture, 0);
 		m_HDRFramebuffer->AttachDepthStencilTexture(m_HDRDepthTexture);
+		m_HDRColorTexture->SetName("HDR color");
+		m_HDRDepthTexture->SetName("HDR depth");
+		m_HDRFramebuffer->SetName("HDR");

 		if (!m_HDRFramebuffer->IsComplete())
 		{
```

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 		// Create depth-only framebuffer
 		m_ShadowMapFramebuffer = std::make_shared<Framebuffer>(resolution, resolution);
 		m_ShadowMapFramebuffer->AttachDepthTexture(m_ShadowMapDepth);
+		m_ShadowMapDepth->SetName("Shadow map");
+		m_ShadowMapFramebuffer->SetName("Shadow");

 		if (!m_ShadowMapFramebuffer->IsComplete())
 		{
```

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 		m_Framebuffer = std::make_shared<Framebuffer>(width, height);
 		m_Framebuffer->AttachColorTexture(m_NormalTexture, 0);
 		m_Framebuffer->AttachDepthStencilTexture(m_DepthTexture);
+		m_NormalTexture->SetName("Prepass normals");
+		m_Framebuffer->SetName("Prepass");

 		const bool complete = m_Framebuffer->IsComplete();
 		m_Framebuffer->Unbind();
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff

 		m_LightingFramebuffer = std::make_unique<Framebuffer>(width, height);
 		m_LightingFramebuffer->AttachColorTexture(m_TargetColor, 0);
+		m_AlbedoTexture->SetName("G-buffer albedo");
+		m_NormalTexture->SetName("G-buffer normals");
+		m_MaterialTexture->SetName("G-buffer material");
+		m_EmissiveTexture->SetName("G-buffer emissive");
+		m_GBuffer->SetName("G-buffer");
+		m_LightingFramebuffer->SetName("Deferred lighting");

 		if (!m_GBuffer->IsComplete() || !m_LightingFramebuffer->IsComplete())
 		{
```

**Update `VizEngine/src/VizEngine/Renderer/SSAOEffect.cpp`:**

```diff
 		m_RawFramebuffer->AttachColorTexture(m_RawTexture, 0);
 		m_BlurFramebuffer = std::make_shared<Framebuffer>(width, height);
 		m_BlurFramebuffer->AttachColorTexture(m_BlurTexture, 0);
+		m_RawTexture->SetName("SSAO raw");
+		m_RawFramebuffer->SetName("SSAO raw");
+		m_BlurTexture->SetName("SSAO blurred");
+		m_BlurFramebuffer->SetName("SSAO blurred");

 		const bool complete = m_RawFramebuffer->IsComplete() && m_BlurFramebuffer->IsComplete();
 		m_BlurFramebuffer->Unbind();
```

**Update `VizEngine/src/VizEngine/Renderer/SSREffect.cpp`:**

```diff
 		m_LastColor = std::make_shared<Texture>(width, height, GL_RGB16F, GL_RGB, GL_FLOAT);
 		m_HasLastFrame = false;

+		m_Texture->SetName("SSR");
+		m_Framebuffer->SetName("SSR");
+		m_LastColor->SetName("SSR last frame");
+
 		const bool complete = m_Framebuffer->IsComplete();
 		m_Framebuffer->Unbind();
```

**Update `VizEngine/src/VizEngine/Renderer/Bloom.cpp`:**

```diff

         m_BlurFB2 = std::make_shared<Framebuffer>(width, height);
         m_BlurFB2->AttachColorTexture(m_BlurTexture2, 0);
+        m_ExtractTexture->SetName("Bloom extract");
+        m_ExtractFB->SetName("Bloom extract");
+        m_BlurTexture1->SetName("Bloom blur 1");
+        m_BlurFB1->SetName("Bloom blur 1");
+        m_BlurTexture2->SetName("Bloom blur 2");
+        m_BlurFB2->SetName("Bloom blur 2");

         // Verify framebuffers are complete
         if (!m_ExtractFB->IsComplete() || !m_BlurFB1->IsComplete() || !m_BlurFB2->IsComplete())
```

**Update `VizEngine/src/VizEngine/OpenGL/CubemapUtils.cpp`:**

```diff
 			return nullptr;
 		}

+		cubemap->SetName("Environment cubemap");
+
 		// Create framebuffer for rendering to cubemap faces
 		auto framebuffer = std::make_shared<Framebuffer>(resolution, resolution);

...

 		// Create empty irradiance cubemap
 		auto irradianceMap = std::make_shared<Texture>(resolution, true);
+		irradianceMap->SetName("Irradiance map");

 		// Create framebuffer
 		auto framebuffer = std::make_shared<Framebuffer>(resolution, resolution);
...

 		// Create empty cubemap with mipmaps
 		auto prefilteredMap = std::make_shared<Texture>(resolution, true);
+		prefilteredMap->SetName("Prefiltered map");

 		// Enable mipmaps and allocate mip storage
 		glBindTexture(GL_TEXTURE_CUBE_MAP, prefilteredMap->GetID());
...
 			resolution, resolution,
 			GL_RG16F, GL_RG, GL_FLOAT
 		);
+		brdfLUT->SetName("BRDF LUT");

 		// Load BRDF integration shader
 		auto shader = LoadShader("resources/shaders/brdf_integration.shader");
```

Build, and record a frame in RenderDoc again:

![RenderDoc with the same frame. The list has twelve groups with the names of the passes, such as Shadow, Prepass and Light culling. SSAO is open, and its first call draws into the texture SSAO raw](../images/54-events-after.png)

This is the frame from the start of the chapter, with the same call selected. **SSR** is there twice: the first group follows the rays, the second one keeps the picture for the next frame (**Chapter 49**). If you compare two render paths, **Shadow** contains a second group **Shadow**, because two timers measure this pass.

The inputs of a pass are easier to read, too. Choose **Deferred** in the panel before you record, select the call in **Lighting**, and open **Inputs**:

![The Inputs of the deferred lighting pass in RenderDoc: u_BRDF_LUT = BRDF LUT, u_DepthTexture = HDR depth, u_GAlbedo = G-buffer albedo](../images/54-resources.png)

On the left of each `=` is the name in the shader, and on the right our name of the texture. If you bind the wrong texture, you see it here at once.

We set the names in release builds too. They cost nothing that we could measure, and RenderDoc is at least as useful there.

---

## Step 6: The First Tests

In **Chapter 53**, `FromMatrix()` got a special case for objects that point straight up or down. It is a few lines that you will not look at again. In half a year somebody finds a simpler version that works for the vase, and does not think of this case. Who will notice?

A **test** is a small piece of code that calls the engine and compares the result with one that we know. It does this every time, and it does not forget the special cases.

We begin with what is easy to test and hard to see: `Transform` and the tree of `Scene`. Both are only numbers. They need no window and no GPU, so the tests run in a few milliseconds.

### The library

```bash
git submodule add https://github.com/doctest/doctest.git VizEngine/vendor/doctest
git -C VizEngine/vendor/doctest checkout v2.5.3
git add VizEngine/vendor/doctest
```

doctest is a single header. You could compare values with `if` and count the failures yourself. But a library also shows you *both values* when they differ, and it finds all tests without a list.

**Create `Tests/CMakeLists.txt`:**

```cmake
project(VizEngineTests)

# =============================================================================
# Test Program (Chapter 54)
# =============================================================================
add_executable(VizEngineTests
    src/main.cpp
    src/TransformTests.cpp
    src/SceneTests.cpp
)

target_link_libraries(VizEngineTests PRIVATE VizEngine)

# doctest is a single header. We do not need its own CMake file
target_include_directories(VizEngineTests PRIVATE ${CMAKE_SOURCE_DIR}/VizEngine/vendor/doctest/doctest)
target_compile_definitions(VizEngineTests PRIVATE DOCTEST_CONFIG_USE_STD_HEADERS)  # Or CHECK(pointer) fails in Visual Studio

if(MSVC)
    target_compile_options(VizEngineTests PRIVATE /W4 /utf-8 /Zc:preprocessor)
else()
    target_compile_options(VizEngineTests PRIVATE -Wall -Wextra -Wpedantic)
endif()

# ctest runs the program. Its exit code says if all tests passed
add_test(NAME VizEngineTests COMMAND VizEngineTests)
```

The tests are a program that uses the engine, exactly like the Sandbox. `add_test()` tells CMake how to start it. **CTest** is a program that comes with CMake. It starts all tests, and looks only at the exit code: 0 is passed, everything else is failed. This is the same rule as in Step 2.

`DOCTEST_CONFIG_USE_STD_HEADERS` lets doctest include the headers of the standard library. Without it, doctest only announces their classes, to compile faster. With the library of Microsoft, this is not enough to print a `shared_ptr` when a check with one fails.

**Update `CMakeLists.txt`:**

```diff
 add_subdirectory(VizEngine)
 add_subdirectory(Sandbox)

+# Has to be in this file, or ctest does not find the tests from the build folder
+enable_testing()
+add_subdirectory(Tests)
+
 # IDE Configuration
 set_property(DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} PROPERTY VS_STARTUP_PROJECT Sandbox)
 set_property(GLOBAL PROPERTY USE_FOLDERS ON)
```

**Create `Tests/src/main.cpp`:**

```cpp
// Tests/src/main.cpp
// Chapter 54: Debug and Release Builds — runs all tests. None of them needs a window.

#define DOCTEST_CONFIG_IMPLEMENT
#include <doctest.h>

#include <VizEngine/Log.h>

int main(int argc, char** argv)
{
	VizEngine::Log::Init();  // The engine logs, so it needs its loggers. No name, so no file

	doctest::Context context(argc, argv);
	return context.run();
}
```

doctest can write its own `main()`. We need ours, because `Scene` logs, and without `Log::Init()` there is no logger. This is the reason why the name of the log file is optional: the tests should not leave files behind.

### Tests for Transform

**Create `Tests/src/TransformTests.cpp`:**

```cpp
// Tests/src/TransformTests.cpp
// Chapter 54: Debug and Release Builds — a Transform must survive the way through a matrix.

#include <doctest.h>

#include <VizEngine/Core/Transform.h>

using VizEngine::Transform;

// Compares matrices, because different angles can describe the same rotation
static float LargestDifference(const glm::mat4& a, const glm::mat4& b)
{
	float largest = 0.0f;
	for (int column = 0; column < 4; column++)
		for (int row = 0; row < 4; row++)
			largest = glm::max(largest, glm::abs(a[column][row] - b[column][row]));
	return largest;
}

static float RoundTripError(const glm::mat4& matrix)
{
	return LargestDifference(matrix, Transform::FromMatrix(matrix).GetModelMatrix());
}

TEST_CASE("GetModelMatrix scales first, then rotates, then moves")
{
	Transform transform(glm::vec3(10.0f, 0.0f, 0.0f));
	transform.SetRotationDegrees(glm::vec3(0.0f, 90.0f, 0.0f));
	transform.Scale = glm::vec3(2.0f);

	// (0, 0, 1) becomes (0, 0, 2), then (2, 0, 0), then (12, 0, 0)
	const glm::vec3 point = transform.GetModelMatrix() * glm::vec4(0.0f, 0.0f, 1.0f, 1.0f);
	CHECK(point.x == doctest::Approx(12.0f));
	CHECK(point.y == doctest::Approx(0.0f));
	CHECK(point.z == doctest::Approx(0.0f));
}

TEST_CASE("FromMatrix is the opposite of GetModelMatrix")
{
	Transform transform(glm::vec3(1.0f, -2.0f, 3.0f));
	transform.SetRotationDegrees(glm::vec3(20.0f, 130.0f, -70.0f));

	SUBCASE("unevenly scaled") { transform.Scale = glm::vec3(2.0f, 0.5f, 3.0f); }
	SUBCASE("mirrored") { transform.Scale = glm::vec3(-1.0f, 1.0f, 1.0f); }

	CHECK(RoundTripError(transform.GetModelMatrix()) < 0.001f);
}

TEST_CASE("FromMatrix can read an object that points straight down")
{
	// Parent and child are both tilted by 45 degrees. Yaw and roll now turn around the same axis
	Transform parent, child;
	parent.SetRotationDegrees(glm::vec3(45.0f, 30.0f, 0.0f));
	child.SetRotationDegrees(glm::vec3(45.0f, 0.0f, 0.0f));

	CHECK(RoundTripError(parent.GetModelMatrix() * child.GetModelMatrix()) < 0.001f);
}
```

**`TEST_CASE`** is a function with a sentence as its name. Write what must be true, not which function you call. When it fails, this sentence is the first thing you read.

**`CHECK`** compares. If it fails, the test goes on. **`Approx`** is needed for `float`: a rotation by 90 degrees gives 11.9999 or 12.0001, and `==` would call that wrong.

**We compare matrices, not angles.** Two different sets of angles can describe the same rotation, so a test on angles would fail for a correct result.

**`SUBCASE`** runs the whole test once for each case, from the beginning.

**The last test** has a story. Its first version used one object with a pitch of 90 degrees. It passed, and it still passed after we deleted the special case from `FromMatrix()`, because the normal way happens to work for such simple numbers. So it tested nothing. Two tilts of 45 degrees do the same thing with numbers that are not so clean, and now the test fails without the special case.

> [!TIP]
> A test that you have never seen fail proves nothing. Break the rule on purpose, look at the message, and repair it.

### Tests for Scene

**Create `Tests/src/SceneTests.cpp`:**

```cpp
// Tests/src/SceneTests.cpp
// Chapter 54: Debug and Release Builds — the rules for parents and children (Chapter 53).

#include <doctest.h>

#include <VizEngine/Core/Scene.h>

using namespace VizEngine;

// Every test gets a new scene: a parent at x = 5 and an object at x = 7
struct SceneFixture
{
	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();
	entt::entity Parent = CreateAt("Parent", 5.0f);
	entt::entity Child = CreateAt("Child", 7.0f);

	entt::entity CreateAt(const char* name, float x)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity, glm::vec3(x, 0.0f, 0.0f));
		return entity;
	}

	float WorldX(entt::entity entity)
	{
		TestScene.UpdateWorldTransforms();
		return Registry.get<WorldTransform>(entity).Matrix[3].x;
	}
};

TEST_CASE_FIXTURE(SceneFixture, "An attached object stays where it is")
{
	REQUIRE(TestScene.SetParent(Child, Parent));

	CHECK(WorldX(Child) == doctest::Approx(7.0f));
	CHECK(Registry.get<Transform>(Child).Position.x == doctest::Approx(2.0f));
}

TEST_CASE_FIXTURE(SceneFixture, "A child follows its parent")
{
	REQUIRE(TestScene.SetParent(Child, Parent));
	auto& parent = Registry.get<Transform>(Parent);
	parent.Position.x = 100.0f;
	parent.SetRotationDegrees(glm::vec3(0.0f, 180.0f, 0.0f));

	// The child is 2 to the right of its parent. After half a turn it is 2 to the left
	CHECK(WorldX(Child) == doctest::Approx(98.0f));
}

TEST_CASE_FIXTURE(SceneFixture, "An entity cannot be below itself or its own child")
{
	REQUIRE(TestScene.SetParent(Child, Parent));

	CHECK_FALSE(TestScene.SetParent(Parent, Child));
	CHECK_FALSE(TestScene.SetParent(Parent, Parent));
	CHECK(TestScene.GetParent(Child) == Parent);
}

TEST_CASE_FIXTURE(SceneFixture, "Removing a parent removes everything below it")
{
	const entt::entity other = CreateAt("Other", 0.0f);
	REQUIRE(TestScene.SetParent(Child, Parent));

	TestScene.Remove(Parent);

	CHECK_FALSE(Registry.valid(Parent));
	CHECK_FALSE(Registry.valid(Child));
	CHECK(Registry.valid(other));
}

TEST_CASE_FIXTURE(SceneFixture, "Destroying a child past the scene does not break the list of its parent")
{
	const entt::entity second = CreateAt("Second", 0.0f);
	REQUIRE(TestScene.SetParent(Child, Parent));
	REQUIRE(TestScene.SetParent(second, Parent));

	Registry.destroy(Child);

	CHECK(TestScene.GetChildren(Parent) == std::vector<entt::entity>{ second });
}

TEST_CASE_FIXTURE(SceneFixture, "Everything below a disabled entity is inactive")
{
	REQUIRE(TestScene.SetParent(Child, Parent));
	TestScene.SetEnabled(Parent, false);
	TestScene.UpdateWorldTransforms();

	CHECK(Registry.all_of<Inactive>(Child));
	CHECK(TestScene.IsEnabled(Child));  // Its own switch did not change
}
```

**The fixture** is a struct with everything that the tests need. `TEST_CASE_FIXTURE` makes a new one for each test, so no test sees what another one did.

**`REQUIRE`** is a `CHECK` that ends the test if it fails. We use it for conditions without which the rest makes no sense.

**"A child follows its parent"** turns the parent, although moving it would be simpler. With moves alone, the order of a matrix multiplication does not matter, and the test would accept `child * parent` as well.

### Run them

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

![Terminal: ctest reports that VizEngineTests passed, and 100% tests passed](../images/54-tests-pass.png)

Now break something. In `Scene::UpdateWorldTransforms()`, swap the two sides of the multiplication, so that the line ends with `world.Matrix * m_Registry.get<WorldTransform>(parent).Matrix;`. Build and run the tests again:

![Terminal: the test A child follows its parent has failed, with the line CHECK( 102 == Approx( 98 ) )](../images/54-tests-fail.png)

The name of the test says which rule is broken, and the values show how: 102 instead of 98. Undo the change.

You can also start `VizEngineTests` itself, from the folder of the Sandbox. With `-tc="FromMatrix*"` it runs only the tests whose name begins like this. This is the way to go through one test in the debugger.

---

## Build and Run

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

### Check it

1. **Look at the picture.** It is the same as in **Chapter 53**, in both builds and with all three render paths.
2. **Start the program three times and look into its folder.** There are `VizPsyche.log`, `VizPsyche.1.log` and `VizPsyche.2.log`. The newest one begins with the version of OpenGL and the name of your GPU.
3. **Make a wrong call.** Add a line to `SceneRenderer::Render()` for a moment, before `m_LightManager->Collect(scene);`:

   ```cpp
   glEnable(GL_TRIANGLES);
   ```

   The debug build writes `[GL API Error] (1280): GL_INVALID_ENUM` three times, and then `[GL] The last message is not shown again`. A release build says nothing.
4. **Stop at the wrong call.** Leave the line in, and add `config.BreakOnGraphicsError = true;` to `CreateApplication()` in the Sandbox. Start the program in the debugger: with F5 in Visual Studio, or with `gdb ./Sandbox` and `run` on Linux.

   ![Terminal with gdb: the program received the signal SIGILL in GLDebugCallback. The call stack below it shows SceneRenderer::Render in SceneRenderer.cpp](../images/54-break.png)

   The first line of the call stack is our callback. Below it are functions of the driver, which have no names. Then comes the line that you added. With `bt` you see this list in gdb. Visual Studio has a window for it, **Call Stack**. Remove both lines again.
5. **Make the start fail.** Rename the folder `resources` next to the program and start it. The log has the reason. In the same terminal, `echo $?` (Linux) or `echo $LASTEXITCODE` (PowerShell) prints 1. Give the folder its old name again.

---

## What Does It Cost?

We measured the start view of the Sandbox without VSync on a Ryzen 9 7950X3D with a GeForce RTX 5080 on Linux:

| | Debug | Release |
|---|---|---|
| `OnUpdate()` of the Sandbox | 0.060 ms | 0.002 ms |
| Frame at 480x360 | 0.53 ms | 0.24 ms |
| Frame at 960x720 | 0.53 ms | 0.42 ms |
| Frame at 1280x720 | 0.53 ms | 0.49 ms |
| Frame at 1920x1080 | 0.97 ms | 0.97 ms |

The code of our systems is almost 30 times faster with optimization. But look at the frames. The CPU and the GPU work at the same time, and the slower one decides.

In the debug build, the CPU needs 0.53 ms, whatever the size of the window is. Only at 1920x1080 does the GPU need longer. The release build follows the size of the window everywhere, so it always waits for the GPU. This has two consequences:

- **The table of GPU times is good in both builds.** The GPU does not know which build it works for.
- **Never judge the frame rate or CPU times in a debug build.** You could spend a day on code that is not slow at all.

And the debug context? We measured a release build with it and without it, also in the smallest window, and found no difference. The groups from Step 5 cost nothing that we could measure either. We still switch the debug context off, because its cost is up to the driver, and because nobody would read the messages.

---

## Limits of the Method

- **An assertion does not protect a release build.** `Framebuffer` with a null texture logged an error before. Now a release build crashes there. This is the price of the rule, and the reason to use the debug build every day.
- **`Texture` does not follow the rule.** If its file is missing, the constructor logs and leaves an object with the ID 0. It should throw, but then each caller needs an answer to it.
- **The log file is in the working directory**, the same as `resources`. If you start the program from another folder, the file is there.
- **Two programs share one log file.** If you start the Sandbox twice at the same time, do not trust the log.
- **A break ends the program if there is no debugger.** With GCC and Clang, it also cannot go on after the break.
- **The tests see no pictures.** A shader with a mistake passes all of them.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A release build crashes where the debug build stops with "Check failed" | The assertion is not there in a release build | Repair the caller. The message of the debug build names the condition |
| Something happens only in debug builds | Work inside of `VP_CORE_ASSERT()` | Do the work first, and check its result |
| A file behaves like a release build in a debug build | It uses `VP_DEBUG_BUILD` without `Core.h` | Include `VizEngine/Core.h` |
| `No tests were found!!!` | `enable_testing()` is missing in the main `CMakeLists.txt`, or it is only in `Tests/` | Put it before `add_subdirectory(Tests)` |
| `Test not available without configuration` | Visual Studio has several builds in one folder | Add `-C Debug` to `ctest` |
| The tests crash at once | A logger is used before `Log::Init()` | Call it first in `main()` |
| `GL_INVALID_VALUE` from `glObjectLabel` | The object does not exist yet, only its number | Create it with a `glCreate` function, or bind it once before |
| Names are gone after a change of the window size | They were set in the constructor of the pass | Set them where the textures are created |
| The program ends with "Illegal instruction" (Linux) | An assertion or `BreakOnGraphicsError`, without a debugger | Read the last line of the log, then start it in the debugger |

---

## Milestone

**Chapter 54 Complete — Debug and Release Builds**

At this point, your engine has:

**Two builds with different jobs**: one finds mistakes, the other one is for everybody else.

**A rule for errors**: assert what must not happen, log what can happen, throw if there is no object.

**A log file** that is complete after a crash and begins with the driver and the GPU.

**Names in RenderDoc** for passes, shaders, textures and render targets.

**Nine tests** that check `Transform` and the tree of the scene in a few milliseconds.

---

## Exercises

1. **A test for a limit.** Chapter 53 says that a turned object changes its shape if you detach it from a parent that is larger in one direction. Write a test that proves it, and a second one that shows that nothing changes with an even scale. *Check:* break `FromMatrix()` on purpose. At least one of your tests must fail.
2. **The log in the program.** spdlog can write to several places at once. Add a sink that keeps the last 1000 lines in memory, and show them in a panel, with warnings in yellow and errors in red. *Check:* start the program without one of its models, and find the error in the panel.

---

## What's Next

The program still has to be started from its own folder, or it finds neither its shaders nor its textures. All settings are gone when you close the window.

**Chapter 55: Projects and Paths** solves the first problem, and finds a place for the settings of the chapter after it.

> **Next:** [Chapter 55: Projects and Paths](55_ProjectsAndPaths.md)

> **Previous:** [Chapter 53: Systems Architecture](53_SystemsArchitecture.md)

> **Index:** [Table of Contents](INDEX.md)
