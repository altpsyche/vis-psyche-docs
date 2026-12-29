\newpage

# Chapter 72: Asset Browser

A new panel shows the files of your project. You find a model, drag it into the picture, and it stands on the street below the mouse. Materials, textures, prefabs and scenes go to their places in the same way.

---

## Introduction

You want one more lamp in the street. Open the menu "Create", go to "Prefab", and look for it:

![Adding a prefab before this chapter: the menu Create is open, with a long list of paths](../images/72-before.png)

This works, as long as you know the name of the file. Then the lamp appears in front of the camera, and you move it to its place. For models it is worse, because no menu has them. A chair with a new material needs a field for the mesh, a field for the material, and two lists of names in which you search.

**This chapter's solution** is a panel "Assets". It shows folders and files, finds them by name or kind, and lets you drag them out. This sounds like many special cases: a model goes into the scene, a material onto an object, a texture into a field, a prefab into a list. But the panel knows none of them.

The idea to keep from this chapter:

> **A dragged asset is only its ID. The place where you drop it decides what happens.**

---

## What We're Building

![A street lamp is on its way from the panel Assets into the street. It already stands on the road below the mouse](../images/72-drag.png)

| Class / File | Description |
|---|---|
| **AssetList** | All files of the project, what they are, and a list for a folder or a search. |
| **BrowserPlaces** | The open folder, the way back, and the favorites. |
| **SceneEditing** update | Makes entities from a model, a prefab or a single mesh. |
| **AssetDrag** | The ID that is on its way, and the text next to the mouse. |
| **AssetPanel** | The panel: folder tree, tiles or list, search, filter and options. |
| **FieldWidgets** update | Fields and lists take assets that fit. |
| **AssetPlacing** | The object below the mouse, and a photo that becomes the sky. |
| **Gizmo**, **Surfaces** update | The place on a surface becomes a function. A surface knows its entity. |
| **ViewportPanel**, **HierarchyPanel** update | Two more places that take assets. |
| **InspectorPanel** update | Leads from a value back to its file. |

---

## Background

### Drag and drop in ImGui

ImGui already has the mechanism. We use it for entities since **Chapter 69**. One side is the source, the other one is the target, and between them travels a **payload**: a name for its type, and some bytes that ImGui copies.

```mermaid
flowchart LR
    P[Panel Assets] -->|"assets/Duck.glb"| M((Mouse))
    M --> V[Viewport: a new object]
    M --> H[Hierarchy: a new object below another one]
    M --> F[Field: a new value]
    M --> L[List: one more element]
```

What are our bytes? We could send a pointer to the loaded model. But then the panel must load each file that somebody only touches, and it must know the type of each asset. So we send the ID, which is the path of the file (**Chapter 56**). An ID can also name a part of a file, such as `assets/Duck.glb#mesh/0`. A target reads the end of the text, and knows whether it wants it.

### The real object

What do you see while you drag a lamp over the street? An icon would be simple, but you could not tell whether the lamp fits between two houses. Unity and the Unreal Editor show the real object, and we do too. It is a normal entity in the scene, so the renderer needs nothing new.

But an entity in the scene has consequences. If you press Ctrl+S now, or if a new build of the game loads the scene again, half a lamp would be in the file. We already have a mark for entities like this: `Transient` (**Chapter 59**). It and everything below it are in no file, and so in no step of the history. The drop only removes the mark. After that, the lamp is an entity like all others, and the history finds one new thing: "Created street_lamp".

### Reading a folder without waiting

Other programs change the files of a project all the time. The operating system can tell us about it, but with different functions on Linux and Windows. We take the simple way, and read the whole folder again and again.

How long does that take? For the Sandbox with about 300 files, 0.8 ms. For 36,000 files, it is 43 ms, or five frames of a fast display. On a slow disk or a network drive, it can be seconds. So a thread of its own reads the folder. It works with its own list, and the panel takes this list when it is complete. They never use the same data at the same time, so no lock is necessary.

---

## Step 1: What Is There?

First the part without any UI, which the tests can reach:

**Create `Editor/src/Core/AssetList.h`:**

```cpp
// Editor/src/Core/AssetList.h
// Chapter 72: Asset Browser — all files of the project, what they are, and a list of those that somebody wants to see.

#pragma once

#include <future>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace Editor
{
	enum class AssetKind { Folder, Scene, Prefab, Model, Material, Texture, Sky, Mesh, Other };

	/** Only from the text of the ID. A mesh is a part of a model or a shape of the engine. */
	AssetKind GetAssetKind(const std::string& id);
	const char* GetKindName(AssetKind kind);

	/** "assets/models" for "assets/models/Duck.glb", and also for a part of it. Empty for "assets". */
	std::string GetFolder(const std::string& id);
	/** The file with the part. For a file, the ID itself. */
	std::string GetFile(const std::string& id);

	struct ProjectFiles
	{
		std::vector<std::string> Files;    // In the order of the alphabet
		std::vector<std::string> Folders;  // With "assets"

		bool operator==(const ProjectFiles&) const = default;
	};

	/** Looks at the whole folder of the project: about 1 ms for 300 files, 45 ms for 36,000. */
	ProjectFiles ListProject();

	/** Reads the folder again and again, in a thread of its own. */
	class ProjectWatch
	{
	public:
		/** Once per frame while somebody is interested. @return True if there are other files now */
		bool Update(double time);
		void Refresh() { m_NextScan = 0.0; }

		const ProjectFiles& Get() const { return m_Files; }

	private:
		ProjectFiles m_Files;
		std::future<ProjectFiles> m_Scan;  // Its destructor waits for the thread
		double m_NextScan = 0.0;
	};

	struct AssetItem
	{
		std::string ID;
		AssetKind Kind = AssetKind::Other;
		std::string Name;
		bool IsPart = false;
	};

	struct AssetQuery
	{
		std::string Folder = "assets";
		std::string Search;             // Words that the name has to contain. Not empty: in all folders
		std::set<AssetKind> Kinds;      // Empty: all
		bool ShowOthers = false;        // Files that the engine does not know
		std::set<std::string> Open;     // Models whose parts are in the list too. This loads them
	};

	/** First the folders, then the files. */
	std::vector<AssetItem> ListItems(const ProjectFiles& files, const AssetQuery& query);

	/** The meshes, materials and textures of a model. */
	std::vector<AssetItem> ListParts(const std::string& model);

	/** For the tree: the folders in each folder. */
	std::map<std::string, std::vector<std::string>> GetSubfolders(const ProjectFiles& files);
}
```

**Create `Editor/src/Core/AssetList.cpp`:**

```cpp
// Editor/src/Core/AssetList.cpp

#include "AssetList.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <cctype>
#include <chrono>
#include <filesystem>
#include <sstream>
#include <utility>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Assets;
	using VizEngine::Paths;

	// ----- IDs -----

	std::string GetFile(const std::string& id)
	{
		// A # can also be in the name of a folder. The parts of a model have only three beginnings
		for (const char* part : { "#mesh/", "#material/", "#texture/" })
		{
			if (const size_t place = id.rfind(part); place != std::string::npos)
				return id.substr(0, place);
		}
		return id;
	}

	std::string GetFolder(const std::string& id)
	{
		const std::string file = GetFile(id);
		const size_t slash = file.rfind('/');
		return slash != std::string::npos ? file.substr(0, slash) : "";
	}

	AssetKind GetAssetKind(const std::string& id)
	{
		if (id.starts_with("builtin/")) return AssetKind::Mesh;
		if (const std::string part = id.substr(GetFile(id).size()); !part.empty())
			return part.starts_with("#mesh") ? AssetKind::Mesh : part.starts_with("#material") ? AssetKind::Material : AssetKind::Texture;

		static constexpr std::pair<const char*, AssetKind> endings[] = {
			{ ".scene", AssetKind::Scene }, { ".prefab", AssetKind::Prefab }, { ".glb", AssetKind::Model }, { ".gltf", AssetKind::Model },
			{ ".material", AssetKind::Material }, { ".png", AssetKind::Texture }, { ".jpg", AssetKind::Texture }, { ".jpeg", AssetKind::Texture },
			{ ".hdr", AssetKind::Sky } };
		for (const auto& [ending, kind] : endings)
			if (id.ends_with(ending)) return kind;
		return AssetKind::Other;
	}

	const char* GetKindName(AssetKind kind)
	{
		static constexpr const char* names[] = { "Folder", "Scene", "Prefab", "Model", "Material", "Texture", "Sky", "Mesh", "File" };
		return names[static_cast<int>(kind)];
	}

	// ----- The files of the project -----

	ProjectFiles ListProject()
	{
		ProjectFiles files;
		files.Folders.push_back("assets");
		const fs::path root = Paths::Resolve("assets");
		std::error_code error;
		for (fs::recursive_directory_iterator i(root, fs::directory_options::skip_permission_denied, error), end; !error && i != end; i.increment(error))
		{
			std::error_code unknown;
			const bool isFolder = i->is_directory(unknown);
			if (!isFolder && !i->is_regular_file(unknown)) continue;
			// With / on every system
			(isFolder ? files.Folders : files.Files).push_back(Paths::Clean("assets/" + Paths::ToUtf8(i->path().lexically_relative(root))));
		}
		std::sort(files.Files.begin(), files.Files.end());
		std::sort(files.Folders.begin(), files.Folders.end());
		return files;
	}

	bool ProjectWatch::Update(double time)
	{
		if (!m_Scan.valid())
		{
			if (time >= m_NextScan)
				m_Scan = std::async(std::launch::async, ListProject);
			return false;
		}
		if (m_Scan.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return false;
		ProjectFiles files = m_Scan.get();
		m_NextScan = time + 1.0;
		if (files == m_Files) return false;
		m_Files = std::move(files);
		return true;
	}

	std::map<std::string, std::vector<std::string>> GetSubfolders(const ProjectFiles& files)
	{
		std::map<std::string, std::vector<std::string>> folders;
		for (const std::string& folder : files.Folders)
			folders[GetFolder(folder)].push_back(folder);
		return folders;
	}

	// ----- What somebody wants to see -----

	static std::string ToLower(std::string text)
	{
		for (char& letter : text)
			letter = static_cast<char>(std::tolower(static_cast<unsigned char>(letter)));
		return text;
	}

	static bool HasWords(const std::string& name, const std::string& search)
	{
		std::istringstream words(ToLower(search));
		const std::string text = ToLower(name);
		for (std::string word; words >> word;)
			if (text.find(word) == std::string::npos) return false;
		return true;
	}

	std::vector<AssetItem> ListParts(const std::string& id)
	{
		std::vector<AssetItem> parts;
		const auto model = Assets::GetModel(id);
		if (!model) return parts;
		const auto add = [&](const std::string& part, const std::string& name)
		{
			const std::string whole = id + "#" + part;
			parts.push_back({ whole, GetAssetKind(whole), name.empty() ? part : name, true });
		};

		// A node has the name of a mesh. Without one, the number has to do
		std::vector<std::string> names(model->GetMeshCount());
		for (const VizEngine::Model::Node& node : model->GetNodes())
			for (size_t i = 0; i < node.MeshCount; i++) names[node.FirstMesh + i] = node.Name;
		for (size_t i = 0; i < model->GetMeshCount(); i++)
			add(model->GetMeshPart(i), names[i]);
		// The last material is only for meshes without one (Chapter 56b)
		size_t materials = model->GetMaterials().size();
		bool isLastUsed = false;
		for (size_t i = 0; i < model->GetMeshCount(); i++)
			isLastUsed |= model->GetMaterialForMesh(i) == model->GetMaterials().back();
		if (!isLastUsed) materials--;
		for (size_t i = 0; i < materials; i++)
			add("material/" + std::to_string(i), model->GetMaterials()[i]->Name);
		const auto& colors = model->GetTextures(VizEngine::TextureUse::Color);
		const auto& data = model->GetTextures(VizEngine::TextureUse::Data);
		for (size_t i = 0; i < std::max(colors.size(), data.size()); i++)
			if ((i < colors.size() && colors[i]) || (i < data.size() && data[i])) add("texture/" + std::to_string(i), "");
		return parts;
	}

	std::vector<AssetItem> ListItems(const ProjectFiles& files, const AssetQuery& query)
	{
		std::vector<AssetItem> items;
		const bool isSearch = query.Search.find_first_not_of(' ') != std::string::npos;
		const auto add = [&](const std::string& path, AssetKind kind)
		{
			const std::string folder = GetFolder(path);
			const std::string name = path.substr(folder.empty() ? 0 : folder.size() + 1);
			if (isSearch ? !HasWords(name, query.Search) : folder != query.Folder) return false;
			items.push_back({ path, kind, name });
			return true;
		};

		if (query.Kinds.empty())
			for (const std::string& folder : files.Folders) add(folder, AssetKind::Folder);
		for (const std::string& file : files.Files)
		{
			const AssetKind kind = GetAssetKind(file);
			const bool isWanted = kind == AssetKind::Other ? query.ShowOthers && query.Kinds.empty() : query.Kinds.empty() || query.Kinds.contains(kind);
			if (!isWanted || !add(file, kind) || !query.Open.contains(file)) continue;
			const std::vector<AssetItem> parts = ListParts(file);
			items.insert(items.end(), parts.begin(), parts.end());
		}
		return items;
	}
}
```

**`GetAssetKind()`** looks only at the text. That is important, because it is asked for thousands of files, and also for the ID on its way through the editor.

**`Name`** is the end of the path, but for a part of a model it is the name that the author of the model gave it. So you read "Node 2" or "blinn3-fx" and not `#mesh/0`.

**`ProjectWatch::Update()`** never waits. `std::async()` starts the function in another thread, and `std::future` is the place where the result arrives. With `wait_for(0)`, we only ask whether it is there. The next scan starts one second after the last one has ended, so a slow disk is not read without a pause. If nobody calls `Update()`, because the panel is closed, nothing is read.

`SceneDocument` has had a function that goes through the folder since **Chapter 67e**. Now there are two, so the old one goes:

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff
 // Editor/src/Core/SceneDocument.cpp

 #include "SceneDocument.h"
+#include "AssetList.h"

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Components.h>
...
 		scene.SetActiveCamera(camera);
 	}

-	// Calls the function with each file and folder of the project, as a path that begins with "assets"
-	template <typename Function>
-	static void ForEachEntry(Function function)
-	{
-		const fs::path root = Paths::Resolve("assets");
-		std::error_code error;
-		for (fs::recursive_directory_iterator i(root, fs::directory_options::skip_permission_denied, error), end; !error && i != end; i.increment(error))
-			function(*i, "assets/" + Paths::ToUtf8(i->path().lexically_relative(root)));
-	}
-
-	static std::vector<std::string> Sort(std::vector<std::string> paths)
-	{
-		for (std::string& path : paths)
-			path = Paths::Clean(path);  // With / on every system
-		std::sort(paths.begin(), paths.end());
-		return paths;
-	}
-
 	std::vector<std::string> ListFiles(const std::string& ending)
 	{
-		std::vector<std::string> files;
-		ForEachEntry([&](const fs::directory_entry& entry, const std::string& path)
-		{
-			std::error_code error;
-			if (path.ends_with(ending) && entry.is_regular_file(error)) files.push_back(path);
-		});
-		return Sort(std::move(files));
+		std::vector<std::string> files = ListProject().Files;  // Chapter 72
+		std::erase_if(files, [&](const std::string& file) { return !file.ends_with(ending); });
+		return files;
 	}

 	std::vector<std::string> ListScenes() { return ListFiles(".scene"); }
...

 	std::vector<std::string> ListFolders()
 	{
-		std::vector<std::string> folders = { "assets", "assets/scenes" };
-		ForEachEntry([&](const fs::directory_entry& entry, const std::string& path)
-		{
-			std::error_code error;
-			if (entry.is_directory(error) && path != "assets/scenes") folders.push_back(path);
-		});
-		return Sort(std::move(folders));
+		std::vector<std::string> folders = ListProject().Folders;
+		const auto place = std::lower_bound(folders.begin(), folders.end(), "assets/scenes");
+		if (place == folders.end() || *place != "assets/scenes")
+			folders.insert(place, "assets/scenes");
+		return folders;
 	}
 }
