\newpage

# Chapter 72d: Changing Files

You rename, move, duplicate and delete files in the asset browser, and every scene, prefab, material and model that names them is repaired. You can ask who uses a file, and find files that nobody uses.

---

## Introduction

Close the editor. Rename `cobblestones.material` to `road.material` in your file manager, start the editor again, and open `street.scene`:

![The street at night with a bright pink road](../images/72d-before.png)

The file is still there, with the same contents. But the scene knows it as `assets/materials/cobblestones.material`, and nobody has told the scene. In **Chapter 56** we decided that the name of an asset is its path. It keeps our files readable, and this is the price.

Now imagine that the editor renames the file. The scene file is not the only one that has to know. The scene is also open, with changes that you have not saved. The history has 40 steps, and some of them contain the old name. The material is loaded under its old name. The camera of the viewport and your favorite folders are kept by path too.

**This chapter's solution** looks for the users of a file first. It makes a list of everything that has to change, shows it to you, and then changes all of it at once: the files, and what is in memory.

The idea to keep from this chapter:

> **Renaming a file is easy. Finding everybody who knows its old name is the work.**

---

## What We're Building

![The question before a rename. It lists the scenes and prefabs that get the new name](../images/72d-question.png)

| Class / File | Description |
|---|---|
| **AssetFiles** update | Replaces names in the text of a file, and leaves everything else as it is. |
| **AssetUsers** | Who names a file: other files, unsaved work, the project file, and lines of your C++ code. |
| **FileChanges** | A plan with all new names and all new texts, and a function that carries it out. |
| **Trash** | Moves a file into the trash of the system. |
| **Assets**, **History**, **SceneDocument**, **SceneFiles** update | What is in memory follows. |
| **FileCommands** | New folder, rename, duplicate, move and delete, with the questions before them. |
| **AssetPanel** update | A name that you can type over, folders that take files, and two new filters. |

---

## Background

### Two ways to name a file

Engines solve this in different ways:

| Way | Used by | Good | Bad |
|---|---|---|---|
| Each file has a number that never changes, written into a small file next to it | Unity | A rename breaks nothing | If you lose the small file, all references are gone. Nobody can read a scene file |
| The path is the name, and a rename repairs all files | Godot in its older versions, this book | Files are easy to read and to write by hand | A rename changes many files |
| The path is the name, and a rename leaves a *redirector* at the old place | Unreal Engine | Fast, also with thousands of users | Redirectors pile up, and somebody has to clean up |

We have chosen the second way in **Chapter 56**. A project with some hundred scenes and prefabs is searched in a fraction of a second, as you will see.

### From loading to text

How do we repair a scene? The obvious way is to load it, change the material of each object, and save it. But a scene file can contain components that the editor does not know, because they belong to a game that is not built. It can also have been written by hand, with its own order and its own spaces. After loading and saving, a rename of one material could change 500 lines in git.

So we do not load anything. **Chapter 72c** has shown that all names in our files are between two quotes, and begin with `assets/`. We replace exactly this piece of text. Everything else stays as it was, byte by byte.

The same trick works for what is in memory. The open scene, the saved scene and all steps of the history are texts since **Chapter 70e**. After a rename, we replace the names in these texts and load the scene again from its text, as after an undo.

```mermaid
flowchart TD
    A[New name] --> B[Plan: read all files, make the new texts]
    B --> C{Is it possible?}
    C -->|no| D[Say why. Nothing has changed]
    C -->|yes| E[Show the list of users]
    E --> F[Move the files]
    F --> G[Write the new texts]
    G --> H[Rename loaded assets, the open scene and the history]
    H --> I[Load the scene from its text]
```

### First a plan, then the work

A rename touches many files, and each one can fail. A file can be locked, or belong to somebody else. If we find out in the middle, half of the project has the new name.

So everything that can be checked is checked before the first change. The new texts are also ready by then. What is left is only moving and writing, and that takes a few milliseconds.

---

## Step 1: Other Names in a Text

`AssetFiles` already finds everything between two quotes. To replace something, we also have to know where it was:

**Update `Editor/src/Core/AssetFiles.h`:**

```diff
 		/** Everything that this asset uses, and what those files use. For a part of a model, the files of the whole model. */
 		FilesBehind Look(const std::string& id);

+		/** Only what this file names itself (Chapter 72d). */
+		const std::vector<std::string>& GetUses(const std::string& path) { return Read(path).Uses; }
+
 	private:
 		struct File
 		{
...

 		std::map<std::string, File> m_Known;
 	};
+
+	// ----- Other names (Chapter 72d) -----
+
+	/** The new path by the old one. A folder takes everything inside along. */
+	using NewNames = std::map<std::string, std::string>;
+
+	/** For a file, a folder or a part such as "assets/a.glb#mesh/0". The same ID if it does not change. */
+	std::string GetNewName(const std::string& id, const NewNames& names);
+
+	/** In a text of ours: a scene, a prefab, a material, or a step of the history. Everything else stays as it is. */
+	std::string ReplaceNames(const std::string& text, const NewNames& names);
+
+	/** The same for a .gltf or .glb file. It names its files relative to its own folder, which can change too. */
+	std::string ReplaceNamesInModel(const std::string& text, const std::string& path, const NewNames& names, bool isMoved);
+
+	/** Can this file name others? */
+	bool HasNames(const std::string& path);
+
+	/** All paths that a text of ours names, without parts. */
+	std::vector<std::string> FindNames(const std::string& text);
 }
```

**Update `Editor/src/Core/AssetFiles.cpp`:**

```diff
 #include <algorithm>
 #include <cstdlib>
 #include <fstream>
+#include <functional>
 #include <iterator>

 namespace fs = std::filesystem;
...
 		return text.starts_with("assets/") || text.starts_with("resources/");
 	}

-	// All paths in our own files begin with "assets" or "resources", and every string of a JSON file is between two quotes.
-	// So nobody has to know what the fields mean
-	static std::vector<std::string> FindPaths(const std::string& path)
+	// What stands between two quotes in a text, and where
+	struct Quoted
 	{
-		const bool isModel = path.ends_with(".gltf");
-		if (!isModel && !path.ends_with(".material") && !path.ends_with(".prefab") && !path.ends_with(".scene")) return {};
+		size_t Begin = 0;
+		std::string Text;
+		bool IsAddress = false;  // Comes after "uri"
+	};

-		std::ifstream stream(Paths::Resolve(path), std::ios::binary);
-		const std::string text{ std::istreambuf_iterator<char>(stream), {} };
-		std::vector<std::string> paths;
-		std::string last;
+	// Every string of a JSON file is between two quotes. So nobody has to know what the fields mean
+	static std::vector<Quoted> FindQuoted(const std::string& text)
+	{
+		std::vector<Quoted> all;
+		bool isAddress = false;
 		for (size_t begin = text.find('"'); begin != std::string::npos; begin = text.find('"', begin))
 		{
 			size_t end = ++begin;
 			while (end < text.size() && text[end] != '"')
 				end += text[end] == '\\' ? 2 : 1;  // A name can contain \"
 			if (end >= text.size()) break;
-			const bool isAddress = isModel && last == "uri" && text.compare(begin, 5, "data:") != 0;  // Its files are next to it
-			last = text.substr(begin, std::min<size_t>(end - begin, 512));
+			if (end - begin <= 512)  // Not the contents of a file
+				all.push_back({ begin, text.substr(begin, end - begin), isAddress && text.compare(begin, 5, "data:") != 0 });
+			isAddress = end - begin == 3 && text.compare(begin, 3, "uri") == 0;
 			begin = end + 1;
-			const std::string found = isAddress ? GetFolder(path) + "/" + Decode(last) : !isModel && IsPath(last) ? GetFile(last) : "";
-			if (const std::string clean = found.empty() ? "" : Paths::Clean(found); !clean.empty())
-				paths.push_back(clean);
 		}
+		return all;
+	}
+
+	static void SortOnce(std::vector<std::string>& paths)
+	{
 		std::sort(paths.begin(), paths.end());
 		paths.erase(std::unique(paths.begin(), paths.end()), paths.end());
+	}
+
+	static bool IsModel(const std::string& path) { return path.ends_with(".gltf") || path.ends_with(".glb"); }
+
+	// A .glb file is the text of a .gltf file with its data behind it. It begins with five numbers of 4 bytes:
+	// "glTF", the version, the size of the file, the size of the text, "JSON"
+	constexpr size_t s_TextBegin = 20;
+
+	static bool IsBinary(const std::string& bytes)
+	{
+		return bytes.size() >= s_TextBegin && bytes.starts_with("glTF") && bytes.compare(16, 4, "JSON") == 0;
+	}
+
+	static size_t GetNumber(const std::string& bytes, size_t place)
+	{
+		size_t number = 0;
+		for (size_t i = 4; i-- > 0;) number = number * 256 + static_cast<unsigned char>(bytes[place + i]);  // The last byte counts most
+		return number;
+	}
+
+	static std::string ToBytes(size_t number)
+	{
+		std::string bytes;
+		for (int i = 0; i < 4; i++, number /= 256) bytes += static_cast<char>(number % 256);
+		return bytes;
+	}
+
+	bool HasNames(const std::string& path)
+	{
+		return IsModel(path) || path.ends_with(".material") || path.ends_with(".prefab") || path.ends_with(".scene") || path.ends_with(".json");
+	}
+
+	std::vector<std::string> FindNames(const std::string& text)
+	{
+		std::vector<std::string> paths;
+		for (const Quoted& quoted : FindQuoted(text))
+			if (IsPath(quoted.Text)) paths.push_back(Paths::Clean(GetFile(quoted.Text)));
+		SortOnce(paths);
+		return paths;
+	}
+
+	static std::vector<std::string> ReadNames(const std::string& path)
+	{
+		if (!HasNames(path)) return {};
+		std::error_code error;
+		std::ifstream stream(Paths::Resolve(path), std::ios::binary);
+		std::string text(path.ends_with(".glb") ? s_TextBegin : 0, ' ');
+		stream.read(text.data(), static_cast<std::streamsize>(text.size()));
+		if (IsBinary(text))  // Only its text. The data can be large
+		{
+			text.resize(std::min<std::uintmax_t>(GetNumber(text, 12), fs::file_size(Paths::Resolve(path), error)));
+			stream.read(text.data(), static_cast<std::streamsize>(text.size()));
+		}
+		else
+			text.append(std::istreambuf_iterator<char>(stream), {});
+		if (!IsModel(path)) return FindNames(text);
+
+		std::vector<std::string> paths;
+		for (const Quoted& quoted : FindQuoted(text))
+			if (const std::string file = quoted.IsAddress ? Paths::Clean(GetFolder(path) + "/" + Decode(quoted.Text)) : ""; !file.empty())
+				paths.push_back(file);
+		SortOnce(paths);
 		return paths;
 	}

...
 		File& known = m_Known[path];
 		if (known.Time != file.Time || known.Size != file.Size)
 		{
-			file.Uses = FindPaths(path);
+			file.Uses = ReadNames(path);
 			known = std::move(file);
 		}
 		return known;
...
 		}
 		return result;
 	}
+
+	// ----- Other names (Chapter 72d) -----
+
+	std::string GetNewName(const std::string& id, const NewNames& names)
+	{
+		// First the file, then each folder above it
+		const std::string file = GetFile(id);
+		for (size_t end = file.size(); end != std::string::npos && end > 0; end = file.rfind('/', end - 1))
+			if (const auto found = names.find(file.substr(0, end)); found != names.end()) return found->second + id.substr(end);
+		return id;
+	}
+
+	// From back to front, so that the places before a change stay right
+	static std::string Replace(std::string text, const std::vector<Quoted>& all, const std::function<std::string(const Quoted&)>& getNew)
+	{
+		for (size_t i = all.size(); i-- > 0;)
+			if (const std::string other = getNew(all[i]); other != all[i].Text) text.replace(all[i].Begin, all[i].Text.size(), other);
+		return text;
+	}
+
+	std::string ReplaceNames(const std::string& text, const NewNames& names)
+	{
+		return Replace(text, FindQuoted(text), [&](const Quoted& quoted) { return IsPath(quoted.Text) ? GetNewName(quoted.Text, names) : quoted.Text; });
+	}
+
+	static fs::path ToPath(const std::string& text) { return fs::path(std::u8string(text.begin(), text.end())); }
+
+	static std::string Encode(const std::string& path)
+	{
+		std::string address;
+		for (const char letter : path)
+		{
+			if (letter == ' ') address += "%20";
+			else if (letter == '%') address += "%25";
+			else if (letter == '#') address += "%23";
+			else address += letter;
+		}
+		return address;
+	}
+
+	std::string ReplaceNamesInModel(const std::string& text, const std::string& path, const NewNames& names, bool isMoved)
+	{
+		if (IsBinary(text))
+		{
+			const size_t size = GetNumber(text, 12);
+			if (size > text.size() - s_TextBegin) return text;  // The file is not complete
+			const std::string old = text.substr(s_TextBegin, size), data = text.substr(s_TextBegin + size);
+			std::string other = ReplaceNamesInModel(old, path, names, isMoved);
+			if (other == old) return text;
+			other.erase(other.find_last_not_of(' ') + 1);  // The filling of the old text
+			while (other.size() % 4 != 0) other += ' ';  // The data has to begin at a multiple of 4
+			return text.substr(0, 8) + ToBytes(s_TextBegin + other.size() + data.size()) + ToBytes(other.size()) + "JSON" + other + data;
+		}
+
+		const std::string before = GetFolder(path), after = isMoved ? GetFolder(GetNewName(path, names)) : before;
+		return Replace(text, FindQuoted(text), [&](const Quoted& quoted)
+		{
+			const std::string file = quoted.IsAddress ? Paths::Clean(before + "/" + Decode(quoted.Text)) : "";
+			if (file.empty()) return quoted.Text;
+
+			// If the whole folder moves, the way from the model to its file stays the same
+			const auto getWay = [](const std::string& to, const std::string& from) { return ToPath(to).lexically_relative(ToPath(from)); };
+			const fs::path way = getWay(GetNewName(file, names), after);
+			if (way == getWay(file, before)) return quoted.Text;
+			const std::u8string name = way.generic_u8string();
+			return Encode(std::string(name.begin(), name.end()));
+		});
+	}
 }
```

`FindPaths()` did three things at once: read the file, look for quotes, and decide what is a path. Now `FindQuoted()` only looks for quotes, and we can use it for a text that is not in a file.

- **`GetNewName()`** looks for the file first, and then for each folder above it. So one entry for a folder is enough for everything inside. It compares whole names between two slashes, so `assets/woods` does not change when `assets/wood` does.
- **`Replace()`** goes from the back to the front. The new name can be longer than the old one, and then every place behind it moves. In this order, nobody needs the places behind it any more.
- **A string that only contains a path** is not changed, such as `"see assets/a.glb"`. It is a sentence, and we do not know what somebody wants to say with it.

### Models name their files in another way

A `.gltf` file names its textures relative to its own folder. There are three cases:

| What moves | What has to change |
|---|---|
| Only the texture | Its name in the model |
| Only the model | All names in it, because they begin somewhere else now |
| The whole folder | Nothing |

One calculation handles all of them. `ReplaceNamesInModel()` asks for the way from the model to the file, before and after the change. If it is the same way, the text stays.

A `uri` is an address, as in a browser. A space is written as `%20` there. Some programs also write other letters in this way, and others do not. So a name that does not change keeps its spelling.

### The same text in a binary file

A `.glb` file normally contains everything itself. But it can name files outside too. Many free packs do this: one picture with all colors lies next to a hundred small models.

Until now, we have not looked into these files. That is not difficult, because the text of a `.gltf` file is at the beginning:

| Bytes | Contents |
|---|---|
| 0 to 11 | `glTF`, the version, the size of the whole file |
| 12 to 19 | The size of the text, `JSON` |
| From 20 on | The text, filled up with spaces to a multiple of 4 |
| After it | The data: triangles, and mostly the images |

- **Reading:** `ReadNames()` takes the text and stops there. A model can have 100 MB of data, and no name is in it.
- **Changing:** the new name can be longer, so the data moves. `ReplaceNamesInModel()` calls itself with the text only, and then writes both sizes again.
- **`GetNumber()`** puts the number together byte by byte. The first byte is the smallest part, on every computer.
- **A size can be wrong,** for example after a download that stopped. We never read more than the file has, and we do not change such a file.

### Tests

**Create `Tests/src/FileChangeTests.cpp`:**

