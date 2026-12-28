\newpage

# Chapter 69b: Editing Entities

In the last chapter, you could see all entities of a scene and put them in order. In this chapter, you make new ones, copy, rename and delete them. At the end, you copy a street lamp out of one scene and paste it into another one.

---

## Introduction

Everything in our scenes has been written into a file by hand, or made by code. The editor can save a scene, but it cannot add one cube to it.

Creating and deleting is easy, because the engine can do both since **Chapter 51**. Even copying seems to be solved: `Scene::Duplicate()` copies a whole branch since **Chapter 58**. But try to use it for Ctrl+C and Ctrl+V:

- **When does it copy?** At Ctrl+C, nobody knows yet where the copy will go. If we remember the entity and copy it at Ctrl+V, it can be changed or deleted by then.
- **Where is the copy in between?** The user opens another scene, and everything from the old one is gone.
- **What about two editors?** Or a lamp that you want to send to somebody in a message?

We need a form for some entities in which they can exist without a scene. We have one already. In **Chapter 67e**, a whole scene became a text in memory, the same as in its file. A branch can be a text in the same way.

**This chapter's solution** is one function that turns some entities into text, and one that adds such a text to a scene. The clipboard of the system can carry any text, so it carries our entities too. Cut, copy, paste and duplicate are then only a few lines each.

The idea to keep from this chapter:

> **A branch of the scene is a text. To copy it, give new names to everything in the text, and read it like a scene file.**

---

## What We're Building

![The editor with the menu of a right click on the duck. It has Create Below, which is open and shows Empty, Cube, Sphere, Plane, Light, Sun, Camera, Sky and Prefab, and all commands from Cut to Delete](../images/69b-menu.png)

| Class / File | Description |
|---|---|
| **SceneFile** update | `WriteBranches()` and `ReadBranches()`, for entities as text. |
| **SceneEditing** update | Creates, groups, copies, renames and deletes, all without a window. |
| **EditingTests.cpp** | New. Eighteen tests. |
| **Commands** update | Commands that are not always possible. |
| **HierarchyPanel** update | A text field in the line, and a menu on a right click. |
| **EntityCommands** | New. The menus Edit and Create, and the question before deleting. |

---

## Background

### Copying means renaming

Each entity has an ID, and there may be only one entity with it (**Chapter 59**). So a text cannot be read twice into the same scene. The copies need new IDs. But the IDs are also in other places of the text:

```json
{
  "Entities": [
    { "ID": "1111...", "Components": { "Name": { "Value": "Door" },
      "Lock": { "Key": "2222..." } } },
    { "ID": "2222...", "Parent": "1111...", "Components": { "Name": { "Value": "Key" } } }
  ]
}
```

If both get new IDs, `Parent` and `Lock.Key` have to follow. Otherwise the copied door opens with the old key.

`Scene::Duplicate()` does this with handles: it makes a table from each original to its copy, and corrects each reference afterwards. In a text, it is simpler. We make a table from each old ID to a new one, and replace every ID *in the text*, wherever it is. What we get is a text about other entities, and the code from **Chapter 59** can read it.

```mermaid
flowchart LR
    A["Entities"] -->|"WriteBranches()"| B["Text with old IDs"]
    B --> C["Clipboard"]
    C --> D["Text with new IDs"]
    D -->|"as a scene file"| E["Copies"]
```

There is a second advantage. In the editor, the Sandbox's own components, such as `Spin`, are not registered, and the scene keeps them as text (**Chapter 59**). `Duplicate()` cannot look for references in there. Replacing IDs in a text can.

### Three kinds of references

| The reference points to | After pasting |
|---|---|
| an entity in the text | its copy |
| an entity outside, and the scene has it | the same entity as before |
| an entity outside, and the scene does not have it | nothing |

Copy a lamp that points to its switch, and the second lamp has the same switch. Copy both together, and the new lamp has the new switch. In another scene, a lamp without its switch has none.

### Parts of a prefab have no entry

A copy of a prefab is only a link in the file (**Chapter 60**). Its parts have no entry, but other entities can point to them. Their IDs are calculated from the ID of the root and the one in the prefab file, with `UUID::Combine()`. So we know them too: for each link in the text, we put all its parts into the table.

There is one trap. A copy inside of another copy starts at the outermost one: the lamp in a street has IDs that depend on the *street* (**Chapter 60b**). If you copy only the lamp, it stands alone, and its IDs have to start at the lamp. This is a case for the function that writes, because it still knows both.

### Where does a copy go?

In the tree, a pasted entity comes after the selected one, with the same parent. With **Paste Below**, it becomes the last child of the selected one.

In the world, it is more difficult. The numbers in a `Transform` are relative to the parent (**Chapter 53**). A lamp with `x = 2` in a house at `x = 10` is at 12. Paste it below a tree at `x = 3`, and it would be at 5. But when you drag the lamp to the tree, it stays at 12 (**Chapter 69**), and there is an option for that. Pasting should do the same.

The text still says who the parent was. If the scene has this parent, the copy goes there first, where its numbers are right. Then it moves to its new place like an entity that somebody drags. If the scene does not have this parent, we take the numbers as they are.

---

## Step 1: Entities as Text

**Update `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include <entt/entity/entity.hpp>
 #include <filesystem>
 #include <string>
+#include <vector>

 namespace VizEngine
 {
...

 	/** Why SaveScene() would refuse this scene (Chapter 67e). Empty if it can be saved. */
 	VizEngine_API std::string CheckScene(const Scene& scene);
+
+	/**
+	 * These entities and everything below them, in the format of a scene file (Chapter 69b). Transient ones are left out.
+	 * A part of a prefab copy whose root is not among them becomes an entity of its own.
+	 * @param entities None of them is below another one
+	 */
+	VizEngine_API std::string WriteBranches(Scene& scene, const std::vector<entt::entity>& entities);
+
+	/**
+	 * Add the entities of such a text, or of a whole scene file, to the scene (Chapter 69b). All get new IDs, and references
+	 * between them follow. A parent or a reference outside of the text stays if the scene has that entity.
+	 * @param name Only for the log
+	 * @return Those without a parent in the text. Empty if the text makes no sense or needs a prefab that is not there.
+	 * Then the scene is unchanged
+	 */
+	VizEngine_API std::vector<entt::entity> ReadBranches(const std::string& text, const std::string& name, Scene& scene);
 }
```

First, the function that writes:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 #include "VizEngine/Log.h"

 #include <fstream>
+#include <set>

 namespace fs = std::filesystem;

...
 		for (entt::entity entity : saved)
 			context.IDs.try_emplace(entity, scene.GetID(entity));  // A part can have its ID already (Chapter 60b)

+		const std::set<entt::entity> written(saved.begin(), saved.end());
 		json entities = json::array();
 		for (entt::entity entity : saved)
 		{
-			// The link stands for it (Chapter 60)
-			if (const auto* part = registry.try_get<PrefabPart>(entity); part && part->Copy != copy) continue;
+			// The link stands for it (Chapter 60), if there is one (Chapter 69b)
+			if (const auto* part = registry.try_get<PrefabPart>(entity); part && part->Copy != copy && written.contains(part->Copy)) continue;

 			json entry;
 			entry["ID"] = context.IDs[entity].ToText();
...
 		ReadScene(root, name, scene);
 		return true;
 	}
+
+	// =========================================================================
+	// Some entities as text (Chapter 69b)
+	// =========================================================================
+
+	std::string WriteBranches(Scene& scene, const std::vector<entt::entity>& entities)
+	{
+		std::vector<entt::entity> saved;
+		for (entt::entity entity : entities)
+			Collect(scene, entity, saved);
+
+		// A parent or a reference outside of the text keeps its ID. Perhaps the scene has it when the text comes back
+		entt::registry& registry = scene.GetRegistry();
+		FileContext context = MakeContext(registry);
+		for (entt::entity entity : saved)
+			context.IDs[entity] = scene.GetID(entity);
+
+		// The ID of a part starts at its outermost copy (Chapter 60b). In the text, that can be another one than in the scene
+		const std::set<entt::entity> written(saved.begin(), saved.end());
+		for (entt::entity entity : saved)
+		{
+			entt::entity copy = entity;
+			for (const PrefabPart* part; (part = registry.try_get<PrefabPart>(copy)) && written.contains(part->Copy);)
+				copy = part->Copy;
+			if (copy != entity)
+				context.IDs[entity] = UUID::Combine(context.IDs[copy], GetPartID(registry, registry.get<PrefabPart>(entity), copy));
+		}
+
+		json root;
+		WriteEntities(root, scene, saved, context);
+		return root.dump(2) + '\n';
+	}
 }
```

**`MakeContext()`** has the IDs of all entities in the scene (**Chapter 59**), not only of those that we write. That is why a reference to the outside, and the parent of the first entity, are in the text.

**What if you copy a single part?** `WriteEntities()` has left out all parts, because the link stands for them. Without the link, nobody stands for them. So the new condition asks if the root of the copy is written as well. If not, the part gets an entry with all its components, and becomes an entity of its own. For scenes and prefabs, nothing changes, because there the root is always included.

**The loop with `copy`** is the trap from above. It goes from a part to its copy, and from there further out, but only as far as the text goes.

---

## Step 2: Text Becomes Entities

For the parts, we need two functions that `Prefab.cpp` had for itself:

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 	bool ReadPrefab(const std::filesystem::path& file, Prefab& prefab);
 	bool ConnectPrefab(Prefab& prefab);  // Fill in Nested and Root. False if it contains itself (Chapter 60b)

+	// Chapter 69b
+	bool IsComplete(const Prefab& prefab);  // No file is missing, also not inside
+	std::vector<UUID> CollectIDs(const Prefab& prefab);  // Of everything in the file, also inside of nested prefabs. The root comes first
+
 	// The ID of a part in the scene, or in the file of a copy further out (Chapter 60b)
 	UUID GetPartID(const entt::registry& registry, const PrefabPart& part, entt::entity fileOf = entt::null);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
+
 #include "Prefab.h"
 #include "Assets.h"
 #include "ComponentRegistry.h"
...
 			[&](const auto& entry) { return Contains(*entry.second, path); });
 	}

-	static bool IsComplete(const Prefab& prefab)
+	bool IsComplete(const Prefab& prefab)
 	{
 		return !prefab.IsMissing && std::all_of(prefab.Nested.begin(), prefab.Nested.end(),
 			[](const auto& entry) { return IsComplete(*entry.second); });
...
 		return IsComplete(*copy.Source) && copy.Source == Assets::GetPrefab(copy.Source->Path);
 	}

-	// The IDs of everything in the file, also inside of nested prefabs. The root comes first
-	static std::vector<UUID> CollectIDs(const Prefab& prefab)
+	std::vector<UUID> CollectIDs(const Prefab& prefab)
 	{
 		std::vector<UUID> ids;
 		for (const json& entry : prefab.Entities)
```

Reading a scene had one function for everything. The middle of it is what we need: create, fill, connect. We move it into `ReadEntities()`, without the two parts that belong only to a whole scene, which are clearing it and looking for the camera:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff

 #include "SceneFile.h"
 #include "Assets.h"
+#include "ComponentRegistry.h"
 #include "Components.h"
 #include "JsonFiles.h"
 #include "Paths.h"
...
 #include "VizEngine/Log.h"

 #include <fstream>
+#include <map>
 #include <set>

 namespace fs = std::filesystem;
...
 		}
 	}