```

The panel also remembers places, for each project and in your user folder. The file has a group for each project, like the marks of **Chapter 71c**:

**Create `Editor/src/Core/BrowserPlaces.h`:**

```cpp
// Editor/src/Core/BrowserPlaces.h
// Chapter 72: Asset Browser — the open folder, the way there, and the favorites.

#pragma once

#include "AssetList.h"

#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	class BrowserPlaces
	{
	public:
		/** @param file Has the places of all projects */
		explicit BrowserPlaces(std::filesystem::path file) : m_File(std::move(file)) {}

		void Load();

		const std::string& GetFolder() const { return m_Way[m_Place]; }
		void Go(const std::string& folder);  // Forgets where Forward() would lead to

		bool CanGo(int steps) const;         // -1: back, 1: forward
		void GoStep(int steps);

		const std::vector<std::string>& GetFavorites() const { return m_Favorites; }
		bool IsFavorite(const std::string& folder) const;
		void SwitchFavorite(const std::string& folder);

		/** Another program can delete the open folder. Then the next one above it opens. */
		void Check(const ProjectFiles& files);

	private:
		void Save() const;

		std::filesystem::path m_File;
		std::vector<std::string> m_Way = { "assets" };
		size_t m_Place = 0;
		std::vector<std::string> m_Favorites;
	};
}
```

**Create `Editor/src/Core/BrowserPlaces.cpp`:**

```cpp
// Editor/src/Core/BrowserPlaces.cpp

#include "BrowserPlaces.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Paths.h>

#include <algorithm>

namespace Editor
{
	struct SavedPlaces
	{
		std::string Folder;
		std::vector<std::string> Favorites;
	};

	static void Describe(VizEngine::FieldFile& file, SavedPlaces& places)
	{
		// Each project has a group of its own, as each scene has in Visibility.cpp
		file.AddGroup(VizEngine::Paths::ToUtf8(VizEngine::Paths::Resolve("assets")), places)
			.Field("Folder", &SavedPlaces::Folder)
			.Field("Favorites", &SavedPlaces::Favorites);
	}

	void BrowserPlaces::Load()
	{
		SavedPlaces places;
		VizEngine::FieldFile file(m_File);
		Describe(file, places);
		file.Read();
		m_Way = { places.Folder.empty() ? "assets" : places.Folder };
		m_Place = 0;
		m_Favorites = places.Favorites;
	}

	void BrowserPlaces::Save() const
	{
		SavedPlaces places{ GetFolder(), m_Favorites };
		VizEngine::FieldFile file(m_File);
		Describe(file, places);
		file.Save();
	}

	void BrowserPlaces::Go(const std::string& folder)
	{
		if (folder == GetFolder()) return;
		m_Way.resize(++m_Place);
		m_Way.push_back(folder);
		Save();
	}

	bool BrowserPlaces::CanGo(int steps) const
	{
		const int place = static_cast<int>(m_Place) + steps;
		return place >= 0 && place < static_cast<int>(m_Way.size());
	}

	void BrowserPlaces::GoStep(int steps)
	{
		if (!CanGo(steps)) return;
		m_Place += steps;
		Save();
	}

	bool BrowserPlaces::IsFavorite(const std::string& folder) const
	{
		return std::find(m_Favorites.begin(), m_Favorites.end(), folder) != m_Favorites.end();
	}

	void BrowserPlaces::SwitchFavorite(const std::string& folder)
	{
		if (std::erase(m_Favorites, folder) == 0)
			m_Favorites.push_back(folder);
		Save();
	}

	void BrowserPlaces::Check(const ProjectFiles& files)
	{
		std::string& folder = m_Way[m_Place];
		while (folder != "assets" && !std::binary_search(files.Folders.begin(), files.Folders.end(), folder))
			folder = folder.starts_with("assets/") ? Editor::GetFolder(folder) : "assets";
	}
}
```

`Go()` works like the history of **Chapter 70e**: a new step in the middle forgets what came after it.

**Update `Editor/CMakeLists.txt`:**

```diff

 # What the editor knows, without any UI (Chapter 67b). The tests use it too, and they have no window
 add_library(EditorCore STATIC
+    src/Core/AssetList.cpp
+    src/Core/AssetList.h
+    src/Core/BrowserPlaces.cpp
+    src/Core/BrowserPlaces.h
     src/Core/Calculation.cpp
     src/Core/Calculation.h
     src/Core/ComponentEditing.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/PlacingTests.cpp
     src/PlayModeTests.cpp
     src/GameScreenTests.cpp
+    src/AssetBrowserTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/AssetBrowserTests.cpp`:**

```cpp
// Tests/src/AssetBrowserTests.cpp
// Chapter 72: Asset Browser — the list of files and the way through the folders.

#include <doctest.h>

#include <Core/AssetList.h>
#include <Core/BrowserPlaces.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Paths.h>

#include <chrono>
#include <filesystem>
#include <fstream>
#include <thread>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

static std::vector<std::string> GetIDs(const std::vector<AssetItem>& items)
{
	std::vector<std::string> ids;
	for (const AssetItem& item : items)
		ids.push_back(item.ID);
	return ids;
}
using Texts = std::vector<std::string>;

TEST_CASE("The text of an ID says what it is and where")
{
	CHECK(GetAssetKind("assets/a.scene") == AssetKind::Scene);
	CHECK(GetAssetKind("assets/a.gltf") == AssetKind::Model);
	CHECK(GetAssetKind("assets/a.glb#mesh/2/1") == AssetKind::Mesh);
	CHECK(GetAssetKind("assets/a.glb#material/0") == AssetKind::Material);
	CHECK(GetAssetKind("assets/a.glb#texture/0") == AssetKind::Texture);
	CHECK(GetAssetKind("builtin/cube") == AssetKind::Mesh);
	CHECK(GetAssetKind("assets/C#/notes.txt") == AssetKind::Other);

	CHECK(GetFile("assets/C#/a.glb#mesh/0") == "assets/C#/a.glb");
	CHECK(GetFolder("assets/models/a.glb#mesh/0") == "assets/models");
	CHECK(GetFolder("assets") == "");
}

struct BrowserFixture
{
	ProjectFiles Files{ { "assets/a.scene", "assets/notes.txt", "assets/wood/Brick Wall.material", "assets/wood/brick.png", "assets/wood/old/brick.hdr" },
		{ "assets", "assets/wood", "assets/wood/old" } };
	AssetQuery Query;

	Texts List() const { return GetIDs(ListItems(Files, Query)); }
};

TEST_CASE_FIXTURE(BrowserFixture, "A folder shows what is directly in it, folders first")
{
	CHECK(List() == Texts{ "assets/wood", "assets/a.scene" });
	Query.ShowOthers = true;
	CHECK(List() == Texts{ "assets/wood", "assets/a.scene", "assets/notes.txt" });
	Query.Folder = "assets/wood";
	CHECK(List() == Texts{ "assets/wood/old", "assets/wood/Brick Wall.material", "assets/wood/brick.png" });
	Query.Kinds = { AssetKind::Texture };
	CHECK(List() == Texts{ "assets/wood/brick.png" });
}

TEST_CASE_FIXTURE(BrowserFixture, "A search looks for words in the names, in all folders")
{
	Query.Search = "BRICK";
	CHECK(List() == Texts{ "assets/wood/Brick Wall.material", "assets/wood/brick.png", "assets/wood/old/brick.hdr" });
	Query.Search = "wall bri";
	CHECK(List() == Texts{ "assets/wood/Brick Wall.material" });
	Query.Search = "brick";
	Query.Kinds = { AssetKind::Sky, AssetKind::Texture };
	CHECK(List() == Texts{ "assets/wood/brick.png", "assets/wood/old/brick.hdr" });
	Query.Search = "  ";  // As good as nothing
	CHECK(List().empty());
}

TEST_CASE_FIXTURE(BrowserFixture, "The tree has each folder once")
{
	Files.Folders = { "assets", "assets/a", "assets/a-b", "assets/a/c" };  // A - comes before a /
	auto folders = GetSubfolders(Files);
	CHECK(folders["assets"] == Texts{ "assets/a", "assets/a-b" });
	CHECK(folders["assets/a"] == Texts{ "assets/a/c" });
}

struct ProjectFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheBrowserTests";
	ProjectFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "assets/models");
		fs::create_directories(Folder / "resources/shaders");
		std::ofstream(Folder / "Game.vizproject") << R"({ "name": "VizPsyche Tests", "assets": "assets" })";
		std::ofstream(Folder / "paths.json") << R"({ "engine": "resources", "project": "Game.vizproject" })";
		REQUIRE(Paths::Init(Folder / "paths.json").empty());
	}
	~ProjectFixture()
	{
		Assets::Clear();
		fs::remove_all(Folder);
	}
	void Write(const std::string& path) { std::ofstream(Paths::Resolve(path)) << "x"; }
};

TEST_CASE_FIXTURE(ProjectFixture, "A new file appears by itself")
{
	Write("assets/models/a.glb");
	CHECK(ListProject() == ProjectFiles{ { "assets/models/a.glb" }, { "assets", "assets/models" } });

	ProjectWatch watch;
	const auto waitForNews = [&](double time)
	{
		for (int i = 0; i < 2000; i++)
		{
			if (watch.Update(time)) return true;
			std::this_thread::sleep_for(std::chrono::milliseconds(1));
		}
		return false;
	};
	CHECK(waitForNews(1.0));
	CHECK(watch.Get().Files == Texts{ "assets/models/a.glb" });
	Write("assets/models/b.glb");
	CHECK_FALSE(watch.Update(1.5));  // Not all the time
	CHECK(waitForNews(3.0));
	CHECK(watch.Get().Files.size() == 2);
}

TEST_CASE_FIXTURE(ProjectFixture, "The way goes back and forward, and a new step ends the old way")
{
	BrowserPlaces places(Folder / "places.json");
	places.Load();
	CHECK(places.GetFolder() == "assets");
	places.Go("assets/a");
	places.Go("assets/a");  // No second step
	places.Go("assets/b");
	places.GoStep(-1);
	CHECK(places.GetFolder() == "assets/a");
	CHECK(places.CanGo(1));
	places.GoStep(-1);
	CHECK_FALSE(places.CanGo(-1));
	places.GoStep(-1);
	CHECK(places.GetFolder() == "assets");
	places.Go("assets/c");
	CHECK_FALSE(places.CanGo(1));
	places.SwitchFavorite("assets/c");
	places.SwitchFavorite("assets/b");
	places.SwitchFavorite("assets/c");

	BrowserPlaces next(Folder / "places.json");
	next.Load();
	CHECK(next.GetFolder() == "assets/c");
	CHECK(next.GetFavorites() == Texts{ "assets/b" });
	next.Check({ {}, { "assets", "assets/b" } });  // Somebody has deleted it
	CHECK(next.GetFolder() == "assets");
}
```

---

## Step 2: Entities from Assets

The menu Create can make a copy of a prefab. We need the same for models:

**Update `Editor/src/Core/SceneEditing.h`:**

```diff
 	/** A copy of a prefab, such as "assets/prefabs/lamp.prefab". */
 	EditResult CreateFromPrefab(VizEngine::Scene& scene, const std::string& path, entt::entity parent, const glm::vec3& place, const EditingOptions& options);

+	// Chapter 72
+	/** Models, prefabs and single meshes. Everything else belongs into a field, or to an object. */
+	bool CanCreateFrom(const std::string& id);
+
+	/**
+	 * New entities. A prefab becomes a copy that stays linked to its file. A model becomes plain entities, one for each node.
+	 * The other parameters are those of CreateEntity().
+	 */
+	EditResult CreateFromAsset(VizEngine::Scene& scene, const std::string& id, entt::entity parent, const glm::vec3& place, const EditingOptions& options);
+
 	/** The entities go below a new one in the middle of them. They stay where they are in the world. */
 	EditResult GroupEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options);

```

**Update `Editor/src/Core/SceneEditing.cpp`:**

```diff
 // Editor/src/Core/SceneEditing.cpp

 #include "SceneEditing.h"
+#include "AssetList.h"
 #include "HierarchyLines.h"
 #include "SceneDocument.h"

...
 		return Finish(scene, copy, parent, place, options);
 	}

+	// Chapter 72
+	bool CanCreateFrom(const std::string& id)
+	{
+		const AssetKind kind = GetAssetKind(id);
+		return kind == AssetKind::Model || kind == AssetKind::Prefab || kind == AssetKind::Mesh;
+	}
+
+	EditResult CreateFromAsset(Scene& scene, const std::string& id, entt::entity parent, const glm::vec3& place, const EditingOptions& options)
+	{
+		if (GetAssetKind(id) == AssetKind::Prefab) return CreateFromPrefab(scene, id, parent, place, options);
+		if (const std::string fault = CheckMove(scene, {}, parent, entt::null); !fault.empty()) return { fault, {} };
+
+		const std::string file = GetFile(id);
+		std::string name = file.substr(file.rfind('/') + 1);
+		name = name.substr(0, name.rfind('.'));
+		if (id.starts_with("builtin/"))
+			return Finish(scene, scene.Add(VizEngine::Assets::GetMesh(id), "Mesh"), parent, place, options);
+		const auto model = VizEngine::Assets::GetModel(file);
+		if (!model) return { file + " cannot be loaded. The console says why.", {} };
+		if (file == id)
+			return Finish(scene, scene.Add(*model, name), parent, place, options);
+
+		for (size_t i = 0; i < model->GetMeshCount(); i++)
+		{
+			if (id != file + "#" + model->GetMeshPart(i)) continue;
+			const entt::entity entity = scene.Add(model->GetMeshes()[i], name);
+			scene.GetRegistry().get<VizEngine::MeshRenderer>(entity).Surface = model->GetMaterialForMesh(i);
+			return Finish(scene, entity, parent, place, options);
+		}
+		return { "There is no mesh " + id + ".", {} };
+	}
+
 	EditResult GroupEntities(Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options)
 	{
 		entt::registry& registry = scene.GetRegistry();
```

A model becomes plain entities, one for each of its nodes, below one with the name of the file (**Chapter 53**). They are not linked to the file, as the copy of a prefab is. If you want to use a chair ten times and change all of them later, make a prefab from the first one (**Chapter 70b**).

`Finish()` gives the new entity a free name and a place, or puts it below its parent, as for the menu Create.

**Update `Editor/src/EntityCommands.h`:**

```diff
 		 */
 		void Apply(const ChangeLine& change, entt::entity copy);

+		/**
+		 * Entities from models, prefabs and meshes (Chapter 72).
+		 * @param before As in CheckMove()
+		 */
+		void Add(const std::vector<std::string>& assets, entt::entity parent = entt::null, entt::entity before = entt::null);
+
+		/** Select what a command has made, or tell why it has made nothing. */
+		void Show(const EditResult& result);
+
 	private:
 		void Create(NewEntity kind);
 		void DrawPrefabs();
...
 		void Delete(bool isCut);
 		void DeleteNow();
 		void DrawDeleteQuestion(const Theme& theme);
-
-		/** Select what a command has made, or tell why it has made nothing. */
-		void Show(const EditResult& result);
 		void Select(const std::vector<entt::entity>& entities);

 		// Chapter 69c
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 		Select(isVisible ? std::vector{ next } : std::vector<entt::entity>());
 		if (isVisible)
 			m_Hierarchy.ShowMain(GetScene(), m_Selection);
+	}
+
+	// Chapter 72
+	void EntityCommands::Add(const std::vector<std::string>& assets, entt::entity parent, entt::entity before)
+	{
+		EditResult all;
+		for (const std::string& asset : assets)
+		{
+			const EditResult result = CreateFromAsset(GetScene(), asset, parent, GetNewPlace(m_Viewport.GetCameraPlace(), Options), Options);
+			if (!result.Fault.empty())
+				all.Fault = result.Fault;
+			if (before != entt::null)
+				MoveEntities(GetScene(), result.Entities, parent, before, false);
+			all.Entities.insert(all.Entities.end(), result.Entities.begin(), result.Entities.end());
+		}
+		Show(all);
 	}

 	void EntityCommands::Show(const EditResult& result)
