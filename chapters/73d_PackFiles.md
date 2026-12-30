\newpage

# Chapter 73d: Pack Files

An exported game becomes a few files: the program, two libraries, and one pack with all assets and shaders. A second pack next to the first one can replace a part of the game.

---

## Introduction

Export a game with the editor from **Chapter 73c**, and look into its folder. There are `assets` and `engine/shaders`, with all files as they are in your project. For a small game that is fine. For a game with two thousand textures it is not:

- Copying two thousand small files takes much longer than copying one large file of the same size.
- If a virus scanner or a curious player deletes one of them, the game has a pink object, and you get a letter about it.
- If you correct one texture after the release, your players need to know into which folder it belongs.

**This chapter's solution**: the export writes all of these files into one, the pack. In the engine, one new class knows how to read from it. The rest of the engine does not notice the difference.

The idea to keep from this chapter:

> **If only one place opens files, only one place has to know where they are.**

Established engines do the same. Godot writes a `.pck` file, and all its code reads through `FileAccess`. Unreal writes `.pak` files, and all its code reads through one interface for the platform.

---

## What We're Building

![The export window with the check mark One Pack File. Below the table stand two buttons for the finished game: Show the Folder and Show the Pack](../images/73d-export.png)

| Class / File | Description |
|---|---|
| **PackFile** | The format. Writes a pack, reads its list, reads one file. |
| **Files** | `Read()`, `Exists()` and `List()`, for files on the disk and in a pack. |
| **Scenes, materials, textures, models, shaders** update | All of them read through `Files`. |
| **GameExport** update | Writes a pack, or loose files as before. |
| **PackTools** | Makes a pack out of a folder: `Editor --pack folder Gems.1.pack`. Takes files out again. |
| **PackWindow** | Shows what is in a pack. |

---

## Background

### A pack is like a folder

Since **Chapter 55**, the whole engine asks `Paths` where a file is. In an exported game, `Paths` gets its answer from the paths file next to the program:

```json
{
  "engine": "Gems.pack/engine",
  "project": "Gems.pack/Gems.vizproject",
  "library": "libGems.so",
  "export": "Release"
}
```

`Gems.pack` is a file here, but we use it like a folder. `Paths::Resolve("assets/duck.png")` puts its texts together and returns `/games/Gems/Gems.pack/assets/duck.png`, without knowing that no system could open such a path. So `Paths` keeps its rules, and so do the IDs of all assets. Only the last step changes, where somebody opens the file:

```mermaid
flowchart LR
    A[Scene, texture, shader] -->|assets/duck.png| B[Paths]
    B -->|Gems.pack/assets/duck.png| C[Files]
    C -->|a part of the path is a pack| D[PackFile]
    C -->|otherwise| E[Disk]
```

### The format

| Part | Contents |
|---|---|
| Head, 40 bytes | `VIZPACK` and a new line, then four numbers: the version, how many files, the size of the list, the check of the list |
| List | For each file: length of the name, name, place, size, check |
| Files | One after the other, as they are |

Each number has 8 bytes, with the smallest byte first. So a pack may be larger than 4 GB.

**We do not compress anything.** The assets of the Sandbox have 207 MB together with the shaders. Compressed with zlib, they have 185 MB. PNG, JPG and OGG are compressed already, and nothing can do it twice. The zip file of the export helps on the way to your players, and after that, reading without a decoder is simpler.

**The check** is a number that we calculate from all bytes of a file. If one byte is different, so is the number. We use FNV-1a, which has two steps for each byte: combine the byte with the number by an exclusive or, then multiply with a fixed prime number. It finds accidents, such as a download with a mistake in it. It is no protection against people, because everybody can calculate it.

**We do not encrypt either.** The game must be able to read its pack, so the key would have to be in the program, and everybody has the program.

---

## Step 1: The Format

**Create `VizEngine/src/VizEngine/Core/PackFile.h`:**

```cpp
// VizEngine/src/VizEngine/Core/PackFile.h
// Chapter 73d: Pack Files — many files in one: a list of names and places, then the files as they are.

#pragma once

#include "VizEngine/Core.h"

#include <cstdint>
#include <filesystem>
#include <functional>
#include <optional>
#include <string>
#include <vector>

namespace VizEngine
{
	/** What goes into a pack. */
	struct PackSource
	{
		std::string Name;            // Such as "assets/duck.png"
		std::filesystem::path File;  // Empty: the text is the contents
		std::string Text = {};
	};

	struct PackEntry
	{
		std::string Name;
		uint64_t Place = 0;  // Where the file begins, in bytes
		uint64_t Size = 0;
		uint64_t Check = 0;  // See GetCheck()
	};

	class VizEngine_API PackFile
	{
	public:
		/**
		 * @param onProgress Gets a number from 0 to 1. False stops the work
		 * @return What went wrong, or an empty text. Then the pack is complete
		 */
		static std::string Write(const std::filesystem::path& file, const std::vector<PackSource>& sources, const std::function<bool(float progress)>& onProgress = {});

		/**
		 * Reads the list, and none of the files.
		 * @return What is wrong with the pack, or an empty text
		 */
		std::string Open(const std::filesystem::path& file);

		const std::filesystem::path& GetFile() const { return m_File; }
		const std::vector<PackEntry>& GetEntries() const { return m_Entries; }  // In the order of their names

		/** Several threads can read at the same time. @return Nothing if the file is damaged */
		std::optional<std::string> Read(const PackEntry& entry) const;

		/** A number that is different if a byte is different. Only against accidents: everybody can calculate it. */
		static uint64_t GetCheck(const std::string& data);

	private:
		std::filesystem::path m_File;
		std::vector<PackEntry> m_Entries;
	};
}
```

`PackSource` has either a file or a text. The project file of an exported game exists nowhere on the disk, because the export writes it from the settings (**Chapter 73c**).

**Create `VizEngine/src/VizEngine/Core/PackFile.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/PackFile.cpp

#include "PackFile.h"
#include "Files.h"
#include "Paths.h"

#include <algorithm>
#include <fstream>

namespace fs = std::filesystem;

namespace VizEngine
{
	static const std::string s_Mark = "VIZPACK\n";  // The first bytes
	static constexpr uint64_t s_Version = 1;
	static constexpr uint64_t s_HeadSize = 8 + 4 * 8;  // Mark, version, number of files, size of the list, its check

	// Little endian on every computer
	static void Append(std::string& data, uint64_t value)
	{
		for (int i = 0; i < 8; i++) data += static_cast<char>(value >> (8 * i));
	}

	// Takes one number from the text. False if it ends before that
	static bool Take(const std::string& data, size_t& place, uint64_t& value)
	{
		if (data.size() - place < 8) return false;
		value = 0;
		for (int i = 0; i < 8; i++) value |= static_cast<uint64_t>(static_cast<unsigned char>(data[place++])) << (8 * i);
		return true;
	}

	uint64_t PackFile::GetCheck(const std::string& data)
	{
		uint64_t check = 14695981039346656037ull;  // FNV-1a
		for (const char byte : data) check = (check ^ static_cast<unsigned char>(byte)) * 1099511628211ull;
		return check;
	}

```

We could copy a `uint64_t` into the file with one line. Then the file would have the order of bytes of the computer that wrote it. `Append()` says which byte comes first, and gives the same file everywhere.

**Continue `VizEngine/src/VizEngine/Core/PackFile.cpp`:**

```cpp
	std::string PackFile::Write(const fs::path& file, const std::vector<PackSource>& sources, const std::function<bool(float)>& onProgress)
	{
		std::vector<const PackSource*> sorted;
		uint64_t listSize = 0;
		for (const PackSource& source : sources)
		{
			sorted.push_back(&source);
			listSize += 4 * 8 + source.Name.size();
		}
		std::sort(sorted.begin(), sorted.end(), [](const PackSource* a, const PackSource* b) { return a->Name < b->Name; });

		// The list comes first, but the checks are only known after reading. So we leave some space for it
		std::ofstream stream(file, std::ios::binary);
		stream << std::string(s_HeadSize + listSize, '\0');
		std::string list;
		uint64_t place = s_HeadSize + listSize;
		for (size_t i = 0; i < sorted.size(); i++)
		{
			const PackSource& source = *sorted[i];
			const std::optional<std::string> data = source.File.empty() ? source.Text : Files::Read(source.File);
			if (!data) return Paths::ToUtf8(source.File) + " cannot be read";
			stream << *data;

			Append(list, source.Name.size());
			list += source.Name;
			Append(list, place);
			Append(list, data->size());
			Append(list, GetCheck(*data));
			place += data->size();
			if (onProgress && !onProgress(static_cast<float>(i + 1) / static_cast<float>(sorted.size()))) return "It was stopped";
		}

		std::string head = s_Mark;
		Append(head, s_Version);
		Append(head, sorted.size());
		Append(head, list.size());
		Append(head, GetCheck(list));
		stream.seekp(0);
		stream << head << list;
		stream.close();
		return stream ? "" : Paths::ToUtf8(file) + " cannot be written";
	}

```

- **The list is at the front, but it is written last.** It contains the checks, and we know those only when we have read each file. The names and the count are known before, so the size of the list is known too. We leave that much space, write the files, and go back.
- **Each file is read, written and forgotten.** We never have the whole pack in memory, only its largest file.
- **The sources are sorted.** The same files give the same pack, byte for byte, and no matter in which order the disk has named them.
- **The state of the stream is checked once, at the end.** After a mistake, for example a full disk, a stream does nothing any more, and `stream` is false.

**Continue `VizEngine/src/VizEngine/Core/PackFile.cpp`:**

```cpp
	std::string PackFile::Open(const fs::path& file)
	{
		m_File = file;
		m_Entries.clear();
		const std::string name = Paths::ToUtf8(file);

		std::error_code error;
		const uint64_t fileSize = fs::file_size(file, error);
		std::ifstream stream(file, std::ios::binary);
		std::string head(s_HeadSize, '\0');
		if (error || !stream) return name + " cannot be read";
		if (!stream.read(head.data(), static_cast<std::streamsize>(head.size())) || !head.starts_with(s_Mark)) return name + " is not a pack file";

		size_t place = s_Mark.size();
		uint64_t version = 0, count = 0, listSize = 0, check = 0;
		Take(head, place, version);
		Take(head, place, count);
		Take(head, place, listSize);
		Take(head, place, check);
		if (version != s_Version) return name + " has version " + std::to_string(version) + ", and this program can only read version " + std::to_string(s_Version);

		// Nobody knows who has made this pack. So no number is believed before it was compared with the size of the file
		const std::string damaged = name + " is damaged";
		if (listSize > fileSize - s_HeadSize) return damaged;
		std::string list(listSize, '\0');
		if (!stream.read(list.data(), static_cast<std::streamsize>(listSize)) || GetCheck(list) != check) return damaged;

		std::vector<PackEntry> entries;
		place = 0;
		for (uint64_t i = 0; i < count; i++)
		{
			PackEntry entry;
			uint64_t length = 0;
			if (!Take(list, place, length) || length > list.size() - place) return damaged;
			entry.Name = list.substr(place, length);
			place += length;
			if (!Take(list, place, entry.Place) || !Take(list, place, entry.Size) || !Take(list, place, entry.Check)) return damaged;
			if (entry.Place > fileSize || entry.Size > fileSize - entry.Place) return damaged;  // Such as a download that has ended too early
			entries.push_back(std::move(entry));
		}
		m_Entries = std::move(entries);
		return "";
	}

	std::optional<std::string> PackFile::Read(const PackEntry& entry) const
	{
		std::ifstream stream(m_File, std::ios::binary);  // One for each call, because of the threads
		stream.seekg(static_cast<std::streamoff>(entry.Place));
		std::string data(entry.Size, '\0');
		if (!stream.read(data.data(), static_cast<std::streamsize>(data.size())) || GetCheck(data) != entry.Check) return {};
		return data;
	}
}
```