-	static void ReadScene(const json& root, const std::string& name, Scene& scene)
-	{
-		scene.Clear();
+	// Add all entities of the text to the scene, in its order
+	static std::vector<entt::entity> ReadEntities(const json& root, const std::string& name, Scene& scene, FileContext& context)
+	{
 		entt::registry& registry = scene.GetRegistry();
-		FileContext context;
-		ReadMaterials(root, name, context);

 		// First all entities, without anything. A component or a child can come before what it points to
 		std::vector<entt::entity> created;
...
 			if (parent == context.Entities.end() || !scene.SetParent(created[i], parent->second, false))
 				VP_CORE_WARN("{}: {} cannot be the parent of an entity. That one gets no parent", name, entry["Parent"].dump());
 		}
+		return created;
+	}
+
+	static void ReadScene(const json& root, const std::string& name, Scene& scene)
+	{
+		scene.Clear();
+		FileContext context;
+		ReadMaterials(root, name, context);
+		const std::vector<entt::entity> created = ReadEntities(root, name, scene, context);

 		const auto id = ReadID(root, "Camera");
 		if (const auto camera = id ? context.Entities.find(*id) : context.Entities.end(); camera != context.Entities.end())
...
 		WriteEntities(root, scene, saved, context);
 		return root.dump(2) + '\n';
 	}
+
+	// Wherever they are in the text, also in components that nobody has registered
+	static void ReplaceIDs(json& value, const std::map<std::string, std::string>& ids)
+	{
+		if (value.is_string())
+		{
+			const auto id = ids.find(value.get<std::string>());
+			if (id != ids.end()) value = id->second;
+		}
+		else if (value.is_structured())
+		{
+			for (json& each : value)
+				ReplaceIDs(each, ids);
+		}
+	}
+
+	// A material without a file that the scene has already is used again. Otherwise, each copy would bring another one
+	static void ShareMaterials(Scene& scene, std::vector<std::shared_ptr<Material>>& materials)
+	{
+		if (materials.empty()) return;
+		entt::registry& registry = scene.GetRegistry();
+		for (entt::entity entity : registry.view<entt::entity>(entt::exclude<PrefabCopy, PrefabPart>))  // Those belong to the prefab
+		{
+			for (const ComponentType& type : ComponentRegistry::GetAll())
+			{
+				void* component = type.Find(registry, entity);
+				if (!component) continue;
+				for (const ComponentField& field : type.Fields)
+				{
+					const FieldValue value = field.Get(component);
+					auto* const* known = std::get_if<std::shared_ptr<Material>*>(&value);
+					if (!known || !**known || !Assets::FindID(**known).empty()) continue;
+					for (auto& material : materials)
+					{
+						if (material->Name == (**known)->Name && WriteMaterial(*material) == WriteMaterial(***known))
+							material = **known;
+					}
+				}
+			}
+		}
+	}
+
+	std::vector<entt::entity> ReadBranches(const std::string& text, const std::string& name, Scene& scene)
+	{
+		json root = json::parse(text, nullptr, false);
+		if (!CheckRoot(root, name)) return {};
+
+		std::map<std::string, std::string> ids;  // From the old to the new ones
+		for (const json& entry : root["Entities"])
+		{
+			const UUID id = ReadID(entry, "ID").value_or(UUID());
+			const UUID newID = UUID::Create();
+			ids[id.ToText()] = newID.ToText();
+
+			const auto link = entry.find("Prefab");
+			if (link == entry.end() || !link->is_string()) continue;
+			const auto prefab = Assets::GetPrefab(link->get<std::string>());
+			if (!IsComplete(*prefab))
+			{
+				VP_CORE_ERROR("{}: {} is missing, so nothing is added", name, prefab->Path);
+				return {};
+			}
+			for (const UUID& part : CollectIDs(*prefab))
+				ids.try_emplace(UUID::Combine(id, part).ToText(), UUID::Combine(newID, part).ToText());
+		}
+
+		FileContext context = MakeContext(scene.GetRegistry());
+		std::vector<bool> isOutermost;
+		for (json& entry : root["Entities"])
+		{
+			const auto parent = ReadID(entry, "Parent");
+			isOutermost.push_back(!parent || !ids.contains(parent->ToText()));
+			if (parent && isOutermost.back() && !context.Entities.contains(*parent))
+				entry.erase("Parent");  // It was in another scene
+		}
+		ReplaceIDs(root["Entities"], ids);
+		ReadMaterials(root, name, context);
+		ShareMaterials(scene, context.Materials);
+
+		std::vector<entt::entity> outermost;
+		const std::vector<entt::entity> created = ReadEntities(root, name, scene, context);
+		for (size_t i = 0; i < created.size(); i++)
+		{
+			if (isOutermost[i]) outermost.push_back(created[i]);
+		}
+		return outermost;
+	}
 }
```

**First look, then act.** The text comes from the clipboard, so it can be anything: a shopping list, or entities from another project. A copy of a prefab that this project does not have is more than ugly. A scene with a missing prefab cannot be saved (**Chapter 60**), so one Ctrl+V would block your work. All this is checked before the first entity exists.

**Materials without a file** are in the text as well. Paste the same cube ten times, and there would be ten equal materials. `ShareMaterials()` looks if the scene has the same one, with the same name and the same values, and uses that. If you have changed the material since you copied the cube, they are different, and the copy gets what was in the text.

**It reads a scene file, too.** `ReadBranches()` does not ask where the text comes from. Copy the contents of a scene file in a text editor, press Ctrl+V, and you have the whole scene inside of the open one.

---

## Step 3: New Entities

New entities, the menus and a new scene all need a sun and a sky. So we take both out of `MakeNewScene()`. And we need a list of prefabs, like the one of the scenes:

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 		std::string m_FileText;
 	};

+	// Also for the menu Create (Chapter 69b)
+	void AddSun(entt::registry& registry, entt::entity entity);
+	void AddSky(entt::registry& registry, entt::entity entity);
+
 	/** A camera, a sun and a sky, without any file. */
 	void MakeNewScene(VizEngine::Scene& scene);

 	/** The scenes of the project, such as "assets/scenes/street.scene", in the order of the alphabet. */
 	std::vector<std::string> ListScenes();

+	/** The same for prefabs, such as "assets/prefabs/lamp.prefab" (Chapter 69b). */
+	std::vector<std::string> ListPrefabs();
+
 	/** All folders of the project where a scene can be, such as "assets/scenes". That one is always there. */
 	std::vector<std::string> ListFolders();
 }
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff
 		return name.substr(0, name.rfind('.'));
 	}

+	void AddSun(entt::registry& registry, entt::entity entity)
+	{
+		registry.emplace<VizEngine::DirectionalLight>(entity, glm::vec3(-0.5f, -0.7f, 0.5f), glm::vec3(4.0f, 3.9f, 3.7f));
+	}
+
+	void AddSky(entt::registry& registry, entt::entity entity)
+	{
+		registry.emplace<VizEngine::Environment>(entity).IBLIntensity = 1.0f;
+		registry.emplace<VizEngine::Atmosphere>(entity);
+		registry.emplace<VizEngine::PostProcessing>(entity);
+	}
+
 	void MakeNewScene(VizEngine::Scene& scene)
 	{
 		entt::registry& registry = scene.GetRegistry();

 		// The sky takes the direction of the first light (Chapter 58c)
-		const entt::entity sky = scene.Create("Sky");
-		registry.emplace<VizEngine::Environment>(sky).IBLIntensity = 1.0f;
-		registry.emplace<VizEngine::Atmosphere>(sky);
-		registry.emplace<VizEngine::PostProcessing>(sky);
-		registry.emplace<VizEngine::DirectionalLight>(scene.Create("Sun"), glm::vec3(-0.5f, -0.7f, 0.5f), glm::vec3(4.0f, 3.9f, 3.7f));
+		AddSky(registry, scene.Create("Sky"));
+		AddSun(registry, scene.Create("Sun"));

 		const entt::entity camera = scene.Create("Camera");
 		registry.emplace<VizEngine::Transform>(camera, glm::vec3(0.0f, 1.7f, -8.0f));
...
 		return paths;
 	}

-	std::vector<std::string> ListScenes()
+	static std::vector<std::string> ListFiles(const std::string& ending)
 	{
-		std::vector<std::string> scenes;
+		std::vector<std::string> files;
 		ForEachEntry([&](const fs::directory_entry& entry, const std::string& path)
 		{
 			std::error_code error;
-			if (path.ends_with(".scene") && entry.is_regular_file(error)) scenes.push_back(path);
+			if (path.ends_with(ending) && entry.is_regular_file(error)) files.push_back(path);
 		});
-		return Sort(std::move(scenes));
+		return Sort(std::move(files));
 	}
+
+	std::vector<std::string> ListScenes() { return ListFiles(".scene"); }
+	std::vector<std::string> ListPrefabs() { return ListFiles(".prefab"); }

 	std::vector<std::string> ListFolders()
 	{
```

**Update `Editor/src/Core/SceneEditing.h`:**

```diff
 // Chapter 69: Scene Hierarchy — changes of the tree, and why some are impossible.

 #pragma once
+
+#include "EditorCamera.h"

 #include <VizEngine/Core/Scene.h>

...

 	/** Either all of them move and stay in this order, or none. Returns what CheckMove() says. */
 	std::string MoveEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, entt::entity parent, entt::entity before, bool keepWorld);
+
+	// =========================================================================
+	// Chapter 69b
+	// =========================================================================
+
+	struct EditingOptions
+	{
+		bool AskBeforeDelete = true;
+		bool NumberCopies = true;   // Duck, Duck 2, Duck 3
+		bool CreateInView = true;   // In front of the camera of the editor. Otherwise at the origin
+		float Distance = 5.0f;      // Meters from that camera
+		float Step = 0.5f;          // The place of a new entity is a multiple of it. 0: not rounded
+	};
+
+	/** What a command has made, or why it could not. */
+	struct EditResult
+	{
+		std::string Fault;
+		std::vector<entt::entity> Entities;
+	};
+
+	// ----- Places and names -----
+
+	/** The one that comes after it in the tree, with the same parent. entt::null if it is the last one. */
+	entt::entity GetNextSibling(const VizEngine::Scene& scene, entt::entity entity);
+
+	/** The same, but never a part of a prefab. What comes in between goes after all of them. */
+	entt::entity GetPlaceAfter(const VizEngine::Scene& scene, entt::entity entity);
+
+	/** The name, or the name with the next number that no sibling has. */
+	std::string GetFreeName(const VizEngine::Scene& scene, const std::string& name, entt::entity parent);
+
+	// ----- New entities -----
+
+	enum class NewEntity { Empty, Cube, Sphere, Plane, Light, Sun, Camera, Sky };
+
+	/** The place in the world where a new entity goes. */
+	glm::vec3 GetNewPlace(const CameraPlace& camera, const EditingOptions& options);
+
+	/**
+	 * Below a parent, it is at the parent. An entity without a Transform always becomes a root.
+	 * The first camera of a scene becomes the active one.
+	 * @param place Only counts without a parent
+	 */
+	EditResult CreateEntity(VizEngine::Scene& scene, NewEntity kind, entt::entity parent, const glm::vec3& place, const EditingOptions& options);
+
+	/** A copy of a prefab, such as "assets/prefabs/lamp.prefab". */
+	EditResult CreateFromPrefab(VizEngine::Scene& scene, const std::string& path, entt::entity parent, const glm::vec3& place, const EditingOptions& options);
+
+	/** The entities go below a new one in the middle of them. They stay where they are in the world. */
+	EditResult GroupEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options);
 }
```

