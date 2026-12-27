\newpage

# Chapter 60b: Editing Prefabs

In **Chapter 60**, a lamp became a file that the scene uses many times. In this chapter, the lamps in the open scene follow that file at once. You will change one lamp in the inspector and give the change to all of them, and a prefab will be able to contain other prefabs.

---

## Introduction

Start the Sandbox and add a few lamps with **Add Prefab**. Now you want a warmer light. The way from **Chapter 60** is:

1. Open `lamp.prefab` in a text editor, and find the three numbers of `Diffuse`.
2. Save the file, go back to the program, and press **Load Scene**.
3. The light is too red. Start again at 1.

You could try the color in the inspector, where you see it immediately. But the change is only in this one lamp, and it is gone after the next loading.

Why do the lamps not simply follow the file? A texture does that since **Chapter 57**. The easy answer would be: delete all lamps, and create new ones. But look at what is attached to a lamp:

- The duck has a reference to the bulb.
- The object list has the lamp selected.
- You may have put a cube below the pivot, or even the camera.

All of them hold the *handle* of an entity. If we delete the entity, the duck looks at nothing.

**This chapter's solution**: we compare what is there with what the file says now. An entity that is in both stays the same entity, and gets new values. Only what is really new is created, and only what is really gone is removed.

The idea to keep from this chapter: **update what exists instead of replacing it, and nobody who points to it notices.**

| One lamp is changed | After **Apply to Prefab** |
|---|---|
| ![The scene at night with six lamps. The lamp in front of the vase shines blue, the others warm white](../images/60b-before.png) | ![The same scene. All six lamps shine blue, and the yellow duck looks green](../images/60b-after.png) |

As in **Chapter 60**, these pictures have an **Hour** of 21, so that the lamps are easier to see. Only the light is blue. The bulb keeps its material.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Components.h**, **Scene** update | A part knows the copy that it belongs to. |
| **Prefab.h / Prefab.cpp** update | `UpdatePrefabs()`, `ApplyToPrefab()`, `RevertPrefab()`, `AddToPrefab()`, and prefabs inside of prefabs. |
| **Assets** update | A change of a prefab reaches the prefabs that contain it. |
| **ComponentFile**, **SceneFile**, **JsonFiles.h** update | Compare and write a copy that is inside another one. |
| **SandboxApp.cpp** update | One call per frame, and the buttons. |
| **PrefabEditingTests.cpp** | 39 tests. |
| **assets/prefabs/lamps.prefab** | Three lamps in one file, made of three links to `lamp.prefab`. |

We start with prefabs inside of prefabs, although the lamps do not need them yet. They change what a part *is*. All that comes after that, such as updating and applying, then works for both from the beginning.

---

## Background

### A prefab in a prefab

Think of a desk with a lamp on it. `desk.prefab` should not contain a description of a lamp. It should contain a link, as the scene does:

```mermaid
flowchart LR
    S[Scene] -->|link| D[desk.prefab]
    S -->|link| L[lamp.prefab]
    D -->|link, with its own speed| L
```

The lamp on the desk is two things at the same time. It is a *copy* of `lamp.prefab`, and it is a *part* of the desk. We call it a **nested copy**. The desk is the **outer** copy, and the lamp the **inner** one.

Who owns what? The rule from **Chapter 60** still holds, once for each level:

| | Belongs to | Its values are in |
|---|---|---|
| Root of the desk | The scene | The scene file |
| Root of the lamp on the desk | The desk | `desk.prefab` |
| Bulb of this lamp | The lamp | `lamp.prefab` |

### IDs through two levels

The ID of a part is a hash of two IDs: that of the copy, and that in the prefab file. With two levels, we do the same twice. From the inside to the outside:

$$\text{ID} = \text{hash}(\text{desk in the scene},\ \text{hash}(\text{lamp in desk.prefab},\ \text{bulb in lamp.prefab}))$$

The inner hash says which entity it is *in the file of the desk*. If the drawer of the desk has a reference to this bulb, `desk.prefab` contains exactly this inner ID.

The order matters. `hash(a, hash(b, c))` and `hash(hash(a, b), c)` are different numbers. Keep that in mind for the moment when somebody unpacks the desk.

### What does an update have to keep?

The file has changed. For each copy, there are now three versions of a value: the old file, the new file, and the entity in the scene.

| | After the update |
|---|---|
| A value of a part | As in the new file |
| A value of the root that was the same as in the old file | As in the new file |
| A value of the root that was different from the old file | Stays. It belongs to this copy |
| Entities that you have put below the copy | Stay |

For the third row, we need the old file. That is why `PrefabCopy` has a pointer to the contents that the copy was made from, and why `Assets` creates a new object after each change. Now this pays off a second time: **a copy is old if its contents are not the object that `Assets` has now.** We do not need a list of changed files, or a version number.

---

## Step 1: A Part Knows Its Copy

Until now, a part found its root by going up. That is no longer enough. Somebody could put the drawer of the desk below the lamp. Its parent is then a part of the lamp, but the drawer still belongs to the desk. So each part remembers its root:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 58d: Day and Night — the hour, the stars and the moon.
 // Chapter 59: Scene Files — the ID of an entity, and what is not saved.
 // Chapter 60: Prefabs — copies of a prefab, and the entities inside.
+// Chapter 60b: Editing Prefabs — a part knows its copy.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 		std::shared_ptr<const Prefab> Source;  // What the copy was made from. The file can be newer
 	};

-	// An entity inside a copy, below the root. It comes from the prefab file and not from the scene file
+	// An entity inside a copy, below the root. It comes from the prefab file and not from the scene file.
+	// The root of a copy inside another copy has both components (Chapter 60b)
 	struct PrefabPart
 	{
 		UUID InFile;  // Its ID in the prefab file
+		entt::entity Copy = entt::null;  // The root of the copy. The parents do not tell which one it is (Chapter 60b)
 	};

 	// Connects an entity with its parent and its children (Chapter 53).
```

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 // VizEngine/src/VizEngine/Core/JsonFiles.h
 // Chapter 59: Scene Files — what the files for components, materials and scenes have in common.
 // Chapter 60: Prefabs — the contents of a prefab, and what its file has in common with a scene file.
+// Chapter 60b: Editing Prefabs — prefabs inside of a prefab.
 // Only for the .cpp files of the engine. Applications use ComponentFile.h, Assets.h and SceneFile.h

 #pragma once
...
 namespace VizEngine
 {
 	struct Material;
+	struct PrefabPart;
 	class Scene;

 	// Keeps the order of the entries. With float instead of double, 0.3 is written as 0.3 and not as 0.30000001192092896
...
 	// False if the file is missing or makes no sense. The log says why
 	bool ReadPrefab(const std::filesystem::path& file, Prefab& prefab);

+	// The ID of a part in the scene, or in the file of a copy further out (Chapter 60b)
+	UUID GetPartID(const entt::registry& registry, const PrefabPart& part, entt::entity fileOf = entt::null);
+
 	// The root of a copy as an entry of a scene file: only what is different from the prefab (Chapter 60)
 	void WriteDifferences(json& entry, entt::registry& registry, entt::entity root, const Prefab& prefab, FileContext& context);
 	void ReadDifferences(const json& entry, entt::registry& registry, entt::entity root, const FileContext& context);
```

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Prefab.h
 // Chapter 60: Prefabs — a branch of a scene as a file, and copies that stay linked to it.
+// Chapter 60b: Editing Prefabs — copies follow their file, changes go back into it, and a prefab can contain others.

 #pragma once

...
 #include <entt/entity/entity.hpp>
 #include <memory>
 #include <string>
+#include <vector>

 namespace VizEngine
 {
...
 	 */
 	VizEngine_API void UnpackPrefab(Scene& scene, entt::entity root);

+	/** The roots of all copies that the entity belongs to, from the inside to the outside (Chapter 60b). Can start with the entity itself. */
+	VizEngine_API std::vector<entt::entity> GetPrefabCopies(const Scene& scene, entt::entity entity);
+
 	/** The file that the entity comes from. Empty for an entity of the scene. */
 	VizEngine_API std::string GetPrefabPath(const Scene& scene, entt::entity entity);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 				if (other != materials.end()) **material = other->second;
 			}
 		}
+	}
+
+	// =========================================================================
+	// Prefabs inside of prefabs (Chapter 60b)
+	// =========================================================================
+
+	UUID GetPartID(const entt::registry& registry, const PrefabPart& part, entt::entity fileOf)
+	{
+		UUID id = part.InFile;
+		for (entt::entity copy = part.Copy; copy != fileOf;)
+		{
+			const auto* outer = registry.try_get<PrefabPart>(copy);
+			if (!outer) return UUID::Combine(registry.get<Identity>(copy).ID, id);
+			id = UUID::Combine(outer->InFile, id);
+			copy = outer->Copy;
+		}
+		return id;
+	}
+
+	std::vector<entt::entity> GetPrefabCopies(const Scene& scene, entt::entity entity)
+	{
+		std::vector<entt::entity> copies;
+		for (entt::entity copy = scene.GetPrefabRoot(entity); copy != entt::null;)
+		{
+			copies.push_back(copy);
+			const auto* part = scene.GetRegistry().try_get<PrefabPart>(copy);
+			copy = part ? part->Copy : entt::null;
+		}
+		return copies;
 	}

 	bool SaveAsPrefab(Scene& scene, entt::entity entity, const std::string& path)
...
 			if (each == entity) continue;

 			UUID& partID = registry.get<Identity>(each).ID;
-			registry.emplace<PrefabPart>(each, partID);
+			registry.emplace<PrefabPart>(each, partID, entity);
 			partID = UUID::Combine(id, partID);
 		}
 		registry.emplace<PrefabCopy>(entity, prefab);
...
 		}

 		for (size_t i = 1; i < created.size(); i++)
-			registry.emplace<PrefabPart>(created[i], *ReadID(prefab->Entities[i], "ID"));
+			registry.emplace<PrefabPart>(created[i], *ReadID(prefab->Entities[i], "ID"), root);
 		registry.emplace<PrefabCopy>(root, prefab);
 		return root;
 	}
```

**`GetPartID()`** is the formula from above as a loop. It goes from the inside to the outside, and mixes in one ID at each level. It can also stop early. With `fileOf`, it returns what the part is called in the file of that copy. We will need that for writing.

**`GetPrefabCopies()`** returns the lamp and then the desk. The panel will show one line for each.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 58: Component Registry — Duplicate.
 // Chapter 59: Scene Files — entities have an ID and an order, and the scene knows its camera.
 // Chapter 60: Prefabs — GetPrefabRoot, and Duplicate copies the link.
+// Chapter 60b: Editing Prefabs — the same for copies inside of copies.

 #pragma once

...
         std::vector<entt::entity> GetChildren(entt::entity entity) const;

         // The root of the prefab copy that the entity belongs to, which can be the entity itself (Chapter 60).
+        // With copies inside of copies, it is the innermost one. See GetPrefabCopies() (Chapter 60b).
         // entt::null for an entity of the scene, also if it is below a copy
         entt::entity GetPrefabRoot(entt::entity entity) const;

```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff

 #include "Scene.h"
 #include "ComponentRegistry.h"
