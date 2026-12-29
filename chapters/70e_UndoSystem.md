\newpage

# Chapter 70e: Undo System

The editor can change everything in a scene, and until now nothing brings the old state back. In this chapter, Ctrl+Z does, for every action of the editor: a value, a deleted house, a material, and even a prefab file. A new panel lists all steps, and a click goes to any of them.

---

## Introduction

Select a house in the street, and press Delete. You are asked if you are sure, and then it is gone. The only way back is to open the scene again, and you lose everything else that you have not saved.

An undo system is usually built with **commands**. Each action is an object with two functions, `Execute()` and `Undo()`. The history is a list of these objects. That works well if you begin with it. We have about 30 places that change a scene: number fields, colors, the tree, lists, the clipboard, components, prefabs. Each of them would need a class that knows how to go back. If one of them forgets something, Ctrl+Z gives you a scene that has never existed.

But we already have something that other programs do not have. `WriteSceneText()` (**Chapter 67e**) gives us the whole scene as a text, in about a millisecond. `RestoreScene()` makes a scene out of it, with the same IDs.

**This chapter's solution** looks at the scene after each action, and compares it with the scene before. The part of the text that is different is the step.

The idea to keep from this chapter:

> **An action does not have to know how to go back. It is enough to know how the scene was before.**

---

## What We're Building

![The editor with the street at night. A new panel History at the bottom lists the steps: Opened street, Range of Glow, Moved Duck, Renamed Flying Duck, Roughness of cobblestones, and in gray Deleted 2 entities. It says 4 of 5 steps](../images/70e-panel.png)

| Class / File | Description |
|---|---|
| **History** | All steps, and the way to each of them. |
| **SceneChanges** | Says what is different between two texts of a scene, so that a step gets a name. |
| **HistoryPanel** | The list of the steps. |
| **SceneFiles** update | Looks at the scene after each action. The commands **Undo** and **Redo**. |
| **Commands** update | A menu text that changes, and keys that repeat. |
| **EntityCommands** update | Tells the history which prefab file it is going to write. |
| **Assets** update | The values of all materials as text. |
| **Prefab** update | Brings back an older version of a file. |

---

## Background

### Only what is different

A copy of the whole text for each step would work. The street has 19 KB, and 200 steps would need less than 4 MB. But we can do better with a few lines. We compare two texts from the front until a letter is different, and from the back in the same way. What is left in the middle is the change:

```text
before:  ..."Position": [ 0.0, 0.5, 2.0 ]...
after:   ..."Position": [ 0.0, 1.5, 2.0 ]...
                               ^
begin = 187, before = "0", after = "1"
```

To undo the step, we put `0` at this place. To redo it, `1`. If an action changes something at the start and at the end of the scene, everything between them is stored too. That is not the smallest result, but it is always correct.

This only works if the text is letter by letter the one that the step was made from. We will come back to that.

### When does an action end?

If you drag a number, the scene changes in each frame. This is one step, and not a hundred. Nobody has to tell us when it ends, because ImGui knows it: while you hold a widget, `IsAnyItemActive()` is true. So we look when two things are true:

- The mouse or a key has done something in this frame.
- No widget is active any more.

In the frame in which you let go of the mouse button, both are true. The same rule fits a text field and a menu. If you press Escape while you drag, the old value comes back (**Chapter 70**), the texts are equal, and there is no step.

```mermaid
graph TD
    A[Mouse button or key] --> B{Is a widget active?}
    B -->|yes| A
    B -->|no| C[Scene as text]
    C --> D{Same as before?}
    D -->|yes| A
    D -->|no| E[New step]
```

### What the text does not contain

A scene file contains links to other files. Two kinds of them can change in the editor:

| | Where it is | Who changes it |
|---|---|---|
| Values of a material | In memory, until you save (**Chapter 70c**) | The inspector |
| Entities of a prefab | In its file, at once (**Chapter 60b**) | **Apply**, **Add to**, **Save as Prefab** |

So a step has three parts: the scene, the materials and the prefab files. The last one needs care, because the file belongs to other programs too. If git has written it after our step, the old contents would destroy that work. We write only if the file still has the contents that our step has left there.

And there is one thing that we never undo: saving a scene. Ctrl+Z changes the scene that you see, and the file waits for the next Ctrl+S.

---

## Step 1: Materials and Prefab Files

The history needs the values of all materials, whether they are saved or not:

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 #include "VizEngine/Core/Model.h"
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/Renderer/Sky.h"
+#include <map>
 #include <memory>
 #include <set>
 #include <string>
...
 		/** All changed materials as one text, for a second copy of what is not saved. Empty if there are none. */
 		static std::string WriteChangedMaterials();
 		static void ReadChangedMaterials(const std::string& text);
+
+		/** The values of all files with materials, changed or not, by path (Chapter 70e). ReadChangedMaterials() can read each text. */
+		static std::map<std::string, std::string> GetMaterialTexts();

 		/**
 		 * Never nullptr: a pink texture shows where a file is missing.
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 		json root = json::object();
 		for (const std::string& path : GetChangedMaterials()) root[path] = WriteMaterials(path);
 		return root.empty() ? "" : root.dump();
+	}
+
+	std::map<std::string, std::string> Assets::GetMaterialTexts()
+	{
+		std::map<std::string, std::string> texts;
+		for (const auto& [path, saved] : s_SavedMaterials) texts[path] = json({ { path, WriteMaterials(path) } }).dump();
+		return texts;
 	}

 	void Assets::ReadChangedMaterials(const std::string& text)
```

**Why not `WriteChangedMaterials()`?** It knows only what is not saved. After Ctrl+S it is empty, although no value has changed. The history would think that all materials are back at their old values.

The text for each file has the format of **Chapter 70c**. So `ReadChangedMaterials()` can read it, and we need no second function.

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	/** A file further out that has its own value for this, so that ApplyValue() changes nothing at this entity. Empty if there is none. */
 	VizEngine_API std::string FindOtherValue(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value);

+	// ----- Older versions of a file (Chapter 70e) -----
+
+	/** The whole file as it is now. Empty if there is none. */
+	VizEngine_API std::string ReadPrefabFile(const std::string& path);
+
+	/**
+	 * The file gets this text again. Only materials that were saved since then keep their values, because they are saved
+	 * on their own (Chapter 70c), and values that are not saved stay unsaved. Copies follow with the next UpdatePrefabs(), and new ones take the text at once.
+	 * @param expected What the file should contain. If its entities are others, somebody else has changed it, and nothing happens
+	 * @param text From ReadPrefabFile(). Empty: delete the file
+	 */
+	VizEngine_API bool RestorePrefabFile(const std::string& path, const std::string& expected, const std::string& text);
+
 	/** For people. Only for a field, not for a whole component. */
 	struct ValueTexts
 	{
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 #include "VizEngine/Log.h"

 #include <algorithm>
+#include <fstream>
+#include <iterator>
 #include <map>
 #include <set>

...
 		return "";
 	}