**This function trusts nobody.** Imagine that a damaged list says that a file has 9 000 000 000 000 bytes. If we believed it, we would ask for that much memory, and the game would crash. So each number is compared with something that we know: the size of the list with the size of the file, the length of a name with the rest of the list, and place and size of each file with the end of the pack.

Look at how these comparisons are written. `entry.Place + entry.Size > fileSize` looks simpler, but the sum of two large numbers can start again at zero. `entry.Size > fileSize - entry.Place` cannot, because we have just checked that `Place` is not larger.

`Read()` checks the contents of one file, and only when somebody wants it. Reading everything at the start would take longer the larger the game is.

---

## Step 2: One Place That Opens Files

**Create `VizEngine/src/VizEngine/Core/Files.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Files.h
// Chapter 73d: Pack Files — the one place that knows if a file is on the disk or in a pack.

#pragma once

#include "VizEngine/Core.h"

#include <filesystem>
#include <optional>
#include <string>
#include <vector>

namespace VizEngine
{
	/**
	 * Reads what Paths::Resolve() returns. In a finished game, that is a path such as "Gems.pack/assets/story.txt",
	 * and std::ifstream cannot open it. All functions can run in any thread.
	 */
	class VizEngine_API Files
	{
	public:
		/** The whole file, byte for byte. @return Nothing if it does not exist or is damaged */
		static std::optional<std::string> Read(const std::filesystem::path& file);

		/** Is there such a file or folder? */
		static bool Exists(const std::filesystem::path& path);

		/** The names of the files in this folder, without those in the folders below. */
		static std::vector<std::string> List(const std::filesystem::path& folder);

		/** Why the pack with this file cannot be used. Empty if all is well, or if it is in no pack. */
		static std::string GetFault(const std::filesystem::path& path);

		/** The next call reads the lists of all packs again. */
		static void ForgetPacks();
	};
}
```

**Create `VizEngine/src/VizEngine/Core/Files.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Files.cpp

#include "Files.h"
#include "PackFile.h"
#include "Paths.h"
#include "VizEngine/Log.h"

#include <algorithm>
#include <deque>
#include <fstream>
#include <map>
#include <memory>
#include <mutex>
#include <utility>

namespace fs = std::filesystem;

namespace VizEngine
{
	// A pack, together with those that replace a part of it
	struct PackSet
	{
		std::deque<PackFile> Packs;  // Its elements never move, so the pointers below stay good
		std::map<std::string, std::pair<const PackFile*, const PackEntry*>> Entries;
		std::string Fault;
	};

	static std::mutex s_Mutex;
	static std::map<fs::path, std::shared_ptr<const PackSet>> s_Sets;

	static std::string ToName(const fs::path& path)
	{
		const std::u8string text = path.generic_u8string();
		return std::string(text.begin(), text.end());
	}

	// Gems.pack, and then Gems.1.pack, Gems.2.pack and so on
	static std::vector<fs::path> FindPacks(const fs::path& first)
	{
		std::map<int, fs::path> found;
		const std::string begin = ToName(first.stem()) + ".";
		std::error_code error;
		for (const auto& entry : fs::directory_iterator(first.parent_path(), error))
		{
			const std::string name = ToName(entry.path().filename());
			if (!name.starts_with(begin) || !name.ends_with(".pack") || name.size() <= begin.size() + 5) continue;
			const std::string number = name.substr(begin.size(), name.size() - begin.size() - 5);
			if (number.size() < 9 && std::all_of(number.begin(), number.end(), [](char c) { return c >= '0' && c <= '9'; }))
				found[std::stoi(number)] = entry.path();
		}
		std::vector<fs::path> packs = { first };
		for (const auto& [number, pack] : found) packs.push_back(pack);
		return packs;
	}

	static std::shared_ptr<const PackSet> GetSet(const fs::path& first)
	{
		const std::lock_guard lock(s_Mutex);
		std::shared_ptr<const PackSet>& known = s_Sets[first];
		if (known) return known;

		const auto set = std::make_shared<PackSet>();
		for (const fs::path& file : FindPacks(first))
		{
			PackFile& pack = set->Packs.emplace_back();
			set->Fault = pack.Open(file);
			if (!set->Fault.empty()) break;
			for (const PackEntry& entry : pack.GetEntries()) set->Entries[entry.Name] = { &pack, &entry };  // The last one wins
		}
		return known = set;
	}

```

A game can have more than one pack. If there is a `Gems.1.pack` next to `Gems.pack`, we read its list too. Both can contain a file with the same name, and then the pack with the higher number wins:

- **An update** contains only what has changed. The large pack stays.
- **More levels**, or a change that a player has made, are one file which you put next to the others.

`GetSet()` puts all lists into one `std::map`. A pack that comes later replaces the entries of the ones before it. That is the whole rule, and when a file is read, nobody has to search in several packs.

**The numbers are compared as numbers.** As texts, "10" would come before "2".

**Continue `VizEngine/src/VizEngine/Core/Files.cpp`:**

```cpp
	// The pack in this path, and the name behind it. Nothing if the path is on the disk
	static std::shared_ptr<const PackSet> FindSet(const fs::path& path, std::string& name)
	{
		fs::path pack;
		for (auto part = path.begin(); part != path.end(); ++part)
		{
			pack /= *part;
			std::error_code error;
			if (part->extension() != ".pack" || !fs::is_regular_file(pack, error)) continue;
			name = path == pack ? "" : ToName(path.lexically_relative(pack));
			return GetSet(pack);
		}
		return nullptr;
	}

```

`FindSet()` goes through the path from the left. For `/games/Gems/Gems.pack/assets/duck.png`, it stops at `Gems.pack`, because that is a file. A folder can have the same ending, and then its files are read from the disk as always. For a path without `.pack` in it, the system is not asked at all, so nothing gets slower in the editor.

**Continue `VizEngine/src/VizEngine/Core/Files.cpp`:**

```cpp
	std::optional<std::string> Files::Read(const fs::path& file)
	{
		std::string name;
		if (const auto set = FindSet(file, name))
		{
			const auto found = set->Entries.find(name);
			if (found == set->Entries.end()) return {};
			std::optional<std::string> data = found->second.first->Read(*found->second.second);
			if (!data) VP_CORE_ERROR("{} is damaged, or was replaced while the game was running. {} cannot be read", Paths::ToUtf8(found->second.first->GetFile()), name);
			return data;
		}

		std::error_code error;
		if (!fs::is_regular_file(file, error)) return {};  // A folder can be opened too, on Linux
		const std::uintmax_t size = fs::file_size(file, error);
		std::ifstream stream(file, std::ios::binary);
		if (error || !stream) return {};
		std::string data(size, '\0');
		stream.read(data.data(), static_cast<std::streamsize>(size));
		data.resize(static_cast<size_t>(stream.gcount()));  // Another program can have made it shorter
		return data;
	}

	bool Files::Exists(const fs::path& path)
	{
		std::string name;
		const auto set = FindSet(path, name);
		std::error_code error;
		if (!set) return fs::exists(path, error);
		if (name.empty() || set->Entries.contains(name)) return true;

		// A pack has no folders, only names with a slash in them
		const auto next = set->Entries.lower_bound(name + "/");
		return next != set->Entries.end() && next->first.starts_with(name + "/");
	}

	std::vector<std::string> Files::List(const fs::path& folder)
	{
		std::vector<std::string> names;
		std::string begin;
		if (const auto set = FindSet(folder, begin))
		{
			if (!begin.empty()) begin += "/";
			for (auto entry = set->Entries.lower_bound(begin); entry != set->Entries.end() && entry->first.starts_with(begin); ++entry)
				if (entry->first.find('/', begin.size()) == std::string::npos) names.push_back(entry->first.substr(begin.size()));
			return names;
		}

		std::error_code error;
		for (const auto& entry : fs::directory_iterator(folder, error))
			if (entry.is_regular_file(error)) names.push_back(ToName(entry.path().filename()));
		std::sort(names.begin(), names.end());  // The disk has no order, or one of its own
		return names;
	}

	std::string Files::GetFault(const fs::path& path)
	{
		std::string name;
		const auto set = FindSet(path, name);
		return set ? set->Fault : "";
	}

	void Files::ForgetPacks()
	{
		const std::lock_guard lock(s_Mutex);
		s_Sets.clear();
	}
}
```

- **An empty file and a missing file are not the same.** So `Read()` returns an `std::optional`.
- **Folders do not exist in a pack.** There are only names with a slash in them. "Is there a folder `assets/levels`?" becomes "Is there a name that begins with `assets/levels/`?" The map is sorted, so the answer is at the first name that is not smaller.
- **The lists are read once, and then they never change.** So several threads can read without waiting for each other. Only the search for the right set needs the lock.
- **If you export while the game is running**, the game still has the list of the old pack. The places in it are wrong for the new one. The check finds that, and the log has a message. Without it, a texture would show parts of a sound.

Your game needs this class too. This is why it goes into `Game.h`:

**Update `VizEngine/src/VizEngine/Game.h`:**

```diff
 #include "VizEngine/Engine.h"
 #include "VizEngine/Log.h"
 #include "VizEngine/Core/Assets.h"
+#include "VizEngine/Core/Files.h"
 #include "VizEngine/Core/GameClock.h"
 #include "VizEngine/Core/Input.h"
 #include "VizEngine/Core/InputActions.h"
```

> **In your own code**, read files with `Files::Read(Paths::Resolve("assets/story.txt"))`. A `std::ifstream` with the same path works in the editor, and finds nothing in the finished game.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Paths.cpp
     src/VizEngine/Core/ProjectSettings.cpp
     src/VizEngine/Core/Image.cpp
+    src/VizEngine/Core/Files.cpp
+    src/VizEngine/Core/PackFile.cpp
     src/VizEngine/Core/Settings.cpp
     src/VizEngine/Core/Assets.cpp
     src/VizEngine/Core/MaterialFile.cpp
...
     src/VizEngine/Core/Paths.h
     src/VizEngine/Core/ProjectSettings.h
     src/VizEngine/Core/Image.h
+    src/VizEngine/Core/Files.h
+    src/VizEngine/Core/PackFile.h
     src/VizEngine/Core/Settings.h
     src/VizEngine/Core/Assets.h
     src/VizEngine/Core/MaterialFile.h
...
     VizEngine/Core/ComponentRegistry.h
     VizEngine/Core/Components.h
     VizEngine/Core/FileWatch.h
+    VizEngine/Core/Files.h
     VizEngine/Core/GameClock.h
     VizEngine/Core/GameLibrary.h
     VizEngine/Core/Input.h
