\newpage

# Chapter 67b: The Editor Program

The Sandbox shows what our engine can do. But everything it shows was decided in its code. In this chapter, we start a second program: an editor. It opens the project of any game, shows the scene in a panel, and lets you fly through it with a camera of its own. It cannot change anything yet. First, it needs a place to stand on.

---

## Introduction

Say you want to move a car in the first level of DuckDuckRun. Today, you open `level1.scene` in a text editor, change a number, and start the game. Then you look at the car through the camera of the game, because there is no other one. If the car is behind a pile of books, you will not see it.

The Sandbox has sliders for such things. But it is not the right place for them:

- **It is one project.** The code that makes the panels is in the same file as the barrier and the switch. It cannot open another game.
- **Its panels lie on top of the scene.** With three of them open, there is not much scene left.
- **It looks through the camera of the scene.** If you move this camera to see better, you have changed the scene.

We could put all of that into the engine, with a key to switch it on. Then every game would carry an editor around that no player ever sees.

**This chapter's solution**: the editor is a program of its own, next to the Sandbox and the player. It uses the engine from outside.

The idea to keep from this chapter:

> **An editor is an application like any other. The engine does not know it, and a game contains nothing of it.**

---

## What We're Building

![The editor with a menu bar at the top. The large panel Viewport shows the street at night with thin lines around lamps and cameras, and the panel Console below it shows the log](../images/67b-editor.png)

| Class / File | Description |
|---|---|
| **ImGui** update | The version with docking. The engine library shows its functions to other programs. |
| **ImGuiConfig.h** | New. How ImGui is compiled, and where its complaints go. |
| **Paths**, **Log**, **Engine**, **UIManager** update | Small doors that a program of this kind needs. |
| **Editor/** | New. The program, with a `main()` of its own. |
| **Command** | New. One entry of a menu, with its keys. |
| **ViewportPanel** | New. The scene in a panel. |
| **EditorCamera** | New. A camera that belongs to no scene. |
| **LogHistory**, **ConsolePanel** | New. The last messages of the log, in a panel. |
| **DrawEntityShapes()** update | Can also show the camera of the game. |
| **EditorTests.cpp** | Six tests. A seventh is for `Paths`. |

---

## Background

### Who uses whom

```mermaid
flowchart TB
    E[Editor<br/>panels, menus, keys] --> C[EditorCore<br/>camera, log history]
    C --> V[Engine library<br/>with ImGui inside]
    E --> V
    P[Player] --> V
    S[Sandbox] --> V
    E -. opens .-> G[Library<br/>of a game]
    P -. opens .-> G
    G --> V
```

The arrows go down only. If the engine called something in the editor, it could not be built without it. So whenever the editor needs something from the engine, we ask: would this also make sense for another program? A user folder with a fixed name would. A function called `SetEditorMode()` would not.

### One ImGui

Up to now, no program of ours could include `imgui.h`. ImGui is compiled into the engine library, and `UIManager` offers about thirty of its functions. That is enough for the sliders of the Sandbox. An editor needs docking, menus, shortcuts, tables and much more. We could wrap all of it, function by function, and would have written a second ImGui.

The other easy way is a trap. If we compiled ImGui into the editor too, there would be two of them. ImGui keeps everything it knows in one global variable, the *context*. The engine would make its context, and the copy in the editor would have none. The program would crash at the first `Begin()`.

So there must be one copy, and it stays in the engine. We only have to make its functions visible from outside. You know this from our own classes: that is what `VizEngine_API` does since **Chapter 4**. ImGui is prepared for it. Each of its functions begins with a macro called `IMGUI_API`, which is empty until somebody fills it.

### Docking

*Docking* means that a panel can be fixed to an edge of the window, or to another panel. ImGui develops it on a branch of its own, and for each version there are two tags: `v1.92.8` and `v1.92.8-docking`. The second one has everything of the first one.

A place where panels can be docked is called a *dock space*. Behind it is a tree. Each node is either divided in two parts, or holds one or more panels as tabs:

```
Dock space "Editor"
├── the upper three quarters:   Viewport
└── the lower quarter:          Console
```

If you pull at the line between the two parts, ImGui changes the tree. It is stored in the same `.imgui.ini` file that keeps the places of our panels since **Chapter 16**.

### Who gets the mouse?

In a game, the right mouse button belongs to the game. In an editor, it may be over the scene, over a list or over a menu, and each time it means something else. ImGui knows which one it is. That is why the editor takes its keys and buttons from ImGui, and not from the actions of **Chapter 64**. These stay free for the game.

There is one exception. While you fly, the cursor is captured. The mouse has no place on the screen then, and only its movement counts. That comes from `Input`, as before.

---

## Step 1: One ImGui for Two Programs

First, the version with docking:

```bash
git -C VizEngine/vendor/imgui checkout v1.92.8-docking
git add VizEngine/vendor/imgui
```

If Git does not know the tag, run `git -C VizEngine/vendor/imgui fetch --tags` before. As in **Chapter 16**, `git add` is not optional: the next time CMake runs, it returns each submodule to the commit that your repository has recorded.

Now ImGui needs our settings. It has a file `imconfig.h` for that, but it is in the folder of the submodule, and we do not change files of others. Instead, a macro can name another file:

**Create `VizEngine/src/VizEngine/GUI/ImGuiConfig.h`:**

```cpp
// VizEngine/src/VizEngine/GUI/ImGuiConfig.h
// Chapter 67b: The Editor Program — how ImGui is compiled, for the engine and for a program that uses its copy.
// imgui.h includes this file, because CMake gives its name in IMGUI_USER_CONFIG.

#pragma once

#include "VizEngine/Core.h"

// ImGui is inside of the engine library. This makes its functions visible from outside
#define IMGUI_API VizEngine_API

namespace VizEngine
{
	/** Logs the mistake, once for each line of code. A debug build stops there. */
	VizEngine_API void ReportImGuiMistake(const char* condition, const char* file, int line);
}

// The checks of ImGui itself, which a release build would not have
#define IM_ASSERT(condition) \
	((condition) ? static_cast<void>(0) : ::VizEngine::ReportImGuiMistake(#condition, __FILE__, __LINE__))
```

**`IMGUI_API` becomes `VizEngine_API`.** While the engine is compiled, this means "show the function to others", and in all other programs it means "take it from the library". So one line serves both sides.

**`IM_ASSERT` is the way ImGui complains.** For example, you forgot an `End()`. By default it is the `assert()` of C++, which does nothing in a release build. Ours writes into the log. ImGui repairs many mistakes by itself and goes on, so the message may be the only thing that you notice.

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 #include "UIManager.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Events/Event.h"
+#include "VizEngine/Log.h"

 #include <cstdarg>
+#include <set>
+#include <utility>
 #include <GLFW/glfw3.h>
 #include "imgui.h"
 #include "misc/cpp/imgui_stdlib.h"
...

 namespace VizEngine
 {
+	// Chapter 67b
+	void ReportImGuiMistake(const char* condition, const char* file, int line)
+	{
+		// The same mistake usually happens in each frame
+		static std::set<std::pair<std::string, int>> s_Known;
+		if (s_Known.insert({ file, line }).second)
+			VP_CORE_ERROR("ImGui: {} ({}:{})", condition, file, line);
+#ifdef VP_DEBUG_BUILD
+		VP_DEBUG_BREAK();
+#endif
+	}
+
 	UIManager::UIManager(GLFWwindow* window)
 	{
 		Init(window);
```

A forgotten `End()` is forgotten in every frame, 60 times in a second. The set makes sure that each place in the code is logged only once.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     # GUI headers
     src/VizEngine/GUI/UIManager.h
     src/VizEngine/GUI/Inspector.h
+    src/VizEngine/GUI/ImGuiConfig.h
     # OpenGL headers
     src/VizEngine/OpenGL/ErrorHandling.h
     src/VizEngine/OpenGL/GLFWManager.h
...
         VP_ENGINE_VERSION="${VizPsyche_VERSION}"  # A game has to have the same (Chapter 66d)
     PRIVATE
         VP_BUILD_DLL
+        "IMGUI_USER_CONFIG=\"VizEngine/GUI/ImGuiConfig.h\""  # Chapter 67b
         _CRT_SECURE_NO_WARNINGS
 )

...
 )

 # =============================================================================
+# ImGui for a Program (Chapter 67b)
+# =============================================================================
+# Only headers: the code is in the engine library, so there is one ImGui with one context.
+# A program that links this target can include imgui.h. Games and the Sandbox use UIManager
+add_library(VizEngineImGui INTERFACE)
+target_link_libraries(VizEngineImGui INTERFACE VizEngine)
+target_include_directories(VizEngineImGui INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/vendor/imgui)
+target_compile_definitions(VizEngineImGui INTERFACE "IMGUI_USER_CONFIG=\"VizEngine/GUI/ImGuiConfig.h\"")
+
+# =============================================================================
 # Projects (Chapter 55)
 # =============================================================================
 # Writes a paths file. It says where the engine, the project and the library of the game are.
