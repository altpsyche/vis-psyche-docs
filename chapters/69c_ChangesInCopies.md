\newpage

# Chapter 69c: Changes in Copies

A street needs one lamp that does not work, and one house without a door. Until now, that was impossible: all copies of a prefab look the same. In this chapter, every part of a copy can be different.

---

## Introduction

Since **Chapter 60**, a scene file contains only a link for each copy of a prefab, and what is different at its *root*. That is why each lamp can have its own place. But everything below the root comes from the prefab file.

Open the street in the editor, and try to switch off the light of one lamp. The eye is gray, and the tooltip says that a scene does not save changes of the parts of a copy. The editor is honest, but it does not help you. There are two ways around it today, and both are bad:

- **Unpack.** The lamp becomes part of the scene, and does not follow its file any more.
- **A second prefab** for a lamp that is off. And a third one for a lamp that is off and leans to the side.

The Sandbox does not even warn you well. It lets you change a part, and the change is gone after the next loading. **Chapter 60b** said so in its limits.

**This chapter's solution** is to do for each part what we do for the root: save what is different. The difficult word is "different". Different from what? The root was easy, because its values are in the prefab file. The lamp on a desk has values from two files.

The idea to keep from this chapter:

> **A copy is an untouched copy plus a list of differences. To find the differences, make an untouched copy and compare.**

---

## What We're Building

![A street at night. The nearest lamp, on the left side of the picture, is dark. In the tree, its part Glow has a dot, and the lamp and a house have a ring](../images/69c-street.png)

| Class / File | Description |
|---|---|
| **Prefab** update | Knows how each part of an untouched copy looks. `RevertPart()` and `GetPartChanges()`. |
| **ComponentFile** update | `WriteDifferences()` for the parts too. |
| **SceneFile** update | `"Parts"` in the entry of a copy. |
| **SceneEditing** update | Parts can be renamed and deleted. |
| **HierarchyPanel** update | A mark at everything that is different. |
| **EntityCommands** update | A menu for prefabs, and a question before a file is written. |

---

## Background

### The new entry

A lamp whose light is off, and whose bulb has been deleted, looks like this in the scene file:

```json
{
  "ID": "5d0c...",
  "Prefab": "assets/prefabs/street_lamp.prefab",
  "Components": { "Transform": { "Position": [ -3.2, 0.0, 4.0 ] } },
  "Parts": {
    "91af...": { "Added": { "Disabled": {} } },
    "c27b...": null
  }
}
```

Each part has the same three groups as the root in **Chapter 60**: `Components` for other values, `Added` and `Removed` for whole components. `null` means that the part is gone. A part without changes is not in the list, and a copy without changed parts has no list.

The key is the ID that the part has in the *prefab file*. It is the same in all copies.

It is a key for one more reason. When we paste a text (**Chapter 69b**), we replace each ID that is a *value* in it. A key stays as it is, and this one must, because the prefab file does not change when somebody presses Ctrl+V.

### Where the original values come from

Think of a desk with two lamps on it. The lamp file says that the light has a range of 4. The desk file can say that the left lamp has another speed, and from this chapter on, also that its light has a range of 8. In the scene, somebody changes the range to 10.

```mermaid
flowchart LR
    A["Lamp file: 4"] --> B["Desk file: 8"]
    B --> C["Untouched desk: 8"]
    C -->|"compare"| D["Scene: 10"]
```

The original value is 8. To calculate it, we would have to put the files on top of each other, in the right order, for any number of files. But there is code that does exactly this: the code that makes a copy. So when a prefab is loaded, we make one copy of it that nobody sees, and write down all its values.

### What about the running game?

The lamp in the Sandbox goes up and down. Its position is never the one in the file. Is that a change?

The engine cannot know. A person has moved a lamp, or a behaviour has: both write a number into a `Transform`. We could say that nothing counts while the game runs. Then a door that is open closes when you change the prefab. We take the simple rule: **different is different.** It has a price, which you find under the limits.

---

## Step 1: An Untouched Copy

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff

 		// The prefabs inside, by path. If one of them changes, this one gets a new object too (Chapter 60b)
 		std::map<std::string, std::shared_ptr<const Prefab>> Nested;
+
+		// Like Root, for each part of an untouched copy, also inside of nested prefabs (Chapter 69c). By the ID in this file
+		std::map<UUID, json> Parts;
+		std::vector<std::shared_ptr<Material>> AllMaterials;  // First ours, then those of the nested prefabs
 	};

 	// False if the file is missing or makes no sense. The log says why
 	bool ReadPrefab(const std::filesystem::path& file, Prefab& prefab);
-	bool ConnectPrefab(Prefab& prefab);  // Fill in Nested and Root. False if it contains itself (Chapter 60b)
+	bool ConnectPrefab(Prefab& prefab);  // Fill in everything from Root on. False if it contains itself (Chapter 60b)

 	// Chapter 69b
 	bool IsComplete(const Prefab& prefab);  // No file is missing, also not inside
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return ConnectPrefab(prefab);
 	}

+	static void DescribeCopy(Prefab& prefab);  // Needs FillCopy()
+
 	bool ConnectPrefab(Prefab& prefab)
 	{
 		for (json& entry : prefab.Entities)
...
 			prefab.Nested[nested->Path] = nested;
 		}

-		entt::registry registry;  // Only for the root, see below
-		FileContext context;
-		context.HasMaterials = true;
-		context.Materials = prefab.Materials;
+		std::set<UUID> ids;
 		for (const UUID& id : CollectIDs(prefab))
 		{
-			const entt::entity entity = registry.create();
-			context.IDs[entity] = id;
-			if (context.Entities.try_emplace(id, entity).second) continue;
+			if (ids.insert(id).second) continue;
 			VP_CORE_ERROR("{}: two entities have the \"ID\" {}", prefab.Path, id.ToText());
 			return false;
 		}

-		// Not the text in the file: an angle can come back with another last digit (Chapter 58),
-		// and what the file leaves out has a default
-		const entt::entity first = context.Entities[prefab.RootID];
-		ReadComponents(FindObject(prefab.Entities[0], "Components"), registry, first, context);
-		prefab.Root = WriteComponents(registry, first, context);
+		DescribeCopy(prefab);
 		return true;
 	}

...
 		const entt::entity root = scene.CreateWithID(id);
 		FillCopy(scene, root, prefab, {});
 		return root;
+	}
+
+	// Root and Parts, from an untouched copy (Chapter 69c). Not the text in the file: an angle can come back with another
+	// last digit (Chapter 58), what the file leaves out has a default, and a nested copy has values from two files
+	static void DescribeCopy(Prefab& prefab)
+	{
+		prefab.AllMaterials = prefab.Materials;
+		for (const auto& [path, nested] : prefab.Nested)
+			prefab.AllMaterials.insert(prefab.AllMaterials.end(), nested->AllMaterials.begin(), nested->AllMaterials.end());
+
+		Scene scene;
+		entt::registry& registry = scene.GetRegistry();
+		const std::shared_ptr<const Prefab> self(std::shared_ptr<void>(), &prefab);  // Does not own it
+		const entt::entity root = CreateCopy(scene, self, UUID::Create());
+		std::vector<entt::entity> parts, others;
+		CollectParts(scene, root, parts, others);
+
+		FileContext context;
+		context.HasMaterials = true;
+		context.Materials = prefab.AllMaterials;
+		for (entt::entity entity : parts)
+			context.IDs[entity] = entity == root ? prefab.RootID : GetPartID(registry, registry.get<PrefabPart>(entity), root);
+		for (entt::entity entity : parts)
+			(entity == root ? prefab.Root : prefab.Parts[context.IDs[entity]]) = WriteComponents(registry, entity, context);
 	}

 	entt::entity AddPrefab(Scene& scene, const std::string& path)
