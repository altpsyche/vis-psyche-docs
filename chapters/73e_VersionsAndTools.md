\newpage

# Chapter 73e: Versions and Tools

A project knows for which version of the engine it was made, and the editor can bring it to a newer one. The list of projects says if CMake or a compiler is missing. And an exported game brings along what it needs on Windows.

---

## Introduction

So far, everybody who used this engine had built it. That is about to change, and then three things go wrong that you have never seen on your own computer:

- **Another version.** Somebody has made a game with version 0.1 and downloads version 0.2. The project does not say what it was made for. And `CMakeLists.txt` of each project asks for version `1.0`, so CMake would refuse *every* other one.
- **No compiler.** Somebody makes a project from a template, waits, and gets a page of messages from CMake in the console. The reason is in there: no compiler is installed.
- **No runtime.** Somebody exports a game on Windows and sends it to a friend. The friend starts it, and nothing happens. A file from Microsoft is missing there, which every programmer has.

**This chapter's solution**: the project file gets the version, the editor asks before it opens a project of another one, and it tries out CMake and the compiler at the start. The export copies the files from Microsoft.

The idea to keep from this chapter:

> **Say what is wrong before somebody loses time with it, and say what to do about it.**

Unity, Unreal and Godot all write a version into the project, and ask before they open an older one.

---

## What We're Building

![The list of projects. Above it stands a box: There is no compiler for C++, with a command that installs it, and the buttons Copy the Command, Check Again and Copy the Details](../images/73e-tools.png)

| Class / File | Description |
|---|---|
| **ProjectSettings** update | An entry `"engine"` in the project file. |
| **ProjectVersion** | Compares versions, and updates a project. |
| **StartScreen** update | Asks before it opens a project of another version. Shows which tools are missing. |
| **ToolCheck** | Lets CMake prepare a tiny project, and understands the answer. |
| **FindCMake()** | Also finds the CMake inside of Visual Studio. |
| **GameExport** update | On Windows, the runtime of Visual C++ comes along. |
| **AboutWindow**, **SystemReport** | Version, computer, licenses, and a text for reports of problems. |

---

## Background

### What a version says

Our version is `0.1.0`, three numbers with a meaning:

| Number | Changes when |
|---|---|
| First | The engine is finished in some sense. `0` says: anything can still change |
| Second | Something is new, and projects may have to change |
| Third | Only mistakes were repaired |

A project does not care about the third number. So it says `0.1`, and an engine 0.1.5 opens it without a question.

**Versions are not decimal numbers.** Version 0.10 comes after 0.9. If we compared them as texts or as `float`, it would come before.

### Older and newer are different problems

| The project is | What we know | What the editor offers |
|---|---|---|
| older | We have made both versions, so we know what has changed | Update and Open |
| newer | Nothing. The newer version may write values that we have never heard of | Open Anyway, with a warning |

### Files from Microsoft

A program that was made with Visual C++ needs some DLLs, for example `msvcp140.dll` with the parts of the standard library that are not in headers. Windows does not have them from the start. There are two ways to bring them to the player: an installer from Microsoft, or a copy of the files next to the game. For a game in a zip file, the copy is simpler.

Two rules from Microsoft matter for us:

- **They must be at least as new as the newest compiler** of all parts. The engine and the game may come from different ones. The compiler of the game is never older than the one of the engine (**Chapter 68**), so the right files are those of the Visual Studio that has built the *game*. We cannot put our own next to the editor and copy those.
- **The ones for Debug must not be passed on.**

---

## Step 1: The Version

**Update `CMakeLists.txt`:**

```diff
 cmake_minimum_required(VERSION 3.21)
-project(VizPsyche VERSION 1.0.0 LANGUAGES C CXX)
+project(VizPsyche VERSION 0.1.0 LANGUAGES C CXX)

 # C++ Standard
 set(CMAKE_CXX_STANDARD 20)
```

The number was `1.0.0` since **Chapter 3**. An engine without physics and sound is not a finished one.

Now the templates. `find_package(VizPsyche 1.0 REQUIRED)` has asked for a version in each project, and the answer would now be no. We could write `0.1`. Then the version would be in two places, and with 0.2 every project would stop at CMake with a message that says nothing about an update. So the project file will be the only place:

**Update `VizEngine/src/resources/editor/templates/Empty/CMakeLists.txt`:**

```diff
 project(@CODE@ LANGUAGES CXX)

 # Say once where the engine is: cmake -S . -B build -DCMAKE_PREFIX_PATH=<folder of the engine>
-find_package(VizPsyche 1.0 REQUIRED)
+find_package(VizPsyche REQUIRED)

 # Add your other .cpp files at the end
 vizpsyche_add_game(@CODE@ @CODE@.vizproject src/@CODE@.cpp)
```

**Update `VizEngine/src/resources/editor/templates/First Game/CMakeLists.txt`:**

```diff
 project(@CODE@ LANGUAGES CXX)

 # Say once where the engine is: cmake -S . -B build -DCMAKE_PREFIX_PATH=<folder of the engine>
-find_package(VizPsyche 1.0 REQUIRED)
+find_package(VizPsyche REQUIRED)

 # Add your other .cpp files at the end
 vizpsyche_add_game(@CODE@ @CODE@.vizproject src/@CODE@.cpp)
```

The same in the test for the installed engine:

**Update `Tests/installed/CMakeLists.txt`:**

```diff
 cmake_minimum_required(VERSION 3.21)
 project(InstalledGame LANGUAGES CXX)

-find_package(VizPsyche 1.0 REQUIRED)
+find_package(VizPsyche REQUIRED)
 vizpsyche_add_game(InstalledGame InstalledGame.vizproject src/InstalledGame.cpp)

 # Does what the player does, without a window
```

And in your own game from **Chapter 66f**. Without this change, it cannot be built any more:

**Update `../DuckDuckRun/CMakeLists.txt`:**

```diff
-find_package(VizPsyche 1.0 REQUIRED)
+find_package(VizPsyche REQUIRED)
```

For all other projects, the editor will do this at the end of the chapter.

---

## Step 2: The Entry in the Project

**Update `VizEngine/src/VizEngine/Core/ProjectSettings.h`:**

```diff
 		std::string Icon;        // Such as "assets/icon.png". Can be empty
 		std::string UserFolder;  // For the settings and the log of the player. Empty: the name of the project
 		ProjectWindow Window;
+		std::string Engine;  // The version that it was made for, such as "0.1". Empty: older than this entry (Chapter 73e)

 		const std::string& GetTitle() const { return Window.Title.empty() ? Name : Window.Title; }
 		const std::string& GetUserFolder() const { return UserFolder.empty() ? Name : UserFolder; }
```

**Update `VizEngine/src/VizEngine/Core/ProjectSettings.cpp`:**

```diff
 		if (!root.is_object()) return "It is not a valid JSON object";

 		Read(root, "name", project.Name);
+		Read(root, "engine", project.Engine);  // Chapter 73e
 		Read(root, "assets", project.Assets);
 		Read(root, "startScene", project.StartScene);
 		Read(root, "icon", project.Icon);
...
 		const ProjectSettings usual;

 		root["name"] = project.Name;
+		Write(root, "engine", project.Engine, usual.Engine);  // Chapter 73e
 		root["assets"] = project.Assets;
 		Write(root, "startScene", project.StartScene, usual.StartScene);
 		Write(root, "icon", project.Icon, usual.Icon);
```

`Engine` comes last in the struct, although it is near the top of the file. Our tests fill the struct in the order of its members, and a new one in the middle would move all others. One of them fills all members, so it gets the new one:

**Update `Tests/src/ProjectSettingsTests.cpp`:**

```diff

 TEST_CASE("Project settings survive the way through the file")
 {
-	ProjectSettings project{ "Pond", "art", "assets/a.scene", "assets/duck.png", "Old Pond", { "The Pond", 1600, 900, ProjectWindow::Fullscreen, false, false } };
+	ProjectSettings project{ "Pond", "art", "assets/a.scene", "assets/duck.png", "Old Pond", { "The Pond", 1600, 900, ProjectWindow::Fullscreen, false, false }, "0.1" };
 	ProjectSettings read;
 	CHECK(ReadProject(WriteProject("", project), read) == "");
 	CHECK(read == project);
```

An empty entry is not written. A project from before this chapter stays as it is until somebody updates it.

**Create `Editor/src/Core/ProjectVersion.h`:**

```cpp
// Editor/src/Core/ProjectVersion.h
// Chapter 73e: Versions and Tools — for which engine a project was made, and the way to ours.

#pragma once

#include <filesystem>
#include <string>

namespace Editor
{
	enum class VersionFit { Same, Older, Newer };

	/** The version of this engine as projects name it: "0.1" for 0.1.0, because the last number changes nothing for them. */
	std::string GetEngineVersion();

	/**
	 * @param project The entry of a project file. Empty: older than all others
	 * @param engine Such as "0.1"
	 */
	VersionFit CompareVersions(const std::string& project, const std::string& engine);

	/** The entry in a project file. Empty if it has none. */
	std::string ReadProjectVersion(const std::filesystem::path& projectFile);

	/**
	 * Writes our version into the project file. Before Chapter 73e, CMakeLists.txt had a version too, and ours would not fit:
	 * it goes, and the old CMakeLists.txt is in the trash.
	 * @return What went wrong, or an empty text
	 */
	std::string UpdateProject(const std::filesystem::path& projectFile);
}
```

**Create `Editor/src/Core/ProjectVersion.cpp`:**

```cpp
// Editor/src/Core/ProjectVersion.cpp

#include "ProjectVersion.h"
#include "FileChanges.h"
#include "Trash.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/ProjectSettings.h>

#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <regex>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return stream ? std::string(std::istreambuf_iterator<char>(stream), {}) : "";
	}

	std::string GetEngineVersion()
	{
		const std::string version = VP_ENGINE_VERSION;
		return version.substr(0, version.rfind('.'));
	}

	// "0.10" is newer than "0.9", so they are compared as numbers
	static std::pair<int, int> ToNumbers(const std::string& version)
	{
		const size_t point = version.find('.');
		return { std::atoi(version.c_str()), point == std::string::npos ? 0 : std::atoi(version.c_str() + point + 1) };
	}

	VersionFit CompareVersions(const std::string& project, const std::string& engine)
	{
		const std::pair<int, int> theirs = ToNumbers(project), ours = ToNumbers(engine);
		return theirs == ours ? VersionFit::Same : theirs < ours ? VersionFit::Older : VersionFit::Newer;
	}

	std::string ReadProjectVersion(const fs::path& projectFile)
	{
		VizEngine::ProjectSettings project;
		VizEngine::ReadProject(ReadText(projectFile), project);
		return project.Engine;
	}

	std::string UpdateProject(const fs::path& projectFile)
	{
		const std::string before = ReadText(projectFile);
		VizEngine::ProjectSettings project;
		if (const std::string fault = VizEngine::ReadProject(before, project); !fault.empty()) return fault;

		// First this file. If it fails, the project still has its old version, and the question comes again
		const fs::path code = projectFile.parent_path() / "CMakeLists.txt";
		const std::string commands = ReadText(code);
		const std::string updated = std::regex_replace(commands, std::regex(R"((find_package\s*\(\s*VizPsyche)\s+[0-9.]+)"), "$1");
		if (updated != commands)
		{
			const fs::path next = fs::path(code) += ".new";
			std::error_code error;
			if (!WriteText(next, updated)) return Paths::ToUtf8(next) + " cannot be written";
			if (!MoveToTrash(code))
			{
				fs::remove(next, error);
				return Paths::ToUtf8(code) + " cannot be moved to the trash, so nothing was changed";
			}
			fs::rename(next, code, error);
			if (error) return Paths::ToUtf8(next) + " cannot get the name CMakeLists.txt. The old one is in the trash";
		}

		project.Engine = GetEngineVersion();
		return WriteText(projectFile, VizEngine::WriteProject(before, project)) ? "" : Paths::ToUtf8(projectFile) + " cannot be written";
	}
}
```

