\newpage

# Chapter 55: Projects and Paths

The Sandbox works only if you start it in its own folder. In this chapter it learns to find its files from everywhere. To do that, it has to know whom a file belongs to: the engine, the project, or the person who uses the program. Once the engine makes this difference, you can make a second program in a folder of its own, far away from the repository.

---

## Introduction

Until now, every start of the Sandbox began with `cd build/bin`. Leave it out, and start the program from the folder of the repository:

![Terminal: the Sandbox writes errors for textures and models that it failed to load, then an exception for a shader, and ends](../images/55-start-before.png)

Nothing is broken. A path such as `resources/shaders/defaultlit.shader` is relative, and the system completes it with the **working directory**: the folder in which you were when you started the program. This folder is chosen by the person who starts the program. It says nothing about where the program is.

The engine has avoided the problem so far, at a price:

- **Copies.** Each build copies all shaders, textures and models next to the program. If you change a shader, you see it only after a build.
- **Every new model** needs its own lines in `Sandbox/CMakeLists.txt`.
- **`VizPsyche.log` and `imgui.ini`** land in the working directory as well, wherever that is.
- **A second program** would need all of this again.

**This chapter's solution** is one idea: **every file has an owner, and the working directory is not one of them.** Shaders belong to the engine. Models belong to the project. The log belongs to the person who runs the program. The new class `Paths` knows the folder of each owner.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Paths** | Finds the three folders and turns `assets/Duck.glb` into the real place of the file. |
| **Sandbox/assets** | The models move here, out of the folder of the engine. |
| **Sandbox.vizproject** | The project file: name of the project, and where its assets are. |
| **Sandbox.paths.json** | Written by CMake next to the program. It says where the engine and the project are. |
| **Shader**, **Texture**, **Model** update | They ask `Paths` before they open a file. |
| **EntryPoint.h**, **Log**, **UIManager** update | Log and window places go to the folder of the user. |
| **CMake files** update | No more copies. A function for projects, and an engine that other projects can include. |
| **MyGame** | A small program outside of the repository. |

---

## Background

### Three owners

| Files | Owner | Where they are | Name in the code |
|---|---|---|---|
| Shaders | Engine | `VizEngine/src/resources/` | `resources/...` |
| Models, textures and the image of the sky | Project | Any folder that the project chooses | `assets/...` |
| Log, places of the windows | User | A folder of the system | Never written by hand |

The names in the code stay as they are. `resources/` and `assets/` were real folders next to the program. From now on, the first folder of a path is only a name for the owner. All the strings in our render passes remain correct, and we do not have to touch them.

We could also search: first in the project, then in the engine. But then a file in your project could hide a file of the engine that happens to have the same name, and you would wonder for a long time where your picture comes from. With a fixed owner, each path leads to exactly one place.

### How does a program find itself?

If the working directory does not help, what does? The one thing that a program can always ask the system for is its own file. On Linux, `/proc/self/exe` is a link to it. Windows has the function `GetModuleFileNameW()`.

That gives us `build/bin/`. But the shaders are in `VizEngine/src/resources/`, and there is no rule that leads from one to the other, because you may choose any build folder. CMake, however, knows both. So it leaves a note next to the program:

```mermaid
flowchart LR
    A[Sandbox] -->|next to it| B[Sandbox.paths.json]
    B -->|engine| C[VizEngine/src/resources]
    B -->|project| D[Sandbox.vizproject]
    D -->|assets| E[Sandbox/assets]
    D -->|name| F[Folder of the user]
```

Why two files, and not one? They have different authors. The project file is written by you, and it belongs into Git. The paths file is written by CMake for one computer, and the next run of CMake replaces it.

---

## Step 1: Paths

**Create `VizEngine/src/VizEngine/Core/Paths.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Paths.h
// Chapter 55: Projects and Paths — finds the files of the engine, the project and the user.

#pragma once

#include <filesystem>
#include <string>
#include "VizEngine/Core.h"

namespace VizEngine
{
	/**
	 * Every file belongs to one of three folders, wherever the program was started:
	 *   resources/...  the shaders of the engine
	 *   assets/...     the models and textures of the project
	 *   user folder    what the program writes, such as the log
	 */
	class VizEngine_API Paths
	{
	public:
		/**
		 * Find the folders. Runs before Log::Init(), which needs the user folder, so it cannot log.
		 * @param file The paths file. Without a name: the one that CMake wrote next to the program
		 * @return What went wrong, or an empty text
		 */
		static std::string Init(std::filesystem::path file = {});

		/**
		 * The file on the disk for a path such as "assets/Duck.glb". An absolute path stays as it is.
		 * @return An empty path if the first folder is neither "resources" nor "assets"
		 */
		static std::filesystem::path Resolve(const std::string& path);

		/**
		 * True if the path begins with "resources" or "assets".
		 */
		static bool HasRoot(const std::string& path);

		/**
		 * A file in the user folder, named after the program: ".log" gives "Sandbox.log".
		 * Creates the folder, not the file. Empty if that is not possible.
		 */
		static std::filesystem::path GetUserFile(const std::string& ending);

		static const std::string& GetProjectName() { return s_ProjectName; }

		/**
		 * Text for the log and for libraries. On Windows, path.string() loses some characters.
		 */
		static std::string ToUtf8(const std::filesystem::path& path);

	private:
		static std::filesystem::path s_Resources;
		static std::filesystem::path s_Assets;
		static std::string s_ProjectName;
		static std::string s_ProgramName;
	};
}
```

Everything is `static`, as in `Log`: a program has one engine and one project.

**`Init()` returns a text** instead of writing to the log. It has no choice. The log file is in the folder of the user, and `Init()` is the function that finds out its name. So there is no log yet when it runs, and the caller has to report the error later.

