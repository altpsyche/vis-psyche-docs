\newpage

# Chapter 73: Project Settings

A project gets a window for its settings: its name, its first scene, its icon, the folder for the files of the player, and the window that the game opens. The project file keeps all of it, and a game starts with it without a line of C++.

---

## Introduction

In **Chapter 72j**, you made a game without leaving the editor. Now start it with the player. The window has 1280 x 720 pixels and the name of the project as its title, because `Player.cpp` says so. If you want another size, you have to change the player, and with it all other games.

The first scene is in the project file. To change it, you open that file in a text editor. A name that you change there has a side effect that nobody tells you about: the settings of the player are in a folder with the name of the project (**Chapter 55**), so all players lose them.

**This chapter's solution**: the project file says more, the engine reads all of it before the application begins, and the editor has a window that writes it.

There is one difficulty. A game now has three places that say how large its window is: the engine has a default, the project wants something else, and the player drags the window to a third size. The idea to keep from this chapter:

> **Three choose, one after the other: the engine, the project, the player. Each one only writes down what is different from the one before.**

---

## What We're Building

![The window Project Settings with the page General: name, first scene, icon and user folder. Below them stands the folder for the files of the player](../images/73-general.png)

| Class / File | Description |
|---|---|
| **ProjectSettings** | Everything that a project file says. Reads and writes its text. |
| **Paths** update | Keeps the settings of the open project. |
| **GLFWManager** update | Fullscreen, a window with a fixed size, an icon. |
| **SaveSettings()** update | Writes only what the player has changed. |
| **MakeConfig()** | Turns the wishes of a project into an `EngineConfig`. |
| **TextHistory** | Undo for small files that are saved at once. |
| **ProjectDocument** | The project file while somebody changes it. |
| **ProjectSettingsWindow** | The window in the editor. |

---

## Background

### Only the difference

Until now, `SaveSettings()` writes all values into the settings file of the player. That worked, because the defaults were in C++ and hardly ever changed. Think of a game that you have given to a friend:

1. Version 1 opens a window with 1280 x 720. Your friend plays, and changes nothing. The file says `"width": 1280`.
2. You decide that 1600 x 900 looks better, and put it into the project.
3. Your friend starts version 2. The file still says 1280, and the file of the player always wins.

Nobody has ever chosen 1280. But the file cannot tell a choice from a copy of the default. So a value that is equal to the default must not be in the file. The project file follows the same rule: a new project has two entries, and not twelve.

```mermaid
flowchart LR
    A[Engine: 1280 x 720] --> B[Project: width 1600]
    B --> C[Player: fullscreen]
    C --> D[Window]
```

### Two kinds of fullscreen

A program can ask the screen for another resolution, or take the one that is already there. The first kind was important when graphics cards were too slow for the whole screen. It has a price: the screen is black for a moment, and the windows of all other programs move together in a corner.

We take the second kind. The game gets the size and the rate that the screen has. If that is too much work for the graphics card, a game can render fewer pixels and enlarge the picture. It does not need the screen for that.

### When does a change count?

Many programs have the buttons "OK", "Cancel" and "Apply" for this. The buttons ask for a decision before you have seen the result. Our preferences (**Chapter 67c**) save each change at once, and this window does the same. But a project is shared with other people, so here a wrong click needs a way back. That is what `TextHistory` is for.

---

## Step 1: The Project File

**Create `VizEngine/src/VizEngine/Core/ProjectSettings.h`:**

```cpp
// VizEngine/src/VizEngine/Core/ProjectSettings.h
// Chapter 73: Project Settings — everything that a project file says.

#pragma once

#include "VizEngine/Core.h"

#include <string>

namespace VizEngine
{
	/** The window that the player opens. The user can change it, see Settings (Chapter 55b). */
	struct ProjectWindow
	{
		enum ModeChoice { Windowed, Maximized, Fullscreen };

		std::string Title;  // Empty: the name of the project
		int Width = 1280;
		int Height = 720;
		int Mode = Windowed;
		bool Resizable = true;
		bool VSync = true;

		bool operator==(const ProjectWindow&) const = default;
	};

	struct ProjectSettings
	{
		std::string Name;
		std::string Assets;      // The folder, seen from the project file
		std::string StartScene;  // Such as "assets/scenes/main.scene". Can be empty
		std::string Icon;        // Such as "assets/icon.png". Can be empty
		std::string UserFolder;  // For the settings and the log of the player. Empty: the name of the project
		ProjectWindow Window;

		const std::string& GetTitle() const { return Window.Title.empty() ? Name : Window.Title; }
		const std::string& GetUserFolder() const { return UserFolder.empty() ? Name : UserFolder; }

		bool operator==(const ProjectSettings&) const = default;
	};

	/** Can a folder have this name on every system? */
	VizEngine_API bool IsFolderName(const std::string& name);

	/**
	 * Entries that are missing or make no sense have their default values.
	 * @param text The contents of a project file
	 * @return What is wrong with it, or an empty text. Then the project has a name
	 */
	VizEngine_API std::string ReadProject(const std::string& text, ProjectSettings& project);

	/**
	 * Only what is not a default. What others have written into the file stays there.
	 * @param text The old contents
	 */
	VizEngine_API std::string WriteProject(const std::string& text, const ProjectSettings& project);
}
```

**Create `VizEngine/src/VizEngine/Core/ProjectSettings.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/ProjectSettings.cpp

#include "ProjectSettings.h"
#include "Settings.h"

#include "json.hpp"  // Comes with tinygltf

#include <algorithm>
#include <iterator>

using json = nlohmann::ordered_json;  // Keeps the order of the entries

namespace VizEngine
{
	static const char* const s_ModeNames[] = { "window", "maximized", "fullscreen" };  // In the order of the enum

	// The name of a project becomes the name of a folder
	bool IsFolderName(const std::string& name)
	{
		if (name.empty() || name.find_first_of("/\\:*?\"<>|") != std::string::npos)
			return false;

		// Also refuses "." and "..", which are other folders
		const auto isBad = [](char c) { return c == '.' || c == ' '; };
		return !isBad(name.front()) && !isBad(name.back());
	}

	// =========================================================================
	// Reading. There is no log yet when a program reads its project, so a wrong entry is only skipped
	// =========================================================================
	static void Read(const json& object, const char* key, std::string& value)
	{
		const auto entry = object.find(key);
		if (entry != object.end() && entry->is_string()) value = entry->get<std::string>();
	}

	static void Read(const json& object, const char* key, bool& value)
	{
		const auto entry = object.find(key);
		if (entry != object.end() && entry->is_boolean()) value = entry->get<bool>();
	}

	static void Read(const json& object, const char* key, int& value)
	{
		const auto entry = object.find(key);
		if (entry != object.end() && entry->is_number_integer())
			value = static_cast<int>(std::clamp<double>(entry->get<double>(), WindowSettings::MinSize, WindowSettings::MaxSize));
	}

	std::string ReadProject(const std::string& text, ProjectSettings& project)
	{
		project = {};
		const json root = json::parse(text, nullptr, false);  // false: no exception, the result is not an object
		if (!root.is_object()) return "It is not a valid JSON object";

		Read(root, "name", project.Name);
		Read(root, "assets", project.Assets);
		Read(root, "startScene", project.StartScene);
		Read(root, "icon", project.Icon);
		Read(root, "userFolder", project.UserFolder);
		if (!IsFolderName(project.UserFolder)) project.UserFolder.clear();

		if (const auto window = root.find("window"); window != root.end() && window->is_object())
		{
			Read(*window, "title", project.Window.Title);
			Read(*window, "width", project.Window.Width);
			Read(*window, "height", project.Window.Height);
			Read(*window, "resizable", project.Window.Resizable);
			Read(*window, "vsync", project.Window.VSync);
			const auto mode = std::find(std::begin(s_ModeNames), std::end(s_ModeNames), window->value("mode", json()));
			if (mode != std::end(s_ModeNames)) project.Window.Mode = static_cast<int>(mode - std::begin(s_ModeNames));
		}
		return IsFolderName(project.Name) ? "" : "\"" + project.Name + "\" cannot be the name of a project";
	}

	// =========================================================================
	// Writing
	// =========================================================================
	template <typename Value>
	static void Write(json& object, const char* key, const Value& value, const Value& usual)
	{
		if (value == usual) object.erase(key);
		else object[key] = value;
	}

	std::string WriteProject(const std::string& text, const ProjectSettings& project)
	{
		json root = json::parse(text, nullptr, false);
		if (!root.is_object()) root = json::object();
		const ProjectSettings usual;

		root["name"] = project.Name;
		root["assets"] = project.Assets;
		Write(root, "startScene", project.StartScene, usual.StartScene);
		Write(root, "icon", project.Icon, usual.Icon);
		Write(root, "userFolder", project.UserFolder, usual.UserFolder);

		json window = root.contains("window") && root["window"].is_object() ? root["window"] : json::object();
		Write(window, "title", project.Window.Title, usual.Window.Title);
		Write(window, "width", project.Window.Width, usual.Window.Width);
		Write(window, "height", project.Window.Height, usual.Window.Height);
		Write(window, "resizable", project.Window.Resizable, usual.Window.Resizable);
		Write(window, "vsync", project.Window.VSync, usual.Window.VSync);
		Write<std::string>(window, "mode", s_ModeNames[std::clamp(project.Window.Mode, 0, 2)], s_ModeNames[usual.Window.Mode]);
		if (window.empty()) root.erase("window");
		else root["window"] = window;

		return root.dump(2) + "\n";
	}
}
```

- **`WriteProject()` gets the old text.** It changes the entries that it knows, and leaves all others. A tool of yours can keep its own entries in the project file, and the editor does not delete them.
- **`ordered_json`** keeps the order of the entries. The usual `json` type sorts them by name, and then version control would show a change in every line.
- **A wrong entry is skipped.** `"width": "wide"` gives the usual width. Only a file without a usable name is refused, because the name becomes a folder.
- **`IsFolderName()`** comes from `Paths.cpp`. Reading the user folder needs it too: `"userFolder": "../other"` would leave the place where our files belong.

`Paths` has its own small reader for three of these entries. It goes away:

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff
 #include <filesystem>
 #include <string>
 #include "VizEngine/Core.h"
