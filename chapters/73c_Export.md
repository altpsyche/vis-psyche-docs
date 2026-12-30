\newpage

# Chapter 73c: Export

The editor makes a folder out of your project that you can give away. Somebody without the engine, without CMake and without a compiler can start the game in it.

---

## Introduction

Your game runs in the editor, and it runs with the player from **Chapter 66d**. Now think of what you would have to send to a friend. There is the player, the engine library, the library of the game, the shaders and the assets. And there is the paths file, which CMake has written. It looks like this:

```json
{
  "engine": "/home/you/vis-psyche/VizEngine/src/resources",
  "project": "/home/you/VizPsyche Projects/Gems/Gems.vizproject",
  "library": "/home/you/VizPsyche Projects/Gems/build/editor/libGems.so"
}
```

None of these folders exist on the computer of your friend. On Linux, the player and the game also contain the complete path of the engine library, and nobody sees it until they do not start.

**This chapter's solution**: File > Export. The editor builds the game once more, for players. It follows all names from the first scene to find the files that the game needs, and puts everything into one folder in which each name is seen from that folder.

The idea to keep from this chapter:

> **A finished game is a folder that knows nothing about the place where it was made.**

---

## What We're Building

![The export window: name of the program, three kinds, target folder, zip file. Below them a table with each file of the game, its size and who names it](../images/73c-window.png)

| Class / File | Description |
|---|---|
| **Paths** update | Knows if this is an exported game. |
| **ExportFiles** | Which files go along, and why. |
| **ProgramFile** | Changes in a program that is already built: no console, an icon. Which Linux it needs. |
| **GameExport** | Builds, copies, and replaces the old export. Without a window. |
| **ExportCommand** | The same from a terminal: `Editor --export Release Gems.vizproject`. |
| **ExportWindow** | The window in the editor. |
| **resources/licenses.txt** | The licenses of the engine and its libraries. |

---

## Background

### What is in the folder

```text
Gems/
    Gems                 the player, under the name of the game
    Gems.paths.json      where everything is, seen from here
    Gems.vizproject      name, first scene, icon, window
    libGems.so           your code
    libVizEngine.so      the engine
    engine/shaders/      from the resources of the engine
    assets/              only what the game uses
    LICENSES.txt
```

There is little new in it. Since **Chapter 66d**, the player looks for a paths file with its own name if it gets no argument, and `Paths` accepts names that are relative to that file. So a player with another name finds the right game already. The editor only has to write other files.

### Three kinds of builds

| | Release | Test | Debug |
|---|---|---|---|
| For | Players | People who report mistakes | You, on another computer |
| Your code | Optimized | Optimized | Not optimized, with assertions |
| Symbols for a debugger | No | Yes | Yes |
| Console on Windows | No | Yes | Yes |
| Mistakes of OpenGL in the log | No | No | Yes |

All three write a log file into the folder of the user (**Chapter 55**), and all three have the same engine library. Our installed engine has only one build (**Chapter 68**).

### Which files does a game need?

An asset folder grows. There are models that you have tried once, and downloads of which you use one file of thirty. Nobody wants to send all that. But one file too few is worse, because then the game has a pink object.

We know who names whom. `AssetFiles` follows a scene to its models and textures (**Chapter 72c**), and `UserSearch` finds the names in your C++ code (**Chapter 72d**). So we begin with the files that the game opens itself, and follow each name:

```mermaid
flowchart LR
    A[First scene] --> E[List of files]
    B[Icon and keys] --> E
    C[Names in the code] --> E
    D[Your own list] --> E
    E -->|what each file names| E
```

This is not the opposite of "Find Unused Files" from **Chapter 72d**. That search asks if anybody names a file. Here, somebody must name it whom the game reaches from its beginning. If an old scene names a texture, and nobody names the old scene, both stay at home.

Your own list is for the names that no search can find, such as `"assets/" + song + ".ogg"`. It is in the project file, so everybody who works on the project has the same one.

### Which Linux?

A program for Linux uses the C library of the system. If it was built with version 2.43, it may ask for functions that version 2.38 does not have, and then it does not start. A newer version is never a problem. The names of these versions stand as text in every program, so we can tell you the oldest Linux on which your game runs.

---

## Step 1: A Game That Knows It Is Finished

An exported game must do two things in another way. It must not wait for new builds of its library: with `HotReload`, the engine copies the library into the user folder, and expects a stamp file next to it (**Chapter 66e**). And a Debug export should write the mistakes of OpenGL into the log.

So the paths file gets one more entry. The one from CMake never has it.

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff
 		/** The library in a paths file, without opening it. Empty if the file is for another project (Chapter 72j). */
 		static std::filesystem::path ReadGameLibrary(const std::filesystem::path& pathsFile, const std::filesystem::path& projectFile);

+		/** "Release", "Test" or "Debug" if this is a finished game that the editor has exported. Otherwise empty (Chapter 73c). */
+		static const std::string& GetExport() { return s_Export; }
+
 		/**
 		 * Text for the log and for libraries. On Windows, path.string() loses some characters.
 		 */
...
 		static std::filesystem::path s_ProjectFile;
 		static ProjectSettings s_Project;  // Chapter 73
 		static std::filesystem::path s_GameLibrary;
+		static std::string s_Export;  // Chapter 73c
 		static std::string s_UserFolder;  // Empty: the one of the project
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 	fs::path Paths::s_ProjectFile;
 	ProjectSettings Paths::s_Project;
 	fs::path Paths::s_GameLibrary;
+	std::string Paths::s_Export;
 	std::string Paths::s_UserFolder;

 	// JSON files and our source code are UTF-8. A path made from a std::string is not, on Windows
...
 			return error;
 		const std::string library = ReadText(paths, "library");  // Chapter 66d
 		s_GameLibrary = library.empty() ? fs::path() : file.parent_path() / FromUtf8(library);
+		s_Export = ReadText(paths, "export");  // Chapter 73c
 		return "";
 	}

...
 		s_Resources = resources;
 		s_Assets = s_ProjectFile = s_GameLibrary = fs::path();
 		s_Project = {};
+		s_Export.clear();

 		std::error_code ignored;
 		if (!fs::is_directory(s_Resources / "shaders", ignored))
```

**Update `VizEngine/src/VizEngine/EntryPoint.h`:**

```diff
 		VP_CORE_INFO("Log file: {}", VizEngine::Paths::ToUtf8(logFile));

 	VizEngine::EngineConfig config = VizEngine::MakeConfig(VizEngine::Paths::GetProject());  // Chapter 73
+	if (const std::string& kind = VizEngine::Paths::GetExport(); !kind.empty())  // Chapter 73c
+	{
+		config.HotReload = false;
+		config.GraphicsDebug = kind == "Debug";
+	}
 	auto app = VizEngine::CreateApplication(config);
 	const bool success = VizEngine::Engine::Get().Run(std::move(app), config);
 	// No delete needed - unique_ptr ownership transferred to Engine
```

The next change is for Linux. A program contains a list of folders in which the system looks for its libraries.

**Update `Player/CMakeLists.txt`:**

```diff
     target_compile_options(Player PRIVATE -Wall -Wextra -Wpedantic)
 endif()

+# The editor copies this program next to the engine library of an exported game (Chapter 73c). $ORIGIN is its folder.
+# Also in the build folder, where CMake would write the complete path of our computer into it
+if(UNIX)
+    set_target_properties(Player PROPERTIES INSTALL_RPATH "$ORIGIN;$ORIGIN/../lib" BUILD_WITH_INSTALL_RPATH ON)
+endif()
+
 # A part of the package (Chapter 68). A game has to know where the player is, see vizpsyche_add_game()
 add_executable(VizPsyche::Player ALIAS Player)
 install(TARGETS Player EXPORT VizPsycheTargets)
```

- **`$ORIGIN`** is not a variable of CMake. It goes into the program as it is, and the system replaces it with the folder of the program when it starts.
- **Two entries**: in an exported game, the engine library is next to the player. In the installed engine, and in our build folder, it is in `lib` next to `bin`.
- **Windows** needs none of this. It always looks into the folder of the program first.

---

## Step 2: Which Files Go Along

**Create `Editor/src/Core/ExportFiles.h`:**

```cpp
// Editor/src/Core/ExportFiles.h
// Chapter 73c: Export — which files of the project a finished game needs, and why.

#pragma once

#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	/** In the project file, so everybody who works on the project has them. */
	struct ExportSettings
	{
		std::string Program;              // Its name, without .exe. Empty: the name of the project without spaces
		std::vector<std::string> Always;  // Files and folders that nobody names, such as "assets/music"

		std::string GetProgram() const;

		bool operator==(const ExportSettings&) const = default;
	};

	ExportSettings ReadExportSettings();
	void WriteExportSettings(ExportSettings settings);

	struct ExportFile
	{
		std::string Path;    // Such as "assets/duck.png"
		std::string Reason;  // Who names it
		std::uintmax_t Size = 0;
		bool IsMissing = false;  // Somebody names it, but it is not there

		bool operator==(const ExportFile&) const = default;
	};

	/**
	 * Begins with the first scene, the icon, the keys, the code and the list Always, and follows every name.
	 * Can run in any thread, if nobody opens another project in the meantime.
	 */
	std::vector<ExportFile> ListExport(const std::vector<std::string>& always);

	/** The license files in the folders of these assets, and in those above. */
	std::vector<std::filesystem::path> FindLicenses(const std::vector<ExportFile>& files);
}
```

**Create `Editor/src/Core/ExportFiles.cpp`:**

```cpp
// Editor/src/Core/ExportFiles.cpp

#include "ExportFiles.h"
#include "AssetFiles.h"
#include "AssetList.h"
#include "AssetUsers.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <cctype>
#include <set>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	// ----- The entry in the project file -----

	std::string ExportSettings::GetProgram() const
	{
		if (!Program.empty()) return Program;
		std::string name = Paths::GetProjectName();
		std::erase(name, ' ');
		return name;
	}

	static void Describe(VizEngine::FieldFile& file, ExportSettings& settings)
	{
		file.AddGroup("export", settings)
			.Field("program", &ExportSettings::Program)
			.Field("always", &ExportSettings::Always);
	}

	ExportSettings ReadExportSettings()
	{
		ExportSettings settings;
		VizEngine::FieldFile file(Paths::GetProjectFile());
		Describe(file, settings);
		file.Read();
		for (std::string& path : settings.Always) path = Paths::Clean(path);
		std::erase(settings.Always, "");
		return settings;
	}

	void WriteExportSettings(ExportSettings settings)
	{
		VizEngine::FieldFile file(Paths::GetProjectFile());
		Describe(file, settings);
		file.Save();
	}

