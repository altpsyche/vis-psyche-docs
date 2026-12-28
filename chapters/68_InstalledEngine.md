\newpage

# Chapter 68: Installed Engine

A game needs the source code of the whole engine next to it, and compiles a copy of its own. In this chapter, the engine becomes a package: one folder with the library, the player, the editor and the headers. A game finds it with one line, and compiles only itself.

---

## Introduction

Delete the `build` folder of DuckDuckRun and build the game again. It has one source file. CMake compiles 125, because the build file of the game contains this line:

```cmake
add_subdirectory(${VIZPSYCHE_DIR} vis-psyche)
```

It adds the whole engine to the game. That has worked since **Chapter 55**, but look at what it means. With two games, there are two engines on your disk, and two editors. If a friend wants to write a game, they first need our repository, with all submodules and everything that GLFW wants to have on Linux.

Nobody uses a library like that if they do not want to change it. You have never compiled the driver of your graphics card, and still your programs use it. They have two things: a compiled library, and headers that say what is in it.

So could we just copy `libVizEngine.so` and the headers into a folder? We tried, and three things went wrong:

- **The headers want more headers.** `Scene.h` includes EnTT, `Transform.h` includes glm, `Log.h` includes spdlog. These come from our submodules.
- **Paths point back.** The player looks for the engine library in our build folder, and the paths file names the shaders in our source folder. If you delete the repository, nothing starts any more.
- **The engine refuses the game.** It compares the full version of the compiler (**Chapter 66d**). Your friend would need exactly ours, down to the last digit.

**This chapter's solution** is a package that contains everything a game needs, no path that leads out of it, and a check that asks for what really matters.

The idea to keep from this chapter:

> **What you install is a promise. The less it contains, the easier it is to keep.**

---

## What We're Building

![A terminal. The folder VizPsycheEngine contains bin, include, lib and share. In them are the programs Editor and Player, libVizEngine.so, five files for CMake, the shaders, and the headers](../images/68-package.png)