- **`UpdateProject()` changes a file that belongs to the user**, their `CMakeLists.txt`. So it is careful: the regular expression removes only the number behind `find_package(VizPsyche`, a file without one is not touched, and the old file goes into the trash (**Chapter 72d**), not away.
- **The order matters.** `CMakeLists.txt` comes first and the entry last. If something fails in between, the project still counts as older, and the editor asks again next time.
- **A missing entry is older than everything.** `atoi()` gives 0 for an empty text, so `""` becomes 0.0 without a special case.

`WriteProject()` starts from the old text (**Chapter 73**), so entries that we do not know survive.

New projects get the entry from the same function:

**Update `Editor/src/Core/ProjectTemplates.cpp`:**

```diff
 #include "ProjectTemplates.h"
 #include "FileChanges.h"
+#include "ProjectList.h"
+#include "ProjectVersion.h"

 #include <VizEngine/Core/Paths.h>

...
 			}
 		}
 		catch (const fs::filesystem_error& failure) { fault = failure.what(); }
+		// Also a template of the user, who may have made it with an older engine (Chapter 73e)
+		if (const std::string file = FindProjectFile(folder); fault.empty() && !file.empty()) fault = UpdateProject(Paths::Resolve(file));
 		if (fault.empty()) return "";

 		// Everything in there is from us. The folder was empty, see CheckNewProject()
```

We do not write it into the templates, because then each new version would have to change them. This way, a template that the user has made with an older engine is updated too.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/ProjectList.h
     src/Core/ProjectTemplates.cpp
     src/Core/ProjectTemplates.h
+    src/Core/ProjectVersion.cpp
+    src/Core/ProjectVersion.h
     src/Core/Recovery.cpp
     src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
```

The Sandbox is a project too:

**Update `Sandbox/Sandbox.vizproject`:**

```diff
 {
   "name": "Sandbox",
+  "engine": "0.1",
   "assets": "assets",
   "startScene": "assets/scenes/sandbox.scene",
   "window": {
```

### Without the editor

Who builds a game in a terminal never sees a question. There, CMake gives a warning:

**Update `VizEngine/cmake/VizPsycheGame.cmake`:**

```diff
 function(vizpsyche_add_project target project_file)
     vizpsyche_write_paths("$<TARGET_FILE_DIR:${target}>/$<TARGET_FILE_BASE_NAME:${target}>.paths.json"
         "${project_file}" "")
+endfunction()
+
+# Warns if the project was made for another version of the engine (Chapter 73e).
+# The editor asks, but nobody asks in a terminal
+function(vizpsyche_check_version project_file)
+    file(READ "${project_file}" text)
+    string(JSON made_for ERROR_VARIABLE missing GET "${text}" engine)
+    get_property(version GLOBAL PROPERTY VIZPSYCHE_VERSION)
+    string(REGEX MATCH "^[0-9]+\\.[0-9]+" version "${version}")
+    if(NOT missing AND NOT made_for VERSION_EQUAL version)
+        message(WARNING "This project was made for version ${made_for} of the engine, and this is ${version}. "
+            "Open it in the editor, which can update an older one")
+    endif()
 endfunction()

 # For a game: a library that the player loads, and <game>.paths.json next to the player (Chapter 66d),
...
         set(paths_file "$<TARGET_FILE_DIR:Player>/${target}.paths.json")
     endif()
     vizpsyche_write_paths("${paths_file}" "${project_file}" "$<TARGET_FILE:${target}>")
+    get_filename_component(project_file "${project_file}" ABSOLUTE)
+    vizpsyche_check_version("${project_file}")

     # What Visual Studio starts for this library
     set_target_properties(${target} PROPERTIES
```

`string(JSON ...)` reads an entry of a JSON text. `missing` is `NOTFOUND` if all went well, which counts as false. A project without the entry gets no warning, since it may never see the editor at all.

The function runs in two places, in our own build and in the package. Both have to say which version they are:

**Update `VizEngine/CMakeLists.txt`:**

```diff
 # Projects (Chapter 55)
 # =============================================================================
 set_property(GLOBAL PROPERTY VIZPSYCHE_RESOURCES "${CMAKE_CURRENT_SOURCE_DIR}/src/resources")
+set_property(GLOBAL PROPERTY VIZPSYCHE_VERSION ${VizPsyche_VERSION})  # Chapter 73e
 include(cmake/VizPsycheGame.cmake)

 # =============================================================================
```

**Update `VizEngine/cmake/VizPsycheConfig.cmake.in`:**

```diff
 endif()

 set_property(GLOBAL PROPERTY VIZPSYCHE_RESOURCES "@PACKAGE_RESOURCES_FOLDER@")
+set_property(GLOBAL PROPERTY VIZPSYCHE_VERSION @VizPsyche_VERSION@)  # Chapter 73e
 include("${CMAKE_CURRENT_LIST_DIR}/VizPsycheGame.cmake")
```

---

## Step 3: The Question

Somebody who opens a newer project for the fifth time does not want to read the warning for the fifth time. So the list of projects remembers the answer:

**Update `Editor/src/Core/ProjectList.h`:**

```diff
 		std::string Opened;  // Such as "2026-12-30 14:05", so the order of the text is the one of the time. Empty: never
 		bool IsStarred = false;
 		bool IsMissing = false;
+		std::string Accepted;  // The user opens it although it was made for this version, which is newer than ours (Chapter 73e)
 	};

 	struct ProjectOptions
...
 		void Add(const std::vector<std::string>& files);
 		void NoteOpened(const std::string& file);
 		void SwitchStar(const std::string& file);
+		void Accept(const std::string& file, const std::string& version);  // Chapter 73e
+
+		/** Does the user have to say yes before it can be opened with this engine? (Chapter 73e) */
+		bool NeedsAnswer(const std::string& file) const;

 		/** Only from the list. The files stay where they are. */
 		void Remove(const std::string& file);
```

**Update `Editor/src/Core/ProjectList.cpp`:**

```diff
 #include "ProjectList.h"
+#include "ProjectVersion.h"

 #include <VizEngine/Core/Paths.h>

...
 		std::vector<std::string> Names;   // In the same order
 		std::vector<std::string> Opened;
 		std::vector<std::string> Stars;   // Files
+		std::vector<std::string> Accepted;  // In the order of the files (Chapter 73e)
 	};

 	static void Describe(VizEngine::FieldFile& file, SavedProjects& saved, ProjectOptions& options)
...
 			.Field("Files", &SavedProjects::Files)
 			.Field("Names", &SavedProjects::Names)
 			.Field("Opened", &SavedProjects::Opened)
-			.Field("Stars", &SavedProjects::Stars);
+			.Field("Stars", &SavedProjects::Stars)
+			.Field("Accepted", &SavedProjects::Accepted);
 		file.AddGroup("Options", options)
 			.Choice("Order", &ProjectOptions::Order, { "Time", "Name", "Folder" })
 			.Field("Open the Last One", &ProjectOptions::OpenLast)
...
 		file.Read();
 		saved.Names.resize(saved.Files.size());
 		saved.Opened.resize(saved.Files.size());
+		saved.Accepted.resize(saved.Files.size());

 		m_Projects.clear();
 		for (size_t i = 0; i < saved.Files.size(); i++)
...
 			KnownProject& project = FindOrAdd(saved.Files[i]);
 			if (project.IsMissing) project.Name = saved.Names[i];
 			project.Opened = saved.Opened[i];
+			project.Accepted = saved.Accepted[i];
 			project.IsStarred = std::find(saved.Stars.begin(), saved.Stars.end(), saved.Files[i]) != saved.Stars.end();
 		}
 		Sort();
...
 			saved.Files.push_back(project.File);
 			saved.Names.push_back(project.Name);
 			saved.Opened.push_back(project.Opened);
+			saved.Accepted.push_back(project.Accepted);
 			if (project.IsStarred) saved.Stars.push_back(project.File);
 		}
 		VizEngine::FieldFile file(m_File);
...
 		const auto found = std::find_if(m_Projects.begin(), m_Projects.end(), [&](const KnownProject& project) { return project.File == file; });
 		if (found != m_Projects.end()) return *found;
 		const std::string name = Paths::ReadProjectName(Paths::Resolve(file));
-		return m_Projects.emplace_back(KnownProject{ file, name, "", false, name.empty() });
+		return m_Projects.emplace_back(KnownProject{ file, name, "", false, name.empty(), "" });
 	}

 	void ProjectList::Sort()
...
 		KnownProject& project = FindOrAdd(file);
 		project.IsStarred = !project.IsStarred;
 		Save();
+	}
+
+	// ----- Versions (Chapter 73e) -----
+
+	void ProjectList::Accept(const std::string& file, const std::string& version)
+	{
+		Load();
+		FindOrAdd(file).Accepted = version;
+		Save();
+	}
+
+	bool ProjectList::NeedsAnswer(const std::string& file) const
+	{
+		const std::string version = ReadProjectVersion(Paths::Resolve(file));
+		const VersionFit fit = CompareVersions(version, GetEngineVersion());
+		if (fit != VersionFit::Newer) return fit == VersionFit::Older;
+		return std::none_of(m_Projects.begin(), m_Projects.end(), [&](const KnownProject& project) { return project.File == file && project.Accepted == version; });
 	}

 	void ProjectList::Remove(const std::string& file)
```

`Accepted` keeps the *version*, not only a yes. If the project comes back from a colleague with an even newer one, the editor asks again.

**Update `Editor/src/StartScreen.h`:**

```diff
 		/**
 		 * @param next What the program opens after this window
 		 * @param message Why a project could not be opened. Can be empty
+		 * @param question A project that was made for another version, see ProjectList::NeedsAnswer(). Can be empty (Chapter 73e)
 		 */
-		StartScreen(std::optional<std::string>& next, std::string message) : m_Next(next), m_Message(std::move(message)) {}
+		StartScreen(std::optional<std::string>& next, std::string message, std::string question);
 		~StartScreen() { m_IsStopped = true; }

 		void OnCreate() override;