**Update `Editor/src/Core/SceneEditing.cpp`:**

```diff

 #include "SceneEditing.h"
 #include "HierarchyLines.h"
-
+#include "SceneDocument.h"
+
+#include <VizEngine/Core/Assets.h>
+#include <VizEngine/Core/ComponentRegistry.h>
 #include <VizEngine/Core/Components.h>
+#include <VizEngine/Core/Light.h>
+#include <VizEngine/Core/Prefab.h>
+#include <VizEngine/Core/SceneFile.h>

 #include <algorithm>
+#include <cctype>
+#include <iterator>
+#include <map>
+#include <set>
+#include <utility>

 namespace Editor
 {
...
 			scene.Place(entity, parent, before, keepWorld);
 		return "";
 	}
+
+	// =========================================================================
+	// Places and names (Chapter 69b)
+	// =========================================================================
+
+	static std::vector<entt::entity> GetSiblings(const Scene& scene, entt::entity parent)
+	{
+		return parent != entt::null ? scene.GetChildren(parent) : scene.GetRoots();
+	}
+
+	entt::entity GetNextSibling(const Scene& scene, entt::entity entity)
+	{
+		const std::vector<entt::entity> siblings = GetSiblings(scene, scene.GetParent(entity));
+		const auto place = std::find(siblings.begin(), siblings.end(), entity);
+		return place != siblings.end() && place + 1 != siblings.end() ? *(place + 1) : entt::null;
+	}
+
+	entt::entity GetPlaceAfter(const Scene& scene, entt::entity entity)
+	{
+		entt::entity next = GetNextSibling(scene, entity);
+		while (next != entt::null && scene.GetRegistry().all_of<VizEngine::PrefabPart>(next))
+			next = GetNextSibling(scene, next);
+		return next;
+	}
+
+	std::string GetFreeName(const Scene& scene, const std::string& name, entt::entity parent)
+	{
+		std::set<std::string> names;
+		for (entt::entity sibling : GetSiblings(scene, parent))
+			names.insert(GetName(scene, sibling));
+		if (!names.contains(name)) return name;
+
+		// "Light 1" goes on with "Light 2", and "Duck" too
+		const size_t space = name.rfind(' ');
+		const std::string end = space != std::string::npos ? name.substr(space + 1) : "";
+		const bool hasNumber = space > 0 && !end.empty() && end.size() < 7
+			&& std::all_of(end.begin(), end.end(), [](unsigned char c) { return std::isdigit(c); });
+		const std::string base = hasNumber ? name.substr(0, space) : name;
+		int number = hasNumber ? std::stoi(end) : 1;
+		std::string free;
+		do free = base + " " + std::to_string(++number);
+		while (names.contains(free));
+		return free;
+	}
+
+	static void GiveFreeName(Scene& scene, entt::entity entity, entt::entity parent, const EditingOptions& options)
+	{
+		auto* name = scene.GetRegistry().try_get<VizEngine::Name>(entity);
+		if (!options.NumberCopies || !name) return;
+
+		// It must not see itself
+		const std::string old = std::exchange(name->Value, "");
+		name->Value = GetFreeName(scene, old, parent);
+	}
+
+	// =========================================================================
+	// New entities (Chapter 69b)
+	// =========================================================================
+
+	glm::vec3 GetNewPlace(const CameraPlace& camera, const EditingOptions& options)
+	{
+		if (!options.CreateInView) return glm::vec3(0.0f);
+
+		EditorCamera view;
+		view.Place = camera;
+		const glm::vec3 place = camera.Position + view.GetCamera(1.0f).GetForward() * options.Distance;
+		return options.Step > 0.0f ? glm::round(place / options.Step) * options.Step : place;
+	}
+
+	// The new entity is a root. Give it its name and its parent
+	static EditResult Finish(Scene& scene, entt::entity entity, entt::entity parent, const glm::vec3& place, const EditingOptions& options)
+	{
+		auto* transform = scene.GetRegistry().try_get<VizEngine::Transform>(entity);
+		if (!transform)
+			parent = entt::null;
+		else if (parent == entt::null)
+			transform->Position = place;
+		GiveFreeName(scene, entity, parent, options);
+		if (parent != entt::null)
+			scene.SetParent(entity, parent, false);
+		return { "", { entity } };
+	}
+
+	EditResult CreateEntity(Scene& scene, NewEntity kind, entt::entity parent, const glm::vec3& place, const EditingOptions& options)
+	{
+		if (const std::string fault = CheckMove(scene, {}, parent, entt::null); !fault.empty()) return { fault, {} };
+
+		static const char* const names[] = { "Empty", "Cube", "Sphere", "Plane", "Light", "Sun", "Camera", "Sky" };
+		entt::registry& registry = scene.GetRegistry();
+		const entt::entity entity = scene.Create(names[static_cast<int>(kind)]);
+		if (kind != NewEntity::Sun && kind != NewEntity::Sky)
+			registry.emplace<VizEngine::Transform>(entity);
+
+		const auto addMesh = [&](const char* id) { registry.emplace<VizEngine::MeshRenderer>(entity, VizEngine::Assets::GetMesh(id)); };
+		switch (kind)
+		{
+			case NewEntity::Empty: break;
+			case NewEntity::Cube: addMesh("builtin/cube"); break;
+			case NewEntity::Sphere: addMesh("builtin/sphere/0.5/32"); break;
+			case NewEntity::Plane: addMesh("builtin/plane/10/1"); break;
+			case NewEntity::Light: registry.emplace<VizEngine::PointLight>(entity); break;
+			case NewEntity::Sun: AddSun(registry, entity); break;
+			case NewEntity::Sky: AddSky(registry, entity); break;
+			case NewEntity::Camera:
+				registry.emplace<VizEngine::CameraLens>(entity);
+				if (scene.GetActiveCamera() == entt::null)
+					scene.SetActiveCamera(entity);
+				break;
+		}
+		return Finish(scene, entity, parent, place, options);
+	}
+
+	EditResult CreateFromPrefab(Scene& scene, const std::string& path, entt::entity parent, const glm::vec3& place, const EditingOptions& options)
+	{
+		if (const std::string fault = CheckMove(scene, {}, parent, entt::null); !fault.empty()) return { fault, {} };
+
+		const entt::entity copy = VizEngine::AddPrefab(scene, path);
+		if (copy == entt::null) return { path + " cannot be loaded. The console says why.", {} };
+		return Finish(scene, copy, parent, place, options);
+	}
+
+	EditResult GroupEntities(Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (entities.empty()) return {};
+
+		// Below the parent that all of them have, if there is one
+		entt::entity parent = scene.GetParent(entities.front());
+		glm::vec3 middle(0.0f);
+		for (entt::entity entity : entities)
+		{
+			if (!registry.all_of<VizEngine::Transform>(entity)) return { "\"" + GetName(scene, entity) + "\" has no Transform, so it cannot be below something.", {} };
+			if (scene.GetParent(entity) != parent)
+				parent = entt::null;
+			middle += glm::vec3(scene.ComputeWorldMatrix(entity)[3]) / static_cast<float>(entities.size());
+		}
+		if (const std::string fault = CheckMove(scene, entities, parent, entt::null); !fault.empty()) return { fault, {} };
+
+		const entt::entity group = scene.Create("Group");
+		registry.emplace<VizEngine::Transform>(group).Position = middle;
+		GiveFreeName(scene, group, parent, options);
+		scene.Place(group, parent, scene.GetParent(entities.front()) == parent ? entities.front() : entt::null);
+		return { MoveEntities(scene, entities, group, entt::null, true), { group } };
+	}
 }
```

`HierarchyPanel.cpp` had a `GetNextSibling()` for itself. It is in `SceneEditing` now:

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 	// =========================================================================
 	// Dragging
 	// =========================================================================
-
-	static entt::entity GetNextSibling(const Scene& scene, entt::entity entity)
-	{
-		const entt::entity parent = scene.GetParent(entity);
-		const std::vector<entt::entity> siblings = parent != entt::null ? scene.GetChildren(parent) : scene.GetRoots();
-		const auto place = std::find(siblings.begin(), siblings.end(), entity);
-		return place != siblings.end() && place + 1 != siblings.end() ? *(place + 1) : entt::null;
-	}

 	void HierarchyPanel::DropOnLine(Scene& scene, const Selection& selection, const Theme& theme, const HierarchyLine& line)
 	{
```

**Five meters in front of you.** A new cube at the origin is often behind a house, and you would have to search for it. So it goes to where you look. The place is rounded to half a meter, because `x = 3.5` is easier to work with than `x = 3.4817`.

**Below a parent, it is at the parent.** Its `Transform` has only zeros then. A light that you create below a lamp is in the lamp.

**A free name.** If there is a "Cube" already, the new one is "Cube 2". Names do not have to be different, because the IDs are. It is only for you, and an option switches it off. For a moment, the entity has no name, or it would find its own name and count too far.

**A group** stands in the middle of its entities, not at the origin. When you rotate it later, they turn around their own middle.

---

## Step 4: Copies

**Update `Editor/src/Core/SceneEditing.h`:**

```diff

 	/** The entities go below a new one in the middle of them. They stay where they are in the world. */
 	EditResult GroupEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options);
+
+	// ----- Copies -----
+
+	/** Why a text cannot contain these entities. Empty if it can. */
+	std::string CheckCopy(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
+
+	/**
+	 * Add the entities of a text from VizEngine::WriteBranches() at this place of the tree.
+	 * @param before As in CheckMove()
+	 * @param keepWorld If they had another parent in this scene, they stay where they are in the world
+	 */
+	EditResult PasteEntities(VizEngine::Scene& scene, const std::string& text, entt::entity parent, entt::entity before, bool keepWorld,
+		const EditingOptions& options);
+
+	/** Each copy has the parent of its original, and comes after the last of these entities there. */
+	EditResult DuplicateEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options);
 }
```

**Update `Editor/src/Core/SceneEditing.cpp`:**

```diff
 		scene.Place(group, parent, scene.GetParent(entities.front()) == parent ? entities.front() : entt::null);
 		return { MoveEntities(scene, entities, group, entt::null, true), { group } };
 	}