```

The project file already belongs to `ProjectSettings` (**Chapter 73**). But the engine has no use for this entry, so it does not learn about it. `WriteProject()` leaves alone what it does not know, and so does `FieldFile` (**Chapter 67c**). Two classes can write into one file, as long as each one keeps to its own part.

**Continue `Editor/src/Core/ExportFiles.cpp`:**

```cpp
	// ----- What goes along -----

	std::vector<ExportFile> ListExport(const std::vector<std::string>& always)
	{
		const ProjectFiles project = ListProject();
		std::vector<ExportFile> files;
		std::set<std::string> known;
		const auto addFile = [&](const std::string& path, const std::string& reason)
		{
			if (!known.insert(path).second) return;
			std::error_code error;
			const std::uintmax_t size = fs::file_size(Paths::Resolve(path), error);
			files.push_back({ path, reason, error ? 0 : size, static_cast<bool>(error) });
		};
		const auto add = [&](std::string path, const std::string& reason)
		{
			// The shaders of the engine always go along. An absolute path is on no other computer
			while (path.ends_with('/')) path.pop_back();
			if (path != "assets" && !path.starts_with("assets/")) return;
			if (!std::binary_search(project.Folders.begin(), project.Folders.end(), path))
			{
				addFile(path, reason);
				return;
			}
			// Code such as "assets/levels/" + name can mean everything in there
			for (const std::string& file : project.Files)
				if (file.starts_with(path + "/")) addFile(file, reason);
		};

		add(Paths::Clean(Paths::GetStartScene()), "First scene");
		add(Paths::Clean(Paths::GetProject().Icon), "Icon");
		if (std::binary_search(project.Files.begin(), project.Files.end(), "assets/input.json"))
			add("assets/input.json", "Keys of the game");  // The engine reads it without being asked (Chapter 64)
		for (const std::string& path : always) add(path, "Always");
		for (const auto& [path, lines] : UserSearch().Look(project, {}).Code)
			add(path, lines.front().File + ":" + std::to_string(lines.front().Line));

		// The list grows while we go through it (Chapter 72c)
		AssetFiles reader;
		for (size_t i = 0; i < files.size(); i++)
		{
			const std::string user = files[i].Path;  // A copy, because the list can move to another place
			for (const std::string& path : reader.GetUses(user)) add(path, user);
		}
		std::sort(files.begin(), files.end(), [](const ExportFile& a, const ExportFile& b) { return a.Path < b.Path; });
		return files;
	}

	std::vector<fs::path> FindLicenses(const std::vector<ExportFile>& files)
	{
		std::set<std::string> folders;
		for (const ExportFile& file : files)
			for (std::string folder = GetFolder(file.Path); !folder.empty() && folders.insert(folder).second;) folder = GetFolder(folder);

		std::vector<fs::path> licenses;
		for (const std::string& file : ListProject().Files)
		{
			std::string name = file.substr(file.rfind('/') + 1);
			std::transform(name.begin(), name.end(), name.begin(), [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
			const bool isLicense = name.starts_with("LICENSE") || name.starts_with("LICENCE") || name.starts_with("COPYING") || name.starts_with("CREDITS");
			if (isLicense && folders.contains(GetFolder(file))) licenses.push_back(Paths::Resolve(file));
		}
		return licenses;
	}
}
```

- **The list grows while the loop goes through it.** This is how **Chapter 72c** follows a chain without a function that calls itself. `known` makes sure that two files that name each other do not go on forever.
- **`Reason`** is the first one who has named the file. When you wonder why a file of 30 MB is in your game, the window has the answer.
- **A folder in the code** means all files in it. `"assets/levels/" + name` could be any of them.
- **`assets/input.json`** is named by nobody. The engine opens it without being asked (**Chapter 64**). Without this line, an exported game would not react to a single key.
- **Something missing stays in the list.** Maybe the name is only in a comment, and maybe the texture is really gone. The export cannot know it, so it tells you.
- **`FindLicenses()`** also looks into the folders above. A license is often next to the folder with the textures, and not in it.

A file on your own list is used, even if nobody names it. "Find Unused Files" must know that, or it would offer to delete your music:

**Update `Editor/src/Core/AssetUsers.cpp`:**

```diff
 #include "AssetUsers.h"
+#include "ExportFiles.h"

 #include <VizEngine/Core/Paths.h>

...
 		for (const auto& [user, text] : unsaved) add(user, FindNames(text));
 		for (const std::string& path : { Paths::GetStartScene(), Paths::GetProject().Icon })  // Chapter 73
 			if (!path.empty()) add(Paths::ToUtf8(Paths::GetProjectFile().filename()), { Paths::Clean(path) });
+		for (const std::string& path : ReadExportSettings().Always)  // Chapter 73c
+			add(Paths::ToUtf8(Paths::GetProjectFile().filename()), { path });

 		for (const fs::path& file : ListCode())
 		{
```

The licenses of the libraries ask for one thing: their text goes along with the program. It is one file for all of them, and you can download it:

```bash
# Windows
curl.exe -L -o VizEngine\src\resources\licenses.txt https://github.com/altpsyche/vis-psyche/raw/9f314043af7c8b3837dab63199e4ae88ad6f1a8d/VizEngine/src/resources/licenses.txt

# Linux
curl -L -o VizEngine/src/resources/licenses.txt https://github.com/altpsyche/vis-psyche/raw/9f314043af7c8b3837dab63199e4ae88ad6f1a8d/VizEngine/src/resources/licenses.txt
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/CopyChanges.h
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
+    src/Core/ExportFiles.cpp
+    src/Core/ExportFiles.h
     src/Core/FieldEditing.cpp
     src/Core/FieldEditing.h
     src/Core/FileChanges.cpp
```

---

## Step 3: Changing a Finished Program

On Windows, a program says in its file if it wants a console and which icon it has. We could build two more players for that. But the editor has to work without the source code of the player, because the installed engine does not contain it. So we change the copy.

**Create `Editor/src/Core/ProgramFile.h`:**

```cpp
// Editor/src/Core/ProgramFile.h
// Chapter 73c: Export — changes in a program that is already built, and what it needs from the system.

#pragma once

#include <VizEngine/Core/Image.h>

#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	/**
	 * A program for Windows opens no console any more. Works on every system.
	 * @return False if this is no such program
	 */
	bool RemoveConsole(const std::filesystem::path& program);

	/** One size of an icon, as Windows wants it inside of a program. The picture gets transparent edges if it is not square. */
	std::vector<unsigned char> MakeIcon(VizEngine::Image picture, int size);

	/** For the file manager. Only possible on Windows, elsewhere it does nothing. @return False if it has failed */
	bool SetIcon(const std::filesystem::path& program, const VizEngine::Image& picture);

	/**
	 * A program for Linux runs on systems with the same version of the C and C++ libraries, or a newer one.
	 * @return Such as "GLIBC 2.38 and GLIBCXX 3.4.31". Empty for other files
	 */
	std::string GetNeededLibraries(const std::vector<std::filesystem::path>& files);
}
```

**Create `Editor/src/Core/ProgramFile.cpp`:**

```cpp
// Editor/src/Core/ProgramFile.cpp

#include "ProgramFile.h"

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iterator>

#ifdef _WIN32
	#include <windows.h>
#endif

namespace fs = std::filesystem;

namespace Editor
{
	// Little endian, as in all files of Windows
	static void Append(std::vector<unsigned char>& data, uint32_t value, int bytes)
	{
		for (int i = 0; i < bytes; i++) data.push_back(static_cast<unsigned char>(value >> (8 * i)));
	}

	static uint32_t ReadNumber(std::fstream& file, std::streamoff place, int bytes)
	{
		unsigned char data[4] = {};
		file.seekg(place);
		file.read(reinterpret_cast<char*>(data), bytes);
		return data[0] | data[1] << 8 | data[2] << 16 | static_cast<uint32_t>(data[3]) << 24;
	}

	bool RemoveConsole(const fs::path& program)
	{
		std::fstream file(program, std::ios::in | std::ios::out | std::ios::binary);
		if (!file || ReadNumber(file, 0, 2) != 0x5A4D) return false;  // "MZ"
		const std::streamoff header = ReadNumber(file, 60, 4);
		if (ReadNumber(file, header, 4) != 0x4550) return false;      // "PE"

		// After "PE" and 20 bytes about the file comes the part for the loader. Its byte 68 is the kind of program
		const std::streamoff place = header + 24 + 68;
		constexpr char window = 2;  // 3: with a console
		file.seekp(place);
		file.write(&window, 1);
		return file.good();
	}

```

At byte 60 of each Windows program stands where its header begins. The header has a number for the kind of the program: 3 with a console, 2 without. We change one byte. The `wmain()` of the player stays, because the linker has already written down where the program starts.

This function needs no Windows, only a file. So the tests can run it everywhere.

**Continue `Editor/src/Core/ProgramFile.cpp`:**

```cpp
	std::vector<unsigned char> MakeIcon(VizEngine::Image picture, int size)
	{
		picture.Shrink(size);
		const int left = (size - picture.Width) / 2, top = (size - picture.Height) / 2;

		// A header, the colors, and a mask that nobody needs since pictures have an alpha channel
		std::vector<unsigned char> data;
		Append(data, 40, 4);
		Append(data, size, 4);
		Append(data, 2 * size, 4);  // With the mask
		Append(data, 1, 2);
		Append(data, 32, 2);        // Bits of a pixel
		data.resize(40);
		for (int y = size - 1; y >= 0; y--)  // The lowest row comes first
		{
			for (int x = 0; x < size; x++)
			{
				const int column = x - left, row = y - top;
				const bool isInside = column >= 0 && column < picture.Width && row >= 0 && row < picture.Height;
				const unsigned char* pixel = isInside ? &picture.Pixels[4 * (static_cast<size_t>(row) * picture.Width + column)] : nullptr;
				for (const int channel : { 2, 1, 0, 3 }) data.push_back(pixel ? pixel[channel] : 0);  // Blue is the first one
			}
		}
		data.resize(data.size() + static_cast<size_t>((size + 31) / 32 * 4) * size);
		return data;
	}

	bool SetIcon([[maybe_unused]] const fs::path& program, [[maybe_unused]] const VizEngine::Image& picture)
	{
#ifdef _WIN32
		const HANDLE update = BeginUpdateResourceW(program.c_str(), FALSE);
		if (!update) return false;
		const WORD language = MAKELANGID(LANG_NEUTRAL, SUBLANG_NEUTRAL);

		// The sizes, and a list of them. Windows takes the one that fits best
		std::vector<unsigned char> list;
		const std::vector<int> sizes = { 16, 24, 32, 48, 64, 128, 256 };
		Append(list, 0, 2);
		Append(list, 1, 2);  // Icons, and not cursors
		Append(list, static_cast<uint32_t>(sizes.size()), 2);
		bool isGood = true;
		for (size_t i = 0; i < sizes.size(); i++)
		{
			std::vector<unsigned char> icon = MakeIcon(picture, sizes[i]);
			const WORD number = static_cast<WORD>(i + 1);
			isGood &= UpdateResourceW(update, MAKEINTRESOURCEW(3), MAKEINTRESOURCEW(number), language, icon.data(), static_cast<DWORD>(icon.size())) != 0;  // RT_ICON
			Append(list, sizes[i] % 256, 1);  // 256 does not fit into a byte, and is written as 0
			Append(list, sizes[i] % 256, 1);
			Append(list, 0, 2);
			Append(list, 1, 2);
			Append(list, 32, 2);
			Append(list, static_cast<uint32_t>(icon.size()), 4);
			Append(list, number, 2);
		}
		isGood &= UpdateResourceW(update, MAKEINTRESOURCEW(14), MAKEINTRESOURCEW(1), language, list.data(), static_cast<DWORD>(list.size())) != 0;  // RT_GROUP_ICON
		return EndUpdateResourceW(update, !isGood) && isGood;
#else
		return true;
#endif
	}

```

- **An icon is an old picture format**: rows from below, and blue first. The mask at its end says which pixels are transparent. Since pictures have an alpha channel, nobody looks at it, but it must be there.
- **Seven sizes.** Windows shows 16 pixels in a list and 256 on a large tile. If one is missing, it stretches another.
- **`UpdateResourceW()`** collects the changes, and `EndUpdateResourceW()` writes the file. It exists only on Windows. That costs us nothing, because the player for Windows can only be exported there.

**Continue `Editor/src/Core/ProgramFile.cpp`:**

```cpp
	// ----- Linux -----

	// The names of all versions that a program uses stand in it as text, such as GLIBC_2.38
	static std::vector<int> FindNewest(const std::string& data, const std::string& name)
	{
		std::vector<int> newest;
		for (size_t place = data.find(name); place != std::string::npos; place = data.find(name, place))
		{
			place += name.size();
			std::vector<int> version;
			for (const char* text = data.c_str() + place; *text >= '0' && *text <= '9';)
			{
				char* end = nullptr;
				version.push_back(static_cast<int>(std::strtol(text, &end, 10)));
				text = *end == '.' ? end + 1 : end;
			}
			newest = std::max(newest, version);
		}
		return newest;
	}

	std::string GetNeededLibraries(const std::vector<fs::path>& files)
	{
		std::string result;
		for (const std::string name : { "GLIBC", "GLIBCXX" })
		{
			std::vector<int> newest;
			for (const fs::path& path : files)
			{
				std::ifstream stream(path, std::ios::binary);
				const std::string data{ std::istreambuf_iterator<char>(stream), {} };
				if (data.starts_with("\x7F" "ELF")) newest = std::max(newest, FindNewest(data, name + "_"));
			}
			if (newest.empty()) continue;
			result += (result.empty() ? "" : " and ") + name + " ";
			for (size_t i = 0; i < newest.size(); i++) result += (i > 0 ? "." : "") + std::to_string(newest[i]);
		}
		return result;
	}
}
```

The versions are compared number by number, as `std::vector` does it. As texts, "2.4" would be newer than "2.38".

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/PlayMode.h
     src/Core/Previews.cpp
     src/Core/Previews.h
+    src/Core/ProgramFile.cpp
+    src/Core/ProgramFile.h
     src/Core/Programs.cpp
     src/Core/Programs.h
     src/Core/ProjectDocument.cpp
```

---

## Step 4: Making the Folder

`GameBuild` from **Chapter 72j** can run CMake and the compiler. It gets a folder of its own for the export. Otherwise, each export would throw away the build of the editor, and the next change of your code would take as long as the first build.

**Update `Editor/src/Core/GameBuild.h`:**

```diff
 	/** A number that is different after somebody has saved, added or deleted a source file. Can run in any thread. */
 	uint64_t GetCodeStamp(const std::filesystem::path& folder);

+	/** "Release" for example: how the engine of this editor was built (Chapter 73c). */
+	std::string GetEngineType();
+
 	class GameBuild
 	{
 	public:
...
 		std::function<void(BuildLevel level, const std::string& line)> OnLine;
 		std::function<void()> OnEnd;

-		/** @param projectFile Of the open project. @param package See FindPackage() */
-		GameBuild(const std::filesystem::path& projectFile, std::filesystem::path package);
+		/** @param projectFile Of the open project. @param package See FindPackage(). @param folder For the build, seen from the project */
+		GameBuild(const std::filesystem::path& projectFile, std::filesystem::path package, const std::filesystem::path& folder = "build/editor");

 		/** Is there something to build? */
 		bool IsPossible() const { return m_IsPossible; }
```

**Update `Editor/src/Core/GameBuild.cpp`:**

```diff
 		return stamp;
 	}

-	GameBuild::GameBuild(const fs::path& projectFile, fs::path package)
-		: m_ProjectFile(projectFile), m_Project(projectFile.parent_path()), m_Folder(m_Project / "build/editor"), m_Package(std::move(package))
+	std::string GetEngineType() { return EDITOR_BUILD_TYPE; }
+
+	GameBuild::GameBuild(const fs::path& projectFile, fs::path package, const fs::path& folder)
+		: m_ProjectFile(projectFile), m_Project(projectFile.parent_path()), m_Folder(m_Project / folder), m_Package(std::move(package))
 	{
 		m_IsPossible = !m_Package.empty() && HasGameCode(m_Project);
 	}
```

Now the class that does the work. It has three steps: build, copy, zip.

**Create `Editor/src/Core/GameExport.h`:**

```cpp
// Editor/src/Core/GameExport.h
// Chapter 73c: Export — builds the game for players, and makes a folder that runs on other computers.

#pragma once

#include "ExportFiles.h"
#include "GameBuild.h"
#include "Programs.h"

#include <atomic>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <future>
#include <memory>
#include <string>
#include <vector>

namespace Editor
{
	/** What each user chooses. */
	struct ExportOptions
	{
		enum KindChoice { Release, Test, Debug };

		int Kind = Release;
		std::string Folder;  // The folder of the game is made in it. Empty: build/export/<kind> in the project
		bool Zip = false;
	};
	const char* GetExportName(int kind);

	/** Where the folder of the game is made, as a complete path. */
	std::filesystem::path GetExportFolder(const ExportOptions& options);

	/**
	 * An export replaces the one before it. Nothing else may be deleted.
	 * @return Why this folder cannot become the folder of the game, or an empty text
	 */
	std::string CheckExportFolder(const std::filesystem::path& folder);

	enum class ExportState { None, Building, Copying, Zipping, Done, Failed };

	struct ExportResult
	{
		std::filesystem::path Folder;
		std::filesystem::path Program;
		std::filesystem::path Zip;
		std::uintmax_t Size = 0;
		std::string Needs;  // See GetNeededLibraries()
		std::string Fault;
		std::vector<std::string> Warnings;
	};

	class GameExport
	{
	public:
		std::function<void(BuildLevel level, const std::string& line)> OnLine;

		/** @param package See FindPackage() */
		explicit GameExport(std::filesystem::path package) : m_Package(std::move(package)) {}
		~GameExport() { Stop(); }

		/** Why the open project cannot be exported at all, or an empty text. */
		std::string CheckProject() const;

		/** @param build Compiler and arguments for CMake come from there */
		void Start(const ExportOptions& options, const BuildOptions& build);
		void Stop();

		/** In each frame. */
		void Update();

		ExportState GetState() const { return m_State; }
		bool IsWorking() const { return m_State == ExportState::Building || m_State == ExportState::Copying || m_State == ExportState::Zipping; }
		float GetProgress() const;
		const ExportResult& GetResult() const { return m_Result; }

	private:
		struct Job;  // Everything that the thread needs

		void OnBuilt();
		void OnCopied();
		void Say(BuildLevel level, const std::string& line) const { if (OnLine) OnLine(level, line); }
		void End(const std::string& fault);

		std::filesystem::path m_Package;
		ExportOptions m_Options;
		ExportState m_State = ExportState::None;
		ExportResult m_Result;

		std::unique_ptr<GameBuild> m_Build;
		Process m_Zip;
		std::string m_ZipOutput;

		std::atomic<bool> m_IsStopped = false;
		std::atomic<float> m_Copied = 0.0f;
		std::future<ExportResult> m_Copy;  // Its destructor waits for the thread, so it comes last
	};
}
```

**Create `Editor/src/Core/GameExport.cpp`:**

```cpp
// Editor/src/Core/GameExport.cpp

#include "GameExport.h"
#include "FileChanges.h"
#include "ProgramFile.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/ProjectSettings.h>

#include <algorithm>
#include <chrono>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <thread>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static constexpr const char* s_Names[] = { "Release", "Test", "Debug" };
	static constexpr int s_BuildTypes[] = { 1, 2, 0 };  // In the list of BuildOptions::Type

#ifdef _WIN32
	static constexpr const char* s_ProgramEnding = ".exe";
	static constexpr const char* s_Player = "Player.exe";
	static constexpr const char* s_Engine = "VizEngine.dll";
#else
	static constexpr const char* s_ProgramEnding = "";
	static constexpr const char* s_Player = "Player";
	static constexpr const char* s_Engine = "libVizEngine.so";
#endif

	static fs::path ToPath(const std::string& text) { return fs::path(std::u8string(text.begin(), text.end())); }

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}

	const char* GetExportName(int kind) { return s_Names[std::clamp(kind, 0, 2)]; }

	fs::path GetExportFolder(const ExportOptions& options)
	{
		const fs::path project = Paths::GetProjectFile().parent_path();
		return (project / (options.Folder.empty() ? ToPath("build/export") / GetExportName(options.Kind) : ToPath(options.Folder))).lexically_normal();
	}

```

**Continue `Editor/src/Core/GameExport.cpp`:**

```cpp
	// ----- What may be replaced -----

	// Next to the program, with the entry "export" that no other paths file has
	static bool IsExport(const fs::path& folder)
	{
		std::error_code error;
		for (const auto& entry : fs::directory_iterator(folder, error))
			if (Paths::ToUtf8(entry.path().filename()).ends_with(".paths.json") && ReadText(entry.path()).find("\"export\"") != std::string::npos) return true;
		return false;
	}

	std::string CheckExportFolder(const fs::path& folder)
	{
		std::error_code error;
		if (!fs::exists(folder, error)) return "";
		if (!fs::is_directory(folder, error)) return Paths::ToUtf8(folder) + " is a file";
		if (fs::is_empty(folder, error) || IsExport(folder)) return "";
		return Paths::ToUtf8(folder) + " has other files in it, and an export would delete them";
	}

	std::string GameExport::CheckProject() const
	{
		if (Paths::GetProjectFile().empty()) return "No project is open";
		if (m_Package.empty()) return "There is no lib/cmake/VizPsyche next to the folder of the editor";
		if (!HasGameCode(Paths::GetProjectFile().parent_path())) return "The CMakeLists.txt of this project makes no game with find_package(VizPsyche) and vizpsyche_add_game()";
		const std::string program = ReadExportSettings().GetProgram();
		if (const std::string fault = CheckFileName(program); !fault.empty()) return fault;
		if (program == "assets" || program == "engine") return "The program cannot have the name of the folder " + program;
		return "";
	}

```

**An export deletes a folder**, and the user chooses where. If somebody chooses the folder with their photos, and the game is called "Photos", nothing may happen to them. So we only replace a folder that is empty, or that contains a paths file with the entry `export`. No other program writes that.

**Continue `Editor/src/Core/GameExport.cpp`:**

```cpp
	// ----- Copying, in a thread of its own -----

	struct GameExport::Job
	{
		ExportOptions Options;
		std::string Program;
		fs::path Target;   // The folder of the game
		fs::path Library;  // The code of the game
		fs::path Player;
		fs::path Engine;
		fs::path Resources;
		VizEngine::ProjectSettings Project;
		std::vector<std::string> Always;
		std::atomic<bool>* IsStopped = nullptr;
		std::atomic<float>* Progress = nullptr;

		ExportResult Run() const;
		void Fill(const fs::path& folder, ExportResult& result) const;
		void Finish(const fs::path& folder, ExportResult& result) const;
	};

	// The exceptions of std::filesystem name the file and what went wrong
	static void Copy(const fs::path& from, const fs::path& to)
	{
		fs::create_directories(to.parent_path());
		fs::copy_file(from, to);
		fs::permissions(to, fs::perms::owner_write, fs::perm_options::add);  // Or the next export could not delete it
	}

	static void Write(const fs::path& file, const std::string& text)
	{
		if (!WriteText(file, text)) throw std::runtime_error(Paths::ToUtf8(file) + " cannot be written");
	}

	void GameExport::Job::Fill(const fs::path& folder, ExportResult& result) const
	{
		// The program, under the name of the game
		result.Program = folder / ToPath(Program + s_ProgramEnding);
		Copy(Player, result.Program);
		Copy(Engine, folder / Engine.filename());
		Copy(Library, folder / Library.filename());

		// Only what players need, and only names without a folder of this computer
		Write(fs::path(result.Program).replace_extension(".paths.json"), "{\n  \"engine\": \"engine\",\n  \"project\": \"" + Program + ".vizproject\",\n  \"library\": \""
			+ Paths::ToUtf8(Library.filename()) + "\",\n  \"export\": \"" + GetExportName(Options.Kind) + "\"\n}\n");
		VizEngine::ProjectSettings project = Project;
		project.Assets = "assets";
		Write(folder / ToPath(Program + ".vizproject"), VizEngine::WriteProject("", project));

		fs::create_directories(folder / "engine");
		fs::copy(Resources / "shaders", folder / "engine/shaders", fs::copy_options::recursive);

		const std::vector<ExportFile> files = ListExport(Always);
		std::uintmax_t size = 1, done = 0;
		for (const ExportFile& file : files) size += file.Size;
		fs::create_directories(folder / "assets");
		for (const ExportFile& file : files)
		{
			if (*IsStopped) return;
			if (file.IsMissing) result.Warnings.push_back(file.Path + " is missing. " + file.Reason + " names it");
			else Copy(Paths::Resolve(file.Path), folder / ToPath(file.Path));
			done += file.Size;
			*Progress = static_cast<float>(static_cast<double>(done) / static_cast<double>(size));
		}

		std::string licenses = ReadText(Resources / "licenses.txt");
		for (const fs::path& license : FindLicenses(files))
			licenses += "\n\n========== " + Paths::ToUtf8(license.lexically_relative(Paths::Resolve("assets")).generic_u8string()) + " ==========\n\n" + ReadText(license);
		Write(folder / "LICENSES.txt", licenses);
	}

```

- **`Job` has a copy of everything that the thread needs.** The user can go on with the editor in the meantime.
- **The project file is written from the settings**, and not copied. The list of extra files is only for us, and the asset folder always has the name `assets` in there.
- **`fs::perms::owner_write`**: a copy keeps the rights of its original. A file that can only be read, for example in a folder of a version control system, would make trouble in the next export.

**Continue `Editor/src/Core/GameExport.cpp`:**

```cpp
#ifndef _WIN32
	// Waits, because we are in a thread already
	static bool RunProgram(const std::vector<std::string>& command)
	{
		Process process;
		if (!process.Start(command)) return false;
		while (process.IsRunning())
		{
			process.Read();
			std::this_thread::sleep_for(std::chrono::milliseconds(5));
		}
		return process.GetExitCode() == 0;
	}
#endif

	void GameExport::Job::Finish(const fs::path& folder, ExportResult& result) const
	{
		const std::vector<fs::path> code = { result.Program, folder / Engine.filename(), folder / Library.filename() };
#ifdef _WIN32
		if (!Project.Icon.empty())
		{
			const VizEngine::Image icon = VizEngine::Image::Read(Paths::Resolve(Project.Icon), 256);
			if (icon.IsEmpty() || !SetIcon(result.Program, icon)) result.Warnings.push_back("The program has no icon, because " + Project.Icon + " cannot be used");
		}
		// Afterwards, because Windows writes the whole file again for the icon
		if (Options.Kind == ExportOptions::Release && !RemoveConsole(result.Program)) result.Warnings.push_back("The program will open a console");
		if (Options.Kind != ExportOptions::Release)
			for (const fs::path& file : { Engine, Library })  // For the debugger
				if (const fs::path symbols = fs::path(file).replace_extension(".pdb"); fs::exists(symbols)) Copy(symbols, folder / symbols.filename());
#else
		if (Options.Kind == ExportOptions::Release)
		{
			std::vector<std::string> command = { "strip", "--strip-unneeded" };
			for (const fs::path& file : code) command.push_back(Paths::ToUtf8(file));
			if (!RunProgram(command)) result.Warnings.push_back("The program strip has failed, so the game still contains its symbols and is larger");
		}
#endif
		result.Needs = GetNeededLibraries(code);
		for (const auto& entry : fs::recursive_directory_iterator(folder))
			if (entry.is_regular_file()) result.Size += entry.file_size();
	}

	ExportResult GameExport::Job::Run() const
	{
		// The old export stays until the new one is complete
		const auto getNeighbor = [this](const char* ending) { return Target.parent_path() / ToPath("." + Program + ending); };
		const fs::path next = getNeighbor(".new"), old = getNeighbor(".old");
		ExportResult result;
		std::error_code ignored;
		try
		{
			fs::remove_all(next);
			fs::create_directories(next);
			Fill(next, result);
			if (*IsStopped) throw std::runtime_error("The export was stopped");
			Finish(next, result);

			fs::remove_all(old);
			if (const std::string fault = CheckExportFolder(Target); !fault.empty()) throw std::runtime_error(fault);
			if (fs::exists(Target)) fs::rename(Target, old);
			fs::rename(next, Target, ignored);
			if (ignored)
			{
				if (fs::exists(old)) fs::rename(old, Target);
				throw std::runtime_error(Paths::ToUtf8(Target) + " cannot be replaced: " + ignored.message());
			}
			fs::remove_all(old, ignored);
			result.Folder = Target;
			result.Program = Target / result.Program.filename();
		}
		catch (const fs::filesystem_error& exception)
		{
			fs::remove_all(next, ignored);
			result.Fault = Paths::ToUtf8(exception.path1()) + (exception.path2().empty() ? "" : " to " + Paths::ToUtf8(exception.path2())) + ": " + exception.code().message();
		}
		catch (const std::exception& exception)
		{
			fs::remove_all(next, ignored);
			result.Fault = exception.what();
		}
		return result;
	}

```

- **The new folder is complete before the old one goes.** It has the name `.Gems.new` until then. If the disk is full, or a file cannot be read, you still have the old game.
- **`CheckExportFolder()` is asked a second time.** Between the first question and this line, the compiler was running, maybe for a minute.
- **First the icon, then the console.** `EndUpdateResourceW()` writes the whole file again, so our byte comes last.
- **`strip`** removes the names of all functions that nobody outside of the program needs. It is a part of every Linux with a compiler. If it fails, the game works and is only larger.

**Continue `Editor/src/Core/GameExport.cpp`:**

```cpp
	// ----- One step after the other -----

	void GameExport::Start(const ExportOptions& options, const BuildOptions& build)
	{
		if (IsWorking()) return;
		m_Options = options;
		m_Result = {};
		m_IsStopped = false;
		m_Copied = 0.0f;

		// What can be known now does not have to wait for the compiler
		std::string fault = CheckProject();
		if (fault.empty()) fault = CheckExportFolder(GetExportFolder(options) / ToPath(ReadExportSettings().GetProgram()));
		if (!fault.empty())
		{
			End(fault);
			return;
		}

		const std::string name = GetExportName(options.Kind);
		m_Build = std::make_unique<GameBuild>(Paths::GetProjectFile(), m_Package, "build/export-code/" + name);  // The build of the editor stays as it is
		m_Build->Options = build;
		m_Build->Options.Type = s_BuildTypes[std::clamp(options.Kind, 0, 2)];
		m_Build->Options.Arguments += " -DCMAKE_SKIP_RPATH=ON";  // Players do not need to know where our engine is
		m_Build->OnLine = [this](BuildLevel level, const std::string& line) { Say(level, line); };
		m_State = ExportState::Building;
		m_Build->Start();
	}

	void GameExport::Stop()
	{
		if (!IsWorking()) return;
		m_IsStopped = true;
		if (m_Build) m_Build->Stop();
		m_Zip.Stop();
		if (m_Copy.valid()) m_Copy.wait();
		m_Copy = {};
		std::error_code ignored;
		if (m_State == ExportState::Zipping) fs::remove(m_Result.Zip, ignored);
		End("The export was stopped");
	}

	void GameExport::Update()
	{
		if (m_State == ExportState::Building)
		{
			m_Build->Update(0.0);
			if (m_Build->GetState() == BuildState::Failed) End("The code cannot be built. The console says why");
			else if (!m_Build->IsWorking()) OnBuilt();
		}
		else if (m_State == ExportState::Copying && m_Copy.wait_for(std::chrono::seconds(0)) == std::future_status::ready)
			OnCopied();
		else if (m_State == ExportState::Zipping)
		{
			m_ZipOutput += m_Zip.Read();
			if (!m_Zip.IsRunning()) End(m_Zip.GetExitCode() == 0 ? "" : "The zip file cannot be written. " + m_ZipOutput);
		}
	}

	void GameExport::OnBuilt()
	{
		Job job;
		job.Options = m_Options;
		job.Library = m_Build->FindLibrary();
		if (job.Library.empty())
		{
			End("The build has made no game. CMakeLists.txt needs vizpsyche_add_game() with the file of this project");
			return;
		}
		const ExportSettings settings = ReadExportSettings();
		job.Program = settings.GetProgram();
		job.Always = settings.Always;
		job.Target = GetExportFolder(m_Options) / ToPath(job.Program);

		// Next to the editor. The library is in lib, except on Windows
		const fs::path programs = Paths::GetProgramFile().parent_path();
		std::error_code error;
		job.Player = programs / s_Player;
		job.Engine = fs::exists(programs / s_Engine, error) ? programs / s_Engine : m_Package / "lib" / s_Engine;
		job.Resources = Paths::Resolve("resources");
		job.Project = Paths::GetProject();
		job.IsStopped = &m_IsStopped;
		job.Progress = &m_Copied;
		m_State = ExportState::Copying;
		m_Copy = std::async(std::launch::async, [job = std::move(job)] { return job.Run(); });
	}

	void GameExport::OnCopied()
	{
		m_Result = m_Copy.get();
		for (const std::string& warning : m_Result.Warnings) Say(BuildLevel::Warning, warning);
		if (!m_Result.Fault.empty() || !m_Options.Zip)
		{
			End(m_Result.Fault);
			return;
		}
		// CMake is there, because it has built the game. The folder is in the zip too, so that unpacking makes only one
		const fs::path& folder = m_Result.Folder;
		m_Result.Zip = fs::path(folder) += ".zip";
		m_ZipOutput.clear();
		m_State = ExportState::Zipping;
		if (!m_Zip.Start({ "cmake", "-E", "chdir", Paths::ToUtf8(folder.parent_path()), "cmake", "-E", "tar", "cf",
			Paths::ToUtf8(m_Result.Zip.filename()), "--format=zip", Paths::ToUtf8(folder.filename()) })) End("CMake cannot be started");
	}

	void GameExport::End(const std::string& fault)
	{
		m_Result.Fault = fault;
		m_State = fault.empty() ? ExportState::Done : ExportState::Failed;
		if (!fault.empty()) Say(BuildLevel::Error, fault);
		else Say(BuildLevel::Note, "The game is in " + Paths::ToUtf8(m_Result.Folder));
	}

	float GameExport::GetProgress() const
	{
		return m_State == ExportState::Building ? m_Build->GetProgress() : m_State == ExportState::Copying ? m_Copied.load() : 0.0f;
	}
}
```

- **The simple mistakes come first.** Nobody wants to wait for a compiler, and then read that the name of the program contains a slash.
- **`CMAKE_SKIP_RPATH`** leaves out the complete path of the engine library, which CMake writes into the library of the game. The player has loaded the engine already, so the game does not have to look for it.
- **CMake makes the zip file.** It must be there, since it has just built the game. We do not need another library for it, and the zip file keeps the right to start the program.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/FolderList.h
     src/Core/GameBuild.cpp
     src/Core/GameBuild.h
+    src/Core/GameExport.cpp
+    src/Core/GameExport.h
     src/Core/GameScreen.cpp
     src/Core/GameScreen.h
     src/Core/Gizmo.cpp
```

---

## Step 5: From the Terminal

`GameExport` needs no window. So we can try it before there is one, and a server that builds your game each night can use it later.

**Create `Editor/src/Core/ExportCommand.h`:**

```cpp
// Editor/src/Core/ExportCommand.h
// Chapter 73c: Export — Editor --export Release MyGame.vizproject, for scripts and servers. Opens no window.

#pragma once

#include "GameExport.h"

#include <filesystem>
#include <optional>
#include <string>
#include <vector>

namespace Editor
{
	struct ExportCommand
	{
		static constexpr const char* Argument = "--export";
		static constexpr const char* Usage = "Editor --export Release|Test|Debug MyGame.vizproject [--to folder] [--zip]";

		ExportOptions Options;
		std::string Project;

		/** @param arguments Those after --export. @return Nothing if they make no sense */
		static std::optional<ExportCommand> Read(const std::vector<std::string>& arguments);

		/**
		 * The project is open and the log is there. Returns when the game is ready.
		 * @return False if something has failed. The log says what
		 */
		bool Run() const;
	};
}
```

**Create `Editor/src/Core/ExportCommand.cpp`:**

```cpp
// Editor/src/Core/ExportCommand.cpp

#include "ExportCommand.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Log.h>

#include <chrono>
#include <thread>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	std::optional<ExportCommand> ExportCommand::Read(const std::vector<std::string>& arguments)
	{
		ExportCommand command;
		bool hasKind = false;
		for (size_t i = 0; i < arguments.size(); i++)
		{
			const std::string& argument = arguments[i];
			if (argument == "--zip") command.Options.Zip = true;
			else if (argument == "--to" && i + 1 < arguments.size())
			{
				// Seen from the working directory, as everybody expects in a terminal
				const std::string& folder = arguments[++i];
				command.Options.Folder = Paths::ToUtf8(fs::absolute(std::u8string(folder.begin(), folder.end())));
			}
			else if (!hasKind)
			{
				for (int kind : { ExportOptions::Release, ExportOptions::Test, ExportOptions::Debug })
					if (argument == GetExportName(kind))
					{
						command.Options.Kind = kind;
						hasKind = true;
					}
				if (!hasKind) return {};
			}
			else if (command.Project.empty() && !argument.starts_with("--")) command.Project = argument;
			else return {};
		}
		if (command.Project.empty()) return {};
		return command;
	}

	bool ExportCommand::Run() const
	{
		// The compiler and the arguments from the preferences of this user
		GameBuild build(Paths::GetProjectFile(), {});
		VizEngine::FieldFile preferences(Paths::GetUserFile(".preferences.json"));
		build.DescribeOptions(preferences);
		preferences.Read();

		GameExport game(FindPackage(Paths::GetProgramFile()));
		game.OnLine = [](BuildLevel level, const std::string& line)
		{
			if (level == BuildLevel::Error) VP_ERROR("{}", line);
			else if (level == BuildLevel::Warning) VP_WARN("{}", line);
			else VP_INFO("{}", line);
		};
		game.Start(Options, build.Options);
		while (game.IsWorking())
		{
			game.Update();
			std::this_thread::sleep_for(std::chrono::milliseconds(10));
		}
		if (const std::string& needs = game.GetResult().Needs; !needs.empty()) VP_INFO("It needs a Linux with {}, or newer versions", needs);
		return game.GetState() == ExportState::Done;
	}
}
```

**Update `Editor/src/Main.cpp`:**

```diff
 #include "EditorApp.h"