+	// =========================================================================
+	// Older versions of a file (Chapter 70e)
+	// =========================================================================
+
+	std::string ReadPrefabFile(const std::string& path)
+	{
+		std::ifstream stream(Paths::Resolve(path), std::ios::binary);
+		return std::string(std::istreambuf_iterator<char>(stream), {});
+	}
+
+	bool RestorePrefabFile(const std::string& path, const std::string& expected, const std::string& text)
+	{
+		const json now = json::parse(ReadPrefabFile(path), nullptr, false), known = json::parse(expected, nullptr, false);
+		const auto getEntities = [](const json& file) { return file.is_object() ? file.value("Entities", json()) : json(); };
+		if (getEntities(now) != getEntities(known))
+		{
+			VP_CORE_WARN("Another program has changed {}. The file stays as it is", path);
+			return false;
+		}
+		if (text.empty())
+		{
+			std::error_code error;
+			return fs::remove(Paths::Resolve(path), error);
+		}
+
+		// A material that was saved since then keeps its values of today
+		json file = json::parse(text, nullptr, false);
+		if (!file.is_object()) return false;
+		const auto getMaterials = [](const json& root) { return root.is_object() ? root.value("Materials", json::array()) : json::array(); };
+		const json materials = getMaterials(now), old = getMaterials(known);
+		for (size_t i = 0; i < materials.size() && i < old.size() && i < file["Materials"].size(); i++)
+			if (materials[i] != old[i]) file["Materials"][i] = materials[i];
+		const std::string unsaved = Assets::GetMaterialTexts()[path];
+		if (!WriteJson(Paths::Resolve(path), file)) return false;
+		const auto prefab = Assets::LoadPrefab(path);
+		Assets::ReadChangedMaterials(unsaved);
+		return !prefab->IsMissing;
+	}
+
 	ValueTexts GetValueTexts(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value)
 	{
 		entt::registry& registry = scene.GetRegistry();
```

**Only the entities decide** if somebody else has changed the file. **Save** writes the values of materials into a prefab file. That was us, and not another program.

**The loop over the materials** is for the same case. You apply a lamp, make its glass darker, save, and undo both. The first undo changes the glass in memory. The second one brings the file back, but the glass in the file was saved after that step. It stays as you have saved it.

**Values that are not saved stay too.** `LoadPrefab()` makes a new object with new materials (**Chapter 60b**), and they have the values of the file. So we write the values of now over them.

---

## Step 2: What Has Changed?

A list of steps is only useful if they have names. In a system with commands, each class brings its own. We have only two texts, but they tell us everything:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/FieldFile.cpp
     src/VizEngine/Core/UUID.cpp
     src/VizEngine/Core/SceneFile.cpp
+    src/VizEngine/Core/SceneChanges.cpp
     src/VizEngine/Core/SceneRuntime.cpp
     src/VizEngine/Core/GameLibrary.cpp
     src/VizEngine/Core/Prefab.cpp
...
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
     src/VizEngine/Core/SceneFile.h
+    src/VizEngine/Core/SceneChanges.h
     src/VizEngine/Core/SceneRuntime.h
     src/VizEngine/Core/GameLibrary.h
     src/VizEngine/Core/Prefab.h
```

**Create `VizEngine/src/VizEngine/Core/SceneChanges.h`:**

```cpp
// VizEngine/src/VizEngine/Core/SceneChanges.h
// Chapter 70e: Undo System — what is different between two texts of a scene, so that an editor can give it a name.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/UUID.h"
#include <string>
#include <vector>

namespace VizEngine
{
	class Scene;

	enum class ChangeKind
	{
		Added, Removed,        // Without those below another one that is added or removed too
		Moved,                 // In the tree
		Unpacked,              // A copy of a prefab that is none any more
		NewComponent, LostComponent,
		Value
	};

	struct SceneChange
	{
		ChangeKind Kind = ChangeKind::Value;
		UUID ID;             // Of the entity. All zero for a material, and for the scene itself
		std::string Name;    // Of the entity or the material
		std::string Value = {};  // Such as "PointLight.Range", or "PointLight" for a whole component
	};

	/**
	 * Two texts of WriteSceneText(). The work of a moment for a person, but not for each frame.
	 * @param scene As in the second text. It knows the names of the parts of prefab copies
	 */
	VizEngine_API std::vector<SceneChange> CompareScenes(const std::string& before, const std::string& after, const Scene& scene);

	/** Two texts of Assets::GetMaterialTexts() for the same file. */
	VizEngine_API std::vector<SceneChange> CompareMaterials(const std::string& before, const std::string& after);
}
```

This is a part of the engine and not of the editor, because it reads JSON, and only the engine does that (**Chapter 59**).

**Create `VizEngine/src/VizEngine/Core/SceneChanges.cpp`:**

```cpp
#include "SceneChanges.h"
#include "Assets.h"
#include "ComponentRegistry.h"
#include "Components.h"
#include "JsonFiles.h"
#include "MaterialFile.h"
#include "Scene.h"

#include <algorithm>
#include <cctype>
#include <map>
#include <set>

namespace VizEngine
{
	static std::string GetStem(const std::string& path)
	{
		const std::string name = path.substr(path.rfind('/') + 1);
		return name.substr(0, name.rfind('.'));
	}

	// ----- Materials -----

	// "baseColor" in the file is the field BaseColor
	static std::string FindFieldName(const std::string& key)
	{
		const auto isSame = [](char a, char b) { return std::tolower(static_cast<unsigned char>(a)) == std::tolower(static_cast<unsigned char>(b)); };
		for (const ComponentField& field : GetMaterialType().Fields)
			if (std::equal(key.begin(), key.end(), field.Name.begin(), field.Name.end(), isSame)) return field.Name;
		std::string name = key;
		name[0] = static_cast<char>(std::toupper(static_cast<unsigned char>(name[0])));
		return name;
	}

	static void CompareMaterial(const json& before, const json& after, const std::string& name, std::vector<SceneChange>& changes)
	{
		std::set<std::string> keys;
		for (const json* material : { &before, &after })
			for (const auto& [key, value] : material->items()) keys.insert(key);
		for (const std::string& key : keys)
		{
			if (before.value(key, json()) == after.value(key, json())) continue;
			const std::string value = "Material." + FindFieldName(key);

			// Many entities can share it
			if (std::none_of(changes.begin(), changes.end(), [&](const auto& each) { return each.Name == name && each.Value == value; }))
				changes.push_back({ ChangeKind::Value, {}, name, value });
		}
	}

	std::vector<SceneChange> CompareMaterials(const std::string& before, const std::string& after)
	{
		std::vector<SceneChange> changes;
		const json old = json::parse(before, nullptr, false), now = json::parse(after, nullptr, false);
		if (!old.is_object() || !now.is_object()) return changes;
		for (const auto& [path, list] : now.items())
		{
			const json& known = old.contains(path) ? old[path] : list;
			for (size_t i = 0; i < list.size() && i < known.size(); i++)
			{
				std::string name = GetStem(path);
				if (path.ends_with(".prefab"))
				{
					const auto& materials = Assets::GetPrefab(path)->Materials;
					if (i < materials.size() && !materials[i]->Name.empty()) name = materials[i]->Name;
				}
				CompareMaterial(known[i], list[i], name, changes);
			}
		}
		return changes;
	}

	// ----- One entity -----

	// Everything that an entry says, by its name: "PointLight" for a whole component, "PointLight.Range" for a value,
	// and "-PointLight" for a component of the prefab that the copy does not have
	static std::map<std::string, json> ListValues(const json& entry, bool isCopy, const json& materials)
	{
		std::map<std::string, json> values;
		for (const char* group : { "Components", "Added" })
		{
			for (const auto& [name, object] : FindObject(entry, group).items())
			{
				if (!isCopy || group == std::string("Added")) values[name] = object.is_object() ? json() : object;
				if (!object.is_object()) continue;
				const ComponentType* type = ComponentRegistry::Find(name);
				for (const auto& [key, value] : object.items())
				{
					// The number of a material changes when another one comes or goes. What counts is what it stands for
					const bool isMaterial = type && value.is_number_unsigned() && std::any_of(type->Fields.begin(), type->Fields.end(),
						[&](const ComponentField& field) { return field.IsMaterial && field.Name == key; });
					values[name + "." + key] = isMaterial && value.get<size_t>() < materials.size() ? materials[value.get<size_t>()] : value;
				}
			}
		}
		for (const json& name : entry.value("Removed", json::array()))
			values["-" + name.get<std::string>()] = json();
		return values;
	}

	static void CompareValues(const std::map<std::string, json>& before, const std::map<std::string, json>& after,
		const UUID& id, const std::string& name, std::vector<SceneChange>& changes)
	{
		std::set<std::string> whole;  // Components that come or go. Their values are no changes of their own
		const auto findWhole = [&](const auto& from, const auto& other, ChangeKind kind, ChangeKind opposite)
		{
			for (const auto& [value, content] : from)
			{
				if (value.find('.') != std::string::npos || other.contains(value)) continue;
				const bool isGone = value[0] == '-';
				const std::string component = isGone ? value.substr(1) : value;
				if (whole.insert(component).second) changes.push_back({ isGone ? opposite : kind, id, name, component });
			}
		};
		findWhole(after, before, ChangeKind::NewComponent, ChangeKind::LostComponent);
		findWhole(before, after, ChangeKind::LostComponent, ChangeKind::NewComponent);

		std::set<std::string> values;
		for (const auto* list : { &before, &after })
			for (const auto& [value, content] : *list) values.insert(value);
		for (const std::string& value : values)
		{
			if (whole.contains(value.substr(0, value.find('.'))) || value[0] == '-') continue;
			const auto old = before.find(value), now = after.find(value);
			if (old != before.end() && now != after.end())
			{
				if (old->second == now->second) continue;
				if (old->second.is_object() && now->second.is_object() && old->second.value("name", "") == now->second.value("name", ""))
				{
					CompareMaterial(old->second, now->second, now->second.value("name", ""), changes);
					continue;
				}
			}
			changes.push_back({ ChangeKind::Value, id, name, value });
		}
	}

	// ----- The whole scene -----

	static std::map<std::string, const json*> ListEntries(const json& root)
	{
		std::map<std::string, const json*> entries;
		for (const json& entry : root["Entities"]) entries[entry.value("ID", "")] = &entry;
		return entries;
	}

	// Those that are only in the first list, and whose parent is not
	static void FindNew(const std::map<std::string, const json*>& entries, const std::map<std::string, const json*>& others,
		ChangeKind kind, std::vector<SceneChange>& changes)
	{
		for (const auto& [id, entry] : entries)
		{
			const std::string parent = entry->value("Parent", "");
			if (others.contains(id) || (entries.contains(parent) && !others.contains(parent))) continue;
			const std::string name = FindObject(FindObject(*entry, "Components"), "Name").value("Value", GetStem(entry->value("Prefab", "")));
			changes.push_back({ kind, UUID::FromText(id).value_or(UUID()), name });
		}
	}

	// The first one that is at another place in the list. One is enough for a name
	static void FindMoved(const json& before, const json& after, const Scene& scene, std::vector<SceneChange>& changes)
	{
		const json& old = before["Entities"];
		const json& now = after["Entities"];
		if (old.size() != now.size()) return;
		for (size_t i = 0; i < now.size(); i++)
		{
			const std::string id = now[i].value("ID", "");
			if (old[i].value("ID", "") == id) continue;
			// If this was the next one with the same parent, the one before it has gone down
			size_t next = i + 1;
			while (next < old.size() && old[next].value("Parent", "") != old[i].value("Parent", "")) next++;
			const bool isDown = next < old.size() && old[next].value("ID", "") == id;
			const UUID moved = UUID::FromText(isDown ? old[i].value("ID", "") : id).value_or(UUID());
			const auto* name = scene.GetRegistry().try_get<Name>(scene.Find(moved));
			changes.push_back({ ChangeKind::Moved, moved, name ? name->Value : "" });
			return;
		}
	}

	static void CompareParts(const json& before, const json& after, const UUID& copy, const Prefab& prefab, const json& oldMaterials,
		const json& materials, const Scene& scene, std::vector<SceneChange>& changes)
	{
		const json& old = FindObject(before, "Parts");
		const json& now = FindObject(after, "Parts");
		const auto isGone = [](const json& parts, const UUID& id) { const auto part = parts.find(id.ToText()); return part != parts.end() && part->is_null(); };

		std::set<std::string> ids;
		for (const json* parts : { &old, &now })
			for (const auto& [id, own] : parts->items()) ids.insert(id);
		for (const std::string& text : ids)
		{
			const UUID inFile = UUID::FromText(text).value_or(UUID());
			const UUID id = UUID::Combine(copy, inFile);
			const auto part = prefab.Parts.find(inFile);
			const auto* own = scene.GetRegistry().try_get<Name>(scene.Find(id));
			const std::string name = own ? own->Value : part != prefab.Parts.end() ? FindObject(part->second, "Name").value("Value", "") : "";
			const bool wasGone = isGone(old, inFile);
			if (wasGone != isGone(now, inFile))
			{
				const auto parent = prefab.Parents.find(inFile);
				const json& gone = wasGone ? old : now;
				const json& other = wasGone ? now : old;
				if (parent == prefab.Parents.end() || !isGone(gone, parent->second) || isGone(other, parent->second))
					changes.push_back({ wasGone ? ChangeKind::Added : ChangeKind::Removed, id, name });
			}
			else
				CompareValues(ListValues(FindObject(old, text.c_str()), true, oldMaterials), ListValues(FindObject(now, text.c_str()), true, materials),
					id, name, changes);
		}
	}

	std::vector<SceneChange> CompareScenes(const std::string& before, const std::string& after, const Scene& scene)
	{
		std::vector<SceneChange> changes;
		const json old = json::parse(before, nullptr, false), now = json::parse(after, nullptr, false);
		for (const json* root : { &old, &now })
			if (!root->is_object() || !root->contains("Entities")) return changes;

		const auto oldEntries = ListEntries(old), entries = ListEntries(now);
		const json oldMaterials = old.value("Materials", json::array()), materials = now.value("Materials", json::array());
		FindNew(entries, oldEntries, ChangeKind::Added, changes);
		FindNew(oldEntries, entries, ChangeKind::Removed, changes);

		for (const auto& [text, entry] : entries)
		{
			const auto known = oldEntries.find(text);
			if (known == oldEntries.end() || (*known->second == *entry && oldMaterials == materials)) continue;
			const UUID id = UUID::FromText(text).value_or(UUID());
			const auto* own = scene.GetRegistry().try_get<Name>(scene.Find(id));
			const std::string name = own ? own->Value : "";
			const std::string oldPath = known->second->value("Prefab", ""), path = entry->value("Prefab", "");
			if (known->second->value("Parent", "") != entry->value("Parent", ""))
				changes.push_back({ ChangeKind::Moved, id, name });
			if (oldPath != path)
			{
				// Its values are at other places of the text now, but they are the same
				changes.push_back({ path.empty() ? ChangeKind::Unpacked : ChangeKind::Value, id, name, "Prefab" });
				continue;
			}
			CompareValues(ListValues(*known->second, !path.empty(), oldMaterials), ListValues(*entry, !path.empty(), materials), id, name, changes);
			if (!path.empty())
				CompareParts(*known->second, *entry, id, *Assets::GetPrefab(path), oldMaterials, materials, scene, changes);
		}
		if (changes.empty())
			FindMoved(old, now, scene, changes);
		if (old.value("Camera", "") != now.value("Camera", "") && changes.empty())
			changes.push_back({ ChangeKind::Value, {}, "", "Camera" });
		return changes;
	}
}
```

**`ListValues()` gives each value a name**, such as `PointLight.Range`. After that, two entries are two maps, and comparing them is easy. A copy of a prefab has three groups in its entry (**Chapter 60**), and an entity of the scene only one. In the maps, there is no difference.

**Materials without a file are numbers** in the scene file. If you delete the first entity with such a material, all numbers after it go down by one. Nothing has happened to the other entities. So we compare what the number stands for.

**`FindNew()` leaves out children.** If you delete a house, 40 entities are gone, but you have deleted one thing.

**`FindMoved()`** finds an entity that has another place in the list, but the same parent. If you drag the first of three to the end, all three are at another place. The one whose next neighbor has moved up is the one that you have dragged.

---

## Step 3: The History

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/FieldEditing.h
     src/Core/HierarchyLines.cpp
     src/Core/HierarchyLines.h
+    src/Core/History.cpp
+    src/Core/History.h
     src/Core/IdleTimer.h
     src/Core/Layout.cpp
     src/Core/Layout.h
```

**Create `Editor/src/Core/History.h`:**

```cpp
// Editor/src/Core/History.h
// Chapter 70e: Undo System — every step back to an earlier state of the scene, and forward again.

#pragma once

#include "Selection.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/SceneChanges.h>
#include <VizEngine/Core/SceneRuntime.h>

#include <map>
#include <string>
#include <utility>
#include <vector>

namespace Editor
{
	struct HistoryOptions
	{
		int MaxSteps = 200;
		bool NewestFirst = false;
		bool ShowTime = false;
	};

	/** The part of a text that has changed: from the first to the last letter that is different. */
	struct TextChange
	{
		size_t Begin = 0;
		std::string Before;
		std::string After;
	};
	TextChange FindChange(const std::string& before, const std::string& after);

	struct HistoryStep
	{
		std::string Name;  // Such as "Range of Glow"
		std::string Time;  // Such as 14:05
		TextChange Scene;

		// By path, the whole text before and after. They are small
		using Texts = std::map<std::string, std::pair<std::string, std::string>>;
		Texts Materials;   // Values of material files and of materials inside of prefabs
		Texts Files;       // Prefab files that the step has written

		Selection Before;
		Selection After;
	};

	/**
	 * Compares the scene before and after each action. So an action does not have to know how to go back,
	 * and none can be forgotten.
	 */
	class History
	{
	public:
		HistoryOptions Options;

		explicit History(VizEngine::SceneRuntime& runtime) : m_Runtime(runtime) {}

		/** Another scene is open. */
		void Clear(const std::string& text);

		/** Before an action writes this prefab file. Then the step can bring the old one back. */
		void WillWrite(const std::string& path);

		/**
		 * After an action, and from time to time.
		 * @param text The scene as it is now
		 * @param isAction The user has done something. Otherwise, a change belongs to the last step
		 * @param name Empty: made from what has changed
		 * @return True if there is a new step
		 */
		bool Look(const std::string& text, const Selection& selection, bool isAction, const std::string& name = "");

		/** Go back or forward until this number of steps is done. The runtime loads the scene before the next frame. */
		void GoTo(size_t count);

		/** After GoTo(), until the scene is there. */
		bool IsRestoring() const { return m_IsRestoring; }

		/** The same state again: after GoTo(), or after a new build of the game. Its text can be another one now, with new fields. */
		void OnSceneRestored(const std::string& text, Selection& selection);

		const std::vector<HistoryStep>& GetSteps() const { return m_Steps; }
		size_t GetDone() const { return m_Done; }  // The others are undone
		size_t GetBytes() const;
		const std::string& GetPath() const { return m_Path; }  // Of the scene

		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		VizEngine::SceneRuntime& m_Runtime;
		std::vector<HistoryStep> m_Steps;
		size_t m_Done = 0;
		std::string m_Path;

		// Two texts, because the differences only fit to the one that they were made from
		std::string m_Text;  // Of the current state, as its step knows it
		std::string m_Seen;  // What the scene looked like at the last time

		std::map<std::string, std::string> m_Materials;  // As in Assets::GetMaterialTexts()
		std::map<std::string, std::string> m_Written;    // From WillWrite()
		Selection m_Selection;
		bool m_IsRestoring = false;
		bool m_CanAdd = false;  // The last step is the last thing that has happened
	};

	/** A few words for a step, such as "Range of Glow" or "Deleted 3 entities". */
	std::string DescribeChanges(const std::vector<VizEngine::SceneChange>& changes);
}
```

**Create `Editor/src/Core/History.cpp`:**

```cpp
// Editor/src/Core/History.cpp

#include "History.h"
#include "ComponentEditing.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Prefab.h>

#include <spdlog/details/os.h>
#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <set>

namespace Editor
{
	using VizEngine::Assets;
	using VizEngine::ChangeKind;
	using VizEngine::SceneChange;

	// ----- Texts -----

	TextChange FindChange(const std::string& before, const std::string& after)
	{
		const size_t shorter = std::min(before.size(), after.size());
		size_t begin = 0, end = 0;  // How many letters are the same at both ends
		while (begin < shorter && before[begin] == after[begin]) begin++;
		while (end < shorter - begin && before[before.size() - 1 - end] == after[after.size() - 1 - end]) end++;
		return { begin, before.substr(begin, before.size() - begin - end), after.substr(begin, after.size() - begin - end) };
	}

	static void Undo(std::string& text, const TextChange& change) { text.replace(change.Begin, change.After.size(), change.Before); }
	static void Redo(std::string& text, const TextChange& change) { text.replace(change.Begin, change.Before.size(), change.After); }

	// ----- Names -----

	// All changes of one kind: which entities, and which values
	struct Group
	{
		std::set<std::pair<VizEngine::UUID, std::string>> Entities;
		std::set<std::string> Values;

		std::string GetWho() const
		{
			if (Entities.size() != 1) return std::to_string(Entities.size()) + " entities";
			const std::string& name = Entities.begin()->second;
			return name.empty() ? "an entity" : name;
		}
	};

	static std::string DescribeValues(const Group& group)
	{
		const std::string who = group.GetWho();
		const std::string& first = *group.Values.begin();
		const std::string component = first.substr(0, first.find('.'));
		const bool isOneComponent = std::all_of(group.Values.begin(), group.Values.end(),
			[&](const std::string& value) { return value.substr(0, value.find('.')) == component; });

		if (first == "Camera") return "Camera of the scene";
		if (first == "Name.Value" && group.Values.size() == 1) return "Renamed " + who;
		if (component == "Transform" && isOneComponent)
		{
			if (group.Values.size() == 1 && first == "Transform.Rotation") return "Rotated " + who;
			if (group.Values.size() == 1 && first == "Transform.Scale") return "Scaled " + who;
			return "Moved " + who;
		}
		if (group.Values.size() == 1) return ToWords(first.substr(first.find('.') + 1)) + " of " + who;
		return (isOneComponent ? ToWords(component) : "Several values") + " of " + who;
	}

	std::string DescribeChanges(const std::vector<SceneChange>& changes)
	{
		std::map<ChangeKind, Group> groups;
		for (const SceneChange& change : changes)
		{
			groups[change.Kind].Entities.insert({ change.ID, change.Name });
			groups[change.Kind].Values.insert(change.Value);
		}

		// The first one that fits. A new group also moves entities, and deleting one also empties references to it
		if (groups.contains(ChangeKind::Unpacked)) return "Unpacked " + groups[ChangeKind::Unpacked].GetWho();
		if (groups.contains(ChangeKind::Added)) return "Created " + groups[ChangeKind::Added].GetWho();
		if (groups.contains(ChangeKind::Removed)) return "Deleted " + groups[ChangeKind::Removed].GetWho();
		if (groups.contains(ChangeKind::Moved)) return "Moved " + groups[ChangeKind::Moved].GetWho() + " in the tree";
		for (const ChangeKind kind : { ChangeKind::NewComponent, ChangeKind::LostComponent })
		{
			if (!groups.contains(kind)) continue;
			const Group& group = groups[kind];
			const bool isNew = kind == ChangeKind::NewComponent;
			if (group.Values == std::set<std::string>{ "Disabled" }) return (isNew ? "Switched off " : "Switched on ") + group.GetWho();
			const std::string what = group.Values.size() == 1 ? ToWords(*group.Values.begin()) : std::to_string(group.Values.size()) + " components";
			return (isNew ? "Added " + what + " to " : "Removed " + what + " from ") + group.GetWho();
		}
		return groups.contains(ChangeKind::Value) ? DescribeValues(groups[ChangeKind::Value]) : "Change";
	}

	static std::string DescribeFile(const std::string& path, bool isNew)
	{
		return (isNew ? "Saved " : "Applied to ") + path.substr(path.rfind('/') + 1);
	}

	static std::string GetTime()
	{
		const std::tm time = spdlog::details::os::localtime();
		return fmt::format("{:02}:{:02}", time.tm_hour, time.tm_min);
	}

	// ----- Steps -----

	void History::Clear(const std::string& text)
	{
		m_Steps.clear();
		m_Done = 0;
		m_Path = m_Runtime.GetScenePath();
		m_Text = m_Seen = text;
		m_Materials = Assets::GetMaterialTexts();
		m_Written.clear();
		m_Selection = {};
		m_IsRestoring = m_CanAdd = false;
	}

	void History::WillWrite(const std::string& path)
	{
		m_Written.try_emplace(path, VizEngine::ReadPrefabFile(path));
	}

	bool History::Look(const std::string& text, const Selection& selection, bool isAction, const std::string& name)
	{
		if (m_IsRestoring) return false;
		m_Path = m_Runtime.GetScenePath();  // Save As changes it
		const Selection before = std::exchange(m_Selection, selection);
		const std::string seen = std::exchange(m_Seen, text);

		HistoryStep step;
		for (const auto& [path, now] : Assets::GetMaterialTexts())
		{
			// A file that has just been loaded is no change
			std::string& known = m_Materials.try_emplace(path, now).first->second;
			if (known != now && isAction) step.Materials[path] = { known, now };
			known = now;
		}

		if (!isAction)
		{
			if (text == seen || !m_CanAdd) return false;
			HistoryStep& last = m_Steps.back();
			Undo(m_Text, last.Scene);
			last.Scene = FindChange(m_Text, text);
			m_Text = text;
			return false;
		}

		for (const auto& [path, old] : std::exchange(m_Written, {}))
		{
			if (const std::string now = VizEngine::ReadPrefabFile(path); now != old) step.Files[path] = { old, now };
		}
		if (text == seen && step.Materials.empty() && step.Files.empty()) return false;

		if (text != seen)
		{
			step.Scene = FindChange(m_Text, text);
			m_Text = text;
		}
		step.Name = name;
		if (name.empty() && !step.Files.empty())
			step.Name = DescribeFile(step.Files.begin()->first, step.Files.begin()->second.first.empty());
		else if (name.empty())
		{
			std::vector<SceneChange> changes = VizEngine::CompareScenes(seen, text, m_Runtime.GetScene());
			for (const auto& [path, texts] : step.Materials)
			{
				const std::vector<SceneChange> more = VizEngine::CompareMaterials(texts.first, texts.second);
				changes.insert(changes.end(), more.begin(), more.end());
			}
			step.Name = DescribeChanges(changes);
		}
		step.Time = GetTime();
		step.Before = before;
		step.After = selection;

		m_Steps.resize(m_Done);  // What was undone is gone now
		m_Steps.push_back(std::move(step));
		const size_t limit = static_cast<size_t>(std::max(Options.MaxSteps, 1));
		if (m_Steps.size() > limit)
			m_Steps.erase(m_Steps.begin(), m_Steps.end() - static_cast<std::ptrdiff_t>(limit));
		m_Done = m_Steps.size();
		m_CanAdd = true;
		return true;
	}

	void History::GoTo(size_t count)
	{
		count = std::min(count, m_Steps.size());
		if (count == m_Done || m_IsRestoring) return;

		std::set<std::string> materials;  // That get other values
		while (m_Done != count)
		{
			const bool isBack = count < m_Done;
			const HistoryStep& step = m_Steps[isBack ? --m_Done : m_Done++];
			if (isBack) Undo(m_Text, step.Scene);
			else Redo(m_Text, step.Scene);
			for (const auto& [path, texts] : step.Files)
			{
				if (isBack) VizEngine::RestorePrefabFile(path, texts.second, texts.first);
				else VizEngine::RestorePrefabFile(path, texts.first, texts.second);
			}
			for (const auto& [path, texts] : step.Materials)
			{
				m_Materials[path] = isBack ? texts.first : texts.second;
				materials.insert(path);
			}
			m_Selection = isBack ? step.Before : step.After;
		}

		// After the files, because a prefab that is loaded again has new materials
		for (const std::string& path : materials)
			Assets::ReadChangedMaterials(m_Materials[path]);
		m_Runtime.RestoreScene(m_Text, m_Runtime.GetScenePath());
		m_IsRestoring = true;
		m_CanAdd = false;
	}

	void History::OnSceneRestored(const std::string& text, Selection& selection)
	{
		if (std::exchange(m_IsRestoring, false)) selection = m_Selection;
		m_Seen = text;
		for (const auto& [path, now] : Assets::GetMaterialTexts()) m_Materials[path] = now;
		m_CanAdd = false;
	}

	size_t History::GetBytes() const
	{
		size_t bytes = 0;
		for (const HistoryStep& step : m_Steps)
		{
			bytes += sizeof(step) + step.Name.size() + step.Scene.Before.size() + step.Scene.After.size();
			for (const auto* texts : { &step.Materials, &step.Files })
				for (const auto& [path, both] : *texts) bytes += path.size() + both.first.size() + both.second.size();
			bytes += (step.Before.GetCount() + step.After.GetCount()) * (sizeof(VizEngine::UUID) + sizeof(uint64_t));
		}
		return bytes;
	}

	void History::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("History", Options)
			.Field("Steps", &HistoryOptions::MaxSteps, { 1.0f, 10000.0f }).Help("After more steps, the oldest one is forgotten")
			.Field("Newest First", &HistoryOptions::NewestFirst)
			.Field("Show Time", &HistoryOptions::ShowTime);
	}
}
```

**`GoTo()` is undo and redo.** `m_Done` says how many steps are done. Undo goes to one less, redo to one more, and a click in the panel to any number. On the way, the texts of all steps are changed one after the other, but the scene is loaded only once.

**The order is important.** First the files, then the materials, and the scene at last. A prefab that comes from its file again has new materials, so their values have to be written after that. And the scene takes the prefabs as they are when it is loaded.

**`WillWrite()` comes before the action.** When we look at the scene, the old file is already gone.

**`m_Text` and `m_Seen` are usually the same.** They are different after a new build of the game. If your code gives `Lamp` a new field, each lamp has one line more in the text. The changes of the old steps would be at the wrong places. So the history keeps the text that its steps were made from, and next to it the text that the scene has now. If these two differ, but the scene has not changed since we have loaded it, this is no step.

**A change without an action belongs to the last step.** That is the parameter `isAction`. If something in the scene still reacts one frame later, nobody wants to press Ctrl+Z for that.

**`Selection` is stored too**, as it was before and after the step. It holds IDs and not entities (**Chapter 69**), so it fits to the scene that is loaded again. Selecting alone is no step. Ctrl+Z always changes something in the scene.

**The names come from a list of rules**, and the first one that fits wins. If you group three entities, one is new and three have moved. "Created Group" is what you have done.

---

## Step 4: Keys That Repeat

**Update `Editor/src/Commands.h`:**

```diff
 		std::function<void()> Run;
 		std::function<bool()> IsOn = {};  // For a switch, which gets a check mark
 		std::function<bool()> IsPossible = {};  // Empty: always (Chapter 69b)
