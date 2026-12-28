\newpage

# Chapter 66d: The Game as a Library

MyGame is a small program with a `main()`, a window title and a duck. Only the duck is the game. In this chapter, we take the program away. The game becomes a library, and one program, the *player*, can start it and every other game. That part is easy. The difficult part comes at the end: when the library goes, nothing in the engine may still belong to it.

---

## Introduction

Open `MyGame.cpp` from **Chapter 65b**. It is short already, but look at what is in it:

```cpp
struct Spin { ... };                                   // The game

class MyGame : public VizEngine::Application           // The program
{
	void OnCreate() override
	{
		VizEngine::ComponentRegistry::Register<Spin>(...);              // The game
		VizEngine::Engine::Get().GetSceneRuntime().AddSystem(...);      // The game
	}
};

std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(...)  // The program
{
	config.Title = "My Game";
	config.Width = 1280;
	config.Height = 720;
	return std::make_unique<MyGame>();
}
```

And there is one more thing that you do not see. `VizEngine.h` includes `EntryPoint.h`, and in there is `main()`. So the game is compiled into its own program. Nobody else can run it. If another program wants to show this duck, it needs a copy of `Spin`.

What does the game really have to say? "I have a component `Spin`, and a system that turns things." That is one function. Everything else would be the same in each game.

**This chapter's solution**: the game is a library with this one function. A program called `Player` opens the library, calls the function, and does the rest. MyGame then has no `main()`, no application class and no window.

The Sandbox stays as it is, one program with everything inside. The barrier and the switch from the last chapters stay in it too. We try the new way with MyGame, because it is small.

---

## What We're Building

| Class / File | Description |
|---|---|
| **EntryPoint.h** update | No longer a part of `VizEngine.h`. Takes the paths file as an argument. |
| **GameLibrary** | Opens the library of a game, checks it, calls its function, and unloads it without a trace. |
| **VP_GAME()** | The macro with which a game writes its one function. |
| **Player** | A program of a few lines. It starts any game. |
| **vizpsyche_add_game()** | The CMake function that builds a game as a library. |
| **Paths** update | The paths file also says where the library of the game is. |
| **ComponentRegistry**, **Messages**, **Scene** update | They can forget what has come from a game. |
| **MyGame** | A library with a system, and a duck that jumps. |
| **GameLibraryTests.cpp** | Six tests, with two small games of their own. A seventh is for `Paths`. |

---

## Background

### What is a library, while the program runs?

Our engine has been a *shared library* since **Chapter 4**: `VizEngine.dll` on Windows, `libVizEngine.so` on Linux. When you start the Sandbox, the system sees that it needs this file, and loads it before `main()` begins. When `main()` ends, the library goes with the program. You never had to think about it.

But what does "load" mean? The library is a file with machine code. The system puts this code into the memory of the program, at some free place. This is called *mapping*. From then on, each function of the library has an address, like every other function. A call is a jump to this address.

A program can also do this itself, in the middle of its life:

| | Linux | Windows |
|---|---|---|
| Open a library | `dlopen()` | `LoadLibraryW()` |
| Find the address of a function by its name | `dlsym()` | `GetProcAddress()` |
| Close the library | `dlclose()` | `FreeLibrary()` |

And after closing? The place in memory is free again. The code is not there any more.

### Try it

These are two small files without our engine. This version is for Linux. If you like, write them into a folder outside of the project. The first one is the library, `game.cpp`:

```cpp
extern "C" const char* Hello() { return "Hello from the library"; }
```

The second one is the program, `host.cpp`:

```cpp
#include <dlfcn.h>
#include <iostream>

int main()
{
	void* library = dlopen("./game.so", RTLD_NOW);
	const auto hello = reinterpret_cast<const char* (*)()>(dlsym(library, "Hello"));
	std::cout << "Hello() is at " << reinterpret_cast<void*>(hello) << std::endl;
	std::cout << hello() << std::endl;

	dlclose(library);
	std::cout << "Hello() is still at " << reinterpret_cast<void*>(hello) << std::endl;
	std::cout << hello() << std::endl;
}
```

Build both with `g++ -shared -fPIC game.cpp -o game.so` and `g++ host.cpp -o host`, and start it with `./host`. It prints something like this:

```
Hello() is at 0x7fa363998109
Hello from the library
Hello() is still at 0x7fa363998109
Segmentation fault (core dumped)
```

Look at the third line. **The variable `hello` has not changed.** It is only a number, and nobody tells it that the library has gone. The number still says where the function *was*. The next call jumps there, finds nothing, and the program ends.

That is the whole problem of this chapter. It looks silly in twenty lines, because you see the mistake. In an engine, the same number is in many places, and most of them are hard to see.

### Where the engine keeps addresses

Think of what a game gives to the engine:

| What the game does | What the engine keeps |
|---|---|
| `AddSystem("Spin", ...)` | A `std::function`. Its code is in the library, and so is the code that destroys it |
| `Register<Spin>("Spin")` | Functions that add, copy, draw and remove a `Spin` |
| `Register<Hop>("Hop")`, a behaviour | Objects with a table of virtual functions. The table is in the library |
| A coroutine that waits | The address where it goes on |
| A message with a name | A function that sends it |
| `scene.GetRegistry().view<Spin>()` | EnTT makes a list for all `Spin` components. The list has virtual functions too |
| `std::make_shared<Material>()` | A pointer that knows which function deletes the material |

If one of them is left when the library goes, the program crashes. Not at once, but at the moment when somebody uses it. Often that is the end of the program, when everything is destroyed. So this is the idea to keep:

> **What the library has given to the engine must be gone before the library is.**

```mermaid
flowchart LR
    A["Open the library"] --> B["Does it fit?"]
    B --> C["Call the function<br/>of the game"]
    C --> D["Frames"]
    D --> E["Remove everything<br/>that is from the game"]
    E --> F["Close the library"]
```

---

## Step 1: main() Leaves VizEngine.h

A game includes `VizEngine.h`. As long as this file brings a `main()`, there is one in every game. So it has to go.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Events/KeyEvent.h"
 #include "VizEngine/Events/MouseEvent.h"

-// Entry point (must be last)
-#include "VizEngine/EntryPoint.h"
+// Not here: VizEngine/EntryPoint.h. It contains main(), and only a program needs that (Chapter 66d)
```

A program now includes `EntryPoint.h` itself, in exactly one file. The Sandbox is a program:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 // Sandbox/src/SandboxApp.cpp

 #include <VizEngine.h>
+#include <VizEngine/EntryPoint.h>  // main() (Chapter 66d)
 #include <VizEngine/OpenGL/Commons.h>
 #include <VizEngine/OpenGL/Texture3D.h>
 #include <VizEngine/OpenGL/GPUTimer.h>
```

Leave this line out, and the compiler has nothing to complain about. Only the linker does, because it cannot find the start of the program. On Linux it says ``undefined reference to `main'``.

Build the Sandbox, and it runs as before. MyGame gives you exactly this error now. Leave it alone until Step 5.

---

## Step 2: What a Game Exports

Our program will look for a function in the library by its name. For that, we need a name, and we need to be sure that the two sides understand each other.

**Create `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```cpp
// VizEngine/src/VizEngine/Core/GameLibrary.h
// Chapter 66d: The Game as a Library — loads the code of a game, and unloads it without a trace.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/SceneRuntime.h"

// Engine and game only fit together if all of this is the same: the size of a std::string or of a Scene depends on it
#if defined(__clang__)
	#define VP_COMPILER __VERSION__  // Contains the word Clang
#elif defined(__GNUC__)
	#define VP_COMPILER "GCC " __VERSION__
#else
	#define VP_TEXT_OF(value) #value
	#define VP_TEXT(value) VP_TEXT_OF(value)
	#define VP_COMPILER "MSVC " VP_TEXT(_MSC_FULL_VER)
#endif
#ifdef VP_DEBUG_BUILD
	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION ", " VP_COMPILER ", Debug"
#else
	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION ", " VP_COMPILER ", Release"
#endif

// Not VizEngine_API: that one says "import" in a game on Windows
#ifdef VP_PLATFORM_WINDOWS
	#define VP_GAME_EXPORT __declspec(dllexport)
#else
	#define VP_GAME_EXPORT __attribute__((visibility("default")))
#endif

/**
 * The start of a game that is a library. Write it once, as a function that adds components, messages and systems:
 *   VP_GAME(VizEngine::SceneRuntime& runtime) { runtime.AddSystem(...); }
 * There is none for the end, because the engine removes everything itself.
 */
#define VP_GAME(parameter) \
	extern "C" VP_GAME_EXPORT const char* VizPsycheGameBuild() { return VP_GAME_BUILD; } \
	extern "C" VP_GAME_EXPORT void VizPsycheGame(parameter)
```

