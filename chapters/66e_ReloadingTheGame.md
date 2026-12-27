\newpage

# Chapter 66e: Reloading the Game

The code of the game is a library, and the engine can load it and get rid of it again. In this chapter, it does both while you play. You change a number in the code, build, and the window that is already open shows it. Loading and unloading are done. The hard part is to know *when* there is a new library, and *whether* it fits.

---

## Introduction

The duck of MyGame jumps half a meter high. You find that a little lazy, so you open `MyGame.cpp` and look for this line:

```cpp
	float Height = 0.5f;
```

You write `1.0f`. Then you close the window, build, start the player, wait for it, and look. Too much? Close, change, build, start, look. The build takes about five seconds. The rest is your work, again and again. And MyGame is small. In a real game, you would also have to walk back to the place where you were.

In **Chapter 57**, we solved the same problem for shaders and textures. You save the file, and the picture changes. Code is different in two ways. The file that you save is not the file that the program loads, because there is a compiler in between. And a texture cannot be wrong in a way that ends the program. A library can.

**This chapter's solution**: the build leaves a sign when a library is complete. The player looks for this sign with `FileWatch`, makes a copy, and opens it *next to* the old library. If it fits, the old game goes, and the new one starts with the same scene. If not, the old one simply goes on.

What we do not try is to keep the state. The scene file is loaded again, so the duck starts from its first position. The idea to keep is this one:

> **Reloading code is unloading and loading. The hard part is to know when, and whether the new one fits.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **vizpsyche_add_game()** update | Writes a small file after each build of a game, the *stamp*. |
| **GameLibrary** update | Loads a copy, looks for a new build, and exchanges the game. |
| **HashHeaders.cmake** | Calculates one number from all headers of the engine. |
| **SceneRenderer** update | Can be moved. |
| **Engine** update | Asks for a new build, loads the open scene again, and makes a new renderer. |
| **GameLibraryTests.cpp** update | Six more tests, and a second version of the small game. |

---

## Background

### When is there a new library?

The first idea is simple. We have `FileWatch` from **Chapter 57**. It looks at a file four times per second, and when the time of the file is new, and stays the same in two checks, the file is complete. That is good enough for a texture that an image editor writes.

It is not good enough for a library. The linker does not write its file from the beginning to the end. It makes an empty file, calculates, writes some parts, and calculates again. We watched GNU `ld` while it linked a file of 477 MB. For 1.7 seconds, nothing changed: the size was 0. Shortly before the end, it stood still for another 0.5 seconds. Two checks are only a quarter of a second apart. Both would have seen the same half file, and said that it is complete.

And what happens if we open half a library? We cut one at 199 different places, and gave each piece to `dlopen()`. Mostly it returned an error, as it should. But 47 of them **ended the program**, inside of `dlopen()`. There is no error code that we could check, and nothing to catch. So a rule for this chapter is: **never open a library that may be incomplete.**

The program cannot find out from the file. But somebody else knows it exactly: the build. It starts the linker, and it knows when the linker is ready.

### Where is the old one?

The player has loaded `libMyGame.so`, and the build wants to write a new `libMyGame.so`. That is a problem on both systems:

- **Windows** locks the file of a loaded library. The linker cannot write it, and the build fails.
- **Linux** allows it. But the system reads parts of the file only when somebody needs them. If a program writes into this file, the code of the running game changes under its feet, and it can crash.

There is one more problem. If you ask for a file that is loaded already, `dlopen()` does not look at the disk again. It gives you the library that it has. So we could not open the new one while the old one is there.

All of this has the same answer: we load a copy, and each copy has a new name.

### What can go wrong?

| What | When do we notice it? | What should happen |
|---|---|---|
| The code does not compile | There is no new library | Nothing |
| The library cannot be opened | Before the old game goes | The old game goes on |
| It does not fit the engine | Before the old game goes | The old game goes on |
| Its `VP_GAME()` throws an exception | Afterwards. We have to call it | The old game starts again |

So the order is important. Everything that can fail without running the new game comes first, while the old one still works:

```mermaid
flowchart TD
    A["The stamp is new"] --> B["Copy the library"]
    B --> C{"Complete?<br/>Opens? Fits?"}
    C -- no --> D["The old game goes on"]
    C -- yes --> E["Unload the old one"]
    E --> F["VP_GAME() of the new one"]
    F -- works --> G["Load the scene again"]
    F -- throws --> H["Start the old one again"]
    H --> G
```

---

## Step 1: A Sign from the Build

CMake can run a command after it has linked something. This is where our sign comes from: an empty file next to the library. Only its time is interesting.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     # Without this, GCC marks some static variables in a way that keeps the library in memory forever
     target_compile_options(${target} PRIVATE $<$<CXX_COMPILER_ID:GNU>:-fno-gnu-unique>)

+    # The player looks at this file, and not at the library, which can take seconds to write (Chapter 66e).
+    # While it exists, the library is complete
+    set(stamp "$<TARGET_FILE:${target}>.stamp")
+    add_custom_command(TARGET ${target} PRE_LINK COMMAND ${CMAKE_COMMAND} -E rm -f "${stamp}" VERBATIM)
+    add_custom_command(TARGET ${target} POST_BUILD COMMAND ${CMAKE_COMMAND} -E touch "${stamp}" VERBATIM)
+
     set(paths_file "$<TARGET_FILE_DIR:Player>/${target}.paths.json")
     vizpsyche_write_paths("${paths_file}" "${project_file}" "$<TARGET_FILE:${target}>")