```

`GAME_HEADERS` is the list of the headers that an installed engine contains (**Chapter 68**). `PackFile.h` is not in it, because a game does not need it.

---

## Step 3: Everybody Uses It

Now we go through the engine and look for everybody who opens a file of the project or a shader. We begin with the paths themselves:

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 #include "Paths.h"
+#include "Files.h"
 #include "VizEngine/Log.h"

 #include "json.hpp"  // Comes with tinygltf

 #include <cstdlib>
-#include <fstream>
-#include <iterator>
+#include <optional>
+#include <utility>

 #ifdef _WIN32
 	#include <windows.h>
...
 	// Fills the text, or returns what is wrong with the file
 	static std::string ReadFile(const fs::path& file, std::string& text)
 	{
-		std::error_code ignored;
-		if (!fs::is_regular_file(file, ignored))  // Opening a folder can throw later
+		std::optional<std::string> data = Files::Read(file);  // Chapter 73d
+		if (!data)
 			return "There is no file " + Paths::ToUtf8(file);
-
-		std::ifstream stream(file);
-		text.assign(std::istreambuf_iterator<char>(stream), {});
+		text = std::move(*data);
 		return "";
 	}

...
 		s_Project = {};
 		s_Export.clear();

-		std::error_code ignored;
-		if (!fs::is_directory(s_Resources / "shaders", ignored))
+		Files::ForgetPacks();  // Chapter 73d
+		if (const std::string fault = Files::GetFault(s_Resources); !fault.empty())
+			return fault;
+		if (!Files::Exists(s_Resources / "shaders"))
 			return "No shaders of the engine in " + ToUtf8(s_Resources);
 		if (projectFile.empty())
 			return "";
```

The project file is in the pack, so `ReadFile()` must be able to look there. And `OpenProject()` is the right moment for a damaged pack: the player gets one clear message, and not a hundred about missing shaders.

The JSON files are simple. The parser takes a text as well as a stream:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 #include "Assets.h"
 #include "ComponentRegistry.h"
 #include "Components.h"
+#include "Files.h"
 #include "JsonFiles.h"
 #include "Paths.h"
 #include "Scene.h"
 #include "VizEngine/Log.h"

-#include <fstream>
 #include <map>
 #include <set>

...

 	bool ReadRoot(const fs::path& file, json& root)
 	{
-		std::ifstream stream(file);
-		root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
+		root = json::parse(Files::Read(file).value_or(""), nullptr, false);  // false: no exception (Chapter 55)
 		return CheckRoot(root, Paths::ToUtf8(file));
 	}

```

**Update `VizEngine/src/VizEngine/Core/MaterialFile.cpp`:**

```diff
 #include "MaterialFile.h"
 #include "Assets.h"
 #include "ComponentRegistry.h"
+#include "Files.h"
 #include "JsonFiles.h"
 #include "Material.h"
 #include "Paths.h"
