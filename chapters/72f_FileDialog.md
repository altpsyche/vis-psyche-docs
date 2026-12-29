\newpage

# Chapter 72f: File Dialog

"Import..." opens a file dialog that the editor draws itself. The editor also remembers where each imported file came from. With one click, it takes the newest version from there.

---

## Introduction

Two things are still missing for importing files.

First, you need a second window. Make the editor as large as your screen, and try to drag a file on it. You have to make it smaller, open the file manager beside it, and walk to your downloads.

Second, files change. The artist who made your chess set sends a new version, with another board. You download it, and then? You have to find the folder in the project, drop the files there, and answer the questions again. The editor has seen both places one week ago, and has forgotten them.

**This chapter's solution** is a file dialog, and a list of sources. The dialog knows nothing about importing. It shows folders and gives back paths, and everything after that is the import of **Chapter 72e**. The list has two paths for each imported file: where it is in the project, and where it came from.

The idea to keep from this chapter:

> **What the user has told you once, you should not ask again.**

---

## What We're Building

![The file dialog with places on the left, a folder with models and images, and two selected files](../images/72f-dialog.png)

| Class / File | Description |
|---|---|
| **FolderList** | What is in a folder, in which order, and where people keep their files. |
| **FileDialog** | Shows folders, and gives back the chosen files. |
| **ImportWindow** update | Imports what the dialog gives it, and imports files again. |
| **ImportSources** | Where each file of the project came from. |
| **FileImport** update | Files whose place is already known. |
| **FileCommands** update | "Import..." and "Import Again" in the menu of the browser. |

---

## Background

### The dialog of the system, or our own?

Each system has a file dialog, and every user knows it. So why do we draw one?

| | Dialog of the system | Our own |
|---|---|---|
| Looks like | The other programs | The editor |
| Code | Windows: a COM interface. Linux: a message to another program, or a library such as GTK. macOS: Objective-C | The same for all |
| While it is open | It has a loop of its own. The editor stands still, or needs a thread | It is a window like all others |
| Tests | Nobody can press its buttons | We can |

Both ways are good. Unity and Unreal Engine use the dialog of the system. Godot has its own, and can use both. Blender draws its own. For us, one dialog for all systems is less code than three, and we have all parts of it: a table, a list with several selected lines, a text field.

### Where are the downloads?

These folders do not have the same place on every computer. On a German Linux, the desktop is the folder `Schreibtisch`. Somebody else has moved the downloads to another drive.

On Windows, `SHGetKnownFolderPath()` gives us the right folder. On Linux, there is a small text file for this, `~/.config/user-dirs.dirs`:

```
XDG_DESKTOP_DIR="$HOME/Schreibtisch"
XDG_DOWNLOAD_DIR="/data/Downloads"
```

### Not in the project

A source is a path such as `/home/me/Downloads/chess/chess_set_1k.gltf`. This path only means something on your computer. If we wrote it into the project, your colleague would get it with git, and it would be wrong there. It also tells everybody your user name.

So the sources go into your user folder, like the last folders of the dialog and the angles of the pictures.

---

## Step 1: What Is in a Folder?

**Create `Editor/src/Core/FolderList.h`:**

```cpp
// Editor/src/Core/FolderList.h
// Chapter 72f: File Dialog — what is in a folder of the computer, and where people keep their files.

#pragma once

#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	struct FolderEntry
	{
		std::string Name;
		std::string Path;  // Complete, with / on every system
		bool IsFolder = false;
		bool IsHidden = false;
		std::uintmax_t Size = 0;
		std::filesystem::file_time_type Time;
	};

	struct FolderContents
	{
		std::string Folder;
		std::string Fault;  // Why it cannot be read
		std::vector<FolderEntry> Entries;
	};

	/** Can run in any thread. A folder of another computer can take seconds. */
	FolderContents ReadFolder(const std::string& folder);

	enum class FolderOrder { Name, Size, Time };

	/** Folders come first. */
	void SortEntries(std::vector<FolderEntry>& entries, FolderOrder order, bool isBackwards);

	/** Such as "12 KB". */
	std::string FormatSize(std::uintmax_t size);

	struct FolderPlace
	{
		std::string Name;
		std::string Path;
	};

	/** Home, the folders of the user, and the drives. */
	std::vector<FolderPlace> ListPlaces();

	/** Such as XDG_DOWNLOAD_DIR="$HOME/Downloads". On Linux, the folders have names in the language of the user. */
	std::vector<std::string> ReadUserFolders(const std::string& text, const std::string& home);
}
```

**Create `Editor/src/Core/FolderList.cpp`:**

```cpp
// Editor/src/Core/FolderList.cpp

#include "FolderList.h"

#include <VizEngine/Core/Paths.h>

#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <cctype>
#include <cstdlib>

#ifdef _WIN32
	#include <windows.h>
	#include <shlobj.h>
#else
	#include <fstream>
	#include <iterator>
#endif

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	FolderContents ReadFolder(const std::string& folder)
	{
		FolderContents contents{ folder, "", {} };
		std::error_code error;
		for (fs::directory_iterator i(Paths::Resolve(folder), error), end; !error && i != end; i.increment(error))
		{
			std::error_code unknown;
			FolderEntry entry;
			entry.Name = Paths::ToUtf8(i->path().filename());
			entry.Path = Paths::Clean(Paths::ToUtf8(i->path()));
			entry.IsFolder = i->is_directory(unknown);
			if (!entry.IsFolder && !i->is_regular_file(unknown)) continue;
			if (!entry.IsFolder) entry.Size = i->file_size(unknown);
			entry.Time = i->last_write_time(unknown);
			entry.IsHidden = entry.Name.starts_with('.');
#ifdef _WIN32
			const DWORD attributes = GetFileAttributesW(i->path().c_str());
			entry.IsHidden |= attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_HIDDEN);
#endif
			contents.Entries.push_back(std::move(entry));
		}
		if (error) contents.Fault = error.message();
		return contents;
	}

	void SortEntries(std::vector<FolderEntry>& entries, FolderOrder order, bool isBackwards)
	{
		const auto isNameBefore = [](const FolderEntry& a, const FolderEntry& b)
		{
			return std::lexicographical_compare(a.Name.begin(), a.Name.end(), b.Name.begin(), b.Name.end(),
				[](unsigned char x, unsigned char y) { return std::tolower(x) < std::tolower(y); });
		};
		std::sort(entries.begin(), entries.end(), isNameBefore);
		std::stable_sort(entries.begin(), entries.end(), [&](const FolderEntry& a, const FolderEntry& b)
		{
			if (a.IsFolder != b.IsFolder) return a.IsFolder;
			const FolderEntry& first = isBackwards ? b : a;
			const FolderEntry& second = isBackwards ? a : b;
			return order == FolderOrder::Size ? first.Size < second.Size : order == FolderOrder::Time ? first.Time < second.Time : isNameBefore(first, second);
		});
	}

	std::string FormatSize(std::uintmax_t size)
	{
		const double kilobytes = static_cast<double>(size) / 1024.0;
		return kilobytes < 1024.0 ? fmt::format("{:.0f} KB", std::max(kilobytes, 1.0)) : fmt::format("{:.1f} MB", kilobytes / 1024.0);
	}

	std::vector<std::string> ReadUserFolders(const std::string& text, const std::string& home)
	{
		std::vector<std::string> folders;
		for (const char* name : { "DESKTOP", "DOWNLOAD", "DOCUMENTS", "PICTURES" })
		{
			const std::string begin = "\nXDG_" + std::string(name) + "_DIR=\"";
			const size_t place = ("\n" + text).find(begin);
			if (place == std::string::npos) continue;
			const size_t first = place + begin.size() - 1;  // Without the line break that we have added
			std::string folder = text.substr(first, text.find('"', first) - first);
			if (folder.starts_with("$HOME")) folder = home + folder.substr(5);
			while (folder.size() > 1 && folder.ends_with('/')) folder.pop_back();
			if (folder != home) folders.push_back(folder);  // The name of a folder that does not exist is the home folder
		}
		return folders;
	}

	std::vector<FolderPlace> ListPlaces()
	{
		std::vector<FolderPlace> places;
		const auto add = [&](const std::string& path, const std::string& name = "")
		{
			std::error_code error;
			const std::string clean = Paths::Clean(path);
			if (!clean.empty() && fs::is_directory(Paths::Resolve(clean), error))
				places.push_back({ !name.empty() ? name : clean.substr(clean.rfind('/') + 1), clean });
		};
#ifdef _WIN32
		for (const KNOWNFOLDERID& id : { FOLDERID_Profile, FOLDERID_Desktop, FOLDERID_Downloads, FOLDERID_Documents, FOLDERID_Pictures })
		{
			PWSTR path = nullptr;
			if (SUCCEEDED(SHGetKnownFolderPath(id, 0, nullptr, &path))) add(Paths::ToUtf8(path), id == FOLDERID_Profile ? "Home" : "");
			CoTaskMemFree(path);
		}
		const DWORD drives = GetLogicalDrives();
		for (int i = 0; i < 26; i++)
			if (const std::string drive = { static_cast<char>('A' + i), ':', '/' }; drives & (1u << i)) add(drive, drive);
#else
		const char* variable = std::getenv("HOME");
		const std::string home = variable ? variable : "";
		if (!home.empty())
		{
			add(home, "Home");
			const char* config = std::getenv("XDG_CONFIG_HOME");
			std::ifstream stream((config && *config ? std::string(config) : home + "/.config") + "/user-dirs.dirs");
			for (const std::string& folder : ReadUserFolders(std::string(std::istreambuf_iterator<char>(stream), {}), home)) add(folder);
		}
		add("/", "Computer");
		// Other drives, such as a USB stick
		const char* user = std::getenv("USER");
		for (const std::string& media : { std::string("/run/media/") + (user ? user : ""), std::string("/media/") + (user ? user : "") })
			for (const FolderEntry& entry : ReadFolder(media).Entries)
				if (entry.IsFolder && user) add(entry.Path);
#endif
		return places;
	}
}
```