```

`ConnectPrefab()` did this for the root, with an empty entity for everything that the root can point to. Now all these entities are real.

**Why a scene of its own?** The copy must not be seen, and must not have an ID that anybody could find. When the function ends, the scene is gone, and only the JSON stays.

**One list of materials.** Materials without a file have no name that we could write. They are numbers in a list (**Chapter 59**), and each prefab has its own list. The desk has a material 0, and so does the lamp. If we compared only numbers, the lamp could get the wood of the desk, and we would not notice. In `AllMaterials`, each material of the desk and of everything inside has a number of its own.

**`self`** is a pointer that does not own the prefab. `CreateCopy()` wants a `shared_ptr`, but this prefab belongs to somebody else, who is just making it.

---

## Step 2: Write and Read the Differences

`WriteDifferences()` worked for the root. It gets the entity and the root now, and looks for the original of this entity:

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 	// The ID of a part in the scene, or in the file of a copy further out (Chapter 60b)
 	UUID GetPartID(const entt::registry& registry, const PrefabPart& part, entt::entity fileOf = entt::null);

-	// The root of a copy as an entry of a scene file: only what is different from the prefab (Chapter 60)
-	void WriteDifferences(json& entry, entt::registry& registry, entt::entity root, const Prefab& prefab, FileContext& context);
-	void ReadDifferences(const json& entry, entt::registry& registry, entt::entity root, const FileContext& context);
+	// The root of a copy (Chapter 60) or one of its parts (Chapter 69c): only what is different from the prefab
+	void WriteDifferences(json& entry, entt::registry& registry, entt::entity entity, entt::entity root, const Prefab& prefab, FileContext& context);
+	void ReadDifferences(const json& entry, entt::registry& registry, entt::entity entity, const FileContext& context);
+
+	// The whole copy as an entry of a scene file or of a prefab file: the root, and "Parts" (Chapter 69c)
+	void WriteCopy(json& entry, Scene& scene, entt::entity root, FileContext& context);
+	void ReadCopy(const json& entry, Scene& scene, entt::entity root, const FileContext& context);
+	void RemoveParts(const json& entry, Scene& scene, entt::entity root);  // Those that the entry says are gone. Comes before ReadCopy()

 	// The parts of a scene file that a prefab file has too (Chapter 60)
 	std::vector<entt::entity> CollectSaved(const Scene& scene, entt::entity entity);  // With everything below it
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 	}

 	// =========================================================================
-	// The root of a copy (Chapter 60)
-	// =========================================================================
-
-	void WriteDifferences(json& entry, entt::registry& registry, entt::entity root, const Prefab& prefab, FileContext& context)
-	{
-		if (!context.IsQuiet) ComponentRegistry::WarnAboutUnknown(registry, root);
+	// The root of a copy (Chapter 60), or one of its parts (Chapter 69c)
+	// =========================================================================
+
+	void WriteDifferences(json& entry, entt::registry& registry, entt::entity entity, entt::entity root, const Prefab& prefab, FileContext& context)
+	{
+		if (!context.IsQuiet) ComponentRegistry::WarnAboutUnknown(registry, entity);
+		const bool isRoot = entity == root;
+		const json& original = isRoot ? prefab.Root : prefab.Parts.at(GetPartID(registry, registry.get<PrefabPart>(entity), root));
 		json components = json::object(), added = json::object(), removed = json::array();

 		// While we compare, a material of the prefab has the number that it has there
-		std::vector<std::shared_ptr<Material>> prefabMaterials = prefab.Materials;
+		std::vector<std::shared_ptr<Material>> prefabMaterials = prefab.AllMaterials;

 		for (const ComponentType& type : ComponentRegistry::GetAll())
 		{
 			if (!type.Saved) continue;
-			const auto inFile = prefab.Root.find(type.Name);
-			if (!type.Has(registry, root))
-			{
-				if (inFile != prefab.Root.end()) removed.push_back(type.Name);
+			const auto inFile = original.find(type.Name);
+			if (!type.Has(registry, entity))
+			{
+				if (inFile != original.end()) removed.push_back(type.Name);
 				continue;
 			}

 			json object = json::object();
-			void* component = type.Find(registry, root);
+			void* component = type.Find(registry, entity);
 			for (const ComponentField& field : type.Fields)
 			{
 				const FieldValue value = field.Get(component);
-				if (inFile != prefab.Root.end() && !field.Hidden)  // Hidden fields always belong to the copy
+				if (inFile != original.end() && !(field.Hidden && isRoot))  // Hidden fields of the root always belong to the copy
 				{
 					json mine = json::object();
 					std::swap(context.Materials, prefabMaterials);
...
 				std::visit(FieldWriter{ field, object, registry, context }, value);
 			}

-			if (inFile == prefab.Root.end())
+			if (inFile == original.end())
 				added[type.Name] = object;
 			else if (!object.empty())
 				components[type.Name] = object;
 		}

 		// Nobody can change these, so they differ only if the scene file said so
-		if (const auto* unknown = registry.try_get<UnknownComponents>(root))
+		if (const auto* unknown = registry.try_get<UnknownComponents>(entity))
 		{
 			for (const auto& [name, text] : unknown->Texts)
 			{
 				const json object = json::parse(text);
-				const auto inFile = prefab.Root.find(name);
-				if (inFile == prefab.Root.end())
+				const auto inFile = original.find(name);
+				if (inFile == original.end())
 					added[name] = object;
 				else if (object != *inFile)
 					components[name] = object;
 			}
 		}
-		for (const auto& [name, object] : prefab.Root.items())
-		{
-			const auto* unknown = registry.try_get<UnknownComponents>(root);
+		for (const auto& [name, object] : original.items())
+		{
+			const auto* unknown = registry.try_get<UnknownComponents>(entity);
 			if (!ComponentRegistry::Find(name) && !(unknown && unknown->Texts.contains(name)))
 				removed.push_back(name);
 		}

-		entry["Components"] = std::move(components);
+		if (isRoot || !components.empty()) entry["Components"] = std::move(components);
 		if (!added.empty()) entry["Added"] = std::move(added);
 		if (!removed.empty()) entry["Removed"] = std::move(removed);
 	}

-	void ReadDifferences(const json& entry, entt::registry& registry, entt::entity root, const FileContext& context)
+	void ReadDifferences(const json& entry, entt::registry& registry, entt::entity entity, const FileContext& context)
 	{
 		auto has = [&](const std::string& name)
 		{
-			if (const ComponentType* type = ComponentRegistry::Find(name)) return type->Has(registry, root);
-			const auto* unknown = registry.try_get<UnknownComponents>(root);
+			if (const ComponentType* type = ComponentRegistry::Find(name)) return type->Has(registry, entity);
+			const auto* unknown = registry.try_get<UnknownComponents>(entity);
 			return unknown && unknown->Texts.contains(name);
 		};

...
 				if (!name.is_string() || name == "Transform" || !has(name.get<std::string>())) continue;

 				if (const ComponentType* type = ComponentRegistry::Find(name.get<std::string>()))
-					type->Remove(registry, root);
+					type->Remove(registry, entity);
 				else
-					registry.get<UnknownComponents>(root).Texts.erase(name.get<std::string>());
+					registry.get<UnknownComponents>(entity).Texts.erase(name.get<std::string>());
 			}
 		}

...
 			{
 				if (has(name)) existing[name] = object;
 			}
-			ReadComponents(existing, registry, root, context);
+			ReadComponents(existing, registry, entity, context);
 		}
 		if (const auto added = entry.find("Added"); added != entry.end() && added->is_object())
-			ReadComponents(*added, registry, root, context);
+			ReadComponents(*added, registry, entity, context);
 	}

 	// =========================================================================
```

**Hidden fields** are written always for the root and only if they are different for a part. The root had to, because `SaveAsPrefab()` takes them out of the file. The parts keep theirs.

Now the functions for the whole copy:

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 			RemoveOthers(registry, entity, nested ? nested->Root : FindObject(entry, "Components"), FindObject(entry, "Added"));
 			registry.remove<PrefabCopy>(entity);
 			if (!nested) continue;
-			for (const auto& [inside, each] : FillCopy(scene, entity, nested, existing))
-			{
-				if (each != entity) context.Entities[UUID::Combine(part.InFile, inside)] = each;
+			const std::map<UUID, entt::entity> all = FillCopy(scene, entity, nested, existing);
+			RemoveParts(entry, scene, entity);  // Chapter 69c
+			for (const auto& [inside, each] : all)
+			{
+				if (each != entity && registry.valid(each)) context.Entities[UUID::Combine(part.InFile, inside)] = each;
 			}
 		}

...
 			const json& entry = prefab->Entities[i];
 			if (i > 0 && registry.all_of<PrefabCopy>(entities[i]))
 			{
-				ReadDifferences(entry, registry, entities[i], context);
+				ReadCopy(entry, scene, entities[i], context);
 				continue;
 			}

...
 			context.IDs[entity] = entity == root ? prefab.RootID : GetPartID(registry, registry.get<PrefabPart>(entity), root);
 		for (entt::entity entity : parts)
 			(entity == root ? prefab.Root : prefab.Parts[context.IDs[entity]]) = WriteComponents(registry, entity, context);
+	}
+
+	// =========================================================================
+	// Changes in a copy (Chapter 69c)
+	// =========================================================================
+
+	// Those that are in the prefab file, by their ID there
+	static std::map<UUID, entt::entity> FindParts(const Scene& scene, entt::entity root, const Prefab& prefab)
+	{
+		std::vector<entt::entity> parts, others;
+		CollectParts(scene, root, parts, others);
+		std::map<UUID, entt::entity> found;
+		for (size_t i = 1; i < parts.size(); i++)
+		{
+			const UUID id = GetPartID(scene.GetRegistry(), scene.GetRegistry().get<PrefabPart>(parts[i]), root);
+			if (prefab.Parts.contains(id)) found[id] = parts[i];
+		}
+		return found;
+	}
+
+	void WriteCopy(json& entry, Scene& scene, entt::entity root, FileContext& context)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const Prefab& prefab = *registry.get<PrefabCopy>(root).Source;
+		WriteDifferences(entry, registry, root, root, prefab, context);
+
+		const std::map<UUID, entt::entity> found = FindParts(scene, root, prefab);
+		json parts = json::object();
+		for (const auto& [id, original] : prefab.Parts)
+		{
+			const auto part = found.find(id);
+			json own;  // null: the part is gone
+			if (part != found.end())
+			{
+				own = json::object();
+				WriteDifferences(own, registry, part->second, root, prefab, context);
+				if (own.empty()) continue;
+			}
+			parts[id.ToText()] = std::move(own);
+		}
+		if (!parts.empty()) entry["Parts"] = std::move(parts);
+	}
+
+	void RemoveParts(const json& entry, Scene& scene, entt::entity root)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const std::map<UUID, entt::entity> found = FindParts(scene, root, *registry.get<PrefabCopy>(root).Source);
+		for (const auto& [key, own] : FindObject(entry, "Parts").items())
+		{
+			const auto id = own.is_null() ? UUID::FromText(key) : std::nullopt;
+			const auto part = id ? found.find(*id) : found.end();
+			if (part == found.end() || !registry.valid(part->second)) continue;
+
+			// With everything below, also what the prefab file has got there since then
+			std::vector<entt::entity> parts, others;
+			CollectParts(scene, part->second, parts, others);
+			for (entt::entity each : parts)
+				registry.destroy(each);
+		}
+	}
+
+	void ReadCopy(const json& entry, Scene& scene, entt::entity root, const FileContext& context)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const Prefab& prefab = *registry.get<PrefabCopy>(root).Source;
+		ReadDifferences(entry, registry, root, context);
+
+		const std::map<UUID, entt::entity> found = FindParts(scene, root, prefab);
+		for (const auto& [key, own] : FindObject(entry, "Parts").items())
+		{
+			const auto id = UUID::FromText(key);
+			if (const auto part = id ? found.find(*id) : found.end(); part != found.end())
+				ReadDifferences(own, registry, part->second, context);
+			else if (!own.is_null())
+				VP_CORE_WARN("{} has no part {}. What was different there is left out", prefab.Path, key);
+		}
 	}

 	entt::entity AddPrefab(Scene& scene, const std::string& path)
...
 			if (revert ? !IsPersonal(type.Name) : old->Root.contains(type.Name)) type.Remove(registry, root);
 		}
 		json own;
-		WriteDifferences(own, registry, root, *old, context);
+		WriteDifferences(own, registry, root, root, *old, context);
 		if (revert) Filter(own, true);
 		registry.remove<UnknownComponents>(root);

...
 		json own;
 		FileContext context = MakeSceneContext(registry);
 		context.IsQuiet = true;
-		WriteDifferences(own, registry, root, *copy->Source, context);
+		WriteDifferences(own, registry, root, root, *copy->Source, context);
 		Filter(own, false);

 		std::vector<std::string> names;