...
 		void DrawBottom();
 		void DrawNewProject();
 		void DrawMessage();
+
+		// Chapter 73e
+		void DrawVersionQuestion();

 		std::optional<std::string>& m_Next;
 		std::string m_Message;
...
 		IdleTimer m_Idle;
 		unsigned int m_Hook = 0;

+		// Chapter 73e
+		std::string m_Question;      // The project that the user is asked about. Empty: none
+		bool m_IsQuestionNew = true;
+		std::string m_Version;       // Of that project
+
 		std::atomic<bool> m_IsStopped = false;
 		std::future<std::vector<std::string>> m_Found;  // Its destructor waits for the thread, so it comes last
 	};
```

**Update `Editor/src/StartScreen.cpp`:**

```diff
 #include "Core/FolderList.h"
 #include "Core/NamedFiles.h"
 #include "Core/PictureFolder.h"
+#include "Core/ProjectVersion.h"
 #include "Icons.h"
 #include "Panels/AssetPicture.h"

...
 	using VizEngine::Paths;

 	static constexpr const char* s_NewTitle = "New Project";
+	static constexpr const char* s_VersionTitle = "Another Version";  // Chapter 73e

 	fs::path GetProjectPicture(const std::string& file) { return GetPictureFile(NamedFiles::GetUserFolder("projects"), file, ""); }
 	fs::path GetProjectListFile() { return Paths::GetUserFile(".projects.json"); }

 	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }
+
+	StartScreen::StartScreen(std::optional<std::string>& next, std::string message, std::string question)
+		: m_Next(next), m_Message(std::move(message)), m_Question(std::move(question))
+	{
+	}

 	void StartScreen::OnCreate()
 	{
...
 			m_List.Load();  // Then it is shown as missing
 			m_Message = file + " is not there any more, or it is no project file.";
 			m_IsMessageNew = true;
+			return;
+		}
+		if (m_List.NeedsAnswer(file))  // Chapter 73e
+		{
+			m_Question = file;
+			m_IsQuestionNew = true;
 			return;
 		}
 		m_Next = file;
...
 			else m_Found = std::async(std::launch::async, [this, folder = Paths::Resolve(m_Dialog.GetPaths().front())] { return SearchProjects(folder, m_IsStopped); });
 		}
 		DrawMessage();
+		DrawVersionQuestion();
 		ImGui::End();

 		const bool isBusy = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Dialog.IsReading() || m_Found.valid();
...
 		ImGui::SameLine();
 		if (ImGui::Checkbox("Open the last project at the start", &m_List.Options.OpenLast)) m_List.Save();
 		ImGui::SetItemTooltip("Then \"Projects...\" in the menu \"File\" leads back to this list");