```

`Add()` takes several assets. Together they are one selection, and one step in the history. `MoveEntities()` puts them in front of the entity that you point to in the hierarchy.

---

## Step 3: The Panel

Icons, and a place in the layout:

**Update `Editor/src/Icons.h`:**

```diff
 namespace Editor::Icons
 {
 	inline constexpr const char* Add = "\xEF\x81\xA7";         // f067 plus
+	inline constexpr const char* Back = "\xEF\x81\xA0";        // f060 arrow-left
 	inline constexpr const char* Bulb = "\xEF\x83\xAB";        // f0eb lightbulb
 	inline constexpr const char* Camera = "\xEF\x80\xBD";      // f03d video
 	inline constexpr const char* Circle = "\xEF\x86\x92";      // f192 circle-dot
...
 	inline constexpr const char* Drop = "\xEE\x92\xB8";        // e4b8 arrows-down-to-line
 	inline constexpr const char* Eye = "\xEF\x81\xAE";         // f06e eye
 	inline constexpr const char* EyeOff = "\xEF\x81\xB0";      // f070 eye-slash
+	inline constexpr const char* File = "\xEF\x85\x9B";        // f15b file
+	inline constexpr const char* Film = "\xEF\x80\x88";        // f008 film
+	inline constexpr const char* Filter = "\xEF\x82\xB0";      // f0b0 filter
+	inline constexpr const char* Folder = "\xEF\x81\xBB";      // f07b folder
+	inline constexpr const char* Forward = "\xEF\x81\xA1";     // f061 arrow-right
 	inline constexpr const char* Globe = "\xEF\x82\xAC";       // f0ac globe
 	inline constexpr const char* Grip = "\xEF\x96\x8E";        // f58e grip-vertical
 	inline constexpr const char* Hold = "\xEF\x81\x8C";        // f04c pause
+	inline constexpr const char* Image = "\xEF\x80\xBE";       // f03e image
 	inline constexpr const char* Keep = "\xEF\x82\x8D";        // f08d thumbtack
 	inline constexpr const char* Link = "\xEF\x83\x81";        // f0c1 link
+	inline constexpr const char* List = "\xEF\x80\xBA";        // f03a list
 	inline constexpr const char* Lock = "\xEF\x80\xA3";        // f023 lock
 	inline constexpr const char* LockOpen = "\xEF\x8F\x81";    // f3c1 lock-open
 	inline constexpr const char* Magnet = "\xEF\x81\xB6";      // f076 magnet
...
 	inline constexpr const char* Move = "\xEF\x82\xB2";        // f0b2 up-down-left-right
 	inline constexpr const char* Numbers = "\xEF\x82\x80";     // f080 chart-bar
 	inline constexpr const char* Options = "\xEF\x87\x9E";     // f1de sliders
+	inline constexpr const char* Palette = "\xEF\x94\xBF";     // f53f palette
 	inline constexpr const char* Play = "\xEF\x81\x8B";        // f04b play
 	inline constexpr const char* Remove = "\xEF\x80\x8D";      // f00d xmark
 	inline constexpr const char* Reset = "\xEF\x83\xA2";       // f0e2 arrow-rotate-left
 	inline constexpr const char* Scale = "\xEF\x90\xA4";       // f424 up-right-and-down-left-from-center
 	inline constexpr const char* Select = "\xEF\x89\x85";      // f245 arrow-pointer
+	inline constexpr const char* Shape = "\xEF\x97\xAE";       // f5ee draw-polygon
 	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
+	inline constexpr const char* Star = "\xEF\x80\x85";        // f005 star
 	inline constexpr const char* Step = "\xEF\x81\x91";        // f051 forward-step
 	inline constexpr const char* Stop = "\xEF\x81\x8D";        // f04d stop
 	inline constexpr const char* Sun = "\xEF\x86\x85";         // f185 sun
 	inline constexpr const char* Surface = "\xEF\x97\xBD";     // f5fd layer-group
 	inline constexpr const char* Target = "\xEF\x81\x9B";      // f05b crosshairs
+	inline constexpr const char* Tiles = "\xEF\x80\x8A";       // f00a table-cells
 	inline constexpr const char* Turn = "\xEF\x8B\xB1";        // f2f1 rotate
 }
```

**Update `Editor/src/Core/Layout.h`:**

```diff
 		bool History = true;    // Chapter 70e
 		bool Statistics = false;  // Chapter 71c
 		bool Game = true;         // Chapter 71g
+		bool Assets = true;       // Chapter 72
 	};

 	struct Layout
```

**Update `Editor/src/Core/Layout.cpp`:**

```diff
 			.Field("Inspector", &OpenPanels::Inspector)
 			.Field("History", &OpenPanels::History)
 			.Field("Statistics", &OpenPanels::Statistics)
-			.Field("Game", &OpenPanels::Game);
+			.Field("Game", &OpenPanels::Game)
+			.Field("Assets", &OpenPanels::Assets);
 	}

 	static void DescribeLayout(VizEngine::FieldFile& file, Layout& layout)
...
 	bool ReadLayout(const std::filesystem::path& file, Layout& layout)
 	{
 		Layout read;
-		read.Open = { false, false, false, false, false, false, false };
+		read.Open = { false, false, false, false, false, false, false, false };
 		VizEngine::FieldFile fields(file);
 		DescribeLayout(fields, read);
 		if (!fields.Read() || read.Places.empty()) return false;
```

Then the payload, for the panel as the source and for all targets:

**Create `Editor/src/Panels/AssetDrag.h`:**

```cpp
// Editor/src/Panels/AssetDrag.h
// Chapter 72: Asset Browser — an asset that somebody drags is only its ID. The place where it is dropped decides what happens.

#pragma once

#include "Core/AssetList.h"

#include <string>
#include <vector>

namespace Editor
{
	inline constexpr const char* AssetPayload = "Assets";  // While they are dragged: a text with one ID per line

	const char* GetIcon(AssetKind kind);

	/** For the item that was drawn last. The first ID is the one below the mouse. */
	void DragAssets(const std::vector<std::string>& ids);

	/** Those that are on their way right now, wherever the mouse is. */
	std::vector<std::string> GetDraggedAssets();

	/** Next to the mouse, below the name of the asset: why it cannot be dropped here. For this frame. */
	void ShowDropFault(const std::string& fault);
	inline constexpr const char* NoAssetsInGame = "Stop the game first. After the stop, the scene is as it was before.";

	/**
	 * Lets the last item take assets of this kind. It has a frame as long as somebody drags one.
	 * @return Those that were dropped on it, in this frame
	 */
	std::vector<std::string> TakeAssets(AssetKind kind);
}
```

**Create `Editor/src/Panels/AssetDrag.cpp`:**

```cpp
// Editor/src/Panels/AssetDrag.cpp

#include "AssetDrag.h"
#include "Icons.h"

#include <imgui.h>

#include <sstream>
#include <utility>

namespace Editor
{
	const char* GetIcon(AssetKind kind)
	{
		switch (kind)
		{
			case AssetKind::Folder: return Icons::Folder;
			case AssetKind::Scene: return Icons::Film;
			case AssetKind::Prefab: return Icons::Cubes;
			case AssetKind::Model: return Icons::Cube;
			case AssetKind::Material: return Icons::Palette;
			case AssetKind::Texture: return Icons::Image;
			case AssetKind::Sky: return Icons::Sky;
			case AssetKind::Mesh: return Icons::Shape;
			case AssetKind::Other: break;
		}
		return Icons::File;
	}

	// The panel with the assets writes the text at the mouse, but the other panels know what is wrong
	static std::string s_Fault;

	void DragAssets(const std::vector<std::string>& ids)
	{
		if (ids.empty() || !ImGui::BeginDragDropSource()) return;
		std::string text;
		for (const std::string& id : ids)
			text += id + "\n";
		ImGui::SetDragDropPayload(AssetPayload, text.data(), text.size());  // ImGui makes a copy
		ImGui::Text("%s  %s", GetIcon(GetAssetKind(ids.front())), ids.front().substr(ids.front().rfind('/', ids.front().find('#')) + 1).c_str());
		if (ids.size() > 1)
			ImGui::TextDisabled("and %zu more", ids.size() - 1);
		if (const std::string fault = std::exchange(s_Fault, ""); !fault.empty())
		{
			ImGui::PushTextWrapPos(20.0f * ImGui::GetFontSize());
			ImGui::TextUnformatted(fault.c_str());
			ImGui::PopTextWrapPos();
		}
		ImGui::EndDragDropSource();
	}

	std::vector<std::string> GetDraggedAssets()
	{
		std::vector<std::string> ids;
		const ImGuiPayload* payload = ImGui::GetDragDropPayload();
		if (!payload || !payload->IsDataType(AssetPayload)) return ids;
		std::istringstream lines(std::string(static_cast<const char*>(payload->Data), payload->DataSize));
		for (std::string id; std::getline(lines, id);)
			ids.push_back(id);
		return ids;
	}

	void ShowDropFault(const std::string& fault)
	{
		s_Fault = fault;
	}

	std::vector<std::string> TakeAssets(AssetKind kind)
	{
		std::vector<std::string> ids = GetDraggedAssets();
		std::erase_if(ids, [kind](const std::string& id) { return GetAssetKind(id) != kind; });
		if (ids.empty()) return ids;

		// So that everybody sees where it can go, before the mouse is there
		ImGui::GetWindowDrawList()->AddRect(ImGui::GetItemRectMin(), ImGui::GetItemRectMax(), ImGui::GetColorU32(ImGuiCol_DragDropTarget, 0.5f), ImGui::GetStyle().FrameRounding);
		if (!ImGui::BeginDragDropTarget()) return {};
		const bool isDropped = ImGui::AcceptDragDropPayload(AssetPayload) != nullptr;
		ImGui::EndDragDropTarget();
		return isDropped ? ids : std::vector<std::string>();
	}
}
```

Several IDs are several lines of text. A file name with a line break would be a problem, but Windows does not allow one, and nobody has one on Linux.

**`ShowDropFault()`** exists because of the text at the mouse. The source writes the name of the asset there. If a target opens a tooltip of its own, one lies on top of the other. So the target only leaves a message, and the source writes both.

**`TakeAssets()`** draws a frame around a field that fits, as soon as the drag begins. So you see where a texture can go before you are there.

Names of files are often too long for a tile. The inspector has a function for this, and the panel can use it too:

**Update `Editor/src/Panels/FieldWidgets.h`:**

```diff
 		bool ColorAxes = true;
 		int Digits = 3;
 	};
+
+	/** The end of a text that is too long, after three dots. Not wider than this. */
+	std::string FitEnd(const std::string& text, float width);

 	class FieldWidgets
 	{
```

**Update `Editor/src/Panels/FieldWidgets.cpp`:**

```diff
 	}

 	// Files of one set often differ only at the end, such as brick_diff.jpg and brick_rough.jpg (Chapter 70c)
-	static std::string FitEnd(const std::string& text, float width)
+	std::string FitEnd(const std::string& text, float width)
 	{
 		if (ImGui::CalcTextSize(text.c_str()).x <= width) return text;
 		size_t start = 0;
```

The panel opens scenes, but the question about unsaved changes belongs to `SceneFiles`:

**Update `Editor/src/SceneFiles.h`:**

```diff

 		void AddCommands(std::vector<Command>& commands);
 		void OnSceneLoaded();
+
+		/** After the question about unsaved changes, if there are any (Chapter 72). */
+		void OpenWhenSaved(const std::string& path) { m_Wanted = path; }

 		/**
 		 * The name of the scene in the menu bar, and the popup that is open.
...

 		std::function<void()> m_Next;  // What the user wanted to do, before the question came
 		std::string m_Opening;         // Empty as soon as the scene is there
+		std::string m_Wanted;          // From another panel. Draw() asks and opens it (Chapter 72)
 		bool m_CanQuit = false;

 		// Chapter 67f
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 		if (!m_Opening.empty())
 			ShowMessage(std::exchange(m_Opening, "") + " cannot be loaded. The console says why.");
 		m_IsUnsaved = m_IsSame = false;
+		if (const std::string wanted = std::exchange(m_Wanted, ""); !wanted.empty())  // Chapter 72
+			WhenSaved([this, wanted] { Open(wanted); });

 		// Questions that nobody has asked for wait until the user is done with the others (Chapter 67f)
 		if (!m_IsPlaying)
```

Why is the path stored, and not opened at once? `Draw()` looks in each frame whether the last scene could be opened. The panels are drawn before it. A scene that is opened in the same frame is not there yet, and the editor would say "cannot be loaded".

Now the panel:

**Create `Editor/src/Panels/AssetPanel.h`:**

```cpp
// Editor/src/Panels/AssetPanel.h
// Chapter 72: Asset Browser — the files of the project, to find them and to drag them to where they are needed.

#pragma once

#include "Core/AssetList.h"
#include "Core/BrowserPlaces.h"
#include "Core/Theme.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Paths.h>

#include <functional>
#include <map>
#include <set>
#include <string>
#include <vector>

struct ImGuiMultiSelectIO;

namespace Editor
{
	struct AssetOptions
	{
		bool Tiles = true;         // Otherwise a list
		float TileSize = 6.0f;     // In letters
		bool ShowFolders = true;   // The tree on the left
		bool ShowKind = true;
		bool ShowOthers = false;   // Files that the engine does not know
	};

	class AssetPanel
	{
	public:
		AssetOptions Options;

		static constexpr const char* Name = "Assets";

		// What the panel cannot do itself
		std::function<void(const std::string& path)> OpenScene;
		std::function<void(const std::vector<std::string>& ids)> AddToScene;

		void Load() { m_Places.Load(); }

		/** @param canAdd False while the game plays */
		void Draw(bool& isOpen, bool canAdd, const Theme& theme);

		/** Goes to the folder of an asset and selects it. */
		void Show(const std::string& id);

		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		void DrawTop();
		void DrawWay();
		void DrawFilter();
		void DrawFolders();
		void DrawFolder(const std::string& folder);
		void DrawBottom();

		void DrawItems(const Theme& theme);
		void DrawList(const Theme& theme, const ImGuiMultiSelectIO& io);
		void DrawTiles(const Theme& theme, const ImGuiMultiSelectIO& io);
		void UseItem(const AssetItem& item);
		void DrawArrow(const AssetItem& item, float x, float y);
		void DrawMenu();
		void ApplyRequests(const ImGuiMultiSelectIO& io);
		std::vector<std::string> GetSelected(const std::string& first) const;

		void Go(const std::string& folder);
		void Open(const AssetItem& item);
		void OpenLater(const AssetItem& item) { m_Next = [this, item] { Open(item); }; }

		ProjectWatch m_Watch;
		BrowserPlaces m_Places{ VizEngine::Paths::GetUserFile(".assets.json") };
		std::map<std::string, std::vector<std::string>> m_Subfolders;

		AssetQuery m_Query;
		char m_Search[128] = "";
		std::vector<AssetItem> m_Items;
		bool m_IsListOld = true;

		std::set<std::string> m_Selected;
		std::string m_Main;          // The one that was selected last
		std::string m_Dragged;       // Its line stays alive, also if somebody scrolls
		std::string m_ScrollTo;
		bool m_ShowsFolder = true;   // Open the tree down to the folder
		bool m_CanAdd = true;
		std::function<void()> m_Next;  // After the list, because it can change it
	};
}
```

We go through the source file in parts. First the frame of the panel:

**Create `Editor/src/Panels/AssetPanel.cpp`:**

```cpp
// Editor/src/Panels/AssetPanel.cpp

#define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
#include "AssetPanel.h"
#include "AssetDrag.h"
#include "Core/SceneEditing.h"
#include "FieldWidgets.h"
#include "Icons.h"

#include <VizEngine/Engine.h>
#include <VizEngine/GUI/Inspector.h>
#include <VizEngine/GUI/UIManager.h>

#include <imgui.h>
#include <imgui_internal.h>  // Rectangles

#include <algorithm>
#include <utility>

namespace Editor
{
	static constexpr AssetKind s_Kinds[] = { AssetKind::Scene, AssetKind::Prefab, AssetKind::Model, AssetKind::Material, AssetKind::Texture, AssetKind::Sky };