+
+		// Chapter 70e
+		std::function<std::string()> Label = {};  // For the menu, instead of the name
+		bool Repeats = false;             // While the keys are held. Never while the user holds something else
 	};

 	/** The keys for a text such as "Ctrl+Shift+S", or 0 if it makes no sense (Chapter 67c). */
```

**Update `Editor/src/Commands.cpp`:**

```diff

 	static void DrawMenuItem(const Command& command)
 	{
-		if (ImGui::MenuItem(command.Name.c_str(), command.Keys.c_str(), command.IsOn && command.IsOn(), !command.IsPossible || command.IsPossible()))
+		const std::string label = (command.Label ? command.Label() : command.Name) + "###" + command.Name;  // One item, whatever its text is
+		if (ImGui::MenuItem(label.c_str(), command.Keys.c_str(), command.IsOn && command.IsOn(), !command.IsPossible || command.IsPossible()))
 			command.Run();
 	}

...
 			const ImGuiKeyChord keys = ToKeys(command.Keys);
 			// In a text field, Delete belongs to the text. ImGui knows that only for keys that write something (Chapter 69b)
 			if (!(keys & ImGuiMod_Mask_) && ImGui::GetIO().WantTextInput) continue;
-			if (keys && ImGui::Shortcut(keys, ImGuiInputFlags_RouteGlobal) && (!command.IsPossible || command.IsPossible()))
+			if (command.Repeats && ImGui::IsAnyItemActive()) continue;  // Half of a drag is no step (Chapter 70e)
+			const ImGuiInputFlags flags = ImGuiInputFlags_RouteGlobal | (command.Repeats ? ImGuiInputFlags_Repeat : ImGuiInputFlags_None);
+			if (keys && ImGui::Shortcut(keys, flags) && (!command.IsPossible || command.IsPossible()))
 				command.Run();
 		}
 	}