+	}
+
+	// ----- A project for another version (Chapter 73e) -----
+
+	void StartScreen::DrawVersionQuestion()
+	{
+		if (m_Question.empty()) return;
+		if (std::exchange(m_IsQuestionNew, false)) ImGui::OpenPopup(s_VersionTitle);
+		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
+		if (!ImGui::BeginPopupModal(s_VersionTitle, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
+
+		const std::filesystem::path file = Paths::Resolve(m_Question);
+		if (ImGui::IsWindowAppearing()) m_Version = ReadProjectVersion(file);
+		const bool isNewer = CompareVersions(m_Version, GetEngineVersion()) == VersionFit::Newer;
+		ImGui::PushTextWrapPos(36.0f * ImGui::GetFontSize());
+		ImGui::TextUnformatted((Paths::ReadProjectName(file) + " was made for " + (m_Version.empty() ? "an older version" : "version " + m_Version)
+			+ " of VizPsyche. This is version " + GetEngineVersion() + ".").c_str());
+		ImGui::Spacing();
+		ImGui::TextUnformatted(isNewer ? "It can contain values that this version does not know, and saving may lose them. Make a copy of the project first."
+			: "The update writes the new version into the project. Make a copy of the project first if you still need it in the older one.");
+		ImGui::PopTextWrapPos();
+		ImGui::Spacing();
+
+		const bool isAccepted = ImGui::Button(isNewer ? "Open Anyway" : "Update and Open");
+		ImGui::SetItemDefaultFocus();
+		ImGui::SameLine();
+		const bool isCancelled = ImGui::Button("Cancel") || (!ImGui::IsWindowAppearing() && ImGui::IsKeyPressed(ImGuiKey_Escape, false));
+		if (isAccepted || isCancelled) ImGui::CloseCurrentPopup();
+		ImGui::EndPopup();
+		if (!isAccepted && !isCancelled) return;
+
+		const std::string project = std::exchange(m_Question, {});
+		if (isCancelled) return;
+		if (isNewer) m_List.Accept(project, m_Version);
+		else if (m_Message = UpdateProject(file); !m_Message.empty())
+		{
+			m_IsMessageNew = true;
+			return;
+		}
+		Open(project);
 	}

 	// ----- A new project -----
```

- **The first button is "Update and Open" or "Open Anyway"**, never "OK". Who reads only the buttons still knows what will happen.
- **After the answer, `Open()` runs once more.** Now `NeedsAnswer()` says no, and the project opens in the usual way.

A project can also come from the command line, or from "Open the last project at the start". Then there is no list yet. `Main.cpp` has a way for this already: if a project cannot be opened, it shows the list with a message. A question works in the same way:

**Update `Editor/src/Main.cpp`:**

```diff
 #include "Core/PackTools.h"
 #include "Core/Programs.h"
 #include "Core/ProjectList.h"
+#include "Core/ProjectVersion.h"
 #include "StartScreen.h"

 #include <VizEngine/Core/Paths.h>
...
 	if (!fault.empty())
 	{
 		VP_ERROR("{}", fault);
+		return 1;
+	}
+	// Chapter 73e
+	const Editor::VersionFit fit = Editor::CompareVersions(Editor::ReadProjectVersion(toPath(file)), Editor::GetEngineVersion());
+	if (fit == Editor::VersionFit::Newer) VP_WARN("The project was made for a newer version of the engine");
+	if (fit == Editor::VersionFit::Older)
+	{
+		VP_ERROR("The project was made for an older version of the engine. Open it once in the editor, which updates it");
 		return 1;
 	}
 	return command->Run() ? 0 : 1;
...
 			pathError = Paths::OpenProject(std::filesystem::path(std::u8string(projectFile.begin(), projectFile.end())), resources);
 	}
 	const std::string projectError = pathError;
-	if (!pathError.empty())
+	const std::string question = pathError.empty() && !projectFile.empty() && projects.NeedsAnswer(projectFile) ? projectFile : "";  // Chapter 73e
+	if (!pathError.empty() || !question.empty())
 		pathError = Paths::OpenProject({}, resources);  // The list can still be shown, with a message

 	const auto history = std::make_shared<Editor::LogHistory>();
...
 	if (Paths::GetProjectFile().empty())
 	{
 		config.Title = "Projects - VizPsyche Editor";
-		app = std::make_unique<Editor::StartScreen>(next, projectError);
+		app = std::make_unique<Editor::StartScreen>(next, projectError, question);
 	}
 	else
 	{
```

An export from a terminal cannot ask. It refuses an older project, because CMake would probably fail anyway, and with a message that is harder to understand. For a newer one, it warns and goes on.

---

## Step 4: Are the Tools There?

How do we find out if somebody has a compiler? We could look for `g++`, `clang++` and `cl.exe` in all the usual places, and compare their versions. CMake does that already, and much better. So we ask it: a tiny project, with our package, prepared but not built. If that works, a real project works too. If not, the reason is the same one.

For this, the arguments for CMake must be the ones of a real build. They are in `GameBuild`, but that class belongs to an open project. We take two functions out of it:

**Update `Editor/src/Core/GameBuild.h`:**

```diff
 	/** "Release" for example: how the engine of this editor was built (Chapter 73c). */
 	std::string GetEngineType();

+	// ----- Chapter 73e -----
+
+	/** What CMake needs to prepare a build. @param build The folder for it. @param package See FindPackage() */
+	std::vector<std::string> GetCMakeArguments(const std::filesystem::path& project, const std::filesystem::path& build, const std::filesystem::path& package, const BuildOptions& options);
+
+	/** The group "Code" in the preferences. */
+	void DescribeBuildOptions(VizEngine::FieldFile& file, BuildOptions& options);
+
 	class GameBuild
 	{
 	public:
...
 		/** The compiler can name a file from its own folder. @return The complete path, or an empty one */
 		std::filesystem::path FindFile(const std::string& name) const;

-		void DescribeOptions(VizEngine::FieldFile& file);
-
 	private:
 		std::string GetType() const;
 		std::vector<std::string> GetArguments() const;  // For CMake
```

**Update `Editor/src/Core/GameBuild.cpp`:**

```diff

 	// ----- The commands -----

-	std::string GameBuild::GetType() const { return s_Types[std::clamp(Options.Type, 0, 2)]; }
-
-	std::vector<std::string> GameBuild::GetArguments() const
-	{
-		std::vector<std::string> arguments = { "-S", Paths::ToUtf8(m_Project), "-B", Paths::ToUtf8(m_Folder),
-			"-DCMAKE_PREFIX_PATH=" + Paths::ToUtf8(m_Package.generic_u8string()), "-DCMAKE_BUILD_TYPE=" + GetType(), "-DVIZPSYCHE_ENGINE_TYPE=" EDITOR_BUILD_TYPE };
-		if (const std::string compiler = Options.Compiler.empty() ? GetUsualCompiler() : Options.Compiler; !compiler.empty())
+	static std::string GetTypeName(int type) { return s_Types[std::clamp(type, 0, 2)]; }
+
+	std::string GameBuild::GetType() const { return GetTypeName(Options.Type); }
+
+	std::vector<std::string> GetCMakeArguments(const fs::path& project, const fs::path& build, const fs::path& package, const BuildOptions& options)
+	{
+		std::vector<std::string> arguments = { "-S", Paths::ToUtf8(project), "-B", Paths::ToUtf8(build),
+			"-DCMAKE_PREFIX_PATH=" + Paths::ToUtf8(package.generic_u8string()), "-DCMAKE_BUILD_TYPE=" + GetTypeName(options.Type), "-DVIZPSYCHE_ENGINE_TYPE=" EDITOR_BUILD_TYPE };
+		if (const std::string compiler = options.Compiler.empty() ? GetUsualCompiler() : options.Compiler; !compiler.empty())
 			arguments.push_back("-DCMAKE_CXX_COMPILER=" + compiler);
-		for (std::string& more : SplitCommand(Options.Arguments)) arguments.push_back(std::move(more));
+		for (std::string& more : SplitCommand(options.Arguments)) arguments.push_back(std::move(more));
 		return arguments;
 	}
+
+	std::vector<std::string> GameBuild::GetArguments() const { return GetCMakeArguments(m_Project, m_Folder, m_Package, Options); }

 	void GameBuild::Start()
 	{
...
 		m_Built = m_Seen = GetCodeStamp(m_Project);

 		std::string notes;
-		std::vector<std::string> command = { "cmake" };
+		std::vector<std::string> command = { FindCMake() };
 		for (const std::string& argument : GetArguments())
 		{
 			notes += argument + "\n";
...
 	{
 		m_IsConfiguring = false;
 		const unsigned int threads = std::max(std::thread::hardware_concurrency(), 2u) - 1;  // One stays for the editor
-		Run({ "cmake", "--build", Paths::ToUtf8(m_Folder), "--config", GetType(), "--parallel", std::to_string(threads) });
+		Run({ FindCMake(), "--build", Paths::ToUtf8(m_Folder), "--config", GetType(), "--parallel", std::to_string(threads) });
 	}

 	void GameBuild::End(BuildState state)
...
 		return {};
 	}

-	void GameBuild::DescribeOptions(VizEngine::FieldFile& file)
-	{
-		file.AddGroup("Code", Options)
+	void DescribeBuildOptions(VizEngine::FieldFile& file, BuildOptions& options)
+	{
+		file.AddGroup("Code", options)
 			.Field("Build at the Start", &BuildOptions::AtOpening).Help("When a project is opened. Only what has changed")
 			.Field("Build After Saving", &BuildOptions::WhenSaved).Help("As soon as another program has written a source file")
 			.Choice("Build Type", &BuildOptions::Type, { std::begin(s_Types), std::end(s_Types) }).Help("Debug: slow, but the debugger shows everything. Another type builds everything again")
```

Two other classes use them:

**Update `Editor/src/CodeCommands.h`:**

```diff
 		void Create(std::function<void()> showConsole);

 		void AddCommands(std::vector<Command>& commands);
-		void DescribeOptions(VizEngine::FieldFile& file) { m_Build.DescribeOptions(file); }
+		void DescribeOptions(VizEngine::FieldFile& file) { DescribeBuildOptions(file, m_Build.Options); }

 		/** In each frame. Also draws the state into the menu bar. */
 		void Update(const Theme& theme);
```

**Update `Editor/src/Core/ExportCommand.cpp`:**

```diff
 	bool ExportCommand::Run() const
 	{
 		// The compiler and the arguments from the preferences of this user
-		GameBuild build(Paths::GetProjectFile(), {});
+		BuildOptions build;
 		VizEngine::FieldFile preferences(Paths::GetUserFile(".preferences.json"));
-		build.DescribeOptions(preferences);
+		DescribeBuildOptions(preferences, build);
 		preferences.Read();

 		GameExport game(FindPackage(Paths::GetProgramFile()));
...
 			else if (level == BuildLevel::Warning) VP_WARN("{}", line);
 			else VP_INFO("{}", line);
 		};
-		game.Start(Options, build.Options);
+		game.Start(Options, build);
 		while (game.IsWorking())
 		{
 			game.Update();
```

`ExportCommand` had made a whole `GameBuild` only to read its options. That is not necessary any more.

### CMake inside of Visual Studio

Visual Studio installs a CMake, but does not tell the system about it. In the "Developer PowerShell" it is found, and in a program that you start with a double click it is not. The editor should not say "CMake is missing" when it is there:

**Update `Editor/src/Core/Programs.h`:**

```diff
 		int m_Pipe = -1;
 #endif
 	};
+
+	/** "cmake". On Windows, if there is none in PATH, the one inside of Visual Studio, with its path (Chapter 73e). */
+	std::string FindCMake();
 }
```

**Update `Editor/src/Core/Programs.cpp`:**

```diff
 		}
 		return StartProgram(parts);
 	}
+
+	// ----- CMake (Chapter 73e) -----
+
+	std::string FindCMake()
+	{
+#ifdef _WIN32
+		// Visual Studio brings one, but does not write its folder into PATH. A tool that is always at the same place knows it
+		static const std::string s_Found = []() -> std::string
+		{
+			wchar_t programs[MAX_PATH] = L"";
+			if (FindProgram("cmake") || GetEnvironmentVariableW(L"ProgramFiles(x86)", programs, MAX_PATH) == 0) return "cmake";
+			const std::u8string finder = (fs::path(programs) / "Microsoft Visual Studio/Installer/vswhere.exe").make_preferred().u8string();
+			Process process;
+			if (!process.Start({ std::string(finder.begin(), finder.end()), "-latest", "-products", "*", "-utf8",
+				"-find", "Common7\\IDE\\CommonExtensions\\Microsoft\\CMake\\CMake\\bin\\cmake.exe" })) return "cmake";
+			std::string text;
+			while (process.IsRunning())
+			{
+				text += process.Read();
+				std::this_thread::sleep_for(std::chrono::milliseconds(5));
+			}
+			text = text.substr(0, text.find_first_of("\r\n"));
+			return text.empty() ? "cmake" : text;
+		}();
+		return s_Found;
+#else
+		return "cmake";
+#endif
+	}
 }
```

`vswhere.exe` is a small program from Microsoft with one task: it finds Visual Studio. Its own place never changes. We ask only once, because the answer is kept in a `static` variable.

**Update `Editor/src/Core/GameExport.cpp`:**

```diff
 		m_Result.Zip = fs::path(folder) += ".zip";
 		m_ZipOutput.clear();
 		m_State = ExportState::Zipping;
-		if (!m_Zip.Start({ "cmake", "-E", "chdir", Paths::ToUtf8(folder.parent_path()), "cmake", "-E", "tar", "cf",
+		if (!m_Zip.Start({ FindCMake(), "-E", "chdir", Paths::ToUtf8(folder.parent_path()), FindCMake(), "-E", "tar", "cf",
 			Paths::ToUtf8(m_Result.Zip.filename()), "--format=zip", Paths::ToUtf8(folder.filename()) })) End("CMake cannot be started");
 	}

```

### The check

**Create `Editor/src/Core/ToolCheck.h`:**

```cpp
// Editor/src/Core/ToolCheck.h
// Chapter 73e: Versions and Tools — are CMake and a compiler there, before somebody needs them?

#pragma once

#include "GameBuild.h"
#include "Programs.h"

#include <filesystem>
#include <string>
#include <utility>

namespace Editor
{
	enum class ToolState { None, Checking, Ready, NoCMake, OldCMake, NoCompiler, OtherCompiler, Failed };

	struct ToolReport
	{
		ToolState State = ToolState::None;
		std::string Text;    // For the user: "CMake 4.2.1, GCC 16.2.1", or what is missing
		std::string Output;  // Of CMake
	};

	/** What the output of CMake means. @param exitCode 0: all went well */
	ToolReport ReadToolReport(int exitCode, const std::string& output);

	/**
	 * The command that installs what a game needs.
	 * @param system The text of /etc/os-release
	 * @return Empty if we do not know this system
	 */
	std::string GetInstallCommand(const std::string& system);

	/** CMake prepares a tiny project with our package. So the answer is the one of a real build, and we need no rules of our own. */
	class ToolCheck
	{
	public:
		/** @param folder For the tiny project. @param package See FindPackage() */
		ToolCheck(std::filesystem::path folder, std::filesystem::path package) : m_Folder(std::move(folder)), m_Package(std::move(package)) {}

		void Start(const BuildOptions& options);

		/** In each frame. */
		void Update();

		bool IsWorking() const { return m_Report.State == ToolState::Checking; }
		const ToolReport& Get() const { return m_Report; }

	private:
		std::filesystem::path m_Folder;
		std::filesystem::path m_Package;
		Process m_Process;
		ToolReport m_Report;
	};
}
```

**Create `Editor/src/Core/ToolCheck.cpp`:**

```cpp
// Editor/src/Core/ToolCheck.cpp

#include "ToolCheck.h"
#include "FileChanges.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <cctype>
#include <initializer_list>
#include <system_error>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static constexpr const char* s_Project = R"(cmake_minimum_required(VERSION 3.21)
project(ToolCheck LANGUAGES CXX)
find_package(VizPsyche REQUIRED)
string(REPLACE "GNU" "GCC" compiler ${CMAKE_CXX_COMPILER_ID})
message(STATUS "TOOLS CMake ${CMAKE_VERSION}, ${compiler} ${CMAKE_CXX_COMPILER_VERSION}")
)";
	static constexpr const char* s_Ready = "-- TOOLS ";

	// CMake divides long messages into lines, and never at the same place
	static std::string JoinLines(const std::string& text)
	{
		std::string joined;
		for (const char c : text)
		{
			const bool isSpace = std::isspace(static_cast<unsigned char>(c)) != 0;
			if (!isSpace) joined += c;
			else if (!joined.empty() && joined.back() != ' ') joined += ' ';
		}
		return joined;
	}

	ToolReport ReadToolReport(int exitCode, const std::string& output)
	{
		const std::string text = JoinLines(output);
		const auto hasOne = [&](std::initializer_list<const char*> parts)
		{
			return std::any_of(parts.begin(), parts.end(), [&](const char* part) { return text.find(part) != std::string::npos; });
		};

		if (const size_t place = output.find(s_Ready); exitCode == 0 && place != std::string::npos)
		{
			const size_t begin = place + std::string(s_Ready).size();
			std::string tools = output.substr(begin, output.find('\n', begin) - begin);
			while (tools.ends_with('\r')) tools.pop_back();
			return { ToolState::Ready, tools, output };
		}
		if (hasOne({ "or higher is required. You are running version" }))
			return { ToolState::OldCMake, "CMake is too old. It has to be 3.21 or newer", output };
		if (const size_t place = text.find("This engine needs a game from the compiler"); place != std::string::npos)
			return { ToolState::OtherCompiler, text.substr(place, text.find(" Choose another one", place) - place), output };
		// No compiler, no Visual Studio, or nothing that calls the compiler
		if (hasOne({ "CMAKE_CXX_COMPILER could be found", "is not a full path", "was not found in the PATH", "could not find any instance of Visual Studio",
			"CMAKE_CXX_COMPILER not set", "unable to find a build program", "CMAKE_MAKE_PROGRAM is not set", "nmake" }))
			return { ToolState::NoCompiler, "There is no compiler for C++", output };
		return { ToolState::Failed, "CMake cannot prepare a game", output };
	}

	std::string GetInstallCommand(const std::string& system)
	{
		// ID=linuxmint, and ID_LIKE="ubuntu debian": what a system is made from has the same command
		std::string names;
		for (size_t begin = 0; begin < system.size();)
		{
			const size_t end = std::min(system.find('\n', begin), system.size());
			const std::string line = system.substr(begin, end - begin);
			if (line.starts_with("ID=") || line.starts_with("ID_LIKE=")) names += " " + line.substr(line.find('=') + 1);
			begin = end + 1;
		}
		std::replace(names.begin(), names.end(), '"', ' ');
		names += ' ';
		const auto isOne = [&](const char* name) { return names.find(" " + std::string(name) + " ") != std::string::npos; };

		if (isOne("debian") || isOne("ubuntu")) return "sudo apt install cmake make g++";
		if (isOne("fedora") || isOne("rhel")) return "sudo dnf install cmake make gcc-c++";
		if (isOne("arch")) return "sudo pacman -S cmake make gcc";
		if (isOne("suse") || isOne("opensuse")) return "sudo zypper install cmake make gcc-c++";
		return "";
	}

	void ToolCheck::Start(const BuildOptions& options)
	{
		if (m_Package.empty()) return;  // Then nothing can be built, whatever is installed
		m_Process.Stop();
		m_Report = { ToolState::Checking, "", "" };

		// From an empty folder, because CMake keeps what it has found once, and the compiler can be another one now
		std::error_code error;
		fs::remove_all(m_Folder / "build", error);
		fs::create_directories(m_Folder, error);
		if (!WriteText(m_Folder / "CMakeLists.txt", s_Project))
		{
			m_Report = { ToolState::Failed, Paths::ToUtf8(m_Folder) + " cannot be written", "" };
			return;
		}
		std::vector<std::string> command = GetCMakeArguments(m_Folder, m_Folder / "build", m_Package, options);
		command.insert(command.begin(), FindCMake());
		if (!m_Process.Start(command, { { "LC_ALL", "C.UTF-8" }, { "VSLANG", "1033" } }))  // ReadToolReport() only knows English
			m_Report = { ToolState::NoCMake, "CMake is missing", "" };
	}

	void ToolCheck::Update()
	{
		if (!IsWorking()) return;
		m_Report.Output += m_Process.Read();
		if (!m_Process.IsRunning()) m_Report = ReadToolReport(m_Process.GetExitCode(), std::string(m_Report.Output));
	}
}
```

- **The answer is a line that we have written ourselves**, with the word `TOOLS` in front. We do not have to search for versions in the text of CMake.
- **Mistakes are recognized by their texts.** CMake has only one number for all of them. If a new version of CMake says something else, we land in `Failed`, and the button "Copy the Details" gives the user the whole text. A wrong guess would be worse.
- **`JoinLines()`**: CMake breaks long messages into lines, and where it does depends on the length of the paths in it. "was not found in the PATH" can have a new line in the middle.
- **`LC_ALL` and `VSLANG`** ask for English.
- **`remove_all()` before each check.** CMake remembers the compiler in its build folder. Without this line, "Check Again" would give the old answer after you have installed one.

The result is only a hint. It never stops anybody from opening a project, because scenes and materials can be changed without a compiler.

**Update `Editor/src/StartScreen.h`:**

```diff
 #include "Core/IdleTimer.h"
 #include "Core/ProjectList.h"
 #include "Core/ProjectTemplates.h"
+#include "Core/ToolCheck.h"
 #include "Panels/FileDialog.h"

 #include <VizEngine/Application.h>
...
 		void DrawMessage();

 		// Chapter 73e
+		void DrawTools();
 		void DrawVersionQuestion();

 		std::optional<std::string>& m_Next;
...
 		std::string m_Question;      // The project that the user is asked about. Empty: none
 		bool m_IsQuestionNew = true;
 		std::string m_Version;       // Of that project
+		BuildOptions m_BuildOptions;
+		ToolCheck m_Tools;

 		std::atomic<bool> m_IsStopped = false;
 		std::future<std::vector<std::string>> m_Found;  // Its destructor waits for the thread, so it comes last
```

**Update `Editor/src/StartScreen.cpp`:**

```diff
 #include <imgui_internal.h>  // The hook

 #include <algorithm>
+#include <fstream>
+#include <iterator>
 #include <utility>

 namespace fs = std::filesystem;
...
 	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }

 	StartScreen::StartScreen(std::optional<std::string>& next, std::string message, std::string question)
-		: m_Next(next), m_Message(std::move(message)), m_Question(std::move(question))
+		: m_Next(next), m_Message(std::move(message)), m_Question(std::move(question)),
+		m_Tools(NamedFiles::GetUserFolder("tools"), FindPackage(Paths::GetProgramFile()))
 	{
 	}

...
 		m_Appearance.LoadFonts();
 		m_Appearance.DescribeOptions(m_File);
 		m_Idle.DescribeOptions(m_File);
+		DescribeBuildOptions(m_File, m_BuildOptions);  // Chapter 73e
 		m_File.Read();
 		m_File.Clamp();
+		m_Tools.Start(m_BuildOptions);

 		// Between two frames, as in the editor (Chapter 67d)
 		ImGuiContextHook hook;
...
 	{
 		m_Appearance.Update();
 		TakeFound();
+		m_Tools.Update();

 		const ImGuiViewport* window = ImGui::GetMainViewport();
 		ImGui::SetNextWindowPos(window->WorkPos);
...
 		ImGui::Begin("Projects", nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoBringToFrontOnFocus);
 		ImGui::PopStyleVar();
 		DrawTop();
+		DrawTools();
 		DrawProjects();
 		DrawBottom();
 		if (const auto then = std::exchange(m_Then, {})) then();
...
 		DrawVersionQuestion();
 		ImGui::End();

-		const bool isBusy = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Dialog.IsReading() || m_Found.valid();
+		const bool isBusy = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Dialog.IsReading() || m_Found.valid() || m_Tools.IsWorking();
 		m_Idle.Update(ImGui::GetTime(), isBusy, true);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}
...

 	void StartScreen::DrawBottom()
 	{
+		const float end = ImGui::GetCursorPosX() + ImGui::GetContentRegionAvail().x;  // Of the line (Chapter 73e)
 		const auto selected = std::find_if(m_List.Get().begin(), m_List.Get().end(), [this](const KnownProject& project) { return project.File == m_Selected; });
 		ImGui::Spacing();
 		ImGui::BeginDisabled(selected == m_List.Get().end() || selected->IsMissing);
...
 		ImGui::SameLine();
 		if (ImGui::Checkbox("Open the last project at the start", &m_List.Options.OpenLast)) m_List.Save();
 		ImGui::SetItemTooltip("Then \"Projects...\" in the menu \"File\" leads back to this list");
+
+		// Chapter 73e
+		const ToolReport& tools = m_Tools.Get();
+		const std::string text = tools.State == ToolState::Checking ? "Looking for CMake and a compiler..." : tools.State == ToolState::Ready ? tools.Text : "";
+		ImGui::SameLine(std::max(ImGui::GetCursorPosX(), end - ImGui::CalcTextSize(text.c_str()).x));
+		ImGui::TextDisabled("%s", text.c_str());
+		ImGui::SetItemTooltip("Builds the code of your games");
+	}
+
+	// ----- Programs that are missing (Chapter 73e) -----
+
+	void StartScreen::DrawTools()
+	{
+		const ToolReport& tools = m_Tools.Get();
+		if (tools.State == ToolState::None || tools.State == ToolState::Checking || tools.State == ToolState::Ready) return;
+
+		ImGui::Spacing();
+		ImGui::BeginChild("Tools", ImVec2(), ImGuiChildFlags_Borders | ImGuiChildFlags_AutoResizeY | ImGuiChildFlags_NavFlattened);
+		ImGui::PushTextWrapPos(0.0f);
+		ImGui::TextColored(ToColor(m_Appearance.GetTheme().Warning), "%s  %s.", Icons::Warning, tools.Text.c_str());
+#ifdef _WIN32
+		ImGui::TextUnformatted("You can open projects, but not build their code. Visual Studio 2022 has everything, in version 17.14 or newer, with the part \"Desktop development with C++\".");
+		const std::string help = "https://visualstudio.microsoft.com/downloads/";
+		if (ImGui::Button("Open the Page of Visual Studio")) ImGui::GetPlatformIO().Platform_OpenInShellFn(ImGui::GetCurrentContext(), help.c_str());
+		ImGui::SameLine();
+#else
+		static const std::string s_Command = []
+		{
+			std::ifstream stream("/etc/os-release");
+			return GetInstallCommand(std::string(std::istreambuf_iterator<char>(stream), {}));
+		}();
+		ImGui::TextUnformatted("You can open projects, but not build their code.");
+		if (!s_Command.empty())
+		{
+			ImGui::Text("This command installs what is needed:  %s", s_Command.c_str());
+			if (ImGui::Button("Copy the Command")) ImGui::SetClipboardText(s_Command.c_str());
+			ImGui::SameLine();
+		}
+#endif
+		if (ImGui::Button("Check Again")) m_Then = [this] { m_Tools.Start(m_BuildOptions); };
+		if (!tools.Output.empty())
+		{
+			ImGui::SameLine();
+			if (ImGui::Button("Copy the Details")) ImGui::SetClipboardText(tools.Output.c_str());
+			ImGui::SetItemTooltip("What CMake has written");
+		}
+		ImGui::PopTextWrapPos();
+		ImGui::EndChild();
 	}

 	// ----- A project for another version (Chapter 73e) -----
```

If all is well, there is one gray line in the corner. The box appears only if something is missing. On Linux, it knows the command for the most common systems, from the file `/etc/os-release` that all of them have.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/TextHistory.h
     src/Core/TextureSets.cpp
     src/Core/TextureSets.h
+    src/Core/ToolCheck.cpp
+    src/Core/ToolCheck.h
     src/Core/Theme.cpp
     src/Core/Theme.h
     src/Core/Trash.cpp
```

---

## Step 5: The Runtime Comes Along

The files are somewhere in the folder of Visual Studio, with a version in the path. CMake has a module that finds them, `InstallRequiredSystemLibraries`. It wants to install them, but we can also just take its list. When the game is prepared, we write this list into a file next to the library:

**Update `VizEngine/cmake/VizPsycheGame.cmake`:**

```diff
     get_filename_component(project_file "${project_file}" ABSOLUTE)
     vizpsyche_check_version("${project_file}")

+    # The runtime of Visual C++, for players who do not have it (Chapter 73e). It has to be at least as new as the
+    # compiler of the game, so it is the one of this Visual Studio. The export reads the list
+    if(MSVC AND CMAKE_HOST_WIN32)
+        set(CMAKE_INSTALL_SYSTEM_RUNTIME_LIBS_SKIP TRUE)  # Only tell us where they are
+        set(CMAKE_INSTALL_SYSTEM_RUNTIME_LIBS_NO_WARNINGS TRUE)  # The export has one of its own
+        include(InstallRequiredSystemLibraries)
+        list(JOIN CMAKE_INSTALL_SYSTEM_RUNTIME_LIBS "\n" runtime)
+        file(GENERATE OUTPUT "$<TARGET_FILE:${target}>.runtime.txt" CONTENT "${runtime}\n")
+    endif()
+
     # What Visual Studio starts for this library
     set_target_properties(${target} PROPERTIES
         VS_DEBUGGER_COMMAND "$<TARGET_FILE:VizPsyche::Player>"
```

- **`_SKIP`** says: do not install anything, only fill the list.
- **`file(GENERATE)`** writes the file at the end of the preparation, when CMake knows the folder of the library.
- **`CMAKE_HOST_WIN32`** is true if CMake itself runs on Windows. The module looks into the registry of Windows, so it cannot work anywhere else.

The export reads the list:

**Update `Editor/src/Core/GameExport.cpp`:**

```diff
 #include <chrono>
 #include <fstream>
 #include <iterator>
+#include <sstream>
 #include <stdexcept>
 #include <thread>
 #include <utility>
...

 		ExportResult Run() const;
 		void Fill(const fs::path& folder, ExportResult& result) const;
+		void CopyRuntime(const fs::path& folder, ExportResult& result) const;  // Chapter 73e
 		void Finish(const fs::path& folder, ExportResult& result) const;
 	};

...
 	{
 		if (!WriteText(file, text)) throw std::runtime_error(Paths::ToUtf8(file) + " cannot be written");
 	}
+
+#ifdef _MSC_VER
+	// The build of the game has written down where the files are. They go next to the program, where Windows looks first
+	void GameExport::Job::CopyRuntime(const fs::path& folder, ExportResult& result) const
+	{
+	#ifdef _DEBUG
+		result.Warnings.push_back("This engine was built as Debug, and Microsoft does not allow to pass on what it needs. The game only runs where Visual Studio is installed");
+	#else
+		std::istringstream lines(ReadText(fs::path(Library) += ".runtime.txt"));
+		bool hasRuntime = false;
+		for (std::string line; std::getline(lines, line);)
+		{
+			while (line.ends_with('\r')) line.pop_back();
+			const fs::path file = ToPath(line);
+			if (line.empty() || !fs::exists(file)) continue;
+			Copy(file, folder / file.filename());
+			hasRuntime = true;
+		}
+		if (!hasRuntime)
+			result.Warnings.push_back("The runtime of Visual C++ was not found. Players who do not have it need https://aka.ms/vs/17/release/vc_redist.x64.exe");
+	#endif
+	}
+#endif

 	void GameExport::Job::Fill(const fs::path& folder, ExportResult& result) const
 	{
...
 		for (const fs::path& license : FindLicenses(files))
 			licenses += "\n\n========== " + Paths::ToUtf8(license.lexically_relative(Paths::Resolve("assets")).generic_u8string()) + " ==========\n\n" + ReadText(license);
 		Write(folder / "LICENSES.txt", licenses);
+#ifdef _MSC_VER
+		CopyRuntime(folder, result);  // Chapter 73e
+#endif
 	}

 #ifndef _WIN32
```

If the files are not found, the game is finished anyway, with a warning. It has the address of the installer from Microsoft in it, which you can give to your players.

Linux needs nothing of this. There, the export shows the oldest system that the game runs on (**Chapter 73c**).

---

## Step 6: The About Window

Somebody writes to you: "It does not work." You will ask for the version, the system and the graphics card, and wait for a day. A button that copies all of this saves the day.

The engine writes the graphics card into its log since **Chapter 54**. Now it also keeps it:

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 		GLFWManager& GetWindow();
 		Renderer& GetRenderer();
 		UIManager& GetUIManager();
+
+		/** For reports: the name of the graphics card, and "OpenGL" with the version of its driver (Chapter 73e). */
+		const std::string& GetGraphicsCard() const { return m_GraphicsCard; }
+		const std::string& GetGraphicsDriver() const { return m_GraphicsDriver; }
 		CPUTimer& GetCPUTimer() { return m_CPUTimer; }  // Chapter 62
 		GameClock& GetClock() { return m_Clock; }       // Chapter 63
 		const InputActions& GetActions() const { return m_Actions; }  // Chapter 64, from assets/input.json
...
 		bool m_Running = false;
 		bool m_SceneInWindow = true;  // Chapter 67b
 		bool m_HasDebugContext = false;
+		std::string m_GraphicsCard;    // Chapter 73e
+		std::string m_GraphicsDriver;
 		bool m_HasFullscreenKeys = false;  // Chapter 73
 	};
 }
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		m_HasDebugContext = (contextFlags & GL_CONTEXT_FLAG_DEBUG_BIT) != 0;

 		// The first thing to look at in the log of another computer