- **`ReadFolder()`** does not stop because of a single file. `is_directory(unknown)` writes an error into `unknown`, and we ignore it. Only if the folder itself cannot be read, there is a `Fault`.
- **Sorting twice.** `std::stable_sort()` keeps the order of equal entries. We sort by name first, and then by what you want. So two files with the same size are still in the order of their names.
- **`isBackwards` swaps the two entries**, and does not turn the result around with a `!`. Two equal files would then both come before the other one, and `std::stable_sort()` is not allowed to get such an answer. The folders come first in both directions.
- **`ReadUserFolders()`** looks for each name at the beginning of a line, so a line with a `#` does not count. A folder that is the home folder itself means that the user does not have such a folder.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/FileChanges.h
     src/Core/FileImport.cpp
     src/Core/FileImport.h
+    src/Core/FolderList.cpp
+    src/Core/FolderList.h
     src/Core/GameScreen.cpp
     src/Core/GameScreen.h
     src/Core/Gizmo.cpp
```

**Update `Tests/src/FileImportTests.cpp`:**

```diff
 #include <doctest.h>

 #include <Core/FileImport.h>
+#include <Core/FolderList.h>

 #include <VizEngine/Core/Paths.h>

...
 	CHECK(GetProjectPath(Paths::ToUtf8(Folder / "assets/models/a.glb")) == "assets/models/a.glb");
 	CHECK(GetProjectPath(Downloads + "/metal.JPG").empty());
 }
+
+// ----- Chapter 72f -----
+
+TEST_CASE_FIXTURE(FileImportFixture, "A folder is read and sorted")
+{
+	Write("downloads/Apple.png", "12345");
+	Write("downloads/.secret", "");
+	FolderContents contents = ReadFolder(Downloads);
+	REQUIRE(contents.Fault.empty());
+	const auto names = [&]
+	{
+		List result;
+		for (const FolderEntry& entry : contents.Entries) result.push_back(entry.Name);
+		return result;
+	};
+	Write("downloads/zebra.png", "1");
+	contents = ReadFolder(Downloads);
+	SortEntries(contents.Entries, FolderOrder::Name, false);
+	CHECK(names() == List{ "chair", ".secret", "Apple.png", "metal.JPG", "zebra.png" });
+	CHECK(contents.Entries[0].IsFolder);
+	CHECK(contents.Entries[0].Path == Downloads + "/chair");
+	CHECK(contents.Entries[1].IsHidden);
+	CHECK(contents.Entries[2].Size == 5);
+	SortEntries(contents.Entries, FolderOrder::Name, true);
+	CHECK(names() == List{ "chair", "zebra.png", "metal.JPG", "Apple.png", ".secret" });
+	SortEntries(contents.Entries, FolderOrder::Size, false);
+	CHECK(names() == List{ "chair", ".secret", "zebra.png", "Apple.png", "metal.JPG" });
+	CHECK_FALSE(ReadFolder(Downloads + "/nowhere").Fault.empty());
+}
+
+TEST_CASE("The folders of the user have names in their own language")
+{
+	const std::string text = "# A comment\nXDG_DESKTOP_DIR=\"$HOME/Schreibtisch\"\nXDG_DOWNLOAD_DIR=\"/data/Downloads/\"\n#XDG_PICTURES_DIR=\"$HOME/No\"\nXDG_DOCUMENTS_DIR=\"$HOME/\"\n";
+	CHECK(ReadUserFolders(text, "/home/me") == List{ "/home/me/Schreibtisch", "/data/Downloads" });
+	CHECK(ReadUserFolders("", "/home/me").empty());
+	CHECK(ReadUserFolders("XDG_DOWNLOAD_DIR=\"$HOME/D\"", "/home/me") == List{ "/home/me/D" });
+	CHECK(FormatSize(10) == "1 KB");
+	CHECK(FormatSize(3 * 1024 * 1024) == "3.0 MB");
+}
```

`ReadUserFolders()` gets the text, and not the file. So the test also runs on Windows, and does not depend on your computer.

---

## Step 2: The Dialog

One new icon for the way up:

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* Target = "\xEF\x81\x9B";      // f05b crosshairs
 	inline constexpr const char* Tiles = "\xEF\x80\x8A";       // f00a table-cells
 	inline constexpr const char* Turn = "\xEF\x8B\xB1";        // f2f1 rotate
+	inline constexpr const char* Up = "\xEF\x81\xA2";          // f062 arrow-up
 }
```

**Create `Editor/src/Panels/FileDialog.h`:**

```cpp
// Editor/src/Panels/FileDialog.h
// Chapter 72f: File Dialog — chooses files and folders of the computer.

#pragma once

#include "Core/FolderList.h"
#include "Core/Theme.h"

#include <VizEngine/Core/FieldFile.h>

#include <filesystem>
#include <functional>
#include <future>
#include <set>
#include <string>
#include <vector>

struct ImGuiMultiSelectIO;

namespace Editor
{
	/** Knows nothing about what happens with the files. */
	class FileDialog
	{
	public:
		struct Kind
		{
			std::string Name;
			std::function<bool(const std::string& name)> IsPossible;  // Empty: every file
		};

		/** @param file For the last folder, in the folder of the user */
		explicit FileDialog(std::filesystem::path file) : m_File(std::move(file)) {}

		/** @param kinds The first one is chosen */
		void Open(const std::string& title, const std::string& button, std::vector<Kind> kinds);

		/** In each frame. @return True once, when the user has chosen something. See GetPaths() */
		bool Draw(const Theme& theme);
		const std::vector<std::string>& GetPaths() const { return m_Paths; }
		bool IsReading() const { return m_IsOpen && (m_IsListOld || m_Reading.valid()); }

	private:
		// What stays for the next time
		struct Kept
		{
			std::string Folder;
			std::vector<std::string> Last;  // Folders that something was chosen in
			bool ShowHidden = false;
		};
		static void Describe(VizEngine::FieldFile& file, Kept& kept);

		void Go(const std::string& folder);
		void Read();
		void Filter();
		void DrawWay();
		void DrawPlaces();
		void DrawEntries(const Theme& theme);
		void ApplyRequests(const ImGuiMultiSelectIO& io);
		void Finish(std::vector<std::string> paths);

		std::filesystem::path m_File;
		Kept m_Kept;
		std::string m_Title;
		std::string m_Button;
		std::vector<Kind> m_Kinds;
		size_t m_Kind = 0;
		bool m_IsOpen = false;
		bool m_IsNew = false;

		std::vector<FolderPlace> m_Places;
		std::string m_Typed;           // The path on top
		std::string m_Search;
		std::string m_Above;           // The folder that we came from, when we go up
		FolderContents m_Contents;
		std::vector<FolderEntry> m_Visible;
		std::set<std::string> m_Selected;
		FolderOrder m_Order = FolderOrder::Name;
		bool m_IsBackwards = false;
		bool m_IsListOld = false;
		std::vector<std::string> m_Paths;
		std::function<void()> m_Next;  // After the list, because it can change it

		std::future<FolderContents> m_Reading;
	};
}
```