+#include "JsonFiles.h"
+#include "Prefab.h"
 #include <algorithm>
 #include <cmath>
 #include <map>
...
             ComponentRegistry::WarnAboutUnknown(m_Registry, original);
             // A part of a copied prefab has the ID that fits the new root (Chapter 60).
             // Parents come first, so the root is ready
-            UUID id = UUID::Create();
-            const auto* part = m_Registry.try_get<PrefabPart>(original);
-            const auto prefabRoot = copies.find(GetPrefabRoot(original));
-            const bool isPart = part && prefabRoot != copies.end();
-            if (isPart)
-                id = UUID::Combine(GetID(prefabRoot->second), part->InFile);
+            PrefabPart part;
+            if (const auto* link = m_Registry.try_get<PrefabPart>(original); link && copies.contains(link->Copy))
+            {
+                part = *link;
+                part.Copy = copies[link->Copy];
+            }
+            const bool isPart = part.Copy != entt::null;

-            const entt::entity copy = CreateWithID(id);
+            const entt::entity copy = CreateWithID(isPart ? GetPartID(m_Registry, part) : UUID::Create());
             for (const ComponentType& type : ComponentRegistry::GetAll())
             {
                 if (type.Has(m_Registry, original))
...

             // After SetParent(), which does not let a part go to another copy
             if (isPart)
-                m_Registry.emplace<PrefabPart>(copy, PrefabPart(m_Registry.get<PrefabPart>(original)));
+                m_Registry.emplace<PrefabPart>(copy, part);
             if (m_Registry.all_of<PrefabCopy>(original))
                 m_Registry.emplace<PrefabCopy>(copy, PrefabCopy(m_Registry.get<PrefabCopy>(original)));
         }
...
         }
         if (parent == GetParent(child)) return true;

-        // The next loading would bring the part back, and then it would exist twice (Chapter 60)
-        if (m_Registry.all_of<PrefabPart>(child) && (parent == entt::null || GetPrefabRoot(parent) != GetPrefabRoot(child)))
-            return false;
+        // The next loading would bring the part back, and then it would exist twice (Chapter 60).
+        // Below a copy that is inside its own copy is fine (Chapter 60b)
+        if (const auto* part = m_Registry.try_get<PrefabPart>(child))
+        {
+            const std::vector<entt::entity> copies = GetPrefabCopies(*this, parent);
+            if (std::find(copies.begin(), copies.end(), part->Copy) == copies.end()) return false;
+        }

         const glm::mat4 world = ComputeWorldMatrix(child);

...

     entt::entity Scene::GetPrefabRoot(entt::entity entity) const
     {
-        while (entity != entt::null && !m_Registry.all_of<PrefabCopy>(entity))
-            entity = m_Registry.all_of<PrefabPart>(entity) ? GetParent(entity) : entt::null;
-        return entity;
+        if (entity == entt::null || m_Registry.all_of<PrefabCopy>(entity)) return entity;
+        const auto* part = m_Registry.try_get<PrefabPart>(entity);
+        return part && m_Registry.valid(part->Copy) ? part->Copy : entt::null;
     }

     bool Scene::IsBelow(entt::entity entity, entt::entity ancestor) const
```

**`SetParent()`** used to compare two roots. For a lamp on a desk, `GetPrefabRoot()` returns the lamp itself, and the old test would refuse to move it from the desk to the drawer. The new question is: is the new parent anywhere inside the copy that I belong to?

**`Duplicate()`** gives the link to the new root to each part whose root was copied too. If you duplicate the desk, the lamp on the new desk belongs to the new desk. If you duplicate only the lamp, it is a copy of `lamp.prefab` that belongs to nobody, so it becomes one of the scene.

---

## Step 2: Read a Prefab in a Prefab

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 		std::vector<std::shared_ptr<Material>> Materials;  // All copies share them
 		UUID RootID;
 		json Root;               // The components of the root, written by us. To see what is different at a copy
+
+		// The prefabs inside, by path. If one of them changes, this one gets a new object too (Chapter 60b)
+		std::map<std::string, std::shared_ptr<const Prefab>> Nested;
 	};

 	// False if the file is missing or makes no sense. The log says why
 	bool ReadPrefab(const std::filesystem::path& file, Prefab& prefab);
+	bool ConnectPrefab(Prefab& prefab);  // Fill in Nested and Root. False if it contains itself (Chapter 60b)

 	// The ID of a part in the scene, or in the file of a copy further out (Chapter 60b)
 	UUID GetPartID(const entt::registry& registry, const PrefabPart& part, entt::entity fileOf = entt::null);
...
 	bool ReadRoot(const std::filesystem::path& file, json& root);
 	void ReadMaterials(const json& root, const std::string& file, FileContext& context);
 	std::optional<UUID> ReadID(const json& object, const char* key);
+	const json& FindObject(const json& entry, const char* key);  // Empty if there is none (Chapter 60b)
 	entt::entity CreateCopy(Scene& scene, const std::shared_ptr<const Prefab>& prefab, const UUID& id);

 	json WriteMaterial(const Material& material);
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 		return entry != object.end() && entry->is_string() ? UUID::FromText(entry->get<std::string>()) : std::nullopt;
 	}

+	const json& FindObject(const json& entry, const char* key)
+	{
+		static const json s_Empty = json::object();
+		const auto object = entry.find(key);
+		return object != entry.end() && object->is_object() ? *object : s_Empty;
+	}
+
 	bool ReadRoot(const fs::path& file, json& root)
 	{
 		const std::string name = Paths::ToUtf8(file);
```

**`FindObject()`**: `GetObject` would be the obvious name, next to `ReadID()` and the others. But `windows.h` has a macro with this name, and spdlog includes `windows.h`. On Windows, some of our files would then look for a function `GetObjectW()`, which does not exist.

**`Nested`** holds the contents of the inner prefabs, not only their paths. So the contents of a desk always describe one exact state: this desk, with this version of the lamp.

`ReadPrefab()` did two things: read the text, and prepare the comparison. We need the second one alone, because it must run again when only the *lamp* has changed. So we take it out:

**Replace `ReadPrefab()` in `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```cpp
	bool ReadPrefab(const fs::path& file, Prefab& prefab)
	{
		const std::string name = Paths::ToUtf8(file);
		json root;
		if (!ReadRoot(file, root)) return false;

		// Every copy needs the same IDs each time, so we cannot invent one for an entity
		for (const json& entry : root["Entities"])
		{
			if (ReadID(entry, "ID")) continue;
			VP_CORE_ERROR("{}: \"ID\" of an entity is missing or wrong", name);
			return false;
		}
		if (root["Entities"].empty() || root["Entities"][0].contains("Prefab"))
		{
			VP_CORE_ERROR("{} has no entities, or the first one is itself a copy", name);
			return false;
		}
		FileContext context;
		ReadMaterials(root, name, context);
		prefab.Entities = std::move(root["Entities"]);
		prefab.Materials = std::move(context.Materials);
		prefab.RootID = *ReadID(prefab.Entities[0], "ID");
		return ConnectPrefab(prefab);
	}
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 	// =========================================================================
 	// Prefabs inside of prefabs (Chapter 60b)
 	// =========================================================================
+
+	// nullptr if the entry of a prefab file is not a link
+	static std::shared_ptr<const Prefab> GetNested(const Prefab& prefab, const json& entry)
+	{
+		const auto link = entry.find("Prefab");
+		return link != entry.end() ? prefab.Nested.at(link->get<std::string>()) : nullptr;
+	}
+
+	static bool Contains(const Prefab& prefab, const std::string& path)
+	{
+		return prefab.Path == path || std::any_of(prefab.Nested.begin(), prefab.Nested.end(),
+			[&](const auto& entry) { return Contains(*entry.second, path); });
+	}
+
+	// The IDs of everything in the file, also inside of nested prefabs. The root comes first
+	static std::vector<UUID> CollectIDs(const Prefab& prefab)
+	{
+		std::vector<UUID> ids;
+		for (const json& entry : prefab.Entities)
+		{
+			const UUID id = *ReadID(entry, "ID");
+			ids.push_back(id);
+			const auto nested = GetNested(prefab, entry);
+			const std::vector<UUID> inside = nested ? CollectIDs(*nested) : std::vector<UUID>();
+			for (size_t i = 1; i < inside.size(); i++)
+				ids.push_back(UUID::Combine(id, inside[i]));
+		}
+		return ids;
+	}

 	UUID GetPartID(const entt::registry& registry, const PrefabPart& part, entt::entity fileOf)
 	{
...
 		return ConnectPrefab(prefab);
 	}