With this, a game writes `VP_GAME(VizEngine::SceneRuntime& runtime) { ... }`. The macro turns it into two functions. The second one is the function of the game. The first one returns a text, and we come to it soon.

**`extern "C"`**: C++ allows several functions with the same name and different parameters. So the compiler puts the types of the parameters into the name that the linker sees. Our function would be called about like this:

```
_Z13VizPsycheGameRN9VizEngine12SceneRuntimeE
```

Each compiler does this in its own way. `extern "C"` turns it off, as in the language C, and then the function is simply called `VizPsycheGame`. That is a name we can look for. The price is that there can be only one function with this name in a library.

**`VP_GAME_EXPORT`**: a library does not show all its functions to the outside. This one has to be visible. Why do we not take `VizEngine_API`, which does the same? Because it means two things on Windows: "export" while we build the engine, and "import" for everybody else. A game is somebody else, so it would say the wrong word.

### Do the two fit together?

`VizPsycheGame()` gets a `SceneRuntime&`. The game uses it with the header that it was compiled with, and the engine with its own. If the two are different, one side looks for a field at a place where the other side has something else. There is no error message. There are only strange values, and at some point a crash.

It does not even need a change in our code. A debug build of Visual Studio has a larger `std::vector` than a release build. Another version of the compiler can have another `std::string`.

So the game carries a text that says how it was built, for example:

```
engine 1.0.0, GCC 16.2.1 20261122, Debug
```

`VP_GAME_BUILD` is a macro, so each side gets the text at the moment when *it* is compiled. The engine compares the two before it calls anything else. The function for the text has no parameters and returns a plain `const char*`. That works between any two compilers.

**`VP_TEXT` and `VP_TEXT_OF`** look as if one were enough. `#value` makes a text from what is written there, without looking what it means. `VP_TEXT_OF(_MSC_FULL_VER)` would give the text `_MSC_FULL_VER`. The detour through a second macro makes the compiler put in the number first.

**This check does not see everything.** If you change a header of the engine and build only the engine, the text stays the same. A compiler option such as a sanitizer is not in it either.

The version of the engine is in the main `CMakeLists.txt`, in the line with `project()`. CMake gives it to the code:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/JsonFiles.h
     src/VizEngine/Core/SceneFile.h
     src/VizEngine/Core/SceneRuntime.h
+    src/VizEngine/Core/GameLibrary.h
     src/VizEngine/Core/Prefab.h
 src/VizEngine/Engine.h
     # Events headers
...
         $<$<PLATFORM_ID:Windows>:VP_PLATFORM_WINDOWS>
         # Lets spdlog open files whose names are not ASCII (Chapter 55)
         $<$<PLATFORM_ID:Windows>:SPDLOG_WCHAR_FILENAMES>
+        VP_ENGINE_VERSION="${VizPsyche_VERSION}"  # A game has to have the same (Chapter 66d)
     PRIVATE
         VP_BUILD_DLL
         _CRT_SECURE_NO_WARNINGS
```

It is `PUBLIC`, because the game needs it too, and it has to be the same.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneFile.h"
 #include "VizEngine/Core/SceneRuntime.h"
+#include "VizEngine/Core/GameLibrary.h"
 #include "VizEngine/Core/Prefab.h"
 #include "VizEngine/Core/Bounds.h"
 #include "VizEngine/Core/Mesh.h"
```

---

## Step 3: Loading

Now the class that opens such a library.

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff

 #include "VizEngine/Core.h"
 #include "VizEngine/Core/SceneRuntime.h"
+#include <filesystem>

 // Engine and game only fit together if all of this is the same: the size of a std::string or of a Scene depends on it
 #if defined(__clang__)
...
 #define VP_GAME(parameter) \
 	extern "C" VP_GAME_EXPORT const char* VizPsycheGameBuild() { return VP_GAME_BUILD; } \
 	extern "C" VP_GAME_EXPORT void VizPsycheGame(parameter)
+
+namespace VizEngine
+{
+	/**
+	 * The library of the game (Chapter 66d). The engine loads the one that the paths file names.
+	 */
+	class VizEngine_API GameLibrary
+	{
+	public:
+		explicit GameLibrary(SceneRuntime& runtime) : m_Runtime(runtime) {}
+		~GameLibrary() { Unload(); }
+
+		GameLibrary(const GameLibrary&) = delete;
+		GameLibrary& operator=(const GameLibrary&) = delete;
+
+		/**
+		 * Unload the old one, open this file, and call its VP_GAME(). Between two frames, and before a scene is loaded.
+		 * @return False if the file is missing, is no game, was built in another way, or if its function has thrown.
+		 * Then nothing of it is left, and the log says why
+		 */
+		bool Load(const std::filesystem::path& file);
+
+		/** Close the library. */
+		void Unload();
+
+		bool IsLoaded() const { return m_Library != nullptr; }
+
+	private:
+		SceneRuntime& m_Runtime;
+		std::filesystem::path m_File;
+		void* m_Library = nullptr;  // The name that the system has given it
+	};
+}
```

The class does not need OpenGL or a window. So we can test it later.

**Create `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/GameLibrary.cpp

#include "GameLibrary.h"
#include "ComponentRegistry.h"
#include "Paths.h"
#include "VizEngine/Log.h"

#include <exception>
#include <string>

#ifdef _WIN32
	#include <windows.h>
	#include <system_error>
#else
	#include <dlfcn.h>
#endif

namespace fs = std::filesystem;

namespace VizEngine
{
	// ----- What is different on each system -----

#ifdef _WIN32
	static void* OpenLibrary(const fs::path& file)
	{
		SetThreadErrorMode(SEM_FAILCRITICALERRORS, nullptr);  // No message box for a broken file
		return LoadLibraryW(file.c_str());
	}
	static std::string GetLibraryError()
	{
		const DWORD error = GetLastError();
		return "error " + std::to_string(error) + ", " + std::system_category().message(static_cast<int>(error));
	}
	static void* FindFunction(void* library, const char* name)
	{
		return reinterpret_cast<void*>(GetProcAddress(static_cast<HMODULE>(library), name));
	}
	static void CloseLibrary(void* library) { FreeLibrary(static_cast<HMODULE>(library)); }
#else
	static void* OpenLibrary(const fs::path& file)
	{
		// NOW: if a function is missing, we hear it here, and not in the middle of the game.
		// LOCAL: nobody else uses its functions by accident
		return dlopen(file.c_str(), RTLD_NOW | RTLD_LOCAL);
	}
	static std::string GetLibraryError()
	{
		const char* error = dlerror();
		return error ? error : "unknown error";
	}
	static void* FindFunction(void* library, const char* name) { return dlsym(library, name); }
	static void CloseLibrary(void* library) { dlclose(library); }
#endif
```

These are the three functions from the table, once for each system, with the same names for the rest of the file. In between is `GetLibraryError()`, because both systems tell us what is wrong.

**`RTLD_NOW`**: imagine a game that calls a function which exists nowhere. For a library, the linker on Linux does not complain. It thinks that somebody will bring the function later. With the other choice, `RTLD_LAZY`, the system looks for a function only when it is called for the first time. The game starts, you play for ten minutes, and then the program ends. With `RTLD_NOW`, the system looks for all of them while it loads. If one is missing, `dlopen()` fails, and we get its name.

**`RTLD_LOCAL`** keeps the functions of the game to itself. With `RTLD_GLOBAL`, a library that is loaded later could use a function of this one by accident, only because it has the same name.

**`SetThreadErrorMode()`**: for a broken file, Windows would open a message box and wait. We want an error in the log.

**Continue `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```cpp

	// ----- The same on all systems -----

	using GetBuildFunction = const char* (*)();
	using StartFunction = void (*)(SceneRuntime&);

	// Opens a library and looks whether it fits. Runs nothing of the game yet
	static void* OpenGame(const fs::path& file)
	{
		void* library = OpenLibrary(file);
		if (!library)
		{
			VP_CORE_ERROR("Cannot load the game {}: {}", Paths::ToUtf8(file), GetLibraryError());
			return nullptr;
		}

		const auto getBuild = reinterpret_cast<GetBuildFunction>(FindFunction(library, "VizPsycheGameBuild"));
		const std::string build = getBuild ? getBuild() : "";
		if (build == VP_GAME_BUILD && FindFunction(library, "VizPsycheGame")) return library;

		if (!getBuild)
			VP_CORE_ERROR("{} is not a game. It has no VP_GAME()", Paths::ToUtf8(file));
		else
			VP_CORE_ERROR("The game does not fit this program. Build both together again\n  Game:    {}\n  Program: {}", build, VP_GAME_BUILD);
		CloseLibrary(library);
		return nullptr;
	}
```

`dlsym()` returns a `void*`, an address without a type. `GetBuildFunction` and `StartFunction` say what is there. Nobody checks this. If the parameters in the macro and here were different, the call would simply go wrong.

There are three ways to fail: the file does not open, it opens but has no `VP_GAME()`, or it comes from another build. Each one has its own message. In none of them has a function of the game run, except for the one that returns the text.

**Why do we copy the text into a `std::string`?** `getBuild()` returns a pointer to letters inside the library. We compare them, close the library, and are not tempted to use the pointer afterwards. It is the first small case of our rule.

**Continue `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```cpp