A `Kind` has a name and a function that says which files belong to it. The dialog does not know what a model is. It could ask for a project file as well, without a change here.

**Create `Editor/src/Panels/FileDialog.cpp`:**

```cpp
// Editor/src/Panels/FileDialog.cpp

#include "FileDialog.h"
#include "AssetDrag.h"
#include "Core/AssetList.h"
#include "Icons.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Engine.h>
#include <VizEngine/GUI/UIManager.h>

#include <imgui.h>

#include <algorithm>
#include <chrono>
#include <ctime>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static std::string GetAbove(const std::string& folder)
	{
		return Paths::ToUtf8(fs::path(Paths::Resolve(folder)).parent_path().generic_u8string());
	}

	static std::string FormatTime(fs::file_time_type time)
	{
		// The clock of files has another beginning
		const auto now = std::chrono::system_clock::now() + std::chrono::duration_cast<std::chrono::system_clock::duration>(time - fs::file_time_type::clock::now());
		const std::time_t seconds = std::chrono::system_clock::to_time_t(now);
		char text[32] = "";
		std::strftime(text, sizeof(text), "%Y-%m-%d %H:%M", std::localtime(&seconds));
		return text;
	}

	void FileDialog::Describe(VizEngine::FieldFile& file, Kept& kept)
	{
		file.AddGroup("File Dialog", kept)
			.Field("Folder", &Kept::Folder)
			.Field("Last Folders", &Kept::Last)
			.Field("Show Hidden Files", &Kept::ShowHidden);
	}

	void FileDialog::Open(const std::string& title, const std::string& button, std::vector<Kind> kinds)
	{
		m_Title = title;
		m_Button = button;
		m_Kinds = std::move(kinds);
		m_Kind = 0;
		m_IsOpen = m_IsNew = true;
		m_Search.clear();
		m_Places = ListPlaces();

		m_Kept = {};
		VizEngine::FieldFile file(m_File);
		Describe(file, m_Kept);
		file.Read();
		std::error_code error;
		std::erase_if(m_Kept.Last, [&](const std::string& folder) { return !fs::is_directory(Paths::Resolve(folder), error); });
		const bool isThere = !m_Kept.Folder.empty() && fs::is_directory(Paths::Resolve(m_Kept.Folder), error);
		Go(isThere || m_Places.empty() ? m_Kept.Folder : m_Places.front().Path);
	}

	void FileDialog::Go(const std::string& folder)
	{
		m_Kept.Folder = m_Typed = folder;
		m_Search.clear();
		m_Selected.clear();
		m_Contents = {};
		m_Visible.clear();
		m_IsListOld = true;  // Read() begins as soon as the last folder is there
	}

	// In a thread. The drive of another computer may not answer at all
	void FileDialog::Read()
	{
		if (m_Reading.valid())
		{
			if (m_Reading.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return;
			FolderContents contents = m_Reading.get();
			if (contents.Folder == m_Kept.Folder)
			{
				m_Contents = std::move(contents);
				if (!m_Above.empty()) m_Selected = { std::exchange(m_Above, "") };
				Filter();
			}
		}
		if (std::exchange(m_IsListOld, false))
			m_Reading = std::async(std::launch::async, [folder = m_Kept.Folder] { return ReadFolder(folder); });
	}

	void FileDialog::Filter()
	{
		SortEntries(m_Contents.Entries, m_Order, m_IsBackwards);
		m_Visible.clear();
		const ImGuiTextFilter search(m_Search.c_str());
		for (const FolderEntry& entry : m_Contents.Entries)
		{
			const auto& isPossible = m_Kinds[m_Kind].IsPossible;
			if ((!m_Kept.ShowHidden && entry.IsHidden) || !search.PassFilter(entry.Name.c_str())) continue;
			if (entry.IsFolder || !isPossible || isPossible(entry.Name)) m_Visible.push_back(entry);
		}
		std::set<std::string> visible;
		for (const FolderEntry& entry : m_Visible)
			if (m_Selected.contains(entry.Path)) visible.insert(entry.Path);
		m_Selected = std::move(visible);
	}

```

**`Read()` runs a thread.** A folder on a computer in the network can take some seconds, and if that computer is switched off, even longer. While the thread reads, you may already have clicked on another folder. Then the answer is for the wrong folder. This is why `FolderContents` contains the name of its folder: we compare it, and throw an old answer away.

If you go up, the folder that you came from is selected. So you see where you are.

**Continue `Editor/src/Panels/FileDialog.cpp`:**

```cpp
	bool FileDialog::Draw(const Theme& theme)
	{
		if (!m_IsOpen) return false;
		if (std::exchange(m_IsNew, false)) ImGui::OpenPopup(m_Title.c_str());
		const ImVec2 screen = ImGui::GetMainViewport()->WorkSize;
		const float letter = ImGui::GetFontSize();
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		ImGui::SetNextWindowSize(ImVec2(std::min(56.0f * letter, 0.9f * screen.x), std::min(36.0f * letter, 0.9f * screen.y)), ImGuiCond_Appearing);
		if (!ImGui::BeginPopupModal(m_Title.c_str(), nullptr, ImGuiWindowFlags_NoSavedSettings))
		{
			m_IsOpen = false;
			return false;
		}
		Read();
		DrawWay();

		const float bottom = 2.0f * ImGui::GetFrameHeightWithSpacing();
		if (ImGui::BeginChild("Places", ImVec2(12.0f * letter, -bottom), ImGuiChildFlags_Borders | ImGuiChildFlags_ResizeX)) DrawPlaces();
		ImGui::EndChild();
		ImGui::SameLine();
		if (ImGui::BeginChild("Files", ImVec2(0.0f, -bottom), ImGuiChildFlags_Borders)) DrawEntries(theme);
		ImGui::EndChild();

		ImGui::SetNextItemWidth(20.0f * letter);
		if (ImGui::BeginCombo("##Kind", m_Kinds[m_Kind].Name.c_str()))
		{
			for (size_t i = 0; i < m_Kinds.size(); i++)
				if (ImGui::Selectable(m_Kinds[i].Name.c_str(), i == m_Kind)) m_Kind = i, Filter();
			ImGui::EndCombo();
		}
		ImGui::SameLine();
		if (ImGui::Checkbox("Hidden Files", &m_Kept.ShowHidden)) Filter();
		if (m_Selected.size() > 1)
		{
			ImGui::SameLine();
			ImGui::TextDisabled("%zu selected", m_Selected.size());
		}

		m_Paths.clear();
		ImGui::BeginDisabled(m_Selected.empty());
		if (ImGui::Button(m_Button.c_str())) m_Next = [this] { Finish({ m_Selected.begin(), m_Selected.end() }); };
		ImGui::EndDisabled();
		ImGui::SameLine();
		const bool isCancelled = ImGui::Button("Cancel") || (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && !ImGui::IsAnyItemActive() && ImGui::IsWindowFocused(ImGuiFocusedFlags_ChildWindows));

		if (const auto next = std::exchange(m_Next, {})) next();
		if (isCancelled || !m_Paths.empty())
		{
			VizEngine::FieldFile file(m_File);
			Describe(file, m_Kept);
			file.Save();
			m_IsOpen = false;
			ImGui::CloseCurrentPopup();
		}
		ImGui::EndPopup();
		return !m_Paths.empty();
	}

	void FileDialog::Finish(std::vector<std::string> paths)
	{
		std::erase(m_Kept.Last, m_Kept.Folder);
		m_Kept.Last.insert(m_Kept.Last.begin(), m_Kept.Folder);
		if (m_Kept.Last.size() > 6) m_Kept.Last.resize(6);
		m_Paths = std::move(paths);
	}

```

`m_Next` is the same pattern as in the asset browser. A double click on a folder happens in the middle of the loop over the entries. If `Go()` ran at once, it would delete the list that we are drawing.

**Continue `Editor/src/Panels/FileDialog.cpp`:**