+#include "Core/ExportCommand.h"
 #include "Core/Programs.h"
 #include "Core/ProjectList.h"
 #include "StartScreen.h"
...
 #include <memory>
 #include <optional>
 #include <string>
+#include <vector>

 using VizEngine::Paths;

...
 	return Paths::GetProgramFile().parent_path().parent_path() / "share/vizpsyche/resources";
 }

+// Chapter 73c
+static int ExportGame(const std::vector<std::string>& arguments, const std::filesystem::path& resources)
+{
+	VizEngine::Log::Init(Paths::GetUserFile(".export.log"));  // An editor that is open has the other one
+	const auto command = Editor::ExportCommand::Read(arguments);
+	if (!command)
+	{
+		VP_ERROR("This is how to export a game: {}", Editor::ExportCommand::Usage);
+		return 1;
+	}
+	const auto toPath = [](const std::string& text) { return std::filesystem::path(std::u8string(text.begin(), text.end())); };
+	const std::string file = Editor::FindProjectFile(toPath(command->Project));
+	const std::string fault = file.empty() ? "There is no project " + command->Project : Paths::OpenProject(toPath(file), resources);
+	if (!fault.empty())
+	{
+		VP_ERROR("{}", fault);
+		return 1;
+	}
+	return command->Run() ? 0 : 1;
+}
+
 #ifdef VP_PLATFORM_WINDOWS
 int wmain(int argc, wchar_t** argv)
 #else
