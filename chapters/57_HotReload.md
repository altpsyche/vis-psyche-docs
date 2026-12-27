\newpage

# Chapter 57: Hot Reload

Shaders, images and materials are files, and we read each one once, at the start. In this chapter, the engine notices when you save one of these files, and shows the new version in the running program. If the new version has an error, the old one stays.

---

## Introduction

Let us put some fog into the scene. Fog is easy to write, but hard to get right: how thick, and in which color? You only know when you see it. Open `VizEngine/src/resources/shaders/defaultlit.shader` and add these lines after the call of `ComputeLighting()`:

```glsl
    float fog = 1.0 - exp(-0.03 * distance(u_ViewPos, v_WorldPos));
    color = mix(color, vec3(0.6, 0.65, 0.8), fog);
```

Start the Sandbox. The fog is a little too thin? Close the window, change 0.03 to 0.04, start again, wait for the environment map, fly the camera back to where it was, and try to remember how it looked before. Ten such rounds take minutes, and you compare with your memory instead of the screen.

**This chapter's solution**: the engine looks at the times of its files, four times per second. If one of them has changed, it loads the file again **completely**, and only if that works it **replaces the contents** of the object. Everybody who has a pointer to the shader or the texture keeps it, and finds something new behind it.

Delete the two lines again. We need them in Step 2.

---

## What We're Building

| Class / File | Description |
|---|---|
| **FileWatch** | A list of files. Says once when one of them has changed. |
| **Shader** update | Builds a new program and swaps it in. Remembers its uniforms. Errors have the right line number. |
| **Assets** update | Reloads textures and material files. |
| **Engine** update | Asks both of them four times per second. |
| **UIManager** update | `ErrorText()`, text in red. |
| **SandboxApp** update | Shows which files have an error. |
| **FileWatchTests.cpp** | Four tests. |

---

## Background

### Load first, then swap

```mermaid
flowchart LR
    F[File was saved] --> L[Load the new version]
    L -- works --> S[Swap the contents]
    L -- error --> K[Keep the old version]
    S --> P[Everybody sees it in the next frame]
    K --> M[Report the file]
```

While you type, a shader is broken most of the time. So the order is important. If we deleted the old program first, each missing semicolon would leave us without a shader.

A shader is used by a render path, a texture by three materials, a material by ten objects. We do not want to look for all of them. In **Chapter 56** we decided that an object holds a pointer, and that there is only one object per file. That helps us now: the pointer stays the same, and only what is inside changes.

### How do we notice a change?

Every operating system can tell a program about changes, and each one has its own functions for it. There is a simpler way that works everywhere: ask for the time of the last change, and compare it with the time that we know. That is one short question per file. We measured 0.0015 ms on Linux, so a hundred files cost less than a millisecond per second.

### When is a file complete?

An image editor needs a moment to write a large file. If we look in the middle of it, the time has changed already, but half of the image is missing. A PNG file that is cut off gives an error. With a JPG file, `stb_image` does not complain. It gives us an image whose lower part has a single color, such as gray or green.

So we wait until a file is quiet: its time must be new, and it must be the same in two checks. With four checks per second you see a change after a quarter to half of a second.

### Not everything can stay

A new shader program is a new OpenGL object. Its uniforms are all 0. Most of ours are sent in every frame, so they would be right again at once. Step 3 shows one that is not.

---

## Step 1: FileWatch

**Create `VizEngine/src/VizEngine/Core/FileWatch.h`:**

```cpp
// VizEngine/src/VizEngine/Core/FileWatch.h
// Chapter 57: Hot Reload — notices when somebody has saved a file.

#pragma once

#include "VizEngine/Core.h"
#include <filesystem>
#include <vector>

namespace VizEngine
{
	class VizEngine_API FileWatch
	{
	public:
		/**
		 * Call it before you read the file, so that a change while you read is noticed later.
		 * The file does not have to exist yet.
		 */
		void Add(const std::filesystem::path& file);

		/**
		 * True once after a file was written, as soon as its time is the same in two calls. A program
		 * may still be writing a file that has just changed. Call it a few times per second.
		 */
		bool HasChanged();

	private:
		struct File
		{
			std::filesystem::path Path;
			std::filesystem::file_time_type Loaded;  // When we read it
			std::filesystem::file_time_type Seen;    // In the last call
		};
		std::vector<File> m_Files;
	};
}
```

**Create `VizEngine/src/VizEngine/Core/FileWatch.cpp`:**

```cpp
#include "FileWatch.h"

namespace fs = std::filesystem;

namespace VizEngine
{
	void FileWatch::Add(const fs::path& file)
	{
		std::error_code ignored;  // A missing file has the earliest possible time
		const auto time = fs::last_write_time(file, ignored);
		m_Files.push_back({ file, time, time });
	}

	bool FileWatch::HasChanged()
	{
		bool changed = false;
		for (File& file : m_Files)
		{
			// Some editors delete a file and write a new one, so a missing file is not a change
			std::error_code error;
			const auto time = fs::last_write_time(file.Path, error);
			if (error) continue;

			// Not "newer": an old version can come back, for example with git
			if (time != file.Loaded && time == file.Seen)
			{
				file.Loaded = time;
				changed = true;
			}
			file.Seen = time;
		}
		return changed;
	}
}
```

**`time != file.Loaded`, not `>`.** If you go back to an old version with git, or copy a file from a backup, its time can be older than the one we know. It is still another file.

**Two times per file.** `Loaded` is the time of the version we use. `Seen` is the time of the last check. Only if the time is new and has not moved since the last check, the file is quiet.