+#include "VizEngine/Core/ProjectSettings.h"

 namespace VizEngine
 {
...
 		static std::string Clean(const std::string& path);

 		/**
-		 * A file in the user folder, named after the program: ".log" gives "Sandbox.log".
+		 * A file in the user folder of the project, named after the program: ".log" gives "Sandbox.log".
 		 * Creates the folder, not the file. Empty if that is not possible.
 		 */
 		static std::filesystem::path GetUserFile(const std::string& ending);
...
 		 */
 		static void SetUserFolder(const std::string& name) { s_UserFolder = name; }

-		static const std::string& GetProjectName() { return s_ProjectName; }
+		static const std::string& GetProjectName() { return s_Project.Name; }

 		/** The first scene of the project, such as "assets/scenes/sandbox.scene". Can be empty (Chapter 65). */
-		static const std::string& GetStartScene() { return s_StartScene; }
-		/** After its file got another name. Does not change the project file (Chapter 72d). */
-		static void SetStartScene(const std::string& path) { s_StartScene = path; }
+		static const std::string& GetStartScene() { return s_Project.StartScene; }
+
+		/** Everything that the project file says (Chapter 73). */
+		static const ProjectSettings& GetProject() { return s_Project; }
+		/** After somebody has changed the file. Does not write it, and the folder of the assets stays the one from the start. */
+		static void SetProject(const ProjectSettings& project) { s_Project = project; }

 		/** Such as "/home/me/Game/Game.vizproject" (Chapter 72d). */
 		static const std::filesystem::path& GetProjectFile() { return s_ProjectFile; }
...
 		static std::filesystem::path s_Resources;
 		static std::filesystem::path s_Assets;
 		static std::filesystem::path s_ProjectFile;
-		static std::string s_ProjectName;
-		static std::string s_StartScene;
+		static ProjectSettings s_Project;  // Chapter 73
 		static std::filesystem::path s_GameLibrary;
-		static std::string s_UserFolder;  // Empty: the name of the project
+		static std::string s_UserFolder;  // Empty: the one of the project
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff

 #include <cstdlib>
 #include <fstream>
+#include <iterator>

 #ifdef _WIN32
 	#include <windows.h>
...
 	fs::path Paths::s_Resources;
 	fs::path Paths::s_Assets;
 	fs::path Paths::s_ProjectFile;
-	std::string Paths::s_ProjectName;
-	std::string Paths::s_StartScene;
+	ProjectSettings Paths::s_Project;
 	fs::path Paths::s_GameLibrary;
 	std::string Paths::s_UserFolder;

...
 	}


-	// The name of a project becomes the name of a folder
-	static bool IsFolderName(const std::string& name)
-	{
-		if (name.empty() || name.find_first_of("/\\:*?\"<>|") != std::string::npos)
-			return false;
-
-		// Also refuses "." and "..", which are other folders
-		const auto isBad = [](char c) { return c == '.' || c == ' '; };
-		return !isBad(name.front()) && !isBad(name.back());
-	}
-
 	// Empty if the entry is missing or is not a text
 	static std::string ReadText(const json& object, const char* key)
 	{
...
 		return entry != object.end() && entry->is_string() ? entry->get<std::string>() : "";
 	}

-	// Fills the object, or returns what is wrong with the file
-	static std::string ReadObject(const fs::path& file, json& object)
+	// Fills the text, or returns what is wrong with the file
+	static std::string ReadFile(const fs::path& file, std::string& text)
 	{
 		std::error_code ignored;
 		if (!fs::is_regular_file(file, ignored))  // Opening a folder can throw later
 			return "There is no file " + Paths::ToUtf8(file);

 		std::ifstream stream(file);
-		object = json::parse(stream, nullptr, false);  // false: no exception, the result is not an object
+		text.assign(std::istreambuf_iterator<char>(stream), {});
+		return "";
+	}
+
+	// The same for a JSON object
+	static std::string ReadObject(const fs::path& file, json& object)
+	{
+		std::string text;
+		if (const std::string error = ReadFile(file, text); !error.empty())
+			return error;
+		object = json::parse(text, nullptr, false);  // false: no exception, the result is not an object
 		return object.is_object() ? "" : Paths::ToUtf8(file) + " is not a valid JSON object";
 	}

...
 	{
 		s_Resources = resources;
 		s_Assets = s_ProjectFile = s_GameLibrary = fs::path();
-		s_ProjectName = s_StartScene = "";
+		s_Project = {};

 		std::error_code ignored;
 		if (!fs::is_directory(s_Resources / "shaders", ignored))
...
 		if (projectFile.empty())
 			return "";

-		// The project file: its name, its assets and its first scene
-		json project;
-		const std::string error = ReadObject(projectFile, project);
-		if (!error.empty())
+		std::string text;
+		if (const std::string error = ReadFile(projectFile, text); !error.empty())
 			return error;
-		const std::string name = ReadText(project, "name");
-		if (!IsFolderName(name))
-			return "\"" + name + "\" cannot be the name of a project, see " + ToUtf8(projectFile);
-		s_ProjectName = name;
+		ProjectSettings project;  // Chapter 73
+		if (const std::string error = ReadProject(text, project); !error.empty())
+			return ToUtf8(projectFile) + ": " + error;
+		s_Project = project;
 		s_ProjectFile = fs::absolute(projectFile).lexically_normal();  // Chapter 72d
-		s_Assets = s_ProjectFile.parent_path() / FromUtf8(ReadText(project, "assets"));
-		s_StartScene = ReadText(project, "startScene");  // Chapter 65
+		s_Assets = s_ProjectFile.parent_path() / FromUtf8(project.Assets);

 		return "";
 	}

 	std::string Paths::ReadProjectName(const fs::path& projectFile)
 	{
-		json project;
-		if (!ReadObject(projectFile, project).empty())
-			return "";
-		const std::string name = ReadText(project, "name");
-		return IsFolderName(name) ? name : "";
+		std::string text;
+		ProjectSettings project;
+		return ReadFile(projectFile, text).empty() && ReadProject(text, project).empty() ? project.Name : "";
 	}

 	fs::path Paths::ReadGameLibrary(const fs::path& pathsFile, const fs::path& projectFile)
...
 	{
 		// Without a project there is no name for the folder
 		fs::path folder = GetDataFolder();
-		const std::string& name = s_UserFolder.empty() ? s_ProjectName : s_UserFolder;  // Chapter 67b
+		const std::string& name = s_UserFolder.empty() ? s_Project.GetUserFolder() : s_UserFolder;  // Chapters 67b and 73
 		if (folder.empty() || name.empty())
 			return {};

```

`GetUserFile()` now asks for the user folder of the project. `Paths` had `SetStartScene()` for one entry. `SetProject()` does it for all of them.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/CPUTimer.h"
 #include "VizEngine/Core/GameClock.h"
 #include "VizEngine/Core/Paths.h"
+#include "VizEngine/Core/ProjectSettings.h"
 #include "VizEngine/Core/Image.h"
 #include "VizEngine/Core/Settings.h"

```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Input.cpp
     src/VizEngine/Core/InputActions.cpp
     src/VizEngine/Core/Paths.cpp
+    src/VizEngine/Core/ProjectSettings.cpp
     src/VizEngine/Core/Image.cpp
     src/VizEngine/Core/Settings.cpp
     src/VizEngine/Core/Assets.cpp
...
     src/VizEngine/Core/Input.h
     src/VizEngine/Core/InputActions.h
     src/VizEngine/Core/Paths.h
+    src/VizEngine/Core/ProjectSettings.h
     src/VizEngine/Core/Image.h
     src/VizEngine/Core/Settings.h
     src/VizEngine/Core/Assets.h
...
     VizEngine/Core/Messages.h
     VizEngine/Core/Model.h
     VizEngine/Core/Paths.h
+    VizEngine/Core/ProjectSettings.h
     VizEngine/Core/Prefab.h
     VizEngine/Core/Scene.h
     VizEngine/Core/SceneRuntime.h
```

The third place in this file is the list of headers that an installed engine contains (**Chapter 68**). A game includes `Paths.h`, and that includes the new header. Without this line, the engine would build, but no game could be built with the installed one.

The icon is a file of the project, like the first scene. If somebody renames it in the asset browser, the project file has to follow (**Chapter 72d**), and the search for unused files must not offer to delete it:

**Update `Editor/src/Core/FileChanges.cpp`:**

```diff
 			const std::string other = path.ends_with(".gltf") ? ReplaceNamesInModel(text, path, names, isMove) : ReplaceNames(text, names);
 			add(path, file, isMove ? Paths::Resolve(GetNewName(path, names)) : file, text, other);
 		}
-		// The first scene of the project
+		// The first scene of the project, and its icon (Chapter 73)
 		const fs::path& project = Paths::GetProjectFile();
 		const std::string text = ReadText(project);
 		add(Paths::ToUtf8(project.filename()), project, project, text, ReplaceNames(text, names));
...
 		}
 		for (const FileChange::Text& text : change.Texts)
 			if (!WriteText(text.File, text.New)) fault += (fault.empty() ? "These files still have the old name inside:\n" : "\n") + text.User;
-		if (const std::string first = Paths::GetStartScene(); !first.empty()) Paths::SetStartScene(GetNewName(first, change.Names));
+		VizEngine::ProjectSettings project = Paths::GetProject();  // Chapter 73
+		for (std::string* path : { &project.StartScene, &project.Icon })
+			if (!path->empty()) *path = GetNewName(*path, change.Names);
+		Paths::SetProject(project);
 		return true;
 	}
 }
```

**Update `Editor/src/Core/AssetUsers.cpp`:**

```diff
 		for (const std::string& file : files.Files)
 			if (HasNames(file)) add(file, m_Files.GetUses(file));
 		for (const auto& [user, text] : unsaved) add(user, FindNames(text));