```

**`POST_BUILD`** runs after the linker, and only if it has succeeded. `touch` creates the file, or gives it the time of now. If your code does not compile, the linker never runs. The library and the stamp stay as they were, and nobody notices anything.

**Why does `PRE_LINK` delete it?** Our first version had only the other line, and it had a hole. Build, and build again directly after it. Then the stamp of the first build is there, while the linker is writing for the second one. The player sees a new stamp, and copies half a library. So the build takes the sign away before it touches the library. Now the stamp says more than "something was built". It says: **as long as I exist, the library is complete.**

Build MyGame, and look into its build folder. There is a `libMyGame.so.stamp`, and it has 0 bytes. In Visual Studio, it is `MyGame.dll.stamp`, and it is in the folder of the configuration, such as `Debug`.

---

## Step 2: A Copy

Where do we put the copy? Not into the build folder, because a player should not write there. Files that the program writes go to the folder of the user (**Chapter 55**). There we make a folder for each running player:

```
VizPsyche/My Game/Player.game/21342/libMyGame-1.so
```

The number of the folder is the *process ID*. The system gives a different one to each running program. You can start the game twice, and the two players do not get in each other's way. The number at the end counts the copies of this player.

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 // VizEngine/src/VizEngine/Core/GameLibrary.h
 // Chapter 66d: The Game as a Library — loads the code of a game, and unloads it without a trace.
+// Chapter 66e: Reloading the Game — loads a copy.

 #pragma once

...

 		/**
 		 * Unload the old one, open this file, and call its VP_GAME(). Between two frames, and before a scene is loaded.
+		 * @param copies Folder for copies. The build can then write a new file while the game runs (Chapter 66e).
+		 * Without it, the file itself is loaded
 		 * @return False if the file is missing, is no game, was built in another way, or if its function has thrown.
 		 * Then nothing of it is left, and the log says why
 		 */
-		bool Load(const std::filesystem::path& file);
+		bool Load(const std::filesystem::path& file, const std::filesystem::path& copies = {});

 		/**
 		 * Remove everything that has been added since Load(), and then the library. The scene is empty afterwards.
...
 		bool IsLoaded() const { return m_Library != nullptr; }

 	private:
+		std::filesystem::path MakeCopy() const;
+		bool Start(const std::filesystem::path& file, void* library);
+
 		SceneRuntime& m_Runtime;
-		std::filesystem::path m_File;
+		std::filesystem::path m_Source;  // What the build writes
+		std::filesystem::path m_Copies;  // The folder of this process. Empty: load m_Source itself
+		std::filesystem::path m_File;    // What is loaded
 		void* m_Library = nullptr;  // The name that the system has given it

 		// How many there were before the game
```

There are three paths now. `m_Source` is the file that the build writes, `m_File` is what we have opened, and `m_Copies` is the folder for it. **Without a folder, everything is as in Chapter 66d**: both paths are the same, and there is no copy. The tests of the last chapter use it like this.

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 	#include <system_error>
 #else
 	#include <dlfcn.h>
+	#include <unistd.h>
 #endif

 namespace fs = std::filesystem;
...
 	}
 	static void CloseLibrary(void* library) { FreeLibrary(static_cast<HMODULE>(library)); }
 	static bool IsInMemory(const fs::path& file) { return GetModuleHandleW(file.c_str()) != nullptr; }
+	static std::string GetProcess() { return std::to_string(GetCurrentProcessId()); }
+	static bool IsRunning(const std::string&) { return false; }  // Not needed: Windows does not delete a loaded library
 #else
 	static void* OpenLibrary(const fs::path& file)
 	{
...
 		if (library) dlclose(library);
 		return library != nullptr;
 	}
+	static std::string GetProcess() { return std::to_string(getpid()); }
+	static bool IsRunning(const std::string& process)
+	{
+		std::error_code ignored;
+		return fs::exists("/proc/" + process, ignored);
+	}
 #endif


...
 		catch (...) { return "Unknown exception in the game"; }
 	}

-	bool GameLibrary::Load(const fs::path& file)
+	// ----- Copies (Chapter 66e) -----
+
+	// The build deletes it before it writes the library, and creates it again afterwards, see vizpsyche_add_game()
+	static fs::path GetStamp(fs::path library) { return library += ".stamp"; }
+
+	// What players have left behind that did not end normally
+	static void RemoveOldCopies(const fs::path& folder)
+	{
+		std::error_code ignored;
+		for (const auto& entry : fs::directory_iterator(folder, ignored))
+		{
+			if (!IsRunning(Paths::ToUtf8(entry.path().filename())))
+				fs::remove_all(entry.path(), ignored);
+		}
+	}
+
+	static void RemoveCopy(const fs::path& copy)
+	{
+		std::error_code ignored;
+		fs::remove(copy, ignored);
+		fs::remove(copy.parent_path(), ignored);  // Only works if it is empty
+	}
+
+	// Under a new name each time, or the system would give us the library that it has already.
+	// Empty if there is no complete library
+	fs::path GameLibrary::MakeCopy() const
+	{
+		std::error_code error, stampError;
+		const auto time = fs::last_write_time(GetStamp(m_Source), stampError);
+
+		static int s_Count = 0;
+		fs::path copy = m_Copies / m_Source.stem();
+		copy += "-" + std::to_string(++s_Count);
+		copy += m_Source.extension();
+		fs::create_directories(m_Copies, error);
+		fs::copy_file(m_Source, copy, fs::copy_options::overwrite_existing, error);
+
+		// If the next build has started in the meantime, a part of the copy can be missing. Opening it can end the program
+		const bool isComplete = fs::last_write_time(GetStamp(m_Source), stampError) == time && !stampError;
+		if (isComplete && !error) return copy;
+		if (isComplete)
+			VP_CORE_ERROR("Cannot copy the game to {}: {}", Paths::ToUtf8(copy), error.message());
+		RemoveCopy(copy);
+		return {};
+	}
+
+	// ----- Loading and unloading -----
+
+	bool GameLibrary::Load(const fs::path& file, const fs::path& copies)
 	{
 		Unload();

-		m_File = fs::absolute(file);  // The system would look for a mere name in its own folders
-		m_Library = OpenGame(m_File);
-		if (!m_Library) return false;
+		m_Source = fs::absolute(file);  // The system would look for a mere name in its own folders
+		m_Copies = copies.empty() ? fs::path() : fs::absolute(copies) / GetProcess();
+		fs::path next = m_Source;
+		if (!m_Copies.empty())
+		{
+			RemoveOldCopies(copies);
+			next = MakeCopy();
+			if (next.empty())
+			{
+				VP_CORE_ERROR("There is no complete game {}. Build it again", Paths::ToUtf8(m_Source));
+				return false;
+			}
+		}
+		return Start(next, OpenGame(next));
+	}
+
+	// Calls VP_GAME() of an open library. After a failure, the library and its copy are gone
+	bool GameLibrary::Start(const fs::path& file, void* library)
+	{
+		m_File = file;
+		m_Library = library;
+		if (!m_Library)
+		{
+			if (!m_Copies.empty()) RemoveCopy(m_File);
+			return false;
+		}

 		m_Systems = m_Runtime.GetSystems().size();
 		m_Components = ComponentRegistry::GetAll().size();
...
 		}

 		ComponentRegistry::ConnectHooks(m_Runtime.GetScene().GetRegistry());
-		VP_CORE_INFO("Game loaded: {}", Paths::ToUtf8(m_File));
+		VP_CORE_INFO("Game loaded: {}", Paths::ToUtf8(m_Source));
 		return true;
 	}

-
 	void GameLibrary::Unload()
 	{
 		if (!m_Library) return;
...
 		m_Library = nullptr;
 		if (IsInMemory(m_File))
 			VP_CORE_WARN("The game is still in memory after unloading, with its old values. Does it have a thread_local variable? {}", Paths::ToUtf8(m_File));
+		if (!m_Copies.empty()) RemoveCopy(m_File);
 	}
 }