**A missing file is not a change.** Many editors do not write into your file. They write a second one, delete yours, and rename the new one. For a moment there is no file. We wait until it is back.

The class knows nothing about shaders or OpenGL, so we can test it.

**Create `Tests/src/FileWatchTests.cpp`:**

```cpp
// Tests/src/FileWatchTests.cpp
// Chapter 57: Hot Reload — a change is reported once, and only when the file is complete.

#include <doctest.h>

#include <VizEngine/Core/FileWatch.h>

#include <chrono>
#include <filesystem>
#include <fstream>

namespace fs = std::filesystem;
using namespace VizEngine;

struct WatchTestFolder
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheWatchTests";
	fs::path File = Folder / "a.shader";

	WatchTestFolder() { fs::remove_all(Folder); fs::create_directories(Folder); Write(File, 0); }
	~WatchTestFolder() { fs::remove_all(Folder); }

	// The tests do not wait, they set the time of the file
	static void Write(const fs::path& file, int seconds)
	{
		static const auto start = fs::file_time_type::clock::now();
		std::ofstream(file) << seconds;
		fs::last_write_time(file, start + std::chrono::seconds(seconds));
	}
};

TEST_CASE("A change is reported once, when the file is quiet")
{
	WatchTestFolder test;
	FileWatch watch;
	watch.Add(test.File);
	CHECK_FALSE(watch.HasChanged());

	test.Write(test.File, 1);
	CHECK_FALSE(watch.HasChanged());  // Perhaps still being written
	test.Write(test.File, 2);
	CHECK_FALSE(watch.HasChanged());  // It was
	CHECK(watch.HasChanged());
	CHECK_FALSE(watch.HasChanged());
}

TEST_CASE("An older version is a change too")
{
	WatchTestFolder test;
	FileWatch watch;
	watch.Add(test.File);

	test.Write(test.File, -100);
	watch.HasChanged();
	CHECK(watch.HasChanged());
}

TEST_CASE("A deleted file is not a change, a new one in its place is")
{
	WatchTestFolder test;
	FileWatch watch;
	watch.Add(test.File);

	fs::remove(test.File);
	CHECK_FALSE(watch.HasChanged());
	CHECK_FALSE(watch.HasChanged());

	// Many editors write a second file and rename it
	test.Write(test.Folder / "a.tmp", 1);
	fs::rename(test.Folder / "a.tmp", test.File);
	watch.HasChanged();
	CHECK(watch.HasChanged());
}

TEST_CASE("One of several files is enough, also one that was missing")
{
	WatchTestFolder test;
	FileWatch watch;
	watch.Add(test.File);
	watch.Add(test.Folder / "included.glsl");
	CHECK_FALSE(watch.HasChanged());

	test.Write(test.Folder / "included.glsl", 1);
	watch.HasChanged();
	CHECK(watch.HasChanged());
	CHECK_FALSE(watch.HasChanged());
}
```

The tests do not sleep. They set the time of a file themselves, so they are fast, and they never depend on how fast the disk is.

**Update `Tests/CMakeLists.txt`:**