+
+	// =========================================================================
+	// Copies (Chapter 69b)
+	// =========================================================================
+
+	std::string CheckCopy(const Scene& scene, const std::vector<entt::entity>& entities)
+	{
+		for (entt::entity entity : entities)
+		{
+			for (entt::entity above = entity; above != entt::null; above = scene.GetParent(above))
+			{
+				if (scene.GetRegistry().all_of<VizEngine::Transient>(above))
+					return "\"" + GetName(scene, entity) + "\" is made by code, so it is in no file and in no text.";
+			}
+			if (VizEngine::IsPrefabMissing(scene, entity))
+				return "The prefab of \"" + GetName(scene, entity) + "\" is missing.";
+		}
+		return "";
+	}
+
+	EditResult PasteEntities(Scene& scene, const std::string& text, entt::entity parent, entt::entity before, bool keepWorld, const EditingOptions& options)
+	{
+		if (const std::string fault = CheckMove(scene, {}, parent, before); !fault.empty()) return { fault, {} };
+
+		EditResult result;
+		result.Entities = VizEngine::ReadBranches(text, "The clipboard", scene);
+		if (result.Entities.empty()) return { "The clipboard contains no entities that fit into this project. The console says why.", {} };
+
+		// They are at the old parent now, if this scene has it. From there, they move like entities that somebody drags
+		result.Fault = CheckMove(scene, result.Entities, parent, before);
+		if (!result.Fault.empty())
+		{
+			for (entt::entity entity : result.Entities)
+				scene.Remove(entity);
+			return { result.Fault, {} };
+		}
+		for (entt::entity entity : result.Entities)
+		{
+			GiveFreeName(scene, entity, parent, options);
+			scene.Place(entity, parent, before, keepWorld);
+		}
+		return result;
+	}
+
+	EditResult DuplicateEntities(Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options)
+	{
+		if (entities.empty()) return {};
+		if (const std::string fault = CheckCopy(scene, entities); !fault.empty()) return { fault, {} };
+
+		// Each copy stays with the parent of its original, after the last selected entity there
+		std::map<entt::entity, entt::entity> before;
+		for (entt::entity entity : entities)
+			before[scene.GetParent(entity)] = GetPlaceAfter(scene, entity);
+
+		// Not Scene::Duplicate(), which knows only one branch. References between two of them would stay with the originals
+		EditResult result;
+		result.Entities = VizEngine::ReadBranches(VizEngine::WriteBranches(scene, entities), "The copy", scene);
+		for (entt::entity copy : result.Entities)
+		{
+			const entt::entity parent = scene.GetParent(copy);
+			GiveFreeName(scene, copy, parent, options);
+			scene.Place(copy, parent, before[parent]);
+		}
+		return result;
+	}
 }
```

**Why does `DuplicateEntities()` not call `Scene::Duplicate()`?** That one copies a single branch. If you select a lamp and its switch and duplicate both, the new lamp would still have the old switch. As one text, they belong together.

**All or nothing,** again. Whether a pasted entity can go to its place is known only when it exists: a sky has no `Transform` and cannot be below a house. If one of them does not fit, all of them are removed again.

---

## Step 5: Renaming and Deleting

**Update `Editor/src/Core/SceneEditing.h`:**

```diff

 	/** Each copy has the parent of its original, and comes after the last of these entities there. */
 	EditResult DuplicateEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities, const EditingOptions& options);
+
+	// ----- Changing and deleting -----
+
+	std::string RenameEntity(VizEngine::Scene& scene, entt::entity entity, const std::string& name);
+
+	/** What would be gone. */
+	struct Loss
+	{
+		std::string Fault;           // Why it is impossible
+		int Entities = 0;            // With everything below
+		int References = 0;          // Fields of other entities that point to one of them
+		bool HasActiveCamera = false;
+	};
+	Loss CountLoss(VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
+
+	/** Returns the entity that is selected next: a sibling, or the parent. */
+	entt::entity DeleteEntities(VizEngine::Scene& scene, const std::vector<entt::entity>& entities);
 }
```

**Update `Editor/src/Core/SceneEditing.cpp`:**

```diff
 		}
 		return result;
 	}
+
+	// =========================================================================
+	// Changing and deleting (Chapter 69b)
+	// =========================================================================
+
+	std::string RenameEntity(Scene& scene, entt::entity entity, const std::string& name)
+	{
+		if (const std::string fault = CheckChange(scene, entity); !fault.empty()) return fault;
+		if (name.find_first_not_of(' ') == std::string::npos) return "An entity needs a name.";
+		scene.GetRegistry().emplace_or_replace<VizEngine::Name>(entity, name);
+		return "";
+	}
+
+	Loss CountLoss(Scene& scene, const std::vector<entt::entity>& entities)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		Loss loss;
+		std::set<entt::entity> gone;
+		std::set<std::string> ids;
+		const auto visit = [&](const auto& self, entt::entity entity) -> void
+		{
+			gone.insert(entity);
+			ids.insert(scene.GetID(entity).ToText());
+			for (entt::entity child : scene.GetChildren(entity))
+				self(self, child);
+		};
+		for (entt::entity entity : entities)
+		{
+			if (loss.Fault.empty())
+				loss.Fault = CheckChange(scene, entity);
+			visit(visit, entity);
+		}
+		loss.Entities = static_cast<int>(gone.size());
+		loss.HasActiveCamera = gone.contains(scene.GetActiveCamera());
+
+		for (entt::entity entity : registry.view<entt::entity>())
+		{
+			if (gone.contains(entity)) continue;
+			for (const VizEngine::ComponentType& type : VizEngine::ComponentRegistry::GetAll())
+			{
+				void* component = type.Find(registry, entity);
+				if (!component) continue;
+				for (const VizEngine::ComponentField& field : type.Fields)
+				{
+					const VizEngine::FieldValue value = field.Get(component);
+					auto* const* target = std::get_if<entt::entity*>(&value);
+					loss.References += target && gone.contains(**target);
+				}
+			}
+
+			// Components that nobody has registered are only texts. An ID in quotes is a reference there too
+			const auto* unknown = registry.try_get<VizEngine::UnknownComponents>(entity);
+			if (!unknown) continue;
+			for (const auto& [name, text] : unknown->Texts)
+			{
+				for (size_t quote = text.find('"'); quote != std::string::npos; quote = text.find('"', quote + 1))
+					loss.References += ids.contains(text.substr(quote + 1, 36));
+			}
+		}
+		return loss;
+	}
+
+	entt::entity DeleteEntities(Scene& scene, const std::vector<entt::entity>& entities)
+	{
+		if (entities.empty()) return entt::null;
+
+		// The nearest one that stays, first downwards, then upwards
+		const entt::entity parent = scene.GetParent(entities.back());
+		const std::vector<entt::entity> siblings = GetSiblings(scene, parent);
+		const auto stays = [&](entt::entity entity) { return std::find(entities.begin(), entities.end(), entity) == entities.end(); };
+		const auto last = std::find(siblings.begin(), siblings.end(), entities.back());
+		entt::entity next = parent;
+		if (const auto after = std::find_if(last, siblings.end(), stays); after != siblings.end())
+			next = *after;
+		else if (const auto above = std::find_if(std::make_reverse_iterator(last), siblings.rend(), stays); above != siblings.rend())
+			next = *above;
+
+		for (entt::entity entity : entities)
+			scene.Remove(entity);
+		return scene.GetRegistry().valid(next) ? next : entt::null;
+	}
 }
```

**What would be lost?** There is no undo yet. So before something is deleted, we count. The number of entities is easy. More interesting is who *points* to them. If you delete a switch, the lamp does not complain. It just does not work any more, and you find out much later.

For registered components, we ask each field that is a reference. In components that nobody has registered, we do not know which text is a reference. But we know what an ID looks like: 36 characters in quotes, and one of ours.

**What is selected next?** After deleting, the neighbor is selected, as in every file manager. So you can press Delete several times to clean up a list.

---

## Step 6: Tests

**Create `Tests/src/EditingTests.cpp`:**

```cpp
// Tests/src/EditingTests.cpp
// Chapter 69b: Editing Entities — entities as text, new and copied ones, and what deleting would break.
// Meshes need OpenGL, so the tests make no cube.

#include <doctest.h>

#include <Core/HierarchyLines.h>
#include <Core/SceneEditing.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>

#include <filesystem>
#include <set>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

struct EditingPointer { entt::entity Target = entt::null; };
struct EditingSurface { std::shared_ptr<Material> Surface; };

// House(Door Lamp) Tree, where the door points to the lamp and the tree points to the door
struct EditingFixture
{
	static constexpr entt::entity Nobody = entt::null;

	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();
	EditingOptions Options;
	entt::entity House, Door, Lamp, Tree;
	fs::path Folder = fs::temp_directory_path() / "VizPsycheEditingTests";

	EditingFixture()
	{
		static const bool s_Once = []
		{
			ComponentRegistry::Register<EditingPointer>("EditingPointer").Field("Target", &EditingPointer::Target);
			ComponentRegistry::Register<EditingSurface>("EditingSurface").Field("Surface", &EditingSurface::Surface);
			return true;
		}();
		(void)s_Once;
		fs::remove_all(Folder);
		House = Add("House", Nobody, 10.0f);
		Door = Add("Door", House, 1.0f);
		Lamp = Add("Lamp", House, 2.0f);
		Tree = Add("Tree", Nobody, 3.0f);
		Registry.emplace<EditingPointer>(Door, Lamp);
		Registry.emplace<EditingPointer>(Tree, Door);
	}
	~EditingFixture()
	{
		TestScene.Clear();
		Assets::Clear();
		fs::remove_all(Folder);
	}

	entt::entity Add(const char* name, entt::entity parent, float x)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity).Position.x = x;
		TestScene.SetParent(entity, parent, false);
		return entity;
	}

	// Such as "House(Door Lamp) Tree"
	static std::string Tell(const Scene& scene, const std::vector<entt::entity>& entities)
	{
		std::string text;
		for (entt::entity entity : entities)
		{
			const std::string below = Tell(scene, scene.GetChildren(entity));
			text += (text.empty() ? "" : " ") + GetName(scene, entity) + (below.empty() ? "" : "(" + below + ")");
		}
		return text;
	}
	std::string All() const { return Tell(TestScene, TestScene.GetRoots()); }

	entt::entity Target(entt::entity entity) const { return Registry.get<EditingPointer>(entity).Target; }
	float WorldX(entt::entity entity) const { return TestScene.ComputeWorldMatrix(entity)[3].x; }

	bool HasEachIDOnce() const
	{
		std::set<UUID> ids;
		for (auto [entity, identity] : Registry.view<Identity>().each()) ids.insert(identity.ID);
		return ids.size() == Registry.view<Identity>().size();
	}

	// The house becomes a lamp prefab, and a street prefab contains it: Street(House(Door Lamp))
	entt::entity MakeNestedPrefab()
	{
		REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
		const entt::entity street = Add("Street", Nobody, 0.0f);
		REQUIRE(TestScene.SetParent(House, street, false));
		Registry.emplace<EditingPointer>(street, Lamp);
		REQUIRE(SaveAsPrefab(TestScene, street, Paths::ToUtf8(Folder / "street.prefab")));
		return street;
	}
};

// =============================================================================
// Entities as text
// =============================================================================

TEST_CASE_FIXTURE(EditingFixture, "References inside a text follow, others stay")
{
	const std::vector<entt::entity> copies = ReadBranches(WriteBranches(TestScene, { House, Tree }), "test", TestScene);
	REQUIRE(copies.size() == 2);
	CHECK(All() == "House(Door Lamp) Tree House(Door Lamp) Tree");
	const std::vector<entt::entity> inside = TestScene.GetChildren(copies[0]);
	CHECK(Target(inside[0]) == inside[1]);
	CHECK(Target(copies[1]) == inside[0]);  // From one branch into the other
	CHECK(Target(Door) == Lamp);
	CHECK(HasEachIDOnce());

	const std::vector<entt::entity> alone = ReadBranches(WriteBranches(TestScene, { Door, Tree }), "test", TestScene);
	REQUIRE(alone.size() == 2);
	CHECK(TestScene.GetParent(alone[0]) == House);
	CHECK(Target(alone[0]) == Lamp);
}

