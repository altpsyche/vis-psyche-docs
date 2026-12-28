\newpage

# Chapter 69d: Missing Prefabs

Somebody renames a file, and ten street lamps are pink cubes. That is not bad: the file can come back. What is bad is that you cannot save the scene until then. In this chapter, a scene keeps everything that it says about a missing prefab, and the lamps repair themselves.

---

## Introduction

Close the editor, rename `street_lamp.prefab` to `lantern.prefab`, and open the street again. There is a pink cube for each lamp. Move a house, and press Ctrl+S. The editor says that the scene cannot be saved.

It has a good reason, which is as old as **Chapter 60**. A copy without its file has a name and a place, and nothing else. If we wrote that into the scene file, five things would be gone:

1. The **own values** of the lamp. There is no light in a pink cube whose range could be different.
2. The **changes of its parts** (**Chapter 69c**). There are no parts.
3. **References** to a part. The duck in the Sandbox looks at a part of the lamp. That part does not exist, so the field is empty.
4. The **parent** of an entity that somebody has put below a part.
5. The **camera**, if it is in a prefab.

So we refused to save. It was the safe answer, but not a good one. A missing lamp stops all work on the houses. **Chapter 67f** needed two exceptions because of it: there is no copy for a crash, and a new build of the game throws your changes away.

There is a second reason why a scene can be refused. **Add to Prefab** (**Chapter 60b**) makes an entity a part of a copy, but the prefab file gets it only with **Apply**. In between, it is in neither of the two files.

**This chapter's solution** is an idea that you know. In **Chapter 59**, a component that nobody has registered was kept as text and written back. We do the same with everything on the list above.

The idea to keep from this chapter:

> **What we cannot read, we keep as it was, and write it back.**

---

## What We're Building

![The street at night without its lamps. Cubes stand on the pavement. They are pink, but look purple in the moonlight. The ten lamps in the tree are red, and the name of the scene in the menu bar says: 1 prefab missing. A tooltip names the file](../images/69d-missing.png)

| Class / File | Description |
|---|---|
| **KeptEntry** | What the scene file says about a copy, as text. |
| **KeptReferences**, **KeptParent** | IDs of entities that are not there. |
| **Prefab** update | Repairs copies when their file is back. `UseOtherPrefab()`. `AddToPrefab()` writes the file at once. |
| **SceneFile** update | Each scene can be saved. `CheckScene()` goes. |
| **Inspector** update | A reference that waits is not an empty one. |
| **EntityCommands** update | **Add to** and **Use Another File** in the menu Prefab. |

---

## Background

### Text, or an entity that stands in?

There is another way. For each ID that nobody has, we could make an empty entity with this ID. All references would point to something, and the scene file would be right without any work.

But think of the duck in the Sandbox, which looks at the lamp. With such a stand-in, it finds a target, and turns to the origin of the world. A door would ask its lock for a component that is not there. A game knows what to do with an *empty* reference, because that happens all the time. It does not know that some entities are not real.

So a game sees nothing, and the ID waits beside the field, in a component that only the scene file reads.

### A placeholder can change

The pink cube has a name and a place. You may want to move it, because you are moving the whole street. So we cannot only write back the old text. We need both: the old text, and over it what has changed since then.

```mermaid
flowchart LR
    A["Entry in the file"] --> B["Kept text"]
    A --> C["Name, place, on or off"]
    C -->|"you move it"| D["New place"]
    B --> E["Entry when we save"]
    D --> E
```

### When do we keep an ID?

An ID that nobody has can also be a mistake. Somebody has edited the file by hand, or a part is not in its prefab any more. Until now, the log had a warning, and the field was empty.

We cannot see from an ID where it belongs. It is a mixture of two others (**Chapter 60**), and nobody can take it apart. But there is a simple rule: **as long as a file is missing, any unknown ID can belong to it.** If all files are there, it is a mistake.

---

## Step 1: The Entry of a Copy

First the components that keep something. They have no fields for the inspector and are not saved as components, but `Duplicate()` copies them:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 #include <map>
 #include <memory>
 #include <string>
+#include <vector>

 namespace VizEngine
 {
...
 		bool IsNew = false;              // From AddToPrefab(), and not in the file yet (Chapter 60b)
 	};

+	// The next three keep what a scene file says about the parts of a prefab whose file is missing (Chapter 69d).
+	// They are written back as they were, and have no effect until then
+
+	// At the root of a copy: its entry in the scene file, or only its "Parts" if a prefab inside is missing
+	struct KeptEntry
+	{
+		std::string Text;
+		std::vector<std::shared_ptr<Material>> Materials;  // A number in the text is a place in this list
+	};
+
+	// Fields that point to a missing part, such as "Door.Lock". The field itself is entt::null
+	struct KeptReferences
+	{
+		std::map<std::string, UUID> IDs;
+	};
+
+	// The entity belongs below a missing part. Scene::SetParent() removes it
+	struct KeptParent
+	{
+		UUID ID;
+	};
+
+	// The pink cube at a copy whose file is missing (Chapter 69d)
+	struct MissingCube {};
+
 	// Connects an entity with its parent and its children (Chapter 53).
 	// Only Scene::SetParent() writes it, because each link has a counterpart in another entity
 	struct Hierarchy
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
+
 #include "ComponentRegistry.h"
 #include "Components.h"
 #include "Light.h"
...
 		// Chapter 59
 		ComponentRegistry::Register<Transient>("Transient").NotSaved();
 		ComponentRegistry::Register<UnknownComponents>("UnknownComponents").NotInInspector().NotSaved();
+		ComponentRegistry::Register<KeptEntry>("KeptEntry").NotInInspector().NotSaved();  // Chapter 69d
+		ComponentRegistry::Register<KeptReferences>("KeptReferences").NotInInspector().NotSaved();
+		ComponentRegistry::Register<KeptParent>("KeptParent").NotInInspector().NotSaved();
+		ComponentRegistry::Register<MissingCube>("MissingCube").NotInInspector().NotSaved();
 		ComponentRegistry::Ignore<Identity>();  // A copy gets its own, and a file has it next to the components

 		// Scene::Duplicate() and the scene file treat them in their own way (Chapter 60)
```

A field has to know if it is a material. You will see in a moment why:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 		bool Color = false;   // From 0 to 1, with a color picker (Chapter 58b)
 		std::vector<std::string> Choices = {};  // Names for the values 0, 1, 2... of an int (Chapter 58b)
 		std::string Help = {};  // Appears under the mouse (Chapter 67c)
+		bool IsMaterial = false;  // In a file, it can be the number of a material (Chapter 69d)
 	};

 	// A function of a behaviour that gets a message (Chapter 66b)
...
 			// The compiler knows the type here. Later there is only a void*
 			auto get = [member](void* component) { return FieldValue(&(static_cast<Component*>(component)->*member)); };
 			m_Type.Fields.push_back({ name, get, range });
+			m_Type.Fields.back().IsMaterial = std::is_same_v<Value, std::shared_ptr<Material>>;
 			return *this;
 		}

```

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 		std::vector<std::shared_ptr<Material>> Materials;  // Those without a file of their own
 		bool HasMaterials = false;                         // Only a scene file has a place for them
 		bool IsQuiet = false;                              // No warnings, because nothing is saved (Chapter 60b)
+		bool KeepsMissing = false;                         // IDs of missing parts stay. Only in scenes, prefab files have other IDs (Chapter 69d)
 	};

 	FileContext MakeContext(entt::registry& registry);  // With all entities of a scene
...

 	// Chapter 69b
 	bool IsComplete(const Prefab& prefab);  // No file is missing, also not inside
+	bool HasMissing(const entt::registry& registry);  // The same question for all copies of a scene (Chapter 69d)
 	std::vector<UUID> CollectIDs(const Prefab& prefab);  // Of everything in the file, also inside of nested prefabs. The root comes first

 	// The ID of a part in the scene, or in the file of a copy further out (Chapter 60b)