	// Returns the text of an exception. The exception itself can belong to the library, so it has to be gone before
	template <typename Function>
	static std::string CallGame(const Function& function)
	{
		try
		{
			function();
			return "";
		}
		catch (const std::exception& e) { return std::string("Exception in the game: ") + e.what(); }
		catch (...) { return "Unknown exception in the game"; }
	}

	bool GameLibrary::Load(const fs::path& file)
	{
		Unload();

		m_File = fs::absolute(file);  // The system would look for a mere name in its own folders
		m_Library = OpenGame(m_File);
		if (!m_Library) return false;

		const auto start = reinterpret_cast<StartFunction>(FindFunction(m_Library, "VizPsycheGame"));
		const std::string error = CallGame([&] { start(m_Runtime); });
		if (!error.empty())
		{
			VP_CORE_ERROR("{}", error);
			Unload();
			return false;
		}

		ComponentRegistry::ConnectHooks(m_Runtime.GetScene().GetRegistry());
		VP_CORE_INFO("Game loaded: {}", Paths::ToUtf8(m_File));
		return true;
	}
```

**`CallGame()`** is the second case, and a sneaky one. The function of the game can throw an exception. Then we want to write its text to the log, and unload the library. The first idea would be this:

```cpp
	catch (const std::exception& e)
	{
		VP_CORE_ERROR("{}", e.what());
		Unload();   // The library goes
	}               // And here, the exception is destroyed
```

The exception can be of a class that only the game knows. Its destructor is in the library. It runs at the closing bracket of the `catch` block, and then the library is gone. So we copy the text, leave the `catch` block, and only then unload.

**`fs::absolute()`**: if you give only a file name to `dlopen()`, it looks in the folders of the system, and not in the one where you are.

**`ConnectHooks()`** is from **Chapter 65**. The game has registered new components, and some of them may want to know when one is removed.

**Continue `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```cpp

	void GameLibrary::Unload()
	{
		if (!m_Library) return;

		CloseLibrary(m_Library);
		m_Library = nullptr;
	}
}
```

`Unload()` closes the library. It does not remove anything before it, and you know already that this cannot be right. We leave it like this for a moment, because we want to see what happens.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/UUID.cpp
     src/VizEngine/Core/SceneFile.cpp
     src/VizEngine/Core/SceneRuntime.cpp
+    src/VizEngine/Core/GameLibrary.cpp
     src/VizEngine/Core/Prefab.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
...
 target_link_libraries(VizEngine
     PRIVATE
         glfw
+        ${CMAKE_DL_LIBS}  # dlopen() (Chapter 66d)
         $<$<PLATFORM_ID:Windows>:opengl32>
         $<$<PLATFORM_ID:Linux>:GL>
 )
```

**`CMAKE_DL_LIBS`** is the name of the library that contains `dlopen()`. On Windows it is empty, because there the functions belong to the system.

---

## Step 4: The Player

The player has to know which game it should start. We have a file that says where things are, the paths file from **Chapter 55**. It gets a third entry: the library.

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff
 // Chapter 55: Projects and Paths — finds the files of the engine, the project and the user.
 // Chapter 56: Asset Manager — Clean added.
 // Chapter 65: Scene Runtime — GetStartScene added.
+// Chapter 66d: The Game as a Library — GetGameLibrary added.

 #pragma once

...
 		/** The first scene of the project, such as "assets/scenes/sandbox.scene". Can be empty (Chapter 65). */
 		static const std::string& GetStartScene() { return s_StartScene; }

+		/** The library with the code of the game. Empty if the program contains its game itself (Chapter 66d). */
+		static const std::filesystem::path& GetGameLibrary() { return s_GameLibrary; }
+
 		/**
 		 * Text for the log and for libraries. On Windows, path.string() loses some characters.
 		 */
...
 		static std::filesystem::path s_Assets;
 		static std::string s_ProjectName;
 		static std::string s_StartScene;
+		static std::filesystem::path s_GameLibrary;
 		static std::string s_ProgramName;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 	fs::path Paths::s_Assets;
 	std::string Paths::s_ProjectName;
 	std::string Paths::s_StartScene;
+	fs::path Paths::s_GameLibrary;
 	std::string Paths::s_ProgramName;

 	// JSON files and our source code are UTF-8. A path made from a std::string is not, on Windows
...
 		if (file.empty())
 			file = program.parent_path() / FromUtf8(s_ProgramName + ".paths.json");

-		// The paths file: where is the engine, where is the project?
+		// The paths file: where is the engine, where is the project, where is the code of the game?
 		// Relative paths start at the file. An absolute path replaces everything before the slash
 		json paths;
 		std::string error = ReadObject(file, paths);
...
 			return error;
 		s_Resources = file.parent_path() / FromUtf8(ReadText(paths, "engine"));
 		const fs::path projectFile = file.parent_path() / FromUtf8(ReadText(paths, "project"));
+		const std::string library = ReadText(paths, "library");  // Chapter 66d
+		s_GameLibrary = library.empty() ? fs::path() : file.parent_path() / FromUtf8(library);

 		std::error_code ignored;
 		if (!fs::is_directory(s_Resources / "shaders", ignored))
```

A program without a library has an empty text there. An old paths file without this entry works too, because `ReadText()` returns an empty text if there is none.

`Paths::Init()` could take a file from the beginning, but only the tests have used that. Now `main()` does:

**Update `VizEngine/src/VizEngine/EntryPoint.h`:**

```diff
 // VizEngine/src/VizEngine/EntryPoint.h
 // Chapter 54: Debug and Release Builds — exit code, log file.
 // Chapter 55: Projects and Paths — finds the folders before anything else.
+// Chapter 66d: The Game as a Library — takes a paths file as argument. No longer a part of VizEngine.h.

 #pragma once

...
 #include "Log.h"
 #include "Core/Paths.h"

-int main()
+// Include this in one file of a program, and not in a game that is a library
+#ifdef VP_PLATFORM_WINDOWS
+int wmain(int argc, wchar_t** argv)  // In the char** of main(), some characters of a path would be lost
+#else
+int main(int argc, char** argv)
+#endif
 {
+	// Without an argument, it is the paths file next to the program (Chapter 66d)
+	std::filesystem::path pathsFile;
+	if (argc > 1) pathsFile = argv[1];
+
 	// The log file is in the user folder, so the folders come first and report their error afterwards
-	const std::string pathError = VizEngine::Paths::Init();
+	const std::string pathError = VizEngine::Paths::Init(pathsFile);
 	const std::filesystem::path logFile = VizEngine::Paths::GetUserFile(".log");
 	VizEngine::Log::Init(logFile);
 	if (!pathError.empty())
 	{
 		VP_CORE_CRITICAL("{}", pathError);
+		if (pathsFile.empty())
+			VP_CORE_INFO("To start a game, give its paths file: {} MyGame.paths.json", VizEngine::Paths::ToUtf8(argv[0]));
 		return 1;
 	}

```

So `Player MyGame.paths.json` starts MyGame. Without an argument, everything is as before, and the program looks for the file with its own name next to it. The Sandbox has one. The player does not, and then the log explains how to use it.

**`wmain()`**: on Windows, the arguments of `main()` lose some characters, as in **Chapter 55**. `wmain()` gets them as `wchar_t`, and a path can be made from both.

Now the engine opens the library:

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 65: Scene Runtime — owns the active scene and runs its systems.
 // Chapter 65b: The Engine Draws — owns the renderer of the window and draws the active scene.
 // Chapter 66: Behaviours — starts them before the fixed steps, and ends them before the application.
+// Chapter 66d: The Game as a Library — loads the game before the first scene, and unloads it after the last frame.