TEST_CASE_FIXTURE(EditingFixture, "A text fits into another scene")
{
	const std::string text = WriteBranches(TestScene, { Door });
	Scene other;
	const std::vector<entt::entity> copies = ReadBranches(text, "test", other);
	REQUIRE(copies.size() == 1);
	CHECK(other.GetParent(copies[0]) == Nobody);
	CHECK(other.GetRegistry().get<EditingPointer>(copies[0]).Target == Nobody);
	CHECK(other.GetRegistry().get<Transform>(copies[0]).Position.x == 1.0f);

	// A scene file is such a text too
	CHECK(ReadBranches(WriteSceneText(TestScene), "test", other).size() == 2);
	CHECK(Tell(other, other.GetRoots()) == "Door House(Door Lamp) Tree");
}

TEST_CASE_FIXTURE(EditingFixture, "References in unknown components follow too")
{
	const std::string id = TestScene.GetID(Lamp).ToText();
	Registry.emplace<UnknownComponents>(Door).Texts["Switch"] = "{\"Lamps\":[\"" + id + "\"]}";
	const std::vector<entt::entity> copies = ReadBranches(WriteBranches(TestScene, { House }), "test", TestScene);
	REQUIRE(copies.size() == 1);
	const std::vector<entt::entity> inside = TestScene.GetChildren(copies[0]);
	const std::string& text = Registry.get<UnknownComponents>(inside[0]).Texts.at("Switch");
	CHECK(text == "{\"Lamps\":[\"" + TestScene.GetID(inside[1]).ToText() + "\"]}");
}

TEST_CASE_FIXTURE(EditingFixture, "Wrong texts change nothing")
{
	const std::string nowhere = Paths::ToUtf8(Folder / "nowhere.prefab");
	const std::string link = "{ \"Version\": 2, \"Entities\": [ {}, { \"Prefab\": \"" + Paths::Clean(nowhere) + "\" } ] }";
	for (const std::string& text : { std::string(), std::string("Hello"), std::string("[]"), std::string("{}"),
		std::string("{ \"Version\": 2, \"Entities\": 3 }"), std::string("{ \"Version\": 99, \"Entities\": [] }"), link })
		CHECK(ReadBranches(text, "test", TestScene).empty());
	CHECK(All() == "House(Door Lamp) Tree");

	// Entities without sense are still entities, as in a scene file
	CHECK(ReadBranches("{ \"Version\": 2, \"Entities\": [ 5, {}, { \"ID\": \"x\", \"Parent\": 7 } ] }", "test", TestScene).size() == 3);
	CHECK(HasEachIDOnce());
}

TEST_CASE_FIXTURE(EditingFixture, "The same material is shared, a changed one is not")
{
	auto red = std::make_shared<Material>();
	red->Name = "Red";
	Registry.emplace<EditingSurface>(Lamp, red);
	const std::string text = WriteBranches(TestScene, { Lamp });

	const auto first = ReadBranches(text, "test", TestScene);
	CHECK(Registry.get<EditingSurface>(first[0]).Surface == red);

	red->Roughness = 0.123f;
	const auto second = ReadBranches(text, "test", TestScene);
	const auto third = ReadBranches(text, "test", TestScene);
	CHECK(Registry.get<EditingSurface>(second[0]).Surface != red);
	CHECK(Registry.get<EditingSurface>(second[0]).Surface == Registry.get<EditingSurface>(third[0]).Surface);
}

TEST_CASE_FIXTURE(EditingFixture, "A copy of a prefab stays a copy")
{
	REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
	const std::vector<entt::entity> copies = ReadBranches(WriteBranches(TestScene, { House, Tree }), "test", TestScene);
	REQUIRE(copies.size() == 2);
	CHECK(Registry.all_of<PrefabCopy>(copies[0]));
	const std::vector<entt::entity> inside = TestScene.GetChildren(copies[0]);
	CHECK(inside.size() == 2);
	CHECK(Target(copies[1]) == inside[0]);  // To a part
	CHECK(HasEachIDOnce());

	// One part alone belongs to the scene
	const std::vector<entt::entity> part = ReadBranches(WriteBranches(TestScene, { Door }), "test", TestScene);
	REQUIRE(part.size() == 1);
	CHECK_FALSE(Registry.any_of<PrefabPart, PrefabCopy>(part[0]));
	CHECK(TestScene.GetParent(part[0]) == House);
	CHECK(Target(part[0]) == Lamp);
}

TEST_CASE_FIXTURE(EditingFixture, "A prefab from inside another one stands alone")
{
	const entt::entity street = MakeNestedPrefab();
	const entt::entity pointer = Add("Pointer", House, 0.0f);  // An entity of the scene below the copy
	Registry.emplace<EditingPointer>(pointer, Lamp);

	const std::vector<entt::entity> copies = ReadBranches(WriteBranches(TestScene, { House }), "test", TestScene);
	REQUIRE(copies.size() == 1);
	CHECK(Registry.all_of<PrefabCopy>(copies[0]));
	CHECK_FALSE(Registry.all_of<PrefabPart>(copies[0]));
	CHECK(Tell(TestScene, copies) == "House(Door Lamp Pointer)");
	const std::vector<entt::entity> inside = TestScene.GetChildren(copies[0]);
	CHECK(Target(inside[2]) == inside[1]);
	CHECK(HasEachIDOnce());

	// And the whole street
	const std::vector<entt::entity> streets = ReadBranches(WriteBranches(TestScene, { street }), "test", TestScene);
	REQUIRE(streets.size() == 1);
	CHECK(Target(streets[0]) == TestScene.GetChildren(TestScene.GetChildren(streets[0])[0])[1]);
	CHECK(HasEachIDOnce());

	// What is saved comes back
	const std::string text = WriteSceneText(TestScene);
	REQUIRE(ReadSceneText(text, "test", TestScene));
	CHECK(WriteSceneText(TestScene) == text);
}
```

**Continue `Tests/src/EditingTests.cpp`:**

```cpp
// =============================================================================
// Copies in the editor
// =============================================================================

TEST_CASE_FIXTURE(EditingFixture, "Names get the next free number")
{
	Add("Light 1", Nobody, 0.0f);
	Add("Light 2", Nobody, 0.0f);
	CHECK(GetFreeName(TestScene, "Duck", Nobody) == "Duck");
	CHECK(GetFreeName(TestScene, "Tree", Nobody) == "Tree 2");
	CHECK(GetFreeName(TestScene, "Tree", House) == "Tree");
	CHECK(GetFreeName(TestScene, "Light 1", Nobody) == "Light 3");
}

TEST_CASE_FIXTURE(EditingFixture, "Duplicates stay with their originals")
{
	const EditResult result = DuplicateEntities(TestScene, { Door, Lamp, Tree }, Options);
	CHECK(result.Fault == "");
	CHECK(All() == "House(Door Lamp Door 2 Lamp 2) Tree Tree 2");
	REQUIRE(result.Entities.size() == 3);
	CHECK(Target(result.Entities[0]) == result.Entities[1]);
	CHECK(Registry.get<Transform>(result.Entities[1]).Position.x == 2.0f);

	Options.NumberCopies = false;
	DuplicateEntities(TestScene, { Door }, Options);
	CHECK(All() == "House(Door Door Lamp Door 2 Lamp 2) Tree Tree 2");
}

TEST_CASE_FIXTURE(EditingFixture, "Duplicates of parts come after all parts")
{
	REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
	CHECK(DuplicateEntities(TestScene, { Door }, Options).Fault == "");
	CHECK(All() == "House(Door Lamp Door 2) Tree");
}

TEST_CASE_FIXTURE(EditingFixture, "Pasting below another parent")
{
	const std::string text = WriteBranches(TestScene, { Lamp });
	EditResult result = PasteEntities(TestScene, text, Tree, Nobody, true, Options);
	REQUIRE(result.Entities.size() == 1);
	CHECK(WorldX(result.Entities[0]) == doctest::Approx(12.0f));
	result = PasteEntities(TestScene, text, Tree, result.Entities[0], false, Options);
	CHECK(WorldX(result.Entities[0]) == doctest::Approx(5.0f));
	CHECK(All() == "House(Door Lamp) Tree(Lamp 2 Lamp)");

	// The parent is gone, so the numbers count at the new place
	TestScene.Remove(House);
	result = PasteEntities(TestScene, text, Nobody, Tree, true, Options);
	CHECK(WorldX(result.Entities[0]) == doctest::Approx(2.0f));
	CHECK(All() == "Lamp Tree(Lamp 2 Lamp)");
}

TEST_CASE_FIXTURE(EditingFixture, "A refused paste changes nothing")
{
	const entt::entity sky = TestScene.Create("Sky");
	const std::string text = WriteBranches(TestScene, { sky });
	CHECK(PasteEntities(TestScene, text, House, Nobody, true, Options).Fault.find("no Transform") != std::string::npos);
	CHECK(PasteEntities(TestScene, "Hello", House, Nobody, true, Options).Fault != "");
	CHECK(All() == "House(Door Lamp) Tree Sky");

	Registry.emplace<Transient>(House);
	CHECK(DuplicateEntities(TestScene, { Door }, Options).Fault.find("made by code") != std::string::npos);
	CHECK(PasteEntities(TestScene, text, House, Nobody, true, Options).Fault.find("made by code") != std::string::npos);
	CHECK(All() == "House(Door Lamp) Tree Sky");
}
```

**Continue `Tests/src/EditingTests.cpp`:**

```cpp
// =============================================================================
// New, renamed and deleted entities
// =============================================================================

TEST_CASE_FIXTURE(EditingFixture, "A new entity is in front of the camera, or at its parent")
{
	CameraPlace camera;
	camera.Position = glm::vec3(0.2f, 1.7f, 0.0f);
	camera.Pitch = camera.Yaw = 0.0f;
	const glm::vec3 place = GetNewPlace(camera, Options);
	CHECK(place == glm::vec3(0.0f, 1.5f, 5.0f));

	const entt::entity light = CreateEntity(TestScene, NewEntity::Light, Nobody, place, Options).Entities[0];
	CHECK(Registry.get<Transform>(light).Position == place);
	const entt::entity below = CreateEntity(TestScene, NewEntity::Empty, House, place, Options).Entities[0];
	CHECK(Registry.get<Transform>(below).Position == glm::vec3(0.0f));
	CHECK(TestScene.GetParent(below) == House);

	// A sun has no place
	CreateEntity(TestScene, NewEntity::Sun, House, place, Options);
	CHECK(All() == "House(Door Lamp Empty) Tree Light Sun");
	Options.CreateInView = false;
	CHECK(GetNewPlace(camera, Options) == glm::vec3(0.0f));
}

TEST_CASE_FIXTURE(EditingFixture, "The first camera is the active one")
{
	const entt::entity first = CreateEntity(TestScene, NewEntity::Camera, Nobody, {}, Options).Entities[0];
	const entt::entity second = CreateEntity(TestScene, NewEntity::Camera, Nobody, {}, Options).Entities[0];
	CHECK(TestScene.GetActiveCamera() == first);
	CHECK(GetName(TestScene, second) == "Camera 2");
}

TEST_CASE_FIXTURE(EditingFixture, "A group is in the middle, and nothing moves")
{
	EditResult result = GroupEntities(TestScene, { Door, Lamp }, Options);
	CHECK(result.Fault == "");
	CHECK(All() == "House(Group(Door Lamp)) Tree");
	CHECK(WorldX(result.Entities[0]) == doctest::Approx(11.5f));
	CHECK(WorldX(Door) == doctest::Approx(11.0f));

	result = GroupEntities(TestScene, { Lamp, Tree }, Options);  // Different parents
	CHECK(All() == "House(Group(Door)) Group(Lamp Tree)");
	CHECK(WorldX(Lamp) == doctest::Approx(12.0f));

	const entt::entity sky = TestScene.Create("Sky");
	CHECK(GroupEntities(TestScene, { House, sky }, Options).Fault != "");
	CHECK(All() == "House(Group(Door)) Group(Lamp Tree) Sky");
}