```

Now the copies:

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 	{
 		return !prefab.IsMissing && std::all_of(prefab.Nested.begin(), prefab.Nested.end(),
 			[](const auto& entry) { return IsComplete(*entry.second); });
+	}
+
+	bool HasMissing(const entt::registry& registry)
+	{
+		for (auto [entity, copy] : registry.view<PrefabCopy>().each())
+			if (copy.Source->IsMissing) return true;  // Copies inside are copies too
+		return false;
 	}

 	// Nothing is missing, and the file has not changed since the last UpdatePrefabs()
...
 		return found;
 	}

+	// These always belong to the copy and never to the file. So do hidden fields
+	static bool IsPersonal(const std::string& component)
+	{
+		return component == "Name" || component == "Transform" || component == "Disabled";
+	}
+
+	// ----- A copy without its file (Chapter 69d) -----
+
+	// Materials without a file are numbers in the list of the scene file. Calls the function for each of them in an entry
+	template <typename Function>
+	static void ForEachMaterial(json& entry, Function function)
+	{
+		for (const char* group : { "Components", "Added" })
+		{
+			if (!entry.contains(group) || !entry[group].is_object()) continue;
+			for (auto&& [name, object] : entry[group].items())
+			{
+				const ComponentType* type = ComponentRegistry::Find(name);
+				if (!type || !object.is_object()) continue;
+				for (const ComponentField& field : type->Fields)
+				{
+					const auto number = object.find(field.Name);
+					if (field.IsMaterial && number != object.end() && number->is_number_unsigned()) function(*number);
+				}
+			}
+		}
+		if (!entry.contains("Parts") || !entry["Parts"].is_object()) return;
+		for (auto&& [id, own] : entry["Parts"].items())
+			if (own.is_object()) ForEachMaterial(own, function);
+	}
+
+	static void Keep(json entry, entt::registry& registry, entt::entity root, const FileContext& context)
+	{
+		KeptEntry kept;
+		ForEachMaterial(entry, [&](json& number)
+		{
+			const size_t index = number.get<size_t>();
+			number = nullptr;
+			if (index >= context.Materials.size()) return;
+			number = kept.Materials.size();
+			kept.Materials.push_back(context.Materials[index]);
+		});
+		kept.Text = entry.dump();
+		registry.emplace_or_replace<KeptEntry>(root, std::move(kept));
+	}
+
+	static json GetKept(const entt::registry& registry, entt::entity root, FileContext& context)
+	{
+		const auto* kept = registry.try_get<KeptEntry>(root);
+		if (!kept) return json::object();
+		json entry = json::parse(kept->Text);
+		ForEachMaterial(entry, [&](json& number)
+		{
+			auto& list = context.Materials;
+			const auto& material = kept->Materials[number.get<size_t>()];
+			const auto known = std::find(list.begin(), list.end(), material);
+			number = static_cast<size_t>(known - list.begin());
+			if (known == list.end()) list.push_back(material);
+		});
+		return entry;
+	}
+
+	// The copy has only a name, a place and a switch. For everything else, the entry has to wait
+	static void ReadPlaceholder(const json& entry, entt::registry& registry, entt::entity entity, const FileContext& context)
+	{
+		json place = json::object();
+		for (const char* group : { "Components", "Added" })
+		{
+			for (const auto& [name, object] : FindObject(entry, group).items())
+				if (IsPersonal(name)) place[group][name] = object;
+		}
+		for (const json& name : entry.value("Removed", json::array()))
+			if (name == "Disabled") place["Removed"].push_back(name);
+		ReadDifferences(place, registry, entity, context);
+	}
+
+	// The kept entry, and over it what somebody has changed since then. Untouched: its components after ReadPlaceholder() of an empty entry
+	static void WritePlaceholder(json& entry, const json& kept, const json& untouched, entt::registry& registry, entt::entity entity, FileContext& context)
+	{
+		for (const auto& [key, value] : kept.items())
+			entry[key] = value;
+
+		const json now = WriteComponents(registry, entity, context);
+		json removed = entry.value("Removed", json::array());
+		const auto isRemoved = [&](const std::string& name) { return std::find(removed.begin(), removed.end(), json(name)) != removed.end(); };
+		for (const auto& [name, object] : now.items())
+		{
+			if (isRemoved(name)) removed.erase(std::find(removed.begin(), removed.end(), json(name)));
+			const char* group = untouched.contains(name) && !FindObject(entry, "Added").contains(name) ? "Components" : "Added";
+			const json& known = FindObject(FindObject(entry, group), name.c_str());
+			const json& before = FindObject(untouched, name.c_str());
+			json changed = known;
+			for (const auto& [field, value] : object.items())
+			{
+				// A field of the kept entry always. Its new value can be the same as in a placeholder
+				if (known.contains(field) || !before.contains(field) || value != before[field]) changed[field] = value;
+			}
+			const bool isNew = !untouched.contains(name) && !FindObject(entry, group).contains(name);
+			if (isNew || changed != known) entry[group][name] = changed;
+		}
+		if (!now.contains("Disabled"))
+		{
+			if (untouched.contains("Disabled") && !isRemoved("Disabled")) removed.push_back("Disabled");
+			if (entry.contains("Added")) entry["Added"].erase("Disabled");
+		}
+		if (entry.contains("Added") && entry["Added"].empty()) entry.erase("Added");
+		if (!removed.empty()) entry["Removed"] = std::move(removed);
+		else entry.erase("Removed");
+	}
+
+	// Name and Transform as FillCopy() makes them
+	static json DescribePlaceholder(const std::string& path)
+	{
+		entt::registry registry;
+		const entt::entity entity = registry.create();
+		registry.emplace<Name>(entity, path);
+		registry.emplace<Transform>(entity);
+		FileContext context;
+		return WriteComponents(registry, entity, context);
+	}
+
 	void WriteCopy(json& entry, Scene& scene, entt::entity root, FileContext& context)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		const Prefab& prefab = *registry.get<PrefabCopy>(root).Source;
+		const json kept = GetKept(registry, root, context);  // Chapter 69d
+		if (prefab.IsMissing)
+		{
+			WritePlaceholder(entry, kept, DescribePlaceholder(prefab.Path), registry, root, context);
+			return;
+		}
 		WriteDifferences(entry, registry, root, root, prefab, context);

 		const std::map<UUID, entt::entity> found = FindParts(scene, root, prefab);
-		json parts = json::object();
+		std::map<UUID, json> parts;
 		for (const auto& [id, original] : prefab.Parts)
 		{
 			const auto part = found.find(id);
...
 			if (part != found.end())
 			{
 				own = json::object();
-				WriteDifferences(own, registry, part->second, root, prefab, context);
+				if (IsPrefabMissing(scene, part->second))
+					WritePlaceholder(own, FindObject(FindObject(kept, "Parts"), id.ToText().c_str()), original, registry, part->second, context);
+				else
+					WriteDifferences(own, registry, part->second, root, prefab, context);
 				if (own.empty()) continue;
 			}
-			parts[id.ToText()] = std::move(own);
-		}
-		if (!parts.empty()) entry["Parts"] = std::move(parts);
+			parts[id] = std::move(own);
+		}
+		for (const auto& [key, own] : FindObject(kept, "Parts").items())
+		{
+			const auto id = UUID::FromText(key);
+			if (id && !prefab.Parts.contains(*id)) parts[*id] = own;
+		}
+		for (auto& [id, own] : parts)
+			entry["Parts"][id.ToText()] = std::move(own);
 	}

 	void RemoveParts(const json& entry, Scene& scene, entt::entity root)
...
 	{
 		entt::registry& registry = scene.GetRegistry();
 		const Prefab& prefab = *registry.get<PrefabCopy>(root).Source;
+		registry.remove<KeptEntry>(root);
+		if (prefab.IsMissing)  // Chapter 69d
+		{
+			ReadPlaceholder(entry, registry, root, context);
+			json kept = entry;
+			for (const char* key : { "ID", "Parent", "Prefab" }) kept.erase(key);
+			if (context.KeepsMissing) Keep(std::move(kept), registry, root, context);
+			return;
+		}
 		ReadDifferences(entry, registry, root, context);

+		const bool keepsParts = context.KeepsMissing && !IsComplete(prefab);
+		json kept = json::object();
 		const std::map<UUID, entt::entity> found = FindParts(scene, root, prefab);
 		for (const auto& [key, own] : FindObject(entry, "Parts").items())
 		{
 			const auto id = UUID::FromText(key);
-			if (const auto part = id ? found.find(*id) : found.end(); part != found.end())
+			const auto part = id ? found.find(*id) : found.end();
+			const bool isPlaceholder = part != found.end() && IsPrefabMissing(scene, part->second);
+			if (keepsParts && (isPlaceholder || part == found.end())) kept["Parts"][key] = own;
+
+			if (isPlaceholder)
+				ReadPlaceholder(own, registry, part->second, context);
+			else if (part != found.end())
 				ReadDifferences(own, registry, part->second, context);
-			else if (!own.is_null())
+			else if (!own.is_null() && !keepsParts)
 				VP_CORE_WARN("{} has no part {}. What was different there is left out", prefab.Path, key);
 		}
+		if (!kept.empty()) Keep(std::move(kept), registry, root, context);
 	}

 	entt::entity AddPrefab(Scene& scene, const std::string& path)
...
 	// =========================================================================
 	// Copies follow their file (Chapter 60b)
 	// =========================================================================
-
-	// These always belong to the copy and never to the file. So do hidden fields
-	static bool IsPersonal(const std::string& component)
-	{
-		return component == "Name" || component == "Transform" || component == "Disabled";
-	}

 	// The result of WriteDifferences() without what is personal, or only that
 	static void Filter(json& own, bool personal)
...
 	{
 		FileContext context = MakeContext(registry);
 		context.HasMaterials = true;
+		context.KeepsMissing = true;  // Chapter 69d
 		return context;
 	}

...
 			for (const auto& [key, own] : FindObject(entry, "Parts").items())
 			{
 				const UUID id = *UUID::FromText(key);
+				if (!copy.Source->Parts.contains(id)) continue;  // Its file is missing (Chapter 69d)
 				const UUID rootID = registry.get<Identity>(root).ID;
 				if (own.is_null())
 				{
```

**`ReadPlaceholder()`** takes only three things from the entry: the name, the place, and if the copy is switched off. It does not add the light that the scene has given to this lamp, although we could read it. Otherwise, a light would shine on a pink cube, and the same light would be in the kept text. Which one is right after a change?

**`WritePlaceholder()`** starts with the kept text. A field of the placeholder goes over it, if the text has this field or if somebody has changed it. The first condition looks useless. Without it, you could not move a lamp back to the origin: there it looks like an untouched placeholder, and the old place in the text would win.

**The numbers of materials.** A material without a file is a number in the list of the scene file (**Chapter 59**). Each saving makes a new list. If you delete a house, material 7 may be number 5 afterwards, and the kept text would still say 7. So `Keep()` exchanges each number for a pointer to the material itself, and `GetKept()` gives it the number that it has today.

**A lamp on a desk.** If only the lamp file is missing, the desk is there, with a placeholder on it. Then the entry of the desk is read as always. Only what it says about parts that the desk does not know goes into `KeptEntry`.

**`GetPartChanges()`** asked the prefab for the name of a part that is gone. Now this can be a part of which nobody knows the name.

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 		if (const entt::entity camera = scene.GetActiveCamera(); camera != entt::null)
 			root["Camera"] = scene.GetID(camera).ToText();
 		FileContext context;
+		context.KeepsMissing = true;
 		WriteEntities(root, scene, CollectScene(scene), context);
 		return root;
 	}
...
 				context.Entities[scene.GetID(part)] = part;
 		}

+		// An ID that nobody has can belong to a missing part. If nothing is missing, it is an error (Chapter 69d)
+		context.KeepsMissing = HasMissing(registry);
+
 		for (size_t i = 0; i < created.size(); i++)
 		{
 			const json& entry = root["Entities"][i];
...
 		// A parent or a reference outside of the text keeps its ID. Perhaps the scene has it when the text comes back
 		entt::registry& registry = scene.GetRegistry();
 		FileContext context = MakeContext(registry);
+		context.KeepsMissing = true;
 		for (entt::entity entity : saved)
 			context.IDs[entity] = scene.GetID(entity);

```

**`KeepsMissing`** is only on for scenes. While we read a prefab file, the IDs are those of that file. Such an ID in a scene file would point to nothing.

---

## Step 2: References, Parents and the Camera

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 		}
 	};

+	// The ID that a scene file has for this field, if it points to a part whose prefab is missing (Chapter 69d)
+	static bool WriteKept(json& object, const entt::registry& registry, entt::entity entity, const std::string& type,
+		const ComponentField& field, const FieldValue& value, const FileContext& context)
+	{
+		auto* const* target = std::get_if<entt::entity*>(&value);
+		const auto* kept = registry.try_get<KeptReferences>(entity);
+		if (!target || registry.valid(**target) || !kept) return false;
+		const auto id = kept->IDs.find(type + "." + field.Name);
+		if (id == kept->IDs.end()) return false;
+
+		if (context.KeepsMissing)
+			object[field.Name] = id->second.ToText();
+		else if (!context.IsQuiet)
+			VP_CORE_WARN("\"{}\" points to a part of a missing prefab, so it is empty in this file", field.Name);
+		return context.KeepsMissing;
+	}
+
+	static bool ReadKept(const json& entry, entt::registry& registry, entt::entity entity, const std::string& type,
+		const ComponentField& field, const FieldValue& value, const FileContext& context)
+	{
+		auto* const* target = std::get_if<entt::entity*>(&value);
+		if (!target) return false;
+
+		const std::string name = type + "." + field.Name;
+		if (auto* kept = registry.try_get<KeptReferences>(entity)) kept->IDs.erase(name);
+		const auto id = entry.is_string() ? UUID::FromText(entry.get<std::string>()) : std::nullopt;
+		if (!context.KeepsMissing || !id || context.Entities.contains(*id)) return false;
+		registry.get_or_emplace<KeptReferences>(entity).IDs[name] = *id;
+		**target = entt::null;
+		return true;
+	}
+
 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context)
 	{
 		ComponentRegistry::WarnAboutUnknown(registry, entity);
...
 			json object = json::object();  // Stays empty for a type without data
 			void* component = type.Find(registry, entity);
 			for (const ComponentField& field : type.Fields)
-				std::visit(FieldWriter{ field, object, registry, context }, field.Get(component));
+			{
+				const FieldValue value = field.Get(component);
+				if (!WriteKept(object, registry, entity, type.Name, field, value, context))
+					std::visit(FieldWriter{ field, object, registry, context }, value);
+			}
 			root[type.Name] = object;
 		}

...
 			for (const ComponentField& field : type->Fields)
 			{
 				const auto entry = object.find(field.Name);
-				if (entry != object.end())
-					std::visit(FieldReader{ field, *entry, context }, field.Get(component));
+				if (entry == object.end()) continue;
+				const FieldValue value = field.Get(component);
+				if (!ReadKept(*entry, registry, entity, name, field, value, context))
+					std::visit(FieldReader{ field, *entry, context }, value);
 			}
 		}
 	}
...
 			for (const ComponentField& field : type.Fields)
 			{
 				const FieldValue value = field.Get(component);
+				if (WriteKept(object, registry, entity, type.Name, field, value, context)) continue;  // Chapter 69d
 				if (inFile != original.end() && !(field.Hidden && isRoot))  // Hidden fields of the root always belong to the copy
 				{
 					json mine = json::object();
```

**A valid target wins.** If you choose another target for the duck while the lamp is missing, `WriteKept()` does not use the old ID.

**Before the comparison.** In `WriteDifferences()`, the kept ID comes before we compare with the prefab. For a comparison, the field is empty, and perhaps it is empty in the prefab too. We would think that nothing is different.

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 				&& !components.contains(type.Name) && !added.contains(type.Name))
 				type.Remove(registry, entity);
 		}
-		registry.remove<UnknownComponents>(entity);
+		registry.remove<UnknownComponents, KeptReferences>(entity);
 	}

 	// Give the root and its parts the contents of the prefab. Parts that exist already are found by their ID in the scene
...
 		}
 		else if (own.contains("Parts"))
 			own["Parts"].erase(reverted.Part);
-		registry.remove<UnknownComponents>(root);
+		registry.remove<UnknownComponents, KeptReferences>(root);

 		const UUID rootID = scene.GetID(root);
 		std::set<UUID> before, after;
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 			entry["ID"] = context.IDs[entity].ToText();
 			if (const auto parent = context.IDs.find(scene.GetParent(entity)); parent != context.IDs.end())
 				entry["Parent"] = parent->second.ToText();
+			else if (const auto* kept = registry.try_get<KeptParent>(entity); kept && context.KeepsMissing)
+				entry["Parent"] = kept->ID.ToText();  // Chapter 69d

 			if (const auto* link = registry.try_get<PrefabCopy>(entity))
 			{
...
 		root["Version"] = s_Version;
 		if (const entt::entity camera = scene.GetActiveCamera(); camera != entt::null)
 			root["Camera"] = scene.GetID(camera).ToText();
+		else if (scene.GetMissingCamera() != UUID())
+			root["Camera"] = scene.GetMissingCamera().ToText();  // Chapter 69d
 		FileContext context;
 		context.KeepsMissing = true;
 		WriteEntities(root, scene, CollectScene(scene), context);
...

 			const auto id = ReadID(entry, "Parent");
 			const auto parent = id ? context.Entities.find(*id) : context.Entities.end();
-			if (parent == context.Entities.end() || !scene.SetParent(created[i], parent->second, false))
+			if (id && parent == context.Entities.end() && context.KeepsMissing)
+				registry.emplace_or_replace<KeptParent>(created[i], *id);
+			else if (parent == context.Entities.end() || !scene.SetParent(created[i], parent->second, false))
 				VP_CORE_WARN("{}: {} cannot be the parent of an entity. That one gets no parent", name, entry["Parent"].dump());
 		}
 		return created;