```

**`MakeCopy()`** is the heart of this step. It reads the time of the stamp, copies the library, and **reads the time again**. Only if it is still the same, the copy is good. If we looked only before copying, a new build could start in the middle of it. If the build has started in the meantime, the stamp is gone. If it has even finished, the stamp has another time. In both cases we throw the copy away. That is no mistake, so the log says nothing. There will be another stamp in a moment.

**`Start()`** is the second half of the old `Load()`. It gets a library that is open already. The next step needs it like this. It also cleans up: after each failure, the copy is deleted.

**`RemoveOldCopies()`**: a player that ends normally deletes its copy in `Unload()`. One that crashes, or that you stop in the debugger, cannot. So the next player cleans up. But it must not delete the copy of a player that still runs. On Linux, deleting a loaded file works. But we need this file later, in Step 5. So we ask if there is a process with this number. In `/proc`, Linux has a folder for each one. Windows protects a loaded file by itself, and there, we just try.

The log still names the file of the build and not the copy, because that is the one you know.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 			ComponentRegistry::ConnectHooks(m_SceneRuntime.GetScene().GetRegistry());  // OnCreate() has registered its components

 			// Before the first scene, which needs the components of the game (Chapter 66d)
-			if (!Paths::GetGameLibrary().empty() && !m_Game.Load(Paths::GetGameLibrary()))
+			const std::filesystem::path copies = config.HotReload ? Paths::GetUserFile(".game") : std::filesystem::path();  // Chapter 66e
+			if (!Paths::GetGameLibrary().empty() && !m_Game.Load(Paths::GetGameLibrary(), copies))
 				m_Running = success = false;  // The log says why

 			// The window can have another size than the application asked for, because of the settings
```

`HotReload` is the switch from **Chapter 57**. If it is off, the player loads the library itself. `GetUserFile()` returns an empty path if there is no folder of the user, and then it does the same.

There is one thing that has changed for you. With `HotReload`, **a game without a stamp does not start**. The log says that there is no complete game. That is on purpose: if you start the player during a build, it does not open half a file.

Build the engine and MyGame, and start the game. Nothing looks different. But while it runs, there is a copy in the folder of the user. On Windows, look into `%APPDATA%\VizPsyche\My Game\Player.game`, on Linux into `~/.local/share/VizPsyche/My Game/Player.game`. Close the window, and it is gone.

---

## Step 3: The New One First

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 // VizEngine/src/VizEngine/Core/GameLibrary.h
 // Chapter 66d: The Game as a Library — loads the code of a game, and unloads it without a trace.
-// Chapter 66e: Reloading the Game — loads a copy.
+// Chapter 66e: Reloading the Game — loads a copy, and replaces it when there is a new build.

 #pragma once

 #include "VizEngine/Core.h"
+#include "VizEngine/Core/FileWatch.h"
 #include "VizEngine/Core/SceneRuntime.h"
 #include <cstddef>
 #include <filesystem>
...
 		/**
 		 * Unload the old one, open this file, and call its VP_GAME(). Between two frames, and before a scene is loaded.
 		 * @param copies Folder for copies. The build can then write a new file while the game runs (Chapter 66e).
-		 * Without it, the file itself is loaded
+		 * Without it, the file itself is loaded, and ReloadChanged() does nothing
 		 * @return False if the file is missing, is no game, was built in another way, or if its function has thrown.
 		 * Then nothing of it is left, and the log says why
 		 */
 		bool Load(const std::filesystem::path& file, const std::filesystem::path& copies = {});