**Create `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Paths.cpp

#include "Paths.h"
#include "VizEngine/Log.h"

#include "json.hpp"  // Comes with tinygltf

#include <cstdlib>
#include <fstream>

#ifdef _WIN32
	#include <windows.h>
#endif

namespace fs = std::filesystem;
using nlohmann::json;

namespace VizEngine
{
	fs::path Paths::s_Resources;
	fs::path Paths::s_Assets;
	std::string Paths::s_ProjectName;
	std::string Paths::s_ProgramName;

	// JSON files and our source code are UTF-8. A path made from a std::string is not, on Windows
	static fs::path FromUtf8(const std::string& text)
	{
		return fs::path(std::u8string(text.begin(), text.end()));
	}

	// The program itself. The working directory says nothing about where it is
	static fs::path GetProgramFile()
	{
#ifdef _WIN32
		std::wstring name(32767, L'\0');  // The longest path that Windows allows
		name.resize(GetModuleFileNameW(nullptr, name.data(), static_cast<DWORD>(name.size())));
		return name;
#else
		std::error_code error;
		return fs::read_symlink("/proc/self/exe", error);
#endif
	}

	// Where the system wants the files that programs write for a user
	static fs::path GetDataFolder()
	{
#ifdef _WIN32
		const wchar_t* appData = _wgetenv(L"APPDATA");
		return appData ? appData : L"";
#else
		const char* data = std::getenv("XDG_DATA_HOME");
		if (data && fs::path(data).is_absolute())
			return data;
		const char* home = std::getenv("HOME");
		return home && *home ? fs::path(home) / ".local/share" : fs::path();
#endif
	}
```

**JSON.** We need a reader for it, and we have one since **Chapter 18**: tinygltf comes with the library nlohmann/json, because glTF files are JSON. We include it only here, not in the header, so it does not slow down the build of other files.

**`FromUtf8()`** looks like a detour. On Linux it is one. On Windows, a path that is made from a `std::string` is read with the old character table of the system, but JSON is always UTF-8. An "ö" would become two wrong characters. The type `std::u8string` says which one we mean.

This matters more than before. As long as all paths were relative, a folder such as `C:\Users\Jörg` never appeared in them. Now it does.

**`GetDataFolder()`** follows the rules of the systems. Linux programs look at `XDG_DATA_HOME` first, and use `~/.local/share` if it is not set.

**Continue `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```cpp

	// The name of a project becomes the name of a folder
	static bool IsFolderName(const std::string& name)
	{
		if (name.empty() || name.find_first_of("/\\:*?\"<>|") != std::string::npos)
			return false;

		// Also refuses "." and "..", which are other folders
		const auto isBad = [](char c) { return c == '.' || c == ' '; };
		return !isBad(name.front()) && !isBad(name.back());
	}

	// Empty if the entry is missing or is not a text
	static std::string ReadText(const json& object, const char* key)
	{
		const auto entry = object.find(key);
		return entry != object.end() && entry->is_string() ? entry->get<std::string>() : "";
	}

	// Fills the object, or returns what is wrong with the file
	static std::string ReadObject(const fs::path& file, json& object)
	{
		std::error_code ignored;
		if (!fs::is_regular_file(file, ignored))  // Opening a folder can throw later
			return "There is no file " + Paths::ToUtf8(file);

		std::ifstream stream(file);
		object = json::parse(stream, nullptr, false);  // false: no exception, the result is not an object
		return object.is_object() ? "" : Paths::ToUtf8(file) + " is not a valid JSON object";
	}
```

People write these files, so everything in them can be wrong. We use the rule from **Chapter 54**: a broken file is not a mistake in the code, so there is no assertion here, but a message with the name of the file.

**`IsFolderName()`** is stricter than it seems necessary. We will make a folder with this name. A project called `..` would put its log one folder higher, between the folders of other programs.

**`is_regular_file()`** comes from a test. If an entry of the paths file is missing, the path that we get is a folder. A stream opens a folder on Linux without a complaint, and throws an exception when you read from it.

**`json::parse()`** throws an exception for broken text, unless its last argument is `false`. Then it returns a special value, which is no object. So one check covers both: broken JSON, and correct JSON that is only a list or a number.

**Continue `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```cpp

	std::string Paths::Init(fs::path file)
	{
		const fs::path program = GetProgramFile();
		s_ProgramName = ToUtf8(program.stem());
		if (file.empty())
			file = program.parent_path() / FromUtf8(s_ProgramName + ".paths.json");

		// The paths file: where is the engine, where is the project?
		// Relative paths start at the file. An absolute path replaces everything before the slash
		json paths;
		std::string error = ReadObject(file, paths);
		if (!error.empty())
			return error;
		s_Resources = file.parent_path() / FromUtf8(ReadText(paths, "engine"));
		const fs::path projectFile = file.parent_path() / FromUtf8(ReadText(paths, "project"));

		std::error_code ignored;
		if (!fs::is_directory(s_Resources / "shaders", ignored))
			return "No shaders of the engine in " + ToUtf8(s_Resources);

		// The project file: its name and its assets
		json project;
		error = ReadObject(projectFile, project);
		if (!error.empty())
			return error;
		const std::string name = ReadText(project, "name");
		if (!IsFolderName(name))
			return "\"" + name + "\" cannot be the name of a project, see " + ToUtf8(projectFile);
		s_ProjectName = name;
		s_Assets = projectFile.parent_path() / FromUtf8(ReadText(project, "assets"));

		return "";
	}
```

**`operator/`** of `std::filesystem::path` does more than writing a slash. If the right side is an absolute path, it replaces the left side. So the same line works for both kinds. CMake writes absolute paths. If you want to give the program to somebody, you can write relative ones, and they start at the folder of the file.

**The project comes second**, because the paths file says where it is. Its assets start at the project file, not at the program.

**We look for the folder `shaders`** because a wrong path should be reported once, here, and not twenty times by twenty shaders. We do not check the assets. A project without assets is fine, and a missing model gives a message of its own.

