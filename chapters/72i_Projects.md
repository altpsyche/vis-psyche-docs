\newpage

# Chapter 72i: Creating and Opening Projects

The editor starts with a list of your projects. A click opens one, and a few clicks make a new one from a template. Nobody types the path of a paths file any more.

---

## Introduction

This is how you open a project today:

```text
build/bin/Editor ../DuckDuckRun/build/DuckDuckRun.paths.json
```

You have to know what a paths file is, and where CMake has put it. If you start the editor with a double click, it opens the Sandbox. The installed editor of **Chapter 68** does not even do that. It writes an error into a log that you do not see, and ends.

A new project is worse. You need a folder, a `CMakeLists.txt`, a project file, a scene, an `input.json` and a file with `VP_GAME()`. You have made all of them once for DuckDuckRun (**Chapter 66f**). Probably you would copy them from there and delete the ducks.

**This chapter's solution** is a start screen: a window with all projects that the editor knows, and a button for a new one.

The difficult part is not the window. It is the word "open". The editor reads a lot at its start, and all of it belongs to one project: the input actions, the unsaved scene of a crash, the places in the asset browser. What happens to all that if somebody opens another project?

The idea to keep from this chapter:

> **One program shows one project. For another one, it starts again.**

---

## What We're Building

![The start screen lists five projects, each with a picture, its name, its file and the time when it was opened. Gems is at the top and has a star. Old Idea has a warning that it is not there any more](../images/72i-projects.png)

| Class / File | Description |
|---|---|
| **Paths** update | Opens a project without a paths file, or works without any project. |
| **ProjectList** | The projects that the editor knows, in a file of the user. |
| **ProjectTemplates** | Copies a folder with files, and puts the name of the project into them. |
| **Programs** | Starts another program, or this one again. |
| **FileDialog** update | Can choose a folder. |
| **StartScreen** | The window with the list. |
| **EditorApp**, **Main.cpp** update | The way from the list to a project, and back. |

---

## Background

### Why does it start again?

There are two ways to open another project. The first one is to close everything in the running program, and to open it again. Let us count what that would be. `EditorApp` has more than twenty members that know something about the open project: the selection, the history, the hidden entities, the pictures of assets, the thread that reads the folder, and so on. The engine has the assets, the actions and the game. Each of them would need a function that forgets everything, and each new member of a later chapter too. If one is forgotten, you see a duck of the last project in the next one, and nobody knows why.

The second way is to end the program and start it again. Then everything is new, without a line of code for it. It costs about as long as the start of the editor, and you do not open another project every minute.

Established engines do the same. The project manager of Godot starts the editor as another process for the project that you choose, and "Quit to Project List" in the editor starts the manager again. Unity Hub and the project browser of Unreal also start an editor for one project.

So our start screen is another `Application` (**Chapter 23**) in the same program:

```mermaid
flowchart LR
    A[Editor without a project] --> B[StartScreen]
    B -- starts Editor Gems.vizproject --> C[EditorApp]
    C -- starts Editor --projects --> B
```

### What does a program need to know?

A paths file names three things (**Chapter 66d**):

| Entry | Who knows it without a paths file? |
|---|---|
| `project` | The user, with a click |
| `engine` | The editor itself. In a build folder, `Editor.paths.json` is next to it. An installed editor is in `bin`, and the shaders are in `../share/vizpsyche/resources` |
| `library` | Nobody. Only the build of the game knows where the library will be |

The first two are enough to open a project. Without the library, the components of the game are unknown. But a scene keeps the values of components that nobody has registered (**Chapter 58**), so nothing is lost. For editing the behaviours of a game, a paths file is still the way.

### What is a template?

We could write a function that makes the files of a new project, with their contents as long texts in C++. Each change of a template would then need a new build of the editor, and nobody could add one.

A folder is better. It contains the files of a finished project, with two placeholders:

| Placeholder | "My 2nd Game" gives | For |
|---|---|---|
| `@NAME@` | `My 2nd Game` | The window, the list, the folder |
| `@CODE@` | `My2ndGame` | CMake and file names. Letters and digits only |

They can be in the text of a file, and also in its name. Everything else is copied as it is.

---

## Step 1: A Project Without a Paths File

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff
 		 * @return What went wrong, or an empty text
 		 */
 		static std::string Init(std::filesystem::path file = {});
+
+		// Chapter 72i
+		/**
+		 * Without a paths file, for a program that knows where the engine is.
+		 * @param projectFile Such as "/home/me/Game/Game.vizproject". Empty: no project, and nothing is in "assets/..."
+		 * @return What went wrong, or an empty text
+		 */
+		static std::string OpenProject(const std::filesystem::path& projectFile, const std::filesystem::path& resources);
+
+		/** The name in a project file, without opening it. Empty if it is none. */
+		static std::string ReadProjectName(const std::filesystem::path& projectFile);
+
+		/** The program itself. The working directory says nothing about where it is. */
+		static std::filesystem::path GetProgramFile();

 		/**
 		 * The file on the disk for a path such as "assets/Duck.glb". An absolute path stays as it is.
...
 		static std::string s_ProjectName;
 		static std::string s_StartScene;
 		static std::filesystem::path s_GameLibrary;
-		static std::string s_ProgramName;
 		static std::string s_UserFolder;  // Empty: the name of the project
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 	std::string Paths::s_ProjectName;
 	std::string Paths::s_StartScene;
 	fs::path Paths::s_GameLibrary;
-	std::string Paths::s_ProgramName;
 	std::string Paths::s_UserFolder;

 	// JSON files and our source code are UTF-8. A path made from a std::string is not, on Windows
...
 		return fs::path(std::u8string(text.begin(), text.end()));
 	}

-	// The program itself. The working directory says nothing about where it is
-	static fs::path GetProgramFile()
+	fs::path Paths::GetProgramFile()
 	{
 #ifdef _WIN32
 		std::wstring name(32767, L'\0');  // The longest path that Windows allows
...

 	std::string Paths::Init(fs::path file)
 	{
-		const fs::path program = GetProgramFile();
-		s_ProgramName = ToUtf8(program.stem());
 		if (file.empty())
-			file = program.parent_path() / FromUtf8(s_ProgramName + ".paths.json");
+			file = GetProgramFile().replace_extension(".paths.json");

 		// The paths file: where is the engine, where is the project, where is the code of the game?
 		// Relative paths start at the file. An absolute path replaces everything before the slash
 		json paths;
 		std::string error = ReadObject(file, paths);
+		if (error.empty())
+			error = OpenProject(file.parent_path() / FromUtf8(ReadText(paths, "project")), file.parent_path() / FromUtf8(ReadText(paths, "engine")));
 		if (!error.empty())
 			return error;
-		s_Resources = file.parent_path() / FromUtf8(ReadText(paths, "engine"));
-		const fs::path projectFile = file.parent_path() / FromUtf8(ReadText(paths, "project"));
 		const std::string library = ReadText(paths, "library");  // Chapter 66d
 		s_GameLibrary = library.empty() ? fs::path() : file.parent_path() / FromUtf8(library);
+		return "";
+	}
+
+	std::string Paths::OpenProject(const fs::path& projectFile, const fs::path& resources)
+	{
+		s_Resources = resources;
+		s_Assets = s_ProjectFile = s_GameLibrary = fs::path();
+		s_ProjectName = s_StartScene = "";

 		std::error_code ignored;
 		if (!fs::is_directory(s_Resources / "shaders", ignored))
 			return "No shaders of the engine in " + ToUtf8(s_Resources);
+		if (projectFile.empty())
+			return "";

 		// The project file: its name, its assets and its first scene
 		json project;
-		error = ReadObject(projectFile, project);
+		const std::string error = ReadObject(projectFile, project);
 		if (!error.empty())
 			return error;
 		const std::string name = ReadText(project, "name");
 		if (!IsFolderName(name))
 			return "\"" + name + "\" cannot be the name of a project, see " + ToUtf8(projectFile);
 		s_ProjectName = name;
-		s_Assets = projectFile.parent_path() / FromUtf8(ReadText(project, "assets"));
+		s_ProjectFile = fs::absolute(projectFile).lexically_normal();  // Chapter 72d
+		s_Assets = s_ProjectFile.parent_path() / FromUtf8(ReadText(project, "assets"));
 		s_StartScene = ReadText(project, "startScene");  // Chapter 65
-		s_ProjectFile = projectFile.lexically_normal();  // Chapter 72d

 		return "";
+	}
+
+	std::string Paths::ReadProjectName(const fs::path& projectFile)
+	{
+		json project;
+		if (!ReadObject(projectFile, project).empty())
+			return "";
+		const std::string name = ReadText(project, "name");
+		return IsFolderName(name) ? name : "";
 	}


...

 		VP_CORE_ASSERT(!s_Resources.empty(), "Paths::Init() must run first");
 		const fs::path& root = *clean.begin() == "resources" ? s_Resources : s_Assets;
+		if (root.empty())
+			return {};  // No project is open (Chapter 72i)
 		return (root / clean.lexically_relative(*clean.begin())).lexically_normal();
 	}

...
 		std::error_code ignored;
 		folder = folder / "VizPsyche" / FromUtf8(name);
 		fs::create_directories(folder, ignored);
-		return fs::is_directory(folder, ignored) ? folder / FromUtf8(s_ProgramName + ending) : fs::path();
+		return fs::is_directory(folder, ignored) ? folder / FromUtf8(ToUtf8(GetProgramFile().stem()) + ending) : fs::path();
 	}

 	std::string Paths::ToUtf8(const fs::path& path)
```

- **`Init()` was two functions in one.** Its second half did not need the paths file, only two paths. This half is `OpenProject()` now.
- **No project is a valid state.** Then only `resources/` has a meaning. `Resolve("assets/a.png")` returns an empty path. Without this check, it would be `a.png` in the folder where the program was started.
- **`OpenProject()` first forgets the last project.** `Main.cpp` calls it several times, as you will see.
- **The path of the project becomes absolute.** The user can write `Editor .`, and the list needs a path that is still right tomorrow.
- **The name of the program** was remembered by `Init()`, and `GetUserFile()` used it. Now somebody can ask for a user file without `Init()`, so we ask the system each time.

---

## Step 2: The List of Projects

**Create `Editor/src/Core/ProjectList.h`:**

```cpp
// Editor/src/Core/ProjectList.h
// Chapter 72i: Creating and Opening Projects — the projects that this computer knows.

#pragma once

#include <VizEngine/Core/FieldFile.h>

#include <atomic>
#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	struct KnownProject
	{
		std::string File;    // Complete, with / on every system
		std::string Name;    // The last one that we have read, if the file is gone
		std::string Opened;  // Such as "2026-12-30 14:05", so the order of the text is the one of the time. Empty: never
		bool IsStarred = false;
		bool IsMissing = false;
	};

	struct ProjectOptions
	{
		enum OrderChoice { ByTime, ByName, ByFolder };
		int Order = ByTime;
		bool OpenLast = false;  // At the start of the editor, instead of the list
		std::string Folder;     // For new projects. Empty: one in the home folder
	};

	/** One file in the folder of the user. Another editor can change it, so each change begins with reading it again. */
	class ProjectList
	{
	public:
		ProjectOptions Options;

		explicit ProjectList(std::filesystem::path file) : m_File(std::move(file)) {}

		void Load();
		void Save();  // After a change of the options

		/** Those with a star first, then in the order of the options. */
		const std::vector<KnownProject>& Get() const { return m_Projects; }

		void Add(const std::vector<std::string>& files);
		void NoteOpened(const std::string& file);
		void SwitchStar(const std::string& file);

		/** Only from the list. The files stay where they are. */
		void Remove(const std::string& file);
		void RemoveMissing();

		/** The last one that was open, if it is still there. */
		std::string GetLast() const;

	private:
		KnownProject& FindOrAdd(const std::string& file);
		void Sort();

		std::filesystem::path m_File;
		std::vector<KnownProject> m_Projects;
	};

	/** @param path A project file, or a folder that contains one. @return Complete. Empty if there is none */
	std::string FindProjectFile(const std::filesystem::path& path);

	/** All projects below a folder. Can run in any thread, and ends early if somebody sets the flag. */
	std::vector<std::string> SearchProjects(const std::filesystem::path& folder, const std::atomic<bool>& isStopped);
}
```

**Create `Editor/src/Core/ProjectList.cpp`:**

```cpp
// Editor/src/Core/ProjectList.cpp