+		/**
+		 * If there is a new build that fits, replace the game. Call it between two frames, a few times per second (Chapter 66e).
+		 * @return True if the game was unloaded. The scene is empty then, and GetScenePath() still knows the file
+		 */
+		bool ReloadChanged();
+
 		/**
 		 * Remove everything that has been added since Load(), and then the library. The scene is empty afterwards.
 		 * Pointers to components, and what else comes from the game, must not be used any more.
...
 		SceneRuntime& m_Runtime;
 		std::filesystem::path m_Source;  // What the build writes
 		std::filesystem::path m_Copies;  // The folder of this process. Empty: load m_Source itself
+		FileWatch m_Watch;
 		std::filesystem::path m_File;    // What is loaded
 		void* m_Library = nullptr;  // The name that the system has given it

```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff

 		m_Source = fs::absolute(file);  // The system would look for a mere name in its own folders
 		m_Copies = copies.empty() ? fs::path() : fs::absolute(copies) / GetProcess();
+		m_Watch = {};
 		fs::path next = m_Source;
 		if (!m_Copies.empty())
 		{
 			RemoveOldCopies(copies);
+			m_Watch.Add(GetStamp(m_Source));
 			next = MakeCopy();
 			if (next.empty())
 			{
...
 		return Start(next, OpenGame(next));
 	}

+	bool GameLibrary::ReloadChanged()
+	{
+		if (!m_Watch.HasChanged()) return false;
+
+		// All that can fail without running the game comes before the old one goes
+		const fs::path next = MakeCopy();
+		if (next.empty()) return false;  // The build after this one will tell us
+		void* library = OpenGame(next);
+		if (!library)
+		{
+			VP_CORE_WARN("The old game goes on");
+			RemoveCopy(next);
+			return false;
+		}
+		VP_CORE_INFO("There is a new version of the game");
+
+		Unload();
+		Start(next, library);
+		return true;
+	}
+
 	// Calls VP_GAME() of an open library. After a failure, the library and its copy are gone
 	bool GameLibrary::Start(const fs::path& file, void* library)
 	{
```

`FileWatch` looks at the stamp, not at the library. `Load()` adds it *before* it makes the copy. This is the rule from **Chapter 57**: if the file changes while we read it, we want to hear about it later. A stamp that is missing for a moment is no change for `FileWatch`. That fits well, because our build deletes it each time.

**`ReloadChanged()`** follows the picture from above. Until `OpenGame()` has returned, the old game does not know that something is going on. It has only opened a second library and read a text from it. `OpenGame()` is from the last chapter, and it runs nothing of the game.

**Two versions of the same game at the same time**, is that allowed? Both have a function `VizPsycheGame`, and both have a class `Hop`. That is what `RTLD_LOCAL` and `-fno-gnu-unique` from **Chapter 66d** are good for: neither of the two libraries sees the names of the other. We tried it 50 times in a row, with GCC and Clang. The new one always had its own variables, with their first values.

Now somebody has to ask:

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 65b: The Engine Draws — owns the renderer of the window and draws the active scene.
 // Chapter 66: Behaviours — starts them before the fixed steps, and ends them before the application.
 // Chapter 66d: The Game as a Library — loads the game before the first scene, and unloads it after the last frame.
+// Chapter 66e: Reloading the Game — looks for a new build of the game too.

 #pragma once

...
 		// Stop inside the wrong OpenGL call. Use it with a debugger, without one the program ends
 		bool BreakOnGraphicsError = false;

-		// Load shaders, textures, materials and input actions again when their files change (Chapter 57)
+		// Load shaders, textures, materials and input actions again when their files change (Chapter 57),
+		// and the game after a new build (Chapter 66e)
 		bool HotReload = true;
 	};

```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 					Shader::ReloadChanged();
 					Assets::ReloadChanged();
 					m_Actions.ReloadChanged();  // Chapter 64
+					if (m_Game.ReloadChanged())  // Chapter 66e
+					{
+						// At once, or the next picture would be empty. The scene that was open, and not
+						// the one that VP_GAME() asks for: that is where a new game starts
+						if (m_Game.IsLoaded() && !m_SceneRuntime.GetScenePath().empty())
+							m_SceneRuntime.SwitchScene(m_SceneRuntime.GetScenePath());
+						SwitchScene();
+						prevTime = glfwGetTime();
+					}
 				}

 				// Input phase
```

It is the place where shaders and textures are reloaded too: between two frames, four times per second. Nobody is in a loop over the entities, and no function of the game is running.

**Why do we call `SwitchScene()` at once?** The scene is empty after unloading. We could only say what we want, and the next round of the loop would load it, as always. But this round goes on and draws a picture, and there is no camera in an empty scene. You would see one black frame. So we load it here. The time for it is not time of the game, and therefore `prevTime` starts again.

### Which scene?

There are two candidates. One is the scene that was open. The other is the one that the game asks for: `VP_GAME()` can call `SwitchScene()`, for example to begin with a menu.

We take the one that was open. If you work on the third level, you want to see the third level after each build, and not the menu. The wish in `VP_GAME()` says where a *new* game starts. It only counts if no scene was open.

### Try it

Build the engine and MyGame, start the game, and leave the window open. Change the number in `MyGame.cpp`:

```cpp
	float Height = 1.0f;
```

Save the file, and build MyGame in a second terminal, or in your editor:

```bash
# Windows
cd ..\MyGame
cmake --build build --config Debug --target MyGame

# Linux
cd ../MyGame
cmake --build build --target MyGame
```

Look at the window when the build ends:

| Before the build | After the build |
|---|---|
| ![A yellow duck in the air under a blue sky, a little above its shadow](../images/66e-before.png) | ![The same window. The duck is about twice as high above the ground](../images/66e-after.png) |

The two pictures come from the same running program, with a real build in between. Each one shows the highest point of the first jump, 1.5 seconds after the scene was loaded.

It works. If you have ever waited for the start of a large game, you know what this is worth.

### Why does my number do nothing?

Now try the same with the other number. Write `float Speed = 3.0f;` in `Spin`, and build. The log says that there is a new version, and the duck turns as slowly as before.

Nothing is broken. Look into `duck.scene`:

```json
        "Spin": { "Speed": 0.5 },
        "Hop": {}
```

**A value in the scene file counts more than the one in the code.** The number in the class is only for a field that the file does not mention. `Hop` has empty braces, so the new `Height` arrived. For `Speed`, change the scene file, or change the code that uses it: `spin.Speed * 6.0f * deltaTime`. Set both numbers back when you have seen enough.

---

## Step 4: The Renderer Lives On

The last chapter ended with a problem of the renderer. It keeps the maps of the last sky, and shaders that the game has given to it. We destroyed it at the end of the program, before the library went. But now the library goes in the middle of the program.

MyGame gives nothing to the renderer, so all is well. Let us change that. Add these lines at the start of `VP_GAME()`:

```cpp
	VizEngine::Engine::Get().GetSceneRenderer().SetInstancedShader(std::shared_ptr<VizEngine::Shader>(
		new VizEngine::Shader("resources/shaders/instanced.shader"), [](VizEngine::Shader* shader) { delete shader; }));
```

It is the shader that the renderer has anyway, but with a deleter from the game. Start the game, change any number in the code, and build. The player ends with a segmentation fault.

You know the reason. The new `VP_GAME()` gives a shader to the renderer. The renderer lets go of the one that it had, and calls its deleter. That one was in the old library.

With `std::make_shared<VizEngine::Shader>(...)` instead, there was no crash when we tried it. As in **Chapter 66d**, that is luck and no proof.

### A new renderer at the old address

What can we do? We could write a function `ForgetGame()`, which clears everything that can come from a game. But then each new setter of the renderer has to be added there, and nobody notices if one is missing. So we do what we did with the registry of the scene. We do not look for what has to go. We make a new one.

But an application can have a pointer to the renderer, because it asked for it once in `OnCreate()`. The Sandbox does that. So the new renderer has to be **at the same address**, and only its contents are new. For that, two renderers have to be able to exchange their contents, and so the class must be movable.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 63: Gets the time of the game, for everything that moves in a shader.
 // Chapter 65: Can leave out normal maps, and forget the last frame.
 // Chapter 65b: Loads its own shaders. The engine owns the one for the window.
+// Chapter 66e: Can be moved, so that the engine can exchange its contents.

 #pragma once

...
 	public:
 		SceneRenderer(int width, int height);
 		~SceneRenderer();
+		SceneRenderer(SceneRenderer&&) noexcept;
+		SceneRenderer& operator=(SceneRenderer&&) noexcept;

 		/**
 		 * Execute the full rendering pipeline for one frame.
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 			m_ComparePath->OnDetach();
 	}

+	// Not in the header, which does not know the classes behind the pointers (Chapter 66e)
+	SceneRenderer::SceneRenderer(SceneRenderer&&) noexcept = default;
+	SceneRenderer& SceneRenderer::operator=(SceneRenderer&&) noexcept = default;
+
 	void SceneRenderer::ForgetLastFrame()
 	{
 		m_SSR->ForgetFrame();
```

All members are smart pointers or plain values, so the compiler can write both functions. It only has to do it in the `.cpp` file. To move a `unique_ptr<SSREffect>`, it must be able to delete one, and the header knows only the name of this class.

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 		/**
 		 * Draws the active scene into the window, through its active camera (Chapter 65b).
 		 * The first call creates it, from OnCreate() on. An application only needs it to change settings.
+		 * If the game is loaded again, it starts with the default ones, before OnSceneLoaded() (Chapter 66e).
 		 */
 		SceneRenderer& GetSceneRenderer();

...
 		// Draws the active scene (Chapter 65b). False without a camera
 		bool DrawScene();

+		// A new renderer at the same address, because somebody can have a pointer to it (Chapter 66e)
+		void RenewSceneRenderer();
+
 		// Settings (Chapter 55b)
 		Settings m_Settings;
 		Settings m_DefaultSettings;
...

 		// Not a pointer as above: an application can use it in its constructor, before Init() (Chapter 65)
 		SceneRuntime m_SceneRuntime;