-		VP_CORE_INFO("OpenGL {}", reinterpret_cast<const char*>(glGetString(GL_VERSION)));
-		VP_CORE_INFO("GPU: {}, debug context: {}", reinterpret_cast<const char*>(glGetString(GL_RENDERER)),
-			m_HasDebugContext ? "yes" : "no");
+		m_GraphicsCard = reinterpret_cast<const char*>(glGetString(GL_RENDERER));
+		m_GraphicsDriver = std::string("OpenGL ") + reinterpret_cast<const char*>(glGetString(GL_VERSION));
+		VP_CORE_INFO("{}", m_GraphicsDriver);
+		VP_CORE_INFO("GPU: {}, debug context: {}", m_GraphicsCard, m_HasDebugContext ? "yes" : "no");

 		m_Window->SetFullscreen(m_Settings.Window.Fullscreen);  // Before the VSync, which some drivers keep for each screen (Chapter 73)
 		SetVSync(m_Settings.Window.VSync);
```

**Create `Editor/src/Core/SystemReport.h`:**

```cpp
// Editor/src/Core/SystemReport.h
// Chapter 73e: Versions and Tools — what somebody needs to know who looks for a mistake on another computer.

#pragma once

#include <string>
#include <vector>

namespace Editor
{
	/** Such as "Ubuntu 22.04.5 LTS" or "Windows 10.0.26100". */
	std::string GetSystemName();