...
 		const auto id = ReadID(root, "Camera");
 		if (const auto camera = id ? context.Entities.find(*id) : context.Entities.end(); camera != context.Entities.end())
 			scene.SetActiveCamera(camera->second);
+		else if (id && context.KeepsMissing)
+			scene.SetMissingCamera(*id);
 		else
 			VP_CORE_WARN("{}: the scene has no camera", name);

```

An entity that belongs below a missing part becomes a root. Its place is relative to the part, so it stands somewhere near the origin of the world. It would be nicer to hide it, but then you could not find it either.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff

         // The entity through which the scene is seen. entt::null if there is none, or if it is gone (Chapter 59)
         entt::entity GetActiveCamera() const { return m_Registry.valid(m_ActiveCamera) ? m_ActiveCamera : entt::null; }
-        void SetActiveCamera(entt::entity camera) { m_ActiveCamera = camera; }
+        void SetActiveCamera(entt::entity camera) { m_ActiveCamera = camera; m_MissingCamera = {}; }
+
+        // The camera in the scene file, if it is in a prefab whose file is missing (Chapter 69d). All zero if there is none
+        const UUID& GetMissingCamera() const { return m_MissingCamera; }
+        void SetMissingCamera(const UUID& id) { m_MissingCamera = id; }

         // entt::null if the entity has no parent
         entt::entity GetParent(entt::entity entity) const;
...

         entt::registry m_Registry;
         entt::entity m_ActiveCamera = entt::null;
+        UUID m_MissingCamera;  // Chapter 69d
         uint64_t m_NextOrder = 0;
         std::deque<Removal> m_Waiting;
         int m_Holds = 0;
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
             if (!m_Registry.valid(parent) || !m_Registry.all_of<Transform>(parent)) return false;
             if (parent == child || IsBelow(parent, child)) return false;  // This would be a circle
         }
+        if (parent != entt::null) m_Registry.remove<KeptParent>(child);  // It has another one now (Chapter 69d)
         if (parent == GetParent(child)) return true;

         // The next loading would bring the part back, and then it would exist twice (Chapter 60).
...

         // Not m_Registry = {}: a new registry would count from the start, and old handles would seem valid again
         m_Registry.clear();
-        m_ActiveCamera = entt::null;
+        SetActiveCamera(entt::null);
     }

     void Scene::Renew()
```

Both functions forget the old ID, but only if there is something new. `UpdateCopy()` takes entities away from their parent for a moment, and that is no decision.

---

## Step 3: The File Comes Back

`UpdatePrefabs()` left such copies alone, with the comment that the references are lost already. They are not lost any more:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	/**
 	 * Cut the link: from now on the scene file contains the whole branch. The entities keep their IDs.
 	 * Copies inside stay linked, and the parts of those get new IDs, because an ID starts at the outermost copy (Chapter 60b).
+	 * Not possible while a file is missing (Chapter 69d).
 	 * @param root The root of a copy that is not inside another one (Chapter 60b)
 	 */
 	VizEngine_API void UnpackPrefab(Scene& scene, entt::entity root);
...
 	 * before Scene::UpdateWorldTransforms(). Entities that are still in the file keep their handle,
 	 * and all of them keep their own values (Chapter 69c).
 	 * All behaviours of the copy end before, and start again (Chapter 66).
+	 * If a missing file is there again, its copies get their parts, and everything that pointed to these parts does so again (Chapter 69d).
 	 */
 	VizEngine_API void UpdatePrefabs(Scene& scene);

...
 	/** The file that the entity comes from. Empty for an entity of the scene. */
 	VizEngine_API std::string GetPrefabPath(const Scene& scene, entt::entity entity);

-	/** True for the root of a copy whose file is missing. There is nothing below it, and the scene cannot be saved. */
+	/** True for the root of a copy whose file is missing. There is nothing below it. */
 	VizEngine_API bool IsPrefabMissing(const Scene& scene, entt::entity entity);

 	/** Put a pink cube at each copy whose file is missing. The engine calls it after loading (Chapter 65). */
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		if (registry.all_of<PrefabPart>(root))
 		{
 			VP_CORE_ERROR("Only the outermost copy can be unpacked");
+			return;
+		}
+		if (!IsComplete(*registry.get<PrefabCopy>(root).Source))  // Nobody knows what it would have to contain (Chapter 69d)
+		{
+			VP_CORE_ERROR("Cannot unpack the copy of {}. A file is missing", GetPrefabPath(scene, root));
 			return;
 		}

...
 			scene.SetParent(others[i], parents[i], false);
 	}

+	// Kept IDs that somebody has now, after some copies have got their parts (Chapter 69d)
+	static void FindMissing(Scene& scene)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const FileContext context = MakeContext(registry);
+		const bool canWait = HasMissing(registry);  // For another file
+		const auto find = [&](const UUID& id)
+		{
+			const auto entity = context.Entities.find(id);
+			if (entity == context.Entities.end() && !canWait) VP_CORE_WARN("No prefab has a part {}. What pointed to it is empty now", id.ToText());
+			return entity != context.Entities.end() ? entity->second : entt::null;
+		};
+
+		for (auto [entity, kept] : registry.view<KeptReferences>().each())
+		{
+			for (const ComponentType& type : ComponentRegistry::GetAll())
+			{
+				void* component = type.Find(registry, entity);
+				if (!component) continue;
+				for (const ComponentField& field : type.Fields)
+				{
+					const FieldValue value = field.Get(component);
+					auto* const* target = std::get_if<entt::entity*>(&value);
+					const auto id = target ? kept.IDs.find(type.Name + "." + field.Name) : kept.IDs.end();
+					if (id != kept.IDs.end() && !registry.valid(**target)) **target = find(id->second);
+				}
+			}
+		}
+		for (entt::entity entity : scene.GetRoots())  // In the order of the file
+		{
+			const auto* kept = registry.try_get<KeptParent>(entity);
+			if (const entt::entity parent = kept ? find(kept->ID) : entt::null; parent != entt::null)
+				scene.SetParent(entity, parent, false);
+		}
+		if (const UUID camera = scene.GetMissingCamera(); camera != UUID())
+		{
+			if (const entt::entity entity = find(camera); entity != entt::null) scene.SetActiveCamera(entity);
+		}
+		if (!canWait)
+		{
+			registry.clear<KeptReferences, KeptParent>();
+			scene.SetMissingCamera({});
+		}
+
+		std::vector<entt::entity> cubes;
+		for (entt::entity cube : registry.view<MissingCube>())
+			if (!IsPrefabMissing(scene, scene.GetParent(cube))) cubes.push_back(cube);
+		for (entt::entity cube : cubes)
+			registry.destroy(cube);
+	}
+
 	void UpdatePrefabs(Scene& scene)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		std::map<std::shared_ptr<const Prefab>, std::shared_ptr<const Prefab>> newest;
 		std::vector<entt::entity> old;
+		bool wasMissing = false;  // Chapter 69d
 		for (auto [root, copy] : registry.view<PrefabCopy>(entt::exclude<PrefabPart>).each())
 		{
 			const auto [entry, isNew] = newest.try_emplace(copy.Source);
 			if (isNew) entry->second = Assets::GetPrefab(copy.Source->Path);
-			// If something is missing, the references to it are lost already. Only LoadScene() brings them back
-			if (entry->second != copy.Source && IsComplete(*copy.Source) && IsComplete(*entry->second)) old.push_back(root);
+			if (entry->second == copy.Source || !IsComplete(*entry->second)) continue;
+			old.push_back(root);
+			wasMissing |= !IsComplete(*copy.Source);
 		}
 		if (old.empty()) return;

...
 		for (entt::entity root : old)
 			if (registry.valid(root))  // The behaviours of another copy can have removed it (Chapter 66)
 				UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context, {});
+		if (wasMissing) FindMissing(scene);
 	}

 	void RevertPrefab(Scene& scene, entt::entity root)
...
 			const entt::entity cube = scene.Add(Assets::GetMesh("builtin/cube"), "Missing");
 			registry.get<MeshRenderer>(cube).Surface->BaseColor = glm::vec4(1.0f, 0.0f, 1.0f, 1.0f);
 			registry.emplace<Transient>(cube);
+			registry.emplace<MissingCube>(cube);
 			scene.SetParent(cube, copy, false);
 		}
 	}
```

**There is no code that repairs a copy.** `UpdateCopy()` writes down what is different, fills the copy with the new contents, and reads the differences again (**Chapter 69c**). For a placeholder, what is different is the kept text. A missing file that comes back is an update like any other.

**`FindMissing()`** does the rest. It looks for each kept ID. If another file is still missing, an ID that nobody has can wait. If not, the log says so, and we forget it.

**The pink cube** is a child of the copy, and it is not a part of the prefab. `UpdateCopy()` keeps such children, because they are usually entities that you have put there. So the cube has a component that says what it is.

**Unpack** is refused now if a file inside is missing. The lamp would become an ordinary part of the scene, with text about parts whose IDs are calculated in another way after that.

---

## Step 4: Add Writes the File

The second reason not to save is the time between **Add to Prefab** and **Apply**. We could save new parts in the scene too. But what is a new part that is not in the prefab file? An entity of the scene that is below a copy. We have had that since **Chapter 60**, and it is saved. So the state in between is not needed. `AddToPrefab()` writes the file at once:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 	{
 		UUID InFile;  // Its ID in the prefab file
 		entt::entity Copy = entt::null;  // The root of the copy. The parents do not tell which one it is (Chapter 60b)
-		bool IsNew = false;              // From AddToPrefab(), and not in the file yet (Chapter 60b)
 	};

 	// The next three keep what a scene file says about the parts of a prefab whose file is missing (Chapter 69d).
```

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff

 	/**
 	 * Throw away all changes of a copy and its parts, except for the Name, Transform, Disabled and hidden fields of its root (Chapter 60b).
-	 * What AddToPrefab() has added and ApplyToPrefab() has not written goes back to the scene.
 	 * @param root The root of a copy that is not inside another one
 	 */
 	VizEngine_API void RevertPrefab(Scene& scene, entt::entity root);
...
 	VizEngine_API std::map<UUID, PartChanges> GetPartChanges(Scene& scene);

 	/**
-	 * Make an entity of the scene that is directly below a copy a part of it, with everything below (Chapter 60b).
-	 * ApplyToPrefab() then writes it into the file. Until then, the scene cannot be saved.
+	 * Write an entity of the scene that is directly below a copy into the file, with everything below, and make it a part (Chapter 60b).
+	 * Nothing else of the copy is written (Chapter 69d).
+	 * @param copy One of GetPrefabCopies() of its parent. entt::null: the first one
 	 * @return False if that is not possible, for example for the active camera
 	 */
-	VizEngine_API bool AddToPrefab(Scene& scene, entt::entity entity);
+	VizEngine_API bool AddToPrefab(Scene& scene, entt::entity entity, entt::entity copy = entt::null);

 	/** The roots of all copies that the entity belongs to, from the inside to the outside (Chapter 60b). Can start with the entity itself. */
 	VizEngine_API std::vector<entt::entity> GetPrefabCopies(const Scene& scene, entt::entity entity);
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 	}

 	// The entities are in the prefab file, or will be, under the ID that they had in the scene. Parents come first
-	static void MakeParts(entt::registry& registry, const std::vector<entt::entity>& entities, entt::entity copy, bool isNew)
+	static void MakeParts(entt::registry& registry, const std::vector<entt::entity>& entities, entt::entity copy)
 	{
 		for (entt::entity entity : entities)
 		{
 			if (entity == copy) continue;
 			UUID& id = registry.get<Identity>(entity).ID;
 			if (!registry.all_of<PrefabPart>(entity))  // Else it is a part of a copy inside
-				registry.emplace<PrefabPart>(entity, id, copy, isNew);
+				registry.emplace<PrefabPart>(entity, id, copy);
 			id = GetPartID(registry, registry.get<PrefabPart>(entity));
 		}
 	}
...
 			materials[context.Materials[i]] = prefab->Materials[i];
 		for (entt::entity each : saved)
 			ReplaceMaterials(registry, each, materials);
-		MakeParts(registry, saved, entity, false);
+		MakeParts(registry, saved, entity);
 		registry.emplace<PrefabCopy>(entity, prefab);
 		VP_CORE_INFO("Saved {} entities to {}", saved.size(), prefab->Path);
 		return true;