-		GameLibrary m_Game{ m_SceneRuntime };  // Chapter 66d
+		// Chapter 66d. The renderer keeps the maps of the last sky, and shaders that the game has given to it
+		GameLibrary m_Game{ m_SceneRuntime, [this] { RenewSceneRenderer(); } };

 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		return *m_SceneRenderer;
 	}

+	void Engine::RenewSceneRenderer()
+	{
+		if (!m_SceneRenderer) return;
+
+		// Only mistakes: more than 50 lines on textures and framebuffers would hide what happens to the game
+		const auto level = Log::GetCoreLogger()->level();
+		Log::SetCoreLogLevel(Log::LogLevel::Warn);
+
+		std::unique_ptr<SceneRenderer> old = std::move(m_SceneRenderer);
+		std::swap(*old, GetSceneRenderer());  // Which creates a new one, because there is none
+		std::swap(old, m_SceneRenderer);
+		old.reset();
+
+		Log::GetCoreLogger()->set_level(level);
+	}
+
 	bool Engine::DrawScene()
 	{
 		// Without a camera, the window is black
```

The four lines in the middle are short, but follow them slowly. At the start, the renderer is at address A:

1. **`old` takes the pointer.** `m_SceneRenderer` is empty.
2. **`GetSceneRenderer()` finds nothing, so it creates a new one**, at address B. It also applies the graphics settings of the user. Then the contents change places: the new renderer is in A, and the old one is in B.
3. **The pointers change places.** `m_SceneRenderer` points to A again.
4. **`old.reset()`** destroys what is in B. That is the old renderer, with the shader of the game, and the library is still there.

**The log is quiet in between.** Creating a renderer writes more than 50 lines about textures and framebuffers. The two lines that you want to see would be lost in them. Warnings and errors still come through.

Now `GameLibrary` has to call this. But it should not know what a renderer is. It works without a window, and the tests need that. So its owner gives it a function:

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 #include "VizEngine/Core/SceneRuntime.h"
 #include <cstddef>
 #include <filesystem>
+#include <functional>
+#include <utility>

 // Engine and game only fit together if all of this is the same: the size of a std::string or of a Scene depends on it
 #if defined(__clang__)
...
 	class VizEngine_API GameLibrary
 	{
 	public:
-		explicit GameLibrary(SceneRuntime& runtime) : m_Runtime(runtime) {}
+		/**
+		 * @param letGo Runs in each Unload(). Forget there what else can come from the game (Chapter 66e)
+		 */
+		explicit GameLibrary(SceneRuntime& runtime, std::function<void()> letGo = {})
+			: m_Runtime(runtime), m_LetGo(std::move(letGo)) {}
 		~GameLibrary() { Unload(); }

 		GameLibrary(const GameLibrary&) = delete;
...
 		bool Start(const std::filesystem::path& file, void* library);

 		SceneRuntime& m_Runtime;
+		std::function<void()> m_LetGo;
 		std::filesystem::path m_Source;  // What the build writes
 		std::filesystem::path m_Copies;  // The folder of this process. Empty: load m_Source itself
 		FileWatch m_Watch;
```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 		scene.Renew();
 		ComponentRegistry::ConnectHooks(scene.GetRegistry());

-		// 4. Materials that the game has made
+		// 4. Materials that the game has made, and what others keep of it (Chapter 66e)
+		if (m_LetGo) m_LetGo();
 		Assets::RemoveUnused();

 		// 5. Nothing is left, so the library can go
```

It comes after the scene and before `RemoveUnused()`. When the renderer has let go of a texture, `Assets` can see that nobody uses it any more.

**`Unload()` calls it each time**, not only in a reload. That closes a small hole of the last chapter. `VP_GAME()` could give a shader to the renderer, and throw an exception afterwards. Then the library went, and the shader stayed. At the end of the program, the engine has destroyed its renderer already, and `RenewSceneRenderer()` returns in its first line.

Build, start the game with our two lines once more, and let it reload. No crash. Then remove the lines.

This has two consequences for an application that starts games:

- **A pointer to the renderer stays right. One to a part of it does not**, such as what `GetPostProcess()` returns. Ask for it again.
- **What the application has set in the renderer is back at the default.** `OnSceneLoaded()` runs after it, so that is the place for it.

---

## Step 5: A Game That Throws

Write this as the last line of `VP_GAME()`, and let the player reload:

```cpp
	throw std::runtime_error("no ducks today");
```

The window is black. The old game is gone, and the new one did not start. It is not even wrong: the next build that works brings the duck back. But a black window is not nice, and we can do better, because the copy of the old game could still be on the disk. We only have to delete it later.

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 		bool Load(const std::filesystem::path& file, const std::filesystem::path& copies = {});

 		/**
-		 * If there is a new build that fits, replace the game. Call it between two frames, a few times per second (Chapter 66e).
+		 * If there is a new build that fits, replace the game. Call it between two frames, a few times per second.
+		 * If VP_GAME() of the new one throws, the old one starts again (Chapter 66e).
 		 * @return True if the game was unloaded. The scene is empty then, and GetScenePath() still knows the file
 		 */
 		bool ReloadChanged();
...
 	private:
 		std::filesystem::path MakeCopy() const;
 		bool Start(const std::filesystem::path& file, void* library);
+		void Close();  // Unload(), but the copy stays on the disk

 		SceneRuntime& m_Runtime;
 		std::function<void()> m_LetGo;
```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 		}
 		VP_CORE_INFO("There is a new version of the game");

-		Unload();
-		Start(next, library);
+		const fs::path old = m_Library ? m_File : fs::path();
+		Close();
+		if (Start(next, library))
+		{
+			RemoveCopy(old);
+		}
+		else if (!old.empty())
+		{
+			VP_CORE_WARN("The old version of the game starts again");
+			Start(old, OpenGame(old));
+		}
 		return true;
 	}

...
 		if (!error.empty())
 		{
 			VP_CORE_ERROR("{}", error);
+			m_Runtime.SwitchScene("");  // It can have asked for a scene before that (Chapter 66e)
 			Unload();
 			return false;
 		}
...
 	}

 	void GameLibrary::Unload()
+	{
+		if (!m_Library) return;
+		Close();
+		if (!m_Copies.empty()) RemoveCopy(m_File);
+	}
+
+	void GameLibrary::Close()
 	{
 		if (!m_Library) return;
 		Scene& scene = m_Runtime.GetScene();
...
 		m_Library = nullptr;
 		if (IsInMemory(m_File))
 			VP_CORE_WARN("The game is still in memory after unloading, with its old values. Does it have a thread_local variable? {}", Paths::ToUtf8(m_File));
-		if (!m_Copies.empty()) RemoveCopy(m_File);
 	}
 }