| Class / File | Description |
|---|---|
| **Game.h** | New. One header with everything that a game needs, and nothing of the renderer. |
| **GameLibrary** update | The check asks for the kind of compiler, and not for its version. |
| **VizPsycheGame.cmake** | New. `vizpsyche_add_game()` and its two friends, in a file of their own. |
| **CMakeLists.txt** and those of the engine, the player and the editor, update | What is installed, and where. |
| **VizPsycheConfig.cmake.in** | New. What `find_package(VizPsyche)` reads. |
| **DuckDuckRun** update | A build file of five lines. |
| **Tests/installed/** | New. A project that knows only the package. |

---

## Background

### A package for CMake

`find_package(VizPsyche)` looks for a file with the name `VizPsycheConfig.cmake`. It looks in the folders of the system, and in those that you name in `CMAKE_PREFIX_PATH`. What is in this file is our decision. In the end, there has to be a target that a game can link:

```mermaid
flowchart LR
    A["Source code"] -->|"cmake --build"| B["Build folder"]
    B -->|"cmake --install"| C["Package"]
    C -->|"find_package()"| D["Build of the game"]
    D --> E["DuckDuckRun library"]
    C -->|"Player, Editor"| F["The game runs"]
    E --> F
```

Such a target is an **imported target**. It behaves like one that you have made with `add_library()`: it has a file, include folders and compiler options. But CMake knows that it is finished, and never builds it. We do not have to write it ourselves. `install(EXPORT)` does it, from the target that we already have.

### Which compilers fit together?

Until now, the check has compared the whole version, such as `GCC 16.2.1 20261122`. That is safe, and useless for a package. But what *does* matter? You can think about it for a long time, or try it. We built the engine and the game of our tests five times, put each game into each engine, and ran all 284 tests each time:

| Engine and game from | Result |
|---|---|
| GCC 14 and GCC 16, Release and Debug | All 9 combinations pass |
| Clang 20 and Clang 23 | All 4 combinations pass |
| One from GCC and one from Clang | All 12 combinations crash |

So the version does not matter, at least not between these. The kind of compiler does, and that is surprising. GCC and Clang use the same standard library on Linux, and the same rules for the memory of a class. Usually, you can mix them.

It is EnTT. Your game and the engine both ask the registry for components, and EnTT has to know in both that they mean the same type. So it makes a number from the *name* of the type, and it gets this name from the compiler:

| Type | GCC | Clang |
|---|---|---|
| `Transform` | `VizEngine::Transform` | `VizEngine::Transform` |
| `TestGameOrder*` | `TestGameOrder*` | `TestGameOrder *` |
| `std::string` | `std::__cxx11::basic_string<char>` | `std::basic_string<char>` |

One space, and it is another type. Our own components would even work. But one pointer in the context of the registry is enough, and the engine does not find what the game has put there.

### Debug and Release

On Linux, a Debug game fits into a Release engine, as the table says. That is what you want: the game stops where your debugger should stop, and the engine is still fast.

Visual Studio has *two* standard libraries. In the one for Debug, a `std::string` and a `std::vector` have more members, to find mistakes. If the game passes such a string to a Release engine, the engine reads the wrong bytes. We tried this too: one direction crashes, and the other one hangs. The solution comes in Step 4.

---

## Step 1: A Header for Games

`VizEngine.h` is made for programs such as the Sandbox. It includes the render paths, framebuffers and shaders. Your game uses none of them, but if they were in the package, it *could*. Then somebody would, and from that day on we could not change a render path any more without breaking a game.

**Create `VizEngine/src/VizEngine/Game.h`:**

```cpp
// VizEngine/src/VizEngine/Game.h
// Chapter 68: Installed Engine — everything that a game needs. VizEngine.h is for programs.

#pragma once

// The start of the game: VP_GAME()
#include "VizEngine/Core/GameLibrary.h"

// The engine while it runs: input, clock, scenes, files, log
#include "VizEngine/Engine.h"
#include "VizEngine/Log.h"
#include "VizEngine/Core/Assets.h"
#include "VizEngine/Core/GameClock.h"
#include "VizEngine/Core/Input.h"
#include "VizEngine/Core/InputActions.h"
#include "VizEngine/Core/Paths.h"
#include "VizEngine/Core/SceneRuntime.h"

// What is in a scene
#include "VizEngine/Core/Components.h"
#include "VizEngine/Core/Light.h"
#include "VizEngine/Core/Prefab.h"
#include "VizEngine/Core/Scene.h"
#include "VizEngine/Core/Transform.h"

// Code of a game
#include "VizEngine/Core/Behaviour.h"
#include "VizEngine/Core/ComponentRegistry.h"
#include "VizEngine/Core/Messages.h"
#include "VizEngine/Core/Task.h"

// Text and lines on the screen
#include "VizEngine/GUI/UIManager.h"
#include "VizEngine/Renderer/DebugDraw.h"
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
 )

 set(VIZENGINE_HEADERS
+    src/VizEngine/Game.h
     # Core headers
     src/VizEngine.h
     src/VizEngine/Application.h
```

DuckDuckRun is the first one to try it:

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 // Chapter 66f: A Tiny Complete Game — a duck has to cross the street.
 // Chapter 66g: Life — nothing in the room stands still.

-#include <VizEngine.h>
+#include <VizEngine/Game.h>
 #include <algorithm>
 #include <cmath>
 #include <optional>
```

It compiles without another change. These includes lead to 39 of the 86 headers of the engine, because a header includes others. `Components.h` needs `Mesh.h`, and that one needs `VertexArray.h`. So the border is not perfect: some classes for OpenGL are still visible. But the 47 others are ours alone.

**Do not expect a faster compiler.** We hoped for it, and measured 7.0 instead of 7.1 seconds for DuckDuckRun. Most of the time goes into EnTT, glm and spdlog, and a game needs these.

---

## Step 2: A Fairer Check

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 #include <functional>
 #include <utility>

-// Engine and game only fit together if all of this is the same: the size of a std::string or of a Scene depends on it
-#if defined(__clang__)
-	#define VP_COMPILER __VERSION__  // Contains the word Clang
-#elif defined(__GNUC__)
-	#define VP_COMPILER "GCC " __VERSION__
+// Engine and game only fit together if all of this is the same. The version of the compiler is not in it,
+// because different ones fit (Chapter 68). The kind of compiler matters: EnTT makes the number of a type from its name,
+// and GCC writes "A*" where Clang writes "A *"
+#if defined(_MSC_VER)
+	#ifdef __clang__
+		#define VP_COMPILER_NAME "Clang for MSVC"
+	#else
+		#define VP_COMPILER_NAME "MSVC"
+	#endif
+	#ifdef _DEBUG  // Another standard library, with other sizes
+		#define VP_COMPILER VP_COMPILER_NAME ", Debug"
+	#else
+		#define VP_COMPILER VP_COMPILER_NAME ", Release"
+	#endif
+#elif defined(_LIBCPP_VERSION)
+	#define VP_COMPILER "Clang with libc++"
+#elif defined(__clang__)
+	#define VP_COMPILER "Clang"
 #else
-	#define VP_TEXT_OF(value) #value
-	#define VP_TEXT(value) VP_TEXT_OF(value)
-	#define VP_COMPILER "MSVC " VP_TEXT(_MSC_FULL_VER)
+	#define VP_COMPILER "GCC"
 #endif
-#ifdef VP_DEBUG_BUILD
-	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION " (" VP_ENGINE_HASH "), " VP_COMPILER ", Debug"
-#else
-	#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION " (" VP_ENGINE_HASH "), " VP_COMPILER ", Release"
-#endif
+#define VP_GAME_BUILD "engine " VP_ENGINE_VERSION " (" VP_ENGINE_HASH "), " VP_COMPILER

 // Not VizEngine_API: that one says "import" in a game on Windows
 #ifdef VP_PLATFORM_WINDOWS
```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 				return false;
 			}
 		}
-		return Start(next, OpenGame(next, "Build both together again"));
+		return Start(next, OpenGame(next, "Build it with the engine and the kind of compiler of this program"));
 	}

 	bool GameLibrary::ReloadChanged(const std::function<void()>& beforeUnload)
```

**The version of the engine and the hash of its headers stay.** They must be equal, to the last digit. A compiler in a new version keeps the layout of a class. We do not: a new member in `Scene` changes everything behind it.

**`_MSC_VER` comes first.** There is a Clang that takes the place of Microsoft's compiler, `clang-cl`. It defines both names. It uses the library of Microsoft, but writes the names of types as Clang does, so it is a kind of its own.

**`_DEBUG`** is not from us. Visual Studio defines it for a program that uses the Debug library. Our own `VP_DEBUG_BUILD` would be the wrong question here, as you will see in Step 4.

**`_LIBCPP_VERSION`** is there if Clang uses its own standard library, libc++. There, a `std::string` has another size.

---

## Step 3: One File for Both

A game in a package needs `vizpsyche_add_game()` too. The function is in the `CMakeLists.txt` of the engine, and that file is not in the package. So the functions move into a file of their own, and both ways include it:

**Create `VizEngine/cmake/VizPsycheGame.cmake`:**

```cmake
# Chapter 68: The functions for projects and games. The source tree and the installed package both use this file.

# Writes a paths file. It says where the engine, the project and the library of the game are.
# "library" is empty if the program contains its game itself (Chapter 66d)
function(vizpsyche_write_paths file project_file library)
    get_filename_component(project_file "${project_file}" ABSOLUTE)
    if(NOT EXISTS "${project_file}")
        message(FATAL_ERROR "There is no project file ${project_file}")
    endif()
    get_property(resources GLOBAL PROPERTY VIZPSYCHE_RESOURCES)  # Source tree or package (Chapter 68)
    file(GENERATE OUTPUT "${file}" CONTENT "{
  \"engine\": \"${resources}\",
  \"project\": \"${project_file}\",
  \"library\": \"${library}\"
}
")
endfunction()

# For a program: <program>.paths.json next to it, so it finds its files from any working directory
function(vizpsyche_add_project target project_file)
    vizpsyche_write_paths("$<TARGET_FILE_DIR:${target}>/$<TARGET_FILE_BASE_NAME:${target}>.paths.json"
        "${project_file}" "")
endfunction()

# For a game: a library that the player loads, and <game>.paths.json next to the player (Chapter 66d),
# or next to the game if the engine is installed (Chapter 68).
# The source files come after the project file
function(vizpsyche_add_game target project_file)
    add_library(${target} MODULE ${ARGN})  # MODULE: nobody links it, a program loads it
    target_link_libraries(${target} PRIVATE VizPsyche::VizEngine)
    add_dependencies(${target} VizPsyche::Player)

    # Without this, GCC marks some static variables in a way that keeps the library in memory forever
    target_compile_options(${target} PRIVATE $<$<CXX_COMPILER_ID:GNU>:-fno-gnu-unique>)

    # Without this, Visual Studio believes that an extern "C" function such as VP_GAME() never throws
    if(MSVC)
        target_compile_options(${target} PRIVATE /EHc-)
    endif()

    # The player looks at this file, and not at the library, which can take seconds to write (Chapter 66e).
    # While it exists, the library is complete
    set(stamp "$<TARGET_FILE:${target}>.stamp")
    add_custom_command(TARGET ${target} PRE_LINK COMMAND ${CMAKE_COMMAND} -E rm -f "${stamp}" VERBATIM)
    add_custom_command(TARGET ${target} POST_BUILD COMMAND ${CMAKE_COMMAND} -E touch "${stamp}" VERBATIM)

    get_target_property(is_installed VizPsyche::Player IMPORTED)
    if(is_installed)
        set(paths_file "$<TARGET_FILE_DIR:${target}>/${target}.paths.json")
    else()
        set(paths_file "$<TARGET_FILE_DIR:Player>/${target}.paths.json")
    endif()
    vizpsyche_write_paths("${paths_file}" "${project_file}" "$<TARGET_FILE:${target}>")

    # What Visual Studio starts for this library
    set_target_properties(${target} PROPERTIES
        VS_DEBUGGER_COMMAND "$<TARGET_FILE:VizPsyche::Player>"
        VS_DEBUGGER_COMMAND_ARGUMENTS "\"${paths_file}\""
    )
endfunction()
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
 # =============================================================================
 # Projects (Chapter 55)
 # =============================================================================
-# Writes a paths file. It says where the engine, the project and the library of the game are.
-# "library" is empty if the program contains its game itself (Chapter 66d)
-function(vizpsyche_write_paths file project_file library)
-    get_filename_component(project_file "${project_file}" ABSOLUTE)
-    if(NOT EXISTS "${project_file}")
-        message(FATAL_ERROR "There is no project file ${project_file}")
-    endif()
-    file(GENERATE OUTPUT "${file}" CONTENT "{
-  \"engine\": \"${CMAKE_CURRENT_FUNCTION_LIST_DIR}/src/resources\",
-  \"project\": \"${project_file}\",
-  \"library\": \"${library}\"
-}
-")
-endfunction()
-
-# For a program: <program>.paths.json next to it, so it finds its files from any working directory
-function(vizpsyche_add_project target project_file)
-    vizpsyche_write_paths("$<TARGET_FILE_DIR:${target}>/$<TARGET_FILE_BASE_NAME:${target}>.paths.json"
-        "${project_file}" "")
-endfunction()
-
-# For a game: a library that the player loads, and <game>.paths.json next to the player (Chapter 66d).
-# The source files come after the project file
-function(vizpsyche_add_game target project_file)
-    add_library(${target} MODULE ${ARGN})  # MODULE: nobody links it, a program loads it
-    target_link_libraries(${target} PRIVATE VizEngine)
-    add_dependencies(${target} Player)
-
-    # Without this, GCC marks some static variables in a way that keeps the library in memory forever
-    target_compile_options(${target} PRIVATE $<$<CXX_COMPILER_ID:GNU>:-fno-gnu-unique>)
-
-    # Without this, Visual Studio believes that an extern "C" function such as VP_GAME() never throws
-    if(MSVC)
-        target_compile_options(${target} PRIVATE /EHc-)
-    endif()
-
-    # The player looks at this file, and not at the library, which can take seconds to write (Chapter 66e).
-    # While it exists, the library is complete
-    set(stamp "$<TARGET_FILE:${target}>.stamp")
-    add_custom_command(TARGET ${target} PRE_LINK COMMAND ${CMAKE_COMMAND} -E rm -f "${stamp}" VERBATIM)
-    add_custom_command(TARGET ${target} POST_BUILD COMMAND ${CMAKE_COMMAND} -E touch "${stamp}" VERBATIM)
-
-    set(paths_file "$<TARGET_FILE_DIR:Player>/${target}.paths.json")
-    vizpsyche_write_paths("${paths_file}" "${project_file}" "$<TARGET_FILE:${target}>")
-
-    # What Visual Studio starts for this library
-    set_target_properties(${target} PROPERTIES
-        VS_DEBUGGER_COMMAND "$<TARGET_FILE:Player>"
-        VS_DEBUGGER_COMMAND_ARGUMENTS "\"${paths_file}\""
-    )
-endfunction()
+set_property(GLOBAL PROPERTY VIZPSYCHE_RESOURCES "${CMAKE_CURRENT_SOURCE_DIR}/src/resources")
+include(cmake/VizPsycheGame.cmake)
+
+# =============================================================================
+# Installed Engine (Chapter 68)
+# =============================================================================
+# The package calls the library VizPsyche::VizEngine. With this, it has the same name in the source tree
+add_library(VizPsyche::VizEngine ALIAS VizEngine)
```

**Update `Player/CMakeLists.txt`:**

```diff
 else()
     target_compile_options(Player PRIVATE -Wall -Wextra -Wpedantic)
 endif()
+
+# A part of the package (Chapter 68). A game has to know where the player is, see vizpsyche_add_game()
+add_executable(VizPsyche::Player ALIAS Player)
```

Three things in these functions are new:

**`VIZPSYCHE_RESOURCES`** says where the shaders are. Only the one who includes the file knows it: the source tree or the package. It is a *global property*, because a variable of the engine's folder would not be visible in the folder of the game.

**`VizPsyche::VizEngine`** is a name with a namespace. Packages do this by custom, and there is a good reason. If CMake does not find a target `VizEngine`, it believes that you mean a library of the system, and you get an error from the linker, much later. With `::`, it can only be a target, and CMake stops at once. In the source tree, we give the same names with `ALIAS`, so the functions do not have to ask where they are.

**The paths file is in another folder** if the engine is installed. It has always been next to the player. But the package may be in a folder where you cannot write, and ten games share it. So the file is next to the library of the game now.

---

## Step 4: What Is in the Package

First, the programs have to find the engine library after they have moved. On Linux, a program contains a list of folders for that. CMake writes the build folder into it, and we need something else for the package:

**Update `CMakeLists.txt`:**

```diff
 set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)
 set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/lib)
 set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/lib)
+
+# Where an installed program looks for the engine library: from its own folder, so the whole package can be moved
+# (Chapter 68). Windows looks in the folder of the program without being told
+if(UNIX)
+    set(CMAKE_INSTALL_RPATH "$ORIGIN/../lib")
+endif()

 # Platform
 if(WIN32)
```

**`$ORIGIN`** is the folder of the program itself. The system replaces it at each start. So the package works in any folder, as long as `bin` and `lib` stay together. Windows needs nothing: it looks next to the program, and CMake installs a DLL into `bin`.

Now the main part. An `install()` line does nothing during the build. It writes down what `cmake --install` should copy:

**Update `VizEngine/CMakeLists.txt`:**

```diff
 # =============================================================================
 # The package calls the library VizPsyche::VizEngine. With this, it has the same name in the source tree
 add_library(VizPsyche::VizEngine ALIAS VizEngine)
+
+# Game.h and everything that it includes. Nobody else sees the other headers, so we can change them
+set(GAME_HEADERS
+    VizEngine/Core.h
+    VizEngine/Core/Assets.h
+    VizEngine/Core/Behaviour.h
+    VizEngine/Core/Bounds.h
+    VizEngine/Core/CPUTimer.h
+    VizEngine/Core/Camera.h
+    VizEngine/Core/ComponentRegistry.h
+    VizEngine/Core/Components.h
+    VizEngine/Core/FileWatch.h
+    VizEngine/Core/GameClock.h
+    VizEngine/Core/GameLibrary.h
+    VizEngine/Core/Input.h
+    VizEngine/Core/InputActions.h
+    VizEngine/Core/Light.h
+    VizEngine/Core/Material.h
+    VizEngine/Core/Mesh.h
+    VizEngine/Core/Messages.h
+    VizEngine/Core/Model.h
+    VizEngine/Core/Paths.h
+    VizEngine/Core/Prefab.h
+    VizEngine/Core/Scene.h
+    VizEngine/Core/SceneRuntime.h
+    VizEngine/Core/Settings.h
+    VizEngine/Core/Task.h
+    VizEngine/Core/TimeAverages.h
+    VizEngine/Core/Transform.h
+    VizEngine/Core/UUID.h
+    VizEngine/Engine.h
+    VizEngine/GUI/UIManager.h
+    VizEngine/Game.h
+    VizEngine/Log.h
+    VizEngine/OpenGL/IndexBuffer.h
+    VizEngine/OpenGL/Texture.h
+    VizEngine/OpenGL/VertexArray.h
+    VizEngine/OpenGL/VertexBuffer.h
+    VizEngine/OpenGL/VertexBufferLayout.h
+    VizEngine/Renderer/DebugDraw.h
+    VizEngine/Renderer/RenderPassData.h
+    VizEngine/Renderer/Sky.h
+)
+foreach(header IN LISTS GAME_HEADERS)
+    get_filename_component(folder ${header} DIRECTORY)
+    install(FILES src/${header} DESTINATION include/${folder})
+endforeach()
+
+# What these headers include themselves. The folder keeps our GLM apart from the one of the system
+install(
+    DIRECTORY
+        include/
+        ${CMAKE_CURRENT_BINARY_DIR}/generated/
+        vendor/glm/glm/
+        vendor/spdlog/include/
+        vendor/entt/src/
+    DESTINATION include/vizpsyche-vendor
+    FILES_MATCHING PATTERN "*.h" PATTERN "*.hpp" PATTERN "*.inl"
+)
+target_include_directories(VizEngine PUBLIC
+    $<INSTALL_INTERFACE:include>
+    $<INSTALL_INTERFACE:include/vizpsyche-vendor>
+)
+
+set(RESOURCES_FOLDER share/vizpsyche/resources)
+install(DIRECTORY src/resources/ DESTINATION ${RESOURCES_FOLDER})
+
+# The library, and a file that describes it to CMake. Player/CMakeLists.txt adds the player to the same file
+set(PACKAGE_FOLDER lib/cmake/VizPsyche)
+install(TARGETS VizEngine EXPORT VizPsycheTargets)
+install(EXPORT VizPsycheTargets NAMESPACE VizPsyche:: DESTINATION ${PACKAGE_FOLDER})
+if(MSVC)
+    install(FILES $<TARGET_PDB_FILE:VizEngine> DESTINATION bin OPTIONAL)  # For the debugger
+endif()
+
+# What find_package(VizPsyche) looks for
+include(CMakePackageConfigHelpers)
+configure_package_config_file(cmake/VizPsycheConfig.cmake.in VizPsycheConfig.cmake
+    INSTALL_DESTINATION ${PACKAGE_FOLDER}
+    PATH_VARS RESOURCES_FOLDER
+)
+write_basic_package_version_file(VizPsycheConfigVersion.cmake
+    VERSION ${VizPsyche_VERSION}
+    COMPATIBILITY SameMinorVersion
+)
+install(
+    FILES
+        ${CMAKE_CURRENT_BINARY_DIR}/VizPsycheConfig.cmake
+        ${CMAKE_CURRENT_BINARY_DIR}/VizPsycheConfigVersion.cmake
+        cmake/VizPsycheGame.cmake
+    DESTINATION ${PACKAGE_FOLDER}
+)
```

**The list of headers** is written by hand. We could install all of `src` with one line. But then the border from Step 1 would be a wish, and not a border. If you forget a header, the test of Step 6 fails.

**The libraries of others are in a folder of their own**, `vizpsyche-vendor`. Many Linux systems have glm in `/usr/include`, in another version. The game must use the one that the engine was compiled with. The folder `generated` contains the hash. We copy it and do not calculate it again, because in the package, half of the headers are missing.

**`$<INSTALL_INTERFACE:...>`** is the counterpart of `$<BUILD_INTERFACE:...>`. The target has two lists of include folders: one for a game that builds the engine, and one for a game that finds it. The paths in the second one begin at the package. Without the two words around them, CMake would write our source folder into the package, and it refuses to do that.

**`install(TARGETS ... EXPORT)`** copies the library and notes it in a list with the name `VizPsycheTargets`. `install(EXPORT)` writes this list as a file, with the namespace in front of each name.

**`SameMinorVersion`**: a game that asks for 1.0 gets 1.0.5, but not 1.1.

The player belongs to the same list, because the functions need it as a target. The editor is only a program:

**Update `Player/CMakeLists.txt`:**

```diff

 # A part of the package (Chapter 68). A game has to know where the player is, see vizpsyche_add_game()
 add_executable(VizPsyche::Player ALIAS Player)
+install(TARGETS Player EXPORT VizPsycheTargets)
```

**Update `Editor/CMakeLists.txt`:**

```diff

 # What it opens without an argument
 vizpsyche_add_project(Editor ../Sandbox/Sandbox.vizproject)
+
+# A part of the package (Chapter 68)
+install(TARGETS Editor)
```

One file is missing, the one that `find_package()` reads. It is a template:

**Create `VizEngine/cmake/VizPsycheConfig.cmake.in`:**

```cmake
# Chapter 68: What find_package(VizPsyche) reads. CMake replaces the names between two @ when the engine is built.
@PACKAGE_INIT@

# The game and the engine need the same kind of compiler, see VP_COMPILER in GameLibrary.h.
# Older versions than these were not tested. The rule of Microsoft is: not older than the one of the library
set(kind "@CMAKE_CXX_COMPILER_ID@@CMAKE_CXX_SIMULATE_ID@")
set(oldest "@CMAKE_CXX_COMPILER_VERSION@")
if(kind STREQUAL "GNU" AND oldest VERSION_GREATER 14)
    set(oldest 14)
elseif(kind MATCHES "^Clang" AND oldest VERSION_GREATER 20)
    set(oldest 20)
endif()

if(NOT "${CMAKE_CXX_COMPILER_ID}${CMAKE_CXX_SIMULATE_ID}" STREQUAL kind OR CMAKE_CXX_COMPILER_VERSION VERSION_LESS oldest)
    set(VizPsyche_FOUND FALSE)
    set(VizPsyche_NOT_FOUND_MESSAGE "This engine needs a game from the compiler ${kind}, version ${oldest} or newer. \
Yours is ${CMAKE_CXX_COMPILER_ID}${CMAKE_CXX_SIMULATE_ID} ${CMAKE_CXX_COMPILER_VERSION}. Choose another one with -DCMAKE_CXX_COMPILER=")
    return()
endif()

# Without a build type, CMake sets no flags at all (Chapter 54)
get_property(is_multi_config GLOBAL PROPERTY GENERATOR_IS_MULTI_CONFIG)
if(NOT is_multi_config AND NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING "Debug, Release or RelWithDebInfo" FORCE)
endif()

include("${CMAKE_CURRENT_LIST_DIR}/VizPsycheTargets.cmake")

# Visual Studio has two standard libraries, and game and engine need the same one. So a Debug game takes the one of
# the engine. It still has no optimization and all assertions, but fits into a Release engine, as on Linux
if(MSVC)
    get_target_property(configurations VizPsyche::VizEngine IMPORTED_CONFIGURATIONS)
    if(configurations STREQUAL "DEBUG")
        set(CMAKE_MSVC_RUNTIME_LIBRARY MultiThreadedDebugDLL)
    else()
        set(CMAKE_MSVC_RUNTIME_LIBRARY MultiThreadedDLL)
    endif()
endif()

set_property(GLOBAL PROPERTY VIZPSYCHE_RESOURCES "@PACKAGE_RESOURCES_FOLDER@")
include("${CMAKE_CURRENT_LIST_DIR}/VizPsycheGame.cmake")
```

**`@PACKAGE_INIT@`** becomes a few lines that find out where the package is. `@PACKAGE_RESOURCES_FOLDER@` builds on that. So this file contains no fixed path either.

**The check for the compiler is here a second time.** The one in `GameLibrary.h` is the last line of defense, when the game is already built. Here, the answer comes in the first second, and it can say what to do. We set `VizPsyche_FOUND` to `FALSE` and do not call `message(FATAL_ERROR)`, so CMake can go on looking, and maybe finds another package that fits.

**The oldest version** is the oldest one that we have tried. For Visual Studio, it is the version of the package itself: Microsoft promises that a new compiler can use old libraries, but not the other way around.

**A build type, if there is none.** So far, the `CMakeLists.txt` of the engine has done this for the game too. Without it, a new game would be neither fast nor made for a debugger.

**`CMAKE_MSVC_RUNTIME_LIBRARY`** solves the problem from the beginning. Visual Studio always starts with Debug, and the package contains a Release engine. So the first build of every new user would be refused. But "Debug" is only a bundle of options: no optimization, our assertions, and the other standard library. We exchange the last one and keep the rest. All 284 tests pass with such games.

> [!NOTE]
> The game gets the C++ version, the macros and some options from the target of the engine. A target cannot pass on the choice of the standard library, so this one is a variable of the whole project.

Now make the package. We want a fast engine, but you should still see its functions in the debugger. That is `RelWithDebInfo`: a release build with debug information.

```bash
# Windows
cmake -B build
cmake --build build --config RelWithDebInfo
cmake --install build --config RelWithDebInfo --prefix ../VizPsycheEngine

# Linux
cmake -B build-release -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build-release
cmake --install build-release --prefix ../VizPsycheEngine
```

Look into the folder `VizPsycheEngine`. It is the picture from the beginning. Yours is larger or smaller, depending on the build type.

---

## Step 5: The Game Finds the Engine

**Update `../DuckDuckRun/CMakeLists.txt`:**

```diff
 cmake_minimum_required(VERSION 3.21)
-project(DuckDuckRun LANGUAGES C CXX)
+project(DuckDuckRun LANGUAGES CXX)

-# The folder of the engine. Give it once: cmake -S . -B build -DVIZPSYCHE_DIR=<path to vis-psyche>
-set(VIZPSYCHE_DIR "" CACHE PATH "Folder of the VizPsyche repository")
-
-# On Windows, a program finds the engine library only in its own folder
-set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)
-
-add_subdirectory(${VIZPSYCHE_DIR} vis-psyche)
+# The installed engine. Give its folder once: cmake -S . -B build -DCMAKE_PREFIX_PATH=<folder of the package>
+find_package(VizPsyche 1.0 REQUIRED)

 vizpsyche_add_game(DuckDuckRun DuckDuckRun.vizproject src/DuckDuckRun.cpp)
```

**No C any more.** The game was a project with C *and* C++ only because the engine contains C files.

The build folder still has the settings of the old way. Delete it once:

```bash
# Windows
cd ..\DuckDuckRun
rmdir /s /q build
cmake -B build -DCMAKE_PREFIX_PATH=../VizPsycheEngine
cmake --build build --config Debug
..\VizPsycheEngine\bin\Editor.exe build\Debug\DuckDuckRun.paths.json

# Linux
cd ../DuckDuckRun
rm -r build
cmake -B build -DCMAKE_PREFIX_PATH=../VizPsycheEngine
cmake --build build
../VizPsycheEngine/bin/Editor build/DuckDuckRun.paths.json
```

Roll the wheel back until you see the room:

![The installed editor with DuckDuckRun: the room from above with cars, books and the duck, and the console below](../images/68-editor.png)

**The old way still works.** `add_subdirectory()` is for you, if you change the engine and the game at the same time. `find_package()` is for everybody who only wants to write a game.

---

## Step 6: A Test That Knows Nothing

A package has a special kind of mistake: it works on your computer. You forget a header, but the compiler finds it in the source folder. You leave an absolute path in a file, and it leads to a folder that exists, for you.

So the test has to forget the repository. It installs the engine, *moves* the package to another place, and builds a small project that has only `find_package()`:

**Create `Tests/installed/CMakeLists.txt`:**

```cmake
# Chapter 68: A project that knows only the installed engine. RunTest.cmake builds it, and not the engine itself.
cmake_minimum_required(VERSION 3.21)
project(InstalledGame LANGUAGES CXX)

find_package(VizPsyche 1.0 REQUIRED)
vizpsyche_add_game(InstalledGame InstalledGame.vizproject src/InstalledGame.cpp)

# Does what the player does, without a window
add_executable(LoadGame src/LoadGame.cpp)
target_link_libraries(LoadGame PRIVATE VizPsyche::VizEngine)
if(WIN32)
    add_custom_command(TARGET LoadGame POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_RUNTIME_DLLS:LoadGame> $<TARGET_FILE_DIR:LoadGame>
        COMMAND_EXPAND_LISTS)
endif()

enable_testing()
add_test(NAME LoadGame COMMAND LoadGame $<TARGET_FILE_DIR:InstalledGame>/InstalledGame.paths.json)
```

**Create `Tests/installed/InstalledGame.vizproject`:**

```json
{
  "name": "Installed Game",
  "assets": "."
}
```

**Create `Tests/installed/src/InstalledGame.cpp`:**

```cpp
// Tests/installed/src/InstalledGame.cpp
// Chapter 68: A game with a behaviour, a coroutine and a message. If a header is missing in the package, it does not compile.

#include <VizEngine/Game.h>

using namespace VizEngine;

struct Step { float Height = 0.0f; };

struct Climber : Behaviour
{
	float Height = 2.0f;

	void OnStart() override { Run(Climb()); }
	void OnStep(const Step& step, entt::entity) { Get<Transform>().Position.y += step.Height; }

	Task Climb()
	{
		co_await Seconds{ 0.5f };
		Messages::Send(GetScene(), GetEntity(), Step{ Height });
	}
};

VP_GAME(SceneRuntime& runtime)
{
	ComponentRegistry::Register<Climber>("Climber").Field("Height", &Climber::Height).Receives<&Climber::OnStep>();

	Scene& scene = runtime.GetScene();
	const entt::entity entity = scene.Create("Climber");
	scene.GetRegistry().emplace<Transform>(entity);
	scene.GetRegistry().emplace<Climber>(entity);
}
```

**Create `Tests/installed/src/LoadGame.cpp`:**

```cpp
// Tests/installed/src/LoadGame.cpp
// Chapter 68: Loads the game from a paths file, as the player does, but without a window. The exit code says if it works.

#include <VizEngine/Game.h>

#include <iostream>

using namespace VizEngine;

static int Fail(const std::string& text)
{
	std::cerr << text << "\n";
	return 1;
}

int main(int, char** argv)
{
	Log::Init();
	const std::string error = Paths::Init(argv[1]);  // Fails if the package has no shaders
	if (!error.empty()) return Fail(error);

	SceneRuntime runtime;
	GameLibrary game{ runtime };
	if (!game.Load(Paths::GetGameLibrary())) return Fail("The game was not loaded");

	for (int i = 0; i < 10; i++)
	{
		runtime.SwitchBehaviours();
		runtime.Update(0.1f, 1.0f);
	}
	for (auto [entity, transform] : runtime.GetScene().GetRegistry().view<Transform>().each())
		return transform.Position.y == 2.0f ? 0 : Fail("The game has not done its work");
	return Fail("The game has no entity");
}
```

The game uses a behaviour, a coroutine and a message, so that code from the engine and code from the game really have to work together. `LoadGame` does what the player does, but without a window. It checks at the end that the climber is where it should be.

**Create `Tests/installed/RunTest.cmake`:**

```cmake
# Chapter 68: ctest runs this file.
#   cmake -DBUILD=<build folder of the engine> -DCONFIG= -DGENERATOR= -DCOMPILER= -P RunTest.cmake

set(folder ${BUILD}/installed)
file(REMOVE_RECURSE ${folder})  # A header that is no longer in the package must not stay

function(run)
    execute_process(COMMAND ${ARGN} RESULT_VARIABLE result)
    if(NOT result EQUAL 0)
        message(FATAL_ERROR "Failed: ${ARGN}")
    endif()
endfunction()

# Moved after the installation: nothing may contain the old path
run(${CMAKE_COMMAND} --install ${BUILD} --config ${CONFIG} --prefix ${folder}/first)
file(RENAME ${folder}/first ${folder}/engine)

run(${CMAKE_COMMAND} -S ${CMAKE_CURRENT_LIST_DIR} -B ${folder}/game -G ${GENERATOR}
    -DCMAKE_PREFIX_PATH=${folder}/engine -DCMAKE_CXX_COMPILER=${COMPILER} -DCMAKE_BUILD_TYPE=${CONFIG})
run(${CMAKE_COMMAND} --build ${folder}/game --config ${CONFIG} --parallel)
run(${CMAKE_CTEST_COMMAND} --test-dir ${folder}/game --build-config ${CONFIG} --output-on-failure)
```

**Update `Tests/CMakeLists.txt`:**

```diff

 # ctest runs the program. Its exit code says if all tests passed
 add_test(NAME VizEngineTests COMMAND VizEngineTests)
+
+# Installs the engine, moves it, and builds a game that knows nothing else (Chapter 68)
+add_test(NAME InstalledEngine COMMAND ${CMAKE_COMMAND}
+    -DBUILD=${CMAKE_BINARY_DIR}
+    -DCONFIG=$<CONFIG>
+    -DGENERATOR=${CMAKE_GENERATOR}
+    -DCOMPILER=${CMAKE_CXX_COMPILER}
+    -P ${CMAKE_CURRENT_SOURCE_DIR}/installed/RunTest.cmake
+)
```

The script calls CMake from CMake. It is not pretty, but it runs on Windows and Linux without another language. The project is not added with `add_subdirectory()`. That would be the mistake that we are looking for: inside of our build, it would see all of our targets.

---

## Build and Run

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

There are two tests now. `InstalledEngine` takes some seconds, because it compiles.

### Check it

1. **Move it.** Rename `VizPsycheEngine` to something else, and start its editor with the same paths file as in Step 5. The program finds its library, but the shaders are missing: the paths file belongs to the game, and still has the old folder. Configure the game again with the new folder. Now it starts. Then change the name back, and configure once more.
2. **A header that is not for you.** Write `#include <VizEngine/Renderer/SceneRenderer.h>` into `DuckDuckRun.cpp`. The compiler does not find it. Remove the line.
3. **Another compiler.** On Linux, if you have both, configure the game with the one that you have *not* used for the engine:

   ![A terminal. CMake with clang++ stops: the package was found, but it needs a game from the compiler GNU, version 14 or newer, and yours is Clang](../images/68-refused.png)

   Delete the folder `build-clang` afterwards.
4. **Reloading still works.** Leave the installed editor open, change a number in `DuckDuckRun.cpp`, and build. The game is replaced (**Chapter 66e**).
5. **A missing header.** Delete the line `VizEngine/Core/TimeAverages.h` from `GAME_HEADERS`, and run `ctest`. Only `InstalledEngine` fails, and names the file. Put the line back.

---

## What Does It Cost?

Measured on Linux with a Ryzen 9 7950X3D and GCC 16, as `RelWithDebInfo`. The first column used 16 processes, the second one had only one file to compile:

| DuckDuckRun | With the source code | With the package |
|---|---|---|
| Configure and build, from nothing | 42 s | 10 s |
| Size of its build folder | 609 MB | 20 MB |

The package has 217 MB. Almost all of it is debug information: the engine library alone has 174 MB, and only 6.4 MB without it. The headers have 5.8 MB, and 5.6 MB of that are the three libraries of others.

---

## Limits of the Method

- **The editor needs an argument.** Without one, it looks for the Sandbox, and that is not in the package. It only says that there is no paths file.
- **Each new engine needs a new build of each game.** The hash is exact. This is honest, because we change our headers in every chapter.
- **The border has holes.** `Texture.h` still brings the names of OpenGL into every game.
- **A game with its own glm or EnTT** in another version is not noticed. The check sees only the headers of the engine.
- **The package contains the work of others**: glm, EnTT, spdlog and glad as headers, GLFW, ImGui and more in the library. If you give it to somebody, their license texts have to go with it. They are not in it yet.
- **It runs only on systems like yours.** A Linux with an older C library than the one of your computer cannot load it.
- **Not tried:** GCC before 14 and Clang before 20 in this combination, Visual Studio, and a real Windows. We built the package for Windows with `clang-cl` and the library of Microsoft, and ran it in Wine on Linux. All tests pass there, and DuckDuckRun starts in the player and the editor.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `Could not find a package configuration file provided by "VizPsyche"` | `CMAKE_PREFIX_PATH` does not lead to the package | Give the folder that contains `bin` and `lib`, not `lib/cmake` |
| `This engine needs a game from the compiler ...` | Another kind of compiler, or an old one | Choose it with `-DCMAKE_CXX_COMPILER=`, in a new build folder |
| `The game does not fit this program`, with two numbers in brackets | The headers of the engine have changed after the installation | Install the engine again, then build the game |
| `Target "VizEngine" INTERFACE_INCLUDE_DIRECTORIES property contains path ... which is prefixed in the source directory` | An include folder without `$<BUILD_INTERFACE:...>` | One path for the build, and one with `$<INSTALL_INTERFACE:...>` |
| `error while loading shared libraries: libVizEngine.so` | No `$ORIGIN`, or `CMAKE_INSTALL_RPATH` is set after the targets | Set it before the first `add_subdirectory()` |
| A header is missing in the package, but the test passes | An old package is in the folder | Delete the folder before you install |
| `No shaders of the engine in ...` | The package was moved after the game was configured | Configure the game again |

---

## Milestone

**Chapter 68 Complete — Installed Engine**

At this point, your engine has:

**A package**: library, player, editor, shaders and headers in one folder that you can move.

**A small public side**, `Game.h`, and 47 headers that nobody else sees.

**A check that asks the right question**, found by trying 25 combinations.

**A test that forgets the repository.**

**A game with a build file of five lines.**

---

## Exercises

1. **A small package.** `cmake --install` has the option `--strip`. Make a second package with it, in another folder. *Check:* the engine library has less than 10 MB, and DuckDuckRun starts in this editor too. Then stop the player with a debugger, and look at the names of the functions of the engine in the call stack. What is missing?
2. **No more typing.** CMake reads a file `CMakePresets.json` in the folder of a project. Write one for DuckDuckRun that knows the folder of the engine and the build folder. *Check:* delete the build folder. `cmake --preset default` and `cmake --build build` are enough.
3. **One more header.** A game cannot save a scene, because `Core/SceneFile.h` is not in the package. Add it to `Game.h` and to `GAME_HEADERS`, and call one of its functions in `InstalledGame.cpp`. *Check:* with the line only in `Game.h`, `InstalledEngine` fails and names the file. With both, it passes.

---

## What's Next

Somebody can write a game now without our source code. But they start with an empty folder, and have to know what goes into a `CMakeLists.txt`, a project file and a `VP_GAME()`. The installed editor cannot help, because it only opens what a paths file names.

**Chapter 68b: Creating and Opening Projects** gives it a start screen that opens projects, creates new ones, and builds the game.

> **Next:** Chapter 68b: Creating and Opening Projects *(planned)*

> **Previous:** [Chapter 67f: Never Losing Work](67f_NeverLosingWork.md)

> **Index:** [Table of Contents](INDEX.md)