 #pragma once

...
 #include "Core/Settings.h"
 #include "Core/CPUTimer.h"
 #include "Core/GameClock.h"
+#include "Core/GameLibrary.h"
 #include "Core/InputActions.h"
 #include "Core/SceneRuntime.h"

...

 		// Not a pointer as above: an application can use it in its constructor, before Init() (Chapter 65)
 		SceneRuntime m_SceneRuntime;
+		GameLibrary m_Game{ m_SceneRuntime };  // Chapter 66d

 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 			appCreated = true;
 			ComponentRegistry::ConnectHooks(m_SceneRuntime.GetScene().GetRegistry());  // OnCreate() has registered its components

+			// Before the first scene, which needs the components of the game (Chapter 66d)
+			if (!Paths::GetGameLibrary().empty() && !m_Game.Load(Paths::GetGameLibrary()))
+				m_Running = success = false;  // The log says why
+
 			// The window can have another size than the application asked for, because of the settings
 			// file or a scaled display. So tell the real size once (Chapter 55b)
 			int width = 0, height = 0;
...
 		if (success)
 			SaveSettings(Paths::GetUserFile(".settings.json"), m_Settings);

+		m_Game.Unload();
+
 		// Before the application, because the systems use its members (Chapter 65)
 		m_SceneRuntime.Clear();

```

**Loading comes before the first frame**, because the first frame loads the first scene. This scene contains a `Spin`, and the component has to be known by then. It comes after `OnCreate()`, so that what the application has registered is there before the game. We will need this order.

**If the game does not load, the program ends** with exit code 1. A window with an unknown game in it helps nobody.

**Unloading comes after `OnDestroy()`** and before `app.reset()`. We could also leave it to the destructor of `GameLibrary`. But the engine is a static object, so its members are destroyed after the end of `main()`. That is late, and by then OpenGL is gone.

### The program

**Create `Player/src/Player.cpp`:**

```cpp
// Player/src/Player.cpp
// Chapter 66d: The Game as a Library — starts any game: Player MyGame.paths.json

#include <VizEngine.h>
#include <VizEngine/EntryPoint.h>  // main()

std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig& config)
{
	config.Title = Paths::GetProjectName();
	config.Width = 1280;
	config.Height = 720;
	return std::make_unique<Application>();  // Everything else comes from the library and the scene
}
```

`Application` has only empty functions. We did not have to make a class of our own for the first time. The title is the name of the project, because the player has no name for the game.

**Create `Player/CMakeLists.txt`:**

```cmake
project(Player)

# Starts any game that is a library (Chapter 66d). See vizpsyche_add_game()
add_executable(Player src/Player.cpp)
target_link_libraries(Player PRIVATE VizEngine)

if(MSVC)
    target_compile_options(Player PRIVATE /W4)
else()
    target_compile_options(Player PRIVATE -Wall -Wextra -Wpedantic)
endif()
```

**Update `CMakeLists.txt`:**

```diff
 # Subdirectories
 add_subdirectory(VizEngine/vendor/glfw)
 add_subdirectory(VizEngine)
+add_subdirectory(Player)  # Starts games that are libraries, also those of other folders (Chapter 66d)

 # A project in another folder includes this file, but wants only the engine (Chapter 55)
 if(PROJECT_IS_TOP_LEVEL)
```

It is above the `if`. So a project outside of the repository, such as MyGame, gets a player too. It has to be this way: **player and game must use the same engine library**, and MyGame compiles an engine of its own.

### A CMake function for games

**Update `VizEngine/CMakeLists.txt`:**

```diff
 # =============================================================================
 # Projects (Chapter 55)
 # =============================================================================
-# Writes <program>.paths.json next to a program. It says where the engine and the project are,
-# so the program finds its files from any working directory
-function(vizpsyche_add_project target project_file)
+# Writes a paths file. It says where the engine, the project and the library of the game are.
+# "library" is empty if the program contains its game itself (Chapter 66d)
+function(vizpsyche_write_paths file project_file library)
     get_filename_component(project_file "${project_file}" ABSOLUTE)
     if(NOT EXISTS "${project_file}")
         message(FATAL_ERROR "There is no project file ${project_file}")
     endif()