...
 		if (withRootValues)
 		{
 			json own;
-			WriteDifferences(own, registry, root, *old, context);
+			WriteDifferences(own, registry, root, root, *old, context);
 			Filter(own, false);
 			json& components = first["Components"];
 			for (const auto& [name, object] : own["Components"].items())
```

**`RemoveParts()` comes first**, in a function of its own. After it, all other code fills its list of entities, and an entity that is gone is not in there. A reference to it is empty then, as with any other entity that does not exist.

**The same in a prefab file.** `FillCopy()` reads the entry of a lamp in the desk file with the same two functions. So a desk can have a lamp without a bulb, and all its copies have it too.

**Update `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```diff
 	/**
 	 * Write all entities except those that are Transient or below one. The scene is saved as it is now.
 	 * Files of materials are not written, see Assets::SaveMaterial().
-	 * A copy of a prefab is saved as a link with the values of its root (Chapter 60). Changes of the entities
-	 * inside are lost. If the prefab file is missing, nothing is saved, because something would get lost.
+	 * A copy of a prefab is saved as a link (Chapter 60) with everything that is different at its root and
+	 * at its parts (Chapter 69c). If the prefab file is missing, nothing is saved, because something would get lost.
 	 * @return False if that is not possible. Then the old file is unchanged
 	 */
 	VizEngine_API bool SaveScene(const std::filesystem::path& file, Scene& scene);
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff

 namespace VizEngine
 {
-	// Goes up when an older engine would read a new file in the wrong way. 2: links to prefabs (Chapter 60)
-	static constexpr int s_Version = 2;
+	// Goes up when an older engine would read a new file in the wrong way. 2: links to prefabs (Chapter 60),
+	// 3: changed parts of their copies (Chapter 69c)
+	static constexpr int s_Version = 3;

 	// The entity and everything below it, as in the object list. A parent comes before its children
 	static void Collect(const Scene& scene, entt::entity entity, std::vector<entt::entity>& saved)
...
 			if (const auto* link = registry.try_get<PrefabCopy>(entity))
 			{
 				entry["Prefab"] = link->Source->Path;
-				WriteDifferences(entry, registry, entity, *link->Source, context);
+				WriteCopy(entry, scene, entity, context);
 			}
 			else
 				entry["Components"] = WriteComponents(registry, entity, context);
...

 			// The whole copy, because the scene can point to what is inside (Chapter 60)
 			created.push_back(CreateCopy(scene, Assets::GetPrefab(link->get<std::string>()), *id));
+			RemoveParts(entry, scene, created.back());  // Before somebody can find them
 			for (entt::entity part : CollectSaved(scene, created.back()))
 				context.Entities[scene.GetID(part)] = part;
 		}
...
 		{
 			const json& entry = root["Entities"][i];
 			if (registry.all_of<PrefabCopy>(created[i]))
-				ReadDifferences(entry, registry, created[i], context);
+				ReadCopy(entry, scene, created[i], context);
 			else if (const auto components = entry.find("Components"); components != entry.end() && components->is_object())
 				ReadComponents(*components, registry, created[i], context);
 		}
```

**Version 3.** An engine from yesterday would read the new file without an error, leave out `"Parts"`, and delete all changes with the next saving. With the new number, it refuses the file. Old files are read as before.

Do not run the tests yet. Some of them say that changes get lost, and they are wrong now. We correct them in Step 5.

---

## Step 3: The File Changes

If somebody changes the prefab file, `UpdateCopy()` brings each copy up to date (**Chapter 60b**). It writes down what is different at the root, fills the copy with the new contents, and reads the differences again. We do the same with the whole copy:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	/**
 	 * Bring all copies up to date whose file has changed, or a file inside of it (Chapter 60b). Call it once per frame,
 	 * before Scene::UpdateWorldTransforms(). Entities that are still in the file keep their handle,
-	 * and the roots keep their own values. Other changes of the parts are lost.
+	 * and all of them keep their own values (Chapter 69c).
 	 * All behaviours of the copy end before, and start again (Chapter 66).
 	 */
 	VizEngine_API void UpdatePrefabs(Scene& scene);
...
 	VizEngine_API bool ApplyToPrefab(Scene& scene, entt::entity root, bool withRootValues = false);

 	/**
-	 * Throw away all changes of a copy, except for the Name, Transform, Disabled and hidden fields of its root (Chapter 60b).
+	 * Throw away all changes of a copy and its parts, except for the Name, Transform, Disabled and hidden fields of its root (Chapter 60b).
 	 * What AddToPrefab() has added and ApplyToPrefab() has not written goes back to the scene.
 	 * @param root The root of a copy that is not inside another one
 	 */
 	VizEngine_API void RevertPrefab(Scene& scene, entt::entity root);
+
+	/** Throw away the changes of a single part (Chapter 69c). Parts below it that are gone only come back with the whole copy. */
+	VizEngine_API void RevertPart(Scene& scene, entt::entity part);

 	/**
 	 * Make an entity of the scene that is directly below a copy a part of it, with everything below (Chapter 60b).
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return context;
 	}

-	static void UpdateCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab, FileContext& context, bool revert)
+	// What gets the values of the file again: nothing, one part (Chapter 69c), or everything
+	struct Reverted
+	{
+		bool IsAll = false;
+		std::string Part = "";  // Its ID in the file
+	};
+
+	static void UpdateCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab, FileContext& context, const Reverted& reverted)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		{
...
 		for (const ComponentType& type : ComponentRegistry::GetAll())
 		{
 			if (!type.Saved || type.Name == "Transform" || prefab->Root.contains(type.Name) || !type.Has(registry, root)) continue;
-			if (revert ? !IsPersonal(type.Name) : old->Root.contains(type.Name)) type.Remove(registry, root);
+			if (reverted.IsAll ? !IsPersonal(type.Name) : old->Root.contains(type.Name)) type.Remove(registry, root);
+		}
+		for (const auto& [id, part] : FindParts(scene, root, *old))  // The same for each part (Chapter 69c)
+		{
+			const auto now = prefab->Parts.find(id);
+			if (now == prefab->Parts.end()) continue;
+			for (const ComponentType& type : ComponentRegistry::GetAll())
+			{
+				if (type.Saved && type.Name != "Transform" && type.Has(registry, part)
+					&& old->Parts.at(id).contains(type.Name) && !now->second.contains(type.Name))
+					type.Remove(registry, part);
+			}
 		}
 		json own;
-		WriteDifferences(own, registry, root, root, *old, context);
-		if (revert) Filter(own, true);
+		WriteCopy(own, scene, root, context);
+		if (reverted.IsAll)
+		{
+			Filter(own, true);
+			own.erase("Parts");
+		}
+		else if (own.contains("Parts"))
+			own["Parts"].erase(reverted.Part);
 		registry.remove<UnknownComponents>(root);

 		const UUID rootID = scene.GetID(root);
...
 			registry.destroy(part);

 		FillCopy(scene, root, prefab, existing);
-		ReadDifferences(own, registry, root, context);
+		RemoveParts(own, scene, root);
+		ReadCopy(own, scene, root, context);
 		for (size_t i = 0; i < others.size(); i++)
 			scene.SetParent(others[i], parents[i], false);
 	}
...
 		FileContext context = MakeSceneContext(registry);
 		for (entt::entity root : old)
 			if (registry.valid(root))  // The behaviours of another copy can have removed it (Chapter 66)
-				UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context, false);
+				UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context, {});
 	}

 	void RevertPrefab(Scene& scene, entt::entity root)
...
 			return;
 		}
 		FileContext context = MakeSceneContext(registry);
-		UpdateCopy(scene, root, prefab, context, true);
+		UpdateCopy(scene, root, prefab, context, { .IsAll = true });
+	}
+
+	void RevertPart(Scene& scene, entt::entity part)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (!registry.valid(part) || !registry.all_of<PrefabPart>(part)) return;
+		const entt::entity root = GetPrefabCopies(scene, part).back();
+		const std::shared_ptr<const Prefab> prefab = registry.get<PrefabCopy>(root).Source;
+		if (!IsReady(registry.get<PrefabCopy>(root)))
+		{
+			VP_CORE_ERROR("Cannot revert a part of {}. A file is missing or has just changed", prefab->Path);
+			return;
+		}
+		FileContext context = MakeSceneContext(registry);
+		UpdateCopy(scene, root, prefab, context, { .Part = GetPartID(registry, registry.get<PrefabPart>(part), root).ToText() });
 	}

 	// =========================================================================
...
 		const auto prefab = Assets::LoadPrefab(old->Path);
 		if (prefab->IsMissing) return false;

-		// A material that the root brought in is now one of the prefab. The parts get theirs from the update
+		// A material that this copy brought in is now one of the prefab
 		MaterialMap materials;
 		for (size_t i = 0; i < context.Materials.size(); i++)
 			materials[context.Materials[i]] = prefab->Materials[i];
 		ReplaceMaterials(registry, root, materials);
+		for (entt::entity part : parts)  // Else it would count as a change (Chapter 69c)
+			ReplaceMaterials(registry, part, materials);
 		UpdatePrefabs(scene);
 		VP_CORE_INFO("Saved {} entities to {}", prefab->Entities.size(), prefab->Path);
 		return true;
```

**Compare with the old, put on top of the new.** Somebody has changed the light of this lamp, and the new file has another height. The light differs from the *old* file, so it is in the list. The height does not, so the lamp takes the new one.

**Revert is an update that forgets.** To revert one part, we take it out of the list. To revert everything, we take out the whole list. There is no second way to restore a value.

**A component that leaves the file** is removed before we compare. Without this, a lamp whose `Hover` is taken out of the file would stay at the height where it was just hovering, because that would look like a change. **Chapter 60b** had the same problem at the root.

**Apply needs a new line.** Give the bulb another material, and apply it. The file gets the material, and loading the file makes a *new* object from it. The bulb still has the old object. That did not matter as long as the update overwrote all parts. Now it would look like a change, so we exchange the object.

---

## Step 4: What Has Changed?

The editor wants to show it, so we need a list:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 #pragma once

 #include "VizEngine/Core.h"
+#include "VizEngine/Core/UUID.h"
 #include <entt/entity/entity.hpp>
+#include <map>
 #include <memory>
 #include <string>
 #include <vector>
...
 	/** Throw away the changes of a single part (Chapter 69c). Parts below it that are gone only come back with the whole copy. */
 	VizEngine_API void RevertPart(Scene& scene, entt::entity part);

+	/** What is different at a part, or at the root of a copy (Chapter 69c). */
+	struct PartChanges
+	{
+		std::vector<std::string> Values;  // Of a part, such as "PointLight.Range"
+		std::vector<std::string> Gone;    // Of an outermost root: the names of the parts that are gone
+	};
+
+	/** All changes of parts in the scene, by the ID of the entity (Chapter 69c). Not for each frame. */
+	VizEngine_API std::map<UUID, PartChanges> GetPartChanges(Scene& scene);
+
 	/**
 	 * Make an entity of the scene that is directly below a copy a part of it, with everything below (Chapter 60b).
 	 * ApplyToPrefab() then writes it into the file. Until then, the scene cannot be saved.
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		UpdateCopy(scene, root, prefab, context, { .Part = GetPartID(registry, registry.get<PrefabPart>(part), root).ToText() });
 	}

+	// "Spin.Speed" for a changed field, "Spin" for a component that is new or gone
+	static std::vector<std::string> ListValues(const json& own)
+	{
+		std::vector<std::string> names;
+		for (const auto& [name, object] : FindObject(own, "Components").items())
+		{
+			if (!object.is_object()) names.push_back(name);
+			else for (const auto& [field, value] : object.items()) names.push_back(name + "." + field);
+		}
+		for (const auto& [name, object] : FindObject(own, "Added").items()) names.push_back(name);
+		for (const json& name : own.value("Removed", json::array())) names.push_back(name.get<std::string>());
+		return names;
+	}
+
+	std::map<UUID, PartChanges> GetPartChanges(Scene& scene)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		FileContext context = MakeSceneContext(registry);
+		context.IsQuiet = true;
+		std::map<UUID, PartChanges> changes;
+		for (auto [root, copy] : registry.view<PrefabCopy>(entt::exclude<PrefabPart>).each())
+		{
+			json entry;
+			WriteCopy(entry, scene, root, context);
+			for (const auto& [key, own] : FindObject(entry, "Parts").items())
+			{
+				const UUID id = *UUID::FromText(key);
+				const UUID rootID = registry.get<Identity>(root).ID;
+				if (own.is_null())
+				{
+					const json& name = FindObject(copy.Source->Parts.at(id), "Name");
+					changes[rootID].Gone.push_back(name.value("Value", key));
+				}
+				else
+					changes[UUID::Combine(rootID, id)].Values = ListValues(own);
+			}
+		}
+		return changes;
+	}
+
 	// =========================================================================
 	// Changes go into the file (Chapter 60b)
 	// =========================================================================
...
 		WriteDifferences(own, registry, root, root, *copy->Source, context);
 		Filter(own, false);

-		std::vector<std::string> names;
-		for (const auto& [name, object] : own["Components"].items())
-		{
-			if (!object.is_object()) names.push_back(name);
-			else for (const auto& [field, value] : object.items()) names.push_back(name + "." + field);
-		}
-		for (const auto& [name, object] : own["Added"].items()) names.push_back(name);
-		for (const json& name : own["Removed"]) names.push_back(name.get<std::string>());
-		return names;
+		return ListValues(own);
 	}

 	bool ApplyToPrefab(Scene& scene, entt::entity root, bool withRootValues)
```

A part that is gone has no line in a tree. So the root of the copy has the names of all that are missing. The names come from the untouched copy.

---

## Step 5: Tests

First the old tests. Those that expected a loss say now what is kept:

**Update `Tests/src/BehaviourTests.cpp`:**

```diff
 	CHECK(Get(added).GetState() == BehaviourState::On);

 	CHECK(Get(Root).Value == 9);
-	CHECK(Get(Part).Value == 0);  // Parts always follow the file
+	CHECK(Get(Part).Value == 9);  // A part keeps its values too (Chapter 69c)
 	CHECK(Get(Root).GetState() == BehaviourState::New);
 	CHECK(Registry.get<TestShutter>(Root).GetState() == BehaviourState::New);
 	CHECK(Switch() == "SESE");
...
 	CHECK(Registry.valid(Root) != wholeCopy);
 	CHECK_FALSE(Registry.valid(Part));
 	if (!wholeCopy)
-		CHECK(TestScene.GetChildren(Root).size() == 1);  // The file says that there is one
+		CHECK(TestScene.GetChildren(Root).size() == (revert ? 1 : 0));  // That it is gone is a change too (Chapter 69c)
 }

 TEST_CASE_FIXTURE(BehaviourPrefabFixture, "Two copies can remove each other while their prefab changes")
```

**Update `Tests/src/PrefabTests.cpp`:**

```diff
 TEST_CASE_FIXTURE(PrefabFixture, "A scene of Chapter 59 still loads")
 {
 	REQUIRE(SaveScene(SceneFile, TestScene));
-	Replace(SceneFile, "\"Version\": 2", "\"Version\": 1");
+	Replace(SceneFile, "\"Version\": 3", "\"Version\": 1");
 	REQUIRE(LoadScene(SceneFile, TestScene));
 	CHECK(TestScene.GetParent(Find("Bulb")) == Find("Pivot"));
 }
```

**Update `Tests/src/SceneFileTests.cpp`:**

```diff
 	const entt::entity entity = Add("Still here");
 	CHECK_FALSE(LoadScene(File, TestScene));  // There is no file yet
 	for (const char* text : { "", "{ \"Version\": 1, \"Entities\": [", "[]", "{}", "{ \"Version\": 1, \"Entities\": 5 }",
-		"{ \"Entities\": [] }", "{ \"Version\": 3, \"Entities\": [] }" })
+		"{ \"Entities\": [] }", "{ \"Version\": 99, \"Entities\": [] }" })
 	{
 		CAPTURE(text);
 		CHECK_FALSE(Load(text));
```

In `PrefabEditingTests.cpp`, the new tests come at the end:

**Update `Tests/src/PrefabEditingTests.cpp`:**

```diff
 		Registry.get<PrefabEditHover>(part).Offset = 0.5f;
 	}

-	// It stays at the shade: the offset and the place both start again
+	// It stays at the shade, with the offset and the place (Chapter 69c)
 	Change(Lamp, { LampRoot, Entity("b", "a", "Bulb", 6), Entity("c", "a", "Shade", 2, hover) });
 	CHECK_FALSE(Registry.all_of<PrefabEditHover>(bulb));
 	CHECK(Height(bulb) == 6.0f);
-	CHECK(Registry.get<PrefabEditHover>(shade).Offset == 0.0f);
-	CHECK(Height(shade) == 2.0f);
+	CHECK(Registry.get<PrefabEditHover>(shade).Offset == 0.5f);
+	CHECK(Height(shade) == 2.5f);

 	// The whole part goes
-	Height(shade) += 0.5f;
-	Registry.get<PrefabEditHover>(shade).Offset = 0.5f;
 	Change(Lamp, { LampRoot, Entity("b", "a", "Bulb", 6) });
 	CHECK_FALSE(Registry.valid(shade));
 	CHECK(Height(bulb) == 6.0f);
...
 	Height(bulb) = 1.5f;
 	Height(copy) = 6.0f;
 	Speed(copy) = 9.0f;
-	Range(otherBulb) = 99.0f;  // Not applied, so it gets lost
+	Range(otherBulb) = 99.0f;  // Not applied, so it belongs to this copy (Chapter 69c)

 	REQUIRE(ApplyToPrefab(TestScene, copy));
 	UpdatePrefabs(TestScene);
 	CHECK(Part(copy, "b") == bulb);
 	CHECK(Part(other, "b") == otherBulb);
 	CHECK(Range(bulb) == 8.0f);
-	CHECK(Range(otherBulb) == 8.0f);
+	CHECK(Range(otherBulb) == 99.0f);
 	CHECK(Target(otherBulb) == other);
 	CHECK(Target(bulb) == copy);
 	CHECK(Target(Part(other, "c")) == otherBulb);
...

 	// The same from the file
 	SaveAndLoad();
-	CHECK(Range(Part(Find("Other"), "b")) == 8.0f);
+	CHECK(Range(Part(Find("Other"), "b")) == 99.0f);
 	CHECK(Target(Part(Find("Other"), "b")) == Find("Other"));
 	CHECK(Speed(Find("Mine")) == 9.0f);
 }
...
 	const entt::entity lamp = AddCopy(Lamp, "Lamp"), desk = AddCopy(Desk, "Desk"), other = AddCopy(Desk, "Other");
 	const std::string inner = Read(Lamp);

-	// The outer file has the values of the nested roots, but not what is below them
+	// The outer file has the values of the nested roots, and of what is below them (Chapter 69c)
 	Speed(Part(desk, "d")) = 7.0f;
 	Height(Part(desk, "d")) = 6.0f;
 	Registry.get<Name>(Part(desk, "d")).Value = "Reading";
...
 		CHECK(Speed(Part(each, "d")) == 7.0f);
 		CHECK(Height(Part(each, "d")) == 6.0f);
 		CHECK(Registry.get<Name>(Part(each, "d")).Value == "Reading");
-		CHECK(Range(Part(each, "d", "b")) == 4.0f);
+		CHECK(Range(Part(each, "d", "b")) == 8.0f);
 		CHECK(Target(Part(each, "c")) == Part(each, "d", "b"));
 	}

...
 	CHECK(Read(Desk) == outer);
 	CHECK(Part(desk, "b", "b") == bulb);
 	CHECK(Range(Part(lamp, "b")) == 9.0f);
-	CHECK(Range(Part(other, "d", "b")) == 9.0f);
+	CHECK(Range(Part(other, "b", "b")) == 9.0f);
+	CHECK(Range(Part(other, "d", "b")) == 8.0f);  // The outer file says so
 	CHECK(Target(bulb) == Part(desk, "b", "c"));
 	CHECK(Target(Part(lamp, "b")) == Part(lamp, "c"));  // The file has the IDs of the inner file
 	CHECK(Speed(lamp) == 2.0f);
...
 	UpdatePrefabs(TestScene);
 	CHECK(Assets::GetBrokenFiles().empty());
 	CHECK(Part(lamp, "b") == bulb);
-	CHECK(Range(bulb) == 4.0f);
+	CHECK(Range(bulb) == 8.0f);
 	CHECK(Speed(lamp) == 9.0f);
 }

...
 	CHECK(SaveScene(SceneFile, TestScene));
 	CHECK(Read(SceneFile) == text);
 }
+
+// =============================================================================
+// Changes in a copy (Chapter 69c)
+// =============================================================================
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "A copy without changes has no parts in the file")
+{
+	// An angle that comes back from the file with another last digit is no change
+	Write(Lamp, { LampRoot, Head("b", "a") + R"("Components": { "Name": { "Value": "Bulb" }, "Transform": { "Rotation": [33.3, 77.7, 123.4] } } })", LampShade });
+	WriteDesk();
+	AddCopy(Lamp, "Lamp");
+	AddCopy(Desk, "Desk");
+	SaveAndLoad();
+	CHECK_FALSE(Has(SceneFile, "\"Parts\""));
+	CHECK(GetPartChanges(TestScene).empty());
+
+	// The branch that has just become a prefab is such a copy too
+	const entt::entity branch = Add("Branch");
+	const entt::entity child = Add("Child", branch);
+	Registry.get<Transform>(child).Rotation = glm::vec3(0.1f, 1.234f, 2.345f);
+	REQUIRE(SaveAsPrefab(TestScene, branch, Table));
+	CHECK(GetPartChanges(TestScene).empty());
+}
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "Parts keep their values in the scene file")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy"), other = AddCopy(Lamp, "Other");
+	const entt::entity bulb = Part(copy, "b"), shade = Part(copy, "c");
+	Registry.get<Name>(bulb).Value = "Red Bulb";
+	Range(bulb) = 8.0f;
+	Target(bulb) = other;  // Out of the copy
+	TestScene.SetEnabled(shade, false);
+	Registry.emplace<PrefabEditSpin>(shade, 3.0f, 0.5f);
+	Registry.remove<PointLight>(Part(other, "b"));
+	auto check = [&]
+	{
+		const entt::entity first = Find("Copy"), second = Find("Other");
+		CHECK(Below(first) == "Red Bulb()Shade()");
+		CHECK(Range(Part(first, "b")) == 8.0f);
+		CHECK(Target(Part(first, "b")) == second);
+		CHECK(Height(Part(first, "b")) == 1.0f);
+		CHECK_FALSE(TestScene.IsEnabled(Part(first, "c")));
+		CHECK(Speed(Part(first, "c")) == 3.0f);
+		CHECK(Registry.get<PrefabEditSpin>(Part(first, "c")).Angle == 0.5f);
+		CHECK_FALSE(Registry.all_of<PointLight>(Part(second, "b")));
+		CHECK(Target(Part(second, "b")) == Part(second, "c"));
+	};
+	SaveAndLoad();
+	check();
+
+	// The file changes, and only the rest follows
+	Change(Lamp, { LampRoot, Entity("b", "a", "Bulb", 6, Light + ", " + ToShade), Entity("c", "a", "Lampshade", 7) });
+	CHECK(Height(Part(Find("Copy"), "b")) == 6.0f);
+	CHECK(Range(Part(Find("Copy"), "b")) == 8.0f);
+	CHECK(Below(Find("Copy")) == "Red Bulb()Lampshade()");
+	CHECK_FALSE(TestScene.IsEnabled(Part(Find("Copy"), "c")));
+	CHECK_FALSE(Registry.all_of<PointLight>(Part(Find("Other"), "b")));
+}
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "Parts that are gone stay gone")
+{
+	Write(Lamp, { LampRoot, LampBulb, LampShade, Entity("d", "c", "Screw", 1) });
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	const entt::entity pointer = Add("Pointer");
+	Registry.emplace<PrefabEditPointer>(pointer, Part(copy, "c"));
+	TestScene.Remove(Part(copy, "c"));
+	CHECK(Below(copy) == "Bulb()");
+	SaveAndLoad();
+	CHECK(Below(Find("Copy")) == "Bulb()");
+	CHECK(Target(Part(Find("Copy"), "b")) == Nobody);
+	CHECK(Target(Find("Pointer")) == Nobody);
+
+	// Also what is new below it. Another copy has everything
+	Change(Lamp, { LampRoot, Entity("b", "a", "Bulb", 6), LampShade, Entity("d", "c", "Screw", 1), Entity("e", "c", "Nut", 1) });
+	CHECK(Below(Find("Copy")) == "Bulb()");
+	CHECK(Below(AddPrefab(TestScene, Lamp)) == "Bulb()Shade(Screw()Nut())");
+	const auto changes = GetPartChanges(TestScene);
+	REQUIRE(changes.contains(TestScene.GetID(Find("Copy"))));
+	CHECK(changes.at(TestScene.GetID(Find("Copy"))).Gone.size() == 3);
+
+	RevertPrefab(TestScene, Find("Copy"));
+	CHECK(Below(Find("Copy")) == "Bulb()Shade(Screw()Nut())");
+	CHECK(GetPartChanges(TestScene).empty());
+}
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "Changes inside of a nested copy")
+{
+	WriteDesk();
+	const entt::entity desk = AddCopy(Desk, "Desk");
+	Range(Part(desk, "b", "b")) = 8.0f;
+	Speed(Part(desk, "b")) = 6.0f;
+	TestScene.Remove(Part(desk, "d", "c"));
+	SaveAndLoad();
+	const entt::entity loaded = Find("Desk");
+	CHECK(Range(Part(loaded, "b", "b")) == 8.0f);
+	CHECK(Speed(Part(loaded, "b")) == 6.0f);
+	CHECK(Part(loaded, "d", "c") == Nobody);
+	CHECK(Range(Part(loaded, "d", "b")) == 4.0f);
+
+	// Into the outer file. Then they are no changes any more, and a new desk has them
+	const std::string inner = Read(Lamp);
+	REQUIRE(ApplyToPrefab(TestScene, loaded));
+	UpdatePrefabs(TestScene);
+	CHECK(Read(Lamp) == inner);
+	CHECK(GetPartChanges(TestScene).empty());
+	const entt::entity fresh = AddPrefab(TestScene, Desk);
+	CHECK(Range(Part(fresh, "b", "b")) == 8.0f);
+	CHECK(Speed(Part(fresh, "b")) == 6.0f);
+	CHECK(Part(fresh, "d", "c") == Nobody);
+	SaveAndLoad();
+	CHECK_FALSE(Has(SceneFile, "\"Parts\""));
+
+	// A lamp that leaves the desk takes them along
+	const std::vector<entt::entity> alone = ReadBranches(WriteBranches(TestScene, { Part(Find("Desk"), "b") }), "test", TestScene);
+	REQUIRE(alone.size() == 1);
+	CHECK(GetPrefabPath(TestScene, alone[0]) == Assets::CleanID(Lamp));
+	CHECK(Range(Part(alone[0], "b")) == 8.0f);
+	CHECK(Target(Part(alone[0], "b")) == Part(alone[0], "c"));
+}
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "Materials of a nested copy are no changes")
+{
+	// Both files have a material without a file, and both have the number 0
+	for (const std::string& path : { Lamp, Table })
+	{
+		const entt::entity branch = Add("Branch");
+		Registry.emplace<MeshRenderer>(Add("Child", branch)).Surface->Roughness = path == Lamp ? 0.2f : 0.3f;
+		if (path == Lamp) fs::remove(Lamp);
+		else REQUIRE(TestScene.SetParent(AddPrefab(TestScene, Lamp), branch));
+		REQUIRE(SaveAsPrefab(TestScene, branch, path));
+	}
+	CHECK(GetPartChanges(TestScene).empty());
+	const entt::entity copy = AddPrefab(TestScene, Table);
+	const std::vector<entt::entity> children = TestScene.GetChildren(copy);
+	REQUIRE(children.size() == 2);
+	const entt::entity inside = TestScene.GetChildren(children[1]).at(0);
+	Registry.get<MeshRenderer>(inside).Surface = Registry.get<MeshRenderer>(children[0]).Surface;
+	const auto changes = GetPartChanges(TestScene);
+	REQUIRE(changes.size() == 1);
+	CHECK(changes.at(TestScene.GetID(inside)).Values == std::vector<std::string>{ "MeshRenderer.Material" });
+}
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "Reverting one part leaves the others alone")
+{
+	WriteDesk();
+	const entt::entity desk = AddCopy(Desk, "Desk");
+	const entt::entity left = Part(desk, "b"), bulb = Part(desk, "b", "b"), drawer = Part(desk, "c");
+	Speed(left) = 9.0f;
+	Range(bulb) = 8.0f;
+	Height(drawer) = 7.0f;
+	const entt::entity cup = Add("Cup", drawer);
+
+	RevertPart(TestScene, left);
+	CHECK(Speed(left) == 5.0f);  // From the desk, not from the lamp
+	CHECK(Range(bulb) == 8.0f);
+	CHECK(Height(drawer) == 7.0f);
+	RevertPart(TestScene, bulb);
+	CHECK(Range(bulb) == 4.0f);
+	CHECK(TestScene.GetParent(cup) == drawer);
+	RevertPart(TestScene, cup);  // Nothing to do
+	const auto changes = GetPartChanges(TestScene);
+	REQUIRE(changes.size() == 1);
+	CHECK(changes.at(TestScene.GetID(drawer)).Values == std::vector<std::string>{ "Transform.Position" });
+}
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "Changes of parts that nobody knows are left out")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	Range(Part(copy, "b")) = 8.0f;
+	Registry.emplace<PrefabEditSpin>(Part(copy, "c"));
+	REQUIRE(SaveScene(SceneFile, TestScene));
+	Write(Lamp, { LampRoot, LampShade });
+	Assets::LoadPrefab(Lamp);
+	REQUIRE(LoadScene(SceneFile, TestScene));
+	CHECK(Below(Find("Copy")) == "Shade()");
+	CHECK(Registry.all_of<PrefabEditSpin>(Part(Find("Copy"), "c")));
+
+	// Written by hand
+	for (const char* parts : { "5", "[]", "{ \"x\": 1, \"\": null }" })
+	{
+		std::ofstream(SceneFile) << "{ \"Version\": 3, \"Entities\": [ { \"ID\": \"" << ID("f").ToText() << "\", \"Prefab\": \"" << Lamp << "\", \"Parts\": " << parts << " } ] }";
+		REQUIRE(LoadScene(SceneFile, TestScene));
+		CHECK(Below(TestScene.Find(ID("f"))) == "Shade()");
+	}
+}
```

The first new test is the most important one. If an untouched copy is not equal to itself, every scene file fills with changes that nobody has made. It has angles in it, because they are the most likely to come back with another last digit.

Build, and run the tests. All of them pass.

---

## Step 6: The Editor Lets You

`CheckChange()` said why nobody can change a part. Nothing is left that it could refuse, so it goes. Only a move to another parent is still impossible, and `CheckMove()` says so:

**Update `Editor/src/Core/SceneEditing.h`:**

```diff

 namespace Editor
 {
-	/** Why nobody can change this entity here. Empty if it is possible. */
-	std::string CheckChange(const VizEngine::Scene& scene, entt::entity entity);
-
 	/**
 	 * Why these entities cannot go to this place. Empty if they can.
 	 * @param before Comes after them. It is a child of the parent, or a root if there is no parent. entt::null: the end
...
 	/** What would be gone. */
 	struct Loss
 	{
-		std::string Fault;           // Why it is impossible
 		int Entities = 0;            // With everything below
 		int References = 0;          // Fields of other entities that point to one of them
 		bool HasActiveCamera = false;
```

**Update `Editor/src/Core/SceneEditing.cpp`:**

```diff
 {
 	using VizEngine::Scene;

-	std::string CheckChange(const Scene& scene, entt::entity entity)
-	{
-		if (scene.GetRegistry().all_of<VizEngine::PrefabPart>(entity))
-			return "\"" + GetName(scene, entity) + "\" belongs to a prefab. A scene does not save changes of the parts of a copy.";
-		return "";
-	}
-
 	std::string CheckMove(const Scene& scene, const std::vector<entt::entity>& entities, entt::entity parent, entt::entity before)
 	{
 		const entt::registry& registry = scene.GetRegistry();
...

 		for (entt::entity entity : entities)
 		{
-			if (const std::string fault = CheckChange(scene, entity); !fault.empty()) return fault;
+			if (registry.all_of<VizEngine::PrefabPart>(entity))
+				return "\"" + GetName(scene, entity) + "\" belongs to a prefab, so it stays below its parent. You can switch it off or delete it.";
 			if (parent == entity || (parent != entt::null && scene.IsBelow(parent, entity)))
 				return "\"" + GetName(scene, entity) + "\" cannot be below itself.";
 			if (parent != entt::null && !registry.all_of<VizEngine::Transform>(entity))
...

 	std::string RenameEntity(Scene& scene, entt::entity entity, const std::string& name)
 	{
-		if (const std::string fault = CheckChange(scene, entity); !fault.empty()) return fault;
 		if (name.find_first_not_of(' ') == std::string::npos) return "An entity needs a name.";
 		scene.GetRegistry().emplace_or_replace<VizEngine::Name>(entity, name);
 		return "";
...
 				self(self, child);
 		};
 		for (entt::entity entity : entities)
-		{
-			if (loss.Fault.empty())
-				loss.Fault = CheckChange(scene, entity);
 			visit(visit, entity);
-		}
 		loss.Entities = static_cast<int>(gone.size());
 		loss.HasActiveCamera = gone.contains(scene.GetActiveCamera());

```

**Update `Editor/src/Core/EditorCamera.cpp`:**

```diff
 		entt::registry& registry = scene.GetRegistry();
 		const entt::entity camera = scene.GetActiveCamera();
 		if (!registry.valid(camera) || !registry.all_of<VizEngine::Transform>(camera)) return "The scene has no camera.";
-		if (registry.all_of<VizEngine::PrefabPart>(camera))
-			return "The camera belongs to a prefab. A scene does not save where the parts of a copy are.";

 		// Looking up is a negative angle around the x axis (Chapter 53)
 		VizEngine::Transform world(place.Position, glm::vec3(-place.Pitch, place.Yaw, 0.0f));
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 	void HierarchyPanel::DrawSwitch(Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity)
 	{
 		const bool isOn = scene.IsEnabled(entity);
-		const std::string fault = CheckChange(scene, entity);

 		// The arrow keys should stay in the tree
 		ImGui::PushItemFlag(ImGuiItemFlags_NoNav, true);
 		const bool isPressed = ImGui::InvisibleButton("Switch", ImVec2(1.6f * ImGui::GetFontSize(), ImGui::GetFrameHeight()));
 		ImGui::PopItemFlag();
 		const bool isHovered = ImGui::IsItemHovered();
-		ImGui::SetItemTooltip("%s", !fault.empty() ? fault.c_str() : isOn ? "Switch off, with everything below" : "Switch on");
+		ImGui::SetItemTooltip("%s", isOn ? "Switch off, with everything below" : "Switch on");

 		const char* icon = isOn ? Icons::Eye : Icons::EyeOff;
 		const ImVec2 min = ImGui::GetItemRectMin();
 		const ImVec2 max = ImGui::GetItemRectMax();
 		const ImVec2 size = ImGui::CalcTextSize(icon);
-		const float alpha = !fault.empty() ? 0.3f : isHovered || !isOn ? 1.0f : 0.6f;
+		const float alpha = isHovered || !isOn ? 1.0f : 0.6f;
 		ImGui::GetWindowDrawList()->AddText(ImVec2(0.5f * (min.x + max.x - size.x), 0.5f * (min.y + max.y - size.y)),
-			ImGui::GetColorU32(ToColor(isHovered && fault.empty() ? theme.Text : theme.DimText, alpha)), icon);
-
-		if (!isPressed || !fault.empty()) return;
-
-		// One of the selected lines switches all of them, except for the parts of prefabs
+			ImGui::GetColorU32(ToColor(isHovered ? theme.Text : theme.DimText, alpha)), icon);
+
+		if (!isPressed) return;
+
+		// One of the selected lines switches all of them
 		if (!selection.Contains(scene.GetID(entity)))
 		{
 			scene.SetEnabled(entity, !isOn);
 			return;
 		}
 		for (entt::entity each : selection.GetEntities(scene))
-		{
-			if (CheckChange(scene, each).empty())
-				scene.SetEnabled(each, !isOn);
-		}
+			scene.SetEnabled(each, !isOn);
 	}

 	// =========================================================================
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 	void EntityCommands::AddCommands(std::vector<Command>& commands)
 	{
 		const auto isSelected = [this] { return m_Selection.GetMain() != entt::null; };
-		const auto canChange = [this] { return m_Selection.GetMain() != entt::null && CheckChange(GetScene(), m_Selection.GetMain()).empty(); };
 		const auto isOtherCamera = [this]
 		{
 			const entt::entity main = m_Selection.GetMain();
...
 		commands.push_back({ "Edit", "Paste Below", "Ctrl+Shift+V", [this] { Paste(true); }, {}, isSelected });
 		commands.push_back({ "Edit", "Duplicate", "Ctrl+D", [this] { Show(DuplicateEntities(GetScene(), m_Selection.GetOutermost(GetScene()), Options)); }, {}, isSelected });
 		commands.push_back({ "Edit", "Group", "Ctrl+G", [this] { Show(GroupEntities(GetScene(), m_Selection.GetOutermost(GetScene()), Options)); }, {}, isSelected });
-		commands.push_back({ "Edit", "Rename", "F2", [this] { m_Hierarchy.StartRenaming(GetScene(), m_Selection.GetMain()); }, {}, canChange });
+		commands.push_back({ "Edit", "Rename", "F2", [this] { m_Hierarchy.StartRenaming(GetScene(), m_Selection.GetMain()); }, {}, isSelected });
 		commands.push_back({ "Edit", "Delete", "Delete", [this] { Delete(false); }, {}, isSelected });
 		commands.push_back({ "Edit", "Use as the Camera of the Scene", "", [this] { GetScene().SetActiveCamera(m_Selection.GetMain()); }, {}, isOtherCamera });

...
 		VizEngine::Scene& scene = GetScene();
 		const std::vector<entt::entity> entities = m_Selection.GetOutermost(scene);
 		const Loss loss = CountLoss(scene, entities);
-		const std::string fault = !loss.Fault.empty() ? loss.Fault : isCut ? CheckCopy(scene, entities) : "";
+		const std::string fault = isCut ? CheckCopy(scene, entities) : "";
 		if (!fault.empty())
 		{
 			m_ShowFault(fault);
...
 		ImGui::SetItemDefaultFocus();
 		ImGui::SameLine();
 		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
-		if (isDone && !entities.empty() && loss.Fault.empty())
+		if (isDone && !entities.empty())
 			DeleteNow();
 		if (isDone || isCancelled || entities.empty())
 			ImGui::CloseCurrentPopup();
```

Some tests expect that a change is refused. They say now that it works:

**Update `Tests/src/HierarchyTests.cpp`:**

```diff
 	const entt::entity part = Add("Part", copy);
 	REQUIRE(SaveAsPrefab(TestScene, copy, Paths::ToUtf8(folder / "lamp.prefab")));

-	CHECK(CheckChange(TestScene, part).find("belongs to a prefab") != std::string::npos);
-	CHECK(CheckChange(TestScene, copy) == "");
-	CHECK(MoveEntities(TestScene, { part }, entt::null, entt::null, true) != "");
+	CHECK(MoveEntities(TestScene, { part }, entt::null, entt::null, true).find("belongs to a prefab") != std::string::npos);
 	CHECK(MoveEntities(TestScene, { Tree }, copy, part, true).find("come first") != std::string::npos);
 	CHECK_FALSE(TestScene.Place(Tree, copy, part));
 	CHECK(MoveEntities(TestScene, { Tree }, copy, entt::null, true) == "");
```

**Update `Tests/src/EditingTests.cpp`:**

```diff
 	CHECK(RenameEntity(TestScene, Tree, "  ") != "");
 	CHECK(GetName(TestScene, Tree) == "Oak");
 	REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
-	CHECK(RenameEntity(TestScene, Door, "Gate") != "");
+	CHECK(RenameEntity(TestScene, Door, "Gate") == "");  // A change of this copy (Chapter 69c)
 	CHECK(RenameEntity(TestScene, House, "Hut") == "");
 }

 TEST_CASE_FIXTURE(EditingFixture, "What would be lost")
 {
 	const Loss house = CountLoss(TestScene, { House });
-	CHECK(house.Fault == "");
 	CHECK(house.Entities == 3);
 	CHECK(house.References == 1);  // The tree to the door, not the door to the lamp
 	CHECK_FALSE(house.HasActiveCamera);
...
 	const Loss lamp = CountLoss(TestScene, { Lamp });
 	CHECK(lamp.References == 2);
 	CHECK(lamp.HasActiveCamera);
-
-	REQUIRE(SaveAsPrefab(TestScene, House, Paths::ToUtf8(Folder / "house.prefab")));
-	CHECK(CountLoss(TestScene, { Door }).Fault != "");
 }

 TEST_CASE_FIXTURE(EditingFixture, "After deleting, a neighbor is selected")
```

**Update `Tests/src/SceneDocumentTests.cpp`:**

```diff
 	Document.Compare();
 	CHECK_FALSE(Document.IsChanged());

-	// A part of a prefab copy would not be saved
+	// The camera can be a part of a prefab copy (Chapter 69c)
 	REQUIRE(SaveAsPrefab(TestScene, parent, "assets/crane.prefab"));
 	Document.MarkSaved();
-	CHECK(Editor::MoveSceneCamera(TestScene, {}) != "");
-	CHECK(isThere());
+	CHECK(Editor::MoveSceneCamera(TestScene, {}) == "");
+	Document.Compare();
+	CHECK(Document.IsChanged());

 	TestScene.Clear();
 	CHECK(Editor::MoveSceneCamera(TestScene, place) != "");
```

The Sandbox had a warning that is wrong now. A button takes its place:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			uiManager.Text("%s", Shorten(VizEngine::GetPrefabPath(m_Scene, root)).c_str());
 		}

-		// The values of an inner root are in the file around it
-		if (isPart)
-			uiManager.Text("Changes here are lost without Apply to\n%s", Shorten(isCopy ? parentPath : VizEngine::GetPrefabPath(m_Scene, entity)).c_str());
+		if (isPart && uiManager.Button("Revert Part"))  // Chapter 69c
+			VizEngine::RevertPart(m_Scene, entity);
 		if (!isCopy) return;

 		// What this copy has for itself. Other copies get it only on request
```

**Why not move parts?** A part has its parent from the prefab file. If the scene could change that, a new version of the file could put a parent below its own child. You can do nearly everything without it: delete the part, and put a copy of it where you want it.

---

## Step 7: Marks in the Tree

`SceneDocument` compares the scene with its last saved text (**Chapter 67e**). All changes of parts are in this text. If the text is the same as half a second ago, so are the changes:

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 #pragma once

 #include <VizEngine/Core/FileWatch.h>
+#include <VizEngine/Core/Prefab.h>
 #include <VizEngine/Core/SceneRuntime.h>

+#include <map>
 #include <string>
 #include <vector>

 namespace Editor
 {
+	using PartChangeMap = std::map<VizEngine::UUID, VizEngine::PartChanges>;
+
 	/**
 	 * Knows the text of the scene when it was saved for the last time. If the scene has another text now, it has changed.
 	 * So nobody has to report a change, and undoing one makes the scene clean again.
...
 		/** After loading a text that is in no scene file. The scene counts as changed until it is saved (Chapter 67f). */
 		void MarkUnsaved();

-		/** Looks at the whole scene: 0.3 ms for the street, 11 ms for 6000 entities. Not in each frame. */
+		/** Looks at the whole scene: about 1 ms for the street with 468 entities (Chapter 69c). Not in each frame. */
 		void Compare();

 		// The results of the last Compare()
 		bool IsChanged() const { return m_IsChanged; }
 		const std::string& GetFault() const { return m_Fault; }  // Why the scene cannot be saved, or empty
 		const std::string& GetText() const { return m_Text; }    // Chapter 67f
+		const PartChangeMap& GetPartChanges() const { return m_PartChanges; }  // Chapter 69c

 		/**
 		 * @param path Such as "assets/scenes/street.scene". It becomes the path of the scene
...
 		std::string m_Text;
 		std::string m_Fault;
 		bool m_IsChanged = false;
+		PartChangeMap m_PartChanges;  // Chapter 69c

 		// Chapter 67f
 		VizEngine::FileWatch m_Watch;
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff

 	void SceneDocument::Compare()
 	{
-		m_Text = VizEngine::WriteSceneText(m_Runtime.GetScene());
+		std::string text = VizEngine::WriteSceneText(m_Runtime.GetScene());
+		if (text != m_Text)  // The text contains all changes, so without another text, they are the same (Chapter 69c)
+			m_PartChanges = VizEngine::GetPartChanges(m_Runtime.GetScene());
+		m_Text = std::move(text);
 		m_IsChanged = m_Text != m_Saved;
 		m_Fault = VizEngine::CheckScene(m_Runtime.GetScene());
 	}
```

**Update `Tests/src/SceneDocumentTests.cpp`:**

```diff
 	// The camera can be a part of a prefab copy (Chapter 69c)
 	REQUIRE(SaveAsPrefab(TestScene, parent, "assets/crane.prefab"));
 	Document.MarkSaved();
+	CHECK(Document.GetPartChanges().empty());
 	CHECK(Editor::MoveSceneCamera(TestScene, {}) == "");
 	Document.Compare();
 	CHECK(Document.IsChanged());
+	REQUIRE(Document.GetPartChanges().size() == 1);
+	CHECK(Document.GetPartChanges().begin()->first == TestScene.GetID(TestScene.GetActiveCamera()));

 	TestScene.Clear();
 	CHECK(Editor::MoveSceneCamera(TestScene, place) != "");
```

**Update `Editor/src/SceneFiles.h`:**

```diff

 		void ShowMessage(const std::string& text);
 		void DescribeOptions(VizEngine::FieldFile& file) { m_Recovery.DescribeOptions(file); }
+
+		/** What is different at the parts of prefab copies. Up to half a second old (Chapter 69c). */
+		const PartChangeMap& GetPartChanges() const { return m_Document.GetPartChanges(); }

 	private:
 		enum class Popup { None, Open, SaveAs, Question, Message, Recovery, FileChange };
```

**Update `Editor/src/Panels/HierarchyPanel.h`:**

```diff
 #pragma once

 #include "Core/HierarchyLines.h"
+#include "Core/SceneDocument.h"
 #include "Core/Selection.h"
 #include "Core/Theme.h"

...
 #include <VizEngine/Core/Scene.h>

 #include <functional>
+#include <map>
 #include <set>
 #include <string>
 #include <vector>
...
 		bool ShowCount = false;
 		bool ShowGuides = true;
 		bool Stripes = false;
+		bool ShowChanges = true;  // Chapter 69c
 		float RowHeight = 1.3f;  // In letters

 		bool Follow = true;
...

 		static constexpr const char* Name = "Hierarchy";

-		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, const Theme& theme);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, const Theme& theme, const PartChangeMap& changes);
 		void DescribeOptions(VizEngine::FieldFile& file);

 		// Chapter 69b
...
 		void DrawLine(VizEngine::Scene& scene, Selection& selection, const Theme& theme, int index);
 		void DrawSwitch(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, entt::entity entity);
 		void DrawNameField(VizEngine::Scene& scene, entt::entity entity);
+		void CountChanges(VizEngine::Scene& scene, const PartChangeMap& changes);
+		void DrawMark(const Theme& theme, const HierarchyLine& line) const;
 		void ApplyRequests(Selection& selection, const ImGuiMultiSelectIO& io) const;
 		void DropOnLine(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const HierarchyLine& line);
 		void DropBelowAll(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, float top);
...
 		std::string m_NewName;
 		entt::entity m_Hovered = entt::null;
 		bool m_IsMenuOnLine = false;
+
+		// Chapter 69c
+		const PartChangeMap* m_Changes = nullptr;   // Only while it draws
+		std::map<entt::entity, int> m_ChangesInside;  // For each copy, how many of its parts are changed or gone
 	};
 }
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 	// The Panel
 	// =========================================================================

-	void HierarchyPanel::Draw(bool& isOpen, Scene& scene, Selection& selection, const Theme& theme)
+	void HierarchyPanel::Draw(bool& isOpen, Scene& scene, Selection& selection, const Theme& theme, const PartChangeMap& changes)
 	{
 		if (!isOpen) return;
 		if (!ImGui::Begin(Name, &isOpen))
...

 		const float bottom = ImGui::GetTextLineHeightWithSpacing();
 		m_Hovered = entt::null;
+		m_Changes = &changes;
+		CountChanges(scene, changes);
 		DrawLines(scene, selection, theme);

 		// Not inside the list, because a command can delete the entity whose line is drawn right now (Chapter 69b)
...
 			ImGui::TextUnformatted(GetName(scene, line.Entity).c_str());
 			ImGui::PopStyleColor();
 		}
+		if (Options.ShowChanges)
+			DrawMark(theme, line);
 		if (Options.ShowCount && line.HasChildren)
 		{
 			ImGui::SameLine();
...
 		ImGui::TableNextColumn();
 		DrawSwitch(scene, selection, theme, line.Entity);
 		ImGui::PopID();
+	}
+
+	// Chapter 69c
+	void HierarchyPanel::CountChanges(Scene& scene, const PartChangeMap& changes)
+	{
+		m_ChangesInside.clear();
+		for (const auto& [id, change] : changes)
+		{
+			const entt::entity entity = scene.Find(id);
+			for (entt::entity copy : VizEngine::GetPrefabCopies(scene, entity))
+				m_ChangesInside[copy] += copy == entity ? static_cast<int>(change.Gone.size()) : 1;
+		}
+	}
+
+	void HierarchyPanel::DrawMark(const Theme& theme, const HierarchyLine& line) const
+	{
+		const auto change = m_Changes->find(line.ID);
+		const auto inside = m_ChangesInside.find(line.Entity);
+		const bool isChanged = change != m_Changes->end() && !change->second.Values.empty();
+		const bool isChangedInside = inside != m_ChangesInside.end() && inside->second > 0;
+		if (!isChanged && !isChangedInside) return;
+
+		// Filled: this entity is different from the prefab. Only a ring: something below it is
+		ImGui::SameLine();
+		const float size = ImGui::GetFontSize();
+		const ImVec2 place = ImGui::GetCursorScreenPos();
+		const ImVec2 center(place.x + 0.5f * size, place.y + 0.5f * ImGui::GetFrameHeight());
+		const ImU32 color = ImGui::GetColorU32(ToColor(theme.Accent));
+		if (isChanged)
+			ImGui::GetWindowDrawList()->AddCircleFilled(center, 0.2f * size, color);
+		else
+			ImGui::GetWindowDrawList()->AddCircle(center, 0.2f * size, color, 0, 0.1f * size);
+		ImGui::Dummy(ImVec2(size, ImGui::GetFrameHeight()));
+		if (!ImGui::BeginItemTooltip()) return;
+
+		if (isChanged)
+			ImGui::TextUnformatted("Different from the prefab:");
+		if (change != m_Changes->end())
+		{
+			for (const std::string& value : change->second.Values)
+				ImGui::BulletText("%s", value.c_str());
+		}
+		if (isChangedInside)
+			ImGui::Text("%d changed below", inside->second);
+		if (change != m_Changes->end())
+		{
+			for (const std::string& name : change->second.Gone)
+				ImGui::BulletText("%s is gone", name.c_str());
+		}
+		ImGui::EndTooltip();
 	}

 	// Chapter 69b
...
 			.Field("Number Below", &HierarchyOptions::ShowCount).Help("How many entities are in the branch")
 			.Field("Guides", &HierarchyOptions::ShowGuides).Help("Lines from a parent down to its last child")
 			.Field("Stripes", &HierarchyOptions::Stripes)
+			.Field("Changes", &HierarchyOptions::ShowChanges).Help("A dot at each part of a prefab copy that is different from the prefab")
 			.Field("Row Height", &HierarchyOptions::RowHeight, { 1.0f, 2.5f })
 			.Field("Parts of Prefabs", &HierarchyOptions::ShowParts)
 			.Field("Switched Off", &HierarchyOptions::ShowDisabled)
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal())
 			RunShortcuts(m_Commands);
 		PlacePanels();
-		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme());
+		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console, m_Appearance);