...
 	Paths::SetUserFolder("Editor");
 	const std::filesystem::path argument = argc > 1 ? std::filesystem::path(argv[1]) : std::filesystem::path();
 	const std::filesystem::path resources = FindResources();
+	if (argument == Editor::ExportCommand::Argument)  // Chapter 73c
+	{
+		std::vector<std::string> arguments;
+		for (int i = 2; i < argc; i++) arguments.push_back(Paths::ToUtf8(argv[i]));
+		return ExportGame(arguments, resources);
+	}
 	Editor::ProjectList projects{ Editor::GetProjectListFile() };
 	projects.Load();

```

- **The log has another name.** Your editor can be open while a script exports, and two programs should not write into one file.
- **The exit code** is 0 or 1. A script does not read our log, but it sees this number.
- **The compiler from your preferences** is used here too, so both ways make the same game.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/CopyChanges.h
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
+    src/Core/ExportCommand.cpp
+    src/Core/ExportCommand.h
     src/Core/ExportFiles.cpp
     src/Core/ExportFiles.h
     src/Core/FieldEditing.cpp
```

Build the engine, and try it with one of your projects:

```text
# Windows
build\bin\Debug\Editor.exe --export Release "C:\path\to\Gems\Gems.vizproject"

# Linux
build/bin/Editor --export Release "/path/to/Gems/Gems.vizproject"
```