#include "ProjectList.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <ctime>
#include <tuple>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static constexpr const char* s_Ending = ".vizproject";

	// A FieldFile knows lists of texts, but no lists of structs
	struct SavedProjects
	{
		std::vector<std::string> Files;
		std::vector<std::string> Names;   // In the same order
		std::vector<std::string> Opened;
		std::vector<std::string> Stars;   // Files
	};

	static void Describe(VizEngine::FieldFile& file, SavedProjects& saved, ProjectOptions& options)
	{
		file.AddGroup("Projects", saved)
			.Field("Files", &SavedProjects::Files)
			.Field("Names", &SavedProjects::Names)
			.Field("Opened", &SavedProjects::Opened)
			.Field("Stars", &SavedProjects::Stars);
		file.AddGroup("Options", options)
			.Choice("Order", &ProjectOptions::Order, { "Time", "Name", "Folder" })
			.Field("Open the Last One", &ProjectOptions::OpenLast)
			.Field("Folder", &ProjectOptions::Folder);
	}

	void ProjectList::Load()
	{
		SavedProjects saved;
		VizEngine::FieldFile file(m_File);
		Describe(file, saved, Options);
		file.Read();
		saved.Names.resize(saved.Files.size());
		saved.Opened.resize(saved.Files.size());

		m_Projects.clear();
		for (size_t i = 0; i < saved.Files.size(); i++)
		{
			KnownProject& project = FindOrAdd(saved.Files[i]);
			if (project.IsMissing) project.Name = saved.Names[i];
			project.Opened = saved.Opened[i];
			project.IsStarred = std::find(saved.Stars.begin(), saved.Stars.end(), saved.Files[i]) != saved.Stars.end();
		}
		Sort();
	}

	void ProjectList::Save()
	{
		Sort();
		SavedProjects saved;
		for (const KnownProject& project : m_Projects)
		{
			saved.Files.push_back(project.File);
			saved.Names.push_back(project.Name);
			saved.Opened.push_back(project.Opened);
			if (project.IsStarred) saved.Stars.push_back(project.File);
		}
		VizEngine::FieldFile file(m_File);
		Describe(file, saved, Options);
		file.Save();
	}

	KnownProject& ProjectList::FindOrAdd(const std::string& file)
	{
		const auto found = std::find_if(m_Projects.begin(), m_Projects.end(), [&](const KnownProject& project) { return project.File == file; });
		if (found != m_Projects.end()) return *found;
		const std::string name = Paths::ReadProjectName(Paths::Resolve(file));
		return m_Projects.emplace_back(KnownProject{ file, name, "", false, name.empty() });
	}

	void ProjectList::Sort()
	{
		std::sort(m_Projects.begin(), m_Projects.end(), [this](const KnownProject& a, const KnownProject& b)
		{
			if (a.IsStarred != b.IsStarred) return a.IsStarred;
			if (Options.Order == ProjectOptions::ByTime && a.Opened != b.Opened) return a.Opened > b.Opened;
			if (Options.Order == ProjectOptions::ByFolder) return a.File < b.File;
			return std::tie(a.Name, a.File) < std::tie(b.Name, b.File);
		});
	}

	void ProjectList::Add(const std::vector<std::string>& files)
	{
		Load();
		for (const std::string& file : files) FindOrAdd(file);
		Save();
	}

	void ProjectList::NoteOpened(const std::string& file)
	{
		Load();
		const std::time_t now = std::time(nullptr);
		char text[32] = "";
		std::strftime(text, sizeof(text), "%Y-%m-%d %H:%M", std::localtime(&now));
		FindOrAdd(file).Opened = text;
		Save();
	}

	void ProjectList::SwitchStar(const std::string& file)
	{
		Load();
		KnownProject& project = FindOrAdd(file);
		project.IsStarred = !project.IsStarred;
		Save();
	}

	void ProjectList::Remove(const std::string& file)
	{
		Load();
		std::erase_if(m_Projects, [&](const KnownProject& project) { return project.File == file; });
		Save();
	}

	void ProjectList::RemoveMissing()
	{
		Load();
		std::erase_if(m_Projects, [](const KnownProject& project) { return project.IsMissing; });
		Save();
	}

	std::string ProjectList::GetLast() const
	{
		const KnownProject* last = nullptr;
		for (const KnownProject& project : m_Projects)
			if (!project.IsMissing && !project.Opened.empty() && (!last || project.Opened > last->Opened)) last = &project;
		return last ? last->File : "";
	}

	std::string FindProjectFile(const fs::path& path)
	{
		std::error_code error;
		fs::path found;
		if (fs::is_regular_file(path, error) && path.extension() == s_Ending)
			found = path;
		for (fs::directory_iterator i(path, error), end; !error && i != end; i.increment(error))
			if (i->path().extension() == s_Ending && (found.empty() || i->path() < found)) found = i->path();
		return found.empty() ? "" : Paths::Clean(Paths::ToUtf8(fs::absolute(found, error)));
	}

	std::vector<std::string> SearchProjects(const fs::path& folder, const std::atomic<bool>& isStopped)
	{
		std::vector<std::string> files;
		std::error_code error;
		fs::recursive_directory_iterator i(folder, fs::directory_options::skip_permission_denied, error);
		for (const fs::recursive_directory_iterator end; !error && i != end && !isStopped; i.increment(error))
		{
			// Nobody keeps a project in there, and these can have a hundred thousand files
			std::error_code unknown;
			const std::string name = Paths::ToUtf8(i->path().filename());
			if (i->is_directory(unknown))
			{
				if (name.starts_with('.') || name == "build" || name == "node_modules" || i.depth() >= 8) i.disable_recursion_pending();
			}
			else if (i->path().extension() == s_Ending && !Paths::ReadProjectName(i->path()).empty())
				files.push_back(Paths::Clean(Paths::ToUtf8(fs::absolute(i->path(), unknown))));
		}
		std::sort(files.begin(), files.end());
		return files;
	}
}
```

- **Each change begins with `Load()`.** Two editors can be open at the same time. If each of them wrote the list that it has read at its start, the second one would delete what the first one has added.
- **The name comes from the project file**, so a new name is in the list at once. The saved name is only for projects that are gone.
- **The time is text**, with the year first. Then the order of the text is the order of time, and we can show it as it is.
- **`FieldFile` has no lists of structs** (**Chapter 67c**), so there are three lists in the same order. The stars are a list of files.
- **`SearchProjects()` stops at eight folders deep**, and leaves out `build`, `node_modules` and everything that begins with a dot. It still can take seconds on a large disk, so it runs in a thread and looks at a flag.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/PlayMode.h
     src/Core/Previews.cpp
     src/Core/Previews.h
+    src/Core/ProjectList.cpp
+    src/Core/ProjectList.h
     src/Core/Recovery.cpp
     src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
```

---

## Step 3: Templates

**Create `Editor/src/Core/ProjectTemplates.h`:**

```cpp
// Editor/src/Core/ProjectTemplates.h
// Chapter 72i: Creating and Opening Projects — folders with files that a new project begins with.

#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	struct ProjectTemplate
	{
		std::string Name;         // Of its folder
		std::string Description;  // The text of its file "template.txt", which is not copied
		std::filesystem::path Folder;
	};

	/** @param folders Such as the ones of the engine and of the user. One that does not exist has no templates */
	std::vector<ProjectTemplate> ListTemplates(const std::vector<std::filesystem::path>& folders);

	/** A name for CMake and C++: "My 2nd Game" gives "My2ndGame". */
	std::string GetCodeName(const std::string& name);

	/** @param folder The new one, for the project alone. @return What is wrong, or an empty text */
	std::string CheckNewProject(const std::string& name, const std::filesystem::path& folder);

	/**
	 * Copies the files. In their names and in their text, @NAME@ becomes the name of the project, and @CODE@ the one for the code.
	 * @return What went wrong, or an empty text. Then nothing is left of the new project
	 */
	std::string MakeProject(const ProjectTemplate& source, const std::string& name, const std::filesystem::path& folder);
}
```

**Create `Editor/src/Core/ProjectTemplates.cpp`:**

```cpp
// Editor/src/Core/ProjectTemplates.cpp

#include "ProjectTemplates.h"
#include "FileChanges.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <fstream>
#include <iterator>
#include <system_error>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static constexpr const char* s_About = "template.txt";

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}

	std::vector<ProjectTemplate> ListTemplates(const std::vector<fs::path>& folders)
	{
		std::vector<ProjectTemplate> templates;
		for (const fs::path& folder : folders)
		{
			const auto first = static_cast<std::ptrdiff_t>(templates.size());
			std::error_code error;
			for (fs::directory_iterator i(folder, error), end; !error && i != end; i.increment(error))
			{
				std::string about = ReadText(i->path() / s_About);
				while (about.ends_with('\n') || about.ends_with('\r')) about.pop_back();
				if (!about.empty()) templates.push_back({ Paths::ToUtf8(i->path().filename()), about, i->path() });
			}
			std::sort(templates.begin() + first, templates.end(), [](const ProjectTemplate& a, const ProjectTemplate& b) { return a.Name < b.Name; });
		}
		return templates;
	}

	std::string GetCodeName(const std::string& name)
	{
		std::string code;
		for (const char c : name)
			if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')) code += c;
		return code.empty() || (code[0] >= '0' && code[0] <= '9') ? "Game" + code : code;
	}

	std::string CheckNewProject(const std::string& name, const fs::path& folder)
	{
		if (const std::string fault = CheckFileName(name); !fault.empty()) return fault;
		std::error_code error;
		if (!folder.is_absolute()) return "The place needs a complete path";
		if (fs::exists(folder, error) && !fs::is_directory(folder, error)) return "There is a file with this name";
		if (fs::exists(folder, error) && !fs::is_empty(folder, error)) return "This folder has files already";
		return "";
	}

	static void Fill(std::string& text, const std::string& from, const std::string& to)
	{
		for (size_t place = text.find(from); place != std::string::npos; place = text.find(from, place + to.size()))
			text.replace(place, from.size(), to);
	}

	std::string MakeProject(const ProjectTemplate& source, const std::string& name, const fs::path& folder)
	{
		if (const std::string fault = CheckNewProject(name, folder); !fault.empty()) return fault;
		const auto fill = [&](std::string text)
		{
			Fill(text, "@NAME@", name);
			Fill(text, "@CODE@", GetCodeName(name));
			return text;
		};

		std::error_code error;
		const bool wasThere = fs::exists(folder, error);
		std::string fault;
		try
		{
			fs::create_directories(folder);
			for (const fs::directory_entry& entry : fs::recursive_directory_iterator(source.Folder))
			{
				const std::string path = fill(Paths::ToUtf8(fs::relative(entry.path(), source.Folder)));
				const fs::path target = folder / fs::path(std::u8string(path.begin(), path.end()));
				if (path == s_About) continue;
				if (entry.is_directory())
				{
					fs::create_directories(target);
					continue;
				}
				// A picture can contain any bytes, and also one that is 0
				const std::string text = ReadText(entry.path());
				std::ofstream stream(target, std::ios::binary);
				stream << (text.find('\0') == std::string::npos ? fill(text) : text);
				if (!stream.flush()) fault = Paths::ToUtf8(target) + " cannot be written";
			}
		}
		catch (const fs::filesystem_error& failure) { fault = failure.what(); }
		if (fault.empty()) return "";

		// Everything in there is from us. The folder was empty, see CheckNewProject()
		for (fs::directory_iterator i(folder, error), end; !error && i != end; i.increment(error))
		{
			std::error_code ignored;
			fs::remove_all(i->path(), ignored);
		}
		if (!wasThere) fs::remove(folder, error);
		return fault;
	}
}
```

- **We never write into a folder that has files.** `CheckNewProject()` refuses it. This is also what makes the end of `MakeProject()` safe: if something goes wrong, all files in the folder are ours, and can be deleted again.
- **A file with a zero byte is no text.** A picture could contain the bytes of `@NAME@` by accident. That is very unlikely, but a broken picture would be very hard to explain.
- **`GetCodeName()` keeps only what every compiler accepts.** A name of a target in CMake cannot have a space, and "2048" cannot be the name of a class.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Previews.h
     src/Core/ProjectList.cpp
     src/Core/ProjectList.h
+    src/Core/ProjectTemplates.cpp
+    src/Core/ProjectTemplates.h
     src/Core/Recovery.cpp
     src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