```cpp
	// ----- The row on top -----

	void FileDialog::DrawWay()
	{
		const std::string above = GetAbove(m_Kept.Folder);
		ImGui::BeginDisabled(above == m_Kept.Folder);
		if (ImGui::Button(Icons::Up)) m_Next = [this, above] { const std::string old = m_Kept.Folder; Go(above); m_Above = old; };
		ImGui::EndDisabled();
		ImGui::SetItemTooltip("The folder above");
		ImGui::SameLine();

		auto& ui = VizEngine::Engine::Get().GetUIManager();
		ImGui::SetNextItemWidth(-14.0f * ImGui::GetFontSize());
		ui.InputText("##Path", m_Typed);
		if (ImGui::IsItemDeactivated() && (ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false)))
		{
			std::error_code error;
			const std::string path = Paths::Clean(m_Typed);
			const fs::path file = path.empty() || path.starts_with("assets") || path.starts_with("resources") ? fs::path() : Paths::Resolve(path);
			if (fs::is_directory(file, error)) m_Next = [this, path] { Go(path); };
			else if (fs::is_regular_file(file, error)) m_Next = [this, path] { Finish({ path }); };
			else m_Typed = m_Kept.Folder;
		}
		ImGui::SameLine();
		ImGui::SetNextItemWidth(-1.0f);
		char search[128] = "";
		m_Search.copy(search, sizeof(search) - 1);
		if (ImGui::InputTextWithHint("##Search", "Search in this folder", search, sizeof(search), ImGuiInputTextFlags_EscapeClearsAll))
		{
			m_Search = search;
			Filter();
		}
	}

	void FileDialog::DrawPlaces()
	{
		const auto draw = [&](const std::string& name, const std::string& path)
		{
			ImGui::PushID(path.c_str());
			if (ImGui::Selectable((std::string(Icons::Folder) + "  " + name).c_str(), path == m_Kept.Folder)) m_Next = [this, path] { Go(path); };
			ImGui::SetItemTooltip("%s", path.c_str());
			ImGui::PopID();
		};
		for (const FolderPlace& place : m_Places) draw(place.Name, place.Path);
		if (m_Kept.Last.empty()) return;
		ImGui::SeparatorText("Last Folders");
		ImGui::PushID("Last");  // They can be the same ones
		for (const std::string& folder : m_Kept.Last) draw(folder.substr(folder.rfind('/') + 1), folder);
		ImGui::PopID();
	}

```

You can also type a path, or paste one. A folder opens, and a file is taken at once. `Paths::Resolve()` turns `assets/...` into a path of the project, but this dialog shows the whole computer. So these two beginnings are not accepted.

**Continue `Editor/src/Panels/FileDialog.cpp`:**

```cpp
	void FileDialog::DrawEntries(const Theme& theme)
	{
		if (!m_Contents.Fault.empty())
		{
			ImGui::TextColored(ImVec4(theme.Warning.r, theme.Warning.g, theme.Warning.b, 1.0f), "This folder cannot be read: %s", m_Contents.Fault.c_str());
			return;
		}
		if (m_Visible.empty())
		{
			ImGui::TextDisabled(m_Contents.Folder != m_Kept.Folder ? "Reading..." : m_Contents.Entries.empty() ? "This folder is empty" : "No file of this kind");
			return;
		}
		const float letter = ImGui::GetFontSize();
		if (!ImGui::BeginTable("Entries", 3, ImGuiTableFlags_ScrollY | ImGuiTableFlags_RowBg | ImGuiTableFlags_Sortable | ImGuiTableFlags_Resizable)) return;
		ImGui::TableSetupScrollFreeze(0, 1);
		ImGui::TableSetupColumn("Name", ImGuiTableColumnFlags_WidthStretch | ImGuiTableColumnFlags_DefaultSort);
		ImGui::TableSetupColumn("Size", ImGuiTableColumnFlags_WidthFixed, 5.0f * letter);
		ImGui::TableSetupColumn("Changed", ImGuiTableColumnFlags_WidthFixed, 9.0f * letter);
		ImGui::TableHeadersRow();
		if (ImGuiTableSortSpecs* sort = ImGui::TableGetSortSpecs(); sort && sort->SpecsDirty && sort->SpecsCount > 0)
		{
			m_Order = static_cast<FolderOrder>(sort->Specs[0].ColumnIndex);
			m_IsBackwards = sort->Specs[0].SortDirection == ImGuiSortDirection_Descending;
			sort->SpecsDirty = false;
			Filter();
		}

		ApplyRequests(*ImGui::BeginMultiSelect(ImGuiMultiSelectFlags_ClearOnClickVoid | ImGuiMultiSelectFlags_BoxSelect1d, static_cast<int>(m_Selected.size()), static_cast<int>(m_Visible.size())));
		ImGuiListClipper clipper;
		clipper.Begin(static_cast<int>(m_Visible.size()));
		while (clipper.Step())
		{
			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
			{
				const FolderEntry& entry = m_Visible[i];
				ImGui::PushID(entry.Path.c_str());
				ImGui::TableNextRow();
				ImGui::TableNextColumn();
				ImGui::SetNextItemSelectionUserData(i);
				ImGui::Selectable("##Entry", m_Selected.contains(entry.Path), ImGuiSelectableFlags_SpanAllColumns | ImGuiSelectableFlags_AllowDoubleClick);
				const bool isDouble = ImGui::IsItemHovered() && ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left);
				if (isDouble || (ImGui::IsItemFocused() && ImGui::IsKeyPressed(ImGuiKey_Enter, false)))
				{
					// A folder opens. All selected files are taken
					if (entry.IsFolder) m_Next = [this, path = entry.Path] { Go(path); };
					else m_Next = [this, path = entry.Path] { m_Selected.insert(path); Finish({ m_Selected.begin(), m_Selected.end() }); };
				}
				ImGui::SameLine(0.0f, 0.0f);
				ImGui::TextDisabled("%s", entry.IsFolder ? Icons::Folder : GetIcon(GetAssetKind(entry.Name)));
				ImGui::SameLine(1.8f * letter);
				ImGui::TextUnformatted(entry.Name.c_str());
				ImGui::TableNextColumn();
				if (!entry.IsFolder) ImGui::TextDisabled("%s", FormatSize(entry.Size).c_str());
				ImGui::TableNextColumn();
				ImGui::TextDisabled("%s", FormatTime(entry.Time).c_str());
				ImGui::PopID();
			}
		}
		ApplyRequests(*ImGui::EndMultiSelect());
		ImGui::EndTable();
	}

	void FileDialog::ApplyRequests(const ImGuiMultiSelectIO& io)
	{
		for (const ImGuiSelectionRequest& request : io.Requests)
		{
			const bool isAll = request.Type == ImGuiSelectionRequestType_SetAll;
			const size_t first = isAll ? 0 : static_cast<size_t>(request.RangeFirstItem);
			const size_t last = isAll ? m_Visible.size() : std::min(static_cast<size_t>(request.RangeLastItem) + 1, m_Visible.size());
			if (isAll) m_Selected.clear();
			for (size_t i = first; i < last; i++)
			{
				if (request.Selected) m_Selected.insert(m_Visible[i].Path);
				else m_Selected.erase(m_Visible[i].Path);
			}
		}
	}
}
```

The list works like the one of **Chapter 72**: `ImGuiListClipper` draws only the lines that you see, and the multi-select tells us what changes. You can select folders too. The import takes everything inside.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Panels/AssetPanel.h
     src/Panels/FieldWidgets.cpp
     src/Panels/FieldWidgets.h
+    src/Panels/FileDialog.cpp
+    src/Panels/FileDialog.h
     src/Panels/FilePlace.cpp
     src/Panels/FilePlace.h
     src/Panels/GamePanel.cpp
```

It compiles, but nobody opens it yet.

---

## Step 3: Into the Menu

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 		/** For files of another program: the one below the mouse, or the open one (Chapter 72e). */
 		const std::string& GetDropFolder() const { return m_Pointed.empty() ? m_Places.GetFolder() : m_Pointed; }

+		const std::string& GetOpenFolder() const { return m_Places.GetFolder(); }  // The open one (Chapter 72f)
+
 		void DescribeOptions(VizEngine::FieldFile& file);

 	private:
```

**Update `Editor/src/ImportWindow.h`:**