```diff
     src/SettingsTests.cpp
     src/AssetsTests.cpp
     src/MaterialFileTests.cpp
+    src/FileWatchTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Settings.cpp
     src/VizEngine/Core/Assets.cpp
     src/VizEngine/Core/MaterialFile.cpp
+    src/VizEngine/Core/FileWatch.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/Settings.h
     src/VizEngine/Core/Assets.h
     src/VizEngine/Core/MaterialFile.h
+    src/VizEngine/Core/FileWatch.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

---

## Step 2: Shaders

Shaders are not in `Assets`. About twenty places in the engine create one, and each of them keeps its shader for itself (**Chapter 56** explains why). So the class has to know its own objects.

**Update `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```diff
 // Chapter 46: Forward+ Rendering — compute shaders (#shader compute).
 // Chapter 47: Deferred Rendering — #include "file" pastes a shared GLSL file.
 // Chapter 55: Projects and Paths — paths begin with resources/ or assets/, also in #include.
+// Chapter 57: Hot Reload — ReloadChanged, remembers the uniforms, right line numbers in errors.

 #pragma once

...
 #include <string>
 #include <fstream>
 #include <sstream>
+#include <set>
 #include <unordered_map>
 #include "glm.hpp"
 #include "VizEngine/Core.h"
+#include "VizEngine/Core/FileWatch.h"

 namespace VizEngine
 {
...
         void Bind() const;
         void Unbind() const;

+        /**
+         * Load every shader again whose file or included file was written (Chapter 57).
+         * If the new version has an error, the old one stays.
+         */
+        static void ReloadChanged();
+
+        /**
+         * The shaders that still use an old version, because the new one has an error (Chapter 57).
+         */
+        static std::set<std::string> GetBrokenFiles();
+
         // Uniform setters
         void SetBool(const std::string& name, bool value);
         void SetInt(const std::string& name, int value);
...
         unsigned int m_program;
         std::unordered_map<std::string, int> m_LocationCache;

+        // Chapter 57
+        FileWatch m_Watch;
+        bool m_IsBroken = false;
+
+        // Parses, compiles and links. Returns 0 on failure and does not touch the program in use
+        unsigned int Build();
+        void Reload();
+
         ShaderPrograms ShaderParser(const std::string& shaderFile);
         unsigned int CompileShader(unsigned int type, const std::string& source);
         unsigned int CreateShader(const std::string& vert, const std::string& frag);
```

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff

 namespace VizEngine
 {
+    static std::vector<Shader*> s_Shaders;  // All that exist (Chapter 57)
+
     Shader::Shader(const std::string& shaderFile)
         : m_shaderPath(shaderFile), m_program(0)
+    {
+        m_program = Build();
+        if (m_program == 0)
+            throw std::runtime_error("Failed to load shader: " + shaderFile);
+
+        // Last, because a constructor that throws has no destructor to take it off the list
+        s_Shaders.push_back(this);
+        VP_CORE_INFO("Shader created: {} (ID={})", shaderFile, m_program);
+    }
+
+    unsigned int Shader::Build()
     {
         // Parse the shader file
-        ShaderPrograms sources = ShaderParser(shaderFile);
+        m_Watch = {};
+        const ShaderPrograms sources = ShaderParser(m_shaderPath);
         const bool isCompute = !sources.ComputeProgram.empty();
         if (!isCompute && (sources.VertexProgram.empty() || sources.FragmentProgram.empty()))
         {
-            VP_CORE_ERROR("Failed to parse shader file: {}", shaderFile);
-            throw std::runtime_error("Failed to parse shader: " + shaderFile);
+            VP_CORE_ERROR("Failed to parse shader file: {}", m_shaderPath);
+            return 0;
         }

         // Compile and link
-        m_program = isCompute
+        const unsigned int program = isCompute
             ? CreateComputeShader(sources.ComputeProgram)
             : CreateShader(sources.VertexProgram, sources.FragmentProgram);
-        if (m_program == 0)
+        if (program == 0)
         {
-            VP_CORE_ERROR("Failed to compile/link shader: {}", shaderFile);
-            throw std::runtime_error("Failed to compile shader: " + shaderFile);
+            VP_CORE_ERROR("Failed to compile/link shader: {}", m_shaderPath);
+            return 0;
         }

-        ErrorHandling::SetLabel(GL_PROGRAM, m_program, shaderFile);
-        VP_CORE_INFO("Shader created: {} (ID={})", shaderFile, m_program);
+        ErrorHandling::SetLabel(GL_PROGRAM, program, m_shaderPath);
+        return program;
+    }
+
+    void Shader::Reload()
+    {
+        const unsigned int program = Build();
+        m_IsBroken = program == 0;
+        if (m_IsBroken)
+        {
+            VP_CORE_WARN("{} keeps its old version", m_shaderPath);
+            return;
+        }
+
+        glDeleteProgram(m_program);
+        m_program = program;
+        m_LocationCache.clear();  // The new program can have other locations
+        VP_CORE_INFO("Reloaded {}", m_shaderPath);
+    }
+
+    void Shader::ReloadChanged()
+    {
+        for (Shader* shader : s_Shaders)
+        {
+            if (shader->m_program != 0 && shader->m_Watch.HasChanged())
+                shader->Reload();
+        }
+    }
+
+    std::set<std::string> Shader::GetBrokenFiles()
+    {
+        std::set<std::string> files;
+        for (const Shader* shader : s_Shaders)
+        {
+            if (shader->m_IsBroken) files.insert(shader->m_shaderPath);
+        }
+        return files;
     }

     Shader::~Shader()
     {
+        std::erase(s_Shaders, this);
         if (m_program != 0)
         {
             glDeleteProgram(m_program);
...
         : m_shaderPath(std::move(other.m_shaderPath))
         , m_program(other.m_program)
         , m_LocationCache(std::move(other.m_LocationCache))
+        , m_Watch(std::move(other.m_Watch))
+        , m_IsBroken(other.m_IsBroken)
     {
         other.m_program = 0;
+        other.m_IsBroken = false;
+        s_Shaders.push_back(this);
     }

     Shader& Shader::operator=(Shader&& other) noexcept
...
             m_shaderPath = std::move(other.m_shaderPath);
             m_program = other.m_program;
             m_LocationCache = std::move(other.m_LocationCache);
+            m_Watch = std::move(other.m_Watch);
+            m_IsBroken = other.m_IsBroken;
             other.m_program = 0;
+            other.m_IsBroken = false;
         }
         return *this;
     }
...
     ShaderPrograms Shader::ShaderParser(const std::string& shaderFile)
     {
         const std::filesystem::path filePath = Paths::Resolve(shaderFile);  // Chapter 55
+        m_Watch.Add(filePath);
         std::ifstream file(filePath);
         if (!file.is_open())
         {
...
                 const std::string folder = slash == std::string::npos ? "" : shaderFile.substr(0, slash + 1);
                 const std::string path = Paths::HasRoot(name) ? name : folder + name;

-                std::ifstream included(Paths::Resolve(path), std::ios::binary);
+                const std::filesystem::path includedPath = Paths::Resolve(path);
+                m_Watch.Add(includedPath);  // Also if it is missing: it can still appear
+                std::ifstream included(includedPath, std::ios::binary);
                 if (name.empty() || !included)
                 {
                     VP_CORE_ERROR("Failed to open '{}', included by {}", path, shaderFile);
```

**`Build()`** is the old constructor without the last part. It does not write to `m_program`, it returns a number. The constructor and `Reload()` both use it, and they do different things with a failure: the constructor throws, because there is nothing else to use. `Reload()` returns, because there is the old program.

**`s_Shaders`** is the list of all shaders that exist. The constructor adds a shader, and the destructor takes it away. The move constructor makes a new object too, so it also has to add itself. In a moved object, `m_program` is 0, and `ReloadChanged()` leaves it out.

**The parser fills the list of files**, because it is the only one who knows which files are included. Edit `pbr_lighting.glsl`, and every shader that includes it is loaded again. A file goes into the list before we open it. So a missing include is in the list too, and the shader gets another chance as soon as the file appears.

Now somebody has to ask.

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // VizEngine/src/VizEngine/Engine.h
 // Chapter 54: Debug and Release Builds — result of Run(), debug context.
 // Chapter 55b: Settings and Quality Levels — loads the settings before the window, saves them at the end.
+// Chapter 57: Hot Reload — looks for changed files a few times per second.

 #pragma once

...
 #endif
 		// Stop inside the wrong OpenGL call. Use it with a debugger, without one the program ends
 		bool BreakOnGraphicsError = false;
+
+		// Load shaders, textures and materials again when their files change (Chapter 57)
+		bool HotReload = true;
 	};

 	/**
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff

 #include "OpenGL/GLFWManager.h"
 #include "OpenGL/Renderer.h"
+#include "OpenGL/Shader.h"
 #include "OpenGL/ErrorHandling.h"
 #include "GUI/UIManager.h"
 #include "Core/Assets.h"
...
 			OnEvent(sizeEvent);

 			double prevTime = glfwGetTime();
+			double nextFileCheck = prevTime;

 			// Main game loop
 			while (m_Running && !m_Window->WindowShouldClose())
...
 				// Poll events first (fresh input for this frame)
 				m_Window->PollEvents();

+				// Between two frames, so that nobody is drawing with what we replace (Chapter 57)
+				if (config.HotReload && currentTime >= nextFileCheck)
+				{
+					nextFileCheck = currentTime + 0.25;
+					Shader::ReloadChanged();
+				}
+
 				// Input phase
 				m_Window->ProcessInput();
 				m_UIManager->BeginFrame();
```

It happens at the start of a frame. Later, a pass could be in the middle of drawing with the shader that we replace.

You can try it now. Build and start the Sandbox, and arrange the window and your editor side by side. Then add the two lines with the fog again, and save the file:

| Before | After saving |
|---|---|
| ![The scene without fog](../images/57-before.png) | ![The same scene from the same place. A thin blue fog lies over the ground and the objects](../images/57-after.png) |

The camera has not moved, and nothing was loaded again except one shader. Change the numbers until you like the fog. The skybox and the instanced cubes have shaders of their own, so they stay clear, and so does everything in the path "Deferred".

---

## Step 3: Uniforms That Survive

Leave the Sandbox running. Open `VizEngine/src/resources/shaders/ssao.shader`, change nothing, and save it. (If your editor does not write a file without a change, add an empty line at the end.)

| Before | After saving `ssao.shader` |
|---|---|
| ![The gold sphere on the stone floor, next to the bottle and the duck](../images/57-ssao-kept.png) | ![The same picture, but the shadows are much darker, and the upper half of the sphere is black](../images/57-ssao-lost.png) |

The shader is the same, and the picture is not. In **Chapter 48**, `SSAOEffect` calculates its sample points once and sends them once. They only change when you move the slider "Samples". The new program has never seen them. It has 0 samples, and it divides by that number.

We could send the samples in every frame. But then everybody who writes a shader has to know this rule, and nobody warns you if you forget it. It is better if a reload needs no help from outside. So the shader remembers what it was given.

**Update `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```diff
 #include <sstream>
 #include <set>
 #include <unordered_map>
+#include <variant>
 #include "glm.hpp"
 #include "VizEngine/Core.h"
 #include "VizEngine/Core/FileWatch.h"
...
     private:
         std::string m_shaderPath;
         unsigned int m_program;
-        std::unordered_map<std::string, int> m_LocationCache;

-        // Chapter 57
+        // A new program starts with all uniforms at 0, so keep what we have sent (Chapter 57)
+        struct Uniform
+        {
+            int Location = -1;
+            std::variant<int, float, glm::vec2, glm::vec3, glm::vec4, glm::mat3, glm::mat4> Value;
+        };
+        std::unordered_map<std::string, Uniform> m_Uniforms;
+
         FileWatch m_Watch;
         bool m_IsBroken = false;

         // Parses, compiles and links. Returns 0 on failure and does not touch the program in use
         unsigned int Build();
         void Reload();
+        // Remembers the value and sends it
+        void Set(const std::string& name, const decltype(Uniform::Value)& value);
+        static void Upload(const Uniform& uniform);

         ShaderPrograms ShaderParser(const std::string& shaderFile);
         unsigned int CompileShader(unsigned int type, const std::string& source);
```

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
 #include "VizEngine/Log.h"
 #include "VizEngine/Core/Paths.h"
 #include <stdexcept>
-#include <gtc/type_ptr.hpp>
+#include <type_traits>

 namespace VizEngine
 {
...

         glDeleteProgram(m_program);
         m_program = program;
-        m_LocationCache.clear();  // The new program can have other locations
+
+        // The new program can have other locations
+        Bind();
+        for (auto& [name, uniform] : m_Uniforms)
+        {
+            uniform.Location = GetUniformLocation(name);
+            Upload(uniform);
+        }
         VP_CORE_INFO("Reloaded {}", m_shaderPath);
     }

...
     Shader::Shader(Shader&& other) noexcept
         : m_shaderPath(std::move(other.m_shaderPath))
         , m_program(other.m_program)
-        , m_LocationCache(std::move(other.m_LocationCache))
+        , m_Uniforms(std::move(other.m_Uniforms))
         , m_Watch(std::move(other.m_Watch))
         , m_IsBroken(other.m_IsBroken)
     {
...

             m_shaderPath = std::move(other.m_shaderPath);
             m_program = other.m_program;
-            m_LocationCache = std::move(other.m_LocationCache);
+            m_Uniforms = std::move(other.m_Uniforms);
             m_Watch = std::move(other.m_Watch);
             m_IsBroken = other.m_IsBroken;
             other.m_program = 0;
...

     int Shader::GetUniformLocation(const std::string& name)
     {
-        auto it = m_LocationCache.find(name);
-        if (it != m_LocationCache.end())
-            return it->second;
-
-        int location = glGetUniformLocation(m_program, name.c_str());
+        const int location = glGetUniformLocation(m_program, name.c_str());
         if (location == -1)
             VP_CORE_WARN("Uniform '{}' not found", name);
-
-        m_LocationCache[name] = location;
         return location;
     }

...
         return true;
     }

+    void Shader::Set(const std::string& name, const decltype(Uniform::Value)& value)
+    {
+        // Ask OpenGL for the location only once
+        const auto [entry, isNew] = m_Uniforms.try_emplace(name);
+        Uniform& uniform = entry->second;
+        if (isNew)
+            uniform.Location = GetUniformLocation(name);
+
+        uniform.Value = value;
+        Upload(uniform);
+    }
+
+    void Shader::Upload(const Uniform& uniform)
+    {
+        // std::visit() calls the function with the type that is in the variant (Chapter 42)
+        std::visit([location = uniform.Location](const auto& value)
+        {
+            using T = std::decay_t<decltype(value)>;
+            if constexpr (std::is_same_v<T, int>) glUniform1i(location, value);
+            else if constexpr (std::is_same_v<T, float>) glUniform1f(location, value);
+            else if constexpr (std::is_same_v<T, glm::vec2>) glUniform2fv(location, 1, &value[0]);
+            else if constexpr (std::is_same_v<T, glm::vec3>) glUniform3fv(location, 1, &value[0]);
+            else if constexpr (std::is_same_v<T, glm::vec4>) glUniform4fv(location, 1, &value[0]);
+            else if constexpr (std::is_same_v<T, glm::mat3>) glUniformMatrix3fv(location, 1, GL_FALSE, &value[0][0]);
+            else glUniformMatrix4fv(location, 1, GL_FALSE, &value[0][0]);
+        }, uniform.Value);
+    }
+
     void Shader::SetBool(const std::string& name, bool value)
     {
-        glUniform1i(GetUniformLocation(name), (int)value);
+        Set(name, static_cast<int>(value));
     }

     void Shader::SetInt(const std::string& name, int value)
     {
-        glUniform1i(GetUniformLocation(name), value);
+        Set(name, value);
     }

     void Shader::SetFloat(const std::string& name, float value)
     {
-        glUniform1f(GetUniformLocation(name), value);
+        Set(name, value);
     }

     void Shader::SetVec2(const std::string& name, const glm::vec2& value)
     {
-        glUniform2fv(GetUniformLocation(name), 1, glm::value_ptr(value));
+        Set(name, value);
     }

     void Shader::SetVec3(const std::string& name, const glm::vec3& value)
     {
-        glUniform3fv(GetUniformLocation(name), 1, glm::value_ptr(value));
+        Set(name, value);
     }

     void Shader::SetVec4(const std::string& name, const glm::vec4& value)
     {
-        glUniform4fv(GetUniformLocation(name), 1, glm::value_ptr(value));
+        Set(name, value);
     }

     void Shader::SetMatrix3fv(const std::string& name, const glm::mat3& matrix)
     {
-        glUniformMatrix3fv(GetUniformLocation(name), 1, GL_FALSE, glm::value_ptr(matrix));
+        Set(name, matrix);
     }

     void Shader::SetMatrix4fv(const std::string& name, const glm::mat4& matrix)
     {
-        glUniformMatrix4fv(GetUniformLocation(name), 1, GL_FALSE, glm::value_ptr(matrix));
+        Set(name, matrix);
     }

 }  // namespace VizEngine
```

**One map instead of two.** `m_LocationCache` had the location for each name. The new map has the location and the last value, so a call still needs only one search.

**All setters end in `Set()`.** It stores the value and sends it. After a reload, we ask for all locations again, because the new program can have others, and send all values.

**`std::variant`** holds one value of several types. We know it from the material system (**Chapter 42**). `std::visit()` finds out which type it is, and `if constexpr` picks the right OpenGL function for it. A `bool` becomes an `int`, as before.

Why do we not ask OpenGL for the values of the old program? Because it would also give us values that you have changed in the file. If you edit `layout(binding = 2)`, or write a default such as `uniform float u_Speed = 2.0;`, the old number would replace the new one. We only repeat what our C++ code has said.

Build, start, and save `ssao.shader` again. This time nothing happens in the picture, and that is the right result.

---

## Step 4: The Right Line

Now make a mistake. In the last line of `main()` in `defaultlit.shader`, write `colour` instead of `color`. (Take the fog out first, or your line numbers are different from ours.) The log says:

```
FRAGMENT Shader Error:
0(646) : error C1503: undefined variable "colour"
```

The file has only 167 lines. The compiler does not know our file. It gets one long text in which the parser has pasted the includes (**Chapter 47**), and counts the lines of that. As long as a mistake meant a restart, we could live with it. Now errors become a part of the normal work, and they should lead us to the right place.

GLSL has an instruction for this. `#line 98 0` means: the next line is line 98 of file 0. The files have numbers and not names, so we have to write down which is which.

**Update `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```diff
 #include <set>
 #include <unordered_map>
 #include <variant>
+#include <vector>
 #include "glm.hpp"
 #include "VizEngine/Core.h"
 #include "VizEngine/Core/FileWatch.h"
...
         std::string VertexProgram;
         std::string FragmentProgram;
         std::string ComputeProgram;
+        std::vector<std::string> Files;  // The .shader file and what it includes (Chapter 57)
     };

     class VizEngine_API Shader
```

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
             : CreateShader(sources.VertexProgram, sources.FragmentProgram);
         if (program == 0)
         {
+            // The compiler knows only numbers: 2(161) is line 161 of file 2
             VP_CORE_ERROR("Failed to compile/link shader: {}", m_shaderPath);
+            for (size_t i = 0; i < sources.Files.size(); i++)
+                VP_CORE_ERROR("  File {}: {}", i, sources.Files[i]);
             return 0;
         }

...

         std::stringstream ss[3];
         std::string line;
+        int lineNumber = 0;
+        std::vector<std::string> files = { shaderFile };

         while (std::getline(file, line))
         {
+            lineNumber++;
             if (line.find("#shader") != std::string::npos)
             {
                 if (line.find("vertex") != std::string::npos)
...
                 }
                 if (type != ShaderType::None)
                 {
+                    // #line tells the compiler the line and the file of what follows (Chapter 57)
+                    ss[int(type)] << "#line 1 " << files.size() << '\n';
                     ss[int(type)] << included.rdbuf() << '\n';
+                    ss[int(type)] << "#line " << lineNumber + 1 << " 0\n";
+                    files.push_back(path);
                 }
             }
             else if (type != ShaderType::None)
             {
                 ss[int(type)] << line << '\n';
+                if (line.rfind("#version", 0) == 0)  // Nothing may come before #version
+                    ss[int(type)] << "#line " << lineNumber + 1 << " 0\n";
             }
         }

-        return { ss[0].str(), ss[1].str(), ss[2].str() };
+        return { ss[0].str(), ss[1].str(), ss[2].str(), files };
     }

     unsigned int Shader::CompileShader(unsigned int type, const std::string& source)
```

There are three places. After `#version`, because the vertex shader comes first in the file, so the fragment shader does not begin with line 1. Before an include, with the number of the file. And after an include, back to our own file. Before `#version` there may be nothing but comments, so the first `#line` has to wait until the line after it.

Build, start the Sandbox, and make the same mistake again:

![The log: undefined variable colour in 0(166), below it the three files with their numbers, and a warning that defaultlit.shader keeps its old version](../images/57-log.png)

`0(166)` is line 166 of file 0. Other drivers write `0:166(23)`, but the numbers are the same. If a mistake in an include gives you a long list of errors, look at the first one. The others are often only a result of it.

Correct the mistake, save, and the log says `Reloaded`.

---

## Step 5: Textures and Materials

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Assets.h
 // Chapter 56: Asset Manager — loads every file once and gives the same object to everybody.
 // Chapter 56b: Shared Materials — materials, and textures as color or data.
+// Chapter 57: Hot Reload — ReloadChanged and GetBrokenFiles.

 #pragma once

...
 #include "VizEngine/Core/Model.h"
 #include "VizEngine/OpenGL/Texture.h"
 #include <memory>
+#include <set>
 #include <string>
 #include <vector>

...
 		};
 		static std::vector<Entry> GetList();

+		/**
+		 * Load every texture and material again whose file was written. The objects stay the same and
+		 * get new contents. If the new file has an error, the old contents stay (Chapter 57).
+		 * Models are not reloaded.
+		 */
+		static void ReloadChanged();
+
+		/**
+		 * Files of textures and materials that are missing or have an error (Chapter 57).
+		 */
+		static std::set<std::string> GetBrokenFiles();
+
 		/**
 		 * Free what nobody uses. Until then an asset stays loaded, also without users.
 		 */
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 // VizEngine/src/VizEngine/Core/Assets.cpp

 #include "Assets.h"
+#include "VizEngine/Core/FileWatch.h"
 #include "VizEngine/Core/MaterialFile.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Log.h"
...
 	static std::map<std::pair<std::string, TextureUse>, std::shared_ptr<Texture>> s_Textures;  // The same
 	static std::set<std::string> s_MissingMeshes;                       // Already in the log

+	// The files behind s_Materials and s_Textures (Chapter 57)
+	struct WatchedFile
+	{
+		FileWatch Watch;
+		bool IsBroken = false;
+	};
+	static std::map<std::string, WatchedFile> s_Files;
+
+	// Before the file is read, see FileWatch::Add()
+	static WatchedFile& Watch(const std::string& path)
+	{
+		const auto [entry, isNew] = s_Files.try_emplace(path);
+		if (isNew)
+			entry->second.Watch.Add(Paths::Resolve(path));
+		return entry->second;
+	}
+
 	// =========================================================================
 	// IDs
 	// =========================================================================
...
 		const auto [file, part] = Split(key);
 		if (part.empty())
 		{
+			WatchedFile& watched = Watch(file);
 			if (LoadMaterial(Paths::Resolve(file), *material))
 				return s_Materials[key] = material;
+			watched.IsBroken = true;
 		}
 		else if (const auto model = GetModel(file))
 		{
...
 		// From now on, this file is where the material comes from
 		std::erase_if(s_Materials, [&](const auto& entry) { return entry.second == material; });
 		s_Materials[clean] = material;
+
+		// We know what is in it, so start again with the time it has now (Chapter 57)
+		s_Files.erase(clean);
+		Watch(clean);
 		return true;
 	}

...
 		const auto [file, part] = Split(key.first);
 		if (part.empty())
 		{
+			WatchedFile& watched = Watch(file);
 			texture = Texture::LoadFile(file, use);
+			watched.IsBroken = !texture;
 		}
 		else if (const auto model = GetModel(file))
 		{
...
 		return s_Textures[key] = texture;
 	}

+	// =========================================================================
+	// Reloading (Chapter 57)
+	// =========================================================================
+
+	void Assets::ReloadChanged()
+	{
+		for (auto& [path, file] : s_Files)
+		{
+			if (!file.Watch.HasChanged()) continue;
+			file.IsBroken = false;
+
+			// Load completely, then replace the contents. Everybody keeps the same pointer.
+			// Up to two textures: one as color and one as data
+			for (auto& [key, texture] : s_Textures)
+			{
+				if (key.first != path) continue;
+				if (const auto loaded = Texture::LoadFile(path, key.second))
+					*texture = std::move(*loaded);
+				else
+					file.IsBroken = true;
+			}
+
+			const auto material = s_Materials.find(path);
+			if (material != s_Materials.end())
+			{
+				Material loaded;
+				if (LoadMaterial(Paths::Resolve(path), loaded))
+					*material->second = std::move(loaded);
+				else
+					file.IsBroken = true;
+			}
+
+			if (file.IsBroken)
+				VP_CORE_WARN("{} keeps its old version", path);
+			else
+				VP_CORE_INFO("Reloaded {}", path);
+		}
+	}
+
+	std::set<std::string> Assets::GetBrokenFiles()
+	{
+		std::set<std::string> files;
+		for (const auto& [path, file] : s_Files)
+		{
+			if (file.IsBroken) files.insert(path);
+		}
+		return files;
+	}
+
 	// =========================================================================
 	// What is there?
 	// =========================================================================
...
 		std::erase_if(s_Models, [](const auto& entry) { return !entry.second || CountUsers(entry.second) == 0; });
 		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Textures, [](const auto& entry) { return entry.second.use_count() == 1; });
+
+		// Files that nothing comes from any more (Chapter 57)
+		std::erase_if(s_Files, [](const auto& entry)
+		{
+			return !s_Materials.contains(entry.first)
+				&& !s_Textures.contains({ entry.first, TextureUse::Color })
+				&& !s_Textures.contains({ entry.first, TextureUse::Data });
+		});
 	}

 	void Assets::Clear()