```

**`Label` changes, and `Name` does not.** The menu shows "Undo Moved Duck". But the preferences store the keys of a command by its name (**Chapter 67c**), and this one has to stay.

**The part after `###`** is the ID of the menu item for ImGui. Without it, each text would be another item.

**Not while a widget is active.** Imagine Ctrl+Z in the middle of a drag. The scene would go back, and the next movement of the mouse would write the dragged value again. A text field has its own undo for its letters, and ImGui does that.

---

## Step 5: Looking at the Right Moment

`SceneFiles` compares the scene already, for the star at its name (**Chapter 67e**). It does that at most twice per second. Two quick actions would be one step, so now it looks in the frame of the action:

**Update `Editor/src/SceneFiles.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Core/History.h"
 #include "Core/Recovery.h"
 #include "Core/SceneDocument.h"
 #include "Core/Theme.h"
...
 	class SceneFiles
 	{
 	public:
-		SceneFiles();
+		explicit SceneFiles(Selection& selection);

 		void AddCommands(std::vector<Command>& commands);
 		void OnSceneLoaded();
...
 		std::string KeepScene();

 		void ShowMessage(const std::string& text);
-		void DescribeOptions(VizEngine::FieldFile& file) { m_Recovery.DescribeOptions(file); }
+		void DescribeOptions(VizEngine::FieldFile& file) { m_Recovery.DescribeOptions(file); m_History.DescribeOptions(file); }

-		/** What is different at the parts of prefab copies. Up to half a second old (Chapter 69c). */
+		/** What is different at the parts of prefab copies, as of the last action (Chapter 69c). */
 		const PartChangeMap& GetPartChanges() const { return m_Document.GetPartChanges(); }
 		const std::vector<std::string>& GetChangedMaterials() const { return m_Document.GetChangedMaterials(); }  // Chapter 70c
+
+		// Chapter 70e
+		History& GetHistory() { return m_History; }
+		std::string GetSceneName() const { return m_Document.GetName(); }
+		void GoTo(size_t count);  // That many steps are done afterwards

 	private:
 		enum class Popup { None, Open, SaveAs, Question, Message, Recovery, FileChange };
...
 		void CheckFile();
 		bool WaitsForAnswer() const { return !m_ChangedPath.empty() && m_ChangedPath == m_Document.GetPath(); }

+		// Chapter 70e
+		void LookForChanges(bool hasInput, bool isBusy);
+		bool Look(bool isAction, const std::string& name = "");
+
 		SceneDocument m_Document;
 		std::string m_Title;
 		bool m_MayHaveChanged = false;
 		double m_NextCompare = 0.0;
+
+		// Chapter 70e
+		Selection& m_Selection;
+		History m_History;
+		int m_Looks = 0;           // In this frame and the next ones
+		bool m_HasAction = false;  // Input that no step has come from yet
+		bool m_IsSame = false;     // The game was built again, and the scene comes back as it was

 		std::function<void()> m_Next;  // What the user wanted to do, before the question came
 		std::string m_Opening;         // Empty as soon as the scene is there
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff

 	static VizEngine::SceneRuntime& GetRuntime() { return Engine::Get().GetSceneRuntime(); }

-	SceneFiles::SceneFiles() : m_Document(GetRuntime())
+	SceneFiles::SceneFiles(Selection& selection) : m_Document(GetRuntime()), m_Selection(selection), m_History(GetRuntime())
 	{
 		m_Document.MarkSaved();  // A project without a first scene starts with an empty one
+		m_History.Clear(m_Document.GetText());  // Chapter 70e
 		m_HasRecovery = m_Recovery.Find();  // Chapter 67f
 	}

...
 		commands.push_back({ "File", "Open Scene...", "Ctrl+O", [this] { Show(Popup::Open); } });
 		commands.push_back({ "File", "Save Scene", "Ctrl+S", [this] { m_Next = {}; Save(); } });
 		commands.push_back({ "File", "Save Scene As...", "Ctrl+Shift+S", [this] { m_Next = {}; Show(Popup::SaveAs); } });
+
+		// Chapter 70e
+		Command undo{ "Edit", "Undo", "Ctrl+Z", [this] { GoTo(m_History.GetDone() - 1); }, {}, [this] { return m_History.GetDone() > 0; } };
+		undo.Label = [this] { return m_History.GetDone() > 0 ? "Undo " + m_History.GetSteps()[m_History.GetDone() - 1].Name : "Undo"; };
+		undo.Repeats = true;
+		commands.push_back(std::move(undo));
+		const auto canRedo = [this] { return m_History.GetDone() < m_History.GetSteps().size(); };
+		Command redo{ "Edit", "Redo", "Ctrl+Y", [this] { GoTo(m_History.GetDone() + 1); }, {}, canRedo };
+		redo.Label = [this, canRedo] { return canRedo() ? "Redo " + m_History.GetSteps()[m_History.GetDone()].Name : "Redo"; };
+		redo.Repeats = true;
+		commands.push_back(std::move(redo));
 	}

 	void SceneFiles::OnSceneLoaded()
 	{
 		m_Opening.clear();
-		if (m_IsUnsaved)
-		{
+		if (m_History.IsRestoring())
+			m_Document.Compare();  // Saved is still what was saved (Chapter 70e)
+		else if (m_IsUnsaved)
 			m_Document.MarkUnsaved();
-			return;
-		}
-		m_ChangedPath.clear();
-		m_Document.MarkSaved();
+		else
+		{
+			m_ChangedPath.clear();
+			m_Document.MarkSaved();
+		}
+
+		// Chapter 70e
+		const std::string& path = m_Document.GetPath();
+		if (m_History.IsRestoring() || m_IsSame)
+			m_History.OnSceneRestored(m_Document.GetText(), m_Selection);
+		else if (!path.empty() && path == m_History.GetPath())
+			Look(true, "Loaded " + m_Document.GetName());  // Another program has changed the file, or the user wanted the old state
+		else
+			m_History.Clear(m_Document.GetText());
+		m_HasAction = false;
+		m_Looks = 1;
+	}
+
+	// ----- Undo (Chapter 70e) -----
+
+	bool SceneFiles::Look(bool isAction, const std::string& name)
+	{
+		m_Document.Compare();
+		return m_History.Look(m_Document.GetText(), m_Selection, isAction, name);
+	}
+
+	void SceneFiles::GoTo(size_t count)
+	{
+		if (m_History.IsRestoring()) return;
+		Look(false);
+		m_History.GoTo(count);
+	}
+
+	void SceneFiles::LookForChanges(bool hasInput, bool isBusy)
+	{
+		if (hasInput)
+		{
+			// Some widgets change the scene one frame later
+			m_HasAction = m_MayHaveChanged = true;
+			m_Looks = 2;
+		}
+		const bool isLate = m_MayHaveChanged && ImGui::GetTime() >= m_NextCompare;
+		if (isBusy || m_History.IsRestoring() || (m_Looks == 0 && !isLate)) return;
+
+		if (Look(m_HasAction && m_Looks > 0))
+			m_HasAction = false;  // What comes now belongs to that step
+		if (m_Looks > 0)
+		{
+			m_Looks--;
+			m_NextCompare = ImGui::GetTime() + 0.5;
+		}
+		else
+			m_MayHaveChanged = false;
 	}

 	// ----- What the commands do -----
...

 	std::string SceneFiles::KeepScene()
 	{
-		m_Document.Compare();
+		Look(m_HasAction);  // The last one before the scene comes again (Chapter 70e)
+		m_IsSame = true;
 		const std::string& path = m_Document.GetPath();
 		const bool isChanged = m_Document.IsSceneChanged();
 		if (!m_HasRecovery)
...
 		// The runtime has tried it before this frame, and OnSceneLoaded() did not come
 		if (!m_Opening.empty())
 			ShowMessage(std::exchange(m_Opening, "") + " cannot be loaded. The console says why.");
-		m_IsUnsaved = false;
+		m_IsUnsaved = m_IsSame = false;

 		// Questions that nobody has asked for wait until the user is done with the others (Chapter 67f)
 		CheckFile();
...
 			ImGui::EndPopup();
 		}

-		m_MayHaveChanged |= hasInput;
-		if (m_MayHaveChanged && !isBusy && ImGui::GetTime() >= m_NextCompare)
-		{
-			m_Document.Compare();
-			m_MayHaveChanged = false;
-			m_NextCompare = ImGui::GetTime() + 0.5;
-		}
+		LookForChanges(hasInput, isBusy);  // Chapter 70e
 		if (!m_HasRecovery)
 			m_Recovery.Update(ImGui::GetTime(), m_Document);
 		DrawName(theme);
```