```

`VizEngineImGui` is a target without any source file. It is a bag with three things: the engine, the folder with `imgui.h`, and the name of our settings. All of them go to whoever links it. **The setting must be the same on both sides.** Such a file can change the size of ImGui's structs. Two programs with two opinions about that would read each other's memory wrong.

The Sandbox does not link this target, and neither does a game. For them, nothing has changed. Build it and look: the Sandbox is the same as before, pixel by pixel.

---

## Step 2: A Program

Where does the editor keep its log and its layout? Since **Chapter 55**, `Paths` makes a folder with the name of the project. For the Sandbox and for a game, this is right. But an editor that opens five projects would have five layouts, and you would arrange your panels five times.

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff
 		 */
 		static std::filesystem::path GetUserFile(const std::string& ending);

+		/**
+		 * For a program that opens many projects, but has only one log and one set of settings (Chapter 67b).
+		 * Call it first. Then GetUserFile() works even if Init() fails.
+		 * @param name Instead of the name of the project
+		 */
+		static void SetUserFolder(const std::string& name) { s_UserFolder = name; }
+
 		static const std::string& GetProjectName() { return s_ProjectName; }

 		/** The first scene of the project, such as "assets/scenes/sandbox.scene". Can be empty (Chapter 65). */
...
 		static std::string s_StartScene;
 		static std::filesystem::path s_GameLibrary;
 		static std::string s_ProgramName;
+		static std::string s_UserFolder;  // Empty: the name of the project
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 	std::string Paths::s_StartScene;
 	fs::path Paths::s_GameLibrary;
 	std::string Paths::s_ProgramName;
+	std::string Paths::s_UserFolder;

 	// JSON files and our source code are UTF-8. A path made from a std::string is not, on Windows
 	static fs::path FromUtf8(const std::string& text)
...
 	{
 		// Without a project there is no name for the folder
 		fs::path folder = GetDataFolder();
-		if (folder.empty() || s_ProjectName.empty())
+		const std::string& name = s_UserFolder.empty() ? s_ProjectName : s_UserFolder;  // Chapter 67b
+		if (folder.empty() || name.empty())
 			return {};

 		std::error_code ignored;
-		folder = folder / "VizPsyche" / FromUtf8(s_ProjectName);
+		folder = folder / "VizPsyche" / FromUtf8(name);
 		fs::create_directories(folder, ignored);
 		return fs::is_directory(folder, ignored) ? folder / FromUtf8(s_ProgramName + ending) : fs::path();
 	}
```

It is called before `Init()`, so the editor also has a log if it cannot find the project. That is when you need one.

A test, because a mistake here would write into the wrong folder:

**Update `Tests/src/PathsTests.cpp`:**

```diff
 	REQUIRE(folder.Init() == "");
 	CHECK(Paths::GetGameLibrary().empty());
 }
+
+TEST_CASE("A program can have a user folder of its own")
+{
+	TestFolder folder;
+	Paths::SetUserFolder("VizPsyche Tests Program");
+	const fs::path file = Paths::GetUserFile(".log");  // Before Init()
+	REQUIRE(folder.Init() == "");
+	const fs::path same = Paths::GetUserFile(".log");
+	Paths::SetUserFolder("");
+	const fs::path project = Paths::GetUserFile(".log");
+
+	CHECK(file.parent_path().filename() == "VizPsyche Tests Program");
+	CHECK(same.parent_path() == file.parent_path());
+	CHECK(project.parent_path().filename() == "VizPsyche Tests");
+	fs::remove(file.parent_path());
+	fs::remove(project.parent_path());
+}
```

The program gets a folder next to `Sandbox` and `Player`:

**Create `Editor/CMakeLists.txt`:**

```cmake
project(Editor)

# The program: panels, menus and keys
add_executable(Editor
    src/Main.cpp
    src/EditorApp.cpp
    src/EditorApp.h
    src/Commands.cpp
    src/Commands.h
)
target_link_libraries(Editor PRIVATE VizEngineImGui)

if(MSVC)
    target_compile_options(Editor PRIVATE /W4)
else()
    target_compile_options(Editor PRIVATE -Wall -Wextra -Wpedantic)
endif()

# What it opens without an argument
vizpsyche_add_project(Editor ../Sandbox/Sandbox.vizproject)
```

The last line writes a paths file for the Sandbox project. It is what the editor opens if you do not say anything else.

**Update `CMakeLists.txt`:**

```diff
 add_subdirectory(VizEngine/vendor/glfw)
 add_subdirectory(VizEngine)
 add_subdirectory(Player)  # Starts games that are libraries, also those of other folders (Chapter 66d)
+add_subdirectory(Editor)  # Opens the same games (Chapter 67b)

 # A project in another folder includes this file, but wants only the engine (Chapter 55)
 if(PROJECT_IS_TOP_LEVEL)
```

The line is above the `if`. So the editor is also built when a game in another folder includes this file, as the player is since **Chapter 66d**. You will find an editor in the build folder of each game, and that is the one to use for it: both have the same engine library.

**Create `Editor/src/Main.cpp`:**

```cpp
// Editor/src/Main.cpp
// Chapter 67b: The Editor Program — starts the editor: Editor MyGame.paths.json
// Not with EntryPoint.h, because the editor keeps its files in a folder of its own.

#include "EditorApp.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Engine.h>
#include <VizEngine/Log.h>

#include <memory>

#ifdef VP_PLATFORM_WINDOWS
int wmain(int argc, wchar_t** argv)
#else
int main(int argc, char** argv)
#endif
{
	using VizEngine::Paths;

	// One log, one layout and one set of settings for all projects
	Paths::SetUserFolder("Editor");
	const std::string pathError = Paths::Init(argc > 1 ? std::filesystem::path(argv[1]) : std::filesystem::path());

	VizEngine::Log::Init(Paths::GetUserFile(".log"));
	if (!pathError.empty())
	{
		VP_CORE_CRITICAL("{}", pathError);
		return 1;
	}

	VizEngine::EngineConfig config;
	config.Title = Paths::GetProjectName() + " - VizPsyche Editor";
	config.Width = 1600;
	config.Height = 900;

	return VizEngine::Engine::Get().Run(std::make_unique<Editor::EditorApp>(), config) ? 0 : 1;
}
```

This is nearly the code of `EntryPoint.h`. We do not include that file, because `SetUserFolder()` has to come before everything else. `main()` is the right place to say what kind of program this is.

The menu bar comes next. Quit will be in a menu and on Ctrl+Q. If we write the menu here and the keys there, the two lists will not agree for long. So there is only one:

**Create `Editor/src/Commands.h`:**

```cpp
// Editor/src/Commands.h
// Chapter 67b: The Editor Program — everything that a menu or a key can start.

#pragma once

#include <imgui.h>

#include <functional>
#include <string>
#include <vector>

namespace Editor
{
	struct Command
	{
		std::string Menu;                // Such as "File". A new name makes a new menu
		std::string Name;
		ImGuiKeyChord Keys = 0;          // Such as ImGuiMod_Ctrl | ImGuiKey_Q. 0: only in the menu
		std::function<void()> Run;
		std::function<bool()> IsOn = {};  // For a switch, which gets a check mark
	};

	/** The menu bar, with the menus in the order of the list. */
	void DrawMenuBar(const std::vector<Command>& commands);

	/** Run the commands whose keys were pressed, whichever panel has the focus. */
	void RunShortcuts(const std::vector<Command>& commands);
}
```

**Create `Editor/src/Commands.cpp`:**

```cpp
// Editor/src/Commands.cpp

#include "Commands.h"

#include <imgui_internal.h>  // GetKeyChordName()

namespace Editor
{
	void DrawMenuBar(const std::vector<Command>& commands)
	{
		if (!ImGui::BeginMainMenuBar()) return;

		// ImGui adds to a menu that is already there, so the commands of a menu do not have to be together
		for (const Command& command : commands)
		{
			if (!ImGui::BeginMenu(command.Menu.c_str())) continue;
			const char* keys = command.Keys ? ImGui::GetKeyChordName(command.Keys) : nullptr;
			if (ImGui::MenuItem(command.Name.c_str(), keys, command.IsOn && command.IsOn()))
				command.Run();
			ImGui::EndMenu();
		}
		ImGui::EndMainMenuBar();
	}

	void RunShortcuts(const std::vector<Command>& commands)
	{
		for (const Command& command : commands)
		{
			if (command.Keys && ImGui::Shortcut(command.Keys, ImGuiInputFlags_RouteGlobal))
				command.Run();
		}
	}
}
```

**`BeginMenu()` is called for each command**, also if the menu is open already. ImGui then adds to the menu that is there. So we do not have to sort anything.

**`ImGui::Shortcut()` is more than "is the key down?"** ImGui asks who has the focus first. With `RouteGlobal`, the shortcut works everywhere, except where somebody nearer wants the same keys. In a text field, Ctrl+A selects the text, whatever we put on these keys.

Then the application itself:

**Create `Editor/src/EditorApp.h`:**

```cpp
// Editor/src/EditorApp.h
// Chapter 67b: The Editor Program — an application like the Sandbox, but it only shows scenes that others have made.

#pragma once

#include "Commands.h"

#include <VizEngine/Application.h>

#include <vector>

namespace Editor
{
	class EditorApp : public VizEngine::Application
	{
	public:
		void OnCreate() override;
		void OnImGuiRender() override;

	private:
		void AddCommands();

		std::vector<Command> m_Commands;
	};
}
```

**Create `Editor/src/EditorApp.cpp`:**

```cpp
// Editor/src/EditorApp.cpp

#include "EditorApp.h"

#include <VizEngine/Core/SceneRuntime.h>
#include <VizEngine/Engine.h>

#include <imgui.h>

namespace Editor
{
	using VizEngine::Engine;

	void EditorApp::OnCreate()
	{
		// Do both sides have the same ImGui?
		IMGUI_CHECKVERSION();

		// Only here. The Sandbox and the games keep their panels as they are
		ImGui::GetIO().ConfigFlags |= ImGuiConfigFlags_DockingEnable;

		// The scene stays as it is in the file: no behaviour starts, no system of the game runs (Chapter 65)
		auto& runtime = Engine::Get().GetSceneRuntime();
		runtime.SetRunning(false);

		AddCommands();
	}

	void EditorApp::AddCommands()
	{
		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
	}

	void EditorApp::OnImGuiRender()
	{
		DrawMenuBar(m_Commands);
		RunShortcuts(m_Commands);
		ImGui::DockSpaceOverViewport();
	}
}
```