```diff

 #pragma once

+#include "Commands.h"
 #include "Core/FileImport.h"
 #include "Core/Theme.h"
 #include "Panels/AssetPanel.h"
+#include "Panels/FileDialog.h"
 #include "Panels/Picker.h"
 #include "Panels/ViewportPanel.h"
 #include "SceneFiles.h"
...
 		/** From another program. The import begins with the next frames. */
 		void OnDrop(const std::vector<std::string>& paths);

+		// Chapter 72f
+		void AddCommands(std::vector<Command>& commands);
+		void OpenDialog(const std::string& folder);
+
 		/** Call it in each frame, after the panels. */
 		void Draw(bool canChange, const Theme& theme);

 		/** Then the editor must not slow down. */
-		bool IsBusy() const { return m_Phase != Phase::None; }
+		bool IsBusy() const { return m_Phase != Phase::None || m_Dialog.IsReading(); }

 		void DescribeOptions(VizEngine::FieldFile& file);

 	private:
 		enum class Phase { None, Dropped, Searching, Asking, Copying, Placing };

+		void Begin(const std::vector<std::string>& paths);
 		void FindPlace();
+		void SearchOthers();
 		void Search();
 		void TakePlan();
 		void Copy();
...
 		bool m_WantsWindow = false;
 		Picker m_Picker;

+		// Chapter 72f
+		FileDialog m_Dialog{ VizEngine::Paths::GetUserFile(".files.json") };
+		std::string m_Folder = "assets";
+
 		ImportCopy m_Copy;
 		std::atomic<bool> m_IsStopped = false;
 		std::future<ImportPlan> m_Search;  // Its destructor waits for the thread, so it comes last
```

**Update `Editor/src/ImportWindow.cpp`:**

```diff

 	static std::string GetName(const std::string& path) { return path.substr(path.rfind('/') + 1); }

-	static std::string FormatSize(std::uintmax_t size)
-	{
-		const double kilobytes = static_cast<double>(size) / 1024.0;
-		return kilobytes < 1024.0 ? fmt::format("{:.0f} KB", std::max(kilobytes, 1.0)) : fmt::format("{:.1f} MB", kilobytes / 1024.0);
-	}
-
 	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }

 	// ----- From the drop to the list -----
...
 			VP_WARN("Another import is not finished yet. Drop the files again after it");
 			return;
 		}
+		Begin(paths);
+		m_Phase = Phase::Dropped;
+		m_Since = ImGui::GetTime();
+	}
+
+	void ImportWindow::Begin(const std::vector<std::string>& paths)
+	{
 		m_Request = {};
 		m_Request.Paths = paths;
 		m_Choices.clear();
-		m_Phase = Phase::Dropped;
-		m_Since = ImGui::GetTime();
+		m_Place.reset();
+	}
+
+	// ----- Without a drop (Chapter 72f) -----
+
+	void ImportWindow::AddCommands(std::vector<Command>& commands)
+	{
+		commands.push_back({ "File", "Import...", "Ctrl+I", [this] { OpenDialog(m_Assets.GetOpenFolder()); } });
+	}
+
+	void ImportWindow::OpenDialog(const std::string& folder)
+	{
+		m_Folder = folder;
+		const auto isAsset = [](const std::string& name) { return GetAssetKind(name) != AssetKind::Other; };
+		const auto is = [](AssetKind kind) { return [kind](const std::string& name) { return GetAssetKind(name) == kind; }; };
+		m_Dialog.Open("Choose Files", "Import", { { "Everything That the Engine Knows", isAsset }, { "Models", is(AssetKind::Model) },
+			{ "Images", is(AssetKind::Texture) }, { "Skies", is(AssetKind::Sky) }, { "All Files", {} } });
 	}

 	// The folder below the mouse, or the open one
 	void ImportWindow::FindPlace()
 	{
 		m_Request.Folder = m_Assets.GetDropFolder();
-		m_Place.reset();
 		if (Options.Place && m_Viewport.IsHovered()) m_Place = glm::vec2(ImGui::GetMousePos().x, ImGui::GetMousePos().y);
-
+		SearchOthers();
+	}
+
+	void ImportWindow::SearchOthers()
+	{
 		// Files of this project have their place already
 		std::string own;
 		std::erase_if(m_Request.Paths, [&](const std::string& path)
...

 	void ImportWindow::Draw(bool canChange, const Theme& theme)
 	{
+		if (m_Dialog.Draw(theme) && m_Phase == Phase::None)  // Chapter 72f
+		{
+			Begin(m_Dialog.GetPaths());
+			m_Request.Folder = m_Folder;
+			SearchOthers();
+		}
 		if (m_Phase == Phase::Dropped && !canChange)
 		{
 			m_Phase = Phase::None;
```

After a drop, `FindPlace()` asks where the mouse is. Here we know the folder already, so the second half becomes a function of its own, `SearchOthers()`. `Begin()` forgets everything about the last import. `m_Place` is important there: without it, a file from the dialog could be placed where you dropped something ten minutes ago.

`FormatSize()` has moved to `FolderList`, because the dialog needs it too.

**Update `Editor/src/FileCommands.h`:**

```diff
 #include "Panels/ViewportPanel.h"
 #include "SceneFiles.h"

+#include <functional>
 #include <set>
 #include <string>
 #include <vector>
...
 	{
 	public:
 		FileOptions Options;
+
+		// Chapter 72f
+		std::function<void(const std::string& folder)> Import;

 		FileCommands(SceneFiles& scenes, AssetPanel& assets, const Visibility& visibility);

```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 	{
 		ImGui::Separator();
 		if (ImGui::MenuItem("New Folder", nullptr, false, m_CanChange)) NewFolder(folder);
+		if (ImGui::MenuItem("Import...", nullptr, false, m_CanChange)) Import(folder);  // Chapter 72f
 		if (!paths.empty())
 		{
 			if (ImGui::MenuItem("Rename", GetKeys("Rename").c_str(), false, m_CanChange && paths.size() == 1)) m_Assets.StartRenaming(paths.front());
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Hierarchy.AddAssets = [this](const std::vector<std::string>& ids, entt::entity parent, entt::entity before) { m_Entities.Add(ids, parent, before); };
 		m_Viewport.OnDropped = [this](const EditResult& result) { m_Entities.Show(result); };
 		m_SceneFiles.OnSaved = [this](const std::string& path) { m_Assets.Pictures.TakeScene(path, m_Viewport.GetCamera(1.0f)); };  // Chapter 72c
+		// Chapter 72f
+		m_FileCommands.Import = [this](const std::string& folder) { m_Import.OpenDialog(folder); };
 		m_Entities.ShowAsset = m_Inspector.ShowAsset = [this](const std::string& id) { ShowAsset(id); };
 	}

...
 			m_Commands.push_back({ menu, name, keys, [&value] { value = !value; }, [&value] { return value; } });
 		};
 		m_SceneFiles.AddCommands(m_Commands);
+		m_Import.AddCommands(m_Commands);  // Chapter 72f
 		// They belong to the scene as it was before the start (Chapter 71f)
 		for (Command& command : m_Commands)
 			command.IsPossible = [this, isPossible = command.IsPossible] { return !m_Play.IsActive() && (!isPossible || isPossible()); };
```

`AddCommands()` is called before the loop that adds "not while the game plays" to all commands. So "Import..." is grey during a game without a line of its own.

Build it now, and press Ctrl+I.

---

## Step 4: Where Did It Come From?

**Create `Editor/src/Core/ImportSources.h`:**

```cpp
// Editor/src/Core/ImportSources.h
// Chapter 72f: File Dialog — where the files of the project came from.

#pragma once

#include "AssetFiles.h"

#include <filesystem>
#include <map>
#include <string>

namespace Editor
{
	/** Kept for the user, not in the project: the path of one computer means nothing on another one. */
	class ImportSources
	{
	public:
		/** @param file Has the sources of all projects */
		explicit ImportSources(std::filesystem::path file) : m_File(std::move(file)) {}

		void Load();

		/** @param sources Each file of the project, and where it came from */
		void Add(const std::map<std::string, std::string>& sources);

		/** Empty if nobody knows it. */
		std::string Get(const std::string& path) const;
		const std::map<std::string, std::string>& GetAll() const { return m_Sources; }

		void Rename(const NewNames& names);

	private:
		void Save();

		std::filesystem::path m_File;
		std::map<std::string, std::string> m_Sources;
	};
}
```

**Create `Editor/src/Core/ImportSources.cpp`:**

```cpp
// Editor/src/Core/ImportSources.cpp

#include "ImportSources.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <utility>
#include <vector>

namespace Editor
{
	using VizEngine::Paths;

	struct SavedSources
	{
		std::vector<std::string> Files;
		std::vector<std::string> Sources;  // In the same order
	};