The last lines say where the game is. Move the folder to another place and start it.

---

## Step 6: The Window

The window writes into the project file, and so does the one from **Chapter 73**. That one must know about it, or its next change would be compared with an old text. And your list should be a step for the undo.

**Update `Editor/src/Core/ProjectDocument.h`:**

```diff
 		/** @return True if another program has changed the file. Then the settings are the new ones. Call it a few times per second */
 		bool Update();

+		/** After another part of the editor has written something into the file. Undo can take it back (Chapter 73c). */
+		void TakeChange();
+
 		bool IsChanged() const { return Settings != m_Saved; }

 	private:
```

**Update `Editor/src/Core/ProjectDocument.cpp`:**

```diff
 		if (m_Text == before) return false;
 		m_History.Clear();
 		return true;
+	}
+
+	void ProjectDocument::TakeChange()
+	{
+		const std::string before = m_Text;
+		Read();
+		if (m_Text != before) m_History.Add(m_File, before, m_Text);
 	}

 	std::string ProjectDocument::Save()
```

**Update `Editor/src/ProjectSettingsWindow.h`:**

```diff
 		/** From the asset browser. */
 		void SetStartScene(const std::string& path);

+		/** Another window has written something into the project file (Chapter 73c). */
+		void TakeChange();
+
 		/** In each frame, also while the window is closed. */
 		void Draw(const Theme& theme);

```

**Update `Editor/src/ProjectSettingsWindow.cpp`:**

```diff
 		Save();
 	}

+	void ProjectSettingsWindow::TakeChange()
+	{
+		m_Document.TakeChange();
+		Take();
+	}
+
 	void ProjectSettingsWindow::Save()
 	{
 		const std::string name = Paths::GetProjectName();
```

**Update `Editor/src/CodeCommands.h`:**

```diff
 		void Update(const Theme& theme);

 		bool IsWorking() const { return m_Build.IsWorking(); }
+		const BuildOptions& GetOptions() const { return m_Build.Options; }  // Chapter 73c

 		/** In the code editor of the user. @param line 0: a folder */
 		void Open(const std::filesystem::path& path, int line);
```

The list "Always take along..." shows files with their pictures, and folders. Until now, `Picker` could draw either pictures or icons in a list. With both, the names would not begin at the same place:

**Update `Editor/src/Panels/Picker.cpp`:**

```diff
 					if (hasPictures)
 					{
 						const std::string& asset = found[i]->Asset;
-						if (asset.empty()) ImGui::Dummy(ImVec2(height, height));  // "None"
+						if (asset.empty())  // "None", or a folder (Chapter 73c)
+						{
+							const ImVec2 corner = ImGui::GetCursorScreenPos();
+							ImGui::Dummy(ImVec2(height, height));
+							if (const char* icon = found[i]->Icon)
+							{
+								const ImVec2 size = ImGui::CalcTextSize(icon);
+								ImGui::GetWindowDrawList()->AddText(ImVec2(corner.x + 0.5f * (height - size.x), corner.y + 0.5f * (height - size.y)),
+									ImGui::GetColorU32(ImGuiCol_TextDisabled), icon);
+							}
+						}
 						else DrawAsset(GetPicture(asset), GetAssetKind(asset), height);
 						ImGui::SameLine();
 						// The folder is below the name
...
 						ImGui::PushStyleVarY(ImGuiStyleVar_ItemSpacing, 0.0f);
 						ImGui::BeginGroup();
 					}
-					if (found[i]->Icon)
+					if (found[i]->Icon && !hasPictures)
 					{
 						// The icons are not equally wide, but the names begin at the same place
 						const float left = ImGui::GetCursorPosX();
```

**Create `Editor/src/ExportWindow.h`:**

```cpp
// Editor/src/ExportWindow.h
// Chapter 73c: Export — makes a finished game out of the project, and shows what goes along.

#pragma once

#include "Commands.h"
#include "Core/GameExport.h"
#include "Core/Theme.h"
#include "Panels/FileDialog.h"
#include "Panels/Picker.h"

#include <spdlog/logger.h>

#include <functional>
#include <future>
#include <memory>
#include <string>
#include <vector>

namespace Editor
{
	class ExportWindow
	{
	public:
		std::function<BuildOptions()> GetBuildOptions;
		std::function<size_t()> CountUnsaved;
		std::function<void()> Save;                             // The scene and the materials
		std::function<void(const std::string& path)> ShowAsset;
		std::function<void()> OnSettings;                       // We have changed the project file

		ExportWindow();

		void AddCommands(std::vector<Command>& commands);
		void SetPictures(PictureSource source) { m_Picker.GetPicture = std::move(source); }

		/** In each frame, also while the window is closed. */
		void Draw(const Theme& theme);

		bool IsWorking() const { return m_Export.IsWorking() || (m_IsOpen && m_Folders.IsReading()); }

	private:
		void Start(bool runsAfterwards);
		void Update();
		void LoadOptions();
		void SaveOptions();
		void WriteSettings();
		void DrawOptions(const Theme& theme);
		void DrawAlways();
		void DrawFiles(const Theme& theme);
		void DrawResult(const Theme& theme);

		ExportOptions m_Options;
		ExportSettings m_Settings;
		GameExport m_Export;
		std::shared_ptr<spdlog::logger> m_Log;
		std::string m_Fault;           // Why the project cannot be exported
		std::string m_Message;         // After the last export, if something has failed
		bool m_RunsAfterwards = false;

		bool m_IsOpen = false;
		bool m_IsNew = false;
		FileDialog m_Folders;
		Picker m_Picker;

		std::vector<ExportFile> m_Files;
		double m_NextList = 0.0;
		std::future<std::vector<ExportFile>> m_Listing;  // Its destructor waits for the thread, so it comes last
	};
}
```

**Create `Editor/src/ExportWindow.cpp`:**

```cpp
// Editor/src/ExportWindow.cpp

#include "ExportWindow.h"
#include "Core/AssetList.h"
#include "Core/FolderList.h"
#include "Core/Programs.h"
#include "Icons.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Log.h>

#include <imgui.h>
#include <misc/cpp/imgui_stdlib.h>  // std::string
#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <chrono>
#include <utility>

namespace Editor
{
	using VizEngine::Paths;

	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }

	ExportWindow::ExportWindow()
		: m_Export(FindPackage(Paths::GetProgramFile())), m_Folders(Paths::GetUserFile(".files.json"))
	{
		m_Export.OnLine = [this](BuildLevel level, const std::string& line)
		{
			m_Log->log(level == BuildLevel::Error ? spdlog::level::err : level == BuildLevel::Warning ? spdlog::level::warn : spdlog::level::info, "{}", line);
		};
		LoadOptions();
	}

	// ----- What stays for the next time -----

	static void Describe(VizEngine::FieldFile& file, ExportOptions& options)
	{
		// Each project has a group of its own (Chapter 72)
		file.AddGroup(Paths::ToUtf8(Paths::GetProjectFile().generic_u8string()), options)
			.Choice("Kind", &ExportOptions::Kind, { "Release", "Test", "Debug" })
			.Field("Folder", &ExportOptions::Folder)
			.Field("Zip", &ExportOptions::Zip);
	}

	void ExportWindow::LoadOptions()
	{
		VizEngine::FieldFile file(Paths::GetUserFile(".exports.json"));
		Describe(file, m_Options);
		file.Read();
	}

	void ExportWindow::SaveOptions()
	{
		VizEngine::FieldFile file(Paths::GetUserFile(".exports.json"));
		Describe(file, m_Options);
		file.Save();
	}

	void ExportWindow::WriteSettings()
	{
		WriteExportSettings(m_Settings);
		OnSettings();
		m_NextList = 0.0;
	}

```

Kind, folder and zip file are your own choice, for each project. So they go into a file of the user. The name of the program and the list belong to the project.

**Continue `Editor/src/ExportWindow.cpp`:**

```cpp
	// ----- The export -----

	void ExportWindow::AddCommands(std::vector<Command>& commands)
	{
		commands.push_back({ "File", "Export...", "Ctrl+Shift+E", [this] { m_IsOpen = m_IsNew = true; } });
	}

	void ExportWindow::Start(bool runsAfterwards)
	{
		if (!m_Log)
		{
			const std::vector<spdlog::sink_ptr>& sinks = VizEngine::Log::GetClientLogger()->sinks();
			m_Log = std::make_shared<spdlog::logger>("Export", sinks.begin(), sinks.end());  // As in Chapter 72j
		}
		m_RunsAfterwards = runsAfterwards;
		m_Message.clear();
		m_Export.Start(m_Options, GetBuildOptions());
	}

	void ExportWindow::Update()
	{
		const bool wasWorking = m_Export.IsWorking();
		m_Export.Update();
		if (m_Listing.valid() && m_Listing.wait_for(std::chrono::seconds(0)) == std::future_status::ready)
		{
			m_Files = m_Listing.get();
			m_NextList = ImGui::GetTime() + 1.0;
		}
		if (wasWorking && m_Export.GetState() == ExportState::Done && m_RunsAfterwards
			&& !StartProgram({ Paths::ToUtf8(m_Export.GetResult().Program) })) m_Message = "The game cannot be started.";
		if (!m_IsOpen || m_Listing.valid() || ImGui::GetTime() < m_NextList || m_Export.IsWorking() || ImGui::IsAnyItemActive()) return;

		// Somebody can also change them in another program, or take a change back
		m_Settings = ReadExportSettings();
		m_Fault = m_Export.CheckProject();
		m_Listing = std::async(std::launch::async, ListExport, m_Settings.Always);
	}

```