```

`Close()` is the old `Unload()` without its last line. `Unload()` is now `Close()` plus deleting the copy. In a reload, we close the old game, and its copy stays until the new one has started. If the new one throws, we open the old one again.

The old game starts fresh. Its static variables have their first values, and the scene is loaded from the file. So it does not go on where it was. It begins again, as the new one would have done.

**`SwitchScene("")`** forgets a wish. `VP_GAME()` of the new game can have asked for a scene, and thrown afterwards. This scene may contain components that the old game does not know.

And if the old one throws as well? Perhaps it reads a file that does not exist any more. Then there is no game, and the scene stays empty until the next build.

**This works only for `VP_GAME()`.** An exception in `OnStart()`, in a system or in a coroutine still ends the program, as in **Chapter 66**. A crash does too, of course.

Try the same line again: the log complains, and the duck jumps on. Then remove it.

---

## Step 6: The Engine Has Changed

There is one trap left, and it is the worst one, because it is quiet. MyGame compiles an engine of its own. So one `cmake --build` builds both, also if you have changed a header of the engine. The player still runs with the old engine, and now it gets a game that was compiled with the new header.

We tried it with one new member in the class `Scene`. The game looked for the registry at the new place, the engine had it at the old one, and the game read wrong memory. **There was no message.** The text that both sides compare was the same: same version, same compiler, both Debug. In **Chapter 66d**, we wrote that this check does not see everything. As long as you started the player after each build, that did no harm. Now it does.

So the text needs a part that changes with the headers. We take a *hash*: a number that is calculated from all the bytes of a file. If one letter is different, it is a completely different number.

**Create `VizEngine/cmake/HashHeaders.cmake`:**

```cmake
# Chapter 66e: writes a header with a number that changes whenever a header of the engine does.
#   cmake -DFOLDER=<folder of VizEngine> -DOUTPUT=<VizEngineHash.h> -P HashHeaders.cmake

file(GLOB_RECURSE headers "${FOLDER}/src/*.h" "${FOLDER}/include/*.h")
foreach(header IN LISTS headers)
    file(SHA256 "${header}" hash)
    string(APPEND hashes "${hash}")
endforeach()
string(SHA256 hash "${hashes}")
string(SUBSTRING "${hash}" 0 8 hash)

# Leaves the file alone if the number is the same, so that nothing is compiled without a reason
file(CONFIGURE OUTPUT "${OUTPUT}" CONTENT "#pragma once\n#define VP_ENGINE_HASH \"@hash@\"\n" @ONLY)
```

This is a small program in the language of CMake. It makes a hash of each header, joins them into one long text, and makes a hash of this text. The first eight characters are enough for us. `"#pragma once\n..."` is the content of a header with one macro in it.

**`file(CONFIGURE)`** writes the file only if its content is different. If it wrote the same number again, the file would have a new time, and the build would compile everything that includes it.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     vendor/imgui/backends/imgui_impl_opengl3.cpp
 )

+# =============================================================================
+# Hash of the Headers (Chapter 66e)
+# =============================================================================
+# A game only fits if it was compiled with the same headers. The hash changes only its own file, so a build
+# compiles what includes it, and not everything. The empty file says when it was calculated
+set(HASH_FILE ${CMAKE_CURRENT_BINARY_DIR}/generated/VizEngineHash.h)
+add_custom_command(
+    OUTPUT ${HASH_FILE}.stamp
+    BYPRODUCTS ${HASH_FILE}
+    COMMAND ${CMAKE_COMMAND} -DFOLDER=${CMAKE_CURRENT_SOURCE_DIR} -DOUTPUT=${HASH_FILE}
+        -P ${CMAKE_CURRENT_SOURCE_DIR}/cmake/HashHeaders.cmake
+    COMMAND ${CMAKE_COMMAND} -E touch ${HASH_FILE}.stamp
+    DEPENDS ${VIZENGINE_HEADERS} cmake/HashHeaders.cmake
+    COMMENT "Hashing the headers of the engine"
+    VERBATIM
+)
+
 # =============================================================================
 # Library Target (DLL)
 # =============================================================================
...
     ${VIZENGINE_SOURCES}
     ${VIZENGINE_HEADERS}
     ${VENDOR_SOURCES}
+    ${HASH_FILE}.stamp
 )

 source_group("Source Files" FILES ${VIZENGINE_SOURCES})
...
         $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/vendor/glm/glm>
         $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/vendor/spdlog/include>  # NEW
         $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/vendor/entt/src>
+        $<BUILD_INTERFACE:${CMAKE_CURRENT_BINARY_DIR}/generated>  # VizEngineHash.h (Chapter 66e)
     PRIVATE
         ${CMAKE_CURRENT_SOURCE_DIR}/vendor/glfw/include
         ${CMAKE_CURRENT_SOURCE_DIR}/vendor/stb_image
```

**`add_custom_command(OUTPUT ...)`** is a step of the build. It runs if one of the files behind `DEPENDS` is newer than the output. But our output keeps its old time when the number is the same, and then the step would run in every build. So there is a second, empty file. It says when we last calculated, and the first one says what came out. It is the same trick as in Step 1.

**Why not in the configure step?** CMake can read files there too, and it would be shorter. But then each change of a header would start the whole configuration again, with `git submodule update` in it.

**`generated` is `PUBLIC`**, because the game includes this header as well.

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 // VizEngine/src/VizEngine/Core/GameLibrary.h
 // Chapter 66d: The Game as a Library — loads the code of a game, and unloads it without a trace.
-// Chapter 66e: Reloading the Game — loads a copy, and replaces it when there is a new build.
+// Chapter 66e: Reloading the Game — loads a copy, and replaces it when there is a new build. The text has a hash of all headers.

 #pragma once

 #include "VizEngine/Core.h"
 #include "VizEngine/Core/FileWatch.h"
 #include "VizEngine/Core/SceneRuntime.h"
+#include <VizEngineHash.h>  // Written by the build (Chapter 66e)
 #include <cstddef>
 #include <filesystem>
 #include <functional>
...
 	#define VP_COMPILER "MSVC " VP_TEXT(_MSC_FULL_VER)
 #endif
 #ifdef VP_DEBUG_BUILD
-	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION ", " VP_COMPILER ", Debug"
+	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION " (" VP_ENGINE_HASH "), " VP_COMPILER ", Debug"
 #else
-	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION ", " VP_COMPILER ", Release"
+	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION " (" VP_ENGINE_HASH "), " VP_COMPILER ", Release"
 #endif

 // Not VizEngine_API: that one says "import" in a game on Windows