-    file(GENERATE
-        OUTPUT "$<TARGET_FILE_DIR:${target}>/$<TARGET_FILE_BASE_NAME:${target}>.paths.json"
-        CONTENT "{
+    file(GENERATE OUTPUT "${file}" CONTENT "{
   \"engine\": \"${CMAKE_CURRENT_FUNCTION_LIST_DIR}/src/resources\",
-  \"project\": \"${project_file}\"
+  \"project\": \"${project_file}\",
+  \"library\": \"${library}\"
 }
 ")
 endfunction()
+
+# For a program: <program>.paths.json next to it, so it finds its files from any working directory
+function(vizpsyche_add_project target project_file)
+    vizpsyche_write_paths("$<TARGET_FILE_DIR:${target}>/$<TARGET_FILE_BASE_NAME:${target}>.paths.json"
+        "${project_file}" "")
+endfunction()
+
+# For a game: a library that the player loads, and <game>.paths.json next to the player (Chapter 66d).
+# The source files come after the project file
+function(vizpsyche_add_game target project_file)
+    add_library(${target} MODULE ${ARGN})  # MODULE: nobody links it, a program loads it
+    target_link_libraries(${target} PRIVATE VizEngine)
+    add_dependencies(${target} Player)
+
+    # Without this, GCC marks some static variables in a way that keeps the library in memory forever
+    target_compile_options(${target} PRIVATE $<$<CXX_COMPILER_ID:GNU>:-fno-gnu-unique>)
+
+    # Without this, Visual Studio believes that an extern "C" function such as VP_GAME() never throws
+    if(MSVC)
+        target_compile_options(${target} PRIVATE /EHc-)
+    endif()
+
+    set(paths_file "$<TARGET_FILE_DIR:Player>/${target}.paths.json")
+    vizpsyche_write_paths("${paths_file}" "${project_file}" "$<TARGET_FILE:${target}>")
+
+    # What Visual Studio starts for this library
+    set_target_properties(${target} PROPERTIES
+        VS_DEBUGGER_COMMAND "$<TARGET_FILE:Player>"
+        VS_DEBUGGER_COMMAND_ARGUMENTS "\"${paths_file}\""
+    )
+endfunction()
```

The part that writes the file is now a function of its own, because two others need it. `vizpsyche_add_project()` does what it did before.

**`vizpsyche_add_game()`** makes the library itself. **`MODULE`** is a kind of library that is made for `dlopen()`. Nobody links to it. The other kind, `SHARED`, is for a library such as our engine. With `add_library()` inside of the function, nobody can choose the wrong one.

**The paths file has the name of the game**, and it is next to the player. Two games in the same build do not replace the file of each other.

**`add_dependencies()`**: nothing in the game uses the player, so CMake would not build it for you.

**`VS_DEBUGGER_COMMAND`** tells Visual Studio what to start for this library. Without it, it would try to start the library.

**`-fno-gnu-unique`** is only for GCC, and it is important. Some variables exist once in the whole program, such as `inline` variables, and static variables in templates. EnTT has many of them. In MyGame, there are about 50. GCC marks them in a special way, so that there is really only one, even if several libraries contain it. But a library with such a mark is never unloaded. `dlclose()` says that all is well, and does nothing. You will see in the next step why that would be bad.

**`/EHc-`** is only for Visual Studio. CMake compiles with `/EHsc` there, and the `c` stands for a promise: functions with `extern "C"` never throw. `VP_GAME()` is such a function, and it may throw, because the engine catches the exception. So we take the promise back.

Build the engine. There is a `Player` next to the Sandbox now. It has nothing to play yet.

---

## Step 5: MyGame Becomes a Library

Three lines of the build file become one:

**Update `../MyGame/CMakeLists.txt`:**

```diff

 add_subdirectory(${VIZPSYCHE_DIR} vis-psyche)

-add_executable(MyGame src/MyGame.cpp)
-target_link_libraries(MyGame PRIVATE VizEngine)
-vizpsyche_add_project(MyGame MyGame.vizproject)
+vizpsyche_add_game(MyGame MyGame.vizproject src/MyGame.cpp)
```

The code loses its program, and it gets something new. The duck can jump. It is a behaviour with a coroutine, from **Chapter 66** and **Chapter 66c**, so that the library has a bit more to give to the engine:

**Replace `../MyGame/src/MyGame.cpp`:**

```cpp
// MyGame/src/MyGame.cpp
// Chapter 65b: The engine draws. What is left is the game.
// Chapter 66d: The game is a library, and the player starts it.

#include <VizEngine.h>

// Turns an object around its vertical axis
struct Spin
{
	float Speed = 0.5f;  // Radians per second
};

// Jumps, waits, and jumps again
struct Hop : public VizEngine::Behaviour
{
	float Height = 0.5f;
	float Pause = 1.0f;  // Seconds between two jumps

	void OnStart() override { Run(HopForever()); }

	VizEngine::Task HopForever()
	{
		const float ground = Get<VizEngine::Transform>().Position.y;
		while (true)
		{
			co_await VizEngine::Seconds{ Pause };
			for (float time = 0.0f; time < 1.0f; time += static_cast<float>(VizEngine::GameClock::StepTime))
			{
				Get<VizEngine::Transform>().Position.y = ground + Height * 4.0f * time * (1.0f - time);
				co_await VizEngine::NextStep{};
			}
			Get<VizEngine::Transform>().Position.y = ground;
		}
	}
};

VP_GAME(VizEngine::SceneRuntime& runtime)
{
	VizEngine::ComponentRegistry::Register<Spin>("Spin")
		.Field("Speed", &Spin::Speed, { -3.0f, 3.0f });
	VizEngine::ComponentRegistry::Register<Hop>("Hop")
		.Field("Height", &Hop::Height, { 0.0f, 3.0f })
		.Field("Pause", &Hop::Pause, { 0.1f, 5.0f });

	runtime.AddSystem("Spin", VizEngine::Phase::Update, [](VizEngine::Scene& scene, float deltaTime)
		{
			for (auto [entity, transform, spin] : scene.GetRegistry().view<VizEngine::Transform, Spin>().each())
				transform.Rotation.y += spin.Speed * deltaTime;
		});
}
```

**`VP_GAME()`** is the whole start of the game. It does what `OnCreate()` has done, but there is no class around it. The runtime comes as a parameter.

**`HopForever()`** asks for the `Transform` again after each `co_await`, because of the rule from **Chapter 66c**. `4 * time * (1 - time)` is a curve that begins at 0, is 1 in the middle, and ends at 0.

The function has an endless loop, and nobody ever stops it. When the game ends, this coroutine is still waiting. Remember that.

**Update `../MyGame/assets/scenes/duck.scene`:**

```diff
           "Mesh": "assets/Duck.glb#mesh/0",
           "Material": "assets/Duck.glb#material/0"
         },
-        "Spin": { "Speed": 0.5 }
+        "Spin": { "Speed": 0.5 },
+        "Hop": {}
       }
     }
   ]
```

The braces are empty, so `Height` and `Pause` have the values from the class. The file `MyGame.vizproject` stays as it is.

There is an old program in your build folder, and CMake does not delete it. Do it yourself, or you will start it by accident one day. It would still find its paths file, because the new one has the same name:

```bash
# Windows
cd ..\MyGame
cmake -B build
cmake --build build --config Debug
del build\bin\Debug\MyGame.exe
build\bin\Debug\Player.exe build\bin\Debug\MyGame.paths.json
cd ..\VizPsyche

# Linux
cd ../MyGame
cmake -B build
cmake --build build
rm build/bin/MyGame
./build/bin/Player build/bin/MyGame.paths.json
cd ../VizPsyche
```

| On the ground | In the air |
|---|---|
| ![A window with a yellow duck that stands on the ground under a blue sky. Its shadow touches it](../images/66d-player.png) | ![The same view, but the duck has turned a little, and is above the ground. Its shadow lies on the ground away from it](../images/66d-jump.png) |

It works! There is no `main()` in this game, no title and no window, and the duck turns and jumps.

Now close the window, and look at the terminal:

![Terminal: the player with MyGame. The last lines of the log, then "Segmentation fault (core dumped)". The command echo $? prints 139](../images/66d-crash.png)

The game worked until the last moment, and then the program crashed. 139 is what the shell says for a program that ended like this. The debugger shows where. Shortened, it is:

```
#0  0x00007fffe437dd66 in ?? ()
#1  std::_Function_base::~_Function_base
#3  VizEngine::System::~System
#9  std::vector<VizEngine::System>::clear
#10 VizEngine::SceneRuntime::Clear
#11 VizEngine::Engine::Run
```

Read it from below. The engine ends, and the runtime clears its list of systems. One of them is our system `Spin`, a `std::function`. Its destructor jumps to an address, and at this address there is nothing: `??`. It is `host.cpp` again.

When we removed this system before unloading, the program crashed a few lines later, in `Scene::EndBehaviours()`. There, it wanted to end the behaviour `Hop`.

**And without `-fno-gnu-unique`?** We tried it. With GCC, this version of MyGame ends without a crash, exit code 0, no message. Everything seems right. But only because the library has never gone. Clang and Visual Studio have no such mark. With them, the mistake would have been there all the time, and we would have learned it from somebody else.

---

## Step 6: Without a Trace

We need three new functions in the engine, then `Unload()` can do its work.

### Forgetting names

Components and messages are in lists that belong to no scene. New ones always go to the end. So we do not need to mark what has come from the game. It is enough to remember how long each list was before:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 // Chapter 65: Scene Runtime — a function for removed components.
 // Chapter 66: Behaviours — which functions a class has, and the field Enabled.
 // Chapter 66b: Messages — which messages a class receives, and a field that chooses one.
+// Chapter 66d: The Game as a Library — forgets the types of a game.

 #pragma once

...
 		 */
 		static void WarnAboutUnknown(const entt::registry& registry, entt::entity entity);

+		/** Forget all types but the first ones, before the library that the others come from goes (Chapter 66d). */
+		static void KeepFirst(size_t count);
+
 	private:
 		static ComponentType& AddType(ComponentType type);
 		static void IgnoreType(entt::id_type id);
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 namespace VizEngine
 {
 	static std::deque<ComponentType> s_Types;   // Builders point into it, and a deque does not move its elements
+	static ComponentType s_Refused;             // The builder of a refused type has to write somewhere
 	static std::set<entt::id_type> s_Ignored;
 	static std::set<entt::id_type> s_Warned;    // Already in the log

...
 			if (other.Name != type.Name && other.ID != type.ID) continue;

 			VP_CORE_ERROR("The component \"{}\" is registered twice, or two components have this name", type.Name);
-			static ComponentType s_Refused;  // The builder has to write somewhere
 			return s_Refused = std::move(type);
 		}
 		return s_Types.emplace_back(std::move(type));
 	}

+	void ComponentRegistry::KeepFirst(size_t count)
+	{
+		s_Types.resize(count);
+		s_Refused = {};  // Its functions can come from the library too
+	}
+
 	void ComponentRegistry::IgnoreType(entt::id_type id)
 	{
 		s_Ignored.insert(id);
```