- **`Update()` runs in each frame**, also while the window is closed. An export goes on when you close it.
- **The list is made in a thread**, once per second, because it reads the source files. It waits while you hold a widget. Otherwise, the text that you type would be replaced by the one from the file.

**Continue `Editor/src/ExportWindow.cpp`:**

```cpp
	// ----- What the user sees -----

	void ExportWindow::Draw(const Theme& theme)
	{
		Update();
		if (m_Folders.Draw(theme))
		{
			m_Options.Folder = m_Folders.GetPaths().front();
			SaveOptions();
		}
		if (!m_IsOpen) return;

		const float letter = ImGui::GetFontSize();
		if (std::exchange(m_IsNew, false)) ImGui::SetNextWindowFocus();
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_FirstUseEver, ImVec2(0.5f, 0.5f));
		ImGui::SetNextWindowSize(ImVec2(48.0f * letter, 40.0f * letter), ImGuiCond_FirstUseEver);
		if (ImGui::Begin("Export", &m_IsOpen, ImGuiWindowFlags_NoDocking | ImGuiWindowFlags_NoCollapse))
		{
			ImGui::BeginDisabled(m_Export.IsWorking());
			DrawOptions(theme);
			ImGui::SeparatorText("Files of the Game");
			DrawAlways();
			DrawFiles(theme);
			ImGui::EndDisabled();
			DrawResult(theme);
		}
		ImGui::End();
	}

	void ExportWindow::DrawOptions(const Theme& theme)
	{
		ImGui::PushItemWidth(-10.0f * ImGui::GetFontSize());
		ImGui::InputTextWithHint("Program", ExportSettings().GetProgram().c_str(), &m_Settings.Program);
		ImGui::SetItemTooltip("Name of the program and of its folder. Empty: the name of the project without spaces");
		if (ImGui::IsItemDeactivatedAfterEdit()) WriteSettings();

		static constexpr const char* s_Help[] = { "For players: fast and small. On Windows, it opens no console",
			"For people who report mistakes: fast, but a debugger can say where it has crashed",
			"To find a mistake on another computer: slow, with the assertions of your code, and the log has the mistakes of OpenGL" };
		bool hasChanged = false;
		for (const int kind : { ExportOptions::Release, ExportOptions::Test, ExportOptions::Debug })
		{
			if (kind > 0) ImGui::SameLine();
			hasChanged |= ImGui::RadioButton(GetExportName(kind), &m_Options.Kind, kind);
			ImGui::SetItemTooltip("%s", s_Help[kind]);
		}

		const std::string usual = std::string("build/export/") + GetExportName(m_Options.Kind);
		ImGui::InputTextWithHint("##Folder", usual.c_str(), &m_Options.Folder);
		ImGui::SetItemTooltip("The folder %s is made in here. Without a complete path, it begins at the project", m_Settings.GetProgram().c_str());
		hasChanged |= ImGui::IsItemDeactivatedAfterEdit();
		ImGui::SameLine(0.0f, ImGui::GetStyle().ItemInnerSpacing.x);
		if (ImGui::Button(Icons::FolderOpen))
			m_Folders.OpenForFolder("Where should the game be?", "Take This Folder", Paths::ToUtf8(GetExportFolder(m_Options)));
		ImGui::SetItemTooltip("Choose a folder");
		ImGui::SameLine(0.0f, ImGui::GetStyle().ItemInnerSpacing.x);
		ImGui::TextUnformatted("Folder");
		ImGui::PopItemWidth();

		hasChanged |= ImGui::Checkbox("Zip File", &m_Options.Zip);
		ImGui::SetItemTooltip("Next to the folder, ready to be sent");
		if (hasChanged) SaveOptions();

		ImGui::PushTextWrapPos(0.0f);
		if (!m_Fault.empty()) ImGui::TextColored(ToColor(theme.Error), "%s.", m_Fault.c_str());
		if (const std::string type = GetEngineType(); type != "Release")
			ImGui::TextColored(ToColor(theme.Warning), "This engine was built as %s, so every exported game is larger%s.", type.c_str(), type == "Debug" ? " and slower" : "");
		ImGui::PopTextWrapPos();
	}

```

**Continue `Editor/src/ExportWindow.cpp`:**

```cpp
	void ExportWindow::DrawAlways()
	{
		ImGui::SetNextItemWidth(18.0f * ImGui::GetFontSize());
		const bool isChosen = m_Picker.Draw("##Always", "Always take along...", []
		{
			std::vector<PickerItem> items;
			const ProjectFiles project = ListProject();
			for (const std::string& folder : project.Folders) items.push_back({ folder.substr(folder.rfind('/') + 1), folder, Icons::Folder });
			for (const std::string& file : project.Files)
			{
				const size_t name = file.rfind('/') + 1;
				items.push_back({ file.substr(name), file.substr(0, name) });
				items.back().Asset = file;
			}
			return items;
		});
		ImGui::SetItemTooltip("For files whose names your code puts together. All others are found");
		if (isChosen)
		{
			const PickerItem& item = m_Picker.GetChosen();
			const std::string path = item.Asset.empty() ? item.Folder : item.Asset;
			if (std::find(m_Settings.Always.begin(), m_Settings.Always.end(), path) == m_Settings.Always.end())
			{
				m_Settings.Always.push_back(path);
				WriteSettings();
			}
		}

		size_t removed = m_Settings.Always.size();
		for (size_t i = 0; i < m_Settings.Always.size(); i++)
		{
			ImGui::SameLine();
			const std::string& path = m_Settings.Always[i];
			if (ImGui::GetContentRegionAvail().x < ImGui::CalcTextSize(path.c_str()).x + 3.0f * ImGui::GetFontSize()) ImGui::NewLine();
			if (ImGui::Button((path + "  " + Icons::Remove + "##" + std::to_string(i)).c_str())) removed = i;
			ImGui::SetItemTooltip("Always goes along. Click: only if somebody names it");
		}
		if (removed < m_Settings.Always.size())
		{
			m_Settings.Always.erase(m_Settings.Always.begin() + static_cast<std::ptrdiff_t>(removed));
			WriteSettings();
		}
	}

	void ExportWindow::DrawFiles(const Theme& theme)
	{
		std::uintmax_t size = 0;
		size_t missing = 0;
		for (const ExportFile& file : m_Files) size += file.Size, missing += file.IsMissing;
		const size_t count = m_Files.size() - missing;
		ImGui::Text("%s", fmt::format("{} {}, {}", count, count == 1 ? "file" : "files", FormatSize(size)).c_str());
		if (missing > 0)
		{
			ImGui::SameLine();
			ImGui::TextColored(ToColor(theme.Warning), "%s %zu missing", Icons::Warning, missing);
		}

		const float letter = ImGui::GetFontSize();
		const float below = 5.5f * ImGui::GetFrameHeightWithSpacing();  // For DrawResult()
		if (!ImGui::BeginTable("Files", 3, ImGuiTableFlags_ScrollY | ImGuiTableFlags_RowBg | ImGuiTableFlags_BordersOuter | ImGuiTableFlags_Resizable | ImGuiTableFlags_Sortable,
			ImVec2(0.0f, std::max(ImGui::GetContentRegionAvail().y - below, 6.0f * letter)))) return;
		ImGui::TableSetupScrollFreeze(0, 1);
		ImGui::TableSetupColumn("File", ImGuiTableColumnFlags_WidthStretch, 3.0f);
		ImGui::TableSetupColumn("Size", ImGuiTableColumnFlags_WidthFixed | ImGuiTableColumnFlags_PreferSortDescending, 5.0f * letter);
		ImGui::TableSetupColumn("Because Of", ImGuiTableColumnFlags_WidthStretch, 2.0f);
		ImGui::TableHeadersRow();
		if (const ImGuiTableSortSpecs* specs = ImGui::TableGetSortSpecs(); specs && specs->SpecsCount > 0)
		{
			const ImGuiTableColumnSortSpecs& order = specs->Specs[0];
			std::stable_sort(m_Files.begin(), m_Files.end(), [&](const ExportFile& first, const ExportFile& second)
			{
				const bool isUp = order.SortDirection == ImGuiSortDirection_Ascending;
				const ExportFile& a = isUp ? first : second;
				const ExportFile& b = isUp ? second : first;
				return order.ColumnIndex == 1 ? a.Size < b.Size : order.ColumnIndex == 2 ? a.Reason < b.Reason : a.Path < b.Path;
			});
		}

		ImGuiListClipper clipper;
		clipper.Begin(static_cast<int>(m_Files.size()));
		while (clipper.Step())
		{
			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
			{
				const ExportFile& file = m_Files[i];
				ImGui::PushID(i);
				ImGui::TableNextRow();
				ImGui::TableNextColumn();
				if (file.IsMissing) ImGui::PushStyleColor(ImGuiCol_Text, ToColor(theme.Warning));
				if (ImGui::Selectable(file.Path.c_str(), false, ImGuiSelectableFlags_SpanAllColumns) && !file.IsMissing) ShowAsset(file.Path);
				ImGui::SetItemTooltip("%s", file.IsMissing ? "There is no such file" : "Click: show it in the asset browser");
				ImGui::TableNextColumn();
				ImGui::TextUnformatted(file.IsMissing ? "missing" : FormatSize(file.Size).c_str());
				if (file.IsMissing) ImGui::PopStyleColor();
				ImGui::TableNextColumn();
				ImGui::TextDisabled("%s", file.Reason.c_str());
				ImGui::PopID();
			}
		}
		ImGui::EndTable();
	}

```

**Continue `Editor/src/ExportWindow.cpp`:**

```cpp
	void ExportWindow::DrawResult(const Theme& theme)
	{
		const ExportState state = m_Export.GetState();
		const ExportResult& result = m_Export.GetResult();
		if (m_Export.IsWorking())
		{
			const char* text = state == ExportState::Building ? "Building the code" : state == ExportState::Copying ? "Copying" : "Writing the zip file";
			const float progress = m_Export.GetProgress();
			ImGui::ProgressBar(progress > 0.0f ? progress : -static_cast<float>(ImGui::GetTime()), ImVec2(-1.0f, 0.0f), text);
			if (ImGui::Button("Cancel")) m_Export.Stop();
			return;
		}

		if (const size_t unsaved = CountUnsaved(); unsaved > 0)
		{
			ImGui::AlignTextToFramePadding();
			ImGui::TextColored(ToColor(theme.Warning), "%zu %s changes that are not saved. The game gets the files as they are on the disk.", unsaved, unsaved == 1 ? "file has" : "files have");
			ImGui::SameLine();
			if (ImGui::SmallButton("Save")) Save();
		}
		ImGui::BeginDisabled(!m_Fault.empty());
		if (ImGui::Button("Export")) Start(false);
		ImGui::SameLine();
		if (ImGui::Button("Export and Run")) Start(true);
		ImGui::SetItemTooltip("Starts the finished game from its new folder. It knows nothing about the project");
		ImGui::EndDisabled();
		if (state == ExportState::None) return;

		ImGui::PushTextWrapPos(0.0f);
		if (state == ExportState::Failed || !m_Message.empty())
			ImGui::TextColored(ToColor(theme.Error), "%s", (state == ExportState::Failed ? result.Fault + "." : m_Message).c_str());
		if (state == ExportState::Done)
		{
			ImGui::SameLine();
			if (ImGui::Button("Show the Folder"))
				ImGui::GetPlatformIO().Platform_OpenInShellFn(ImGui::GetCurrentContext(), Paths::ToUtf8(result.Folder.parent_path()).c_str());
			std::string text = fmt::format("Ready: {}, {}", Paths::ToUtf8(result.Folder), FormatSize(result.Size));
			std::error_code error;
			if (!result.Zip.empty()) text += ", as a zip file " + FormatSize(std::filesystem::file_size(result.Zip, error));
			ImGui::TextUnformatted(text.c_str());
			if (!result.Needs.empty()) ImGui::TextDisabled("Runs on a Linux with %s, or newer versions.", result.Needs.c_str());
			if (!result.Warnings.empty())
				ImGui::TextColored(ToColor(theme.Warning), "%zu %s in the console.", result.Warnings.size(), result.Warnings.size() == 1 ? "warning" : "warnings");
		}
		ImGui::PopTextWrapPos();
	}
}
```