	static void Describe(VizEngine::FieldFile& file, SavedSources& saved)
	{
		file.AddGroup(Paths::ToUtf8(Paths::Resolve("assets")), saved)
			.Field("Files", &SavedSources::Files)
			.Field("Sources", &SavedSources::Sources);
	}

	void ImportSources::Load()
	{
		SavedSources saved;
		VizEngine::FieldFile file(m_File);
		Describe(file, saved);
		file.Read();
		m_Sources.clear();
		for (size_t i = 0; i < std::min(saved.Files.size(), saved.Sources.size()); i++) m_Sources[saved.Files[i]] = saved.Sources[i];
	}

	void ImportSources::Save()
	{
		// Files that somebody has deleted
		std::error_code error;
		std::erase_if(m_Sources, [&](const auto& each) { return !std::filesystem::exists(Paths::Resolve(each.first), error); });

		SavedSources saved;
		for (const auto& [path, source] : m_Sources)
		{
			saved.Files.push_back(path);
			saved.Sources.push_back(source);
		}
		VizEngine::FieldFile file(m_File);
		Describe(file, saved);
		file.Save();
	}

	void ImportSources::Add(const std::map<std::string, std::string>& sources)
	{
		for (const auto& [path, source] : sources) m_Sources[path] = source;
		Save();
	}

	std::string ImportSources::Get(const std::string& path) const
	{
		const auto found = m_Sources.find(path);
		return found != m_Sources.end() ? found->second : "";
	}

	void ImportSources::Rename(const NewNames& names)
	{
		for (const auto& [path, source] : std::exchange(m_Sources, {})) m_Sources[GetNewName(path, names)] = source;
		Save();
	}
}
```

One file has the sources of all your projects. Each project is a group with the path of its `assets` folder as the name. `FieldFile` leaves the other groups alone, as it does for the favorites of **Chapter 72**.

`FieldFile` can save a list of texts, but not a `std::map`. So we save two lists in the same order.

**Update `Editor/src/ImportWindow.h`:**

```diff

 #include "Commands.h"
 #include "Core/FileImport.h"
+#include "Core/ImportSources.h"
 #include "Core/Theme.h"
 #include "Panels/AssetPanel.h"
 #include "Panels/FileDialog.h"
...
 	{
 	public:
 		ImportOptions Options;
+		ImportSources Sources{ VizEngine::Paths::GetUserFile(".imports.json") };  // Chapter 72f

 		ImportWindow(SceneFiles& scenes, AssetPanel& assets, ViewportPanel& viewport) : m_Scenes(scenes), m_Assets(assets), m_Viewport(viewport) {}
 		~ImportWindow() { m_IsStopped = true; }
```

**Update `Editor/src/ImportWindow.cpp`:**

```diff
 		if (!m_IsStopped) m_Scenes.TakeContents(m_Targets);
 		m_Assets.Refresh();
 		if (!fault.empty()) m_Scenes.ShowMessage(fault);
+
+		// Chapter 72f
+		std::map<std::string, std::string> sources;
+		std::error_code error;
+		for (size_t i = 0; i < m_Targets.size(); i++)
+		{
+			const ImportFile& file = m_Plan.Files[i];
+			const bool isTaken = file.Choice != ImportChoice::Skip || file.State == ImportState::Same;
+			if (isTaken && fault.empty() && !m_IsStopped && std::filesystem::exists(Paths::Resolve(m_Targets[i]), error)) sources[m_Targets[i]] = file.From;
+		}
+		if (!sources.empty()) Sources.Add(sources);
+
 		if (m_IsStopped || m_Copy.GetDropped().empty()) return;
 		m_Assets.Show(m_Copy.GetDropped().front());
 		if (m_Place) m_Phase = Phase::Placing;
```

A file that was already there also gets its source. We have just compared both, and they are the same.

If you rename or move a file, its source has to follow:

**Update `Editor/src/FileCommands.h`:**

```diff

 		// Chapter 72f
 		std::function<void(const std::string& folder)> Import;
+		std::function<void(const NewNames& names)> OnRenamed;

 		FileCommands(SceneFiles& scenes, AssetPanel& assets, const Visibility& visibility);

```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 			m_Visibility.Rename(path, other);
 		}
 		m_Assets.Rename(done);
+		OnRenamed(done);  // Chapter 72f
 		m_Shown = GetNewName(m_Shown, done);
 	}

```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Viewport.OnDropped = [this](const EditResult& result) { m_Entities.Show(result); };
 		m_SceneFiles.OnSaved = [this](const std::string& path) { m_Assets.Pictures.TakeScene(path, m_Viewport.GetCamera(1.0f)); };  // Chapter 72c
 		// Chapter 72f
+		m_Import.Sources.Load();
 		m_FileCommands.Import = [this](const std::string& folder) { m_Import.OpenDialog(folder); };
+		m_FileCommands.OnRenamed = [this](const NewNames& names) { m_Import.Sources.Rename(names); };
 		m_Entities.ShowAsset = m_Inspector.ShowAsset = [this](const std::string& id) { ShowAsset(id); };
 	}

```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/IconImage.cpp
     src/Core/IconImage.h
     src/Core/IdleTimer.h
+    src/Core/ImportSources.cpp
+    src/Core/ImportSources.h
     src/Core/Layout.cpp
     src/Core/Layout.h
     src/Core/LogHistory.cpp
```

**Update `Tests/src/FileImportTests.cpp`:**

```diff

 #include <Core/FileImport.h>
 #include <Core/FolderList.h>
+#include <Core/ImportSources.h>

 #include <VizEngine/Core/Paths.h>

...

 // ----- Chapter 72f -----

+TEST_CASE_FIXTURE(FileImportFixture, "The sources stay for the next start, and follow new names")
+{
+	Write("assets/a.png", "");
+	Write("assets/b.png", "");
+	{
+		ImportSources sources(Folder / "imports.json");
+		sources.Load();
+		sources.Add({ { "assets/a.png", "/x/a.png" }, { "assets/b.png", "/x/b.png" }, { "assets/gone.png", "/x/gone.png" } });
+		fs::rename(Folder / "assets/a.png", Folder / "assets/c.png");
+		sources.Rename({ { "assets/a.png", "assets/c.png" } });
+	}
+	ImportSources sources(Folder / "imports.json");
+	sources.Load();
+	CHECK(sources.Get("assets/c.png") == "/x/a.png");
+	CHECK(sources.Get("assets/b.png") == "/x/b.png");
+	CHECK(sources.Get("assets/a.png").empty());
+	CHECK(sources.GetAll().size() == 2);
+}
+
 TEST_CASE_FIXTURE(FileImportFixture, "A folder is read and sorted")
 {
 	Write("downloads/Apple.png", "12345");
```

---

## Step 5: Import Again

You have imported a chair, and renamed its texture `wood.png` to `oak.png` after that. Now you import the chair again. The new model in your downloads still asks for `wood.png`. If we put everything into the same folder as last time, you would have both textures, and the model would use the wrong one.

But we know that the file from `/home/me/Downloads/wood.png` is now `assets/images/oak.png`. We only have to tell the list:

**Update `Editor/src/Core/FileImport.h`:**

```diff
 #include <cstdint>
 #include <filesystem>
 #include <future>
+#include <map>
 #include <set>
 #include <string>
 #include <vector>
...
 		std::string Folder = "assets";
 		bool OwnFolder = true;             // For a model of several files
 		std::set<std::string> Unsaved;     // Paths in the project
+		std::map<std::string, std::string> Places;  // Where files already went, by where they came from (Chapter 72f)
 	};

 	struct ImportPlan
```

**Update `Editor/src/Core/FileImport.cpp`:**

```diff
 				const auto [known, isNew] = m_Known.try_emplace(from, Files.size());
 				if (!isNew) return known->second;

-				ImportFile file{ from, GetGoodPath(to), root };
-				file.IsRenamed = file.To != to;
+				const auto place = m_Request.Places.find(from);  // Chapter 72f
+				ImportFile file{ from, place != m_Request.Places.end() ? place->second : GetGoodPath(to), root };
+				file.IsRenamed = place == m_Request.Places.end() && file.To != to;
 				std::error_code error;
 				const fs::path source = Paths::Resolve(from);
 				if (!fs::is_regular_file(source, error)) file.State = ImportState::Missing;
```