	/** Some lines: engine, compiler, system, and what is given here. */
	std::string GetSystemReport(const std::string& graphicsCard, const std::string& graphicsDriver);

	struct License
	{
		std::string Name;
		std::string Text;
	};

	/** @param text The file resources/licenses.txt, with a line "========== GLFW ==========" before each license */
	std::vector<License> SplitLicenses(const std::string& text);
}
```

**Create `Editor/src/Core/SystemReport.cpp`:**

```cpp
// Editor/src/Core/SystemReport.cpp

#include "SystemReport.h"
#include "GameBuild.h"

#include <VizEngine/Core/GameLibrary.h>

#include <algorithm>
#include <fstream>

#ifdef _WIN32
	#include <windows.h>
#endif

namespace Editor
{
	std::string GetSystemName()
	{
#ifdef _WIN32
		// GetVersionEx() answers "Windows 8" to a program that does not name newer ones in its manifest. This one tells the truth
		using GetVersionFunction = LONG(WINAPI*)(OSVERSIONINFOW*);
		OSVERSIONINFOW version = { sizeof(version) };
		const auto getVersion = reinterpret_cast<GetVersionFunction>(reinterpret_cast<void*>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlGetVersion")));
		if (!getVersion || getVersion(&version) != 0) return "Windows";
		return "Windows " + std::to_string(version.dwMajorVersion) + "." + std::to_string(version.dwMinorVersion) + "." + std::to_string(version.dwBuildNumber);
#else
		std::ifstream stream("/etc/os-release");
		for (std::string line; std::getline(stream, line);)
		{
			if (!line.starts_with("PRETTY_NAME=")) continue;
			line = line.substr(line.find('=') + 1);
			std::erase(line, '"');
			return line;
		}
		return "Linux";
#endif
	}

	std::string GetSystemReport(const std::string& graphicsCard, const std::string& graphicsDriver)
	{
		return "VizPsyche Editor " VP_ENGINE_VERSION ", " + GetEngineType()
			+ "\nBuild: " VP_GAME_BUILD
			+ "\nSystem: " + GetSystemName()
			+ "\nGraphics card: " + graphicsCard
			+ "\nDriver: " + graphicsDriver + "\n";
	}

	std::vector<License> SplitLicenses(const std::string& text)
	{
		static const std::string s_Before = "========== ", s_After = " ==========";
		std::vector<License> licenses;
		for (size_t begin = 0; begin < text.size();)
		{
			const size_t end = std::min(text.find('\n', begin), text.size());
			std::string line = text.substr(begin, end - begin);
			while (line.ends_with('\r')) line.pop_back();
			begin = end + 1;
			if (line.size() > s_Before.size() + s_After.size() && line.starts_with(s_Before) && line.ends_with(s_After))
				licenses.push_back({ line.substr(s_Before.size(), line.size() - s_Before.size() - s_After.size()), "" });
			else if (!licenses.empty() && (!licenses.back().Text.empty() || !line.empty()))
				licenses.back().Text += line + "\n";
		}
		for (License& license : licenses)
			while (license.Text.ends_with("\n\n")) license.Text.pop_back();
		return licenses;
	}
}
```

- **Windows does not tell every program its version.** `GetVersionEx()` answers "Windows 8" to all programs that do not name newer systems in their manifest. `RtlGetVersion()` has no such rule. It is not in a header that we use, so we ask `ntdll.dll` for its address.
- **The report has no names and no paths.** Many people have their own name in the path of their home folder, and they will copy this text into a public page.

The window also shows the licenses. We have them in one file since **Chapter 73c**, with a line in front of each. `SplitLicenses()` makes a list out of it.

**Create `Editor/src/AboutWindow.h`:**

```cpp
// Editor/src/AboutWindow.h
// Chapter 73e: Versions and Tools — what this program is, for reports and for the licenses.

#pragma once

#include "Commands.h"
#include "Core/SystemReport.h"

#include <string>
#include <vector>

namespace Editor
{
	class AboutWindow
	{
	public:
		/** The menu "Help". */
		void AddCommands(std::vector<Command>& commands);

		void Open();

		/** In each frame, also while the window is closed. */
		void Draw();

	private:
		bool m_WantsOpen = false;
		std::string m_Report;
		std::vector<License> m_Licenses;
		size_t m_License = 0;
	};
}
```

**Create `Editor/src/AboutWindow.cpp`:**

```cpp
// Editor/src/AboutWindow.cpp

#define IMGUI_DEFINE_MATH_OPERATORS  // For * with ImVec2
#include "AboutWindow.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Engine.h>

#include <imgui.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <utility>

namespace Editor
{
	using VizEngine::Engine;
	using VizEngine::Paths;

	static constexpr const char* s_Title = "About VizPsyche";
	static constexpr const char* s_Book = "https://github.com/altpsyche/vis-psyche-docs/blob/main/chapters/INDEX.md";
	static constexpr const char* s_Problems = "https://github.com/altpsyche/vis-psyche/issues";

	static void OpenAddress(const char* address) { ImGui::GetPlatformIO().Platform_OpenInShellFn(ImGui::GetCurrentContext(), address); }

	void AboutWindow::AddCommands(std::vector<Command>& commands)
	{
		commands.push_back({ "Help", "The Book", "F1", [] { OpenAddress(s_Book); } });
		commands.push_back({ "Help", "Report a Problem", "", [] { OpenAddress(s_Problems); } });
		commands.push_back({ "Help", "About VizPsyche", "", [this] { Open(); } });
	}