- **Changes that are not saved** do not go along, because the export reads files. The window says so, and has a button for it. It does not save on its own: maybe you were only trying something.
- **"Export and Run"** starts the finished game from its new folder, without an argument. That is what your friend will do.

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/Selection.h"
 #include "Core/Visibility.h"
 #include "EntityCommands.h"
+#include "ExportWindow.h"
 #include "FileCommands.h"
 #include "ImportWindow.h"
 #include "Layouts.h"
...

 		CodeCommands m_Code{ m_SceneFiles, m_Console };  // Chapter 72j
 		ProjectSettingsWindow m_Project;  // Chapter 73
+		ExportWindow m_Export;  // Chapter 73c

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		});
 		m_Project.OnRenamed = [this] { m_SceneFiles.OnProjectRenamed(); };
 		m_FileCommands.SetStartScene = [this](const std::string& path) { m_Project.SetStartScene(path); };
+		// Chapter 73c
+		m_Export.SetPictures([this](const std::string& id) -> const VizEngine::Texture*
+		{
+			return Previews::CanShow(GetAssetKind(id)) ? m_Assets.Pictures.Get(id, ImGui::GetTime()) : nullptr;
+		});
+		m_Export.GetBuildOptions = [this] { return m_Code.GetOptions(); };
+		m_Export.CountUnsaved = [this] { return m_SceneFiles.GetUnsaved().size(); };
+		m_Export.Save = [this]
+		{
+			const auto command = std::find_if(m_Commands.begin(), m_Commands.end(), [](const Command& each) { return each.Name == "Save Scene"; });
+			if (command->IsPossible()) command->Run();  // Not while the game plays
+		};
+		m_Export.ShowAsset = [this](const std::string& path) { ShowAsset(path); };
+		m_Export.OnSettings = [this] { m_Project.TakeChange(); };
 		// Chapter 72h
 		m_Assets.CheckPrefabs = [this](const std::vector<entt::entity>& entities) { return m_Entities.CheckPrefabs(entities); };
 		m_Assets.MakePrefabs = [this](const std::vector<entt::entity>& entities, const std::string& folder) { m_Entities.MakePrefabs(entities, folder); };
...
 			command.IsPossible = [this, isPossible = command.IsPossible] { return !m_Play.IsActive() && (!isPossible || isPossible()); };
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
 		m_Project.AddCommands(m_Commands);  // Chapter 73
+		m_Export.AddCommands(m_Commands);  // Chapter 73c
 		m_Commands.push_back({ "File", "Projects...", "Ctrl+Shift+Q", [this] { Quit(StartScreen::Argument); } });  // Chapter 72i
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [this] { Quit({}); } });
 		m_Entities.AddCommands(m_Commands);
...
 		m_Preferences.Draw(m_ShowPreferences, m_File, m_Appearance.GetTheme());
 		ApplyRendering();
 		m_Project.Draw(m_Appearance.GetTheme());  // Chapter 73
+		m_Export.Draw(m_Appearance.GetTheme());  // Chapter 73c

 		// When a slider or a menu is let go, not in each frame in which it moves
 		const bool isWidgetActive = ImGui::IsAnyItemActive();
...
 		// The trail has everything that ImGui got from mouse and keyboard for this frame
 		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Import.IsBusy();
 		m_Assets.Pictures.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), !m_Play.IsActive());  // Chapter 72b
-		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking() || m_Code.IsWorking() || m_Project.TakesInput(), m_HasFocus);
+		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking() || m_Code.IsWorking() || m_Export.IsWorking() || m_Project.TakesInput(), m_HasFocus);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/CodeCommands.h
     src/EntityCommands.cpp
     src/EntityCommands.h
+    src/ExportWindow.cpp
+    src/ExportWindow.h
     src/FileCommands.cpp
     src/FileCommands.h
     src/ImportWindow.cpp
```

---

## Step 7: Tests

A real export needs a compiler and takes a while. The tests use a small package whose "game" is a text file, as in **Chapter 72j**. Everything else is real: the search, the copies, the old folder and the zip file.

**Create `Tests/src/ExportTests.cpp`:**

```cpp
// Tests/src/ExportTests.cpp
// Chapter 73c: Export — what goes along, what may be deleted, and a finished folder.

#include <doctest.h>

#include <Core/AssetUsers.h>
#include <Core/ExportCommand.h>
#include <Core/ExportFiles.h>
#include <Core/GameExport.h>
#include <Core/ProgramFile.h>
#include <Core/ProjectDocument.h>
#include <Core/TextHistory.h>

#include <VizEngine/Core/Paths.h>

#include <algorithm>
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