TEST_CASE_FIXTURE(EditingFixture, "Renaming needs a name")
{
	CHECK(RenameEntity(TestScene, Tree, "Oak") == "");
	CHECK(RenameEntity(TestScene, Tree, "  ") != "");
	CHECK(GetName(TestScene, Tree) == "Oak");
	REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
	CHECK(RenameEntity(TestScene, Door, "Gate") != "");
	CHECK(RenameEntity(TestScene, House, "Hut") == "");
}

TEST_CASE_FIXTURE(EditingFixture, "What would be lost")
{
	const Loss house = CountLoss(TestScene, { House });
	CHECK(house.Fault == "");
	CHECK(house.Entities == 3);
	CHECK(house.References == 1);  // The tree to the door, not the door to the lamp
	CHECK_FALSE(house.HasActiveCamera);

	TestScene.SetActiveCamera(Lamp);
	Registry.emplace<UnknownComponents>(Tree).Texts["Switch"] = "{\"Lamp\":\"" + TestScene.GetID(Lamp).ToText() + "\"}";
	const Loss lamp = CountLoss(TestScene, { Lamp });
	CHECK(lamp.References == 2);
	CHECK(lamp.HasActiveCamera);

	REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
	CHECK(CountLoss(TestScene, { Door }).Fault != "");
}

TEST_CASE_FIXTURE(EditingFixture, "After deleting, a neighbor is selected")
{
	const entt::entity a = Add("A", House, 0.0f), b = Add("B", House, 0.0f);
	CHECK(DeleteEntities(TestScene, { Lamp, a }) == b);
	CHECK(DeleteEntities(TestScene, { b }) == Door);
	CHECK(DeleteEntities(TestScene, { Door }) == House);
	CHECK(DeleteEntities(TestScene, { House, Tree }) == Nobody);
	CHECK(All() == "");
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/FieldFileTests.cpp
     src/ThemeTests.cpp
     src/SceneDocumentTests.cpp
+    src/EditingTests.cpp
     src/HierarchyTests.cpp
 )

```

`HasEachIDOnce()` is the check that matters most. Two entities with the same ID look right until you save the scene and load it again.

Build and run the tests now. All of the editing works, and there is not one menu yet.

---

## Step 7: Commands That Are Not Always Possible

"Delete" makes no sense if nothing is selected. A command can say that now, and its line in the menu is gray:

**Update `Editor/src/Commands.h`:**

```diff
 		std::string Keys;                // Such as "Ctrl+Q". Empty: only in the menu
 		std::function<void()> Run;
 		std::function<bool()> IsOn = {};  // For a switch, which gets a check mark
+		std::function<bool()> IsPossible = {};  // Empty: always (Chapter 69b)
 	};

 	/** The keys for a text such as "Ctrl+Shift+S", or 0 if it makes no sense (Chapter 67c). */
...
 	/** The menu bar, with the menus in the order of the list. */
 	void DrawMenuBar(const std::vector<Command>& commands);

+	/** All commands of one menu, inside of a menu or popup that is open (Chapter 69b). */
+	void DrawMenuItems(const std::vector<Command>& commands, const std::string& menu);
+
 	/** Run the commands whose keys were pressed, whichever panel has the focus. */
 	void RunShortcuts(const std::vector<Command>& commands);
 }
```

**Update `Editor/src/Commands.cpp`:**

```diff
 		return (result & ~ImGuiMod_Mask_) ? result : 0;  // Ctrl alone is no command
 	}

+	static void DrawMenuItem(const Command& command)
+	{
+		if (ImGui::MenuItem(command.Name.c_str(), command.Keys.c_str(), command.IsOn && command.IsOn(), !command.IsPossible || command.IsPossible()))
+			command.Run();
+	}
+
+	void DrawMenuItems(const std::vector<Command>& commands, const std::string& menu)
+	{
+		for (const Command& command : commands)
+		{
+			if (command.Menu == menu)
+				DrawMenuItem(command);
+		}
+	}
+
 	void DrawMenuBar(const std::vector<Command>& commands)
 	{
 		if (!ImGui::BeginMainMenuBar()) return;
...
 		for (const Command& command : commands)
 		{
 			if (!ImGui::BeginMenu(command.Menu.c_str())) continue;
-			if (ImGui::MenuItem(command.Name.c_str(), command.Keys.c_str(), command.IsOn && command.IsOn()))
-				command.Run();
+			DrawMenuItem(command);
 			ImGui::EndMenu();
 		}
 		ImGui::EndMainMenuBar();
...
 		for (const Command& command : commands)
 		{
 			const ImGuiKeyChord keys = ToKeys(command.Keys);
-			if (keys && ImGui::Shortcut(keys, ImGuiInputFlags_RouteGlobal))
+			// In a text field, Delete belongs to the text. ImGui knows that only for keys that write something (Chapter 69b)
+			if (!(keys & ImGuiMod_Mask_) && ImGui::GetIO().WantTextInput) continue;
+			if (keys && ImGui::Shortcut(keys, ImGuiInputFlags_RouteGlobal) && (!command.IsPossible || command.IsPossible()))
 				command.Run();
 		}
 	}
```

**A text field comes first.** While you type in the search, Ctrl+C has to copy the text and not the entity. ImGui takes care of that, because an active text field owns these keys. But Delete is different. The text field looks at the key without owning it, so our command would run as well: you correct a letter in the search, and the duck is gone. The same is true for F2. So keys without Ctrl, Shift or Alt wait until nobody types.

---

## Step 8: The Hierarchy Learns to Rename

**Update `Editor/src/Panels/HierarchyPanel.h`:**

```diff
 #include <VizEngine/Core/FieldFile.h>
 #include <VizEngine/Core/Scene.h>

+#include <functional>
 #include <set>
 #include <string>
 #include <vector>
...
 		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, const Theme& theme);
 		void DescribeOptions(VizEngine::FieldFile& file);

+		// Chapter 69b
+		/** False if the search, an option or a closed branch hides it. */
+		bool HasLine(VizEngine::Scene& scene, entt::entity entity) const;
+		/** Open the branches above the main entity, and scroll to it. A search that does not find it ends. */
+		void ShowMain(VizEngine::Scene& scene, const Selection& selection);
+		/** Its line becomes a text field. */
+		void StartRenaming(VizEngine::Scene& scene, entt::entity entity);
+		/** What is in the menu of a right click. isOnLine is false in the empty space. */
+		std::function<void(bool isOnLine)> DrawMenu;
+
 	private:
 		void DrawTop(VizEngine::Scene& scene, const Selection& selection);
 		void DrawLines(VizEngine::Scene& scene, Selection& selection, const Theme& theme);
 		void DrawLine(VizEngine::Scene& scene, Selection& selection, const Theme& theme, int index);
 		void DrawSwitch(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity);
+		void DrawNameField(VizEngine::Scene& scene, entt::entity entity);
 		void ApplyRequests(Selection& selection, const ImGuiMultiSelectIO& io) const;
 		void DropOnLine(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const HierarchyLine& line);
 		void DropBelowAll(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, float top);
...
 		bool m_ScrollToMain = false;
 		std::string m_DropFault;             // Why the dragged entities cannot go where the mouse is
 		std::string m_NextDropFault;
+
+		// Chapter 69b
+		entt::entity m_Renamed = entt::null;
+		bool m_IsRenamingNew = false;  // The field gets the keyboard
+		std::string m_NewName;
+		entt::entity m_Hovered = entt::null;
+		bool m_IsMenuOnLine = false;
 	};
 }
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 #include <VizEngine/Core/Prefab.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/Inspector.h>
+#include <VizEngine/GUI/UIManager.h>

 #include <imgui.h>
 #include <imgui_internal.h>  // FocusItem(), BeginDragDropTargetCustom()
...
 		m_Lines = ListLines(scene, Options, m_Open, m_Search);

 		const float bottom = ImGui::GetTextLineHeightWithSpacing();
+		m_Hovered = entt::null;
 		DrawLines(scene, selection, theme);
+
+		// Not inside the list, because a command can delete the entity whose line is drawn right now (Chapter 69b)
+		if (ImGui::IsItemHovered() && ImGui::IsMouseReleased(ImGuiMouseButton_Right))
+		{
+			m_IsMenuOnLine = m_Hovered != entt::null;
+			ImGui::OpenPopup("Menu");
+		}
+		if (ImGui::BeginPopup("Menu"))
+		{
+			DrawMenu(m_IsMenuOnLine);
+			ImGui::EndPopup();
+		}
 		ImGui::SetCursorPosY(ImGui::GetWindowHeight() - ImGui::GetStyle().WindowPadding.y - bottom + ImGui::GetStyle().ItemSpacing.y);

 		// The search can hide some of the selected ones, so the number is always there
...
 		// ImGui knows the rules for mouse and keyboard, we have the selection. Both sides only exchange requests
 		const ImGuiMultiSelectIO* io = ImGui::BeginMultiSelect(ImGuiMultiSelectFlags_ClearOnEscape | ImGuiMultiSelectFlags_ClearOnClickVoid,
 			static_cast<int>(selection.GetCount()), static_cast<int>(m_Lines.size()));
-		ApplyRequests(selection, *io);
+		// When the keyboard goes into the text field of a line, ImGui clears the selection. We keep it (Chapter 69b)
+		if (m_Renamed == entt::null || ImGui::GetCurrentContext()->NavJustMovedToId == 0)
+			ApplyRequests(selection, *io);

 		const float padding = std::max(0.0f, 0.5f * (Options.RowHeight - 1.0f) * ImGui::GetFontSize());
 		ImGui::PushStyleVarY(ImGuiStyleVar_FramePadding, padding);
...
 			include(FindLine(m_Lines, ToUserData(selection.GetMain())));
 		if (m_Focus != entt::null)
 			include(FindLine(m_Lines, ToUserData(m_Focus)));
+		if (m_Renamed != entt::null)
+			include(FindLine(m_Lines, ToUserData(m_Renamed)));

 		m_DropFault = std::exchange(m_NextDropFault, "");
 		while (clipper.Step())
...
 		ImGui::SetNextItemSelectionUserData(ToUserData(line.Entity));
 		ImGui::TreeNodeEx("##Line", flags);

+		if (ImGui::IsItemHovered())
+			m_Hovered = line.Entity;
+
 		// A search opens its branches itself
 		if (ImGui::IsItemToggledOpen() && m_Search[0] == '\0')
 		{
...
 			ImGui::Dummy(ImVec2(width, 0.0f));
 		}
 		ImGui::SameLine(0.0f, Options.ShowIcons ? 0.3f * ImGui::GetFontSize() : 0.0f);