	// The same in all themes, so that one learns them
	static ImU32 GetColor(AssetKind kind, const Theme& theme)
	{
		switch (kind)
		{
			case AssetKind::Scene: return IM_COL32(222, 122, 98, 255);
			case AssetKind::Prefab: return IM_COL32(110, 160, 230, 255);
			case AssetKind::Model: return IM_COL32(90, 180, 170, 255);
			case AssetKind::Mesh: return IM_COL32(90, 180, 170, 255);
			case AssetKind::Material: return IM_COL32(205, 125, 190, 255);
			case AssetKind::Texture: return IM_COL32(130, 180, 90, 255);
			case AssetKind::Sky: return IM_COL32(215, 170, 80, 255);
			default: return ImGui::ColorConvertFloat4ToU32(ImVec4(theme.DimText.r, theme.DimText.g, theme.DimText.b, 1.0f));
		}
	}

	// =========================================================================
	// The Panel
	// =========================================================================

	void AssetPanel::Draw(bool& isOpen, bool canAdd, const Theme& theme)
	{
		if (!isOpen) return;
		if (!ImGui::Begin(Name, &isOpen))
		{
			ImGui::End();
			return;
		}
		m_CanAdd = canAdd;
		if (m_Watch.Update(ImGui::GetTime()))
		{
			m_Subfolders = GetSubfolders(m_Watch.Get());
			m_IsListOld = true;
		}
		if (!m_Watch.Get().Folders.empty())
			m_Places.Check(m_Watch.Get());

		// The two additional buttons of many mice, as in a web browser
		if (ImGui::IsWindowHovered(ImGuiHoveredFlags_ChildWindows))
		{
			if (ImGui::IsMouseClicked(3)) m_Next = [this] { m_Places.GoStep(-1); m_ShowsFolder = true; };
			if (ImGui::IsMouseClicked(4)) m_Next = [this] { m_Places.GoStep(1); m_ShowsFolder = true; };
		}

		DrawTop();
		const float bottom = ImGui::GetFrameHeightWithSpacing();
		if (Options.ShowFolders)
		{
			if (ImGui::BeginChild("Folders", ImVec2(13.0f * ImGui::GetFontSize(), -bottom), ImGuiChildFlags_ResizeX | ImGuiChildFlags_Borders))
				DrawFolders();
			ImGui::EndChild();
			ImGui::SameLine();
		}
		if (ImGui::BeginChild("Items", ImVec2(0.0f, -bottom), ImGuiChildFlags_Borders, ImGuiWindowFlags_NoMove))
			DrawItems(theme);
		const bool wantsMenu = ImGui::IsWindowHovered() && ImGui::IsMouseReleased(ImGuiMouseButton_Right);
		ImGui::EndChild();
		// Not inside the files, or a click in the menu would begin a new selection there, which closes it
		if (wantsMenu)
			ImGui::OpenPopup("Menu");
		DrawMenu();
		DrawBottom();
		ImGui::End();

		if (const auto next = std::exchange(m_Next, {})) next();
	}

	void AssetPanel::Go(const std::string& folder)
	{
		m_Places.Go(folder);
		m_Search[0] = '\0';
		m_ShowsFolder = true;
	}

	void AssetPanel::Open(const AssetItem& item)
	{
		if (item.Kind == AssetKind::Folder)
			Go(item.ID);
		else if (item.Kind == AssetKind::Scene && m_CanAdd)
			OpenScene(item.ID);
		else if (CanCreateFrom(item.ID) && m_CanAdd)
			AddToScene({ item.ID });
	}

	void AssetPanel::Show(const std::string& id)
	{
		const std::string file = GetFile(id);
		Go(GetFolder(id));
		m_Query.Kinds.clear();
		if (file != id)
			m_Query.Open.insert(file);
		if (GetAssetKind(id) == AssetKind::Other)
			Options.ShowOthers = true;
		m_IsListOld = true;
		m_Selected = { id };
		m_Main = m_ScrollTo = id;
		ImGui::SetWindowFocus(Name);
	}

```

**`m_Next`** is a pattern that you know from the inspector. A click on a folder changes the list, but the list is being drawn. So the click only says what to do, and it happens at the end.

**Continue `Editor/src/Panels/AssetPanel.cpp`:**

```cpp
	// ----- The row on top -----

	void AssetPanel::DrawTop()
	{
		for (const int step : { -1, 1 })
		{
			ImGui::BeginDisabled(!m_Places.CanGo(step));
			if (ImGui::Button(step < 0 ? Icons::Back : Icons::Forward))
				m_Next = [this, step] { m_Places.GoStep(step); m_ShowsFolder = true; };
			ImGui::EndDisabled();
			ImGui::SetItemTooltip(step < 0 ? "Back" : "Forward");
			ImGui::SameLine();
		}
		DrawWay();

		const ImGuiStyle& style = ImGui::GetStyle();
		const float search = 13.0f * ImGui::GetFontSize();
		const float button = ImGui::GetFrameHeight();
		const float right = ImGui::GetWindowWidth() - style.WindowPadding.x - search - 3.0f * (button + style.ItemSpacing.x);
		ImGui::SameLine(std::max(right, ImGui::GetCursorPosX()));
		ImGui::SetNextItemWidth(search);
		ImGui::InputTextWithHint("##Search", "Search in all folders", m_Search, sizeof(m_Search), ImGuiInputTextFlags_EscapeClearsAll);

		ImGui::SameLine();
		ImGui::PushStyleColor(ImGuiCol_Button, ImGui::GetStyleColorVec4(m_Query.Kinds.empty() ? ImGuiCol_Button : ImGuiCol_ButtonActive));
		if (ImGui::Button(Icons::Filter, ImVec2(button, 0.0f)))
			ImGui::OpenPopup("Filter");
		ImGui::PopStyleColor();
		ImGui::SetItemTooltip("Only some kinds");
		DrawFilter();

		ImGui::SameLine();
		if (ImGui::Button(Options.Tiles ? Icons::List : Icons::Tiles, ImVec2(button, 0.0f)))
			Options.Tiles = !Options.Tiles;
		ImGui::SetItemTooltip(Options.Tiles ? "Show a list" : "Show tiles");

		ImGui::SameLine();
		if (ImGui::Button(Icons::Options, ImVec2(button, 0.0f)))
			ImGui::OpenPopup("Options");
		ImGui::SetItemTooltip("Options, also in the preferences");
		if (ImGui::BeginPopup("Options"))
		{
			VizEngine::FieldFile fields{ std::filesystem::path() };  // Only for the names, as in the hierarchy
			DescribeOptions(fields);
			for (const VizEngine::ComponentField& field : fields.GetGroups()[0].Type.Fields)
			{
				ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
				VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(&Options));
			}
			ImGui::EndPopup();
		}
	}

	// assets > models > Duck. Each part is a button
	void AssetPanel::DrawWay()
	{
		const std::string folder = m_Places.GetFolder();
		const bool isFavorite = m_Places.IsFavorite(folder);
		ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
		ImGui::PushStyleColor(ImGuiCol_Text, ImGui::GetStyleColorVec4(isFavorite ? ImGuiCol_CheckMark : ImGuiCol_TextDisabled));
		if (ImGui::Button(Icons::Star))
			m_Places.SwitchFavorite(folder);
		ImGui::PopStyleColor();
		ImGui::SetItemTooltip(isFavorite ? "Remove this folder from the favorites" : "Add this folder to the favorites");

		for (size_t end = folder.find('/');; end = folder.find('/', end + 1))
		{
			const std::string path = folder.substr(0, end);
			ImGui::SameLine(0.0f, 0.0f);
			if (ImGui::Button((path.substr(path.rfind('/') + 1) + "##" + path).c_str()))
				m_Next = [this, path] { Go(path); };
			if (end == std::string::npos) break;
			ImGui::SameLine(0.0f, 0.0f);
			ImGui::TextUnformatted(">");
		}
		ImGui::PopStyleColor();
	}

	void AssetPanel::DrawFilter()
	{
		if (!ImGui::BeginPopup("Filter")) return;
		ImGui::PushItemFlag(ImGuiItemFlags_AutoClosePopups, false);
		if (ImGui::MenuItem("All", nullptr, m_Query.Kinds.empty()))
		{
			m_Query.Kinds.clear();
			m_IsListOld = true;
		}
		ImGui::Separator();
		for (const AssetKind kind : s_Kinds)
		{
			const std::string label = std::string(GetIcon(kind)) + "  " + GetKindName(kind);
			if (!ImGui::MenuItem(label.c_str(), nullptr, m_Query.Kinds.contains(kind))) continue;
			if (m_Query.Kinds.erase(kind) == 0)
				m_Query.Kinds.insert(kind);
			m_IsListOld = true;
		}
		ImGui::PopItemFlag();
		ImGui::EndPopup();
	}

```

**Continue `Editor/src/Panels/AssetPanel.cpp`:**

```cpp
	// ----- The tree on the left -----

	void AssetPanel::DrawFolders()
	{
		if (!m_Places.GetFavorites().empty())
		{
			ImGui::TextDisabled("%s  Favorites", Icons::Star);
			for (const std::string& folder : m_Places.GetFavorites())
			{
				if (ImGui::Selectable((std::string(Icons::Folder) + "  " + folder.substr(folder.rfind('/') + 1) + "##Favorite " + folder).c_str(), folder == m_Places.GetFolder()))
					m_Next = [this, folder] { Go(folder); };
				ImGui::SetItemTooltip("%s", folder.c_str());
			}
			ImGui::Separator();
		}
		DrawFolder("assets");
		m_ShowsFolder = false;
	}

	void AssetPanel::DrawFolder(const std::string& folder)
	{
		const std::string& current = m_Places.GetFolder();
		const auto below = m_Subfolders.find(folder);
		ImGuiTreeNodeFlags flags = ImGuiTreeNodeFlags_OpenOnArrow | ImGuiTreeNodeFlags_OpenOnDoubleClick | ImGuiTreeNodeFlags_SpanAvailWidth;
		if (below == m_Subfolders.end()) flags |= ImGuiTreeNodeFlags_Leaf;
		if (folder == current) flags |= ImGuiTreeNodeFlags_Selected;
		if (folder == "assets") flags |= ImGuiTreeNodeFlags_DefaultOpen;
		if (m_ShowsFolder && current.starts_with(folder + "/"))
			ImGui::SetNextItemOpen(true);
		const bool isOpen = ImGui::TreeNodeEx(folder.c_str(), flags, "%s  %s", Icons::Folder, folder.substr(folder.rfind('/') + 1).c_str());
		if (ImGui::IsItemClicked() && !ImGui::IsItemToggledOpen())
			m_Next = [this, folder] { Go(folder); };
		if (m_ShowsFolder && folder == current)
			ImGui::SetScrollHereY();
		if (ImGui::BeginPopupContextItem())
		{
			if (ImGui::MenuItem(m_Places.IsFavorite(folder) ? "Remove from the Favorites" : "Add to the Favorites"))
				m_Next = [this, folder] { m_Places.SwitchFavorite(folder); };
			ImGui::EndPopup();
		}
		if (!isOpen) return;
		if (below != m_Subfolders.end())
			for (const std::string& each : below->second) DrawFolder(each);
		ImGui::TreePop();
	}

	void AssetPanel::DrawBottom()
	{
		ImGui::AlignTextToFramePadding();
		const std::string count = std::to_string(m_Items.size()) + (m_Items.size() == 1 ? " item" : " items");
		if (m_Selected.size() > 1)
			ImGui::TextDisabled("%s, %zu selected", count.c_str(), m_Selected.size());
		else
			ImGui::TextDisabled("%s%s%s", count.c_str(), m_Selected.empty() ? "" : "   ", m_Selected.empty() ? "" : m_Selected.begin()->c_str());
		if (!Options.Tiles) return;
		const float width = 8.0f * ImGui::GetFontSize();
		ImGui::SameLine(ImGui::GetWindowWidth() - ImGui::GetStyle().WindowPadding.x - width);
		ImGui::SetNextItemWidth(width);
		ImGui::SliderFloat("##Size", &Options.TileSize, 4.0f, 14.0f, "", ImGuiSliderFlags_AlwaysClamp);
		ImGui::SetItemTooltip("Size of the tiles");
	}

```

In the tree, a click opens the folder on the right, and only the arrow or a double click opens the branch.

**Continue `Editor/src/Panels/AssetPanel.cpp`:**

```cpp
	// =========================================================================
	// The Files
	// =========================================================================

	void AssetPanel::DrawItems(const Theme& theme)
	{
		if (m_IsListOld || m_Query.Folder != m_Places.GetFolder() || m_Query.Search != m_Search || m_Query.ShowOthers != Options.ShowOthers)
		{
			const bool isOther = m_Query.Folder != m_Places.GetFolder() || m_Query.Search != m_Search;
			m_Query.Folder = m_Places.GetFolder();
			m_Query.Search = m_Search;
			m_Query.ShowOthers = Options.ShowOthers;
			m_Items = ListItems(m_Watch.Get(), m_Query);
			m_IsListOld = false;
			if (isOther)
				ImGui::SetScrollY(0.0f);
			// Nothing that nobody sees stays selected
			std::set<std::string> visible;
			for (const AssetItem& item : m_Items)
				if (m_Selected.contains(item.ID)) visible.insert(item.ID);
			m_Selected = std::move(visible);
		}

		// A press on a file can be the begin of a drag, so the click counts when the button is up. The rectangle begins between the files
		ImGuiMultiSelectFlags flags = ImGuiMultiSelectFlags_ClearOnEscape | ImGuiMultiSelectFlags_ClearOnClickVoid | ImGuiMultiSelectFlags_SelectOnClickRelease;
		flags |= Options.Tiles ? ImGuiMultiSelectFlags_BoxSelect2d | ImGuiMultiSelectFlags_NavWrapX : ImGuiMultiSelectFlags_BoxSelect1d;
		if (ImGui::IsDragDropActive())
			flags &= ~ImGuiMultiSelectFlags_ClearOnEscape;  // It only ends the drag
		const ImGuiMultiSelectIO* io = ImGui::BeginMultiSelect(flags, static_cast<int>(m_Selected.size()), static_cast<int>(m_Items.size()));
		ApplyRequests(*io);
		if (Options.Tiles)
			DrawTiles(theme, *io);
		else
			DrawList(theme, *io);
		ApplyRequests(*ImGui::EndMultiSelect());
		if (!ImGui::IsDragDropActive())
			m_Dragged.clear();
		m_ScrollTo.clear();

		if (m_Items.empty())
			ImGui::TextDisabled(m_Search[0] != '\0' || !m_Query.Kinds.empty() ? "Nothing found" : "This folder is empty");
	}

	void AssetPanel::ApplyRequests(const ImGuiMultiSelectIO& io)
	{
		for (const ImGuiSelectionRequest& request : io.Requests)
		{
			if (request.Type == ImGuiSelectionRequestType_SetAll)
			{
				m_Selected.clear();
				for (size_t i = 0; request.Selected && i < m_Items.size(); i++)
					m_Selected.insert(m_Items[i].ID);
				continue;
			}
			const int last = std::min(static_cast<int>(request.RangeLastItem), static_cast<int>(m_Items.size()) - 1);
			for (int i = static_cast<int>(request.RangeFirstItem); i <= last; i++)
			{
				if (request.Selected)
					m_Selected.insert(m_Items[i].ID);
				else
					m_Selected.erase(m_Items[i].ID);
			}
			if (request.Selected && last >= 0)
				m_Main = m_Items[request.RangeDirection < 0 ? static_cast<int>(request.RangeFirstItem) : last].ID;
		}
	}