...
 				gone.insert(parts[i]);
 			else
 			{
-				// AddToPrefab() without ApplyToPrefab(), or the camera. It belongs to the scene (again)
+				// The camera. It belongs to the scene from now on
 				id = UUID::Create();
 				registry.remove<PrefabPart>(parts[i]);
 				others.push_back(parts[i]);
...
 		return true;
 	}

-	bool AddToPrefab(Scene& scene, entt::entity entity)
+	bool AddToPrefab(Scene& scene, entt::entity entity, entt::entity copy)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		if (!registry.valid(entity) || registry.all_of<PrefabPart>(entity)) return false;
-		const entt::entity root = scene.GetPrefabRoot(scene.GetParent(entity));
+		const std::vector<entt::entity> copies = GetPrefabCopies(scene, scene.GetParent(entity));
+		const entt::entity root = copy == entt::null && !copies.empty() ? copies.front() : copy;
 		const std::vector<entt::entity> added = CollectSaved(scene, entity);
-		if (root == entt::null || added.empty() || !IsReady(registry.get<PrefabCopy>(root))
+		if (std::find(copies.begin(), copies.end(), root) == copies.end() || added.empty()
+			|| !std::all_of(copies.begin(), copies.end(), [&](entt::entity each) { return IsReady(registry.get<PrefabCopy>(each)); })
 			|| std::find(added.begin(), added.end(), scene.GetActiveCamera()) != added.end())
 		{
-			VP_CORE_ERROR("Cannot add this to a prefab. It is not directly below a copy, is not saved, or contains the active camera");
+			VP_CORE_ERROR("Cannot add this to a prefab. It is not directly below a copy, is not saved, or contains the active camera, or a file is missing");
 			return false;
 		}
-		if (!CanContain(registry, added, registry.get<PrefabCopy>(root).Source->Path)) return false;
-
+		const std::shared_ptr<const Prefab> old = registry.get<PrefabCopy>(root).Source;
+		if (!CanContain(registry, added, old->Path)) return false;
+
+		// The old text and the new entries. Other changes of this copy stay out of the file (Chapter 69d)
+		std::vector<entt::entity> parts, others;
+		CollectParts(scene, root, parts, others);
+		FileContext context;
+		context.HasMaterials = true;
+		context.Materials = old->Materials;  // They keep their numbers
+		for (entt::entity part : parts)
+			context.IDs[part] = part == root ? old->RootID : GetPartID(registry, registry.get<PrefabPart>(part), root);
+		if (!old->Parts.contains(context.IDs[scene.GetParent(entity)]) && scene.GetParent(entity) != root)
+		{
+			VP_CORE_ERROR("Cannot add this to {}. Its parent is not in that file", old->Path);
+			return false;
+		}
+		json file;
+		WriteEntities(file, scene, added, context);
+		file["Entities"].insert(file["Entities"].begin(), old->Entities.begin(), old->Entities.end());
+		if (!WriteJson(Paths::Resolve(old->Path), file)) return false;
+		const auto prefab = Assets::LoadPrefab(old->Path);
+		if (prefab->IsMissing) return false;
+
+		MaterialMap materials;
+		for (size_t i = 0; i < context.Materials.size(); i++)
+			materials[context.Materials[i]] = prefab->Materials[i];
+		for (entt::entity part : parts)
+			ReplaceMaterials(registry, part, materials);
 		for (entt::entity each : added)
-			scene.GetID(each);
-		MakeParts(registry, added, root, true);
+			ReplaceMaterials(registry, each, materials);
+		MakeParts(registry, added, root);
+		UpdatePrefabs(scene);
+		VP_CORE_INFO("Added {} entities to {}", added.size(), prefab->Path);
 		return true;
 	}

```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 			const auto* copy = registry.try_get<PrefabCopy>(entity);
 			if (copy && copy->Source->IsMissing)
 				return copy->Source->Path + " is missing. Repair it and load the scene again, or delete the copy";
-		}
-
-		// They would be in neither of the two files (Chapter 60b)
-		for (entt::entity entity : saved)
-		{
-			const auto* part = registry.try_get<PrefabPart>(entity);
-			if (part && part->IsNew)
-				return registry.get<PrefabCopy>(part->Copy).Source->Path + " has new parts. Apply them to the prefab, or revert the copy";
 		}
 		return "";
 	}
```

**Only the new part.** `ApplyToPrefab()` writes the whole copy as it is now. If you add a cup to a desk whose lamp is off, you do not want ten desks without light. So the file gets its old text, and the entries of the cup after it.

**Which file?** A cup that is below a lamp on a desk can belong to the lamp or to the desk. The new parameter says which. Without it, it is the inner one, as before.

In the tests, a few lines with **Apply** go, and two tests are new:

**Update `Tests/src/PrefabEditingTests.cpp`:**

```diff
 	Registry.emplace<PrefabEditPointer>(spoon, cup);
 	Registry.emplace<PrefabEditPointer>(Add("Watcher"), spoon);

-	REQUIRE(AddToPrefab(TestScene, cup));
+	REQUIRE(AddToPrefab(TestScene, cup));  // Writes the file (Chapter 69d)
 	CHECK(TestScene.GetPrefabRoot(cup) == copy);
 	CHECK(TestScene.GetPrefabRoot(spoon) == copy);
 	CHECK(Height(cup) == 3.0f);
-	REQUIRE(ApplyToPrefab(TestScene, copy));
 	UpdatePrefabs(TestScene);
 	CHECK(Registry.valid(cup));
 	CHECK(Target(Find("Watcher")) == spoon);
...
 	CHECK(AddToPrefab(TestScene, cup));
 }

-TEST_CASE_FIXTURE(PrefabEditFixture, "New parts cannot get lost when the scene is saved before Apply")
+TEST_CASE_FIXTURE(PrefabEditFixture, "Add to Prefab writes only the new part")
 {
 	const entt::entity copy = AddCopy(Lamp, "Copy");
-	const entt::entity cup = Add("Cup", copy);
-	REQUIRE(AddToPrefab(TestScene, cup));
-	CHECK_FALSE(SaveScene(SceneFile, TestScene));
-
-	// The copy of a new part is new too
-	const entt::entity second = TestScene.Duplicate(copy);
-	for (entt::entity each : { copy, second })
-	{
-		CHECK_FALSE(SaveScene(SceneFile, TestScene));
-		RevertPrefab(TestScene, each);
-	}
-	CHECK(Count("Cup") == 2);
-	CHECK(TestScene.GetPrefabRoot(cup) == Nobody);
-	SaveAndLoad();  // Entities of the scene again, with different IDs
-	CHECK(Count("Cup") == 2);
+	Registry.get<Name>(Part(copy, "c")).Value = "My Shade";
+	Registry.get<PrefabEditSpin>(copy).Speed = 9.0f;
+	Add("Cup", Part(copy, "b"));
+	SaveAndLoad();  // An entity of the scene until then
+	CHECK(Has(SceneFile, "Cup"));

 	REQUIRE(AddToPrefab(TestScene, Find("Cup")));
-	CHECK_FALSE(SaveScene(SceneFile, TestScene));
-	REQUIRE(ApplyToPrefab(TestScene, GetPrefabCopies(TestScene, Find("Cup")).at(0)));
-	CHECK(SaveScene(SceneFile, TestScene));
+	CHECK(Has(Lamp, "Cup"));
+	CHECK_FALSE(Has(Lamp, "My Shade"));
+	SaveAndLoad();
+	CHECK_FALSE(Has(SceneFile, "Cup"));
+	CHECK(Below(Find("Copy")) == "Bulb(Cup())My Shade()");
+	CHECK(Speed(Find("Copy")) == 9.0f);
+}
+
+TEST_CASE_FIXTURE(PrefabEditFixture, "Add to Prefab writes the file that you choose")
+{
+	WriteDesk();
+	const entt::entity desk = AddCopy(Desk, "Desk");
+	AddCopy(Lamp, "Lamp");
+	const entt::entity cup = Add("Cup", Part(desk, "b", "b"));  // At the bulb of the left lamp
+	CHECK_FALSE(AddToPrefab(TestScene, cup, Find("Lamp")));     // Not around it
+	const std::string lamp = Read(Lamp);
+	SUBCASE("The lamp")
+	{
+		REQUIRE(AddToPrefab(TestScene, cup, Part(desk, "b")));
+		CHECK(Count("Cup") == 3);  // Left, right and alone
+		CHECK_FALSE(Has(Desk, "Cup"));
+	}
+	SUBCASE("The desk")
+	{
+		REQUIRE(AddToPrefab(TestScene, cup, desk));
+		CHECK(Count("Cup") == 1);
+		CHECK(Read(Lamp) == lamp);
+		CHECK(Has(Desk, "Cup"));
+	}
+	CHECK(TestScene.GetParent(cup) == Part(desk, "b", "b"));
+	SaveAndLoad();
+	CHECK_FALSE(Has(SceneFile, "Cup"));
+	CHECK(Below(Part(Find("Desk"), "b")) == "Bulb(Cup())Shade()");
 }

 TEST_CASE_FIXTURE(PrefabEditFixture, "Revert brings back the file, but not the place")
...

 	REQUIRE(AddToPrefab(TestScene, lamp));
 	CHECK(GetPrefabCopies(TestScene, bulb) == Entities{ lamp, table });
-	REQUIRE(ApplyToPrefab(TestScene, table));
-	UpdatePrefabs(TestScene);
 	CHECK_FALSE(Has(Table, "Bulb"));
 	CHECK(Below(other) == "Top(Lamp(Bulb()Shade()))");
 	CHECK(Target(Find("Watcher")) == bulb);
...
 	Registry.emplace<PrefabEditPointer>(Add("Watcher"), cup);
 	REQUIRE(AddToPrefab(TestScene, cup));
 	CHECK(GetPrefabCopies(TestScene, cup) == Entities{ left, desk });
-	REQUIRE(ApplyToPrefab(TestScene, left));
-	UpdatePrefabs(TestScene);
 	CHECK(Registry.valid(cup));
 	CHECK(Below(lamp) == "Bulb(Cup())Shade()");
 	CHECK(Count("Cup") == 3);  // The lamp and the two of the desk
...
 	CHECK(TestScene.GetParent(desk) == Part(lamp, "b"));
 }

-TEST_CASE_FIXTURE(PrefabEditFixture, "Apply refuses a circle")
+TEST_CASE_FIXTURE(PrefabEditFixture, "Add to Prefab refuses a circle")
 {
 	Write(Table, { Entity("a", "", "Table", 0) });
 	const entt::entity lamp = AddCopy(Lamp, "Lamp"), table = AddCopy(Table, "Table");
 	REQUIRE(TestScene.SetParent(table, lamp));
-	REQUIRE(AddToPrefab(TestScene, table));
-
-	// Before it is applied, somebody puts a lamp into the file of the table
+
+	// Somebody puts a lamp into the file of the table
 	Write(Table, { Entity("a", "", "Table", 0), Link("b", "a", Lamp) });
 	Assets::LoadPrefab(Table);
 	REQUIRE(Assets::GetBrokenFiles().empty());
 	const std::string before = Read(Lamp);
-	CHECK_FALSE(ApplyToPrefab(TestScene, lamp));
+	CHECK_FALSE(AddToPrefab(TestScene, table));  // It has just changed
+	UpdatePrefabs(TestScene);
+	CHECK_FALSE(AddToPrefab(TestScene, table));  // The lamp would contain itself
 	CHECK(Read(Lamp) == before);
-
-	UpdatePrefabs(TestScene);
 	UpdatePrefabs(TestScene);
 	CHECK(Registry.view<Identity>().size() < 50);
 	CHECK(Below(AddCopy(Lamp, "New")) == "Bulb()Shade()");
```

Build, and run the tests. All of them pass.

---

## Step 5: Each Scene Can Be Saved

Nothing is left that `CheckScene()` could refuse. It goes, and with it everything that had to ask:

**Update `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```diff
 	 * Write all entities except those that are Transient or below one. The scene is saved as it is now.
 	 * Files of materials are not written, see Assets::SaveMaterial().
 	 * A copy of a prefab is saved as a link (Chapter 60) with everything that is different at its root and
-	 * at its parts (Chapter 69c). If the prefab file is missing, nothing is saved, because something would get lost.
+	 * at its parts (Chapter 69c).
+	 * If the prefab file is missing, everything that the scene says about it stays as it was (Chapter 69d).
 	 * @return False if that is not possible. Then the old file is unchanged
 	 */
 	VizEngine_API bool SaveScene(const std::filesystem::path& file, Scene& scene);
...

 	/**
 	 * What SaveScene() would write now, letter by letter (Chapter 67e). Two equal texts are two equal scenes.
-	 * It does not ask CheckScene(), so what a file could not keep is missing in the text.
 	 */
 	VizEngine_API std::string WriteSceneText(Scene& scene);

...
 	 * @param name Only for the log
 	 */
 	VizEngine_API bool ReadSceneText(const std::string& text, const std::string& name, Scene& scene);