**`s_Refused`** is a good example of a place that is easy to miss. If a game registers a name twice, the engine refuses the second one. But the game still holds the builder, and goes on with `.Field(...)`. So `AddType()` has a spare object for the builder to write to. It is in no list, and nobody ever reads it. But it is full of functions from the library, and it is destroyed at the end of the program. Before, it was hidden inside of the function. Now `KeepFirst()` can reach it, and empties it.

**Update `VizEngine/src/VizEngine/Core/Messages.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Messages.h
 // Chapter 66b: Messages — tells an entity that something has happened. Its behaviours decide what that means.
+// Chapter 66d: The Game as a Library — forgets the messages of a game.

 #pragma once

...
 		/** nullptr if nobody has registered this name. The log says so once. */
 		static const MessageType* Find(const std::string& name);

+		/** Forget all names but the first ones, before the library that the others come from goes (Chapter 66d). */
+		static void KeepFirst(size_t count);
+
 	private:
 		static int Deliver(Scene& scene, entt::entity receiver, const entt::type_info& type, const void* message, entt::entity sender);
 		static void AddType(const MessageType& type);
```

**Update `VizEngine/src/VizEngine/Core/Messages.cpp`:**

```diff
 		return nullptr;
 	}

+	void Messages::KeepFirst(size_t count) { s_Types.resize(count); }
+
 	void Messages::AddType(const MessageType& type)
 	{
 		if (std::any_of(s_Types.begin(), s_Types.end(), [&](const MessageType& each) { return each.Name == type.Name; }))
```

The systems are in a list too, and `SceneRuntime::GetSystems()` gives it to us already.

### A new registry

And the scene? We have `Clear()`, which removes all entities. But an `entt::registry` contains more than entities:

- **A list for each type of component.** EnTT makes it when somebody uses the type for the first time. The list has virtual functions, and they belong to whoever was first. If the game is the first one to use `PointLight`, then the list for a component of the *engine* has code of the *game*.
- **Connected functions**, such as `registry.on_construct<PointLight>().connect<...>()`.
- **Groups**, which sort components for faster loops.
- **Context variables**, which are single objects of any type in the registry.

Our first idea was to compare: which lists are new since the start of the game? Remove those. It works for the first point, and for nothing else on the list. A group, a connected function or a context variable of the game stayed behind, and the program crashed.

So we do the opposite. We do not look for what has to go. We take a *new* registry, and keep only the one thing that has to stay.

**What has to stay?** Look at the comment in `Clear()`, from **Chapter 51**: a new registry would count from the start, and old handles would seem valid again. The numbers are in one more list, the one of the entities. This one comes with us.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 63b: Fixed Time Step — smooth motion between two fixed steps.
 // Chapter 66: Behaviours — IsActive, and removing while a behaviour runs.
 // Chapter 66b: Messages — the scene knows whether somebody can get one now.
+// Chapter 66d: The Game as a Library — Renew.

 #pragma once

...

         void Clear();

+        // After Clear(): also forget everything else that is in the registry, such as groups, context variables,
+        // connected functions and the lists of the components. GetRegistry() stays the same object, and old handles
+        // stay invalid. Afterwards, the scene needs ComponentRegistry::ConnectHooks() again (Chapter 66d)
+        void Renew();
+
         // Switch an entity on or off by removing or adding Disabled (Chapter 52)
         void SetEnabled(entt::entity entity, bool enabled);
         bool IsEnabled(entt::entity entity) const { return !m_Registry.all_of<Disabled>(entity); }
...
         }

     private:
+        void ConnectOwnHooks();
+
         struct Removal
         {
             entt::entity Entity;
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
         registry.remove<WorldTransform, Hierarchy>(entity);
     }

-    Scene::Scene()
+    Scene::Scene() { ConnectOwnHooks(); }
+
+    void Scene::ConnectOwnHooks()
     {
         // Free functions, not members: a member would still point to the old scene after a move
         m_Registry.on_destroy<Hierarchy>().connect<&OnHierarchyDestroyed>();
...
         m_ActiveCamera = entt::null;
     }

+    void Scene::Renew()
+    {
+        // Only the list of the entities stays, because it knows which handles are used up
+        entt::registry registry;
+        registry.storage<entt::entity>().swap(m_Registry.storage<entt::entity>());
+        registry.on_construct<entt::entity>().disconnect();
+        registry.on_destroy<entt::entity>().disconnect();
+
+        // In this order: each list has a pointer to its registry, and swap() of two lists exchanges these too.
+        // Only swap() of the registries sets all pointers again
+        m_Registry.swap(registry);
+        m_Registry.clear();  // Clear() has left entities if a function has thrown
+        ConnectOwnHooks();
+    }
+
 }  // namespace VizEngine
```

Go through `Renew()` line by line. `registry` is a new, empty one, only for this function.

1. **The two lists of entities change places.** The new registry has the old numbers now.
2. **The game can have connected functions to this list as well**, to hear about every new entity. The list comes with us, so these functions would come too. `disconnect()` removes all of them.
3. **The two registries change places.** `m_Registry` is the new one. The old one is in the local variable, with all its lists, groups and variables, and is destroyed at the end of the function. The library is still there at this time, so every destructor finds its code.
4. **`clear()`** is for a special case. If a function of the game has thrown an exception in the middle of `Clear()`, there are still entities in the list.
5. **The own functions of the scene** were connected in the constructor, to the old registry. So they have to be connected again. That is why they have a function of their own now.

**Why swap, and not `m_Registry = ...`?** Everybody calls `GetRegistry()` and keeps the reference: systems, the inspector, the application. With `swap()`, only the content changes. The object stays the same, at the same address.

**Why in this order?** It took us a while. Each list in EnTT has a pointer to the registry in which it is. When two *lists* change places, these pointers change places too. After the first line, the list with our numbers is in `registry`, but its pointer says `m_Registry`. When two *registries* change places, EnTT goes through all lists and sets these pointers again. So the second swap repairs what the first one has done. The other way around, nobody repairs it. The list would point to the local variable `registry`, which is gone after the last line. You would notice it much later: a function that is connected to the entities gets a registry that does not exist.

### Unload()

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff

 #include "VizEngine/Core.h"
 #include "VizEngine/Core/SceneRuntime.h"
+#include <cstddef>
 #include <filesystem>

 // Engine and game only fit together if all of this is the same: the size of a std::string or of a Scene depends on it
...
 		 */
 		bool Load(const std::filesystem::path& file);

-		/** Close the library. */
+		/**
+		 * Remove everything that has been added since Load(), and then the library. The scene is empty afterwards.
+		 * Pointers to components, and what else comes from the game, must not be used any more.
+		 */
 		void Unload();

 		bool IsLoaded() const { return m_Library != nullptr; }
...
 		SceneRuntime& m_Runtime;
 		std::filesystem::path m_File;
 		void* m_Library = nullptr;  // The name that the system has given it
+
+		// How many there were before the game
+		size_t m_Systems = 0;
+		size_t m_Components = 0;
+		size_t m_Messages = 0;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 // VizEngine/src/VizEngine/Core/GameLibrary.cpp

 #include "GameLibrary.h"
+#include "Assets.h"
 #include "ComponentRegistry.h"
+#include "Messages.h"
 #include "Paths.h"
 #include "VizEngine/Log.h"

+#include <algorithm>
 #include <exception>
 #include <string>

...
 		return reinterpret_cast<void*>(GetProcAddress(static_cast<HMODULE>(library), name));
 	}
 	static void CloseLibrary(void* library) { FreeLibrary(static_cast<HMODULE>(library)); }
+	static bool IsInMemory(const fs::path& file) { return GetModuleHandleW(file.c_str()) != nullptr; }
 #else
 	static void* OpenLibrary(const fs::path& file)
 	{
...
 	}
 	static void* FindFunction(void* library, const char* name) { return dlsym(library, name); }
 	static void CloseLibrary(void* library) { dlclose(library); }
+	static bool IsInMemory(const fs::path& file)
+	{
+		void* library = dlopen(file.c_str(), RTLD_NOW | RTLD_NOLOAD);  // Only finds it, does not load it
+		if (library) dlclose(library);
+		return library != nullptr;
+	}
 #endif

 	// ----- The same on all systems -----
...
 		m_Library = OpenGame(m_File);
 		if (!m_Library) return false;

+		m_Systems = m_Runtime.GetSystems().size();
+		m_Components = ComponentRegistry::GetAll().size();
+		m_Messages = Messages::GetAll().size();
+
 		const auto start = reinterpret_cast<StartFunction>(FindFunction(m_Library, "VizPsycheGame"));
 		const std::string error = CallGame([&] { start(m_Runtime); });
 		if (!error.empty())
...
 	void GameLibrary::Unload()
 	{
 		if (!m_Library) return;
+		Scene& scene = m_Runtime.GetScene();
+
+		// 1. The entities. The behaviours end, and with them all that waits. Their last functions can still use the rest
+		const auto clear = [&] { scene.Clear(); };
+		if (const std::string error = CallGame(clear); !error.empty())
+		{
+			VP_CORE_ERROR("{}", error);
+			CallGame(clear);  // All behaviours have ended now, but the entities are still there
+		}
+
+		// 2. What the engine calls
+		std::vector<System>& systems = m_Runtime.GetSystems();
+		systems.resize(std::min(systems.size(), m_Systems));
+		ComponentRegistry::KeepFirst(m_Components);
+		Messages::KeepFirst(m_Messages);
+
+		// 3. What the registry still has from the game. The functions of the other types have to be connected again
+		scene.Renew();
+		ComponentRegistry::ConnectHooks(scene.GetRegistry());
+
+		// 4. Materials that the game has made
+		Assets::RemoveUnused();

+		// 5. Nothing is left, so the library can go
 		CloseLibrary(m_Library);
 		m_Library = nullptr;
+		if (IsInMemory(m_File))
+			VP_CORE_WARN("The game is still in memory after unloading, with its old values. Does it have a thread_local variable? {}", Paths::ToUtf8(m_File));
 	}
 }
```