This is all. The rest follows from **Chapter 72e**. The line in the list is "from `wood.png`, to `oak.png`", and `NewTexts` writes the new name into the model.

**Update `Tests/src/FileImportTests.cpp`:**

```diff
 		std::ifstream stream(Folder / path, std::ios::binary);
 		return std::string(std::istreambuf_iterator<char>(stream), {});
 	}
-	ImportPlan Plan(const List& paths, const std::string& folder = "assets/models", bool ownFolder = true) const { return PlanImport({ paths, folder, ownFolder, {} }, IsStopped); }
+	ImportPlan Plan(const List& paths, const std::string& folder = "assets/models", bool ownFolder = true) const { return PlanImport({ paths, folder, ownFolder, {}, {} }, IsStopped); }

 	static ImportFile& Find(ImportPlan& plan, const std::string& to)
 	{
...
 }

 // ----- Chapter 72f -----
+
+TEST_CASE_FIXTURE(FileImportFixture, "An import knows where its files went, also after they got other names")
+{
+	REQUIRE(Copy(Plan({ Downloads + "/chair/chair.gltf" })).empty());
+	fs::create_directories(Folder / "assets/images");
+	fs::rename(Folder / "assets/models/chair/textures/my wood.png", Folder / "assets/images/oak.png");
+	Write("assets/models/chair/chair.gltf", "old");
+	Write("downloads/chair/textures/my wood.png", "new wood");
+
+	ImportRequest request{ { Downloads + "/chair/chair.gltf" }, "assets", true, {}, {} };
+	request.Places = { { Downloads + "/chair/chair.gltf", "assets/models/chair/chair.gltf" }, { Downloads + "/chair/textures/my wood.png", "assets/images/oak.png" } };
+	ImportPlan plan = PlanImport(request, IsStopped);
+	CHECK(Find(plan, "assets/images/oak.png").State == ImportState::Other);
+	CHECK(Find(plan, "assets/models/chair/chair.bin").State == ImportState::Same);
+#ifndef _WIN32  // There, the old ones would really go into the trash
+	REQUIRE(Copy(plan).empty());
+	CHECK(Read("assets/images/oak.png") == "new wood");
+	CHECK(Read("assets/models/chair/chair.gltf").find("../../images/oak.png") != std::string::npos);
+	CHECK(PlanImport(request, IsStopped).Count(ImportState::Other) == 0);
+#endif
+}

 TEST_CASE_FIXTURE(FileImportFixture, "The sources stay for the next start, and follow new names")
 {
```

**Update `Editor/src/ImportWindow.h`:**

```diff
 		// Chapter 72f
 		void AddCommands(std::vector<Command>& commands);
 		void OpenDialog(const std::string& folder);
+		/** Files of the project get the contents that their sources have now. */
+		void ImportAgain(const std::vector<std::string>& paths);

 		/** Call it in each frame, after the panels. */
 		void Draw(bool canChange, const Theme& theme);
...
 		void End();
 		void Place();
 		void DrawQuestion(const Theme& theme);
+		bool DrawTarget();
 		void DrawFiles(const Theme& theme);
 		void DrawProgress();

...
 		// Chapter 72f
 		FileDialog m_Dialog{ VizEngine::Paths::GetUserFile(".files.json") };
 		std::string m_Folder = "assets";
+		bool m_IsAgain = false;

 		ImportCopy m_Copy;
 		std::atomic<bool> m_IsStopped = false;
```

**Update `Editor/src/ImportWindow.cpp`:**

```diff
 		m_Request.Paths = paths;
 		m_Choices.clear();
 		m_Place.reset();
+		m_IsAgain = false;
 	}

 	// ----- Without a drop (Chapter 72f) -----
...
 		const auto is = [](AssetKind kind) { return [kind](const std::string& name) { return GetAssetKind(name) == kind; }; };
 		m_Dialog.Open("Choose Files", "Import", { { "Everything That the Engine Knows", isAsset }, { "Models", is(AssetKind::Model) },
 			{ "Images", is(AssetKind::Texture) }, { "Skies", is(AssetKind::Sky) }, { "All Files", {} } });
+	}
+
+	void ImportWindow::ImportAgain(const std::vector<std::string>& paths)
+	{
+		if (m_Phase != Phase::None) return;
+		Begin({});
+		for (const auto& [path, source] : Sources.GetAll()) m_Request.Places[source] = path;
+		for (const std::string& path : paths)
+		{
+			const std::string source = Sources.Get(path);
+			if (source.empty()) continue;
+			m_Request.Paths.push_back(source);
+			// One source can have several files. Those next to the chosen one belong to it
+			const std::string folder = path.substr(0, path.rfind('/') + 1);
+			for (const auto& [other, from] : Sources.GetAll())
+				if (other.starts_with(folder)) m_Request.Places[from] = other;
+			m_Request.Places[source] = path;
+		}
+		m_IsAgain = true;
+		Search();
 	}

 	// The folder below the mouse, or the open one
...

 		const bool isKnown = m_Plan.Count(ImportState::Same) + m_Plan.Count(ImportState::Missing) == m_Plan.Files.size();
 		const bool hasDropped = std::any_of(m_Plan.Files.begin(), m_Plan.Files.end(), [](const ImportFile& file) { return file.IsDropped && file.State == ImportState::Same; });
+		// Chapter 72f
+		if (m_IsAgain && isKnown && hasDropped)
+		{
+			m_Phase = Phase::None;
+			m_Scenes.ShowMessage("Nothing has changed since the last import.");
+			return;
+		}
 		if (isKnown && hasDropped)
 		{
 			Copy();  // Nothing, but the scene still gets it
 			return;
 		}
-		const bool isEasy = m_Plan.Count(ImportState::Missing) == 0 && m_Plan.Count(ImportState::Other) == 0
-			&& std::all_of(m_Plan.Files.begin(), m_Plan.Files.end(), [&](const ImportFile& file) { return isKind(file) || file.IsNeeded; });
-		if (!Options.Ask && isEasy && !m_WantsWindow)
+		// Whoever imports again wants to replace the file
+		const bool isEasy = m_Plan.Count(ImportState::Missing) == 0 && (m_IsAgain || m_Plan.Count(ImportState::Other) == 0)
+			&& std::all_of(m_Plan.Files.begin(), m_Plan.Files.end(), [&](const ImportFile& file) { return (isKind(file) || file.IsNeeded) && !file.IsUnsaved; });
+		if ((!Options.Ask || m_IsAgain) && isEasy && !m_WantsWindow)
 			Copy();
 		else
 		{
...
 		const bool isSearching = m_Phase == Phase::Searching;  // The folder has changed. The old list stays until the new one is there
 		ImGui::BeginDisabled(isSearching);

-		ImGui::SetNextItemWidth(30.0f * ImGui::GetFontSize());
-		const auto list = [&]
-		{
-			std::vector<PickerItem> items;
-			for (const std::string& folder : ListProject().Folders) items.push_back({ folder });
-			return items;
-		};
 		bool isOther = false;
-		if (m_Picker.Draw("Into the Folder", m_Request.Folder, list, true))
-		{
-			// A new one can be typed
-			const std::string folder = Paths::Clean(m_Picker.GetChosen().Name);
-			const bool isInside = folder == "assets" || folder.starts_with("assets/");
-			m_Request.Folder = isInside ? folder : "assets/" + m_Picker.GetChosen().Name;
-			if (!Paths::Clean(m_Request.Folder).starts_with("assets")) m_Request.Folder = "assets";
-			while (m_Request.Folder.ends_with('/')) m_Request.Folder.pop_back();
-			isOther = true;
-		}
-		const auto isModel = [](const ImportFile& file) { return file.IsDropped && GetAssetKind(file.To) == AssetKind::Model; };
-		if (m_Plan.Files.size() > 1 && std::any_of(m_Plan.Files.begin(), m_Plan.Files.end(), isModel))
-			isOther |= ImGui::Checkbox("A folder of its own for a model with several files", &Options.OwnFolder);
+		if (!m_IsAgain) isOther = DrawTarget();  // Their places are known (Chapter 72f)
 		DrawFiles(theme);

 		// One choice for all
...
 			Copy();
 		else if (isOther)
 			Search();
+	}
+
+	// @return True if the files go somewhere else now
+	bool ImportWindow::DrawTarget()
+	{
+		ImGui::SetNextItemWidth(30.0f * ImGui::GetFontSize());
+		const auto list = [&]
+		{
+			std::vector<PickerItem> items;
+			for (const std::string& folder : ListProject().Folders) items.push_back({ folder });
+			return items;
+		};
+		bool isOther = false;
+		if (m_Picker.Draw("Into the Folder", m_Request.Folder, list, true))
+		{
+			// A new one can be typed
+			const std::string folder = Paths::Clean(m_Picker.GetChosen().Name);
+			const bool isInside = folder == "assets" || folder.starts_with("assets/");
+			m_Request.Folder = isInside ? folder : "assets/" + m_Picker.GetChosen().Name;
+			if (!Paths::Clean(m_Request.Folder).starts_with("assets")) m_Request.Folder = "assets";
+			while (m_Request.Folder.ends_with('/')) m_Request.Folder.pop_back();
+			isOther = true;
+		}
+		const auto isModel = [](const ImportFile& file) { return file.IsDropped && GetAssetKind(file.To) == AssetKind::Model; };
+		if (m_Plan.Files.size() > 1 && std::any_of(m_Plan.Files.begin(), m_Plan.Files.end(), isModel))
+			isOther |= ImGui::Checkbox("A folder of its own for a model with several files", &Options.OwnFolder);
+		return isOther;
 	}

 	void ImportWindow::DrawFiles(const Theme& theme)
```