**`IMGUI_CHECKVERSION()`** compares the version and the size of some structs. The macro is compiled here, in the editor, and the function that it calls is in the engine. If the two had different headers, this line would say so.

**Docking is switched on here**, and not in `UIManager`. The Sandbox has the same library, and its panels do not suddenly stick to each other.

**`SetRunning(false)`** is the switch from **Chapter 65**. The scene is loaded, its transforms are calculated, and nothing else happens. No car drives, and no duckling jumps. In an editor, the scene is a document, and the file says where the cars are.

Build, and start `Editor`. There is a menu bar, and below it a gray area. This area is the dock space, still without panels.

---

## Step 3: The Scene in a Panel

Our gray window has cost more than you think. The engine has drawn the whole scene into it, and then ImGui has painted over it. We need a switch:

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 		// Load shaders, textures, materials and input actions again when their files change (Chapter 57),
 		// and the game after a new build (Chapter 66e)
 		bool HotReload = true;
+
+		// False for a program that shows the scene only in views of its own, such as an editor (Chapter 67b)
+		bool SceneInWindow = true;
 	};

 	/**
...
 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
 		bool m_Running = false;
+		bool m_SceneInWindow = true;  // Chapter 67b
 		bool m_HasDebugContext = false;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff

 		Scene& scene = m_SceneRuntime.GetScene();
 		const entt::entity camera = scene.GetActiveCamera();
-		const bool hasCamera = camera != entt::null && scene.GetRegistry().all_of<WorldTransform, CameraLens>(camera);
+		const bool hasCamera = m_SceneInWindow && camera != entt::null && scene.GetRegistry().all_of<WorldTransform, CameraLens>(camera);
 		if (hasCamera && window.Width > 0 && window.Height > 0)
 			window.ActiveCamera = scene.GetCamera(camera, static_cast<float>(window.Width) / static_cast<float>(window.Height));

...
 		// Create subsystems
 		m_UIManager = std::make_unique<UIManager>(m_Window->GetWindow());
 		m_Renderer = std::make_unique<Renderer>();
+		m_SceneInWindow = config.SceneInWindow;  // Chapter 67b
 		m_WindowView = std::make_unique<RenderView>("Window", 0, 0, true);  // DrawScene() sets the size (Chapter 67)
 		m_Actions.Load(Paths::Resolve("assets/input.json"));  // Chapter 64
```

Without a camera, a view is not drawn. That was the rule of **Chapter 67**, so there is nothing else to do. The panel gets a view of its own:

**Create `Editor/src/Panels/ViewportPanel.h`:**

```cpp
// Editor/src/Panels/ViewportPanel.h
// Chapter 67b: The Editor Program — the scene in a panel.

#pragma once

#include <VizEngine/Renderer/RenderView.h>

namespace Editor
{
	class ViewportPanel
	{
	public:
		static constexpr const char* Name = "Viewport";

		void Create();

		/** Before the picture: give a camera to the view. */
		void Update();

		/** The panel itself. It also notes how large the next picture has to be. */
		void Draw(bool& isOpen);

	private:
		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine

		bool m_IsVisible = false;  // Not closed, and not behind another tab
	};
}
```

**Create `Editor/src/Panels/ViewportPanel.cpp`:**

```cpp
// Editor/src/Panels/ViewportPanel.cpp

#include "ViewportPanel.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/SceneRuntime.h>
#include <VizEngine/Engine.h>
#include <VizEngine/GUI/UIManager.h>
#include <VizEngine/OpenGL/Texture.h>

#include <imgui.h>

namespace Editor
{
	using VizEngine::Engine;

	void ViewportPanel::Create()
	{
		m_View = &Engine::Get().AddView(Name, 0, 0);  // Draw() knows the size
	}

	void ViewportPanel::Update()
	{
		// Without a camera, the engine draws no picture for this view (Chapter 67)
		const VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
		const auto& registry = scene.GetRegistry();
		const entt::entity camera = scene.GetActiveCamera();
		if (!m_IsVisible || !registry.valid(camera) || !registry.all_of<VizEngine::WorldTransform, VizEngine::CameraLens>(camera)) return;

		m_View->ActiveCamera = scene.GetCamera(camera, static_cast<float>(m_View->Width) / m_View->Height);
	}

	void ViewportPanel::Draw(bool& isOpen)
	{
		m_IsVisible = false;
		if (!isOpen) return;

		// The picture goes up to the edge
		ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0.0f, 0.0f));
		if (ImGui::Begin(Name, &isOpen, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse))
		{
			// ImGui has its own unit of length. On some systems, it is several pixels
			const ImVec2 size = ImGui::GetContentRegionAvail();
			const ImVec2 pixels = ImGui::GetIO().DisplayFramebufferScale;
			m_View->Width = static_cast<int>(size.x * pixels.x);
			m_View->Height = static_cast<int>(size.y * pixels.y);
			m_IsVisible = m_View->Width > 0 && m_View->Height > 0;

			// It was made for the size of the last frame, and there is none in the first one
			if (m_IsVisible && m_View->Picture)
			{
				Engine::Get().GetUIManager().Image(
					reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), size.x, size.y);
			}
		}
		ImGui::End();
		ImGui::PopStyleVar();
	}
}
```

**The order in a frame** is worth a look. `Update()` runs first, and gives the view a camera. Then the engine draws. Then `Draw()` shows the picture in the panel, and finds out how large the panel is now:

```mermaid
flowchart LR
    A["Update()<br/>camera"] --> B[Engine draws<br/>the view]
    B --> C["Draw()<br/>shows the picture,<br/>notes the new size"]
    C -. next frame .-> A
```

So the picture is always one frame behind the size of its panel. While you pull at the edge, it is stretched by a few pixels for 1/60 of a second. We have looked for it, and could not see it.

**`m_IsVisible` is false in three cases**: the panel is closed, it is behind another tab, or it has no area. `Begin()` returns false for the second one. In all three cases the view gets no camera, and costs nothing.

**`DisplayFramebufferScale`** is 1 on most computers. On a display with 200 %, Linux with Wayland counts in units of two pixels. Without this line, the scene would have half of the resolution, and look soft.

Now the application needs the panel, and a menu that brings it back after somebody has closed it:

**Update `Editor/src/EditorApp.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Panels/ViewportPanel.h"

 #include <VizEngine/Application.h>

...
 	{
 	public:
 		void OnCreate() override;
+		void OnUpdate(float deltaTime) override;
 		void OnImGuiRender() override;

 	private:
 		void AddCommands();

 		std::vector<Command> m_Commands;
+		ViewportPanel m_Viewport;
+
+		bool m_ShowViewport = true;
 	};
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		auto& runtime = Engine::Get().GetSceneRuntime();
 		runtime.SetRunning(false);

+		m_Viewport.Create();
 		AddCommands();
 	}

 	void EditorApp::AddCommands()
 	{
+		// A command that switches something on and off
+		const auto addSwitch = [this](const char* menu, const char* name, ImGuiKeyChord keys, bool& value)
+		{
+			m_Commands.push_back({ menu, name, keys, [&value] { value = !value; }, [&value] { return value; } });
+		};
 		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
+		addSwitch("Window", ViewportPanel::Name, 0, m_ShowViewport);
+	}
+
+	void EditorApp::OnUpdate(float)
+	{
+		m_Viewport.Update();
 	}

 	void EditorApp::OnImGuiRender()
...
 		DrawMenuBar(m_Commands);
 		RunShortcuts(m_Commands);
 		ImGui::DockSpaceOverViewport();
+		m_Viewport.Draw(m_ShowViewport);
 	}
 }
```

**Update `Editor/src/Main.cpp`:**

```diff
 	config.Title = Paths::GetProjectName() + " - VizPsyche Editor";
 	config.Width = 1600;
 	config.Height = 900;
+	config.SceneInWindow = false;  // The viewport shows it

 	return VizEngine::Engine::Get().Run(std::make_unique<Editor::EditorApp>(), config) ? 0 : 1;
 }
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/EditorApp.h
     src/Commands.cpp
     src/Commands.h
+    src/Panels/ViewportPanel.cpp
+    src/Panels/ViewportPanel.h
 )
 target_link_libraries(Editor PRIVATE VizEngineImGui)
```

`addSwitch` makes a command from a `bool`. It stores a reference, so the variable must live as long as the command. Both are members of the same object.

Start the editor. The panel is small, and somewhere in the window. Pull it by its title to the middle: ImGui shows you where it can go. Let it go on the cross in the center, and it fills the window. The street with the duck is there, but you cannot move.

---

## Step 4: A Camera of Its Own

We want to fly with the right mouse button and WASD, as in the Sandbox. With the middle button, the camera shifts to the side. And the wheel goes forward, or changes the speed while you fly.

This is a lot of rules for one frame, and rules can be tested. But a test cannot hold a mouse button. So we divide the work. The panel finds out *what the user wants*, and the camera does it:

**Create `Editor/src/Core/EditorCamera.h`:**

```cpp
// Editor/src/Core/EditorCamera.h
// Chapter 67b: The Editor Program — a camera that belongs to no scene.

#pragma once

#include <VizEngine/Core/Camera.h>

namespace Editor
{
	// What the user does in one frame
	struct CameraInput
	{
		bool Flying = false;
		glm::vec3 Direction = glm::vec3(0.0f);  // To the right, up and forward, each from -1 to 1. Only while flying
		bool Fast = false;
		glm::vec2 Turn = glm::vec2(0.0f);       // Pixels of the mouse. Only while flying
		glm::vec2 Shift = glm::vec2(0.0f);      // Pixels of the mouse
		float Wheel = 0.0f;
	};

	/**
	 * One speed is behind everything: flying, shifting and the wheel. So a small room and a whole
	 * street need only one setting.
	 */
	class EditorCamera
	{
	public:
		void Update(const CameraInput& input, float deltaTime);