```

### The empty project

Six files and a description. It is the smallest project that you can open:

**Create `VizEngine/src/resources/editor/templates/Empty/template.txt`:**

```text
A sky, a sun and a camera, and a file for your code.
```

**Create `VizEngine/src/resources/editor/templates/Empty/@CODE@.vizproject`:**

```json
{
  "name": "@NAME@",
  "assets": "assets",
  "startScene": "assets/scenes/main.scene"
}
```

**Create `VizEngine/src/resources/editor/templates/Empty/.gitignore`:**

```text
build/
```

**Create `VizEngine/src/resources/editor/templates/Empty/CMakeLists.txt`:**

```cmake
cmake_minimum_required(VERSION 3.21)
project(@CODE@ LANGUAGES CXX)

# Say once where the engine is: cmake -S . -B build -DCMAKE_PREFIX_PATH=<folder of the engine>
find_package(VizPsyche 1.0 REQUIRED)

# Add your other .cpp files at the end
vizpsyche_add_game(@CODE@ @CODE@.vizproject src/@CODE@.cpp)
```

This is the game for the installed engine from **Chapter 68**.

**Create `VizEngine/src/resources/editor/templates/Empty/src/@CODE@.cpp`:**

```cpp
// @NAME@

#include <VizEngine/Game.h>

using namespace VizEngine;

// A component with functions. Its field is in the inspector, and in the scene file
struct Turner : Behaviour
{
	float Speed = 90.0f;  // Degrees per second

	void OnUpdate(float deltaTime) override { Get<Transform>().Rotation.y += glm::radians(Speed) * deltaTime; }
};