```cpp
// Tests/src/FileChangeTests.cpp
// Chapter 72d: Changing Files — other names in the text of files.

#include <doctest.h>

#include <Core/AssetFiles.h>

#include <VizEngine/Core/Paths.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

struct FileChangeFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheFileChangeTests";
	FileChangeFixture()
	{
		fs::remove_all(Folder);
		for (const char* folder : { "assets/walls", "assets/models/textures", "resources/shaders", "src", "build" })
			fs::create_directories(Folder / folder);
		Write("Game.vizproject", R"({ "name": "VizPsyche Tests", "assets": "assets", "startScene": "assets/a.scene" })");
		Write("paths.json", R"({ "engine": "resources", "project": "Game.vizproject" })");
		REQUIRE(Paths::Init(Folder / "paths.json").empty());
		Write("assets/walls/brick.png", "");
		Write("assets/walls/brick.material", R"({ "baseColorTexture": "assets/walls/brick.png", "note": "of assets/walls/brick.png" })");
		Write("assets/house.prefab", R"({ "Entities": [ { "Surface": "assets/walls/brick.material" }, { "Shape": "assets/models/door.gltf#mesh/0" } ] })");
		Write("assets/a.scene", R"({ "Entities": [ { "Prefab": "assets/house.prefab" }, { "Surface": "assets/walls/gone.material" } ] })");
		Write("assets/models/door.gltf", R"({ "images": [ { "uri": "textures/my%20wood.png" } ], "buffers": [ { "uri": "data:abc" }, { "uri": "door.bin" } ] })");
		Write("assets/models/door.bin", "");
		Write("assets/models/textures/my wood.png", "");
		Write("src/Game.cpp", "// \" one\nLoad(\"assets/walls/brick.material\");\n");
		Write("build/CMakeCache.txt", "");
		Write("build/Copy.cpp", "\"assets/house.prefab\"");
	}
	~FileChangeFixture() { fs::remove_all(Folder); }

	void Write(const std::string& path, const std::string& text) const { std::ofstream(Folder / path, std::ios::binary) << text; }
	std::string Read(const std::string& path) const
	{
		std::ifstream stream(Folder / path, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
};

// ----- Texts -----

TEST_CASE("A folder takes everything inside along, and a similar name stays")
{
	const NewNames names{ { "assets/wood", "assets/old/wood" }, { "assets/a.glb", "assets/b.glb" } };
	CHECK(GetNewName("assets/wood", names) == "assets/old/wood");
	CHECK(GetNewName("assets/wood/dark/oak.png", names) == "assets/old/wood/dark/oak.png");
	CHECK(GetNewName("assets/woods/oak.png", names) == "assets/woods/oak.png");
	CHECK(GetNewName("assets/a.glb#mesh/2", names) == "assets/b.glb#mesh/2");
	CHECK(GetNewName("assets/a.glb2", names) == "assets/a.glb2");
}

TEST_CASE("Only whole names in a text change, and the rest stays as it was written")
{
	const std::string text = "{\n\t\"A\":   \"assets/a.glb#mesh/2\", \"assets/a.glb\": 1.50, \"B\": \"see assets/a.glb\", \"C\": \"a \\\" b\" }";
	CHECK(ReplaceNames(text, { { "assets/a.glb", "assets/long/name.glb" } })
		== "{\n\t\"A\":   \"assets/long/name.glb#mesh/2\", \"assets/long/name.glb\": 1.50, \"B\": \"see assets/a.glb\", \"C\": \"a \\\" b\" }");
}

// The text of a .glb file, and data behind it
static std::string MakeBinary(std::string text, const std::string& data)
{
	while (text.size() % 4 != 0) text += ' ';
	const auto number = [](size_t value) { return std::string{ static_cast<char>(value % 256), static_cast<char>(value / 256), 0, 0 }; };
	return "glTF" + number(2) + number(20 + text.size() + data.size()) + number(text.size()) + "JSON" + text + data;
}

TEST_CASE_FIXTURE(FileChangeFixture, "A .glb file is read and changed like a .gltf file, and keeps its data")
{
	const std::string path = "assets/models/box.glb", data = "\"uri\": \"no name\"";
	const std::string file = MakeBinary(R"({ "images": [ { "uri": "textures/my%20wood.png" } ] })", data);
	Write(path, file);
	AssetFiles files;
	CHECK(files.GetUses(path) == std::vector<std::string>{ "assets/models/textures/my wood.png" });
	CHECK(ReplaceNamesInModel(file, path, { { path, "assets/box.glb" } }, true) == MakeBinary(R"({ "images": [ { "uri": "models/textures/my%20wood.png" } ] })", data));
	CHECK(ReplaceNamesInModel(file, path, { { "assets/models", "assets/shapes" } }, true) == file);

	// A file that is not complete does no harm
	Write(path, file.substr(0, 30));
	CHECK(files.GetUses(path).empty());
	CHECK(ReplaceNamesInModel(file.substr(0, 30), path, { { path, "assets/box.glb" } }, true) == file.substr(0, 30));
}

TEST_CASE_FIXTURE(FileChangeFixture, "A glTF file finds its files again")
{
	const std::string path = "assets/models/door.gltf", text = Read(path);
	// The model alone, one of its files, and all together
	CHECK(ReplaceNamesInModel(text, path, { { path, "assets/door.gltf" } }, true)
		== R"({ "images": [ { "uri": "models/textures/my%20wood.png" } ], "buffers": [ { "uri": "data:abc" }, { "uri": "models/door.bin" } ] })");
	CHECK(ReplaceNamesInModel(text, path, { { "assets/models/textures", "assets/walls/a b" } }, true).find(R"("../walls/a%20b/my%20wood.png")") != std::string::npos);
	CHECK(ReplaceNamesInModel(text, path, { { "assets/models", "assets/walls/models" } }, true) == text);
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/AssetBrowserTests.cpp
     src/PreviewTests.cpp
     src/ThumbnailTests.cpp
+    src/FileChangeTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

---

## Step 2: Who Uses It?

`AssetFiles` can tell us what a file uses. The other direction is a loop over all files. Before that, two small additions to the engine. The project file names the first scene, so it is a user too, and we have to know where it is:

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff

 		/** The first scene of the project, such as "assets/scenes/sandbox.scene". Can be empty (Chapter 65). */
 		static const std::string& GetStartScene() { return s_StartScene; }
+		/** After its file got another name. Does not change the project file (Chapter 72d). */
+		static void SetStartScene(const std::string& path) { s_StartScene = path; }
+
+		/** Such as "/home/me/Game/Game.vizproject" (Chapter 72d). */
+		static const std::filesystem::path& GetProjectFile() { return s_ProjectFile; }

 		/** The library with the code of the game. Empty if the program contains its game itself (Chapter 66d). */
 		static const std::filesystem::path& GetGameLibrary() { return s_GameLibrary; }
...
 	private:
 		static std::filesystem::path s_Resources;
 		static std::filesystem::path s_Assets;
+		static std::filesystem::path s_ProjectFile;
 		static std::string s_ProjectName;
 		static std::string s_StartScene;
 		static std::filesystem::path s_GameLibrary;
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 {
 	fs::path Paths::s_Resources;
 	fs::path Paths::s_Assets;
+	fs::path Paths::s_ProjectFile;
 	std::string Paths::s_ProjectName;
 	std::string Paths::s_StartScene;
 	fs::path Paths::s_GameLibrary;
...
 		s_ProjectName = name;
 		s_Assets = projectFile.parent_path() / FromUtf8(ReadText(project, "assets"));
 		s_StartScene = ReadText(project, "startScene");  // Chapter 65
+		s_ProjectFile = projectFile.lexically_normal();  // Chapter 72d

 		return "";
 	}
```

**Create `Editor/src/Core/AssetUsers.h`:**

```cpp
// Editor/src/Core/AssetUsers.h
// Chapter 72d: Changing Files — which files name an asset, also in the code of the game.

#pragma once

#include "AssetFiles.h"
#include "AssetList.h"

#include <map>
#include <set>
#include <string>
#include <vector>

namespace Editor
{
	struct CodeLine
	{
		std::string File;  // Such as "src/Game.cpp"
		int Line = 0;

		bool operator==(const CodeLine&) const = default;
	};

	/** The other direction of AssetFiles. */
	struct ProjectUses
	{
		// By the name that somebody has written. There may be no such file
		std::map<std::string, std::set<std::string>> Users;
		std::map<std::string, std::vector<CodeLine>> Code;

		/** Scenes, prefabs, materials, models and the project file. For a folder, those outside that name something inside. */
		std::set<std::string> GetUsers(const std::string& path) const;
		std::vector<CodeLine> GetCode(const std::string& path) const;

		bool operator==(const ProjectUses&) const = default;
	};

	/** Files that nobody names. Never a scene, because the player can open it by hand. */
	std::vector<std::string> FindUnused(const ProjectFiles& files, const ProjectUses& uses);

	/** Names of assets that have no file. */
	std::vector<std::string> FindMissing(const ProjectFiles& files, const ProjectUses& uses);

	/** Reads each file only when it has changed. Only for one thread at a time. */
	class UserSearch
	{
	public:
		/** @param unsaved Texts that are not in their file yet, by its path */
		ProjectUses Look(const ProjectFiles& files, const std::map<std::string, std::string>& unsaved);

	private:
		AssetFiles m_Files;

		struct Code
		{
			std::filesystem::file_time_type Time;
			std::vector<std::pair<std::string, int>> Names;  // With the line
		};
		std::map<std::filesystem::path, Code> m_Code;
	};
}
```

**Create `Editor/src/Core/AssetUsers.cpp`:**

```cpp
// Editor/src/Core/AssetUsers.cpp

#include "AssetUsers.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <fstream>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static bool IsInside(const std::string& path, const std::string& folder)
	{
		return path == folder || path.starts_with(folder + "/");
	}

	std::set<std::string> ProjectUses::GetUsers(const std::string& path) const
	{
		std::set<std::string> users;
		for (const auto& [name, all] : Users)
		{
			if (!IsInside(name, path)) continue;
			for (const std::string& user : all)
				if (!IsInside(user, path)) users.insert(user);
		}
		return users;
	}

	std::vector<CodeLine> ProjectUses::GetCode(const std::string& path) const
	{
		std::vector<CodeLine> lines;
		for (const auto& [name, all] : Code)
			if (IsInside(name, path)) lines.insert(lines.end(), all.begin(), all.end());
		return lines;
	}

	std::vector<std::string> FindUnused(const ProjectFiles& files, const ProjectUses& uses)
	{
		std::vector<std::string> unused;
		for (const std::string& file : files.Files)
		{
			const AssetKind kind = GetAssetKind(file);
			if (kind == AssetKind::Scene || kind == AssetKind::Other) continue;
			if (!uses.Users.contains(file) && !uses.Code.contains(file)) unused.push_back(file);
		}
		return unused;
	}

	std::vector<std::string> FindMissing(const ProjectFiles& files, const ProjectUses& uses)
	{
		std::vector<std::string> missing;
		for (const auto& [name, users] : uses.Users)
		{
			if (!name.starts_with("assets/") || GetAssetKind(name) == AssetKind::Other) continue;
			if (!std::binary_search(files.Files.begin(), files.Files.end(), name)) missing.push_back(name);
		}
		return missing;
	}

	// Next to the project file and below. Not the assets, and no folder that CMake has filled
	static std::vector<fs::path> ListCode()
	{
		std::vector<fs::path> files;
		const fs::path assets = Paths::Resolve("assets");
		std::error_code error;
		for (fs::recursive_directory_iterator i(Paths::GetProjectFile().parent_path(), fs::directory_options::skip_permission_denied, error), end; !error && i != end; i.increment(error))
		{
			std::error_code unknown;
			const fs::path& path = i->path();
			if (i->is_directory(unknown))
			{
				if (Paths::ToUtf8(path.filename()).starts_with(".") || fs::equivalent(path, assets, unknown) || fs::exists(path / "CMakeCache.txt", unknown))
					i.disable_recursion_pending();
			}
			else if (path.extension() == ".cpp" || path.extension() == ".h")
				files.push_back(path);
		}
		return files;
	}

	// Line by line. In C++, a single " can stand anywhere, such as in a comment
	static std::vector<std::pair<std::string, int>> ReadCode(const fs::path& file)
	{
		std::vector<std::pair<std::string, int>> names;
		std::ifstream stream(file);
		int number = 0;
		for (std::string line; std::getline(stream, line);)
		{
			number++;
			if (line.find("\"assets/") == std::string::npos) continue;
			for (const std::string& name : FindNames(line)) names.emplace_back(name, number);
		}
		return names;
	}

	ProjectUses UserSearch::Look(const ProjectFiles& files, const std::map<std::string, std::string>& unsaved)
	{
		ProjectUses uses;
		const auto add = [&](const std::string& user, const std::vector<std::string>& names)
		{
			for (const std::string& name : names)
				if (name != user) uses.Users[name].insert(user);
		};
		for (const std::string& file : files.Files)
			if (HasNames(file)) add(file, m_Files.GetUses(file));
		for (const auto& [user, text] : unsaved) add(user, FindNames(text));
		if (!Paths::GetStartScene().empty())
			add(Paths::ToUtf8(Paths::GetProjectFile().filename()), { Paths::Clean(Paths::GetStartScene()) });

		for (const fs::path& file : ListCode())
		{
			std::error_code error;
			const auto time = fs::last_write_time(file, error);
			const auto [known, isNew] = m_Code.try_emplace(file);
			if (isNew || known->second.Time != time) known->second = { time, ReadCode(file) };
			const std::u8string name = file.lexically_relative(Paths::GetProjectFile().parent_path()).generic_u8string();
			for (const auto& [asset, line] : known->second.Names) uses.Code[asset].push_back({ std::string(name.begin(), name.end()), line });
		}
		return uses;
	}
}
```

Let us go through the users:

- **Files.** `GetUses()` reads a text only if the file has changed since the last search.
- **Unsaved work.** You have given a material to a box one minute ago, and not saved the scene. The file does not know it yet, but you do not want to delete that material.
- **The code of the game.** A line such as `AddPrefab(scene, "assets/prefabs/lamp.prefab")` is a user as well. We read all `.cpp` and `.h` files next to the project file. A folder with a `CMakeCache.txt` was made by CMake, so it is not your code.

Why does the code need a function of its own? In JSON, quotes always come in pairs. In C++, a comment can contain a single one, and from there on we would mix up inside and outside. Line by line, such a mistake ends after one line.

`Users` can contain names without a file. This gives us two answers for free. A file that is not in `Users` is not used. A name that is in `Users`, but has no file, is missing.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/AssetList.h
     src/Core/AssetPlacing.cpp
     src/Core/AssetPlacing.h
+    src/Core/AssetUsers.cpp
+    src/Core/AssetUsers.h
     src/Core/BrowserPlaces.cpp
     src/Core/BrowserPlaces.h
     src/Core/Calculation.cpp
```

**Update `Tests/src/FileChangeTests.cpp`:**

```diff
 // Tests/src/FileChangeTests.cpp
-// Chapter 72d: Changing Files — other names in the text of files.
+// Chapter 72d: Changing Files — other names in the text of files, and who uses what.

 #include <doctest.h>

-#include <Core/AssetFiles.h>
+#include <Core/AssetUsers.h>

 #include <VizEngine/Core/Paths.h>

...
 namespace fs = std::filesystem;
 using namespace VizEngine;
 using namespace Editor;
+
+using Names = std::set<std::string>;
+using List = std::vector<std::string>;

 struct FileChangeFixture
 {
...
 	CHECK(ReplaceNamesInModel(text, path, { { "assets/models/textures", "assets/walls/a b" } }, true).find(R"("../walls/a%20b/my%20wood.png")") != std::string::npos);
 	CHECK(ReplaceNamesInModel(text, path, { { "assets/models", "assets/walls/models" } }, true) == text);
 }
+
+// ----- Who uses it? -----
+
+TEST_CASE_FIXTURE(FileChangeFixture, "Everybody who names a file is found, also code and what is not saved")
+{
+	UserSearch search;
+	const ProjectFiles files = ListProject();
+	const ProjectUses uses = search.Look(files, { { "New Scene", R"({ "X": "assets/walls/brick.png" })" } });
+	CHECK(uses.GetUsers("assets/walls/brick.material") == Names{ "assets/house.prefab" });
+	CHECK(uses.GetUsers("assets/walls/brick.png") == Names{ "New Scene", "assets/walls/brick.material" });
+	CHECK(uses.GetUsers("assets/models/door.gltf") == Names{ "assets/house.prefab" });
+	CHECK(uses.GetUsers("assets/a.scene") == Names{ "Game.vizproject" });
+	// Not those inside of the folder
+	CHECK(uses.GetUsers("assets/walls") == Names{ "New Scene", "assets/a.scene", "assets/house.prefab" });
+	CHECK(uses.GetCode("assets/walls/brick.material") == std::vector<CodeLine>{ { "src/Game.cpp", 2 } });
+	CHECK(uses.GetCode("assets/house.prefab").empty());  // Only in the folder of CMake
+
+	CHECK(FindMissing(files, uses) == List{ "assets/walls/gone.material" });
+	CHECK(FindUnused(files, uses).empty());
+	Write("assets/walls/old.png", "");
+	CHECK(FindUnused(ListProject(), search.Look(ListProject(), {})) == List{ "assets/walls/old.png" });
+}
```

---

## Step 3: The Plan

A name for a file has rules. Windows does not allow `con` as a name, also not `con.material`. We have checked this for themes since **Chapter 67d**. Now two classes need it, so it becomes a function:

**Update `Editor/src/Core/NamedFiles.h`:**

```diff

 namespace Editor
 {
+	/** Windows keeps these names for devices, with any ending, such as "con" (Chapter 72d). */
+	bool IsDeviceName(const std::string& name);
+
 	class NamedFiles
 	{
 	public:
```

**Update `Editor/src/Core/NamedFiles.cpp`:**

```diff
 		return text;
 	}

+	bool IsDeviceName(const std::string& name)
+	{
+		const std::string lower = ToLower(name);
+		const bool hasNumber = lower.size() == 4 && (lower.starts_with("com") || lower.starts_with("lpt")) && lower[3] >= '1' && lower[3] <= '9';
+		return hasNumber || lower == "con" || lower == "prn" || lower == "aux" || lower == "nul";
+	}
+
 	// The same rules on all systems, because people give their themes to others
 	std::string NamedFiles::CheckName(const std::string& name)
 	{
...
 		const auto isGood = [](char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == ' ' || c == '-' || c == '_'; };
 		if (!std::all_of(name.begin(), name.end(), isGood)) return "Only letters from A to Z, digits, spaces, - and _";
 		if (name.front() == ' ' || name.back() == ' ') return "No space at the beginning or the end";
-
-		// Windows keeps these names for devices, with any ending
-		const std::string lower = ToLower(name);
-		const bool hasNumber = lower.size() == 4 && (lower.starts_with("com") || lower.starts_with("lpt")) && lower[3] >= '1' && lower[3] <= '9';
-		if (hasNumber || lower == "con" || lower == "prn" || lower == "aux" || lower == "nul") return "Windows does not allow this name";
+		if (IsDeviceName(name)) return "Windows does not allow this name";
 		return "";
 	}

```

**Create `Editor/src/Core/FileChanges.h`:**

```cpp
// Editor/src/Core/FileChanges.h
// Chapter 72d: Changing Files — gives files another name, and repairs everything that names them.

#pragma once

#include "AssetFiles.h"

#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	/** Everything that will happen, before anything happens. */
	struct FileChange
	{
		NewNames Names;
		bool IsMove = true;  // Otherwise the files stay, and only those that name them change

		std::string Fault;   // Why it is not possible. Empty: it is
		struct Text
		{
			std::string User;            // Such as "assets/scenes/street.scene", as it is called before the change
			std::filesystem::path File;  // Where it is after the change
			std::string New;
		};
		std::vector<Text> Texts;  // All files that get another text
	};

	/** Reads all files of the project that can name others. */
	FileChange PlanChange(const NewNames& names, bool isMove);

	/**
	 * First moves the files, then writes the texts.
	 * @param fault What went wrong. It can also be there after a change that was made, if a file could not be written
	 * @return False if nothing has changed
	 */
	bool CarryOut(const FileChange& change, std::string& fault);

	/** For a file or a folder, without the path. @return What is wrong with it, or an empty text */
	std::string CheckFileName(const std::string& name);

	/** "assets/brick_2.material" if there is an "assets/brick.material". */
	std::string FindFreeName(const std::string& path);
}
```

**Create `Editor/src/Core/FileChanges.cpp`:**

```cpp
// Editor/src/Core/FileChanges.cpp