**Continue `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```cpp

	bool Paths::HasRoot(const std::string& path)
	{
		const fs::path clean = FromUtf8(path).lexically_normal();
		return !clean.empty() && (*clean.begin() == "resources" || *clean.begin() == "assets");
	}

	fs::path Paths::Resolve(const std::string& path)
	{
		// "assets/../../secret" becomes "../secret", which has no root
		const fs::path clean = FromUtf8(path).lexically_normal();
		if (clean.is_absolute())
			return clean;

		if (!HasRoot(path))
		{
			VP_CORE_ERROR("\"{}\" must begin with resources/ or assets/", path);
			return {};
		}

		VP_CORE_ASSERT(!s_Resources.empty(), "Paths::Init() must run first");
		const fs::path& root = *clean.begin() == "resources" ? s_Resources : s_Assets;
		return (root / clean.lexically_relative(*clean.begin())).lexically_normal();
	}

	fs::path Paths::GetUserFile(const std::string& ending)
	{
		// Without a project there is no name for the folder
		fs::path folder = GetDataFolder();
		if (folder.empty() || s_ProjectName.empty())
			return {};

		std::error_code ignored;
		folder = folder / "VizPsyche" / FromUtf8(s_ProjectName);
		fs::create_directories(folder, ignored);
		return fs::is_directory(folder, ignored) ? folder / FromUtf8(s_ProgramName + ending) : fs::path();
	}

	std::string Paths::ToUtf8(const fs::path& path)
	{
		const std::u8string text = path.u8string();
		return std::string(text.begin(), text.end());
	}
}
```

**`lexically_normal()`** tidies a path without looking at the disk: `assets/./a/../Duck.glb` becomes `assets/Duck.glb`. This must happen before we look at the first folder. Otherwise `assets/../../secret.txt` would pass, because it begins with `assets`.

**`GetUserFile()`** creates the folder at the moment when somebody wants to write into it. If `Init()` did that, each run of our tests would leave a folder on your disk.

Add the files to the build.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Input.cpp
+    src/VizEngine/Core/Paths.cpp
 src/VizEngine/Engine.cpp
...
     src/VizEngine/Core/Input.h
+    src/VizEngine/Core/Paths.h
 src/VizEngine/Engine.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Engine.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Paths.h"

 // Subsystems accessible to applications
```

### Tests

`Paths` needs no window, and it has many cases that you never see while the program works. This is what tests are good for.

**Create `Tests/src/PathsTests.cpp`:**

```cpp
// Tests/src/PathsTests.cpp
// Chapter 55: Projects and Paths — every path must lead to the right folder, or to an error.

#include <doctest.h>

#include <VizEngine/Core/Paths.h>

#include <filesystem>
#include <fstream>

namespace fs = std::filesystem;
using VizEngine::Paths;

// An engine and a project in a folder of their own. The folder is deleted at the end of each test
struct TestFolder
{
	fs::path Root = fs::temp_directory_path() / "VizPsycheTests";

	TestFolder()
	{
		fs::remove_all(Root);
		fs::create_directories(Root / "engine/shaders");
		fs::create_directories(Root / "game");
		Write("paths.json", R"({ "engine": "engine", "project": "game/Game.vizproject" })");
		Write("game/Game.vizproject", R"({ "name": "VizPsyche Tests", "assets": "art" })");
	}
	~TestFolder() { fs::remove_all(Root); }

	void Write(const fs::path& file, const std::string& text) { std::ofstream(Root / file) << text; }
	std::string Init() { return Paths::Init(Root / "paths.json"); }
};

TEST_CASE("The first folder of a path says who owns the file")
{
	TestFolder folder;
	REQUIRE(folder.Init() == "");

	CHECK(Paths::GetProjectName() == "VizPsyche Tests");
	CHECK(Paths::Resolve("resources/shaders/ssr.shader") == folder.Root / "engine/shaders/ssr.shader");
	CHECK(Paths::Resolve("assets/Duck.glb") == folder.Root / "game/art/Duck.glb");
	CHECK(Paths::Resolve("./assets//Duck.glb") == folder.Root / "game/art/Duck.glb");
}

TEST_CASE("An absolute path stays as it is")
{
	const fs::path file = fs::temp_directory_path() / "Duck.glb";
	CHECK(Paths::Resolve(Paths::ToUtf8(file)) == file);
}

TEST_CASE("A path without a known first folder is refused")
{
	TestFolder folder;
	REQUIRE(folder.Init() == "");

	for (const char* path : { "", "Duck.glb", "assetsfolder/Duck.glb", "../assets/Duck.glb", "assets/../../Duck.glb" })
	{
		CAPTURE(path);
		CHECK(Paths::Resolve(path).empty());
	}
}

TEST_CASE("A name with other characters survives")
{
	TestFolder folder;
	folder.Write("game/Game.vizproject", R"({ "name": "Spiel für Jörg", "assets": "größe" })");
	REQUIRE(folder.Init() == "");

	CHECK(Paths::GetProjectName() == "Spiel für Jörg");
	CHECK(Paths::ToUtf8(Paths::Resolve("assets/ö.png").filename()) == "ö.png");
	CHECK(Paths::ToUtf8(Paths::Resolve("assets/ö.png").parent_path().filename()) == "größe");
}

TEST_CASE("A broken file gives a message")
{
	TestFolder folder;

	SUBCASE("No paths file") { fs::remove(folder.Root / "paths.json"); }
	SUBCASE("No JSON") { folder.Write("paths.json", "{ engine: "); }
	SUBCASE("JSON, but no object") { folder.Write("paths.json", "[1, 2]"); }
	SUBCASE("No engine") { fs::remove_all(folder.Root / "engine"); }
	SUBCASE("A number instead of a text") { folder.Write("paths.json", R"({ "engine": "engine", "project": 5 })"); }
	SUBCASE("No project file") { fs::remove(folder.Root / "game/Game.vizproject"); }
	SUBCASE("Project without a name") { folder.Write("game/Game.vizproject", "{}"); }
	SUBCASE("The name is another folder") { folder.Write("game/Game.vizproject", R"({ "name": ".." })"); }
	SUBCASE("The name is a path") { folder.Write("game/Game.vizproject", R"({ "name": "a/b" })"); }

	CHECK(folder.Init() != "");
}
```