+	bool ConnectPrefab(Prefab& prefab)
+	{
+		for (json& entry : prefab.Entities)
+		{
+			const auto link = entry.find("Prefab");
+			if (link == entry.end()) continue;
+
+			const auto nested = link->is_string() ? Assets::GetPrefab(link->get<std::string>()) : nullptr;
+			if (!nested || Contains(*nested, prefab.Path))
+			{
+				VP_CORE_ERROR("{}: {} is not a prefab that can be in here. It would contain itself", prefab.Path, link->dump());
+				return false;
+			}
+			*link = nested->Path;
+			prefab.Nested[nested->Path] = nested;
+		}
+
+		entt::registry registry;  // Only for the root, see below
+		FileContext context;
+		context.HasMaterials = true;
+		context.Materials = prefab.Materials;
+		for (const UUID& id : CollectIDs(prefab))
+		{
+			const entt::entity entity = registry.create();
+			context.IDs[entity] = id;
+			if (context.Entities.try_emplace(id, entity).second) continue;
+			VP_CORE_ERROR("{}: two entities have the \"ID\" {}", prefab.Path, id.ToText());
+			return false;
+		}
+
+		// Not the text in the file: an angle can come back with another last digit (Chapter 58),
+		// and what the file leaves out has a default
+		const entt::entity first = context.Entities[prefab.RootID];
+		ReadComponents(FindObject(prefab.Entities[0], "Components"), registry, first, context);
+		prefab.Root = WriteComponents(registry, first, context);
+		return true;
+	}
+
 	entt::entity CreateCopy(Scene& scene, const std::shared_ptr<const Prefab>& prefab, const UUID& id)
 	{
 		// As in LoadScene(): entities, components, parents. The IDs in the context are those of the prefab file
```

**The first entity cannot be a link.** Then a desk would be a lamp and nothing else, and its root would have own values in two files.

**A circle.** A desk contains a lamp, and somebody puts a desk into the lamp. Such a file never ends. `Contains()` looks through all levels, and we refuse the file.

But who stops the *loading*? To read the desk, we ask `Assets` for the lamp. To read the lamp, we ask for the desk, which is not there yet, so we read the desk. That goes on until the memory is full. The answer is in `Assets`:

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 		return s_Skies[key] = cubemap ? std::make_shared<Sky>(cubemap) : nullptr;
 	}

+	// Everything that contains it gets a new object too, with its old text and the new contents inside (Chapter 60b)
+	static void SetPrefab(const std::shared_ptr<const Prefab>& prefab)
+	{
+		s_Prefabs[prefab->Path] = prefab;
+		for (const auto& [path, other] : s_Prefabs)
+		{
+			if (!other->Nested.contains(prefab->Path)) continue;
+			auto connected = std::make_shared<Prefab>(*other);
+			if (ConnectPrefab(*connected)) SetPrefab(connected);
+		}
+	}
+
 	std::shared_ptr<const Prefab> Assets::GetPrefab(const std::string& path)
 	{
 		const std::string clean = CleanID(path);
...
 		s_Files.erase(key);
 		WatchedFile& watched = Watch(key);

+		// Until it is read, it counts as missing. Otherwise a circle would never end (Chapter 60b)
+		Prefab missing;
+		missing.Path = key;
+		missing.IsMissing = true;
+		s_Prefabs.try_emplace(key, std::make_shared<Prefab>(missing));
+
 		auto prefab = std::make_shared<Prefab>();
+		prefab->Path = key;
 		watched.IsBroken = !ReadPrefab(Paths::Resolve(key), *prefab);
-		prefab->Path = key;
-		prefab->IsMissing = watched.IsBroken;
-		return s_Prefabs[key] = prefab;
+		if (watched.IsBroken) *prefab = missing;
+		SetPrefab(prefab);
+		return prefab;
 	}

 	// =========================================================================
...
 			}

 			// A new object: what a copy has of its own is what differs from the old contents (Chapter 60)
-			const auto prefab = s_Prefabs.find(path);
-			if (prefab != s_Prefabs.end())
+			if (s_Prefabs.contains(path))
 			{
 				auto loaded = std::make_shared<Prefab>();
 				loaded->Path = path;
 				if (ReadPrefab(Paths::Resolve(path), *loaded))
-					prefab->second = std::move(loaded);
+					SetPrefab(loaded);
 				else
 					file.IsBroken = true;
 			}
...
 	void Assets::RemoveUnused()
 	{
 		// First what uses other assets: prefabs have materials, and materials have textures
-		std::erase_if(s_Prefabs, [](const auto& entry) { return entry.second.use_count() == 1; });
+		// Until nothing is left to do, because a prefab can use another one (Chapter 60b)
+		while (std::erase_if(s_Prefabs, [](const auto& entry) { return entry.second.use_count() == 1; }) > 0) {}
 		std::erase_if(s_Materials, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Models, [](const auto& entry) { return !entry.second || CountUsers(entry.second) == 0; });
 		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second.use_count() == 1; });
```

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 // Chapter 58b: Environment — skies.
 // Chapter 59: Scene Files — a missing mesh is a pink cube.
 // Chapter 60: Prefabs — GetPrefab and LoadPrefab.
+// Chapter 60b: Editing Prefabs — a change reaches the prefabs that contain the changed one.

 #pragma once

...

 		/**
 		 * The contents of a prefab file (Chapter 60). Never nullptr, but it can be marked as missing.
-		 * After a change of the file, this returns a new object. A copy keeps the one it was made from.
+		 * After a change of the file, or of a prefab inside (Chapter 60b), this returns a new object.
+		 * A copy keeps the one it was made from until UpdatePrefabs().
 		 */
 		static std::shared_ptr<const Prefab> GetPrefab(const std::string& path);

```

**Before a prefab is read, it is in the list as missing.** The lamp asks for the desk, and gets this placeholder. Its path is enough for `Contains()` to see the circle. The loading ends, and the log says what is wrong.

**`SetPrefab()`** is how a change goes from the inside to the outside. The lamp is new, so each prefab that contains it gets a new object. The text of the desk is the same, but `Nested` points to the new lamp. Then the same happens for each prefab that contains the desk. Our rule for old copies does not need to know about any of this: a desk in the scene has contents that are no longer in `Assets`, so it is old.

**`RemoveUnused()`** has a loop now. The lamp is only free after the desk is gone.

Now a copy. The code for one level goes into a function that can call itself:

**Replace `CreateCopy()` in `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```cpp
	entt::entity CreateCopy(Scene& scene, const std::shared_ptr<const Prefab>& prefab, const UUID& id)
	{
		const entt::entity root = scene.CreateWithID(id);
		FillCopy(scene, root, prefab);
		return root;
	}
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 	{
 		return prefab.Path == path || std::any_of(prefab.Nested.begin(), prefab.Nested.end(),
 			[&](const auto& entry) { return Contains(*entry.second, path); });
+	}
+
+	static bool IsComplete(const Prefab& prefab)
+	{
+		return !prefab.IsMissing && std::all_of(prefab.Nested.begin(), prefab.Nested.end(),
+			[](const auto& entry) { return IsComplete(*entry.second); });
 	}

 	// The IDs of everything in the file, also inside of nested prefabs. The root comes first
...
 		return true;
 	}

+	// Give the root the contents of the prefab, with all its parts. Returns all entities by their ID in the prefab file (Chapter 60b)
+	static std::map<UUID, entt::entity> FillCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab)
+	{
+		// As in LoadScene(): entities, components, parents. The IDs in the context are those of the prefab file
+		entt::registry& registry = scene.GetRegistry();
+		registry.emplace<PrefabCopy>(root, prefab);
+		if (prefab->IsMissing)  // Keep the place for it
+		{
+			registry.emplace<Name>(root, prefab->Path);
+			registry.emplace<Transform>(root);
+			return {};
+		}
+
+		FileContext context;
+		context.Materials = prefab->Materials;
+		context.Entities[prefab->RootID] = root;
+		std::vector<entt::entity> entities = { root };
+		for (size_t i = 1; i < prefab->Entities.size(); i++)
+		{
+			const json& entry = prefab->Entities[i];
+			const PrefabPart part{ *ReadID(entry, "ID"), root };
+			const entt::entity entity = scene.CreateWithID(GetPartID(registry, part));
+			entities.push_back(entity);
+			context.Entities[part.InFile] = entity;
+			registry.emplace<PrefabPart>(entity, part);
+
+			const auto nested = GetNested(*prefab, entry);
+			if (!nested) continue;
+			for (const auto& [inside, each] : FillCopy(scene, entity, nested))
+			{
+				if (each != entity) context.Entities[UUID::Combine(part.InFile, inside)] = each;
+			}
+		}
+
+		for (size_t i = 0; i < entities.size(); i++)
+		{
+			const json& entry = prefab->Entities[i];
+			if (i > 0 && registry.all_of<PrefabCopy>(entities[i]))
+				ReadDifferences(entry, registry, entities[i], context);
+			else
+				ReadComponents(FindObject(entry, "Components"), registry, entities[i], context);
+		}
+
+		for (size_t i = 1; i < entities.size(); i++)
+		{
+			// Everything has to be below the root
+			const auto parentID = ReadID(prefab->Entities[i], "Parent");
+			const auto parent = parentID ? context.Entities.find(*parentID) : context.Entities.end();
+			if (parent == context.Entities.end() || !scene.SetParent(entities[i], parent->second, false))
+			{
+				VP_CORE_WARN("{}: an entity has no parent that is possible. It is now below the root", prefab->Path);
+				scene.SetParent(entities[i], root, false);
+			}
+		}
+		return std::move(context.Entities);
+	}
+
 	entt::entity CreateCopy(Scene& scene, const std::shared_ptr<const Prefab>& prefab, const UUID& id)
 	{
 		const entt::entity root = scene.CreateWithID(id);
...
 	entt::entity AddPrefab(Scene& scene, const std::string& path)
 	{
 		const auto prefab = Assets::GetPrefab(path);
-		return prefab->IsMissing ? entt::null : CreateCopy(scene, prefab, UUID::Create());
+		return !IsComplete(*prefab) ? entt::null : CreateCopy(scene, prefab, UUID::Create());
 	}

 	void UnpackPrefab(Scene& scene, entt::entity root)
...

 	bool IsPrefabMaterial(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material)
 	{
-		const entt::entity root = scene.GetPrefabRoot(entity);
-		if (root == entt::null || !Assets::FindID(material).empty()) return false;
-		const auto& materials = scene.GetRegistry().get<PrefabCopy>(root).Source->Materials;
-		return std::find(materials.begin(), materials.end(), material) != materials.end();
+		if (!Assets::FindID(material).empty()) return false;
+		for (entt::entity root : GetPrefabCopies(scene, entity))
+		{
+			const auto& materials = scene.GetRegistry().get<PrefabCopy>(root).Source->Materials;
+			if (std::find(materials.begin(), materials.end(), material) != materials.end()) return true;
+		}
+		return false;
 	}
 }
```

**The order.** The lamp on the desk is filled first, with all that `lamp.prefab` says. After that, `ReadDifferences()` puts the values from `desk.prefab` on top. In the scene file, it is the same: first the prefab, then what is different.

**The map** has the names in the file of *this* level. What the inner call returns are the names in `lamp.prefab`. We combine each with the ID of the lamp in `desk.prefab`, and have the names that the desk uses.

**`PrefabPart` comes first now.** In **Chapter 60**, it had to be the last one, because `SetParent()` looked at the parents. Now it looks at `Copy`, and that is there from the beginning.

The comparison has to know the names in the file too:

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 					std::visit(FieldWriter{ field, mine, registry, context }, value);
 					std::swap(context.Materials, prefabMaterials);

-					// A reference to an entity of the prefab has another ID in each copy
-					json file = inFile->value(field.Name, json());
-					if (std::holds_alternative<entt::entity*>(value) && file.is_string())
+					// An entity of the prefab has another ID in each copy, so compare the one from the prefab file
+					if (auto* const* target = std::get_if<entt::entity*>(&value); target && registry.valid(**target))
 					{
-						const UUID id = *UUID::FromText(file.get<std::string>());
-						file = (id == prefab.RootID ? context.IDs[root] : UUID::Combine(context.IDs[root], id)).ToText();
+						if (**target == root)
+							mine[field.Name] = prefab.RootID.ToText();
+						else if (const auto* part = registry.try_get<PrefabPart>(**target))
+							mine[field.Name] = GetPartID(registry, *part, root).ToText();
 					}
-					if (mine.value(field.Name, json()) == file) continue;
+					if (mine.value(field.Name, json()) == inFile->value(field.Name, json())) continue;
 					object[field.Name] = nullptr;  // Stays if there is nothing to write, such as no sky
 				}
 				std::visit(FieldWriter{ field, object, registry, context }, value);