#include "FileChanges.h"
#include "AssetList.h"
#include "NamedFiles.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <fstream>
#include <iterator>
#include <set>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static bool Exists(const std::string& path)
	{
		std::error_code error;
		return fs::exists(fs::symlink_status(Paths::Resolve(path), error));
	}

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}

	// First under another name: if this fails halfway, the old one is still there (Chapter 55b)
	static bool WriteText(const fs::path& file, const std::string& text)
	{
		fs::path temporary = file;
		temporary += ".tmp";
		std::ofstream stream(temporary, std::ios::binary);
		stream << text;
		stream.close();
		std::error_code error;
		if (stream) fs::rename(temporary, file, error);
		if (stream && !error) return true;
		fs::remove(temporary, error);
		return false;
	}

	std::string CheckFileName(const std::string& name)
	{
		if (name.empty()) return "Give it a name";
		if (name.size() > 100) return "The name is too long";
		const auto isBad = [](char c) { return static_cast<unsigned char>(c) < 32 || std::string("/\\:*?\"<>|").find(c) != std::string::npos; };
		if (std::any_of(name.begin(), name.end(), isBad)) return "None of these: / \\ : * ? \" < > |";
		if (name.front() == '.' || name.front() == ' ' || name.back() == '.' || name.back() == ' ') return "No point or space at the beginning or the end";
		if (IsDeviceName(name.substr(0, name.find('.')))) return "Windows does not allow this name";
		return "";
	}

	std::string FindFreeName(const std::string& path)
	{
		if (!Exists(path)) return path;
		const size_t slash = path.rfind('/'), point = path.rfind('.');
		const size_t end = point != std::string::npos && point > slash ? point : path.size();
		for (int i = 2;; i++)
			if (const std::string other = path.substr(0, end) + "_" + std::to_string(i) + path.substr(end); !Exists(other)) return other;
	}

	static std::string CheckMove(const NewNames& names)
	{
		std::set<std::string> targets;
		for (const auto& [from, to] : names)
		{
			const std::string name = to.substr(to.rfind('/') + 1);
			if (!Exists(from)) return from + " is not there any more";
			if (!Exists(GetFolder(to))) return "There is no folder " + GetFolder(to);
			if (to.starts_with(from + "/")) return "A folder cannot be inside of itself";
			// "Brick" and "brick" are the same file on Windows, and that change is allowed
			std::error_code error;
			if (Exists(to) && !fs::equivalent(Paths::Resolve(from), Paths::Resolve(to), error))
				return GetFolder(to) + " already has a file with the name " + name;
			if (!targets.insert(to).second) return "Two of the files have the name " + name;
		}
		return "";
	}

	FileChange PlanChange(const NewNames& names, bool isMove)
	{
		FileChange change{ names, isMove, "", {} };
		if (isMove && !(change.Fault = CheckMove(names)).empty()) return change;

		const auto add = [&](const std::string& user, const fs::path& file, const fs::path& later, const std::string& text, const std::string& other)
		{
			if (other == text) return;
			change.Texts.push_back({ user, later, other });
			if (!std::ofstream(file, std::ios::binary | std::ios::app)) change.Fault = user + " cannot be written";  // Opening it does not change it
		};
		AssetFiles files;
		for (const std::string& path : ListProject().Files)
		{
			const bool isModel = GetAssetKind(path) == AssetKind::Model;
			if (!HasNames(path) || (isModel && files.GetUses(path).empty())) continue;  // Most .glb files are large, and name nothing
			const fs::path file = Paths::Resolve(path);
			const std::string text = ReadText(file);
			const std::string other = isModel ? ReplaceNamesInModel(text, path, names, isMove) : ReplaceNames(text, names);
			add(path, file, isMove ? Paths::Resolve(GetNewName(path, names)) : file, text, other);
		}
		// The first scene of the project
		const fs::path& project = Paths::GetProjectFile();
		const std::string text = ReadText(project);
		add(Paths::ToUtf8(project.filename()), project, project, text, ReplaceNames(text, names));

		// A prefab cannot contain itself. That could happen if B takes the place of A, but contains somebody who contains A
		if (!isMove)
		{
			for (const auto& [from, to] : names)
			{
				const std::vector<std::string> behind = files.Look(to).Files;
				for (const FileChange::Text& each : change.Texts)
					if (std::find(behind.begin(), behind.end(), each.User) != behind.end()) change.Fault = to + " would contain itself";
			}
		}
		return change;
	}

	bool CarryOut(const FileChange& change, std::string& fault)
	{
		fault = change.Fault;
		if (!fault.empty()) return false;

		if (change.IsMove)
		{
			std::error_code error;
			std::vector<NewNames::const_iterator> done;
			for (auto i = change.Names.begin(); i != change.Names.end(); ++i)
			{
				fs::rename(Paths::Resolve(i->first), Paths::Resolve(i->second), error);
				if (error)
				{
					// All or nothing
					fault = i->first + " cannot be moved: " + error.message();
					for (const auto& each : done) fs::rename(Paths::Resolve(each->second), Paths::Resolve(each->first), error);
					return false;
				}
				done.push_back(i);
			}
		}
		for (const FileChange::Text& text : change.Texts)
			if (!WriteText(text.File, text.New)) fault += (fault.empty() ? "These files still have the old name inside:\n" : "\n") + text.User;
		if (const std::string first = Paths::GetStartScene(); !first.empty()) Paths::SetStartScene(GetNewName(first, change.Names));
		return true;
	}
}
```

`PlanChange()` changes nothing. It gives back a `FileChange` with a fault or with all new texts, and the editor can show it to you.

- **`Brick` to `brick`.** On Windows, both are the same file. So `Exists()` says that the new name is taken, by the file that we want to rename. `fs::equivalent()` finds out that it is the same one.
- **Can we write it?** Opening a file with `app` does not change its contents. If this fails, the file is protected.
- **First move, then write.** `CarryOut()` moves the files first. If one of them fails, it moves the others back, and nothing has happened.
- **What if the power fails in between?** Then the files have their new names, and some texts still have the old ones. Step 8 finds and repairs them.

### Another file in its place

`IsMove` can be `false`. Then no file moves, and only the texts change. All users of A use B afterwards. We need this when we delete a file, and when a file is already gone.

There is one trap. A street contains a house, and a town contains the street. If you delete the house and choose the town in its place, the street contains the town, and the town contains the street. Nobody can load that. So we look at all files behind the new one, and none of the users may be there.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/EditorCamera.h
     src/Core/FieldEditing.cpp
     src/Core/FieldEditing.h
+    src/Core/FileChanges.cpp
+    src/Core/FileChanges.h
     src/Core/GameScreen.cpp
     src/Core/GameScreen.h
     src/Core/Gizmo.cpp
```

**Update `Tests/src/FileChangeTests.cpp`:**

```diff
 // Tests/src/FileChangeTests.cpp
-// Chapter 72d: Changing Files — other names in the text of files, and who uses what.
+// Chapter 72d: Changing Files — other names in the text of files, who uses what, and moving files.

 #include <doctest.h>

 #include <Core/AssetUsers.h>
+#include <Core/FileChanges.h>

 #include <VizEngine/Core/Paths.h>

...
 	{
 		std::ifstream stream(Folder / path, std::ios::binary);
 		return std::string(std::istreambuf_iterator<char>(stream), {});
+	}
+	std::string Move(const NewNames& names) const
+	{
+		std::string fault;
+		CarryOut(PlanChange(names, true), fault);
+		return fault;
 	}
 };

...
 	Write("assets/walls/old.png", "");
 	CHECK(FindUnused(ListProject(), search.Look(ListProject(), {})) == List{ "assets/walls/old.png" });
 }
+
+// ----- Moving -----
+
+TEST_CASE_FIXTURE(FileChangeFixture, "A renamed file has its new name everywhere")
+{
+	REQUIRE(Move({ { "assets/walls/brick.png", "assets/walls/stone.png" }, { "assets/a.scene", "assets/b.scene" } }).empty());
+	CHECK(fs::exists(Folder / "assets/walls/stone.png"));
+	CHECK_FALSE(fs::exists(Folder / "assets/walls/brick.png"));
+	CHECK(Read("assets/walls/brick.material") == R"({ "baseColorTexture": "assets/walls/stone.png", "note": "of assets/walls/brick.png" })");
+	CHECK(Read("Game.vizproject") == R"({ "name": "VizPsyche Tests", "assets": "assets", "startScene": "assets/b.scene" })");
+	CHECK(Paths::GetStartScene() == "assets/b.scene");
+}
+
+TEST_CASE_FIXTURE(FileChangeFixture, "A folder moves with everything inside, also if its files name each other")
+{
+	const FileChange change = PlanChange({ { "assets/walls", "assets/models/walls" } }, true);
+	List users;
+	for (const FileChange::Text& text : change.Texts) users.push_back(text.User);
+	CHECK(users == List{ "assets/a.scene", "assets/house.prefab", "assets/walls/brick.material" });
+	std::string fault;
+	REQUIRE(CarryOut(change, fault));
+	CHECK(fault.empty());
+	CHECK(Read("assets/models/walls/brick.material").find("\"assets/models/walls/brick.png\"") != std::string::npos);
+	CHECK(Read("assets/house.prefab").find("\"assets/models/walls/brick.material\"") != std::string::npos);
+	CHECK(FindMissing(ListProject(), UserSearch().Look(ListProject(), {})) == List{ "assets/models/walls/gone.material" });
+}
+
+TEST_CASE_FIXTURE(FileChangeFixture, "A .glb file finds a texture that has moved")
+{
+	Write("assets/models/box.glb", MakeBinary(R"({ "images": [ { "uri": "textures/my%20wood.png" } ] })", "data"));
+	Write("assets/models/alone.glb", MakeBinary("{}", "data"));
+	REQUIRE(Move({ { "assets/models/textures/my wood.png", "assets/walls/wood.png" } }).empty());
+	CHECK(Read("assets/models/box.glb") == MakeBinary(R"({ "images": [ { "uri": "../walls/wood.png" } ] })", "data"));
+	CHECK(Read("assets/models/alone.glb") == MakeBinary("{}", "data"));
+}
+
+TEST_CASE_FIXTURE(FileChangeFixture, "What is not possible changes nothing")
+{
+	CHECK_FALSE(Move({ { "assets/walls", "assets/walls/inside" } }).empty());
+	CHECK_FALSE(Move({ { "assets/house.prefab", "assets/a.scene" } }).empty());
+	CHECK_FALSE(Move({ { "assets/house.prefab", "assets/nowhere/house.prefab" } }).empty());
+	CHECK_FALSE(Move({ { "assets/none.prefab", "assets/some.prefab" } }).empty());
+	CHECK_FALSE(Move({ { "assets/house.prefab", "assets/x.y" }, { "assets/a.scene", "assets/x.y" } }).empty());
+	CHECK(fs::exists(Folder / "assets/house.prefab"));
+	CHECK(Read("assets/a.scene").find("assets/house.prefab") != std::string::npos);
+}
+
+TEST_CASE_FIXTURE(FileChangeFixture, "Another file takes the place of one, but not if it would contain itself")
+{
+	Write("assets/walls/stone.png", "");
+	std::string fault;
+	REQUIRE(CarryOut(PlanChange({ { "assets/walls/brick.png", "assets/walls/stone.png" } }, false), fault));
+	CHECK(fs::exists(Folder / "assets/walls/brick.png"));
+	CHECK(Read("assets/walls/brick.material").find("\"assets/walls/stone.png\"") != std::string::npos);
+
+	// The house is in the street, and the street is in the town
+	Write("assets/street.prefab", R"({ "Prefab": "assets/house.prefab" })");
+	Write("assets/town.prefab", R"({ "Prefab": "assets/street.prefab" })");
+	CHECK_FALSE(PlanChange({ { "assets/house.prefab", "assets/town.prefab" } }, false).Fault.empty());
+}
+
+TEST_CASE_FIXTURE(FileChangeFixture, "Names of files")
+{
+	CHECK(CheckFileName("brick.v2 (old) größe").empty());
+	for (const char* name : { "", "a/b", "a\\b", "a:b", ".hidden", "end ", "con", "Com1.old" })
+		CHECK_FALSE(CheckFileName(name).empty());
+	CHECK(FindFreeName("assets/new.scene") == "assets/new.scene");
+	CHECK(FindFreeName("assets/a.scene") == "assets/a_2.scene");
+	CHECK(FindFreeName("assets/walls") == "assets/walls_2");
+}
```

---

## Step 4: The Open Scene Follows

The files are right now. In memory, everything has its old name.

### Loaded assets

`Assets` keeps everything under its ID. If we did nothing, the material would still be `cobblestones.material` in memory. You change its color, press Ctrl+S, and the old file is back.

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 #include "VizEngine/Core/Model.h"
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/Renderer/Sky.h"
+#include <functional>
 #include <map>
 #include <memory>
 #include <set>
...
 		static std::set<std::string> GetBrokenFiles();

 		/**
+		 * After files got other names (Chapter 72d). Models, textures and skies stay loaded under their new IDs.
+		 * Materials, prefabs and everything that was missing are forgotten. Load the scene again after this.
+		 * @param getNewID Gets the old ID. An empty text means that the file has other contents now, or is gone
+		 */
+		static void Rename(const std::function<std::string(const std::string& id)>& getNewID);
+
+		/**
 		 * Free what nobody uses. Until then an asset stays loaded, also without users.
 		 */
 		static void RemoveUnused();
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 		});
 	}

+	void Assets::Rename(const std::function<std::string(const std::string& id)>& getNewID)
+	{
+		// The files of these say other names now, and reading them again is fast
+		s_Materials.clear();
+		s_Prefabs.clear();
+		s_SavedMaterials.clear();
+
+		// Missing ones get a new chance, because their file may be there now
+		std::erase_if(s_Models, [](const auto& entry) { return !entry.second; });
+		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second->IsMissing(); });
+		std::erase_if(s_Textures, [](const auto& entry)
+		{
+			const auto file = s_Files.find(entry.first.first);
+			return file == s_Files.end() || file->second.IsBroken;
+		});
+		std::erase_if(s_Skies, [](const auto& entry) { return !entry.second || s_MissingSkies.contains(entry.first); });
+		s_MissingSkies.clear();
+
+		const auto rename = [&](auto& assets)
+		{
+			for (auto& [id, asset] : std::exchange(assets, {}))
+				if (const std::string other = getNewID(id); !other.empty()) assets[other] = asset;
+		};
+		rename(s_Models);
+		rename(s_Skies);
+		for (auto& [key, texture] : std::exchange(s_Textures, {}))
+			if (const std::string other = getNewID(key.first); !other.empty()) s_Textures[{ other, key.second }] = texture;
+
+		s_Files.clear();
+		for (const auto& [key, texture] : s_Textures) Watch(key.first);
+	}
+
 	void Assets::Clear()
 	{
 		s_Prefabs.clear();
```

Models, textures and skies are large. They only get a new ID, and are not loaded again. Materials and prefabs are small text files, and their text may have changed. So we forget them, and they are read again with the scene.

### The scene and its history

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 // Chapter 67e: Scene Documents — what is saved of the open scene, and what is not.

 #pragma once
+
+#include "AssetFiles.h"

 #include <VizEngine/Core/FileWatch.h>
 #include <VizEngine/Core/Prefab.h>
...
 		 */
 		bool HasFileChanged();

+		// Chapter 72d
+		/**
+		 * After files got other names, also inside of the scene file. What was not saved is still not saved.
+		 * @param path Of the scene. Empty if its own file is gone
+		 */
+		void Rename(const NewNames& names, const std::string& path);
+
 		const std::string& GetPath() const { return m_Runtime.GetScenePath(); }

 		/** Without folder and ending. */
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff
 		return m_FileText != old;
 	}

+	// Chapter 72d
+	void SceneDocument::Rename(const NewNames& names, const std::string& path)
+	{
+		m_Saved = path.empty() ? "" : ReplaceNames(m_Saved, names);
+		m_Text = ReplaceNames(m_Text, names);
+		m_Kept.clear();
+		m_ChangedMaterials.clear();  // The next Compare() finds them again
+		m_Runtime.SetScenePath(path);
+		m_WatchedPath.clear();  // Its file was written by us
+		WatchFile();
+	}
+
 	std::string SceneDocument::GetName() const
 	{
 		std::string name = m_Runtime.GetScenePath();
```

The saved text and the text of now both get the new names. So the scene is unsaved after a rename only if it was unsaved before.

The history is more difficult. A step does not contain the whole scene. It says "at letter 5210, replace these 12 letters". If a name before this place becomes longer, letter 5210 is somewhere else. We cannot repair such a step alone.

**Update `Editor/src/Core/History.h`:**

```diff

 #pragma once

+#include "AssetFiles.h"
 #include "Selection.h"

 #include <VizEngine/Core/FieldFile.h>
...
 		/** The same state again: after GoTo(), or after a new build of the game. Its text can be another one now, with new fields. */
 		void OnSceneRestored(const std::string& text, Selection& selection);

+		/**
+		 * After files got other names. The steps stay, with the new names in them, and the runtime loads the scene again (Chapter 72d).
+		 * @param path Of the scene. Empty if its own file is gone
+		 */
+		void Rename(const NewNames& names, const std::string& path);
+
 		const std::vector<HistoryStep>& GetSteps() const { return m_Steps; }
 		size_t GetDone() const { return m_Done; }  // The others are undone
 		size_t GetBytes() const;
```

**Update `Editor/src/Core/History.cpp`:**

```diff
 		m_CanAdd = false;
 	}

+	// Chapter 72d
+	void History::Rename(const NewNames& names, const std::string& path)
+	{
+		const auto renameAll = [&](HistoryStep::Texts& texts)
+		{
+			for (auto& [file, both] : std::exchange(texts, {}))
+				texts[GetNewName(file, names)] = { ReplaceNames(both.first, names), ReplaceNames(both.second, names) };
+		};
+
+		// A step knows only the piece that is different, and its place. With a longer name before it, the place is wrong.
+		// So go back to the first text, and make each step again
+		std::string old = m_Text;
+		for (size_t i = m_Done; i-- > 0;) Undo(old, m_Steps[i].Scene);
+		std::string before = ReplaceNames(old, names);
+		if (m_Done == 0) m_Text = before;
+		for (size_t i = 0; i < m_Steps.size(); i++)
+		{
+			HistoryStep& step = m_Steps[i];
+			Redo(old, step.Scene);
+			std::string after = ReplaceNames(old, names);
+			step.Scene = FindChange(before, after);
+			before = std::move(after);
+			if (i + 1 == m_Done) m_Text = before;
+			renameAll(step.Materials);
+			renameAll(step.Files);
+		}
+
+		for (auto& [file, text] : std::exchange(m_Materials, {})) m_Materials[GetNewName(file, names)] = ReplaceNames(text, names);
+		m_Path = path;
+		m_Runtime.RestoreScene(ReplaceNames(m_Seen, names), path);
+		m_IsRestoring = true;
+		m_CanAdd = false;
+	}
+
 	void History::OnSceneRestored(const std::string& text, Selection& selection)
 	{
 		if (std::exchange(m_IsRestoring, false)) selection = m_Selection;
```

So we go back to the first text, and then forward again, step by step. For each step we have the whole text before and after it. We replace the names in both, and compare them again with `FindChange()`. It sounds slow, but no scene is loaded for it, only texts.

A rename is not a step itself. Ctrl+Z takes back what you did to the scene, and leaves the files alone. Between the rename and the Ctrl+Z, another program could have changed them. If you want the old name back, rename the file again.

### What the user has set

The favorites, the angles of the pictures, the cameras of the scenes and the hidden objects are kept by path too:

**Update `Editor/src/Core/BrowserPlaces.h`:**

```diff

 #pragma once

+#include "AssetFiles.h"
 #include "AssetList.h"

 #include <filesystem>
...
 		/** Another program can delete the open folder. Then the next one above it opens. */
 		void Check(const ProjectFiles& files);

+		void Rename(const NewNames& names);  // Chapter 72d
+
 	private:
 		void Save() const;

```

**Update `Editor/src/Core/BrowserPlaces.cpp`:**

```diff
 		while (folder != "assets" && !std::binary_search(files.Folders.begin(), files.Folders.end(), folder))
 			folder = folder.starts_with("assets/") ? Editor::GetFolder(folder) : "assets";
 	}
+
+	// Chapter 72d
+	void BrowserPlaces::Rename(const NewNames& names)
+	{
+		for (auto* folders : { &m_Way, &m_Favorites })
+			for (std::string& folder : *folders) folder = GetNewName(folder, names);
+		Save();
+	}
 }
```

**Update `Editor/src/Core/Previews.h`:**

```diff
 		bool IsChanged(const std::string& id) const { return m_Angles.contains(id); }
 		void Set(const std::string& id, const StudioAngle& angle);  // Writes the file
 		void Reset(const std::string& id);
+		void Rename(const NewNames& names);  // Chapter 72d

 	private:
 		void Save() const;
```

**Update `Editor/src/Core/Previews.cpp`:**

```diff
 	{
 		if (m_Angles.erase(id) > 0)
 			Save();
+	}
+
+	// Chapter 72d
+	void PreviewAngles::Rename(const NewNames& names)
+	{
+		for (const auto& [id, angle] : std::exchange(m_Angles, {})) m_Angles[GetNewName(id, names)] = angle;
+		Save();
 	}

 	// =========================================================================
```

**Update `Editor/src/Core/Visibility.h`:**

```diff
 		void Load(const std::string& path);
 		/** After Save As. The marks stay, and belong to the new path too. */
 		void SetPath(const std::string& path);
+		/** Another scene than the open one got a new path (Chapter 72d). */
+		void Rename(const std::string& path, const std::string& newPath) const;

 		/** Once per frame, before anybody asks. */
 		void Update(const VizEngine::Scene& scene);
```

**Update `Editor/src/Core/Visibility.cpp`:**

```diff
 		if (path == m_Path) return;
 		m_Path = path;
 		Save();
+	}
+
+	// Chapter 72d
+	void Visibility::Rename(const std::string& path, const std::string& newPath) const
+	{
+		SavedMarks saved;
+		VizEngine::FieldFile before(m_File), after(m_File);
+		Describe(before, path, saved);
+		before.Read();
+		if (saved.Hidden.empty() && saved.Locked.empty()) return;
+		Describe(after, newPath, saved);
+		after.Save();
 	}

 	// At each change, so a crash loses nothing
```

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		// Chapter 67c
 		void DescribeOptions(VizEngine::FieldFile& file);
 		void SavePlace();  // Of the camera, in the scene that is open
+		/** Another scene than the open one got a new path (Chapter 72d). */
+		static void RenameScene(const std::string& path, const std::string& newPath);
 		void GoToSceneCamera(VizEngine::Scene& scene);
 		bool IsMoving() const { return m_Camera.IsMoving() || m_View->IsWaiting(); }
 		bool NeedsCursor() const { return m_IsFlying || m_IsShifting || m_IsOrbiting; }  // Chapter 71g
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		VizEngine::FieldFile file(VizEngine::Paths::GetUserFile(".cameras.json"));
 		m_Camera.DescribePlace(file, GetPlaceName(m_ScenePath));
 		file.Save();
+	}
+
+	// Chapter 72d
+	void ViewportPanel::RenameScene(const std::string& path, const std::string& newPath)
+	{
+		EditorCamera camera;
+		const glm::vec3 position = camera.Place.Position;
+		const std::filesystem::path places = VizEngine::Paths::GetUserFile(".cameras.json");
+		VizEngine::FieldFile before(places), after(places);
+		camera.DescribePlace(before, GetPlaceName(path));
+		before.Read();
+		if (camera.Place.Position == position) return;  // Nobody has moved the camera in this scene
+		camera.DescribePlace(after, GetPlaceName(newPath));
+		after.Save();
 	}

 	void ViewportPanel::GoToSceneCamera(VizEngine::Scene& scene)