**`TestFolder`** makes real files. Its destructor deletes them, also if a test fails.

**`CAPTURE(path)`** writes the value into the message if a check after it fails. In a loop, you would not know which of the five paths it was.

**The broken files** are nine subcases with one check. `TEST_CASE` runs once for each of them, and starts with a new folder every time.

**Update `Tests/CMakeLists.txt`:**

```diff
     src/TransformTests.cpp
     src/SceneTests.cpp
+    src/PathsTests.cpp
 )
```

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

The tests pass. The Sandbox does not use the class yet.

---

## Step 2: A Project File

The models and the sky belong to the project, but they are still in `VizEngine/assets`, a folder of the engine. A game that uses the engine would get the duck of the Sandbox with it. So they move to their owner. Run this in the folder of the repository:

```bash
# Windows
move VizEngine\assets Sandbox\assets

# Linux
mv VizEngine/assets Sandbox/assets
```

> [!NOTE]
> If you added the samples as a submodule in **Chapter 11**, Git has to know the new place. Write `git mv` instead of `move` or `mv`.

**Create `Sandbox/Sandbox.vizproject`:**

```json
{
  "name": "Sandbox",
  "assets": "assets"
}
```

The ending is our own invention, the content is JSON. The path of the assets starts at the project file, so this is `Sandbox/assets`. In the code, nothing changes: `assets/` is only the name for this folder, wherever it is.

### CMake writes the paths file

**Update `VizEngine/CMakeLists.txt`:**

```diff
         $<$<PLATFORM_ID:Windows>:opengl32>
         $<$<PLATFORM_ID:Linux>:GL>
 )
+
+# =============================================================================
+# Projects (Chapter 55)
+# =============================================================================
+# Writes <program>.paths.json next to a program. It says where the engine and the project are,
+# so the program finds its files from any working directory
+function(vizpsyche_add_project target project_file)
+    get_filename_component(project_file "${project_file}" ABSOLUTE)
+    if(NOT EXISTS "${project_file}")
+        message(FATAL_ERROR "There is no project file ${project_file}")
+    endif()
+    file(GENERATE
+        OUTPUT "$<TARGET_FILE_DIR:${target}>/$<TARGET_FILE_BASE_NAME:${target}>.paths.json"
+        CONTENT "{
+  \"engine\": \"${CMAKE_CURRENT_FUNCTION_LIST_DIR}/src/resources\",
+  \"project\": \"${project_file}\"
+}
+")
+endfunction()
```

**A function in CMake** is known everywhere after it was read, also in other folders. That is why the engine can define it and the Sandbox can call it.

**`CMAKE_CURRENT_FUNCTION_LIST_DIR`** is the folder of the file that contains the *function*. The similar `CMAKE_CURRENT_LIST_DIR` would be the folder of the file that calls it.

**`file(GENERATE)`** writes the file at the end of the configure step. Only then does CMake know the folder of the program. In Visual Studio there is one for each build type, and so it writes one paths file for each.

Now the copies can go. Almost the whole file consisted of them:

**Replace `Sandbox/CMakeLists.txt`:**

```cmake
project(Sandbox)

set(SANDBOX_SOURCES src/SandboxApp.cpp)

add_executable(Sandbox ${SANDBOX_SOURCES})

target_link_libraries(Sandbox PRIVATE VizEngine)

if(MSVC)
    target_compile_options(Sandbox PRIVATE /W4 /utf-8 /Zc:preprocessor)
else()
    target_compile_options(Sandbox PRIVATE -Wall -Wextra -Wpedantic)
endif()

# Start in the executable's folder when debugging in Visual Studio
set_target_properties(Sandbox PROPERTIES
    VS_DEBUGGER_WORKING_DIRECTORY "$<TARGET_FILE_DIR:Sandbox>"
)

# The program reads the source folders, so nothing has to be copied (Chapter 55)
vizpsyche_add_project(Sandbox Sandbox.vizproject)
```

### The loaders ask Paths

There are only three classes that open files: `Shader`, `Texture` and `Model`.

**Update `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```diff
 // Chapter 47: Deferred Rendering — #include "file" pastes a shared GLSL file.
+// Chapter 55: Projects and Paths — paths begin with resources/ or assets/, also in #include.

 #pragma once
```

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
 #include "ErrorHandling.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Paths.h"
 #include <stdexcept>
...
     ShaderPrograms Shader::ShaderParser(const std::string& shaderFile)
     {
-        std::ifstream file(shaderFile);
+        const std::filesystem::path filePath = Paths::Resolve(shaderFile);  // Chapter 55
+        std::ifstream file(filePath);
         if (!file.is_open())
         {
-            VP_CORE_ERROR("Failed to open shader: {}", shaderFile);
+            VP_CORE_ERROR("Failed to open shader: {} ({})", shaderFile, Paths::ToUtf8(filePath));
             return {};
         }
...
             else if (line.rfind("#include", 0) == 0)
             {
-                // Chapter 47: #include "file", relative to this file. Not nested
+                // Chapter 47: #include "file", relative to this file. Not nested.
+                // Chapter 55: or with resources/ or assets/, so that a project can include files of the engine
                 const size_t open = line.find('"');
                 const size_t close = line.rfind('"');
                 const std::string name = (open < close) ? line.substr(open + 1, close - open - 1) : "";
                 const size_t slash = shaderFile.find_last_of("/\\");
-                const std::string path = (slash == std::string::npos ? "" : shaderFile.substr(0, slash + 1)) + name;
+                const std::string folder = slash == std::string::npos ? "" : shaderFile.substr(0, slash + 1);
+                const std::string path = Paths::HasRoot(name) ? name : folder + name;

-                std::ifstream included(path, std::ios::binary);
+                std::ifstream included(Paths::Resolve(path), std::ios::binary);
                 if (name.empty() || !included)
```