**`Load()` counts first.** `ComponentRegistry::GetAll()` does one more thing that we need here. It registers the components of the engine when it is called for the first time. If that happened only in the function of the game, `Transform` and all the others would be behind our mark, and `Unload()` would remove them.

**`Unload()`** has five parts, and the order is not free:

1. **The entities.** `Clear()` calls `OnDisable()` and `OnDestroy()` of all behaviours. They are functions of the game, and they may still use everything: other components, messages, the scene. So they come first, while everything is there. The timers and coroutines go with their behaviours (**Chapter 66c**), also our endless `HopForever()`.

   Such a function can throw. `CallGame()` catches it, we write the text to the log, and call `Clear()` once more. By now, all behaviours have ended. The second call removes the entities that are still there, and so the functions of `OnRemoved()` (**Chapter 65**) still run.
2. **What the engine calls**: systems, components, messages. Each list goes back to its old length. `resize()` calls the destructors of the rest, and their code is still there.
3. **The registry**, as above. Afterwards, the components of the application need their functions again.
4. **`Assets::RemoveUnused()`.** `Assets` remembers materials that somebody has loaded or saved (**Chapter 56b**). If the game has made one, its `shared_ptr` knows a function of the game that deletes it. All entities are gone now, so nobody uses this material, and it goes.
5. **The library.**

**`IsInMemory()`** asks the system if it is really gone. We learned that `dlclose()` does not tell us. `RTLD_NOLOAD` means: do not load it, only say if it is there. The usual reason is a `thread_local` variable with a destructor. The system has promised to call this destructor when the thread ends. For the main thread, that is the end of the program, so the library has to stay until then.

### The renderer

One thing is missing, and we found it only by a crash. The renderer is not in the scene, and not in a list. But it keeps the maps that it has calculated for the last sky. If the sky comes from the game, a part of it is still there. The same is true for a shader that the game gives to the renderer. A game with a sky of its own crashed at the end.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		if (success)
 			SaveSettings(Paths::GetUserFile(".settings.json"), m_Settings);

+		// Nothing from the game may be left when its library goes (Chapter 66d). The renderer keeps the maps
+		// of the last sky, and shaders that the game has given to it
+		m_SceneRenderer.reset();
 		m_Game.Unload();

 		// Before the application, because the systems use its members (Chapter 65)
```

The last frame is over, so nobody needs the renderer any more. And the OpenGL context still exists, so its textures and shaders can be deleted.

Build the engine and MyGame again, start the game, and close it. There is no crash. The library has come, has given its things to the engine, and has gone without a trace.

### Rules for a game

The engine can only clean up what it knows. The rest is up to you:

- **No `thread_local` variable with a destructor.** It keeps the library in memory.
- **End your own threads**, at the latest in `OnDestroy()`. A thread that runs code of the library cannot survive it.
- **One `VP_GAME()` per library**, and no `EntryPoint.h`. With it, the game would have a `main()` that nobody calls, and it would not load. `dlopen()` would complain that `CreateApplication()` is missing.

And if you write a program with an application class of its own that starts games:

- **Do not keep anything of a game.** A pointer to a component, a mesh or a material from the game is worth nothing after `Unload()`.
- **The scene is empty after `Unload()`**, also of what your application has put into it.

**A game that works is no proof.** We left a `std::shared_ptr` from the game in the application on purpose. With `std::make_shared<Texture>()`, nothing happened on Linux, probably because the engine contains the same function, and the system took that one. With a deleter of its own, the same mistake crashed.

---

## Step 7: Tests

How do you test that *nothing* is left? The tests have a small game of their own. It leaves something in every place that we have talked about: a component, a behaviour that waits, a system, a message, a context variable, a group, connected functions, a material, and a component that is registered twice.

```bash
# Windows
mkdir Tests\game
curl.exe -L -o Tests\src\GameLibraryTests.cpp https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/src/GameLibraryTests.cpp
curl.exe -L -o Tests\game\TestGame.cpp https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/TestGame.cpp
curl.exe -L -o Tests\game\TestGame.h https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/TestGame.h
curl.exe -L -o Tests\game\TestGame.vizproject https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/TestGame.vizproject
curl.exe -L -o Tests\game\WrongGame.cpp https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/WrongGame.cpp

# Linux
mkdir -p Tests/game
curl -L -o Tests/src/GameLibraryTests.cpp https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/src/GameLibraryTests.cpp
curl -L -o Tests/game/TestGame.cpp https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/TestGame.cpp
curl -L -o Tests/game/TestGame.h https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/TestGame.h
curl -L -o Tests/game/TestGame.vizproject https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/TestGame.vizproject
curl -L -o Tests/game/WrongGame.cpp https://github.com/altpsyche/vis-psyche/raw/592eb3ebbf5359548410038e84cb6dc2a933991d/Tests/game/WrongGame.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/BehaviourTests.cpp
     src/MessageTests.cpp
     src/TaskTests.cpp
+    src/GameLibraryTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
...
     target_compile_options(VizEngineTests PRIVATE -Wall -Wextra -Wpedantic)
 endif()

+# Two small games for GameLibraryTests.cpp (Chapter 66d). The second one pretends to come from another build
+vizpsyche_add_game(TestGame game/TestGame.vizproject game/TestGame.cpp)
+vizpsyche_add_game(WrongGame game/TestGame.vizproject game/WrongGame.cpp)
+add_dependencies(VizEngineTests TestGame WrongGame)
+target_compile_definitions(VizEngineTests PRIVATE
+    TEST_GAME="$<TARGET_FILE:TestGame>"
+    TEST_WRONG_GAME="$<TARGET_FILE:WrongGame>"
+    TEST_ENGINE="$<TARGET_FILE:VizEngine>"
+)
+
 # ctest runs the program. Its exit code says if all tests passed
 add_test(NAME VizEngineTests COMMAND VizEngineTests)