-
-	/** Why SaveScene() would refuse this scene (Chapter 67e). Empty if it can be saved. */
-	VizEngine_API std::string CheckScene(const Scene& scene);

 	/**
 	 * These entities and everything below them, in the format of a scene file (Chapter 69b). Transient ones are left out.
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 		for (entt::entity root : scene.GetRoots())
 			Collect(scene, root, saved);
 		return saved;
-	}
-
-	std::string CheckScene(const Scene& scene)
-	{
-		const entt::registry& registry = scene.GetRegistry();
-		const std::vector<entt::entity> saved = CollectScene(scene);
-
-		// Its parts are not there, so references to them would get lost (Chapter 60)
-		for (entt::entity entity : saved)
-		{
-			const auto* copy = registry.try_get<PrefabCopy>(entity);
-			if (copy && copy->Source->IsMissing)
-				return copy->Source->Path + " is missing. Repair it and load the scene again, or delete the copy";
-		}
-		return "";
 	}

 	static json WriteScene(Scene& scene)
...

 	bool SaveScene(const fs::path& file, Scene& scene)
 	{
-		if (const std::string fault = CheckScene(scene); !fault.empty())
-		{
-			VP_CORE_ERROR("The scene is not saved, because {}", fault);
-			return false;
-		}
 		const json root = WriteScene(scene);
 		if (!WriteJson(file, root)) return false;

```

Somebody should still say which files are missing:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 #include <entt/entity/entity.hpp>
 #include <map>
 #include <memory>
+#include <set>
 #include <string>
 #include <vector>

...
 	/** True for the root of a copy whose file is missing. There is nothing below it. */
 	VizEngine_API bool IsPrefabMissing(const Scene& scene, entt::entity entity);

+	/** False if the file of the copy is missing, or a file inside of it (Chapter 69d). */
+	VizEngine_API bool IsPrefabComplete(const Scene& scene, entt::entity root);
+
+	/** The missing files, also of copies inside other copies (Chapter 69d). */
+	VizEngine_API std::set<std::string> GetMissingPrefabs(const Scene& scene);
+
 	/** Put a pink cube at each copy whose file is missing. The engine calls it after loading (Chapter 65). */
 	VizEngine_API void ShowMissingPrefabs(Scene& scene);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		if (wasMissing) FindMissing(scene);
 	}