```

The last two do the same: read the values of the old name, and save them under the new one.

### All together

**Update `Editor/src/SceneFiles.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Core/FileChanges.h"
 #include "Core/History.h"
 #include "Core/PlayMode.h"
 #include "Core/Recovery.h"
...
 		std::string GetSceneName() const { return m_Document.GetName(); }
 		void GoTo(size_t count);  // That many steps are done afterwards

+		// Chapter 72d
+		/**
+		 * Move files, or let everybody use another file. Not while the game plays.
+		 * @return What went wrong, or an empty text
+		 */
+		std::string ChangeFiles(const NewNames& names, bool isMove);
+
 	private:
 		enum class Popup { None, Open, SaveAs, Question, Message, Recovery, FileChange };

...
 		// Chapter 70e
 		void LookForChanges(bool hasInput, bool isBusy);
 		bool Look(bool isAction, const std::string& name = "");
+		void Follow(const NewNames& names, const std::function<bool(const std::string& file)>& isOther);  // Chapter 72d

 		SceneDocument m_Document;
 		std::string m_Title;
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 // Editor/src/SceneFiles.cpp

 #include "SceneFiles.h"
+#include "Core/AssetList.h"

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Paths.h>
...

 namespace Editor
 {
+	using VizEngine::Assets;
 	using VizEngine::Engine;

 	static VizEngine::SceneRuntime& GetRuntime() { return Engine::Get().GetSceneRuntime(); }
...
 		}
 		else
 			m_MayHaveChanged = false;
+	}
+
+	// ----- Other names (Chapter 72d) -----
+
+	std::string SceneFiles::ChangeFiles(const NewNames& names, bool isMove)
+	{
+		if (m_IsPlaying || m_History.IsRestoring()) return "The scene is still loading";
+		Look(std::exchange(m_HasAction, false));
+
+		const FileChange change = PlanChange(names, isMove);
+		std::string fault;
+		if (!CarryOut(change, fault)) return fault;
+		Follow(names, [&](const std::string& file)
+		{
+			// A model with other textures has to be loaded again. A scene with another material is still the same scene
+			const auto isUser = [&](const FileChange::Text& text) { return text.User == file; };
+			return !isMove && (names.contains(file) || (GetAssetKind(file) == AssetKind::Model && std::any_of(change.Texts.begin(), change.Texts.end(), isUser)));
+		});
+		return fault;
+	}
+
+	// The files are ready. Now what we have in memory
+	void SceneFiles::Follow(const NewNames& names, const std::function<bool(const std::string& file)>& isOther)
+	{
+		const auto getNewID = [&](const std::string& id) { return isOther(GetFile(id)) ? "" : GetNewName(id, names); };
+		const std::string path = m_Document.GetPath().empty() ? "" : getNewID(m_Document.GetPath());
+
+		// Most files are not in the open scene. Then nothing has to be loaded again
+		bool isConcerned = path != m_Document.GetPath() || ReplaceNames(m_Document.GetText(), names) != m_Document.GetText();
+		for (const Assets::Entry& entry : Assets::GetList()) isConcerned |= getNewID(entry.ID) != entry.ID;
+		if (!isConcerned) return;
+
+		const std::string materials = ReplaceNames(m_Document.GetMaterialText(), names);
+		Assets::Rename(getNewID);
+		Assets::ReadChangedMaterials(materials);  // They are in memory again now, with the values that nobody has saved
+		m_ChangedPath = GetNewName(m_ChangedPath, names);
+		m_Document.Rename(names, path);
+		m_History.Rename(names, path);  // Loads the scene before the next frame
 	}

 	// ----- What the commands do -----
```

The order in `Follow()` matters:

1. The unsaved values of materials are taken out as a text, with the names replaced.
2. `Assets::Rename()` forgets the materials.
3. `ReadChangedMaterials()` reads them again from their files, and gives them the unsaved values.
4. The document and the history replace their names, and the runtime loads the scene before the next frame.

Most renames do not touch the open scene. `isConcerned` finds that out, and then nothing is loaded.

**Update `Tests/src/FileChangeTests.cpp`:**

```diff
 // Tests/src/FileChangeTests.cpp
-// Chapter 72d: Changing Files — other names in the text of files, who uses what, and moving files.
+// Chapter 72d: Changing Files — other names in the text of files, who uses what, moving files, and the open scene.

 #include <doctest.h>

 #include <Core/AssetUsers.h>
 #include <Core/FileChanges.h>
-
+#include <Core/History.h>
+#include <Core/SceneDocument.h>
+
+#include <VizEngine/Core/Assets.h>
+#include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Core/Prefab.h>
+#include <VizEngine/Core/SceneFile.h>
+#include <VizEngine/Core/SceneRuntime.h>

 #include <filesystem>
 #include <fstream>
...
 	CHECK(FindFreeName("assets/a.scene") == "assets/a_2.scene");
 	CHECK(FindFreeName("assets/walls") == "assets/walls_2");
 }
+
+// ----- The open scene -----
+
+struct OpenSceneFixture : FileChangeFixture
+{
+	SceneRuntime Runtime;
+	entt::registry& Registry = Runtime.GetScene().GetRegistry();
+	SceneDocument Document{ Runtime };
+	Selection Selected;
+	Editor::History History{ Runtime };
+
+	OpenSceneFixture()
+	{
+		Write("assets/walls/brick.material", R"({ "roughness": 0.75 })");
+		Write("assets/walls/stone.material", R"({ "roughness": 0.25 })");
+		const entt::entity wall = Runtime.GetScene().Create("Wall");
+		Registry.emplace<Transform>(wall);
+		Registry.emplace<MeshRenderer>(wall).Surface = Assets::GetMaterial("assets/walls/brick.material");
+		REQUIRE(SaveAsPrefab(Runtime.GetScene(), wall, "assets/wall.prefab"));
+		REQUIRE(Document.Save("assets/a.scene"));
+		History.Clear(Document.GetText());
+	}
+	~OpenSceneFixture()
+	{
+		Registry.clear();
+		Assets::Clear();
+	}
+
+	entt::entity Get(const std::string& name)
+	{
+		for (const auto [entity, each] : Registry.view<Name>().each())
+			if (each.Value == name) return entity;
+		FAIL("No entity " << name);
+		return entt::null;
+	}
+	Material& GetSurface(const std::string& name) { return *Registry.get<MeshRenderer>(Get(name)).Surface; }
+
+	void Do()
+	{
+		UpdatePrefabs(Runtime.GetScene());
+		Document.Compare();
+		REQUIRE(History.Look(Document.GetText(), Selected, true));
+	}
+	void Load()
+	{
+		REQUIRE(Runtime.LoadWantedScene());
+		Document.Compare();
+		History.OnSceneRestored(Document.GetText(), Selected);
+		Assets::RemoveUnused();
+	}
+	// What SceneFiles does
+	void Rename(const NewNames& names, const std::string& path)
+	{
+		const std::string materials = Assets::WriteChangedMaterials();
+		REQUIRE(Move(names).empty());
+		Assets::Rename([&](const std::string& id) { return GetNewName(id, names); });
+		Assets::ReadChangedMaterials(ReplaceNames(materials, names));
+		Document.Rename(names, path);
+		History.Rename(names, path);
+		Load();
+	}
+};
+
+TEST_CASE_FIXTURE(OpenSceneFixture, "Unsaved work and all steps survive new names")
+{
+	const entt::entity box = Runtime.GetScene().Create("Box");
+	Registry.emplace<MeshRenderer>(box).Surface = Assets::GetMaterial("assets/walls/brick.material");
+	Do();
+	Registry.get<MeshRenderer>(Get("Box")).Surface = Assets::GetMaterial("assets/walls/stone.material");
+	Do();
+	GetSurface("Wall").Roughness = 0.9f;
+	Do();
+	History.GoTo(2);
+	Load();
+	GetSurface("Box").Roughness = 0.4f;  // This one is not saved, and "Wall" has a step forward
+	Do();
+	REQUIRE(History.GetSteps().size() == 3);
+
+	Rename({ { "assets/walls", "assets/a much longer name" }, { "assets/a.scene", "assets/b.scene" }, { "assets/wall.prefab", "assets/w.prefab" } }, "assets/b.scene");
+	CHECK(Document.GetPath() == "assets/b.scene");
+	CHECK(Document.IsSceneChanged());
+	CHECK(Document.GetChangedMaterials() == List{ "assets/a much longer name/stone.material" });
+	CHECK(GetPrefabPath(Runtime.GetScene(), Get("Wall")) == "assets/w.prefab");
+	CHECK(GetSurface("Box").Roughness == doctest::Approx(0.4f));
+	CHECK(GetSurface("Wall").Roughness == doctest::Approx(0.75f));
+	CHECK_FALSE(Document.HasFileChanged());
+
+	// One step after the other: the value, the other material, and the box
+	History.GoTo(2);
+	Load();
+	CHECK(GetSurface("Box").Roughness == doctest::Approx(0.25f));
+	CHECK(Document.GetChangedMaterials().empty());
+	History.GoTo(1);
+	Load();
+	CHECK(Assets::FindID(Registry.get<MeshRenderer>(Get("Box")).Surface) == "assets/a much longer name/brick.material");
+	History.GoTo(0);
+	Load();
+	CHECK_FALSE(Document.IsChanged());
+	CHECK(Assets::GetBrokenFiles().empty());
+	History.GoTo(3);
+	Load();
+	CHECK(GetSurface("Box").Roughness == doctest::Approx(0.4f));
+}
+
+TEST_CASE_FIXTURE(OpenSceneFixture, "The scene without its file is not saved any more")
+{
+	REQUIRE_FALSE(Document.IsChanged());
+	Document.Rename({}, "");
+	History.Rename({}, "");
+	Load();
+	CHECK(Document.GetPath().empty());
+	CHECK(Document.IsSceneChanged());
+	CHECK(Get("Wall") != entt::null);
+}
```

The test does what `Follow()` does, because `SceneFiles` needs a window. It walks through all steps after a rename, back and forth.

---

## Step 5: A New Name in the Browser

First a small thing. After our own change, the browser should not wait for the next search of the project:

**Update `Editor/src/Core/AssetList.h`:**

```diff
 	public:
 		/** Once per frame while somebody is interested. @return True if there are other files now */
 		bool Update(double time);
+		void Refresh();  // At once, after our own changes (Chapter 72d)

 		const ProjectFiles& Get() const { return m_Files; }

```

**Update `Editor/src/Core/AssetList.cpp`:**

```diff
 		if (files == m_Files) return false;
 		m_Files = std::move(files);
 		return true;
+	}
+
+	void ProjectWatch::Refresh()
+	{
+		if (m_Scan.valid()) m_Scan.get();  // It has begun before the change
+		m_Files = ListProject();
 	}

 	std::map<std::string, std::vector<std::string>> GetSubfolders(const ProjectFiles& files)
```

The name on a tile becomes a text field:

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 		std::function<void(const std::string& path)> OpenScene;
 		std::function<void(const std::vector<std::string>& ids)> AddToScene;

+		// Chapter 72d
+		std::function<void(const std::string& path, const std::string& name)> RenameFile;
+		std::function<void(const std::vector<std::string>& paths, const std::string& folder)> DrawFileMenu;
+
 		void Load() { m_Places.Load(); Pictures.Angles.Load(); }

 		/** @param canAdd False while the game plays */
...

 		/** Goes to the folder of an asset and selects it. */
 		void Show(const std::string& id);
+
+		// Chapter 72d
+		/** The last panel that the user has clicked. It stays so while a menu is open. */
+		bool HasFocus() const { return m_HasFocus; }
+
+		/** Files and folders. No parts of models, and nothing that is inside of another one. */
+		std::vector<std::string> GetSelectedFiles() const;
+		void StartRenaming(const std::string& path);
+		void Rename(const NewNames& names);  // They have other names now
+		void Refresh();
+		const ProjectFiles& GetFiles() const { return m_Watch.Get(); }

 		void DescribeOptions(VizEngine::FieldFile& file);

...
 		void TurnPicture(const AssetItem& item, const ImVec2& corner, const ImVec2& size);
 		void DrawTooltip(const AssetItem& item);  // Chapter 72c
 		void DrawMenu();
+		void DrawName(const AssetItem& item, float width);  // Chapter 72d
 		void ApplyRequests(const ImGuiMultiSelectIO& io);
 		std::vector<std::string> GetSelected(const std::string& first) const;

...
 		bool m_ShowsFolder = true;   // Open the tree down to the folder
 		bool m_CanAdd = true;
 		std::pair<std::string, std::string> m_Facts;  // About the asset in the tooltip, because reading its file takes time (Chapter 72c)
+
+		// Chapter 72d
+		bool m_HasFocus = false;
+		bool m_IsVisible = false;
+		std::string m_Renamed;       // Its name is a text field
+		std::string m_NewName;       // Without the ending, which says what the file is
+		bool m_IsRenamingNew = false;
+
 		std::function<void()> m_Next;  // After the list, because it can change it
 	};
 }
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff

 	void AssetPanel::Draw(bool& isOpen, bool canAdd, const Theme& theme)
 	{
-		if (!isOpen) return;
-		if (!ImGui::Begin(Name, &isOpen))
+		m_IsVisible = isOpen && ImGui::Begin(Name, &isOpen);
+		// A menu takes the focus, but its commands are still for this panel (Chapter 72d)
+		const ImGuiWindow* focused = ImGui::GetCurrentContext()->NavWindow;
+		if (m_IsVisible && ImGui::IsWindowFocused(ImGuiFocusedFlags_ChildWindows))
+			m_HasFocus = true;
+		else if (!m_IsVisible || (focused && !(focused->RootWindow->Flags & (ImGuiWindowFlags_Popup | ImGuiWindowFlags_MenuBar))))
+			m_HasFocus = false;
+		if (!isOpen && !m_IsVisible) return;
+		if (!m_IsVisible)
 		{
 			ImGui::End();
 			return;
...
 		{
 			if (ImGui::MenuItem(m_Places.IsFavorite(folder) ? "Remove from the Favorites" : "Add to the Favorites"))
 				m_Next = [this, folder] { m_Places.SwitchFavorite(folder); };
+			DrawFileMenu(folder == "assets" ? std::vector<std::string>() : std::vector{ folder }, folder);  // Chapter 72d
 			ImGui::EndPopup();
 		}
 		if (!isOpen) return;
...
 			for (const AssetItem& item : m_Items)
 				if (m_Selected.contains(item.ID)) visible.insert(item.ID);
 			m_Selected = std::move(visible);
+			if (std::none_of(m_Items.begin(), m_Items.end(), [this](const AssetItem& item) { return item.ID == m_Renamed; }))
+				m_Renamed.clear();
 		}

 		// A press on a file can be the begin of a drag, so the click counts when the button is up. The rectangle begins between the files
...
 		if (ImGui::IsDragDropActive())
 			flags &= ~ImGuiMultiSelectFlags_ClearOnEscape;  // It only ends the drag
 		const ImGuiMultiSelectIO* io = ImGui::BeginMultiSelect(flags, static_cast<int>(m_Selected.size()), static_cast<int>(m_Items.size()));
-		ApplyRequests(*io);
+		if (m_Renamed.empty())  // The text field gets the focus, and that is no click on another file
+			ApplyRequests(*io);
 		if (Options.Tiles)
 			DrawTiles(theme, *io);
 		else
...
 			OpenLater(item);
 		if (item.ID == m_ScrollTo)
 			ImGui::SetScrollHereY();
-		DragAssets(GetSelected(item.ID));
+		if (item.ID != m_Renamed)
+			DragAssets(GetSelected(item.ID));
 		if (ImGui::IsItemActive() && ImGui::IsDragDropActive())
 			m_Dragged = item.ID;
 	}
...
 			clipper.IncludeItemByIndex(std::min(static_cast<int>(io.RangeSrcItem), static_cast<int>(m_Items.size()) - 1));
 		Include(clipper, m_Items, m_Dragged, 1);
 		Include(clipper, m_Items, m_ScrollTo, 1);
+		Include(clipper, m_Items, m_Renamed, 1);
 		const float letter = ImGui::GetFontSize();
 		while (clipper.Step())
 		{
...
 				const float left = corner.x + (item.IsPart ? 2.4f : 1.2f) * letter;
 				ImGui::GetWindowDrawList()->AddText(ImVec2(left, corner.y), GetColor(item.Kind, theme), GetIcon(item.Kind));
 				ImGui::SetCursorScreenPos(ImVec2(left + 1.6f * letter, corner.y));
-				ImGui::TextUnformatted(FitEnd(item.Name, ImGui::GetContentRegionAvail().x).c_str());
+				if (item.ID == m_Renamed)
+					DrawName(item, -FLT_MIN);  // Chapter 72d
+				else
+					ImGui::TextUnformatted(FitEnd(item.Name, ImGui::GetContentRegionAvail().x).c_str());
 				if (ImGui::TableNextColumn())
 					ImGui::TextDisabled("%s", GetKindName(item.Kind));
 				if (ImGui::TableNextColumn())
...
 			clipper.IncludeItemByIndex(std::min(static_cast<int>(io.RangeSrcItem) / columns, rows - 1));
 		Include(clipper, m_Items, m_Dragged, columns);
 		Include(clipper, m_Items, m_ScrollTo, columns);
+		Include(clipper, m_Items, m_Renamed, columns);
 		const ImVec2 start = ImGui::GetCursorScreenPos();
 		while (clipper.Step())
 		{
...
 				const char* rest = text;
 				ImGui::GetFont()->CalcTextSizeA(letter, space, 0.0f, text, nullptr, &rest);
 				const ImVec2 place = corner + ImVec2(padding, picture + padding);
-				list->AddText(place, ImGui::GetColorU32(ImGuiCol_Text), text, rest);
-				if (*rest)
+				const bool isRenamed = item.ID == m_Renamed;  // Chapter 72d
+				if (isRenamed)
+				{
+					ImGui::SetCursorScreenPos(place);
+					DrawName(item, space);
+				}
+				if (!isRenamed)
+					list->AddText(place, ImGui::GetColorU32(ImGuiCol_Text), text, rest);
+				if (!isRenamed && *rest)
 					list->AddText(place + ImVec2(0.0f, line), ImGui::GetColorU32(ImGuiCol_Text), FitEnd(rest, space).c_str());
 				if (Options.ShowKind)
 					list->AddText(place + ImVec2(0.0f, 2.0f * line), ImGui::GetColorU32(ImGuiCol_TextDisabled), GetKindName(item.Kind));
...
 		const auto item = std::find_if(m_Items.begin(), m_Items.end(), [this](const AssetItem& each) { return each.ID == m_Main; });
 		if (item == m_Items.end() || !m_Selected.contains(m_Main))
 		{
-			ImGui::MenuItem("Nothing is selected", nullptr, false, false);
+			ImGui::TextDisabled("%s", m_Places.GetFolder().c_str());
+			DrawFileMenu({}, m_Places.GetFolder());  // Chapter 72d
 			ImGui::EndPopup();
 			return;
 		}
-
 		if (item->Kind == AssetKind::Folder || item->Kind == AssetKind::Scene)
 		{
 			if (ImGui::MenuItem("Open", nullptr, false, item->Kind == AssetKind::Folder || m_CanAdd))
...
 			m_Next = [this, id = item->ID] { Show(id); };
 		if (ImGui::MenuItem("Copy the Path"))
 			ImGui::SetClipboardText(item->ID.c_str());
+		if (const std::vector<std::string> files = GetSelectedFiles(); !files.empty())
+			DrawFileMenu(files, m_Places.GetFolder());  // Chapter 72d
 		ImGui::EndPopup();
+	}
+
+	// ----- Changing files (Chapter 72d) -----
+
+	std::vector<std::string> AssetPanel::GetSelectedFiles() const
+	{
+		std::vector<std::string> paths;
+		for (const AssetItem& item : m_Items)
+		{
+			if (item.IsPart || !m_Selected.contains(item.ID)) continue;
+			// A search can show a folder and a file in it
+			const auto isInside = [&](const std::string& other) { return item.ID.starts_with(other + "/"); };
+			if (std::none_of(m_Selected.begin(), m_Selected.end(), isInside)) paths.push_back(item.ID);
+		}
+		return paths;
+	}
+
+	void AssetPanel::StartRenaming(const std::string& path)
+	{
+		// The name could be in another folder, and a new one is not in the list yet
+		if (std::none_of(m_Items.begin(), m_Items.end(), [&](const AssetItem& item) { return item.ID == path; }))
+		{
+			Refresh();
+			Show(path);
+		}
+		const std::string name = path.substr(path.rfind('/') + 1);
+		m_Renamed = path;
+		const std::vector<std::string>& folders = m_Watch.Get().Folders;
+		m_NewName = std::binary_search(folders.begin(), folders.end(), path) ? name : name.substr(0, name.rfind('.'));
+		m_IsRenamingNew = true;
+		m_ScrollTo = path;
+	}
+
+	// The name as a text field
+	void AssetPanel::DrawName(const AssetItem& item, float width)
+	{
+		if (std::exchange(m_IsRenamingNew, false))
+			ImGui::SetKeyboardFocusHere();
+		ImGui::SetNextItemWidth(width);
+		ImGui::PushStyleVar(ImGuiStyleVar_FramePadding, ImVec2(ImGui::GetStyle().FramePadding.x, 0.0f));
+		VizEngine::Engine::Get().GetUIManager().InputText("##Name", m_NewName);
+		ImGui::PopStyleVar();
+
+		// Enter, or a click somewhere else. Escape has given back the old text already
+		if (ImGui::IsItemDeactivated())
+		{
+			const std::string ending = item.Kind == AssetKind::Folder || item.Name.find('.') == std::string::npos ? "" : item.Name.substr(item.Name.rfind('.'));
+			if (const std::string name = m_NewName + ending; name != item.Name)
+				m_Next = [this, path = item.ID, name] { RenameFile(path, name); };
+			m_Renamed.clear();
+		}
+	}
+
+	void AssetPanel::Rename(const NewNames& names)
+	{
+		m_Places.Rename(names);
+		Pictures.Angles.Rename(names);
+		for (const std::string& id : std::exchange(m_Selected, {})) m_Selected.insert(GetNewName(id, names));
+		for (const std::string& id : std::exchange(m_Query.Open, {})) m_Query.Open.insert(GetNewName(id, names));
+		m_Main = m_ScrollTo = GetNewName(m_Main, names);
+	}
+
+	void AssetPanel::Refresh()
+	{
+		m_Watch.Refresh();
+		m_Subfolders = GetSubfolders(m_Watch.Get());
+		m_IsListOld = true;
 	}

 	void AssetPanel::DescribeOptions(VizEngine::FieldFile& file)
```