		/** Take the place, the direction and the lens of another camera. */
		void MoveTo(const VizEngine::Camera& camera, float nearPlane, float farPlane);

		VizEngine::Camera GetCamera(float aspectRatio) const;

		/** In meters per second. */
		float GetSpeed() const { return m_Speed; }

	private:
		static constexpr float MinSpeed = 0.1f;
		static constexpr float MaxSpeed = 200.0f;

		glm::vec3 m_Position = glm::vec3(6.0f, 4.0f, -6.0f);
		float m_Pitch = -0.44f;  // Radians. Together, it looks at the origin
		float m_Yaw = -0.785f;
		float m_FOV = 45.0f;     // Degrees
		float m_NearPlane = 0.1f;
		float m_FarPlane = 100.0f;
		float m_Speed = 5.0f;
	};
}
```

**Create `Editor/src/Core/EditorCamera.cpp`:**

```cpp
// Editor/src/Core/EditorCamera.cpp

#include "EditorCamera.h"

#include <algorithm>
#include <cmath>

namespace Editor
{
	void EditorCamera::Update(const CameraInput& input, float deltaTime)
	{
		if (input.Flying)
		{
			m_Yaw -= input.Turn.x * 0.003f;  // Our right side is -X, see Chapter 53
			// Straight up, left and right would have no meaning any more
			m_Pitch = std::clamp(m_Pitch - input.Turn.y * 0.003f, -1.5f, 1.5f);

			// In steps of 20 %, so that slow and fast ones feel the same
			m_Speed = std::clamp(m_Speed * std::pow(1.2f, input.Wheel), MinSpeed, MaxSpeed);
		}

		const VizEngine::Camera camera = GetCamera(1.0f);
		const glm::vec3 right = camera.GetRight(), up = camera.GetUp(), forward = camera.GetForward();

		if (input.Flying)
		{
			const glm::vec3 way = right * input.Direction.x + up * input.Direction.y + forward * input.Direction.z;
			const float length = glm::length(way);
			if (length > 0.0f)  // Two keys together are not faster than one
				m_Position += way / std::max(length, 1.0f) * m_Speed * (input.Fast ? 3.0f : 1.0f) * deltaTime;
		}
		else
		{
			m_Position += forward * input.Wheel * m_Speed * 0.2f;
		}

		// The scene follows the mouse, so the camera goes the other way
		m_Position += (up * input.Shift.y - right * input.Shift.x) * m_Speed * 0.002f;
	}

	void EditorCamera::MoveTo(const VizEngine::Camera& camera, float nearPlane, float farPlane)
	{
		m_Position = camera.GetPosition();
		m_Pitch = std::clamp(camera.GetPitch(), -1.5f, 1.5f);
		m_Yaw = camera.GetYaw();
		m_FOV = camera.GetFOV();
		m_NearPlane = nearPlane;
		m_FarPlane = farPlane;
	}

	VizEngine::Camera EditorCamera::GetCamera(float aspectRatio) const
	{
		VizEngine::Camera camera(m_FOV, aspectRatio, m_NearPlane, m_FarPlane);
		camera.SetRotation(m_Pitch, m_Yaw);
		camera.SetPosition(m_Position);
		return camera;
	}
}
```

**`CameraInput` knows nothing of keys.** It could also come from a gamepad, or from a test.

**It is no entity.** The camera of the game is in the scene and is saved with it. This one would be a stranger there. It is a small object that can make a `Camera` when somebody needs one.

**The speed grows by multiplying.** From 1 to 1.2 m/s feels like the same step as from 100 to 120. If we added 0.2 each time, you would turn the wheel forever at the upper end.

**The limit of 1.5 radians** is a little less than 90 degrees. If you could look straight up, "right" would have no direction any more.

Now the panel reads the mouse and the keys:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 // Editor/src/Panels/ViewportPanel.h
-// Chapter 67b: The Editor Program — the scene in a panel.
+// Chapter 67b: The Editor Program — the scene, seen by the camera of the editor.

 #pragma once

+#include "Core/EditorCamera.h"
+
+#include <VizEngine/Core/Scene.h>
 #include <VizEngine/Renderer/RenderView.h>
+
+#include <string>

 namespace Editor
 {
...
 		static constexpr const char* Name = "Viewport";

 		void Create();
+		void OnSceneLoaded(VizEngine::Scene& scene, const std::string& path);

-		/** Before the picture: give a camera to the view. */
+		/** Before the picture: move the camera and give it to the view. */
 		void Update();

 		/** The panel itself. It also notes how large the next picture has to be. */
 		void Draw(bool& isOpen);

 	private:
+		CameraInput ReadInput();
+
 		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
+		EditorCamera m_Camera;
+		std::string m_ScenePath;

 		bool m_IsVisible = false;  // Not closed, and not behind another tab
+		bool m_IsHovered = false;
+		bool m_IsFlying = false;
+		bool m_IsShifting = false;
 	};
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 #include "ViewportPanel.h"

 #include <VizEngine/Core/Components.h>
-#include <VizEngine/Core/SceneRuntime.h>
+#include <VizEngine/Core/Input.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/UIManager.h>
 #include <VizEngine/OpenGL/Texture.h>
...
 namespace Editor
 {
 	using VizEngine::Engine;
+	using VizEngine::Input;

 	void ViewportPanel::Create()
 	{
 		m_View = &Engine::Get().AddView(Name, 0, 0);  // Draw() knows the size
 	}

+	void ViewportPanel::OnSceneLoaded(VizEngine::Scene& scene, const std::string& path)
+	{
+		// After each build of the game, the same scene comes again (Chapter 66e). Then the user wants to stay
+		if (path == m_ScenePath) return;
+		m_ScenePath = path;
+
+		const entt::entity entity = scene.GetActiveCamera();
+		const auto* lens = scene.GetRegistry().valid(entity) ? scene.GetRegistry().try_get<VizEngine::CameraLens>(entity) : nullptr;
+		if (!lens) return;
+		scene.UpdateWorldTransforms();
+		m_Camera.MoveTo(scene.GetCamera(entity, 1.0f), lens->NearPlane, lens->FarPlane);
+	}
+
 	void ViewportPanel::Update()
 	{
+		// Not the time of the game, which can stand still (Chapter 63)
+		m_Camera.Update(ReadInput(), Engine::Get().GetClock().GetUnscaledDelta());
+
 		// Without a camera, the engine draws no picture for this view (Chapter 67)
-		const VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
-		const auto& registry = scene.GetRegistry();
-		const entt::entity camera = scene.GetActiveCamera();
-		if (!m_IsVisible || !registry.valid(camera) || !registry.all_of<VizEngine::WorldTransform, VizEngine::CameraLens>(camera)) return;
+		if (m_IsVisible)
+			m_View->ActiveCamera = m_Camera.GetCamera(static_cast<float>(m_View->Width) / m_View->Height);
+	}

-		m_View->ActiveCamera = scene.GetCamera(camera, static_cast<float>(m_View->Width) / m_View->Height);
+	CameraInput ViewportPanel::ReadInput()
+	{
+		// It begins with a press on the picture, and ends when the button is up, wherever the cursor is
+		if (m_IsHovered && !m_IsShifting && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
+		{
+			m_IsFlying = true;
+			ImGui::SetWindowFocus(Name);  // Or a text field would get the keys too
+		}
+		if (m_IsHovered && !m_IsFlying && ImGui::IsMouseClicked(ImGuiMouseButton_Middle))
+			m_IsShifting = true;
+		m_IsFlying = m_IsFlying && ImGui::IsMouseDown(ImGuiMouseButton_Right);
+		m_IsShifting = m_IsShifting && ImGui::IsMouseDown(ImGuiMouseButton_Middle);
+		Input::SetCursorCaptured(m_IsFlying || m_IsShifting);
+
+		CameraInput input;
+		input.Flying = m_IsFlying;
+		if (m_IsFlying)
+		{
+			const auto axis = [](ImGuiKey negative, ImGuiKey positive)
+			{
+				return static_cast<float>(ImGui::IsKeyDown(positive)) - static_cast<float>(ImGui::IsKeyDown(negative));
+			};
+			input.Direction = { axis(ImGuiKey_A, ImGuiKey_D), axis(ImGuiKey_Q, ImGuiKey_E), axis(ImGuiKey_S, ImGuiKey_W) };
+			input.Fast = ImGui::IsKeyDown(ImGuiKey_LeftShift);
+			input.Turn = Input::GetMouseDelta();
+		}
+		if (m_IsShifting)
+			input.Shift = Input::GetMouseDelta();
+		if (m_IsHovered || m_IsFlying)
+			input.Wheel = ImGui::GetIO().MouseWheel;
+		return input;
 	}

 	void ViewportPanel::Draw(bool& isOpen)
 	{
-		m_IsVisible = false;
+		m_IsVisible = m_IsHovered = false;
 		if (!isOpen) return;

 		// The picture goes up to the edge
...
 			{
 				Engine::Get().GetUIManager().Image(
 					reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), size.x, size.y);
+				m_IsHovered = ImGui::IsItemHovered();
+			}
+			if (m_IsFlying)
+			{
+				ImGui::SetCursorPos(ImVec2(10.0f, ImGui::GetFrameHeight() + 10.0f));
+				ImGui::Text("%.1f m/s", m_Camera.GetSpeed());
 			}
 		}
 		ImGui::End();
```

**A flight has a beginning and an end.** It begins only with a press *on the picture*. It ends when the button goes up, no matter where. If you asked "is the button down, and the cursor over the picture?" in each frame, a flight could begin in the console, when you pull the mouse from there into the scene with the button held.

**`GetUnscaledDelta()`** and not the time that `OnUpdate()` gives us. That is the time of the game, which can be slow or stand still (**Chapter 63**). You still want to look around then.