-		if (!Paths::GetStartScene().empty())
-			add(Paths::ToUtf8(Paths::GetProjectFile().filename()), { Paths::Clean(Paths::GetStartScene()) });
+		for (const std::string& path : { Paths::GetStartScene(), Paths::GetProject().Icon })  // Chapter 73
+			if (!path.empty()) add(Paths::ToUtf8(Paths::GetProjectFile().filename()), { Paths::Clean(path) });

 		for (const fs::path& file : ListCode())
 		{
```

---

## Step 2: What a Window Can Do

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff

 namespace VizEngine
 {
+    struct Image;
+
     class VizEngine_API GLFWManager
     {
     public:
...
         void KeepOpen();                          // After WindowShouldClose() (Chapter 67e)
         void SetTitle(const std::string& title);  // Chapter 67e
         void SwapBuffers();
+
+        // Chapter 73
+        void SetFullscreen(bool fullscreen);  // On the screen that shows the window, with the size that this screen has
+        bool IsFullscreen() const;
+        void SetResizable(bool resizable);    // By the user
+        void SetIcon(const Image& image);     // Not on Wayland, where it comes from the file that starts the program
         GLFWwindow* GetWindow() const;

         void SetEventCallback(const EventCallbackFn& callback) { m_EventCallback = callback; }
...
     private:
         GLFWwindow* m_Window;
         EventCallbackFn m_EventCallback;
+
+        struct Place { int X = 0, Y = 0, Width = 0, Height = 0; bool IsMaximized = false; };
+        Place m_PlaceBefore;  // Fullscreen (Chapter 73)

         static void FramebufferSizeCallback(GLFWwindow* window, int width, int height);
         static void KeyCallback(GLFWwindow* window, int key, int scancode, int action, int mods);
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff

 #include "GLFWManager.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Image.h"
 #include "VizEngine/Core/Input.h"
 #include "VizEngine/Events/ApplicationEvent.h"
 #include "VizEngine/Events/KeyEvent.h"
 #include "VizEngine/Events/MouseEvent.h"

 #include <stdexcept>
+#include <utility>
+#include <vector>

 namespace VizEngine
 {
...
         glfwSetWindowTitle(m_Window, title.c_str());
     }

+    // ----- Chapter 73 -----
+
+    bool GLFWManager::IsFullscreen() const
+    {
+        return glfwGetWindowMonitor(m_Window) != nullptr;
+    }
+
+    // The screen with the middle of the window. A window on Wayland does not know where it is, so there it is the first one
+    static GLFWmonitor* FindMonitor(int x, int y)
+    {
+        int count = 0;
+        GLFWmonitor** monitors = glfwGetMonitors(&count);
+        for (int i = 0; i < count; i++)
+        {
+            int left = 0, top = 0;
+            glfwGetMonitorPos(monitors[i], &left, &top);
+            const GLFWvidmode* mode = glfwGetVideoMode(monitors[i]);
+            if (mode && x >= left && x < left + mode->width && y >= top && y < top + mode->height) return monitors[i];
+        }
+        return glfwGetPrimaryMonitor();
+    }
+
+    void GLFWManager::SetFullscreen(bool fullscreen)
+    {
+        if (fullscreen == IsFullscreen()) return;
+        Place& place = m_PlaceBefore;
+        if (!fullscreen)
+        {
+            glfwSetWindowMonitor(m_Window, nullptr, place.X, place.Y, place.Width, place.Height, 0);
+            if (place.IsMaximized) glfwMaximizeWindow(m_Window);
+            return;
+        }
+
+        place = {};
+        if (glfwGetPlatform() != GLFW_PLATFORM_WAYLAND)
+            glfwGetWindowPos(m_Window, &place.X, &place.Y);
+        glfwGetWindowSize(m_Window, &place.Width, &place.Height);
+        place.IsMaximized = glfwGetWindowAttrib(m_Window, GLFW_MAXIMIZED) == GLFW_TRUE;
+
+        GLFWmonitor* monitor = FindMonitor(place.X + place.Width / 2, place.Y + place.Height / 2);
+        const GLFWvidmode* mode = monitor ? glfwGetVideoMode(monitor) : nullptr;
+        if (!mode) return;
+        // The screen keeps its size and its rate, so other windows do not move, and going back is fast
+        glfwSetWindowMonitor(m_Window, monitor, 0, 0, mode->width, mode->height, mode->refreshRate);
+    }
+
+    void GLFWManager::SetResizable(bool resizable)
+    {
+        glfwSetWindowAttrib(m_Window, GLFW_RESIZABLE, resizable ? GLFW_TRUE : GLFW_FALSE);
+    }
+
+    void GLFWManager::SetIcon(const Image& image)
+    {
+        if (image.IsEmpty() || glfwGetPlatform() == GLFW_PLATFORM_WAYLAND) return;
+
+        // The system takes the one that fits best: for the title, for the list of programs, and so on
+        std::vector<Image> images;
+        for (int size : { 256, 64, 48, 32, 16 })
+        {
+            Image smaller = images.empty() ? image : images.back();
+            smaller.Shrink(size);
+            images.push_back(std::move(smaller));
+        }
+        std::vector<GLFWimage> icons;
+        for (Image& each : images)
+            icons.push_back({ each.Width, each.Height, each.Pixels.data() });
+        glfwSetWindowIcon(m_Window, static_cast<int>(icons.size()), icons.data());
+    }
+
     void GLFWManager::PollEvents()
     {
         glfwPollEvents();
```

- **`SetFullscreen()` remembers the place** of the window. GLFW does not do it for us. Without `m_PlaceBefore`, the way back would need a size, and we would have none.
- **`FindMonitor()`** takes the screen that shows the middle of the window. On Wayland, a program cannot ask where its window is. Both numbers of its place stay 0 there, so we find the screen that begins at 0, 0.
- **The icon gets five sizes.** Windows shows one with 16 pixels in the title and a large one when you press Alt+Tab. If we gave it only the large picture, the system would make it smaller in a fast and ugly way. `Shrink()` from **Chapter 72c** takes the average.
- **No icon on Wayland.** The system takes it from the file that starts the program. GLFW would report an error, so we do not even ask.

Alt+Enter is the usual key for fullscreen. But Enter can also be a key of the game. If a menu has the focus at that moment, the player would go to fullscreen and start a new game with the same press. So the engine takes the key away:

**Update `VizEngine/src/VizEngine/Core/Input.h`:**

```diff
         static bool IsKeyHeld(KeyCode key);      // Currently held
         static bool IsKeyReleased(KeyCode key);  // Just released this frame

+        // Nobody hears of this key until the user has released it (Chapter 73)
+        static void TakeKey(KeyCode key);
+
         // Mouse buttons
         static bool IsMouseButtonPressed(MouseCode button);
         static bool IsMouseButtonHeld(MouseCode button);
...
         // Pressed since the last frame, even if it is already released again (Chapter 64)
         static bool s_NewKeys[512];
         static bool s_NewMouseButtons[8];
+        static std::optional<KeyCode> s_TakenKey;  // Chapter 73
         static bool s_CursorCaptured;
         static bool s_WantsCursor;  // The game (Chapter 71g)
         static std::optional<bool> s_OverruledCursor;
```

**Update `VizEngine/src/VizEngine/Core/Input.cpp`:**

```diff
     bool Input::s_FirstMouse = true;
     bool Input::s_NewKeys[MAX_KEYS] = { false };
     bool Input::s_NewMouseButtons[MAX_MOUSE_BUTTONS] = { false };
+    std::optional<KeyCode> Input::s_TakenKey;
     bool Input::s_CursorCaptured = false;
     bool Input::s_WantsCursor = false;
     std::optional<bool> Input::s_OverruledCursor;
...
             s_CurrentKeys[key] = s_NewKeys[key] || (glfwGetKey(s_Window, key) == GLFW_PRESS);
         }
         
+        // Chapter 73
+        if (s_TakenKey)
+        {
+            bool& isHeld = s_CurrentKeys[static_cast<int>(*s_TakenKey)];
+            if (!isHeld) s_TakenKey.reset();
+            isHeld = false;
+        }
+
         // Update current mouse button states
         for (int button = 0; button < MAX_MOUSE_BUTTONS; button++)
         {
...
         int k = static_cast<int>(key);
         if (k < 0 || k >= MAX_KEYS) return false;
         return !s_CurrentKeys[k] && s_PreviousKeys[k];
+    }
+
+    void Input::TakeKey(KeyCode key)
+    {
+        s_TakenKey = key;
     }

     bool Input::IsMouseButtonPressed(MouseCode button)
```

`Input` looks at the state of each key once per frame. A taken key is "not held" for everybody, until the user has released it. After that, it works again.

---

## Step 3: Only What Is Different

**Update `VizEngine/src/VizEngine/Core/Settings.h`:**

```diff
 		int Height = 800;
 		bool VSync = true;
 		bool Maximized = false;  // Then Width and Height are those from before (Chapter 67c)
+		bool Fullscreen = false;  // Here too (Chapter 73)
+
+		bool operator==(const WindowSettings&) const = default;
 	};

 	enum class QualityLevel
...
 	 */
 	VizEngine_API void LoadSettings(const std::filesystem::path& file, Settings& settings);

-	VizEngine_API void SaveSettings(const std::filesystem::path& file, const Settings& settings);
+	/**
+	 * Writes only what is different, so that a new version of the program can have other defaults (Chapter 73).
+	 * @param defaults What the program starts with if there is no file
+	 */
+	VizEngine_API void SaveSettings(const std::filesystem::path& file, const Settings& settings, const Settings& defaults = {});
 }
```

**Update `VizEngine/src/VizEngine/Core/Settings.cpp`:**

```diff
 		Read(window, "height", settings.Window.Height, WindowSettings::MinSize, WindowSettings::MaxSize);
 		Read(window, "vsync", settings.Window.VSync);
 		Read(window, "maximized", settings.Window.Maximized);  // Chapter 67c
+		Read(window, "fullscreen", settings.Window.Fullscreen);  // Chapter 73

 		Read(root, "debugContext", settings.DebugContext);

...
 	}


-	void SaveSettings(const fs::path& file, const Settings& settings)
+	// Chapter 73
+	template <typename Value>
+	static void Write(json& root, const char* group, const char* key, const Value& value, const Value& usual)
+	{
+		if (value != usual) root[group][key] = value;  // The group comes with its first entry
+	}
+
+	void SaveSettings(const fs::path& file, const Settings& settings, const Settings& defaults)
 	{
 		if (file.empty())
 			return;  // No user folder (Chapter 55)

-		json root;
-		root["window"] = {
-			{ "width", settings.Window.Width },
-			{ "height", settings.Window.Height },
-			{ "vsync", settings.Window.VSync },
-			{ "maximized", settings.Window.Maximized }
-		};
+		json root = json::object();
+		Write(root, "window", "width", settings.Window.Width, defaults.Window.Width);
+		Write(root, "window", "height", settings.Window.Height, defaults.Window.Height);
+		Write(root, "window", "vsync", settings.Window.VSync, defaults.Window.VSync);
+		Write(root, "window", "maximized", settings.Window.Maximized, defaults.Window.Maximized);
+		Write(root, "window", "fullscreen", settings.Window.Fullscreen, defaults.Window.Fullscreen);
 		if (settings.DebugContext)
 			root["debugContext"] = *settings.DebugContext;

 		const GraphicsSettings& graphics = settings.Graphics;
-		root["graphics"] = {
-			{ "path", s_PathNames[static_cast<int>(graphics.Path)] },
-			{ "level", s_LevelNames[static_cast<int>(graphics.Level)] },
-			{ "ssao", graphics.SSAO },
-			{ "ssaoSamples", graphics.SSAOSamples },
-			{ "ssr", graphics.SSR },
-			{ "ssrSteps", graphics.SSRSteps },
-			{ "bloom", graphics.Bloom },
-			{ "shadowMapSize", graphics.ShadowMapSize }
-		};
+		if (graphics.Path != defaults.Graphics.Path)
+			root["graphics"]["path"] = s_PathNames[static_cast<int>(graphics.Path)];
+		if (graphics.Level != defaults.Graphics.Level || graphics.Level == QualityLevel::Custom)
+			root["graphics"]["level"] = s_LevelNames[static_cast<int>(graphics.Level)];
+		if (graphics.Level == QualityLevel::Custom)  // The user has seen all of them together, so they stay together
+		{
+			json& group = root["graphics"];
+			group["ssao"] = graphics.SSAO;
+			group["ssaoSamples"] = graphics.SSAOSamples;
+			group["ssr"] = graphics.SSR;
+			group["ssrSteps"] = graphics.SSRSteps;
+			group["bloom"] = graphics.Bloom;
+			group["shadowMapSize"] = graphics.ShadowMapSize;
+		}

 		// First into a second file: if this fails halfway, the old settings are still there
 		fs::path temporary = file;
```

- **`defaults`** is what the program starts with if there is no file. Each value is compared with it.
- **The level Custom is an exception.** Its values belong together. The player has seen this mixture on the screen and liked it. If we wrote only two of the six values, a new version of the game would mix them with four others, which nobody has chosen.
- **A file without any difference** contains `{}`. We write it all the same. If the player goes back to the defaults, the old values have to disappear.

---

## Step 4: From the Project to the Window

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 	struct ExtraScene;
 	class UIManager;
 	class Event;
+	struct ProjectSettings;

 	/**
 	 * Configuration for the Engine.
...

 		// False for a program that goes on without the game if its library cannot be loaded (Chapter 72j)
 		bool NeedsGame = true;
+
+		// Chapter 73
+		bool Maximized = false;
+		bool Fullscreen = false;
+		bool Resizable = true;
+		std::string Icon;            // A picture, such as "assets/icon.png"
+		bool FullscreenKeys = false;  // Alt+Enter goes to fullscreen and back
 	};
+
+	/** What a project wants. CreateApplication() gets it, and can still change it (Chapter 73). */
+	VizEngine_API EngineConfig MakeConfig(const ProjectSettings& project);

 	/**
 	 * Engine singleton that owns the game loop and core subsystems.
...

 		void SetTitle(const std::string& title);  // Of the window (Chapter 67e)
 		void SetVSync(bool enable);
+		void SetFullscreen(bool enable);  // Chapter 73

 		/**
 		 * Wait before each frame until something happens, but at most this long (Chapter 67c). 0: never wait.
...
 		bool m_Running = false;
 		bool m_SceneInWindow = true;  // Chapter 67b
 		bool m_HasDebugContext = false;
+		bool m_HasFullscreenKeys = false;  // Chapter 73
 	};
 }
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Application.h"
 #include "Log.h"
 #include "Events/Event.h"
+#include "Events/KeyEvent.h"

 #include "OpenGL/GLFWManager.h"
 #include "OpenGL/Renderer.h"
...
 #include "GUI/UIManager.h"
 #include "Core/Assets.h"
 #include "Core/ComponentRegistry.h"
+#include "Core/Image.h"
 #include "Core/Input.h"
 #include "Core/Paths.h"
 #include "Core/Prefab.h"
...
 	{
 		static Engine instance;
 		return instance;
+	}
+
+	// Chapter 73
+	EngineConfig MakeConfig(const ProjectSettings& project)
+	{
+		EngineConfig config;
+		config.Title = project.GetTitle();
+		config.Width = static_cast<uint32_t>(project.Window.Width);
+		config.Height = static_cast<uint32_t>(project.Window.Height);
+		config.VSync = project.Window.VSync;
+		config.Maximized = project.Window.Mode == ProjectWindow::Maximized;
+		config.Fullscreen = project.Window.Mode == ProjectWindow::Fullscreen;
+		config.Resizable = project.Window.Resizable;
+		config.Icon = project.Icon;
+		config.FullscreenKeys = true;
+		return config;
 	}

 	bool Engine::Run(std::unique_ptr<Application> app, const EngineConfig& config)
...

 		// Only after a normal end: the settings may be the reason for the failure (Chapter 55b)
 		if (success)
-			SaveSettings(Paths::GetUserFile(".settings.json"), m_Settings);
+			SaveSettings(Paths::GetUserFile(".settings.json"), m_Settings, m_DefaultSettings);

 		// Nothing from the game may be left when its library goes (Chapter 66d). The renderer keeps the maps
 		// of the last sky, and shaders that the game has given to it
...
 		VP_CORE_INFO("Initializing Engine...");

 		// The application chooses the defaults, the file of the user replaces them (Chapter 55b)
-		m_DefaultSettings.Window = { static_cast<int>(config.Width), static_cast<int>(config.Height), config.VSync };
+		m_DefaultSettings.Window = { static_cast<int>(config.Width), static_cast<int>(config.Height), config.VSync, config.Maximized, config.Fullscreen };
 		m_DefaultSettings.Graphics = config.Graphics;
 		m_Settings = m_DefaultSettings;
 		LoadSettings(Paths::GetUserFile(".settings.json"), m_Settings);
...
 			return false;
 		}

+		// Chapter 73
+		if (!config.Resizable)
+			m_Window->SetResizable(false);
+		if (!config.Icon.empty())
+			m_Window->SetIcon(Image::Read(Paths::Resolve(config.Icon)));
+		m_HasFullscreenKeys = config.FullscreenKeys;
+
 		// Initialize GLAD
 		if (!gladLoadGLLoader((GLADloadproc)glfwGetProcAddress))
 		{
...
 		VP_CORE_INFO("GPU: {}, debug context: {}", reinterpret_cast<const char*>(glGetString(GL_RENDERER)),
 			m_HasDebugContext ? "yes" : "no");

+		m_Window->SetFullscreen(m_Settings.Window.Fullscreen);  // Before the VSync, which some drivers keep for each screen (Chapter 73)
 		SetVSync(m_Settings.Window.VSync);

 		// OpenGL state setup
...
 		glfwSwapInterval(enable ? 1 : 0);
 	}

+	// Chapter 73
+	void Engine::SetFullscreen(bool enable)
+	{
+		m_Settings.Window.Fullscreen = enable;  // First, because the window reports its new size at once
+		GetWindow().SetFullscreen(enable);
+	}
+
 	void Engine::ResetSettings()
 	{
 		m_Settings = m_DefaultSettings;
+		SetFullscreen(m_Settings.Window.Fullscreen);
 		SetVSync(m_Settings.Window.VSync);
 		glfwRestoreWindow(m_Window->GetWindow());  // A maximized window has no size of its own
 		glfwSetWindowSize(m_Window->GetWindow(), m_Settings.Window.Width, m_Settings.Window.Height);
...
 	// the framebuffer, which is larger, so the window would grow with every start
 	void Engine::RememberWindowSize()
 	{
+		if (m_Settings.Window.Fullscreen || m_Window->IsFullscreen())
+			return;  // This is the size of the screen (Chapter 73)
+
 		int width = 0, height = 0;
 		glfwGetWindowSize(m_Window->GetWindow(), &width, &height);

...
 		if (e.GetEventType() == EventType::WindowResize)
 		{
 			RememberWindowSize();
+		}
+
+		// Before everybody else, and the game does not hear of this Enter (Chapter 73)
+		if (m_HasFullscreenKeys && e.GetEventType() == EventType::KeyPressed)
+		{
+			const auto& pressed = static_cast<KeyPressedEvent&>(e);
+			const auto isHeld = [this](int key) { return glfwGetKey(m_Window->GetWindow(), key) == GLFW_PRESS; };
+			if (pressed.GetKeyCode() == KeyCode::Enter && (isHeld(GLFW_KEY_LEFT_ALT) || isHeld(GLFW_KEY_RIGHT_ALT)))
+			{
+				Input::TakeKey(KeyCode::Enter);
+				if (!pressed.IsRepeat())
+					SetFullscreen(!m_Window->IsFullscreen());
+				return;
+			}
 		}

 		// Give ImGui first chance to handle events
```

- **`m_DefaultSettings`** are the wishes of the project, before the file of the player is read. That is all that `SaveSettings()` needs.
- **`SetFullscreen()` changes the setting first.** The window reports its new size while GLFW is still working. `RememberWindowSize()` would take the size of the screen for the one of the window. It asks the setting, so the setting must already be right.
- **The order at the start**: first fullscreen, then VSync. Some drivers keep VSync for each screen.
- **`IsRepeat()`**: a key that is held sends more events. Without this test, the window would flicker between both states.

The order of the three voices is now in the entry point:

**Update `VizEngine/src/VizEngine/EntryPoint.h`:**

```diff
 	else
 		VP_CORE_INFO("Log file: {}", VizEngine::Paths::ToUtf8(logFile));

-	VizEngine::EngineConfig config;
+	VizEngine::EngineConfig config = VizEngine::MakeConfig(VizEngine::Paths::GetProject());  // Chapter 73
 	auto app = VizEngine::CreateApplication(config);
 	const bool success = VizEngine::Engine::Get().Run(std::move(app), config);
 	// No delete needed - unique_ptr ownership transferred to Engine
```

`CreateApplication()` still gets the config and can change it. For most games there is nothing left to do. The player loses its numbers:

**Update `Player/src/Player.cpp`:**

```diff
 #include <VizEngine.h>
 #include <VizEngine/EntryPoint.h>  // main()

-std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig& config)
+std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig&)
 {
-	config.Title = Paths::GetProjectName();
-	config.Width = 1280;
-	config.Height = 720;
 	return std::make_unique<Application>();  // Everything else comes from the library and the scene
 }
```

And so does the Sandbox. Its title goes into its project file:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float m_LookSensitivity = 0.003f;
 };

-std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig& config)
+std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig&)
 {
-	config.Title = "Sandbox - VizPsyche";
-	config.Width = 1280;
-	config.Height = 720;
 	return std::make_unique<Sandbox>();
 }
```

**Update `Sandbox/Sandbox.vizproject`:**

```diff
 {
   "name": "Sandbox",
   "assets": "assets",
-  "startScene": "assets/scenes/sandbox.scene"
+  "startScene": "assets/scenes/sandbox.scene",
+  "window": {
+    "title": "Sandbox - VizPsyche"
+  }
 }
```

The editor has a `main()` of its own (**Chapter 67b**) and never calls `MakeConfig()`. That is right. The window of the editor is not the window of the game.

---

## Step 5: A File That Is Saved at Once

**Update `Editor/src/Core/FileChanges.h`:**

```diff
 	 */
 	bool CarryOut(const FileChange& change, std::string& fault);

+	/** First under another name, so that the old file is still there if this fails halfway. @return False: nothing has changed */
+	bool WriteText(const std::filesystem::path& file, const std::string& text);
+
 	/** For a file or a folder, without the path. @return What is wrong with it, or an empty text */
 	std::string CheckFileName(const std::string& name);

```

**Update `Editor/src/Core/FileChanges.cpp`:**

```diff
 	}

 	// First under another name: if this fails halfway, the old one is still there (Chapter 55b)