The ending is not in the text field. It says what the file is, and `lamp.prefab` with the name `lamp.png` would be nothing at all.

A text field takes the focus of the keyboard. For the list, this looks as if you had moved to another item with the arrow keys, and it would drop the selection. So the list does not listen while you type.

### Who gets the key?

F2 renames an entity since **Chapter 69b**. Now it should rename a file too. Which one do you mean? The one in the panel where you clicked last. That is `m_HasFocus`. A menu takes the focus while it is open, but it does not change what you mean, so it does not count.

`RunShortcuts()` knows nothing about panels, and should not. Instead, we wrap the command: it looks at the focus, and calls the old function or the new one.

**Create `Editor/src/FileCommands.h`:**

```cpp
// Editor/src/FileCommands.h
// Chapter 72d: Changing Files — what the user can do with files, and the questions before it.

#pragma once

#include "Core/AssetUsers.h"
#include "Core/FileChanges.h"
#include "Core/Theme.h"
#include "Core/Visibility.h"
#include "Panels/AssetPanel.h"
#include "Panels/ViewportPanel.h"
#include "SceneFiles.h"

#include <set>
#include <string>
#include <vector>

namespace Editor
{
	struct FileOptions
	{
		bool Ask = true;       // Before other files are written
		bool ShowCode = true;  // Lines of the game that name the file
	};

	class FileCommands
	{
	public:
		FileOptions Options;

		FileCommands(SceneFiles& scenes, AssetPanel& assets, const Visibility& visibility);

		/** The commands Rename and Duplicate of the menu Edit belong to the files while their panel has the focus. */
		void ShareCommands(std::vector<Command>& commands);

		/** The questions. Call it in each frame. */
		void Draw(bool canChange, const Theme& theme);

		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		void NewFolder(const std::string& folder);
		void Duplicate(const std::vector<std::string>& paths);
		void Rename(const std::string& path, const std::string& name);

		std::string GetKeys(const std::string& command) const;
		void DrawMenu(const std::vector<std::string>& paths, const std::string& folder);
		void DrawQuestion(const Theme& theme);
		void DrawList(const std::set<std::string>& users, const std::vector<CodeLine>& code, const Theme& theme);

		void Ask(const NewNames& names);
		void Change(const NewNames& names, bool isMove);
		void Follow(const NewNames& names);

		SceneFiles& m_Scenes;
		AssetPanel& m_Assets;
		const Visibility& m_Visibility;
		const std::vector<Command>* m_Commands = nullptr;  // For the keys in the menu
		bool m_CanChange = true;

		// The question.
		enum class Question { None, Rename };
		Question m_Question = Question::None;
		bool m_IsNew = false;
		NewNames m_Names;
		std::set<std::string> m_Users;
		std::vector<CodeLine> m_Code;
	};
}
```

**Create `Editor/src/FileCommands.cpp`:**

```cpp
// Editor/src/FileCommands.cpp

#include "FileCommands.h"
#include "Panels/AssetDrag.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Log.h>

#include <imgui.h>

#include <algorithm>
#include <filesystem>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static std::string GetName(const std::string& path) { return path.substr(path.rfind('/') + 1); }

	FileCommands::FileCommands(SceneFiles& scenes, AssetPanel& assets, const Visibility& visibility)
		: m_Scenes(scenes), m_Assets(assets), m_Visibility(visibility)
	{
		m_Assets.RenameFile = [this](const std::string& path, const std::string& name) { Rename(path, name); };
		m_Assets.DrawFileMenu = [this](const std::vector<std::string>& paths, const std::string& folder) { DrawMenu(paths, folder); };
	}

	void FileCommands::ShareCommands(std::vector<Command>& commands)
	{
		m_Commands = &commands;
		const auto share = [&](const std::string& name, std::function<void(const std::vector<std::string>&)> run, bool isForOne)
		{
			const auto command = std::find_if(commands.begin(), commands.end(), [&](const Command& each) { return each.Menu == "Edit" && each.Name == name; });
			command->Run = [this, run, other = command->Run] { if (m_Assets.HasFocus()) run(m_Assets.GetSelectedFiles()); else other(); };
			command->IsPossible = [this, isForOne, other = command->IsPossible]
			{
				if (!m_Assets.HasFocus()) return !other || other();
				const size_t count = m_Assets.GetSelectedFiles().size();
				return m_CanChange && count > 0 && (count == 1 || !isForOne);
			};
			command->Label = [this, name]
			{
				if (!m_Assets.HasFocus()) return name;
				const std::vector<std::string> paths = m_Assets.GetSelectedFiles();
				return paths.empty() ? name : name + " " + (paths.size() == 1 ? GetName(paths.front()) : std::to_string(paths.size()) + " files");
			};
		};
		share("Rename", [this](const auto& paths) { m_Assets.StartRenaming(paths.front()); }, true);
		share("Duplicate", [this](const auto& paths) { Duplicate(paths); }, false);
	}

```

The label changes too. The menu *Edit* says "Rename lamp.prefab" while the browser has the focus. So you can see what will happen.

**Continue `Editor/src/FileCommands.cpp`:**

```cpp
	// ----- What the user can do -----

	void FileCommands::NewFolder(const std::string& folder)
	{
		const std::string path = FindFreeName(folder + "/new folder");
		std::error_code error;
		if (!fs::create_directory(Paths::Resolve(path), error))
		{
			m_Scenes.ShowMessage(path + " cannot be created: " + error.message());
			return;
		}
		m_Assets.StartRenaming(path);
	}

	void FileCommands::Duplicate(const std::vector<std::string>& paths)
	{
		std::string last;
		for (const std::string& path : paths)
		{
			const std::string other = FindFreeName(path);
			std::error_code error;
			fs::copy(Paths::Resolve(path), Paths::Resolve(other), fs::copy_options::recursive, error);
			if (error) m_Scenes.ShowMessage(path + " cannot be copied: " + error.message());
			else last = other;
		}
		if (last.empty()) return;
		m_Assets.Refresh();
		m_Assets.Show(last);
	}

	void FileCommands::Rename(const std::string& path, const std::string& name)
	{
		if (const std::string fault = CheckFileName(name); !fault.empty())
			m_Scenes.ShowMessage("\"" + name + "\" cannot be a name. " + fault + ".");
		else
			Ask({ { path, GetFolder(path) + "/" + name } });
	}

	// Only if other files have to be written
	void FileCommands::Ask(const NewNames& names)
	{
		const FileChange change = PlanChange(names, true);
		if (!change.Fault.empty())
		{
			m_Scenes.ShowMessage(change.Fault + ".");
			return;
		}
		m_Names = names;
		m_Users.clear();
		for (const FileChange::Text& text : change.Texts) m_Users.insert(text.User);
		m_Code.clear();
		const ProjectUses uses = UserSearch().Look(ListProject(), {});
		for (const auto& [path, other] : names)
			for (const CodeLine& line : uses.GetCode(path)) m_Code.push_back(line);

		if (Options.Ask && (!m_Users.empty() || !m_Code.empty()))
		{
			m_Question = Question::Rename;
			m_IsNew = true;
			return;
		}
		for (const CodeLine& line : m_Code)
			VP_WARN("{}:{} still uses the old name", line.File, line.Line);
		Change(names, true);
	}

	// ----- After the question -----

	void FileCommands::Change(const NewNames& names, bool isMove)
	{
		const std::string fault = m_Scenes.ChangeFiles(names, isMove);
		if (!fault.empty()) m_Scenes.ShowMessage(fault);
		if (isMove) Follow(names);
		m_Assets.Refresh();
	}

	// What the user has set for a file belongs to its new name
	void FileCommands::Follow(const NewNames& names)
	{
		std::error_code error;
		NewNames done;  // Without those that could not be moved
		for (const auto& [path, other] : names)
			if (fs::exists(Paths::Resolve(other), error)) done[path] = other;
		for (const std::string& path : m_Assets.GetFiles().Files)
		{
			const std::string other = GetNewName(path, done);
			if (other == path || GetAssetKind(path) != AssetKind::Scene) continue;
			ViewportPanel::RenameScene(path, other);
			m_Visibility.Rename(path, other);
		}
		m_Assets.Rename(done);
	}

```

`Ask()` makes a plan, but only to show it. After your answer, `ChangeFiles()` makes a new one. Between the two, you could have gone for lunch, and somebody else could have changed the files.

**Continue `Editor/src/FileCommands.cpp`:**

```cpp
	// ----- What the user sees -----

	// The user can change them
	std::string FileCommands::GetKeys(const std::string& name) const
	{
		const auto command = std::find_if(m_Commands->begin(), m_Commands->end(), [&](const Command& each) { return each.Menu == "Edit" && each.Name == name; });
		return command != m_Commands->end() ? command->Keys : "";
	}

	void FileCommands::DrawMenu(const std::vector<std::string>& paths, const std::string& folder)
	{
		ImGui::Separator();
		if (ImGui::MenuItem("New Folder", nullptr, false, m_CanChange)) NewFolder(folder);
		if (!paths.empty())
		{
			if (ImGui::MenuItem("Rename", GetKeys("Rename").c_str(), false, m_CanChange && paths.size() == 1)) m_Assets.StartRenaming(paths.front());
			if (ImGui::MenuItem("Duplicate", GetKeys("Duplicate").c_str(), false, m_CanChange)) Duplicate(paths);
		}
	}

	void FileCommands::Draw(bool canChange, const Theme& theme)
	{
		m_CanChange = canChange;
		DrawQuestion(theme);
	}

	void FileCommands::DrawList(const std::set<std::string>& users, const std::vector<CodeLine>& code, const Theme& theme)
	{
		const size_t lines = std::clamp<size_t>(users.size() + code.size(), 1, 10);
		const float height = static_cast<float>(lines) * ImGui::GetTextLineHeightWithSpacing() + 2.0f * ImGui::GetStyle().WindowPadding.y;
		if (ImGui::BeginChild("Users", ImVec2(34.0f * ImGui::GetFontSize(), height), ImGuiChildFlags_Borders))
		{
			for (const std::string& user : users)
			{
				ImGui::TextDisabled("%s", GetIcon(GetAssetKind(user)));
				ImGui::SameLine(2.0f * ImGui::GetFontSize());
				ImGui::TextUnformatted(user.c_str());
			}
			for (const CodeLine& line : code)
				ImGui::TextColored(ImVec4(theme.Warning.r, theme.Warning.g, theme.Warning.b, 1.0f), "%s:%d", line.File.c_str(), line.Line);
		}
		ImGui::EndChild();
	}

	void FileCommands::DrawQuestion(const Theme& theme)
	{
		if (m_Question == Question::None) return;
		const char* title = "Change other files?";
		if (std::exchange(m_IsNew, false)) ImGui::OpenPopup(title);
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		if (!ImGui::BeginPopupModal(title, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings))
		{
			m_Question = Question::None;
			return;
		}
		const ImVec4 warning(theme.Warning.r, theme.Warning.g, theme.Warning.b, 1.0f);
		const std::vector<CodeLine> code = Options.ShowCode ? m_Code : std::vector<CodeLine>();
		if (m_Names.size() == 1)
			ImGui::Text("%s\nbecomes %s", m_Names.begin()->first.c_str(), m_Names.begin()->second.c_str());
		else
			ImGui::Text("%zu files and folders move to %s", m_Names.size(), GetFolder(m_Names.begin()->second).c_str());
		if (!m_Users.empty() || !code.empty())
		{
			ImGui::TextUnformatted("These files get the new name inside. Undo does not take that back.");
			DrawList(m_Users, code, theme);
		}
		if (!code.empty())
			ImGui::TextColored(warning, "The editor does not change code. You have to do that.");

		ImGui::Spacing();

		bool isQuiet = !Options.Ask;
		if (ImGui::Checkbox("Do not ask again", &isQuiet)) Options.Ask = !isQuiet;
		const bool isDone = ImGui::Button("Change All")
			|| (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && ImGui::IsWindowFocused()
				&& !ImGui::IsWindowAppearing() && !ImGui::IsAnyItemFocused());  // Not the Enter that ended the name, and not that of another button
		ImGui::SetItemDefaultFocus();
		ImGui::SameLine();
		const bool isCancelled = ImGui::Button("Cancel") || (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && ImGui::IsWindowFocused());
		if (isDone || isCancelled) ImGui::CloseCurrentPopup();
		ImGui::EndPopup();

		if (isDone) Change(m_Names, true);
	}

	void FileCommands::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Changing Files", Options)
			.Field("Ask Before Changing Other Files", &FileOptions::Ask).Help("When you rename or move a file that others name")
			.Field("Look into the Code", &FileOptions::ShowCode).Help("Show lines of the game that name the file");
	}
}
```

Look at the condition of the button "Change All". You type a name and press Enter. In the same frame, the text field ends and the question appears. The key is still pressed in this frame, so the question would answer itself. `IsWindowAppearing()` prevents that. The messages of the editor have the same problem:

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 		else if (m_Popup == Popup::None && WaitsForAnswer())
 			Show(Popup::FileChange);

-		static const char* const titles[] = { "", "Open Scene", "Save Scene As", "Save the changes?", "Scene", "Bring back your work?", "The file has changed" };
+		static const char* const titles[] = { "", "Open Scene", "Save Scene As", "Save the changes?", "Message", "Bring back your work?", "The file has changed" };
 		const Popup popup = m_Popup;
 		const char* title = titles[static_cast<int>(popup)];

...
 		ImGui::TextUnformatted(m_Message.c_str());
 		ImGui::PopTextWrapPos();
 		ImGui::Spacing();
-		if (ImGui::Button("OK") || ImGui::IsKeyPressed(ImGuiKey_Enter, false))
+		// The Enter that opened the message does not close it (Chapter 72d)
+		if (ImGui::Button("OK") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsWindowAppearing()))
 			m_Popup = Popup::None;
 	}