```

The tests load the libraries themselves, so CMake gives them the places as text.

**Update `Tests/src/PathsTests.cpp`:**

```diff
 	REQUIRE(folder.Init() == "");
 	CHECK(Paths::GetStartScene() == "assets/scenes/first.scene");
 }
+
+TEST_CASE("The paths file can name the library of a game")  // Chapter 66d
+{
+	TestFolder folder;
+	folder.Write("paths.json", R"({ "engine": "engine", "project": "game/Game.vizproject", "library": "game/Spiel für Jörg.so" })");
+	REQUIRE(folder.Init() == "");
+	CHECK(Paths::ToUtf8(Paths::GetGameLibrary().filename()) == "Spiel für Jörg.so");
+	CHECK(Paths::GetGameLibrary().parent_path() == folder.Root / "game");
+
+	folder.Write("paths.json", R"({ "engine": "engine", "project": "game/Game.vizproject", "library": "" })");
+	REQUIRE(folder.Init() == "");
+	CHECK(Paths::GetGameLibrary().empty());
+}
```

The heart of `GameLibraryTests.cpp` is a loop. It loads the game, uses it, unloads it, and then uses the scene: new entities, lights, parents, copies, a frame, removing. Everything that is left of the game would be called now. It does this ten times.

One line in this loop is easy to overlook:

```cpp
		CHECK(Order.Loads == 1);  // Else the old library was still there
```

The game counts how often it was loaded, in a variable of its own:

```cpp
inline int s_Loads = 0;  // "inline": GCC would keep the library in memory because of this one
```

In a new library, this variable is 0 again, so the game always says 1. If the old library had never gone, it would say 2 in the second round. Then all the other checks would pass too, and for the wrong reason. A test for "nothing is left" also has to test that something was taken away.

`WrongGame.cpp` is the other game. It says that it comes from another build, and its function ends the program. So if the engine ever calls it, you will notice.

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
cd ..\MyGame
cmake --build build --config Debug
build\bin\Debug\Player.exe build\bin\Debug\MyGame.paths.json
cd ..\VizPsyche

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
cd ../MyGame
cmake --build build
./build/bin/Player build/bin/MyGame.paths.json
cd ../VizPsyche
```

In Visual Studio, you can make MyGame the startup project. `VS_DEBUGGER_COMMAND` names the player for it.

### Check it

1. **The game.** The duck turns, and jumps once every two seconds. In the log is a line `Game loaded:` with the place of the library.
2. **The end.** Close the window. Ask for the exit code, with `echo $?` on Linux or `echo $LASTEXITCODE` in the PowerShell. It is 0.
3. **No game, and a wrong one.** Go to the folder of the engine. Start the player without an argument, and then with the wrong game from the tests:

   ![Terminal: without an argument, the player says that there is no file Player.paths.json, and how to start a game. With WrongGame.paths.json, it says that the game does not fit this program, and shows two lines, one for the game with engine 0.1 and one for the program with engine 1.0.0](../images/66d-usage.png)

   On Windows, look for the same lines in the output. Do not try the other game of the tests, `TestGame`. It wants something from the test that the player does not give it, and ends the program.
4. **The scene is still only a file.** Open `duck.scene`, write `"Hop": { "Height": 2.0 }`, and start the game again, without building. The duck jumps four times as high, and its head leaves the window.
5. **A game that fails.** Write `throw std::runtime_error("no ducks today");` as the last line of `VP_GAME()`, and build MyGame. The log says `Exception in the game: no ducks today`, and the program ends with exit code 1, but without a crash. Remove the line again.
6. **A missing function.** Write `void Nowhere();` above `VP_GAME()`, and call it as the first line inside. On Linux, MyGame builds without an error. But the player does not start it: `undefined symbol: _Z7Nowherev`. That is `RTLD_NOW`. Remove both lines again.
7. **The folder of the user** (**Chapter 55**). For `My Game`, there are new files called `Player.log`, `Player.settings.json` and `Player.imgui.ini`. They have the name of the program, and that is the player now. The old ones with the name `MyGame` are not used any more, so the window is back at its first size.

### What does it cost?

Measured with the game of the tests, on a Ryzen 9 7950X3D:

| | Release | Debug |
|---|---|---|
| Load | 0.16 ms | 1.1 ms |
| Unload | 0.02 ms | 0.09 ms |
| Size of the library | 0.6 MB | 9.8 MB |

While the game runs, it costs nothing that we could notice. A call into a library is a jump like any other. We have also loaded, used and unloaded it 2000 times in one process. After the first 50 times, it did not take more memory.

---

## Limits of the Method

- **A game cannot choose the title or the size of the window at its start.** The title is the name of the project.
- **A game has no `OnImGuiRender()`, no `OnEvent()` and no `OnRender()`.** These are functions of an application. So it has no panels of its own.
- **A new build needs a new start.** The player loads the library once.
- **The check of the build is not complete.** It does not see a changed header of the engine, and no compiler options. Always build both together.
- **Every game compiles an engine of its own**, and needs the player from the same build folder.
- **Two games with the same project name share one folder of the user**, and now also the names of the files in it.
- **The Sandbox can take a paths file too**, but it is no good player. It has a `Spin` of its own, so the one of MyGame is refused.
- **Windows.** We have built the programs for Windows with Clang and run them on Linux, in Wine. The tests pass, and the player starts MyGame, also from a folder with special characters. We have not tried Visual Studio with its `VS_DEBUGGER_COMMAND`, or a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| ``undefined reference to `main'`` | A program without `EntryPoint.h` | `#include <VizEngine/EntryPoint.h>` in one of its files |
| `undefined symbol`, and a name with `CreateApplication` in it | A game includes `EntryPoint.h` | Remove the line |
| `undefined symbol`, and another name | A function is declared, but nobody has written it, or its file is not in `vizpsyche_add_game()` | Add the source file |
| `... is not a game. It has no VP_GAME()` | The library is something else, or the macro is missing | Write `VP_GAME(...)` in one file |
| `The game does not fit this program` | Debug and Release, two compilers, or two versions of the engine | Build both together again |
| `redefinition of ... VizPsycheGame` | `VP_GAME()` twice | Only one per library. Call other functions from it |
| `There is no file .../Player.paths.json` | The player was started without a game | Give it the paths file of the game |
| The game crashes when it ends | Something from the game is left outside of the scene | Look at the last call before `??` in the debugger. It says who used it |
| `The game is still in memory after unloading` | A `thread_local` variable, or a library that is not built with `vizpsyche_add_game()` | Remove the variable, or use the function |
| A change in the code has no effect | You start the old program `MyGame` | Delete it, and start the player |

---

## Milestone

**Chapter 66d Complete — The Game as a Library**

At this point, your engine has:

**Games without a program**: one function that says which components, systems and messages there are.

**One player for all of them.** It gets the paths file, and finds the rest.

**A check** that refuses a library from another build, before it can do harm.

**A clean end.** The engine removes everything that the game has given to it, in the right order, and looks if the library is really gone.

---

## Exercises

1. **A second game.** Create another game with one scene and one behaviour of your own. Add it to the `CMakeLists.txt` of MyGame with a second `vizpsyche_add_game()`, and start it with the same player. *Check:* the build does not compile the player again. Then build both games once more in a second folder, with `-DCMAKE_BUILD_TYPE=Release`. Give the paths file of one folder to the player of the other, and read what the engine says.
2. **A title and a size.** Let the project file set the title and the size of the window. *Check:* without the entries, everything is as before. Delete `Player.settings.json` before you try it, or you only see the size of the last time. Decide what wins if the settings of the user contain another size, and look at how Chapter 55b answers this question.

---

## What's Next

The engine can load a library and get rid of it again. Until now, it does each of them once. But if the old library goes without a trace, a new one could take its place, and the window would not even have to close.

**Chapter 66e: Reloading the Game** does that: change the code, build it, and see it in the player that is still open.

> **Next:** [Chapter 66e: Reloading the Game](66e_ReloadingTheGame.md)

> **Previous:** [Chapter 66c: Timers and Coroutines](66c_TimersAndCoroutines.md)

> **Index:** [Table of Contents](INDEX.md)