```

The list is made only when something has changed. For 36,000 files that takes 8 ms, which is too much for each frame.

**The selection** uses the functions of ImGui for many items. ImGui does not know our files. It counts lines, and sends us requests such as "select 3 to 7". This gives us Shift, Ctrl, the arrow keys and a rectangle with the mouse.

**`SelectOnClickRelease`** is there because of the drag. Without it, a press on a tile that is not selected begins the rectangle, and you can only drag what was selected before.

**Continue `Editor/src/Panels/AssetPanel.cpp`:**

```cpp
	// Without folders and files that the engine does not know, because nobody can use them
	std::vector<std::string> AssetPanel::GetSelected(const std::string& first) const
	{
		const auto isAsset = [](const AssetItem& item) { return item.Kind != AssetKind::Folder && item.Kind != AssetKind::Other; };
		std::vector<std::string> ids;
		for (const AssetItem& item : m_Items)
		{
			if (!isAsset(item) || (item.ID != first && !(m_Selected.contains(first) && m_Selected.contains(item.ID)))) continue;
			ids.insert(item.ID == first ? ids.begin() : ids.end(), item.ID);
		}
		return ids;
	}

	// Lines that ImGui has to see, also if they are not visible
	static void Include(ImGuiListClipper& clipper, const std::vector<AssetItem>& items, const std::string& id, int columns)
	{
		if (id.empty()) return;
		const auto item = std::find_if(items.begin(), items.end(), [&](const AssetItem& each) { return each.ID == id; });
		if (item != items.end())
			clipper.IncludeItemByIndex(static_cast<int>(item - items.begin()) / columns);
	}

	// What mouse and keyboard do with the item that was drawn last
	void AssetPanel::UseItem(const AssetItem& item)
	{
		const bool isDouble = ImGui::IsItemHovered() && ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left);
		const bool isEntered = ImGui::IsItemFocused() && ImGui::IsKeyPressed(ImGuiKey_Enter, false);
		if (isDouble || isEntered)
			OpenLater(item);
		if (item.ID == m_ScrollTo)
			ImGui::SetScrollHereY();
		DragAssets(GetSelected(item.ID));
		if (ImGui::IsItemActive() && ImGui::IsDragDropActive())
			m_Dragged = item.ID;
	}

	// Shows the parts of a model
	void AssetPanel::DrawArrow(const AssetItem& item, float x, float y)
	{
		if (item.Kind != AssetKind::Model) return;
		const bool isOpen = m_Query.Open.contains(item.ID);
		ImGui::SetCursorScreenPos(ImVec2(x, y));
		ImGui::PushStyleVar(ImGuiStyleVar_FramePadding, ImVec2(0.0f, 0.0f));
		ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
		if (ImGui::ArrowButtonEx("##Parts", isOpen ? ImGuiDir_Down : ImGuiDir_Right, ImVec2(ImGui::GetFontSize(), ImGui::GetFontSize())))
		{
			m_Next = [this, id = item.ID]
			{
				if (m_Query.Open.erase(id) == 0)
					m_Query.Open.insert(id);
				m_IsListOld = true;
			};
		}
		ImGui::PopStyleColor();
		ImGui::PopStyleVar();
		ImGui::SetItemTooltip(isOpen ? "Hide its parts" : "Show its meshes, materials and textures");
	}

```

**`GetSelected()`** gives everything that is selected if the file below the mouse belongs to it, and only this file if not. The one below the mouse comes first, because some places take only one.

**Continue `Editor/src/Panels/AssetPanel.cpp`:**

```cpp
	void AssetPanel::DrawList(const Theme& theme, const ImGuiMultiSelectIO& io)
	{
		const bool isSearch = m_Search[0] != '\0';
		if (!ImGui::BeginTable("List", 3, ImGuiTableFlags_Resizable | ImGuiTableFlags_NoBordersInBody)) return;
		ImGui::TableSetupColumn("Name", ImGuiTableColumnFlags_WidthStretch, 2.0f);
		ImGui::TableSetupColumn("Kind", ImGuiTableColumnFlags_WidthFixed | (Options.ShowKind ? 0 : ImGuiTableColumnFlags_Disabled), 5.0f * ImGui::GetFontSize());
		ImGui::TableSetupColumn("Folder", ImGuiTableColumnFlags_WidthStretch | (isSearch ? 0 : ImGuiTableColumnFlags_Disabled), 2.0f);
		ImGuiListClipper clipper;
		clipper.Begin(static_cast<int>(m_Items.size()));
		if (io.RangeSrcItem >= 0)
			clipper.IncludeItemByIndex(std::min(static_cast<int>(io.RangeSrcItem), static_cast<int>(m_Items.size()) - 1));
		Include(clipper, m_Items, m_Dragged, 1);
		Include(clipper, m_Items, m_ScrollTo, 1);
		const float letter = ImGui::GetFontSize();
		while (clipper.Step())
		{
			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
			{
				const AssetItem& item = m_Items[i];
				ImGui::PushID(item.ID.c_str());
				ImGui::TableNextRow();
				ImGui::TableNextColumn();
				const ImVec2 corner = ImGui::GetCursorScreenPos();
				ImGui::SetNextItemSelectionUserData(i);
				ImGui::SetNextItemAllowOverlap();
				ImGui::Selectable("##Item", m_Selected.contains(item.ID), ImGuiSelectableFlags_SpanAllColumns);
				UseItem(item);
				ImGui::SetItemTooltip("%s", item.ID.c_str());
				ImGui::SameLine(0.0f, 0.0f);
				DrawArrow(item, corner.x, corner.y);
				const float left = corner.x + (item.IsPart ? 2.4f : 1.2f) * letter;
				ImDrawList* list = ImGui::GetWindowDrawList();
				list->AddText(ImVec2(left, corner.y), GetColor(item.Kind, theme), GetIcon(item.Kind));
				ImGui::SetCursorScreenPos(ImVec2(left + 1.6f * letter, corner.y));
				ImGui::TextUnformatted(FitEnd(item.Name, ImGui::GetContentRegionAvail().x).c_str());
				if (ImGui::TableNextColumn())
					ImGui::TextDisabled("%s", GetKindName(item.Kind));
				if (ImGui::TableNextColumn())
					ImGui::TextDisabled("%s", FitEnd(GetFolder(item.ID), ImGui::GetContentRegionAvail().x).c_str());
				ImGui::PopID();
			}
		}
		ImGui::EndTable();
	}

	void AssetPanel::DrawTiles(const Theme& theme, const ImGuiMultiSelectIO& io)
	{
		const ImGuiStyle& style = ImGui::GetStyle();
		const float letter = ImGui::GetFontSize(), line = ImGui::GetTextLineHeight();
		const float padding = 0.3f * letter;
		const float width = Options.TileSize * letter;
		const float picture = 0.75f * width;
		const ImVec2 size(width, picture + (Options.ShowKind ? 3.0f : 2.0f) * line + 2.0f * padding);
		const float gap = style.ItemSpacing.x;
		const int columns = std::max(1, static_cast<int>((ImGui::GetContentRegionAvail().x + gap) / (width + gap)));
		const int rows = (static_cast<int>(m_Items.size()) + columns - 1) / columns;

		ImGuiListClipper clipper;
		clipper.Begin(rows, size.y + gap);
		if (io.RangeSrcItem >= 0 && !m_Items.empty())
			clipper.IncludeItemByIndex(std::min(static_cast<int>(io.RangeSrcItem) / columns, rows - 1));
		Include(clipper, m_Items, m_Dragged, columns);
		Include(clipper, m_Items, m_ScrollTo, columns);
		const ImVec2 start = ImGui::GetCursorScreenPos();
		while (clipper.Step())
		{
			for (int i = clipper.DisplayStart * columns; i < std::min(clipper.DisplayEnd * columns, static_cast<int>(m_Items.size())); i++)
			{
				const AssetItem& item = m_Items[i];
				const ImVec2 corner = start + ImVec2(static_cast<float>(i % columns) * (width + gap), static_cast<float>(i / columns) * (size.y + gap));
				const ImVec2 end = corner + size;
				ImGui::PushID(item.ID.c_str());
				ImGui::SetCursorScreenPos(corner);

				ImDrawList* list = ImGui::GetWindowDrawList();
				list->AddRectFilled(corner, end, ImGui::GetColorU32(ImGuiCol_FrameBg, item.IsPart ? 0.5f : 1.0f), style.FrameRounding);
				ImGui::SetNextItemSelectionUserData(i);
				ImGui::SetNextItemAllowOverlap();
				ImGui::Selectable("##Item", m_Selected.contains(item.ID), ImGuiSelectableFlags_None, size);
				UseItem(item);
				ImGui::SetItemTooltip("%s", item.ID.c_str());

				const float big = 0.45f * width;
				const char* icon = GetIcon(item.Kind);
				const ImVec2 iconSize = ImGui::GetFont()->CalcTextSizeA(big, FLT_MAX, 0.0f, icon);
				list->AddText(ImGui::GetFont(), big, corner + ImVec2(0.5f * (width - iconSize.x), 0.5f * (picture - iconSize.y)), GetColor(item.Kind, theme), icon);

				// Two lines. The end of a name says more than the middle, such as brick_wall_diff.jpg
				const float space = width - 2.0f * padding;
				const char* text = item.Name.c_str();
				const char* rest = text;
				ImGui::GetFont()->CalcTextSizeA(letter, space, 0.0f, text, nullptr, &rest);
				const ImVec2 place = corner + ImVec2(padding, picture + padding);
				list->AddText(place, ImGui::GetColorU32(ImGuiCol_Text), text, rest);
				if (*rest)
					list->AddText(place + ImVec2(0.0f, line), ImGui::GetColorU32(ImGuiCol_Text), FitEnd(rest, space).c_str());
				if (Options.ShowKind)
					list->AddText(place + ImVec2(0.0f, 2.0f * line), ImGui::GetColorU32(ImGuiCol_TextDisabled), GetKindName(item.Kind));
				DrawArrow(item, end.x - letter - padding, corner.y + padding);
				ImGui::PopID();
			}
		}
	}

```

**`ImGuiListClipper`** calls us only for the lines that are visible. A folder with 10,000 files costs less than a millisecond. But ImGui must also see the item that you are dragging, or it ends the drag when you scroll it away. So `Include()` adds it.

**Continue `Editor/src/Panels/AssetPanel.cpp`:**

```cpp
	void AssetPanel::DrawMenu()
	{
		if (!ImGui::BeginPopup("Menu")) return;
		const auto item = std::find_if(m_Items.begin(), m_Items.end(), [this](const AssetItem& each) { return each.ID == m_Main; });
		if (item == m_Items.end() || !m_Selected.contains(m_Main))
		{
			ImGui::MenuItem("Nothing is selected", nullptr, false, false);
			ImGui::EndPopup();
			return;
		}

		if (item->Kind == AssetKind::Folder || item->Kind == AssetKind::Scene)
		{
			if (ImGui::MenuItem("Open", nullptr, false, item->Kind == AssetKind::Folder || m_CanAdd))
				OpenLater(*item);
		}
		std::vector<std::string> objects = GetSelected(item->ID);
		std::erase_if(objects, [](const std::string& id) { return !CanCreateFrom(id); });
		if (!objects.empty() && ImGui::MenuItem("Add to the Scene", nullptr, false, m_CanAdd))
			m_Next = [this, objects] { AddToScene(objects); };
		if (item->Kind == AssetKind::Folder && ImGui::MenuItem(m_Places.IsFavorite(item->ID) ? "Remove from the Favorites" : "Add to the Favorites"))
			m_Places.SwitchFavorite(item->ID);
		if (m_Search[0] != '\0' && ImGui::MenuItem("Show in Its Folder"))
			m_Next = [this, id = item->ID] { Show(id); };
		if (ImGui::MenuItem("Copy the Path"))
			ImGui::SetClipboardText(item->ID.c_str());
		ImGui::EndPopup();
	}

	void AssetPanel::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Assets", Options)
			.Field("Tiles", &AssetOptions::Tiles).Help("Otherwise, the files are a list")
			.Field("Tile Size", &AssetOptions::TileSize, { 4.0f, 14.0f })
			.Field("Folder Tree", &AssetOptions::ShowFolders)
			.Field("Kind", &AssetOptions::ShowKind).Help("Say what each file is")
			.Field("Other Files", &AssetOptions::ShowOthers).Help("Also files that the engine does not know");
	}
}
```

Now the application:

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/Visibility.h"
 #include "EntityCommands.h"
 #include "Layouts.h"
+#include "Panels/AssetPanel.h"
 #include "Panels/ConsolePanel.h"
 #include "Panels/GamePanel.h"
 #include "Panels/HierarchyPanel.h"
...
 		StatisticsPanel m_Statistics;  // Chapter 71c
 		unsigned int m_TypedField = 0;

+		// Chapter 72
+		void ConnectAssets();
+		AssetPanel m_Assets;
+
 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
 		bool m_ResetLayout = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff

 		m_Viewport.Create(m_Entities.Options, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); });
 		m_Game.Create();  // Chapter 71g
+		ConnectAssets();  // Chapter 72
 		m_Appearance.LoadFonts();
 		AddCommands();
 		LoadPreferences();
...
 		hook.UserData = this;
 		hook.Callback = [](ImGuiContext*, ImGuiContextHook* self) { static_cast<EditorApp*>(self->UserData)->BetweenFrames(); };
 		m_Hook = ImGui::AddContextHook(ImGui::GetCurrentContext(), &hook);
+	}
+
+	// Chapter 72
+	void EditorApp::ConnectAssets()
+	{
+		m_Assets.Load();
+		m_Assets.OpenScene = [this](const std::string& path) { m_SceneFiles.OpenWhenSaved(path); };
+		m_Assets.AddToScene = [this](const std::vector<std::string>& ids) { m_Entities.Add(ids); };
 	}

 	void EditorApp::BetweenFrames()
...
 		addSwitch("Window", InspectorPanel::Name, "", m_Open.Inspector);
 		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
 		addSwitch("Window", GamePanel::Name, "", m_Open.Game);  // Chapter 71g
+		addSwitch("Window", AssetPanel::Name, "", m_Open.Assets);  // Chapter 72
 		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
 		addSwitch("Window", HistoryPanel::Name, "", m_Open.History);
 		addSwitch("Window", StatisticsPanel::Name, "", m_Open.Statistics);  // Chapter 71c
...
 		m_Game.DescribeOptions(m_File);  // Chapter 71g
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
+		m_Assets.DescribeOptions(m_File);  // Chapter 72
 		m_Console.DescribeOptions(m_File);
 		m_Idle.DescribeOptions(m_File);
 		m_Preferences.AddKeys(m_File, m_Commands);
...
 		// ImGui would also run it behind a popup that waits for an answer (Chapter 67e)
 		const bool gameHasInput = m_Game.HasInput();  // Chapter 71g
 		if (!m_Preferences.IsWaitingForKey() && (gameHasInput || !Input::IsCursorCaptured()) && !ImGui::GetTopMostPopupModal()
-			&& !m_Viewport.Handles.GetDragged())  // Chapter 71d
+			&& !m_Viewport.Handles.GetDragged() && !ImGui::IsDragDropActive())  // Chapters 71d and 72
 			RunShortcuts(m_Commands, gameHasInput);
 		PlacePanels();
 		if ((m_Whole == ViewportPanel::Name && !m_Open.Viewport) || (m_Whole == GamePanel::Name && !m_Open.Game))
...
 		m_Viewport.PreviewRatio = m_Game.GetScreen().GetRatio();
 		m_Viewport.Draw(show(ViewportPanel::Name, m_Open.Viewport), m_Whole == ViewportPanel::Name, scene, m_Selection, m_Visibility, m_Commands, theme);
 		m_Game.Draw(show(GamePanel::Name, m_Open.Game), m_Play.IsPlaying(), m_Whole == GamePanel::Name, GetKeys("Free the Mouse"), m_Viewport.Options);
+		m_Assets.Draw(show(AssetPanel::Name, m_Open.Assets), !m_Play.IsActive(), theme);  // Chapter 72
 		m_Console.Draw(show(ConsolePanel::Name, m_Open.Console), m_Appearance);
 		m_History.Draw(show(HistoryPanel::Name, m_Open.History), m_SceneFiles);
 		m_Statistics.Draw(show(StatisticsPanel::Name, m_Open.Statistics), scene, m_Viewport.GetView(), m_Visibility, m_Selection.GetEntities(scene));  // Chapter 71c
...
 			ImGui::DockBuilderDockWindow(InspectorPanel::Name, right);
 			ImGui::DockBuilderDockWindow(ViewportPanel::Name, rest);
 			ImGui::DockBuilderDockWindow(GamePanel::Name, rest);  // Chapter 71g
+			ImGui::DockBuilderDockWindow(AssetPanel::Name, bottom);  // Chapter 72
 			ImGui::DockBuilderDockWindow(ConsolePanel::Name, bottom);
 			ImGui::DockBuilderDockWindow(HistoryPanel::Name, history);
 			ImGui::DockBuilderDockWindow(StatisticsPanel::Name, bottom);  // A tab next to the console (Chapter 71c)
...
 			PlaceNewPanel(space, HistoryPanel::Name, ConsolePanel::Name, ImGuiDir_Right);
 			PlaceNewPanel(space, StatisticsPanel::Name, ConsolePanel::Name, ImGuiDir_None);
 			PlaceNewPanel(space, GamePanel::Name, ViewportPanel::Name, ImGuiDir_None);  // Chapter 71g
+			PlaceNewPanel(space, AssetPanel::Name, ConsolePanel::Name, ImGuiDir_None);  // Chapter 72
 		}
 		// Only kept alive while one panel fills the window: the others know their places, and nothing is drawn (Chapter 71g)
 		ImGui::DockSpaceOverViewport(space, nullptr, m_Whole.empty() ? ImGuiDockNodeFlags_None
```