```

Until now, a message only came after a click. The title was "Scene", but messages can be about any file now.

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/Selection.h"
 #include "Core/Visibility.h"
 #include "EntityCommands.h"
+#include "FileCommands.h"
 #include "Layouts.h"
 #include "Panels/AssetPanel.h"
 #include "Panels/ConsolePanel.h"
...
 		void ConnectAssets();
 		void ShowAsset(const std::string& id);
 		AssetPanel m_Assets;
+		FileCommands m_FileCommands{ m_SceneFiles, m_Assets, m_Visibility };  // Chapter 72d

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [this] { m_WantsQuit = true; Engine::Get().Quit(); } });
 		m_Entities.AddCommands(m_Commands);
+		m_FileCommands.ShareCommands(m_Commands);  // Chapter 72d
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
 		AddTools();  // Chapter 71d
 		AddPlayCommands();  // Chapter 71f
...
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
 		m_Assets.DescribeOptions(m_File);  // Chapter 72
+		m_FileCommands.DescribeOptions(m_File);  // Chapter 72d
 		m_Console.DescribeOptions(m_File);
 		m_Idle.DescribeOptions(m_File);
 		m_Preferences.AddKeys(m_File, m_Commands);
...
 		m_Viewport.Draw(show(ViewportPanel::Name, m_Open.Viewport), m_Whole == ViewportPanel::Name, scene, m_Selection, m_Visibility, m_Commands, theme);
 		m_Game.Draw(show(GamePanel::Name, m_Open.Game), m_Play.IsPlaying(), m_Whole == GamePanel::Name, GetKeys("Free the Mouse"), m_Viewport.Options);
 		m_Assets.Draw(show(AssetPanel::Name, m_Open.Assets), !m_Play.IsActive(), theme);  // Chapter 72
+		m_FileCommands.Draw(!m_Play.IsActive(), theme);  // Chapter 72d
 		m_Console.Draw(show(ConsolePanel::Name, m_Open.Console), m_Appearance);
 		m_History.Draw(show(HistoryPanel::Name, m_Open.History), m_SceneFiles);
 		m_Statistics.Draw(show(StatisticsPanel::Name, m_Open.Statistics), scene, m_Viewport.GetView(), m_Visibility, m_Selection.GetEntities(scene));  // Chapter 71c
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Appearance.h
     src/EntityCommands.cpp
     src/EntityCommands.h
+    src/FileCommands.cpp
+    src/FileCommands.h
     src/Layouts.cpp
     src/Layouts.h
     src/SceneFiles.cpp
```

Build it now. Rename a material that is in the open scene, and press Ctrl+S after it.

---

## Step 6: Moving Files

To move a file is to rename it with another folder. The plan does not even notice the difference. What is missing is the mouse. Files can already be dragged out of the browser since **Chapter 72**. Now folders take them:

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff

 		// Chapter 72d
 		std::function<void(const std::string& path, const std::string& name)> RenameFile;
+		std::function<void(const std::vector<std::string>& paths, const std::string& folder)> MoveFiles;
 		std::function<void(const std::vector<std::string>& paths, const std::string& folder)> DrawFileMenu;

 		void Load() { m_Places.Load(); Pictures.Angles.Load(); }
...
 		void DrawTooltip(const AssetItem& item);  // Chapter 72c
 		void DrawMenu();
 		void DrawName(const AssetItem& item, float width);  // Chapter 72d
+		void TakeFiles(const std::string& folder);
 		void ApplyRequests(const ImGuiMultiSelectIO& io);
 		std::vector<std::string> GetSelected(const std::string& first) const;

```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 			ImGui::SameLine(0.0f, 0.0f);
 			if (ImGui::Button((path.substr(path.rfind('/') + 1) + "##" + path).c_str()))
 				m_Next = [this, path] { Go(path); };
+			TakeFiles(path);  // Chapter 72d
 			if (end == std::string::npos) break;
 			ImGui::SameLine(0.0f, 0.0f);
 			ImGui::TextUnformatted(">");
...
 		const bool isOpen = ImGui::TreeNodeEx(folder.c_str(), flags, "%s  %s", Icons::Folder, folder.substr(folder.rfind('/') + 1).c_str());
 		if (ImGui::IsItemClicked() && !ImGui::IsItemToggledOpen())
 			m_Next = [this, folder] { Go(folder); };
+		TakeFiles(folder);  // Chapter 72d
 		if (m_ShowsFolder && folder == current)
 			ImGui::SetScrollHereY();
 		if (ImGui::BeginPopupContextItem())
...
 		}
 	}

-	// Without folders and files that the engine does not know, because nobody can use them
+	// Whoever gets them takes what fits. Only a folder takes everything (Chapter 72d)
 	std::vector<std::string> AssetPanel::GetSelected(const std::string& first) const
 	{
-		const auto isAsset = [](const AssetItem& item) { return item.Kind != AssetKind::Folder && item.Kind != AssetKind::Other; };
 		std::vector<std::string> ids;
 		for (const AssetItem& item : m_Items)
 		{
-			if (!isAsset(item) || (item.ID != first && !(m_Selected.contains(first) && m_Selected.contains(item.ID)))) continue;
+			if (item.ID != first && !(m_Selected.contains(first) && m_Selected.contains(item.ID))) continue;
 			ids.insert(item.ID == first ? ids.begin() : ids.end(), item.ID);
 		}
 		return ids;
...
 			ImGui::SetScrollHereY();
 		if (item.ID != m_Renamed)
 			DragAssets(GetSelected(item.ID));
+		if (item.Kind == AssetKind::Folder)
+			TakeFiles(item.ID);  // Chapter 72d
 		if (ImGui::IsItemActive() && ImGui::IsDragDropActive())
 			m_Dragged = item.ID;
 	}
...
 		}
 	}

+	// The last item is a folder, and files can be dropped on it
+	void AssetPanel::TakeFiles(const std::string& folder)
+	{
+		std::vector<std::string> paths = GetDraggedAssets();
+		std::erase_if(paths, [&](const std::string& path) { return GetFile(path) != path || path == folder || GetFolder(path) == folder || !path.starts_with("assets/"); });
+		if (paths.empty() || !ImGui::BeginDragDropTarget()) return;
+		if (const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(AssetPayload, ImGuiDragDropFlags_AcceptBeforeDelivery))
+		{
+			if (!m_CanAdd)
+				ShowDropFault(NoAssetsInGame);
+			else if (payload->IsDelivery())
+				m_Next = [this, paths, folder] { MoveFiles(paths, folder); };
+		}
+		ImGui::EndDragDropTarget();
+	}
+
 	void AssetPanel::Rename(const NewNames& names)
 	{
 		m_Places.Rename(names);
```

There are three places for a file: a folder among the tiles, a folder in the tree, and a folder in the way on top. All three call `TakeFiles()` for the last item.

Until now, `GetSelected()` left out folders and unknown files, because the viewport cannot use them. But you want to move them. They are part of the drag now, and whoever receives it takes what fits.

**Update `Editor/src/FileCommands.h`:**

```diff
 		void NewFolder(const std::string& folder);
 		void Duplicate(const std::vector<std::string>& paths);
 		void Rename(const std::string& path, const std::string& name);
+		void Move(const std::vector<std::string>& paths, const std::string& folder);

 		std::string GetKeys(const std::string& command) const;
 		void DrawMenu(const std::vector<std::string>& paths, const std::string& folder);
```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 		: m_Scenes(scenes), m_Assets(assets), m_Visibility(visibility)
 	{
 		m_Assets.RenameFile = [this](const std::string& path, const std::string& name) { Rename(path, name); };
+		m_Assets.MoveFiles = [this](const std::vector<std::string>& paths, const std::string& folder) { Move(paths, folder); };
 		m_Assets.DrawFileMenu = [this](const std::vector<std::string>& paths, const std::string& folder) { DrawMenu(paths, folder); };
 	}

...
 			Ask({ { path, GetFolder(path) + "/" + name } });
 	}

+	void FileCommands::Move(const std::vector<std::string>& paths, const std::string& folder)
+	{
+		NewNames names;
+		for (const std::string& path : paths)
+			if (GetFolder(path) != folder) names[path] = folder + "/" + GetName(path);
+		if (!names.empty()) Ask(names);
+	}
+
 	// Only if other files have to be written
 	void FileCommands::Ask(const NewNames& names)
 	{
```

Several files are one change with several names. So each scene is read and written only once, and the question comes only once.

---

## Step 7: Into the Trash

A deleted file should not be gone. Undo cannot bring it back, so we use what the system has for it:

**Create `Editor/src/Core/Trash.h`:**

```cpp
// Editor/src/Core/Trash.h
// Chapter 72d: Changing Files — a file that somebody deletes can still be found in the trash of the system.

#pragma once

#include <filesystem>

namespace Editor
{
	/** Also for a folder with everything inside. @return False if the file is still in its place */
	bool MoveToTrash(const std::filesystem::path& path);
}
```

**Create `Editor/src/Core/Trash.cpp`:**

```cpp
// Editor/src/Core/Trash.cpp

#include "Trash.h"

#include <VizEngine/Core/Paths.h>

#ifdef _WIN32
	#include <windows.h>
	#include <shellapi.h>
#else
	#include <cctype>
	#include <cstdlib>
	#include <ctime>
	#include <fstream>
	#include <string>
#endif

namespace fs = std::filesystem;

namespace Editor
{
#ifdef _WIN32
	bool MoveToTrash(const fs::path& path)
	{
		// A list of paths, so another zero comes after the last one
		std::wstring paths = fs::path(path).make_preferred().wstring();
		paths.push_back(L'\0');
		SHFILEOPSTRUCTW operation = {};
		operation.wFunc = FO_DELETE;
		operation.pFrom = paths.c_str();
		operation.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_NOERRORUI | FOF_SILENT;
		return SHFileOperationW(&operation) == 0 && !operation.fAnyOperationsAborted;
	}
#else
	using VizEngine::Paths;

	// As in an address: everything except for these letters becomes %20 and so on
	static std::string Encode(const std::string& path)
	{
		static constexpr const char* digits = "0123456789ABCDEF";
		std::string text;
		for (const char letter : path)
		{
			const unsigned char byte = static_cast<unsigned char>(letter);
			if (byte < 128 && (std::isalnum(byte) || std::string("/-_.~").find(letter) != std::string::npos)) text += letter;
			else text += { '%', digits[byte / 16], digits[byte % 16] };
		}
		return text;
	}

	// The trash of all desktops on Linux: https://specifications.freedesktop.org/trash-spec/latest/
	bool MoveToTrash(const fs::path& path)
	{
		const char* data = std::getenv("XDG_DATA_HOME");
		const char* home = std::getenv("HOME");
		if (!(data && *data) && !(home && *home)) return false;
		const fs::path trash = (data && *data ? fs::path(data) : fs::path(home) / ".local/share") / "Trash";
		std::error_code error;
		if (!fs::exists(fs::symlink_status(path, error))) return true;
		fs::create_directories(trash / "files", error);
		fs::create_directories(trash / "info", error);

		// Two files can have the same name, so the second one gets a number
		std::string name = Paths::ToUtf8(path.filename());
		for (int i = 2; fs::exists(trash / "files" / name, error) || fs::exists(trash / "info" / (name + ".trashinfo"), error); i++)
			name = Paths::ToUtf8(path.stem()) + "." + std::to_string(i) + Paths::ToUtf8(path.extension());

		// This text tells the file manager where the file was. It has to be there first
		const fs::path info = trash / "info" / (name + ".trashinfo");
		const std::time_t now = std::time(nullptr);
		char date[32] = "";
		std::strftime(date, sizeof(date), "%Y-%m-%dT%H:%M:%S", std::localtime(&now));
		std::ofstream(info) << "[Trash Info]\nPath=" << Encode(Paths::ToUtf8(fs::absolute(path, error))) << "\nDeletionDate=" << date << "\n";

		fs::rename(path, trash / "files" / name, error);
		if (error)
		{
			// The trash is on another drive
			error.clear();
			fs::copy(path, trash / "files" / name, fs::copy_options::recursive | fs::copy_options::copy_symlinks, error);
			if (!error)
			{
				fs::remove_all(path, error);
				return !error;
			}
			std::error_code ignored;
			fs::remove_all(trash / "files" / name, ignored);  // Not half of a folder
		}
		if (!error) return true;
		fs::remove(info, error);
		return false;
	}
#endif
}
```

On Windows, one function does everything. On Linux, all desktops follow the same standard. The trash is a folder with two folders in it. The file goes into `files`, and a small text goes into `info`, with the old path and the time. The file manager uses it for "Restore".

If the trash is on another drive, `rename()` fails, and we copy the file instead. If the copy fails as well, the file stays where it is, and you get a message. We never delete without the trash.

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 		 */
 		void Rename(const NewNames& names, const std::string& path);

+		/** The scene and the materials, if they are different from their files. By path, or "New Scene". */
+		std::map<std::string, std::string> GetUnsaved() const;
+
 		const std::string& GetPath() const { return m_Runtime.GetScenePath(); }

 		/** Without folder and ending. */
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff
 		WatchFile();
 	}

+	std::map<std::string, std::string> SceneDocument::GetUnsaved() const
+	{
+		std::map<std::string, std::string> texts;
+		if (m_IsChanged) texts[GetPath().empty() ? "New Scene" : GetPath()] = m_Text;
+		if (m_ChangedMaterials.empty()) return texts;
+		const std::map<std::string, std::string> materials = Assets::GetMaterialTexts();
+		for (const std::string& path : m_ChangedMaterials)
+			if (const auto text = materials.find(path); text != materials.end()) texts[path] = text->second;
+		return texts;
+	}
+
 	std::string SceneDocument::GetName() const
 	{
 		std::string name = m_Runtime.GetScenePath();
```

**Update `Editor/src/SceneFiles.h`:**

```diff
 		 * @return What went wrong, or an empty text
 		 */
 		std::string ChangeFiles(const NewNames& names, bool isMove);
+		/** Into the trash. @param others Who takes their place, if somebody does */
+		std::string DeleteFiles(const std::vector<std::string>& paths, const NewNames& others);
+		std::map<std::string, std::string> GetUnsaved() const { return m_Document.GetUnsaved(); }

 	private:
 		enum class Popup { None, Open, SaveAs, Question, Message, Recovery, FileChange };
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff

 #include "SceneFiles.h"
 #include "Core/AssetList.h"
+#include "Core/Trash.h"

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Paths.h>
...
 			// A model with other textures has to be loaded again. A scene with another material is still the same scene
 			const auto isUser = [&](const FileChange::Text& text) { return text.User == file; };
 			return !isMove && (names.contains(file) || (GetAssetKind(file) == AssetKind::Model && std::any_of(change.Texts.begin(), change.Texts.end(), isUser)));
+		});
+		return fault;
+	}
+
+	std::string SceneFiles::DeleteFiles(const std::vector<std::string>& paths, const NewNames& others)
+	{
+		if (m_IsPlaying || m_History.IsRestoring()) return "The scene is still loading";
+		Look(std::exchange(m_HasAction, false));
+
+		// First the files. If the trash does not take them, nobody has changed
+		const FileChange change = PlanChange(others, false);
+		if (!change.Fault.empty()) return change.Fault;
+		std::vector<std::string> gone;
+		std::string fault;
+		for (const std::string& path : paths)
+		{
+			if (MoveToTrash(VizEngine::Paths::Resolve(path))) gone.push_back(path);
+			else fault = path + " cannot be moved into the trash. It is still there.";
+		}
+		if (gone.empty()) return fault;
+		if (fault.empty()) CarryOut(change, fault);
+		Follow(others, [&](const std::string& file)
+		{
+			return std::any_of(gone.begin(), gone.end(), [&](const std::string& path) { return file == path || file.starts_with(path + "/"); });
 		});
 		return fault;
 	}
```

Here the files go first, and the texts change after that. If the trash does not take the file, nobody has got another one in its place.

What if you delete the scene that is open? `Follow()` gets an empty path for it. The scene stays as it is, without a file, like a new one that nobody has saved. You can save it again under any name.

**Update `Editor/src/FileCommands.h`:**

```diff
 #include "Core/Theme.h"
 #include "Core/Visibility.h"
 #include "Panels/AssetPanel.h"
+#include "Panels/Picker.h"
 #include "Panels/ViewportPanel.h"
 #include "SceneFiles.h"

...

 		FileCommands(SceneFiles& scenes, AssetPanel& assets, const Visibility& visibility);

-		/** The commands Rename and Duplicate of the menu Edit belong to the files while their panel has the focus. */
+		/** The commands Rename, Duplicate and Delete of the menu Edit belong to the files while their panel has the focus. */
 		void ShareCommands(std::vector<Command>& commands);

 		/** The questions. Call it in each frame. */
...
 		void Duplicate(const std::vector<std::string>& paths);
 		void Rename(const std::string& path, const std::string& name);
 		void Move(const std::vector<std::string>& paths, const std::string& folder);
+		void Delete(const std::vector<std::string>& paths);

 		std::string GetKeys(const std::string& command) const;
 		void DrawMenu(const std::vector<std::string>& paths, const std::string& folder);
...

 		void Ask(const NewNames& names);
 		void Change(const NewNames& names, bool isMove);
+		void DeleteNow();
 		void Follow(const NewNames& names);

 		SceneFiles& m_Scenes;
...
 		bool m_CanChange = true;

 		// The question.
-		enum class Question { None, Rename };
+		enum class Question { None, Rename, Delete };
 		Question m_Question = Question::None;
 		bool m_IsNew = false;
 		NewNames m_Names;
+		std::vector<std::string> m_Deleted;
 		std::set<std::string> m_Users;
 		std::vector<CodeLine> m_Code;
+		std::string m_Other;   // Takes the place of the deleted one
+		std::string m_Fault;
+		Picker m_Picker;
 	};
 }
```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 		};
 		share("Rename", [this](const auto& paths) { m_Assets.StartRenaming(paths.front()); }, true);
 		share("Duplicate", [this](const auto& paths) { Duplicate(paths); }, false);
+		share("Delete", [this](const auto& paths) { Delete(paths); }, false);
 	}

 	// ----- What the user can do -----
...
 		Change(names, true);
 	}

+	void FileCommands::Delete(const std::vector<std::string>& paths)
+	{
+		m_Question = Question::Delete;
+		m_IsNew = true;
+		m_Deleted = paths;
+		m_Other.clear();
+		m_Fault.clear();
+
+		// The answer of the thread can be a second old
+		const ProjectUses uses = UserSearch().Look(ListProject(), m_Scenes.GetUnsaved());
+		m_Users.clear();
+		m_Code.clear();
+		const auto isDeleted = [&](const std::string& user) { return std::any_of(paths.begin(), paths.end(), [&](const std::string& path) { return user == path || user.starts_with(path + "/"); }); };
+		for (const std::string& path : paths)
+		{
+			for (const std::string& user : uses.GetUsers(path))
+				if (!isDeleted(user)) m_Users.insert(user);
+			for (const CodeLine& line : uses.GetCode(path)) m_Code.push_back(line);
+		}
+	}
+
 	// ----- After the question -----

 	void FileCommands::Change(const NewNames& names, bool isMove)
...
 		const std::string fault = m_Scenes.ChangeFiles(names, isMove);
 		if (!fault.empty()) m_Scenes.ShowMessage(fault);
 		if (isMove) Follow(names);
+		m_Assets.Refresh();
+	}
+
+	void FileCommands::DeleteNow()
+	{
+		const NewNames others = m_Other.empty() ? NewNames() : NewNames{ { m_Deleted.front(), m_Other } };
+		if (const std::string fault = m_Scenes.DeleteFiles(m_Deleted, others); !fault.empty()) m_Scenes.ShowMessage(fault);
 		m_Assets.Refresh();
 	}