A project can have shaders of its own, in its assets. If they want our lighting, `#include "pbr_lighting.glsl"` does not work, because that looks next to the shader of the project. `#include "resources/shaders/pbr_lighting.glsl"` does.

The messages now contain both names. The short one is what the code says, the long one is where we looked. If they do not fit together, you see at once why.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
 // Chapter 54: Debug and Release Builds — SetName added.
+// Chapter 55: Projects and Paths — paths begin with resources/ or assets/.

 #pragma once
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
 #include "ErrorHandling.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Paths.h"
 #include "stb_image.h"
...
           m_Width(0), m_Height(0), m_BPP(0)
     {
+        const std::string file = Paths::ToUtf8(Paths::Resolve(path));  // Chapter 55
+
         // Flip texture vertically (OpenGL expects bottom-left origin)
         stbi_set_flip_vertically_on_load(1);
         
         // Load image (force 4 channels - RGBA)
-        unsigned char* pixels = stbi_load(path.c_str(), &m_Width, &m_Height, &m_BPP, 4);
+        unsigned char* pixels = stbi_load(file.c_str(), &m_Width, &m_Height, &m_BPP, 4);
...
         if (!pixels)
         {
-            VP_CORE_ERROR("Failed to load texture: {}", path);
+            VP_CORE_ERROR("Failed to load texture: {} ({})", path, file);
             return;
         }
...
         int width = 0, height = 0, channels = 0;
+        const std::string file = Paths::ToUtf8(Paths::Resolve(filepath));  // Chapter 55

         // stb_image loads the top row first, OpenGL expects the bottom row first
         stbi_set_flip_vertically_on_load(1);
-        float* data = stbi_loadf(filepath.c_str(), &width, &height, &channels, 3);  // Floating-point data, always RGB
+        float* data = stbi_loadf(file.c_str(), &width, &height, &channels, 3);  // Floating-point data, always RGB
         stbi_set_flip_vertically_on_load(0);

         if (!data)
         {
-            VP_CORE_ERROR("Failed to load HDR texture: {}", filepath);
+            VP_CORE_ERROR("Failed to load HDR texture: {} ({})", filepath, file);
             return nullptr;
         }
```

stb_image opens a file with a `std::string`. On Windows we have to tell it that the string is UTF-8:

**Update `VizEngine/vendor/stb_image/stb_image.cpp`:**

```diff
 #define STB_IMAGE_IMPLEMENTATION
+#define STBI_WINDOWS_UTF8  // Chapter 55: file names are UTF-8, as in the rest of the engine
 #include "stb_image.h"
```

tinygltf expects UTF-8 already.

**Update `VizEngine/src/VizEngine/Core/Model.h`:**

```diff
 // Chapter 53: Systems Architecture — nodes: which mesh belongs where.
+// Chapter 55: Projects and Paths — paths begin with assets/.

 #pragma once
```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
 #include "Model.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Paths.h"

 #define TINYGLTF_NO_INCLUDE_STB_IMAGE
...
     // File path utilities
     //==========================================================================
-    static std::string GetDirectory(const std::string& filepath)
-    {
-        return std::filesystem::path(filepath).parent_path().string();
-    }
-
     static std::string GetFilename(const std::string& filepath)
...
             , m_FilePath(filepath)
-            , m_Directory(GetDirectory(filepath))
+            , m_Directory(Paths::ToUtf8(Paths::Resolve(filepath).parent_path()))  // Chapter 55
...
         VP_CORE_INFO("Loading model: {}", filepath);

-        if (!std::filesystem::exists(filepath))
+        const std::filesystem::path path = Paths::Resolve(filepath);  // Chapter 55
+        const std::string file = Paths::ToUtf8(path);
+        if (!std::filesystem::exists(path))
         {
-            VP_CORE_ERROR("Model file not found: {}", filepath);
+            VP_CORE_ERROR("Model file not found: {} ({})", filepath, file);
...
         if (EndsWith(filepath, ".glb"))
-            success = loader.LoadBinaryFromFile(&gltfModel, &err, &warn, filepath);
+            success = loader.LoadBinaryFromFile(&gltfModel, &err, &warn, file);
         else if (EndsWith(filepath, ".gltf"))
-            success = loader.LoadASCIIFromFile(&gltfModel, &err, &warn, filepath);
+            success = loader.LoadASCIIFromFile(&gltfModel, &err, &warn, file);
```

`m_FilePath` keeps the short name, because it is the label of the textures in RenderDoc (**Chapter 54**). `m_Directory` becomes the real folder: the images of a `.gltf` file are next to it, and `Model` gives their paths directly to stb_image.

### Before everything else

**Update `VizEngine/src/VizEngine/EntryPoint.h`:**

```diff
 // Chapter 54: Debug and Release Builds — exit code, log file.
+// Chapter 55: Projects and Paths — finds the folders before anything else.

 #pragma once

 #include <memory>
 #include <utility>

 #include "Engine.h"
 #include "Application.h"  // For CreateApplication declaration
 #include "Log.h"
+#include "Core/Paths.h"

 int main()
 {
+	const std::string pathError = VizEngine::Paths::Init();
 	VizEngine::Log::Init("VizPsyche.log");
+	if (!pathError.empty())
+	{
+		VP_CORE_CRITICAL("{}", pathError);
+		return 1;
+	}

 	VizEngine::EngineConfig config;
```

Without shaders there is no picture, so this error ends the program. The exit code from **Chapter 54** says so to a script.

Build, and delete the old copies. Nobody reads them any more, and they would only confuse you:

```bash
# Windows
cmake -B build
cmake --build build --config Debug
rmdir /s /q build\bin\Debug\resources build\bin\Debug\assets
build\bin\Debug\Sandbox.exe

# Linux
cmake -B build
cmake --build build
rm -r build/bin/resources build/bin/assets
./build/bin/Sandbox
```

The Sandbox starts from the folder of the repository. Look into your folder: `VizPsyche.log` and `imgui.ini` are there now. They are next.

---

## Step 3: The Folder of the User

**Update `VizEngine/src/VizEngine/EntryPoint.h`:**

```diff
 int main()
 {
+	// The log file is in the user folder, so the folders come first and report their error afterwards
 	const std::string pathError = VizEngine::Paths::Init();
-	VizEngine::Log::Init("VizPsyche.log");
+	const std::filesystem::path logFile = VizEngine::Paths::GetUserFile(".log");
+	VizEngine::Log::Init(logFile);
 	if (!pathError.empty())
 	{
 		VP_CORE_CRITICAL("{}", pathError);
 		return 1;
 	}

+	if (logFile.empty())
+		VP_CORE_WARN("No user folder: the program cannot keep a log or the places of its windows");
+	else
+		VP_CORE_INFO("Log file: {}", VizEngine::Paths::ToUtf8(logFile));
+
 	VizEngine::EngineConfig config;
```

The folder is hidden on both systems, so the program says where it is. The file has the name of the program, `Sandbox.log`. Two programs can open the same project, and they should not write into one log.

A missing folder is only a warning. The program can do its work without it.

**Update `VizEngine/src/VizEngine/Log.h`:**

```diff
 // Chapter 54: Debug and Release Builds — assertions follow VP_DEBUG_BUILD. Log file.
+// Chapter 55: Projects and Paths — the log file can be in any folder.

 #pragma once

+#include <filesystem>
 #include <memory>
...
-        static void Init(const std::string& file = "");
+        static void Init(const std::filesystem::path& file = {});
```

**Update `VizEngine/src/VizEngine/Log.cpp`:**

```diff
-    void Log::Init(const std::string& file)
+    void Log::Init(const std::filesystem::path& file)
     {
...
                 // Every start begins a new file and keeps the two before it. So does a file of 5 MB
-                sinks.push_back(std::make_shared<spdlog::sinks::rotating_file_sink_mt>(file, 5 * 1024 * 1024, 2, true));
+                // native(): the characters that the system uses for names, char or wchar_t
+                sinks.push_back(std::make_shared<spdlog::sinks::rotating_file_sink_mt>(file.native(), 5 * 1024 * 1024, 2, true));
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     PUBLIC
         $<$<PLATFORM_ID:Windows>:VP_PLATFORM_WINDOWS>
+        # Lets spdlog open files whose names are not ASCII (Chapter 55)
+        $<$<PLATFORM_ID:Windows>:SPDLOG_WCHAR_FILENAMES>
     PRIVATE
         VP_BUILD_DLL
```

Windows stores names in `wchar_t`, Linux in `char`. `native()` returns the one of the system, and with `SPDLOG_WCHAR_FILENAMES` spdlog takes the same. The definition is `PUBLIC`, because `Log.h` includes spdlog: the engine and the programs that use it must agree on this type.

Now ImGui:

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 // Chapter 50: Render Path Comparison — default window places, overlay and sections added.
+// Chapter 55: Projects and Paths — imgui.ini is in the user folder.

 #pragma once
...
-		// Place and size of the next window at its first start. After that, imgui.ini remembers them
+		// Place and size of the next window at its first start. After that, the .imgui.ini file remembers them
...
 		void Init(GLFWwindow* window);
 		void Shutdown();
+
+		std::string m_IniFile;  // ImGui keeps only a pointer to it (Chapter 55)
 	};
 }
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 #include "UIManager.h"
+#include "VizEngine/Core/Paths.h"
 #include "VizEngine/Events/Event.h"