+	bool IsPrefabComplete(const Scene& scene, entt::entity root)
+	{
+		const auto* copy = scene.GetRegistry().try_get<PrefabCopy>(root);
+		return copy && IsComplete(*copy->Source);
+	}
+
+	std::set<std::string> GetMissingPrefabs(const Scene& scene)
+	{
+		std::set<std::string> files;
+		for (auto [entity, copy] : scene.GetRegistry().view<PrefabCopy>().each())
+			if (copy.Source->IsMissing) files.insert(copy.Source->Path);
+		return files;
+	}
+
 	void RevertPrefab(Scene& scene, entt::entity root)
 	{
 		entt::registry& registry = scene.GetRegistry();
```

Now the editor:

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 #include <VizEngine/Core/SceneRuntime.h>

 #include <map>
+#include <set>
 #include <string>
 #include <vector>

...

 		// The results of the last Compare()
 		bool IsChanged() const { return m_IsChanged; }
-		const std::string& GetFault() const { return m_Fault; }  // Why the scene cannot be saved, or empty
 		const std::string& GetText() const { return m_Text; }    // Chapter 67f
 		const PartChangeMap& GetPartChanges() const { return m_PartChanges; }  // Chapter 69c
+		const std::set<std::string>& GetMissingPrefabs() const { return m_MissingPrefabs; }  // Chapter 69d

 		/**
 		 * @param path Such as "assets/scenes/street.scene". It becomes the path of the scene
...
 		VizEngine::SceneRuntime& m_Runtime;
 		std::string m_Saved;
 		std::string m_Text;
-		std::string m_Fault;
 		bool m_IsChanged = false;
 		PartChangeMap m_PartChanges;  // Chapter 69c
+		std::set<std::string> m_MissingPrefabs;  // Chapter 69d

 		// Chapter 67f
 		VizEngine::FileWatch m_Watch;
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff
 			m_PartChanges = VizEngine::GetPartChanges(m_Runtime.GetScene());
 		m_Text = std::move(text);
 		m_IsChanged = m_Text != m_Saved;
-		m_Fault = VizEngine::CheckScene(m_Runtime.GetScene());
+		m_MissingPrefabs = VizEngine::GetMissingPrefabs(m_Runtime.GetScene());
 	}

 	bool SceneDocument::Save(const std::string& path)
```

**Update `Editor/src/Core/Recovery.cpp`:**

```diff

 	void Recovery::Write(const SceneDocument& document)
 	{
-		if (!Options.Enabled || !document.IsChanged() || !document.GetFault().empty()) return;
+		if (!Options.Enabled || !document.IsChanged()) return;
 		if (m_IsOurs && document.GetText() == m_Text) return;

 		m_Path = document.GetPath();
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 			RunNext();
 			return;
 		}
-		m_Document.Compare();
-		ShowMessage(m_Document.GetFault().empty() ? path + " cannot be written. The console says why."
-			: "The scene cannot be saved: " + m_Document.GetFault() + ".");
+		ShowMessage(path + " cannot be written. The console says why.");
 	}

 	void SceneFiles::WhenSaved(std::function<void()> next)
...
 		m_Document.Compare();
 		const std::string& path = m_Document.GetPath();
 		const bool isChanged = m_Document.IsChanged();
-		if (!path.empty() && !(isChanged && m_Document.GetFault().empty()))
-		{
-			// The text of a scene with a missing prefab is not complete, and saving it later would make that final
-			if (isChanged)
-				ShowMessage("There is a new build of the game. The changes of " + path + " are lost, because it cannot be saved: " + m_Document.GetFault() + ".");
-			else
-				m_Opening = path;
+		if (!path.empty() && !isChanged)
+		{
+			m_Opening = path;
 			return "";
 		}

...

 	void SceneFiles::DrawQuestion()
 	{
-		const std::string& fault = m_Document.GetFault();
 		ImGui::Text("\"%s\" has changes that are not saved.", m_Document.GetName().c_str());
-		if (!fault.empty())
-			ImGui::Text("It cannot be saved: %s.", fault.c_str());
 		ImGui::Spacing();

 		// Each answer closes the popup. What follows can open another one
-		ImGui::BeginDisabled(!fault.empty());
 		if (ImGui::Button("Save"))
 		{
 			m_Popup = Popup::None;
 			Save();
 		}
-		ImGui::EndDisabled();
 		ImGui::SameLine();
 		if (ImGui::Button("Don't Save"))
 		{
...

 		// Also in the menu bar, because a window without a frame has no title
 		if (!ImGui::BeginMainMenuBar()) return;
-		const std::string& fault = m_Document.GetFault();
-		const std::string text = fault.empty() ? name : name + " (cannot be saved)";
+		const std::set<std::string>& missing = m_Document.GetMissingPrefabs();  // Chapter 69d
+		const std::string text = missing.empty() ? name
+			: name + " (" + std::to_string(missing.size()) + (missing.size() == 1 ? " prefab" : " prefabs") + " missing)";
 		const float place = ImGui::GetWindowWidth() - ImGui::CalcTextSize(text.c_str()).x - ImGui::GetFontSize();
 		ImGui::SetCursorPosX(std::max(place, ImGui::GetCursorPosX()));  // Not over the menus of a narrow window
-		const glm::vec3& color = fault.empty() ? theme.DimText : theme.Warning;
+		const glm::vec3& color = missing.empty() ? theme.DimText : theme.Warning;
 		ImGui::TextColored(ImVec4(color.x, color.y, color.z, 1.0f), "%s", text.c_str());
-		if (!fault.empty())
-			ImGui::SetItemTooltip("%s", fault.c_str());
+		if (!missing.empty() && ImGui::BeginItemTooltip())
+		{
+			for (const std::string& path : missing)
+				ImGui::BulletText("%s", path.c_str());
+			ImGui::TextUnformatted("The scene keeps everything until these files are back.");
+			ImGui::EndTooltip();
+		}
 		ImGui::EndMainMenuBar();
 	}
 }
```

The two exceptions of **Chapter 67f** are gone. The text of the scene is always complete, so it can be a copy for a crash, and it can go through a new build of the game.

One thing is still refused: copying a missing lamp. A pasted copy gets new IDs for all its parts (**Chapter 69b**), and we do not know which parts there are. `CheckCopy()` looked only at the selected entities. Now it looks below them too. This matters most for Ctrl+X, which would delete a desk that nobody can paste:

**Update `Editor/src/Core/SceneEditing.cpp`:**

```diff
 	// Copies (Chapter 69b)
 	// =========================================================================

+	// Also below it, because no text can bring such a copy back (Chapter 69d)
+	static entt::entity FindMissingCopy(const Scene& scene, entt::entity entity)
+	{
+		if (VizEngine::IsPrefabMissing(scene, entity)) return entity;
+		for (entt::entity child : scene.GetChildren(entity))
+			if (const entt::entity missing = FindMissingCopy(scene, child); missing != entt::null) return missing;
+		return entt::null;
+	}
+
 	std::string CheckCopy(const Scene& scene, const std::vector<entt::entity>& entities)
 	{
 		for (entt::entity entity : entities)
...
 				if (scene.GetRegistry().all_of<VizEngine::Transient>(above))
 					return "\"" + GetName(scene, entity) + "\" is made by code, so it is in no file and in no text.";
 			}
-			if (VizEngine::IsPrefabMissing(scene, entity))
-				return "The prefab of \"" + GetName(scene, entity) + "\" is missing.";
+			if (const entt::entity missing = FindMissingCopy(scene, entity); missing != entt::null)
+				return "The prefab of \"" + GetName(scene, missing) + "\" is missing.";
 		}
 		return "";
 	}
```

The old tests that expect a refusal say now that the scene is saved. The new ones lose a file, save the scene, and compare the text letter by letter when the file is back:

**Update `Tests/src/PrefabTests.cpp`:**

```diff
 		const entt::entity copy = TestScene.GetRoots().at(0);
 		CHECK(IsPrefabMissing(TestScene, copy));
 		CHECK(Registry.all_of<Name, Transform>(copy));
-		CHECK_FALSE(SaveScene(SceneFile, TestScene));
+		CHECK(SaveScene(SceneFile, TestScene));  // Nothing gets lost (Chapter 69d)
 		CHECK(Read(SceneFile) == scene);
 	}

```

**Update `Tests/src/PrefabEditingTests.cpp`:**

```diff

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/ComponentRegistry.h>
+#include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Light.h>
 #include <VizEngine/Core/Prefab.h>
 #include <VizEngine/Core/Scene.h>
...
 #include <filesystem>
 #include <fstream>
 #include <iterator>
+#include <set>
 #include <string>
 #include <vector>

...

 TEST_CASE_FIXTURE(PrefabEditFixture, "Files that contain themselves")
 {
-	// Either there is no copy at all, or it has a hole and cannot be saved
 	auto isRefused = [&](const std::string& path)
 	{
 		TestScene.Clear();
 		const entt::entity copy = AddPrefab(TestScene, path);
 		UpdatePrefabs(TestScene);
 		CHECK(Registry.view<Identity>().size() < 50);
-		return copy == Nobody || !SaveScene(SceneFile, TestScene);
+		return copy == Nobody;
 	};

 	Write(Table, { Entity("a", "", "Table", 0), Link("b", "a", Table) });
...
 	CHECK(Registry.all_of<Transform>(left));
 	CHECK_FALSE(Assets::GetBrokenFiles().empty());
 	UpdatePrefabs(TestScene);
-	CHECK_FALSE(SaveScene(SceneFile, TestScene));
+	CHECK(SaveScene(SceneFile, TestScene));  // Nothing gets lost (Chapter 69d)
 	CHECK_FALSE(ApplyToPrefab(TestScene, left));
 	CHECK(Read(SceneFile) == scene);

...
 		CHECK(Below(TestScene.Find(ID("f"))) == "Shade()");
 	}
 }
+
+// =========================================================================
+// Missing prefabs (Chapter 69d)
+// =========================================================================
+
+struct MissingFixture : PrefabEditFixture
+{
+	std::string Text;
+
+	void Lose(const std::string& path)
+	{
+		Text = Read(path);
+		SaveAndLoad();  // Once with all files, so that the text is ours
+		TestScene.Clear();
+		Assets::Clear();
+		fs::remove(path);
+		REQUIRE(LoadScene(SceneFile, TestScene));
+	}
+	void Bring(const std::string& path)
+	{
+		std::ofstream(path) << Text;
+		Assets::LoadPrefab(path);
+		UpdatePrefabs(TestScene);
+	}
+	// Saved without the file, loaded again, saved again
+	std::string SaveTwice()
+	{
+		SaveAndLoad();
+		REQUIRE(SaveScene(SceneFile, TestScene));
+		return Read(SceneFile);
+	}
+};
+
+TEST_CASE_FIXTURE(MissingFixture, "A scene keeps what it says about a missing prefab")
+{
+	WriteDesk();
+	bool isInside = false, isLive = false;
+	SUBCASE("In the scene") {}
+	SUBCASE("In the scene, while the program runs") { isLive = true; }
+	SUBCASE("Inside of another prefab") { isInside = true; }
+	SUBCASE("Inside of another prefab, while the program runs") { isInside = isLive = true; }
+	const entt::entity copy = AddCopy(isInside ? Desk : Lamp, "Copy");
+	const entt::entity lamp = isInside ? Part(copy, "b") : copy;
+	const auto part = [&](const std::string& id)
+	{
+		return isInside ? Part(Find("Copy"), "b", id) : Part(Find("Copy"), id);
+	};
+
+	const auto lampNow = [&] { return isInside ? Part(Find("Copy"), "b") : Find("Copy"); };
+
+	Registry.get<Transform>(copy).Position = glm::vec3(1.0f, 2.0f, 3.0f);
+	Registry.get<PrefabEditSpin>(lamp) = { 9.0f, 0.5f };
+	Registry.emplace<PrefabEditHover>(lamp, 4.0f, 0.0f);
+	Range(part("b")) = 77.0f;
+	Registry.emplace<MeshRenderer>(part("b")).Surface->Roughness = 0.25f;  // A material of the scene
+	Registry.emplace<MeshRenderer>(Add("First")).Surface->Roughness = 0.75f;
+	Registry.emplace<PrefabEditPointer>(Add("Watcher"), part("b"));
+	Add("Cup", part("b"));
+	Add("Spoon", part("b"));
+	Registry.emplace<CameraLens>(part("b"));
+	TestScene.SetActiveCamera(part("b"));
+	Registry.destroy(part("c"));
+
+	REQUIRE(SaveScene(SceneFile, TestScene));
+	REQUIRE(LoadScene(SceneFile, TestScene));
+	REQUIRE(SaveScene(SceneFile, TestScene));
+	const std::string before = Read(SceneFile);
+
+	Lose(Lamp);
+	CHECK(GetMissingPrefabs(TestScene) == std::set<std::string>{ Lamp });
+	CHECK(GetPartChanges(TestScene).size() < 10);  // Only that it does not throw
+	CHECK_FALSE(IsPrefabComplete(TestScene, Find("Copy")));
+	CHECK(Target(Find("Watcher")) == Nobody);
+	CHECK(TestScene.GetActiveCamera() == Nobody);
+	CHECK(TestScene.GetParent(Find("Cup")) == Nobody);
+	CHECK(Registry.get<Transform>(Find("Copy")).Position == glm::vec3(1.0f, 2.0f, 3.0f));
+	const std::string without = SaveTwice();
+	CHECK(SaveTwice() == without);
+	Registry.emplace<MissingCube>(Add("Missing", lampNow()));  // As ShowMissingPrefabs(), which needs OpenGL
+	Registry.emplace<Transient>(Find("Missing"));
+
+	if (isLive)
+	{
+		const entt::entity watcher = Find("Watcher"), root = Find("Copy");
+		Bring(Lamp);
+		CHECK(Find("Copy") == root);
+		CHECK(Target(watcher) == part("b"));
+	}
+	else
+	{
+		std::ofstream(Lamp) << Text;
+		Assets::Clear();
+		REQUIRE(LoadScene(SceneFile, TestScene));
+	}
+	REQUIRE(part("b") != Nobody);
+	CHECK(GetMissingPrefabs(TestScene).empty());
+	CHECK(Registry.view<MissingCube>().empty());
+	CHECK(Registry.view<KeptEntry>().empty());
+	CHECK(Registry.view<KeptReferences>().empty());
+	CHECK(Registry.view<KeptParent>().empty());
+	CHECK(Range(part("b")) == 77.0f);
+	CHECK(Registry.get<MeshRenderer>(part("b")).Surface->Roughness == 0.25f);
+	CHECK(Registry.get<MeshRenderer>(Find("First")).Surface->Roughness == 0.75f);
+	CHECK(part("c") == Nobody);
+	CHECK(Target(Find("Watcher")) == part("b"));
+	CHECK(TestScene.GetParent(Find("Cup")) == part("b"));
+	CHECK(TestScene.GetActiveCamera() == part("b"));
+	REQUIRE(SaveScene(SceneFile, TestScene));
+	CHECK(Read(SceneFile) == before);
+}
+
+TEST_CASE_FIXTURE(MissingFixture, "A placeholder can change")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	Registry.get<Transform>(copy).Position = glm::vec3(1.0f, 2.0f, 3.0f);
+	Registry.get<PrefabEditSpin>(copy).Speed = 9.0f;
+	AddCopy(Lamp, "Other");
+	Lose(Lamp);
+	const entt::entity lamp = Find("Copy");
+
+	Registry.get<Transform>(lamp).Position = glm::vec3(0.0f);  // The same as in a new placeholder
+	Registry.get<Name>(lamp).Value = "Mine";
+	TestScene.SetEnabled(lamp, false);
+	Registry.emplace<PointLight>(lamp).Range = 33.0f;
+	SaveAndLoad();
+	CHECK(Registry.get<Transform>(Find("Mine")).Position == glm::vec3(0.0f));
+	CHECK_FALSE(TestScene.IsEnabled(Find("Mine")));
+	SUBCASE("It stays off")
+	{
+		Bring(Lamp);
+		CHECK_FALSE(TestScene.IsEnabled(Find("Mine")));
+	}
+	SUBCASE("On again")
+	{
+		TestScene.SetEnabled(Find("Mine"), true);
+		SaveAndLoad();
+		Bring(Lamp);
+		CHECK(TestScene.IsEnabled(Find("Mine")));
+	}
+	CHECK(Registry.get<Transform>(Find("Mine")).Position == glm::vec3(0.0f));
+	CHECK(Speed(Find("Mine")) == 9.0f);
+	CHECK(Range(Find("Mine")) == 33.0f);
+	CHECK(Speed(Find("Other")) == 2.0f);
+	CHECK(TestScene.GetChildren(Find("Mine")).size() == 2);
+}
+
+TEST_CASE_FIXTURE(MissingFixture, "What somebody changes while a prefab is missing counts")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	Registry.emplace<PrefabEditPointer>(Add("One"), Part(copy, "b"));
+	Registry.emplace<PrefabEditPointer>(Add("Two"), Part(copy, "b"));
+	Add("Cup", Part(copy, "b"));
+	Add("Table");
+	Lose(Lamp);
+	Registry.get<PrefabEditPointer>(Find("One")).Target = Find("Table");
+	REQUIRE(TestScene.SetParent(Find("Cup"), Find("Table")));
+	TestScene.SetActiveCamera(Find("Table"));
+	SaveAndLoad();
+	Bring(Lamp);
+	CHECK(Target(Find("One")) == Find("Table"));
+	CHECK(Target(Find("Two")) == Part(Find("Copy"), "b"));
+	CHECK(TestScene.GetParent(Find("Cup")) == Find("Table"));
+	CHECK(TestScene.GetActiveCamera() == Find("Table"));
+}
+
+TEST_CASE_FIXTURE(MissingFixture, "What needs the file is refused while it is missing")
+{
+	WriteDesk();
+	const entt::entity desk = AddCopy(Desk, "Desk");
+	Add("Cup", desk);
+	Lose(Lamp);
+	const entt::entity copy = Find("Desk");
+	UnpackPrefab(TestScene, copy);
+	CHECK(Registry.all_of<PrefabCopy>(copy));
+	RevertPrefab(TestScene, copy);
+	CHECK_FALSE(ApplyToPrefab(TestScene, copy));
+	CHECK_FALSE(AddToPrefab(TestScene, Find("Cup")));
+}
+
+TEST_CASE_FIXTURE(MissingFixture, "An ID that nobody has is only kept while a file is missing")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	Registry.emplace<PrefabEditPointer>(Add("Watcher"), Part(copy, "b"));
+	Lose(Lamp);
+	Write(Lamp, { LampRoot, LampShade });  // It comes back without the bulb
+	Text = Read(Lamp);
+	Bring(Lamp);
+	CHECK(Target(Find("Watcher")) == Nobody);
+	CHECK(Registry.view<KeptReferences>().empty());
+	REQUIRE(SaveScene(SceneFile, TestScene));
+	CHECK_FALSE(Has(SceneFile, UUID::Combine(TestScene.GetID(Find("Copy")), ID("b")).ToText()));
+}
+
+TEST_CASE_FIXTURE(MissingFixture, "A pasted entity waits for the same part")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	Registry.emplace<PrefabEditPointer>(Add("Watcher"), Part(copy, "b"));
+	Lose(Lamp);
+	const std::vector<entt::entity> pasted = ReadBranches(WriteBranches(TestScene, { Find("Watcher") }), "test", TestScene);
+	REQUIRE(pasted.size() == 1);
+	CHECK(ReadBranches(WriteBranches(TestScene, { Find("Copy") }), "test", TestScene).empty());
+	Bring(Lamp);
+	CHECK(Target(pasted[0]) == Part(Find("Copy"), "b"));
+	CHECK(Target(Find("Watcher")) == Part(Find("Copy"), "b"));
+}
```

**Update `Tests/src/BehaviourTests.cpp`:**

```diff
 #include <VizEngine/Core/ComponentFile.h>
 #include <VizEngine/Core/ComponentRegistry.h>
 #include <VizEngine/Core/Prefab.h>
+#include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Core/SceneRuntime.h>

 #include <filesystem>
...
 	CHECK(TestScene.GetRoots().empty());
 }

+TEST_CASE_FIXTURE(BehaviourPrefabFixture, "The behaviours of a missing prefab start when its file is back")
+{
+	const std::string scene = WriteSceneText(TestScene);
+	const fs::path away = Folder / "away";
+	TestScene.Clear();
+	Assets::Clear();
+	fs::rename(File, away);
+	REQUIRE(ReadSceneText(scene, "test", TestScene));
+	s_Calls.clear();
+	Switch();
+	Update();
+	CHECK(s_Calls == "");
+	CHECK(WriteSceneText(TestScene) == scene);
+
+	fs::rename(away, File);
+	Assets::LoadPrefab(File);
+	UpdatePrefabs(TestScene);
+	CHECK(Switch() == "SESE");
+	CHECK(Get(TestScene.GetRoots().at(0)).Value == 9);
+	CHECK(WriteSceneText(TestScene) == scene);
+}
+
 // ----- Exceptions -----

 TEST_CASE_FIXTURE(BehaviourFixture, "An exception at the end does not stop the others, and comes out only once")
```

**Update `Tests/src/SceneDocumentTests.cpp`:**

```diff
 	CHECK(Document.IsChanged());
 }

-TEST_CASE_FIXTURE(DocumentFixture, "A scene with a missing prefab says why it cannot be saved")
+TEST_CASE_FIXTURE(DocumentFixture, "A scene with a missing prefab can be saved")
 {
 	const entt::entity lamp = TestScene.Create("Lamp");
 	TestScene.GetRegistry().emplace<Transform>(lamp);
 	REQUIRE(SaveAsPrefab(TestScene, lamp, "assets/lamp.prefab"));
 	REQUIRE(Document.Save("assets/a.scene"));
-	CHECK(Document.GetFault().empty());
+	CHECK(Document.GetMissingPrefabs().empty());
 	const std::string text = Read("assets/a.scene");

 	fs::remove(Paths::Resolve("assets/lamp.prefab"));
...
 	Runtime.SwitchScene("assets/a.scene");
 	REQUIRE(Runtime.LoadWantedScene());
 	Document.MarkSaved();
-	CHECK(Document.GetFault().starts_with("assets/lamp.prefab is missing"));
-	CHECK_FALSE(Document.Save("assets/a.scene"));
+	CHECK(Document.GetMissingPrefabs() == std::set<std::string>{ "assets/lamp.prefab" });
+	CHECK(Document.Save("assets/a.scene"));  // Chapter 69d
 	CHECK(Read("assets/a.scene") == text);

 	// Nobody has changed anything, so closing the scene needs no question
...
 		fs::last_write_time(Paths::Resolve("assets/a.scene"), fs::last_write_time(file) + std::chrono::seconds(5));
 		CHECK(recovery.IsSceneNewer());
 	}
-	SUBCASE("A scene that cannot be saved keeps the last good copy")
+	SUBCASE("A scene with a missing prefab is complete too")
 	{
 		Document.MarkUnsaved();
 		recovery.Write(Document);
...
 		Assets::Clear();
 		REQUIRE(ReadSceneText(text, "test", TestScene));
 		Document.Compare();
-		REQUIRE(Document.GetFault() != "");
+		REQUIRE_FALSE(Document.GetMissingPrefabs().empty());
 		recovery.Write(Document);
 		Editor::Recovery next(file);
 		REQUIRE(next.Find());
-		CHECK(next.GetText() == good);
+		CHECK(next.GetText() != good);  // Chapter 69d
+		CHECK(next.GetText() == text);
 	}
 	SUBCASE("Without a folder for the user, nothing happens")
 	{
```

---

## Step 6: Another File

If somebody has renamed the file, it does not come back. But its contents are there, under another name:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	/** The missing files, also of copies inside other copies (Chapter 69d). */
 	VizEngine_API std::set<std::string> GetMissingPrefabs(const Scene& scene);

+	/** What UseOtherPrefab() would do (Chapter 69d). */
+	struct OtherPrefab
+	{
+		int Copies = 0;           // That are not inside another one. The others belong to a prefab file
+		int LostParts = 0;        // Changed parts that the other file does not have
+		int References = 0;       // All that point to a missing part, whatever its file is
+		int FoundReferences = 0;  // Those that the other file has
+	};
+	VizEngine_API OtherPrefab CheckOtherPrefab(Scene& scene, const std::string& missing, const std::string& path);
+
+	/**
+	 * All copies of a missing file become copies of another one, for example because somebody has renamed it (Chapter 69d).
+	 * What they have of their own stays, if the other file has a part with the same ID.
+	 * @return False if the other file is missing or broken
+	 */
+	VizEngine_API bool UseOtherPrefab(Scene& scene, const std::string& missing, const std::string& path);
+
 	/** Put a pink cube at each copy whose file is missing. The engine calls it after loading (Chapter 65). */
 	VizEngine_API void ShowMissingPrefabs(Scene& scene);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return files;
 	}