**`OnSceneLoaded()` compares the path.** The engine calls it when a scene is loaded, and also after each new build of the game (**Chapter 66e**). You have flown to a car to see why it looks wrong, you change the code and build. If the camera went back to the start each time, you would fly the same way again.

The application passes the call on:

**Update `Editor/src/EditorApp.h`:**

```diff
 	{
 	public:
 		void OnCreate() override;
+		void OnSceneLoaded(VizEngine::Scene& scene) override;
 		void OnUpdate(float deltaTime) override;
 		void OnImGuiRender() override;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		addSwitch("Window", ViewportPanel::Name, 0, m_ShowViewport);
 	}

+	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
+	{
+		m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
+	}
+
 	void EditorApp::OnUpdate(float)
 	{
 		m_Viewport.Update();
```

### The mouse that is not there

There is still a problem. We will notice it when there is a second panel that can scroll, but the reason is here. While the cursor is captured, GLFW gives us positions without an end, so that you can turn as far as you like. ImGui also gets them, and believes them. For ImGui, the cursor wanders over the whole window while you fly. If it is over a list when you turn the wheel, the list scrolls.

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 // VizEngine/src/VizEngine/GUI/UIManager.cpp

 #include "UIManager.h"
+#include "VizEngine/Core/Input.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Events/Event.h"
 #include "VizEngine/Log.h"
...

 	void UIManager::BeginFrame()
 	{
+		// A captured cursor has no place, but ImGui gets one, and would move other panels with the wheel (Chapter 67b)
+		ImGuiIO& io = ImGui::GetIO();
+		if (Input::IsCursorCaptured())
+			io.ConfigFlags |= ImGuiConfigFlags_NoMouse;
+		else
+			io.ConfigFlags &= ~ImGuiConfigFlags_NoMouse;
+
 		ImGui_ImplOpenGL3_NewFrame();
 		ImGui_ImplGlfw_NewFrame();
 		ImGui::NewFrame();
```

With `NoMouse`, no panel is under the cursor. The buttons are still known, so our flight goes on until you let go. It is in the engine because it is true for every program: a captured cursor is on no panel.

### The core and the tests

**Update `Editor/CMakeLists.txt`:**

```diff
 project(Editor)
+
+# What the editor knows, without any UI (Chapter 67b). The tests use it too, and they have no window
+add_library(EditorCore STATIC
+    src/Core/EditorCamera.cpp
+    src/Core/EditorCamera.h
+)
+target_link_libraries(EditorCore PUBLIC VizEngine)
+target_include_directories(EditorCore PUBLIC src)

 # The program: panels, menus and keys
 add_executable(Editor
...
     src/Panels/ViewportPanel.cpp
     src/Panels/ViewportPanel.h
 )
-target_link_libraries(Editor PRIVATE VizEngineImGui)
+target_link_libraries(Editor PRIVATE EditorCore VizEngineImGui)

-if(MSVC)
-    target_compile_options(Editor PRIVATE /W4)
-else()
-    target_compile_options(Editor PRIVATE -Wall -Wextra -Wpedantic)
-endif()
+foreach(target EditorCore Editor)
+    if(MSVC)
+        target_compile_options(${target} PRIVATE /W4)
+    else()
+        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
+    endif()
+endforeach()

 # What it opens without an argument
 vizpsyche_add_project(Editor ../Sandbox/Sandbox.vizproject)
```

There are two targets now. **`EditorCore`** is what the editor can do without a window, and `Editor` is what you see. The tests link the first one:

**Update `Tests/CMakeLists.txt`:**

```diff
     src/MessageTests.cpp
     src/TaskTests.cpp
     src/GameLibraryTests.cpp
+    src/EditorTests.cpp
 )

-target_link_libraries(VizEngineTests PRIVATE VizEngine)
+target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)

 # doctest is a single header. We do not need its own CMake file
 target_include_directories(VizEngineTests PRIVATE ${CMAKE_SOURCE_DIR}/VizEngine/vendor/doctest/doctest)
```

**Create `Tests/src/EditorTests.cpp`:**

```cpp
// Tests/src/EditorTests.cpp
// Chapter 67b: The Editor Program — the parts of the editor that need no window.

#include <doctest.h>

#include <Core/EditorCamera.h>

using Editor::CameraInput;
using Editor::EditorCamera;

static bool IsNear(const glm::vec3& a, const glm::vec3& b) { return glm::length(a - b) < 0.001f; }

TEST_CASE("The camera of the editor flies with one speed in all directions")
{
	EditorCamera camera;
	const VizEngine::Camera start = camera.GetCamera(1.0f);

	CameraInput input;
	input.Direction = { 0.0f, 0.0f, 1.0f };
	camera.Update(input, 1.0f);
	CHECK(IsNear(camera.GetCamera(1.0f).GetPosition(), start.GetPosition()));  // Keys without the mouse button

	input.Flying = true;
	camera.Update(input, 1.0f);
	CHECK(IsNear(camera.GetCamera(1.0f).GetPosition(), start.GetPosition() + start.GetForward() * camera.GetSpeed()));

	const glm::vec3 before = camera.GetCamera(1.0f).GetPosition();
	input.Direction = { 1.0f, 1.0f, 1.0f };
	camera.Update(input, 1.0f);
	CHECK(glm::length(camera.GetCamera(1.0f).GetPosition() - before) == doctest::Approx(camera.GetSpeed()));
}

TEST_CASE("The mouse to the right turns the camera to the right, and never over the top")
{
	EditorCamera camera;
	const VizEngine::Camera start = camera.GetCamera(1.0f);

	CameraInput input;
	input.Flying = true;
	input.Turn = { 100.0f, 0.0f };
	camera.Update(input, 0.0f);
	CHECK(glm::dot(camera.GetCamera(1.0f).GetForward(), start.GetRight()) > 0.0f);

	input.Turn = { 0.0f, -100000.0f };
	camera.Update(input, 0.0f);
	CHECK(camera.GetCamera(1.0f).GetPitch() == doctest::Approx(1.5f));
}

TEST_CASE("The wheel moves the camera, or sets its speed while it flies")
{
	EditorCamera camera;
	const VizEngine::Camera start = camera.GetCamera(1.0f);
	const float speed = camera.GetSpeed();

	CameraInput input;
	input.Wheel = 1.0f;
	camera.Update(input, 0.0f);
	CHECK(camera.GetSpeed() == speed);
	CHECK(glm::dot(camera.GetCamera(1.0f).GetPosition() - start.GetPosition(), start.GetForward()) > 0.0f);

	const glm::vec3 place = camera.GetCamera(1.0f).GetPosition();
	input.Flying = true;
	camera.Update(input, 0.0f);
	CHECK(camera.GetSpeed() > speed);
	CHECK(IsNear(camera.GetCamera(1.0f).GetPosition(), place));

	input.Wheel = -1000.0f;
	camera.Update(input, 0.0f);
	CHECK(camera.GetSpeed() > 0.0f);  // Or it could never move again
}

TEST_CASE("The scene follows the mouse when the camera is shifted")
{
	EditorCamera camera;
	const VizEngine::Camera start = camera.GetCamera(1.0f);

	CameraInput input;
	input.Shift = { 50.0f, 0.0f };
	camera.Update(input, 0.0f);
	CHECK(glm::dot(camera.GetCamera(1.0f).GetPosition() - start.GetPosition(), start.GetRight()) < 0.0f);
}

TEST_CASE("The camera of the editor takes over another one")
{
	VizEngine::Camera other(60.0f, 1.0f);
	other.SetRotation(0.3f, 2.0f);
	other.SetPosition({ 1.0f, 2.0f, 3.0f });

	EditorCamera camera;
	camera.MoveTo(other, 0.1f, 100.0f);
	CHECK(IsNear(camera.GetCamera(1.0f).GetPosition(), other.GetPosition()));
	CHECK(IsNear(camera.GetCamera(1.0f).GetForward(), other.GetForward()));
	CHECK(camera.GetCamera(1.0f).GetFOV() == doctest::Approx(60.0f));
}
```

The first test is about a mistake that nearly every game has made once. If you press W and D together, the two directions add up, and you are 41 % faster. With E as a third one, it is 73 %.

Run the tests, and then fly.

---

## Step 5: The Console

The editor opens projects of others, so there will be warnings. They are in the terminal, but who starts an editor from a terminal? We want them in a panel.

A *sink* is a place where spdlog writes its messages. `Log::Init()` has used two of them since **Chapter 54**: the terminal and a file. Now a program can bring more:

**Update `VizEngine/src/VizEngine/Log.h`:**

```diff
 #include <filesystem>
 #include <memory>
 #include <string>
+#include <vector>
 #include "Core.h"
 #include "spdlog/spdlog.h"

...

         /// @brief Initialize the logging system. Call once at startup.
         /// @param file Also write to this file (Chapter 54). Without a name there is only the console.
-        static void Init(const std::filesystem::path& file = {});
+        /// @param more Other places that get each message, such as a panel (Chapter 67b).
+        static void Init(const std::filesystem::path& file = {}, const std::vector<spdlog::sink_ptr>& more = {});

         /// @brief Set log level for core (engine) logger.
         static void SetCoreLogLevel(LogLevel level);
```

**Update `VizEngine/src/VizEngine/Log.cpp`:**

```diff
 #include "Log.h"
 #include "spdlog/sinks/rotating_file_sink.h"
 #include "spdlog/sinks/stdout_color_sinks.h"
-#include <vector>

 namespace VizEngine
 {
...
     std::shared_ptr<spdlog::logger> Log::s_CoreLogger;
     std::shared_ptr<spdlog::logger> Log::s_ClientLogger;

-    void Log::Init(const std::filesystem::path& file)
+    void Log::Init(const std::filesystem::path& file, const std::vector<spdlog::sink_ptr>& more)
     {
         // Both loggers write to the same sinks: the console, and a file if we have a name (Chapter 54)
         std::vector<spdlog::sink_ptr> sinks;
...
                 fileError = e.what();
             }
         }