**`m_Looks` is 2**, because of actions that happen one frame after the click. If the first look finds a step, the second one adds what has come late. If it finds nothing, the second look can still make a step.

**`OnSceneLoaded()` now has four cases:**

| The scene is new because | The history |
|---|---|
| Undo or redo | Goes on. The star compares with the saved text as before |
| The game was built again | Goes on |
| The same file was opened again | Gets a step "Loaded street" |
| Another scene was opened | Is empty |

The third case is a present. If another program has changed the file and you choose **Load the File**, or if you open the scene again and throw your changes away, Ctrl+Z brings your version back.

The application gives the selection to `SceneFiles`:

**Update `Editor/src/EditorApp.h`:**

```diff
 		Layouts m_Layouts;
 		unsigned int m_Hook = 0;

-		SceneFiles m_SceneFiles;  // Chapter 67e
+		Selection m_Selection;  // All panels share it (Chapter 69)
+		SceneFiles m_SceneFiles{ m_Selection };  // Chapter 67e
 		bool m_IsSameScene = false;  // It comes again after a new build of the game (Chapter 67f)

-		// Chapter 69. All panels share the selection
-		Selection m_Selection;
-		HierarchyPanel m_Hierarchy;
+		HierarchyPanel m_Hierarchy;  // Chapter 69
 		EntityCommands m_Entities{ m_Selection, m_Hierarchy, m_Viewport, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
 		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); },  // Chapter 70
 			[this](const ChangeLine& change, entt::entity copy) { m_Entities.Apply(change, copy); } };  // Chapter 70b
 		void SelectEntity(entt::entity entity);
+		unsigned int m_TypedField = 0;

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff

 #include <imgui.h>
 #include <imgui_internal.h>  // DockBuilder
+
+#include <utility>

 namespace Editor
 {
...

 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
 	{
-		if (!m_IsSameScene)
+		if (!m_IsSameScene && !m_SceneFiles.GetHistory().IsRestoring())  // Chapter 70e
 			m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
 		m_SceneFiles.OnSceneLoaded();
 		m_Selection.Update(scene);  // The entities are new, also if it is the same scene (Chapter 69)
...
 		bool hasInput = false;
 		for (const ImGuiInputEvent& event : ImGui::GetCurrentContext()->InputEventsTrail)
 			hasInput |= event.Type == ImGuiInputEventType_MouseButton || event.Type == ImGuiInputEventType_Key;
+
+		// Tab goes to the next text field at once. The value of the last one is there now, and is a step (Chapter 70e)
+		const ImGuiID typed = ImGui::GetActiveID() == ImGui::GetCurrentContext()->InputTextState.ID ? ImGui::GetActiveID() : 0;
+		const ImGuiID last = std::exchange(m_TypedField, typed);
+		if (last && typed && typed != last)
+			isWidgetActive = false;
 		m_SceneFiles.Draw(m_Appearance.GetTheme(), hasInput, isWidgetActive || VizEngine::Input::IsCursorCaptured());
 		m_Viewport.SetScenePath(Engine::Get().GetSceneRuntime().GetScenePath());  // Save As changes it
 	}
```

**The camera of the viewport stays**, as after a new build of the game (**Chapter 67f**). Otherwise a scene without a file would throw you back to its camera with each Ctrl+Z.

**Tab is a special case.** If you type a position with Tab between X, Y and Z, one text field follows another, and there is always an active one. All three would be one step. So the change from one text field to another counts as an end.

The last change is in the engine:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 			scene.SetMissingCamera(*id);
 		else
 			VP_CORE_WARN("{}: the scene has no camera", name);
-
-		VP_CORE_INFO("Loaded {} entities from {}", created.size(), name);
 	}

 	// Both first look at the text. If something is wrong there, the scene stays as it is
...
 		json root;
 		if (!ReadRoot(file, root)) return false;
 		ReadScene(root, Paths::ToUtf8(file), scene);
+		VP_CORE_INFO("Loaded {} entities from {}", root["Entities"].size(), Paths::ToUtf8(file));  // Not for a text: undo reads one each time (Chapter 70e)
 		return true;
 	}

```

If you hold Ctrl+Z, the console would say "Loaded 38 entities from street.scene" twenty times per second. And it would not be true, because nobody has read this file.

---

## Step 6: Actions That Write Files

Only `EntityCommands` writes prefab files. It has to say so before:

**Update `Editor/src/EntityCommands.h`:**

```diff

 #include "Commands.h"
 #include "Core/CopyChanges.h"
+#include "Core/History.h"
 #include "Core/SceneEditing.h"
 #include "Core/Selection.h"
 #include "Core/Theme.h"
...
 		EditingOptions Options;

 		/** @param showFault Tells the user why something is impossible */
-		EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, std::function<void(const std::string&)> showFault);
+		EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, History& history,
+			std::function<void(const std::string&)> showFault);

 		void AddCommands(std::vector<Command>& commands);
 		void DescribeOptions(VizEngine::FieldFile& file);
...
 		Selection& m_Selection;
 		HierarchyPanel& m_Hierarchy;
 		const ViewportPanel& m_Viewport;
+		History& m_History;  // Chapter 70e
 		std::function<void(const std::string&)> m_ShowFault;

 		bool m_IsBelow = false;        // Create below the main entity
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 #include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Core/SceneRuntime.h>
 #include <VizEngine/Engine.h>
+#include <VizEngine/Log.h>

 #include <utility>

...
 {
 	static VizEngine::Scene& GetScene() { return VizEngine::Engine::Get().GetSceneRuntime().GetScene(); }

-	EntityCommands::EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, std::function<void(const std::string&)> showFault)
-		: m_Selection(selection), m_Hierarchy(hierarchy), m_Viewport(viewport), m_ShowFault(std::move(showFault))
+	EntityCommands::EntityCommands(Selection& selection, HierarchyPanel& hierarchy, const ViewportPanel& viewport, History& history,
+		std::function<void(const std::string&)> showFault)
+		: m_Selection(selection), m_Hierarchy(hierarchy), m_Viewport(viewport), m_History(history), m_ShowFault(std::move(showFault))
 	{
 	}

...
 	{
 		if (m_IsCut)
 			Copy();
-		const entt::entity next = DeleteEntities(GetScene(), m_Selection.GetOutermost(GetScene()));
+		const std::vector<entt::entity> entities = m_Selection.GetOutermost(GetScene());
+		if (const Loss loss = CountLoss(GetScene(), entities); !Options.AskBeforeDelete && (loss.References > 0 || loss.HasActiveCamera))
+			VP_WARN("Deleted {} entities. References of others that are empty now: {}{}", loss.Entities, loss.References,
+				loss.HasActiveCamera ? ". The scene has no camera any more" : "");  // Chapter 70e
+		const entt::entity next = DeleteEntities(GetScene(), entities);

 		// Nothing that the user cannot see, because the next Delete would hit it
 		const bool isVisible = next != entt::null && m_Hierarchy.HasLine(GetScene(), next);
...
 			for (const std::string& value : values)
 				ImGui::BulletText("%s", value.c_str());
 		}
-		ImGui::TextColored(ImVec4(theme.Warning.x, theme.Warning.y, theme.Warning.z, 1.0f), "This overwrites the file and cannot be undone.");
+		ImGui::TextColored(ImVec4(theme.Warning.x, theme.Warning.y, theme.Warning.z, 1.0f), "This overwrites the file.");
 		ImGui::Spacing();

 		const bool isDone = ImGui::Button(isAdding ? "Add" : "Apply") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());
 		ImGui::SetItemDefaultFocus();
 		ImGui::SameLine();
 		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
+		if (isDone)
+			m_History.WillWrite(path);  // Chapter 70e
 		if (isDone && !(isAdding ? VizEngine::AddToPrefab(scene, added, root) : VizEngine::ApplyToPrefab(scene, root, m_WithRootValues)))
 			m_ShowFault("The prefab was not written. The console says why.");
 		else if (isDone && isAdding)
...
 	{
 		VizEngine::Scene& scene = GetScene();
 		const entt::entity entity = scene.Find(m_ValueEntity), copy = scene.Find(m_ValueCopy);
+		m_History.WillWrite(VizEngine::GetPrefabPath(scene, copy));  // Chapter 70e
 		const bool isDone = !m_Value.empty() ? VizEngine::ApplyValue(scene, entity, copy, m_Value) : VizEngine::ApplyRemoval(scene, copy, m_GonePart);
 		if (!isDone)
 			m_ShowFault("The prefab was not written. The console says why.");
...
 				ImGui::TextColored(warning, "%s has its own value for this, so nothing changes there.", other.c_str());
 		}
 		ImGui::Text("Other copies in this scene that follow: %d", CountOthers(scene, path));
-		ImGui::TextColored(warning, "This changes the file and cannot be undone.");
+		ImGui::TextColored(warning, "This changes the file.");
 		ImGui::Spacing();

 		bool isQuiet = !Options.AskBeforeApply;
...
 		ImGui::SameLine();
 		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
 		const entt::entity entity = GetScene().Find(m_NewPrefab);
+		if (isDone)
+			m_History.WillWrite(m_Place.GetPath());  // Chapter 70e
 		if (isDone && !VizEngine::SaveAsPrefab(GetScene(), entity, m_Place.GetPath()))
 			m_ShowFault("The prefab was not written. The console says why.");
 		if (isDone || isCancelled || entity == entt::null)
...
 			ImGui::TextColored(warning, "Other entities refer to them. %d of these references will be empty.", loss.References);
 		if (loss.HasActiveCamera)
 			ImGui::TextColored(warning, "The camera of the scene is among them. Without one, the game shows nothing.");
-		if (!m_IsCut)
-			ImGui::TextDisabled("This cannot be undone.");
 		ImGui::Spacing();

 		bool isQuiet = !Options.AskBeforeDelete;
```

**Update `Editor/src/EditorApp.h`:**

```diff
 		bool m_IsSameScene = false;  // It comes again after a new build of the game (Chapter 67f)

 		HierarchyPanel m_Hierarchy;  // Chapter 69
-		EntityCommands m_Entities{ m_Selection, m_Hierarchy, m_Viewport, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
+		EntityCommands m_Entities{ m_Selection, m_Hierarchy, m_Viewport, m_SceneFiles.GetHistory(), [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
 		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); },  // Chapter 70
 			[this](const ChangeLine& change, entt::entity copy) { m_Entities.Apply(change, copy); } };  // Chapter 70b
 		void SelectEntity(entt::entity entity);