...
 		ImGui::CreateContext();
 		ImGui::StyleColorsDark();
+
+		// Without a user folder ImGui writes no file
+		m_IniFile = Paths::ToUtf8(Paths::GetUserFile(".imgui.ini"));
+		ImGui::GetIO().IniFilename = m_IniFile.empty() ? nullptr : m_IniFile.c_str();
+
 		ImGui_ImplGlfw_InitForOpenGL(window, true);
```

`IniFilename` is a plain pointer. ImGui reads it again whenever it saves, and for the last time when the program ends. A local string would be gone by then, so the string is a member.

Build and run. Your windows are back at their first places once, because ImGui starts with a new file. Delete `VizPsyche.log` and `imgui.ini` from the folders where they were.

---

## Step 4: A Project of Your Own

Nothing in `Paths` knows the Sandbox any more. So let us make a second program, in a folder *next to* the repository.

### An engine that can be included

A project includes the engine with `add_subdirectory()`. Then our main `CMakeLists.txt` is no longer the main one, and two things get in the way.

**Update `CMakeLists.txt`:**

```diff
 add_subdirectory(VizEngine/vendor/glfw)
 add_subdirectory(VizEngine)
-add_subdirectory(Sandbox)

-# Has to be in this file, or ctest does not find the tests from the build folder
-enable_testing()
-add_subdirectory(Tests)
+# A project in another folder includes this file, but wants only the engine (Chapter 55)
+if(PROJECT_IS_TOP_LEVEL)
+    add_subdirectory(Sandbox)
+
+    # Has to be in this file, or ctest does not find the tests from the build folder
+    enable_testing()
+    add_subdirectory(Tests)
+endif()

 # IDE Configuration