	void AboutWindow::Open()
	{
		m_WantsOpen = true;
		m_Report = GetSystemReport(Engine::Get().GetGraphicsCard(), Engine::Get().GetGraphicsDriver());
		std::ifstream stream(Paths::Resolve("resources/licenses.txt"), std::ios::binary);
		m_Licenses = SplitLicenses(std::string(std::istreambuf_iterator<char>(stream), {}));
		m_License = 0;

		// The fonts are only in the editor, so games do not need their licenses
		std::error_code error;
		for (const auto& entry : std::filesystem::directory_iterator(Paths::Resolve("resources/editor/fonts"), error))
		{
			const std::string name = Paths::ToUtf8(entry.path().stem());
			if (entry.path().extension() != ".txt") continue;
			std::ifstream font(entry.path(), std::ios::binary);
			m_Licenses.push_back({ "Font " + name.substr(0, name.find('-')), std::string(std::istreambuf_iterator<char>(font), {}) });
		}
	}

	void AboutWindow::Draw()
	{
		if (std::exchange(m_WantsOpen, false)) ImGui::OpenPopup(s_Title);
		const float letter = ImGui::GetFontSize();
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		ImGui::SetNextWindowSize(ImVec2(60.0f, 40.0f) * letter, ImGuiCond_Appearing);
		bool isOpen = true;
		if (!ImGui::BeginPopupModal(s_Title, &isOpen, ImGuiWindowFlags_NoSavedSettings)) return;

		ImGui::PushFont(nullptr, 1.8f * ImGui::GetStyle().FontSizeBase);
		ImGui::TextUnformatted("VizPsyche " VP_ENGINE_VERSION);
		ImGui::PopFont();
		ImGui::TextDisabled("An engine that you can build yourself, and a book that explains it");
		ImGui::Spacing();
		if (ImGui::Button("The Book")) OpenAddress(s_Book);
		ImGui::SameLine();
		if (ImGui::Button("Report a Problem")) OpenAddress(s_Problems);
		ImGui::SetItemTooltip("%s", s_Problems);

		ImGui::SeparatorText("This Computer");
		ImGui::PushTextWrapPos(0.0f);
		ImGui::TextUnformatted(m_Report.c_str());
		ImGui::PopTextWrapPos();
		if (ImGui::Button("Copy")) ImGui::SetClipboardText(m_Report.c_str());
		ImGui::SetItemTooltip("For a report of a problem. It names no person and no folder");

		ImGui::SeparatorText("Licenses");
		if (ImGui::BeginChild("Names", ImVec2(18.0f * letter, 0.0f), ImGuiChildFlags_Borders))
			for (size_t i = 0; i < m_Licenses.size(); i++)
				if (ImGui::Selectable(m_Licenses[i].Name.c_str(), i == m_License)) m_License = i;
		ImGui::EndChild();
		ImGui::SameLine();
		ImGui::PushID(static_cast<int>(m_License));  // Each text begins at its top
		if (ImGui::BeginChild("Text", ImVec2(), ImGuiChildFlags_Borders) && m_License < m_Licenses.size())
		{
			ImGui::PushTextWrapPos(0.0f);
			ImGui::TextUnformatted(m_Licenses[m_License].Text.c_str());
			ImGui::PopTextWrapPos();
		}
		ImGui::EndChild();
		ImGui::PopID();

		if (!ImGui::IsWindowAppearing() && ImGui::IsKeyPressed(ImGuiKey_Escape, false)) isOpen = false;
		if (!isOpen) ImGui::CloseCurrentPopup();
		ImGui::EndPopup();
	}
}
```

The two addresses belong to our book and our engine. If you make an engine of your own out of this one, use your own.

**Update `Editor/src/EditorApp.h`:**

```diff
 #pragma once

+#include "AboutWindow.h"
 #include "Appearance.h"
 #include "CodeCommands.h"
 #include "Commands.h"
...
 		ProjectSettingsWindow m_Project;  // Chapter 73
 		ExportWindow m_Export;  // Chapter 73c
 		PackWindow m_Pack;  // Chapter 73d
+		AboutWindow m_About;  // Chapter 73e

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Commands.push_back({ "Window", "Whole Window", "F11", [this] { ToggleWhole(); }, [this] { return !m_Whole.empty(); }, [this] { return !m_Whole.empty() || m_Viewport.IsVisible() || m_Game.IsVisible(); } });
 		m_Commands.back().WhileGameHasInput = true;
 		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
+		m_About.AddCommands(m_Commands);  // Chapter 73e
 	}

 	// Chapter 71d
...
 		m_Project.Draw(m_Appearance.GetTheme());  // Chapter 73
 		m_Export.Draw(m_Appearance.GetTheme());  // Chapter 73c
 		m_Pack.Draw(m_Appearance.GetTheme());  // Chapter 73d
+		m_About.Draw();  // Chapter 73e

 		// When a slider or a menu is let go, not in each frame in which it moves
 		const bool isWidgetActive = ImGui::IsAnyItemActive();
```

`AddCommands()` with a new first name is enough for a new menu, and F1 can be changed in the preferences like all other keys. The list of projects has no menu bar, so it gets a button:

**Update `Editor/src/StartScreen.h`:**

```diff
 #pragma once

+#include "AboutWindow.h"
 #include "Appearance.h"
 #include "Core/IdleTimer.h"
 #include "Core/ProjectList.h"
...
 		std::string m_Version;       // Of that project
 		BuildOptions m_BuildOptions;
 		ToolCheck m_Tools;
+		AboutWindow m_About;

 		std::atomic<bool> m_IsStopped = false;
 		std::future<std::vector<std::string>> m_Found;  // Its destructor waits for the thread, so it comes last
```

**Update `Editor/src/StartScreen.cpp`:**

```diff
 		}
 		DrawMessage();
 		DrawVersionQuestion();
+		m_About.Draw();
 		ImGui::End();

 		const bool isBusy = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Dialog.IsReading() || m_Found.valid() || m_Tools.IsWorking();
...
 		ImGui::SetItemTooltip("Then \"Projects...\" in the menu \"File\" leads back to this list");

 		// Chapter 73e
+		const float about = ImGui::CalcTextSize("About").x + 2.0f * ImGui::GetStyle().FramePadding.x;
 		const ToolReport& tools = m_Tools.Get();
 		const std::string text = tools.State == ToolState::Checking ? "Looking for CMake and a compiler..." : tools.State == ToolState::Ready ? tools.Text : "";
-		ImGui::SameLine(std::max(ImGui::GetCursorPosX(), end - ImGui::CalcTextSize(text.c_str()).x));
+		const float right = end - about;
+		ImGui::SameLine(std::max(ImGui::GetCursorPosX(), right - ImGui::CalcTextSize(text.c_str()).x - ImGui::GetFontSize()));
 		ImGui::TextDisabled("%s", text.c_str());
 		ImGui::SetItemTooltip("Builds the code of your games");
+		ImGui::SameLine(right);
+		if (ImGui::Button("About")) m_About.Open();
 	}

 	// ----- Programs that are missing (Chapter 73e) -----
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Style.h
     src/Core/Surfaces.cpp
     src/Core/Surfaces.h
+    src/Core/SystemReport.cpp
+    src/Core/SystemReport.h
     src/Core/TextHistory.cpp
     src/Core/TextHistory.h
     src/Core/TextureSets.cpp
...
     src/Main.cpp
     src/EditorApp.cpp
     src/EditorApp.h
+    src/AboutWindow.cpp
+    src/AboutWindow.h
     src/Appearance.cpp
     src/Appearance.h
     src/CodeCommands.cpp
```

---

## Step 7: Tests

**Create `Tests/src/VersionTests.cpp`:**

```cpp
// Tests/src/VersionTests.cpp
// Chapter 73e: Versions and Tools — projects of other versions, the programs that a game needs, and the report.

#include <doctest.h>

#include <Core/ProjectList.h>
#include <Core/ProjectTemplates.h>
#include <Core/ProjectVersion.h>
#include <Core/SystemReport.h>
#include <Core/ToolCheck.h>

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/ProjectSettings.h>

#include <chrono>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