-	static bool WriteText(const fs::path& file, const std::string& text)
+	bool WriteText(const fs::path& file, const std::string& text)
 	{
 		fs::path temporary = file;
 		temporary += ".tmp";
```

**Create `Editor/src/Core/TextHistory.h`:**

```cpp
// Editor/src/Core/TextHistory.h
// Chapter 73: Project Settings — steps back for small files that the editor writes at once.

#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	/** Has nothing to do with the History of the scene (Chapter 70e). It keeps whole texts, because these files are small. */
	class TextHistory
	{
	public:
		/** After somebody has written the file. What was undone is gone then. */
		void Add(const std::filesystem::path& file, const std::string& before, const std::string& after);

		bool CanUndo() const { return m_Done > 0; }
		bool CanRedo() const { return m_Done < m_Steps.size(); }

		/** Writes the file of the step. @return What went wrong, or an empty text */
		std::string Undo();
		std::string Redo();

		/** Another program has written one of the files. An old text would delete its work. */
		void Clear();

	private:
		struct Step
		{
			std::filesystem::path File;
			std::string Before;
			std::string After;
		};
		std::vector<Step> m_Steps;
		size_t m_Done = 0;
	};
}
```

**Create `Editor/src/Core/TextHistory.cpp`:**

```cpp
// Editor/src/Core/TextHistory.cpp

#include "TextHistory.h"
#include "FileChanges.h"

#include <VizEngine/Core/Paths.h>

namespace Editor
{
	static std::string Write(const std::filesystem::path& file, const std::string& text)
	{
		return WriteText(file, text) ? "" : VizEngine::Paths::ToUtf8(file.filename()) + " cannot be written";
	}

	void TextHistory::Add(const std::filesystem::path& file, const std::string& before, const std::string& after)
	{
		m_Steps.resize(m_Done);
		m_Steps.push_back({ file, before, after });
		m_Done++;
	}

	std::string TextHistory::Undo()
	{
		if (!CanUndo()) return "";
		const Step& step = m_Steps[m_Done - 1];
		std::string fault = Write(step.File, step.Before);
		if (fault.empty()) m_Done--;
		return fault;
	}

	std::string TextHistory::Redo()
	{
		if (!CanRedo()) return "";
		const Step& step = m_Steps[m_Done];
		std::string fault = Write(step.File, step.After);
		if (fault.empty()) m_Done++;
		return fault;
	}

	void TextHistory::Clear()
	{
		m_Steps.clear();
		m_Done = 0;
	}
}
```

The history of the scene (**Chapter 70e**) keeps the differences of entities, because a scene can be large. A project file has less than one kilobyte. So we keep both texts of a step, and undo means: write the old one. Nothing can be forgotten that way, and the class does not know what is in the file.

**Create `Editor/src/Core/ProjectDocument.h`:**

```cpp
// Editor/src/Core/ProjectDocument.h
// Chapter 73: Project Settings — the file of the open project, while somebody changes it.