```

`PROJECT_IS_TOP_LEVEL` is a variable of CMake. It is true if somebody configures this folder directly.

The second problem is hidden, and whether you see it depends on your compiler:

**Update `VizEngine/CMakeLists.txt`:**

```diff
 # Compiler Warnings
 # =============================================================================
+# PUBLIC: our headers need C++20, so every program that uses them does too (Chapter 55)
+target_compile_features(VizEngine PUBLIC cxx_std_20)
+
 if(MSVC)
-    target_compile_options(VizEngine PRIVATE
-        /W4
-        /utf-8              # Required by spdlog
-        /Zc:preprocessor    # Required for __VA_OPT__ in Log.h
+    target_compile_options(VizEngine
+      PUBLIC
+        /utf-8              # Required by spdlog
+        /Zc:preprocessor    # Required for __VA_OPT__ in Log.h
+      PRIVATE
+        /W4
         /wd4251
         /wd4275
     )
```

`CMAKE_CXX_STANDARD` in our main file is only valid for the folders below it. A project outside gets the default of its compiler. A new GCC happens to use C++20, so everything works. With C++17, the default of Clang, the single line `#include <VizEngine.h>` gave more than 1000 errors when we tried it, and none of them says what is wrong.

`PUBLIC` means: this is needed to build the engine *and* everything that uses it. The include folders have worked like this since **Chapter 4**.

### The project

You need four files. Run this in the folder of the repository:

```bash
# Windows
mkdir ..\MyGame\src ..\MyGame\assets
copy Sandbox\assets\gltf-samples\Models\Duck\glTF-Binary\Duck.glb ..\MyGame\assets\

# Linux
mkdir -p ../MyGame/src ../MyGame/assets
cp Sandbox/assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb ../MyGame/assets/
```

**Create `../MyGame/MyGame.vizproject`:**

```json
{
  "name": "My Game",
  "assets": "assets"
}
```

**Create `../MyGame/CMakeLists.txt`:**

```cmake
cmake_minimum_required(VERSION 3.21)
project(MyGame LANGUAGES C CXX)

# The folder of the engine. Give it once: cmake -S . -B build -DVIZPSYCHE_DIR=<path to vis-psyche>
set(VIZPSYCHE_DIR "" CACHE PATH "Folder of the VizPsyche repository")

# On Windows, a program finds the engine library only in its own folder
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)

add_subdirectory(${VIZPSYCHE_DIR} vis-psyche)

add_executable(MyGame src/MyGame.cpp)
target_link_libraries(MyGame PRIVATE VizEngine)
vizpsyche_add_project(MyGame MyGame.vizproject)
```

The second argument of `add_subdirectory()` is a name for the folder inside of `build` where the engine is built. CMake asks for it if the source is outside of the project.

**Create `../MyGame/src/MyGame.cpp`:**

```cpp
// MyGame/src/MyGame.cpp

#include <VizEngine.h>

class MyGame : public VizEngine::Application
{
public:
	void OnCreate() override
	{
		auto& registry = m_Scene.GetRegistry();

		// The duck comes from the assets of this project
		if (auto duck = VizEngine::Model::LoadFromFile("assets/Duck.glb"))
			m_Duck = m_Scene.Add(*duck, "Duck");

		std::shared_ptr<VizEngine::Mesh> plane = VizEngine::Mesh::CreatePlane(20.0f, 5.0f);
		m_Scene.Add(plane, "Ground");

		auto& sun = registry.emplace<VizEngine::DirectionalLight>(m_Scene.Create("Sun"));
		sun.Direction = glm::vec3(-0.5f, -1.0f, 0.3f);
		sun.Diffuse = glm::vec3(4.0f);

		m_Camera = m_Scene.Create("Camera");
		registry.emplace<VizEngine::CameraLens>(m_Camera);
		auto& camera = registry.emplace<VizEngine::Transform>(m_Camera);
		camera.Position = glm::vec3(0.0f, 2.0f, -5.0f);
		camera.Rotation.x = 0.2f;

		// The shaders come from the engine
		auto shader = std::make_shared<VizEngine::Shader>("resources/shaders/defaultlit.shader");
		m_SceneRenderer = std::make_unique<VizEngine::SceneRenderer>(m_Width, m_Height);
		m_SceneRenderer->SetPBRMaterial(std::make_shared<VizEngine::PBRMaterial>(shader, "Scene"));
	}

	void OnUpdate(float deltaTime) override
	{
		if (m_Duck != entt::null)
			m_Scene.GetRegistry().get<VizEngine::Transform>(m_Duck).Rotation.y += 0.5f * deltaTime;
		m_Scene.UpdateWorldTransforms();
	}

	void OnRender() override
	{
		if (m_Width <= 0 || m_Height <= 0) return;

		VizEngine::Camera camera = m_Scene.GetCamera(m_Camera, static_cast<float>(m_Width) / m_Height);
		m_SceneRenderer->Render(m_Scene, camera, VizEngine::Engine::Get().GetRenderer());
	}

	void OnEvent(VizEngine::Event& e) override
	{
		VizEngine::EventDispatcher dispatcher(e);
		dispatcher.Dispatch<VizEngine::WindowResizeEvent>([this](VizEngine::WindowResizeEvent& event)
		{
			m_Width = event.GetWidth();
			m_Height = event.GetHeight();
			if (m_Width > 0 && m_Height > 0)
				m_SceneRenderer->OnResize(m_Width, m_Height);
			return false;
		});
	}

private:
	VizEngine::Scene m_Scene;
	std::unique_ptr<VizEngine::SceneRenderer> m_SceneRenderer;
	entt::entity m_Duck = entt::null;
	entt::entity m_Camera = entt::null;
	int m_Width = 1280;
	int m_Height = 720;
};

std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig& config)
{
	config.Title = "My Game";
	config.Width = 1280;
	config.Height = 720;
	return std::make_unique<MyGame>();
}
```

This is a Sandbox without everything that is not needed. There is no skybox and no image-based lighting, so the shadows are almost black. `m_Camera` has its place, and the ground is at height 0, where the duck stands.

```bash
# Windows
cd ..\MyGame
cmake -B build -DVIZPSYCHE_DIR=../VizPsyche
cmake --build build --config Debug
build\bin\Debug\MyGame.exe
cd ..\VizPsyche

# Linux
cd ../MyGame
cmake -B build -DVIZPSYCHE_DIR=../VizPsyche
cmake --build build
./build/bin/MyGame
cd ../VizPsyche
```

If your repository has another name, use that. The first build takes as long as the first build of the engine, because the project compiles a copy of it for itself.

![A yellow duck with a dark shadow on a light gray ground, in front of a dark background](../images/55-my-game.png)

The duck comes from the folder of the game, the shaders come from the engine. You can move `MyGame` to any other place. Delete its `build` folder first and give the new path of the engine.

---

## Build and Run

```bash
# Windows
cmake --build build --config Debug
build\bin\Debug\Sandbox.exe

# Linux
cmake --build build
./build/bin/Sandbox
```

### Check it

1. **Start it from the folder of the repository.** The picture is the same as in **Chapter 54**. On Linux, `grep` can pick the interesting lines from the output:

   ![Terminal: the Sandbox starts from the folder of the repository. Its output, reduced to lines with "Log file", "Duck" or "error", names the log file in the home folder and the model of the duck, and contains no errors](../images/55-start-after.png)

2. **Change a shader without a build.** Close the Sandbox and open `VizEngine/src/resources/shaders/tonemapping.shader`. Below the line `FragColor = vec4(srgbColor, 1.0);`, add:

   ```glsl
   FragColor.rgb = 1.0 - FragColor.rgb;
   ```

   Start the Sandbox again, without building:

   | Before | After |
   |---|---|
   | ![The scene of the Sandbox in its normal colors](../images/55-shader-before.png) | ![The same scene in inverted colors: a dark sky and a blue duck](../images/55-shader-after.png) |

   Remove the line again.
3. **Look into the folder of the user.** On Windows it is `%APPDATA%\VizPsyche`, on Linux `~/.local/share/VizPsyche`:

   ![Terminal: the folder VizPsyche contains the folders My Game and Sandbox, each with a log file and an imgui.ini file named after its program](../images/55-user-folder.png)

4. **Break the paths file.** Open `Sandbox.paths.json` next to the program and delete the first bracket. The Sandbox ends with one line that names the file. `cmake -B build` writes the file again.

---

## Limits of the Method

- **The build folder works only on your computer.** The paths file contains absolute paths. To give the program to somebody, you would have to put the resources and the assets next to it and write a paths file with relative paths. On Linux, the program also remembers where the library of the engine was built, and does not look for it in its own folder.
- **Two projects with the same name share one folder of the user.** So do the debug and the release build of one project, and their logs replace each other.
- **Every project builds the whole engine again.**
- **A shader is read once, at the start.** You see a change without a build, but not without a new start.
- **Windows and special characters.** We wrote the code for names such as `Jörg` by the documentation of the libraries, and we tried it on Linux, and with programs for Windows in Wine. We have not tried a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `There is no file .../Sandbox.paths.json` | The program was copied to another folder without this file, or renamed | Copy the file too. It must have the name of the program |
| `No shaders of the engine in ...` | The repository was moved | Delete the folder `build` and run CMake again |
| `"Duck.glb" must begin with resources/ or assets/` | The path has no owner | Write `assets/Duck.glb` |
| A model is not found on Linux, but on Windows it is | `duck.glb` and `Duck.glb` are the same name on Windows | Write the name exactly as it is on the disk |
| A change in `build/bin/resources` has no effect | An old copy that nobody reads | Delete it. Change the file in `VizEngine/src/resources` |
| Hundreds of errors in the headers of the engine | The program does not use C++20 | Check `target_compile_features(VizEngine PUBLIC cxx_std_20)` |
| `Unknown CMake command "vizpsyche_add_project"` | It is called before the engine is included | Put `add_subdirectory()` of the engine first |
| MyGame does not start on Windows: `VizEngine.dll` is missing | The program and the library are in different folders | Set `CMAKE_RUNTIME_OUTPUT_DIRECTORY` before `add_subdirectory()` |
| The names of the ImGui file are garbage | `IniFilename` points to a string that is gone | Keep the string in a member |

---

## Milestone

**Chapter 55 Complete — Projects and Paths**

At this point, your engine has:

**An owner for every file**: `resources/` is the engine, `assets/` is the project, and what the program writes belongs to the user.

**A program that starts from everywhere**, because it looks for itself and not for the working directory.

**No more copies.** A changed shader is there at the next start.

**Projects outside of the repository**, with their own code and assets.

**Five more tests**, most of them for files that are broken.

---

## Exercises

1. **Give it to somebody.** Do by hand what the first limit describes: a folder with the program, the library of the engine, `resources`, the project file with its assets, and a paths file with relative paths. On Linux, start it with `LD_LIBRARY_PATH=. ./Sandbox`. *Check:* rename the folder of the repository for a moment, and start your copy. Write down each file that you forgot. It is the list for a script.
2. **Two builds, two logs.** Let the debug build and the release build of a project keep separate files in the folder of the user. *Check:* start both at the same time. Each one has a log of its own, and the places of the windows do not influence each other.

---

## What's Next

The program has a place to keep things now, but it keeps only a log and the places of its windows. The size of the window, VSync and the quality of the effects are still numbers in the code.

**Chapter 55b: Settings and Quality Levels** saves them, and deals with people who edit the file by hand.

> **Next:** [Chapter 55b: Settings and Quality Levels](55b_SettingsAndQualityLevels.md)

> **Previous:** [Chapter 54: Debug and Release Builds](54_DebugAndReleaseBuilds.md)

> **Index:** [Table of Contents](INDEX.md)