```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 	using StartFunction = void (*)(SceneRuntime&);

 	// Opens a library and looks whether it fits. Runs nothing of the game yet
-	static void* OpenGame(const fs::path& file)
+	static void* OpenGame(const fs::path& file, const char* advice)
 	{
 		void* library = OpenLibrary(file);
 		if (!library)
...
 		if (!getBuild)
 			VP_CORE_ERROR("{} is not a game. It has no VP_GAME()", Paths::ToUtf8(file));
 		else
-			VP_CORE_ERROR("The game does not fit this program. Build both together again\n  Game:    {}\n  Program: {}", build, VP_GAME_BUILD);
+			VP_CORE_ERROR("The game does not fit this program. {}\n  Game:    {}\n  Program: {}", advice, build, VP_GAME_BUILD);
 		CloseLibrary(library);
 		return nullptr;
 	}
...
 				return false;
 			}
 		}
-		return Start(next, OpenGame(next));
+		return Start(next, OpenGame(next, "Build both together again"));
 	}

 	bool GameLibrary::ReloadChanged()
...
 		// All that can fail without running the game comes before the old one goes
 		const fs::path next = MakeCopy();
 		if (next.empty()) return false;  // The build after this one will tell us
-		void* library = OpenGame(next);
+		void* library = OpenGame(next, "The engine has changed, so start the program again");
 		if (!library)
 		{
 			VP_CORE_WARN("The old game goes on");
...
 		else if (!old.empty())
 		{
 			VP_CORE_WARN("The old version of the game starts again");
-			Start(old, OpenGame(old));
+			Start(old, OpenGame(old, ""));
 		}
 		return true;
 	}
```

The comparison itself does not change. Only the advice does. The old message said "Build both together again". In a reload, that would be wrong: they *were* built together. What is old is the program that runs.

The text now looks like this:

```
engine 1.0.0 (4c21e406), GCC 16.2.1 20261122, Debug
```

Try it. Build all, start the game, and add a comment to `Scene.h`. A comment changes nothing in memory, but the hash does not know that. Build MyGame, and the log of the player says:

```
[error] The game does not fit this program. The engine has changed, so start the program again
  Game:    engine 1.0.0 (037803ec), GCC 16.2.1 20261122, Debug
  Program: engine 1.0.0 (4c21e406), GCC 16.2.1 20261122, Debug
[warning] The old game goes on
```

Your numbers are different. The duck jumps on. Close the player and start it again, and the two fit.

**What does it cost in the build?** If no header has changed, nothing. If one has, the build compiles what includes it, as always, and in addition the files that include the new number: `Engine.cpp`, `GameLibrary.cpp`, `Player.cpp` and the game.

---

## Step 7: Tests

The tests cannot start a compiler. But a build is, seen from the player, only this: the stamp goes, the library is written, and the stamp comes back. A test can do that with a copy. For two versions, we compile the small game of the last chapter twice, with a different number.

**Update `Tests/CMakeLists.txt`:**

```diff
 vizpsyche_add_game(TestGame game/TestGame.vizproject game/TestGame.cpp)
 vizpsyche_add_game(WrongGame game/TestGame.vizproject game/WrongGame.cpp)
 add_dependencies(VizEngineTests TestGame WrongGame)
+
+# The first one after a change of its code (Chapter 66e)
+vizpsyche_add_game(TestGame2 game/TestGame.vizproject game/TestGame.cpp)
+target_compile_definitions(TestGame PRIVATE TEST_GAME_VERSION=1)
+target_compile_definitions(TestGame2 PRIVATE TEST_GAME_VERSION=2)
+add_dependencies(VizEngineTests TestGame2)
+
 target_compile_definitions(VizEngineTests PRIVATE
     TEST_GAME="$<TARGET_FILE:TestGame>"
+    TEST_GAME_2="$<TARGET_FILE:TestGame2>"
     TEST_WRONG_GAME="$<TARGET_FILE:WrongGame>"
     TEST_ENGINE="$<TARGET_FILE:VizEngine>"
 )
```

```bash
# Windows
curl.exe -L -o Tests\src\GameLibraryTests.cpp https://github.com/altpsyche/vis-psyche/raw/15a9a8c8ddb4830cac218c744579f8b3fac43f8c/Tests/src/GameLibraryTests.cpp
curl.exe -L -o Tests\game\TestGame.cpp https://github.com/altpsyche/vis-psyche/raw/3801425aadf2eced5ee68f64ffea7e535b361624/Tests/game/TestGame.cpp
curl.exe -L -o Tests\game\TestGame.h https://github.com/altpsyche/vis-psyche/raw/3801425aadf2eced5ee68f64ffea7e535b361624/Tests/game/TestGame.h

# Linux
curl -L -o Tests/src/GameLibraryTests.cpp https://github.com/altpsyche/vis-psyche/raw/15a9a8c8ddb4830cac218c744579f8b3fac43f8c/Tests/src/GameLibraryTests.cpp
curl -L -o Tests/game/TestGame.cpp https://github.com/altpsyche/vis-psyche/raw/3801425aadf2eced5ee68f64ffea7e535b361624/Tests/game/TestGame.cpp
curl -L -o Tests/game/TestGame.h https://github.com/altpsyche/vis-psyche/raw/3801425aadf2eced5ee68f64ffea7e535b361624/Tests/game/TestGame.h
```

These three files replace the ones from **Chapter 66d**. The six new tests are at the end of `GameLibraryTests.cpp`:

- **Ten reloads**, from version 1 to 2 and back. Each time, the old library must be gone, and there is only one copy.
- **Builds that cannot be loaded**: from another engine, no library at all, one without a stamp, and one that is missing. The entity that was there before must still be there.
- **A new game that throws**, and the old one comes back. Also with an old one that throws too.
- **Only complete copies.** A second thread builds again and again, as fast as it can, while the player copies. The library is half written most of the time.
- **Copies of dead players** are deleted, those of living ones are not.
- **Without a folder**, nothing is copied, and nothing is reloaded.

One line of the small game is new, and it stands for the renderer:

```cpp
	s_Order->Kept = std::shared_ptr<void>(nullptr, [](void*) { s_Order->Calls += "k"; });
```

The pointer is empty, but it has a deleter, and that is a function of the library. The test keeps it, and lets go of it in the function that it gives to `GameLibrary`. If this came after the library had gone, the test would crash. The letter `k` proves that it ran at all.