#pragma once

#include "TextHistory.h"

#include <VizEngine/Core/FileWatch.h>
#include <VizEngine/Core/ProjectSettings.h>

#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	/** Each change is in the file at once. */
	class ProjectDocument
	{
	public:
		VizEngine::ProjectSettings Settings;  // Change it, and call Save()

		ProjectDocument(std::filesystem::path file, TextHistory& history);

		/** @return What went wrong, or an empty text. Then the file and Paths have the new settings */
		std::string Save();

		/** After an undo, or after a change from outside. A file with a mistake changes nothing. */
		void Read();

		/** @return True if another program has changed the file. Then the settings are the new ones. Call it a few times per second */
		bool Update();

		bool IsChanged() const { return Settings != m_Saved; }

	private:
		std::filesystem::path m_File;
		VizEngine::FileWatch m_Watch;
		TextHistory& m_History;
		VizEngine::ProjectSettings m_Saved;
		std::string m_Text;
	};

	/**
	 * Projects that keep the settings of the player in the same folder.
	 * @param files Such as those of the list. The own one can be there too
	 * @return Their names, with their folders
	 */
	std::vector<std::string> FindSharedFolders(const std::string& own, const VizEngine::ProjectSettings& project, const std::vector<std::string>& files);
}
```

**Create `Editor/src/Core/ProjectDocument.cpp`:**

```cpp
// Editor/src/Core/ProjectDocument.cpp

#include "ProjectDocument.h"
#include "FileChanges.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iterator>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;
	using VizEngine::ProjectSettings;

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}

	ProjectDocument::ProjectDocument(fs::path file, TextHistory& history)
		: m_File(std::move(file)), m_History(history)
	{
		Read();
	}

	void ProjectDocument::Read()
	{
		m_Watch = {};  // Our own writing is no change from outside
		m_Watch.Add(m_File);
		const std::string text = ReadText(m_File);
		ProjectSettings project;
		if (!VizEngine::ReadProject(text, project).empty()) return;
		m_Text = text;
		Settings = m_Saved = project;
		Paths::SetProject(project);
	}

	bool ProjectDocument::Update()
	{
		if (!m_Watch.HasChanged()) return false;
		const std::string before = m_Text;
		Read();
		if (m_Text == before) return false;
		m_History.Clear();
		return true;
	}

	std::string ProjectDocument::Save()
	{
		if (!IsChanged()) return "";
		if (Settings.Name != m_Saved.Name)
		{
			// The folder of the player keeps its name, or all settings would be lost with the new version of the game
			if (Settings.UserFolder.empty()) Settings.UserFolder = m_Saved.Name;
			if (Settings.UserFolder == Settings.Name) Settings.UserFolder.clear();
		}

		std::string fault = CheckFileName(Settings.Name);
		if (fault.empty() && !Settings.UserFolder.empty()) fault = CheckFileName(Settings.UserFolder);
		if (!fault.empty())
		{
			Settings = m_Saved;
			return fault;
		}

		// Another program may have changed the file in this moment. Its other entries stay
		const std::string before = ReadText(m_File);
		const std::string after = VizEngine::WriteProject(before, Settings);
		if (!WriteText(m_File, after))
		{
			Settings = m_Saved;
			return Paths::ToUtf8(m_File.filename()) + " cannot be written";
		}
		if (before != m_Text) m_History.Clear();
		m_History.Add(m_File, before, after);
		Read();
		return "";
	}

	std::vector<std::string> FindSharedFolders(const std::string& own, const ProjectSettings& project, const std::vector<std::string>& files)
	{
		// On Windows, "Game" and "game" are one folder
		const auto toLower = [](std::string text)
		{
			std::transform(text.begin(), text.end(), text.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
			return text;
		};
		std::vector<std::string> shared;
		for (const std::string& file : files)
		{
			ProjectSettings other;
			const fs::path path = Paths::Resolve(file);
			if (file == own || !VizEngine::ReadProject(ReadText(path), other).empty()) continue;
			if (toLower(other.GetUserFolder()) == toLower(project.GetUserFolder())) shared.push_back(other.Name + " (" + Paths::ToUtf8(path.parent_path()) + ")");
		}
		return shared;
	}
}
```

- **A new name keeps the old folder.** `Save()` writes the old name into `userFolder`. Then the game has a new name, and the players still have their settings.
- **`Save()` reads the file again first.** Another program may have changed it since the last look. Its other entries are in `before`, so they stay.
- **A change from outside ends the history.** Undo would write a text from before that change, and delete it without a word.
- **`Read()` makes a new watch.** Otherwise, `Update()` would take our own writing for a change from outside.
- **`FindSharedFolders()`** compares without upper and lower case. On Windows, "Game" and "game" are the same folder. On Linux, they are two, but a project should work on both.

The copy for a crash (**Chapter 67f**) has the name of the project too. After a new name, the next start looks for another file:

**Update `Editor/src/Core/Recovery.h`:**

```diff
 		/** At once, before something dangerous. Not if the scene is saved, or if it cannot be. */
 		void Write(const SceneDocument& document);

+		/** The project has another name. The next start looks for this file (Chapter 73). */
+		void MoveTo(const std::filesystem::path& file);
+
 		/** Delete the file, if it is ours. */
 		void Clear();

```

**Update `Editor/src/Core/Recovery.cpp`:**

```diff
 		}
 	}

+	void Recovery::MoveTo(const fs::path& file)
+	{
+		std::error_code ignored;
+		if (m_IsOurs)
+			fs::rename(m_File, file, ignored);
+		m_File = file;
+	}
+
 	void Recovery::Clear()
 	{
 		std::error_code ignored;
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Previews.h
     src/Core/Programs.cpp
     src/Core/Programs.h
+    src/Core/ProjectDocument.cpp
+    src/Core/ProjectDocument.h
     src/Core/ProjectList.cpp
     src/Core/ProjectList.h
     src/Core/ProjectTemplates.cpp
...
     src/Core/Style.h
     src/Core/Surfaces.cpp
     src/Core/Surfaces.h
+    src/Core/TextHistory.cpp
+    src/Core/TextHistory.h
     src/Core/TextureSets.cpp
     src/Core/TextureSets.h
     src/Core/Theme.cpp
```

---

## Step 6: The Window

`PreferencesPanel` already has everything that we need: pages, a search, and a button that brings back the default of each field. It only knows one title, and it draws only the usual widgets.

**Update `Editor/src/Panels/PreferencesPanel.h`:**

```diff

 #include <functional>
 #include <string>
+#include <utility>
 #include <vector>

 namespace Editor
...
 	class PreferencesPanel
 	{
 	public:
-		static constexpr const char* Name = "Preferences";
+		/** @param name The title of the window */
+		explicit PreferencesPanel(std::string name) : m_Name(std::move(name)) {}
+
+		/** Draws the widget and the name of a field. @return False: draw the usual one (Chapter 73) */
+		std::function<bool(const VizEngine::ComponentField& field)> DrawOwn;

 		/** One more page, with the keys of all commands. The list must not grow after this. */
 		void AddKeys(VizEngine::FieldFile& file, std::vector<Command>& commands);
...
 		/** The next key belongs to this window. No command must run now. */
 		bool IsWaitingForKey() const { return m_WaitingField >= 0; }

+		bool HasFocus() const { return m_HasFocus; }  // Chapter 73
+
 	private:
 		void DrawPage(VizEngine::FieldFile& file, VizEngine::FieldGroup& group, bool isSearch);
 		void DrawKey(int field);
...
 			std::string Words;
 			std::function<void()> Draw;
 		};
+		std::string m_Name;
+		bool m_HasFocus = false;
 		std::vector<Part> m_Parts;
 		glm::vec3 m_WarningColor{ 1.0f };

```

**Update `Editor/src/Panels/PreferencesPanel.cpp`:**

```diff
 	void PreferencesPanel::Draw(bool& isOpen, FieldFile& file, const Theme& theme)
 	{
 		m_WarningColor = theme.Warning;
+		m_HasFocus = false;
 		if (!isOpen)
 		{
 			m_WaitingField = -1;
...
 		const ImVec2 room = ImGui::GetMainViewport()->WorkSize;
 		ImGui::SetNextWindowSize(ImVec2(std::min(54.0f * unit, room.x), std::min(30.0f * unit, room.y)), ImGuiCond_FirstUseEver);
 		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_FirstUseEver, ImVec2(0.5f, 0.5f));
-		if (!ImGui::Begin(Name, &isOpen))
+		if (!ImGui::Begin(m_Name.c_str(), &isOpen))
 		{
 			m_WaitingField = -1;
 			ImGui::End();
 			return;
 		}
+		m_HasFocus = ImGui::IsWindowFocused(ImGuiFocusedFlags_RootAndChildWindows);
 		if (IsWaitingForKey())
 			ReadKey();

...
 			ImGui::SetNextItemWidth(14.0f * ImGui::GetFontSize());
 			if (&group == m_Keys)
 				DrawKey(static_cast<int>(i));
-			else
+			else if (!DrawOwn || !DrawOwn(field))
 				VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(group.Object));
 			ImGui::PopID();
 		}
```

`DrawOwn` is asked first for each field. It can say no, and then the field gets the widget that it always had.

**Create `Editor/src/ProjectSettingsWindow.h`:**

```cpp
// Editor/src/ProjectSettingsWindow.h
// Chapter 73: Project Settings — everything that belongs to the project, and not to a scene.

#pragma once

#include "Commands.h"
#include "Core/AssetList.h"
#include "Core/ProjectDocument.h"
#include "Core/TextHistory.h"
#include "Core/Theme.h"
#include "Panels/Picker.h"
#include "Panels/PreferencesPanel.h"

#include <VizEngine/Core/FieldFile.h>

#include <functional>
#include <string>
#include <vector>

namespace Editor
{
	class ProjectSettingsWindow
	{
	public:
		std::function<void()> OnRenamed;  // The project has another name

		ProjectSettingsWindow();

		void AddCommands(std::vector<Command>& commands);

		/** Undo and Redo of the menu Edit belong to this window while it has the focus. */
		void ShareCommands(std::vector<Command>& commands);

		void SetPictures(PictureSource source) { m_Picker.GetPicture = std::move(source); }

		/** From the asset browser. */
		void SetStartScene(const std::string& path);

		/** In each frame, also while the window is closed. */
		void Draw(const Theme& theme);

	private:
		void Take();
		void Save();
		bool DrawField(const VizEngine::ComponentField& field);
		void DrawText(std::string& text);
		void DrawAssetField(std::string& path, AssetKind kind);
		void DrawFolder();
		void FindShared();

		TextHistory m_History;
		ProjectDocument m_Document;
		VizEngine::FieldFile m_File{ {} };  // Only the description. ProjectDocument reads and writes
		PreferencesPanel m_Panel{ "Project Settings" };
		Picker m_Picker;

		bool m_IsOpen = false;
		bool m_WasOpen = false;
		bool m_HasFocus = false;
		double m_NextLook = 0.0;
		std::string m_Fault;
		std::vector<std::string> m_Shared;
		const Theme* m_Theme = nullptr;  // While it is drawn
	};
}
```

**Create `Editor/src/ProjectSettingsWindow.cpp`:**

```cpp
// Editor/src/ProjectSettingsWindow.cpp