```

In **Chapter 60**, we translated the ID in the file into the one in the scene. Now we go the other way, because `GetPartID()` can do it for any level.

**Try it.** Build, and run the tests from **Chapter 60**. All of them should pass.

---

## Step 3: Save a Branch With Copies in It

"Save as Prefab" refused a branch with a lamp in it. `WriteEntities()` could always write links. What was missing is what happens to the entities after that:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff

 	/**
 	 * Write an entity and everything below it to a new file, and turn the branch into a copy of it.
-	 * The entities stay the same. Refused if the file exists, or if there is already a copy of a prefab in the branch.
+	 * The entities stay the same. Refused if the file exists, or if the entity is already a copy or a part of one.
+	 * Copies further down stay linked (Chapter 60b).
 	 * @param path Such as "assets/prefabs/lamp.prefab"
 	 */
 	VizEngine_API bool SaveAsPrefab(Scene& scene, entt::entity entity, const std::string& path);
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 			[](const auto& entry) { return IsComplete(*entry.second); });
 	}

+	// Nothing is missing, and the file has not changed since the last UpdatePrefabs()
+	static bool IsReady(const PrefabCopy& copy)
+	{
+		return IsComplete(*copy.Source) && copy.Source == Assets::GetPrefab(copy.Source->Path);
+	}
+
 	// The IDs of everything in the file, also inside of nested prefabs. The root comes first
 	static std::vector<UUID> CollectIDs(const Prefab& prefab)
 	{
...
 		return copies;
 	}

+	// The entities are now in the prefab file, under the ID that they had in the scene. Parents come first
+	static void MakeParts(entt::registry& registry, const std::vector<entt::entity>& entities, entt::entity copy)
+	{
+		for (entt::entity entity : entities)
+		{
+			if (entity == copy) continue;
+			UUID& id = registry.get<Identity>(entity).ID;
+			if (!registry.all_of<PrefabPart>(entity))  // Else it is a part of a copy inside
+				registry.emplace<PrefabPart>(entity, id, copy);
+			id = GetPartID(registry, registry.get<PrefabPart>(entity));
+		}
+	}
+
+	// False if one of the entities is a copy that cannot be in this prefab. The log says why
+	static bool CanContain(const entt::registry& registry, const std::vector<entt::entity>& entities, const std::string& path)
+	{
+		for (entt::entity entity : entities)
+		{
+			const auto* copy = registry.try_get<PrefabCopy>(entity);
+			if (!copy || (IsReady(*copy) && !Contains(*copy->Source, path))) continue;
+			VP_CORE_ERROR("{} cannot be inside of {}. A file is missing or has just changed, or the prefab would contain itself", copy->Source->Path, path);
+			return false;
+		}
+		return true;
+	}
+
 	bool SaveAsPrefab(Scene& scene, entt::entity entity, const std::string& path)
 	{
 		entt::registry& registry = scene.GetRegistry();
...
 		if (!registry.valid(entity)) return false;

 		const std::vector<entt::entity> saved = CollectSaved(scene, entity);
-		if (saved.empty() || std::any_of(saved.begin(), saved.end(), [&](entt::entity each) { return registry.any_of<PrefabCopy, PrefabPart>(each); }))
+		if (saved.empty() || registry.any_of<PrefabCopy, PrefabPart>(entity))
 		{
-			VP_CORE_ERROR("Cannot save this as a prefab. It is not saved with the scene, or there is a copy of a prefab in it");
+			VP_CORE_ERROR("Cannot save this as a prefab. It is not saved with the scene, or it belongs to a prefab already");
 			return false;
 		}
+		if (!CanContain(registry, saved, Assets::CleanID(path))) return false;

 		json root;
 		FileContext context;
...
 		MaterialMap materials;
 		for (size_t i = 0; i < context.Materials.size(); i++)
 			materials[context.Materials[i]] = prefab->Materials[i];
-		const UUID id = scene.GetID(entity);
 		for (entt::entity each : saved)
-		{
 			ReplaceMaterials(registry, each, materials);
-			if (each == entity) continue;
-
-			UUID& partID = registry.get<Identity>(each).ID;
-			registry.emplace<PrefabPart>(each, partID, entity);
-			partID = UUID::Combine(id, partID);
-		}
+		MakeParts(registry, saved, entity);
 		registry.emplace<PrefabCopy>(entity, prefab);
 		VP_CORE_INFO("Saved {} entities to {}", saved.size(), prefab->Path);
 		return true;
```

**`MakeParts()`** turns entities of the scene into parts. The desk and its drawer had an ID in the scene, and this is now their ID in the file. The bulb of the lamp is already a part, of the lamp. It keeps that, but its ID in the scene has a level more, so we compute it again. The parents come first in the list, so the ID of the lamp is ready when we come to the bulb.

**`IsReady()`** protects us from writing nonsense. If the file of the lamp is missing, or has changed a moment ago, what we see in the scene is not what the file says.

"Unpack" must also know about levels:

**Replace `UnpackPrefab()` in `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```cpp
	void UnpackPrefab(Scene& scene, entt::entity root)
	{
		entt::registry& registry = scene.GetRegistry();
		if (!registry.valid(root) || !registry.all_of<PrefabCopy>(root)) return;
		if (registry.all_of<PrefabPart>(root))
		{
			VP_CORE_ERROR("Only the outermost copy can be unpacked");
			return;
		}

		// Materials without a file belong to the prefab and all its copies, so this branch needs its own
		MaterialMap materials;
		for (const auto& material : registry.get<PrefabCopy>(root).Source->Materials)
			materials[material] = std::make_shared<Material>(*material);

		std::vector<entt::entity> parts, others;
		CollectParts(scene, root, parts, others);
		registry.remove<PrefabCopy>(root);
		for (entt::entity entity : parts)
		{
			ReplaceMaterials(registry, entity, materials);
			const auto* part = registry.try_get<PrefabPart>(entity);
			if (!part) continue;
			if (part->Copy == root)
				registry.remove<PrefabPart>(entity);
			else  // A copy inside stays one. The IDs of its parts now start with its own (Chapter 60b)
				registry.get<Identity>(entity).ID = GetPartID(registry, *part);
		}
	}
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 			copy = part ? part->Copy : entt::null;
 		}
 		return copies;
+	}
+
+	// The copy with all its parts, also those of copies inside. The others are entities of the scene directly below
+	static void CollectParts(const Scene& scene, entt::entity entity, std::vector<entt::entity>& parts, std::vector<entt::entity>& others)
+	{
+		parts.push_back(entity);
+		for (entt::entity child : scene.GetChildren(entity))
+		{
+			if (scene.GetRegistry().all_of<PrefabPart>(child))
+				CollectParts(scene, child, parts, others);
+			else
+				others.push_back(child);
+		}
 	}

 	// The entities are now in the prefab file, under the ID that they had in the scene. Parents come first
```

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff

 	/**
 	 * Cut the link: from now on the scene file contains the whole branch. The entities keep their IDs.
-	 * @param root The root of a copy
+	 * Copies inside stay linked, and the parts of those get new IDs, because an ID starts at the outermost copy (Chapter 60b).
+	 * @param root The root of a copy that is not inside another one (Chapter 60b)
 	 */
 	VizEngine_API void UnpackPrefab(Scene& scene, entt::entity root);

```

If you unpack the desk, the lamp on it stays a lamp. But it belongs to the scene now, and has a line of its own in the scene file. So the ID of its bulb was `hash(desk, hash(lamp, bulb))`, and after the next loading it will be `hash(hash(desk, lamp), bulb)`. These are two different numbers. If we kept the old one, the duck would lose its bulb at the next start. So we compute it now, and the duck saves the right one.

**Only the outermost copy.** If we unpacked only the lamp, the desk would still be a copy of `desk.prefab`, and that file still has a lamp. At the next start, there would be two.

---

## Step 4: Copies Follow Their File

`FillCopy()` creates a copy. With a few changes, it also fills one that exists. It gets a list of the entities that are there already, by their ID:

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return true;
 	}