The panel does not know scenes, history or commands. `ConnectAssets()` tells it what to call. The commands rest during a drag, as with the handles of **Chapter 71d**.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Commands.cpp
     src/Commands.h
     src/Icons.h
+    src/Panels/AssetDrag.cpp
+    src/Panels/AssetDrag.h
+    src/Panels/AssetPanel.cpp
+    src/Panels/AssetPanel.h
     src/Panels/FieldWidgets.cpp
     src/Panels/FieldWidgets.h
     src/Panels/FilePlace.cpp
```

Build and start the editor. The panel is in front of the console. You can look around, open the parts of a model, and open a scene or add a prefab with a double click. You can also drag, but no place takes anything yet.

---

## Step 4: Into the Fields

**Update `Editor/src/Panels/FieldWidgets.cpp`:**

```diff
 // Editor/src/Panels/FieldWidgets.cpp

 #include "FieldWidgets.h"
+#include "AssetDrag.h"
 #include "Core/ComponentEditing.h"
 #include "HierarchyPanel.h"
 #include "Icons.h"
...
 		return prefabs;
 	}

+	// ----- Assets for fields (Chapter 72) -----
+
+	template <typename Value> constexpr AssetKind KindOf = AssetKind::Other;  // A field that takes no asset
+	template <> constexpr AssetKind KindOf<std::shared_ptr<VizEngine::Mesh>> = AssetKind::Mesh;
+	template <> constexpr AssetKind KindOf<std::shared_ptr<VizEngine::Material>> = AssetKind::Material;
+	template <> constexpr AssetKind KindOf<std::shared_ptr<VizEngine::Texture>> = AssetKind::Texture;
+	template <> constexpr AssetKind KindOf<std::shared_ptr<VizEngine::Sky>> = AssetKind::Sky;
+	template <> constexpr AssetKind KindOf<std::shared_ptr<const VizEngine::Prefab>> = AssetKind::Prefab;
+	template <> constexpr AssetKind KindOf<VizEngine::SceneLink> = AssetKind::Scene;
+
+	// nullptr after a typing error or for a broken file. Then the old value stays, and the console says why
+	template <typename Asset>
+	static std::shared_ptr<Asset> LoadAsset(const std::string& id, VizEngine::TextureUse use)
+	{
+		using VizEngine::Assets;
+		if constexpr (std::is_same_v<Asset, VizEngine::Mesh>)
+		{
+			const auto mesh = Assets::GetMesh(id);
+			return mesh->IsMissing() ? nullptr : mesh;
+		}
+		else if constexpr (std::is_same_v<Asset, const VizEngine::Prefab>)
+		{
+			const auto prefab = Assets::GetPrefab(id);
+			return VizEngine::IsPrefabMissing(prefab) ? nullptr : prefab;
+		}
+		else if constexpr (std::is_same_v<Asset, VizEngine::Material>)
+			return Assets::GetMaterial(id);
+		else if constexpr (std::is_same_v<Asset, VizEngine::Texture>)
+			return Assets::GetTexture(id, use);
+		else
+			return Assets::GetSky(id);
+	}
+
 	template <typename Asset>
 	void FieldWidgets::DrawValue(std::shared_ptr<Asset>* value)
 	{
 		constexpr bool isPrefab = std::is_same_v<Asset, const VizEngine::Prefab>;
-		constexpr bool isMesh = std::is_same_v<Asset, VizEngine::Mesh>;
 		constexpr bool isMaterial = std::is_same_v<Asset, VizEngine::Material>;
 		constexpr bool isTexture = std::is_same_v<Asset, VizEngine::Texture>;
 		const std::string id = *value ? VizEngine::Assets::FindID(*value) : "";
...
 		{
 			if (const auto dropped = FindPrefabs(*m_Scene, TakeDropped(m_Scene->GetRegistry())); !dropped.empty()) SetAll(dropped.front());
 		}
+		if (const auto dropped = TakeAssets(KindOf<std::shared_ptr<Asset>>); !dropped.empty())  // Chapter 72
+		{
+			if (const auto asset = LoadAsset<Asset>(dropped.front(), m_Place.Field->Use)) SetAll(asset);
+		}
 		if (!isChosen) return;

 		const std::string name = m_Picker.GetChosen().Folder + m_Picker.GetChosen().Name;
 		if (name == "None" && !isMaterial)
 			SetAll(std::shared_ptr<Asset>());
-		else if constexpr (isMesh)
-		{
-			// After a typing error, the old one stays. The console says why
-			if (const auto mesh = VizEngine::Assets::GetMesh(name); !mesh->IsMissing()) SetAll(mesh);
-		}
-		else if constexpr (isMaterial)
-			SetAll(VizEngine::Assets::GetMaterial(name));
-		else if constexpr (isTexture)
-			SetAll(VizEngine::Assets::GetTexture(name, m_Place.Field->Use));
-		else if constexpr (isPrefab)
-		{
-			if (const auto prefab = VizEngine::Assets::GetPrefab(name); !VizEngine::IsPrefabMissing(prefab)) SetAll(prefab);
-		}
-		else
-			SetAll(VizEngine::Assets::GetSky(name));
+		else if (const auto asset = LoadAsset<Asset>(name, m_Place.Field->Use))
+			SetAll(asset);
 	}

 	// Chapter 70d
...
 			return items;
 		});
 		if (!value->Path.empty() && !m_IsMixed) ImGui::SetItemTooltip("%s", value->Path.c_str());
+		if (const auto dropped = TakeAssets(AssetKind::Scene); !dropped.empty()) SetAll(VizEngine::SceneLink{ dropped.front() });  // Chapter 72
 		if (!isChosen) return;
 		const std::string path = m_Picker.GetChosen().Folder + m_Picker.GetChosen().Name;
 		SetAll(VizEngine::SceneLink{ path == "None" ? "" : path });
...
 			added = TakeDropped(registry);
 		else if constexpr (std::is_same_v<Element, std::shared_ptr<const VizEngine::Prefab>>)
 			added = FindPrefabs(*m_Scene, TakeDropped(registry));
+		// Chapter 72
+		if constexpr (KindOf<Element> == AssetKind::Scene)
+		{
+			for (const std::string& path : TakeAssets(KindOf<Element>)) added.push_back({ path });
+		}
+		else if constexpr (KindOf<Element> != AssetKind::Other)
+		{
+			for (const std::string& asset : TakeAssets(KindOf<Element>))
+				if (const auto loaded = LoadAsset<typename Element::element_type>(asset, m_Place.Field->Use)) added.push_back(loaded);
+		}

 		if (isPressed && !isSameCount)
 			SetAll(std::vector<Element>(*list));
```

**`KindOf`** connects two worlds: the type of a C++ field, and the kind of an asset. This is the only line that a new kind of field needs.

**`LoadAsset()`** was the end of `DrawValue()` before, for the names that you choose from the list. Now both ways use it. If a file is broken, it returns `nullptr`, and the field keeps its old value.

A list takes all files that you drag at once. That is why `TakeAssets()` returns several.

---

## Step 5: Into the Scene

The handles know since **Chapter 71e** how an object stands on a surface. The new object needs exactly that, but it has no handles. So we take the calculation out of `Gizmo`:

**Update `Editor/src/Core/Gizmo.h`:**

```diff
 	{
 		glm::vec3 Point = glm::vec3(0.0f);
 		glm::vec3 Normal = glm::vec3(0.0f, 1.0f, 0.0f);
+		entt::entity Entity = entt::null;  // Chapter 72
 	};

 	/** Between points of the world and points of the screen. */
...
 	};

 	void DescribeGizmoOptions(VizEngine::FieldFile& file, GizmoOptions& options);
+
+	/** How something has to move and turn to stand on a surface (Chapter 72). */
+	struct Placement
+	{
+		glm::vec3 Way = glm::vec3(0.0f);
+		glm::mat3 Turn = glm::mat3(1.0f);
+	};
+
+	/**
+	 * @param corners Of the boxes around it, at its old place
+	 * @param middle What stands at the point of the surface, with its axes
+	 * @param grid Where the steps begin. Empty: no steps
+	 */
+	Placement GetPlacement(const GizmoOptions& options, const Surface& surface, const std::vector<glm::vec3>& corners, const glm::vec3& middle,
+		const glm::mat3& axes, const std::optional<glm::vec3>& grid);

 	struct GizmoHandle
 	{
```

**Update `Editor/src/Core/Gizmo.cpp`:**

```diff
 		return glm::mat3(glm::rotate(glm::mat4(1.0f), std::atan2(sine, cosine), axis));
 	}

-	void Gizmo::DragOnSurface(Scene& scene, const Surface& surface, bool useSteps)
+	Placement GetPlacement(const GizmoOptions& options, const Surface& surface, const std::vector<glm::vec3>& corners, const glm::vec3& middle,
+		const glm::mat3& axes, const std::optional<glm::vec3>& grid)
 	{
 		const glm::vec3 normal = surface.Normal;
 		glm::vec3 point = surface.Point;
-		if (useSteps)
+		if (grid)
 		{
 			// Steps along the two axes that fit the surface best. The third one follows, so the point stays on a slope
 			const glm::vec3 size = glm::abs(normal);
 			const int up = size.y >= size.x && size.y >= size.z ? 1 : size.x >= size.z ? 0 : 2;
-			const glm::vec3 start = Options.OnGrid ? glm::vec3(0.0f) : m_Start.Middle;
 			for (int i = 0; i < 3; i++)
 			{
 				if (i == up) continue;
-				point[i] = start[i] + Round(surface.Point[i] - start[i], Options.MoveStep);
+				point[i] = (*grid)[i] + Round(surface.Point[i] - (*grid)[i], options.MoveStep);
 				point[up] -= normal[i] * (point[i] - surface.Point[i]) / normal[up];
 			}
 		}

+		const glm::mat3 turn = options.TurnToSurface ? GetTurn(axes[1], normal, axes[0]) : glm::mat3(1.0f);
+		float lowest = 0.0f;
+		if (options.Touching == GizmoOptions::Box && !corners.empty())
+		{
+			lowest = std::numeric_limits<float>::max();
+			for (const glm::vec3& corner : corners)
+				lowest = std::min(lowest, glm::dot(normal, turn * (corner - middle)));
+		}
+		return { point + (options.Distance - lowest) * normal - middle, turn };
+	}
+
+	void Gizmo::DragOnSurface(Scene& scene, const Surface& surface, bool useSteps)
+	{
 		// Always from the start, so the way of the mouse over other surfaces does not count
-		const glm::mat3 turn = Options.TurnToSurface ? GetTurn(m_Start.OwnAxes[1], normal, m_Start.OwnAxes[0]) : glm::mat3(1.0f);
-		float lowest = 0.0f;
-		if (Options.Touching == GizmoOptions::Box && !m_Corners.empty())
-		{
-			lowest = std::numeric_limits<float>::max();
-			for (const glm::vec3& corner : m_Corners)
-				lowest = std::min(lowest, glm::dot(normal, turn * (corner - m_Start.Middle)));
-		}
-		const glm::vec3 way = point + (Options.Distance - lowest) * normal - m_Start.Middle;
+		const std::optional<glm::vec3> grid = useSteps ? std::optional(Options.OnGrid ? glm::vec3(0.0f) : m_Start.Middle) : std::nullopt;
+		const auto [way, turn] = GetPlacement(Options, surface, m_Corners, m_Start.Middle, m_Start.OwnAxes, grid);
 		m_Numbers = fmt::format("X {}  Y {}  Z {} m", ToText(way.x), ToText(way.y), ToText(way.z));

 		for (const Target& target : m_Targets)
```

The function has the same lines as before. Only the values that came from the drag of a handle are parameters now. As a gift, the dragged object obeys the same options: the distance to the surface, steps, and "Turn to the Surface".

For a material, we need to know what is below the mouse:

**Update `Editor/src/Core/Surfaces.h`:**

```diff
 		 */
 		SurfaceFinder(const VizEngine::Scene& scene, const std::vector<entt::entity>& ignored, const entt::sparse_set& hidden);

-		void Add(const VizEngine::Triangles& triangles, const VizEngine::Bounds& bounds, const glm::mat4& world);
+		void Add(const VizEngine::Triangles& triangles, const VizEngine::Bounds& bounds, const glm::mat4& world, entt::entity entity = entt::null);

 		/** The first surface on the way. Its direction points to the side from which the ray comes. */
 		std::optional<Surface> Find(const Ray& ray) const;
...
 			const VizEngine::Triangles* Shape;
 			VizEngine::Bounds Box;
 			glm::mat4 ToMesh;  // From the world
+			entt::entity Entity;  // Chapter 72
 		};
 		std::vector<Object> m_Objects;
 	};
```

**Update `Editor/src/Core/Surfaces.cpp`:**

```diff
 		for (entt::entity entity : scene.GetRegistry().view<const VizEngine::MeshRenderer>())
 		{
 			if (const VizEngine::Mesh* mesh = GetMesh(scene, entity); mesh && !air.contains(entity) && !hidden.contains(entity))
-				Add(mesh->GetTriangles(), mesh->GetBounds(), scene.ComputeWorldMatrix(entity));
+				Add(mesh->GetTriangles(), mesh->GetBounds(), scene.ComputeWorldMatrix(entity), entity);
 		}
 	}

-	void SurfaceFinder::Add(const VizEngine::Triangles& triangles, const Bounds& bounds, const glm::mat4& world)
+	void SurfaceFinder::Add(const VizEngine::Triangles& triangles, const Bounds& bounds, const glm::mat4& world, entt::entity entity)
 	{
 		if (std::abs(glm::determinant(glm::mat3(world))) < 1e-20f) return;  // A scale of 0. There is no way back
-		m_Objects.push_back({ &triangles, bounds, glm::inverse(world) });
+		m_Objects.push_back({ &triangles, bounds, glm::inverse(world), entity });
 	}

 	// Where the ray enters the box. 0 if it starts inside
...
 			glm::vec3 normal = glm::normalize(glm::transpose(glm::mat3(candidate.Target->ToMesh)) * hit->Normal);
 			if (glm::dot(normal, ray.Direction) > 0.0f)
 				normal = -normal;
-			best = Surface{ ray.Origin + hit->Distance * ray.Direction, normal };
+			best = Surface{ ray.Origin + hit->Distance * ray.Direction, normal, candidate.Target->Entity };
 		}
 		return best;
 	}
```

Then the object itself:

**Create `Editor/src/Core/AssetPlacing.h`:**

```cpp
// Editor/src/Core/AssetPlacing.h
// Chapter 72: Asset Browser — what happens to the scene when somebody drops an asset into it.

#pragma once

#include "Gizmo.h"
#include "SceneEditing.h"

#include <VizEngine/Core/Scene.h>

#include <string>
#include <vector>

namespace Editor
{
	/** The photo becomes the sky of the scene. @return Why it cannot, or an empty text */
	std::string UseSky(VizEngine::Scene& scene, const std::string& id);

	/**
	 * The object that is below the mouse while somebody drags its asset. It is in the scene, so it looks as it will look.
	 * But until the drop, no file and no step of the history contains it.
	 */
	class DraggedObject
	{
	public:
		/**
		 * Once per frame. The first call makes the object.
		 * @param ground Height of the floor, for a ray that meets nothing
		 * @return Why there is no object, or an empty text
		 */
		std::string Move(VizEngine::Scene& scene, const std::string& id, const Ray& ray, float ground, const entt::sparse_set& hidden,
			const GizmoOptions& handles, bool useSteps, const EditingOptions& options);

		/** From now on, it is an entity like all others. */
		EditResult Drop(VizEngine::Scene& scene);

		void Remove(VizEngine::Scene& scene);

	private:
		std::string m_Asset;
		std::string m_Fault;
		VizEngine::UUID m_ID;  // Another scene can come during the drag