#include "ProjectSettingsWindow.h"
#include "Core/ProjectList.h"
#include "StartScreen.h"
#include "Panels/AssetDrag.h"
#include "Panels/FieldWidgets.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Settings.h>

#include <imgui.h>
#include <misc/cpp/imgui_stdlib.h>  // std::string

#include <algorithm>
#include <utility>

namespace Editor
{
	using VizEngine::Paths;
	using VizEngine::ProjectSettings;
	using VizEngine::ProjectWindow;
	using VizEngine::WindowSettings;

	ProjectSettingsWindow::ProjectSettingsWindow()
		: m_Document(Paths::GetProjectFile(), m_History)
	{
		ProjectSettings& project = m_Document.Settings;
		m_File.AddGroup("General", project)
			.Field("Name", &ProjectSettings::Name).Help("In the list of projects, and in the title of the window if it has no other one")
			.Field("First Scene", &ProjectSettings::StartScene).Help("Where the game starts. The editor opens it too")
			.Field("Icon", &ProjectSettings::Icon).Help("A square picture for the window. On Wayland, the system does not show it")
			.Field("User Folder", &ProjectSettings::UserFolder).Help("For the settings and the log of the player. Empty: the name of the project. After a release, leave it as it is");
		const VizEngine::FieldRange sizes{ static_cast<float>(WindowSettings::MinSize), static_cast<float>(WindowSettings::MaxSize), 1.0f };
		m_File.AddGroup("Window", project.Window)
			.Field("Title", &ProjectWindow::Title).Help("Empty: the name of the project")
			.Field("Width", &ProjectWindow::Width, sizes).Help("Until the player changes the size of the window")
			.Field("Height", &ProjectWindow::Height, sizes)
			.Choice("Start As", &ProjectWindow::Mode, { "Window", "Maximized", "Fullscreen" }).Help("With Alt+Enter, the player goes to fullscreen and back")
			.Field("Can Be Resized", &ProjectWindow::Resizable).Help("By the player, with the mouse")
			.Field("VSync", &ProjectWindow::VSync).Help("Wait for the screen, so that no picture is torn");
		m_Panel.DrawOwn = [this](const VizEngine::ComponentField& field) { return DrawField(field); };
		m_Panel.AddPart("General", "User Folder settings log", [this] { DrawFolder(); });
		Take();
	}

	// The defaults are those of a new project. A name has no default, so it is its own
	void ProjectSettingsWindow::Take()
	{
		const ProjectSettings current = std::exchange(m_Document.Settings, {});
		m_Document.Settings.Name = current.Name;
		m_File.Load();
		m_Document.Settings = current;
	}

```

- **`m_File` never reads or writes a file.** `FieldFile` describes the fields, and `PreferencesPanel` draws what is described. The file itself belongs to `ProjectDocument`.
- **`Take()`**: `FieldFile` takes the values that it finds in `Load()` as defaults. So for a moment, the settings are those of a new project. The name is an exception. A button that sets the name of your project to nothing would help nobody.

**Continue `Editor/src/ProjectSettingsWindow.cpp`:**

```cpp
	void ProjectSettingsWindow::AddCommands(std::vector<Command>& commands)
	{
		commands.push_back({ "File", "Project Settings...", "Ctrl+Shift+Comma", [this] { m_IsOpen = true; } });
	}

	void ProjectSettingsWindow::ShareCommands(std::vector<Command>& commands)
	{
		const auto share = [&](const std::string& name, std::function<std::string()> run, std::function<bool()> isPossible)
		{
			const auto command = std::find_if(commands.begin(), commands.end(), [&](const Command& each) { return each.Menu == "Edit" && each.Name == name; });
			command->Run = [this, run, other = command->Run]
			{
				if (!m_HasFocus) return other();
				m_Fault = run();
				m_Document.Read();
				Take();
				FindShared();
			};
			command->IsPossible = [this, isPossible, other = command->IsPossible] { return m_HasFocus ? isPossible() : other(); };
			command->Label = [this, name, other = command->Label] { return m_HasFocus ? name + " in the Project Settings" : other(); };
		};
		share("Undo", [this] { return m_History.Undo(); }, [this] { return m_History.CanUndo(); });
		share("Redo", [this] { return m_History.Redo(); }, [this] { return m_History.CanRedo(); });
	}

	void ProjectSettingsWindow::SetStartScene(const std::string& path)
	{
		m_Document.Settings.StartScene = path;
		Save();
	}

	void ProjectSettingsWindow::Save()
	{
		const std::string name = Paths::GetProjectName();
		m_Fault = m_Document.Save();
		Take();
		FindShared();
		if (Paths::GetProjectName() != name) OnRenamed();
	}

	void ProjectSettingsWindow::FindShared()
	{
		ProjectList projects{ GetProjectListFile() };
		projects.Load();
		std::vector<std::string> files;
		for (const KnownProject& project : projects.Get()) files.push_back(project.File);
		m_Shared = FindSharedFolders(Paths::ToUtf8(Paths::GetProjectFile().generic_u8string()), m_Document.Settings, files);
	}

	void ProjectSettingsWindow::Draw(const Theme& theme)
	{
		if (ImGui::GetTime() >= m_NextLook)
		{
			m_NextLook = ImGui::GetTime() + 0.5;
			// Not while somebody types, or the text would be gone
			if (!m_Document.IsChanged() && m_Document.Update()) Take();
		}
		if (m_IsOpen && !std::exchange(m_WasOpen, m_IsOpen)) FindShared();
		m_WasOpen = m_IsOpen;

		m_Theme = &theme;
		m_Panel.Draw(m_IsOpen, m_File, theme);
		m_HasFocus = m_Panel.HasFocus();
		if (m_Document.IsChanged() && !ImGui::IsAnyItemActive()) Save();
	}

```

- **`ShareCommands()`** puts itself in front of Undo and Redo. If this window has the focus, Ctrl+Z belongs to it, and otherwise to whoever had it before. The menu says which one it is: "Undo in the Project Settings".
- **Saving waits for `IsAnyItemActive()`.** While you type a name or drag a number, the widget is active. The file gets one new text at the end, and not one for each letter. The history gets one step for the same reason.

**Continue `Editor/src/ProjectSettingsWindow.cpp`:**

```cpp
	bool ProjectSettingsWindow::DrawField(const VizEngine::ComponentField& field)
	{
		if (field.Name == "First Scene") DrawAssetField(m_Document.Settings.StartScene, AssetKind::Scene);
		else if (field.Name == "Icon") DrawAssetField(m_Document.Settings.Icon, AssetKind::Texture);
		else if (field.Name == "User Folder") DrawText(m_Document.Settings.UserFolder);
		else if (field.Name == "Title") DrawText(m_Document.Settings.Window.Title);
		else return false;
		if (!field.Help.empty()) ImGui::SetItemTooltip("%s", field.Help.c_str());
		ImGui::SameLine(0.0f, ImGui::GetStyle().ItemInnerSpacing.x);
		ImGui::TextUnformatted(field.Name.c_str());
		return true;
	}

	// Empty means the name, so it stands there
	void ProjectSettingsWindow::DrawText(std::string& text)
	{
		ImGui::InputTextWithHint("##Text", m_Document.Settings.Name.c_str(), &text);
	}

	void ProjectSettingsWindow::DrawAssetField(std::string& path, AssetKind kind)
	{
		const float width = ImGui::CalcItemWidth();
		std::string preview = path.empty() ? "None" : path.substr(path.rfind('/') + 1);
		std::error_code error;
		if (!path.empty() && !std::filesystem::exists(Paths::Resolve(path), error)) preview += " (missing)";
		preview = FitEnd(preview, width - ImGui::GetFrameHeight() - 2.0f * ImGui::GetStyle().FramePadding.x);
		ImGui::SetNextItemWidth(width);
		const bool isChosen = m_Picker.Draw(kind == AssetKind::Scene ? "##Scene" : "##Icon", preview, [kind]
		{
			std::vector<PickerItem> items = { { "None" } };
			for (const std::string& file : ListProject().Files)
			{
				if (GetAssetKind(file) != kind) continue;
				const size_t name = file.rfind('/') + 1;
				items.push_back({ file.substr(name), file.substr(0, name) });
				items.back().Asset = file;
			}
			return items;
		});
		if (const auto dropped = TakeAssets(kind); !dropped.empty()) path = dropped.front();
		if (isChosen) path = m_Picker.GetChosen().Asset;
	}

	// Below the fields of the page
	void ProjectSettingsWindow::DrawFolder()
	{
		const auto toColor = [](const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); };
		if (!m_Fault.empty()) ImGui::TextColored(toColor(m_Theme->Error), "%s", m_Fault.c_str());

		// The one of the editor is next to it (Chapter 67b)
		ImGui::Spacing();
		const std::filesystem::path editor = Paths::GetUserFile("").parent_path();
		const std::string name = m_Document.Settings.GetUserFolder();
		const std::filesystem::path folder = editor.parent_path() / std::u8string(name.begin(), name.end());
		std::error_code error;
		const bool isThere = std::filesystem::is_directory(folder, error);
		ImGui::PushTextWrapPos(0.0f);
		ImGui::TextDisabled("Files of the player: %s%s", Paths::ToUtf8(folder).c_str(), isThere ? "" : " (not there yet)");
		for (const std::string& other : m_Shared)
			ImGui::TextColored(toColor(m_Theme->Warning), "The project %s has the same folder. Both games then share their settings. Choose another one.", other.c_str());
		ImGui::PopTextWrapPos();
		ImGui::BeginDisabled(!isThere);
		if (ImGui::Button("Show the Folder"))
			ImGui::GetPlatformIO().Platform_OpenInShellFn(ImGui::GetCurrentContext(), Paths::ToUtf8(folder).c_str());
		ImGui::EndDisabled();
	}
}
```

- **"(missing)"** stands behind a scene or an icon that does not exist. The entry stays, because the file may come back with the next update from version control.
- **An empty text field shows the name of the project** in gray. So you see what the game will use.
- **The folder** is next to the one of the editor. We cannot ask `Paths` for it, because in the editor, `GetUserFile()` answers with the folder of the editor.

Now the window meets the rest of the editor. The first scene can also be chosen in the asset browser, with a right click:

**Update `Editor/src/FileCommands.h`:**

```diff
 		std::function<void(const std::vector<std::string>& paths)> ImportAgain;
 		std::function<std::string(const std::string& path)> GetSource;  // Empty: nobody knows it
 		std::function<void(const NewNames& names)> OnRenamed;
+		std::function<void(const std::string& path)> SetStartScene;  // Chapter 73

 		FileCommands(SceneFiles& scenes, AssetPanel& assets, const Visibility& visibility);

```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 			if (ImGui::IsItemHovered(ImGuiHoveredFlags_ForTooltip | ImGuiHoveredFlags_AllowWhenDisabled))
 				ImGui::SetTooltip("%s", !isKnown ? "This file was not imported on this computer" : paths.size() == 1 ? source.c_str() : "All of them that were imported");
 			ImGui::Separator();
+			// Chapter 73
+			if (paths.size() == 1 && GetAssetKind(paths.front()) == AssetKind::Scene)
+			{
+				const bool isFirst = Paths::GetStartScene() == paths.front();
+				if (ImGui::MenuItem("First Scene of the Project", nullptr, isFirst, m_CanChange && !isFirst)) SetStartScene(paths.front());
+			}
 			if (ImGui::MenuItem("Who Uses This?", nullptr, false, paths.size() == 1)) m_Shown = paths.front();
 		}
 		if (ImGui::MenuItem("Show in the File Manager"))
```