No test sees `Engine.cpp`, because it needs a window. That part you have to try yourself.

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

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
cd ../MyGame
cmake --build build
./build/bin/Player build/bin/MyGame.paths.json
```

Leave the player running for all that follows, and open a second terminal in the folder of MyGame. "Build" means `cmake --build build --target MyGame` there, with `--config Debug` on Windows.

### Check it

1. **A change.** Set `Height` to `1.0f`, and build. The duck jumps higher, and the terminal of the player shows what has happened:

   ![Terminal: a line "There is a new version of the game", some lines about deleted buffers, "Game loaded" with the path of libMyGame.so, then the model and the texture of the duck, and "Loaded 5 entities" from duck.scene](../images/66e-log.png)

   The lines with `trace` exist only in a debug build. They show how the meshes of the ground and the duck go, and come back.
2. **A mistake in the code.** Remove a semicolon, and build. The compiler complains, and the player does not notice anything.
3. **A missing function.** Write `void Nowhere();` above `VP_GAME()`, and call it inside. On Linux, the build works, but the log says `Cannot load the game`, with `undefined symbol` and the name, and then `The old game goes on`.
4. **An exception.** Let `VP_GAME()` throw, as in Step 5:

   ```
   [info] There is a new version of the game
   [error] Exception in the game: no ducks today
   [warning] The old version of the game starts again
   [info] Game loaded: .../libMyGame.so
   ```

   Repair it, and build again. The new version starts.
5. **Two players.** Start a second one, change a number, and build once. Both follow. There are two folders in `Player.game`, and after you have closed both windows, there is none.
6. **A changed header.** Add a comment to `Scene.h`, and build. The log says that the engine has changed, and the old game goes on. Start the player again.

### What does it cost?

Measured with MyGame in a debug build, on an RTX 5080:

| | Time |
|---|---|
| Building after a change in `MyGame.cpp` | about 5 s |
| From the end of the build to the new picture | 380 ms |
| In it: the picture stands still | 20 ms |
| The same if the driver has no shader cache | 350 ms |
| The picture stands still with the street scene | 1.8 s |

380 ms is the middle of 12 reloads, between 289 and 478 ms. **Almost all of it is waiting.** The engine looks four times per second, and `FileWatch` wants to see the same time twice. We could look more often, but nobody notices the difference after a build of five seconds.

The new renderer is inside of the 20 ms. The driver has compiled its shaders before, and remembers them. Without this memory, each reload would take 330 ms longer. In the street, it is the textures that take time, because all of them are loaded again.

A reload does not leave anything behind. A game with a sky of its own used 198 MB after the second reload, and 198 MB after the fiftieth.

---

## Limits of the Method

- **The state is lost.** The scene comes from the file each time. Only pause, stop and the speed of the clock stay as they were. If the old game has changed them, the new one starts with that.
- **Models and textures are loaded again each time**, also if nothing about them has changed.
- **Only an exception in `VP_GAME()` brings the old game back.** Later ones end the program, and so does a crash.
- **A changed `.cpp` file of the engine has no effect, and there is no message.** The build makes a new engine, and the game is reloaded and works, because the headers are the same. But the program still runs with the old engine until you start it again.
- **The hash does not see everything.** Other compiler options, such as a sanitizer, are not in it, and neither is a new version of EnTT, glm or spdlog. A header that is missing in the list in `CMakeLists.txt` is a part of the hash, but a change of it does not start a new calculation.
- **If the scene file is broken at the moment of a reload, the scene is empty** until the next build.
- **A game with a `thread_local` variable** can be reloaded, but each old version stays in memory (**Chapter 66d**).
- **A game in another folder needs its stamp.** If you copy the library to another place, copy `libMyGame.so.stamp` as well, or set `HotReload` to `false`.
- **A folder of the user that does not allow programs** (`noexec` on Linux) would stop the copy from loading. `HotReload = false` should help. We have not tried it.
- **Windows.** We have built the programs for Windows with Clang and run them on Linux, in Wine. The tests pass, and the player replaces MyGame after a build. We have not tried Visual Studio with its two commands, or a real Windows. Two things are to be expected there: while the player runs, Windows locks the library of the *engine*, so after a change of the engine the linker should report an error. And a debugger can lock the `.pdb` file of the game, so the next build can fail until you stop debugging.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The game is reloaded, but the new number has no effect | The scene file has a value for this field | Change it there, or remove it there |
| Nothing happens after a build | The build has failed, or you have built another folder than the one the player was started from | Look at the output of the build. The path is in the line `Game loaded:` |
| `There is no complete game` | The stamp is missing: a build is running, the last one has failed, or you have deleted it | Build again. If CMake says that there is nothing to do, delete the library first |
| `The engine has changed, so start the program again` | A header of the engine is different, or only a comment in it | Close the player, and start it again |
| A change in a `.cpp` file of the engine has no effect | The program still runs with the old engine | Start it again |
| The program crashes during a reload | Something outside of the scene and the renderer still has an object of the old game | Let go of it. An application must not keep anything of a game (**Chapter 66d**) |
| The application crashes after a reload | It has a pointer to a part of the renderer, such as `GetPostProcess()` | Get it again in `OnSceneLoaded()` |
| `VizEngineHash.h` is not found | `${HASH_FILE}.stamp` is missing in `add_library()`, so nobody runs the step that writes it | Add the line from Step 6 |

---

## Milestone

**Chapter 66e Complete — Reloading the Game**

At this point, your engine has:

**New code in an open window**: you build, and less than half a second later you see it.

**A build that says when it is ready**, with a file that exists only while the library is complete.

**A safe exchange.** The new game is opened and checked before the old one goes. If it does not fit, nothing happens. If it throws, the old one comes back.

**A check that sees the headers**, so that a game does not run with an engine whose headers are different.

This is also the end of **Part XIV**. When it began, the scene was made in C++ code, and each change needed a new program. Now a scene is a file with entities, prefabs, materials and a sky. The engine loads it, runs it and draws it. The logic of the game is in behaviours that send messages and wait for each other, in a library of its own. And shaders, textures, materials, prefabs, keys and now the code itself can change while you look at them.

---

## Exercises

1. **Predict, then try.** While the player runs, make these changes one after the other: another `Speed` in `Spin`, another `Height` in `Hop`, an exception in `VP_GAME()`, a new field in a component, and a new function in a header of the engine. Write down before each build what the player will do. *Check:* compare with the window and the log. Explain each wrong guess.
2. **The silent case.** If you change a `.cpp` file of the engine, the program goes on with the old engine and does not say so. Let the build write a stamp for the engine too, as it does for the game, and log a warning when it changes. *Check:* change a text in the engine and build: a warning. Change only the game: no warning.

---

## What's Next

You still write scenes in a text editor. To move the duck, you guess three numbers. Everything that a real editor needs is there, except the editor.

**Part XV: Editor** builds it. **Chapter 67: Editor Architecture** starts with a program with docked panels, and a play mode: the game runs on a copy of the scene, and when you stop it, your scene is as you left it. A copy like this could also keep the state of the game when there is a new build.

> **Next:** Chapter 67: Editor Architecture *(planned)*

> **Previous:** [Chapter 66d: The Game as a Library](66d_TheGameAsALibrary.md)

> **Index:** [Table of Contents](INDEX.md)