```

**A dot and a ring.** The dot says: this entity is different. The ring says: something below it is. Otherwise you would have to open all houses to find the one that you have changed.

**IDs, not handles.** The list can be half a second old. An entity can be gone by then, and a handle would point to nothing. An ID that nobody has is just not found.

---

## Step 8: The Menu Prefab

**Update `Editor/src/EntityCommands.h`:**

```diff
 		void Paste(bool isBelow);
 		void Delete(bool isCut);
 		void DeleteNow();
+		void DrawDeleteQuestion(const Theme& theme);

 		/** Select what a command has made, or tell why it has made nothing. */
 		void Show(const EditResult& result);
 		void Select(const std::vector<entt::entity>& entities);
+
+		// Chapter 69c
+		entt::entity GetOuterCopy() const;  // That the main entity belongs to, or entt::null
+		void RevertParts();
+		void DrawApplyMenu();
+		void DrawApplyQuestion(const Theme& theme);

 		Selection& m_Selection;
 		HierarchyPanel& m_Hierarchy;
...
 		bool m_IsQuestionNew = false;
 		bool m_IsCut = false;
 		std::vector<std::string> m_Prefabs;  // Read when the menu opens
+
+		// Chapter 69c
+		VizEngine::UUID m_Applied;  // The root of the copy whose file is written
+		bool m_IsApplyNew = false;
+		bool m_WithRootValues = false;
 	};
 }
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 #include "Core/SceneDocument.h"

 #include <VizEngine/Core/Components.h>