+
+        sinks.insert(sinks.end(), more.begin(), more.end());  // Chapter 67b

         // "VizPsyche" for engine messages, "Client" for application messages
         s_CoreLogger = std::make_shared<spdlog::logger>("VizPsyche", sinks.begin(), sinks.end());
```

And this is ours. It keeps 1000 lines:

**Create `Editor/src/Core/LogHistory.h`:**

```cpp
// Editor/src/Core/LogHistory.h
// Chapter 67b: The Editor Program — keeps the last messages of the log for the console.

#pragma once

#include <spdlog/sinks/base_sink.h>

#include <cstdint>
#include <deque>
#include <mutex>
#include <string>

namespace Editor
{
	struct LogLine
	{
		spdlog::level::level_enum Level = spdlog::level::info;
		std::string Time;    // Such as 14:05:59
		std::string Logger;  // Who has written it: the engine or the application
		std::string Text;    // One line. A message with several lines becomes several of these
	};

	/**
	 * Give it to Log::Init(). Then it gets each message, also those from before there is a window.
	 * When it is full, warnings and errors stay longer than the rest.
	 */
	class LogHistory : public spdlog::sinks::base_sink<std::mutex>
	{
	public:
		static constexpr size_t MaxLines = 1000;

		/**
		 * Copy the lines, if there is something new. The console can then log mistakes while it shows them.
		 * @param version What the last call has written there, or 0
		 */
		void Read(std::deque<LogLine>& lines, uint64_t& version);

		void Clear();

	protected:
		// spdlog calls both of them, and locks before
		void sink_it_(const spdlog::details::log_msg& message) override;
		void flush_() override {}

	private:
		std::deque<LogLine> m_Lines;
		uint64_t m_Version = 1;  // Grows with each change
	};
}
```

**Create `Editor/src/Core/LogHistory.cpp`:**

```cpp
// Editor/src/Core/LogHistory.cpp

#include "LogHistory.h"

#include <spdlog/details/os.h>
#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <chrono>
#include <sstream>

namespace Editor
{
	void LogHistory::sink_it_(const spdlog::details::log_msg& message)
	{
		LogLine line;
		line.Level = message.level;
		const std::tm time = spdlog::details::os::localtime(std::chrono::system_clock::to_time_t(message.time));
		line.Time = fmt::format("{:02}:{:02}:{:02}", time.tm_hour, time.tm_min, time.tm_sec);
		line.Logger = std::string(message.logger_name.data(), message.logger_name.size());

		std::istringstream text(std::string(message.payload.data(), message.payload.size()));
		while (std::getline(text, line.Text))
			m_Lines.push_back(line);

		// Make room, but not at the cost of a warning. A debug build writes thousands of small notes at its start
		while (m_Lines.size() > MaxLines)
		{
			const auto note = std::find_if(m_Lines.begin(), m_Lines.end(),
				[](const LogLine& old) { return old.Level < spdlog::level::warn; });
			m_Lines.erase(note != m_Lines.end() ? note : m_Lines.begin());
		}
		m_Version++;
	}

	void LogHistory::Read(std::deque<LogLine>& lines, uint64_t& version)
	{
		const std::lock_guard<std::mutex> lock(mutex_);
		if (version == m_Version) return;
		version = m_Version;
		lines = m_Lines;
	}

	void LogHistory::Clear()
	{
		const std::lock_guard<std::mutex> lock(mutex_);
		m_Lines.clear();
		m_Version++;
	}
}
```

**What goes when it is full?** The oldest line, was our first answer. Then we opened the Sandbox project in a debug build, and two of its four warnings were missing. The engine writes about 3500 lines at the start of a debug build, most of them about meshes and buffers, and these had pushed the warnings out. So the oldest *unimportant* line goes, and a warning only if there is nothing else.

**`base_sink` does the locking.** We only write `sink_it_()`, which spdlog calls for each message. In our own functions, we take the same lock.

**Why does `Read()` copy the lines?** Imagine that the panel goes through the list, and in the middle of it something logs a warning. That could be the panel itself. The list changes under our feet, or the lock waits for itself forever. With a copy, neither can happen. And the version number makes it cheap: most of the time nothing is new, so nothing is copied.

**A message with three lines becomes three entries.** An error of a shader is often long, and the panel relies on each entry being one line high.

Now the panel:

**Create `Editor/src/Panels/ConsolePanel.h`:**

```cpp
// Editor/src/Panels/ConsolePanel.h
// Chapter 67b: The Editor Program — the log in a panel.

#pragma once

#include "Core/LogHistory.h"

#include <imgui.h>

#include <memory>

namespace Editor
{
	class ConsolePanel
	{
	public:
		static constexpr const char* Name = "Console";

		explicit ConsolePanel(std::shared_ptr<LogHistory> history) : m_History(std::move(history)) {}

		void Draw(bool& isOpen);

	private:
		std::shared_ptr<LogHistory> m_History;
		std::deque<LogLine> m_Lines;
		uint64_t m_Version = 0;

		int m_Level = 0;           // Index of the lowest one that is shown
		ImGuiTextFilter m_Filter;  // Understands several words, and -word to leave something out
	};
}
```

**Create `Editor/src/Panels/ConsolePanel.cpp`:**

```cpp
// Editor/src/Panels/ConsolePanel.cpp

#include "ConsolePanel.h"

#include <string>
#include <vector>

namespace Editor
{
	static ImVec4 GetColor(spdlog::level::level_enum level)
	{
		if (level >= spdlog::level::err) return { 1.0f, 0.4f, 0.35f, 1.0f };
		if (level == spdlog::level::warn) return { 1.0f, 0.8f, 0.3f, 1.0f };
		if (level == spdlog::level::info) return ImGui::GetStyleColorVec4(ImGuiCol_Text);
		return ImGui::GetStyleColorVec4(ImGuiCol_TextDisabled);
	}

	void ConsolePanel::Draw(bool& isOpen)
	{
		if (!isOpen) return;
		if (!ImGui::Begin(Name, &isOpen))
		{
			ImGui::End();  // Also if Begin() says that nobody sees the panel
			return;
		}
		m_History->Read(m_Lines, m_Version);

		static const char* const s_LevelNames[] = { "Everything", "Information", "Warnings", "Errors" };
		static const spdlog::level::level_enum s_Levels[] = { spdlog::level::trace, spdlog::level::info, spdlog::level::warn, spdlog::level::err };
		ImGui::SetNextItemWidth(9.0f * ImGui::GetFontSize());
		ImGui::Combo("##Level", &m_Level, s_LevelNames, IM_ARRAYSIZE(s_LevelNames));
		ImGui::SameLine();
		m_Filter.Draw("Search", 16.0f * ImGui::GetFontSize());
		ImGui::SameLine();
		if (ImGui::Button("Clear"))
			m_History->Clear();
		ImGui::SameLine();
		const bool copy = ImGui::Button("Copy");

		std::vector<const LogLine*> shown;
		for (const LogLine& line : m_Lines)
		{
			if (line.Level >= s_Levels[m_Level] && m_Filter.PassFilter(line.Text.c_str()))
				shown.push_back(&line);
		}
		if (copy)
		{
			std::string text;
			for (const LogLine* line : shown)
				text += line->Time + " [" + line->Logger + "] " + line->Text + "\n";
			ImGui::SetClipboardText(text.c_str());
		}

		ImGui::Separator();
		if (ImGui::BeginChild("Lines", ImVec2(0.0f, 0.0f), ImGuiChildFlags_None, ImGuiWindowFlags_HorizontalScrollbar))
		{
			// A thousand lines, but only those that fit into the panel cost time
			ImGuiListClipper clipper;
			clipper.Begin(static_cast<int>(shown.size()));
			while (clipper.Step())
			{
				for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
				{
					ImGui::TextDisabled("%s", shown[i]->Time.c_str());
					ImGui::SameLine();
					// Not Text(): a message can contain a %
					ImGui::PushStyleColor(ImGuiCol_Text, GetColor(shown[i]->Level));
					ImGui::TextUnformatted(shown[i]->Text.c_str());
					ImGui::PopStyleColor();
				}
			}

			// Follow the end, unless somebody has scrolled up to read
			if (ImGui::GetScrollY() >= ImGui::GetScrollMaxY())
				ImGui::SetScrollHereY(1.0f);
		}
		ImGui::EndChild();
		ImGui::End();
	}
}
```

**The list clipper** asks for the height of one line, and calculates which lines are inside of the panel. We only draw these. With 1000 lines and a panel for ten, 990 are skipped.

**`TextUnformatted()`** and not `Text()`. A message that contains `%s` would be taken for a format, and ImGui would look for an argument that nobody has passed.

**The end of the list** is where new messages arrive. We follow it only if you are there already. If you have scrolled up to read something, the list stays where it is.

**`ImGuiTextFilter`** is a present from ImGui. `shader,texture` shows the lines with one of the two words, and `-framebuffer` leaves lines out.

The rest is a few lines in each file:

**Update `Editor/src/EditorApp.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Core/LogHistory.h"
+#include "Panels/ConsolePanel.h"
 #include "Panels/ViewportPanel.h"

 #include <VizEngine/Application.h>

+#include <memory>
 #include <vector>

 namespace Editor
...
 	class EditorApp : public VizEngine::Application
 	{
 	public:
+		explicit EditorApp(std::shared_ptr<LogHistory> history) : m_Console(std::move(history)) {}
+
 		void OnCreate() override;
 		void OnSceneLoaded(VizEngine::Scene& scene) override;
 		void OnUpdate(float deltaTime) override;
...

 		std::vector<Command> m_Commands;
 		ViewportPanel m_Viewport;
+		ConsolePanel m_Console;

 		bool m_ShowViewport = true;
+		bool m_ShowConsole = true;
 	};
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		};
 		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
 		addSwitch("Window", ViewportPanel::Name, 0, m_ShowViewport);