-		ImGui::PushStyleColor(ImGuiCol_Text, ToColor(color));
-		ImGui::TextUnformatted(GetName(scene, line.Entity).c_str());
-		ImGui::PopStyleColor();
+		if (m_Renamed == line.Entity)
+			DrawNameField(scene, line.Entity);
+		else
+		{
+			ImGui::PushStyleColor(ImGuiCol_Text, ToColor(color));
+			ImGui::TextUnformatted(GetName(scene, line.Entity).c_str());
+			ImGui::PopStyleColor();
+		}
 		if (Options.ShowCount && line.HasChildren)
 		{
 			ImGui::SameLine();
...
 		ImGui::TableNextColumn();
 		DrawSwitch(scene, selection, theme, line.Entity);
 		ImGui::PopID();
+	}
+
+	// Chapter 69b
+	bool HierarchyPanel::HasLine(Scene& scene, entt::entity entity) const
+	{
+		return FindLine(ListLines(scene, Options, m_Open, m_Search), ToUserData(entity)) >= 0;
+	}
+
+	void HierarchyPanel::ShowMain(Scene& scene, const Selection& selection)
+	{
+		if (!HasLine(scene, selection.GetMain()))
+			m_Search[0] = '\0';
+		if (!Options.Follow) return;
+		OpenTo(scene, selection.GetMain(), m_Open);
+		m_ScrollToMain = true;
+		m_Focus = selection.GetMain();  // The arrow keys go on from here
+	}
+
+	void HierarchyPanel::StartRenaming(Scene& scene, entt::entity entity)
+	{
+		m_Renamed = entity;
+		m_IsRenamingNew = true;
+		m_NewName = GetName(scene, entity);
+		OpenTo(scene, entity, m_Open);
+	}
+
+	void HierarchyPanel::DrawNameField(Scene& scene, entt::entity entity)
+	{
+		const bool isNew = std::exchange(m_IsRenamingNew, false);
+		if (isNew)
+			ImGui::SetKeyboardFocusHere();
+		ImGui::SetNextItemWidth(-FLT_MIN);
+		VizEngine::Engine::Get().GetUIManager().InputText("##Name", m_NewName);
+
+		// Enter, or a click somewhere else. Escape has given back the old text already
+		if (ImGui::IsItemDeactivated())
+		{
+			RenameEntity(scene, entity, m_NewName);  // Without a name, the old one stays
+			m_Renamed = entt::null;
+			if (!ImGui::IsAnyMouseDown())
+				m_Focus = entity;  // The arrow keys go on from here
+		}
 	}

 	void HierarchyPanel::DrawSwitch(Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity)
```

**A text field in a line.** `m_Renamed` is the entity whose name is a text field in this moment. Enter or a click somewhere else ends it. Escape does too, but then ImGui has put the old text back, and we do not have to know the difference.

**ImGui would clear the selection.** The keyboard moves from the line into the text field, and for `BeginMultiSelect()`, this means that the user has left the list. The request to clear everything comes in exactly one frame, the one in which the keyboard moves. In this frame, we do not listen.

**The menu opens after the list.** `DrawMenu` can delete the entity whose line is drawn right now, and the rest of the line would work with a handle that is gone. So the lines only note where the mouse is.

---

## Step 9: The Menus Edit and Create

`SceneFiles` has the commands for files (**Chapter 67e**). For entities, we make a class of the same kind:

**Create `Editor/src/EntityCommands.h`:**

```cpp
// Editor/src/EntityCommands.h
// Chapter 69b: Editing Entities — the menus Edit and Create, and the question before deleting.

#pragma once

#include "Commands.h"
#include "Core/SceneEditing.h"
#include "Core/Selection.h"
#include "Core/Theme.h"
#include "Panels/HierarchyPanel.h"
#include "Panels/ViewportPanel.h"

#include <VizEngine/Core/FieldFile.h>

#include <functional>
#include <string>
#include <vector>

namespace Editor
{
	class EntityCommands
	{
	public:
		EditingOptions Options;

		/** @param showFault Tells the user why something is impossible */
		EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, std::function<void(const std::string&)> showFault);

		void AddCommands(std::vector<Command>& commands);
		void DescribeOptions(VizEngine::FieldFile& file);

		/** The prefabs in the menu Create, and the question before deleting. */
		void Draw(const Theme& theme);

		/** For a right click in the hierarchy. On a line, Create puts the new entity below it. */
		void DrawMenu(const std::vector<Command>& commands, bool isOnLine);

	private:
		void Create(NewEntity kind);
		void DrawPrefabs();
		void Copy();
		void Paste(bool isBelow);
		void Delete(bool isCut);
		void DeleteNow();

		/** Select what a command has made, or tell why it has made nothing. */
		void Show(const EditResult& result);
		void Select(const std::vector<entt::entity>& entities);

		Selection& m_Selection;
		HierarchyPanel& m_Hierarchy;
		const ViewportPanel& m_Viewport;
		std::function<void(const std::string&)> m_ShowFault;

		bool m_IsBelow = false;        // Create below the main entity
		bool m_IsQuestionNew = false;
		bool m_IsCut = false;
		std::vector<std::string> m_Prefabs;  // Read when the menu opens
	};
}
```

**Create `Editor/src/EntityCommands.cpp`:**

```cpp
// Editor/src/EntityCommands.cpp

#include "EntityCommands.h"

#include "Core/HierarchyLines.h"
#include "Core/SceneDocument.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/SceneFile.h>
#include <VizEngine/Core/SceneRuntime.h>
#include <VizEngine/Engine.h>

#include <utility>

namespace Editor
{
	static VizEngine::Scene& GetScene() { return VizEngine::Engine::Get().GetSceneRuntime().GetScene(); }

	EntityCommands::EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, std::function<void(const std::string&)> showFault)
		: m_Selection(selection), m_Hierarchy(hierarchy), m_Viewport(viewport), m_ShowFault(std::move(showFault))
	{
	}

	void EntityCommands::AddCommands(std::vector<Command>& commands)
	{
		const auto isSelected = [this] { return m_Selection.GetMain() != entt::null; };
		const auto canChange = [this] { return m_Selection.GetMain() != entt::null && CheckChange(GetScene(), m_Selection.GetMain()).empty(); };
		const auto isOtherCamera = [this]
		{
			const entt::entity main = m_Selection.GetMain();
			return main != entt::null && main != GetScene().GetActiveCamera() && GetScene().GetRegistry().all_of<VizEngine::Transform, VizEngine::CameraLens>(main);
		};

		commands.push_back({ "Edit", "Cut", "Ctrl+X", [this] { Delete(true); }, {}, isSelected });
		commands.push_back({ "Edit", "Copy", "Ctrl+C", [this] { Copy(); }, {}, isSelected });
		commands.push_back({ "Edit", "Paste", "Ctrl+V", [this] { Paste(false); } });
		commands.push_back({ "Edit", "Paste Below", "Ctrl+Shift+V", [this] { Paste(true); }, {}, isSelected });
		commands.push_back({ "Edit", "Duplicate", "Ctrl+D", [this] { Show(DuplicateEntities(GetScene(), m_Selection.GetOutermost(GetScene()), Options)); }, {}, isSelected });
		commands.push_back({ "Edit", "Group", "Ctrl+G", [this] { Show(GroupEntities(GetScene(), m_Selection.GetOutermost(GetScene()), Options)); }, {}, isSelected });
		commands.push_back({ "Edit", "Rename", "F2", [this] { m_Hierarchy.StartRenaming(GetScene(), m_Selection.GetMain()); }, {}, canChange });
		commands.push_back({ "Edit", "Delete", "Delete", [this] { Delete(false); }, {}, isSelected });
		commands.push_back({ "Edit", "Use as the Camera of the Scene", "", [this] { GetScene().SetActiveCamera(m_Selection.GetMain()); }, {}, isOtherCamera });

		static constexpr std::pair<const char*, NewEntity> kinds[] = {
			{ "Empty", NewEntity::Empty }, { "Cube", NewEntity::Cube }, { "Sphere", NewEntity::Sphere }, { "Plane", NewEntity::Plane },
			{ "Light", NewEntity::Light }, { "Sun", NewEntity::Sun }, { "Camera", NewEntity::Camera }, { "Sky", NewEntity::Sky } };
		for (const auto& [name, kind] : kinds)
			commands.push_back({ "Create", name, "", [this, kind = kind] { Create(kind); } });
	}

	void EntityCommands::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Editing", Options)
			.Field("Ask Before Deleting", &EditingOptions::AskBeforeDelete)
			.Field("Number Copies", &EditingOptions::NumberCopies).Help("Duck, Duck 2, Duck 3. Otherwise, a copy has the same name")
			.Field("Create in View", &EditingOptions::CreateInView).Help("New entities are in front of the camera. Otherwise, they are at the origin")
			.Field("Distance", &EditingOptions::Distance, { 0.5f, 100.0f }).Help("Meters from the camera to a new entity")
			.Field("Step", &EditingOptions::Step, { 0.0f, 10.0f }).Help("The place of a new entity is a multiple of this. 0: not rounded");
	}
```

Each command is one line, because all the work is in functions that we have tested. The list of commands is also what the preferences show on the page **Keys**, so you can change these keys as well.

**Continue `Editor/src/EntityCommands.cpp`:**

```cpp
	// ----- What the commands do -----

	void EntityCommands::Create(NewEntity kind)
	{
		Show(CreateEntity(GetScene(), kind, m_IsBelow ? m_Selection.GetMain() : entt::null, GetNewPlace(m_Viewport.GetCameraPlace(), Options), Options));
	}

	void EntityCommands::Copy()
	{
		VizEngine::Scene& scene = GetScene();
		const std::vector<entt::entity> entities = m_Selection.GetOutermost(scene);
		if (const std::string fault = CheckCopy(scene, entities); !fault.empty())
			m_ShowFault(fault);
		else
			ImGui::SetClipboardText(VizEngine::WriteBranches(scene, entities).c_str());
	}

	void EntityCommands::Paste(bool isBelow)
	{
		VizEngine::Scene& scene = GetScene();
		const entt::entity main = m_Selection.GetMain();
		entt::entity parent = main, before = entt::null;
		if (!isBelow && main != entt::null)
		{
			parent = scene.GetParent(main);
			before = GetPlaceAfter(scene, main);
		}
		const char* text = ImGui::GetClipboardText();  // nullptr if it contains no text
		Show(PasteEntities(scene, text ? text : "", parent, before, m_Hierarchy.Options.KeepPlace, Options));
	}

	void EntityCommands::Delete(bool isCut)
	{
		VizEngine::Scene& scene = GetScene();
		const std::vector<entt::entity> entities = m_Selection.GetOutermost(scene);
		const Loss loss = CountLoss(scene, entities);
		const std::string fault = !loss.Fault.empty() ? loss.Fault : isCut ? CheckCopy(scene, entities) : "";
		if (!fault.empty())
		{
			m_ShowFault(fault);
			return;
		}

		// The clipboard keeps the entities, but not what points to them
		m_IsCut = isCut;
		if (Options.AskBeforeDelete && (!isCut || loss.References > 0 || loss.HasActiveCamera))
			m_IsQuestionNew = true;
		else
			DeleteNow();
	}

	void EntityCommands::DeleteNow()
	{
		if (m_IsCut)
			Copy();
		const entt::entity next = DeleteEntities(GetScene(), m_Selection.GetOutermost(GetScene()));

		// Nothing that the user cannot see, because the next Delete would hit it
		const bool isVisible = next != entt::null && m_Hierarchy.HasLine(GetScene(), next);
		Select(isVisible ? std::vector{ next } : std::vector<entt::entity>());
		if (isVisible)
			m_Hierarchy.ShowMain(GetScene(), m_Selection);
	}

	void EntityCommands::Show(const EditResult& result)
	{
		if (!result.Fault.empty())
			m_ShowFault(result.Fault);
		if (result.Entities.empty()) return;
		Select(result.Entities);
		m_Hierarchy.ShowMain(GetScene(), m_Selection);
	}

	void EntityCommands::Select(const std::vector<entt::entity>& entities)
	{
		m_Selection.Clear();
		for (entt::entity entity : entities)
			m_Selection.Add(GetScene().GetID(entity));
		m_Selection.Update(GetScene());  // The panels ask for it still in this frame
	}