...
 		{
 			if (ImGui::MenuItem("Rename", GetKeys("Rename").c_str(), false, m_CanChange && paths.size() == 1)) m_Assets.StartRenaming(paths.front());
 			if (ImGui::MenuItem("Duplicate", GetKeys("Duplicate").c_str(), false, m_CanChange)) Duplicate(paths);
+			if (ImGui::MenuItem("Delete", GetKeys("Delete").c_str(), false, m_CanChange)) Delete(paths);
 		}
 	}

...
 	void FileCommands::DrawQuestion(const Theme& theme)
 	{
 		if (m_Question == Question::None) return;
-		const char* title = "Change other files?";
+		// The question about entities is called "Delete?", and popups with the same title are one popup
+		const char* title = m_Question == Question::Rename ? "Change other files?" : "Move into the trash?";
 		if (std::exchange(m_IsNew, false)) ImGui::OpenPopup(title);
 		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
 		if (!ImGui::BeginPopupModal(title, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings))
...
 		}
 		const ImVec4 warning(theme.Warning.r, theme.Warning.g, theme.Warning.b, 1.0f);
 		const std::vector<CodeLine> code = Options.ShowCode ? m_Code : std::vector<CodeLine>();
-		if (m_Names.size() == 1)
+		const bool isRename = m_Question == Question::Rename;
+		if (isRename && m_Names.size() == 1)
 			ImGui::Text("%s\nbecomes %s", m_Names.begin()->first.c_str(), m_Names.begin()->second.c_str());
+		else if (isRename)
+			ImGui::Text("%zu files and folders move to %s", m_Names.size(), GetFolder(m_Names.begin()->second).c_str());
+		else if (m_Deleted.size() == 1)
+			ImGui::Text("%s goes into the trash.", m_Deleted.front().c_str());
 		else
-			ImGui::Text("%zu files and folders move to %s", m_Names.size(), GetFolder(m_Names.begin()->second).c_str());
+			ImGui::Text("%zu files and folders go into the trash.", m_Deleted.size());
+
 		if (!m_Users.empty() || !code.empty())
 		{
-			ImGui::TextUnformatted("These files get the new name inside. Undo does not take that back.");
+			ImGui::TextUnformatted(isRename ? "These files get the new name inside. Undo does not take that back." : "It is used by");
 			DrawList(m_Users, code, theme);
 		}
 		if (!code.empty())
 			ImGui::TextColored(warning, "The editor does not change code. You have to do that.");

+		// Everybody can use another one of the same kind
+		const AssetKind kind = isRename ? AssetKind::Folder : GetAssetKind(m_Deleted.front());
+		if (!isRename && m_Deleted.size() == 1 && !m_Users.empty() && kind != AssetKind::Other)
+		{
+			ImGui::SetNextItemWidth(24.0f * ImGui::GetFontSize());
+			const auto list = [&]
+			{
+				std::vector<PickerItem> items;
+				for (const std::string& path : ListProject().Files)
+					if (GetAssetKind(path) == kind && path != m_Deleted.front()) items.push_back({ GetName(path), GetFolder(path) + "/", GetIcon(kind) });
+				return items;
+			};
+			if (m_Picker.Draw("Instead", m_Other.empty() ? "Nothing" : m_Other, list))
+			{
+				m_Other = m_Picker.GetChosen().Folder + m_Picker.GetChosen().Name;
+				m_Fault = PlanChange({ { m_Deleted.front(), m_Other } }, false).Fault;
+			}
+			if (!m_Fault.empty()) ImGui::TextColored(warning, "%s", m_Fault.c_str());
+			else if (m_Other.empty()) ImGui::TextDisabled("Without another file, they show that something is missing.");
+			else if (kind == AssetKind::Model) ImGui::TextDisabled("A part that the other model does not have becomes a pink cube.");
+		}
 		ImGui::Spacing();

-		bool isQuiet = !Options.Ask;
-		if (ImGui::Checkbox("Do not ask again", &isQuiet)) Options.Ask = !isQuiet;
-		const bool isDone = ImGui::Button("Change All")
-			|| (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && ImGui::IsWindowFocused()
+		if (isRename)
+		{
+			bool isQuiet = !Options.Ask;
+			if (ImGui::Checkbox("Do not ask again", &isQuiet)) Options.Ask = !isQuiet;
+		}
+		const bool canDo = m_Fault.empty();
+		ImGui::BeginDisabled(!canDo);
+		const bool isDone = ImGui::Button(isRename ? "Change All" : "Delete")
+			|| (canDo && ImGui::IsKeyPressed(ImGuiKey_Enter, false) && ImGui::IsWindowFocused()
 				&& !ImGui::IsWindowAppearing() && !ImGui::IsAnyItemFocused());  // Not the Enter that ended the name, and not that of another button
+		ImGui::EndDisabled();
 		ImGui::SetItemDefaultFocus();
 		ImGui::SameLine();
 		const bool isCancelled = ImGui::Button("Cancel") || (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && ImGui::IsWindowFocused());
 		if (isDone || isCancelled) ImGui::CloseCurrentPopup();
 		ImGui::EndPopup();

-		if (isDone) Change(m_Names, true);
+		if (isDone && isRename) Change(m_Names, true);
+		else if (isDone) DeleteNow();
 	}

 	void FileCommands::DescribeOptions(VizEngine::FieldFile& file)
```

If somebody uses the file, the question offers another one of the same kind. Take `lamp.material` away and choose `gold.material`: every lamp is made of gold, in all scenes.

The title is not "Delete?", and this is important. The question about entities has this title since **Chapter 69b**. For ImGui, two popups with the same title in the same place are one popup. The other class would draw its own contents into our window, with its own button "Delete".

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Surfaces.h
     src/Core/Theme.cpp
     src/Core/Theme.h
+    src/Core/Trash.cpp
+    src/Core/Trash.h
     src/Core/ViewportIcons.cpp
     src/Core/ViewportIcons.h
     src/Core/Visibility.cpp
```

**Update `Tests/src/FileChangeTests.cpp`:**

```diff
 #include <Core/FileChanges.h>
 #include <Core/History.h>
 #include <Core/SceneDocument.h>
+#include <Core/Trash.h>

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Components.h>
...
 #include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Core/SceneRuntime.h>

+#include <cstdlib>
 #include <filesystem>
 #include <fstream>
 #include <iterator>
...
 	CHECK(FindFreeName("assets/walls") == "assets/walls_2");
 }

+#ifndef _WIN32  // There, the test would put files into the real trash
+TEST_CASE_FIXTURE(FileChangeFixture, "The trash remembers where a file was")
+{
+	const char* old = std::getenv("XDG_DATA_HOME");
+	const std::string before = old ? old : "";
+	setenv("XDG_DATA_HOME", (Folder / "data").c_str(), 1);
+	CHECK(MoveToTrash(Folder / "assets/models/textures/my wood.png"));
+	Write("assets/models/textures/my wood.png", "");
+	CHECK(MoveToTrash(Folder / "assets/models/textures/my wood.png"));
+	CHECK(MoveToTrash(Folder / "assets/walls"));
+	CHECK(MoveToTrash(Folder / "assets/walls"));  // Nothing is there any more, and that is what we want
+	if (old) setenv("XDG_DATA_HOME", before.c_str(), 1);
+	else unsetenv("XDG_DATA_HOME");
+
+	CHECK_FALSE(fs::exists(Folder / "assets/walls"));
+	CHECK(fs::exists(Folder / "data/Trash/files/my wood.2.png"));
+	CHECK(fs::exists(Folder / "data/Trash/files/walls/brick.material"));
+	CHECK(Read("data/Trash/info/my wood.png.trashinfo").find("assets/models/textures/my%20wood.png\nDeletionDate=20") != std::string::npos);
+}
+#endif
+
 // ----- The open scene -----

 struct OpenSceneFixture : FileChangeFixture
```

---

## Step 8: Unused, Missing, and by Whom

We can find all users, but only ask when something is about to change. Let us show the answer all the time. Reading a large project takes too long for a frame, so a thread does it, once per second:

**Update `Editor/src/Core/AssetUsers.h`:**

```diff
 #include "AssetFiles.h"
 #include "AssetList.h"

+#include <functional>
+#include <future>
 #include <map>
 #include <set>
 #include <string>
...
 		};
 		std::map<std::filesystem::path, Code> m_Code;
 	};
+
+	/** Searches again and again, in a thread of its own. */
+	class UsersWatch
+	{
+	public:
+		/**
+		 * Once per frame while somebody is interested.
+		 * @param getUnsaved Runs only when a new search begins
+		 * @return True if the answer is another one now
+		 */
+		bool Update(double time, const ProjectFiles& files, const std::function<std::map<std::string, std::string>()>& getUnsaved);
+
+		const ProjectUses& Get() const { return m_Uses; }
+
+	private:
+		ProjectUses m_Uses;
+		double m_NextSearch = 0.0;
+		UserSearch m_Search;                // Belongs to the thread
+		std::future<ProjectUses> m_Result;  // Its destructor waits for the thread, so it comes last
+	};
 }
```

**Update `Editor/src/Core/AssetUsers.cpp`:**

```diff
 #include <VizEngine/Core/Paths.h>

 #include <algorithm>
+#include <chrono>
 #include <fstream>
 #include <utility>

...
 		}
 		return uses;
 	}
+
+	bool UsersWatch::Update(double time, const ProjectFiles& files, const std::function<std::map<std::string, std::string>()>& getUnsaved)
+	{
+		if (!m_Result.valid())
+		{
+			if (time >= m_NextSearch)
+				m_Result = std::async(std::launch::async, [this, files, unsaved = getUnsaved()] { return m_Search.Look(files, unsaved); });
+			return false;
+		}
+		if (m_Result.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return false;
+		ProjectUses uses = m_Result.get();
+		m_NextSearch = time + 1.0;
+		if (uses == m_Uses) return false;
+		m_Uses = std::move(uses);
+		return true;
+	}
 }
```

This is the pattern of `ProjectWatch` from **Chapter 72**. The thread gets copies of the list of files and of the unsaved texts. The answer can be a second old. This is fine for a tooltip, but not for deleting. So `Delete()` and `Ask()` always search again.

Two more fields for the list, and then the filters:

**Update `Editor/src/Core/AssetList.h`:**

```diff
 		AssetKind Kind = AssetKind::Other;
 		std::string Name;
 		bool IsPart = false;
+		bool IsMissing = false;  // Somebody uses this name, but there is no file (Chapter 72d)
 	};

 	struct AssetQuery
...
 		std::string Search;             // Words that the name has to contain. Not empty: in all folders
 		std::set<AssetKind> Kinds;      // Empty: all
 		bool ShowOthers = false;        // Files that the engine does not know
+		bool AllFolders = false;        // As in a search (Chapter 72d)
 		std::set<std::string> Open;     // Models whose parts are in the list too. This loads them
 	};

```

**Update `Editor/src/Core/AssetList.cpp`:**

```diff
 		{
 			const std::string folder = GetFolder(path);
 			const std::string name = path.substr(folder.empty() ? 0 : folder.size() + 1);
-			if (isSearch ? !HasWords(name, query.Search) : folder != query.Folder) return false;
+			if (isSearch ? !HasWords(name, query.Search) : folder != query.Folder && !query.AllFolders) return false;
 			items.push_back({ path, kind, name });
 			return true;
 		};
```

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 #pragma once

 #include "Core/AssetList.h"
+#include "Core/AssetUsers.h"
 #include "Core/BrowserPlaces.h"
 #include "Core/Previews.h"
 #include "Core/Theme.h"
...
 		// Chapter 72d
 		std::function<void(const std::string& path, const std::string& name)> RenameFile;
 		std::function<void(const std::vector<std::string>& paths, const std::string& folder)> MoveFiles;
+		std::function<void(const std::string& path)> UseAnotherFile;  // A missing one
 		std::function<void(const std::vector<std::string>& paths, const std::string& folder)> DrawFileMenu;
+		const ProjectUses* Uses = nullptr;
+		bool ShowsCode = true;  // In the tooltip

 		void Load() { m_Places.Load(); Pictures.Angles.Load(); }

...
 		// Chapter 72d
 		/** The last panel that the user has clicked. It stays so while a menu is open. */
 		bool HasFocus() const { return m_HasFocus; }
+		bool IsVisible() const { return m_IsVisible; }
+		bool ShowsMissing() const { return m_Filter == Filter::Missing; }

-		/** Files and folders. No parts of models, and nothing that is inside of another one. */
+		/** Files and folders, also missing ones. No parts of models, and nothing that is inside of another one. */
 		std::vector<std::string> GetSelectedFiles() const;
 		void StartRenaming(const std::string& path);
 		void Rename(const NewNames& names);  // They have other names now
 		void Refresh();
 		const ProjectFiles& GetFiles() const { return m_Watch.Get(); }
+		void OnNewUses() { m_IsListOld |= m_Filter != Filter::All; }

 		void DescribeOptions(VizEngine::FieldFile& file);

...
 		void DrawMenu();
 		void DrawName(const AssetItem& item, float width);  // Chapter 72d
 		void TakeFiles(const std::string& folder);
+		void ListItemsAgain();
 		void ApplyRequests(const ImGuiMultiSelectIO& io);
 		std::vector<std::string> GetSelected(const std::string& first) const;

...
 		std::pair<std::string, std::string> m_Facts;  // About the asset in the tooltip, because reading its file takes time (Chapter 72c)

 		// Chapter 72d
+		enum class Filter { All, Unused, Missing };
+		Filter m_Filter = Filter::All;
 		bool m_HasFocus = false;
 		bool m_IsVisible = false;
 		std::string m_Renamed;       // Its name is a text field
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 #include <spdlog/fmt/fmt.h>

 #include <algorithm>
+#include <tuple>
 #include <utility>

 namespace Editor
...

 	void AssetPanel::Open(const AssetItem& item)
 	{
+		if (item.IsMissing) return;  // Chapter 72d
 		if (item.Kind == AssetKind::Folder)
 			Go(item.ID);
 		else if (item.Kind == AssetKind::Scene && m_CanAdd)
...
 		const std::string file = GetFile(id);
 		Go(GetFolder(id));
 		m_Query.Kinds.clear();
+		m_Filter = Filter::All;  // Chapter 72d
 		if (file != id)
 			m_Query.Open.insert(file);
 		if (GetAssetKind(id) == AssetKind::Other)
...
 		ImGui::InputTextWithHint("##Search", "Search in all folders", m_Search, sizeof(m_Search), ImGuiInputTextFlags_EscapeClearsAll);

 		ImGui::SameLine();
-		ImGui::PushStyleColor(ImGuiCol_Button, ImGui::GetStyleColorVec4(m_Query.Kinds.empty() ? ImGuiCol_Button : ImGuiCol_ButtonActive));
+		ImGui::PushStyleColor(ImGuiCol_Button, ImGui::GetStyleColorVec4(m_Query.Kinds.empty() && m_Filter == Filter::All ? ImGuiCol_Button : ImGuiCol_ButtonActive));
 		if (ImGui::Button(Icons::Filter, ImVec2(button, 0.0f)))
 			ImGui::OpenPopup("Filter");
 		ImGui::PopStyleColor();
-		ImGui::SetItemTooltip("Only some kinds");
+		ImGui::SetItemTooltip("Only some files");
 		DrawFilter();

 		ImGui::SameLine();
...
 				m_Query.Kinds.insert(kind);
 			m_IsListOld = true;
 		}
+		// Chapter 72d
+		ImGui::Separator();
+		for (const auto& [filter, name, help] : { std::tuple{ Filter::Unused, "Unused Files", "No scene, prefab, material or model names them, and no code. But code can put a name together" },
+			std::tuple{ Filter::Missing, "Missing Files", "Somebody uses these names, but there are no such files" } })
+		{
+			if (ImGui::MenuItem(name, nullptr, m_Filter == filter))
+			{
+				m_Filter = m_Filter == filter ? Filter::All : filter;
+				m_IsListOld = true;
+			}
+			ImGui::SetItemTooltip("%s", help);
+		}
 		ImGui::PopItemFlag();
 		ImGui::EndPopup();
 	}
...
 			m_Query.Folder = m_Places.GetFolder();
 			m_Query.Search = m_Search;
 			m_Query.ShowOthers = Options.ShowOthers;
-			m_Items = ListItems(m_Watch.Get(), m_Query);
+			ListItemsAgain();
 			m_IsListOld = false;
 			if (isOther)
 				ImGui::SetScrollY(0.0f);
...
 		m_ScrollTo.clear();

 		if (m_Items.empty())
-			ImGui::TextDisabled(m_Search[0] != '\0' || !m_Query.Kinds.empty() ? "Nothing found" : "This folder is empty");
+			ImGui::TextDisabled(m_Search[0] != '\0' || !m_Query.Kinds.empty() || m_Filter != Filter::All ? "Nothing found" : "This folder is empty");
+	}
+
+	// Chapter 72d
+	void AssetPanel::ListItemsAgain()
+	{
+		m_Query.AllFolders = m_Filter != Filter::All;
+		if (m_Filter == Filter::All)
+		{
+			m_Items = ListItems(m_Watch.Get(), m_Query);
+			return;
+		}
+		// As if the project had only these files
+		ProjectFiles files;
+		files.Files = m_Filter == Filter::Unused ? FindUnused(m_Watch.Get(), *Uses) : FindMissing(m_Watch.Get(), *Uses);
+		if (m_Filter == Filter::Missing) m_Query.Open.clear();  // A model without a file has no parts
+		m_Items = ListItems(files, m_Query);
+		for (AssetItem& item : m_Items) item.IsMissing = m_Filter == Filter::Missing;
 	}

 	void AssetPanel::ApplyRequests(const ImGuiMultiSelectIO& io)
...
 		std::vector<std::string> ids;
 		for (const AssetItem& item : m_Items)
 		{
-			if (item.ID != first && !(m_Selected.contains(first) && m_Selected.contains(item.ID))) continue;
+			if (item.IsMissing || (item.ID != first && !(m_Selected.contains(first) && m_Selected.contains(item.ID)))) continue;
 			ids.insert(item.ID == first ? ids.begin() : ids.end(), item.ID);
 		}
 		return ids;