struct ExportFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheExportTests";
	fs::path Project = Folder / "my pond";
	ExportOptions Options;

	ExportFixture()
	{
		fs::remove_all(Folder);
		// A package without a compiler: its game is an empty file (Chapter 72j)
		Write("engine/lib/cmake/VizPsyche/VizPsycheConfig.cmake", R"(
			function(vizpsyche_add_game target project)
				if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/broken")
					message(FATAL_ERROR "It does not work")
				endif()
				set(out "${CMAKE_CURRENT_BINARY_DIR}")
				file(WRITE "${out}/${target}.so" "${CMAKE_BUILD_TYPE}")
				file(WRITE "${out}/${target}.so.stamp" "")
				file(WRITE "${out}/${target}.paths.json" "{ \"project\": \"${CMAKE_CURRENT_SOURCE_DIR}/${project}\", \"library\": \"${out}/${target}.so\" }")
			endfunction()
		)");
		Write("engine/lib/libVizEngine.so", "");  // On Windows, the one next to the tests is taken
		Write("resources/shaders/a.shader", "shader");
		Write("resources/editor/big.ttf", "not for players");
		Write("resources/licenses.txt", "The engine");
		Write("my pond/CMakeLists.txt", "cmake_minimum_required(VERSION 3.21)\nproject(Pond LANGUAGES NONE)\nfind_package(VizPsyche REQUIRED)\nvizpsyche_add_game(Pond Pond.vizproject)\n");
		Write("my pond/src/Game.cpp", "Open(\"assets/two.scene\");\nLoad(\"assets/levels/\" + name);\nLoad(\"assets/gone.png\");");
		Write("my pond/art/main.scene", R"({ "model": "assets/duck/duck.gltf#mesh/0", "other": "assets/a.material", "shape": "builtin/cube" })");
		Write("my pond/art/two.scene", R"({ "next": "assets/main.scene" })");
		Write("my pond/art/a.material", R"({ "texture": "assets/a.png" })");
		Write("my pond/art/a.png", "12345");
		Write("my pond/art/icon.png", "");
		Write("my pond/art/input.json", "{}");
		Write("my pond/art/duck/duck.gltf", R"({ "buffers": [ { "uri": "the%20duck.bin" } ] })");
		Write("my pond/art/duck/the duck.bin", "");
		Write("my pond/art/duck/LICENSE.md", "The duck");
		Write("my pond/art/levels/one.scene", "{}");
		Write("my pond/art/music/song.ogg", "");
		Write("my pond/art/unused.material", R"({ "texture": "assets/unused.png" })");
		Write("my pond/art/unused.png", "");
		Write("my pond/art/unused/LICENSE", "Nobody");
		WriteProject("");
		REQUIRE(Paths::OpenProject(Project / "Pond.vizproject", Folder / "resources") == "");
	}
	~ExportFixture() { fs::remove_all(Folder); }

	void WriteProject(const std::string& more) const
	{
		Write("my pond/Pond.vizproject", R"({ "name": "My Pond", "assets": "art", "startScene": "assets/main.scene", "icon": "assets/icon.png")" + more + " }");
	}
	void Write(const std::string& path, const std::string& text) const
	{
		fs::create_directories((Folder / path).parent_path());
		std::ofstream(Folder / path, std::ios::binary) << text;
	}
	static std::string Read(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	static std::vector<std::string> GetPaths(const std::vector<ExportFile>& files)
	{
		std::vector<std::string> paths;
		for (const ExportFile& file : files) paths.push_back(file.Path + (file.IsMissing ? "?" : ""));
		return paths;
	}
	ExportState Run(GameExport& game) const
	{
		game.Start(Options, {});
		for (int i = 0; i < 6000 && game.IsWorking(); i++)
		{
			game.Update();
			std::this_thread::sleep_for(std::chrono::milliseconds(5));
		}
		return game.GetState();
	}
};

```

**Continue `Tests/src/ExportTests.cpp`:**

```cpp
// ----- What goes along -----

TEST_CASE_FIXTURE(ExportFixture, "An export follows all names from the first scene and the code")
{
	const std::vector<ExportFile> files = ListExport({});
	CHECK(GetPaths(files) == std::vector<std::string>{ "assets/a.material", "assets/a.png", "assets/duck/duck.gltf", "assets/duck/the duck.bin", "assets/gone.png?",
		"assets/icon.png", "assets/input.json", "assets/levels/one.scene", "assets/main.scene", "assets/two.scene" });
	const auto getReason = [&](const std::string& path) { return std::find_if(files.begin(), files.end(), [&](const ExportFile& file) { return file.Path == path; })->Reason; };
	CHECK(getReason("assets/main.scene") == "First scene");
	CHECK(getReason("assets/a.png") == "assets/a.material");
	CHECK(getReason("assets/two.scene") == "src/Game.cpp:1");
	CHECK(getReason("assets/levels/one.scene") == "src/Game.cpp:2");
	CHECK(files[1].Size == 5);
}

TEST_CASE_FIXTURE(ExportFixture, "Files and folders can always go along, with everything that they name")
{
	const std::vector<std::string> paths = GetPaths(ListExport({ "assets/music", "assets/unused.material", "assets/lost" }));
	for (const char* path : { "assets/music/song.ogg", "assets/unused.material", "assets/unused.png", "assets/lost?" })
	{
		CAPTURE(path);
		CHECK(std::find(paths.begin(), paths.end(), path) != paths.end());
	}
}

TEST_CASE_FIXTURE(ExportFixture, "Only licenses of assets that go along are found")
{
	const std::vector<fs::path> licenses = FindLicenses(ListExport({}));
	REQUIRE(licenses.size() == 1);
	CHECK(licenses[0].filename() == "LICENSE.md");
}

TEST_CASE_FIXTURE(ExportFixture, "The settings are in the project file, and the rest of it stays")
{
	CHECK(ReadExportSettings() == ExportSettings());
	CHECK(ExportSettings().GetProgram() == "MyPond");
	TextHistory history;
	ProjectDocument document(Project / "Pond.vizproject", history);
	const std::string before = Read(Project / "Pond.vizproject");
	const ExportSettings settings{ "Pond", { "assets/music" } };
	WriteExportSettings(settings);
	document.TakeChange();
	CHECK(ReadExportSettings() == settings);
	CHECK(settings.GetProgram() == "Pond");
	CHECK(Paths::GetProjectName() == "My Pond");

	// The project settings keep the entry, and their undo reaches it
	document.Settings.Window.Width = 900;
	CHECK(document.Save() == "");
	CHECK(ReadExportSettings() == settings);
	CHECK(history.Undo() == "");
	CHECK(history.Undo() == "");
	CHECK(Read(Project / "Pond.vizproject") == before);
}

TEST_CASE_FIXTURE(ExportFixture, "What always goes along is not unused")
{
	const ProjectFiles files = ListProject();
	CHECK(FindUnused(files, UserSearch().Look(files, {})) == std::vector<std::string>{ "assets/unused.material" });
	WriteExportSettings({ "", { "assets/unused.material" } });
	CHECK(FindUnused(files, UserSearch().Look(files, {})).empty());
}

```

**Continue `Tests/src/ExportTests.cpp`:**

```cpp
// ----- Changes in a program -----

TEST_CASE_FIXTURE(ExportFixture, "The kind of a Windows program is one number in its header")
{
	std::string program(400, '\0');
	program[0] = 'M', program[1] = 'Z', program[60] = static_cast<char>(200);
	program[200] = 'P', program[201] = 'E';
	program[200 + 24 + 68] = 3;
	Write("a.exe", program);
	CHECK(RemoveConsole(Folder / "a.exe"));
	program[200 + 24 + 68] = 2;
	CHECK(Read(Folder / "a.exe") == program);

	Write("b.exe", "MZ");
	CHECK_FALSE(RemoveConsole(Folder / "b.exe"));
	CHECK(Read(Folder / "b.exe") == "MZ");
	CHECK_FALSE(RemoveConsole(Folder / "gone.exe"));
}

TEST_CASE("An icon is square, begins with the lowest row, and with blue")
{
	const Image picture{ 2, 1, { 1, 2, 3, 4, 5, 6, 7, 8 } };
	const std::vector<unsigned char> icon = MakeIcon(picture, 2);
	REQUIRE(icon.size() == 40 + 16 + 8);  // Header, pixels, mask
	CHECK(icon[4] == 2);
	CHECK(icon[8] == 4);
	CHECK(std::vector<unsigned char>(icon.begin() + 40, icon.begin() + 56) == std::vector<unsigned char>{ 0, 0, 0, 0, 0, 0, 0, 0, 3, 2, 1, 4, 7, 6, 5, 8 });
	CHECK(MakeIcon({ 4, 4, std::vector<unsigned char>(64, 9) }, 2).size() == 64);
}

TEST_CASE_FIXTURE(ExportFixture, "The newest version of a library counts")
{
	Write("a", std::string("\x7F" "ELF GLIBC_2.4\0GLIBC_2.38\0GLIBCXX_3.4.9\0GLIBC_PRIVATE\0", 52));
	Write("b", std::string("\x7F" "ELF GLIBC_2.5\0GLIBCXX_3.4.31\0", 30));
	Write("c", "GLIBC_9.9");
	CHECK(GetNeededLibraries({ Folder / "a", Folder / "b", Folder / "c", Folder / "gone" }) == "GLIBC 2.38 and GLIBCXX 3.4.31");
	CHECK(GetNeededLibraries({ Folder / "c" }).empty());
}

// ----- The folder -----

TEST_CASE_FIXTURE(ExportFixture, "Only an empty folder or an older export may be replaced")
{
	CHECK(CheckExportFolder(Folder / "new") == "");
	CHECK(CheckExportFolder(Project) != "");
	CHECK(CheckExportFolder(Project / "Pond.vizproject") != "");
	fs::create_directories(Folder / "empty");
	CHECK(CheckExportFolder(Folder / "empty") == "");
	Write("built/Pond.paths.json", R"({ "engine": "", "project": "", "library": "" })");  // One from CMake
	CHECK(CheckExportFolder(Folder / "built") != "");
	Write("built/Pond.paths.json", R"({ "export": "Test" })");
	CHECK(CheckExportFolder(Folder / "built") == "");
}

TEST_CASE_FIXTURE(ExportFixture, "An export contains everything that the game needs, and nothing else")
{
	GameExport game(Folder / "engine");
	REQUIRE(game.CheckProject() == "");
	Options.Kind = ExportOptions::Test;
	Options.Zip = true;
	REQUIRE(Run(game) == ExportState::Done);

	const fs::path folder = Project / "build/export/Test/MyPond";
	CHECK(game.GetResult().Folder == folder);
	CHECK(game.GetResult().Warnings.front().find("gone.png") != std::string::npos);
	CHECK(fs::file_size(folder.parent_path() / "MyPond.zip") > 0);
	CHECK(fs::exists(game.GetResult().Program));
	CHECK(Read(folder / "Pond.so") == "RelWithDebInfo");
	CHECK(fs::exists(folder / "engine/shaders/a.shader"));
	CHECK_FALSE(fs::exists(folder / "engine/editor"));
	CHECK(fs::exists(folder / "assets/duck/the duck.bin"));
	CHECK_FALSE(fs::exists(folder / "assets/unused.png"));
	CHECK(Read(folder / "LICENSES.txt").find("The engine") == 0);
	CHECK(Read(folder / "LICENSES.txt").find("The duck") != std::string::npos);
	for (const char* file : { "MyPond.paths.json", "MyPond.vizproject" })
		CHECK(Read(folder / file).find(Paths::ToUtf8(Folder)) == std::string::npos);

	// As the player reads it, in another place
	fs::rename(folder, Folder / "moved");
	REQUIRE(Paths::Init(Folder / "moved/MyPond.paths.json") == "");
	CHECK(Paths::GetExport() == "Test");
	CHECK(Paths::GetProjectName() == "My Pond");
	CHECK(fs::exists(Paths::Resolve(Paths::GetStartScene())));
	CHECK(fs::exists(Paths::GetGameLibrary()));
	REQUIRE(Paths::OpenProject(Project / "Pond.vizproject", Folder / "resources") == "");
	CHECK(Paths::GetExport() == "");
}

TEST_CASE_FIXTURE(ExportFixture, "A new export replaces the old one, a failed one does not")
{
	GameExport game(Folder / "engine");
	Options.Kind = ExportOptions::Test;
	Options.Folder = Paths::ToUtf8(Folder / "games");
	REQUIRE(Run(game) == ExportState::Done);
	Write("games/MyPond/old.txt", "");
	Write("my pond/broken", "");
	CHECK(Run(game) == ExportState::Done);  // CMake has nothing to do, so it does not notice
	CHECK_FALSE(fs::exists(Folder / "games/MyPond/old.txt"));

	Write("games/MyPond/old.txt", "");
	fs::remove_all(Project / "build");
	CHECK(Run(game) == ExportState::Failed);
	CHECK(game.GetResult().Fault != "");
	CHECK(fs::exists(Folder / "games/MyPond/old.txt"));
	fs::remove(Project / "broken");

	// Somebody else's files
	fs::remove(Folder / "games/MyPond/MyPond.paths.json");
	CHECK(Run(game) == ExportState::Failed);
	CHECK(fs::exists(Folder / "games/MyPond/old.txt"));
	CHECK(std::distance(fs::directory_iterator(Folder / "games"), {}) == 1);
}

TEST_CASE_FIXTURE(ExportFixture, "An export can be stopped")
{
	GameExport game(Folder / "engine");
	game.Start(Options, {});
	CHECK(game.IsWorking());
	game.Stop();
	CHECK(game.GetState() == ExportState::Failed);
	CHECK_FALSE(fs::exists(Project / "build/export/Release"));
}

TEST_CASE_FIXTURE(ExportFixture, "Some projects cannot be exported")
{
	CHECK(GameExport({}).CheckProject() != "");
	const GameExport game(Folder / "engine");
	WriteExportSettings({ "assets", {} });
	CHECK(game.CheckProject() != "");
	WriteExportSettings({ "a/b", {} });
	CHECK(game.CheckProject() != "");
	WriteExportSettings({ "Pond", {} });
	CHECK(game.CheckProject() == "");
	fs::remove(Project / "CMakeLists.txt");
	CHECK(game.CheckProject() != "");
}

TEST_CASE("The arguments of an export")
{
	const auto command = ExportCommand::Read({ "Debug", "a b.vizproject", "--zip", "--to", "games" });
	REQUIRE(command);
	CHECK(command->Options.Kind == ExportOptions::Debug);
	CHECK(command->Options.Zip);
	CHECK(fs::path(command->Options.Folder) == fs::absolute("games"));
	CHECK(command->Project == "a b.vizproject");
	for (const std::vector<std::string>& wrong : { std::vector<std::string>{}, { "Release" }, { "a.vizproject" }, { "Fast", "a.vizproject" }, { "Test", "a.vizproject", "--to" }, { "Test", "a", "b" } })
		CHECK_FALSE(ExportCommand::Read(wrong));
}
```

The last lines of "An export contains everything" are the most important ones. They move the folder to another place and open it, as a player does.

**Update `Tests/CMakeLists.txt`:**

```diff
     src/ProjectTests.cpp
     src/BuildTests.cpp
     src/ProjectSettingsTests.cpp
+    src/ExportTests.cpp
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

We build the engine as Release this time. Its library goes along with each game, and a Debug engine is slow and large. The window warns you if you forget it.

### Check it

1. **Open "First Game"**, and then File > Export... (Ctrl+Shift+E). The table shows each file of the game. Click one of them: the asset browser goes there.
2. **Delete the material of the gems** in a file manager, while the window is open. After a second, the table says what is missing, and who wants it:

   ![One line of the table is yellow and says missing. Next to it stands the scene that names the material](../images/73c-missing.png)

   Bring the file back.
3. **Put a file into a new folder `assets/music`.** It is not in the table, because nobody names it. Choose the folder from "Always take along...". Now it is there, with the reason "Always". Open the project file: the list is in it. Ctrl+Z takes it out again.
4. **Switch "Zip File" on, and click "Export and Run".** The code is built, and the game starts:

   ![Below the table stands Ready with the folder, its size and the size of the zip file. A gray line names the versions of the Linux libraries](../images/73c-done.png)

5. **Close the game, and move its folder** to another place. Give the place a name with a space. Start the program with a double click, or from a terminal:

   ![The exported game in its own window, with the ball and five gems](../images/73c-game.png)

6. **Look into the folder.** There is no `CMakeLists.txt`, no source code and no file that the table did not show, except those from the engine.
7. **Put a text file into an empty folder with the name of your program**, choose the folder above it as the target, and export. The window refuses it, and your file is still there.
8. **Export as Test**, and compare the sizes. The library of the game is many times larger, because of the symbols.

---

## Limits of the Method

- **The game runs on the kind of system where it was exported.** For a Windows game, you need Windows. Your code is C++, and somebody has to compile it there.
- **An old Linux does not start it.** The window names the versions that the game needs. They come from your own system, and the engine library was built on it too.
- **On Windows, a game needs the runtime of Visual C++.** Many computers have it, but not all. Microsoft has an installer for it, the "Visual C++ Redistributable".
- **Under Wayland, the window has no icon.** Such a desktop takes it from a file that an installer puts into the folders of the system.
- **The engine library still contains paths** of the computer on which it was built, also as Release. They come from the messages of assertions and libraries. Nothing uses them as a path.
- **Names in comments count.** `// assets/old.png` in your code takes the file along, or shows it as missing.
- **Tried in part on Windows.** The tests, the change of the icon and the console, and a start of the finished game were tried in Wine, with a build from `clang-cl`. A complete export with Visual Studio was not.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The game does not start: `libVizEngine.so: cannot open shared object file` | The player has the complete path of the build folder in it | `$ORIGIN` and `BUILD_WITH_INSTALL_RPATH` |
| The game says that the library has no stamp file | `HotReload` is on | The entry `export` in the paths file |
| The game does not react to keys | `assets/input.json` is not there | It always goes along |
| A Windows game still opens a console | The icon was set after the console was removed | First the icon |
| Something is missing that the code opens | The name is put together from parts | "Always take along..." |
| The game library is as large as before | The engine or the game was not built as Release | The warning in the window |
| Each export takes as long as the first | Two kinds share one build folder, and each one builds everything again | A folder for each kind |
| Undo in the project settings brings an old list back | The window did not know about the new text | `TakeChange()` |

---

## Milestone

**Chapter 73c Complete — Export**

At this point, your editor has:

**A window that makes a finished game**, as Release, Test or Debug.

**A list of all files that go along**, with the reason for each one.

**A command for the terminal**, which does the same without a window.

For the first time, somebody can play your game who has never heard of the engine.

---

## Exercises

1. **How large is it really?** Add up the sizes for each folder below `assets`, and show the five largest ones above the table. *Check:* the sizes of all folders together are the number in the line with the files. Add a test for the function that adds them.
2. **A text for the players.** If there is a file `README.txt` next to the project file, put it into the exported folder. *Check:* it is next to the program and in the zip file. Without such a file, nothing changes. Add it to the test of the finished folder.
3. **Only a look.** Add an argument `--list` to the command for the terminal. It writes the files with their sizes and reasons, and builds nothing. *Check:* it takes less than a second, shows the same files as the window, and the exit code is 1 if one is missing.

---

## What's Next

The folder of a game with hundreds of assets has hundreds of small files. Copying them takes long, one of them is soon lost, and everybody can change them with a text editor.

**Chapter 73d: Pack Files** puts all of them into one file.

> **Next:** [Chapter 73d: Pack Files](73d_PackFiles.md)

> **Previous:** [Chapter 73b: Editing Actions](73b_EditingActions.md)

> **Index:** [Table of Contents](INDEX.md)