+	// =========================================================================
+	// Another file for a missing one (Chapter 69d)
+	// =========================================================================
+
+	static std::vector<entt::entity> FindCopies(const Scene& scene, const std::string& missing)
+	{
+		std::vector<entt::entity> copies;
+		for (auto [root, copy] : scene.GetRegistry().view<PrefabCopy>(entt::exclude<PrefabPart>).each())
+			if (copy.Source->IsMissing && copy.Source->Path == missing) copies.push_back(root);
+		return copies;
+	}
+
+	OtherPrefab CheckOtherPrefab(Scene& scene, const std::string& missing, const std::string& path)
+	{
+		const entt::registry& registry = scene.GetRegistry();
+		const auto prefab = Assets::GetPrefab(path);
+		OtherPrefab result;
+		std::set<UUID> ids;
+		for (entt::entity root : FindCopies(scene, missing))
+		{
+			result.Copies++;
+			for (const UUID& id : CollectIDs(*prefab)) ids.insert(UUID::Combine(scene.GetID(root), id));
+			FileContext context;
+			const json entry = GetKept(registry, root, context);
+			for (const auto& [key, own] : FindObject(entry, "Parts").items())
+			{
+				const auto id = UUID::FromText(key);
+				result.LostParts += !id || !prefab->Parts.contains(*id);
+			}
+		}
+		const auto count = [&](const UUID& id) { result.References++; result.FoundReferences += ids.contains(id); };
+		for (auto [entity, kept] : registry.view<KeptReferences>().each())
+			for (const auto& [name, id] : kept.IDs) count(id);
+		for (auto [entity, kept] : registry.view<KeptParent>().each()) count(kept.ID);
+		if (scene.GetMissingCamera() != UUID()) count(scene.GetMissingCamera());
+		return result;
+	}
+
+	bool UseOtherPrefab(Scene& scene, const std::string& missing, const std::string& path)
+	{
+		const auto prefab = Assets::GetPrefab(path);
+		if (!IsComplete(*prefab))
+		{
+			VP_CORE_ERROR("{} cannot take the place of {}. A file is missing or broken", prefab->Path, missing);
+			return false;
+		}
+		entt::registry& registry = scene.GetRegistry();
+		for (entt::entity entity : registry.view<entt::entity>(entt::exclude<Transient>))
+			scene.GetID(entity);
+		FileContext context = MakeSceneContext(registry);
+		for (entt::entity root : FindCopies(scene, missing))
+			if (registry.valid(root)) UpdateCopy(scene, root, prefab, context, {});
+		FindMissing(scene);
+		return true;
+	}
+
 	void RevertPrefab(Scene& scene, entt::entity root)
 	{
 		entt::registry& registry = scene.GetRegistry();
```

This is the update again, with another prefab. The IDs of the parts are in the file, so after a rename, all of them fit.

**`CheckOtherPrefab()`** answers a question before you ask it. If you take a file that has nothing to do with the old one, the parts have other IDs, and what the scene says about them is lost. It can count the changed parts, because they are in the entry of the copy. For a reference, it only knows that it points to something that is missing. So it says how many there are, and how many of them the new file has.

**Update `Tests/src/PrefabEditingTests.cpp`:**

```diff
 	RevertPrefab(TestScene, copy);
 	CHECK_FALSE(ApplyToPrefab(TestScene, copy));
 	CHECK_FALSE(AddToPrefab(TestScene, Find("Cup")));
+	CHECK_FALSE(UseOtherPrefab(TestScene, Lamp, Table));
 }

 TEST_CASE_FIXTURE(MissingFixture, "An ID that nobody has is only kept while a file is missing")
...
 	CHECK_FALSE(Has(SceneFile, UUID::Combine(TestScene.GetID(Find("Copy")), ID("b")).ToText()));
 }