...
 		s_Meshes.clear();
 		s_Materials.clear();
 		s_Textures.clear();
+		s_Files.clear();
 	}
 }
```

**The swap is one line**: `*texture = std::move(*loaded);`. On the right is a new object with a new OpenGL texture. The move assignment of **Chapter 11** deletes the old texture and takes over the new one. The object itself stays where it is, and so do all pointers to it. For a material, it is a plain assignment.

**The list is about files, not about textures.** One image can be two textures, one as color and one as data (**Chapter 56b**). Both have to change.

**Pink disappears.** A missing file is watched too. As soon as it exists, its contents replace the pink ones. Until now, that needed a restart.

**`SaveMaterial()` starts a new watch.** Otherwise the engine would see that a file has changed, and load what it has just written.

**`RemoveUnused()`** also forgets files that nothing comes from any more.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				{
 					nextFileCheck = currentTime + 0.25;
 					Shader::ReloadChanged();
+					Assets::ReloadChanged();
 				}

 				// Input phase
```

---

## Step 6: Show the Errors

If a shader has an error, the picture does not change. That is what we wanted. But if the log is behind the window, a typing mistake now looks like a reload that does not work. So the panel should say something.

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 // VizEngine/src/VizEngine/GUI/UIManager.h
 // Chapter 50: Render Path Comparison — default window places, overlay and sections added.
 // Chapter 55: Projects and Paths — imgui.ini is in the user folder.