```

**Cut** is copy and delete. It does not ask, because the clipboard still has everything. But references to the cut entities are lost, and pasting does not bring them back, because the pasted ones have new IDs. So if there are some, or if the camera of the scene is among them, it asks too. To move something inside of a scene, drag it. Then it stays the same entity.

**Not what nobody can see.** You search for "duck", delete one, and the next neighbor is a house that the search hides. It must not be selected: with the next Delete, you would delete a house.

**Continue `Editor/src/EntityCommands.cpp`:**

```cpp
	// ----- Menus -----

	void EntityCommands::DrawPrefabs()
	{
		if (!ImGui::BeginMenu("Prefab")) return;
		if (ImGui::IsWindowAppearing())
			m_Prefabs = ListPrefabs();
		if (m_Prefabs.empty())
			ImGui::TextDisabled("The project has none");
		for (const std::string& path : m_Prefabs)
		{
			if (ImGui::MenuItem(path.c_str()))
				Show(CreateFromPrefab(GetScene(), path, m_IsBelow ? m_Selection.GetMain() : entt::null, GetNewPlace(m_Viewport.GetCameraPlace(), Options), Options));
		}
		ImGui::EndMenu();
	}

	void EntityCommands::DrawMenu(const std::vector<Command>& commands, bool isOnLine)
	{
		m_IsBelow = isOnLine;
		if (ImGui::BeginMenu(isOnLine ? "Create Below" : "Create"))
		{
			DrawMenuItems(commands, "Create");
			DrawPrefabs();
			ImGui::EndMenu();
		}
		m_IsBelow = false;
		ImGui::Separator();
		DrawMenuItems(commands, "Edit");
	}

	void EntityCommands::Draw(const Theme& theme)
	{
		if (ImGui::BeginMainMenuBar())
		{
			if (ImGui::BeginMenu("Create"))
			{
				DrawPrefabs();
				ImGui::EndMenu();
			}
			ImGui::EndMainMenuBar();
		}

		if (std::exchange(m_IsQuestionNew, false))
			ImGui::OpenPopup("Delete?");
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		if (!ImGui::BeginPopupModal("Delete?", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;

		// Asked again in each frame, because the scene can come anew behind the popup
		VizEngine::Scene& scene = GetScene();
		const std::vector<entt::entity> entities = m_Selection.GetOutermost(scene);
		const Loss loss = CountLoss(scene, entities);
		const int below = loss.Entities - static_cast<int>(entities.size());
		if (entities.size() == 1)
			ImGui::Text("Delete \"%s\"?", GetName(scene, entities.front()).c_str());
		else
			ImGui::Text("Delete %zu entities?", entities.size());
		if (below > 0)
			ImGui::Text("With %d more below.", below);

		const ImVec4 warning(theme.Warning.x, theme.Warning.y, theme.Warning.z, 1.0f);
		if (loss.References > 0)
			ImGui::TextColored(warning, "Other entities refer to them. %d of these references will be empty.", loss.References);
		if (loss.HasActiveCamera)
			ImGui::TextColored(warning, "The camera of the scene is among them. Without one, the game shows nothing.");
		if (!m_IsCut)
			ImGui::TextDisabled("This cannot be undone.");
		ImGui::Spacing();

		bool isQuiet = !Options.AskBeforeDelete;
		if (ImGui::Checkbox("Do not ask again", &isQuiet))
			Options.AskBeforeDelete = !isQuiet;
		const bool isDone = ImGui::Button(m_IsCut ? "Cut" : "Delete")
			|| (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());  // Else Enter belongs to that one
		ImGui::SetItemDefaultFocus();
		ImGui::SameLine();
		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
		if (isDone && !entities.empty() && loss.Fault.empty())
			DeleteNow();
		if (isDone || isCancelled || entities.empty())
			ImGui::CloseCurrentPopup();
		ImGui::EndPopup();
	}
}
```

**The question asks again in each frame.** While the popup is open, a new build of the game can load the scene again (**Chapter 66e**). A list of handles from the beginning would be wrong afterwards.

**Which button gets Enter?** At first, the checkbox had the focus, because it is the first thing in the popup. Enter then did two things: it deleted the entity, and it switched off the question for all times. Now Delete has the focus. After a click with the mouse, nothing shows a focus, and then Enter means Delete.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/EditorApp.h
     src/Appearance.cpp
     src/Appearance.h
+    src/EntityCommands.cpp
+    src/EntityCommands.h
     src/Layouts.cpp
     src/Layouts.h
     src/SceneFiles.cpp
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/LogHistory.h"
 #include "Core/RenderingOptions.h"
 #include "Core/Selection.h"
+#include "EntityCommands.h"
 #include "Layouts.h"
 #include "Panels/ConsolePanel.h"
 #include "Panels/HierarchyPanel.h"
...
 		// Chapter 69. All panels share the selection
 		Selection m_Selection;
 		HierarchyPanel m_Hierarchy;
+		EntityCommands m_Entities{ m_Selection, m_Hierarchy, m_Viewport, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_SceneFiles.AddCommands(m_Commands);
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
+		m_Entities.AddCommands(m_Commands);
+		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
 		addSwitch("View", "Lights and Cameras", "Ctrl+L", m_Viewport.Options.ShowShapes);
 		addSwitch("View", "Overlay", "", m_Viewport.Options.ShowOverlay);
 		m_Commands.push_back({ "View", "Go to the Camera of the Scene", "", [this]
...
 		m_Appearance.DescribeOptions(m_File);
 		m_Preferences.AddPart("Appearance", "Appearance Theme Colors", [this] { m_Appearance.DrawTheme(); });
 		m_Hierarchy.DescribeOptions(m_File);
+		m_Entities.DescribeOptions(m_File);
 		m_Viewport.DescribeOptions(m_File);
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
...
 	{
 		m_Appearance.Update();
 		DrawMenuBar(m_Commands);
+		m_Entities.Draw(m_Appearance.GetTheme());
 		m_ResetLayout |= m_Layouts.DrawMenu(m_Open);
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c).
 		// ImGui would also run it behind a popup that waits for an answer (Chapter 67e)
```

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

### Check it

Nothing here is saved unless you press Ctrl+S.

1. **Create.** Choose **Create > Cube**. A white cube is in front of you, and it is selected in the tree. There was a cube already, so it is called **Cube 2**:

   ![A white cube with an outline in the middle of the picture. In the tree, the last line is Cube 2, and it is selected](../images/69b-created.png)

   You cannot give it another color yet.
2. **Duplicate and rename.** Select **Duck** and press Ctrl+D twice. The copies are at the same place, so you see them only in the tree. Press F2, type a name, and press Enter:

   ![The tree with Duck, Duck 2 and below them a text field with the name Bath Duck](../images/69b-rename.png)

3. **Group.** Select **Duck** and **Sphere** with Ctrl, and press Ctrl+G. Both are below **Group** now, and nothing in the picture has moved. Switch off the group with its eye, and both are gone.
4. **From scene to scene.** Open the street with Ctrl+O. The editor asks about your changes, and you do not save them. Select **Left Lamp 1** and press Ctrl+C. Open the sandbox scene again, and press Ctrl+V:

   ![The Sandbox by day, with a street lamp between the objects. In the tree, Left Lamp 1 is selected](../images/69b-paste.png)

5. **It is a text.** Press Ctrl+V in a text editor. You see the lamp, with a link to its prefab and the values of its own.
6. **A wrong text.** Copy some words from a text editor, and press Ctrl+V in the hierarchy. A message says that there are no entities in the clipboard.
7. **Delete.** Select **Camera** and **Brick House**, and press Delete:

   ![The question before deleting: Delete 2 entities, with 32 more below. The camera of the scene is among them. Without one, the game shows nothing. This cannot be undone](../images/69b-delete.png)

   Press Escape. Both are still there.
8. **While typing.** Select **Duck**, click into the search, type something, and press Delete. No question comes.
9. **Parts of a prefab.** Open **Lamp Pivot**, and select **Lamp**. **Rename** is gray, and Delete says why it is impossible. But you can duplicate it. **Lamp 2** has the color of your own entities, because it is one.

---

## Limits of the Method

- **There is no undo.** What is deleted is gone, unless you open the scene again without saving. The question is only a small comfort.
- **New shapes are white cubes, spheres and planes** with a size that we have chosen.
- **Parts of a prefab cannot be renamed or deleted,** because the scene would not save it.
- **The numbers of a copy can be relative to something that is not there.** Copy a window out of a house, and paste it into another scene. It is as far from the origin as it was from its house.
- **Cutting breaks references from outside.** Pasting makes new entities.
- **On Linux with Wayland, the clipboard is empty when the editor has closed,** unless a clipboard manager keeps the text.
- **Not tried:** X11, Visual Studio and a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The copy of a door opens with the old key | Only the IDs of the entries are new, not the references | Replace every ID in the text |
| After loading, a reference points to nothing, although it was right before | A part of a copied prefab has an ID that starts at the old, outer copy | `GetPartID()` with the outermost copy inside of the text |
| Ctrl+V, and the scene cannot be saved any more | The text has a link to a prefab that is not there | Check all links before the first entity is created |
| Delete in the search deletes an entity | `Shortcut()` stops only keys that write a letter | Ask `WantTextInput` |
| F2 clears the selection | The keyboard leaves the list | Leave out the requests of this frame |
| A crash after deleting with the menu of a right click | The command has run in the middle of the lines | Open the menu after `EndTable()` |
| "Cube 3", although there is only one cube | The new entity has found its own name | Take its name away before the search |

---

## Milestone

**Chapter 69b Complete — Editing Entities**

At this point, your engine has:

**Entities as text**, that you can copy between scenes and send to other people.

**A menu for new entities**, from an empty one to every prefab of the project.

**Copies that belong together**, because references inside of them follow.

**A question before deleting**, that knows what would break.

---

## Exercises

1. **A command for the pyramid.** The engine has `builtin/pyramid` since **Chapter 55**, but the menu does not. Add it. *Check:* **Create > Pyramid** makes "Pyramid 2" in the Sandbox, and it is still there after saving and loading.
2. **Copy the ID.** Somebody who writes a scene file by hand needs the ID of an entity. Add a command **Edit > Copy ID**. *Check:* select an entity, run the command, and search for the text in the scene file. You find its entry.
3. **Whoever refers to it.** The question before deleting says how many references would break, but not where they are. Let `CountLoss()` collect the names of the entities, and show the first five. *Check:* extend the test "What would be lost". For the house, the list has only "Tree".

---

## What's Next

You can build a scene from copies of prefabs now. But each copy looks like the others. Move one window in one house, and the editor refuses, because the scene has no place for that.

**Chapter 69c: Changes in Copies** gives the parts of a copy their own values.

> **Next:** [Chapter 69c: Changes in Copies](69c_ChangesInCopies.md)

> **Previous:** [Chapter 69: Scene Hierarchy](69_SceneHierarchy.md)

> **Index:** [Table of Contents](INDEX.md)