+TEST_CASE_FIXTURE(MissingFixture, "Another file takes the place of a missing one")
+{
+	const std::string other = (Folder / "other.prefab").generic_string();
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	AddCopy(Lamp, "Second");
+	Range(Part(copy, "b")) = 77.0f;
+	Registry.get<Name>(Part(copy, "c")).Value = "My Shade";
+	Registry.emplace<PrefabEditPointer>(Add("Watcher"), Part(copy, "b"));
+	Registry.emplace<PrefabEditPointer>(Add("Second Watcher"), Part(copy, "c"));
+	Lose(Lamp);
+	SUBCASE("It has another name now")
+	{
+		std::ofstream(other) << Text;
+		const OtherPrefab result = CheckOtherPrefab(TestScene, Lamp, other);
+		CHECK(result.Copies == 2);
+		CHECK(result.LostParts == 0);
+		CHECK(result.References == 2);
+		CHECK(result.FoundReferences == 2);
+		REQUIRE(UseOtherPrefab(TestScene, Lamp, other));
+		CHECK(Registry.get<Name>(Part(Find("Copy"), "c")).Value == "My Shade");
+		CHECK(Target(Find("Second Watcher")) == Part(Find("Copy"), "c"));
+	}
+	SUBCASE("It does not have all parts")
+	{
+		Write(other, { LampRoot, LampBulb });
+		const OtherPrefab result = CheckOtherPrefab(TestScene, Lamp, other);
+		CHECK(result.LostParts == 1);
+		CHECK(result.FoundReferences == 1);
+		REQUIRE(UseOtherPrefab(TestScene, Lamp, other));
+		CHECK(Target(Find("Second Watcher")) == Nobody);
+	}
+	CHECK(GetPrefabPath(TestScene, Find("Copy")) == other);
+	CHECK(GetPrefabPath(TestScene, Find("Second")) == other);
+	CHECK(Range(Part(Find("Copy"), "b")) == 77.0f);
+	CHECK(Target(Find("Watcher")) == Part(Find("Copy"), "b"));
+	CHECK(GetMissingPrefabs(TestScene).empty());
+}
+
 TEST_CASE_FIXTURE(MissingFixture, "A pasted entity waits for the same part")
 {
 	const entt::entity copy = AddCopy(Lamp, "Copy");
```

---

## Step 7: Missing Is Not None

The inspector shows a list of all entities for a reference. Ours is empty, so it would say **None**. You would choose the lamp again, and that is not needed:

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
 		UIManager& UI;
 		entt::registry& Registry;
 		const ComponentField& Field;
+		std::map<std::string, UUID>* Kept = nullptr;  // IDs of missing entities (Chapter 69d)
+		std::string Name = "";                       // Of this field in the list

 		void operator()(float* value) const
 		{
...
 			std::vector<entt::entity> targets = { entt::null };
 			std::vector<const char*> names = { "None" };
 			int current = 0;
-			for (auto [target, name] : Registry.view<Name>().each())
+			const bool isMissing = Kept && Kept->contains(Name) && !Registry.valid(*value);
+			if (isMissing)
+			{
+				current = 1;
+				targets.push_back(entt::null);
+				names.push_back("Missing");
+			}
+			for (auto [target, name] : Registry.view<VizEngine::Name>().each())
 			{
 				if (target == *value) current = static_cast<int>(targets.size());
 				targets.push_back(target);
 				names.push_back(name.Value.c_str());
 			}
-			if (UI.Combo(Field.Name.c_str(), &current, names.data(), static_cast<int>(names.size())))
+			if (UI.Combo(Field.Name.c_str(), &current, names.data(), static_cast<int>(names.size())) && !(isMissing && current == 1))
+			{
 				*value = targets[current];
+				if (Kept) Kept->erase(Name);
+			}
 		}

 		// All messages that have a name (Chapter 66b)
...
 			void* component = type.Find(registry, entity);
 			for (const ComponentField& field : type.Fields)
 			{
-				if (!field.Hidden)
-					DrawField(uiManager, registry, field, field.Get(component));
+				if (field.Hidden) continue;
+				auto* kept = registry.try_get<KeptReferences>(entity);
+				std::visit(FieldDrawer{ uiManager, registry, field, kept ? &kept->IDs : nullptr, type.Name + "." + field.Name }, field.Get(component));
+				if (!field.Help.empty())
+					uiManager.Tooltip(field.Help);
 			}

 			// After the fields, because component points to nothing from here on
```

If you choose **None**, the kept ID goes. It is your decision then.

---

## Step 8: The Menu

**Update `Editor/src/EntityCommands.h`:**

```diff
 #include "Panels/ViewportPanel.h"

 #include <VizEngine/Core/FieldFile.h>
+#include <VizEngine/Core/Prefab.h>

 #include <functional>
 #include <string>
...
 		void RevertParts();
 		void DrawApplyMenu();
 		void DrawApplyQuestion(const Theme& theme);
+		void DrawAddMenu();        // Chapter 69d
+		void DrawOtherFileMenu();
+		void DrawOtherFileQuestion(const Theme& theme);

 		Selection& m_Selection;
 		HierarchyPanel& m_Hierarchy;
...
 		VizEngine::UUID m_Applied;  // The root of the copy whose file is written
 		bool m_IsApplyNew = false;
 		bool m_WithRootValues = false;
+
+		// Chapter 69d
+		VizEngine::UUID m_Added;           // The entity that goes into the file, or all zero
+		std::string m_Missing;
+		std::string m_Other;               // Takes its place
+		VizEngine::OtherPrefab m_Result;   // What it would do
+		bool m_IsOtherNew = false;
 	};
 }
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 			commands.push_back({ "Create", name, "", [this, kind = kind] { Create(kind); } });

 		// Chapter 69c
-		const auto isCopy = [this] { return GetOuterCopy() != entt::null && !VizEngine::IsPrefabMissing(GetScene(), GetOuterCopy()); };
+		const auto isCopy = [this] { return GetOuterCopy() != entt::null && VizEngine::IsPrefabComplete(GetScene(), GetOuterCopy()); };
 		const auto isPart = [this, isCopy] { return isCopy() && m_Selection.GetMain() != GetOuterCopy(); };
 		commands.push_back({ "Prefab", "Revert Part", "", [this] { RevertParts(); }, {}, isPart });
 		commands.push_back({ "Prefab", "Revert Whole Copy", "", [this] { VizEngine::RevertPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
...
 		if (!ImGui::BeginMenu("Apply to", !copies.empty())) return;
 		for (entt::entity copy : copies)
 		{
-			if (!ImGui::MenuItem(VizEngine::GetPrefabPath(scene, copy).c_str(), nullptr, false, !VizEngine::IsPrefabMissing(scene, copy))) continue;
+			if (!ImGui::MenuItem(VizEngine::GetPrefabPath(scene, copy).c_str(), nullptr, false, VizEngine::IsPrefabComplete(scene, copies.back()))) continue;
 			m_Applied = scene.GetID(copy);
+			m_Added = {};
 			m_IsApplyNew = true;
 			m_WithRootValues = false;
 		}
 		ImGui::EndMenu();
 	}

+	// The same for an entity of the scene that is directly below a copy (Chapter 69d)
+	void EntityCommands::DrawAddMenu()
+	{
+		VizEngine::Scene& scene = GetScene();
+		const entt::entity entity = m_Selection.GetMain();
+		const bool isPart = entity == entt::null || scene.GetRegistry().all_of<VizEngine::PrefabPart>(entity);
+		const std::vector<entt::entity> copies = isPart ? std::vector<entt::entity>() : VizEngine::GetPrefabCopies(scene, scene.GetParent(entity));
+		if (!ImGui::BeginMenu("Add to", !copies.empty())) return;
+		for (entt::entity copy : copies)
+		{
+			if (!ImGui::MenuItem(VizEngine::GetPrefabPath(scene, copy).c_str(), nullptr, false, VizEngine::IsPrefabComplete(scene, copies.back()))) continue;
+			m_Applied = scene.GetID(copy);
+			m_Added = scene.GetID(entity);
+			m_IsApplyNew = true;
+		}
+		ImGui::EndMenu();
+	}
+
+	// Only for a copy that is not inside another one. The link of the others is in a prefab file
+	void EntityCommands::DrawOtherFileMenu()
+	{
+		VizEngine::Scene& scene = GetScene();
+		const entt::entity copy = GetOuterCopy();
+		if (!ImGui::BeginMenu("Use Another File", copy != entt::null && VizEngine::IsPrefabMissing(scene, copy))) return;
+		if (ImGui::IsWindowAppearing())
+			m_Prefabs = ListPrefabs();
+		m_Missing = VizEngine::GetPrefabPath(scene, copy);
+		for (const std::string& path : m_Prefabs)
+		{
+			if (path == m_Missing || !ImGui::MenuItem(path.c_str())) continue;
+			m_Other = path;
+			m_Result = VizEngine::CheckOtherPrefab(scene, m_Missing, path);
+			m_IsOtherNew = true;
+		}
+		ImGui::EndMenu();
+	}
+
+	void EntityCommands::DrawOtherFileQuestion(const Theme& theme)
+	{
+		if (std::exchange(m_IsOtherNew, false))
+			ImGui::OpenPopup("Use Another File?");
+		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
+		if (!ImGui::BeginPopupModal("Use Another File?", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
+
+		ImGui::Text("Use %s", m_Other.c_str());
+		ImGui::Text("instead of %s?", m_Missing.c_str());
+		ImGui::Text("Copies in this scene: %d", m_Result.Copies);
+		const ImVec4 warning(theme.Warning.x, theme.Warning.y, theme.Warning.z, 1.0f);
+		if (m_Result.References > 0)
+			ImGui::TextColored(m_Result.FoundReferences < m_Result.References ? warning : ImGui::GetStyleColorVec4(ImGuiCol_Text),
+				"References to missing parts: %d. This file has %d of them.", m_Result.References, m_Result.FoundReferences);
+		if (m_Result.LostParts > 0)
+			ImGui::TextColored(warning, "Changed parts that this file does not have: %d. Their changes will be lost.", m_Result.LostParts);
+		ImGui::Spacing();
+
+		const bool isDone = ImGui::Button("Use It") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());
+		ImGui::SetItemDefaultFocus();
+		ImGui::SameLine();
+		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
+		if (isDone && !VizEngine::UseOtherPrefab(GetScene(), m_Missing, m_Other))
+			m_ShowFault(m_Other + " cannot be used. The console says why.");
+		if (isDone || isCancelled)
+			ImGui::CloseCurrentPopup();
+		ImGui::EndPopup();
+	}
+
 	void EntityCommands::DrawApplyQuestion(const Theme& theme)
 	{
+		// The part after ### tells ImGui that both titles belong to one popup
+		const bool isAdding = m_Added != VizEngine::UUID();  // Chapter 69d
+		const char* title = isAdding ? "Add?###Apply" : "Apply?###Apply";
 		if (std::exchange(m_IsApplyNew, false))
-			ImGui::OpenPopup("Apply?");
+			ImGui::OpenPopup(title);
 		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
-		if (!ImGui::BeginPopupModal("Apply?", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
+		if (!ImGui::BeginPopupModal(title, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;

 		VizEngine::Scene& scene = GetScene();
 		const entt::entity root = scene.Find(m_Applied);
...
 		int others = -1;  // Not the copy itself
 		for (entt::entity copy : scene.GetRegistry().view<VizEngine::PrefabCopy>())
 			others += VizEngine::GetPrefabPath(scene, copy) == path;
-		ImGui::Text("Write \"%s\" into %s?", root != entt::null ? GetName(scene, root).c_str() : "", path.c_str());
+		const entt::entity added = isAdding ? scene.Find(m_Added) : entt::null;
+		const entt::entity written = isAdding ? added : root;
+		ImGui::Text("Write \"%s\" into %s?", written != entt::null ? GetName(scene, written).c_str() : "", path.c_str());
 		ImGui::Text("Other copies in this scene that follow: %d", others);

 		// They belong to this copy, so the file gets them only on request (Chapter 60b)
-		if (const std::vector<std::string> values = VizEngine::GetOwnValues(scene, root); !values.empty())
+		if (const std::vector<std::string> values = VizEngine::GetOwnValues(scene, root); !isAdding && !values.empty())
 		{
 			ImGui::Checkbox("Also the values of its root:", &m_WithRootValues);
 			for (const std::string& value : values)
...
 		ImGui::TextColored(ImVec4(theme.Warning.x, theme.Warning.y, theme.Warning.z, 1.0f), "This overwrites the file and cannot be undone.");
 		ImGui::Spacing();

-		const bool isDone = ImGui::Button("Apply") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());
+		const bool isDone = ImGui::Button(isAdding ? "Add" : "Apply") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());
 		ImGui::SetItemDefaultFocus();
 		ImGui::SameLine();
 		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
-		if (isDone && !VizEngine::ApplyToPrefab(scene, root, m_WithRootValues))
+		if (isDone && !(isAdding ? VizEngine::AddToPrefab(scene, added, root) : VizEngine::ApplyToPrefab(scene, root, m_WithRootValues)))
 			m_ShowFault("The prefab was not written. The console says why.");
-		if (isDone || isCancelled || root == entt::null)
+		else if (isDone && isAdding)
+			Select({ added });  // The selection knows IDs, and a part has another one
+		if (isDone || isCancelled || root == entt::null || written == entt::null)
 			ImGui::CloseCurrentPopup();
 		ImGui::EndPopup();
 	}
...
 		m_IsBelow = false;
 		ImGui::Separator();
 		DrawMenuItems(commands, "Edit");
-		if (GetOuterCopy() == entt::null) return;
+		const entt::entity main = m_Selection.GetMain();
+		if (GetOuterCopy() == entt::null && (main == entt::null || GetScene().GetPrefabRoot(GetScene().GetParent(main)) == entt::null)) return;
 		ImGui::Separator();
 		if (!ImGui::BeginMenu("Prefab##Copy")) return;
 		DrawMenuItems(commands, "Prefab");
 		DrawApplyMenu();
+		DrawAddMenu();
+		DrawOtherFileMenu();
 		ImGui::EndMenu();
 	}

...
 			if (ImGui::BeginMenu("Prefab"))
 			{
 				DrawApplyMenu();
+				DrawAddMenu();
+				DrawOtherFileMenu();
 				ImGui::EndMenu();
 			}
 			ImGui::EndMainMenuBar();
 		}
 		DrawDeleteQuestion(theme);
 		DrawApplyQuestion(theme);
+		DrawOtherFileQuestion(theme);
 	}

 	void EntityCommands::DrawDeleteQuestion(const Theme& theme)
```

**One question for two commands.** Add and Apply both write over a file, so they share the popup. ImGui finds a popup by its title. The part after `###` is what it uses as the name, and the part before it is what you see. So the title can change.

**Selected again.** The new part keeps its handle, but its ID is now calculated from the copy and the file, like those of all parts. The selection remembers IDs (**Chapter 69**), so it would lose the entity.

**Use Another File** is only there for a copy that is not inside another one. For a lamp on a desk, the link is in the desk file, and not in the scene.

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

Before you start, commit your project to Git. The steps change scenes and prefabs.

1. **Break a lamp.** Open the street, and switch off **Glow** in **Right Lamp 1**, as in **Chapter 69c**. Save, and close the editor.
2. **Lose the file.** Rename `street_lamp.prefab` to `lantern.prefab`, and open the street again. You see pink cubes, which look purple in the moonlight, and the menu bar says **1 prefab missing**.
3. **Work on.** Move **Left Lamp 1** below another entity and back, switch off a house, and press Ctrl+S. The scene is saved. Look at the entry of **Right Lamp 1** in `street.scene`: the `"Parts"` are still there.
4. **Another file.** Select a lamp, and choose **Prefab > Use Another File > assets/prefabs/lantern.prefab**:

   ![The question: Use lantern.prefab instead of street_lamp.prefab? It says that there are 10 copies in this scene](../images/69d-other.png)

   Nothing in the street points to a part of these lamps. With `lamp.prefab` and the duck, there would be another line about references.

   After **Use It**, the lamps are back, and one of them is off:

   ![The street at night with all its lamps. The nearest one is dark, as before, and has a ring in the tree. The names of the lamps have their normal color again](../images/69d-repaired.png)

5. **The old name.** Do not save. Close the editor with **Don't Save**, and open the street again. The cubes are back. Now rename the file to `street_lamp.prefab` while the editor runs. The lamps appear after a moment.
6. **While a game runs.** Rename `lamp.prefab`, and start the Sandbox. The duck looks to the side, because it has nothing to look at. Select it, and look at **LookAt**:

   ![The inspector of the duck in the Sandbox. The Target of LookAt says: Missing](../images/69d-reference.png)

   Give the file its name back. The lamp appears, and the duck turns to it.
7. **A new part.** In the editor, click with the right button on **Lamp Pivot** in the sandbox scene, and choose **Create Below > Cube**. Then choose **Prefab > Add to > assets/prefabs/lamp.prefab**. The question has the title **Add?**. After **Add**, the cube is in the prefab file. Take the file back with Git.

---

## Limits of the Method

- **An entity below a missing part** stands near the origin until the part is back.
- **Two missing files inside of one copy:** the copy waits until both are there.
- **Another file for a lamp on a desk** needs a change in the desk file. The editor cannot do that yet.
- **Another file changes only the open scene.** If five scenes have this lamp, you do it five times.
- **A copy with a missing file cannot be copied,** unpacked or reverted. **Duplicate** in the Sandbox makes a second one, but its kept references point to the parts of the first one.
- **If a game sets a missing reference** to another entity and then to nothing, the old ID is back. Only the inspector says that it is not wanted any more.
- **The message in the menu bar** comes from the last comparison, and that waits for your mouse or a key. After a repair, it can stay until you move the mouse.
- **Not tried:** X11, Visual Studio and a real Windows. In a build with Clang, in Wine on Linux, the tests pass and both new menus work.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| After a repair, a part has the material of a house | The kept text has a number from an old list | Keep a pointer to the material, and give it a number when you write |
| A lamp that was moved to the origin jumps back | Its place is no difference to a new placeholder | Write each field that the kept text has |
| A reference to a part inside of a prefab is kept in the scene | The ID comes from a prefab file | `KeepsMissing` only while a scene is read |
| The pink cube stays in the lamp | It is a child that is no part | A component of its own, and remove it after the repair |
| A crash in a loop over `FindObject(GetKept(...), "Parts")` | The JSON object is gone before the loop starts, and the loop reads its memory | Put it into a variable first |
| All references are empty after the file is back | They were looked for before all copies were filled | One search, after the last copy |

---

## Milestone

**Chapter 69d Complete — Missing Prefabs**

At this point, your engine has:

**Scenes that can always be saved**, with everything that they say about missing prefabs.

**Copies that repair themselves**, also while a game runs, with all references to their parts.

**Another file** for copies whose file has a new name.

**New parts** that go straight into the prefab file that you choose.

---

## Exercises

1. **Select all of them.** Add a command **Prefab > Select Missing** that selects all copies whose file is missing. *Check:* without `street_lamp.prefab`, it selects ten entities in the street, and nothing in the sandbox scene.
2. **Who waits?** Let the tooltip in the menu bar also say how many references wait for a missing part. *Check:* without `lamp.prefab`, the sandbox scene has at least one, that of the duck. If you choose **None** for it in the Sandbox and save the scene, the number is one lower.
3. **The best file.** Sort the list in **Use Another File**, so that files with the most IDs of missing references come first. *Check:* open the sandbox scene after you have renamed `lamp.prefab` to `z.prefab`. That file is at the top of the list, because the duck needs it.

---

## What's Next

You can see all entities, create and delete them, and change their names. Their values are still out of reach: the editor has no inspector.

**Chapter 70: Inspector and Properties** adds it.

> **Next:** [Chapter 70: Inspector and Properties](70_InspectorAndProperties.md)

> **Previous:** [Chapter 69c: Changes in Copies](69c_ChangesInCopies.md)

> **Index:** [Table of Contents](INDEX.md)