+// Chapter 57: Hot Reload — ErrorText added.

 #pragma once

...

 		// Text and labels
 		void Text(const char* fmt, ...);
+		void ErrorText(const char* fmt, ...);  // In red (Chapter 57)
 		void Separator();
 		void SameLine();

```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 		va_end(args);
 	}

+	void UIManager::ErrorText(const char* fmt, ...)
+	{
+		va_list args;
+		va_start(args, fmt);
+		ImGui::TextColoredV(ImVec4(1.0f, 0.35f, 0.3f, 1.0f), fmt, args);
+		va_end(args);
+	}
+
 	void UIManager::Separator()
 	{
 		ImGui::Separator();
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		uiManager.SetNextWindowPlace(10.0f, 10.0f, 380.0f, 700.0f);
 		uiManager.StartWindow("Settings");
 		uiManager.Text("F1 stats, F2 compare, F3 debug views");
+		// The picture does not show these errors, because the old version stays (Chapter 57)
+		for (const auto& files : { VizEngine::Shader::GetBrokenFiles(), VizEngine::Assets::GetBrokenFiles() })
+		{
+			for (const std::string& file : files)
+				uiManager.ErrorText("Error in %s", Shorten(file).c_str());
+		}
 		section("Quality", &Sandbox::DrawQuality, true);
 		section("Comparison", &Sandbox::DrawComparison);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
...
 			if (m_EnableNormalMaps)
 			{
 				for (auto& [material, map] : m_HiddenNormalMaps)
-					material->NormalTexture = map;
+				{
+					// A reload can have brought a map already (Chapter 57)
+					if (!material->NormalTexture)
+						material->NormalTexture = map;
+				}
 				m_HiddenNormalMaps.clear();
 			}
 		}
```