```

If the writing fails, the file has the same text afterwards, and there is nothing to undo. So nobody has to take the announcement back.

**The questions before deleting are off now.** They were there because there was no way back. A question that is always answered with yes only costs time. Whoever wants it can switch it on in the preferences:

**Update `Editor/src/Core/SceneEditing.h`:**

```diff

 	struct EditingOptions
 	{
-		bool AskBeforeDelete = true;
+		bool AskBeforeDelete = false;  // There is a way back (Chapter 70e)
 		bool AskBeforeApply = true;  // Only one value (Chapter 70b). A whole copy always asks
 		bool NumberCopies = true;   // Duck, Duck 2, Duck 3
 		bool CreateInView = true;   // In front of the camera of the editor. Otherwise at the origin
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 			ImGui::Text("Remove %s from \"%s\"?", ToWords(m_Removed).c_str(), GetName(scene, m_Shown.front()).c_str());
 		else
 			ImGui::Text("Remove %s from %zu entities?", ToWords(m_Removed).c_str(), m_Shown.size());
-		ImGui::TextDisabled("This cannot be undone.");
 		ImGui::Spacing();
 		bool isQuiet = !editing.AskBeforeDelete;
 		if (ImGui::Checkbox("Do not ask again", &isQuiet))
```

One thing from the question is still important. If other entities point to what you delete, or if it is the camera of the scene, you may not notice it. The console says that now.

The question before **Apply** stays. This action changes a file, and with it other scenes.

> **Note:** If you have changed an option of the group **Editing** before, your preferences file contains the old value for **Ask Before Deleting**. Then you still get the question. Switch it off once.

---

## Step 7: The Panel

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Panels/FilePlace.h
     src/Panels/HierarchyPanel.cpp
     src/Panels/HierarchyPanel.h
+    src/Panels/HistoryPanel.cpp
+    src/Panels/HistoryPanel.h
     src/Panels/InspectorPanel.cpp
     src/Panels/InspectorPanel.h
     src/Panels/Picker.cpp
```

**Create `Editor/src/Panels/HistoryPanel.h`:**

```cpp
// Editor/src/Panels/HistoryPanel.h
// Chapter 70e: Undo System — all steps as a list. A click goes there.

#pragma once

#include "SceneFiles.h"

namespace Editor
{
	class HistoryPanel
	{
	public:
		static constexpr const char* Name = "History";

		void Draw(bool& isOpen, SceneFiles& files);

	private:
		void DrawLine(SceneFiles& files, size_t count);

		size_t m_Shown = 0;  // The current step of the last frame. The list scrolls when it changes
	};
}
```

**Create `Editor/src/Panels/HistoryPanel.cpp`:**

```cpp
// Editor/src/Panels/HistoryPanel.cpp

#include "HistoryPanel.h"
#include "Icons.h"

#include <VizEngine/Engine.h>
#include <VizEngine/GUI/Inspector.h>

#include <imgui.h>

#include <utility>

namespace Editor
{
	void HistoryPanel::Draw(bool& isOpen, SceneFiles& files)
	{
		if (!isOpen) return;
		if (!ImGui::Begin(Name, &isOpen))
		{
			ImGui::End();
			return;
		}
		const History& history = files.GetHistory();
		const size_t count = history.GetSteps().size();
		const float bottom = ImGui::GetFrameHeightWithSpacing();
		if (ImGui::BeginChild("Steps", ImVec2(0.0f, -bottom)))
		{
			// Line 0 is the scene as it was opened
			for (size_t i = 0; i <= count; i++)
				DrawLine(files, history.Options.NewestFirst ? count - i : i);
		}
		ImGui::EndChild();

		const size_t bytes = history.GetBytes();
		ImGui::AlignTextToFramePadding();
		ImGui::TextDisabled("%zu of %zu steps, %zu KB", history.GetDone(), count, (bytes + 1023) / 1024);
		ImGui::SameLine(ImGui::GetContentRegionMax().x - ImGui::GetFrameHeight());
		if (ImGui::Button(Icons::Options, ImVec2(ImGui::GetFrameHeight(), 0.0f)))
			ImGui::OpenPopup("Options");
		ImGui::SetItemTooltip("Options, also in the preferences");
		if (ImGui::BeginPopup("Options"))
		{
			VizEngine::FieldFile fields{ std::filesystem::path() };  // Only for the names, as in the hierarchy
			files.GetHistory().DescribeOptions(fields);
			for (const VizEngine::ComponentField& field : fields.GetGroups()[0].Type.Fields)
			{
				ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
				VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(&files.GetHistory().Options));
			}
			ImGui::EndPopup();
		}
		ImGui::End();
	}

	void HistoryPanel::DrawLine(SceneFiles& files, size_t count)
	{
		const History& history = files.GetHistory();
		const HistoryStep* step = count > 0 ? &history.GetSteps()[count - 1] : nullptr;
		const bool isCurrent = count == history.GetDone();
		std::string text = step ? step->Name : "Opened " + files.GetSceneName();
		if (step && history.Options.ShowTime) text = step->Time + "  " + text;

		// What was undone is gray, but a click brings it back
		ImGui::PushID(static_cast<int>(count));
		ImGui::PushStyleColor(ImGuiCol_Text, ImGui::GetStyleColorVec4(count > history.GetDone() ? ImGuiCol_TextDisabled : ImGuiCol_Text));
		if (ImGui::Selectable(text.c_str(), isCurrent))
			files.GoTo(count);
		ImGui::PopStyleColor();
		if (isCurrent && std::exchange(m_Shown, count) != count)
			ImGui::SetScrollHereY();
		ImGui::PopID();
	}
}
```

**The first line is no step.** It is the scene before the first one, so there is always one line more than steps.

The panel needs a place in the layout:

**Update `Editor/src/Core/Layout.h`:**

```diff
 		bool Console = true;
 		bool Hierarchy = true;  // Chapter 69
 		bool Inspector = true;  // Chapter 70
+		bool History = true;    // Chapter 70e
 	};

 	struct Layout
```

**Update `Editor/src/Core/Layout.cpp`:**

```diff
 			.Field("Viewport", &OpenPanels::Viewport)
 			.Field("Console", &OpenPanels::Console)
 			.Field("Hierarchy", &OpenPanels::Hierarchy)
-			.Field("Inspector", &OpenPanels::Inspector);
+			.Field("Inspector", &OpenPanels::Inspector)
+			.Field("History", &OpenPanels::History);
 	}

 	static void DescribeLayout(VizEngine::FieldFile& file, Layout& layout)
...
 	bool ReadLayout(const std::filesystem::path& file, Layout& layout)
 	{
 		Layout read;
-		read.Open = { false, false, false, false };
+		read.Open = { false, false, false, false, false };
 		VizEngine::FieldFile fields(file);
 		DescribeLayout(fields, read);
 		if (!fields.Read() || read.Places.empty()) return false;
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Layouts.h"
 #include "Panels/ConsolePanel.h"
 #include "Panels/HierarchyPanel.h"
+#include "Panels/HistoryPanel.h"
 #include "Panels/InspectorPanel.h"
 #include "Panels/PreferencesPanel.h"
 #include "Panels/ViewportPanel.h"
...
 		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); },  // Chapter 70
 			[this](const ChangeLine& change, entt::entity copy) { m_Entities.Apply(change, copy); } };  // Chapter 70b
 		void SelectEntity(entt::entity entity);
+		HistoryPanel m_History;  // Chapter 70e
 		unsigned int m_TypedField = 0;

 		OpenPanels m_Open;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		addSwitch("Window", InspectorPanel::Name, "", m_Open.Inspector);
 		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
 		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
+		addSwitch("Window", HistoryPanel::Name, "", m_Open.History);
 		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
 	}

...
 		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console, m_Appearance);
+		m_History.Draw(m_Open.History, m_SceneFiles);

 		m_Rendering.Read(Engine::Get().GetSettings());
 		m_Preferences.Draw(m_ShowPreferences, m_File, m_Appearance.GetTheme());
...
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

-	// If the layout is older than the panel, it gets a place next to the viewport (Chapter 69)
-	static void PlaceNewPanel(ImGuiID space, const char* name, ImGuiDir side)
+	// If the layout is older than the panel, it gets a place next to the viewport (Chapter 69) or to another panel (Chapter 70e)
+	static void PlaceNewPanel(ImGuiID space, const char* name, const char* neighbor, ImGuiDir side)
 	{
 		if (ImGui::FindWindowSettingsByID(ImHashStr(name))) return;
-		const ImGuiWindowSettings* viewport = ImGui::FindWindowSettingsByID(ImHashStr(ViewportPanel::Name));
-		const ImGuiDockNode* node = viewport ? ImGui::DockBuilderGetNode(viewport->DockId) : nullptr;
+		const ImGuiWindowSettings* settings = ImGui::FindWindowSettingsByID(ImHashStr(neighbor));
+		const ImGuiDockNode* node = settings ? ImGui::DockBuilderGetNode(settings->DockId) : nullptr;
 		if (!node) return;
 		ImGui::DockBuilderSetNodeSize(node->ID, node->SizeRef);  // The one in the file. It has no other before the first frame
 		ImGuiID place = 0, rest = 0;
-		ImGui::DockBuilderSplitNode(viewport->DockId, side, 0.25f, &place, &rest);
+		ImGui::DockBuilderSplitNode(settings->DockId, side, 0.25f, &place, &rest);
 		ImGui::DockBuilderDockWindow(name, place);
 		ImGui::DockBuilderFinish(space);
 	}
...
 			ImGui::DockBuilderRemoveNode(space);
 			ImGui::DockBuilderAddNode(space, ImGuiDockNodeFlags_DockSpace);
 			ImGui::DockBuilderSetNodeSize(space, ImGui::GetMainViewport()->WorkSize);
-			ImGuiID bottom = 0, left = 0, right = 0, rest = 0;
+			ImGuiID bottom = 0, left = 0, right = 0, history = 0, rest = 0;
 			ImGui::DockBuilderSplitNode(space, ImGuiDir_Right, 0.25f, &right, &rest);
 			ImGui::DockBuilderSplitNode(rest, ImGuiDir_Down, 0.25f, &bottom, &rest);
 			ImGui::DockBuilderSplitNode(rest, ImGuiDir_Left, 0.3f, &left, &rest);
+			ImGui::DockBuilderSplitNode(bottom, ImGuiDir_Right, 0.25f, &history, &bottom);
 			ImGui::DockBuilderDockWindow(HierarchyPanel::Name, left);
 			ImGui::DockBuilderDockWindow(InspectorPanel::Name, right);
 			ImGui::DockBuilderDockWindow(ViewportPanel::Name, rest);
 			ImGui::DockBuilderDockWindow(ConsolePanel::Name, bottom);
+			ImGui::DockBuilderDockWindow(HistoryPanel::Name, history);
 			ImGui::DockBuilderFinish(space);
 		}
 		else
 		{
-			PlaceNewPanel(space, HierarchyPanel::Name, ImGuiDir_Left);
-			PlaceNewPanel(space, InspectorPanel::Name, ImGuiDir_Right);
+			PlaceNewPanel(space, HierarchyPanel::Name, ViewportPanel::Name, ImGuiDir_Left);
+			PlaceNewPanel(space, InspectorPanel::Name, ViewportPanel::Name, ImGuiDir_Right);
+			PlaceNewPanel(space, HistoryPanel::Name, ConsolePanel::Name, ImGuiDir_Right);
 		}
 		ImGui::DockSpaceOverViewport(space);
 	}
```

**`PlaceNewPanel()`** gave a new panel some space of the viewport (**Chapter 69**). A list of steps does not need the height of the viewport, so now we can say which neighbor gives the space. For the history, it is the console.

---

## Step 8: Tests

**Update `Tests/CMakeLists.txt`:**

```diff
     src/InspectorTests.cpp
     src/MaterialEditingTests.cpp
     src/ListFieldTests.cpp
+    src/HistoryTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/HistoryTests.cpp`:**

```cpp
// Tests/src/HistoryTests.cpp
// Chapter 70e: Undo System — each kind of action back and forward, and what other programs do in between.
// Meshes and textures need OpenGL, so there are none here.

#include <doctest.h>

#include <Core/History.h>
#include <Core/SceneDocument.h>
#include <Core/SceneEditing.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Material.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iterator>
#include <random>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

// A bench, a lamp with a bulb, and two copies of a prefab with a material inside. A box has a material file
struct HistoryFixture
{
	static constexpr const char* Brick = "assets/brick.material";
	static constexpr const char* Post = "assets/post.prefab";

	fs::path Folder = fs::temp_directory_path() / "VizPsycheHistoryTests";
	SceneRuntime Runtime;
	Scene& TestScene = Runtime.GetScene();
	entt::registry& Registry = TestScene.GetRegistry();
	SceneDocument Document{ Runtime };
	Selection Selected;
	Editor::History History{ Runtime };

	HistoryFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "resources/shaders");
		fs::create_directories(Folder / "assets");
		std::ofstream(Folder / "Test.vizproject") << R"({ "name": "VizPsyche Tests", "assets": "assets" })";
		std::ofstream(Folder / "Test.paths.json") << R"({ "engine": "resources", "project": "Test.vizproject" })";
		REQUIRE(Paths::Init(Folder / "Test.paths.json") == "");
		std::ofstream(Folder / Brick) << R"({ "roughness": 0.75 })";

		Add("Bench");
		const entt::entity lamp = Add("Lamp");
		const entt::entity bulb = Add("Bulb", lamp);
		Registry.emplace<PointLight>(bulb).Range = 8.0f;
		Registry.emplace<MeshRenderer>(Add("Box")).Surface = Assets::GetMaterial(Brick);
		Registry.emplace<MeshRenderer>(Add("Own")).Surface = MakeMaterial("Mine");
		const entt::entity post = Add("Post");
		Registry.emplace<MeshRenderer>(Add("Sign", post)).Surface = MakeMaterial("Tin");
		REQUIRE(SaveAsPrefab(TestScene, post, Post));
		Registry.get<Name>(AddPrefab(TestScene, Post)).Value = "Post 2";
		REQUIRE(Document.Save("assets/a.scene"));
		History.Clear(GetText());
	}
	~HistoryFixture()
	{
		Registry.clear();
		Assets::Clear();
		fs::remove_all(Folder);
	}

	static std::shared_ptr<Material> MakeMaterial(const std::string& name)
	{
		auto material = std::make_shared<Material>(glm::vec4(1.0f), 0.0f, 0.5f);
		material->Name = name;
		return material;
	}
	entt::entity Add(const std::string& name, entt::entity parent = entt::null)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity);
		if (parent != entt::null) TestScene.SetParent(entity, parent, false);
		return entity;
	}
	entt::entity Get(const std::string& name)
	{
		for (const auto [entity, each] : Registry.view<Name>().each())
			if (each.Value == name) return entity;
		FAIL("No entity " << name);
		return entt::null;
	}
	Material& GetMaterial(const std::string& name) { return *Registry.get<MeshRenderer>(Get(name)).Surface; }
	std::string GetText() { return WriteSceneText(TestScene); }

	// Everything that a step can change
	struct State
	{
		std::string Scene;
		std::map<std::string, std::string> Materials;
		std::string File;
		bool operator==(const State&) const = default;
	};
	State GetState() { return { GetText(), { { Brick, Assets::GetMaterialTexts()[Brick] }, { Post, Assets::GetMaterialTexts()[Post] } }, ReadPrefabFile(Post) }; }

	bool Do(const std::function<void()>& action)
	{
		action();
		UpdatePrefabs(TestScene);
		return History.Look(GetText(), Selected, true);
	}
	// What the engine and SceneFiles do
	void Go(size_t count)
	{
		History.GoTo(count);
		if (!Runtime.LoadWantedScene()) return;
		Document.Compare();
		History.OnSceneRestored(Document.GetText(), Selected);
		Assets::RemoveUnused();
	}
	const std::string& GetLast() { return History.GetSteps().back().Name; }
};

TEST_CASE("A step stores only the part of the text that is different")
{
	const auto check = [](const std::string& before, const std::string& after, size_t begin, const std::string& old, const std::string& now)
	{
		const TextChange change = FindChange(before, after);
		CHECK(change.Begin == begin);
		CHECK(change.Before == old);
		CHECK(change.After == now);
	};
	check("Range: 8", "Range: 12", 7, "8", "12");
	check("aaa", "aaaa", 3, "", "a");  // The two ends must not overlap
	check("abab", "ab", 2, "ab", "");
	check("same", "same", 4, "", "");
	check("", "new", 0, "", "new");
}

TEST_CASE_FIXTURE(HistoryFixture, "Every kind of action has a name, and goes back and forward")
{
	const EditingOptions options;
	const std::vector<std::pair<std::string, std::function<void()>>> actions = {
		{ "Range of Bulb", [&] { Registry.get<PointLight>(Get("Bulb")).Range = 12.0f; } },
		{ "Point Light of Bulb", [&] { auto& light = Registry.get<PointLight>(Get("Bulb")); light.Range = 5.0f; light.Diffuse = glm::vec3(2.0f); } },
		{ "Moved Bench", [&] { Registry.get<Transform>(Get("Bench")).Position.x = 3.0f; } },
		{ "Rotated Bench", [&] { Registry.get<Transform>(Get("Bench")).Rotation.y = 0.5f; } },
		{ "Scaled 2 entities", [&] { for (const char* name : { "Bench", "Lamp" }) Registry.get<Transform>(Get(name)).Scale.x = 2.0f; } },
		{ "Renamed Seat", [&] { RenameEntity(TestScene, Get("Bench"), "Seat"); } },
		{ "Switched off Lamp", [&] { Registry.emplace<Disabled>(Get("Lamp")); } },
		{ "Switched on Lamp", [&] { Registry.remove<Disabled>(Get("Lamp")); } },
		{ "Added Point Light to Seat", [&] { Registry.emplace<PointLight>(Get("Seat")); } },
		{ "Removed Point Light from Seat", [&] { Registry.remove<PointLight>(Get("Seat")); } },
		{ "Moved Seat in the tree", [&] { MoveEntities(TestScene, { Get("Seat") }, Get("Lamp"), entt::null, true); } },
		{ "Moved Lamp in the tree", [&] { MoveEntities(TestScene, { Get("Lamp") }, entt::null, entt::null, true); } },
		{ "Created Lamp 2", [&] { DuplicateEntities(TestScene, { Get("Lamp") }, options); } },
		{ "Created 2 entities", [&] { DuplicateEntities(TestScene, { Get("Lamp"), Get("Box") }, options); } },
		{ "Created Group", [&] { GroupEntities(TestScene, { Get("Lamp"), Get("Box") }, options); } },
		{ "Deleted Lamp 2", [&] { DeleteEntities(TestScene, { Get("Lamp 2") }); } },
		{ "Roughness of brick", [&] { GetMaterial("Box").Roughness = 0.1f; } },
		{ "Metallic of Mine", [&] { GetMaterial("Own").Metallic = 1.0f; } },
		{ "Base Color of Tin", [&] { GetMaterial("Sign").BaseColor.r = 0.2f; } },
		{ "Deleted Sign", [&] { DeleteEntities(TestScene, { TestScene.GetChildren(Get("Post")).front() }); } },
		{ "Created Sign", [&] { RevertPrefab(TestScene, Get("Post")); } },
		{ "Moved Sign", [&] { Registry.get<Transform>(TestScene.GetChildren(Get("Post")).front()).Position.y = 4.0f; } },
		{ "Unpacked Post 2", [&] { UnpackPrefab(TestScene, Get("Post 2")); } },
		{ "Applied to post.prefab", [&] { History.WillWrite(Post); ApplyToPrefab(TestScene, Get("Post")); } },
	};

	std::vector<State> states = { GetState() };
	for (const auto& [name, action] : actions)
	{
		CAPTURE(name);
		CHECK(Do(action));
		CHECK(GetLast() == name);
		states.push_back(GetState());
	}
	REQUIRE(History.GetSteps().size() == actions.size());

	// One by one, and then in one jump
	for (size_t i = actions.size(); i > 0; i--)
	{
		CAPTURE(actions[i - 1].first);
		Go(i - 1);
		CHECK(GetState() == states[i - 1]);
	}
	CHECK_FALSE((Document.Compare(), Document.IsChanged()));  // The star is gone
	for (size_t i = 1; i <= actions.size(); i++)
	{
		CAPTURE(actions[i - 1].first);
		Go(i);
		CHECK(GetState() == states[i]);
	}
	Go(0);
	CHECK(GetState() == states.front());
	Go(actions.size());
	CHECK(GetState() == states.back());
	CHECK(History.GetBytes() < 100000);
}

TEST_CASE_FIXTURE(HistoryFixture, "The scene and the selection are what they were, whatever way leads there")
{
	std::mt19937 random(70);
	const auto pick = [&](size_t count) { return std::uniform_int_distribution<size_t>(0, count - 1)(random); };
	std::vector<State> states = { GetState() };
	size_t done = 0, longest = 0;
	for (int i = 0; i < 300; i++)
	{
		CAPTURE(i);
		std::vector<entt::entity> entities;
		for (entt::entity root : TestScene.GetRoots()) entities.push_back(root);
		const entt::entity entity = entities[pick(entities.size())];
		Selected.Clear();
		Selected.Add(TestScene.GetID(entity));
		History.Look(GetText(), Selected, false);  // The click that selects it
		const size_t kind = pick(7);
		const float number = static_cast<float>(i) + 1.0f;
		const bool isNew = kind < 6 && Do([&]
		{
			if (kind == 0) DuplicateEntities(TestScene, { entity }, {});
			else if (kind == 1 && entities.size() > 3) DeleteEntities(TestScene, { entity });
			else if (kind == 2) Registry.get<Transform>(entity).Position.x = number;
			else if (kind == 3) Assets::GetMaterial(Brick)->Roughness = 1.0f / number;
			else if (kind == 4 && entity != entities.front()) MoveEntities(TestScene, { entity }, entt::null, entities.front(), true);
			else if (kind == 5) Registry.get<Name>(entity).Value = "Name " + std::to_string(i);
		});
		if (isNew)
		{
			states.resize(++done);
			states.push_back(GetState());
		}
		else if (kind >= 6)
		{
			done = pick(states.size());
			Go(done);
		}
		longest = std::max(longest, states.size());
		REQUIRE(History.GetDone() == done);
		REQUIRE(History.GetSteps().size() == states.size() - 1);
		REQUIRE(GetState().Scene == states[done].Scene);
	}
	CHECK(longest > 8);
}

TEST_CASE_FIXTURE(HistoryFixture, "Each step brings its selection back")
{
	const UUID bench = TestScene.GetID(Get("Bench")), lamp = TestScene.GetID(Get("Lamp"));
	Selected.Add(bench);
	CHECK_FALSE(Do([] {}));  // Selecting is no step
	Do([&]
	{
		DeleteEntities(TestScene, { Get("Bench") });
		Selected.Clear();
		Selected.Add(lamp);
	});
	Go(0);
	CHECK(Selected.Contains(bench));
	CHECK_FALSE(Selected.Contains(lamp));
	Go(1);
	CHECK(Selected.Contains(lamp));
	CHECK(Selected.GetCount() == 1);
}

TEST_CASE_FIXTURE(HistoryFixture, "A change without an action belongs to the last step")
{
	const auto move = [&](float x) { Registry.get<Transform>(Get("Bench")).Position.x = x; };
	const std::string first = GetText();
	Do([&] { move(1.0f); });
	move(2.0f);
	CHECK_FALSE(History.Look(GetText(), Selected, false));
	CHECK(History.GetSteps().size() == 1);
	const std::string last = GetText();
	Go(0);
	CHECK(GetText() == first);

	// There is no such step after going back. Then it comes with the next one
	move(5.0f);
	CHECK_FALSE(History.Look(GetText(), Selected, false));
	Go(1);
	CHECK(GetText() == last);
}

TEST_CASE_FIXTURE(HistoryFixture, "A new action replaces what was undone, and the oldest steps are forgotten")
{
	History.Options.MaxSteps = 3;
	std::vector<std::string> texts = { GetText() };
	for (int i = 1; i <= 5; i++)
	{
		Do([&] { Registry.get<Transform>(Get("Bench")).Position.x = static_cast<float>(i); });
		texts.push_back(GetText());
	}
	CHECK(History.GetSteps().size() == 3);
	Go(0);
	CHECK(GetText() == texts[2]);
	Go(1);
	Do([&] { RenameEntity(TestScene, Get("Bench"), "Seat"); });
	CHECK(History.GetSteps().size() == 2);
	CHECK(History.GetDone() == 2);
	Go(1);
	CHECK(GetText() == texts[3]);
}

TEST_CASE_FIXTURE(HistoryFixture, "Saving is no step, and going back does not touch what is saved")
{
	Do([&] { GetMaterial("Box").Roughness = 0.1f; });
	Do([&] { GetMaterial("Sign").Roughness = 0.2f; });
	REQUIRE(Document.Save("assets/a.scene"));
	CHECK_FALSE(Do([] {}));
	const std::string file = ReadPrefabFile(Brick);  // It reads any text
	Go(0);
	CHECK(GetMaterial("Box").Roughness == doctest::Approx(0.75f));
	CHECK(GetMaterial("Sign").Roughness == doctest::Approx(0.5f));
	CHECK(ReadPrefabFile(Brick) == file);
	CHECK(Document.IsChanged());
	Go(2);
	CHECK_FALSE(Document.IsChanged());
}

TEST_CASE_FIXTURE(HistoryFixture, "A prefab file goes back, but materials and other programs keep what is theirs")
{
	const auto getSign = [&] { return TestScene.GetChildren(Get("Post 2")).front(); };
	const auto apply = [&]
	{
		Registry.get<Transform>(TestScene.GetChildren(Get("Post")).front()).Position.y = 4.0f;
		History.WillWrite(Post);
		REQUIRE(ApplyToPrefab(TestScene, Get("Post")));
	};
	const std::string old = ReadPrefabFile(Post);
	REQUIRE(Do(apply));
	const std::string applied = ReadPrefabFile(Post);
	CHECK(old != applied);
	CHECK(Registry.get<Transform>(getSign()).Position.y == doctest::Approx(4.0f));

	SUBCASE("Back and forward")
	{
		Go(0);
		CHECK(ReadPrefabFile(Post) == old);
		CHECK(Registry.get<Transform>(getSign()).Position.y == doctest::Approx(0.0f));
		Go(1);
		CHECK(ReadPrefabFile(Post) == applied);
		CHECK(Registry.get<Transform>(getSign()).Position.y == doctest::Approx(4.0f));
	}
	SUBCASE("A value of a material that was saved later is still there")
	{
		GetMaterial("Sign").Roughness = 0.2f;
		History.Look(GetText(), Selected, false);
		REQUIRE(Document.Save("assets/a.scene"));
		Go(0);
		CHECK(Registry.get<Transform>(getSign()).Position.y == doctest::Approx(0.0f));
		CHECK(GetMaterial("Sign").Roughness == doctest::Approx(0.2f));
		CHECK(ReadPrefabFile(Post).find("0.2") != std::string::npos);
	}
	SUBCASE("One that is not saved too")
	{
		GetMaterial("Sign").Roughness = 0.2f;
		History.Look(GetText(), Selected, false);
		Go(0);
		CHECK(GetMaterial("Sign").Roughness == doctest::Approx(0.2f));
		CHECK(Assets::GetChangedMaterials() == std::vector<std::string>{ Post });
	}
	SUBCASE("Not if somebody else has written the file")
	{
		std::string other = applied;
		other.replace(other.find("\"Sign\""), 6, "\"Flag\"");
		std::ofstream(Paths::Resolve(Post), std::ios::binary) << other;
		Go(0);
		CHECK(ReadPrefabFile(Post) == other);
	}
}

TEST_CASE_FIXTURE(HistoryFixture, "A new material in a prefab file goes away with its entity")
{
	const std::string old = ReadPrefabFile(Post);
	Do([&]
	{
		const entt::entity flag = Add("Flag", Get("Post"));
		Registry.emplace<MeshRenderer>(flag).Surface = MakeMaterial("Cloth");
		History.WillWrite(Post);
		REQUIRE(AddToPrefab(TestScene, flag));
	});
	const State added = GetState();
	CHECK(added.File.find("Cloth") != std::string::npos);
	Go(0);
	CHECK(ReadPrefabFile(Post) == old);
	Go(1);
	CHECK(GetState() == added);
}

TEST_CASE_FIXTURE(HistoryFixture, "Going back before Save as Prefab deletes the file, unless it has changed")
{
	static constexpr const char* path = "assets/own.prefab";
	const std::string first = GetText();
	Do([&] { History.WillWrite(path); REQUIRE(SaveAsPrefab(TestScene, Get("Own"), path)); });
	CHECK(GetLast() == "Saved own.prefab");
	const std::string text = GetText(), file = ReadPrefabFile(path);

	Go(0);
	CHECK(GetText() == first);
	CHECK_FALSE(fs::exists(Paths::Resolve(path)));
	Go(1);
	CHECK(GetText() == text);
	CHECK(ReadPrefabFile(path) == file);
	CHECK(IsPrefabComplete(TestScene, Get("Own")));

	std::string other = file;
	other.replace(other.find("\"Own\""), 5, "\"New\"");
	std::ofstream(Paths::Resolve(path), std::ios::binary) << other;
	Go(0);
	CHECK(GetText() == first);
	CHECK(ReadPrefabFile(path) == other);
}

TEST_CASE_FIXTURE(HistoryFixture, "The history goes on after a new build of the game that writes other texts")
{
	const auto move = [&](float x) { Registry.get<Transform>(Get("Bench")).Position.x = x; };
	Do([&] { move(1.0f); });

	// As if each lamp had a new field now
	Registry.emplace<PointLight>(Get("Lamp"));
	History.OnSceneRestored(GetText(), Selected);
	CHECK_FALSE(Do([] {}));
	CHECK(History.GetSteps().size() == 1);
	Do([&] { move(2.0f); });
	CHECK(GetLast() == "Moved Bench");
	const std::string last = GetText();

	Go(1);
	CHECK(Registry.get<Transform>(Get("Bench")).Position.x == doctest::Approx(1.0f));
	Go(0);
	CHECK(Registry.get<Transform>(Get("Bench")).Position.x == doctest::Approx(0.0f));
	Go(2);
	CHECK(GetText() == last);
}
```

**The second test case** has one line for each kind of action. If you add a new action to the editor, add a line here. It checks the name, one step back, one step forward, and the jump over all of them.

**The third one** makes 300 random actions and jumps. After each of them, the scene has to be the one that was there before, letter by letter. The random numbers always start with the same value, so a failure comes again when you look for it.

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

Open `street.scene`:

1. **Delete some houses**, and press Ctrl+Z:

   ![The street without five of its houses. On the right, the sky is where they were. The history says Deleted 5 entities](../images/70e-before.png)

   ![The same view after undo. All houses are back, and the step in the history is gray](../images/70e-undone.png)

   They are selected again too, and the star at the name of the scene is gone.
2. **Drag a number**, and look at the history. It gets one step, when you let go. Drag again, and press Escape before you let go. There is no step.
3. **Open the menu Edit:**

   ![The menu Edit. Its first two entries are Undo Roughness of cobblestones and Redo Deleted 2 entities](../images/70e-menu.png)

4. **Hold Ctrl+Z**, until the scene is as you have opened it. Then hold Ctrl+Y.
5. **Click on a step** in the middle of the list. The steps below are gray. Now change something. The gray ones are gone, because your new change does not follow from them.
6. **Apply.** This writes a file in `Sandbox/assets`, so have your work in git. Open **Right Lamp 1** in the tree, give the light **Glow** another **Diffuse**, and choose **Prefab > Apply to**. All lamps follow:

   ![All lamps of the street have a blue light. The last step in the history is Applied to street_lamp.prefab](../images/70e-apply.png)

   Press Ctrl+Z once. The file has its old contents, and only this lamp still has its own value:

   ![Only the lamp at the front left has a blue light, and the others are yellow again. The step Applied to street_lamp.prefab is gray](../images/70e-apply-undone.png)

7. **Save, and undo.** The star comes back, because the scene is not the saved one any more. Ctrl+Y removes it.

---

## What Does It Cost?

Measured with a Release build on a Ryzen 9 7950X3D, with the street (468 entities, a text of 19 KB):

| | Time |
|---|---|
| Write the scene as text, for each look | 0.8 ms |
| Compare, if nothing has changed | 0.06 ms |
| A new step, with its name | 0.3 ms |
| Undo: put the changes into the text | less than 0.01 ms, even for 200 steps at once |
| Undo: read the scene from the text | 1.6 ms |

A click needs two looks, in two frames. While you hold a widget or do nothing, there is no cost.

| | Memory |
|---|---|
| 200 steps that each move one entity | 75 KB |
| 200 copies of the whole text | 3800 KB |
| One **Apply** to the lamp, with its file before and after | about 9 KB |

---

## Limits of the Method

- **Each click looks at the whole scene.** The time grows with the number of entities. With 50,000 of them, it would be about a tenth of a second per click. Then the comparison should only look at the entities that an action has touched.
- **After undo, all entities are new.** The IDs stay, but not the `entt::entity` handles. Code of the editor that keeps handles over frames has to use IDs, as the selection does.
- **Only while the game is stopped.** If the scene changed by itself, each look would find something.
- **A material that another program has changed** gets the values of the history in memory. Its file is safe until you save.
- **A gray branch is lost** with the next change.
- **The history is gone** when you open another scene or close the editor.
- **Preferences, layouts and the camera of the editor** have no steps.
- **After 200 steps**, the oldest one is forgotten. The first line of the panel still says "Opened street", although it is a later state then.
- **Not tried:** Visual Studio, a real Windows, and a new build of the game while the history has steps. For the last one, there is only a test with texts.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| All materials jump back after Ctrl+S and Ctrl+Z | The history compares only values that are not saved | `GetMaterialTexts()` |
| Undo of **Apply** says that another program has changed the file | **Save** has written material values into it | Compare only the entities |
| The scene is broken after undo, or it cannot be read | The change was put into another text than the one that it was made from | Keep `m_Text` and `m_Seen` apart |
| One drag gives a hundred steps | The scene is compared while a widget is active | Wait for `IsAnyItemActive()` |
| X, Y and Z are one step after typing with Tab | There is an active widget all the time | A change of the active text field is an end |
| "Changed material" for entities that nobody has touched | The numbers in the list of materials have moved | Compare the materials, not the numbers |
| Redo is gone right after undo | The look after loading counts as an action | `OnSceneRestored()` first, and `m_HasAction = false` |

---

## Milestone

**Chapter 70e Complete — Undo System**

At this point, your engine has:

**Undo and redo** for each action of the editor, without a line of code in any of them.

**Steps with names**, made from what has changed.

**Prefab files with a way back**, which respects what other programs have written.

**A history panel**, where a click goes to any state of the scene.

---

## Exercises

1. **Mark the saved step.** Show in the panel which step is the one that is saved. It is not always there: it can be in a branch that is gone. *Check:* save, make two changes and undo three times. The mark stays at its line, and the star disappears when you go there.
2. **A better name.** Moving an entity in the tree says "Moved Bench in the tree". Let it say where to, such as "Moved Bench to Park". `SceneChange` needs one more text for this. *Check:* the test of all actions fails at first, because it expects the old name. Change it, and add an entity that becomes a root.
3. **Less memory.** Two actions at both ends of the scene file store everything between them. Make a text with several changes, if there are at least 1000 equal letters between them. *Check:* write a test that changes the first and the last entity of a scene with 100 entities. `GetBytes()` gets much smaller, and the random test still passes.

---

## What's Next

You can try things now, because each step has a way back. But most of these steps are numbers. To move a bench, you select it in a tree, and change its position until the picture is right. It would be easier to click on the bench.

**Chapter 71: Selecting in the Viewport** lets you select what you see.

> **Next:** [Chapter 71: Selecting in the Viewport](71_SelectingInTheViewport.md)

> **Previous:** [Chapter 70d: Lists and Prefab References](70d_ListsAndPrefabReferences.md)

> **Index:** [Table of Contents](INDEX.md)