+		addSwitch("Window", ConsolePanel::Name, 0, m_ShowConsole);
 	}

 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
...
 		RunShortcuts(m_Commands);
 		ImGui::DockSpaceOverViewport();
 		m_Viewport.Draw(m_ShowViewport);
+		m_Console.Draw(m_ShowConsole);
 	}
 }
```

**Update `Editor/src/Main.cpp`:**

```diff
 // Editor/src/Main.cpp
 // Chapter 67b: The Editor Program — starts the editor: Editor MyGame.paths.json
-// Not with EntryPoint.h, because the editor keeps its files in a folder of its own.
+// Not with EntryPoint.h, because the editor keeps its files in a folder of its own, and shows the log.

 #include "EditorApp.h"

...
 	Paths::SetUserFolder("Editor");
 	const std::string pathError = Paths::Init(argc > 1 ? std::filesystem::path(argv[1]) : std::filesystem::path());

-	VizEngine::Log::Init(Paths::GetUserFile(".log"));
+	const auto history = std::make_shared<Editor::LogHistory>();
+	VizEngine::Log::Init(Paths::GetUserFile(".log"), { history });
 	if (!pathError.empty())
 	{
 		VP_CORE_CRITICAL("{}", pathError);
...
 	config.Height = 900;
 	config.SceneInWindow = false;  // The viewport shows it

-	return VizEngine::Engine::Get().Run(std::make_unique<Editor::EditorApp>(), config) ? 0 : 1;
+	return VizEngine::Engine::Get().Run(std::make_unique<Editor::EditorApp>(history), config) ? 0 : 1;
 }
```

The history exists before the log, and the log before the window. So the console also has the messages from the time when there was no console.

**Update `Editor/CMakeLists.txt`:**

```diff
 add_library(EditorCore STATIC
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
+    src/Core/LogHistory.cpp
+    src/Core/LogHistory.h
 )
 target_link_libraries(EditorCore PUBLIC VizEngine)
 target_include_directories(EditorCore PUBLIC src)
...
     src/Commands.h
     src/Panels/ViewportPanel.cpp
     src/Panels/ViewportPanel.h
+    src/Panels/ConsolePanel.cpp
+    src/Panels/ConsolePanel.h
 )
 target_link_libraries(Editor PRIVATE EditorCore VizEngineImGui)
```

**Update `Tests/src/EditorTests.cpp`:**

```diff
 #include <doctest.h>

 #include <Core/EditorCamera.h>
+#include <Core/LogHistory.h>
+
+#include <spdlog/logger.h>

 using Editor::CameraInput;
 using Editor::EditorCamera;
+using Editor::LogHistory;
+using Editor::LogLine;

 static bool IsNear(const glm::vec3& a, const glm::vec3& b) { return glm::length(a - b) < 0.001f; }

...
 	CHECK(IsNear(camera.GetCamera(1.0f).GetForward(), other.GetForward()));
 	CHECK(camera.GetCamera(1.0f).GetFOV() == doctest::Approx(60.0f));
 }
+
+TEST_CASE("The history of the log keeps the last lines, and warnings longer")
+{
+	const auto history = std::make_shared<LogHistory>();
+	spdlog::logger logger("Test", history);
+	std::deque<LogLine> lines;
+	uint64_t version = 0;
+
+	logger.warn("one\ntwo");
+	history->Read(lines, version);
+	REQUIRE(lines.size() == 2);  // A line of the panel for each line of the text
+	CHECK(lines[1].Text == "two");
+	CHECK(lines[1].Level == spdlog::level::warn);
+	CHECK(lines[1].Logger == "Test");
+
+	// Nothing new, so nothing is copied
+	lines.clear();
+	history->Read(lines, version);
+	CHECK(lines.empty());
+
+	for (size_t i = 0; i <= LogHistory::MaxLines; i++)
+		logger.info("{}", i);
+	history->Read(lines, version);
+	CHECK(lines.size() == LogHistory::MaxLines);
+	CHECK(lines[1].Text == "two");  // The warnings stay
+	CHECK(lines[2].Text == "3");
+	CHECK(lines.back().Text == std::to_string(LogHistory::MaxLines));
+
+	for (size_t i = 0; i <= LogHistory::MaxLines; i++)
+		logger.warn("{}", i);
+	history->Read(lines, version);
+	CHECK(lines.size() == LogHistory::MaxLines);  // Or it would grow without an end
+
+	history->Clear();
+	history->Read(lines, version);
+	CHECK(lines.empty());
+}
```

---

## Step 6: Everything in Its Place

Start the editor now as somebody who sees it for the first time. Two small panels lie on top of each other, and one has to know that they can be docked:

![The editor before this step. The panels Viewport and Console float in a gray window, and the console covers a part of the scene](../images/67b-floating.png)

We build the tree from the Background in code, but only if there is none yet:

**Update `Editor/src/EditorApp.h`:**

```diff

 	private:
 		void AddCommands();
+		void PlacePanels();

 		std::vector<Command> m_Commands;
 		ViewportPanel m_Viewport;
...

 		bool m_ShowViewport = true;
 		bool m_ShowConsole = true;
+		bool m_ResetLayout = false;
 	};
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 #include <VizEngine/Engine.h>

 #include <imgui.h>
+#include <imgui_internal.h>  // DockBuilder

 namespace Editor
 {
...
 		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
 		addSwitch("Window", ViewportPanel::Name, 0, m_ShowViewport);
 		addSwitch("Window", ConsolePanel::Name, 0, m_ShowConsole);
+		m_Commands.push_back({ "Window", "Reset Layout", 0, [this] { m_ResetLayout = true; } });
 	}

 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
...
 	{
 		DrawMenuBar(m_Commands);
 		RunShortcuts(m_Commands);
-		ImGui::DockSpaceOverViewport();
+		PlacePanels();
 		m_Viewport.Draw(m_ShowViewport);
 		m_Console.Draw(m_ShowConsole);
 	}
+
+	// The whole window below the menu bar is a place for panels. ImGui keeps the user's own layout in a file
+	void EditorApp::PlacePanels()
+	{
+		const ImGuiID space = ImHashStr("Editor");
+		if (m_ResetLayout || !ImGui::DockBuilderGetNode(space))
+		{
+			m_ResetLayout = false;
+			m_ShowViewport = m_ShowConsole = true;
+
+			ImGui::DockBuilderRemoveNode(space);
+			ImGui::DockBuilderAddNode(space, ImGuiDockNodeFlags_DockSpace);
+			ImGui::DockBuilderSetNodeSize(space, ImGui::GetMainViewport()->WorkSize);
+			ImGuiID bottom = 0, rest = 0;
+			ImGui::DockBuilderSplitNode(space, ImGuiDir_Down, 0.25f, &bottom, &rest);
+			ImGui::DockBuilderDockWindow(ViewportPanel::Name, rest);
+			ImGui::DockBuilderDockWindow(ConsolePanel::Name, bottom);
+			ImGui::DockBuilderFinish(space);
+		}
+		ImGui::DockSpaceOverViewport(space);
+	}
 }
```

**The dock space has a name of its own now.** ImGui loads the tree from its file before the first frame. If `DockBuilderGetNode()` finds a node with this ID, the user has a layout already, and we do not touch it.

**`DockBuilderSplitNode()`** divides a node, and gives back the IDs of both parts. Then each panel gets a part by its name. The panels do not know anything about it.

**`DockBuilder` is in `imgui_internal.h`.** This means that its author may change it in any version, without a word. It is the usual way to make a first layout, and there is no public one. We use it in one function, so there is one place to repair.

**Reset Layout** only sets a flag. The menu is drawn before the dock space, and the tree should not disappear while somebody is still working with it.

![The same window after this step. The viewport fills the upper part, with the console below](../images/67b-docked.png)

---

## Step 7: Lights and Cameras

Something is missing in our scene, and you may not have noticed. There are lights, and there is the camera of the game, but you cannot see where. They have no mesh.

**Chapter 61** has solved this. `DrawEntityShapes()` draws a sphere for each point light, an arrow for the sun, and the frustum for each camera. But it leaves out the active camera of the scene, because you are looking through it, and would only see lines at the edge. In the editor, you are not:

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.h`:**

```diff
 	 * @param all The lights and cameras that are not selected too
 	 * @param aspectRatio Of the window, for the views of the cameras
 	 * @param renderer Knows where the sunlight really comes from. nullptr: no shape for the sun
+	 * @param activeCameraToo For a picture that another camera takes (Chapter 67b)
 	 */
 	VizEngine_API void DrawEntityShapes(const Scene& scene, entt::entity selected, bool all,
-		float aspectRatio, const SceneRenderer* renderer);
+		float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo = false);
 }
```

**Update `VizEngine/src/VizEngine/Renderer/EntityShapes.cpp`:**