We ask for the list in every frame, and do not keep a list of our own. If a shader is repaired or deleted, it is not in the list any more, and nobody has to clean up.

The second change is for a rare case. While "Enable Normal Maps" is off, the Sandbox keeps the normal maps of all materials (**Chapter 56b**). If you edit a material file in that time, the reload brings a map with it. The new one is right, so the old one must not replace it.

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Sandbox.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Sandbox
```

### Check it

Start the Sandbox once and leave it running for all of these.

1. **A mistake.** Write `colour` in `defaultlit.shader` again and save. The picture stays, and the panel has a red line:

   ![The top of the Settings window with a red line: Error in resources/shaders/defaultlit.shader](../images/57-error.png)

   Correct it. The line disappears.

2. **An include.** Make a mistake in `pbr_lighting.glsl`. The error has the number of that file, and the red line names the shader that includes it. In the path "Deferred" there are two red lines: `deferred_lighting.shader` includes the file too. Correct it.

3. **A material.** Change `"roughness": 0.5` in `Sandbox/assets/materials/stone_floor.material` to `0.1`. The stone shines now, as after rain: the reflections of the lights are small and sharp. Change it back.

4. **An image.** In `brick.material`, change the entry `baseColorTexture` to `"assets/materials/mine.png"`. There is no such file, so the cube turns pink, and the panel names the missing file. Now copy any image to this place, for example the gold leaf of the sphere:

   ```bash
   cp Sandbox/assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_col.png Sandbox/assets/materials/mine.png
   ```

   | No file | After copying it |
   |---|---|
   | ![The cube is pink. The structure of the bricks is still there](../images/57-pink.png) | ![The same bricks, but golden](../images/57-appeared.png) |

   Paint something into `mine.png` and save it. When you are done, undo the change in `brick.material` and delete the image.

---

## What Does It Cost?

Measured on Linux with an NVIDIA RTX 5080.

| | Time |
|---|---|
| Looking at one file, four times per second | 0.0015 ms |
| Building `defaultlit.shader` | 48 ms |
| Building all shaders | 270 ms |

You will notice a reload as a short stop of the picture, about three frames for `defaultlit.shader`. Between two reloads, there is nothing to notice. Drivers keep finished shaders on the disk, so going back to an earlier version is faster.

If you do not want it in a finished game, set `config.HotReload = false;` in `CreateApplication()`.

---

## Limits of the Method

- **The first version must work.** If a shader is broken when the program starts, there is no old version that could stay. The Sandbox ends, or an effect stays off, as before.
- **Shaders that run once.** The four shaders of `CubemapUtils` calculate the environment maps at the start and are deleted after that. If you edit them, or the HDR image, you have to start again.
- **Models are not reloaded.** Another export can have other meshes in another order, and the entities were made from the old ones.
- **The file wins.** If you change a material in the panel and then in the file, the changes from the panel are lost. Save first.
- **Switching to a broken path.** If `gbuffer.shader` has an error and you switch to "Deferred", you get "Forward", because the path loads its shaders when it starts. Repair the file, and choose the path again.
- **C++ code** still needs a build and a restart.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Nothing happens after saving | The Sandbox reads the files of the folder that `Sandbox.paths.json` names, and you edit a copy | Look at the path in that file |
| Nothing happens after saving, only in one path | "Deferred" does its lighting in `deferred_lighting.shader`, not in `defaultlit.shader` | Edit the shader of the path you use |
| The picture is wrong after a reload and right after a restart | A uniform was sent with `glUniform` and not with `Shader::Set...()`, so the shader does not remember it | Use the setters |
| An OpenGL error in each frame after a reload | You have changed the type of a uniform, and the C++ code still sends the old one | Change both, and build |
| `Uniform '...' not found` after a reload | The new version does not use this uniform any more, so the compiler has removed it | Nothing to do while you try things. Later, remove the call too |
| The computer does not react after saving a shader | A loop that never ends. The GPU works until the driver stops it | Give each loop a fixed limit |
| Some shader is never reloaded | The constructor or the move constructor does not add it to `s_Shaders` | Both have to |

---

## Milestone

**Chapter 57 Complete — Hot Reload**

At this point, your engine has:

**Shaders, textures and materials that follow their files**, less than a second after you save.

**A safe swap.** The new version is loaded completely before it replaces the old one, and an error changes nothing in the picture.

**Shaders that remember their uniforms**, so a reload needs no help from the code that uses them.

**Errors with the right file and line**, in the log, and a red line in the panel.

**Four more tests.**

---

## Exercises

1. **Do not lose my changes.** The file wins over the panel without a word. Remember that somebody has changed a material in the panel and has not saved it, and log a warning if the file replaces it. *Check:* change it in the panel and then in the file: a warning. Save first, then change the file: no warning.
2. **A shader that shows its age.** Add a line to `Shader` that remembers when it was compiled last, and list all shaders with this time in a panel. *Check:* save a file that several shaders include, such as `alpha_test.glsl`. Predict which rows change before you look. Then do the same with `pbr_lighting.glsl`, once in the **Forward+** path and once in **Deferred**.

---

## What's Next

We can change files while the program runs. The scene itself is still C++ code. Before we can write it into a file, the engine has to know what an entity is made of.

**Chapter 58: Component Registry** gives each type of component a name and a list of its fields. With that, one piece of code can show, save, load and copy all of them.

> **Next:** [Chapter 58: Component Registry](58_ComponentRegistry.md)

> **Previous:** [Chapter 56b: Shared Materials](56b_SharedMaterials.md)

> **Index:** [Table of Contents](INDEX.md)