+#include <VizEngine/Core/Prefab.h>
 #include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Core/SceneRuntime.h>
 #include <VizEngine/Engine.h>
...
 			{ "Light", NewEntity::Light }, { "Sun", NewEntity::Sun }, { "Camera", NewEntity::Camera }, { "Sky", NewEntity::Sky } };
 		for (const auto& [name, kind] : kinds)
 			commands.push_back({ "Create", name, "", [this, kind = kind] { Create(kind); } });
+
+		// Chapter 69c
+		const auto isCopy = [this] { return GetOuterCopy() != entt::null && !VizEngine::IsPrefabMissing(GetScene(), GetOuterCopy()); };
+		const auto isPart = [this, isCopy] { return isCopy() && m_Selection.GetMain() != GetOuterCopy(); };
+		commands.push_back({ "Prefab", "Revert Part", "", [this] { RevertParts(); }, {}, isPart });
+		commands.push_back({ "Prefab", "Revert Whole Copy", "", [this] { VizEngine::RevertPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
+		commands.push_back({ "Prefab", "Unpack", "", [this] { VizEngine::UnpackPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
 	}

 	void EntityCommands::DescribeOptions(VizEngine::FieldFile& file)
...
 		m_Selection.Update(GetScene());  // The panels ask for it still in this frame
 	}

+	// ----- Prefabs (Chapter 69c) -----
+
+	entt::entity EntityCommands::GetOuterCopy() const
+	{
+		const std::vector<entt::entity> copies = VizEngine::GetPrefabCopies(GetScene(), m_Selection.GetMain());
+		return !copies.empty() ? copies.back() : entt::null;
+	}
+
+	void EntityCommands::RevertParts()
+	{
+		for (entt::entity entity : m_Selection.GetEntities(GetScene()))
+			VizEngine::RevertPart(GetScene(), entity);  // Does nothing with an entity of the scene
+	}
+
+	// One file for each copy around the entity, from the inside to the outside
+	void EntityCommands::DrawApplyMenu()
+	{
+		VizEngine::Scene& scene = GetScene();
+		const std::vector<entt::entity> copies = VizEngine::GetPrefabCopies(scene, m_Selection.GetMain());
+		if (!ImGui::BeginMenu("Apply to", !copies.empty())) return;
+		for (entt::entity copy : copies)
+		{
+			if (!ImGui::MenuItem(VizEngine::GetPrefabPath(scene, copy).c_str(), nullptr, false, !VizEngine::IsPrefabMissing(scene, copy))) continue;
+			m_Applied = scene.GetID(copy);
+			m_IsApplyNew = true;
+			m_WithRootValues = false;
+		}
+		ImGui::EndMenu();
+	}
+
+	void EntityCommands::DrawApplyQuestion(const Theme& theme)
+	{
+		if (std::exchange(m_IsApplyNew, false))
+			ImGui::OpenPopup("Apply?");
+		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
+		if (!ImGui::BeginPopupModal("Apply?", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
+
+		VizEngine::Scene& scene = GetScene();
+		const entt::entity root = scene.Find(m_Applied);
+		const std::string path = root != entt::null ? VizEngine::GetPrefabPath(scene, root) : "";
+		int others = -1;  // Not the copy itself
+		for (entt::entity copy : scene.GetRegistry().view<VizEngine::PrefabCopy>())
+			others += VizEngine::GetPrefabPath(scene, copy) == path;
+		ImGui::Text("Write \"%s\" into %s?", root != entt::null ? GetName(scene, root).c_str() : "", path.c_str());
+		ImGui::Text("Other copies in this scene that follow: %d", others);
+
+		// They belong to this copy, so the file gets them only on request (Chapter 60b)
+		if (const std::vector<std::string> values = VizEngine::GetOwnValues(scene, root); !values.empty())
+		{
+			ImGui::Checkbox("Also the values of its root:", &m_WithRootValues);
+			for (const std::string& value : values)
+				ImGui::BulletText("%s", value.c_str());
+		}
+		ImGui::TextColored(ImVec4(theme.Warning.x, theme.Warning.y, theme.Warning.z, 1.0f), "This overwrites the file and cannot be undone.");
+		ImGui::Spacing();
+
+		const bool isDone = ImGui::Button("Apply") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());
+		ImGui::SetItemDefaultFocus();
+		ImGui::SameLine();
+		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
+		if (isDone && !VizEngine::ApplyToPrefab(scene, root, m_WithRootValues))
+			m_ShowFault("The prefab was not written. The console says why.");
+		if (isDone || isCancelled || root == entt::null)
+			ImGui::CloseCurrentPopup();
+		ImGui::EndPopup();
+	}
+
 	// ----- Menus -----

 	void EntityCommands::DrawPrefabs()
...
 		m_IsBelow = false;
 		ImGui::Separator();
 		DrawMenuItems(commands, "Edit");
+		if (GetOuterCopy() == entt::null) return;
+		ImGui::Separator();
+		if (!ImGui::BeginMenu("Prefab##Copy")) return;
+		DrawMenuItems(commands, "Prefab");
+		DrawApplyMenu();
+		ImGui::EndMenu();
 	}

 	void EntityCommands::Draw(const Theme& theme)
...
 				DrawPrefabs();
 				ImGui::EndMenu();
 			}
+			if (ImGui::BeginMenu("Prefab"))
+			{
+				DrawApplyMenu();
+				ImGui::EndMenu();
+			}
 			ImGui::EndMainMenuBar();
 		}
-
+		DrawDeleteQuestion(theme);
+		DrawApplyQuestion(theme);
+	}
+
+	void EntityCommands::DrawDeleteQuestion(const Theme& theme)
+	{
 		if (std::exchange(m_IsQuestionNew, false))
 			ImGui::OpenPopup("Delete?");
 		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
```

**One entry for each file.** The bulb of a lamp on a desk belongs to two files. Apply it to `lamp.prefab`, and all lamps get it. Apply it to `desk.prefab`, and only the lamps on desks get it. Nobody but you can know which one you mean, so the menu shows both, the inner one first.

**Apply asks, Revert does not.** Apply writes over a file and changes other copies, perhaps also in scenes that are not open. Revert changes one copy, and if you do not save the scene, nothing has happened.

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

Before you start, commit your project to Git. Step 6 writes a prefab file.

1. **Nothing has changed.** Open the street with Ctrl+O, and wait a second. There is no mark in the tree, and no star next to the name of the scene.
2. **A broken lamp.** Open **Right Lamp 1**, and switch off **Glow** with its eye. It is the nearest lamp, on the left in the picture above: the names are meant for somebody who looks the other way. The bulb and the bright glass are below it, so the lamp is dark. **Glow** has a dot, and **Right Lamp 1** has a ring.
3. **A house without a door.** Open a house, select a line that begins with **door**, and press Delete. Put the mouse on the ring next to the name of the house:

   ![The tree with the open lamp, whose part Glow has a dot. A tooltip at a house says: 1 changed below, and that the door is gone](../images/69c-mark.png)

4. **Save and open.** Press Ctrl+S, open the sandbox scene, and open the street again. The lamp is dark, and the door is still gone. Look into `street.scene`: there are two entries with `"Parts"`.
5. **The way back.** Select the house, and choose **Prefab > Revert Whole Copy**. The door is back. Do the same with the lamp, and save.
6. **Two files.** Open the sandbox scene, and choose **Create > Prefab > assets/prefabs/lamps.prefab**. Open it, open **Low**, and rename the **Lamp** in it. Now look at **Prefab > Apply to**:

   ![The menu Prefab with the entry Apply to. It contains lamp.prefab and lamps.prefab. In the tree, the renamed entity has a dot, and the two copies around it have a ring](../images/69c-menu.png)

   Choose `lamp.prefab`. The editor asks first:

   ![The question before Apply: Write Low into assets/prefabs/lamp.prefab. Other copies in this scene that follow: 3. This overwrites the file and cannot be undone](../images/69c-apply.png)

   After **Apply**, all lamps have the new name, and the marks are gone. Take back the file with Git.
7. **Own values stay.** Rename the **Lamp** below **Lamp Pivot**. Then open `lamp.prefab` in a text editor, change the name of the lamp and its `Scale`, and save. The lamp gets the new size, but keeps your name.

---

## What does it cost?

Measured in a release build. The lamps have a root and two parts with a light:

| | Nothing changed | All parts changed |
|---|---|---|
| Write 1000 lamps as text | 4.3 ms | 5.5 ms |
| Read them | 4.1 ms | 6.0 ms |
| Size of the text | 134 KB | 487 KB |

A scene with untouched copies costs more than before too, because we have to look at each part to know that. For the street with 468 entities, the comparison in the editor takes about 1.1 ms. It runs at most twice per second, and only while you do something.

---

## Limits of the Method

- **A running game makes changes.** Save the scene in the Sandbox, and the file contains the height where the lamp was just hovering. If you then change its position in the prefab file, this lamp does not follow. The editor does not run the game, so it has no such changes. **Revert Part** takes them away.
- **Fields are the smallest unit.** If you change only the height, the whole `Position` belongs to the copy.
- **The same by chance** is no change, as in **Chapter 60**.
- **A part that is gone comes back only with the whole copy,** because it has no line that you could select.
- **Parts below a deleted one stay deleted,** even if a new version of the prefab puts them somewhere else.
- **Changes of a part that the prefab does not have any more** are left out when the scene is loaded. The log says so.
- **Directly after Save as Prefab in the Sandbox,** about one of 1000 parts with a random rotation counts as changed. The last digit of its angle is different in the file. After loading, it is equal.
- **Reverting starts the behaviours of the whole copy again,** as each update does.
- **A scene with a missing prefab** still cannot be saved.
- **Not tried:** X11, Visual Studio and a real Windows. In a build with Clang, in Wine on Linux, the tests pass, and the menu and Apply work.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Every copy has a list of parts, although nobody has changed anything | Compared with the text in the prefab file | Compare with an untouched copy that we have written ourselves |
| A lamp in a desk counts as changed, but looks the same | Compared with the lamp file only | The desk file has values for it too |
| Another material is not noticed | Number 0 of the desk and number 0 of the lamp | One list for all |
| After Apply, the part is still marked | It has the old object of the material | `ReplaceMaterials()` for the parts too |
| A lamp stays in the air after `Hover` was taken out of the file | Its height looks like a change | Remove the component before you compare |
| A version of the engine from last week deletes all changes | It does not know `"Parts"`, and saves the scene without them | A higher version number in the file |

---

## Milestone

**Chapter 69c Complete — Changes in Copies**

At this point, your engine has:

**Copies that can be different** in every value, and still follow their file.

**Parts that can be missing**, in a scene and in a prefab with other prefabs inside.

**Marks** that show what is different, and why.

**Revert, Apply and Unpack** in the editor.

---

## Exercises

1. **Only what is different.** Add an option to the hierarchy that shows only entities with a mark, and the lines above them. *Check:* switch off one lamp in the street. With the option, the tree has only **Right Lamp 1** and **Glow**.
2. **How many?** The question before Apply says how many copies follow, but some of them keep their own values. Count the copies of this prefab in which something is changed, and show the number too. *Check:* rename the **Lamp** in two of the three lamps in **Lamps**. The question for one of them says that one other copy has changes.
3. **Go to the next one.** Add a command **Prefab > Next Change** with a key. It selects the next entity with a dot, and starts again from the top at the end. *Check:* with three changed parts, pressing the key four times brings you back to the first one.

---

## What's Next

One case is still open. If the file of a prefab is missing, there is no untouched copy, and nothing to compare with. Then the scene cannot be saved at all, and every reference to a part is lost.

**Chapter 69d: Missing Prefabs** keeps everything until the file comes back.

> **Next:** [Chapter 69d: Missing Prefabs](69d_MissingPrefabs.md)

> **Previous:** [Chapter 69b: Editing Entities](69b_EditingEntities.md)

> **Index:** [Table of Contents](INDEX.md)