...

 	bool LoadMaterial(const fs::path& file, Material& material)
 	{
-		std::ifstream stream(file);
-		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
+		const json root = json::parse(Files::Read(file).value_or(""), nullptr, false);  // false: no exception (Chapter 55)
 		if (!root.is_object())
 		{
 			VP_CORE_ERROR("{} is missing or not a valid JSON object", Paths::ToUtf8(file));
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 #include "Assets.h"
 #include "ComponentRegistry.h"
 #include "Components.h"
+#include "Files.h"
 #include "JsonFiles.h"
 #include "Paths.h"
 #include "VizEngine/Log.h"
...
 		void operator()(SceneLink* value) const
 		{
 			(*this)(&value->Path);
-			if (!value->Path.empty() && !std::filesystem::exists(Paths::Resolve(value->Path)))
+			if (!value->Path.empty() && !Files::Exists(Paths::Resolve(value->Path)))
 				VP_CORE_WARN("\"{}\" points to a scene that does not exist: {}", Field.Name, value->Path);
 		}

```

**Update `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```diff
 #include "InputActions.h"
+#include "Files.h"
 #include "Input.h"
 #include "InputFile.h"
 #include "Paths.h"
 #include "VizEngine/Log.h"

 #include <algorithm>
-#include <fstream>
-#include <iterator>
 #include <optional>

 namespace fs = std::filesystem;
...
 		}
 		m_IsFileBroken = false;

-		std::error_code error;
-		if (!fs::is_regular_file(file, error)) return false;
-
-		std::ifstream stream(file);
-		const std::string text(std::istreambuf_iterator<char>(stream), {});
+		const std::optional<std::string> text = Files::Read(file);
+		if (!text) return false;
 		std::vector<ActionEntry> entries;  // Chapter 73b
-		if (!ReadInputFile(text, entries))
+		if (!ReadInputFile(*text, entries))
 		{
 			VP_CORE_ERROR("{} is not a valid JSON object. The actions stay as they are", Paths::ToUtf8(file));
 			m_IsFileBroken = true;
```

A file that is missing becomes an empty text here. That is no valid JSON, so the messages from the earlier chapters still come. Prefabs need no change, because they are read by the function for scenes.

stb_image has a second set of functions, which take the bytes instead of a name:

**Update `VizEngine/src/VizEngine/Core/Image.cpp`:**

```diff
 #include "Image.h"
+#include "VizEngine/Core/Files.h"
 #include "VizEngine/Core/Paths.h"

 #include "stb_image.h"
...

 	Image Image::Read(const std::filesystem::path& file, int maxSize)
 	{
-		const std::string name = Paths::ToUtf8(file);
+		const std::string data = Files::Read(file).value_or("");  // Chapter 73d
+		const auto* bytes = reinterpret_cast<const unsigned char*>(data.data());
+		const int count = static_cast<int>(data.size());
 		glm::ivec2 whole(0);
 		int channels = 0;
-		if (stbi_is_hdr(name.c_str()))
+		if (stbi_is_hdr_from_memory(bytes, count))
 		{
-			const std::unique_ptr<float, void (*)(void*)> pixels(stbi_loadf(name.c_str(), &whole.x, &whole.y, &channels, 4), stbi_image_free);
+			const std::unique_ptr<float, void (*)(void*)> pixels(stbi_loadf_from_memory(bytes, count, &whole.x, &whole.y, &channels, 4), stbi_image_free);
 			if (!pixels) return {};
 			const glm::ivec2 size = FitSize(whole, maxSize);
 			std::vector<float> smaller = Average(pixels.get(), whole, size);
 			ShowHDR(smaller);
 			return { size.x, size.y, ToBytes(smaller) };
 		}
-		const std::unique_ptr<unsigned char, void (*)(void*)> pixels(stbi_load(name.c_str(), &whole.x, &whole.y, &channels, 4), stbi_image_free);
+		const std::unique_ptr<unsigned char, void (*)(void*)> pixels(stbi_load_from_memory(bytes, count, &whole.x, &whole.y, &channels, 4), stbi_image_free);
 		if (!pixels) return {};
 		const glm::ivec2 size = FitSize(whole, maxSize);
 		if (size != whole)
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
 #include "Texture.h"
 #include "ErrorHandling.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Files.h"
 #include "VizEngine/Core/Paths.h"
 #include "stb_image.h"

...

 namespace VizEngine
 {
+    // Chapter 73d: stb_image cannot look into a pack, so it gets the bytes of the file
+    static unsigned char* Decode(const std::filesystem::path& file, int& width, int& height, int& channels)
+    {
+        const std::string data = Files::Read(file).value_or("");
+        return stbi_load_from_memory(reinterpret_cast<const unsigned char*>(data.data()), static_cast<int>(data.size()), &width, &height, &channels, 4);
+    }
+
     Texture::Texture(const std::string& path)
         : m_texture(0), m_FilePath(path),
           m_Width(0), m_Height(0), m_BPP(0)
     {
-        const std::string file = Paths::ToUtf8(Paths::Resolve(path));  // Chapter 55
+        const std::filesystem::path file = Paths::Resolve(path);  // Chapter 55

         // Flip texture vertically (OpenGL expects bottom-left origin)
         stbi_set_flip_vertically_on_load_thread(1);
         
         // Load image (force 4 channels - RGBA)
-        unsigned char* pixels = stbi_load(file.c_str(), &m_Width, &m_Height, &m_BPP, 4);
+        unsigned char* pixels = Decode(file, m_Width, m_Height, m_BPP);

         // Reset it, or later glTF images would be flipped too. Only for this thread: others read images now (Chapter 72c)
         stbi_set_flip_vertically_on_load_thread(0);

         if (!pixels)
         {
-            VP_CORE_ERROR("Failed to load texture: {} ({})", path, file);
+            VP_CORE_ERROR("Failed to load texture: {} ({})", path, Paths::ToUtf8(file));
             return;
         }

...

     std::shared_ptr<Texture> Texture::LoadFile(const std::string& path, TextureUse use)
     {
-        const std::string file = Paths::ToUtf8(Paths::Resolve(path));
+        const std::filesystem::path file = Paths::Resolve(path);
         int width = 0, height = 0, channels = 0;
-        unsigned char* pixels = stbi_load(file.c_str(), &width, &height, &channels, 4);
+        unsigned char* pixels = Decode(file, width, height, channels);
         if (!pixels)
         {
-            VP_CORE_ERROR("Failed to load texture: {} ({})", path, file);
+            VP_CORE_ERROR("Failed to load texture: {} ({})", path, Paths::ToUtf8(file));
             return nullptr;
         }

...
     std::shared_ptr<Texture> Texture::LoadHDR(const std::string& filepath)
     {
         int width = 0, height = 0, channels = 0;
-        const std::string file = Paths::ToUtf8(Paths::Resolve(filepath));  // Chapter 55
+        const std::filesystem::path file = Paths::Resolve(filepath);  // Chapter 55
+        const std::string bytes = Files::Read(file).value_or("");

         // stb_image loads the top row first, OpenGL expects the bottom row first
         stbi_set_flip_vertically_on_load_thread(1);
-        float* data = stbi_loadf(file.c_str(), &width, &height, &channels, 3);  // Floating-point data, always RGB
+        float* data = stbi_loadf_from_memory(reinterpret_cast<const unsigned char*>(bytes.data()), static_cast<int>(bytes.size()), &width, &height, &channels, 3);  // Floating-point data, always RGB
         stbi_set_flip_vertically_on_load_thread(0);

         if (!data)
         {
-            VP_CORE_ERROR("Failed to load HDR texture: {} ({})", filepath, file);
+            VP_CORE_ERROR("Failed to load HDR texture: {} ({})", filepath, Paths::ToUtf8(file));
             return nullptr;
         }

```

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
 #include "Shader.h"
 #include "ErrorHandling.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Files.h"
 #include "VizEngine/Core/Paths.h"
 #include <stdexcept>
 #include <type_traits>
...
     {
         const std::filesystem::path filePath = Paths::Resolve(shaderFile);  // Chapter 55
         m_Watch.Add(filePath);
-        std::ifstream file(filePath);
-        if (!file.is_open())
+        const std::optional<std::string> text = Files::Read(filePath);
+        if (!text)
         {
             VP_CORE_ERROR("Failed to open shader: {} ({})", shaderFile, Paths::ToUtf8(filePath));
             return {};
...
         enum class ShaderType { None = -1, Vertex = 0, Fragment = 1, Compute = 2 };
         ShaderType type = ShaderType::None;

+        std::istringstream file(*text);
         std::stringstream ss[3];
         std::string line;
         int lineNumber = 0;
...

                 const std::filesystem::path includedPath = Paths::Resolve(path);
                 m_Watch.Add(includedPath);  // Also if it is missing: it can still appear
-                std::ifstream included(includedPath, std::ios::binary);
+                const std::optional<std::string> included = Files::Read(includedPath);
                 if (name.empty() || !included)
                 {
                     VP_CORE_ERROR("Failed to open '{}', included by {}", path, shaderFile);
...
                 {
                     // #line tells the compiler the line and the file of what follows (Chapter 57)
                     ss[int(type)] << "#line 1 " << files.size() << '\n';
-                    ss[int(type)] << included.rdbuf() << '\n';
+                    ss[int(type)] << *included << '\n';
                     ss[int(type)] << "#line " << lineNumber + 1 << " 0\n";
                     files.push_back(path);
                 }
```

A shader is read line by line, so we put its text into a stream. The files behind `#include` go through `Files` too.

A model is more difficult. A `.gltf` file names other files, and tinygltf opens them itself. But it does not call the system directly. It has five functions for files, and we can give it our own:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
 #include "Model.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Files.h"
 #include "VizEngine/Core/Paths.h"

 #define TINYGLTF_NO_INCLUDE_STB_IMAGE
...

         const std::filesystem::path path = Paths::Resolve(filepath);  // Chapter 55
         const std::string file = Paths::ToUtf8(path);
-        if (!std::filesystem::exists(path))
+        if (!Files::Exists(path))
         {
             VP_CORE_ERROR("Model file not found: {} ({})", filepath, file);
             return nullptr;
...
         tinygltf::TinyGLTF loader;
         std::string err, warn;
         bool success = false;
+
+        // Chapter 73d: tinygltf opens the model and the files next to it with these functions
+        const auto toPath = [](const std::string& text) { return std::filesystem::path(std::u8string(text.begin(), text.end())); };
+        tinygltf::FsCallbacks files{};
+        files.FileExists = [toPath](const std::string& name, void*) { return Files::Exists(toPath(name)); };
+        files.ExpandFilePath = [](const std::string& name, void*) { return name; };
+        files.ReadWholeFile = [toPath](std::vector<unsigned char>* out, std::string* error, const std::string& name, void*)
+        {
+            const std::optional<std::string> data = Files::Read(toPath(name));
+            if (data) out->assign(data->begin(), data->end());
+            else if (error) *error += "Cannot read " + name + "\n";
+            return data.has_value();
+        };
+        // It wants all five, also for what we do not need. The size is only there to refuse large files
+        files.WriteWholeFile = [](std::string*, const std::string&, const std::vector<unsigned char>&, void*) { return false; };
+        files.GetFileSizeInBytes = [](size_t* size, std::string*, const std::string&, void*) { *size = 0; return true; };
+        loader.SetFsCallbacks(files);

         if (EndsWith(filepath, ".glb"))
             success = loader.LoadBinaryFromFile(&gltfModel, &err, &warn, file);
...

             // Texture(path) flips the image, but glTF images must not be flipped. So decode it here
             int width = 0, height = 0, channels = 0;
-            unsigned char* pixels = stbi_load(fullPath.c_str(), &width, &height, &channels, 4);
+            const std::string data = Files::Read(std::u8string(fullPath.begin(), fullPath.end())).value_or("");  // Chapter 73d
+            unsigned char* pixels = stbi_load_from_memory(reinterpret_cast<const unsigned char*>(data.data()), static_cast<int>(data.size()), &width, &height, &channels, 4);
             if (pixels)
             {
                 tex = std::make_shared<Texture>(pixels, width, height, 4, use);
```

- **`ReadWholeFile` and `FileExists`** are the ones that matter. The name that they get was put together by tinygltf from the folder of the model and the name in it. For us it is one more path with a pack in it.
- **All five must be there**, or `SetFsCallbacks()` refuses them. We never write a model, so `WriteWholeFile` only says no.
- **Our own loading of textures** has to change as well, because we decode them ourselves.

**What stays as it is:** settings and preferences are in the folder of the user. The library of the game must be a real file, because the system loads it. And whatever saves or compares files belongs to the editor, which never works in a pack.

Build and run the Sandbox. It has no pack, and must look exactly as before. That is a good test for this step.

---

## Step 4: The Export Writes a Pack

**Update `Editor/src/Core/GameExport.h`:**

```diff
 		int Kind = Release;
 		std::string Folder;  // The folder of the game is made in it. Empty: build/export/<kind> in the project
 		bool Zip = false;
+		bool Pack = true;    // All files in one, instead of the folders "assets" and "engine" (Chapter 73d)
 	};
 	const char* GetExportName(int kind);

...
 		std::filesystem::path Folder;
 		std::filesystem::path Program;
 		std::filesystem::path Zip;
+		std::filesystem::path Pack;  // Empty: the files are loose (Chapter 73d)
 		std::uintmax_t Size = 0;
 		std::string Needs;  // See GetNeededLibraries()
 		std::string Fault;
```

**Update `Editor/src/Core/GameExport.cpp`:**

```diff
 #include "FileChanges.h"
 #include "ProgramFile.h"

+#include <VizEngine/Core/PackFile.h>
 #include <VizEngine/Core/Paths.h>
 #include <VizEngine/Core/ProjectSettings.h>

...
 		Copy(Library, folder / Library.filename());

 		// Only what players need, and only names without a folder of this computer
-		Write(fs::path(result.Program).replace_extension(".paths.json"), "{\n  \"engine\": \"engine\",\n  \"project\": \"" + Program + ".vizproject\",\n  \"library\": \""
+		const std::string place = Options.Pack ? Program + ".pack/" : "";  // A pack is like a folder (Chapter 73d)
+		Write(fs::path(result.Program).replace_extension(".paths.json"), "{\n  \"engine\": \"" + place + "engine\",\n  \"project\": \"" + place + Program + ".vizproject\",\n  \"library\": \""
 			+ Paths::ToUtf8(Library.filename()) + "\",\n  \"export\": \"" + GetExportName(Options.Kind) + "\"\n}\n");
 		VizEngine::ProjectSettings project = Project;
 		project.Assets = "assets";
-		Write(folder / ToPath(Program + ".vizproject"), VizEngine::WriteProject("", project));
-
-		fs::create_directories(folder / "engine");
-		fs::copy(Resources / "shaders", folder / "engine/shaders", fs::copy_options::recursive);
-
+		std::vector<VizEngine::PackSource> sources = { { Program + ".vizproject", {}, VizEngine::WriteProject("", project) } };
+
+		for (const auto& entry : fs::recursive_directory_iterator(Resources / "shaders"))
+			if (entry.is_regular_file()) sources.push_back({ "engine/" + Paths::ToUtf8(entry.path().lexically_relative(Resources).generic_u8string()), entry.path() });
 		const std::vector<ExportFile> files = ListExport(Always);
-		std::uintmax_t size = 1, done = 0;
-		for (const ExportFile& file : files) size += file.Size;
-		fs::create_directories(folder / "assets");
 		for (const ExportFile& file : files)
 		{
-			if (*IsStopped) return;
 			if (file.IsMissing) result.Warnings.push_back(file.Path + " is missing. " + file.Reason + " names it");
-			else Copy(Paths::Resolve(file.Path), folder / ToPath(file.Path));
-			done += file.Size;
-			*Progress = static_cast<float>(static_cast<double>(done) / static_cast<double>(size));
+			else sources.push_back({ file.Path, Paths::Resolve(file.Path) });
+		}
+
+		const auto onProgress = [this](float progress) { *Progress = progress; return !*IsStopped; };
+		if (Options.Pack)
+		{
+			result.Pack = folder / ToPath(Program + ".pack");
+			if (const std::string fault = VizEngine::PackFile::Write(result.Pack, sources, onProgress); !fault.empty()) throw std::runtime_error(fault);
+		}
+		else
+		{
+			fs::create_directories(folder / "assets");
+			for (size_t i = 0; i < sources.size(); i++)
+			{
+				const fs::path target = folder / ToPath(sources[i].Name);
+				if (sources[i].File.empty()) Write(target, sources[i].Text);
+				else Copy(sources[i].File, target);
+				if (!onProgress(static_cast<float>(i + 1) / static_cast<float>(sources.size()))) return;
+			}
 		}

 		std::string licenses = ReadText(Resources / "licenses.txt");
...
 			fs::remove_all(old, ignored);
 			result.Folder = Target;
 			result.Program = Target / result.Program.filename();
+			if (!result.Pack.empty()) result.Pack = Target / result.Pack.filename();
 		}
 		catch (const fs::filesystem_error& exception)
 		{
```

Until now, `Fill()` copied the shaders, then the assets, and wrote the project file. Now it makes a list of all of them first. The list goes to `PackFile::Write()`, or to a loop that copies as before. Both kinds of games contain the same files under the same names, and the only other difference is the beginning of two entries in the paths file.

There is one trap. Windows does not care about capital letters. If your scene names `assets/Duck.png` and the file is called `duck.png`, the game works in the editor. In a pack, these are two names, and the duck has no color. So the export now looks for the exact name, and shows the other spelling as missing:

**Update `Editor/src/Core/ExportFiles.cpp`:**

```diff
 		const auto addFile = [&](const std::string& path, const std::string& reason)
 		{
 			if (!known.insert(path).second) return;
+			// Windows would also find it with another spelling, such as Duck.png for duck.png. A pack does not (Chapter 73d)
+			const bool isMissing = !std::binary_search(project.Files.begin(), project.Files.end(), path);
 			std::error_code error;
-			const std::uintmax_t size = fs::file_size(Paths::Resolve(path), error);
-			files.push_back({ path, reason, error ? 0 : size, static_cast<bool>(error) });
+			const std::uintmax_t size = isMissing ? 0 : fs::file_size(Paths::Resolve(path), error);
+			files.push_back({ path, reason, error ? 0 : size, isMissing });
 		};
 		const auto add = [&](std::string path, const std::string& reason)
 		{
```

`binary_search()` may be used because the list from `ListProject()` is sorted (**Chapter 72**). You also gain something without a pack: the same mistake would have broken your game on Linux.

A pack is what most people want, so it is the default. For the terminal, there is an argument for the other kind:

**Update `Editor/src/Core/ExportCommand.h`:**

```diff
 	struct ExportCommand
 	{
 		static constexpr const char* Argument = "--export";
-		static constexpr const char* Usage = "Editor --export Release|Test|Debug MyGame.vizproject [--to folder] [--zip]";
+		static constexpr const char* Usage = "Editor --export Release|Test|Debug MyGame.vizproject [--to folder] [--zip] [--loose]";

 		ExportOptions Options;
 		std::string Project;
```

**Update `Editor/src/Core/ExportCommand.cpp`:**

```diff
 		{
 			const std::string& argument = arguments[i];
 			if (argument == "--zip") command.Options.Zip = true;
+			else if (argument == "--loose") command.Options.Pack = false;  // Chapter 73d
 			else if (argument == "--to" && i + 1 < arguments.size())
 			{
 				// Seen from the working directory, as everybody expects in a terminal
```

And in the window, a check mark:

**Update `Editor/src/ExportWindow.cpp`:**

```diff
 		file.AddGroup(Paths::ToUtf8(Paths::GetProjectFile().generic_u8string()), options)
 			.Choice("Kind", &ExportOptions::Kind, { "Release", "Test", "Debug" })
 			.Field("Folder", &ExportOptions::Folder)
-			.Field("Zip", &ExportOptions::Zip);
+			.Field("Zip", &ExportOptions::Zip)
+			.Field("Pack", &ExportOptions::Pack);  // Chapter 73d
 	}

 	void ExportWindow::LoadOptions()
...
 		ImGui::TextUnformatted("Folder");
 		ImGui::PopItemWidth();

+		hasChanged |= ImGui::Checkbox("One Pack File", &m_Options.Pack);  // Chapter 73d
+		ImGui::SetItemTooltip("All assets and shaders in one file. Otherwise, they are in folders, and everybody can open them");
+		ImGui::SameLine();
 		hasChanged |= ImGui::Checkbox("Zip File", &m_Options.Zip);
 		ImGui::SetItemTooltip("Next to the folder, ready to be sent");
 		if (hasChanged) SaveOptions();
```

The test of the finished folder must ask for loose files now, and we add one for the pack:

**Update `Tests/src/ExportTests.cpp`:**

```diff
 #include <Core/ProjectDocument.h>
 #include <Core/TextHistory.h>

+#include <VizEngine/Core/Files.h>
+#include <VizEngine/Core/PackFile.h>
 #include <VizEngine/Core/Paths.h>

 #include <algorithm>
...
 	REQUIRE(game.CheckProject() == "");
 	Options.Kind = ExportOptions::Test;
 	Options.Zip = true;
+	Options.Pack = false;  // Chapter 73d
 	REQUIRE(Run(game) == ExportState::Done);

 	const fs::path folder = Project / "build/export/Test/MyPond";
...
 	CHECK(Paths::GetExport() == "");
 }

+TEST_CASE_FIXTURE(ExportFixture, "All assets and shaders can be in one pack")
+{
+	GameExport game(Folder / "engine");
+	REQUIRE(Run(game) == ExportState::Done);
+	const fs::path folder = game.GetResult().Folder;
+	CHECK(game.GetResult().Pack == folder / "MyPond.pack");
+	for (const char* name : { "assets", "engine", "MyPond.vizproject" }) CHECK_FALSE(fs::exists(folder / name));
+
+	PackFile pack;
+	REQUIRE(pack.Open(folder / "MyPond.pack") == "");
+	CHECK(pack.GetEntries().size() == 11);  // 9 assets, a shader, the project
+	fs::rename(folder, Folder / "moved");
+	REQUIRE(Paths::Init(Folder / "moved/MyPond.paths.json") == "");
+	CHECK(Paths::GetProjectName() == "My Pond");
+	CHECK(Files::Exists(Paths::Resolve(Paths::GetStartScene())));
+	CHECK(Files::Exists(Paths::Resolve("assets/duck/the duck.bin")));
+	CHECK(Files::Read(Paths::Resolve("resources/shaders/a.shader")) == "shader");
+}
+
+TEST_CASE_FIXTURE(ExportFixture, "Capital letters count, as they do in a pack")
+{
+	Write("my pond/art/a.material", R"({ "texture": "assets/A.png" })");
+	const std::vector<std::string> paths = GetPaths(ListExport({}));
+	CHECK(std::find(paths.begin(), paths.end(), "assets/A.png?") != paths.end());
+}
+
 TEST_CASE_FIXTURE(ExportFixture, "A new export replaces the old one, a failed one does not")
 {
 	GameExport game(Folder / "engine");
...
 	REQUIRE(command);
 	CHECK(command->Options.Kind == ExportOptions::Debug);
 	CHECK(command->Options.Zip);
+	CHECK(command->Options.Pack);  // Chapter 73d
+	CHECK_FALSE(ExportCommand::Read({ "Debug", "a.vizproject", "--loose" })->Options.Pack);
 	CHECK(fs::path(command->Options.Folder) == fs::absolute("games"));
 	CHECK(command->Project == "a b.vizproject");
 	for (const std::vector<std::string>& wrong : { std::vector<std::string>{}, { "Release" }, { "a.vizproject" }, { "Fast", "a.vizproject" }, { "Test", "a.vizproject", "--to" }, { "Test", "a", "b" } })
```

---

## Step 5: Packs from the Terminal

For an update, we need a pack that the export does not make. Any folder will do, as long as the names in it are the same as in the game:

```text
update/
    assets/
        materials/
            ball.material
```

**Create `Editor/src/Core/PackTools.h`:**

```cpp
// Editor/src/Core/PackTools.h
// Chapter 73d: Pack Files — a pack out of a folder, and files out of a pack.

#pragma once

#include <VizEngine/Core/PackFile.h>

#include <filesystem>
#include <optional>
#include <string>
#include <vector>

namespace Editor
{
	/**
	 * For the packs that replace a part of a game, such as Gems.1.pack.
	 * @param folder Has a folder "assets" or "engine" in it, like an exported game
	 * @return What went wrong, or an empty text
	 */
	std::string PackFolder(const std::filesystem::path& folder, const std::filesystem::path& file);

	/** False if this name leads out of the folder that somebody has chosen for it. */
	bool IsSafeName(const std::string& name);

	/** With their folders. Files that are there already stay. @return What went wrong, or an empty text */
	std::string TakeOut(const VizEngine::PackFile& pack, const std::vector<VizEngine::PackEntry>& entries, const std::filesystem::path& folder);
}
```

**Create `Editor/src/Core/PackTools.cpp`:**

```cpp
// Editor/src/Core/PackTools.cpp

#include "PackTools.h"
#include "FileChanges.h"

#include <VizEngine/Core/Paths.h>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static fs::path ToPath(const std::string& text) { return fs::path(std::u8string(text.begin(), text.end())); }

	std::string PackFolder(const fs::path& folder, const fs::path& file)
	{
		std::error_code error;
		if (!fs::is_directory(folder / "assets", error) && !fs::is_directory(folder / "engine", error))
			return Paths::ToUtf8(folder) + " needs a folder \"assets\" or \"engine\" in it, or the game would never look for its files";

		std::vector<VizEngine::PackSource> sources;
		for (fs::recursive_directory_iterator i(folder, error), end; !error && i != end; i.increment(error))
		{
			const std::u8string name = i->path().lexically_relative(folder).generic_u8string();
			std::error_code ignored;
			if (i->is_regular_file(ignored) && !fs::equivalent(i->path(), file, ignored)) sources.push_back({ std::string(name.begin(), name.end()), i->path() });
		}
		if (error) return Paths::ToUtf8(folder) + ": " + error.message();
		return VizEngine::PackFile::Write(file, sources);
	}

	bool IsSafeName(const std::string& name)
	{
		const fs::path path = ToPath(name);
		if (name.empty() || path.has_root_path() || name.find('\\') != std::string::npos) return false;
		for (const fs::path& part : path)
			if (part == "..") return false;
		return true;
	}

	std::string TakeOut(const VizEngine::PackFile& pack, const std::vector<VizEngine::PackEntry>& entries, const fs::path& folder)
	{
		size_t kept = 0;
		std::string damaged;
		for (const VizEngine::PackEntry& entry : entries)
		{
			// Somebody could have made a pack that writes into the start of our system
			if (!IsSafeName(entry.Name)) return "The name \"" + entry.Name + "\" leads out of the folder. This pack was not made by our editor";
			const fs::path file = folder / ToPath(entry.Name);
			std::error_code error;
			if (fs::exists(file, error))
			{
				kept++;
				continue;
			}
			const std::optional<std::string> data = pack.Read(entry);
			if (!data)  // The others can still be saved
			{
				damaged += (damaged.empty() ? "" : ", ") + entry.Name;
				continue;
			}
			fs::create_directories(file.parent_path(), error);
			if (!WriteText(file, *data)) return Paths::ToUtf8(file) + " cannot be written";
		}
		if (!damaged.empty()) return "Damaged, and left out: " + damaged;
		return kept == 0 ? "" : std::to_string(kept) + (kept == 1 ? " file was" : " files were") + " there already, and nothing was replaced";
	}
}
```

- **`PackFolder()` wants a folder `assets` or `engine`.** It is easy to choose `update/assets` instead of `update`. The pack would be fine, its file would be called `materials/ball.material`, and the game would never ask for it. Nobody would see a message.
- **The new pack can be in the folder that is packed.** `fs::equivalent()` finds an older one from the last time, which must not go into the new one.
- **`IsSafeName()`**: soon you will open packs from other people. A name in a pack is only a text, and it can be `../../.bashrc`. If we put this behind the folder that you have chosen, we write into your home folder. Zip programs have made this mistake so often that it has a name, "Zip Slip".
- **`TakeOut()` never replaces a file.** And it goes on after a damaged one, because the others can still be saved.

**Update `Editor/src/Main.cpp`:**

```diff
 #include "EditorApp.h"
 #include "Core/ExportCommand.h"
+#include "Core/PackTools.h"
 #include "Core/Programs.h"
 #include "Core/ProjectList.h"
 #include "StartScreen.h"
...
 	return command->Run() ? 0 : 1;
 }

+// Chapter 73d
+static int MakePack(int argc, const std::filesystem::path& folder, const std::filesystem::path& file)
+{
+	VizEngine::Log::Init(Paths::GetUserFile(".export.log"));
+	const std::string fault = argc == 4 ? Editor::PackFolder(folder, file) : "This is how to make a pack: Editor --pack folder Gems.1.pack";
+	if (fault.empty()) VP_INFO("The pack is ready: {}", Paths::ToUtf8(file));
+	else VP_ERROR("{}", fault);
+	return fault.empty() ? 0 : 1;
+}
+
 #ifdef VP_PLATFORM_WINDOWS
 int wmain(int argc, wchar_t** argv)
 #else
...
 		for (int i = 2; i < argc; i++) arguments.push_back(Paths::ToUtf8(argv[i]));
 		return ExportGame(arguments, resources);
 	}
+	if (argument == "--pack") return MakePack(argc, argc == 4 ? argv[2] : argv[1], argc == 4 ? argv[3] : argv[1]);  // Chapter 73d
 	Editor::ProjectList projects{ Editor::GetProjectListFile() };
 	projects.Load();

```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Picking.h
     src/Core/PictureFolder.cpp
     src/Core/PictureFolder.h
+    src/Core/PackTools.cpp
+    src/Core/PackTools.h
     src/Core/PlayMode.cpp
     src/Core/PlayMode.h
     src/Core/Previews.cpp
```

---

## Step 6: The Window for Packs

What is in a pack? With loose files, you could look into the folder. That must still be possible.

**Create `Editor/src/PackWindow.h`:**

```cpp
// Editor/src/PackWindow.h
// Chapter 73d: Pack Files — what is inside of a pack, and a way to take files out.

#pragma once

#include "Commands.h"
#include "Core/Theme.h"
#include "Panels/FileDialog.h"

#include <VizEngine/Core/PackFile.h>

#include <atomic>
#include <filesystem>
#include <future>
#include <set>
#include <string>
#include <vector>

struct ImGuiMultiSelectIO;

namespace Editor
{
	class PackWindow
	{
	public:
		PackWindow();
		~PackWindow() { m_IsStopped = true; }

		void AddCommands(std::vector<Command>& commands);
		void Open(const std::filesystem::path& file);

		/** In each frame, also while the window is closed. */
		void Draw(const Theme& theme);

		bool IsWorking() const { return m_Checking.valid() || m_Taking.valid() || m_Files.IsReading() || m_Folders.IsReading(); }

	private:
		void Update();
		void Filter();
		void DrawFiles(const Theme& theme);
		void DrawActions(const Theme& theme);
		void ApplyRequests(const ImGuiMultiSelectIO& io);

		VizEngine::PackFile m_Pack;
		std::string m_Fault;
		std::string m_Message;
		std::set<std::string> m_Damaged;

		std::string m_Search;
		int m_Column = 0;
		bool m_IsBackwards = false;
		std::vector<const VizEngine::PackEntry*> m_Visible;
		std::set<std::string> m_Selected;

		bool m_IsOpen = false;
		bool m_IsNew = false;
		FileDialog m_Files;
		FileDialog m_Folders;

		std::atomic<bool> m_IsStopped = false;
		std::future<std::set<std::string>> m_Checking;  // Their destructors wait for the threads, so they come last
		std::future<std::string> m_Taking;
	};
}
```

**Create `Editor/src/PackWindow.cpp`:**

```cpp
// Editor/src/PackWindow.cpp

#include "PackWindow.h"
#include "Core/AssetList.h"
#include "Core/FolderList.h"
#include "Core/PackTools.h"
#include "Icons.h"
#include "Panels/AssetDrag.h"

#include <VizEngine/Core/Paths.h>

#include <imgui.h>
#include <misc/cpp/imgui_stdlib.h>  // std::string
#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <chrono>
#include <utility>

namespace Editor
{
	using VizEngine::PackEntry;
	using VizEngine::PackFile;
	using VizEngine::Paths;

	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }
	static std::filesystem::path ToPath(const std::string& text) { return std::filesystem::path(std::u8string(text.begin(), text.end())); }

	PackWindow::PackWindow()
		: m_Files(Paths::GetUserFile(".files.json")), m_Folders(Paths::GetUserFile(".files.json"))
	{
	}

	void PackWindow::AddCommands(std::vector<Command>& commands)
	{
		commands.push_back({ "File", "Open Pack...", "", [this]
		{
			m_Files.Open("Choose a Pack", "Open", { { "Packs (*.pack)", [](const std::string& name) { return name.ends_with(".pack"); } } });
		} });
	}

	void PackWindow::Open(const std::filesystem::path& file)
	{
		m_IsStopped = true;
		if (m_Checking.valid()) m_Checking.wait();
		if (m_Taking.valid()) m_Taking.wait();
		m_IsStopped = false;
		m_Checking = {};
		m_Taking = {};

		m_Fault = m_Pack.Open(file);
		m_Message.clear();
		m_Damaged.clear();
		m_Selected.clear();
		m_Search.clear();
		m_IsOpen = m_IsNew = true;
		Filter();
		m_Checking = std::async(std::launch::async, [this, pack = m_Pack]
		{
			std::set<std::string> damaged;
			for (const PackEntry& entry : pack.GetEntries())
				if (m_IsStopped) break;
				else if (!pack.Read(entry)) damaged.insert(entry.Name);
			return damaged;
		});
	}

	void PackWindow::Update()
	{
		const auto isReady = [](const auto& future) { return future.valid() && future.wait_for(std::chrono::seconds(0)) == std::future_status::ready; };
		if (isReady(m_Checking)) m_Damaged = m_Checking.get();
		if (isReady(m_Taking))
		{
			m_Message = m_Taking.get();
			if (m_Message.empty()) m_Message = "The files are ready";
		}
	}

	void PackWindow::Filter()
	{
		const ImGuiTextFilter filter(m_Search.c_str());
		m_Visible.clear();
		for (const PackEntry& entry : m_Pack.GetEntries())
			if (filter.PassFilter(entry.Name.c_str())) m_Visible.push_back(&entry);
		std::stable_sort(m_Visible.begin(), m_Visible.end(), [this](const PackEntry* first, const PackEntry* second)
		{
			if (m_IsBackwards) std::swap(first, second);
			return m_Column == 1 ? first->Size < second->Size : first->Name < second->Name;
		});
		// What nobody sees is not taken out
		std::erase_if(m_Selected, [&](const std::string& name)
		{
			return std::none_of(m_Visible.begin(), m_Visible.end(), [&](const PackEntry* entry) { return entry->Name == name; });
		});
	}

```

- **All files are checked in a thread** as soon as the pack is open. The thread gets a copy of `PackFile`. This copy has only the list and the path in it, and it stays valid when you open another pack.
- **`Open()` waits for the old threads.** `m_IsStopped` makes the check end after the current file.
- **Files that the search has hidden are not selected any more.** Otherwise you would search for a name, click "Take Out...", and get files that you do not see.

**Continue `Editor/src/PackWindow.cpp`:**

```cpp
	void PackWindow::Draw(const Theme& theme)
	{
		Update();
		if (m_Files.Draw(theme)) Open(ToPath(m_Files.GetPaths().front()));
		if (m_Folders.Draw(theme))
		{
			std::vector<PackEntry> entries;
			for (const PackEntry* entry : m_Visible)
				if (m_Selected.empty() || m_Selected.contains(entry->Name)) entries.push_back(*entry);
			m_Message.clear();
			m_Taking = std::async(std::launch::async, [pack = m_Pack, entries, folder = ToPath(m_Folders.GetPaths().front())] { return TakeOut(pack, entries, folder); });
		}
		if (!m_IsOpen) return;

		const float letter = ImGui::GetFontSize();
		if (std::exchange(m_IsNew, false)) ImGui::SetNextWindowFocus();
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_FirstUseEver, ImVec2(0.5f, 0.5f));
		ImGui::SetNextWindowSize(ImVec2(44.0f * letter, 36.0f * letter), ImGuiCond_FirstUseEver);
		if (ImGui::Begin("Pack File", &m_IsOpen, ImGuiWindowFlags_NoDocking | ImGuiWindowFlags_NoCollapse))
		{
			ImGui::PushTextWrapPos(0.0f);
			if (m_Fault.empty()) ImGui::TextUnformatted(Paths::ToUtf8(m_Pack.GetFile()).c_str());
			else ImGui::TextColored(ToColor(theme.Error), "%s.", m_Fault.c_str());
			ImGui::PopTextWrapPos();
			if (m_Fault.empty())
			{
				ImGui::SetNextItemWidth(-1.0f);
				if (ImGui::InputTextWithHint("##Search", "Search", &m_Search)) Filter();
				DrawFiles(theme);
				DrawActions(theme);
			}
		}
		ImGui::End();
	}

	void PackWindow::DrawFiles(const Theme& theme)
	{
		const float letter = ImGui::GetFontSize();
		const float below = 2.0f * ImGui::GetFrameHeightWithSpacing();  // For DrawActions()
		if (!ImGui::BeginTable("Files", 2, ImGuiTableFlags_ScrollY | ImGuiTableFlags_RowBg | ImGuiTableFlags_BordersOuter | ImGuiTableFlags_Resizable | ImGuiTableFlags_Sortable,
			ImVec2(0.0f, std::max(ImGui::GetContentRegionAvail().y - below, 6.0f * letter)))) return;
		ImGui::TableSetupScrollFreeze(0, 1);
		ImGui::TableSetupColumn("File", ImGuiTableColumnFlags_WidthStretch | ImGuiTableColumnFlags_DefaultSort);
		ImGui::TableSetupColumn("Size", ImGuiTableColumnFlags_WidthFixed | ImGuiTableColumnFlags_PreferSortDescending, 6.0f * letter);
		ImGui::TableHeadersRow();
		if (ImGuiTableSortSpecs* sort = ImGui::TableGetSortSpecs(); sort && sort->SpecsDirty && sort->SpecsCount > 0)
		{
			m_Column = sort->Specs[0].ColumnIndex;
			m_IsBackwards = sort->Specs[0].SortDirection == ImGuiSortDirection_Descending;
			sort->SpecsDirty = false;
			Filter();
		}

		ApplyRequests(*ImGui::BeginMultiSelect(ImGuiMultiSelectFlags_ClearOnEscape | ImGuiMultiSelectFlags_ClearOnClickVoid | ImGuiMultiSelectFlags_BoxSelect1d,
			static_cast<int>(m_Selected.size()), static_cast<int>(m_Visible.size())));
		ImGuiListClipper clipper;
		clipper.Begin(static_cast<int>(m_Visible.size()));
		while (clipper.Step())
		{
			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
			{
				const PackEntry& entry = *m_Visible[i];
				const bool isDamaged = m_Damaged.contains(entry.Name);
				ImGui::PushID(entry.Name.c_str());
				ImGui::TableNextRow();
				ImGui::TableNextColumn();
				ImGui::SetNextItemSelectionUserData(i);
				ImGui::Selectable("##Entry", m_Selected.contains(entry.Name), ImGuiSelectableFlags_SpanAllColumns);
				ImGui::SameLine(0.0f, 0.0f);
				ImGui::TextDisabled("%s", GetIcon(GetAssetKind(entry.Name)));
				ImGui::SameLine(1.8f * letter);
				if (isDamaged) ImGui::TextColored(ToColor(theme.Error), "%s", entry.Name.c_str());
				else ImGui::TextUnformatted(entry.Name.c_str());
				ImGui::TableNextColumn();
				if (isDamaged) ImGui::TextColored(ToColor(theme.Error), "damaged");
				else ImGui::TextDisabled("%s", FormatSize(entry.Size).c_str());
				ImGui::PopID();
			}
		}
		ApplyRequests(*ImGui::EndMultiSelect());
		ImGui::EndTable();
	}

```

The button works on the selected files. If nothing is selected, it takes everything that the table shows, and its text says so.

**Continue `Editor/src/PackWindow.cpp`:**

```cpp
	// The same as in the file dialog (Chapter 72f)
	void PackWindow::ApplyRequests(const ImGuiMultiSelectIO& io)
	{
		for (const ImGuiSelectionRequest& request : io.Requests)
		{
			const bool isAll = request.Type == ImGuiSelectionRequestType_SetAll;
			const size_t first = isAll ? 0 : static_cast<size_t>(request.RangeFirstItem);
			const size_t last = isAll ? m_Visible.size() : std::min(static_cast<size_t>(request.RangeLastItem) + 1, m_Visible.size());
			if (isAll) m_Selected.clear();
			for (size_t i = first; i < last; i++)
			{
				if (request.Selected) m_Selected.insert(m_Visible[i]->Name);
				else m_Selected.erase(m_Visible[i]->Name);
			}
		}
	}

	void PackWindow::DrawActions(const Theme& theme)
	{
		uint64_t size = 0;
		size_t count = 0;
		for (const PackEntry* entry : m_Visible)
			if (m_Selected.empty() || m_Selected.contains(entry->Name)) size += entry->Size, count++;
		ImGui::AlignTextToFramePadding();
		ImGui::TextUnformatted(fmt::format("{} {}{}, {}", count, count == 1 ? "file" : "files", m_Selected.empty() ? "" : " selected", FormatSize(size)).c_str());
		ImGui::SameLine();
		if (m_Checking.valid()) ImGui::TextDisabled("Checking...");
		else if (m_Damaged.empty()) ImGui::TextDisabled("Nothing is damaged");
		else ImGui::TextColored(ToColor(theme.Error), "%s %zu damaged", Icons::Warning, m_Damaged.size());

		ImGui::BeginDisabled(count == 0 || m_Taking.valid());
		if (ImGui::Button(m_Selected.empty() ? "Take All Out..." : "Take Out..."))
			m_Folders.OpenForFolder("Where should the files be?", "Take This Folder", "");
		ImGui::SetItemTooltip("Copies the files into a folder. The pack stays as it is");
		ImGui::EndDisabled();
		ImGui::SameLine();
		ImGui::TextUnformatted(m_Taking.valid() ? "Copying..." : m_Message.c_str());
	}
}
```

After an export, one button leads to the new pack:

**Update `Editor/src/ExportWindow.h`:**

```diff
 		std::function<void()> Save;                             // The scene and the materials
 		std::function<void(const std::string& path)> ShowAsset;
 		std::function<void()> OnSettings;                       // We have changed the project file
+		std::function<void(const std::filesystem::path& file)> ShowPack;  // Chapter 73d

 		ExportWindow();

```

**Update `Editor/src/ExportWindow.cpp`:**

```diff
 			ImGui::SameLine();
 			if (ImGui::Button("Show the Folder"))
 				ImGui::GetPlatformIO().Platform_OpenInShellFn(ImGui::GetCurrentContext(), Paths::ToUtf8(result.Folder.parent_path()).c_str());
+			if (!result.Pack.empty())
+			{
+				ImGui::SameLine();
+				if (ImGui::Button("Show the Pack")) ShowPack(result.Pack);
+				ImGui::SetItemTooltip("What is inside, and a way to take files out");
+			}
 			std::string text = fmt::format("Ready: {}, {}", Paths::ToUtf8(result.Folder), FormatSize(result.Size));
 			std::error_code error;
 			if (!result.Zip.empty()) text += ", as a zip file " + FormatSize(std::filesystem::file_size(result.Zip, error));
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "FileCommands.h"
 #include "ImportWindow.h"
 #include "Layouts.h"
+#include "PackWindow.h"
 #include "Panels/AssetPanel.h"
 #include "Panels/ConsolePanel.h"
 #include "Panels/GamePanel.h"
...
 		CodeCommands m_Code{ m_SceneFiles, m_Console };  // Chapter 72j
 		ProjectSettingsWindow m_Project;  // Chapter 73
 		ExportWindow m_Export;  // Chapter 73c
+		PackWindow m_Pack;  // Chapter 73d

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		};
 		m_Export.ShowAsset = [this](const std::string& path) { ShowAsset(path); };
 		m_Export.OnSettings = [this] { m_Project.TakeChange(); };
+		m_Export.ShowPack = [this](const std::filesystem::path& file) { m_Pack.Open(file); };  // Chapter 73d
 		// Chapter 72h
 		m_Assets.CheckPrefabs = [this](const std::vector<entt::entity>& entities) { return m_Entities.CheckPrefabs(entities); };
 		m_Assets.MakePrefabs = [this](const std::vector<entt::entity>& entities, const std::string& folder) { m_Entities.MakePrefabs(entities, folder); };
...
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
 		m_Project.AddCommands(m_Commands);  // Chapter 73
 		m_Export.AddCommands(m_Commands);  // Chapter 73c
+		m_Pack.AddCommands(m_Commands);  // Chapter 73d
 		m_Commands.push_back({ "File", "Projects...", "Ctrl+Shift+Q", [this] { Quit(StartScreen::Argument); } });  // Chapter 72i
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [this] { Quit({}); } });
 		m_Entities.AddCommands(m_Commands);
...
 		ApplyRendering();
 		m_Project.Draw(m_Appearance.GetTheme());  // Chapter 73
 		m_Export.Draw(m_Appearance.GetTheme());  // Chapter 73c
+		m_Pack.Draw(m_Appearance.GetTheme());  // Chapter 73d

 		// When a slider or a menu is let go, not in each frame in which it moves
 		const bool isWidgetActive = ImGui::IsAnyItemActive();
...
 		// The trail has everything that ImGui got from mouse and keyboard for this frame
 		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Import.IsBusy();
 		m_Assets.Pictures.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), !m_Play.IsActive());  // Chapter 72b
-		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking() || m_Code.IsWorking() || m_Export.IsWorking() || m_Project.TakesInput(), m_HasFocus);
+		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking() || m_Code.IsWorking() || m_Export.IsWorking() || m_Pack.IsWorking() || m_Project.TakesInput(), m_HasFocus);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/ImportWindow.h
     src/Layouts.cpp
     src/Layouts.h
+    src/PackWindow.cpp
+    src/PackWindow.h
     src/ProjectSettingsWindow.cpp
     src/ProjectSettingsWindow.h
     src/SceneFiles.cpp
```

---

## Step 7: Tests

**Create `Tests/src/PackTests.cpp`:**

```cpp
// Tests/src/PackTests.cpp
// Chapter 73d: Pack Files — the format, damaged packs, extra packs, and loading out of a pack.

#include <doctest.h>

#include <Core/PackTools.h>

#include <VizEngine/Core/Files.h>
#include <VizEngine/Core/Image.h>
#include <VizEngine/Core/InputActions.h>
#include <VizEngine/Core/Material.h>
#include <VizEngine/Core/MaterialFile.h>
#include <VizEngine/Core/PackFile.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Scene.h>
#include <VizEngine/Core/SceneFile.h>

#include <atomic>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

struct PackFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsychePackTests";
	fs::path File = Folder / "Gems.pack";

	PackFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder);
		Files::ForgetPacks();
	}
	~PackFixture()
	{
		Files::ForgetPacks();
		fs::remove_all(Folder);
	}

	void Write(const fs::path& path, const std::string& text) const
	{
		fs::create_directories((Folder / path).parent_path());
		std::ofstream(Folder / path, std::ios::binary) << text;
	}
	static std::string Read(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	static std::vector<PackSource> GetSources()
	{
		return { { "b/two.txt", {}, "Two" }, { "a.txt", {}, std::string("O\0ne\r\n", 6) }, { "b/deep/three.txt", {}, "" }, { "b.txt", {}, "B" } };
	}
};

// ----- The format -----

TEST_CASE_FIXTURE(PackFixture, "A pack gives back what was written")
{
	Write("disk.txt", "From the disk");
	std::vector<PackSource> sources = GetSources();
	sources.push_back({ "c/disk.txt", Folder / "disk.txt" });
	REQUIRE(PackFile::Write(File, sources) == "");

	PackFile pack;
	REQUIRE(pack.Open(File) == "");
	std::vector<std::string> names;
	for (const PackEntry& entry : pack.GetEntries()) names.push_back(entry.Name);
	CHECK(names == std::vector<std::string>{ "a.txt", "b.txt", "b/deep/three.txt", "b/two.txt", "c/disk.txt" });
	CHECK(pack.Read(pack.GetEntries()[0]) == std::string("O\0ne\r\n", 6));
	CHECK(pack.Read(pack.GetEntries()[2]) == "");
	CHECK(pack.Read(pack.GetEntries()[4]) == "From the disk");
}

TEST_CASE_FIXTURE(PackFixture, "The format is the same on all computers")
{
	REQUIRE(PackFile::Write(File, { { "a", {}, "xyz" } }) == "");
	const std::string data = Read(File);
	REQUIRE(data.size() == 40 + 33 + 3);
	CHECK(data.substr(0, 8) == "VIZPACK\n");
	CHECK(data[8] == 1);                  // Version
	CHECK(data[16] == 1);                 // Files
	CHECK(data[24] == 33);                // Size of the list
	CHECK(data[40] == 1);                 // Length of the name
	CHECK(data[48] == 'a');
	CHECK(data[49] == 40 + 33);           // Place
	CHECK(data[57] == 3);                 // Size
	CHECK(data.substr(73) == "xyz");
	CHECK(PackFile::GetCheck("") == 0xcbf29ce484222325ull);  // Known values of FNV-1a
	CHECK(PackFile::GetCheck("a") == 0xaf63dc4c8601ec8cull);
}

TEST_CASE_FIXTURE(PackFixture, "Writing a pack can fail or be stopped")
{
	CHECK(PackFile::Write(File, { { "a", Folder / "gone.txt" } }).find("gone.txt") != std::string::npos);
	CHECK(PackFile::Write(Folder / "no folder/a.pack", GetSources()) != "");
	int calls = 0;
	CHECK(PackFile::Write(File, GetSources(), [&](float) { return ++calls < 2; }) != "");
	CHECK(calls == 2);
}

TEST_CASE_FIXTURE(PackFixture, "A damaged pack is refused, and never crashes")
{
	REQUIRE(PackFile::Write(File, GetSources()) == "");
	const std::string good = Read(File);
	PackFile pack;
	for (size_t size = 0; size < good.size(); size++)  // A download that has ended too early
	{
		CAPTURE(size);
		Write("Gems.pack", good.substr(0, size));
		CHECK(pack.Open(File) != "");
		CHECK(pack.GetEntries().empty());
	}
	for (size_t place = 0; place < good.size(); place++)
	{
		CAPTURE(place);
		std::string bad = good;
		bad[place] = static_cast<char>(bad[place] ^ 0x81);
		Write("Gems.pack", bad);
		bool isFound = pack.Open(File) != "";
		for (const PackEntry& entry : pack.GetEntries()) isFound |= !pack.Read(entry);
		CHECK(isFound);
	}

	std::string later = good;
	later[8] = 2;
	Write("Gems.pack", later);
	CHECK(pack.Open(File).find("version 2") != std::string::npos);
	CHECK(pack.Open(Folder / "gone.pack") != "");
	CHECK(pack.Open(Folder) != "");
}

```

The test for damaged packs is worth a closer look. It takes a good pack and cuts it off after 0 bytes, after 1 byte, after 2 bytes, up to the last one. Then it changes each byte once. Each of these packs must be refused, or one of its files must be. We do not have to think about which bytes are dangerous, because we try all of them.

**Continue `Tests/src/PackTests.cpp`:**

```cpp
// ----- Files -----

TEST_CASE_FIXTURE(PackFixture, "Files are read from the disk and from a pack in the same way")
{
	for (const PackSource& source : GetSources()) Write("disk" / fs::path(source.Name), source.Text);
	REQUIRE(PackFile::Write(File, GetSources()) == "");
	for (const fs::path& root : { Folder / "disk", File })
	{
		CAPTURE(root);
		CHECK(Files::Read(root / "a.txt") == std::string("O\0ne\r\n", 6));
		CHECK(Files::Read(root / "b/deep/three.txt") == "");
		CHECK_FALSE(Files::Read(root / "gone.txt"));
		CHECK_FALSE(Files::Read(root / "b"));
		CHECK(Files::Exists(root));
		CHECK(Files::Exists(root / "a.txt"));
		CHECK(Files::Exists(root / "b"));
		CHECK(Files::Exists(root / "b/deep"));
		CHECK_FALSE(Files::Exists(root / "b/de"));
		CHECK(Files::List(root) == std::vector<std::string>{ "a.txt", "b.txt" });
		CHECK(Files::List(root / "b") == std::vector<std::string>{ "two.txt" });
		CHECK(Files::List(root / "gone").empty());
	}
}

TEST_CASE_FIXTURE(PackFixture, "A folder can have the ending of a pack")
{
	Write("Old.pack/a.txt", "A");
	CHECK(Files::Read(Folder / "Old.pack/a.txt") == "A");
	CHECK(Files::GetFault(Folder / "Old.pack") == "");
}

TEST_CASE_FIXTURE(PackFixture, "The extra pack with the highest number wins")
{
	const auto write = [&](const char* file, const std::string& text, const char* extra) { REQUIRE(PackFile::Write(Folder / file, { { "same.txt", {}, text }, { extra, {}, text } }) == ""); };
	write("Gems.pack", "0", "zero.txt");
	write("Gems.2.pack", "2", "two.txt");
	write("Gems.10.pack", "10", "ten.txt");
	write("Gems.x.pack", "x", "x.txt");
	write("Other.11.pack", "11", "eleven.txt");
	CHECK(Files::Read(File / "same.txt") == "10");
	CHECK(Files::List(File) == std::vector<std::string>{ "same.txt", "ten.txt", "two.txt", "zero.txt" });

	Write("Gems.11.pack", "This is not a pack");
	CHECK(Files::GetFault(File) == "");  // The lists are read once
	Files::ForgetPacks();
	CHECK(Files::GetFault(File).find("Gems.11.pack") != std::string::npos);
}

TEST_CASE_FIXTURE(PackFixture, "Several threads can read from one pack")
{
	std::vector<PackSource> sources;
	for (int i = 0; i < 50; i++) sources.push_back({ std::to_string(i), {}, std::string(1000 + i, static_cast<char>('a' + i % 26)) });
	REQUIRE(PackFile::Write(File, sources) == "");
	std::atomic<int> good = 0;
	std::vector<std::thread> threads;
	for (int i = 0; i < 4; i++)
		threads.emplace_back([&] { for (const PackSource& source : sources) if (Files::Read(File / source.Name) == source.Text) good++; });
	for (std::thread& thread : threads) thread.join();
	CHECK(good == 200);
}

```

"Files are read from the disk and from a pack in the same way" runs the same checks for a folder and a pack. If the two ever give different answers, a game would work in the editor and not for your players.

**Continue `Tests/src/PackTests.cpp`:**

```cpp
// ----- A game in a pack -----

TEST_CASE_FIXTURE(PackFixture, "A project is opened from a pack")
{
	const std::string bitmap("P6 2 1 255 \x01\x02\x03\x04\x05\x06", 17);
	REQUIRE(PackFile::Write(File, {
		{ "engine/shaders/a.shader", {}, "" },
		{ "Gems.vizproject", {}, R"({ "name": "Gems", "assets": "assets", "startScene": "assets/main.scene" })" },
		{ "assets/main.scene", {}, R"({ "Version": 1, "Entities": [ { "ID": "0000000000000001", "Components": { "Name": "Duck" } } ] })" },
		{ "assets/a.material", {}, R"({ "roughness": 0.25 })" },
		{ "assets/input.json", {}, R"({ "Jump": [ "Space" ] })" },
		{ "assets/a.ppm", {}, bitmap } }) == "");
	Write("Gems.paths.json", R"({ "engine": "Gems.pack/engine", "project": "Gems.pack/Gems.vizproject", "library": "Gems.so", "export": "Test" })");
	REQUIRE(Paths::Init(Folder / "Gems.paths.json") == "");
	CHECK(Paths::GetProjectName() == "Gems");
	CHECK(Files::Exists(Paths::Resolve(Paths::GetStartScene())));

	Material material;
	CHECK(LoadMaterial(Paths::Resolve("assets/a.material"), material));
	CHECK(material.Roughness == 0.25f);
	const Image image = Image::Read(Paths::Resolve("assets/a.ppm"), 8);
	CHECK(image.Width == 2);
	CHECK(image.Pixels == std::vector<unsigned char>{ 1, 2, 3, 255, 4, 5, 6, 255 });

	// An extra pack changes a part of the game
	REQUIRE(PackFile::Write(Folder / "Gems.1.pack", { { "assets/a.material", {}, R"({ "roughness": 0.75 })" } }) == "");
	REQUIRE(Paths::Init(Folder / "Gems.paths.json") == "");
	CHECK(LoadMaterial(Paths::Resolve("assets/a.material"), material));
	CHECK(material.Roughness == 0.75f);

	Write("Gems.1.pack", "broken");
	CHECK(Paths::Init(Folder / "Gems.paths.json").find("Gems.1.pack") != std::string::npos);
}

// ----- Tools of the editor -----

TEST_CASE_FIXTURE(PackFixture, "A pack can be made from a folder, and taken apart again")
{
	Write("mod/assets/a.txt", "A");
	Write("mod/assets/sub/b.txt", "B");
	REQUIRE(PackFolder(Folder / "mod", File) == "");
	CHECK(PackFolder(Folder / "mod/assets", Folder / "wrong.pack") != "");  // Its files would have the wrong names
	CHECK(PackFolder(Folder / "gone", Folder / "wrong.pack") != "");
	CHECK_FALSE(fs::exists(Folder / "wrong.pack"));

	PackFile pack;
	REQUIRE(pack.Open(File) == "");
	Write("out/assets/a.txt", "Mine");
	CHECK(TakeOut(pack, pack.GetEntries(), Folder / "out").starts_with("1 file was"));
	CHECK(Read(Folder / "out/assets/a.txt") == "Mine");
	CHECK(Read(Folder / "out/assets/sub/b.txt") == "B");
	CHECK(TakeOut(pack, pack.GetEntries(), Folder / "new") == "");

	// One damaged file does not hold back the others
	std::string data = Read(File);
	data[pack.GetEntries()[0].Place] = 'X';
	Write("Gems.pack", data);
	CHECK(TakeOut(pack, pack.GetEntries(), Folder / "rescue").find("assets/a.txt") != std::string::npos);
	CHECK_FALSE(fs::exists(Folder / "rescue/assets/a.txt"));
	CHECK(Read(Folder / "rescue/assets/sub/b.txt") == "B");
}

TEST_CASE_FIXTURE(PackFixture, "No file is written outside of the chosen folder")
{
	for (const char* name : { "a.txt", "a/b.txt", "a..b", "...", ".hidden" }) CHECK(IsSafeName(name));
	for (const char* name : { "", "../a", "a/../../b", "/a", "a\\..\\b", ".." }) CHECK_FALSE(IsSafeName(name));
	REQUIRE(PackFile::Write(File, { { "../evil.txt", {}, "" } }) == "");
	PackFile pack;
	REQUIRE(pack.Open(File) == "");
	CHECK(TakeOut(pack, pack.GetEntries(), Folder / "out") != "");
	CHECK_FALSE(fs::exists(Folder / "evil.txt"));
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/BuildTests.cpp
     src/ProjectSettingsTests.cpp
     src/ExportTests.cpp
+    src/PackTests.cpp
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

1. **Open "First Game"**, then File > Export... "One Pack File" is on. Click "Export and Run". The game looks as before.
2. **Look into its folder.** Besides the program and the libraries there are only the pack, the paths file and the licenses.
3. **Click "Show the Pack".** The window shows your assets, the shaders and the project file. Click "Size" to see the largest ones first, and search for "material":

   ![The window for packs: a table with icons, names and sizes of all files, a search above it, and below it the number of files, the words Nothing is damaged and a button to take them out](../images/73d-folder.png)

4. **Change the finished game.** Select `assets/materials/ball.material`, click "Take Out...", and choose a new empty folder `update`. Open the file in a text editor and set `baseColor` to `[0.1, 0.35, 1.0, 1.0]`. Then make a pack out of the folder, next to the one of the game:

   ```text
   # Windows
   build\bin\Release\Editor.exe --pack "C:\path\to\update" "C:\path\to\Gems\Gems.1.pack"

   # Linux
   build/bin/Editor --pack "/path/to/update" "/path/to/Gems/Gems.1.pack"
   ```

   Start the game. The ball is blue, and `Gems.pack` has not changed:

   ![The exported game. The ball is blue instead of red](../images/73d-game.png)

   Delete `Gems.1.pack`, and it is red again.
5. **Damage a pack.** Make a copy of `Gems.pack`, open it in an editor for binary files, search for "Entities", and change one letter of it. Then choose it with File > Open Pack...:

   ![One line of the table is red and says damaged, and below the table stands a warning with the number 1](../images/73d-damaged.png)

6. **Cut the copy off in the middle**, put it in the place of the real one, and start the game from a terminal. It says that the pack is damaged, and does not start.
7. **Switch "One Pack File" off**, and export again. The folders `assets` and `engine` are back.

---

## What Does It Cost?

We have packed all assets of the Sandbox together with the shaders, 207 MB in 337 files, and measured on an AMD Ryzen 9 7950X3D with all files in memory:

| | Time |
|---|---|
| Making the pack | 0.23 s |
| Start and end of the Sandbox, loose files | 0.77 s |
| Start and end of the Sandbox, one pack | 0.82 s |

The pack is a little slower here. The reason is the check of each file: FNV-1a needs about 0.16 s for 200 MB. With the files in memory, this is the worst case for a pack. We have not measured a slow disk, where opening many files costs more.

---

## Limits of the Method

- **Each file is read as a whole.** For a texture that is right. A long piece of music would be in memory completely, although only a second of it is needed at a time.
- **A pack hides nothing.** Everybody can open it with our editor. That is not a mistake, but do not put a secret into it.
- **Nothing stops a wrong update.** `Gems.1.pack` from another version of the game is read without a question. If it contains an old scene, the game has an old scene.
- **An extra pack cannot delete a file** of the first one, only replace it. And it cannot contain code, because the library of the game is not in a pack.
- **Each export writes the whole pack again**, even if you have changed one material.
- **stb_image counts bytes with an `int`.** A single picture file can have up to 2 GB.
- **Tried in part on Windows.** All tests and `--pack` were run in Wine, with a build from `clang-cl`. They make the same pack as on Linux, byte for byte. The window of an exported game was not tried there.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A file of your own is found in the editor, but not in the finished game | It is opened with `std::ifstream` | `Files::Read()` |
| `Files::List()` of the pack itself is empty | The path from a folder to itself is `.`, and no name begins with it | An empty name for the pack itself |
| A model has no textures, but its shape is right | tinygltf reads the pack, our own `stbi_load()` does not | `stbi_load_from_memory()` |
| `SetFsCallbacks()` has no effect | One of the five functions is missing | Give it all five |
| An asset is missing only in the finished game | Capital letters in its name | The table of the export shows it as missing |
| An extra pack has no effect | It was made from the folder `assets`, and not from the one above | `PackFolder()` refuses that |
| `Gems.10.pack` loses against `Gems.2.pack` | The numbers were compared as texts | `std::stoi()` |
| A damaged pack ends in `std::bad_alloc` | A size from the file was believed | Compare it with the size of the file first |

---

## Milestone

**Chapter 73d Complete — Pack Files**

At this point, your engine has:

**One place that opens files**, on the disk and in a pack.

**Exported games in a few files**, with a check for each asset.

**Extra packs**, which change a finished game without touching it.

And your editor can show you what is inside of a pack, and take it out again.

---

## Exercises

1. **From the terminal, the other way.** Add `Editor --unpack Gems.pack folder`. *Check:* pack the folder again with `--pack`, and compare the two packs. They are the same, byte for byte.
2. **Levels without a list.** Let your game write the names of all scenes in `assets/scenes` into the log, with `Files::List()`. *Check:* the finished game writes the same names as the player in the editor. Then make a `Gems.1.pack` with one more scene. Its name is in the log too, and you did not build anything.
3. **Who has won?** If there are extra packs next to the one in the window, show for each file which pack the game would take it from. *Check:* with the blue ball from above, `ball.material` belongs to `Gems.1.pack`, and all others to `Gems.pack`. Add a test with three packs.

---

## What's Next

Your game is ready for other people. The engine is not: a project does not say for which version it was made, and somebody without a compiler only finds out from a page of messages.

**Chapter 73e: Versions and Tools** gives projects a version, and lets the editor say what is missing.

> **Next:** [Chapter 73e: Versions and Tools](73e_VersionsAndTools.md)

> **Previous:** [Chapter 73c: Export](73c_Export.md)

> **Index:** [Table of Contents](INDEX.md)