```diff
 	}

 	void DrawEntityShapes(const Scene& scene, entt::entity selected, bool all,
-		float aspectRatio, const SceneRenderer* renderer)
+		float aspectRatio, const SceneRenderer* renderer, bool activeCameraToo)
 	{
 		const auto& registry = scene.GetRegistry();
-		const entt::entity activeCamera = scene.GetActiveCamera();
+		// We are inside the view of the active camera, so there is nothing to see. Unless we use another one (Chapter 67b)
+		const entt::entity hidden = activeCameraToo ? entt::entity(entt::null) : scene.GetActiveCamera();

 		for (auto [entity, world, light] :
 			registry.view<const WorldTransform, const PointLight>(entt::exclude<Inactive>).each())
...
 				DebugDraw::Sphere(world.GetPosition(), light.GetRange(), GetLightColor(light.Diffuse));
 		}

-		// We are inside the view of the active camera, so there is nothing to see
 		for (auto [entity, world, lens] :
 			registry.view<const WorldTransform, const CameraLens>(entt::exclude<Inactive>).each())
 		{
-			if ((all || entity == selected) && entity != activeCamera)
+			if ((all || entity == selected) && entity != hidden)
 				DebugDraw::Frustum(scene.GetCamera(entity, aspectRatio).GetViewProjectionMatrix(), glm::vec4(1.0f));
 		}

...
 			DrawSun(*renderer);

 		// The selected entity can be gone. With a mesh, it has an outline already
-		if (registry.valid(selected) && selected != activeCamera
+		if (registry.valid(selected) && selected != hidden
 			&& registry.all_of<WorldTransform>(selected) && !registry.all_of<MeshRenderer>(selected))
 		{
 			DebugDraw::Axes(registry.get<WorldTransform>(selected).Matrix);
```

The Sandbox does not pass the new parameter, so nothing changes there.

**Update `Editor/src/EditorApp.h`:**

```diff

 		bool m_ShowViewport = true;
 		bool m_ShowConsole = true;
+		bool m_ShowShapes = true;
 		bool m_ResetLayout = false;
 	};
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff

 #include <VizEngine/Core/SceneRuntime.h>
 #include <VizEngine/Engine.h>
+#include <VizEngine/Renderer/EntityShapes.h>

 #include <imgui.h>
 #include <imgui_internal.h>  // DockBuilder
...
 		auto& runtime = Engine::Get().GetSceneRuntime();
 		runtime.SetRunning(false);

+		// Lights and cameras have no mesh (Chapter 61). The long name, because the game may have a system "Shapes"
+		runtime.AddSystem("Editor: Shapes", VizEngine::Phase::LateUpdate, [this](VizEngine::Scene& scene, float)
+		{
+			if (m_ShowShapes)
+				VizEngine::DrawEntityShapes(scene, entt::null, true, 16.0f / 9.0f, &Engine::Get().GetSceneRenderer(), true);
+		}, VizEngine::RunWhenStopped);
+
 		m_Viewport.Create();
 		AddCommands();
 	}
...
 			m_Commands.push_back({ menu, name, keys, [&value] { value = !value; }, [&value] { return value; } });
 		};
 		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
+		addSwitch("View", "Lights and Cameras", ImGuiMod_Ctrl | ImGuiKey_L, m_ShowShapes);
 		addSwitch("Window", ViewportPanel::Name, 0, m_ShowViewport);
 		addSwitch("Window", ConsolePanel::Name, 0, m_ShowConsole);
 		m_Commands.push_back({ "Window", "Reset Layout", 0, [this] { m_ResetLayout = true; } });
```

**It is a system**, and not a call in `OnUpdate()`. The shapes need the world transforms, and in `OnUpdate()` these are still from the last frame. `RunWhenStopped` is necessary, because our scene never runs.

**The name is long** for a reason. Systems have one list for all, and the game can add its own. If both had a system called `Shapes`, one would not be accepted.

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Editor.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Editor
```

In Visual Studio, choose **Editor** as the startup project.

### Check it

1. **Fly.** Hold the right mouse button on the scene, and use WASD, Q and E. Turn the wheel meanwhile: the speed is in the upper left corner. With Shift, you are three times as fast. The console does not scroll.
2. **Shift and roll.** Let the button go. The wheel goes forward and back, and with the middle button, the scene follows your mouse.
3. **The console.** Choose **Warnings**. There are four about components:

   ![The console with the filter Warnings. Four yellow lines say that nobody has registered the components Spin, Hover, LookAt and MainLight](../images/67b-console.png)

   In a debug build, the driver of your graphics card may add one of its own. The four are right. These components are in the code of the Sandbox program, and the editor does not have it. The engine keeps their text (**Chapter 59**), so nothing is lost.
4. **Your layout.** Pull the console to the right edge, and close the editor. Start it again: the console is still at the right. **Window > Reset Layout** brings it back.
5. **Tabs.** Pull the console into the middle of the viewport. Now they are two tabs. Go back with Reset Layout.
6. **Ctrl+L** hides the lights and cameras. Look at the menu **View** too: the check mark is gone.
7. **Another scene.** In `Sandbox/Sandbox.vizproject`, write `"startScene": "assets/scenes/street.scene"`, and start the editor again. This is the first picture of this chapter. Then put `sandbox.scene` back.

### A game in the editor

Now the real reason for all of this. Build DuckDuckRun from **Chapter 66g**, and open it with the editor from its own build folder:

```bash
# Windows
cd ..\DuckDuckRun
cmake -B build
cmake --build build --config Debug
build\bin\Debug\Editor.exe build\bin\Debug\DuckDuckRun.paths.json
cd ..\VizPsyche

# Linux
cd ../DuckDuckRun
cmake -B build
cmake --build build
./build/bin/Editor build/bin/DuckDuckRun.paths.json
cd ../VizPsyche
```

![DuckDuckRun in the editor. The room from the side, with the cars on the floor, the books, and white lines that show what the camera of the game sees](../images/67b-game.png)

No component is unknown this time, because the editor has loaded the library of the game. The cars stand still, and the white lines are the view of the player.

Leave the editor open, fly somewhere, and build the game again after a small change in `DuckDuckRun.cpp`. The game is loaded again, and you are still where you were.

---

## What Does It Cost?

Measured in a release build without VSync, with an RTX 5080 and a window of 1600 x 900.

| | Time for a frame |
|---|---|
| Viewport and console | 0.89 ms |
| Viewport closed | 0.13 ms |

**Pulling at the edge** is more expensive, because each new size means new textures for the whole view. In an early version of this editor, a viewport of about 1900 x 770 needed 5.2 ms for such a frame, instead of 2.2 ms. That is no problem at 60 frames per second, and it ends when you let go.

---

## Limits of the Method

- **It only shows.** You cannot select, change or save anything.
- **One project and one scene per start.** To open another one, close the editor and give it another paths file.
- **A game that does not load ends the program.** `Engine::Run()` returns, as it does in the player. The console is no help then. The reason is in `Editor.log`, in the folder `VizPsyche/Editor` of the user.
- **A game that builds its level in code looks empty.** The code does not run here, so there is only what the scene file contains.
- **Systems with `RunWhenStopped` run**, also those of the game.
- **Closed panels come back.** ImGui remembers where a panel was, but not our `bool`. The place of the camera is also gone after a restart.
- **Small text on a display with 200 %** on Windows and on X11. There, ImGui counts in real pixels, and our font has 13 of them.
- **Two editors at the same time** share one log, one layout and one file with settings. The last one that closes wins.
- **All views show the lines.** Debug lines are shared since **Chapter 67**, so a second view would have them too.
- **Windows.** We have built the editor for Windows with Clang and run it on Linux, in Wine: flying, docking and the console work, and all tests pass. We have not tried Visual Studio or a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `DockingEnable` is not a member of ImGui | CMake has put the submodule back | `git add VizEngine/vendor/imgui` after the checkout, then configure again |
| `undefined reference to ImGui::...` in the editor | The engine was compiled without our setting, so it shows no functions of ImGui | The line with `IMGUI_USER_CONFIG` in `VizEngine/CMakeLists.txt` |
| A crash in the first `ImGui::Begin()` | The source files of ImGui are also in the editor, so there are two contexts | Only the engine compiles them |
| `ImGui: ... "Missing EndChild()"` in the log, but there is no `BeginChild()` | An `End()` is missing. A docked panel is a child window for ImGui | `End()` after each `Begin()`, also if it has returned false |
| The viewport is black | The project has no scene, or the view gets no camera | Look at `startScene`, and at `m_IsVisible` |
| WASD writes into the search field of the console while you fly | The focus is still there | `SetWindowFocus()` when the flight begins |
| `The game does not fit this program` | Editor and game are from two build folders, or from Debug and Release | Use the editor from the build folder of the game |
| The new layout does not appear | There is an old one in the file | **Window > Reset Layout** |

---

## Milestone

**Chapter 67b Complete — The Editor Program**

At this point, your engine has:

**A third kind of program.** The Sandbox tries things out, the player runs a game, and the editor looks into one.

**One ImGui for all**, inside of the engine, with docking, menus and shortcuts for a program that asks for it.

**A viewport with its own camera**, so that you can look at a scene without touching it.

**A console** with everything that the engine has said, from the first line on.

---

## Exercises

1. **Back to the camera of the game.** After a long flight, you may want to see what the player sees. Add a command **Camera of the Scene** to the menu **View**, with Ctrl+Home. *Check:* fly away and press the keys. The picture is the one from the start.
2. **How bad is it?** Show the number of warnings and errors next to the button **Copy**, also when the filter hides them. *Check:* for the Sandbox project, it says 4 warnings and 0 errors, or some more warnings in a debug build. After **Clear**, both are 0.
3. **A panel for the times.** Add a third panel with the GPU times of the viewport. They are in the `Timer` of its view, and `SandboxApp.cpp` shows how to read them. Give it a place in the default layout too. *Check:* the panel is in the menu **Window**, and Reset Layout brings it to its place. If you make the viewport smaller, the times go down.

---

## What's Next

The editor works, and it looks like a tool from ImGui's own examples: blue, with a small pixel font. It has one speed for flying at the start, one color for each kind of message, and one layout. A program that you use for hours should fit you.

**Chapter 67c: Preferences** gives it a window for that, with themes, fonts and layouts that you can save.

> **Next:** Chapter 67c: Preferences *(planned)*

> **Previous:** [Chapter 67: Views](67_Views.md)

> **Index:** [Table of Contents](INDEX.md)
