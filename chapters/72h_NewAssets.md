\newpage

# Chapter 72h: New Assets

The asset browser makes new materials, scenes and prefabs. A set of downloaded textures becomes a finished material with one click. At the end, we remove the panels of the Sandbox that the editor has replaced.

---

## Introduction

You have downloaded some bricks and imported them (**Chapter 72e**). Now there are three pictures in your project, and your wall is still white. What comes next?

You select the wall, click "Save as File...", choose a folder and type a name. Then you open the list of "Base Color Texture" and look for the color. Then the same for the normal map, and for the roughness. Now the wall looks like plastic, because "Roughness" is 0.5, and the texture is multiplied with it. You have done nothing wrong, and it took a minute. For ten sets of textures, it takes ten.

But look at the names of the files:

```
white_sandstone_bricks_03_diff_1k.jpg
white_sandstone_bricks_03_nor_gl_1k.jpg
white_sandstone_bricks_03_rough_1k.jpg
```

They say everything: which ones belong together, and what each one is.

**This chapter's solution** reads these names. And it puts everything that makes a file into the browser, at the folder that you see.

The idea to keep from this chapter:

> **A new file is made where you look, and gets its name afterwards.**

---

## What We're Building

![Three textures of bricks are selected in the asset browser. The menu has the entries New Folder, New Material from 3 Pictures, New Scene and Import, and below a line Rename, Duplicate and Delete](../images/72h-new.png)

| Class / File | Description |
|---|---|
| **MaterialEditing** update | Writes a new material and gives it the name of its file. |
| **FileCommands** update | "New Material" and "New Scene" in the menu of the browser. |
| **TextureSets** | Which textures belong together, and where each one goes in a material. |
| **EntityCommands** update | Prefabs from several entities, with their names. |
| **AssetPanel** update | Folders take entities from the hierarchy. |
| **SandboxApp** update | Loses what the editor can do better. |

---

## Background

### The name comes last

A program can ask for the name first: a window, a folder, a text field, "OK". Then the file appears. Or it makes the file at once with a name such as `new material`, and lets you type over it. "New Folder" of **Chapter 72d** works like this, and so do the file managers.

The second way is faster. The folder is known, because you look at it. And if the name does not matter yet, you press Enter and go on.

It only works because a rename is safe. Nobody uses a file that is one second old, so there is no question and no list of users.

### What is in a name?

There is no standard for the names of textures, but there are habits:

| Source | Example |
|---|---|
| Poly Haven | `red_brick_nor_gl_1k.jpg` |
| ambientCG | `Bricks001_1K-JPG_NormalGL.jpg` |
| Samples of the Khronos Group | `WaterBottle_occlusionRoughnessMetallic.png` |

All of them have the name of the thing first. Then come the kind of the picture and its size, in different orders. Words are divided by `_`, by `-`, or by a capital letter.

So we divide the name into words and go through them from the end. Whole words are important. If we only looked for `normal` in the text, `abnormal.png` would be a normal map.

### Where does it go?

| On the picture | Where it goes | Value |
|---|---|---|
| Color | Base Color Texture | |
| Roughness, as a gray picture | Metallic Roughness Texture | Roughness 1, Metallic 0 |
| Roughness and metallic, or both with occlusion ("ARM", "ORM") | Metallic Roughness Texture | Roughness 1, Metallic 1 |
| Occlusion, alone or in "ARM" | Occlusion Texture | |
| Normals | Normal Texture | |
| Light of its own | Emissive Texture | Emissive 1 |

Our shader reads roughness from green and metallic from blue (**Chapter 42b**). A gray picture has the same number in both. So a gray map for roughness would also make the bricks metallic. This is why Metallic stays 0 there: 0 multiplied with anything is 0.

Three kinds have no place, and we leave them out:

- **Metallic alone.** It would need the blue of a picture whose green is the roughness. We could join both into a new picture, but that is work for a program that edits textures.
- **Normal maps for DirectX** (`_nor_dx`). Their green points into the other direction (**Chapter 34**). Used as they are, every joint between the bricks would stick out.
- **Height, opacity, thickness and specular.** `Material` has nothing for them.

---

## Step 1: New Material, New Scene

**Update `Editor/src/Core/MaterialEditing.h`:**

```diff

 #include <VizEngine/Core/Scene.h>

+#include <memory>
 #include <string>
 #include <vector>

...

 	/** Everybody in the scene who has one of these. */
 	Entities FindMaterialUsers(VizEngine::Scene& scene, const std::vector<std::string>& ids);
+
+	/** Writes it and gives it the name of the file, as after loading it. */
+	bool SaveNewMaterial(const std::shared_ptr<VizEngine::Material>& material, const std::string& path);

 	/**
 	 * Writes the material of the first entity into a new file.
```

**Update `Editor/src/Core/MaterialEditing.cpp`:**

```diff
 		return FindUsers(scene, materials);
 	}

+	bool SaveNewMaterial(const std::shared_ptr<Material>& material, const std::string& path)
+	{
+		if (!VizEngine::Assets::SaveMaterial(material, path)) return false;
+		const std::string file = path.substr(path.rfind('/') + 1);
+		material->Name = file.substr(0, file.rfind('.'));
+		return true;
+	}
+
 	bool SaveMaterialAs(VizEngine::Scene& scene, const Entities& entities, const ComponentType& owner, const ComponentField& link, const std::string& path)
 	{
 		entt::registry& registry = scene.GetRegistry();
...
 		if (!old) return false;
 		const bool isInScene = VizEngine::FindMaterialFile(scene, entities.front(), old).empty();
 		const auto saved = isInScene ? old : std::make_shared<Material>(*old);
-		if (!VizEngine::Assets::SaveMaterial(saved, path)) return false;
-		const std::string file = path.substr(path.rfind('/') + 1);
-		saved->Name = file.substr(0, file.rfind('.'));  // As after loading it
+		if (!SaveNewMaterial(saved, path)) return false;
 		for (entt::entity entity : entities)
 		{
 			std::shared_ptr<Material>& material = GetMaterial(registry, entity, owner, link);
```

`SaveMaterialAs()` of **Chapter 72g** had these lines already. A material without a name is called "Unnamed" in the inspector until its file is loaded again. So everybody who writes a new one should use this function.

**Update `Editor/src/FileCommands.h`:**