**Update `Editor/src/SceneFiles.h`:**

```diff
 		/** What is different at the parts of prefab copies, as of the last action (Chapter 69c). */
 		const PartChangeMap& GetPartChanges() const { return m_Document.GetPartChanges(); }
 		const std::vector<std::string>& GetChangedMaterials() const { return m_Document.GetChangedMaterials(); }  // Chapter 70c
+
+		void OnProjectRenamed() { m_Recovery.MoveTo(Recovery::GetProjectFile()); }  // Chapter 73

 		// Chapter 70e
 		History& GetHistory() { return m_History; }
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Panels/PreferencesPanel.h"
 #include "Panels/StatisticsPanel.h"
 #include "Panels/ViewportPanel.h"
+#include "ProjectSettingsWindow.h"
 #include "SceneFiles.h"

 #include <VizEngine/Application.h>
...

 		// Each part has its options, the file only points to them (Chapter 67c)
 		VizEngine::FieldFile m_File{ VizEngine::Paths::GetUserFile(".preferences.json") };
-		PreferencesPanel m_Preferences;
+		PreferencesPanel m_Preferences{ "Preferences" };
 		RenderingOptions m_Rendering;
 		IdleTimer m_Idle;
 		bool m_HasFocus = true;  // The window gets the keys
...
 		ImportWindow m_Import{ m_SceneFiles, m_Assets, m_Viewport };  // Chapter 72e

 		CodeCommands m_Code{ m_SceneFiles, m_Console };  // Chapter 72j
+		ProjectSettingsWindow m_Project;  // Chapter 73

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		{
 			return Previews::CanShow(GetAssetKind(id)) ? m_Assets.Pictures.Get(id, ImGui::GetTime()) : nullptr;
 		});
+		// Chapter 73
+		m_Project.SetPictures([this](const std::string& id) -> const VizEngine::Texture*
+		{
+			return Previews::CanShow(GetAssetKind(id)) ? m_Assets.Pictures.Get(id, ImGui::GetTime()) : nullptr;
+		});
+		m_Project.OnRenamed = [this] { m_SceneFiles.OnProjectRenamed(); };
+		m_FileCommands.SetStartScene = [this](const std::string& path) { m_Project.SetStartScene(path); };
 		// Chapter 72h
 		m_Assets.CheckPrefabs = [this](const std::vector<entt::entity>& entities) { return m_Entities.CheckPrefabs(entities); };
 		m_Assets.MakePrefabs = [this](const std::vector<entt::entity>& entities, const std::string& folder) { m_Entities.MakePrefabs(entities, folder); };
...
 		for (Command& command : m_Commands)
 			command.IsPossible = [this, isPossible = command.IsPossible] { return !m_Play.IsActive() && (!isPossible || isPossible()); };
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
+		m_Project.AddCommands(m_Commands);  // Chapter 73
 		m_Commands.push_back({ "File", "Projects...", "Ctrl+Shift+Q", [this] { Quit(StartScreen::Argument); } });  // Chapter 72i
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [this] { Quit({}); } });
 		m_Entities.AddCommands(m_Commands);
 		m_FileCommands.ShareCommands(m_Commands);  // Chapter 72d
+		m_Project.ShareCommands(m_Commands);  // Chapter 73
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
 		AddTools();  // Chapter 71d
 		AddPlayCommands();  // Chapter 71f
...
 		m_Rendering.Read(Engine::Get().GetSettings());
 		m_Preferences.Draw(m_ShowPreferences, m_File, m_Appearance.GetTheme());
 		ApplyRendering();
+		m_Project.Draw(m_Appearance.GetTheme());  // Chapter 73

 		// When a slider or a menu is let go, not in each frame in which it moves
 		const bool isWidgetActive = ImGui::IsAnyItemActive();
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/ImportWindow.h
     src/Layouts.cpp
     src/Layouts.h
+    src/ProjectSettingsWindow.cpp
+    src/ProjectSettingsWindow.h
     src/SceneFiles.cpp
     src/SceneFiles.h
     src/StartScreen.cpp
```

---

## Step 7: The Size in the Game View

The game view (**Chapter 71g**) has a list of screens. One is missing: the window that the players really get.

**Update `Editor/src/Core/GameScreen.h`:**

```diff
 		float GetRatio() const { return Width > 0 ? static_cast<float>(Width) / Height : 16.0f / 9.0f; }
 	};

+	/** The last one has no size here. It is the window that the project settings ask for (Chapter 73). */
+	inline constexpr const char* ProjectScreen = "Window of the Project";
 	const std::vector<GameScreen>& GetGameScreens();

 	/** Where the picture is in its panel, and how many pixels it has. */
```

**Update `Editor/src/Core/GameScreen.cpp`:**

```diff
 			{ "1280 x 720", 1280, 720, true },
 			{ "1920 x 1080", 1920, 1080, true },
 			{ "2560 x 1440", 2560, 1440, true },
-			{ "3840 x 2160", 3840, 2160, true } };
+			{ "3840 x 2160", 3840, 2160, true },
+			{ ProjectScreen } };
 		return s_Screens;
 	}

```

**Update `Editor/src/Panels/GamePanel.h`:**

```diff
 		/** For UIManager. */
 		VizEngine::GameArea GetArea() const;

-		const GameScreen& GetScreen() const;
+		GameScreen GetScreen() const;
 		void DescribeOptions(VizEngine::FieldFile& file);

 	private:
```

**Update `Editor/src/Panels/GamePanel.cpp`:**

```diff

 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Input.h>
+#include <VizEngine/Core/Paths.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/OpenGL/Texture.h>

...
 			m_View->ActiveCamera = scene.GetCamera(camera, static_cast<float>(m_View->Width) / m_View->Height);
 	}

-	const GameScreen& GamePanel::GetScreen() const
+	GameScreen GamePanel::GetScreen() const
 	{
 		const std::vector<GameScreen>& screens = GetGameScreens();
-		return screens[std::clamp(Options.Screen, 0, static_cast<int>(screens.size()) - 1)];
+		const GameScreen& screen = screens[std::clamp(Options.Screen, 0, static_cast<int>(screens.size()) - 1)];
+		if (screen.Name != ProjectScreen) return screen;
+		const VizEngine::ProjectWindow& window = VizEngine::Paths::GetProject().Window;  // Chapter 73
+		return { screen.Name, window.Width, window.Height, true };
 	}

 	VizEngine::GameArea GamePanel::GetArea() const
```

The entry in the list has no size. `GetScreen()` fills it in at each call, so the picture changes while you change the settings. That is also why the function does not return a reference any more.

---

## Step 8: Tests

**Create `Tests/src/ProjectSettingsTests.cpp`:**

```cpp
// Tests/src/ProjectSettingsTests.cpp
// Chapter 73: Project Settings — the project file, the way back, and the folder of the player.

#include <doctest.h>

#include <Core/AssetUsers.h>
#include <Core/FileChanges.h>
#include <Core/ProjectDocument.h>
#include <Core/Recovery.h>
#include <Core/TextHistory.h>

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/ProjectSettings.h>
#include <VizEngine/Engine.h>

#include <chrono>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

struct ProjectSettingsFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheProjectSettingsTests";
	fs::path File = Folder / "Pond.vizproject";

	ProjectSettingsFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "resources/shaders");
		Write("assets/a.scene", "{}");
		Write("assets/duck.png", "");
		Write("Pond.vizproject", R"({ "name": "Pond", "assets": "assets", "startScene": "assets/a.scene", "note": "from me" })");
		REQUIRE(Paths::OpenProject(File, Folder / "resources") == "");
	}
	~ProjectSettingsFixture()
	{
		Paths::Init();  // The one of the tests
		fs::remove_all(Folder);
	}

	void Write(const std::string& path, const std::string& text) const
	{
		fs::create_directories((Folder / path).parent_path());
		std::ofstream(Folder / path, std::ios::binary) << text;
	}
	std::string Read(const std::string& path = "Pond.vizproject") const
	{
		std::ifstream stream(Folder / path, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	// As if another program had written it a moment later
	void WriteLater(const std::string& path, const std::string& text) const
	{
		const auto time = fs::last_write_time(Folder / path);
		Write(path, text);
		fs::last_write_time(Folder / path, time + std::chrono::seconds(2));
	}
};

TEST_CASE("Project settings survive the way through the file")
{
	ProjectSettings project{ "Pond", "art", "assets/a.scene", "assets/duck.png", "Old Pond", { "The Pond", 1600, 900, ProjectWindow::Fullscreen, false, false } };
	ProjectSettings read;
	CHECK(ReadProject(WriteProject("", project), read) == "");
	CHECK(read == project);
}

TEST_CASE("A project file has only what is not usual, and what others have written")
{
	ProjectSettings project;
	project.Name = "Pond";
	project.Assets = "assets";
	CHECK(WriteProject("", project) == "{\n  \"name\": \"Pond\",\n  \"assets\": \"assets\"\n}\n");

	project.Window.Width = 1000;
	const std::string text = WriteProject(R"({ "note": [1, 2], "name": "Lake", "assets": "assets", "window": { "height": 500, "glass": true } })", project);
	CHECK(text.find("\"note\"") < text.find("\"name\""));  // In the old order
	CHECK(text.find("\"glass\": true") != std::string::npos);
	CHECK(text.find("height") == std::string::npos);
	CHECK(text.find("\"width\": 1000") != std::string::npos);
}

TEST_CASE("Entries that make no sense have their usual values")
{
	ProjectSettings project;
	CHECK(ReadProject(R"({ "name": "Pond", "icon": 5, "userFolder": "../other", "window": { "width": "wide", "height": 1, "mode": "round", "resizable": 0 } })", project) == "");
	CHECK(project.Icon.empty());
	CHECK(project.GetUserFolder() == "Pond");
	CHECK(project.Window.Width == 1280);
	CHECK(project.Window.Height == WindowSettings::MinSize);
	CHECK(project.Window.Mode == ProjectWindow::Windowed);
	CHECK(project.Window.Resizable);

	CHECK(ReadProject("[]", project) != "");
	CHECK(ReadProject(R"({ "name": "a/b" })", project) != "");
	CHECK(ReadProject(R"({ "name": "Pond", "window": 3 })", project) == "");
}

TEST_CASE("The engine starts as the project wants it")
{
	ProjectSettings project;
	project.Name = "Pond";
	CHECK(MakeConfig(project).Title == "Pond");
	CHECK(MakeConfig(project).Width == 1280);

	project.Window = { "The Pond", 1600, 900, ProjectWindow::Maximized, false, false };
	const EngineConfig config = MakeConfig(project);
	CHECK(config.Title == "The Pond");
	CHECK(config.Height == 900);
	CHECK(config.Maximized);
	CHECK_FALSE(config.Fullscreen);
	CHECK_FALSE(config.Resizable);
	CHECK_FALSE(config.VSync);
}

TEST_CASE("A change is in the file at once, and undo takes it back")
{
	ProjectSettingsFixture test;
	TextHistory history;
	ProjectDocument document(test.File, history);
	const std::string before = test.Read();
	CHECK(document.Save() == "");  // Nothing to do
	CHECK_FALSE(history.CanUndo());

	document.Settings.Window.Title = "Ducks";
	CHECK(document.Save() == "");
	CHECK(test.Read().find("Ducks") != std::string::npos);
	CHECK(test.Read().find("from me") != std::string::npos);
	CHECK(Paths::GetProject().GetTitle() == "Ducks");

	document.Settings.StartScene.clear();
	CHECK(document.Save() == "");
	CHECK(Paths::GetStartScene() == "");

	CHECK(history.Undo() == "");
	document.Read();
	CHECK(Paths::GetStartScene() == "assets/a.scene");
	CHECK(history.Undo() == "");
	document.Read();
	CHECK(test.Read() == before);
	CHECK_FALSE(history.CanUndo());
	CHECK(history.Redo() == "");
	document.Read();
	CHECK(document.Settings.Window.Title == "Ducks");

	document.Settings.Window.Title = "Geese";
	CHECK(document.Save() == "");
	CHECK_FALSE(history.CanRedo());
	CHECK_FALSE(document.Update());  // It was us
}

TEST_CASE("A new name keeps the folder of the player")
{
	ProjectSettingsFixture test;
	TextHistory history;
	ProjectDocument document(test.File, history);
	document.Settings.Name = "Lake";
	CHECK(document.Save() == "");
	CHECK(Paths::GetProjectName() == "Lake");
	CHECK(Paths::GetProject().GetUserFolder() == "Pond");
	document.Settings.Name = "Sea";
	CHECK(document.Save() == "");
	CHECK(Paths::GetProject().GetUserFolder() == "Pond");

	document.Settings.Name = "Pond";
	CHECK(document.Save() == "");
	CHECK(document.Settings.UserFolder == "");  // Not needed any more

	for (const char* name : { "", "a/b", ".hidden", "CON" })
	{
		CAPTURE(name);
		document.Settings.Name = name;
		CHECK(document.Save() != "");
		CHECK(document.Settings.Name == "Pond");
	}
}

TEST_CASE("A change from outside ends the history")
{
	ProjectSettingsFixture test;
	TextHistory history;
	ProjectDocument document(test.File, history);
	document.Settings.Window.Width = 1000;
	CHECK(document.Save() == "");

	test.WriteLater("Pond.vizproject", R"({ "name": "Lake", "assets": "assets" })");
	document.Update();
	CHECK(document.Update());  // The time has to be the same twice
	CHECK(document.Settings.Name == "Lake");
	CHECK(Paths::GetProjectName() == "Lake");
	CHECK_FALSE(history.CanUndo());

	// Somebody is not done with it
	test.WriteLater("Pond.vizproject", R"({ "name": "La)");
	document.Update();
	CHECK_FALSE(document.Update());
	CHECK(document.Settings.Name == "Lake");
}

TEST_CASE("First scene and icon follow their files")
{
	ProjectSettingsFixture test;
	TextHistory history;
	ProjectDocument document(test.File, history);
	document.Settings.Icon = "assets/duck.png";
	CHECK(document.Save() == "");

	UserSearch search;
	const ProjectUses uses = search.Look(ListProject(), {});
	CHECK(uses.GetUsers("assets/duck.png").contains("Pond.vizproject"));
	CHECK(FindUnused(ListProject(), uses).empty());

	std::string fault;
	CHECK(CarryOut(PlanChange({ { "assets/duck.png", "assets/goose.png" }, { "assets/a.scene", "assets/b.scene" } }, true), fault));
	CHECK(Paths::GetProject().Icon == "assets/goose.png");
	CHECK(Paths::GetStartScene() == "assets/b.scene");
	document.Read();
	CHECK(document.Settings == Paths::GetProject());
	CHECK(document.Settings.Icon == "assets/goose.png");
}

TEST_CASE("Two projects with one folder")
{
	ProjectSettingsFixture test;
	test.Write("copy/Pond.vizproject", R"({ "name": "pond", "assets": "assets" })");
	test.Write("old/Lake.vizproject", R"({ "name": "Lake", "assets": "assets", "userFolder": "Pond" })");
	test.Write("own/Pond.vizproject", R"({ "name": "Pond", "assets": "assets", "userFolder": "Pond 2" })");
	std::vector<std::string> files;
	for (const char* file : { "Pond.vizproject", "copy/Pond.vizproject", "old/Lake.vizproject", "own/Pond.vizproject", "gone/Pond.vizproject" })
		files.push_back(Paths::ToUtf8((test.Folder / file).generic_u8string()));

	const std::vector<std::string> shared = FindSharedFolders(files[0], Paths::GetProject(), files);
	REQUIRE(shared.size() == 2);
	CHECK(shared[0].starts_with("pond ("));
	CHECK(shared[1].starts_with("Lake ("));
}
```