-	// Give the root the contents of the prefab, with all its parts. Returns all entities by their ID in the prefab file (Chapter 60b)
-	static std::map<UUID, entt::entity> FillCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab)
+	// Take away what is not in the file any more, except for types that are never saved
+	static void RemoveOthers(entt::registry& registry, entt::entity entity, const json& components, const json& added)
+	{
+		for (const ComponentType& type : ComponentRegistry::GetAll())
+		{
+			// Without its Transform, an entity would lose its children
+			if (type.Saved && type.Name != "Transform" && type.Has(registry, entity)
+				&& !components.contains(type.Name) && !added.contains(type.Name))
+				type.Remove(registry, entity);
+		}
+		registry.remove<UnknownComponents>(entity);
+	}
+
+	// Give the root and its parts the contents of the prefab. Parts that exist already are found by their ID in the scene
+	// and are used again (Chapter 60b). Returns all entities by their ID in the prefab file
+	static std::map<UUID, entt::entity> FillCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab,
+		const std::map<UUID, entt::entity>& existing)
 	{
 		// As in LoadScene(): entities, components, parents. The IDs in the context are those of the prefab file
 		entt::registry& registry = scene.GetRegistry();
-		registry.emplace<PrefabCopy>(root, prefab);
+		registry.emplace_or_replace<PrefabCopy>(root, prefab);
 		if (prefab->IsMissing)  // Keep the place for it
 		{
-			registry.emplace<Name>(root, prefab->Path);
-			registry.emplace<Transform>(root);
+			registry.emplace_or_replace<Name>(root, prefab->Path);
+			registry.emplace_or_replace<Transform>(root);
 			return {};
 		}

...
 		{
 			const json& entry = prefab->Entities[i];
 			const PrefabPart part{ *ReadID(entry, "ID"), root };
-			const entt::entity entity = scene.CreateWithID(GetPartID(registry, part));
+			const UUID id = GetPartID(registry, part);
+			const auto known = existing.find(id);
+			const entt::entity entity = known != existing.end() ? known->second : scene.CreateWithID(id);
 			entities.push_back(entity);
 			context.Entities[part.InFile] = entity;
-			registry.emplace<PrefabPart>(entity, part);
+			registry.emplace_or_replace<PrefabPart>(entity, part);

 			const auto nested = GetNested(*prefab, entry);
+			RemoveOthers(registry, entity, nested ? nested->Root : FindObject(entry, "Components"), FindObject(entry, "Added"));
+			registry.remove<PrefabCopy>(entity);
 			if (!nested) continue;
-			for (const auto& [inside, each] : FillCopy(scene, entity, nested))
+			for (const auto& [inside, each] : FillCopy(scene, entity, nested, existing))
 			{
 				if (each != entity) context.Entities[UUID::Combine(part.InFile, inside)] = each;
 			}
...
 		{
 			const json& entry = prefab->Entities[i];
 			if (i > 0 && registry.all_of<PrefabCopy>(entities[i]))
+			{
 				ReadDifferences(entry, registry, entities[i], context);
-			else
-				ReadComponents(FindObject(entry, "Components"), registry, entities[i], context);
+				continue;
+			}
+
+			// What the file leaves out has its default, also at an entity that exists already
+			const json& components = FindObject(entry, "Components");
+			for (const auto& [name, object] : components.items())
+			{
+				const ComponentType* type = ComponentRegistry::Find(name);
+				if (type && type->Has(registry, entities[i])) type->Add(registry, entities[i]);
+			}
+			ReadComponents(components, registry, entities[i], context);
 		}

 		for (size_t i = 1; i < entities.size(); i++)
...
 	entt::entity CreateCopy(Scene& scene, const std::shared_ptr<const Prefab>& prefab, const UUID& id)
 	{
 		const entt::entity root = scene.CreateWithID(id);
-		FillCopy(scene, root, prefab);
+		FillCopy(scene, root, prefab, {});
 		return root;
 	}

```

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 		bool HasMaterials = false;                         // Only a scene file has a place for them
 	};

+	FileContext MakeContext(entt::registry& registry);  // With all entities of a scene
 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context);
 	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context);

```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 	// =========================================================================

 	// A single entity can point to all others in its registry (Chapter 59)
-	static FileContext MakeContext(entt::registry& registry)
+	FileContext MakeContext(entt::registry& registry)
 	{
 		FileContext context;
 		for (auto [entity, identity] : registry.view<Identity>().each())
```

This is the whole trick of the chapter: **the ID decides if it is the same entity.** We compute the ID that a part must have in this copy. If somebody has it, we use that entity, and its handle stays valid.

**`RemoveOthers()`** takes components away that the file does not have. But "not in the file" is also true for a component that can never be in a file, such as `Instances`. Those stay.

**`type->Add()`** sets a component to its defaults before we read it. If you delete the line `"Range"` in the file, the light has to go back to the default range, not keep the old one.

Now the update of one copy:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	 */
 	VizEngine_API void UnpackPrefab(Scene& scene, entt::entity root);

+	/**
+	 * Bring all copies up to date whose file has changed, or a file inside of it (Chapter 60b). Call it once per frame,
+	 * before Scene::UpdateWorldTransforms(). Entities that are still in the file keep their handle,
+	 * and the roots keep their own values. Other changes of the parts are lost.
+	 */
+	VizEngine_API void UpdatePrefabs(Scene& scene);
+
 	/** The roots of all copies that the entity belongs to, from the inside to the outside (Chapter 60b). Can start with the entity itself. */
 	VizEngine_API std::vector<entt::entity> GetPrefabCopies(const Scene& scene, entt::entity entity);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff

 #include <algorithm>
 #include <map>
+#include <set>

 namespace fs = std::filesystem;

...
 		}
 	}

+	// =========================================================================
+	// Copies follow their file (Chapter 60b)
+	// =========================================================================
+
+	static FileContext MakeSceneContext(entt::registry& registry)
+	{
+		FileContext context = MakeContext(registry);
+		context.HasMaterials = true;
+		return context;
+	}
+
+	static void UpdateCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab, FileContext& context)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const std::shared_ptr<const Prefab> old = registry.get<PrefabCopy>(root).Source;
+
+		// First remove, because that can correct the Transform (Chapter 58). Then look at what the root has of its own
+		for (const ComponentType& type : ComponentRegistry::GetAll())
+		{
+			if (!type.Saved || type.Name == "Transform" || prefab->Root.contains(type.Name) || !type.Has(registry, root)) continue;
+			if (old->Root.contains(type.Name)) type.Remove(registry, root);
+		}
+		json own;
+		WriteDifferences(own, registry, root, *old, context);
+		registry.remove<UnknownComponents>(root);
+
+		const UUID rootID = scene.GetID(root);
+		std::set<UUID> after;
+		for (const UUID& id : CollectIDs(*prefab)) after.insert(UUID::Combine(rootID, id));
+
+		std::vector<entt::entity> parts, others;
+		CollectParts(scene, root, parts, others);
+		std::map<UUID, entt::entity> existing;
+		std::set<entt::entity> gone;
+		for (size_t i = 1; i < parts.size(); i++)
+		{
+			UUID& id = registry.get<Identity>(parts[i]).ID;
+			if (after.contains(id))
+				existing[id] = parts[i];
+			else if (parts[i] != scene.GetActiveCamera())
+				gone.insert(parts[i]);
+			else
+			{
+				// We still need the camera. It belongs to the scene now
+				id = UUID::Create();
+				registry.remove<PrefabPart>(parts[i]);
+				others.push_back(parts[i]);
+			}
+		}
+
+		// Entities of the scene stay where they are, also if their parent goes
+		std::vector<entt::entity> parents;
+		for (entt::entity other : others)
+		{
+			if (gone.contains(scene.GetParent(other))) scene.SetParent(other, root);
+			parents.push_back(scene.GetParent(other));
+		}
+
+		// Detach everything. Otherwise two parts could not change places, and the order would be wrong
+		for (entt::entity other : others)
+			scene.SetParent(other, entt::null, false);
+		for (const auto& [id, part] : existing)
+		{
+			registry.remove<PrefabPart>(part);  // A part cannot be detached
+			scene.SetParent(part, entt::null, false);
+		}
+		for (entt::entity part : gone)
+			registry.destroy(part);
+
+		FillCopy(scene, root, prefab, existing);
+		ReadDifferences(own, registry, root, context);
+		for (size_t i = 0; i < others.size(); i++)
+			scene.SetParent(others[i], parents[i], false);
+	}
+
+	void UpdatePrefabs(Scene& scene)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		std::map<std::shared_ptr<const Prefab>, std::shared_ptr<const Prefab>> newest;
+		std::vector<entt::entity> old;
+		for (auto [root, copy] : registry.view<PrefabCopy>(entt::exclude<PrefabPart>).each())
+		{
+			const auto [entry, isNew] = newest.try_emplace(copy.Source);
+			if (isNew) entry->second = Assets::GetPrefab(copy.Source->Path);
+			// If something is missing, the references to it are lost already. Only LoadScene() brings them back
+			if (entry->second != copy.Source && IsComplete(*copy.Source) && IsComplete(*entry->second)) old.push_back(root);
+		}
+		if (old.empty()) return;
+
+		for (entt::entity entity : registry.view<entt::entity>())
+			scene.GetID(entity);  // The roots can point to all of them
+		FileContext context = MakeSceneContext(registry);
+		for (entt::entity root : old)
+			UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context);
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

Each step of `UpdateCopy()` is where it is for a reason:

```mermaid
flowchart TD
    A[Remove components of the root<br/>that the new file does not have] --> B[Compare the root with the old file:<br/>its own values]
    B --> C[Sort the parts:<br/>still in the file, or gone]
    C --> D[Entities of the scene leave<br/>the parts that go]
    D --> E[Detach all parts,<br/>remove those that are gone]
    E --> F[Fill in the new file]
    F --> G[Own values of the root on top,<br/>entities of the scene back]
```

**Remove first.** Remember `OnHoverRemoved()` from **Chapter 58**: when **Hover** goes away, it puts the object back at its own height. For that it needs the old offset and the old position. If we read the new position first, the function would move the lamp by an offset that is no longer in there.

**Then compare.** The place of the root is one of its own values. It has to be the place *after* the correction.

**Entities of the scene** below a part that goes would be deleted with it. So they move up to the root before, and stay where they are in the world. The camera can even be a part itself. We cannot lose it, so it becomes an entity of the scene.

**Detach everything.** Say the file had the shade below the bulb, and now it has the bulb below the shade. Each of the two moves alone is refused, because it would put an entity below its own child. When both have no parent, every order works. The children also come back in the order of the file.

**`UpdatePrefabs()`** looks only at outermost copies. The lamp on the desk is updated with the desk.

**Is a prefab missing?** Then nothing happens. We would delete all lamps, only because a file is not there for a second.

The Sandbox calls it once per frame:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		UpdateBlink(deltaTime * m_AnimationSpeed);
 		UpdateLookAt();                                // Chapter 59
 		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime * m_AnimationSpeed);  // Chapter 58d
+		if (m_EnableNormalMaps)                        // Changed prefabs. They wait while their materials have no maps (Chapter 60b)
+			VizEngine::UpdatePrefabs(m_Scene);
 		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes

 		// =========================================================================
```

It must come before `UpdateWorldTransforms()`, because new parts do not have a world transform yet.

**Try it.** Start the Sandbox, and add a few lamps. Open `lamp.prefab` in a text editor next to it, and change `Diffuse`. When you save, all lamps change, and the duck still watches its own.

---

## Step 5: Apply

Now the other direction. You change a lamp in the inspector, and the file gets the change.

What exactly should we write? The parts, that is clear. But the root has values of this one lamp: its place, its name, maybe its speed. If you change the color of the light, you do not want to give all lamps the speed of this one. So there are three groups:

| | Written |
|---|---|
| Parts | Always |
| Own values of the root | Only on request |
| Name, place, on/off, and hidden fields of the root | Never |

First we need a writer that writes the inside of a copy. `WriteEntities()` leaves out parts, because the link stands for them. Now we want the parts of *one* copy:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 		return saved;
 	}

-	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context)
+	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context, entt::entity copy)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		context.HasMaterials = true;
 		for (entt::entity entity : saved)