```diff

 	private:
 		void NewFolder(const std::string& folder);
+		void NewMaterial(const std::string& folder);  // Chapter 72h
+		void NewScene(const std::string& folder);
 		void Duplicate(const std::vector<std::string>& paths);
 		void Rename(const std::string& path, const std::string& name);
 		void Move(const std::vector<std::string>& paths, const std::string& folder);
```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 // Editor/src/FileCommands.cpp

 #include "FileCommands.h"
+#include "Core/MaterialEditing.h"
+#include "Core/SceneDocument.h"
 #include "Panels/AssetDrag.h"

+#include <VizEngine/Core/Material.h>
 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Log.h>

 #include <imgui.h>
...
 		m_Assets.StartRenaming(path);
 	}

+	// ----- New files (Chapter 72h). They are made where the user looks, and get their names afterwards -----
+
+	void FileCommands::NewMaterial(const std::string& folder)
+	{
+		const std::string path = FindFreeName(folder + "/new material.material");
+		if (!SaveNewMaterial(std::make_shared<VizEngine::Material>(), path))
+		{
+			m_Scenes.ShowMessage(path + " cannot be written. The console says why.");
+			return;
+		}
+		m_Assets.StartRenaming(path);
+		m_Assets.ShowMaterials({ path });  // In the inspector (Chapter 72g)
+	}
+
+	void FileCommands::NewScene(const std::string& folder)
+	{
+		const std::string path = FindFreeName(folder + "/new scene.scene");
+		VizEngine::Scene scene;
+		MakeNewScene(scene);
+		if (VizEngine::SaveScene(Paths::Resolve(path), scene))
+			m_Assets.StartRenaming(path);
+		else
+			m_Scenes.ShowMessage(path + " cannot be written. The console says why.");
+	}
+
 	void FileCommands::Duplicate(const std::vector<std::string>& paths)
 	{
 		std::string last;
...
 	{
 		ImGui::Separator();
 		if (ImGui::MenuItem("New Folder", nullptr, false, m_CanChange)) NewFolder(folder);
+		// Chapter 72h
+		if (ImGui::MenuItem("New Material", nullptr, false, m_CanChange)) NewMaterial(folder);
+		if (ImGui::MenuItem("New Scene", nullptr, false, m_CanChange)) NewScene(folder);
 		if (ImGui::MenuItem("Import...", nullptr, false, m_CanChange)) Import(folder);  // Chapter 72f
 		if (!paths.empty())
 		{
+			ImGui::Separator();  // Chapter 72h
 			if (ImGui::MenuItem("Rename", GetKeys("Rename").c_str(), false, m_CanChange && paths.size() == 1)) m_Assets.StartRenaming(paths.front());
 			if (ImGui::MenuItem("Duplicate", GetKeys("Duplicate").c_str(), false, m_CanChange)) Duplicate(paths);
 			if (ImGui::MenuItem("Delete", GetKeys("Delete").c_str(), false, m_CanChange)) Delete(paths);
```

- **`FindFreeName()`** adds a number if the name exists (**Chapter 72d**). Two new materials in a row are no problem.
- **The inspector shows the new material at once.** You type its name in the browser, press Enter, and drag the values.
- **The new scene is not opened.** `MakeNewScene()` fills any scene (**Chapter 67e**), so we fill one that only this function knows. What you are working on stays as it is.
- **Undo does not take these files back**, as for a new folder. You can delete them.

Build it, and make a material.

---

## Step 2: Texture Sets

**Create `Editor/src/Core/TextureSets.h`:**

```cpp
// Editor/src/Core/TextureSets.h
// Chapter 72h: New Assets — which textures belong together, and where each one goes in a material.

#pragma once

#include <memory>
#include <string>
#include <vector>

namespace VizEngine { struct Material; }

namespace Editor
{
	/** The textures of one material, by their IDs. An empty one is not there. */
	struct TextureSet
	{
		std::string Name = "new material";  // Such as "brick" for brick_diff_1k.jpg and brick_nor_gl_1k.jpg
		std::string Color = {};
		std::string MetallicRoughness = {};
		std::string Normal = {};
		std::string Occlusion = {};
		std::string Emissive = {};
		bool HasMetallic = false;  // Or MetallicRoughness is a gray picture with the roughness only
	};

	/**
	 * Sorts textures by the words at the end of their names. One without a word that we know is a color.
	 * @param leftOut Gets those without a place in a material, such as normal maps for DirectX
	 */
	std::vector<TextureSet> FindTextureSets(const std::vector<std::string>& ids, std::vector<std::string>& leftOut);

	/** Loads the textures. */
	std::shared_ptr<VizEngine::Material> MakeMaterial(const TextureSet& set);
}
```

**Create `Editor/src/Core/TextureSets.cpp`:**

```cpp
// Editor/src/Core/TextureSets.cpp

#include "TextureSets.h"
#include "AssetList.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Material.h>

#include <algorithm>
#include <cctype>
#include <initializer_list>
#include <map>
#include <set>

namespace Editor
{
	using VizEngine::Assets;
	using VizEngine::TextureUse;

	enum class Map { Color, Normal, Roughness, RoughnessMetallic, Packed, Occlusion, Emissive, NoPlace, Unknown };

	// The words of Poly Haven, ambientCG, the glTF samples and the usual programs
	static const std::map<std::string, Map> s_Words =
	{
		{ "diff", Map::Color }, { "diffuse", Map::Color }, { "albedo", Map::Color }, { "basecolor", Map::Color }, { "color", Map::Color }, { "colour", Map::Color }, { "col", Map::Color },
		{ "nor", Map::Normal }, { "norgl", Map::Normal }, { "normal", Map::Normal }, { "normalgl", Map::Normal }, { "normalopengl", Map::Normal }, { "nrm", Map::Normal },
		{ "rough", Map::Roughness }, { "roughness", Map::Roughness }, { "rgh", Map::Roughness },
		{ "roughmetal", Map::RoughnessMetallic }, { "metallicroughness", Map::RoughnessMetallic }, { "roughnessmetallic", Map::RoughnessMetallic },
		// Occlusion in red, roughness in green, metallic in blue
		{ "arm", Map::Packed }, { "orm", Map::Packed }, { "occlusionroughmetal", Map::Packed }, { "occlusionroughnessmetallic", Map::Packed },
		{ "ao", Map::Occlusion }, { "occlusion", Map::Occlusion }, { "ambientocclusion", Map::Occlusion },
		{ "emissive", Map::Emissive }, { "emission", Map::Emissive }, { "emit", Map::Emissive },
		// In a normal map for DirectX, green points down: every dent would become a bump
		{ "nordx", Map::NoPlace }, { "normaldx", Map::NoPlace }, { "normaldirectx", Map::NoPlace },
		{ "metal", Map::NoPlace }, { "metallic", Map::NoPlace }, { "metalness", Map::NoPlace },
		{ "disp", Map::NoPlace }, { "displacement", Map::NoPlace }, { "height", Map::NoPlace }, { "bump", Map::NoPlace }, { "spec", Map::NoPlace }, { "specular", Map::NoPlace },
		{ "opacity", Map::NoPlace }, { "mask", Map::NoPlace }, { "thickness", Map::NoPlace },
	};

```

This is the table from above as code. The words are lowercase and without anything between them, so `nor_gl`, `NormalGL` and `normal-gl` need only two entries.

**Continue `Editor/src/Core/TextureSets.cpp`:**

```cpp
	static bool IsLetter(char c) { return std::isalnum(static_cast<unsigned char>(c)) || (c & 0x80); }
	static bool IsUpper(char c) { return c >= 'A' && c <= 'Z'; }
	static bool IsLower(char c) { return c >= 'a' && c <= 'z'; }

	// Where the words begin: brick|Base|Color, brick_|nor_|gl
	static std::vector<size_t> FindWords(const std::string& name)
	{
		std::vector<size_t> starts;
		for (size_t i = 0; i < name.size(); i++)
		{
			if (!IsLetter(name[i])) continue;
			if (i == 0 || !IsLetter(name[i - 1]) || (IsUpper(name[i]) && IsLower(name[i - 1]))) starts.push_back(i);
		}
		return starts;
	}

	// Lowercase, without what is between the words
	static std::string Join(const std::string& name)
	{
		std::string result;
		for (const char c : name)
			if (IsLetter(c)) result += static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
		return result;
	}

	// 1k, 2048 or JPG say nothing about the kind of map
	static bool IsSize(const std::string& word)
	{
		static const std::set<std::string> others = { "512", "1024", "2048", "4096", "8192", "jpg", "png" };
		return others.contains(word) || (word.size() > 1 && word.back() == 'k' && std::all_of(word.begin(), word.end() - 1, [](char c) { return c >= '0' && c <= '9'; }));
	}

	static void RemoveSizes(std::string& name)
	{
		while (true)
		{
			while (!name.empty() && !IsLetter(name.back())) name.pop_back();
			const std::vector<size_t> words = FindWords(name);
			if (words.size() < 2 || !IsSize(Join(name.substr(words.back())))) return;
			name.resize(words.back());
		}
	}

	// Takes the words away that say what is on the picture
	static Map TakeMap(std::string& name)
	{
		RemoveSizes(name);
		const std::vector<size_t> words = FindWords(name);
		for (size_t count = std::min<size_t>(words.size(), 3); count > 0; count--)  // "normal gl" before "gl"
		{
			const size_t start = words[words.size() - count];
			std::string ending = Join(name.substr(start));
			while (!ending.empty() && std::isdigit(static_cast<unsigned char>(ending.back()))) ending.pop_back();  // roughness255
			const auto found = s_Words.find(ending);
			if (found == s_Words.end()) continue;
			name.resize(start);
			RemoveSizes(name);  // ambientCG has the size in the middle: Bricks001_1K-JPG_Color
			return found->second;
		}
		return Map::Unknown;
	}

```

- **Up to three words belong together.** `occlusion-rough-metal` is three, and `nor_gl` is two. We try the longest ending first. With the shortest one first, `rough-metal` would be found as `metal`.
- **A word is a word if it has a beginning.** `FindWords()` looks for these beginnings. `abnormal` has only one, at the `a`.
- **Numbers at the end do not count.** One of the Khronos samples has a `chair_metal_roughness255.jpg`.
- **Sizes are taken away twice**, because ambientCG has its size before the kind: `Bricks001_1K-JPG_Color`.

**Continue `Editor/src/Core/TextureSets.cpp`:**

```cpp
	std::vector<TextureSet> FindTextureSets(const std::vector<std::string>& ids, std::vector<std::string>& leftOut)
	{
		struct Group
		{
			std::string Name;
			std::map<Map, std::string> Files;
		};
		std::map<std::string, Group> groups;  // In a folder, upper and lower case do not make a difference
		for (const std::string& id : ids)
		{
			const std::string folder = GetFolder(id);
			std::string name = id.substr(folder.size() + 1);
			name.resize(name.rfind('.'));
			const Map map = TakeMap(name);
			if (name.empty()) name = folder.substr(folder.rfind('/') + 1);  // bricks/color.jpg
			Group& group = groups[folder + "/" + Join(name)];
			if (group.Name.empty()) group.Name = name;
			if (!group.Files.try_emplace(map, id).second) leftOut.push_back(id);
		}

		std::vector<TextureSet> sets;
		for (auto& [key, group] : groups)
		{
			std::set<std::string> used;
			const auto take = [&](std::initializer_list<Map> maps)  // The first one is the best one
			{
				for (const Map map : maps)
				{
					const auto found = group.Files.find(map);
					if (found == group.Files.end()) continue;
					used.insert(found->second);
					return found->second;
				}
				return std::string();
			};
			TextureSet set;
			set.Name = group.Name;
			set.Color = take({ Map::Color, Map::Unknown });
			set.MetallicRoughness = take({ Map::Packed, Map::RoughnessMetallic, Map::Roughness });
			set.HasMetallic = group.Files.contains(Map::Packed) || group.Files.contains(Map::RoughnessMetallic);
			set.Normal = take({ Map::Normal });
			set.Occlusion = take({ Map::Occlusion, Map::Packed });
			set.Emissive = take({ Map::Emissive });
			for (const auto& [map, id] : group.Files)
				if (!used.contains(id)) leftOut.push_back(id);
			if (!used.empty()) sets.push_back(set);
		}
		return sets;
	}

```

- **The folder is part of the key.** Two folders can both have a `color.png`, and they do not belong together. Such a name without a thing takes the name of its folder.
- **A picture with an unknown name becomes the color**, if there is no other one. `wood.png` next to `wood_normal.png` is what somebody means who does not follow any rule.
- **One picture can go to two places.** An "ARM" has occlusion in red, so it is also the occlusion, unless there is a map only for that.
- **What was not used is reported.** A silent decision would let you look for your height map later.

**Continue `Editor/src/Core/TextureSets.cpp`:**

```cpp
	std::shared_ptr<VizEngine::Material> MakeMaterial(const TextureSet& set)
	{
		auto material = std::make_shared<VizEngine::Material>();
		const auto load = [](const std::string& id, TextureUse use) { return id.empty() ? nullptr : Assets::GetTexture(id, use); };
		material->BaseColorTexture = load(set.Color, TextureUse::Color);
		material->MetallicRoughnessTexture = load(set.MetallicRoughness, TextureUse::Data);
		material->NormalTexture = load(set.Normal, TextureUse::Data);
		material->OcclusionTexture = load(set.Occlusion, TextureUse::Data);
		material->EmissiveTexture = load(set.Emissive, TextureUse::Color);

		// The shader multiplies them with the textures
		if (!set.MetallicRoughness.empty()) material->Roughness = 1.0f;
		if (set.HasMetallic) material->Metallic = 1.0f;
		if (!set.Emissive.empty()) material->EmissiveFactor = glm::vec3(1.0f);
		return material;
	}
}
```

`TextureUse` is important here. Colors are stored for the eye, all others as plain numbers (**Chapter 36**). With the wrong one, the bricks would be too smooth.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Style.h
     src/Core/Surfaces.cpp
     src/Core/Surfaces.h
+    src/Core/TextureSets.cpp
+    src/Core/TextureSets.h
     src/Core/Theme.cpp
     src/Core/Theme.h
     src/Core/Trash.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/ThumbnailTests.cpp
     src/FileChangeTests.cpp
     src/FileImportTests.cpp
+    src/TextureSetTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/TextureSetTests.cpp`:**

```cpp
// Tests/src/TextureSetTests.cpp
// Chapter 72h: New Assets — which textures belong together.

#include <doctest.h>

#include <Core/TextureSets.h>

#include <VizEngine/Core/Material.h>

#include <string>
#include <vector>

using namespace Editor;
using Names = std::vector<std::string>;

static std::vector<TextureSet> Find(const Names& names, Names& leftOut)
{
	Names ids;
	for (const std::string& name : names) ids.push_back("assets/bricks/" + name);
	leftOut.clear();
	return FindTextureSets(ids, leftOut);
}

TEST_CASE("The names say which texture goes where")
{
	struct { Names Files; std::string Name, Color, Rough, Normal, Occlusion, Emissive; bool HasMetallic; } const sets[] =
	{
		{ { "red_brick_arm_1k.jpg", "red_brick_diff_1k.jpg", "red_brick_nor_gl_1k.jpg" }, "red_brick",
			"red_brick_diff_1k.jpg", "red_brick_arm_1k.jpg", "red_brick_nor_gl_1k.jpg", "red_brick_arm_1k.jpg", "", true },
		{ { "tiles_diff_2k.jpg", "tiles_rough_2k.jpg", "tiles_ao_2k.jpg" }, "tiles",
			"tiles_diff_2k.jpg", "tiles_rough_2k.jpg", "", "tiles_ao_2k.jpg", "", false },
		{ { "Bricks001_1K-JPG_Color.jpg", "Bricks001_1K-JPG_NormalGL.jpg", "Bricks001_1K-JPG_Roughness.jpg", "Bricks001_1K-JPG_AmbientOcclusion.jpg" }, "Bricks001",
			"Bricks001_1K-JPG_Color.jpg", "Bricks001_1K-JPG_Roughness.jpg", "Bricks001_1K-JPG_NormalGL.jpg", "Bricks001_1K-JPG_AmbientOcclusion.jpg", "", false },
		{ { "WaterBottle_baseColor.png", "WaterBottle_occlusionRoughnessMetallic.png", "WaterBottle_normal.png", "WaterBottle_emissive.png" }, "WaterBottle",
			"WaterBottle_baseColor.png", "WaterBottle_occlusionRoughnessMetallic.png", "WaterBottle_normal.png", "WaterBottle_occlusionRoughnessMetallic.png", "WaterBottle_emissive.png", true },
		{ { "chair_damask_basecolor.jpg", "chair_damask_roughmetal.jpg" }, "chair_damask", "chair_damask_basecolor.jpg", "chair_damask_roughmetal.jpg", "", "", "", true },
		{ { "wicker_basecolor.png", "wicker_occlusion-rough-metal.png" }, "wicker", "wicker_basecolor.png", "wicker_occlusion-rough-metal.png", "", "wicker_occlusion-rough-metal.png", "", true },
		{ { "goldleaf_col.png", "goldleaf_nrm.png", "goldleaf_orm.png" }, "goldleaf", "goldleaf_col.png", "goldleaf_orm.png", "goldleaf_nrm.png", "goldleaf_orm.png", "", true },
		{ { "chair_metal_roughness255.jpg" }, "chair_metal", "", "chair_metal_roughness255.jpg", "", "", "", false },
		{ { "color.png", "normal.png" }, "bricks", "color.png", "", "normal.png", "", "", false },
		{ { "wood.png", "Wood_Normal.png" }, "wood", "wood.png", "", "Wood_Normal.png", "", "", false },
		{ { "abnormal.png" }, "abnormal", "abnormal.png", "", "", "", "", false },
	};
	for (const auto& set : sets)
	{
		CAPTURE(set.Name);
		Names leftOut;
		const auto found = Find(set.Files, leftOut);
		REQUIRE(found.size() == 1);
		const auto full = [](const std::string& name) { return name.empty() ? name : "assets/bricks/" + name; };
		CHECK(found[0].Name == set.Name);
		CHECK(found[0].Color == full(set.Color));
		CHECK(found[0].MetallicRoughness == full(set.Rough));
		CHECK(found[0].Normal == full(set.Normal));
		CHECK(found[0].Occlusion == full(set.Occlusion));
		CHECK(found[0].Emissive == full(set.Emissive));
		CHECK(found[0].HasMetallic == set.HasMetallic);
		CHECK(leftOut.empty());
	}
}

TEST_CASE("Several sets, and textures without a place")
{
	Names leftOut;
	const auto sets = Find({ "a_diff.jpg", "b_diff.jpg", "a_nor_dx.jpg", "b_metallic.jpg", "a_disp.png", "b_albedo.jpg", "c_height.png" }, leftOut);
	REQUIRE(sets.size() == 2);
	CHECK(sets[0].Name == "a");
	CHECK(sets[0].Normal.empty());
	CHECK(sets[1].Name == "b");
	CHECK(sets[1].MetallicRoughness.empty());
	CHECK(leftOut.size() == 5);  // Also the second color of b
	CHECK(Find({}, leftOut).empty());
}

TEST_CASE("The values do not cover the textures")
{
	// Without files, because a texture needs OpenGL
	const auto material = MakeMaterial(TextureSet());
	CHECK(material->Roughness == VizEngine::Material().Roughness);
	CHECK(material->Metallic == 0.0f);
}
```

When you find a set that is not recognized, add its names here first. Then add the word.

### In the menu

**Update `Editor/src/FileCommands.h`:**

```diff

 	private:
 		void NewFolder(const std::string& folder);
-		void NewMaterial(const std::string& folder);  // Chapter 72h
+		void NewMaterial(const std::string& folder, const std::vector<std::string>& pictures);  // Chapter 72h
 		void NewScene(const std::string& folder);
 		void Duplicate(const std::vector<std::string>& paths);
 		void Rename(const std::string& path, const std::string& name);
```

**Update `Editor/src/FileCommands.cpp`:**

```diff
 #include "FileCommands.h"
 #include "Core/MaterialEditing.h"
 #include "Core/SceneDocument.h"
+#include "Core/TextureSets.h"
 #include "Panels/AssetDrag.h"

 #include <VizEngine/Core/Material.h>
...

 	// ----- New files (Chapter 72h). They are made where the user looks, and get their names afterwards -----

-	void FileCommands::NewMaterial(const std::string& folder)
-	{
-		const std::string path = FindFreeName(folder + "/new material.material");
-		if (!SaveNewMaterial(std::make_shared<VizEngine::Material>(), path))
-		{
-			m_Scenes.ShowMessage(path + " cannot be written. The console says why.");
-			return;
-		}
-		m_Assets.StartRenaming(path);
-		m_Assets.ShowMaterials({ path });  // In the inspector (Chapter 72g)
+	void FileCommands::NewMaterial(const std::string& folder, const std::vector<std::string>& pictures)
+	{
+		std::vector<std::string> leftOut, made;
+		std::vector<TextureSet> sets = FindTextureSets(pictures, leftOut);
+		if (pictures.empty())
+			sets.emplace_back();
+		for (const TextureSet& set : sets)
+		{
+			const std::string path = FindFreeName(folder + "/" + set.Name + ".material");
+			if (SaveNewMaterial(MakeMaterial(set), path)) made.push_back(path);
+		}
+
+		if (made.size() < sets.size())
+			m_Scenes.ShowMessage("Not every material could be written. The console says why.");
+		else if (!leftOut.empty())
+		{
+			std::string text = "These pictures have no place in a material:";
+			for (const std::string& id : leftOut) text += "\n" + GetName(id);
+			m_Scenes.ShowMessage(text);
+		}
+		if (made.empty()) return;
+		if (made.size() == 1 && leftOut.empty())
+			m_Assets.StartRenaming(made.front());
+		else
+		{
+			m_Assets.Refresh();
+			m_Assets.Show(made.front());
+		}
+		m_Assets.ShowMaterials(made);  // In the inspector (Chapter 72g)
 	}

 	void FileCommands::NewScene(const std::string& folder)
...
 		ImGui::Separator();
 		if (ImGui::MenuItem("New Folder", nullptr, false, m_CanChange)) NewFolder(folder);
 		// Chapter 72h
-		if (ImGui::MenuItem("New Material", nullptr, false, m_CanChange)) NewMaterial(folder);
+		std::vector<std::string> pictures = paths;
+		std::erase_if(pictures, [](const std::string& path) { return GetAssetKind(path) != AssetKind::Texture; });
+		const std::string material = pictures.empty() ? "New Material" : pictures.size() == 1 ? "New Material from This Picture" : "New Material from " + std::to_string(pictures.size()) + " Pictures";
+		if (ImGui::MenuItem(material.c_str(), nullptr, false, m_CanChange)) NewMaterial(folder, pictures);
 		if (ImGui::MenuItem("New Scene", nullptr, false, m_CanChange)) NewScene(folder);
 		if (ImGui::MenuItem("Import...", nullptr, false, m_CanChange)) Import(folder);  // Chapter 72f
 		if (!paths.empty())
```

"New Material" is still there if no picture is selected. With pictures, the same entry says what it will do. You do not have to know this feature to find it.

Only a single new material gets a text field for its name. With several, there is no field that you would expect to type into. All of them are shown in the inspector together, so you can change a value for all at once.

---

## Step 3: Drag an Entity into a Folder

"Save as Prefab..." asks for a folder and a name (**Chapter 69b**). But you see the folder, and the entity has a name. So one drag is enough.

**Update `Editor/src/EntityCommands.h`:**

```diff
 		 * @param before As in CheckMove()
 		 */
 		void Add(const std::vector<std::string>& assets, entt::entity parent = entt::null, entt::entity before = entt::null);
+
+		// Chapter 72h
+		/** None of them is below another one. @return Why they cannot become prefabs, or an empty text */
+		std::string CheckPrefabs(const std::vector<entt::entity>& entities) const;
+		/** One file for each entity, with its name. */
+		void MakePrefabs(const std::vector<entt::entity>& entities, const std::string& folder);

 		/** Select what a command has made, or tell why it has made nothing. */
 		void Show(const EditResult& result);
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 // Editor/src/EntityCommands.cpp

 #include "EntityCommands.h"
+#include "Core/FileChanges.h"

 #include "Core/HierarchyLines.h"
 #include "Core/SceneDocument.h"
...
 		ImGui::EndPopup();
 	}

+	// ----- Prefabs from entities that were dropped on a folder (Chapter 72h) -----
+
+	std::string EntityCommands::CheckPrefabs(const std::vector<entt::entity>& entities) const
+	{
+		for (entt::entity entity : entities)
+		{
+			if (!GetScene().GetRegistry().valid(entity)) return "The entity is gone.";
+			if (const std::string fault = CheckNewPrefab(GetScene(), entity); !fault.empty())
+				return entities.size() == 1 ? fault : GetName(GetScene(), entity) + ": " + fault;
+		}
+		return "";
+	}
+
+	void EntityCommands::MakePrefabs(const std::vector<entt::entity>& entities, const std::string& folder)
+	{
+		std::string last;
+		for (entt::entity entity : entities)
+		{
+			const std::string name = GetName(GetScene(), entity);  // It can be anything
+			const std::string path = FindFreeName(folder + "/" + (CheckFileName(name).empty() ? name : "new prefab") + ".prefab");
+			m_History.WillWrite(path);  // Undo takes the file back
+			if (VizEngine::SaveAsPrefab(GetScene(), entity, path)) last = path;
+			else m_ShowFault("The prefab was not written. The console says why.");
+		}
+		if (!last.empty()) ShowAsset(last);
+	}
+
 	// ----- Menus -----

 	void EntityCommands::DrawPrefabs()
```

- **Undo deletes the file.** `WillWrite()` tells the history about it before it exists (**Chapter 70e**). And the entity is no copy of a prefab any more.
- **An entity can have any name**, also `a/b` or nothing. `CheckFileName()` knows what is possible on all systems (**Chapter 72d**).
- **Several entities give several files.** The hierarchy puts only the outermost ones into the drag (**Chapter 69**). A child goes into the prefab of its parent, and does not get one of its own.

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff

 #include <VizEngine/Core/FieldFile.h>
 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Core/Scene.h>

 #include <functional>
 #include <map>
...
 		bool ShowsCode = true;  // In the tooltip

 		std::function<void(const std::vector<std::string>& ids)> ShowMaterials;  // Chapter 72g. The first one is the main one
+
+		// Chapter 72h
+		std::function<std::string(const std::vector<entt::entity>& entities)> CheckPrefabs;  // Why it is not possible, or an empty text
+		std::function<void(const std::vector<entt::entity>& entities, const std::string& folder)> MakePrefabs;

 		void Load() { m_Places.Load(); Pictures.Angles.Load(); }

...
 		void DrawMenu();
 		void DrawName(const AssetItem& item, float width);  // Chapter 72d
 		void TakeFiles(const std::string& folder);
+		void TakeEntities(const std::string& folder);  // Chapter 72h
 		void ListItemsAgain();
 		void ApplyRequests(const ImGuiMultiSelectIO& io);
 		std::vector<std::string> GetSelected(const std::string& first) const;
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 #include "AssetPicture.h"
 #include "Core/SceneEditing.h"
 #include "FieldWidgets.h"
+#include "HierarchyPanel.h"
 #include "Icons.h"

 #include <VizEngine/Engine.h>
...
 			DrawItems(theme);
 		const bool wantsMenu = ImGui::IsWindowHovered() && ImGui::IsMouseReleased(ImGuiMouseButton_Right);
 		ImGui::EndChild();
+		TakeEntities(m_Places.GetFolder());  // Chapter 72h. A folder below the mouse goes first, because it is smaller
 		// Not inside the files, or a click in the menu would begin a new selection there, which closes it
 		if (wantsMenu)
 			ImGui::OpenPopup("Menu");
...
 	void AssetPanel::TakeFiles(const std::string& folder)
 	{
 		if (ImGui::IsItemHovered()) m_Pointed = folder;  // Chapter 72e
+		TakeEntities(folder);  // Chapter 72h
 		std::vector<std::string> paths = GetDraggedAssets();
 		std::erase_if(paths, [&](const std::string& path) { return GetFile(path) != path || path == folder || GetFolder(path) == folder || !path.starts_with("assets/"); });
 		if (paths.empty() || !ImGui::BeginDragDropTarget()) return;
...
 		for (const std::string& id : std::exchange(m_Selected, {})) m_Selected.insert(GetNewName(id, names));
 		for (const std::string& id : std::exchange(m_Query.Open, {})) m_Query.Open.insert(GetNewName(id, names));
 		m_Main = m_ScrollTo = GetNewName(m_Main, names);
+	}
+
+	// Lines of the hierarchy become prefabs
+	void AssetPanel::TakeEntities(const std::string& folder)
+	{
+		const ImGuiPayload* dragged = ImGui::GetDragDropPayload();
+		if (!dragged || !dragged->IsDataType(EntityPayload) || !ImGui::BeginDragDropTarget()) return;
+		if (const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(EntityPayload, ImGuiDragDropFlags_AcceptBeforeDelivery))
+		{
+			const auto* first = static_cast<const entt::entity*>(payload->Data);
+			const std::vector<entt::entity> entities(first, first + payload->DataSize / sizeof(entt::entity));
+			if (const std::string fault = m_CanAdd ? CheckPrefabs(entities) : NoAssetsInGame; !fault.empty())
+				ShowDropFault(fault);
+			else if (payload->IsDelivery())
+				m_Next = [this, entities, folder]
+				{
+					MakePrefabs(entities, folder);
+					Refresh();  // The new files are selected. Nothing that is not in the list stays selected
+				};
+		}
+		ImGui::EndDragDropTarget();
 	}

 	void AssetPanel::Refresh()
```

`TakeEntities()` is called at two places: for a folder, and for the empty area, which means the open folder. If both are below the mouse, ImGui takes the smaller one.

`Refresh()` reads the folder again after the files are written. The browser also notices them by itself, but later. And it lets go of selected files that are not in its list, so the new prefab would not stay selected.

`AcceptBeforeDelivery` lets us look at the entities before you let go. So we can say why something is not possible while you can still go somewhere else. But where do we say it? The text at the mouse belongs to whoever has started the drag. For assets, this is the browser, and `ShowDropFault()` gives it the reason. Here, it is the hierarchy:

**Update `Editor/src/Panels/AssetDrag.h`:**

```diff

 	/** Next to the mouse, below the name of the asset: why it cannot be dropped here. For this frame. */
 	void ShowDropFault(const std::string& fault);
+	std::string TakeDropFault();  // For whoever draws the text at the mouse (Chapter 72h)
 	inline constexpr const char* NoAssetsInGame = "Stop the game first. After the stop, the scene is as it was before.";

 	/**
```

**Update `Editor/src/Panels/AssetDrag.cpp`:**

```diff
 		ImGui::Text("%s  %s", GetIcon(GetAssetKind(ids.front())), ids.front().substr(ids.front().rfind('/', ids.front().find('#')) + 1).c_str());
 		if (ids.size() > 1)
 			ImGui::TextDisabled("and %zu more", ids.size() - 1);
-		if (const std::string fault = std::exchange(s_Fault, ""); !fault.empty())
+		if (const std::string fault = TakeDropFault(); !fault.empty())
 		{
 			ImGui::PushTextWrapPos(20.0f * ImGui::GetFontSize());
 			ImGui::TextUnformatted(fault.c_str());
...
 			ids.push_back(id);
 		return ids;
 	}
+
+	std::string TakeDropFault() { return std::exchange(s_Fault, ""); }

 	void ShowDropFault(const std::string& fault)
 	{
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 			include(FindLine(m_Lines, ToUserData(m_Renamed)));

 		m_DropFault = std::exchange(m_NextDropFault, "");
+		if (const ImGuiPayload* dragged = ImGui::GetDragDropPayload(); m_DropFault.empty() && dragged && dragged->IsDataType(EntityPayload))
+			m_DropFault = TakeDropFault();  // From the asset browser (Chapter 72h)
 		while (clipper.Step())
 		{
 			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		{
 			return Previews::CanShow(GetAssetKind(id)) ? m_Assets.Pictures.Get(id, ImGui::GetTime()) : nullptr;
 		});
+		// Chapter 72h
+		m_Assets.CheckPrefabs = [this](const std::vector<entt::entity>& entities) { return m_Entities.CheckPrefabs(entities); };
+		m_Assets.MakePrefabs = [this](const std::vector<entt::entity>& entities, const std::string& folder) { m_Entities.MakePrefabs(entities, folder); };
 		m_Entities.ShowAsset = m_Inspector.ShowAsset = [this](const std::string& id) { ShowAsset(id); };
 	}

```

---

## Step 4: The Sandbox Can Rest

Do you remember how we have saved the first prefab? With a button in the Sandbox (**Chapter 60**). It got one more line for each new thing: parents, presets, saving a material, a second camera. For a long time, this was our editor.

Now each of these buttons exists twice, and the ones in the Sandbox are the worse ones. They have no undo, no question before they overwrite something, and one text field for the path of all prefabs. So they go.

Normally, code in this book only grows. Here, something better has taken its place, and we would have to keep both working for ever.

The Sandbox itself stays. It shows single features of the renderer, and compares pictures of different settings. The editor does not do that.

**Delete these functions from `Sandbox/src/SandboxApp.cpp`:**

- `DrawParent()`
- `DrawPrefab()`
- `DrawSelectedObject()`
- `DuplicateSelected()`
- `DrawMaterialOwner()`
- `FindFreeName()`
- `DrawPresets()`

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/RenderPath.h>

 #include <algorithm>
-#include <cctype>
 #include <chrono>
 #include <cmath>
 #include <cstdint>
...
 	void OnActivate(const Activate&, entt::entity) { IsOn = !IsOn; }
 };

-static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";
-
 class Sandbox : public VizEngine::Application
 {
 public:
...
 		section("Time", &Sandbox::DrawTime);
 		section("Input", &Sandbox::DrawInput);
 		section("Second View", &Sandbox::DrawSecondView);
-		section("Scene Objects", &Sandbox::DrawSceneObjects);
+		section("Selection", &Sandbox::DrawSelection);
 		section("Assets", &Sandbox::DrawAssets);
 		section("Lighting", &Sandbox::DrawLighting);
 		section("Scene Controls", &Sandbox::DrawSceneControls);
...
 		m_SceneRenderer->OnImGuiDebug(window);
 	}

-	void DrawSceneObjects(VizEngine::UIManager& uiManager)
+	// Which entity gets the outline and shows its shape. The editor is there to change it (Chapter 72h)
+	void DrawSelection(VizEngine::UIManager& uiManager)
 	{
 		auto& registry = m_Scene.GetRegistry();

...
 		// In the order in which they were created (Chapter 59). Children follow their parent (Chapter 53)
 		for (entt::entity root : m_Scene.GetRoots())
 			DrawBranch(uiManager, root, 0);
-
-		uiManager.Separator();
-
-		// Edit selected object. In a file, an entity can be without a name (Chapter 59)
-		if (registry.valid(m_SelectedObject) && registry.all_of<VizEngine::Name>(m_SelectedObject))
-		{
-			DrawSelectedObject(uiManager, m_SelectedObject);
-		}
-
-		uiManager.Separator();
-
-		// Add new objects
-		if (uiManager.Button("Add Pyramid"))
-		{
-			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/pyramid"), "Pyramid " + std::to_string(m_NextObjectID++));
-			registry.emplace<Spin>(newEntity);
-			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f, 4.0f, 2.0f);
-			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = GetMaterial("sandstone");
-		}
-		uiManager.SameLine();
-		if (uiManager.Button("Add Cube"))
-		{
-			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Cube " + std::to_string(m_NextObjectID++));
-			registry.emplace<Spin>(newEntity);
-			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f);
-			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = GetMaterial("brick");
-		}
-		uiManager.SameLine();
-		if (uiManager.Button("Add Duck"))
-		{
-			// Reads the file only if nobody has loaded the duck before (Chapter 56)
-			if (auto duck = VizEngine::Assets::GetModel(DuckFile); duck && duck->IsValid())
-			{
-				const entt::entity newEntity = m_Scene.Add(duck->GetMeshes()[0], "Duck " + std::to_string(m_NextObjectID++));
-				registry.emplace<Spin>(newEntity);
-				registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(0.02f);
-				registry.get<VizEngine::MeshRenderer>(newEntity).Surface = duck->GetMaterialForMesh(0);
-			}
-		}
-		uiManager.SameLine();
-		if (uiManager.Button("Add Sphere"))
-		{
-			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), "Sphere " + std::to_string(m_NextObjectID++));
-			registry.emplace<Spin>(newEntity);
-			auto& surface = *registry.get<VizEngine::MeshRenderer>(newEntity).Surface;  // One of its own
-			surface.BaseColor = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
-			surface.Metallic = 0.5f;
-			surface.Roughness = 0.3f;
-		}
-
-		// A second camera, where the active one is (Chapter 61). The inspector can take components away
-		const entt::entity activeCamera = m_Scene.GetActiveCamera();
-		if (registry.valid(activeCamera) && registry.all_of<VizEngine::Transform, VizEngine::CameraLens>(activeCamera)
-			&& uiManager.Button("Add Camera"))
-		{
-			// Copies first: emplace() can move the originals
-			const VizEngine::Transform transform = registry.get<VizEngine::Transform>(activeCamera);
-			const VizEngine::CameraLens lens = registry.get<VizEngine::CameraLens>(activeCamera);
-
-			m_SelectedObject = m_Scene.Create("Camera " + std::to_string(m_NextObjectID++));
-			registry.emplace<VizEngine::Transform>(m_SelectedObject, transform);
-			registry.emplace<VizEngine::CameraLens>(m_SelectedObject, lens);
-			m_Scene.SetParent(m_SelectedObject, m_Scene.GetParent(activeCamera), false);
-		}
-		uiManager.Separator();
-
-		// Copies of a prefab (Chapter 60). The button above, at the selected object, uses the same path
-		uiManager.InputText("Prefab", m_PrefabPath);
-		if (uiManager.Button("Add Prefab"))
-		{
-			const entt::entity copy = VizEngine::AddPrefab(m_Scene, m_PrefabPath);
-			if (copy != entt::null)
-			{
-				m_SelectedObject = copy;
-				if (auto* transform = registry.try_get<VizEngine::Transform>(copy))
-					transform->Position = glm::vec3(0.0f, 0.0f, -7.0f);
-			}
-		}
 		uiManager.Separator();

 		uiManager.Text("Outline of the selected object (F5)");
...
 	void DrawScene(VizEngine::UIManager& uiManager)
 	{
 		const std::string current = GetRuntime().GetScenePath();
-		if (!current.empty() && uiManager.Button("Save Scene"))
-			VizEngine::SaveScene(VizEngine::Paths::Resolve(current), m_Scene);
-
-		uiManager.Text("Click to load. Unsaved changes are lost");
+		uiManager.Text("Click to load");
 		std::error_code ignored;  // Without the folder, the list is empty
 		for (const auto& file : std::filesystem::directory_iterator(VizEngine::Paths::Resolve("assets/scenes"), ignored))
 		{
...

 	entt::entity m_SelectedObject = entt::null;
 	VizEngine::UUID m_SelectedID;  // Before another scene is loaded (Chapter 65)
-	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
-	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique

 	// Engine stats
 	bool m_ShowEngineStats = true;
```

The list of entities stays under the name "Selection". The outline and the shapes of colliders need to know which entity you mean. The list of scenes stays too, or the Sandbox could only show one. But "Save Scene" is gone: a program that cannot change a scene does not have to save it.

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

1. **Make a material from textures.** Download a set from [Poly Haven](https://polyhaven.com/textures) or [ambientCG](https://ambientcg.com), and import it. Select its pictures, click them with the right mouse button, and click "New Material from 3 Pictures":

   ![The new material beside its three textures. Its name is a text field. The inspector shows it on a ball, with the color, the normals and the roughness in their fields](../images/72h-set.png)

   Type a name, press Enter, and drag the material onto a house.
2. **Try a set with a height map.** The material is made, and a message says which picture was left out.
3. **Select the textures of several sets** at once. Each set gets its material.
4. **Make an empty material.** Click an empty place in the browser with the right mouse button.
5. **Make a scene** in `assets/scenes`, type its name, and double-click it.
6. **Drag an entity** from the hierarchy into the browser:

   ![The duck from the box is a new prefab in the asset browser, and is selected there. In the hierarchy, its line has the color of a copy. The history says Saved Duck.prefab](../images/72h-prefab.png)

   Press Ctrl+Z. The file is gone, and the entity is as before.
7. **Drag a copy of a prefab** into a folder. The text at the mouse says that it already is one.
8. **Start the Sandbox.** Its section "Selection" has the list of entities and the settings of the outline below it, and nothing else:

   ![The Sandbox with its settings window. The section Selection is open and has the list of entities. Ground is selected](../images/72h-sandbox.png)

---

## What Does It Cost?

`SandboxApp.cpp` had 1768 lines, and now has 1475. `TextureSets.cpp` has 168.

Making a material loads its textures, as opening a scene would. They are loaded one after the other, and the editor waits for them.

---

## Limits of the Method

- **Only known words are found.** A set with names in another language gives one material for each picture.
- **Metallic alone, height, opacity and DirectX normals** are left out.
- **Undo does not delete new materials and scenes.** It deletes new prefabs, because the entity has changed too.
- **All new scenes are the same**: a sky, a sun and a camera. To start from something else, duplicate a scene.
- **No empty prefabs.** Make an entity first.
- **The Sandbox cannot change entities any more.** If you want to try a component of its own code, use the editor and "Play".
- **Not tried on a real Windows.** The code compiles with clang-cl, and passes the tests in Wine.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The bricks shine like metal | A gray roughness map, and Metallic is 1 | `HasMetallic` |
| The bricks look like plastic | Roughness is still 0.5, and is multiplied with the map | Set it to 1 |
| Joints stick out instead of going in | A normal map for DirectX | Leave it out, or use the one for OpenGL |
| The bricks are too smooth | The roughness was loaded as a color | `TextureUse::Data` |
| A new material is called "Unnamed" | Only the file has a name | `SaveNewMaterial()` |
| A child becomes a prefab inside of the prefab of its parent | All selected entities were dropped | Only the outermost ones |
| The new prefab is in the browser, but not selected | The list did not know it yet when it was selected | `Refresh()` |
| The reason is not at the mouse | The hierarchy draws the text, and not the browser | `TakeDropFault()` |

---

## Milestone

**Chapter 72h Complete — New Assets**

At this point, your editor has:

**New materials and scenes** in the folder that you see, with their names typed afterwards.

**Materials from textures**, with every map in its place.

**Prefabs with a drag**, one or many, with undo.

**A smaller Sandbox**, which only shows what the renderer can do.

---

## Exercises

1. **Say why.** The message lists the pictures that were left out, but it has the same reason for all. A DirectX normal map has another one than a height map, and a second color yet another one. Let `FindTextureSets()` return the reason for each picture. *Check:* extend the test with several sets. Each of the five pictures has the right reason.
2. **Keep the original.** Sometimes you want a prefab from an entity, and the entity should stay as it is. Do this if Ctrl is held while you drop it. *Check:* after the drop, the file is there, and the line in the hierarchy does not have the color of a copy. Ctrl+Z deletes the file.
3. **Your own words.** Think of the last textures that you have downloaded. Add their names to the table of the test, and run it. *Check:* the new line fails first, and passes after you have added a word to `s_Words`.

---

## What's Next

You can fill a project from nothing now. But you cannot make one. Each project of this book has started with a folder, a `CMakeLists.txt` and four files that you have typed.

**Chapter 72i: Creating and Opening Projects** gives the editor a start screen. It lists your projects, and makes new ones from a template.

> **Next:** [Chapter 72i: Creating and Opening Projects](72i_Projects.md)

> **Previous:** [Chapter 72g: Materials](72g_Materials.md)

> **Index:** [Table of Contents](INDEX.md)