VP_GAME(SceneRuntime&)
{
	ComponentRegistry::Register<Turner>("Turner").Field("Speed", &Turner::Speed);
}
```

A new user looks into this file first. So it is not empty, but shows the shortest useful behaviour.

**Create `VizEngine/src/resources/editor/templates/Empty/assets/input.json`:**

```json
{
}
```

**Create `VizEngine/src/resources/editor/templates/Empty/assets/scenes/main.scene`:**

```json
{
  "Version": 2,
  "Camera": "72900000-0000-4000-8000-000000000003",
  "Materials": [],
  "Entities": [
    {
      "ID": "72900000-0000-4000-8000-000000000001",
      "Components": {
        "Name": { "Value": "Sky" },
        "Environment": { "IBLIntensity": 1.0 },
        "Atmosphere": {},
        "PostProcessing": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000002",
      "Components": {
        "Name": { "Value": "Sun" },
        "DirectionalLight": { "Direction": [ -0.5, -0.7, 0.5 ], "Diffuse": [ 4.0, 3.9, 3.7 ] }
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000003",
      "Components": {
        "Name": { "Value": "Camera" },
        "Transform": { "Position": [ 0.0, 1.7, -8.0 ] },
        "CameraLens": {}
      }
    }
  ]
}
```

### The first game

An empty project does not show how anything is done. The second template is a small game: a ball collects gems. It uses only shapes of the engine, so it has no models and no licenses.

**Create `VizEngine/src/resources/editor/templates/First Game/template.txt`:**

```text
A ball collects gems. Small enough to read it in five minutes.
```

**Create `VizEngine/src/resources/editor/templates/First Game/@CODE@.vizproject`:**

```json
{
  "name": "@NAME@",
  "assets": "assets",
  "startScene": "assets/scenes/main.scene"
}
```

**Create `VizEngine/src/resources/editor/templates/First Game/.gitignore`:**

```text
build/
```

**Create `VizEngine/src/resources/editor/templates/First Game/CMakeLists.txt`:**

```cmake
cmake_minimum_required(VERSION 3.21)
project(@CODE@ LANGUAGES CXX)

# Say once where the engine is: cmake -S . -B build -DCMAKE_PREFIX_PATH=<folder of the engine>
find_package(VizPsyche 1.0 REQUIRED)

# Add your other .cpp files at the end
vizpsyche_add_game(@CODE@ @CODE@.vizproject src/@CODE@.cpp)
```

**Create `VizEngine/src/resources/editor/templates/First Game/src/@CODE@.cpp`:**

```cpp
// @NAME@: a ball collects gems. Move it with W A S D, the arrow keys or a gamepad.

#include <VizEngine/Game.h>

using namespace VizEngine;

struct Ball : Behaviour
{
	float Speed = 6.0f;  // Meters per second
	float Limit = 9.0f;  // The floor ends there

	void OnFixedUpdate(float step) override
	{
		// The camera looks along +z, so the right side of the picture is -x
		const glm::vec2 wish = Engine::Get().GetActions().GetVector("Move");
		glm::vec3& position = Get<Transform>().Position;
		position += glm::vec3(-wish.x, 0.0f, wish.y) * Speed * step;
		position.x = glm::clamp(position.x, -Limit, Limit);
		position.z = glm::clamp(position.z, -Limit, Limit);
	}
};

struct Gem : Behaviour
{
	float Reach = 0.9f;  // How near the ball has to come
	float Turn = 120.0f;  // Degrees per second

	void OnUpdate(float deltaTime) override
	{
		Transform& transform = Get<Transform>();
		transform.Rotation.y += glm::radians(Turn) * deltaTime;
		for (const auto [entity, ball, place] : GetScene().GetRegistry().view<Ball, Transform>().each())
		{
			if (glm::distance(place.Position, transform.Position) > Reach) continue;
			VP_INFO("Collected a gem");
			GetScene().Remove(GetEntity());  // At the end of the frame
			return;
		}
	}
};

// For the camera: stays as far away from the ball as it is at the start
struct Follow : Behaviour
{
	float Speed = 4.0f;

	void OnStart() override { m_Offset = Get<Transform>().Position - FindBall(); }
	void OnUpdate(float deltaTime) override
	{
		glm::vec3& position = Get<Transform>().Position;
		position += (FindBall() + m_Offset - position) * glm::min(Speed * deltaTime, 1.0f);
	}

private:
	glm::vec3 FindBall() const
	{
		for (const auto [entity, ball, place] : GetScene().GetRegistry().view<Ball, Transform>().each()) return place.Position;
		return glm::vec3(0.0f);
	}

	glm::vec3 m_Offset = glm::vec3(0.0f);
};

VP_GAME(SceneRuntime&)
{
	ComponentRegistry::Register<Ball>("Ball").Field("Speed", &Ball::Speed).Field("Limit", &Ball::Limit);
	ComponentRegistry::Register<Gem>("Gem").Field("Reach", &Gem::Reach).Field("Turn", &Gem::Turn);
	ComponentRegistry::Register<Follow>("Follow").Field("Speed", &Follow::Speed);
}
```

Three behaviours, and each one shows something else:

- **`Ball`** reads an input action (**Chapter 64**) in `OnFixedUpdate()`, so it has the same speed on every computer (**Chapter 63b**). `SmoothMotion` in the scene hides the steps.
- **`Gem`** looks for other entities, and removes itself. `return` comes after `Remove()`, because nothing is left to do.
- **`Follow`** reads a place in `OnStart()`. So you can move the camera in the editor, and the game keeps the distance that you have chosen.

**Create `VizEngine/src/resources/editor/templates/First Game/assets/input.json`:**

```json
{
  "Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, { "up": "Up", "down": "Down", "left": "Left", "right": "Right" }, "LeftStick" ] }
}
```

**Create `VizEngine/src/resources/editor/templates/First Game/assets/materials/ball.material`:**

```json
{
  "baseColor": [0.85, 0.12, 0.08, 1.0],
  "metallic": 0.0,
  "roughness": 0.25
}
```

**Create `VizEngine/src/resources/editor/templates/First Game/assets/materials/floor.material`:**

```json
{
  "baseColor": [0.32, 0.36, 0.42, 1.0],
  "metallic": 0.0,
  "roughness": 0.8
}
```

**Create `VizEngine/src/resources/editor/templates/First Game/assets/materials/gem.material`:**

```json
{
  "baseColor": [1.0, 0.72, 0.2, 1.0],
  "metallic": 1.0,
  "roughness": 0.3
}
```

**Create `VizEngine/src/resources/editor/templates/First Game/assets/scenes/main.scene`:**

```json
{
  "Version": 2,
  "Camera": "72900000-0000-4000-8000-000000000003",
  "Materials": [],
  "Entities": [
    {
      "ID": "72900000-0000-4000-8000-000000000001",
      "Components": {
        "Name": { "Value": "Sky" },
        "Environment": { "IBLIntensity": 1.0 },
        "Atmosphere": {},
        "PostProcessing": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000002",
      "Components": {
        "Name": { "Value": "Sun" },
        "DirectionalLight": { "Direction": [ -0.5, -0.7, 0.5 ], "Diffuse": [ 4.0, 3.9, 3.7 ] }
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000003",
      "Components": {
        "Name": { "Value": "Camera" },
        "Transform": { "Position": [ 0.0, 9.0, -13.0 ], "Rotation": [ 38.0, 0.0, 0.0 ] },
        "CameraLens": {},
        "Follow": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000004",
      "Components": {
        "Name": { "Value": "Floor" },
        "Transform": {},
        "MeshRenderer": { "Mesh": "builtin/plane/20", "Material": "assets/materials/floor.material" }
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000005",
      "Components": {
        "Name": { "Value": "Ball" },
        "Transform": { "Position": [ 0.0, 0.5, -5.0 ], "Scale": [ 0.5, 0.5, 0.5 ] },
        "MeshRenderer": { "Mesh": "builtin/sphere", "Material": "assets/materials/ball.material" },
        "SmoothMotion": {},
        "Ball": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000011",
      "Components": {
        "Name": { "Value": "Gem 1" },
        "Transform": { "Position": [ -6.0, 0.6, -2.0 ], "Scale": [ 0.6, 0.6, 0.6 ] },
        "MeshRenderer": { "Mesh": "builtin/pyramid", "Material": "assets/materials/gem.material" },
        "Gem": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000012",
      "Components": {
        "Name": { "Value": "Gem 2" },
        "Transform": { "Position": [ 5.0, 0.6, -3.0 ], "Scale": [ 0.6, 0.6, 0.6 ] },
        "MeshRenderer": { "Mesh": "builtin/pyramid", "Material": "assets/materials/gem.material" },
        "Gem": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000013",
      "Components": {
        "Name": { "Value": "Gem 3" },
        "Transform": { "Position": [ 0.0, 0.6, 1.0 ], "Scale": [ 0.6, 0.6, 0.6 ] },
        "MeshRenderer": { "Mesh": "builtin/pyramid", "Material": "assets/materials/gem.material" },
        "Gem": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000014",
      "Components": {
        "Name": { "Value": "Gem 4" },
        "Transform": { "Position": [ -4.0, 0.6, 5.0 ], "Scale": [ 0.6, 0.6, 0.6 ] },
        "MeshRenderer": { "Mesh": "builtin/pyramid", "Material": "assets/materials/gem.material" },
        "Gem": {}
      }
    },
    {
      "ID": "72900000-0000-4000-8000-000000000015",
      "Components": {
        "Name": { "Value": "Gem 5" },
        "Transform": { "Position": [ 6.0, 0.6, 4.0 ], "Scale": [ 0.6, 0.6, 0.6 ] },
        "MeshRenderer": { "Mesh": "builtin/pyramid", "Material": "assets/materials/gem.material" },
        "Gem": {}
      }
    }
  ]
}
```

The IDs are fixed, and every new project gets the same ones. That is no problem. An ID only has to be different from the others in its scene (**Chapter 58**).

---

## Step 4: Starting a Program

**Create `Editor/src/Core/Programs.h`:**

```cpp
// Editor/src/Core/Programs.h
// Chapter 72i: Creating and Opening Projects — starts other programs, and this one again.

#pragma once

#include <string>
#include <vector>

namespace Editor
{
	/**
	 * The program goes its own way: it does not end with ours, and nobody waits for it.
	 * @param command The program and its arguments, in UTF-8. Without a path, the system looks for it
	 * @return False if there is no such program
	 */
	bool StartProgram(const std::vector<std::string>& command);
}
```

**Create `Editor/src/Core/Programs.cpp`:**

```cpp
// Editor/src/Core/Programs.cpp

#include "Programs.h"

#include <filesystem>

#ifdef _WIN32
	#include <windows.h>
#else
	#include <fcntl.h>
	#include <sys/wait.h>
	#include <unistd.h>
#endif

namespace Editor
{
#ifdef _WIN32
	// Windows gives a program one text, and each program divides it itself. These are the rules that almost all of them use:
	// quotes around an argument, and before a quote, each \ and the quote itself get another \ in front
	static std::wstring JoinCommand(const std::vector<std::string>& command)
	{
		std::wstring line;
		for (const std::string& argument : command)
		{
			if (!line.empty()) line += L' ';
			line += L'"';
			size_t slashes = 0;
			for (const wchar_t c : std::filesystem::path(std::u8string(argument.begin(), argument.end())).wstring())
			{
				if (c == L'"') line.append(slashes + 1, L'\\');
				slashes = c == L'\\' ? slashes + 1 : 0;
				line += c;
			}
			line.append(slashes, L'\\');
			line += L'"';
		}
		return line;
	}

	bool StartProgram(const std::vector<std::string>& command)
	{
		std::wstring line = JoinCommand(command);  // Windows wants to write into it
		STARTUPINFOW start = { sizeof(start) };
		PROCESS_INFORMATION process = {};
		if (!CreateProcessW(nullptr, line.data(), nullptr, nullptr, FALSE, 0, nullptr, nullptr, &start, &process)) return false;
		CloseHandle(process.hThread);
		CloseHandle(process.hProcess);
		return true;
	}
#else
	// Before fork(), because a child must not ask for memory if another thread was asking at that moment
	static std::vector<char*> GetArguments(const std::vector<std::string>& command)
	{
		std::vector<char*> arguments;
		for (const std::string& argument : command) arguments.push_back(const_cast<char*>(argument.c_str()));
		arguments.push_back(nullptr);
		return arguments;
	}

	bool StartProgram(const std::vector<std::string>& command)
	{
		// The new program closes its end by itself. Only if it does not start, a letter comes through
		int ends[2];
		if (pipe2(ends, O_CLOEXEC) != 0) return false;
		const std::vector<char*> arguments = GetArguments(command);
		const pid_t child = fork();
		if (child == 0)
		{
			// Ctrl+C in our terminal is not for it. And its parent ends at once, so the system takes care of it
			setsid();
			if (fork() != 0) _exit(0);
			execvp(arguments[0], arguments.data());
			const char failed = 'x';
			if (write(ends[1], &failed, 1) < 0) _exit(2);
			_exit(1);
		}
		close(ends[1]);
		if (child > 0) waitpid(child, nullptr, 0);
		char letter = 0;
		const bool hasFailed = child < 0 || read(ends[0], &letter, 1) > 0;
		close(ends[0]);
		return !hasFailed;
	}
#endif
}
```

A `std::system()` call would be one line. But it starts a shell, and a shell has rules of its own for spaces, quotes and `$`. A project in the folder `My $1 Game` would not open. Here, each argument arrives as it is.

- **Windows** gives a program one long text. The program divides it again, and there are rules for the quotes that almost every program follows.
- **On Linux**, a process copies itself with `fork()`, and the copy becomes the other program with `execvp()`. We do it twice. The first copy ends at once, and `waitpid()` tells the system that we know it. The second copy has lost its parent, and the system takes care of it. Without this, it would stay in the list of processes as a "zombie" after its end.
- **`setsid()`** takes the new program out of our terminal. Ctrl+C there ends the first editor, and not the second one.
- **Did it start?** `execvp()` only returns if it has failed. By then, we are in another process. So there is a pipe. With `O_CLOEXEC`, the system closes it when the other program begins. If a letter comes through, there is no such program.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/PlayMode.h
     src/Core/Previews.cpp
     src/Core/Previews.h
+    src/Core/Programs.cpp
+    src/Core/Programs.h
     src/Core/ProjectList.cpp
     src/Core/ProjectList.h
     src/Core/ProjectTemplates.cpp
```

---

## Step 5: Choosing a Folder

The file dialog of **Chapter 72f** chooses files. For a new project, the user chooses the folder where it goes.

**Update `Editor/src/Panels/FileDialog.h`:**

```diff
 		/** @param kinds The first one is chosen */
 		void Open(const std::string& title, const std::string& button, std::vector<Kind> kinds);

+		/** The user chooses one folder, and sees no files (Chapter 72i). @param folder Where it begins, if it is there */
+		void OpenForFolder(const std::string& title, const std::string& button, const std::string& folder);
+
 		/** In each frame. @return True once, when the user has chosen something. See GetPaths() */
 		bool Draw(const Theme& theme);
 		const std::vector<std::string>& GetPaths() const { return m_Paths; }
...
 		std::string m_Button;
 		std::vector<Kind> m_Kinds;
 		size_t m_Kind = 0;
+		bool m_WantsFolder = false;    // Chapter 72i
 		bool m_IsOpen = false;
 		bool m_IsNew = false;

```

**Update `Editor/src/Panels/FileDialog.cpp`:**

```diff
 		m_Button = button;
 		m_Kinds = std::move(kinds);
 		m_Kind = 0;
+		m_WantsFolder = false;
 		m_IsOpen = m_IsNew = true;
 		m_Search.clear();
 		m_Places = ListPlaces();
...
 		Go(isThere || m_Places.empty() ? m_Kept.Folder : m_Places.front().Path);
 	}

+	// Chapter 72i
+	void FileDialog::OpenForFolder(const std::string& title, const std::string& button, const std::string& folder)
+	{
+		Open(title, button, { { "Folders", {} } });
+		m_WantsFolder = true;
+		std::error_code error;
+		if (!folder.empty() && fs::is_directory(Paths::Resolve(folder), error)) Go(folder);
+	}
+
 	void FileDialog::Go(const std::string& folder)
 	{
 		m_Kept.Folder = m_Typed = folder;
...
 		for (const FolderEntry& entry : m_Contents.Entries)
 		{
 			const auto& isPossible = m_Kinds[m_Kind].IsPossible;
-			if ((!m_Kept.ShowHidden && entry.IsHidden) || !search.PassFilter(entry.Name.c_str())) continue;
+			if ((m_WantsFolder && !entry.IsFolder) || (!m_Kept.ShowHidden && entry.IsHidden) || !search.PassFilter(entry.Name.c_str())) continue;
 			if (entry.IsFolder || !isPossible || isPossible(entry.Name)) m_Visible.push_back(entry);
 		}
 		std::set<std::string> visible;
...
 		}

 		m_Paths.clear();
-		ImGui::BeginDisabled(m_Selected.empty());
-		if (ImGui::Button(m_Button.c_str())) m_Next = [this] { Finish({ m_Selected.begin(), m_Selected.end() }); };
+		// Without a selection, the folder that is open is meant (Chapter 72i)
+		const std::vector<std::string> chosen = m_Selected.empty() && m_WantsFolder ? std::vector{ m_Kept.Folder } : std::vector(m_Selected.begin(), m_Selected.end());
+		ImGui::BeginDisabled(chosen.empty() || (m_WantsFolder && chosen.size() > 1));
+		if (ImGui::Button(m_Button.c_str())) m_Next = [this, chosen] { Finish(chosen); };
 		ImGui::EndDisabled();
 		ImGui::SameLine();
 		const bool isCancelled = ImGui::Button("Cancel") || (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && !ImGui::IsAnyItemActive() && ImGui::IsWindowFocused(ImGuiFocusedFlags_ChildWindows));
...
 		}
 		if (m_Visible.empty())
 		{
-			ImGui::TextDisabled(m_Contents.Folder != m_Kept.Folder ? "Reading..." : m_Contents.Entries.empty() ? "This folder is empty" : "No file of this kind");
+			ImGui::TextDisabled(m_Contents.Folder != m_Kept.Folder ? "Reading..." : m_Contents.Entries.empty() ? "This folder is empty" : m_WantsFolder ? "No other folder in here" : "No file of this kind");
 			return;
 		}
 		const float letter = ImGui::GetFontSize();
```

If nothing is selected, the button means the folder that is open. This is what most dialogs do. You go into a folder with a double click, and then you are where you wanted to be.

---

## Step 6: The Start Screen

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* Film = "\xEF\x80\x88";        // f008 film
 	inline constexpr const char* Filter = "\xEF\x82\xB0";      // f0b0 filter
 	inline constexpr const char* Folder = "\xEF\x81\xBB";      // f07b folder
+	inline constexpr const char* FolderOpen = "\xEF\x81\xBC";  // f07c folder-open
 	inline constexpr const char* Forward = "\xEF\x81\xA1";     // f061 arrow-right
 	inline constexpr const char* Globe = "\xEF\x82\xAC";       // f0ac globe
 	inline constexpr const char* Grip = "\xEF\x96\x8E";        // f58e grip-vertical
...
 	inline constexpr const char* Remove = "\xEF\x80\x8D";      // f00d xmark
 	inline constexpr const char* Reset = "\xEF\x83\xA2";       // f0e2 arrow-rotate-left
 	inline constexpr const char* Scale = "\xEF\x90\xA4";       // f424 up-right-and-down-left-from-center
+	inline constexpr const char* Search = "\xEF\x80\x82";      // f002 magnifying-glass
 	inline constexpr const char* Select = "\xEF\x89\x85";      // f245 arrow-pointer
 	inline constexpr const char* Shape = "\xEF\x97\xAE";       // f5ee draw-polygon
 	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
...
 	inline constexpr const char* Tiles = "\xEF\x80\x8A";       // f00a table-cells
 	inline constexpr const char* Turn = "\xEF\x8B\xB1";        // f2f1 rotate
 	inline constexpr const char* Up = "\xEF\x81\xA2";          // f062 arrow-up
+	inline constexpr const char* Warning = "\xEF\x81\xB1";     // f071 triangle-exclamation
 }
```

**Create `Editor/src/StartScreen.h`:**

```cpp
// Editor/src/StartScreen.h
// Chapter 72i: Creating and Opening Projects — the list of projects, and the window for a new one.

#pragma once

#include "Appearance.h"
#include "Core/IdleTimer.h"
#include "Core/ProjectList.h"
#include "Core/ProjectTemplates.h"
#include "Panels/FileDialog.h"

#include <VizEngine/Application.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/OpenGL/Texture.h>

#include <atomic>
#include <filesystem>
#include <future>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace Editor
{
	/** Where the list has the picture of a project. @param file The project file, complete */
	std::filesystem::path GetProjectPicture(const std::string& file);
	std::filesystem::path GetProjectListFile();

	/**
	 * What the editor shows without a project. It never opens one itself: a program has one project, from its start to its end.
	 * So it ends, and the program starts again with the project that was chosen.
	 */
	class StartScreen : public VizEngine::Application
	{
	public:
		static constexpr const char* Argument = "--projects";  // Show the list, whatever the options say

		/**
		 * @param next What the program opens after this window
		 * @param message Why a project could not be opened. Can be empty
		 */
		StartScreen(std::optional<std::string>& next, std::string message) : m_Next(next), m_Message(std::move(message)) {}
		~StartScreen() { m_IsStopped = true; }

		void OnCreate() override;
		void OnEvent(VizEngine::Event& event) override;
		void OnImGuiRender() override;
		void OnDestroy() override;

	private:
		void Open(const std::string& file);
		void Add(const std::vector<std::string>& paths);
		void TakeFound();

		void DrawTop();
		void DrawProjects();
		void DrawProject(const KnownProject& project);
		void DrawMenu(const KnownProject& project);
		void DrawBottom();
		void DrawNewProject();
		void DrawMessage();

		std::optional<std::string>& m_Next;
		std::string m_Message;
		bool m_IsMessageNew = true;

		ProjectList m_List{ GetProjectListFile() };
		std::string m_Selected;
		std::map<std::string, std::shared_ptr<VizEngine::Texture>> m_Pictures;  // Null: there is none
		ImGuiTextFilter m_Search;
		std::function<void()> m_Then;  // After the list, because it can change it

		// The window for a new project
		bool m_IsNew = false;
		std::string m_Name;
		std::string m_Place;  // The folder of the project goes in there
		std::vector<ProjectTemplate> m_Templates;
		size_t m_Template = 0;

		// The dialog can ask for a project, for a place, or for a folder to look in
		enum class Purpose { Project, Place, Search };
		Purpose m_Purpose = Purpose::Project;
		FileDialog m_Dialog{ VizEngine::Paths::GetUserFile(".files.json") };

		// The same look as the editor, from the same file. Nothing here changes it
		VizEngine::FieldFile m_File{ VizEngine::Paths::GetUserFile(".preferences.json") };
		Appearance m_Appearance;
		IdleTimer m_Idle;
		unsigned int m_Hook = 0;

		std::atomic<bool> m_IsStopped = false;
		std::future<std::vector<std::string>> m_Found;  // Its destructor waits for the thread, so it comes last
	};
}
```

**Create `Editor/src/StartScreen.cpp`:**

```cpp
// Editor/src/StartScreen.cpp

#define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
#include "StartScreen.h"
#include "Core/FolderList.h"
#include "Core/NamedFiles.h"
#include "Core/PictureFolder.h"
#include "Icons.h"
#include "Panels/AssetPicture.h"

#include <VizEngine/Engine.h>
#include <VizEngine/Events/ApplicationEvent.h>
#include <VizEngine/GUI/UIManager.h>

#include <imgui.h>
#include <imgui_internal.h>  // The hook

#include <algorithm>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Engine;
	using VizEngine::Paths;

	static constexpr const char* s_NewTitle = "New Project";

	fs::path GetProjectPicture(const std::string& file) { return GetPictureFile(NamedFiles::GetUserFolder("projects"), file, ""); }
	fs::path GetProjectListFile() { return Paths::GetUserFile(".projects.json"); }

	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }

	void StartScreen::OnCreate()
	{
		IMGUI_CHECKVERSION();
		ImGui::GetIO().ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;
		ImGui::GetIO().IniFilename = nullptr;  // It is the one of the editor, and we have no panels
		m_Appearance.LoadFonts();
		m_Appearance.DescribeOptions(m_File);
		m_Idle.DescribeOptions(m_File);
		m_File.Read();
		m_File.Clamp();

		// Between two frames, as in the editor (Chapter 67d)
		ImGuiContextHook hook;
		hook.Type = ImGuiContextHookType_NewFramePre;
		hook.UserData = this;
		hook.Callback = [](ImGuiContext*, ImGuiContextHook* self) { static_cast<StartScreen*>(self->UserData)->m_Appearance.ApplyStyle(); };
		m_Hook = ImGui::AddContextHook(ImGui::GetCurrentContext(), &hook);

		m_List.Load();
		if (!m_List.Get().empty()) m_Selected = m_List.Get().front().File;
		m_Templates = ListTemplates({ Paths::Resolve("resources/editor/templates"), NamedFiles::GetUserFolder("templates") });
	}

	void StartScreen::OnDestroy()
	{
		ImGui::RemoveContextHook(ImGui::GetCurrentContext(), m_Hook);
	}

	void StartScreen::OnEvent(VizEngine::Event& event)
	{
		if (event.GetEventType() == VizEngine::EventType::FileDrop)
			Add(static_cast<VizEngine::FileDropEvent&>(event).GetPaths());
	}

```

- **`IniFilename = nullptr`.** Both applications have the same user folder, and the layout of the panels is in `Editor.imgui.ini`. The start screen has no panels. Without this line, it would write an empty layout over the one of the editor.
- **The preferences are only read.** Theme and font size are the same as in the editor. `Read()` does not write anything back.

**Continue `Editor/src/StartScreen.cpp`:**

```cpp
	// ----- What the user can do -----

	void StartScreen::Open(const std::string& file)
	{
		if (Paths::ReadProjectName(Paths::Resolve(file)).empty())
		{
			m_List.Load();  // Then it is shown as missing
			m_Message = file + " is not there any more, or it is no project file.";
			m_IsMessageNew = true;
			return;
		}
		m_Next = file;
		Engine::Get().Quit();
	}

	void StartScreen::Add(const std::vector<std::string>& paths)
	{
		std::vector<std::string> files;
		std::string wrong;
		for (const std::string& path : paths)
		{
			const std::string file = FindProjectFile(Paths::Resolve(path));
			if (!file.empty() && !Paths::ReadProjectName(Paths::Resolve(file)).empty()) files.push_back(file);
			else wrong += "\n" + path;
		}
		m_List.Add(files);
		if (!files.empty()) m_Selected = files.front();
		if (wrong.empty()) return;
		m_Message = "There is no project in:" + wrong;
		m_IsMessageNew = true;
	}

	void StartScreen::TakeFound()
	{
		if (!m_Found.valid() || m_Found.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return;
		const std::vector<std::string> files = m_Found.get();
		const size_t before = m_List.Get().size();
		m_List.Add(files);
		m_Message = files.empty() ? "There is no project in this folder." : std::to_string(files.size()) + (files.size() == 1 ? " project found, " : " projects found, ")
			+ std::to_string(m_List.Get().size() - before) + " of them new.";
		m_IsMessageNew = true;
	}

```

`Open()` does not open anything. It writes down the file and ends the application. Everything else happens in `Main.cpp`.

**Continue `Editor/src/StartScreen.cpp`:**

```cpp
	// ----- The window -----

	void StartScreen::OnImGuiRender()
	{
		m_Appearance.Update();
		TakeFound();

		const ImGuiViewport* window = ImGui::GetMainViewport();
		ImGui::SetNextWindowPos(window->WorkPos);
		ImGui::SetNextWindowSize(window->WorkSize);
		ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(2.0f, 1.5f) * ImGui::GetFontSize());
		ImGui::Begin("Projects", nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoBringToFrontOnFocus);
		ImGui::PopStyleVar();
		DrawTop();
		DrawProjects();
		DrawBottom();
		if (const auto then = std::exchange(m_Then, {})) then();
		DrawNewProject();
		if (!m_IsNew && m_Purpose != Purpose::Place && m_Dialog.Draw(m_Appearance.GetTheme()))
		{
			if (m_Purpose == Purpose::Project) Add(m_Dialog.GetPaths());
			else m_Found = std::async(std::launch::async, [this, folder = Paths::Resolve(m_Dialog.GetPaths().front())] { return SearchProjects(folder, m_IsStopped); });
		}
		DrawMessage();
		ImGui::End();

		const bool isBusy = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Dialog.IsReading() || m_Found.valid();
		m_Idle.Update(ImGui::GetTime(), isBusy, true);
		Engine::Get().SetIdleWait(m_Idle.GetWait());
	}

	void StartScreen::DrawTop()
	{
		const float letter = ImGui::GetFontSize();
		ImGui::PushFont(nullptr, 1.8f * ImGui::GetStyle().FontSizeBase);
		ImGui::TextUnformatted("Projects");
		ImGui::PopFont();
		ImGui::SameLine();
		ImGui::TextDisabled("VizPsyche " VP_ENGINE_VERSION);

		ImGui::Spacing();
		const auto press = [](const char* icon, const std::string& name, ImGuiKeyChord keys)
		{
			return ImGui::Button((std::string(icon) + "  " + name).c_str()) || ImGui::Shortcut(keys);
		};
		const ImVec4 accent = ImGui::GetStyleColorVec4(ImGuiCol_CheckMark);
		ImGui::PushStyleColor(ImGuiCol_Text, accent);
		const bool wantsNew = press(Icons::Add, "New Project...", ImGuiMod_Ctrl | ImGuiKey_N);
		ImGui::PopStyleColor();
		ImGui::SetItemTooltip("Ctrl+N");
		ImGui::SameLine();
		const bool wantsAdd = press(Icons::FolderOpen, "Add a Project...", ImGuiMod_Ctrl | ImGuiKey_O);
		ImGui::SetItemTooltip("One that is on this computer already (Ctrl+O). You can also drop it on this window");
		ImGui::SameLine();
		ImGui::BeginDisabled(m_Found.valid());
		const bool wantsSearch = ImGui::Button((std::string(Icons::Search) + (m_Found.valid() ? "  Searching..." : "  Search a Folder...")).c_str());
		ImGui::EndDisabled();
		ImGui::SetItemTooltip("Adds all projects in it");
		if (wantsNew)
		{
			m_IsNew = true;
			if (m_Name.empty()) m_Name = "New Game";
			m_Place = m_List.Options.Folder;
			const std::vector<FolderPlace> places = ListPlaces();
			if (m_Place.empty() && !places.empty()) m_Place = places.front().Path + "/VizPsyche Projects";
			ImGui::OpenPopup(s_NewTitle);
		}
		if (wantsAdd)
		{
			m_Purpose = Purpose::Project;
			m_Dialog.Open("Add a Project", "Add", { { "Projects (*.vizproject)", [](const std::string& name) { return name.ends_with(".vizproject"); } } });
		}
		if (wantsSearch)
		{
			m_Purpose = Purpose::Search;
			m_Dialog.OpenForFolder("Search a Folder", "Search Here", "");
		}

		ImGui::SameLine(std::max(ImGui::GetCursorPosX(), ImGui::GetWindowWidth() - 31.0f * letter));
		ImGui::SetNextItemWidth(9.0f * letter);
		if (ImGui::Combo("##Order", &m_List.Options.Order, "Last opened\0Name\0Folder\0")) m_List.Save();
		ImGui::SetItemTooltip("Order. Projects with a star always come first");
		ImGui::SameLine();
		ImGui::SetNextItemWidth(-FLT_MIN);
		if (ImGui::InputTextWithHint("##Search", "Search", m_Search.InputBuf, IM_ARRAYSIZE(m_Search.InputBuf), ImGuiInputTextFlags_EscapeClearsAll)) m_Search.Build();
	}

```

- **`m_Then`** is what a click wants. It runs after the list has been drawn. Otherwise, "Remove from the List" would change the list while a loop goes over it.
- **The idle timer** of **Chapter 67c** works here too. A window with a list does not need 60 pictures per second.

**Continue `Editor/src/StartScreen.cpp`:**

```cpp
	void StartScreen::DrawProjects()
	{
		ImGui::Spacing();
		if (ImGui::BeginChild("List", ImVec2(0.0f, -1.5f * ImGui::GetFrameHeightWithSpacing()), ImGuiChildFlags_Borders | ImGuiChildFlags_NavFlattened))
		{
			bool isEmpty = true;
			for (const KnownProject& project : m_List.Get())
			{
				if (!m_Search.PassFilter((project.Name + " " + project.File).c_str())) continue;
				isEmpty = false;
				DrawProject(project);
			}
			if (isEmpty) ImGui::TextDisabled(m_List.Get().empty() ? "No projects yet. Make a new one, or add one that you have." : "No project with this name");
		}
		ImGui::EndChild();
	}

	void StartScreen::DrawProject(const KnownProject& project)
	{
		const float letter = ImGui::GetFontSize(), height = 3.6f * letter;
		const ImVec2 corner = ImGui::GetCursorPos();
		ImGui::PushID(project.File.c_str());

		ImGui::SetNextItemAllowOverlap();  // The star is on top of it
		if (ImGui::Selectable("##Project", project.File == m_Selected, ImGuiSelectableFlags_AllowDoubleClick, ImVec2(0.0f, height))) m_Selected = project.File;
		const bool isPressed = ImGui::IsItemFocused() && ImGui::IsKeyPressed(ImGuiKey_Enter, false);
		if (isPressed || (ImGui::IsItemHovered() && ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left)))
			m_Then = [this, file = project.File] { Open(file); };
		if (ImGui::IsItemFocused() && ImGui::IsKeyPressed(ImGuiKey_Delete, false)) m_Then = [this, file = project.File] { m_List.Remove(file); };
		if (ImGui::BeginPopupContextItem())
		{
			m_Selected = project.File;
			DrawMenu(project);
			ImGui::EndPopup();
		}
		const ImVec2 end = ImGui::GetCursorPos();

		ImGui::SetCursorPos(corner + ImVec2(0.3f * letter, 0.5f * (height - ImGui::GetFrameHeight())));
		ImGui::PushStyleColor(ImGuiCol_Button, 0);
		ImGui::PushStyleColor(ImGuiCol_Text, ImGui::GetStyleColorVec4(project.IsStarred ? ImGuiCol_CheckMark : ImGuiCol_TextDisabled));
		if (ImGui::Button(Icons::Star)) m_Then = [this, file = project.File] { m_List.SwitchStar(file); };
		ImGui::PopStyleColor(2);
		ImGui::SetItemTooltip(project.IsStarred ? "No star" : "Keep it at the top");

		// Files change only while the editor is open, and that is another start of the program
		auto& picture = m_Pictures.try_emplace(project.File).first->second;
		if (ImGui::IsWindowAppearing() && !picture)
		{
			VizEngine::Image image = ReadPicture(GetProjectPicture(project.File));
			image.Flip();
			if (!image.IsEmpty()) picture = std::make_shared<VizEngine::Texture>(image.Pixels.data(), image.Width, image.Height);
		}
		ImGui::SetCursorPos(corner + ImVec2(2.8f * letter, 0.2f * letter));
		DrawAsset(picture.get(), AssetKind::Scene, height - 0.4f * letter);

		const float left = 2.8f * letter + height + 0.4f * letter;
		ImGui::SetCursorPos(corner + ImVec2(left, 0.45f * letter));
		ImGui::PushFont(nullptr, 1.15f * ImGui::GetStyle().FontSizeBase);
		ImGui::TextUnformatted(project.Name.empty() ? "?" : project.Name.c_str());
		ImGui::PopFont();
		ImGui::SetCursorPos(corner + ImVec2(left, 2.0f * letter));
		if (project.IsMissing)
		{
			ImGui::TextColored(ToColor(m_Appearance.GetTheme().Warning), "%s  Not there any more:", Icons::Warning);
			ImGui::SameLine();
		}
		ImGui::TextDisabled("%s", project.File.c_str());

		const std::string time = project.Opened.empty() ? "Never opened" : project.Opened;
		ImGui::SameLine(ImGui::GetWindowWidth() - ImGui::CalcTextSize(time.c_str()).x - 1.5f * letter);
		ImGui::TextDisabled("%s", time.c_str());
		ImGui::SetCursorPos(end);
		ImGui::Dummy(ImVec2());  // ImGui wants an item after the cursor was moved
		ImGui::SetCursorPos(end);
		ImGui::PopID();
	}

	void StartScreen::DrawMenu(const KnownProject& project)
	{
		const std::string file = project.File;
		if (ImGui::MenuItem("Open", "Enter", false, !project.IsMissing)) m_Then = [this, file] { Open(file); };
		if (ImGui::MenuItem("Show in the File Manager", nullptr, false, !project.IsMissing))
			ImGui::GetPlatformIO().Platform_OpenInShellFn(ImGui::GetCurrentContext(), file.substr(0, file.rfind('/')).c_str());
		if (ImGui::MenuItem("Copy the Path")) ImGui::SetClipboardText(file.c_str());
		ImGui::Separator();
		if (ImGui::MenuItem("Remove from the List", "Del")) m_Then = [this, file] { m_List.Remove(file); };
		ImGui::SetItemTooltip("The files stay where they are");
	}

	void StartScreen::DrawBottom()
	{
		const auto selected = std::find_if(m_List.Get().begin(), m_List.Get().end(), [this](const KnownProject& project) { return project.File == m_Selected; });
		ImGui::Spacing();
		ImGui::BeginDisabled(selected == m_List.Get().end() || selected->IsMissing);
		if (ImGui::Button("Open")) m_Then = [this] { Open(m_Selected); };
		ImGui::EndDisabled();
		ImGui::SameLine();
		const bool hasMissing = std::any_of(m_List.Get().begin(), m_List.Get().end(), [](const KnownProject& project) { return project.IsMissing; });
		ImGui::BeginDisabled(!hasMissing);
		if (ImGui::Button("Remove Missing")) m_Then = [this] { m_List.RemoveMissing(); };
		ImGui::EndDisabled();
		ImGui::SetItemTooltip("From the list. The files are gone already");
		ImGui::SameLine();
		if (ImGui::Checkbox("Open the last project at the start", &m_List.Options.OpenLast)) m_List.Save();
		ImGui::SetItemTooltip("Then \"Projects...\" in the menu \"File\" leads back to this list");
	}

```

A line is one `Selectable` with several things on top of it. `SetNextItemAllowOverlap()` lets the star take its own clicks.

The pictures are read once. They only change while a project is open in the editor, and then this program has ended.

**Continue `Editor/src/StartScreen.cpp`:**

```cpp
	// ----- A new project -----

	void StartScreen::DrawNewProject()
	{
		const float letter = ImGui::GetFontSize();
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		if (!ImGui::BeginPopupModal(s_NewTitle, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;

		auto& ui = Engine::Get().GetUIManager();
		if (ImGui::IsWindowAppearing()) ImGui::SetKeyboardFocusHere();
		ImGui::SetNextItemWidth(36.0f * letter);
		ui.InputText("Name", m_Name);
		ImGui::SetNextItemWidth(36.0f * letter);
		ui.InputText("Place", m_Place);
		ImGui::SameLine();
		if (ImGui::Button("Choose..."))
		{
			m_Purpose = Purpose::Place;
			m_Dialog.OpenForFolder("Where should it be?", "Take This Folder", m_Place);
		}
		if (m_Purpose == Purpose::Place && m_Dialog.Draw(m_Appearance.GetTheme())) m_Place = m_Dialog.GetPaths().front();

		ImGui::SeparatorText("Begin With");
		for (size_t i = 0; i < m_Templates.size(); i++)
		{
			ImGui::PushID(static_cast<int>(i));
			const ImVec2 corner = ImGui::GetCursorPos();
			if (ImGui::Selectable("##Template", i == m_Template, ImGuiSelectableFlags_NoAutoClosePopups, ImVec2(0.0f, 2.8f * letter))) m_Template = i;
			const ImVec2 end = ImGui::GetCursorPos();
			ImGui::SetCursorPos(corner + ImVec2(0.5f, 0.25f) * letter);
			ImGui::TextUnformatted(m_Templates[i].Name.c_str());
			ImGui::SetCursorPos(corner + ImVec2(0.5f, 1.5f) * letter);
			ImGui::TextDisabled("%s", m_Templates[i].Description.c_str());
			ImGui::SetCursorPos(end);
			ImGui::PopID();
		}

		// The line has a place even without a fault, so that the buttons do not move
		const std::string text = Paths::Clean(m_Place + "/" + m_Name);
		const fs::path folder = text.empty() || text.starts_with("assets") || text.starts_with("resources") ? fs::path() : Paths::Resolve(text);
		const std::string fault = m_Templates.empty() ? "The engine has no templates" : CheckNewProject(m_Name, folder);
		ImGui::Spacing();
		if (fault.empty()) ImGui::TextDisabled("%s", text.c_str());
		else ImGui::TextColored(ToColor(m_Appearance.GetTheme().Warning), "%s", fault.c_str());

		ImGui::BeginDisabled(!fault.empty());
		const bool isDone = ImGui::Button("Create and Open") || (fault.empty() && ImGui::IsWindowFocused() && ImGui::IsKeyPressed(ImGuiKey_Enter, false));
		ImGui::EndDisabled();
		ImGui::SameLine();
		const bool isCancelled = ImGui::Button("Cancel") || (ImGui::IsWindowFocused() && ImGui::IsKeyPressed(ImGuiKey_Escape, false));
		if (isDone || isCancelled)
		{
			m_IsNew = false;
			ImGui::CloseCurrentPopup();
		}
		ImGui::EndPopup();
		if (!isDone) return;

		m_List.Options.Folder = m_Place;
		m_Message = MakeProject(m_Templates[m_Template], m_Name, folder);
		m_IsMessageNew = true;
		if (!m_Message.empty()) return;
		m_List.Add({ FindProjectFile(folder) });
		Open(FindProjectFile(folder));
	}

	void StartScreen::DrawMessage()
	{
		if (m_Message.empty()) return;
		if (std::exchange(m_IsMessageNew, false)) ImGui::OpenPopup("Message");
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		if (!ImGui::BeginPopupModal("Message", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
		ImGui::PushTextWrapPos(36.0f * ImGui::GetFontSize());
		ImGui::TextUnformatted(m_Message.c_str());
		ImGui::PopTextWrapPos();
		ImGui::Spacing();
		if (ImGui::Button("OK") || (!ImGui::IsWindowAppearing() && (ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_Escape, false))))
		{
			m_Message.clear();
			ImGui::CloseCurrentPopup();
		}
		ImGui::EndPopup();
	}
}
```

- **The fault is there while you type.** The button is only possible if the project can be made, and the line above it says why not.
- **The last place is kept**, so the second project only needs a name.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Layouts.h
     src/SceneFiles.cpp
     src/SceneFiles.h
+    src/StartScreen.cpp
+    src/StartScreen.h
     src/Commands.cpp
     src/Commands.h
     src/Icons.h
```

---

## Step 7: From the List to a Project

First, the picture for the list. The browser takes one of each scene that is saved (**Chapter 72c**). Now somebody else can have it too:

**Update `Editor/src/Core/Previews.h`:**

```diff
 		// Chapter 72c
 		/** The next frame gives the picture of the scene that is open. @param camera For a square picture */
 		void TakeScene(const std::string& path, const VizEngine::Camera& camera);
+		std::function<void(const VizEngine::Image& picture)> OnScenePicture;  // Somebody else can use it too (Chapter 72i)
 		void DeleteAll();

 		/** Null if nobody has wanted a picture of it, or not yet. */
```

**Update `Editor/src/Core/Previews.cpp`:**

```diff
 		{
 			Image image{ picture->GetWidth(), picture->GetHeight(), picture->ReadPixels() };
 			image.Flip();
+			if (OnScenePicture) OnScenePicture(image);
 			Keep(m_SavedScene, GetStamp(m_SavedScene), image);
 			Show(m_SavedScene, GetStamp(m_SavedScene), std::move(image), time);
 		}
```

**Update `Editor/src/EditorApp.h`:**

```diff
 	class EditorApp : public VizEngine::Application
 	{
 	public:
-		explicit EditorApp(std::shared_ptr<LogHistory> history) : m_Console(std::move(history)) {}
+		/** @param next What the program opens after this one, if the user wants something else (Chapter 72i) */
+		EditorApp(std::shared_ptr<LogHistory> history, std::optional<std::string>& next) : m_Next(next), m_Console(std::move(history)) {}

 		void OnCreate() override;
 		void OnSceneLoaded(VizEngine::Scene& scene) override;
...
 		void UpdateIdle();
 		void PlacePanels();
 		void DrawSceneFiles(bool isWidgetActive);
+
+		// Chapter 72i
+		void Quit(std::optional<std::string> next);
+		void TakeProjectPicture();
+		std::optional<std::string>& m_Next;
+		double m_PictureTime = 1.0;  // When to take the first one. 0: there is one

 		std::vector<Command> m_Commands;
 		ViewportPanel m_Viewport;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 // Editor/src/EditorApp.cpp

 #include "EditorApp.h"
+#include "Core/PictureFolder.h"
+#include "Core/ProjectList.h"
 #include "Core/Surfaces.h"
 #include "Icons.h"
+#include "StartScreen.h"

 #include <VizEngine/Core/Input.h>
 #include <VizEngine/Core/SceneRuntime.h>
...
 		m_Hierarchy.AddAssets = [this](const std::vector<std::string>& ids, entt::entity parent, entt::entity before) { m_Entities.Add(ids, parent, before); };
 		m_Viewport.OnDropped = [this](const EditResult& result) { m_Entities.Show(result); };
 		m_SceneFiles.OnSaved = [this](const std::string& path) { m_Assets.Pictures.TakeScene(path, m_Viewport.GetCamera(1.0f)); };  // Chapter 72c
+		// Chapter 72i
+		const std::filesystem::path picture = GetProjectPicture(VizEngine::Paths::ToUtf8(VizEngine::Paths::GetProjectFile().generic_u8string()));
+		m_Assets.Pictures.OnScenePicture = [picture](const VizEngine::Image& image) { WritePicture(picture, image); };
+		if (std::error_code error; std::filesystem::exists(picture, error))
+			m_PictureTime = 0.0;
 		// Chapter 72f
 		m_Import.Sources.Load();
 		m_FileCommands.Import = [this](const std::string& folder) { m_Import.OpenDialog(folder); };
...
 	{
 		m_Open.Assets = true;
 		m_Assets.Show(id);
+	}
+
+	// ----- Other projects (Chapter 72i) -----
+
+	// There may be a question first, and the user can cancel. The next Quit() decides again what comes afterwards
+	void EditorApp::Quit(std::optional<std::string> next)
+	{
+		m_Next = std::move(next);
+		m_WantsQuit = true;
+		Engine::Get().Quit();
+	}
+
+	// A new project has nothing to show in the list yet. Later, each saved scene gives a picture
+	void EditorApp::TakeProjectPicture()
+	{
+		const std::string& path = Engine::Get().GetSceneRuntime().GetScenePath();
+		if (m_PictureTime == 0.0 || ImGui::GetTime() < m_PictureTime || path.empty() || m_Play.IsActive()) return;
+		m_PictureTime = 0.0;
+		m_Assets.Pictures.TakeScene(path, m_Viewport.GetCamera(1.0f));
 	}

 	void EditorApp::BetweenFrames()
...
 		for (Command& command : m_Commands)
 			command.IsPossible = [this, isPossible = command.IsPossible] { return !m_Play.IsActive() && (!isPossible || isPossible()); };
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
-		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [this] { m_WantsQuit = true; Engine::Get().Quit(); } });
+		m_Commands.push_back({ "File", "Projects...", "Ctrl+Shift+Q", [this] { Quit(StartScreen::Argument); } });  // Chapter 72i
+		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [this] { Quit({}); } });
 		m_Entities.AddCommands(m_Commands);
 		m_FileCommands.ShareCommands(m_Commands);  // Chapter 72d
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
...
 		else if (event.GetEventType() == VizEngine::EventType::WindowLostFocus)
 			m_HasFocus = false;
 		else if (event.GetEventType() == VizEngine::EventType::WindowClose)
+		{
+			m_Next.reset();      // Chapter 72i
 			m_WantsQuit = true;  // Chapter 71f
+		}
 		else if (event.GetEventType() == VizEngine::EventType::FileDrop)
 			m_Import.OnDrop(static_cast<VizEngine::FileDropEvent&>(event).GetPaths());  // Chapter 72e
 	}
...
 			m_File.Save();
 		m_WasWidgetActive = isWidgetActive;
 		DrawSceneFiles(isWidgetActive);
+		TakeProjectPicture();
 		UpdateIdle();
 		m_IsDrawing = false;
 	}
```

- **`Quit()` can be refused.** If the scene has changes, there is a question first (**Chapter 67e**), and the user can cancel it. `m_Next` stays then, but nothing reads it. The next `Quit()` or the button of the window writes it again.
- **A new project gets its picture after one second.** By then, the sky and the shadows are there.

Now the start of the program:

**Update `Editor/src/Main.cpp`:**

```diff
 // Not with EntryPoint.h, because the editor keeps its files in a folder of its own, and shows the log.

 #include "EditorApp.h"
+#include "Core/Programs.h"
+#include "Core/ProjectList.h"
+#include "StartScreen.h"

 #include <VizEngine/Core/Paths.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/Log.h>

 #include <memory>
+#include <optional>
+#include <string>
+
+using VizEngine::Paths;
+
+// Chapter 72i
+static std::string ToText(const std::filesystem::path& path) { return Paths::ToUtf8(path.generic_u8string()); }
+
+static std::filesystem::path FindResources()
+{
+	// In a build folder, CMake has written a paths file next to the program. An installed editor has none (Chapter 68)
+	if (Paths::Init().empty()) return Paths::Resolve("resources");
+	return Paths::GetProgramFile().parent_path().parent_path() / "share/vizpsyche/resources";
+}

 #ifdef VP_PLATFORM_WINDOWS
 int wmain(int argc, wchar_t** argv)
...
 int main(int argc, char** argv)
 #endif
 {
-	using VizEngine::Paths;
-
 	// One log, one layout and one set of settings for all projects
 	Paths::SetUserFolder("Editor");
-	const std::string pathError = Paths::Init(argc > 1 ? std::filesystem::path(argv[1]) : std::filesystem::path());
+	const std::filesystem::path argument = argc > 1 ? std::filesystem::path(argv[1]) : std::filesystem::path();
+	const std::filesystem::path resources = FindResources();
+	Editor::ProjectList projects{ Editor::GetProjectListFile() };
+	projects.Load();
+
+	// The first start in a build folder: an example is better than an empty list
+	if (const std::string example = ToText(Paths::GetProjectFile()); !example.empty() && projects.Get().empty())
+		projects.Add({ example });
+
+	std::string pathError, projectFile;
+	if (argument.extension() == ".json")
+		pathError = Paths::Init(argument);
+	else
+	{
+		if (argument.empty() && projects.Options.OpenLast)
+			projectFile = projects.GetLast();
+		else if (!argument.empty() && argument != Editor::StartScreen::Argument)
+		{
+			projectFile = Editor::FindProjectFile(argument);
+			if (projectFile.empty()) pathError = "There is no project " + ToText(argument);
+		}
+		if (pathError.empty())
+			pathError = Paths::OpenProject(std::filesystem::path(std::u8string(projectFile.begin(), projectFile.end())), resources);
+	}
+	const std::string projectError = pathError;
+	if (!pathError.empty())
+		pathError = Paths::OpenProject({}, resources);  // The list can still be shown, with a message

 	const auto history = std::make_shared<Editor::LogHistory>();
 	VizEngine::Log::Init(Paths::GetUserFile(".log"), { history });
+	if (!projectError.empty())
+		VP_CORE_ERROR("{}", projectError);
 	if (!pathError.empty())
 	{
 		VP_CORE_CRITICAL("{}", pathError);
...
 	}

 	VizEngine::EngineConfig config;
-	config.Title = Paths::GetProjectName() + " - VizPsyche Editor";
 	config.Width = 1600;
 	config.Height = 900;
 	config.SceneInWindow = false;  // The viewport shows it

-	return VizEngine::Engine::Get().Run(std::make_unique<Editor::EditorApp>(history), config) ? 0 : 1;
+	std::optional<std::string> next;  // The argument for another start of this program
+	std::unique_ptr<VizEngine::Application> app;
+	if (Paths::GetProjectFile().empty())
+	{
+		config.Title = "Projects - VizPsyche Editor";
+		app = std::make_unique<Editor::StartScreen>(next, projectError);
+	}
+	else
+	{
+		config.Title = Paths::GetProjectName() + " - VizPsyche Editor";
+		projects.NoteOpened(ToText(Paths::GetProjectFile()));
+		app = std::make_unique<Editor::EditorApp>(history, next);
+	}
+	if (!VizEngine::Engine::Get().Run(std::move(app), config)) return 1;
+	return !next || Editor::StartProgram({ ToText(Paths::GetProgramFile()), *next }) ? 0 : 1;
 }
```

- **`FindResources()`** calls `Init()` without a file. In a build folder, this also opens the Sandbox. We take its resources, and the Sandbox becomes the first entry in an empty list. Then `OpenProject()` opens what the user wants.
- **An argument can be four things:** a paths file, a project file, a folder with a project file, or `--projects`.
- **If a project cannot be opened**, the list is there with a message. This also happens if its file was deleted, and you had chosen to open the last project at the start.
- **`next` belongs to `main()`.** The application is deleted before `Run()` returns, so it cannot keep the value itself. An `optional` can say three things: end, open the list, or open this project.
- **The new program starts after `Run()`**, when the window is closed and the settings are saved. So both programs never write the same files at the same time.

**Update `Editor/CMakeLists.txt`:**

```diff
     endif()
 endforeach()

-# What it opens without an argument
+# Where the engine is, and an example for the list of projects (Chapter 72i)
 vizpsyche_add_project(Editor ../Sandbox/Sandbox.vizproject)

 # A part of the package (Chapter 68)
```

---

## Step 8: Tests

**Create `Tests/src/ProjectTests.cpp`:**

```cpp
// Tests/src/ProjectTests.cpp
// Chapter 72i: Creating and Opening Projects — a program without a paths file, the list of projects, and templates.

#include <doctest.h>

#include <Core/ProjectList.h>
#include <Core/ProjectTemplates.h>
#include <Core/Programs.h>

#include <VizEngine/Core/Paths.h>

#include <atomic>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

using List = std::vector<std::string>;

struct ProjectListFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheProjectTests";
	std::string Root = Paths::ToUtf8(Folder.generic_u8string());
	std::string Ducks = Root + "/ducks/Ducks.vizproject";
	std::string Apples = Root + "/more/apples/Apples.vizproject";
	ProjectList Known{ Folder / "projects.json" };

	ProjectListFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "resources/shaders");
		Write("ducks/Ducks.vizproject", R"({ "name": "Ducks", "assets": "art", "startScene": "assets/pond.scene" })");
		Write("more/apples/Apples.vizproject", R"({ "name": "Apples", "assets": "assets" })");
	}
	~ProjectListFixture() { fs::remove_all(Folder); }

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
	List GetNames() const
	{
		List names;
		for (const KnownProject& project : Known.Get()) names.push_back(project.Name);
		return names;
	}
};

TEST_CASE_FIXTURE(ProjectListFixture, "A project opens without a paths file")
{
	REQUIRE(Paths::OpenProject(Folder / "ducks/Ducks.vizproject", Folder / "resources") == "");
	CHECK(Paths::GetProjectName() == "Ducks");
	CHECK(Paths::GetStartScene() == "assets/pond.scene");
	CHECK(Paths::GetGameLibrary().empty());
	CHECK(Paths::Resolve("assets/a.png") == Folder / "ducks/art/a.png");
	CHECK(Paths::Resolve("resources/shaders/a.shader") == Folder / "resources/shaders/a.shader");
}

TEST_CASE_FIXTURE(ProjectListFixture, "Without a project there are only the files of the engine")
{
	REQUIRE(Paths::OpenProject(Folder / "ducks/Ducks.vizproject", Folder / "resources") == "");
	REQUIRE(Paths::OpenProject({}, Folder / "resources") == "");  // Nothing of the first one is left
	CHECK(Paths::GetProjectFile().empty());
	CHECK(Paths::GetStartScene() == "");
	CHECK(Paths::Resolve("assets/a.png").empty());
	CHECK(Paths::Resolve("resources/shaders") == Folder / "resources/shaders");
}

TEST_CASE_FIXTURE(ProjectListFixture, "A project that cannot be opened says why")
{
	Write("bad/Bad.vizproject", "{ this is no JSON");
	CHECK(Paths::OpenProject(Folder / "gone.vizproject", Folder / "resources").find("There is no file") == 0);
	CHECK(Paths::OpenProject(Folder / "bad/Bad.vizproject", Folder / "resources").find("not a valid JSON object") != std::string::npos);
	CHECK(Paths::OpenProject({}, Folder / "ducks").find("No shaders") == 0);
	CHECK(Paths::ReadProjectName(Folder / "bad/Bad.vizproject") == "");
	CHECK(Paths::ReadProjectName(Folder / "ducks/Ducks.vizproject") == "Ducks");
}

TEST_CASE_FIXTURE(ProjectListFixture, "A project is found by its file or by its folder")
{
	CHECK(FindProjectFile(Folder / "ducks") == Ducks);
	CHECK(FindProjectFile(Folder / "ducks/Ducks.vizproject") == Ducks);
	CHECK(FindProjectFile(Folder / "more") == "");  // It is one folder deeper
	CHECK(FindProjectFile(Folder / "projects.json") == "");
	CHECK(FindProjectFile(Folder / "gone") == "");
}

TEST_CASE_FIXTURE(ProjectListFixture, "The search leaves out what is no project")
{
	Write("ducks/build/Copy.vizproject", R"({ "name": "Copy" })");
	Write(".hidden/Hidden.vizproject", R"({ "name": "Hidden" })");
	Write("broken/Broken.vizproject", "text");
	std::atomic<bool> isStopped = false;
	CHECK(SearchProjects(Folder, isStopped) == List{ Ducks, Apples });
	isStopped = true;
	CHECK(SearchProjects(Folder, isStopped).empty());
	isStopped = false;
	CHECK(SearchProjects(Folder / "gone", isStopped).empty());
}

TEST_CASE_FIXTURE(ProjectListFixture, "The list stays on the disk")
{
	Known.Load();  // There is no file yet
	CHECK(Known.Get().empty());
	Known.Add({ Ducks, Apples, Ducks });
	Known.NoteOpened(Ducks);
	Known.SwitchStar(Apples);

	ProjectList other(Folder / "projects.json");
	other.Load();
	REQUIRE(other.Get().size() == 2);
	CHECK(other.Get()[0].File == Apples);
	CHECK(other.Get()[0].IsStarred);
	CHECK(other.Get()[0].Opened == "");
	CHECK(other.Get()[1].Name == "Ducks");
	CHECK(other.Get()[1].Opened.size() == std::string("2026-12-30 14:05").size());
	CHECK(other.GetLast() == Ducks);
}

TEST_CASE_FIXTURE(ProjectListFixture, "The order is an option, and a star always wins")
{
	Known.Add({ Ducks, Apples });
	CHECK(GetNames() == List{ "Apples", "Ducks" });  // Never opened, so by name
	Known.NoteOpened(Ducks);
	CHECK(GetNames() == List{ "Ducks", "Apples" });
	Known.Options.Order = ProjectOptions::ByName;
	Known.Save();
	CHECK(GetNames() == List{ "Apples", "Ducks" });
	Known.Options.Order = ProjectOptions::ByFolder;
	Known.Save();
	CHECK(GetNames() == List{ "Ducks", "Apples" });
	Known.SwitchStar(Apples);
	CHECK(GetNames() == List{ "Apples", "Ducks" });
	CHECK(Known.Options.Order == ProjectOptions::ByFolder);  // Reading the file again has kept it
}

TEST_CASE_FIXTURE(ProjectListFixture, "A project that is gone keeps its name until somebody removes it")
{
	Known.Add({ Ducks, Apples });
	Known.NoteOpened(Ducks);
	fs::remove(Folder / "ducks/Ducks.vizproject");
	Known.Load();
	REQUIRE(Known.Get().size() == 2);
	CHECK(Known.Get()[0].IsMissing);
	CHECK(Known.Get()[0].Name == "Ducks");
	CHECK(Known.GetLast() == "");

	Known.RemoveMissing();
	CHECK(GetNames() == List{ "Apples" });
	Known.Remove(Apples);
	CHECK(Known.Get().empty());
	CHECK(fs::exists(Folder / "more/apples/Apples.vizproject"));
}

TEST_CASE_FIXTURE(ProjectListFixture, "Two editors do not lose the projects of each other")
{
	ProjectList other(Folder / "projects.json");
	Known.Load();
	other.Load();
	Known.Add({ Ducks });
	other.Add({ Apples });
	CHECK(other.Get().size() == 2);
}

TEST_CASE("A name for the code has only letters and digits")
{
	CHECK(GetCodeName("My 2nd Game") == "My2ndGame");
	CHECK(GetCodeName("2048") == "Game2048");
	CHECK(GetCodeName("Spaß & Co") == "SpaCo");
	CHECK(GetCodeName("???") == "Game");
}

TEST_CASE_FIXTURE(ProjectListFixture, "Templates are folders with a description")
{
	Write("own/Zebra/template.txt", "Stripes\n");
	Write("own/Ant/template.txt", "Small");
	Write("own/No Template/readme.txt", "text");
	Write("mine/Bee/template.txt", "Honey");
	const auto templates = ListTemplates({ Folder / "own", Folder / "gone", Folder / "mine" });
	REQUIRE(templates.size() == 3);
	CHECK(templates[0].Name == "Ant");
	CHECK(templates[1].Name == "Zebra");
	CHECK(templates[1].Description == "Stripes");
	CHECK(templates[2].Name == "Bee");  // Those of the user come last
}

TEST_CASE_FIXTURE(ProjectListFixture, "A new project is a copy of the template with other names")
{
	Write("own/Ant/template.txt", "Small");
	Write("own/Ant/@CODE@.vizproject", R"({ "name": "@NAME@", "assets": "assets" })");
	Write("own/Ant/src/@CODE@.cpp", "// @NAME@ @CODE@ @OTHER@");
	const std::string picture = std::string("\0@NAME@", 7);
	Write("own/Ant/assets/a.png", picture);
	const ProjectTemplate source = ListTemplates({ Folder / "own" }).at(0);

	REQUIRE(MakeProject(source, "Big Ant", Folder / "new/Big Ant") == "");
	CHECK(FindProjectFile(Folder / "new/Big Ant") == Root + "/new/Big Ant/BigAnt.vizproject");
	CHECK(Paths::ReadProjectName(Folder / "new/Big Ant/BigAnt.vizproject") == "Big Ant");
	CHECK(Read("new/Big Ant/src/BigAnt.cpp") == "// Big Ant BigAnt @OTHER@");
	CHECK(Read("new/Big Ant/assets/a.png") == picture);
	CHECK_FALSE(fs::exists(Folder / "new/Big Ant/template.txt"));

	// Not over other files
	CHECK(MakeProject(source, "Big Ant", Folder / "new/Big Ant") != "");
	CHECK(MakeProject(source, "a/b", Folder / "new/b") != "");
	CHECK(MakeProject(source, "Ant", "relative") != "");
	CHECK_FALSE(fs::exists(Folder / "new/b"));
}

TEST_CASE_FIXTURE(ProjectListFixture, "A template that disappears leaves nothing behind")
{
	const ProjectTemplate source{ "Gone", "Text", Folder / "own/Gone" };
	CHECK(MakeProject(source, "Ant", Folder / "new/Ant") != "");
	CHECK_FALSE(fs::exists(Folder / "new/Ant"));
	fs::create_directories(Folder / "mine");
	CHECK(MakeProject(source, "Ant", Folder / "mine") != "");
	CHECK(fs::exists(Folder / "mine"));  // It was there before
}

TEST_CASE("The templates of the editor make projects that can be opened")
{
	const fs::path folder = fs::temp_directory_path() / "VizPsycheTemplateTests";
	fs::remove_all(folder);
	const auto templates = ListTemplates({ fs::path(TEST_EDITOR_RESOURCES) / "templates" });
	REQUIRE(templates.size() == 2);
	for (const ProjectTemplate& source : templates)
	{
		CAPTURE(source.Name);
		const fs::path project = folder / source.Name;
		REQUIRE(MakeProject(source, "My Game", project) == "");
		REQUIRE(Paths::OpenProject(project / "MyGame.vizproject", fs::path(TEST_EDITOR_RESOURCES).parent_path()) == "");
		CHECK(Paths::GetProjectName() == "My Game");
		CHECK(fs::exists(Paths::Resolve(Paths::GetStartScene())));
		CHECK(fs::exists(project / "src/MyGame.cpp"));
		CHECK(fs::exists(project / ".gitignore"));
	}
	fs::remove_all(folder);
}

TEST_CASE("A program that does not exist does not start")
{
	CHECK_FALSE(StartProgram({ "vizpsyche-no-such-program" }));
}

#ifndef _WIN32
TEST_CASE_FIXTURE(ProjectListFixture, "An argument reaches the other program as it is")
{
	const std::string name = Root + "/a \"b\" $HOME ü";
	REQUIRE(StartProgram({ "touch", name }));
	for (int i = 0; i < 200 && !fs::exists(name); i++) std::this_thread::sleep_for(std::chrono::milliseconds(10));
	CHECK(fs::exists(name));
}
#endif
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/FileChangeTests.cpp
     src/FileImportTests.cpp
     src/TextureSetTests.cpp
+    src/ProjectTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

These tests make projects, but do not build them. A template with a mistake in its C++ would pass. The test of **Chapter 68** has an installed engine and builds a game with it, so it can also build the templates:

**Update `Tests/installed/RunTest.cmake`:**

```diff
 # Chapter 68: ctest runs this file.
+# Chapter 72i: Creating and Opening Projects — also builds a project from each template of the editor.
 #   cmake -DBUILD=<build folder of the engine> -DCONFIG= -DGENERATOR= -DCOMPILER= -P RunTest.cmake

 set(folder ${BUILD}/installed)
...
     -DCMAKE_PREFIX_PATH=${folder}/engine -DCMAKE_CXX_COMPILER=${COMPILER} -DCMAKE_BUILD_TYPE=${CONFIG})
 run(${CMAKE_COMMAND} --build ${folder}/game --config ${CONFIG} --parallel)
 run(${CMAKE_CTEST_COMMAND} --test-dir ${folder}/game --build-config ${CONFIG} --output-on-failure)
+
+# As MakeProject() does it: CMake replaces what is between two @ too
+set(CODE MyGame)
+set(NAME "My Game")
+set(templates ${folder}/engine/share/vizpsyche/resources/editor/templates)
+foreach(template "Empty" "First Game")
+    file(GLOB_RECURSE files RELATIVE "${templates}/${template}" "${templates}/${template}/*")
+    foreach(file IN LISTS files)
+        string(CONFIGURE "${file}" target @ONLY)
+        configure_file("${templates}/${template}/${file}" "${folder}/${template}/${target}" @ONLY)
+    endforeach()
+    run(${CMAKE_COMMAND} -S "${folder}/${template}" -B "${folder}/${template}/build" -G ${GENERATOR}
+        -DCMAKE_PREFIX_PATH=${folder}/engine -DCMAKE_CXX_COMPILER=${COMPILER} -DCMAKE_BUILD_TYPE=${CONFIG})
+    run(${CMAKE_COMMAND} --build "${folder}/${template}/build" --config ${CONFIG} --parallel)
+endforeach()
```

`configure_file()` with `@ONLY` replaces text between two `@`, as our `MakeProject()` does. So CMake can make the project without the editor. This test has found a mistake in the first version of the gems.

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

1. **Start the editor without an argument.** The list has the Sandbox. Open it with a double click. The window closes, and the editor comes.
2. **Go back** with Ctrl+Shift+Q. The Sandbox has a picture and a time now.
3. **Add DuckDuckRun**: click "Add a Project..." and choose its project file, or drop its folder on the window.
4. **Search a folder** in which you have several projects.
5. **Give one a star.** It goes to the top. Then change the order, and look for a name.
6. **Rename the folder of a project** in your file manager, and start the editor again. The line has a warning, and "Remove Missing" takes it away.
7. **Make a new project** with Ctrl+N:

   ![The window New Project has the name Duck Pond, a folder for the place, and the templates Empty and First Game with their descriptions. Below them are the complete path of the new folder and the buttons Create and Open, and Cancel](../images/72i-new.png)

   Try a name with `/`, and the name of a folder that has files. The line above the buttons says what is wrong.
8. **Click "Create and Open".** The first game is in the editor:

   ![The new project Gems in the editor: a red ball and five golden pyramids on a gray floor. The hierarchy lists the sky, the sun, the camera, the floor, the ball and the gems](../images/72i-first.png)

9. **Play it.** Nothing moves, and the console says why: nobody has registered the components "Ball", "Gem" and "Follow". To see the game, build it by hand with the engine that you have installed in **Chapter 68**, and open its paths file:

   ```bash
   cmake -S . -B build -DCMAKE_PREFIX_PATH=<folder of the installed engine>
   cmake --build build
   <folder of the installed engine>/bin/Editor build/Gems.paths.json
   ```

10. **Start the editor with something wrong**, such as `build/bin/Editor nothing`. The list is there, with a message.

---

## Limits of the Method

- **The code of a project is not built and not loaded** if you open the project from the list. Its components keep their values, but do nothing.
- **Two projects with the same name share one user folder** (**Chapter 55**), and so one set of settings for the player. The editor does not warn about it.
- **There is one engine.** Unity Hub knows which project needs which version. Our list belongs to the editor that shows it.
- **A template has only two placeholders.** They are always there, and nobody asks for more values.
- **The same project can be open twice.** Both editors then save over the files of each other.
- **Not tried on a real Windows.** The code compiles with clang-cl, and passes the tests in Wine.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| After the list, all panels of the editor are gone | Both use the same `imgui.ini` | `IniFilename = nullptr` in the start screen |
| `Resolve("assets/...")` finds files in the working directory | There is no project, and an empty root joined with a path is a relative path | Return early |
| The program crashes at "Remove from the List" | The list changes while a loop goes over it | `m_Then` |
| The editor ends when you press Ctrl+C in the terminal of the first one | Both are in one session | `setsid()` |
| `Editor <defunct>` in the list of processes | Nobody waits for the child | `fork()` twice, and `waitpid()` |
| The button of the window opens the list instead of ending | An earlier "Projects..." was cancelled, and `m_Next` still has its value | Reset it in `WindowClose` |
| "incompatible operand types" for the argument on Windows | `argv` is `wchar_t` there, and `""` is not | A `path` on both sides of the `:` |

---

## Milestone

**Chapter 72i Complete — Creating and Opening Projects**

At this point, your editor has:

**A start screen** with all your projects, their pictures, stars, an order and a search.

**New projects** from templates, and a folder for templates of your own.

**An installed editor** that starts with a double click.

---

## Exercises

1. **Your own template.** Make a folder `templates/Night` in the user folder of the editor (`~/.local/share/VizPsyche/Editor`, or `%APPDATA%\VizPsyche\Editor`), with a copy of the empty one. Change the sun in its scene, and write a `template.txt`. *Check:* "Night" is in the window for a new project, without a new build of the editor. A project from it is dark.
2. **The size of a project.** Show in the menu of a project how large its folder is. Counting can take long, so do it in a thread as `SearchProjects()` does. *Check:* the window reacts while the editor counts, and the number is the one that your file manager shows.
3. **Move, do not remove.** A missing project has often only been moved. Add "Find it..." to its menu, which opens the dialog, and gives the new file the star and the time of the old one. *Check:* a project that you have moved has its star again, and the old line is gone. Extend the test of the list first.

---

## What's Next

You can make a project now, but its ball does not roll. The code is there, and nobody builds it.

**Chapter 72j: Building the Code** lets the editor do that. It runs CMake and the compiler in the background, shows their mistakes in the console, and loads the game when it is ready.

> **Next:** [Chapter 72j: Building the Code](72j_BuildingTheCode.md)

> **Previous:** [Chapter 72h: New Assets](72h_NewAssets.md)

> **Index:** [Table of Contents](INDEX.md)