-			context.IDs[entity] = scene.GetID(entity);
+			context.IDs.try_emplace(entity, scene.GetID(entity));  // A part can have its ID already (Chapter 60b)

 		json entities = json::array();
 		for (entt::entity entity : saved)
 		{
-			if (registry.all_of<PrefabPart>(entity)) continue;  // The link stands for it (Chapter 60)
+			// The link stands for it (Chapter 60)
+			if (const auto* part = registry.try_get<PrefabPart>(entity); part && part->Copy != copy) continue;

 			json entry;
-			entry["ID"] = scene.GetID(entity).ToText();
+			entry["ID"] = context.IDs[entity].ToText();
 			if (const auto parent = context.IDs.find(scene.GetParent(entity)); parent != context.IDs.end())
 				entry["Parent"] = parent->second.ToText();

-			if (const auto* copy = registry.try_get<PrefabCopy>(entity))
+			if (const auto* link = registry.try_get<PrefabCopy>(entity))
 			{
-				entry["Prefab"] = copy->Source->Path;
-				WriteDifferences(entry, registry, entity, *copy->Source, context);
+				entry["Prefab"] = link->Source->Path;
+				WriteDifferences(entry, registry, entity, *link->Source, context);
 			}
 			else
 				entry["Components"] = WriteComponents(registry, entity, context);
```

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 		std::map<entt::entity, UUID> IDs;                  // For writing: what each entity is called in this file (Chapter 60)
 		std::vector<std::shared_ptr<Material>> Materials;  // Those without a file of their own
 		bool HasMaterials = false;                         // Only a scene file has a place for them
+		bool IsQuiet = false;                              // No warnings, because nothing is saved (Chapter 60b)
 	};

 	FileContext MakeContext(entt::registry& registry);  // With all entities of a scene
...

 	// The parts of a scene file that a prefab file has too (Chapter 60)
 	std::vector<entt::entity> CollectSaved(const Scene& scene, entt::entity entity);  // With everything below it
-	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context);
+	// Parts are left out, except for those of the given copy (Chapter 60b)
+	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context, entt::entity copy = entt::null);
 	bool ReadRoot(const std::filesystem::path& file, json& root);
 	void ReadMaterials(const json& root, const std::string& file, FileContext& context);
 	std::optional<UUID> ReadID(const json& object, const char* key);
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 			const auto id = Context.IDs.find(*value);
 			if (id != Context.IDs.end())
 				Object[Field.Name] = id->second.ToText();
-			else
+			else if (!Context.IsQuiet)
 				VP_CORE_WARN("\"{}\" points to an entity that is not saved", Field.Name);
 		}

...
 					return;
 				}
 			}
-			VP_CORE_WARN("\"{}\" does not come from Assets, so it cannot be saved", Field.Name);
+			if (!Context.IsQuiet) VP_CORE_WARN("\"{}\" does not come from Assets, so it cannot be saved", Field.Name);
 		}

 		// The number of a material in the scene file. Entities that share it get the same one (Chapter 59)
...

 	void WriteDifferences(json& entry, entt::registry& registry, entt::entity root, const Prefab& prefab, FileContext& context)
 	{
-		ComponentRegistry::WarnAboutUnknown(registry, root);
+		if (!context.IsQuiet) ComponentRegistry::WarnAboutUnknown(registry, root);
 		json components = json::object(), added = json::object(), removed = json::array();

 		// While we compare, a material of the prefab has the number that it has there
```

**`IsQuiet`** is for the panel. It will ask in each frame what is different at the selected root. A warning is useful once, but not 60 times per second.

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	/** The roots of all copies that the entity belongs to, from the inside to the outside (Chapter 60b). Can start with the entity itself. */
 	VizEngine_API std::vector<entt::entity> GetPrefabCopies(const Scene& scene, entt::entity entity);

+	/** What ApplyToPrefab() with withRootValues would write for the root, such as "Spin.Speed" (Chapter 60b). */
+	VizEngine_API std::vector<std::string> GetOwnValues(Scene& scene, entt::entity root);
+
 	/** The file that the entity comes from. Empty for an entity of the scene. */
 	VizEngine_API std::string GetPrefabPath(const Scene& scene, entt::entity entity);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 	// Copies follow their file (Chapter 60b)
 	// =========================================================================

+	// These always belong to the copy and never to the file. So do hidden fields
+	static bool IsPersonal(const std::string& component)
+	{
+		return component == "Name" || component == "Transform" || component == "Disabled";
+	}
+
+	// The result of WriteDifferences() without what is personal, or only that
+	static void Filter(json& own, bool personal)
+	{
+		for (const char* group : { "Components", "Added" })
+		{
+			json filtered = json::object();
+			for (const auto& [name, object] : FindObject(own, group).items())
+			{
+				const ComponentType* type = ComponentRegistry::Find(name);
+				if (!type || IsPersonal(name))
+				{
+					if (IsPersonal(name) == personal) filtered[name] = object;
+					continue;
+				}
+				json fields = json::object();
+				for (const ComponentField& field : type->Fields)
+				{
+					if (field.Hidden == personal && object.contains(field.Name)) fields[field.Name] = object[field.Name];
+				}
+				if (!fields.empty() || (!personal && group == std::string("Added"))) filtered[name] = fields;
+			}
+			own[group] = std::move(filtered);
+		}
+
+		json removed = json::array();
+		for (const json& name : own.value("Removed", json::array()))
+		{
+			if (IsPersonal(name.get<std::string>()) == personal) removed.push_back(name);
+		}
+		own["Removed"] = std::move(removed);
+	}
+
 	static FileContext MakeSceneContext(entt::registry& registry)
 	{
 		FileContext context = MakeContext(registry);
...
 			UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context);
 	}

+	// =========================================================================
+	// Changes go into the file (Chapter 60b)
+	// =========================================================================
+
+	std::vector<std::string> GetOwnValues(Scene& scene, entt::entity root)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const auto* copy = registry.valid(root) ? registry.try_get<PrefabCopy>(root) : nullptr;
+		if (!copy || copy->Source->IsMissing) return {};
+
+		json own;
+		FileContext context = MakeSceneContext(registry);
+		context.IsQuiet = true;
+		WriteDifferences(own, registry, root, *copy->Source, context);
+		Filter(own, false);
+
+		std::vector<std::string> names;
+		for (const auto& [name, object] : own["Components"].items())
+		{
+			if (!object.is_object()) names.push_back(name);
+			else for (const auto& [field, value] : object.items()) names.push_back(name + "." + field);
+		}
+		for (const auto& [name, object] : own["Added"].items()) names.push_back(name);
+		for (const json& name : own["Removed"]) names.push_back(name.get<std::string>());
+		return names;
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**`Filter()`** splits the result of `WriteDifferences()` into what is personal and what is not. With that, "own values" means the same thing in the panel and in the file.

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	 */
 	VizEngine_API void UpdatePrefabs(Scene& scene);

+	/**
+	 * Write the parts of a copy into its file. All other copies follow with the next UpdatePrefabs() (Chapter 60b).
+	 * Entities of the scene below the copy are left out, see AddToPrefab().
+	 * @param root The root of any copy, also of one inside another copy
+	 * @param withRootValues Also write the own values of the root. Never its Name, Transform, Disabled and hidden fields
+	 * @return False if that is not possible, for example because the prefab would contain itself
+	 */
+	VizEngine_API bool ApplyToPrefab(Scene& scene, entt::entity root, bool withRootValues = false);
+
 	/** The roots of all copies that the entity belongs to, from the inside to the outside (Chapter 60b). Can start with the entity itself. */
 	VizEngine_API std::vector<entt::entity> GetPrefabCopies(const Scene& scene, entt::entity entity);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return names;
 	}

+	bool ApplyToPrefab(Scene& scene, entt::entity root, bool withRootValues)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (!registry.valid(root) || !registry.all_of<PrefabCopy>(root)) return false;
+		const std::shared_ptr<const Prefab> old = registry.get<PrefabCopy>(root).Source;
+		for (entt::entity copy : GetPrefabCopies(scene, root))
+		{
+			if (IsReady(registry.get<PrefabCopy>(copy))) continue;
+			VP_CORE_ERROR("Cannot write {}. A file is missing or has just changed", old->Path);
+			return false;
+		}
+
+		std::vector<entt::entity> parts, others;
+		CollectParts(scene, root, parts, others);
+		FileContext context;
+		context.HasMaterials = true;
+		context.Materials = old->Materials;  // They keep their numbers
+		context.IDs[root] = old->RootID;
+		parts.erase(parts.begin());
+		for (entt::entity part : parts)
+			context.IDs[part] = GetPartID(registry, registry.get<PrefabPart>(part), root);
+		if (!CanContain(registry, parts, old->Path)) return false;
+
+		// The root as it is in the file
+		json first = old->Entities[0];
+		if (withRootValues)
+		{
+			json own;
+			WriteDifferences(own, registry, root, *old, context);
+			Filter(own, false);
+			json& components = first["Components"];
+			for (const auto& [name, object] : own["Components"].items())
+			{
+				if (object.is_object() && components[name].is_object()) components[name].update(object);
+				else components[name] = object;
+			}
+			components.update(own["Added"]);
+			for (const json& name : own["Removed"]) components.erase(name.get<std::string>());
+		}
+
+		json file;
+		WriteEntities(file, scene, parts, context, root);
+		file["Entities"].insert(file["Entities"].begin(), std::move(first));
+		if (!WriteJson(Paths::Resolve(old->Path), file)) return false;
+		const auto prefab = Assets::LoadPrefab(old->Path);
+		if (prefab->IsMissing) return false;
+
+		// A material that the root brought in is now one of the prefab. The parts get theirs from the update
+		MaterialMap materials;
+		for (size_t i = 0; i < context.Materials.size(); i++)
+			materials[context.Materials[i]] = prefab->Materials[i];
+		ReplaceMaterials(registry, root, materials);
+		UpdatePrefabs(scene);
+		VP_CORE_INFO("Saved {} entities to {}", prefab->Entities.size(), prefab->Path);
+		return true;
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**`context.IDs`** has the names in the file of this copy. A reference from the bulb to the shade is written with the IDs of `lamp.prefab`, also if the lamp stands on a desk.

**`first`** is the root as it is in the file already. Own values are put on top of it, if you asked for them.

**The other copies** follow with `UpdatePrefabs()`, because the file is a new object now. This copy is updated too. That sounds like a waste, but it is how it gets the materials that all copies share.

**`CanContain()` again.** Somebody can put a copy into a lamp, and change its file before you press the button. So the test for circles belongs here too.

---

## Step 6: Add and Revert

An entity that you put below a lamp belongs to the scene, and **Apply** leaves it out. That is what we want: a duck below one lamp should not appear below all of them. But sometimes you do want that. Then the entity has to become a part first:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 	{
 		UUID InFile;  // Its ID in the prefab file
 		entt::entity Copy = entt::null;  // The root of the copy. The parents do not tell which one it is (Chapter 60b)
+		bool IsNew = false;              // From AddToPrefab(), and not in the file yet (Chapter 60b)
 	};

 	// Connects an entity with its parent and its children (Chapter 53).
```

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	 */
 	VizEngine_API bool ApplyToPrefab(Scene& scene, entt::entity root, bool withRootValues = false);

+	/**
+	 * Make an entity of the scene that is directly below a copy a part of it, with everything below (Chapter 60b).
+	 * ApplyToPrefab() then writes it into the file. Until then, the scene cannot be saved.
+	 * @return False if that is not possible, for example for the active camera
+	 */
+	VizEngine_API bool AddToPrefab(Scene& scene, entt::entity entity);
+
 	/** The roots of all copies that the entity belongs to, from the inside to the outside (Chapter 60b). Can start with the entity itself. */
 	VizEngine_API std::vector<entt::entity> GetPrefabCopies(const Scene& scene, entt::entity entity);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		}
 	}

-	// The entities are now in the prefab file, under the ID that they had in the scene. Parents come first
-	static void MakeParts(entt::registry& registry, const std::vector<entt::entity>& entities, entt::entity copy)
+	// The entities are in the prefab file, or will be, under the ID that they had in the scene. Parents come first
+	static void MakeParts(entt::registry& registry, const std::vector<entt::entity>& entities, entt::entity copy, bool isNew)
 	{
 		for (entt::entity entity : entities)
 		{
 			if (entity == copy) continue;
 			UUID& id = registry.get<Identity>(entity).ID;
 			if (!registry.all_of<PrefabPart>(entity))  // Else it is a part of a copy inside
-				registry.emplace<PrefabPart>(entity, id, copy);
+				registry.emplace<PrefabPart>(entity, id, copy, isNew);
 			id = GetPartID(registry, registry.get<PrefabPart>(entity));
 		}
 	}
...
 			materials[context.Materials[i]] = prefab->Materials[i];
 		for (entt::entity each : saved)
 			ReplaceMaterials(registry, each, materials);
-		MakeParts(registry, saved, entity);
+		MakeParts(registry, saved, entity, false);
 		registry.emplace<PrefabCopy>(entity, prefab);
 		VP_CORE_INFO("Saved {} entities to {}", saved.size(), prefab->Path);
 		return true;
...
 		return true;
 	}

+	bool AddToPrefab(Scene& scene, entt::entity entity)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (!registry.valid(entity) || registry.all_of<PrefabPart>(entity)) return false;
+		const entt::entity root = scene.GetPrefabRoot(scene.GetParent(entity));
+		const std::vector<entt::entity> added = CollectSaved(scene, entity);
+		if (root == entt::null || added.empty() || !IsReady(registry.get<PrefabCopy>(root))
+			|| std::find(added.begin(), added.end(), scene.GetActiveCamera()) != added.end())
+		{
+			VP_CORE_ERROR("Cannot add this to a prefab. It is not directly below a copy, is not saved, or contains the active camera");
+			return false;
+		}
+		if (!CanContain(registry, added, registry.get<PrefabCopy>(root).Source->Path)) return false;
+
+		for (entt::entity each : added)
+			scene.GetID(each);
+		MakeParts(registry, added, root, true);
+		return true;
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**Not the camera.** With the next **Apply**, each lamp would have a camera.

There is a gap between **Add to Prefab** and **Apply**. The entity is a part, so the scene file leaves it out. The prefab file does not have it yet. If you save the scene now, it is in neither of the two, and lost. So we refuse, as for a missing prefab:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 			const auto* copy = registry.try_get<PrefabCopy>(entity);
 			if (!copy || !copy->Source->IsMissing) continue;
 			VP_CORE_ERROR("The scene is not saved, because {} is missing. Repair it and load the scene again, or delete the copy", copy->Source->Path);
+			return false;
+		}
+
+		// They would be in neither of the two files (Chapter 60b)
+		for (entt::entity entity : saved)
+		{
+			const auto* part = registry.try_get<PrefabPart>(entity);
+			if (!part || !part->IsNew) continue;
+			VP_CORE_ERROR("The scene is not saved, because {} has new parts. Apply them to the prefab, or revert the copy", registry.get<PrefabCopy>(part->Copy).Source->Path);
 			return false;
 		}

```