...
 	void AssetPanel::DrawPicture(const AssetItem& item, const Theme& theme, const ImVec2& corner, const ImVec2& size)
 	{
 		ImDrawList* list = ImGui::GetWindowDrawList();
-		const bool canShow = Previews::CanShow(item.Kind);
+		const bool canShow = Previews::CanShow(item.Kind) && !item.IsMissing;
 		if (const VizEngine::Texture* picture = canShow ? Pictures.Get(item.ID, ImGui::GetTime()) : nullptr)
 		{
 			// As large as possible. A texture can be wide or high (Chapter 72c)
...
 		const char* icon = GetIcon(item.Kind);
 		const ImVec2 text = ImGui::GetFont()->CalcTextSizeA(iconSize, FLT_MAX, 0.0f, icon);
 		const bool isFaulty = canShow && Pictures.IsFaulty(item.ID, ImGui::GetTime());
-		list->AddText(ImGui::GetFont(), iconSize, corner + 0.5f * (size - text), isFaulty ? ImGui::GetColorU32(ImGuiCol_TextDisabled) : GetColor(item.Kind, theme), icon);
+		list->AddText(ImGui::GetFont(), iconSize, corner + 0.5f * (size - text), isFaulty || item.IsMissing ? ImGui::GetColorU32(ImGuiCol_TextDisabled) : GetColor(item.Kind, theme), icon);
 	}

 	// Chapter 72c
...
 	void AssetPanel::DrawTooltip(const AssetItem& item)
 	{
 		if (!ImGui::BeginItemTooltip()) return;
-		if (Pictures.Options.ShowLarge && Previews::CanShow(item.Kind))
+		if (Pictures.Options.ShowLarge && Previews::CanShow(item.Kind) && !item.IsMissing)
 		{
 			if (const VizEngine::Texture* picture = Pictures.Get(item.ID, ImGui::GetTime()))
 			{
...
 			ImGui::TextDisabled("%s", m_Facts.second.c_str());
 		if (const FilesBehind* files = Pictures.GetFiles(item.ID); files && files->Files.size() > 1)
 			ImGui::TextDisabled("Uses %zu other files", files->Files.size() - 1);
+		// Chapter 72d
+		if (item.IsMissing)
+			ImGui::TextUnformatted("There is no such file");
+		if (const size_t count = item.IsPart ? 0 : Uses->GetUsers(item.ID).size(); count > 0)
+			ImGui::TextDisabled(count == 1 ? "Used by 1 file" : "Used by %zu files", count);
+		if (const size_t count = item.IsPart || !ShowsCode ? 0 : Uses->GetCode(item.ID).size(); count > 0)
+			ImGui::TextDisabled(count == 1 ? "In 1 line of the code" : "In %zu lines of the code", count);
 		ImGui::EndTooltip();
 	}

...
 			ImGui::EndPopup();
 			return;
 		}
+		if (item->IsMissing)
+		{
+			if (ImGui::MenuItem("Use Another File...", nullptr, false, m_CanAdd))
+				UseAnotherFile(item->ID);
+			if (ImGui::MenuItem("Copy the Path"))
+				ImGui::SetClipboardText(item->ID.c_str());
+			ImGui::EndPopup();
+			return;
+		}
+
 		if (item->Kind == AssetKind::Folder || item->Kind == AssetKind::Scene)
 		{
 			if (ImGui::MenuItem("Open", nullptr, false, item->Kind == AssetKind::Folder || m_CanAdd))
```

A filter is a list of files. `ListItemsAgain()` pretends that the project contains only these, and everything else works as before: the search, the kinds, the tiles. A missing file is a tile without a file behind it. It cannot be opened, dragged or renamed, but it can be replaced.

**Update `Editor/src/FileCommands.h`:**

```diff
 // Editor/src/FileCommands.h
-// Chapter 72d: Changing Files — what the user can do with files, and the questions before it.
+// Chapter 72d: Changing Files — what the user can do with files, the questions before it, and the window with the users of a file.

 #pragma once

...
 		/** The commands Rename, Duplicate and Delete of the menu Edit belong to the files while their panel has the focus. */
 		void ShareCommands(std::vector<Command>& commands);

-		/** The questions. Call it in each frame. */
+		/** The questions and the window, and the search for users. Call it in each frame. */
 		void Draw(bool canChange, const Theme& theme);

 		void DescribeOptions(VizEngine::FieldFile& file);
...
 		std::string GetKeys(const std::string& command) const;
 		void DrawMenu(const std::vector<std::string>& paths, const std::string& folder);
 		void DrawQuestion(const Theme& theme);
-		void DrawList(const std::set<std::string>& users, const std::vector<CodeLine>& code, const Theme& theme);
+		void DrawUsers(const Theme& theme);
+		void DrawList(const std::set<std::string>& users, const std::vector<CodeLine>& code, const Theme& theme, bool canShow);

 		void Ask(const NewNames& names);
 		void Change(const NewNames& names, bool isMove);
...
 		SceneFiles& m_Scenes;
 		AssetPanel& m_Assets;
 		const Visibility& m_Visibility;
+		UsersWatch m_Watch;
 		const std::vector<Command>* m_Commands = nullptr;  // For the keys in the menu
 		bool m_CanChange = true;

-		// The question.
-		enum class Question { None, Rename, Delete };
+		// The question. One path in m_Deleted without a file: another file takes the place of a missing one
+		enum class Question { None, Rename, Delete, Replace };
 		Question m_Question = Question::None;
 		bool m_IsNew = false;
 		NewNames m_Names;
...
 		std::string m_Other;   // Takes the place of the deleted one
 		std::string m_Fault;
 		Picker m_Picker;
+
+		std::string m_Shown;   // Whose users the window shows. Empty: closed
 	};
 }
```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 	{
 		m_Assets.RenameFile = [this](const std::string& path, const std::string& name) { Rename(path, name); };
 		m_Assets.MoveFiles = [this](const std::vector<std::string>& paths, const std::string& folder) { Move(paths, folder); };
+		m_Assets.UseAnotherFile = [this](const std::string& path) { Delete({ path }); };
+		m_Assets.Uses = &m_Watch.Get();
 		m_Assets.DrawFileMenu = [this](const std::vector<std::string>& paths, const std::string& folder) { DrawMenu(paths, folder); };
 	}

...
 		{
 			const auto command = std::find_if(commands.begin(), commands.end(), [&](const Command& each) { return each.Menu == "Edit" && each.Name == name; });
 			command->Run = [this, run, other = command->Run] { if (m_Assets.HasFocus()) run(m_Assets.GetSelectedFiles()); else other(); };
-			command->IsPossible = [this, isForOne, other = command->IsPossible]
+			command->IsPossible = [this, name, isForOne, other = command->IsPossible]
 			{
 				if (!m_Assets.HasFocus()) return !other || other();
 				const size_t count = m_Assets.GetSelectedFiles().size();
-				return m_CanChange && count > 0 && (count == 1 || !isForOne);
+				const bool isThere = !m_Assets.ShowsMissing() || name == "Delete";  // Then it asks for another file
+				return m_CanChange && isThere && count > 0 && (count == 1 || !isForOne);
 			};
 			command->Label = [this, name]
 			{
...

 	void FileCommands::Delete(const std::vector<std::string>& paths)
 	{
-		m_Question = Question::Delete;
+		std::error_code error;
+		const bool isMissing = !fs::exists(fs::symlink_status(Paths::Resolve(paths.front()), error));
+		m_Question = isMissing ? Question::Replace : Question::Delete;
 		m_IsNew = true;
 		m_Deleted = paths;
 		m_Other.clear();
...
 			m_Visibility.Rename(path, other);
 		}
 		m_Assets.Rename(done);
+		m_Shown = GetNewName(m_Shown, done);
 	}

 	// ----- What the user sees -----
...
 			if (ImGui::MenuItem("Rename", GetKeys("Rename").c_str(), false, m_CanChange && paths.size() == 1)) m_Assets.StartRenaming(paths.front());
 			if (ImGui::MenuItem("Duplicate", GetKeys("Duplicate").c_str(), false, m_CanChange)) Duplicate(paths);
 			if (ImGui::MenuItem("Delete", GetKeys("Delete").c_str(), false, m_CanChange)) Delete(paths);
+			ImGui::Separator();
+			if (ImGui::MenuItem("Who Uses This?", nullptr, false, paths.size() == 1)) m_Shown = paths.front();
+		}
+		if (ImGui::MenuItem("Show in the File Manager"))
+		{
+			const std::string path = paths.empty() ? folder : GetFolder(paths.front());
+			ImGui::GetPlatformIO().Platform_OpenInShellFn(ImGui::GetCurrentContext(), Paths::ToUtf8(Paths::Resolve(path)).c_str());
 		}
 	}

 	void FileCommands::Draw(bool canChange, const Theme& theme)
 	{
 		m_CanChange = canChange;
+		if (m_Assets.IsVisible() || !m_Shown.empty())
+		{
+			if (m_Watch.Update(ImGui::GetTime(), m_Assets.GetFiles(), [this] { return m_Scenes.GetUnsaved(); }))
+				m_Assets.OnNewUses();
+		}
+		m_Assets.ShowsCode = Options.ShowCode;
 		DrawQuestion(theme);
-	}
-
-	void FileCommands::DrawList(const std::set<std::string>& users, const std::vector<CodeLine>& code, const Theme& theme)
+		DrawUsers(theme);
+	}
+
+	void FileCommands::DrawList(const std::set<std::string>& users, const std::vector<CodeLine>& code, const Theme& theme, bool canShow)
 	{
 		const size_t lines = std::clamp<size_t>(users.size() + code.size(), 1, 10);
 		const float height = static_cast<float>(lines) * ImGui::GetTextLineHeightWithSpacing() + 2.0f * ImGui::GetStyle().WindowPadding.y;
-		if (ImGui::BeginChild("Users", ImVec2(34.0f * ImGui::GetFontSize(), height), ImGuiChildFlags_Borders))
+		if (ImGui::BeginChild("Users", ImVec2(34.0f * ImGui::GetFontSize(), canShow ? 0.0f : height), canShow ? ImGuiChildFlags_None : ImGuiChildFlags_Borders))
 		{
 			for (const std::string& user : users)
 			{
 				ImGui::TextDisabled("%s", GetIcon(GetAssetKind(user)));
 				ImGui::SameLine(2.0f * ImGui::GetFontSize());
-				ImGui::TextUnformatted(user.c_str());
+				if (!canShow || !user.starts_with("assets/")) ImGui::TextUnformatted(user.c_str());
+				else if (ImGui::Selectable(user.c_str())) m_Assets.Show(user);
 			}
 			for (const CodeLine& line : code)
 				ImGui::TextColored(ImVec4(theme.Warning.r, theme.Warning.g, theme.Warning.b, 1.0f), "%s:%d", line.File.c_str(), line.Line);
...
 		ImGui::EndChild();
 	}

+	void FileCommands::DrawUsers(const Theme& theme)
+	{
+		if (m_Shown.empty()) return;
+		bool isOpen = true;
+		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_FirstUseEver, ImVec2(0.5f, 0.5f));
+		ImGui::SetNextWindowSize(ImVec2(34.0f * ImGui::GetFontSize(), 18.0f * ImGui::GetFontSize()), ImGuiCond_FirstUseEver);
+		if (ImGui::Begin("Who Uses This?", &isOpen, ImGuiWindowFlags_NoDocking))
+		{
+			ImGui::TextUnformatted(m_Shown.c_str());
+			const std::set<std::string> users = m_Watch.Get().GetUsers(m_Shown);
+			const std::vector<CodeLine> code = Options.ShowCode ? m_Watch.Get().GetCode(m_Shown) : std::vector<CodeLine>();
+			ImGui::TextDisabled(users.empty() && code.empty() ? "Nobody names this file. Code can still put its name together." : "Used by");
+			ImGui::Separator();
+			DrawList(users, code, theme, true);
+		}
+		ImGui::End();
+		if (!isOpen) m_Shown.clear();
+	}
+
 	void FileCommands::DrawQuestion(const Theme& theme)
 	{
 		if (m_Question == Question::None) return;
 		// The question about entities is called "Delete?", and popups with the same title are one popup
-		const char* title = m_Question == Question::Rename ? "Change other files?" : "Move into the trash?";
+		const char* title = m_Question == Question::Rename ? "Change other files?" : m_Question == Question::Delete ? "Move into the trash?" : "Use another file?";
 		if (std::exchange(m_IsNew, false)) ImGui::OpenPopup(title);
 		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
 		if (!ImGui::BeginPopupModal(title, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings))
...
 			ImGui::Text("%s\nbecomes %s", m_Names.begin()->first.c_str(), m_Names.begin()->second.c_str());
 		else if (isRename)
 			ImGui::Text("%zu files and folders move to %s", m_Names.size(), GetFolder(m_Names.begin()->second).c_str());
-		else if (m_Deleted.size() == 1)
+		else if (m_Question == Question::Delete && m_Deleted.size() == 1)
 			ImGui::Text("%s goes into the trash.", m_Deleted.front().c_str());
+		else if (m_Question == Question::Delete)
+			ImGui::Text("%zu files and folders go into the trash.", m_Deleted.size());
 		else
-			ImGui::Text("%zu files and folders go into the trash.", m_Deleted.size());
+			ImGui::Text("There is no file %s", m_Deleted.front().c_str());

 		if (!m_Users.empty() || !code.empty())
 		{
 			ImGui::TextUnformatted(isRename ? "These files get the new name inside. Undo does not take that back." : "It is used by");
-			DrawList(m_Users, code, theme);
+			DrawList(m_Users, code, theme, false);
 		}
 		if (!code.empty())
 			ImGui::TextColored(warning, "The editor does not change code. You have to do that.");
...
 			bool isQuiet = !Options.Ask;
 			if (ImGui::Checkbox("Do not ask again", &isQuiet)) Options.Ask = !isQuiet;
 		}
-		const bool canDo = m_Fault.empty();
+		const bool canDo = m_Fault.empty() && (m_Question != Question::Replace || !m_Other.empty());
 		ImGui::BeginDisabled(!canDo);
-		const bool isDone = ImGui::Button(isRename ? "Change All" : "Delete")
+		const bool isDone = ImGui::Button(isRename ? "Change All" : m_Question == Question::Delete ? "Delete" : "Use It")
 			|| (canDo && ImGui::IsKeyPressed(ImGuiKey_Enter, false) && ImGui::IsWindowFocused()
 				&& !ImGui::IsWindowAppearing() && !ImGui::IsAnyItemFocused());  // Not the Enter that ended the name, and not that of another button
 		ImGui::EndDisabled();
...
 		ImGui::EndPopup();

 		if (isDone && isRename) Change(m_Names, true);
-		else if (isDone) DeleteNow();
+		else if (isDone && m_Question == Question::Delete) DeleteNow();
+		else if (isDone) Change({ { m_Deleted.front(), m_Other } }, false);
 	}

 	void FileCommands::DescribeOptions(VizEngine::FieldFile& file)
```

"Use Another File" is the question of Step 7 for a file that is already gone. This is also the way out for the pink road from the introduction.

The callback is called `UseAnotherFile`, and not `ReplaceFile`. Windows has a macro with that name in `windows.h`. In each file that includes it, `ReplaceFile` silently becomes `ReplaceFileW`, and the linker or the compiler finds two different names.

"Show in the File Manager" needs one line. ImGui can already open a folder on each system.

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

Commit your project first, or make a copy of it. This chapter writes into your files, and `git diff` shows exactly what it does.

1. **Repair the road.** Open the filter of the asset browser, and choose "Missing Files". The browser shows the name that has no file:

   ![The filter for missing files shows one grey tile, cobblestones.material. The road in the viewport is pink](../images/72d-missing.png)

   Click it with the right mouse button, choose "Use Another File...", and take `road.material`. The road has its stones again:

   ![The road has its stones again, and the list of missing files is empty](../images/72d-repaired.png)

2. **Rename it back.** Set the filter to "All", go to `materials`, select `road.material` and press F2:

   ![A text field with the name on the tile of a material](../images/72d-rename.png)

   Type `cobblestones` and press Enter. The question shows which files will change. Afterwards, `git status` shows no change at all.
3. **Undo after a rename.** Move a house, and rename a material that it uses. Press Ctrl+Z. The house goes back, and the material keeps its new name.
4. **Move a file.** Make a folder with a right click between the tiles. Drag two prefabs to a folder in the tree:

   ![Two prefabs on their way to a folder in the tree, which has a frame](../images/72d-move.png)

5. **Delete a file that is used.** Select `lamp.prefab` and press Delete:

   ![The question before deleting, with the users of the file, a line of code, and street_lamp.prefab instead](../images/72d-delete.png)

   Look into the trash of your system afterwards, and restore the file.
6. **Ask who uses it.** Choose "Who Uses This?" in the menu of a file. A click on a line goes to that file:

   ![The window Who Uses This, with a prefab, a scene and a line of the code](../images/72d-users.png)

7. **Rename a texture** that belongs to a `.gltf` model, such as `DuckCM.png`. The model still has it.
8. **Play the game** with F5. All of these commands are grey until you press Stop.

---

## What Does It Cost?

Measured in Release on Linux:

| What | Time |
|---|---|
| Rename a material in the project of the book | 16 ms, 10 of them for the search |
| All steps of the history again, with 200 steps in `street.scene` | 7 ms |

And in a project made for this test, with 36,000 files. 6,000 of them can name others:

| What | Time |
|---|---|
| Search for all users, the first time, in a thread | 160 ms |
| Search again, once per second in the thread | 55 ms |
| Unused files, missing files | 8 ms, 4 ms |
| Rename a folder that 1,050 files name | 137 ms |

So the plan is the expensive part, because it reads all 6,000 files again. For a project that is ten times larger, you would wait more than a second, and could take the texts from the thread instead.

---

## Limits of the Method

- **Undo does not take back a rename.** Nor does it bring back a deleted file. That is what the trash is for.
- **Code is only shown, not changed.** And a name that is put together, such as `"assets/level_" + number + ".scene"`, is not found. So look twice before you delete an unused file.
- **Only the open project file follows.** If you have a second `.vizproject` in the same folder, it keeps the old name of its first scene.
- **Files of the game's own format** are not read. We only look into scenes, prefabs, materials, models and `.json` files.
- **Pictures are made again** after a rename, also those of all users, because their names contain the path (**Chapter 72c**).
- **A crash between moving and writing** leaves old names. "Missing Files" finds them.
- **Not tried on a real Windows.** The code compiles with clang-cl, and passes the tests in Wine.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| After a rename and Ctrl+S, the old file is back | The material is still loaded under its old name | `Assets::Rename()` |
| Undo after a rename destroys the scene | The steps have places in a text that has another length now | Make all steps again |
| `assets/woods` changes together with `assets/wood` | The beginning of the text was compared | Compare up to a slash |
| A message or a question is gone before you see it | The Enter that ended the text field also closed it | No keys while `IsWindowAppearing()` |
| The question about a file closes at once, or shows entities | Two popups with the same title | Another title |
| The renamed file is not selected any more | The list thinks that you have moved to another item | No requests while a name is typed |
| Delete removes an entity instead of a file | The command does not know which panel you mean | Look at the focus |
| "Use Another File" makes the open scene lose its file | The scene file is one of the files that were written | Only models are loaded again because of that |
| `no member named 'ReplaceFileW'` on Windows | A macro in `windows.h` | Another name |

---

## Milestone

**Chapter 72d Complete — Changing Files**

At this point, your editor has:

**New folders, new names, copies and other places** for files, with F2, Ctrl+D and the mouse.

**Repaired files**, in which only the names have changed.

**An open scene that follows**, with its unsaved work and its history.

**Deleting without fear:** the users are listed, another file can take the place, and the trash keeps the old one.

**Filters for unused and missing files**, and a window that shows who uses what.

---

## Exercises

1. **How much would it save?** Show the size of all listed files together in the last line of the panel while the filter "Unused Files" is on. *Check:* write the number down and delete one of the files. The number becomes smaller by the size of that file.
2. **One name for many.** F2 only works for one file. Let it also work for several: the selected files get the typed name and a number, such as `wall_1`, `wall_2`. `NewNames` can already hold all of them. *Check:* select three prefabs of the street and give them one name. The question comes once, and the street looks the same.
3. **The code follows too.** Add a button "Change the Code as Well" to the question. Which function already replaces a name in a line? Remember that a line of C++ can have a single quote. *Check:* rename a file that your game loads by its name, press the button, and build. `git diff` shows one changed line of code, and the game runs as before.

---

## What's Next

You can put your files in order now. But where do they come from? You still copy a new model into the folder with your file manager, together with its textures, and hope that nothing is missing.

**Chapter 72e: Importing Files** takes files that you drop on the window of the editor. It finds what belongs to them, asks where they should go, and copies them into the project.

> **Next:** [Chapter 72e: Importing Files](72e_ImportingFiles.md)

> **Previous:** [Chapter 72c: Thumbnails](72c_Thumbnails.md)

> **Index:** [Table of Contents](INDEX.md)