**Update `Tests/src/SettingsTests.cpp`:**

```diff
 	CHECK(test.Load(R"({ "graphics": { "level": "Custom", "ssaoSamples": 50 } })").Graphics.SSAOSamples == 50);
 	CHECK(test.Load(R"({ "graphics": { "ssaoSamples": 50 } })").Graphics.SSAOSamples == 16);
 }
+
+// ----- Chapter 73 -----
+
+TEST_CASE("Only what the user has changed is in the file")
+{
+	SettingsFile test;
+	Settings defaults;
+	defaults.Window = { 1280, 720 };
+	defaults.Graphics.SetLevel(QualityLevel::High);
+	const auto read = [&]
+	{
+		std::ifstream stream(test.File);
+		return std::string(std::istreambuf_iterator<char>(stream), {});
+	};
+
+	SaveSettings(test.File, defaults, defaults);
+	CHECK(read() == "{}\n");
+
+	Settings settings = defaults;
+	settings.Window.Width = 1000;
+	settings.Window.Fullscreen = true;
+	SaveSettings(test.File, settings, defaults);
+	CHECK(read().find("height") == std::string::npos);
+	CHECK(read().find("graphics") == std::string::npos);
+
+	// The next version of the game has another window and other graphics
+	Settings later;
+	later.Window = { 1920, 1080 };
+	later.Graphics.SetLevel(QualityLevel::Low);
+	LoadSettings(test.File, later);
+	CHECK(later.Window.Width == 1000);
+	CHECK(later.Window.Height == 1080);
+	CHECK(later.Window.Fullscreen);
+	CHECK(later.Graphics.Level == QualityLevel::Low);
+}
+
+TEST_CASE("Values of the level Custom stay together")
+{
+	SettingsFile test;
+	Settings settings;
+	settings.Graphics.Level = QualityLevel::Custom;
+	settings.Graphics.SSAOSamples = 30;
+	SaveSettings(test.File, settings, settings);
+
+	Settings later;
+	later.Graphics.SetLevel(QualityLevel::High);
+	LoadSettings(test.File, later);
+	CHECK(later.Graphics.Level == QualityLevel::Custom);
+	CHECK(later.Graphics.SSAOSamples == 30);
+	CHECK(later.Graphics.SSRSteps == 64);
+}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/TextureSetTests.cpp
     src/ProjectTests.cpp
     src/BuildTests.cpp
+    src/ProjectSettingsTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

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

### Check it

1. **Open your project "First Game"** in the editor. Wait until it is built, because the engine has changed.
2. **Open File > Project Settings...** or press Ctrl+Shift+Comma. Choose an icon, if your project has a picture.
3. **Go to the page Window.** Type a title, and change the size to 1000 x 600:

   ![The page Window: the title The Pond, width 1000, height 600, Start As Window, and two checked boxes. The three changed values have a small button that brings back the default](../images/73-window.png)

4. **Open the project file** in a text editor. It has an entry `window` with three values, and not with six.
5. **Press Ctrl+Z three times** in the window. The entry is gone. Ctrl+Y brings the values back.
6. **Start the player** with the paths file of your build:

   ```bash
   build/bin/Player "<your project>/build/editor/<Name>.paths.json"
   ```

   ![The game in a window of its own, with the ball and five gems, 1000 pixels wide and 600 high](../images/73-player.png)

   Press Alt+Enter. The game fills the screen. Press it again, and the window is back in its old size.
7. **Close the player, and look at its settings file.** The path is on the page General, and the button below opens the folder. The file `Player.settings.json` contains `{}`. Drag the window to another size, close it, and look again: now it has a width and a height.
8. **Change the name of the project.** "User Folder" gets the old name, and the path below stays the same.
9. **Make a second project** with the name that is now in "User Folder". Both windows warn you:

   ![A yellow text on the page General says that another project has the same folder, and that both games then share their settings](../images/73-folder.png)

---

## Limits of the Method

- **Old settings files have all values.** A file from before this chapter still says `"width": 1280`, and we cannot know if somebody wanted that. Delete the file, or let it be.
- **No graphics.** The quality level that a game starts with is still chosen in `CreateApplication()`, and not in the project.
- **The program file has no icon.** In the file manager, all games look like the player. Only their windows differ.
- **No icon on Wayland**, and fullscreen there always uses the same screen.
- **The folder of the assets cannot be changed here.** All paths in scenes begin with it, so it would be a move of files and not a setting.
- **The editor reads the project file twice per second.** If two people change it at the same moment, the last one wins.
- **Tried on Linux**, with Wayland and with X11. The Windows program passes its tests in Wine, but we have not seen fullscreen on a real Windows computer.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A new size in the project has no effect | The settings file of the player has a size | Delete the file, or use `ResetSettings()` |
| After fullscreen, the window is as large as the screen | `RememberWindowSize()` has taken the size of the screen | Change the setting before the window |
| Alt+Enter also starts the game in a menu | The game hears the same Enter | `Input::TakeKey()` |
| The window flickers while Alt+Enter is held | The key repeats | Test `IsRepeat()` |
| No game can be built with the installed engine | `ProjectSettings.h` is not in the list of installed headers | Step 1, `CMakeLists.txt` |
| All entries of the project file change their place | `json` sorts them | `ordered_json` |
| The file is written for each letter | Nobody waits for the end of the typing | `IsAnyItemActive()` |
| Players lose their settings after an update | The project has a new name | `userFolder` |

---

## Milestone

**Chapter 73 Complete — Project Settings**

At this point, your engine has:

**A project file that decides about the window**: title, size, fullscreen, fixed size, VSync and icon.

**A settings file with only what the player has changed**, so that a new version can have new defaults.

**A window in the editor** with undo, that saves each change at once.

**Alt+Enter** in every game.

---

## Exercises

1. **The quality of the project.** Add an entry `"quality"` with the names of the levels from **Chapter 55b**, and a choice for it on the page Window. `MakeConfig()` gives it to `EngineConfig::Graphics`. *Check:* set it to "low", delete the settings file of the player, and start the game. Its settings file stays `{}`, and the shadows are coarser.
2. **A smallest size.** A window with 100 x 80 pixels helps nobody. Give the project a smallest width and height, and use `glfwSetWindowSizeLimits()`. *Check:* you cannot drag the window below that size, and Alt+Enter still works. Add a test that the values survive the way through the file.
3. **Undo that says what.** The menu says "Undo in the Project Settings" for every step. Let `Add()` take a name such as "Title", and show it. *Check:* change the title and then the width. The menu names the width first, and after one undo the title.

---

## What's Next

The keys of a game are still in a file that you edit by hand. You have to know that a key is called "LeftShift" and not "ShiftLeft", and you notice a mistake only when nothing happens.

**Chapter 73b: Editing Actions** gives them a page in this window.

> **Next:** [Chapter 73b: Editing Actions](73b_EditingActions.md)

> **Previous:** [Chapter 72j: Building the Code](72j_BuildingTheCode.md)

> **Index:** [Table of Contents](INDEX.md)