		// As it was made
		VizEngine::Transform m_Start;
		std::vector<glm::vec3> m_Corners;
	};
}
```

**Create `Editor/src/Core/AssetPlacing.cpp`:**

```cpp
// Editor/src/Core/AssetPlacing.cpp

#include "AssetPlacing.h"
#include "Surfaces.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>

#include <utility>

namespace Editor
{
	using VizEngine::Assets;
	using VizEngine::Scene;

	std::string UseSky(Scene& scene, const std::string& id)
	{
		entt::registry& registry = scene.GetRegistry();
		// The one that the renderer takes
		const auto skies = registry.view<VizEngine::Environment>(entt::exclude<VizEngine::Inactive>);
		entt::entity entity = skies.begin() != skies.end() ? *skies.begin() : entt::entity(entt::null);
		if (entity != entt::null && registry.all_of<VizEngine::Atmosphere>(entity))
			return "This scene computes its sky from the sun. Remove the Atmosphere of the sky first, then it can use a photo.";
		if (entity == entt::null)
		{
			entity = scene.Create("Sky");
			registry.emplace<VizEngine::Environment>(entity).IBLIntensity = 1.0f;
		}
		registry.get<VizEngine::Environment>(entity).SkyPtr = Assets::GetSky(id);
		return "";
	}

	// Where the ray meets the floor. If it goes up, a place in front of the camera
	static Surface MeetGround(const Ray& ray, float height, float distance)
	{
		const float way = ray.Direction.y != 0.0f ? (height - ray.Origin.y) / ray.Direction.y : -1.0f;
		return { ray.Origin + (way > 0.0f && way < 1000.0f ? way : distance) * ray.Direction };
	}

	std::string DraggedObject::Move(Scene& scene, const std::string& id, const Ray& ray, float ground, const entt::sparse_set& hidden,
		const GizmoOptions& handles, bool useSteps, const EditingOptions& options)
	{
		entt::registry& registry = scene.GetRegistry();
		// After a fault, not again in each frame
		if (id != m_Asset || (m_Fault.empty() && scene.Find(m_ID) == entt::null))
		{
			Remove(scene);
			m_Asset = id;
			const EditResult result = CreateFromAsset(scene, id, entt::null, glm::vec3(0.0f), options);
			m_Fault = result.Fault;
			if (result.Entities.empty()) return m_Fault;
			const entt::entity entity = result.Entities.front();
			registry.emplace<VizEngine::Transient>(entity);
			m_ID = scene.GetID(entity);
			m_Start = registry.get<VizEngine::Transform>(entity);
			m_Corners = GetCorners(scene, { entity });
		}
		const entt::entity entity = scene.Find(m_ID);
		if (entity == entt::null) return m_Fault;

		const Surface surface = SurfaceFinder(scene, { entity }, hidden).Find(ray).value_or(MeetGround(ray, ground, options.Distance));
		const glm::mat3 axes(VizEngine::Transform(glm::vec3(0.0f), m_Start.Rotation).GetModelMatrix());
		const Placement placement = GetPlacement(handles, surface, m_Corners, m_Start.Position, axes, useSteps ? std::optional(glm::vec3(0.0f)) : std::nullopt);
		VizEngine::Transform& transform = registry.get<VizEngine::Transform>(entity);
		transform.Position = m_Start.Position + placement.Way;
		if (handles.TurnToSurface)
			transform.Rotation = GetClosestAngles(placement.Turn * axes, m_Start.Rotation);
		return "";
	}

	EditResult DraggedObject::Drop(Scene& scene)
	{
		const entt::entity entity = scene.Find(m_ID);
		const std::string fault = std::exchange(*this, {}).m_Fault;
		if (entity == entt::null) return { fault, {} };
		scene.GetRegistry().remove<VizEngine::Transient>(entity);
		return { "", { entity } };
	}

	void DraggedObject::Remove(Scene& scene)
	{
		if (const entt::entity entity = scene.Find(m_ID); entity != entt::null)
			scene.Remove(entity);
		*this = {};
	}
}
```

**`Move()`** makes the object at the first call, and after that only moves it. It keeps the UUID (**Chapter 59**) and no `entt::entity`. If a new build of the game loads the scene again during the drag, the entity is gone. `Find()` returns nothing then, and the object is made once more.

**The object itself is ignored** when we look for the surface. Otherwise it would stand on itself, and climb towards the camera in each frame.

**`UseSky()`** takes the environment that the renderer takes: the first one that is switched on. The Sandbox has three of them. If we took any, the photo could go to one that is switched off, and nothing would change in the picture.

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff

 #pragma once

+#include "Core/AssetPlacing.h"
 #include "Core/EditorCamera.h"
 #include "Core/Gizmo.h"
 #include "Core/Picking.h"
...
 		Gizmo Handles;               // Chapter 71d
 		std::optional<glm::vec3> FrameColor;  // Chapter 71f
 		float PreviewRatio = 16.0f / 9.0f;    // Chapter 71g
+		std::function<void(const EditResult&)> OnDropped;  // Chapter 72
+		bool CanAddAssets = true;             // Not while the game plays

 		static constexpr const char* Name = "Viewport";

...
 		std::function<void(const std::string&)> m_ShowFault;
 		bool m_WantsCopy = false;                   // Shift was down, and the mouse has not moved yet
 		std::vector<VizEngine::UUID> m_Originals;   // What was selected before the copies
+
+		// Chapter 72
+		void TakeAsset(VizEngine::Scene& scene);
+		void TakeMaterial(VizEngine::Scene& scene, const std::string& id, bool isDropped);
+		DraggedObject m_Object;
+		bool m_IsAssetHere = false;  // Over the picture, in this frame
 	};
 }
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff

 #define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
 #include "ViewportPanel.h"
+#include "AssetDrag.h"
 #include "Commands.h"
 #include "Core/IconImage.h"
 #include "Core/SceneStatistics.h"
...
 #include "Icons.h"
 #include "PanelWindow.h"

+#include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Input.h>
 #include <VizEngine/Core/Paths.h>
...

 	bool ViewportPanel::Update(VizEngine::Scene& scene, Selection& selection, const Theme& theme)
 	{
+		// The mouse has left the picture, or the drag is over (Chapter 72)
+		if (!std::exchange(m_IsAssetHere, false))
+			m_Object.Remove(scene);
+
 		// Chapter 71
 		const bool isChanged = std::exchange(m_WasListUsed, false) | ApplyAnswer(scene, selection) | UpdateCopy(scene, selection);
 		if (isChanged)
...
 		Handles.Update(scene, selection, m_View->Hidden, GetGizmoView());
 		Handles.Begin(handle, ToGlm(ImGui::GetIO().MouseClickedPos[ImGuiMouseButton_Left]), GetCorners(scene, selection.GetOutermost(scene)));
 		return false;
+	}
+
+	// ----- Assets (Chapter 72) -----
+
+	// Right after HandleMouse(), whose button is still the last item
+	void ViewportPanel::TakeAsset(VizEngine::Scene& scene)
+	{
+		const std::vector<std::string> ids = GetDraggedAssets();
+		if (ids.empty() || !ImGui::BeginDragDropTarget()) return;
+		const std::string& id = ids.front();
+		const AssetKind kind = GetAssetKind(id);
+		const ImGuiPayload* payload = nullptr;
+		if (CanCreateFrom(id) || kind == AssetKind::Material || kind == AssetKind::Sky)
+			payload = ImGui::AcceptDragDropPayload(AssetPayload, ImGuiDragDropFlags_AcceptBeforeDelivery | ImGuiDragDropFlags_AcceptNoDrawDefaultRect);
+		if (payload && !CanAddAssets)
+			ShowDropFault(NoAssetsInGame);
+		else if (payload && kind == AssetKind::Material)
+			TakeMaterial(scene, id, payload->IsDelivery());
+		else if (payload && kind == AssetKind::Sky)
+		{
+			if (const std::string fault = payload->IsDelivery() ? UseSky(scene, id) : ""; !fault.empty())
+				m_ShowFault(fault);
+		}
+		else if (payload)
+		{
+			m_IsAssetHere = true;
+			const std::string fault = m_Object.Move(scene, id, GetGizmoView().GetRay(ToGlm(ImGui::GetMousePos())), Grid.Height, m_View->Hidden,
+				Handles.Options, Handles.Options.Steps != ImGui::GetIO().KeyCtrl, *m_Editing);
+			if (payload->IsDelivery())
+				OnDropped(m_Object.Drop(scene));
+			else if (!fault.empty())
+				ShowDropFault(fault);
+			else if (ids.size() > 1)
+				ShowDropFault("Only this one. The hierarchy takes several.");
+		}
+		ImGui::EndDragDropTarget();
+	}
+
+	// The object below the mouse gets it. A locked one lets it through, like a click
+	void ViewportPanel::TakeMaterial(VizEngine::Scene& scene, const std::string& id, bool isDropped)
+	{
+		entt::sparse_set ignored;
+		for (const entt::sparse_set* entities : { &m_View->Hidden, &m_View->Locked })
+			for (entt::entity entity : *entities)
+				if (!ignored.contains(entity)) ignored.push(entity);
+		const auto surface = SurfaceFinder(scene, {}, ignored).Find(GetGizmoView().GetRay(ToGlm(ImGui::GetMousePos())));
+		if (!surface) return;
+		m_Pointed = surface->Entity;
+		if (isDropped)
+			scene.GetRegistry().get<VizEngine::MeshRenderer>(surface->Entity).Surface = VizEngine::Assets::GetMaterial(id);
 	}

 	// ----- Helpers (Chapter 71b) -----
...
 				m_Size = ToGlm(size);
 				Handles.Update(scene, selection, m_View->Hidden, GetGizmoView());  // Chapter 71d
 				HandleMouse(scene, selection, corner, size);  // Chapter 71
+				TakeAsset(scene);  // Chapter 72
 				DrawPreview(corner, size);  // Chapter 71g
 				DrawHandles(theme);
 				DrawIsolation(corner, size, visibility);
```

**When does the object disappear?** There are many ways to end a drag: Escape, a drop in another panel, or the mouse just leaves the picture. We do not look for any of them. `TakeAsset()` says in each frame that the asset is here. When it stops, `Update()` removes the object.

**`AcceptBeforeDelivery`** makes ImGui give us the payload while the button is still down. `IsDelivery()` is true in the one frame when it is let go.

**A material** changes nothing before the drop. The object below the mouse only gets the outline of **Chapter 71**. A locked object lets the mouse through, as it does with a click (**Chapter 71c**). Then the material goes to what is behind it.

The hierarchy takes models and prefabs, on a line or between two:

**Update `Editor/src/Panels/HierarchyPanel.h`:**

```diff
 		/** What is in the menu of a right click. isOnLine is false in the empty space. */
 		std::function<void(bool isOnLine)> DrawMenu;

+		// Chapter 72
+		std::function<void(const std::vector<std::string>& assets, entt::entity parent, entt::entity before)> AddAssets;
+		bool CanAddAssets = true;  // Not while the game plays
+
 	private:
 		void DrawTop(VizEngine::Scene& scene, const Selection& selection);
 		void DrawLines(VizEngine::Scene& scene, Selection& selection, const Theme& theme);
...
 		void DropOnLine(VizEngine::Scene& scene, const Theme& theme, const HierarchyLine& line);
 		void DropBelowAll(VizEngine::Scene& scene, const Theme& theme, float top);
 		bool Drop(VizEngine::Scene& scene, entt::entity parent, entt::entity before);
+		bool DropAssets(VizEngine::Scene& scene, entt::entity parent, entt::entity before);  // Chapter 72
+		std::function<void()> m_Next;

 		std::vector<HierarchyLine> m_Lines;  // New in each frame
 		std::set<VizEngine::UUID> m_Open;    // The branches
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 // Editor/src/Panels/HierarchyPanel.cpp

 #include "HierarchyPanel.h"
+#include "AssetDrag.h"
 #include "Core/SceneEditing.h"
 #include "Icons.h"

...
 		m_Visibility = &visibility;
 		CountChanges(scene, changes);
 		DrawLines(scene, selection, theme);
+		if (const auto next = std::exchange(m_Next, {})) next();

 		// Not inside the list, because a command can delete the entity whose line is drawn right now (Chapter 69b)
 		if (ImGui::IsItemHovered() && ImGui::IsMouseReleased(ImGuiMouseButton_Right))
...

 		// Near an edge, a dragged entity moves the list
 		const ImGuiPayload* payload = ImGui::GetDragDropPayload();
-		if (payload && payload->IsDataType(EntityPayload))
+		if (payload && (payload->IsDataType(EntityPayload) || payload->IsDataType(AssetPayload)))
 		{
 			const float edge = 2.0f * ImGui::GetFontSize();
 			const float top = ImGui::GetMousePos().y - ImGui::GetWindowPos().y;
...
 	{
 		const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(EntityPayload,
 			ImGuiDragDropFlags_AcceptBeforeDelivery | ImGuiDragDropFlags_AcceptNoDrawDefaultRect);
-		if (!payload) return false;
+		if (!payload) return DropAssets(scene, parent, before);  // Chapter 72

 		// The scene can come again while somebody drags
 		const auto* first = static_cast<const entt::entity*>(payload->Data);
...
 			if (parent != entt::null && Options.Follow)
 				m_Open.insert(scene.GetID(parent));
 		}
+		return true;
+	}
+
+	// Chapter 72
+	bool HierarchyPanel::DropAssets(Scene& scene, entt::entity parent, entt::entity before)
+	{
+		std::vector<std::string> assets = GetDraggedAssets();
+		std::erase_if(assets, [](const std::string& id) { return !CanCreateFrom(id); });
+		if (assets.empty()) return false;
+		const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(AssetPayload,
+			ImGuiDragDropFlags_AcceptBeforeDelivery | ImGuiDragDropFlags_AcceptNoDrawDefaultRect);
+		if (!payload) return false;
+
+		m_NextDropFault = CanAddAssets ? CheckMove(scene, {}, parent, before) : NoAssetsInGame;
+		if (!m_NextDropFault.empty())
+			ShowDropFault(m_NextDropFault);
+		else if (payload->IsDelivery())
+			m_Next = [this, assets, parent, before] { AddAssets(assets, parent, before); };  // The lines are still being drawn
 		return true;
 	}

```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Assets.Load();
 		m_Assets.OpenScene = [this](const std::string& path) { m_SceneFiles.OpenWhenSaved(path); };
 		m_Assets.AddToScene = [this](const std::vector<std::string>& ids) { m_Entities.Add(ids); };
+		m_Hierarchy.AddAssets = [this](const std::vector<std::string>& ids, entt::entity parent, entt::entity before) { m_Entities.Add(ids, parent, before); };
+		m_Viewport.OnDropped = [this](const EditResult& result) { m_Entities.Show(result); };
 	}

 	void EditorApp::BetweenFrames()
...
 		if (wasStarting && !m_Play.IsPlaying())
 			m_SceneFiles.ShowMessage("The first scene cannot be loaded. The console says why.");
 		ReturnFromGame();  // Chapter 71g
-		m_Entities.CanWriteFiles = !m_Play.IsActive();
+		m_Entities.CanWriteFiles = m_Hierarchy.CanAddAssets = m_Viewport.CanAddAssets = !m_Play.IsActive();
 		m_Viewport.FrameColor = m_Play.IsActive() && m_Play.Options.ShowFrame ? std::optional(GetPlayColor()) : std::nullopt;
 		m_Game.FrameColor = m_Viewport.FrameColor;  // Chapter 71g

```

While the game plays, nothing can be added to the scene, because it would be gone after the stop (**Chapter 71f**). A field may still get another material, as any value may change during the game.

**Update `Editor/CMakeLists.txt`:**

```diff
 add_library(EditorCore STATIC
     src/Core/AssetList.cpp
     src/Core/AssetList.h
+    src/Core/AssetPlacing.cpp
+    src/Core/AssetPlacing.h
     src/Core/BrowserPlaces.cpp
     src/Core/BrowserPlaces.h
     src/Core/Calculation.cpp
```

**Update `Tests/src/AssetBrowserTests.cpp`:**

```diff
 // Tests/src/AssetBrowserTests.cpp
-// Chapter 72: Asset Browser — the list of files and the way through the folders.
+// Chapter 72: Asset Browser — the list of files, the way through the folders, and an object that somebody drags.

 #include <doctest.h>

 #include <Core/AssetList.h>
+#include <Core/AssetPlacing.h>
 #include <Core/BrowserPlaces.h>

 #include <VizEngine/Core/Assets.h>
+#include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Core/Prefab.h>
+#include <VizEngine/Core/SceneFile.h>

 #include <chrono>
 #include <filesystem>
...
 	next.Check({ {}, { "assets", "assets/b" } });  // Somebody has deleted it
 	CHECK(next.GetFolder() == "assets");
 }