And if you do not like your changes at all, you want the lamp from the file back. That is an update with the same file, in which the root does not keep its own values:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	 */
 	VizEngine_API bool ApplyToPrefab(Scene& scene, entt::entity root, bool withRootValues = false);

+	/**
+	 * Throw away all changes of a copy, except for the Name, Transform, Disabled and hidden fields of its root (Chapter 60b).
+	 * What AddToPrefab() has added and ApplyToPrefab() has not written goes back to the scene.
+	 * @param root The root of a copy that is not inside another one
+	 */
+	VizEngine_API void RevertPrefab(Scene& scene, entt::entity root);
+
 	/**
 	 * Make an entity of the scene that is directly below a copy a part of it, with everything below (Chapter 60b).
 	 * ApplyToPrefab() then writes it into the file. Until then, the scene cannot be saved.
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return context;
 	}

-	static void UpdateCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab, FileContext& context)
+	static void UpdateCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab, FileContext& context, bool revert)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		const std::shared_ptr<const Prefab> old = registry.get<PrefabCopy>(root).Source;
...
 		for (const ComponentType& type : ComponentRegistry::GetAll())
 		{
 			if (!type.Saved || type.Name == "Transform" || prefab->Root.contains(type.Name) || !type.Has(registry, root)) continue;
-			if (old->Root.contains(type.Name)) type.Remove(registry, root);
+			if (revert ? !IsPersonal(type.Name) : old->Root.contains(type.Name)) type.Remove(registry, root);
 		}
 		json own;
 		WriteDifferences(own, registry, root, *old, context);
+		if (revert) Filter(own, true);
 		registry.remove<UnknownComponents>(root);

 		const UUID rootID = scene.GetID(root);
-		std::set<UUID> after;
+		std::set<UUID> before, after;
+		for (const UUID& id : CollectIDs(*old)) before.insert(UUID::Combine(rootID, id));
 		for (const UUID& id : CollectIDs(*prefab)) after.insert(UUID::Combine(rootID, id));

 		std::vector<entt::entity> parts, others;
...
 			UUID& id = registry.get<Identity>(parts[i]).ID;
 			if (after.contains(id))
 				existing[id] = parts[i];
-			else if (parts[i] != scene.GetActiveCamera())
+			else if (GetPrefabCopies(scene, parts[i]).back() != root)
+				id = GetPartID(registry, registry.get<PrefabPart>(parts[i]));  // In a copy that has just become one of the scene again, see below
+			else if (before.contains(id) && parts[i] != scene.GetActiveCamera())
 				gone.insert(parts[i]);
 			else
 			{
-				// We still need the camera. It belongs to the scene now
+				// AddToPrefab() without ApplyToPrefab(), or the camera. It belongs to the scene (again)
 				id = UUID::Create();
 				registry.remove<PrefabPart>(parts[i]);
 				others.push_back(parts[i]);
...
 			scene.GetID(entity);  // The roots can point to all of them
 		FileContext context = MakeSceneContext(registry);
 		for (entt::entity root : old)
-			UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context);
+			UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context, false);
+	}
+
+	void RevertPrefab(Scene& scene, entt::entity root)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const auto* copy = registry.valid(root) ? registry.try_get<PrefabCopy>(root) : nullptr;
+		if (!copy) return;
+		const auto prefab = Assets::GetPrefab(copy->Source->Path);
+		if (registry.all_of<PrefabPart>(root) || !IsComplete(*copy->Source) || !IsComplete(*prefab))
+		{
+			VP_CORE_ERROR("Cannot revert the copy of {}. It is inside another copy, or a file is missing", prefab->Path);
+			return;
+		}
+		FileContext context = MakeSceneContext(registry);
+		UpdateCopy(scene, root, prefab, context, true);
 	}

 	// =========================================================================
```

**`before`** tells two cases apart. A part that was in the old file and is not in the new one is gone. A part that was in *neither* comes from **Add to Prefab**. It is your work, so we do not delete it. It goes back to the scene.

---

## Step 7: The Sandbox

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			m_Scene.SetParent(entity, parents[current]);
 	}

-	// Where the entity comes from, if not from the scene file (Chapter 60)
+	// Where the entity comes from, if not from the scene file (Chapter 60), and the way back into that file (Chapter 60b)
 	void DrawPrefab(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
-		const std::string path = VizEngine::GetPrefabPath(m_Scene, entity);
-		if (path.empty())
+		// As for the scene: a file or a copy would lose the normal maps now
+		if (!m_EnableNormalMaps)
 		{
-			// The normal maps are missing in the materials while they are off
-			if (m_EnableNormalMaps && uiManager.Button("Save as Prefab"))
-				VizEngine::SaveAsPrefab(m_Scene, entity, m_PrefabPath);
+			uiManager.Text("Prefabs: not possible while the normal maps are off");
 			return;
 		}

-		uiManager.Text("From %s", Shorten(path).c_str());
-		if (m_Scene.GetPrefabRoot(entity) != entity)
-			uiManager.Text("Changes here are lost when the scene is loaded");
-		else if (uiManager.Button("Unpack"))
+		auto& registry = m_Scene.GetRegistry();
+		const bool isCopy = registry.all_of<VizEngine::PrefabCopy>(entity);
+		const bool isPart = registry.all_of<VizEngine::PrefabPart>(entity);  // The root of a copy inside another one is both
+		const std::vector<entt::entity> copies = VizEngine::GetPrefabCopies(m_Scene, entity);
+
+		if (copies.empty() && uiManager.Button("Save as Prefab"))
+			VizEngine::SaveAsPrefab(m_Scene, entity, m_PrefabPath);
+
+		// An entity of the scene that is directly below a copy
+		const std::string parentPath = VizEngine::GetPrefabPath(m_Scene, m_Scene.GetParent(entity));
+		if (!isPart && !parentPath.empty() && uiManager.Button("Add to Prefab"))
+			VizEngine::AddToPrefab(m_Scene, entity);
+
+		// One line for each file, from the inside to the outside
+		for (entt::entity root : copies)
+		{
+			const std::string label = "Apply to Prefab##" + std::to_string(entt::to_integral(root));
+			if (uiManager.Button(label.c_str()))
+				VizEngine::ApplyToPrefab(m_Scene, root);
+			uiManager.SameLine();
+			uiManager.Text("%s", Shorten(VizEngine::GetPrefabPath(m_Scene, root)).c_str());
+		}
+
+		// The values of an inner root are in the file around it
+		if (isPart)
+			uiManager.Text("Changes here are lost without Apply to\n%s", Shorten(isCopy ? parentPath : VizEngine::GetPrefabPath(m_Scene, entity)).c_str());
+		if (!isCopy) return;
+
+		// What this copy has for itself. Other copies get it only on request
+		const std::vector<std::string> ownValues = VizEngine::GetOwnValues(m_Scene, entity);
+		for (const std::string& value : ownValues)
+			uiManager.Text("Own value: %s", value.c_str());
+		if (!ownValues.empty() && uiManager.Button("Apply Root Values"))
+			VizEngine::ApplyToPrefab(m_Scene, entity, true);
+
+		// Only for the outermost copy. This entity stays, but parts below it can go
+		if (isPart) return;
+		if (uiManager.Button("Revert"))
+			VizEngine::RevertPrefab(m_Scene, entity);
+		uiManager.SameLine();
+		if (uiManager.Button("Unpack"))
 			VizEngine::UnpackPrefab(m_Scene, entity);
 	}

...
 		std::string id = VizEngine::Assets::FindID(surface);
 		uiManager.Text("Objects with this material: %d", users);
 		if (VizEngine::IsPrefabMaterial(m_Scene, entity, surface))  // Chapter 60
-			uiManager.Text("It belongs to the prefab. Changes are lost");
+			uiManager.Text("It belongs to the prefab. Changes are lost without Apply");

 		// A copy or a file would lose its normal map now
 		if (!m_EnableNormalMaps) return;
```

**`##`** in a label is not shown. ImGui needs a different label for each button (**Chapter 58**), and here we can have two with the same text.

**While the normal maps are off**, everything about prefabs waits. The switch takes the maps out of the materials, and a file would be written without them.

**Revert** and **Unpack** are only there for the outermost root. That entity stays in both cases, so the code below can go on using it.

| A part of a nested copy | The root of a copy with its own speed |
|---|---|
| ![The panel for a lamp inside of Lamps. There are two buttons Apply to Prefab, one for lamp.prefab and one for lamps.prefab, and a line that says where changes belong](../images/60b-panel-part.png) | ![The panel for a Lamp Pivot. It shows Own value: Spin.Speed, and the buttons Apply Root Values, Revert and Unpack](../images/60b-panel-root.png) |

---

## Step 8: Tests

This chapter has more special cases than any before, and most of them cannot be seen in a picture. The tests are long, so you do not have to type them. Download the file:

```bash
# Windows
curl.exe -L -o Tests\src\PrefabEditingTests.cpp https://github.com/altpsyche/vis-psyche/raw/b370973f2b2bc6e30be36c7a83169e751dcf4855/Tests/src/PrefabEditingTests.cpp

# Linux
curl -L -o Tests/src/PrefabEditingTests.cpp https://github.com/altpsyche/vis-psyche/raw/b370973f2b2bc6e30be36c7a83169e751dcf4855/Tests/src/PrefabEditingTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/SkyAtmosphereTests.cpp
     src/SceneFileTests.cpp
     src/PrefabTests.cpp
+    src/PrefabEditingTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

Read at least these two. The first one takes a part away that has a cup, a spoon and the camera below it:

```cpp
TEST_CASE_FIXTURE(PrefabEditFixture, "Entities of the scene and the camera survive a part that is gone")
{
	Write(Lamp, { LampRoot, LampBulb, Entity("c", "b", "Shade", 2) });
	const entt::entity copy = AddCopy(Lamp, "Copy");
	auto& place = Registry.get<Transform>(copy);
	place.Position = glm::vec3(5.0f, 1.0f, -2.0f);
	place.Rotation = glm::vec3(0.0f, 0.7f, 0.0f);
	place.Scale = glm::vec3(2.0f);
	const entt::entity cup = Add("Cup", Part(copy, "b"));
	const entt::entity spoon = Add("Spoon", cup);
	const entt::entity camera = Add("Camera", Part(copy, "c"));  // Deeper
	Registry.get<Transform>(cup).Position = glm::vec3(1.0f, 0.0f, 3.0f);
	Registry.get<Transform>(spoon).Position.x = 0.5f;
	Registry.get<Transform>(camera).Position.z = 4.0f;
	Registry.emplace<CameraLens>(camera);
	TestScene.SetActiveCamera(camera);
	const glm::vec3 placeOfCup = WorldPlace(cup), placeOfSpoon = WorldPlace(spoon), placeOfCamera = WorldPlace(camera);

	Change(Lamp, { LampRoot });
	REQUIRE(Registry.valid(cup));
	REQUIRE(Registry.valid(spoon));
	REQUIRE(Registry.valid(camera));
	CHECK(TestScene.GetActiveCamera() == camera);
	CHECK(TestScene.GetParent(cup) == copy);
	CHECK(TestScene.GetParent(camera) == copy);
	CHECK(TestScene.GetParent(spoon) == cup);
	CHECK(Near(WorldPlace(cup), placeOfCup));
	CHECK(Near(WorldPlace(spoon), placeOfSpoon));
	CHECK(Near(WorldPlace(camera), placeOfCamera));
	CHECK(TestScene.GetPrefabRoot(cup) == Nobody);

	SaveAndLoad();
	CHECK(TestScene.GetActiveCamera() == Find("Camera"));
	CHECK(TestScene.GetParent(Find("Cup")) == Find("Copy"));
}
```

`Change()` writes the file, loads it and calls `UpdatePrefabs()`. In the new file, the lamp has only its root.

The second one tries to lose an entity between **Add to Prefab** and **Apply**:

```cpp
TEST_CASE_FIXTURE(PrefabEditFixture, "New parts cannot get lost when the scene is saved before Apply")
{
	const entt::entity copy = AddCopy(Lamp, "Copy");
	const entt::entity cup = Add("Cup", copy);
	REQUIRE(AddToPrefab(TestScene, cup));
	CHECK_FALSE(SaveScene(SceneFile, TestScene));

	// The copy of a new part is new too
	const entt::entity second = TestScene.Duplicate(copy);
	for (entt::entity each : { copy, second })
	{
		CHECK_FALSE(SaveScene(SceneFile, TestScene));
		RevertPrefab(TestScene, each);
	}
	CHECK(Count("Cup") == 2);
	CHECK(TestScene.GetPrefabRoot(cup) == Nobody);
	SaveAndLoad();  // Entities of the scene again, with different IDs
	CHECK(Count("Cup") == 2);

	REQUIRE(AddToPrefab(TestScene, Find("Cup")));
	CHECK_FALSE(SaveScene(SceneFile, TestScene));
	REQUIRE(ApplyToPrefab(TestScene, GetPrefabCopies(TestScene, Find("Cup")).at(0)));
	CHECK(SaveScene(SceneFile, TestScene));
}
```

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Sandbox.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Sandbox
```

### Three lamps in one file

Now we make a prefab that contains prefabs. We need an entity that holds the lamps together:

1. Press **Add Cube**, and select the new cube. Give it the name **Lamps**, a **Position** of 0, 0, 0 and a **Scale** of 1, 1, 1. Press **Remove** at **MeshRenderer** and at **Spin**.
2. Press **Add Prefab** three times. Set the **Parent** of each lamp to **Lamps**. Then give them the heights 0, 0.8 and 1.6 in **Position**, with 0 for the other two numbers, and a different **Speed** in **Spin**.
3. Write `assets/prefabs/lamps.prefab` into the field **Prefab**, select **Lamps**, and press **Save as Prefab**.

Or download ours:

```bash
# Windows
curl.exe -L -o Sandbox\assets\prefabs\lamps.prefab https://github.com/altpsyche/vis-psyche/raw/b370973f2b2bc6e30be36c7a83169e751dcf4855/VizEngine/assets/prefabs/lamps.prefab

# Linux
curl -L -o Sandbox/assets/prefabs/lamps.prefab https://github.com/altpsyche/vis-psyche/raw/b370973f2b2bc6e30be36c7a83169e751dcf4855/VizEngine/assets/prefabs/lamps.prefab
```

Open the file. There is no light in it, and no mesh. This is one of the three lamps:

```json
{
  "ID": "f5aa7862-4a2f-47b9-8b3e-3ffc133641fb",
  "Parent": "9826b544-8052-46cd-99ca-d650b51abfbc",
  "Prefab": "assets/prefabs/lamp.prefab",
  "Components": {
    "Name": {
      "Value": "High"
    },
    "Transform": {
      "Position": [ 0.0, 1.6, 0.0 ]
    },
    "Spin": {
      "Speed": 1.6
    }
  }
}
```

![The scene at night. Three lamps float above each other between the bottle and the sphere. The object list shows Lamps with three copies below it, each marked as a prefab](../images/60b-nested.png)

### Check it

1. **Change one, change all.** Add a few lamps. Select the **Lamp** below one of them, and change **Diffuse** in **PointLight**. Only this one changes. Press **Apply to Prefab**. Now all have the new light, also those in **Lamps**, and each one keeps its place and its speed.
2. **Own values.** Select a **Lamp Pivot**, and change its **Speed**. The panel shows **Own value: Spin.Speed**. Press **Apply Root Values**. All lamps that had the old speed of the file take the new one. The line disappears, because the value is no longer different.
3. **Revert.** Change the speed again, and press **Revert**. The speed of the file is back, and the lamp stays where it is.
4. **Add something.** Press **Add Sphere**. Set its **Scale** to 0.3, and its **Parent** to a **Lamp Pivot**. Press **Add to Prefab**. Now try **Save Scene**, and look into the log: it is refused. Select the **Lamp Pivot**, and press **Apply to Prefab**. Every lamp has a sphere. Now you can save the scene.
5. **A circle.** Add a copy of `lamps.prefab`, set its **Parent** to a **Lamp Pivot**, and press **Add to Prefab**. The log says why that is not possible.
6. **Break the file.** Delete a bracket in `lamp.prefab`, and save. The path is in red, and all lamps stay as they are. Repair it, and they follow again.

At the end, you can get the old `lamp.prefab` back with the download from **Chapter 60**.

---

## What does it cost?

Measured on the processor in a release build, in a scene without meshes. The lamps are 3000 entities, and the desks 8000:

| | 1000 lamps | 1000 desks with two lamps each |
|---|---|---|
| Update after a change of the file | 4.7 ms | 13.9 ms |
| `UpdatePrefabs()` if nothing has changed | 0.003 ms | 0.005 ms |
| `GetOwnValues()` for the selected root | 0.4 ms | 1.1 ms |

If nothing has changed, we only compare two pointers for each copy. That is why we can afford to ask in every frame.

`GetOwnValues()` is slow for what it does. It makes a list of the IDs of *all* entities, because a root could have a reference to any of them. It runs only while the root of a copy is selected.

---

## Limits of the Method

- **There is no undo.** **Apply to Prefab** overwrites the file. Keep your assets in Git.
- **An update throws away changes that you have not applied.** That is true for the parts of *all* copies. If you change two lamps and apply one, the other loses its change.
- **Apply writes one file.** If you change the bulb of a lamp in **Lamps** and apply it to `lamps.prefab`, the bulb is not in that file, and the change is lost. The panel says which file a change belongs to.
- **The movement starts again.** After an update, the parts of all lamps go up and down in the same rhythm.
- **Apply writes the height that the lamp has at this moment.** Its offset is written too, so the two fit together. The numbers in the file just look strange.
- **A new scale for all lamps** is only possible in the text file, because the **Transform** of the root is personal.
- **After Add to Prefab and Apply, save the scene too.** In the old scene file, the entity is still one of the scene, so it would exist twice.
- **A missing file that comes back** needs **Load Scene**, as before. If it is a lamp on a desk, the desk waits too.
- **If two files contain each other**, both are broken. After you repair the inner one, save the outer one again too, so that it is read again.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The duck looks at nothing after a change of the file | The parts were deleted and created again | Look for the entity with the same ID, and use it |
| The program hangs while a prefab is loaded | Two files contain each other | A placeholder in the list before the file is read |
| A lamp jumps up or down when **Hover** is taken out of the file | The new position was read before the component was removed | Remove first, then read |
| Two parts do not change places | `SetParent()` refuses to put an entity below its own child | Detach all parts first |
| A cube below a lamp disappears | Its parent was a part that is gone | Move entities of the scene to the root before |
| After **Unpack** and a new start, a reference into a nested copy is empty | The hash gives another number if the levels are combined in another order | Compute the IDs of the inner parts again |
| A desk does not notice that its lamp has changed | Only the object of the lamp is new | `SetPrefab()` renews everything that contains it |
| A line that was deleted in the file still has its old value | The component was read on top of the old one | Set it to its defaults before |
| An entity is gone after **Add to Prefab** and **Save Scene** | It was in neither of the two files | Do not save before **Apply** |
| Values of the root count as "own" after each change | The root was compared with the new contents | Compare with `PrefabCopy::Source` before it is replaced |

---

## Milestone

**Chapter 60b Complete — Editing Prefabs**

At this point, your engine has:

**Copies that follow their file** while the program runs, and nobody who points to them notices.

**Apply and Revert**: the inspector is now an editor for prefabs.

**Prefabs made of prefabs**, with own values at each level.

---

## Exercises

1. **Take it back.** Before **Apply to Prefab** writes the file, keep its old text in memory, and add a button that writes it back. *Check:* make all lamps ten times brighter with one click, and undo it. All copies in the open scene must follow.
2. **Warn me first.** Applying one lamp throws away the changes in the others. Before that happens, count the copies that have changed parts, and show the number next to the button. A new copy in an empty `Scene` shows what an unchanged one looks like. *Check:* the lamps hover, and this changes them too. So set **Animation Speed** to 0 and click **Load Scene**. Then change two lamps. Each of them must say that one other copy would lose something.

---

## What's Next

In this chapter, we put lights, pivots and cameras into the scene that have no shape. You can only guess where they are.

**Chapter 61: Debug Drawing** draws lines, boxes and spheres for a single frame. It will show how far a light reaches, and what a camera sees.

> **Next:** [Chapter 61: Debug Drawing](61_DebugDrawing.md)

> **Previous:** [Chapter 60: Prefabs](60_Prefabs.md)

> **Index:** [Table of Contents](INDEX.md)