struct VersionFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheVersionTests";
	std::string File = Paths::ToUtf8((Folder / "pond/Pond.vizproject").generic_u8string());

	VersionFixture() { fs::remove_all(Folder); }
	~VersionFixture() { fs::remove_all(Folder); }

	void Write(const std::string& path, const std::string& text) const
	{
		fs::create_directories((Folder / path).parent_path());
		std::ofstream(Folder / path, std::ios::binary) << text;
	}
	std::string Read(const std::string& path) const
	{
		std::ifstream stream(Folder / path, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
};

// ----- Versions -----

TEST_CASE("Versions are compared as numbers")
{
	CHECK(CompareVersions("0.1", "0.1") == VersionFit::Same);
	CHECK(CompareVersions("0.1.7", "0.1") == VersionFit::Same);
	CHECK(CompareVersions("0.9", "0.10") == VersionFit::Older);
	CHECK(CompareVersions("0.10", "0.9") == VersionFit::Newer);
	CHECK(CompareVersions("1.0", "0.9") == VersionFit::Newer);
	CHECK(CompareVersions("", "0.1") == VersionFit::Older);
	CHECK(CompareVersions("abc", "0.1") == VersionFit::Older);
	CHECK(std::string(VP_ENGINE_VERSION).starts_with(GetEngineVersion() + "."));
}

TEST_CASE("The version is an entry of the project")
{
	ProjectSettings project;
	CHECK(ReadProject(R"({ "name": "Pond", "engine": "0.3" })", project) == "");
	CHECK(project.Engine == "0.3");
	CHECK(WriteProject("", project).find(R"("engine": "0.3")") != std::string::npos);
	project.Engine.clear();
	CHECK(WriteProject("", project).find("engine") == std::string::npos);
}

TEST_CASE_FIXTURE(VersionFixture, "An update changes only the versions")
{
	Write("pond/Pond.vizproject", R"({ "name": "Pond", "assets": "assets", "mine": 5 })");
	Write("pond/CMakeLists.txt", "project(Pond)\nfind_package( VizPsyche 1.0 REQUIRED)\nfind_package(Other 1.0)\n");
	REQUIRE(UpdateProject(File) == "");
	CHECK(ReadProjectVersion(File) == GetEngineVersion());
	CHECK(Read("pond/Pond.vizproject").find(R"("mine": 5)") != std::string::npos);
	CHECK(Read("pond/CMakeLists.txt") == "project(Pond)\nfind_package( VizPsyche REQUIRED)\nfind_package(Other 1.0)\n");
	CHECK_FALSE(fs::exists(Folder / "pond/CMakeLists.txt.new"));
}

TEST_CASE_FIXTURE(VersionFixture, "An update leaves other code alone")
{
	const std::string code = "find_package(VizPsyche REQUIRED)\n";
	Write("pond/Pond.vizproject", R"({ "name": "Pond", "assets": "assets" })");
	Write("pond/CMakeLists.txt", code);
	const auto before = fs::last_write_time(Folder / "pond/CMakeLists.txt");
	REQUIRE(UpdateProject(File) == "");
	CHECK(Read("pond/CMakeLists.txt") == code);
	CHECK(fs::last_write_time(Folder / "pond/CMakeLists.txt") == before);
}

TEST_CASE_FIXTURE(VersionFixture, "A damaged project is not updated")
{
	Write("pond/Pond.vizproject", "{ no JSON");
	CHECK(UpdateProject(File) != "");
	CHECK(Read("pond/Pond.vizproject") == "{ no JSON");
}

TEST_CASE_FIXTURE(VersionFixture, "The user is asked once about a newer project")
{
	Write("pond/Pond.vizproject", R"({ "name": "Pond", "assets": "assets", "engine": "99.1" })");
	ProjectList list(Folder / "projects.json");
	list.Add({ File });
	CHECK(list.NeedsAnswer(File));
	list.Accept(File, "99.1");
	ProjectList again(Folder / "projects.json");
	again.Load();
	CHECK_FALSE(again.NeedsAnswer(File));

	Write("pond/Pond.vizproject", R"({ "name": "Pond", "assets": "assets", "engine": "99.2" })");
	CHECK(again.NeedsAnswer(File));  // The answer was for another version
	Write("pond/Pond.vizproject", R"({ "name": "Pond", "assets": "assets" })");
	CHECK(again.NeedsAnswer(File));  // Older than ours, so it can be updated
	REQUIRE(UpdateProject(File) == "");
	CHECK_FALSE(again.NeedsAnswer(File));
}

TEST_CASE_FIXTURE(VersionFixture, "A new project has our version")
{
	Write("template/@CODE@.vizproject", R"({ "name": "@NAME@", "assets": "assets" })");
	Write("template/template.txt", "A pond");
	REQUIRE(MakeProject({ "Pond", "", Folder / "template" }, "Pond", Folder / "pond") == "");
	CHECK(ReadProjectVersion(File) == GetEngineVersion());
}

```

**Continue `Tests/src/VersionTests.cpp`:**

```cpp
// ----- Tools -----

TEST_CASE("The output of CMake says which tool is missing")
{
	const auto getState = [](int code, const std::string& text) { return ReadToolReport(code, text).State; };
	const ToolReport ready = ReadToolReport(0, "-- The CXX compiler\r\n-- TOOLS CMake 4.2.1, GNU 16.2.1\r\n-- Configuring done\r\n");
	CHECK(ready.State == ToolState::Ready);
	CHECK(ready.Text == "CMake 4.2.1, GNU 16.2.1");

	CHECK(getState(1, "CMake Error at CMakeLists.txt:1 (cmake_minimum_required):\n  CMake 3.21 or higher is required.  You are running version 3.16.3\n") == ToolState::OldCMake);
	CHECK(getState(1, "  No CMAKE_CXX_COMPILER could be found.\n") == ToolState::NoCompiler);
	CHECK(getState(1, "  The CMAKE_CXX_COMPILER:\n\n    g++\n\n  is not a full path and was not found in the\n  PATH.\n") == ToolState::NoCompiler);
	CHECK(getState(1, "  Generator\n\n    Visual Studio 17 2022\n\n  could not find any instance of Visual Studio.\n") == ToolState::NoCompiler);
	CHECK(getState(1, "something else") == ToolState::Failed);
	CHECK(getState(1, "-- TOOLS CMake 4.2.1, GNU 16.2.1\n") == ToolState::Failed);

	const ToolReport other = ReadToolReport(1, "  package:\n\n    This engine needs a game from the compiler GNU, version 11.4.0 or newer.\n    Yours is\n  Clang 21.1.0.  Choose another one with -DCMAKE_CXX_COMPILER=\n");
	CHECK(other.State == ToolState::OtherCompiler);
	CHECK(other.Text == "This engine needs a game from the compiler GNU, version 11.4.0 or newer. Yours is Clang 21.1.0.");
}

TEST_CASE("Each system has its command")
{
	CHECK(GetInstallCommand("NAME=\"Ubuntu\"\nID=ubuntu\nID_LIKE=debian\n").find("apt") != std::string::npos);
	CHECK(GetInstallCommand("ID=linuxmint\nID_LIKE=\"ubuntu debian\"").find("apt") != std::string::npos);
	CHECK(GetInstallCommand("ID=cachyos\nID_LIKE=arch\n").find("pacman") != std::string::npos);
	CHECK(GetInstallCommand("ID=\"rocky\"\nID_LIKE=\"rhel centos fedora\"\n").find("dnf") != std::string::npos);
	CHECK(GetInstallCommand("ID=\"opensuse-tumbleweed\"\nID_LIKE=\"opensuse suse\"\n").find("zypper") != std::string::npos);
	CHECK(GetInstallCommand("ID=nixos\nVERSION_ID=arch\n") == "");
	CHECK(GetInstallCommand("") == "");
}

TEST_CASE_FIXTURE(VersionFixture, "A check ends with an answer")
{
	Write("package/lib/cmake/VizPsyche/VizPsycheConfig.cmake", "set(VizPsyche_FOUND TRUE)\n");
	ToolCheck check(Folder / "tools", Folder / "package");
	check.Start({});
	for (int i = 0; i < 6000 && check.IsWorking(); i++)
	{
		check.Update();
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	}
	CAPTURE(check.Get().Output);
	CHECK(check.Get().State != ToolState::Checking);
#ifndef _WIN32
	CHECK(check.Get().State == ToolState::Ready);  // It has just built these tests
#endif

	ToolCheck none(Folder / "tools", {});
	none.Start({});
	CHECK(none.Get().State == ToolState::None);
}

```

The texts in "The output of CMake says which tool is missing" are messages of CMake. This is how you test for a computer without a compiler on one that has it.

**Continue `Tests/src/VersionTests.cpp`:**

```cpp
// ----- The report -----

TEST_CASE("The report has everything")
{
	const std::string report = GetSystemReport("Card 5", "OpenGL 4.6");
	for (const char* part : { VP_ENGINE_VERSION, "Card 5", "OpenGL 4.6", "System: " }) CHECK(report.find(part) != std::string::npos);
	CHECK_FALSE(GetSystemName().empty());
}

TEST_CASE("Licenses are divided at their names")
{
	const std::vector<License> licenses = SplitLicenses("Before\n\n========== A ==========\n\nOne\nTwo\n\n\n========== B, a part of A ==========\r\n\r\n================================================\r\nThree\r\n");
	REQUIRE(licenses.size() == 2);
	CHECK(licenses[0].Name == "A");
	CHECK(licenses[0].Text == "One\nTwo\n");
	CHECK(licenses[1].Name == "B, a part of A");
	CHECK(licenses[1].Text == "================================================\nThree\n");
	CHECK(SplitLicenses("").empty());
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/ProjectSettingsTests.cpp
     src/ExportTests.cpp
     src/PackTests.cpp
+    src/VersionTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure

# Linux
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
```

### Check it

1. **Start the editor without a project.** In the lower right corner stands "Looking for CMake and a compiler...", and after a moment the versions of both.
2. **Open a project that you made from a template before this chapter.** The editor asks:

   ![The question for an older project: Duck Pond was made for an older version of VizPsyche. This is version 0.1. Below it, the buttons Update and Open and Cancel](../images/73e-update.png)

   Click "Cancel" and look into its files: nothing has changed. Open it again and click "Update and Open". The project file has a new line `"engine": "0.1"`, `CMakeLists.txt` has no number any more, and the old one is in the trash.
3. **Close the project, and write `"engine": "7.0"` into its file.** Now the button is called "Open Anyway". Use it once, and the question does not come again. Then set the entry back to `0.1`.
4. **Hide your compiler.** On Linux, this gives the editor a `PATH` with only a few programs in it:

   ```text
   mkdir few
   ln -s $(command -v cmake) $(command -v make) $(command -v sh) few/
   PATH=$PWD/few build/bin/Editor --projects
   ```

   The box from the beginning of this chapter appears. Some Linux desktops need more programs to draw the frame of the window. Add a link for each one that the terminal names.
5. **Click "About".** In the editor, the window is in the menu Help:

   ![The About window with the version 0.1.0, the buttons The Book and Report a Problem, the system and the graphics card, and a list of licenses](../images/73e-about.png)

6. **On Windows, export a game.** Next to it are `msvcp140.dll`, `vcruntime140.dll` and some more.

---

## Limits of the Method

- **An update changes only versions.** As long as no format of ours changes, there is nothing else to do. The first version that changes one has to add its own step to `UpdateProject()`.
- **The update makes no copy of the project.** The question says so. Use Git.
- **The check knows the texts of CMake**, in English. Unknown ones end in "CMake cannot prepare a game".
- **The check does not build anything.** A compiler that is damaged in some other way is only noticed later.
- **Tried in part on Windows.** The engine was built with the compiler of Visual Studio 2022, version 17.14, and all tests and an export were run in Wine. The export had eight DLLs in it. The CMake inside of Visual Studio was only tried with a small program in the place of `vswhere.exe`. A real Windows was not tried.
- **Visual Studio 2022 before 17.14.** With 17.0, 17.4 and 17.8, EnTT does not compile. 17.9 to 17.13 were not tried.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| CMake finds no package "compatible with requested version 1.0" | A project from before this chapter | Open it in the editor, or remove the number |
| Version 0.10 counts as older than 0.9 | Compared as texts | `ToNumbers()` |
| "Check Again" says the same after you have installed a compiler | CMake remembers the old answer | Begin with an empty build folder |
| The missing compiler is not recognized, only sometimes | The message has a line break in another place | `JoinLines()` |
| The exported game ends at once on Windows and says nothing | The runtime of Visual C++ is missing | Look at the warnings of the export |
| `InstallRequiredSystemLibraries` fails | CMake runs on Linux and builds for Windows | `CMAKE_HOST_WIN32` |
| The report says "Windows 8" on Windows 11 | `GetVersionEx()` | `RtlGetVersion()` |

---

## Milestone

**Chapter 73e Complete — Versions and Tools**

At this point, your engine has:

**A version**, 0.1.0, which projects, CMake and the editor agree on.

**Projects that can grow old**, with one click to the new version.

**Games that also start on a Windows without Visual Studio.**

And your editor says at the start what is missing, not after the first project.

---

## Exercises

1. **All at once.** Add `Editor --update` with a project file, for people with twenty projects and a script. *Check:* on an older project it writes what it has changed and ends with 0. Run it again: it says that there is nothing to do, and the times of the files stay the same.
2. **The versions in the list.** Show the version of each project in the list, in the color for warnings if it is not ours. *Check:* write `"engine": "7.0"` into one of them. Only that one is colored.
3. **A better report.** In the list of projects, add the versions of CMake and the compiler to the text of the About window, from the last check. *Check:* click "About" while the check is still running. The report says that it is not known yet, and does not wait.

---

## What's Next

Your editor is ready for people who have not built it. Now they need a place to get it from.

**Chapter 73f: Release 0.1** turns the engine and the editor into a download for Windows and Linux.

> **Next:** [Chapter 73f: Release 0.1](73f_Release.md)

> **Previous:** [Chapter 73d: Pack Files](73d_PackFiles.md)

> **Index:** [Table of Contents](INDEX.md)