+
+struct DragFixture : ProjectFixture
+{
+	Scene TestScene;
+	EditingOptions Options;
+	GizmoOptions Handles;
+	entt::sparse_set Hidden;
+	DraggedObject Object;
+	const Ray Down{ { 1.2f, 5.0f, 2.0f }, { 0.0f, -1.0f, 0.0f } };
+
+	DragFixture()
+	{
+		Scene model;
+		const entt::entity root = model.Create("Lamp");
+		model.GetRegistry().emplace<Transform>(root);
+		REQUIRE(SaveAsPrefab(model, root, "assets/lamp.prefab"));
+	}
+	~DragFixture() { TestScene.Clear(); }
+
+	std::string Move(const Ray& ray, bool useSteps = false) { return Object.Move(TestScene, "assets/lamp.prefab", ray, 0.5f, Hidden, Handles, useSteps, Options); }
+	entt::entity Get() { return TestScene.GetRoots().empty() ? entt::entity(entt::null) : TestScene.GetRoots().back(); }
+	glm::vec3 GetPlace() { return TestScene.GetRegistry().get<Transform>(Get()).Position; }
+};
+
+TEST_CASE_FIXTURE(DragFixture, "A dragged object is in the scene, but in no file")
+{
+	const std::string before = WriteSceneText(TestScene);
+	CHECK(Move(Down).empty());
+	REQUIRE(TestScene.GetRoots().size() == 1);
+	CHECK(GetPlace() == glm::vec3(1.2f, 0.5f, 2.0f));  // Nothing is there, so it stands on the grid
+	CHECK(WriteSceneText(TestScene) == before);
+
+	Move(Down, true);
+	CHECK(GetPlace() == glm::vec3(1.0f, 0.5f, 2.0f));
+	CHECK(TestScene.GetRoots().size() == 1);
+	Move({ { 0.0f, 1.0f, 0.0f }, { 0.0f, 1.0f, 0.0f } });  // Up to the sky
+	CHECK(GetPlace().y == doctest::Approx(1.0f + Options.Distance));
+
+	const EditResult result = Object.Drop(TestScene);
+	REQUIRE(result.Entities.size() == 1);
+	CHECK(result.Entities.front() == Get());
+	CHECK(WriteSceneText(TestScene) != before);
+	Object.Remove(TestScene);  // Not ours any more
+	CHECK(TestScene.GetRoots().size() == 1);
+}
+
+TEST_CASE_FIXTURE(DragFixture, "The object comes again in another scene, and a broken file is a fault")
+{
+	Move(Down);
+	TestScene.Clear();
+	CHECK(Move(Down).empty());
+	CHECK(TestScene.GetRoots().size() == 1);
+
+	const std::string fault = Object.Move(TestScene, "assets/none.prefab", Down, 0.0f, Hidden, Handles, false, Options);
+	CHECK_FALSE(fault.empty());
+	CHECK(Object.Move(TestScene, "assets/none.prefab", Down, 0.0f, Hidden, Handles, false, Options) == fault);
+	const EditResult result = Object.Drop(TestScene);
+	CHECK(result.Entities.empty());
+	CHECK(result.Fault == fault);
+}
+
+TEST_CASE_FIXTURE(DragFixture, "A photo does not become the sky of a scene that computes its own")
+{
+	CHECK(UseSky(TestScene, "").empty());  // Makes the entity that a sky needs
+	auto& registry = TestScene.GetRegistry();
+	REQUIRE(registry.view<Environment>().size() == 1);
+	CHECK(UseSky(TestScene, "").empty());
+	CHECK(registry.view<Environment>().size() == 1);
+	registry.emplace<Atmosphere>(registry.view<Environment>().front());
+	CHECK_FALSE(UseSky(TestScene, "assets/a.hdr").empty());
+}
+
+TEST_CASE_FIXTURE(DragFixture, "A photo goes to the sky that is switched on")
+{
+	auto& registry = TestScene.GetRegistry();
+	const entt::entity used = TestScene.Create("Used");
+	registry.emplace<Environment>(used);
+	const entt::entity off = TestScene.Create("Off");
+	registry.emplace<Environment>(off).IBLIntensity = 0.5f;
+	registry.emplace<Atmosphere>(off);
+	registry.emplace<Inactive>(off);
+
+	CHECK(UseSky(TestScene, "").empty());
+	CHECK(registry.view<Environment>().size() == 2);
+
+	// Without one, the scene gets a new sky
+	registry.emplace<Inactive>(used);
+	CHECK(UseSky(TestScene, "").empty());
+	CHECK(registry.view<Environment>().size() == 3);
+}
```

---

## Step 6: Back to the File

You select a wall and ask yourself where its texture comes from. The menu of each field can show it:

**Update `Editor/src/Core/ComponentEditing.h`:**

```diff
 	 * and the files of the project. The use is only for textures (Chapter 70c). Other parts of a glTF file appear when the file is loaded.
 	 */
 	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value, VizEngine::TextureUse use = VizEngine::TextureUse::Data);
+
+	/** The asset or the scene that a field points to. Empty if there is none, or if it is in no file (Chapter 72). */
+	std::string GetAssetID(const VizEngine::FieldValue& value);
 }
```

**Update `Editor/src/Core/ComponentEditing.cpp`:**

```diff
 			addFiles(".scene");
 		return { ids.begin(), ids.end() };
 	}
+
+	// Chapter 72
+	static std::string FindValueID(const VizEngine::SceneLink* value) { return value->Path; }
+	template <typename Asset> static std::string FindValueID(const std::shared_ptr<Asset>* value) { return *value ? VizEngine::Assets::FindID(*value) : ""; }
+	template <typename Value> static std::string FindValueID(const Value*) { return ""; }
+
+	std::string GetAssetID(const VizEngine::FieldValue& value)
+	{
+		return std::visit([](const auto* pointer) { return FindValueID(pointer); }, value);
+	}
 }
```

A `FieldValue` can hold a pointer to any type (**Chapter 58**). `std::visit()` calls the function that fits best: the one for a scene, the one for all shared pointers, or the last one, for everything that is no asset.

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, const std::vector<std::string>& changedMaterials, EditingOptions& editing);
 		void DescribeOptions(VizEngine::FieldFile& file);

+		/** Shows an asset in the browser (Chapter 72). */
+		std::function<void(const std::string& id)> ShowAsset;
+
 		/** The entities are new. */
 		void OnSceneLoaded() { m_Widgets.Forget(); }

...
 		void DrawField(VizEngine::Scene& scene, const FieldPlace& place, const Theme& theme);
 		void DrawElements(VizEngine::Scene& scene, const FieldPlace& list, const Theme& theme);  // Chapter 70d
 		void DrawElement(VizEngine::Scene& scene, const FieldPlace& place, int count, unsigned int list, const Theme& theme);
+		void DrawShowAsset(VizEngine::Scene& scene, const FieldPlace& place);  // Chapter 72
 		void ArrangeLater(VizEngine::Scene& scene, const FieldPlace& list, const std::vector<int>& order);
 		bool IsClosed(const std::string& name) const { return ("," + Options.Closed).find("," + name + ",") != std::string::npos; }
 		void Toggle(const std::string& name);
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 				SetValue(registry, m_Shown, place, *standard);
 			if (field.IsList && ImGui::MenuItem("Remove All Elements"))
 				ArrangeLater(scene, place, {});
+			DrawShowAsset(scene, place);  // Chapter 72
 			if (!place.Link)
 				DrawChangeMenu(scene, name);
 			ImGui::EndPopup();
...
 		if (isOpen)
 			DrawElements(scene, place, theme);
 		ImGui::PopID();
+	}
+
+	// Chapter 72
+	void InspectorPanel::DrawShowAsset(Scene& scene, const FieldPlace& place)
+	{
+		const std::string id = place.Exists(scene.GetRegistry(), m_Shown.front()) ? GetAssetID(place.Get(scene.GetRegistry(), m_Shown.front())) : "";
+		if (id.starts_with("assets/") && ImGui::MenuItem("Show in the Asset Browser"))
+			m_Next = [this, id] { ShowAsset(id); };
 	}

 	// =========================================================================
...
 				ArrangeLater(scene, whole, MoveInOrder(order, number, 0));
 			if (ImGui::MenuItem("Move to the Bottom", nullptr, false, number < count - 1))
 				ArrangeLater(scene, whole, MoveInOrder(order, number, count));
+			DrawShowAsset(scene, place);  // Chapter 72
 			ImGui::EndPopup();
 		}

```

The menu Prefab gets the same command for the selected copy:

**Update `Editor/src/EntityCommands.h`:**

```diff
 	{
 	public:
 		EditingOptions Options;
+
+		/** Shows the file of a copy in the browser (Chapter 72). */
+		std::function<void(const std::string& id)> ShowAsset;

 		bool CanWriteFiles = true;  // Not while the game plays (Chapter 71f)

```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 		commands.push_back({ "Prefab", "Revert Part", "", [this] { RevertParts(); }, {}, isPart });
 		commands.push_back({ "Prefab", "Revert Whole Copy", "", [this] { VizEngine::RevertPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
 		commands.push_back({ "Prefab", "Unpack", "", [this] { VizEngine::UnpackPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
+		commands.push_back({ "Prefab", "Show in the Asset Browser", "", [this] { ShowAsset(VizEngine::GetPrefabPath(GetScene(), GetOuterCopy())); }, {}, isCopy });  // Chapter 72
 		AddVisibilityCommands(commands);
 	}

```

**Update `Editor/src/EditorApp.h`:**

```diff

 		// Chapter 72
 		void ConnectAssets();
+		void ShowAsset(const std::string& id);
 		AssetPanel m_Assets;

 		OpenPanels m_Open;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Assets.AddToScene = [this](const std::vector<std::string>& ids) { m_Entities.Add(ids); };
 		m_Hierarchy.AddAssets = [this](const std::vector<std::string>& ids, entt::entity parent, entt::entity before) { m_Entities.Add(ids, parent, before); };
 		m_Viewport.OnDropped = [this](const EditResult& result) { m_Entities.Show(result); };
+		m_Entities.ShowAsset = m_Inspector.ShowAsset = [this](const std::string& id) { ShowAsset(id); };
+	}
+
+	void EditorApp::ShowAsset(const std::string& id)
+	{
+		m_Open.Assets = true;
+		m_Assets.Show(id);
 	}

 	void EditorApp::BetweenFrames()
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

Open the scene `street.scene` in the editor:

1. **Look around.** The tree is on the left, the files are on the right. The slider below changes the size of the tiles:

   ![The panel Assets with the folder tree on the left and the prefabs as tiles](../images/72-browser.png)

2. **Drag a street lamp** from `prefabs` over the picture, and move it over the road and a wall. This is the first picture of this chapter. Press Escape, and it is gone. Drag it again, and let go. It is selected, and one Ctrl+Z removes it.
3. **Drag several.** Press Ctrl and click on two prefabs, then drag them to the empty space in the hierarchy. You get both.
4. **Drag a material** from `materials` over the box with the duck, or over a house. The object that would get it has an outline:

   ![A material is on its way over the street. The utility box below the mouse has an outline](../images/72-material.png)

5. **Select the road,** search for `brick diff`, and drag a texture to the inspector. The fields for textures have a frame, and the others do not:

   ![A texture is on its way to the inspector. All fields for textures have a frame](../images/72-field.png)

6. **Filter.** Search for `brick`, choose the kind "Texture" in the menu with the funnel, and switch to the list. Each line shows its folder:

   ![The list with the results of a search. Only textures, each with its folder](../images/72-search.png)

7. **Open a model.** Search for `Duck.glb`, and click on the small arrow. Its mesh, its material and its texture can be dragged too:

   ![The model Duck.glb is open. Next to it are a mesh, a material and a texture](../images/72-parts.png)

8. **Go back to a file.** Click with the right button on the name of a field, such as "Material", and choose "Show in the Asset Browser".
9. **Copy a picture into the project** with another program. It appears after a second or two.

The options are in the menu of the panel, and in the preferences:

![The options of the asset browser: Tiles, Tile Size, Folder Tree, Kind, Other Files](../images/72-options.png)

---

## What Does It Cost?

Measured in Release on Linux:

| What | Sandbox, 297 files | 36,000 files |
|---|---|---|
| Reading the folder, in its thread | 0.8 ms | 43 ms |
| Making the list, when something changes | 0.2 ms | 8 to 12 ms |
| The panel, in each frame | 0.02 ms | 0.3 to 0.6 ms, with 10,000 tiles in the list |

The first drag of a model that is not loaded stops the editor while it loads: 98 ms for a glTF file with 5.7 MB. After that, the dragged object costs 0.03 ms in each frame.

---

## Limits of the Method

- **No pictures.** All textures look the same, and you find a chair only by its name.
- **Files stay as they are.** You cannot create, rename, move or delete them here.
- **The first drag waits** until a model is loaded.
- **Only one object in the viewport.** If you drag several files, it takes the one below the mouse. The hierarchy takes all.
- **A locked object lets a material through,** and what is behind it gets the material. The outline shows it before the drop.
- **A large folder on a network drive** is read again and again while the panel is open.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Dragging a tile draws a rectangle instead | ImGui begins the box selection with the press | `ImGuiMultiSelectFlags_SelectOnClickRelease` |
| The dragged object comes closer and closer to the camera | It stands on itself | Ignore it when you look for the surface |
| Half a lamp is in the scene file | Somebody has saved during the drag | `Transient`, and no commands during a drag |
| The photo is dropped, and the sky stays the same | The scene has several environments, and the photo went to one that is off | Take the one that the renderer takes |
| The text at the mouse hides why a drop is not possible | Two tooltips at the same place | Only the source writes, see `ShowDropFault()` |
| "cannot be loaded" after a double click on a good scene | The scene was opened after the panels were drawn, but before the check | Wait for the next `SceneFiles::Draw()` |
| The menu of a file closes as soon as you press the mouse in it | It was opened inside the child window with the files, whose box selection takes each press | Open and draw it after `EndChild()` |
| The drag ends when the list scrolls | ImGui does not see the source any more | `IncludeItemByIndex()` |

---

## Milestone

**Chapter 72 Complete — Asset Browser**

At this point, your engine has:

**A panel with all files of the project**, with a tree, tiles or a list, search, filter, favorites and a way back.

**One drag for everything**: into the scene, onto an object, into a field, into a list or into the hierarchy.

**The real object below the mouse**, on the surface where it will stand, and in no file before the drop.

**A way from each value back to its file.**

---

## Exercises

1. **Count the files.** Write the number of files behind each folder of the tree, with all folders below it. Calculate it only when `ProjectWatch::Update()` returns true. *Check:* the number of `assets` is the size of `ProjectFiles::Files`. Copy a file into the project, and the number grows by one.
2. **A material with Ctrl.** Let a material also go to all other selected objects if Ctrl is down at the drop and the object below the mouse is selected. *Check:* select three houses' walls, drop a material on one of them with Ctrl, and all three change. One Ctrl+Z brings all of them back.
3. **Words that must not be there.** Let a word with a minus in front exclude files, such as `brick -normal`. Add a test for `ListItems()`. *Check:* the test passes, and in the panel, the search finds the colors of the bricks but not their normals.

---

## What's Next

You find a file if you know its name. But who knows whether the good bricks were `brick_02` or `brick_wall_03`? A small picture would answer that at once. The panel would have to draw a model that is in no scene, and our renderer draws one scene per frame.

**Chapter 72b: Previews** gives each model, prefab and material its picture.

> **Next:** [Chapter 72b: Previews](72b_Previews.md)

> **Previous:** [Chapter 71g: Game View](71g_GameView.md)

> **Index:** [Table of Contents](INDEX.md)