- **All sources go into `Places`**, not only the one of the chosen file. A new version of a model can use a texture that you have imported with another model.
- **One source can have two files.** You have imported `wood.png` for two chairs, and both have a copy in their folder. The one next to the chosen model is the right one, so these overwrite the others.
- **No question about "the same name".** You want to replace the file, that is why you have clicked. The window only comes if something is missing, or if you would lose unsaved values.

**Update `Editor/src/FileCommands.h`:**

```diff

 		// Chapter 72f
 		std::function<void(const std::string& folder)> Import;
+		std::function<void(const std::vector<std::string>& paths)> ImportAgain;
+		std::function<std::string(const std::string& path)> GetSource;  // Empty: nobody knows it
 		std::function<void(const NewNames& names)> OnRenamed;

 		FileCommands(SceneFiles& scenes, AssetPanel& assets, const Visibility& visibility);
```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 			if (ImGui::MenuItem("Rename", GetKeys("Rename").c_str(), false, m_CanChange && paths.size() == 1)) m_Assets.StartRenaming(paths.front());
 			if (ImGui::MenuItem("Duplicate", GetKeys("Duplicate").c_str(), false, m_CanChange)) Duplicate(paths);
 			if (ImGui::MenuItem("Delete", GetKeys("Delete").c_str(), false, m_CanChange)) Delete(paths);
+			// Chapter 72f
+			const std::string source = GetSource(paths.front());
+			const bool isKnown = std::any_of(paths.begin(), paths.end(), [this](const std::string& path) { return !GetSource(path).empty(); });
+			if (ImGui::MenuItem("Import Again", nullptr, false, m_CanChange && isKnown)) ImportAgain(paths);
+			if (ImGui::IsItemHovered(ImGuiHoveredFlags_ForTooltip | ImGuiHoveredFlags_AllowWhenDisabled))
+				ImGui::SetTooltip("%s", !isKnown ? "This file was not imported on this computer" : paths.size() == 1 ? source.c_str() : "All of them that were imported");
 			ImGui::Separator();
 			if (ImGui::MenuItem("Who Uses This?", nullptr, false, paths.size() == 1)) m_Shown = paths.front();
 		}
```

A grey command should say why it is grey. ImGui shows no tooltip for disabled items by default, so we ask with `ImGuiHoveredFlags_AllowWhenDisabled`.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		// Chapter 72f
 		m_Import.Sources.Load();
 		m_FileCommands.Import = [this](const std::string& folder) { m_Import.OpenDialog(folder); };
+		m_FileCommands.ImportAgain = [this](const std::vector<std::string>& paths) { m_Import.ImportAgain(paths); };
+		m_FileCommands.GetSource = [this](const std::string& path) { return m_Import.Sources.Get(path); };
 		m_FileCommands.OnRenamed = [this](const NewNames& names) { m_Import.Sources.Rename(names); };
 		m_Entities.ShowAsset = m_Inspector.ShowAsset = [this](const std::string& id) { ShowAsset(id); };
 	}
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

1. **Import from the menu.** Press Ctrl+I, and click "Downloads". Hold Ctrl and select two files, as in the picture above. Click "Import", and the window of **Chapter 72e** follows.
2. **Open the dialog again.** It is in the same folder. On the left, "Last Folders" lists the folders that you have imported from.
3. **Try the rest of it.** Click "Size" to sort. Type a part of a name into the search field. Choose "Images" at the bottom. Type a path at the top and press Enter.
4. **Import the chess set again.** Put it into the street. Then change a texture in your download folder with a paint program. Click the model in the browser with the right mouse button:

   ![The menu of a model with Import Again. A tooltip shows the path of its source](../images/72f-again.png)

   The board in the open scene changes:

   | Before | After "Import Again" |
   |---|---|
   | ![A chess board with a dark frame](../images/72f-old.png) | ![The same chess board with a light frame](../images/72f-new.png) |

5. **Click it once more.** A message says that nothing has changed.
6. **Rename a texture** of the model with F2, and change its source. "Import Again" on the model writes into the renamed file, and there is no second texture.
7. **Look at a file that you did not import**, such as a material that you have made yourself. "Import Again" is grey, and the tooltip says why.

---

## What Does It Cost?

Measured in Release on Linux, with files in memory:

| What | Time |
|---|---|
| Read a folder with 10,000 files, in the thread | 29 ms |
| Sort them | 4 ms |

Sorting runs in the main thread, once after each click on a column and each letter in the search field.

---

## Limits of the Method

- **A source that has moved cannot be found.** The window shows it in yellow. Import the file once more from its new place, into the same folder, and the editor knows the new source.
- **Sources belong to your computer.** Your colleague cannot use "Import Again" for your files.
- **You have to ask for it.** The editor does not look at the sources by itself. A file that somebody deletes in their downloads should not surprise you in your project.
- **A drive in the network that does not answer** also delays the end of the editor. The thread cannot be stopped, and the program waits for it.
- **The dialog only opens files.** It cannot make a folder, rename anything or save a file under a new name.
- **No pictures** of images and models in the dialog.
- **Not tried on a real Windows.** The code compiles with clang-cl, and passes the tests in Wine.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The dialog shows the files of the folder before | The answer of the thread came late | Compare the folder of the answer |
| A crash when you double-click a folder | The list was changed while it was drawn | `m_Next` |
| A crash in `std::stable_sort()` | `!(a < b)` as the other direction | Swap `a` and `b` |
| The editor never sleeps again after you close the dialog | `IsReading()` waits for a thread that nobody asks any more | Only while the dialog is open |
| "Import Again" makes a second texture | The texture has another name now | `Places` |
| The sources are gone after a rename | They are kept by path | `OnRenamed` |
| `GetFolder(id)` does not compile in `AssetPanel.cpp` | A method with the same name hides the function | Call the method `GetOpenFolder()` |

---

## Milestone

**Chapter 72f Complete — File Dialog**

At this point, your editor has:

**A file dialog of its own**, with places, last folders, a search, kinds, and several files at once.

**"Import..."** in the menu and with Ctrl+I.

**"Import Again"**, which takes the newest version of a file from where it came from, and changes the open scene.

---

## Exercises

1. **The size of a selection.** The line at the bottom says "2 selected". Add the size of these files. *Check:* select two files, and compare the sum with the two numbers in the column.
2. **Go with the keyboard.** Backspace should open the folder above, as the button does. When must it not do that? *Check:* press Backspace while a file is selected, and then while you type in the search field.
3. **What is out of date?** Add a function to `ImportSources` that lists all files whose source was changed after the file in the project. *Check:* write a test with two files. Use `fs::last_write_time()` to make one source newer. Only this one is in the list.

---

## What's Next

Your project can now take everything that other programs make. But some assets are made here, and not in another program. A material is a list of numbers and textures, and the best place to change it is where you see it.

**Chapter 72g: Materials and New Assets** makes new materials, scenes and prefabs in the browser, and opens a material in an editor with a large picture.

> **Next:** Chapter 72g: Materials and New Assets *(planned)*

> **Previous:** [Chapter 72e: Importing Files](72e_ImportingFiles.md)

> **Index:** [Table of Contents](INDEX.md)
