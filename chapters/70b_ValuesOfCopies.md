\newpage

# Chapter 70b: Values of Copies

A street has ten lamps, and all of them come from one prefab file. You make the light of one lamp larger. In this chapter, the inspector shows that this value is not the one of the file any more. Then you decide which one should win, for this value alone.

---

## Introduction

Since **Chapter 69c**, each part of a prefab copy can have values of its own. The hierarchy marks such a part. Its menu can throw away the changes of the part, or write the whole copy into the file.

Often, that is too much:

1. **Which values are different?** The mark in the hierarchy says "something". The inspector shows twenty values, and all of them look the same.
2. **One change of three.** You have moved a lamp, changed its color and its range. Only the range was a mistake. **Revert Part** throws away all three.
3. **One value for all lamps.** You have found a better range, and the other nine lamps should have it too. **Apply to Prefab** writes everything into the file, also what you were only trying out.
4. **A deleted part** comes back only with the whole copy.

**This chapter's solution** gives each change a name, such as `PointLight.Range`. With this name, one function takes the value from the file into the copy, and another one from the copy into the file.

The idea to keep from this chapter:

> **A value in a copy has two origins, the copy and the file. A mark says which one counts, and a value can move in both directions.**

---

## What We're Building

![The editor with the street at night. The light of a street lamp is selected. In the inspector, the labels Diffuse and Range have the accent color and a bar at their left, and the header Mesh Renderer has a bar too. A button above them says 3 changes in this copy](../images/70b-marks.png)

| Class / File | Description |
|---|---|
| **Prefab** update | `RevertValue()` and `RestorePart()` bring back one value or one part. `ApplyValue()` and `ApplyRemoval()` write one change into the file. |
| **CopyChanges** | What is different, as a list for the inspector. |
| **FilePlace** | Folder and name of a new file. Two popups use it. |
| **EntityCommands** update | The question before one value is written, and Save as Prefab. |
| **InspectorPanel** update | Marks, a button for the way back, and a list of all changes. |

---

## Background

### Two directions

```mermaid
flowchart LR
    F["Prefab file: Range 9"] -->|"RevertValue()"| C["Copy: Range 12"]
    C -->|"ApplyValue()"| F
    F -->|"UpdatePrefabs()"| O["All other copies"]
```

Going back is easy to understand. The copy forgets its value and follows the file again.

The other way has an effect that you may not see. The file changes, and with it each copy, in this scene and in all others. So the editor asks before, and says how many copies in the scene follow.

### Values that belong to the copy

Not everything that is different is a change. Ten lamps stand at ten places. If the place of a copy had a mark, all ten would have one, and nobody would look at marks any more.

**Chapter 60b** has a rule for this. At the root of a copy, the name, the Transform, the switch and all hidden fields are *personal*. They always belong to the copy. Now they get no mark, no way back and no way into the file.

This is only so for the root. If you move the bulb inside of a lamp, that is a change like any other.

### Which file?

A prefab can contain copies of other prefabs. The file `lamps.prefab` has three copies of `lamp.prefab` in it. You change the light of one of them. There are two files that could get the new value:

| File | Who follows |
|---|---|
| `lamp.prefab` | Each lamp everywhere |
| `lamps.prefab` | This one lamp in each copy of `lamps.prefab` |

Both make sense, and only you know which one you mean. So the menu has one entry for each file, from the inside to the outside.

The entry of the inner lamp in `lamps.prefab` says only what is different there (**Chapter 69c**). That gives us two cases to think of:

- **The value is the same as in the inner file.** Then the outer file must say nothing about it. Otherwise, this lamp would not follow the inner file any more.
- **The outer file has a value already, and you write into the inner one.** Then nothing changes here, because the outer file wins. The question has to say so.

---

## Step 1: What Is Different

`GetPartChanges()` compares each copy with its file. Two things are missing in its result. It leaves out the root of a copy, and for a deleted part it has only the name. To bring a part back, we need its ID.

**A deleted part** also takes everything below it along. If the shade of a lamp has four screws, a list with five deleted parts would not help. We want one line, "Shade is gone". For that, a prefab has to know the parent of each part:

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 		// Like Root, for each part of an untouched copy, also inside of nested prefabs (Chapter 69c). By the ID in this file
 		std::map<UUID, json> Parts;
 		std::vector<std::shared_ptr<Material>> AllMaterials;  // First ours, then those of the nested prefabs
+		std::map<UUID, UUID> Parents;  // Of each part, by the IDs in this file (Chapter 70b)
 	};

 	// False if the file is missing or makes no sense. The log says why
```

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	/** Throw away the changes of a single part (Chapter 69c). Parts below it that are gone only come back with the whole copy. */
 	VizEngine_API void RevertPart(Scene& scene, entt::entity part);

+	/** A part that is gone, with everything below it (Chapter 70b). */
+	struct GonePart
+	{
+		UUID InFile;  // Its ID in the file of the outermost copy
+		std::string Name;
+	};
+
 	/** What is different at a part, or at the root of a copy (Chapter 69c). */
 	struct PartChanges
 	{
-		std::vector<std::string> Values;  // Of a part, such as "PointLight.Range"
-		std::vector<std::string> Gone;    // Of an outermost root: the names of the parts that are gone
+		std::vector<std::string> Values;  // Such as "PointLight.Range", or "PointLight" for a component that is new or gone
+		std::vector<GonePart> Gone;       // Of an outermost root
 	};

-	/** All changes of parts in the scene, by the ID of the entity (Chapter 69c). Not for each frame. */
+	/**
+	 * All changes in the copies of the scene, by the ID of the entity (Chapter 69c). Not for each frame.
+	 * Also the values of outermost roots, except for those that ApplyToPrefab() never writes (Chapter 70b).
+	 */
 	VizEngine_API std::map<UUID, PartChanges> GetPartChanges(Scene& scene);

 	/**
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return true;
 	}

+	// An angle that comes back from the degrees in a file can have another last digit (Chapter 58). It would count as a change
+	static void RoundAngles(entt::registry& registry, const std::vector<entt::entity>& entities)
+	{
+		for (entt::entity entity : entities)
+		{
+			for (const ComponentType& type : ComponentRegistry::GetAll())
+			{
+				void* component = type.Find(registry, entity);
+				if (!component) continue;
+				for (const ComponentField& field : type.Fields)
+				{
+					const FieldValue value = field.Get(component);
+					auto* const* angles = std::get_if<glm::vec3*>(&value);
+					if (angles && field.Degrees) **angles = glm::radians(glm::degrees(**angles));
+				}
+			}
+		}
+	}
+
 	bool SaveAsPrefab(Scene& scene, entt::entity entity, const std::string& path)
 	{
 		entt::registry& registry = scene.GetRegistry();
...
 			ReplaceMaterials(registry, each, materials);
 		MakeParts(registry, saved, entity);
 		registry.emplace<PrefabCopy>(entity, prefab);
+		RoundAngles(registry, saved);  // Chapter 70b
 		VP_CORE_INFO("Saved {} entities to {}", saved.size(), prefab->Path);
 		return true;
 	}
...
 			context.IDs[entity] = entity == root ? prefab.RootID : GetPartID(registry, registry.get<PrefabPart>(entity), root);
 		for (entt::entity entity : parts)
 			(entity == root ? prefab.Root : prefab.Parts[context.IDs[entity]]) = WriteComponents(registry, entity, context);
+		for (size_t i = 1; i < parts.size(); i++)
+			prefab.Parents[context.IDs[parts[i]]] = context.IDs[scene.GetParent(parts[i])];  // Chapter 70b
 	}

 	// =========================================================================
...
 		{
 			json entry;
 			WriteCopy(entry, scene, root, context);
-			for (const auto& [key, own] : FindObject(entry, "Parts").items())
+			const UUID rootID = scene.GetID(root);
+			const json& parts = FindObject(entry, "Parts");
+			for (const auto& [key, own] : parts.items())
 			{
 				const UUID id = *UUID::FromText(key);
 				if (!copy.Source->Parts.contains(id)) continue;  // Its file is missing (Chapter 69d)
-				const UUID rootID = registry.get<Identity>(root).ID;
-				if (own.is_null())
+				if (!own.is_null())
 				{
-					const json& name = FindObject(copy.Source->Parts.at(id), "Name");
-					changes[rootID].Gone.push_back(name.value("Value", key));
+					changes[UUID::Combine(rootID, id)].Values = ListValues(own);
+					continue;
 				}
-				else
-					changes[UUID::Combine(rootID, id)].Values = ListValues(own);
-			}
+				const auto parent = parts.find(copy.Source->Parents.at(id).ToText());
+				if (parent != parts.end() && parent->is_null()) continue;  // It went together with that one (Chapter 70b)
+				const json& name = FindObject(copy.Source->Parts.at(id), "Name");
+				changes[rootID].Gone.push_back({ id, name.value("Value", key) });
+			}
+
+			// Chapter 70b
+			if (copy.Source->IsMissing) continue;
+			Filter(entry, false);
+			if (std::vector<std::string> values = ListValues(entry); !values.empty())
+				changes[rootID].Values = std::move(values);
 		}
 		return changes;
 	}
```

**The root goes last**, because `Filter()` takes out what is personal, and we need the rest of the entry before.

**`RoundAngles()`** corrects something that was wrong since the first prefab. In memory, an angle is in radians, and in a file in degrees. On the way there and back, some angles get another last digit. We tested 200000 random angles, and it happened to 0.046 % of them. Nobody could see that. But now, directly after **Save as Prefab**, a few parts would have a mark, and nobody would know why. So the entity in the scene makes the same trip once. After the first time, an angle does not change any more.

The tooltip in the hierarchy only needs the name:

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 			ImGui::Text("%d changed below", inside->second);
 		if (change != m_Changes->end())
 		{
-			for (const std::string& name : change->second.Gone)
-				ImGui::BulletText("%s is gone", name.c_str());
+			for (const VizEngine::GonePart& part : change->second.Gone)
+				ImGui::BulletText("%s is gone", part.Name.c_str());
 		}
 		ImGui::EndTooltip();
 	}
```

One test counted all deleted parts:

**Update `Tests/src/PrefabEditingTests.cpp`:**

```diff
 	CHECK(Below(AddPrefab(TestScene, Lamp)) == "Bulb()Shade(Screw()Nut())");
 	const auto changes = GetPartChanges(TestScene);
 	REQUIRE(changes.contains(TestScene.GetID(Find("Copy"))));
-	CHECK(changes.at(TestScene.GetID(Find("Copy"))).Gone.size() == 3);
+	CHECK(changes.at(TestScene.GetID(Find("Copy"))).Gone.size() == 1);  // With everything below it (Chapter 70b)

 	RevertPrefab(TestScene, Find("Copy"));
 	CHECK(Below(Find("Copy")) == "Bulb()Shade(Screw()Nut())");
```

---

## Step 2: Back to the File

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	 */
 	VizEngine_API std::map<UUID, PartChanges> GetPartChanges(Scene& scene);

+	// ----- One change (Chapter 70b). The value has a name as in PartChanges -----
+
+	/** The entity gets the value of the file again. No behaviour starts again. @return False if there is no such value */
+	VizEngine_API bool RevertValue(Scene& scene, entt::entity entity, const std::string& value);
+
+	/** Bring back a part with everything below it, as in the file. @param part From PartChanges::Gone */
+	VizEngine_API void RestorePart(Scene& scene, entt::entity root, const UUID& part);
+
 	/**
 	 * Write an entity of the scene that is directly below a copy into the file, with everything below, and make it a part (Chapter 60b).
 	 * Nothing else of the copy is written (Chapter 69d).
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return context;
 	}

-	// What gets the values of the file again: nothing, one part (Chapter 69c), or everything
+	// What gets the values of the file again: nothing, some parts (Chapter 69c), or everything
 	struct Reverted
 	{
 		bool IsAll = false;
-		std::string Part = "";  // Its ID in the file
+		std::set<UUID> Parts = {};  // Their IDs in the file. More than one if they come back together (Chapter 70b)
 	};
+
+	// Take the parts out of the result of WriteCopy()
+	static void ForgetParts(json& own, const Prefab& prefab, const std::set<UUID>& parts)
+	{
+		if (parts.empty() || !own.contains("Parts")) return;
+		std::set<std::string> back;
+		for (const UUID& part : parts)
+		{
+			const auto entry = own["Parts"].find(part.ToText());
+			if (entry == own["Parts"].end()) continue;
+			if (entry->is_null()) back.insert(part.ToText());
+			own["Parts"].erase(part.ToText());
+		}
+
+		// A reference is empty because its target was gone. It comes back with the target (Chapter 70b)
+		const auto forget = [&back](json& entry, const json& original)
+		{
+			if (!entry.is_object() || !entry.contains("Components")) return;
+			for (auto&& [name, object] : entry["Components"].items())
+			{
+				const json& before = FindObject(original, name.c_str());
+				std::vector<std::string> fields;
+				for (const auto& [field, value] : object.items())
+				{
+					const json target = before.value(field, json());
+					if (value.is_null() && target.is_string() && back.contains(target.get<std::string>())) fields.push_back(field);
+				}
+				for (const std::string& field : fields) object.erase(field);
+			}
+		};
+		forget(own, prefab.Root);
+		for (auto&& [key, entry] : own["Parts"].items())
+		{
+			const auto original = prefab.Parts.find(UUID::FromText(key).value_or(UUID()));
+			if (original != prefab.Parts.end()) forget(entry, original->second);
+		}
+	}

 	static void UpdateCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab, FileContext& context, const Reverted& reverted)
 	{
...
 			Filter(own, true);
 			own.erase("Parts");
 		}
-		else if (own.contains("Parts"))
-			own["Parts"].erase(reverted.Part);
+		else
+			ForgetParts(own, *old, reverted.Parts);
 		registry.remove<UnknownComponents, KeptReferences>(root);

 		const UUID rootID = scene.GetID(root);
...
 			return;
 		}
 		FileContext context = MakeSceneContext(registry);
-		UpdateCopy(scene, root, prefab, context, { .Part = GetPartID(registry, registry.get<PrefabPart>(part), root).ToText() });
+		UpdateCopy(scene, root, prefab, context, { .Parts = { GetPartID(registry, registry.get<PrefabPart>(part), root) } });
 	}

 	// "Spin.Speed" for a changed field, "Spin" for a component that is new or gone
...
 		return true;
 	}

+	// =========================================================================
+	// One change (Chapter 70b)
+	// =========================================================================
+
+	// "PointLight.Range" is a field, "PointLight" a whole component
+	static std::pair<std::string, std::string> SplitValue(const std::string& value)
+	{
+		const size_t dot = value.find('.');
+		return { value.substr(0, dot), dot != std::string::npos ? value.substr(dot + 1) : "" };
+	}
+
+	// What the file of this copy gives to the entity
+	static const json& GetOriginal(const entt::registry& registry, entt::entity entity, entt::entity copy)
+	{
+		static const json s_Empty = json::object();
+		const Prefab& prefab = *registry.get<PrefabCopy>(copy).Source;
+		if (entity == copy) return prefab.Root;
+		const auto part = prefab.Parts.find(GetPartID(registry, registry.get<PrefabPart>(entity), copy));
+		return part != prefab.Parts.end() ? part->second : s_Empty;
+	}
+
+	bool RevertValue(Scene& scene, entt::entity entity, const std::string& value)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const std::vector<entt::entity> copies = GetPrefabCopies(scene, entity);
+		if (copies.empty()) return false;
+		const entt::entity root = copies.back();
+		const Prefab& prefab = *registry.get<PrefabCopy>(root).Source;
+		if (!IsReady(registry.get<PrefabCopy>(root)))
+		{
+			VP_CORE_ERROR("Cannot revert a value of {}. A file is missing or has just changed", prefab.Path);
+			return false;
+		}
+		const auto [component, field] = SplitValue(value);
+		const json& original = GetOriginal(registry, entity, root);
+		const bool isInFile = original.contains(component);
+		if ((entity == root && IsPersonal(component)) || (!isInFile && !field.empty())) return false;
+
+		// The IDs and the numbers of the materials are those of the file
+		FileContext context;
+		context.Materials = prefab.AllMaterials;
+		context.Entities = FindParts(scene, root, prefab);
+		context.Entities[prefab.RootID] = root;
+
+		json entry;
+		if (!isInFile)
+			entry["Removed"] = json::array({ component });
+		else if (const ComponentType* type = ComponentRegistry::Find(component))
+		{
+			json object = json::object();
+			for (const ComponentField& each : type->Fields)
+			{
+				if ((!field.empty() && each.Name != field) || (entity == root && each.Hidden)) continue;
+				object[each.Name] = original[component].value(each.Name, json());
+
+				// Its target can be a part that is gone
+				const auto target = object[each.Name].is_string() ? UUID::FromText(object[each.Name].get<std::string>()) : std::nullopt;
+				if (target && prefab.Parts.contains(*target) && !context.Entities.contains(*target)) object[each.Name] = nullptr;
+			}
+			entry[field.empty() ? "Added" : "Components"][component] = std::move(object);  // A component that is gone comes back only as a whole
+		}
+		else
+			entry["Added"][component] = original[component];
+		ReadDifferences(entry, registry, entity, context);
+		return true;
+	}
+
+	// The part and all others below it, by their IDs in the file
+	static std::set<UUID> CollectBelow(const Prefab& prefab, const UUID& part)
+	{
+		std::set<UUID> found;
+		for (const auto& [id, parent] : prefab.Parents)
+		{
+			for (UUID each = id; prefab.Parents.contains(each) && !found.contains(id); each = prefab.Parents.at(each))
+				if (each == part) found.insert(id);
+		}
+		return found;
+	}
+
+	void RestorePart(Scene& scene, entt::entity root, const UUID& part)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (!registry.valid(root) || !registry.all_of<PrefabCopy>(root) || registry.all_of<PrefabPart>(root)) return;
+		const std::shared_ptr<const Prefab> prefab = registry.get<PrefabCopy>(root).Source;
+		if (!IsReady(registry.get<PrefabCopy>(root)))
+		{
+			VP_CORE_ERROR("Cannot bring back a part of {}. A file is missing or has just changed", prefab->Path);
+			return;
+		}
+		for (entt::entity entity : registry.view<entt::entity>(entt::exclude<Transient>))
+			scene.GetID(entity);
+		FileContext context = MakeSceneContext(registry);
+		UpdateCopy(scene, root, prefab, context, { .Parts = CollectBelow(*prefab, part) });
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**`RevertValue()` writes a small file entry** with one value in it, and lets `ReadDifferences()` read it. That function knows already how to turn text into a mesh, a material or an entity. We only have to say which IDs and which materials are meant: those of the file. In the list of a scene, material 3 is something else than in the list of a prefab.

**No behaviour starts again.** **Revert Part** takes the components of the part away and adds them again, so its behaviours begin from the start. One value goes straight into the component that is there.

**A component that is gone** has no single values. It comes back as a whole. A component that is new goes.

**`RestorePart()` uses the update of the whole copy.** `UpdateCopy()` writes down what is different, builds the copy again from the file, and reads the differences back. If we take the deleted part out of the differences, it comes back, and everything else stays. We only need all parts below it too, because each of them has its own `null`.

**References come back with it.** If the bulb points to the shade, and you delete the shade, the reference is empty. In a comparison with the file, that is a change of the bulb. It would survive, and the bulb would point to nothing after the shade is back. `ForgetParts()` drops such a change, but only if the target in the file is one of the parts that come back.

---

## Step 3: Can It Go into the File?

Writing can fail for many reasons, and the menu should say which one it is before you click:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	VizEngine_API void RestorePart(Scene& scene, entt::entity root, const UUID& part);

 	/**
+	 * Why ApplyValue() cannot write it. Empty if it can.
+	 * @param copy One of GetPrefabCopies() of the entity. It says which file
+	 */
+	VizEngine_API std::string CheckApply(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value);
+
+	/**
 	 * Write an entity of the scene that is directly below a copy into the file, with everything below, and make it a part (Chapter 60b).
 	 * Nothing else of the copy is written (Chapter 69d).
 	 * @param copy One of GetPrefabCopies() of its parent. entt::null: the first one
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		UpdateCopy(scene, root, prefab, context, { .Parts = CollectBelow(*prefab, part) });
 	}

+	// ----- Into the file -----
+
+	// The IDs that the entities of a copy have in its file, and its materials with their numbers
+	static FileContext MakeFileContext(const Scene& scene, entt::entity copy)
+	{
+		const entt::registry& registry = scene.GetRegistry();
+		const Prefab& prefab = *registry.get<PrefabCopy>(copy).Source;
+		FileContext context;
+		context.HasMaterials = true;
+		context.Materials = prefab.Materials;
+		std::vector<entt::entity> parts, others;
+		CollectParts(scene, copy, parts, others);
+		for (entt::entity part : parts)
+			context.IDs[part] = part == copy ? prefab.RootID : GetPartID(registry, registry.get<PrefabPart>(part), copy);
+		return context;
+	}
+
+	// Does the result of WriteDifferences() say something about it?
+	static bool HasValue(const json& own, const std::string& component, const std::string& field)
+	{
+		const json& changed = FindObject(own, "Components");
+		const json& added = FindObject(own, "Added");
+		if (!field.empty()) return FindObject(changed, component.c_str()).contains(field) || FindObject(added, component.c_str()).contains(field);
+		const json removed = own.value("Removed", json::array());
+		return changed.contains(component) || added.contains(component) || std::find(removed.begin(), removed.end(), json(component)) != removed.end();
+	}
+
+	std::string CheckApply(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const std::vector<entt::entity> copies = GetPrefabCopies(scene, entity);
+		if (std::find(copies.begin(), copies.end(), copy) == copies.end()) return "This entity does not belong to the copy";
+		if (!std::all_of(copies.begin(), copies.end(), [&](entt::entity each) { return IsReady(registry.get<PrefabCopy>(each)); }))
+			return "A file is missing or has just changed";
+
+		const auto [component, field] = SplitValue(value);
+		const Prefab& prefab = *registry.get<PrefabCopy>(copy).Source;
+		const ComponentType* type = ComponentRegistry::Find(component);
+		if (!type) return "Nobody has registered this component";
+		if (entity == copy && IsPersonal(component)) return "Each copy has its own";
+		if (!field.empty() && (!type->Has(registry, entity) || !GetOriginal(registry, entity, copy).contains(component)))
+			return "The file does not have this component. Apply the whole component";
+
+		FileContext context = MakeFileContext(scene, copy);
+		context.IsQuiet = true;
+		if (void* found = type->Find(registry, entity))
+		{
+			const auto* kept = registry.try_get<KeptReferences>(entity);
+			for (const ComponentField& each : type->Fields)
+			{
+				if (!field.empty() && each.Name != field) continue;
+				if (entity == copy && each.Hidden)
+				{
+					if (!field.empty()) return "Each copy has its own";
+					continue;
+				}
+				const FieldValue now = each.Get(found);
+				auto* const* target = std::get_if<entt::entity*>(&now);
+				if (!target) continue;
+				const bool isOutside = registry.valid(**target) ? !context.IDs.contains(**target) : kept && kept->IDs.contains(component + "." + each.Name);
+				if (isOutside) return each.Name + " points to an entity that is not in this copy";
+			}
+		}
+		json own;
+		WriteDifferences(own, registry, entity, copy, prefab, context);
+		if (entity == copy) Filter(own, false);
+		return HasValue(own, component, field) ? "" : "The file has this value already";
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**A reference needs a target in the file.** In a prefab file, an entity is known by its ID in that file. The duck of the scene has none, so a lamp in the file cannot point to it. The same goes for a kept reference to something that is missing (**Chapter 69d**).

**The last check** is the comparison itself. The marks can be half a second old. If the value is equal by now, there is nothing to write.

---

## Step 4: One Value into the File

`ApplyToPrefab()` writes all entities of the copy again. For one value, we start from the entries that the file has, and change one of them:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	 */
 	VizEngine_API std::string CheckApply(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value);

+	/** Write this value into the file, and nothing else. All other copies follow. */
+	VizEngine_API bool ApplyValue(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value);
+
 	/**
 	 * Write an entity of the scene that is directly below a copy into the file, with everything below, and make it a part (Chapter 60b).
 	 * Nothing else of the copy is written (Chapter 69d).
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return HasValue(own, component, field) ? "" : "The file has this value already";
 	}

+	// Of an entity below a copy: the entity that has an entry in the file. A copy inside stands for all its parts
+	static entt::entity FindEntryOf(const entt::registry& registry, entt::entity entity, entt::entity copy)
+	{
+		while (entity != copy && registry.get<PrefabPart>(entity).Copy != copy)
+			entity = registry.get<PrefabPart>(entity).Copy;
+		return entity;
+	}
+
+	static size_t FindEntry(const Prefab& prefab, const UUID& id)
+	{
+		const auto entry = std::find_if(prefab.Entities.begin(), prefab.Entities.end(), [&](const json& each) { return ReadID(each, "ID") == id; });
+		return static_cast<size_t>(entry - prefab.Entities.begin());
+	}
+
+	// The entry of a file says about a part inside of another copy only what is different there. Make it say the same about one value
+	static void CopyValue(const json& from, json& to, const std::string& component, const std::string& field)
+	{
+		if (!to.is_object()) to = json::object();  // The file had nothing to say about this part
+		if (field.empty())
+		{
+			json removed = json::array();
+			for (const json& name : to.value("Removed", json::array()))
+				if (name != component) removed.push_back(name);
+			for (const json& name : from.value("Removed", json::array()))
+				if (name == component) removed.push_back(name);
+			to["Removed"] = std::move(removed);
+		}
+		for (const char* group : { "Components", "Added" })
+		{
+			const json now = FindObject(from, group).value(component, json());
+			json& all = to[group];
+			if (!all.is_object()) all = json::object();
+			if (field.empty())
+			{
+				all.erase(component);
+				if (now.is_object()) all[component] = now;
+			}
+			else if (now.is_object() && now.contains(field))
+				all[component][field] = now[field];
+			else if (all.contains(component))
+			{
+				all[component].erase(field);
+				if (all[component].empty() && group == std::string("Components")) all.erase(component);
+			}
+		}
+		for (const char* group : { "Components", "Added", "Removed" })
+			if (to.contains(group) && to[group].empty()) to.erase(group);
+	}
+
+	// The file gets these entries. Then the copy has its materials, and all copies follow
+	static bool WriteEntries(Scene& scene, entt::entity copy, json entries, FileContext& context)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const std::string path = registry.get<PrefabCopy>(copy).Source->Path;
+		const size_t known = registry.get<PrefabCopy>(copy).Source->Materials.size();
+
+		// The rest of the file stays as somebody has written it. Only new materials come at the end of the list
+		json file, all;
+		if (!ReadRoot(Paths::Resolve(path), file)) return false;
+		WriteEntities(all, scene, {}, context);
+		file["Version"] = all["Version"];
+		if (known == 0) file["Materials"] = json::array();
+		for (size_t i = known; i < context.Materials.size(); i++)
+			file["Materials"].push_back(all["Materials"][i]);
+		file["Entities"] = std::move(entries);
+		if (!WriteJson(Paths::Resolve(path), file)) return false;
+		const auto prefab = Assets::LoadPrefab(path);
+		if (prefab->IsMissing) return false;
+
+		MaterialMap materials;
+		for (size_t i = 0; i < context.Materials.size(); i++)
+			materials[context.Materials[i]] = prefab->Materials[i];
+		for (const auto& [part, id] : context.IDs)
+			ReplaceMaterials(registry, part, materials);
+		UpdatePrefabs(scene);
+		return true;
+	}
+
+	bool ApplyValue(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (const std::string fault = CheckApply(scene, entity, copy, value); !fault.empty())
+		{
+			VP_CORE_ERROR("Cannot write {}: {}", value, fault);
+			return false;
+		}
+		const auto [component, field] = SplitValue(value);
+		const ComponentType& type = *ComponentRegistry::Find(component);
+		const std::shared_ptr<const Prefab> old = registry.get<PrefabCopy>(copy).Source;
+		FileContext context = MakeFileContext(scene, copy);
+		json entries = old->Entities;
+		const entt::entity owner = FindEntryOf(registry, entity, copy);
+		json& entry = entries[FindEntry(*old, context.IDs[owner])];
+
+		if (owner != copy && registry.all_of<PrefabCopy>(owner))
+		{
+			json now;
+			WriteDifferences(now, registry, entity, owner, *registry.get<PrefabCopy>(owner).Source, context);
+			if (entity == owner)
+				CopyValue(now, entry, component, field);
+			else
+			{
+				const std::string id = GetPartID(registry, registry.get<PrefabPart>(entity), owner).ToText();
+				json& parts = entry["Parts"];
+				CopyValue(now, parts[id], component, field);
+				if (parts[id].empty()) parts.erase(id);
+				if (parts.empty()) entry.erase("Parts");
+			}
+		}
+		else if (!type.Has(registry, entity))
+			entry["Components"].erase(component);
+		else
+		{
+			const json now = WriteFields(type, registry, entity, context);
+			json& object = entry["Components"][component];
+			if (!object.is_object()) object = json::object();
+			for (const ComponentField& each : type.Fields)
+			{
+				if ((field.empty() || each.Name == field) && !(entity == copy && each.Hidden))
+					object[each.Name] = now.value(each.Name, json());
+			}
+		}
+		if (!WriteEntries(scene, copy, std::move(entries), context)) return false;
+		VP_CORE_INFO("Saved {} to {}", value, old->Path);
+		return true;
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**`FindEntryOf()`** finds the entry that we have to change. For the bulb of a lamp in `lamps.prefab`, that is the entry of the lamp. The bulb is one of its `"Parts"`.

**`CopyValue()`** makes the entry say the same about one value as the comparison does. If the comparison says nothing, because the inner file has the same value, the entry loses it. Empty groups go too, so that the file looks as if nobody had ever changed this value.

**`WriteEntries()` leaves the rest of the file alone.** It reads the file again as text and changes three things: the version, the entries, and new materials at the end of the list. Our first version wrote all materials from memory. The lamp had the right range, but the file also had many new lines with default values of materials, and in a version control system you could not see what you had done. Now the comparison shows the value, and the version number if the file was older.

---

## Step 5: A Part out of the File

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	/** Write this value into the file, and nothing else. All other copies follow. */
 	VizEngine_API bool ApplyValue(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value);

+	/** Take a part that is gone out of the file too, with everything below it. */
+	VizEngine_API bool ApplyRemoval(Scene& scene, entt::entity root, const UUID& part);
+
+	/** A file further out that has its own value for this, so that ApplyValue() changes nothing at this entity. Empty if there is none. */
+	VizEngine_API std::string FindOtherValue(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value);
+
+	/** For people. Only for a field, not for a whole component. */
+	struct ValueTexts
+	{
+		std::string InFile;
+		std::string InCopy;
+	};
+	VizEngine_API ValueTexts GetValueTexts(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value);
+
 	/**
 	 * Write an entity of the scene that is directly below a copy into the file, with everything below, and make it a part (Chapter 60b).
 	 * Nothing else of the copy is written (Chapter 69d).
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return true;
 	}

+	// Nothing points to these IDs any more
+	static void ClearReferences(json& value, const std::set<UUID>& ids)
+	{
+		for (json& each : value)
+		{
+			if (each.is_structured()) ClearReferences(each, ids);
+			else if (each.is_string())
+			{
+				const auto id = UUID::FromText(each.get<std::string>());
+				if (id && ids.contains(*id)) each = nullptr;
+			}
+		}
+	}
+
+	bool ApplyRemoval(Scene& scene, entt::entity root, const UUID& part)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (!registry.valid(root) || !registry.all_of<PrefabCopy>(root) || registry.all_of<PrefabPart>(root)) return false;
+		const std::shared_ptr<const Prefab> old = registry.get<PrefabCopy>(root).Source;
+		if (!IsReady(registry.get<PrefabCopy>(root)) || !old->Parts.contains(part))
+		{
+			VP_CORE_ERROR("Cannot take a part out of {}. It is not there, or a file is missing or has just changed", old->Path);
+			return false;
+		}
+		const std::set<UUID> gone = CollectBelow(*old, part);
+		json entries = json::array();
+		for (json entry : old->Entities)
+		{
+			const UUID id = *ReadID(entry, "ID");
+			if (gone.contains(id)) continue;
+			if (const auto nested = GetNested(*old, entry))
+			{
+				for (const auto& [inside, original] : nested->Parts)
+					if (gone.contains(UUID::Combine(id, inside))) entry["Parts"][inside.ToText()] = nullptr;
+			}
+			ClearReferences(entry, gone);
+			entries.push_back(std::move(entry));
+		}
+		FileContext context = MakeFileContext(scene, root);
+		if (!WriteEntries(scene, root, std::move(entries), context)) return false;
+		VP_CORE_INFO("Took {} entities out of {}", gone.size(), old->Path);
+		return true;
+	}
+
+	std::string FindOtherValue(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value)
+	{
+		const entt::registry& registry = scene.GetRegistry();
+		const auto [component, field] = SplitValue(value);
+		bool isOutside = false;
+		for (entt::entity outer : GetPrefabCopies(scene, entity))
+		{
+			if (outer == copy) isOutside = true;
+			else if (isOutside)
+			{
+				const Prefab& prefab = *registry.get<PrefabCopy>(outer).Source;
+				const entt::entity owner = FindEntryOf(registry, entity, outer);
+				const size_t index = FindEntry(prefab, registry.get<PrefabPart>(owner).InFile);
+				if (index >= prefab.Entities.size()) continue;
+				const json& entry = prefab.Entities[index];
+				const json& own = entity == owner ? entry
+					: FindObject(FindObject(entry, "Parts"), GetPartID(registry, registry.get<PrefabPart>(entity), owner).ToText().c_str());
+				if (HasValue(own, component, field)) return prefab.Path;
+			}
+		}
+		return "";
+	}
+
+	ValueTexts GetValueTexts(Scene& scene, entt::entity entity, entt::entity copy, const std::string& value)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const Prefab& prefab = *registry.get<PrefabCopy>(copy).Source;
+		const auto [component, field] = SplitValue(value);
+		const ComponentType* type = ComponentRegistry::Find(component);
+		if (!type || field.empty() || !type->Has(registry, entity)) return {};
+
+		FileContext context = MakeSceneContext(registry);
+		context.IsQuiet = true;
+		const json now = WriteFields(*type, registry, entity, context);
+		const auto describe = [&](const json& each, const auto& materials, const auto& getName) -> std::string
+		{
+			if (each.is_null()) return "None";
+			if (each.is_boolean()) return each.get<bool>() ? "On" : "Off";
+			if (each.is_array())
+			{
+				std::string text;
+				for (const json& number : each) text += (text.empty() ? "" : ", ") + number.dump();
+				return text;
+			}
+			if (each.is_string())
+			{
+				const auto id = UUID::FromText(each.get<std::string>());
+				return id ? getName(*id) : each.get<std::string>();
+			}
+			const auto known = std::find_if(type->Fields.begin(), type->Fields.end(), [&](const auto& other) { return other.Name == field; });
+			if (known != type->Fields.end() && known->IsMaterial && each.is_number_unsigned() && each.get<size_t>() < materials.size())
+				return materials[each.get<size_t>()]->Name;
+			return each.dump();
+		};
+		ValueTexts texts;
+		texts.InFile = describe(FindObject(GetOriginal(registry, entity, copy), component.c_str()).value(field, json()), prefab.AllMaterials, [&](const UUID& id)
+		{
+			const auto part = prefab.Parts.find(id);
+			return FindObject(part != prefab.Parts.end() ? part->second : prefab.Root, "Name").value("Value", id.ToText());
+		});
+		texts.InCopy = describe(now.value(field, json()), context.Materials, [&](const UUID& id)
+		{
+			const auto* name = registry.try_get<Name>(scene.Find(id));
+			return name ? name->Value : id.ToText();
+		});
+		return texts;
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**`ApplyRemoval()`** has the same two cases. A part of the file itself loses its entry. A part inside of an inner copy gets `null` in `"Parts"`, as in **Chapter 69c**. References to it become empty, because a file with an ID that nobody has would give a warning each time it is loaded.

**`FindOtherValue()`** goes through the files further out, and asks each of them if it has its own word about this value.

**`GetValueTexts()`** is for people. It turns an ID into a name, and the number of a material into the name of the material.

The tests use the fixture with the desk and its two lamps from **Chapter 60b**:

**Update `Tests/src/PrefabEditingTests.cpp`:**

```diff
 	CHECK(Target(pasted[0]) == Part(Find("Copy"), "b"));
 	CHECK(Target(Find("Watcher")) == Part(Find("Copy"), "b"));
 }
+
+// =============================================================================
+// One value (Chapter 70b)
+// =============================================================================
+
+struct ValueFixture : PrefabEditFixture
+{
+	std::vector<std::string> GetValues(entt::entity entity)
+	{
+		const auto changes = GetPartChanges(TestScene);
+		const auto change = changes.find(TestScene.GetID(entity));
+		return change != changes.end() ? change->second.Values : std::vector<std::string>();
+	}
+	std::string Check(entt::entity entity, entt::entity copy, const std::string& value) { return CheckApply(TestScene, entity, copy, value); }
+};
+using ValueNames = std::vector<std::string>;
+
+TEST_CASE_FIXTURE(ValueFixture, "The root of a copy has changes too")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	Height(copy) = 5.0f;
+	Registry.get<PrefabEditSpin>(copy).Angle = 1.0f;
+	TestScene.SetEnabled(copy, false);
+	CHECK(GetPartChanges(TestScene).empty());  // All of this is personal
+	Speed(copy) = 9.0f;
+	Registry.emplace<PointLight>(copy);
+	CHECK(GetValues(copy) == ValueNames{ "PrefabEditSpin.Speed", "PointLight" });
+
+	CHECK_FALSE(RevertValue(TestScene, copy, "Transform"));
+	CHECK(RevertValue(TestScene, copy, "PointLight"));
+	CHECK(RevertValue(TestScene, copy, "PrefabEditSpin"));
+	CHECK(Speed(copy) == 2.0f);
+	CHECK(Registry.get<PrefabEditSpin>(copy).Angle == 1.0f);
+	CHECK(Height(copy) == 5.0f);
+	CHECK(GetPartChanges(TestScene).empty());
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "One value goes back to the file")
+{
+	WriteDesk();
+	const entt::entity desk = AddCopy(Desk, "Desk");
+	const entt::entity left = Part(desk, "b"), bulb = Part(desk, "b", "b"), drawer = Part(desk, "c");
+	Speed(left) = 9.0f;
+	Range(bulb) = 8.0f;
+	Height(bulb) = 7.0f;
+	Target(bulb) = desk;
+	Target(drawer) = Nobody;
+	CHECK(GetValues(bulb) == ValueNames{ "Transform.Position", "PointLight.Range", "PrefabEditPointer.Target" });
+
+	CHECK(RevertValue(TestScene, left, "PrefabEditSpin.Speed"));
+	CHECK(Speed(left) == 5.0f);  // From the desk, not from the lamp
+	CHECK(RevertValue(TestScene, bulb, "PointLight.Range"));
+	CHECK(Range(bulb) == 4.0f);
+	CHECK(Height(bulb) == 7.0f);
+	CHECK(RevertValue(TestScene, bulb, "PrefabEditPointer.Target"));
+	CHECK(Target(bulb) == Part(desk, "b", "c"));
+	CHECK(RevertValue(TestScene, drawer, "PrefabEditPointer.Target"));
+	CHECK(Target(drawer) == bulb);
+	CHECK(GetValues(bulb) == ValueNames{ "Transform.Position" });
+
+	// Components that are new or gone
+	Registry.remove<PointLight>(bulb);
+	Registry.emplace<PrefabEditSpin>(bulb);
+	TestScene.SetEnabled(bulb, false);
+	CHECK_FALSE(RevertValue(TestScene, bulb, "PrefabEditSpin.Speed"));  // The file has nothing for it
+	for (const char* value : { "PointLight", "PrefabEditSpin", "Disabled", "Transform.Position" })
+		CHECK(RevertValue(TestScene, bulb, value));
+	CHECK(Range(bulb) == 4.0f);
+	CHECK(GetPartChanges(TestScene).empty());
+
+	CHECK_FALSE(RevertValue(TestScene, Add("Cup", bulb), "Transform.Position"));
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "A deleted part comes back alone")
+{
+	Write(Lamp, { LampRoot, LampBulb, LampShade, Entity("d", "c", "Screw", 1) });
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	const entt::entity bulb = Part(copy, "b");
+	Range(bulb) = 8.0f;
+	TestScene.Remove(Part(copy, "c"));
+	const auto gone = GetPartChanges(TestScene).at(TestScene.GetID(copy)).Gone;
+	REQUIRE(gone.size() == 1);
+	CHECK(gone[0].Name == "Shade");
+	CHECK(GetValues(bulb) == ValueNames{ "PointLight.Range", "PrefabEditPointer.Target" });
+	RevertValue(TestScene, bulb, "PrefabEditPointer.Target");
+	CHECK(Target(bulb) == Nobody);
+
+	RestorePart(TestScene, copy, gone[0].InFile);
+	CHECK(Below(copy) == "Bulb()Shade(Screw())");
+	CHECK(Part(copy, "b") == bulb);
+	CHECK(Target(bulb) == Part(copy, "c"));  // It was empty only because the shade was gone
+	CHECK(GetValues(bulb) == ValueNames{ "PointLight.Range" });
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "One value goes into the file")
+{
+	const entt::entity first = AddCopy(Lamp, "First"), second = AddCopy(Lamp, "Second");
+	const entt::entity bulb = Part(first, "b");
+	Range(bulb) = 8.0f;
+	Height(bulb) = 7.0f;
+	Speed(first) = 9.0f;
+	Registry.emplace<PrefabEditSpin>(bulb, 3.0f);
+	CHECK(Check(bulb, first, "PrefabEditSpin.Speed") != "");  // First the component
+	CHECK(Check(first, first, "Transform.Position") != "");
+	CHECK(Check(first, first, "PrefabEditSpin.Angle") != "");
+	CHECK(Check(bulb, second, "PointLight.Range") != "");
+	CHECK(Check(bulb, first, "PrefabEditPointer.Target") != "");  // Nothing is different
+	CHECK(Check(bulb, first, "PointLight.Range") == "");
+
+	REQUIRE(ApplyValue(TestScene, bulb, first, "PointLight.Range"));
+	CHECK(Range(Part(second, "b")) == 8.0f);
+	CHECK(Height(Part(second, "b")) == 1.0f);
+	CHECK(Speed(second) == 2.0f);
+	CHECK(GetValues(bulb) == ValueNames{ "Transform.Position", "PrefabEditSpin" });
+	REQUIRE(ApplyValue(TestScene, bulb, first, "PrefabEditSpin"));
+	CHECK(Speed(Part(second, "b")) == 3.0f);
+	REQUIRE(ApplyValue(TestScene, first, first, "PrefabEditSpin.Speed"));
+	CHECK(Speed(second) == 9.0f);
+	CHECK_FALSE(Has(Lamp, "\"Angle\": 1"));
+
+	// A component that is gone
+	Registry.remove<PointLight>(bulb);
+	REQUIRE(ApplyValue(TestScene, bulb, first, "PointLight"));
+	CHECK_FALSE(Registry.all_of<PointLight>(Part(second, "b")));
+
+	// References are IDs of the file
+	Target(bulb) = Add("Cup");
+	CHECK(Check(bulb, first, "PrefabEditPointer.Target") != "");
+	CHECK_FALSE(ApplyValue(TestScene, bulb, first, "PrefabEditPointer.Target"));
+	Target(bulb) = first;
+	REQUIRE(ApplyValue(TestScene, bulb, first, "PrefabEditPointer.Target"));
+	CHECK(Target(Part(second, "b")) == second);
+	Target(bulb) = Nobody;
+	REQUIRE(ApplyValue(TestScene, bulb, first, "PrefabEditPointer.Target"));
+	CHECK(Target(Part(second, "b")) == Nobody);
+	CHECK(GetValues(bulb) == ValueNames{ "Transform.Position" });
+	SaveAndLoad();
+	CHECK(Height(Part(Find("First"), "b")) == 7.0f);
+	CHECK(Height(Part(Find("Second"), "b")) == 1.0f);
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "One value of a lamp on a desk")
+{
+	WriteDesk();
+	const entt::entity desk = AddCopy(Desk, "Desk"), other = AddCopy(Desk, "Other"), lamp = AddCopy(Lamp, "Lamp");
+	const entt::entity left = Part(desk, "b"), bulb = Part(desk, "b", "b");
+	const std::string lampFile = Read(Lamp);
+	Range(bulb) = 8.0f;
+
+	// Into the desk. Only the left lamps change
+	REQUIRE(ApplyValue(TestScene, bulb, desk, "PointLight.Range"));
+	CHECK(Read(Lamp) == lampFile);
+	CHECK(Range(Part(other, "b", "b")) == 8.0f);
+	CHECK(Range(Part(other, "d", "b")) == 4.0f);
+	CHECK(Range(Part(lamp, "b")) == 4.0f);
+	CHECK(GetPartChanges(TestScene).empty());
+
+	// The value of the lamp again. Then the desk says nothing about it any more
+	Range(bulb) = 4.0f;
+	REQUIRE(ApplyValue(TestScene, bulb, desk, "PointLight.Range"));
+	CHECK_FALSE(Has(Desk, "\"Parts\""));
+	CHECK(Range(Part(other, "b", "b")) == 4.0f);
+
+	// Into the lamp. All lamps change
+	Range(bulb) = 6.0f;
+	CHECK(FindOtherValue(TestScene, bulb, left, "PointLight.Range") == "");
+	REQUIRE(ApplyValue(TestScene, bulb, left, "PointLight.Range"));
+	CHECK(Range(Part(other, "d", "b")) == 6.0f);
+	CHECK(Range(Part(lamp, "b")) == 6.0f);
+	CHECK(GetPartChanges(TestScene).empty());
+
+	// The desk has a speed for its left lamp, so that one does not follow
+	Speed(left) = 7.0f;
+	CHECK(FindOtherValue(TestScene, left, left, "PrefabEditSpin.Speed") == Assets::CleanID(Desk));
+	CHECK(FindOtherValue(TestScene, left, desk, "PrefabEditSpin.Speed") == "");
+	REQUIRE(ApplyValue(TestScene, left, left, "PrefabEditSpin.Speed"));
+	CHECK(Speed(lamp) == 7.0f);
+	CHECK(Speed(Part(other, "b")) == 5.0f);
+	CHECK(GetValues(left) == ValueNames{ "PrefabEditSpin.Speed" });
+
+	// A component that is gone from the lamp of the desk, and back
+	Registry.remove<PointLight>(bulb);
+	REQUIRE(ApplyValue(TestScene, bulb, desk, "PointLight"));
+	CHECK_FALSE(Registry.all_of<PointLight>(Part(other, "b", "b")));
+	CHECK(Registry.all_of<PointLight>(Part(other, "d", "b")));
+	Registry.emplace<PointLight>(bulb).Range = 3.0f;
+	REQUIRE(ApplyValue(TestScene, bulb, desk, "PointLight"));
+	CHECK(Range(Part(other, "b", "b")) == 3.0f);
+	CHECK(GetValues(bulb).empty());
+
+	// A component that only the desk has
+	Registry.emplace<PrefabEditSpin>(bulb, 3.0f);
+	REQUIRE(ApplyValue(TestScene, bulb, desk, "PrefabEditSpin"));
+	Speed(bulb) = 1.0f;
+	REQUIRE(ApplyValue(TestScene, bulb, desk, "PrefabEditSpin.Speed"));
+	CHECK(Speed(Part(other, "b", "b")) == 1.0f);
+	CHECK(GetValues(bulb).empty());
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "A deleted part goes out of the file")
+{
+	WriteDesk();
+	const entt::entity desk = AddCopy(Desk, "Desk"), other = AddCopy(Desk, "Other");
+	const auto getGone = [&] { return GetPartChanges(TestScene).at(TestScene.GetID(desk)).Gone.at(0).InFile; };
+	TestScene.Remove(Part(desk, "b", "b"));  // The drawer points to it
+	REQUIRE(ApplyRemoval(TestScene, desk, getGone()));
+	CHECK(Part(other, "b", "b") == Nobody);
+	CHECK(Part(other, "d", "b") != Nobody);
+	CHECK(Target(Part(other, "c")) == Nobody);
+	CHECK(GetPartChanges(TestScene).empty());
+
+	TestScene.Remove(Part(desk, "c"));
+	REQUIRE(ApplyRemoval(TestScene, desk, getGone()));
+	CHECK(Below(other) == "Left(Shade())");
+	CHECK(GetPartChanges(TestScene).empty());
+	CHECK_FALSE(ApplyRemoval(TestScene, desk, ID("c")));
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "A material goes into the file")
+{
+	const entt::entity branch = Add("Branch");
+	Registry.emplace<MeshRenderer>(Add("Child", branch));
+	REQUIRE(SaveAsPrefab(TestScene, branch, Table));
+	const entt::entity other = AddPrefab(TestScene, Table);
+	const entt::entity child = TestScene.GetChildren(branch).at(0), otherChild = TestScene.GetChildren(other).at(0);
+	auto& surface = Registry.get<MeshRenderer>(child).Surface;
+	const auto old = surface;
+	surface = std::make_shared<Material>();
+	surface->Name = "Red";
+	surface->Roughness = 0.2f;
+	const ValueTexts texts = GetValueTexts(TestScene, child, branch, "MeshRenderer.Material");
+	CHECK(texts.InFile == old->Name);
+	CHECK(texts.InCopy == "Red");
+	REQUIRE(ApplyValue(TestScene, child, branch, "MeshRenderer.Material"));
+	CHECK(Registry.get<MeshRenderer>(otherChild).Surface->Roughness == 0.2f);
+	CHECK(Registry.get<MeshRenderer>(otherChild).Surface == Registry.get<MeshRenderer>(child).Surface);
+	CHECK(GetPartChanges(TestScene).empty());
+
+	Registry.get<MeshRenderer>(child).Surface = std::make_shared<Material>();
+	CHECK(RevertValue(TestScene, child, "MeshRenderer.Material"));
+	CHECK(Registry.get<MeshRenderer>(child).Surface == Registry.get<MeshRenderer>(otherChild).Surface);
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "Values as texts")
+{
+	const entt::entity copy = AddCopy(Lamp, "Copy");
+	const entt::entity bulb = Part(copy, "b");
+	Range(bulb) = 8.5f;
+	Height(bulb) = 3.0f;
+	Target(bulb) = copy;
+	const auto check = [&](const char* value, const char* inFile, const char* inCopy)
+	{
+		const ValueTexts texts = GetValueTexts(TestScene, bulb, copy, value);
+		CHECK(texts.InFile == inFile);
+		CHECK(texts.InCopy == inCopy);
+	};
+	check("PointLight.Range", "4.0", "8.5");
+	check("Transform.Position", "0.0, 1.0, 0.0", "0.0, 3.0, 0.0");
+	check("PrefabEditPointer.Target", "Shade", "Copy");
+	check("PointLight", "", "");
+	Target(bulb) = Nobody;
+	check("PrefabEditPointer.Target", "Shade", "None");
+}
+
+TEST_CASE_FIXTURE(ValueFixture, "Nothing is different directly after Save as Prefab")
+{
+	const entt::entity branch = Add("Branch");
+	for (int i = 0; i < 3000; i++)
+		Registry.get<Transform>(Add("Child", branch)).Rotation = glm::vec3(0.001f, 0.0017f, -0.0013f) * static_cast<float>(i);
+	REQUIRE(SaveAsPrefab(TestScene, branch, Table));
+	CHECK(GetPartChanges(TestScene).empty());
+}
```

The last test is the one for the angles. Take out the line with `RoundAngles()`, and it fails.

---

## Step 6: The List for the Inspector

The inspector needs the changes in two ways. For the marks: which of the selected entities have a change with this name? For the list: all changes of a copy in the order of the tree. None of this draws anything, so it goes into EditorCore, where we can test it:

**Create `Editor/src/Core/CopyChanges.h`:**

```cpp
// Editor/src/Core/CopyChanges.h
// Chapter 70b: Values of Copies — what is different in a copy of a prefab, for the inspector.

#pragma once

#include "FieldEditing.h"
#include "SceneDocument.h"

#include <VizEngine/Core/Scene.h>

#include <map>
#include <string>
#include <vector>

namespace Editor
{
	/** One value that is different, or a part that is gone. */
	struct ChangeLine
	{
		entt::entity Entity = entt::null;  // For a part that is gone: the root of the copy
		std::string Name;
		std::string Value;                 // As in VizEngine::PartChanges. Empty for a part that is gone
		VizEngine::UUID Gone;              // Its ID in the file
	};

	/** Everything that is different in an outermost copy, in the order of the hierarchy. */
	std::vector<ChangeLine> ListChanges(const VizEngine::Scene& scene, entt::entity root, const PartChangeMap& changes);

	/** Which of these entities have another value than their file, by the name of the value. */
	std::map<std::string, Entities> CollectChanges(const VizEngine::Scene& scene, const Entities& entities, const PartChangeMap& changes);

	/** False if the values of the component belong to the entity alone: in the scene, or the place of a whole copy. */
	bool IsFromFile(const VizEngine::Scene& scene, entt::entity entity, const std::string& component);

	/** "PointLight.Range" becomes "Point Light: Range". */
	std::string DescribeValue(const std::string& value);

	/** Why the entity cannot become a prefab. Empty if it can. */
	std::string CheckNewPrefab(const VizEngine::Scene& scene, entt::entity entity);
}
```

**Create `Editor/src/Core/CopyChanges.cpp`:**

```cpp
// Editor/src/Core/CopyChanges.cpp

#include "CopyChanges.h"
#include "ComponentEditing.h"
#include "HierarchyLines.h"

#include <VizEngine/Core/Components.h>

namespace Editor
{
	// All zero if nobody has asked for the ID yet. Then it has no changes either
	static VizEngine::UUID FindID(const VizEngine::Scene& scene, entt::entity entity)
	{
		const auto* identity = scene.GetRegistry().try_get<VizEngine::Identity>(entity);
		return identity ? identity->ID : VizEngine::UUID();
	}

	static void AddChanges(const VizEngine::Scene& scene, entt::entity entity, const PartChangeMap& changes, std::vector<ChangeLine>& lines)
	{
		if (const auto change = changes.find(FindID(scene, entity)); change != changes.end())
		{
			for (const std::string& value : change->second.Values)
				lines.push_back({ entity, GetName(scene, entity), value, {} });
			for (const VizEngine::GonePart& part : change->second.Gone)
				lines.push_back({ entity, part.Name, "", part.InFile });
		}
		for (entt::entity child : scene.GetChildren(entity))
			if (scene.GetRegistry().all_of<VizEngine::PrefabPart>(child)) AddChanges(scene, child, changes, lines);
	}

	std::vector<ChangeLine> ListChanges(const VizEngine::Scene& scene, entt::entity root, const PartChangeMap& changes)
	{
		std::vector<ChangeLine> lines;
		AddChanges(scene, root, changes, lines);
		return lines;
	}

	std::map<std::string, Entities> CollectChanges(const VizEngine::Scene& scene, const Entities& entities, const PartChangeMap& changes)
	{
		std::map<std::string, Entities> values;
		for (entt::entity entity : entities)
		{
			const auto change = changes.find(FindID(scene, entity));
			if (change == changes.end()) continue;
			for (const std::string& value : change->second.Values) values[value].push_back(entity);
		}
		return values;
	}

	bool IsFromFile(const VizEngine::Scene& scene, entt::entity entity, const std::string& component)
	{
		const std::vector<entt::entity> copies = VizEngine::GetPrefabCopies(scene, entity);
		return !copies.empty() && (entity != copies.back() || (component != "Name" && component != "Transform" && component != "Disabled"));
	}

	std::string DescribeValue(const std::string& value)
	{
		const size_t dot = value.find('.');
		return dot == std::string::npos ? ToWords(value) : ToWords(value.substr(0, dot)) + ": " + ToWords(value.substr(dot + 1));
	}

	std::string CheckNewPrefab(const VizEngine::Scene& scene, entt::entity entity)
	{
		const std::vector<entt::entity> copies = VizEngine::GetPrefabCopies(scene, entity);
		if (copies.empty()) return "";
		const std::string path = VizEngine::GetPrefabPath(scene, entity);
		return entity == copies.back() ? "This is a copy of " + path + " already. Unpack it first." : "This is a part of " + path + ".";
	}
}
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/Calculation.h
     src/Core/ComponentEditing.cpp
     src/Core/ComponentEditing.h
+    src/Core/CopyChanges.cpp
+    src/Core/CopyChanges.h
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
     src/Core/FieldEditing.cpp
```

**Update `Tests/src/InspectorTests.cpp`:**

```diff

 #include <Core/Calculation.h>
 #include <Core/ComponentEditing.h>
+#include <Core/CopyChanges.h>
 #include <Core/FieldEditing.h>

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Behaviour.h>
 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Light.h>
+#include <VizEngine/Core/Paths.h>
+#include <VizEngine/Core/Prefab.h>
 #include <VizEngine/Core/SceneFile.h>

+#include <filesystem>
+
+namespace fs = std::filesystem;
 using namespace VizEngine;
 using namespace Editor;

...
 		CHECK(ReadBranches(WriteComponent(TestScene, A, "InspectorValues"), "Test", TestScene).empty());
 	}
 }
+
+// Chapter 70b
+TEST_CASE("Changes of a copy as a list")
+{
+	const fs::path folder = fs::temp_directory_path() / "VizPsycheCopyChangeTests";
+	fs::remove_all(folder);
+	fs::create_directories(folder);
+	Scene scene;
+	entt::registry& registry = scene.GetRegistry();
+	const auto add = [&](const char* name, entt::entity parent = entt::null)
+	{
+		const entt::entity entity = scene.Create(name);
+		registry.emplace<Transform>(entity);
+		scene.SetParent(entity, parent, false);
+		return entity;
+	};
+	const entt::entity lamp = add("Lamp"), bulb = add("Bulb", lamp), shade = add("Shade", lamp);
+	registry.emplace<PointLight>(bulb);
+	CHECK(CheckNewPrefab(scene, lamp) == "");
+	REQUIRE(SaveAsPrefab(scene, lamp, Paths::ToUtf8(folder / "lamp.prefab")));
+	CHECK(CheckNewPrefab(scene, lamp).starts_with("This is a copy"));
+	CHECK(CheckNewPrefab(scene, bulb).starts_with("This is a part"));
+
+	registry.get<PointLight>(bulb).Range = 77.0f;
+	registry.emplace<PointLight>(lamp);
+	scene.Remove(shade);
+	const entt::entity cup = add("Cup", lamp);
+	const PartChangeMap changes = GetPartChanges(scene);
+	const std::vector<ChangeLine> lines = ListChanges(scene, lamp, changes);
+	REQUIRE(lines.size() == 3);
+	CHECK(lines[0].Entity == lamp);
+	CHECK(lines[0].Value == "PointLight");
+	CHECK(lines[1].Name == "Shade");
+	CHECK(lines[1].Value == "");
+	CHECK(lines[2].Entity == bulb);
+	CHECK(DescribeValue(lines[2].Value) == "Point Light: Range");
+	CHECK(DescribeValue("PointLight") == "Point Light");
+
+	const auto values = CollectChanges(scene, { cup, bulb, lamp }, changes);
+	REQUIRE(values.size() == 2);
+	CHECK(values.at("PointLight") == Entities{ lamp });
+	CHECK(values.at("PointLight.Range") == Entities{ bulb });
+	CHECK(IsFromFile(scene, bulb, "Transform"));
+	CHECK_FALSE(IsFromFile(scene, lamp, "Transform"));  // Where a copy is belongs to the copy
+	CHECK(IsFromFile(scene, lamp, "PointLight"));
+	CHECK_FALSE(IsFromFile(scene, cup, "PointLight"));
+
+	scene.Clear();
+	Assets::Clear();
+	fs::remove_all(folder);
+}
```

`FindID()` does not ask the scene for an ID, because `GetID()` would make one. A panel that only looks should not change the scene.

---

## Step 7: Folder and Name

**Save as Prefab** needs a popup with a folder and a name. **Save As** for scenes has one since **Chapter 67e**. We take the two fields out of it, so that both can use them:

**Create `Editor/src/Panels/FilePlace.h`:**

```cpp
// Editor/src/Panels/FilePlace.h
// Chapter 70b: Values of Copies — folder and name of a new file, for the popups that save one.

#pragma once

#include <string>
#include <vector>

namespace Editor
{
	class FilePlace
	{
	public:
		/** @param ending Such as ".prefab" */
		void Open(const std::string& folder, const std::string& name, const std::string& ending);

		/** Two fields and a line for what is wrong, inside of a popup. */
		void Draw();

		/** Such as "assets/prefabs/lamp.prefab". */
		std::string GetPath() const { return m_Folder + "/" + m_Name + m_Ending; }
		bool IsValid() const { return m_Fault.empty(); }  // As a name on every system
		bool Exists() const { return m_Exists; }

	private:
		std::vector<std::string> m_Folders;
		std::string m_Folder;
		std::string m_Name;
		std::string m_Ending;
		std::string m_Fault;
		bool m_Exists = false;
	};
}
```

**Create `Editor/src/Panels/FilePlace.cpp`:**

```cpp
// Editor/src/Panels/FilePlace.cpp

#include "FilePlace.h"
#include "Core/NamedFiles.h"
#include "Core/SceneDocument.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Engine.h>
#include <VizEngine/GUI/UIManager.h>

#include <imgui.h>

#include <algorithm>
#include <filesystem>

namespace Editor
{
	void FilePlace::Open(const std::string& folder, const std::string& name, const std::string& ending)
	{
		m_Folders = ListFolders();
		if (std::find(m_Folders.begin(), m_Folders.end(), folder) == m_Folders.end())
			m_Folders.push_back(folder);  // Saving makes it
		m_Folder = folder;
		m_Name = name;
		m_Ending = ending;
	}

	void FilePlace::Draw()
	{
		ImGui::SetNextItemWidth(24.0f * ImGui::GetFontSize());
		if (ImGui::BeginCombo("Folder", m_Folder.c_str()))
		{
			for (const std::string& folder : m_Folders)
			{
				if (ImGui::Selectable(folder.c_str(), folder == m_Folder))
					m_Folder = folder;
			}
			ImGui::EndCombo();
		}
		if (ImGui::IsWindowAppearing())
			ImGui::SetKeyboardFocusHere();
		ImGui::SetNextItemWidth(24.0f * ImGui::GetFontSize());
		VizEngine::Engine::Get().GetUIManager().InputText("Name", m_Name);

		m_Fault = NamedFiles::CheckName(m_Name);
		std::error_code error;
		m_Exists = m_Fault.empty() && std::filesystem::exists(VizEngine::Paths::Resolve(GetPath()), error);
		ImGui::TextDisabled("%s", m_Exists ? "This file is there already" : m_Fault.c_str());
	}
}
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Icons.h
     src/Panels/FieldWidgets.cpp
     src/Panels/FieldWidgets.h
+    src/Panels/FilePlace.cpp
+    src/Panels/FilePlace.h
     src/Panels/HierarchyPanel.cpp
     src/Panels/HierarchyPanel.h
     src/Panels/InspectorPanel.cpp
```

**Update `Editor/src/SceneFiles.h`:**

```diff
 #include "Core/Recovery.h"
 #include "Core/SceneDocument.h"
 #include "Core/Theme.h"
+#include "Panels/FilePlace.h"

 #include <functional>
 #include <string>
...
 		Popup m_Popup = Popup::None;
 		bool m_IsNew = false;
 		std::string m_Message;
-		std::vector<std::string> m_Paths;  // Scenes or folders, read when the popup opens
+		std::vector<std::string> m_Paths;  // Scenes, read when the popup opens
 		ImGuiTextFilter m_Search;
-		std::string m_Folder;
-		std::string m_Name;
+		FilePlace m_Place;  // Chapter 70b
 	};
 }
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 // Editor/src/SceneFiles.cpp

 #include "SceneFiles.h"
-
-#include "Core/NamedFiles.h"

 #include <VizEngine/Core/Paths.h>
 #include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Engine.h>
-#include <VizEngine/GUI/UIManager.h>

 #include <algorithm>
 #include <utility>
...
 		if (popup == Popup::SaveAs)
 		{
 			const std::string path = GetRuntime().GetScenePath();
-			m_Paths = ListFolders();
-			m_Folder = path.empty() ? "assets/scenes" : path.substr(0, path.rfind('/'));
-			m_Name = path.empty() ? "" : m_Document.GetName();
+			m_Place.Open(path.empty() ? "assets/scenes" : path.substr(0, path.rfind('/')), path.empty() ? "" : m_Document.GetName(), ".scene");
 		}
 	}

...

 	void SceneFiles::DrawSaveAs()
 	{
-		ImGui::SetNextItemWidth(24.0f * ImGui::GetFontSize());
-		if (ImGui::BeginCombo("Folder", m_Folder.c_str()))
-		{
-			for (const std::string& folder : m_Paths)
-			{
-				if (ImGui::Selectable(folder.c_str(), folder == m_Folder))
-					m_Folder = folder;
-			}
-			ImGui::EndCombo();
-		}
-		if (ImGui::IsWindowAppearing())
-			ImGui::SetKeyboardFocusHere();
-		ImGui::SetNextItemWidth(24.0f * ImGui::GetFontSize());
-		Engine::Get().GetUIManager().InputText("Name", m_Name);
-
-		const std::string path = m_Folder + "/" + m_Name + ".scene";
-		const std::string fault = NamedFiles::CheckName(m_Name);
-		std::error_code error;
-		const bool exists = fault.empty() && std::filesystem::exists(VizEngine::Paths::Resolve(path), error);
-		ImGui::TextDisabled("%s", exists ? "This scene is there already" : fault.c_str());
+		m_Place.Draw();  // Chapter 70b

 		// Enter does not replace a file. That needs the mouse
-		ImGui::BeginDisabled(!fault.empty());
-		const bool isDone = ImGui::Button(exists ? "Replace" : "Save")
-			|| (fault.empty() && !exists && ImGui::IsKeyPressed(ImGuiKey_Enter, false));
+		ImGui::BeginDisabled(!m_Place.IsValid());
+		const bool isDone = ImGui::Button(m_Place.Exists() ? "Replace" : "Save")
+			|| (m_Place.IsValid() && !m_Place.Exists() && ImGui::IsKeyPressed(ImGuiKey_Enter, false));
 		ImGui::EndDisabled();
 		ImGui::SameLine();
 		const bool isCancelled = ImGui::Button("Cancel");
 		if (isDone || isCancelled)
 			m_Popup = Popup::None;
 		if (isDone)
-			SaveTo(path);
+			SaveTo(m_Place.GetPath());
 		else if (isCancelled)
 			m_Next = {};
 	}
```

The buttons stay in each popup, because the rules are different. A scene may replace a file. A prefab may not: the copies of the old one would become copies of something else.

---

## Step 8: Ask First

**Update `Editor/src/Core/SceneEditing.h`:**

```diff
 	struct EditingOptions
 	{
 		bool AskBeforeDelete = true;
+		bool AskBeforeApply = true;  // Only one value (Chapter 70b). A whole copy always asks
 		bool NumberCopies = true;   // Duck, Duck 2, Duck 3
 		bool CreateInView = true;   // In front of the camera of the editor. Otherwise at the origin
 		float Distance = 5.0f;      // Meters from that camera
```

**Update `Editor/src/EntityCommands.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Core/CopyChanges.h"
 #include "Core/SceneEditing.h"
 #include "Core/Selection.h"
 #include "Core/Theme.h"
+#include "Panels/FilePlace.h"
 #include "Panels/HierarchyPanel.h"
 #include "Panels/ViewportPanel.h"

...
 		/** For a right click in the hierarchy. On a line, Create puts the new entity below it. */
 		void DrawMenu(const std::vector<Command>& commands, bool isOnLine);

+		/**
+		 * Write one change into a file, after the question if there is one (Chapter 70b).
+		 * @param copy Its file, see VizEngine::ApplyValue()
+		 */
+		void Apply(const ChangeLine& change, entt::entity copy);
+
 	private:
 		void Create(NewEntity kind);
 		void DrawPrefabs();
...
 		void DrawOtherFileMenu();
 		void DrawOtherFileQuestion(const Theme& theme);

+		// Chapter 70b
+		void ApplyNow();
+		void DrawValueQuestion(const Theme& theme);
+		void SaveAsPrefab();
+		void DrawSaveAsPrefab();
+
 		Selection& m_Selection;
 		HierarchyPanel& m_Hierarchy;
 		const ViewportPanel& m_Viewport;
...
 		std::string m_Other;               // Takes its place
 		VizEngine::OtherPrefab m_Result;   // What it would do
 		bool m_IsOtherNew = false;
+
+		// Chapter 70b. As IDs, because a question can wait while the scene changes
+		std::string m_Value;             // Empty: a part that is gone
+		std::string m_ValueName;         // Of the entity or of the part
+		VizEngine::UUID m_ValueEntity;
+		VizEngine::UUID m_ValueCopy;
+		VizEngine::UUID m_GonePart;
+		bool m_IsValueNew = false;
+		FilePlace m_Place;
+		VizEngine::UUID m_NewPrefab;     // The entity that becomes one
+		bool m_IsPlaceNew = false;
 	};
 }
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 		// Chapter 69c
 		const auto isCopy = [this] { return GetOuterCopy() != entt::null && VizEngine::IsPrefabComplete(GetScene(), GetOuterCopy()); };
 		const auto isPart = [this, isCopy] { return isCopy() && m_Selection.GetMain() != GetOuterCopy(); };
+		commands.push_back({ "Prefab", "Save as Prefab...", "", [this] { SaveAsPrefab(); }, {}, isSelected });  // Chapter 70b
 		commands.push_back({ "Prefab", "Revert Part", "", [this] { RevertParts(); }, {}, isPart });
 		commands.push_back({ "Prefab", "Revert Whole Copy", "", [this] { VizEngine::RevertPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
 		commands.push_back({ "Prefab", "Unpack", "", [this] { VizEngine::UnpackPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
...
 	{
 		file.AddGroup("Editing", Options)
 			.Field("Ask Before Deleting", &EditingOptions::AskBeforeDelete)
+			.Field("Ask Before Applying", &EditingOptions::AskBeforeApply).Help("Before one value of a copy is written into its prefab file")
 			.Field("Number Copies", &EditingOptions::NumberCopies).Help("Duck, Duck 2, Duck 3. Otherwise, a copy has the same name")
 			.Field("Create in View", &EditingOptions::CreateInView).Help("New entities are in front of the camera. Otherwise, they are at the origin")
 			.Field("Distance", &EditingOptions::Distance, { 0.5f, 100.0f }).Help("Meters from the camera to a new entity")
...
 		ImGui::EndPopup();
 	}

+	// Not the copy itself
+	static int CountOthers(const VizEngine::Scene& scene, const std::string& path)
+	{
+		int others = -1;
+		for (entt::entity copy : scene.GetRegistry().view<VizEngine::PrefabCopy>())
+			others += VizEngine::GetPrefabPath(scene, copy) == path;
+		return others;
+	}
+
 	void EntityCommands::DrawApplyQuestion(const Theme& theme)
 	{
 		// The part after ### tells ImGui that both titles belong to one popup
...
 		VizEngine::Scene& scene = GetScene();
 		const entt::entity root = scene.Find(m_Applied);
 		const std::string path = root != entt::null ? VizEngine::GetPrefabPath(scene, root) : "";
-		int others = -1;  // Not the copy itself
-		for (entt::entity copy : scene.GetRegistry().view<VizEngine::PrefabCopy>())
-			others += VizEngine::GetPrefabPath(scene, copy) == path;
 		const entt::entity added = isAdding ? scene.Find(m_Added) : entt::null;
 		const entt::entity written = isAdding ? added : root;
 		ImGui::Text("Write \"%s\" into %s?", written != entt::null ? GetName(scene, written).c_str() : "", path.c_str());
-		ImGui::Text("Other copies in this scene that follow: %d", others);
+		ImGui::Text("Other copies in this scene that follow: %d", CountOthers(scene, path));

 		// They belong to this copy, so the file gets them only on request (Chapter 60b)
 		if (const std::vector<std::string> values = VizEngine::GetOwnValues(scene, root); !isAdding && !values.empty())
...
 		ImGui::EndPopup();
 	}

+	// ----- One value, and a new prefab (Chapter 70b) -----
+
+	void EntityCommands::Apply(const ChangeLine& change, entt::entity copy)
+	{
+		m_Value = change.Value;
+		m_ValueName = change.Name;
+		m_ValueEntity = GetScene().GetID(change.Entity);
+		m_ValueCopy = GetScene().GetID(copy);
+		m_GonePart = change.Gone;
+		if (Options.AskBeforeApply)
+			m_IsValueNew = true;
+		else
+			ApplyNow();
+	}
+
+	void EntityCommands::ApplyNow()
+	{
+		VizEngine::Scene& scene = GetScene();
+		const entt::entity entity = scene.Find(m_ValueEntity), copy = scene.Find(m_ValueCopy);
+		const bool isDone = !m_Value.empty() ? VizEngine::ApplyValue(scene, entity, copy, m_Value) : VizEngine::ApplyRemoval(scene, copy, m_GonePart);
+		if (!isDone)
+			m_ShowFault("The prefab was not written. The console says why.");
+	}
+
+	void EntityCommands::DrawValueQuestion(const Theme& theme)
+	{
+		if (std::exchange(m_IsValueNew, false))
+			ImGui::OpenPopup("Apply One Change?");
+		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
+		if (!ImGui::BeginPopupModal("Apply One Change?", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
+
+		VizEngine::Scene& scene = GetScene();
+		const entt::entity entity = scene.Find(m_ValueEntity), copy = scene.Find(m_ValueCopy);
+		const bool isThere = entity != entt::null && copy != entt::null;
+		const std::string path = isThere ? VizEngine::GetPrefabPath(scene, copy) : "";
+		const ImVec4 warning(theme.Warning.x, theme.Warning.y, theme.Warning.z, 1.0f);
+		if (m_Value.empty())
+			ImGui::Text("Take \"%s\" out of %s, with everything below it?", m_ValueName.c_str(), path.c_str());
+		else if (isThere)
+		{
+			ImGui::Text("Write %s of \"%s\" into %s?", DescribeValue(m_Value).c_str(), m_ValueName.c_str(), path.c_str());
+			if (const VizEngine::ValueTexts texts = VizEngine::GetValueTexts(scene, entity, copy, m_Value); !texts.InFile.empty() || !texts.InCopy.empty())
+			{
+				ImGui::BulletText("In the file: %s", texts.InFile.c_str());
+				ImGui::BulletText("New: %s", texts.InCopy.c_str());
+			}
+			if (const std::string other = VizEngine::FindOtherValue(scene, entity, copy, m_Value); !other.empty())
+				ImGui::TextColored(warning, "%s has its own value for this, so nothing changes there.", other.c_str());
+		}
+		ImGui::Text("Other copies in this scene that follow: %d", CountOthers(scene, path));
+		ImGui::TextColored(warning, "This changes the file and cannot be undone.");
+		ImGui::Spacing();
+
+		bool isQuiet = !Options.AskBeforeApply;
+		if (ImGui::Checkbox("Do not ask again", &isQuiet))
+			Options.AskBeforeApply = !isQuiet;
+		const bool isDone = ImGui::Button("Apply") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());
+		ImGui::SetItemDefaultFocus();
+		ImGui::SameLine();
+		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
+		if (isDone && isThere)
+			ApplyNow();
+		if (isDone || isCancelled || !isThere)
+			ImGui::CloseCurrentPopup();
+		ImGui::EndPopup();
+	}
+
+	void EntityCommands::SaveAsPrefab()
+	{
+		const entt::entity main = m_Selection.GetMain();
+		if (const std::string fault = CheckNewPrefab(GetScene(), main); !fault.empty())
+		{
+			m_ShowFault(fault);
+			return;
+		}
+		m_NewPrefab = GetScene().GetID(main);
+		m_Place.Open("assets/prefabs", GetName(GetScene(), main), ".prefab");
+		m_IsPlaceNew = true;
+	}
+
+	void EntityCommands::DrawSaveAsPrefab()
+	{
+		if (std::exchange(m_IsPlaceNew, false))
+			ImGui::OpenPopup("Save as Prefab");
+		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
+		if (!ImGui::BeginPopupModal("Save as Prefab", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;
+
+		// Never over another prefab, because its copies would become something else
+		m_Place.Draw();
+		const bool canSave = m_Place.IsValid() && !m_Place.Exists();
+		ImGui::BeginDisabled(!canSave);
+		const bool isDone = ImGui::Button("Save") || (canSave && ImGui::IsKeyPressed(ImGuiKey_Enter, false));
+		ImGui::EndDisabled();
+		ImGui::SameLine();
+		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
+		const entt::entity entity = GetScene().Find(m_NewPrefab);
+		if (isDone && !VizEngine::SaveAsPrefab(GetScene(), entity, m_Place.GetPath()))
+			m_ShowFault("The prefab was not written. The console says why.");
+		if (isDone || isCancelled || entity == entt::null)
+			ImGui::CloseCurrentPopup();
+		ImGui::EndPopup();
+	}
+
 	// ----- Menus -----

 	void EntityCommands::DrawPrefabs()
...
 		ImGui::Separator();
 		DrawMenuItems(commands, "Edit");
 		const entt::entity main = m_Selection.GetMain();
-		if (GetOuterCopy() == entt::null && (main == entt::null || GetScene().GetPrefabRoot(GetScene().GetParent(main)) == entt::null)) return;
+		if (main == entt::null) return;
 		ImGui::Separator();
 		if (!ImGui::BeginMenu("Prefab##Copy")) return;
 		DrawMenuItems(commands, "Prefab");
...
 		DrawDeleteQuestion(theme);
 		DrawApplyQuestion(theme);
 		DrawOtherFileQuestion(theme);
+		DrawValueQuestion(theme);
+		DrawSaveAsPrefab();
 	}

 	void EntityCommands::DrawDeleteQuestion(const Theme& theme)
```

**The question keeps IDs.** While it is open, a new build of the game can come, or the prefab file can change. Then entities can be gone. In this case, the popup closes and does nothing.

**The option** "Do not ask again" is also in the preferences, as **Ask Before Applying**. It is only for one change. Writing a whole copy still asks each time.

**The menu Prefab** appears in the right-click menu of each entity now, because each entity could become a prefab. If it is a copy already, or a part of one, a message says what to do instead.

---

## Step 9: Marks in the Inspector

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 #pragma once

 #include "Core/ComponentEditing.h"
+#include "Core/CopyChanges.h"
 #include "Core/SceneEditing.h"
 #include "Core/Selection.h"
 #include "Core/Theme.h"
...
 #include <VizEngine/Core/FieldFile.h>

 #include <functional>
+#include <map>
 #include <string>

 namespace Editor
...

 		static constexpr const char* Name = "Inspector";

-		/** @param show Selects an entity that a field points to */
-		explicit InspectorPanel(std::function<void(entt::entity)> show) { m_Widgets.Show = std::move(show); }
+		/**
+		 * @param show Selects an entity that a field points to
+		 * @param apply Writes a change into the file of a copy (Chapter 70b)
+		 */
+		InspectorPanel(std::function<void(entt::entity)> show, std::function<void(const ChangeLine&, entt::entity)> apply)
+			: m_Apply(std::move(apply)) { m_Widgets.Show = std::move(show); }

-		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, EditingOptions& editing);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, EditingOptions& editing);
 		void DescribeOptions(VizEngine::FieldFile& file);

 		/** The entities are new. */
...
 		void DrawTop(const Selection& selection);
 		void DrawHeader(VizEngine::Scene& scene, const Theme& theme);
 		void DrawComponents(VizEngine::Scene& scene, const Theme& theme);
-		bool DrawSection(VizEngine::Scene& scene, const VizEngine::ComponentType& type, bool isSearch);
+		bool DrawSection(VizEngine::Scene& scene, const VizEngine::ComponentType& type, const Theme& theme, bool isSearch);
 		void DrawSectionMenu(VizEngine::Scene& scene, const VizEngine::ComponentType& type);
-		void DrawField(VizEngine::Scene& scene, const FieldPlace& place);
+		void DrawField(VizEngine::Scene& scene, const FieldPlace& place, const Theme& theme);
 		void DrawAddList(VizEngine::Scene& scene, const ComponentList& components);
 		void DrawRemoveQuestion(VizEngine::Scene& scene, EditingOptions& editing);
 		bool PassesSearch(const VizEngine::ComponentType& type, const VizEngine::ComponentField* field) const;
+
+		// Chapter 70b
+		bool IsChanged(const std::string& value) const { return m_Changed.contains(value); }
+		bool HasChange(const std::string& value) const;  // Also "PointLight" for a change of any value in it
+		void Revert(VizEngine::Scene& scene, const std::string& value);
+		void DrawChangeMenu(VizEngine::Scene& scene, const std::string& value);
+		void DrawApplyMenu(VizEngine::Scene& scene, const ChangeLine& change);
+		void DrawRemoved(VizEngine::Scene& scene, const Theme& theme);
+		std::function<void(const ChangeLine&, entt::entity)> m_Apply;
+		std::map<std::string, Entities> m_Changed;  // Of the shown entities, by the name of the value. New in each frame

 		FieldWidgets m_Widgets;
 		Entities m_Shown;             // New in each frame. The first one is the main one
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 		ImGui::SetCursorPosX(ImGui::GetCursorPosX() + ImGui::GetContentRegionAvail().x - width);
 	}

-	void InspectorPanel::Draw(bool& isOpen, Scene& scene, const Selection& selection, const Theme& theme, EditingOptions& editing)
+	// Something here is different from the prefab (Chapter 70b)
+	static void DrawMark(const Theme& theme)
+	{
+		const ImVec2 place = ImGui::GetCursorScreenPos();
+		const float width = std::max(2.0f, 0.15f * ImGui::GetFontSize());
+		const ImRect clip = ImGui::GetCurrentWindow()->InnerClipRect;
+		ImDrawList* list = ImGui::GetWindowDrawList();
+		list->PushClipRect(ImVec2(clip.Min.x - 3.0f * width, clip.Min.y), clip.Max);  // It is in the padding, where a table draws nothing
+		list->AddRectFilled(ImVec2(place.x - 2.5f * width, place.y), ImVec2(place.x - 1.5f * width, place.y + ImGui::GetFrameHeight()), ImGui::GetColorU32(ToColor(theme.Accent)));
+		list->PopClipRect();
+	}
+
+	void InspectorPanel::Draw(bool& isOpen, Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, EditingOptions& editing)
 	{
 		m_Widgets.Begin(scene, Options);  // Also if nobody sees the panel, because a change can wait for its end
 		if (!isOpen) return;
...
 		m_Shown = shown.GetEntities(scene);
 		if (const auto main = std::find(m_Shown.begin(), m_Shown.end(), shown.GetMain()); main != m_Shown.end())
 			std::rotate(m_Shown.begin(), main, main + 1);
+		m_Changed = CollectChanges(scene, m_Shown, changes);  // Chapter 70b

 		DrawTop(selection);
 		if (m_Shown.empty())
...
 		const entt::entity main = m_Shown.front();
 		const auto count = std::count_if(m_Shown.begin(), m_Shown.end(), [&](entt::entity entity) { return scene.IsEnabled(entity); });
 		bool isOn = count > 0;
+		if (IsChanged("Disabled"))
+			DrawMark(theme);
 		ImGui::PushItemFlag(ImGuiItemFlags_MixedValue, count > 0 && count < static_cast<std::ptrdiff_t>(m_Shown.size()));
 		if (ImGui::Checkbox("##On", &isOn))
 		{
...
 		}
 		ImGui::PopItemFlag();
 		ImGui::SetItemTooltip("On or off, with everything below");
+		if (IsChanged("Disabled"))
+			ImGui::OpenPopupOnItemClick("Switch", ImGuiPopupFlags_MouseButtonRight);
+		if (ImGui::BeginPopup("Switch"))
+		{
+			DrawChangeMenu(scene, "Disabled");
+			ImGui::EndPopup();
+		}

 		ImGui::SameLine();
 		ImGui::AlignTextToFramePadding();
...
 		ImGui::SameLine();
 		if (!m_IsNaming)
 			m_NewName = GetName(scene, main);
-		ImGui::SetNextItemWidth(-FLT_MIN);
+		const bool isRenamed = IsChanged("Name.Value");  // Only the name of a part (Chapter 70b)
+		ImGui::SetNextItemWidth(isRenamed ? -(ImGui::GetFrameHeight() + ImGui::GetStyle().ItemInnerSpacing.x) : -FLT_MIN);
 		VizEngine::Engine::Get().GetUIManager().InputText("##Name", m_NewName);
 		m_IsNaming = ImGui::IsItemActive();
 		if (ImGui::IsItemDeactivatedAfterEdit())
 			RenameEntity(scene, main, m_NewName);
+		if (isRenamed)
+		{
+			GoRight(ImGui::GetFrameHeight());
+			if (ImGui::Button(Icons::Reset, ImVec2(ImGui::GetFrameHeight(), 0.0f)))
+				Revert(scene, "Name.Value");
+			ImGui::SetItemTooltip("Back to the name in the prefab. Right click: more");
+			ImGui::OpenPopupOnItemClick("Rename", ImGuiPopupFlags_MouseButtonRight);
+			if (ImGui::BeginPopup("Rename"))
+			{
+				DrawChangeMenu(scene, "Name.Value");
+				ImGui::EndPopup();
+			}
+		}

 		std::vector<entt::entity> copies = VizEngine::GetPrefabCopies(scene, main);
 		if (copies.empty()) return;
...
 		for (const ComponentType* type : components.Common)
 		{
 			if (type->Name != "Name")  // The header has it
-				hasFound |= DrawSection(scene, *type, isSearch);
+				hasFound |= DrawSection(scene, *type, theme, isSearch);
 		}
 		if (isSearch)
 		{
...
 			ImGui::TextWrapped("Only in some: %s", names.c_str());
 			ImGui::PopStyleColor();
 		}
+		DrawRemoved(scene, theme);
 		for (const std::string& name : components.Unknown)
 		{
 			ImGui::TextDisabled("%s (unknown)", name.c_str());
...
 		DrawAddList(scene, components);
 	}

-	bool InspectorPanel::DrawSection(Scene& scene, const ComponentType& type, bool isSearch)
+	bool InspectorPanel::DrawSection(Scene& scene, const ComponentType& type, const Theme& theme, bool isSearch)
 	{
 		std::vector<const ComponentField*> fields;
 		const bool isWhole = !isSearch || PassesSearch(type, nullptr);
...
 		const bool isClosed = place != std::string::npos && (place == 0 || Options.Closed[place - 1] == ',');
 		ImGui::PushID(type.Name.c_str());
 		ImGui::SetNextItemOpen(isSearch || !isClosed);
+		if (HasChange(type.Name))
+			DrawMark(theme);
 		const bool isOpen = ImGui::CollapsingHeader(ToWords(type.Name).c_str(), ImGuiTreeNodeFlags_AllowOverlap);
+		if (IsChanged(type.Name))
+			ImGui::SetItemTooltip("The prefab does not have this component");
 		if (ImGui::IsItemToggledOpen() && !isSearch)
 		{
 			if (isClosed)
...
 			ImGui::TableSetupColumn("Value", ImGuiTableColumnFlags_WidthStretch, 0.64f);
 			ImGui::PushID(type.Name.c_str());
 			for (const ComponentField* field : fields)
-				DrawField(scene, { &type, field });
+				DrawField(scene, { &type, field }, theme);
 			ImGui::PopID();
 			ImGui::EndTable();
 		}
...
 			ImGui::SetClipboardText(VizEngine::WriteComponent(scene, m_Shown.front(), type.Name).c_str());
 		if (ImGui::MenuItem("Paste Values", nullptr, false, VizEngine::FindComponent(GetClipboard()) == type.Name))
 			m_Next = [this, &scene] { VizEngine::ReadComponent(GetClipboard(), "The clipboard", scene, m_Shown); };
-		if (ImGui::MenuItem("Reset"))
+		if (ImGui::MenuItem("Reset to Defaults"))
 			ResetComponent(scene.GetRegistry(), m_Shown, type);
 		ImGui::SetItemTooltip("All values as in a new component. Meshes, materials, skies and entities stay");
+		DrawChangeMenu(scene, type.Name);
 		ImGui::Separator();
 		const std::string fault = CheckRemove(scene, m_Shown, type);
 		if (ImGui::MenuItem(("Remove " + words).c_str(), nullptr, false, fault.empty()))
...
 		ImGui::EndPopup();
 	}

-	void InspectorPanel::DrawField(Scene& scene, const FieldPlace& place)
+	void InspectorPanel::DrawField(Scene& scene, const FieldPlace& place, const Theme& theme)
 	{
 		entt::registry& registry = scene.GetRegistry();
 		const ComponentField& field = *place.Field;
 		ImGui::PushID(field.Name.c_str());
 		ImGui::TableNextRow();
 		ImGui::TableNextColumn();
+		const std::string name = place.Type->Name + "." + field.Name;
+		const bool isChanged = IsChanged(name);  // Chapter 70b
+		if (isChanged)
+			DrawMark(theme);
 		ImGui::AlignTextToFramePadding();
+		ImGui::PushStyleColor(ImGuiCol_Text, isChanged ? ToColor(theme.Accent) : ImGui::GetStyleColorVec4(ImGuiCol_Text));
 		ImGui::TextUnformatted(ToWords(field.Name).c_str());
-		if (!field.Help.empty())
-			ImGui::SetItemTooltip("%s", field.Help.c_str());
+		ImGui::PopStyleColor();
+		if ((isChanged || !field.Help.empty()) && ImGui::IsItemHovered(ImGuiHoveredFlags_ForTooltip) && ImGui::BeginTooltip())
+		{
+			if (!field.Help.empty())
+				ImGui::TextUnformatted(field.Help.c_str());
+			if (isChanged)
+			{
+				const entt::entity entity = m_Changed[name].front();
+				ImGui::Text("In the prefab: %s", VizEngine::GetValueTexts(scene, entity, VizEngine::GetPrefabCopies(scene, entity).back(), name).InFile.c_str());
+			}
+			ImGui::EndTooltip();
+		}
 		ImGui::OpenPopupOnItemClick("Field", ImGuiPopupFlags_MouseButtonRight);

 		// Without a button, its place stays empty, so that nothing moves
...
 		ImGui::TableNextColumn();
 		ImGui::SetNextItemWidth(-(button + gap));
 		m_Widgets.Draw(m_Shown, place);
-		if (canReset)
+		const bool isFromFile = IsFromFile(scene, m_Shown.front(), place.Type->Name) && !IsChanged(place.Type->Name);
+		if (isChanged)
+		{
+			GoRight(button);
+			if (ImGui::Button(Icons::Reset, ImVec2(button, 0.0f)))
+				Revert(scene, name);
+			ImGui::SetItemTooltip("Back to the prefab");
+		}
+		else if (canReset && !isFromFile)
 		{
 			GoRight(button);
 			if (ImGui::Button(Icons::Reset, ImVec2(button, 0.0f)))
...
 				ImGui::SetClipboardText(VizEngine::WriteComponent(scene, m_Shown.front(), place.Type->Name, field.Name).c_str());
 			if (ImGui::MenuItem("Paste Value", nullptr, false, VizEngine::FindComponent(GetClipboard(), field.Name) == place.Type->Name))
 				m_Next = [this, &scene, name = field.Name] { VizEngine::ReadComponent(GetClipboard(), "The clipboard", scene, m_Shown, name); };
-			if (ImGui::MenuItem("Reset", nullptr, false, canReset))
+			if (ImGui::MenuItem("Reset to Default", nullptr, false, canReset))
 				SetValue(registry, m_Shown, place, *standard);
+			DrawChangeMenu(scene, name);
 			ImGui::EndPopup();
 		}
 		ImGui::PopID();
+	}
+
+	// =========================================================================
+	// Copies of prefabs (Chapter 70b)
+	// =========================================================================
+
+	bool InspectorPanel::HasChange(const std::string& value) const
+	{
+		const auto change = m_Changed.lower_bound(value);  // The value itself, or the first one that begins with it
+		return change != m_Changed.end() && (change->first == value || change->first.starts_with(value + "."));
+	}
+
+	void InspectorPanel::Revert(Scene& scene, const std::string& value)
+	{
+		// At the end, because a component can go or come
+		m_Next = [this, &scene, value]
+		{
+			for (const auto& [name, entities] : m_Changed)
+			{
+				if (name != value && !name.starts_with(value + ".")) continue;
+				for (entt::entity entity : entities) VizEngine::RevertValue(scene, entity, name);
+			}
+		};
+	}
+
+	void InspectorPanel::DrawChangeMenu(Scene& scene, const std::string& value)
+	{
+		if (!HasChange(value)) return;
+		ImGui::Separator();
+		if (ImGui::MenuItem("Revert to Prefab"))
+			Revert(scene, value);
+		if (m_Shown.size() == 1)
+			DrawApplyMenu(scene, { m_Shown.front(), GetName(scene, m_Shown.front()), value, {} });
+		else
+		{
+			ImGui::BeginDisabled();
+			ImGui::MenuItem("Apply to");
+			ImGui::EndDisabled();
+			if (ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled))
+				ImGui::SetTooltip("Only for one entity, because each can have another value");
+		}
+	}
+
+	// One file for each copy around the entity, from the inside to the outside
+	void InspectorPanel::DrawApplyMenu(Scene& scene, const ChangeLine& change)
+	{
+		if (!ImGui::BeginMenu("Apply to")) return;
+		for (entt::entity copy : VizEngine::GetPrefabCopies(scene, change.Entity))
+		{
+			const std::string fault = change.Value.empty() ? "" : VizEngine::CheckApply(scene, change.Entity, copy, change.Value);
+			if (ImGui::MenuItem(VizEngine::GetPrefabPath(scene, copy).c_str(), nullptr, false, fault.empty()))
+				m_Next = [this, change, copy] { m_Apply(change, copy); };
+			if (!fault.empty() && ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled))
+				ImGui::SetTooltip("%s", fault.c_str());
+		}
+		ImGui::EndMenu();
+	}
+
+	// Components that the prefab has, and these entities do not
+	void InspectorPanel::DrawRemoved(Scene& scene, const Theme& theme)
+	{
+		for (const auto& [name, entities] : m_Changed)
+		{
+			const ComponentType* type = VizEngine::ComponentRegistry::Find(name);
+			if (!type || !type->InInspector || type->Has(scene.GetRegistry(), entities.front())) continue;
+			ImGui::PushID(name.c_str());
+			DrawMark(theme);
+			ImGui::AlignTextToFramePadding();
+			ImGui::TextDisabled("%s (removed)", ToWords(name).c_str());
+			ImGui::SetItemTooltip("The prefab has this component");
+			ImGui::OpenPopupOnItemClick("Removed", ImGuiPopupFlags_MouseButtonRight);
+			GoRight(ImGui::GetFrameHeight());
+			if (ImGui::Button(Icons::Reset, ImVec2(ImGui::GetFrameHeight(), 0.0f)))
+				Revert(scene, name);
+			ImGui::SetItemTooltip("Bring it back, as in the prefab");
+			if (ImGui::BeginPopup("Removed"))
+			{
+				DrawChangeMenu(scene, name);
+				ImGui::EndPopup();
+			}
+			ImGui::PopID();
+		}
 	}

 	// =========================================================================
```

**The marks cost no comparison.** `GetPartChanges()` runs only when the text of the scene is new, as before (**Chapter 69c**). The panel looks for names in its result. The price is that a mark can come half a second late.

**The mark is outside of the table.** We want the bar at the left edge, before the label. There, the table draws nothing, because each column cuts off what is outside. `PushClipRect()` opens a slightly larger area for this one bar.

**One button, two meanings.** In **Chapter 70**, the arrow at the end of a row brings back the default. In a copy, the value of the file is more useful, so the arrow brings back that one, and it appears only at values with a mark. The default is still in the right-click menu. For values that belong to the entity alone, such as the place of a whole copy, nothing changes.

**`Revert()` waits until the end of the frame**, because a component can come or go (**Chapter 70**).

**The menu of a section** does the same for all changed values of its component. **Apply to** has one entry for each file, and `CheckApply()` runs only while this menu is open. If a file cannot get the value, its entry is gray and the tooltip says why.

**Several entities.** Reverting works for all of them, because each one gets the value of its file. Applying works for one only. Three lamps with three ranges cannot all write into the same file.

The panel gets the changes from the open scene, and a function that starts the question:

**Update `Editor/src/EditorApp.h`:**

```diff
 		Selection m_Selection;
 		HierarchyPanel m_Hierarchy;
 		EntityCommands m_Entities{ m_Selection, m_Hierarchy, m_Viewport, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
-		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); } };  // Chapter 70
+		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); },  // Chapter 70
+			[this](const ChangeLine& change, entt::entity copy) { m_Entities.Apply(change, copy); } };  // Chapter 70b
 		void SelectEntity(entt::entity entity);

 		OpenPanels m_Open;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 			RunShortcuts(m_Commands);
 		PlacePanels();
 		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
-		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_Entities.Options);
+		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_Entities.Options);
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console, m_Appearance);

```

---

## Step 10: All Changes of a Copy

A mark helps only if you look at the right part. The button above the components opens a list of everything that is different in the whole copy, and it is the place where deleted parts can come back:

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 		void DrawChangeMenu(VizEngine::Scene& scene, const std::string& value);
 		void DrawApplyMenu(VizEngine::Scene& scene, const ChangeLine& change);
 		void DrawRemoved(VizEngine::Scene& scene, const Theme& theme);
+		void DrawChangeList(VizEngine::Scene& scene, const PartChangeMap& changes);
 		std::function<void(const ChangeLine&, entt::entity)> m_Apply;
 		std::map<std::string, Entities> m_Changed;  // Of the shown entities, by the name of the value. New in each frame

```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 			// Another entity has other widgets, so that no text field goes on with the text of the last one
 			ImGui::PushID(static_cast<int>(entt::to_integral(m_Shown.front())));
 			DrawHeader(scene, theme);
+			DrawChangeList(scene, changes);
 			if (ImGui::BeginChild("Components"))
 				DrawComponents(scene, theme);
 			ImGui::EndChild();
...
 		}
 	}

+	// Everything that is different in the whole copy, also at other parts
+	void InspectorPanel::DrawChangeList(Scene& scene, const PartChangeMap& changes)
+	{
+		const std::vector<entt::entity> copies = m_Shown.size() == 1 ? VizEngine::GetPrefabCopies(scene, m_Shown.front()) : Entities();
+		if (copies.empty()) return;
+		const entt::entity root = copies.back();
+		const std::vector<ChangeLine> lines = ListChanges(scene, root, changes);
+
+		// Always there, so that the values below do not jump with the first change
+		const std::string text = lines.empty() ? "No changes in this copy" : lines.size() == 1 ? "1 change in this copy" : std::to_string(lines.size()) + " changes in this copy";
+		ImGui::BeginDisabled(lines.empty());
+		if (ImGui::SmallButton((text + "###Changes").c_str()))
+			ImGui::OpenPopup("Changes");
+		ImGui::EndDisabled();
+		if (!ImGui::BeginPopup("Changes")) return;
+
+		ImGui::Text("%s, a copy of %s", GetName(scene, root).c_str(), VizEngine::GetPrefabPath(scene, root).c_str());
+		const float button = ImGui::GetFrameHeight();
+		size_t rows = lines.size();  // And one for each entity
+		for (size_t i = 0; i < lines.size(); i++) rows += i == 0 || lines[i - 1].Entity != lines[i].Entity;
+		const ImVec2 size(26.0f * ImGui::GetFontSize(), static_cast<float>(std::min<size_t>(rows, 16)) * ImGui::GetFrameHeightWithSpacing());
+		if (ImGui::BeginChild("List", size))
+		{
+			for (size_t i = 0; i < lines.size(); i++)
+			{
+				const ChangeLine& change = lines[i];
+				ImGui::PushID(static_cast<int>(i));
+				const bool isGone = change.Value.empty();
+				if (i == 0 || lines[i - 1].Entity != change.Entity)
+				{
+					ImGui::AlignTextToFramePadding();
+					if (ImGui::Selectable((std::string(GetIcon(GetKind(scene, change.Entity))) + "  " + GetName(scene, change.Entity)).c_str()))
+						m_Next = [this, change] { m_Widgets.Show(change.Entity); };
+				}
+				ImGui::Indent();
+				ImGui::AlignTextToFramePadding();
+				ImGui::TextUnformatted((isGone ? change.Name + " is gone" : DescribeValue(change.Value)).c_str());
+				if (!isGone && ImGui::IsItemHovered(ImGuiHoveredFlags_ForTooltip))
+				{
+					const VizEngine::ValueTexts texts = VizEngine::GetValueTexts(scene, change.Entity, root, change.Value);
+					if (!texts.InFile.empty() || !texts.InCopy.empty())
+						ImGui::SetTooltip("In the prefab: %s\nHere: %s", texts.InFile.c_str(), texts.InCopy.c_str());
+				}
+				GoRight(2.0f * button + ImGui::GetStyle().ItemInnerSpacing.x);
+				if (ImGui::Button(Icons::Reset, ImVec2(button, 0.0f)))
+				{
+					if (isGone) m_Next = [&scene, change] { VizEngine::RestorePart(scene, change.Entity, change.Gone); };
+					else m_Next = [&scene, change] { VizEngine::RevertValue(scene, change.Entity, change.Value); };
+				}
+				ImGui::SetItemTooltip("%s", isGone ? "Bring it back, with everything below" : "Back to the prefab");
+				ImGui::SameLine(0.0f, ImGui::GetStyle().ItemInnerSpacing.x);
+				if (ImGui::Button(Icons::Menu, ImVec2(button, 0.0f)))
+					ImGui::OpenPopup("Change");
+				if (ImGui::BeginPopup("Change"))
+				{
+					DrawApplyMenu(scene, change);
+					ImGui::EndPopup();
+				}
+				ImGui::Unindent();
+				ImGui::PopID();
+			}
+		}
+		ImGui::EndChild();
+		if (ImGui::Button("Revert All"))
+			m_Next = [&scene, root] { VizEngine::RevertPrefab(scene, root); };
+		if (lines.empty())
+			ImGui::CloseCurrentPopup();
+		ImGui::EndPopup();
+	}
+
 	// =========================================================================
 	// Adding and removing
 	// =========================================================================
```

**The button is always there**, and gray if there is nothing to show. In our first version, it appeared with the first change. You dragged a number, and half a second later, all rows moved down under the mouse.

**Reverting leaves the list open**, so that you can go through it. Applying closes it, because the question needs the place.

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

Step 3 changes a prefab file. Copy `Sandbox/assets/prefabs/street_lamp.prefab` to another place first, or have your work in git.

1. **A mark.** Open the street, open **Left Lamp 1** in the tree, and select **Glow** in it. Drag its **Range** from 9 to 20. A moment later, the row has a mark:

   ![The section Point Light of the lamp. The label Range has the accent color, a bar at its left, and an arrow at the right end of the row](../images/70b-changed.png)

   Hold the mouse over the label: the tooltip knows the value of the prefab.
2. **Back.** Click the arrow in this row. The range is 9 again, and the mark goes. The place of the lamp and everything else has not changed.

   ![The same section. Range is 9, and no row has a mark](../images/70b-reverted.png)
3. **Into the file.** Type 10, 24 and 40 into the three numbers of **Diffuse**, for a cold light. Click with the right button on the label, and choose the file under **Apply to**:

   ![The question Apply One Change. It asks if Point Light: Diffuse of Glow should be written into street_lamp.prefab, shows the old and the new value, and says that 9 other copies follow](../images/70b-apply.png)

   After **Apply**, all ten lamps have the cold light:

   | Before | After |
   |---|---|
   | ![The street at night. Ten lamps give a warm light](../images/70b-before.png) | ![The same street. The pavement and the houses are blue in the light of all lamps](../images/70b-follow.png) |

   The bulbs still look warm, because their color belongs to a material and not to the light.

   Compare the file with your copy of it. The three numbers and the version are different, nothing else. Now write 38, 25 and 13.5 back in the same way.
4. **The list.** In **Right House 1**, delete the door, and switch off another part. Select the house, and click on the button above its components:

   ![The list of changes of Right House 1. The door is gone, and a wall with a window is Disabled. Each line has an arrow and a menu, and below them is the button Revert All](../images/70b-list.png)

   Click the arrow in the line of the door. It comes back, and the other part is still off.
5. **Two files.** Open the sandbox scene, and choose **Create > Prefab > lamps**. Open **Low** in the tree, select **Lamp** in it, and change its **Range**. The menu under **Apply to** has two files now.
6. **A new prefab.** Select **Light 1** in the sandbox scene, and choose **Prefab > Save as Prefab...**:

   ![The popup Save as Prefab with the folder assets/prefabs and the name Light 1](../images/70b-save.png)

   After **Save**, the light is the first copy of the new prefab. You can find the prefab under **Create > Prefab**.

Close the editor with **Don't Save**, and delete the new prefab file if you do not want to keep it.

---

## What Does It Cost?

In a Release build on a Ryzen 9 7950X3D, the inspector takes 0.05 ms per frame for three selected entities in the street, and 0.12 ms for 423. The marks are a part of that. `GetPartChanges()` runs only when the text of the scene has changed.

---

## Limits of the Method

- **No undo.** The file has no way back, except for a second value or a version control system.
- **A mark comes up to half a second late.**
- **The number of copies that follow** is only for the open scene. It also counts copies that have their own value and do not follow.
- **One change at a time.** Each one writes the file and updates all copies.
- **Applying needs one selected entity.**
- **A deleted part** is in the list at the root of the copy, not at the place where it was.
- **Values of a material** cannot be changed here, only which material an entity has.
- **Not tried:** a copy with hundreds of changes, Visual Studio and a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A few parts have a mark directly after **Save as Prefab** | The angles have another last digit after the trip through degrees | `RoundAngles()` |
| The file has many new lines after one value | Everything is written again from memory, with all defaults | Read the text of the file, and change only its entry |
| The mark is not there | The table cuts off what is outside of its columns | A clip rectangle of its own |
| The rows jump under the mouse | The button for the list appears with the first change | Always draw it, and make it gray |
| A part is back, but nothing points to it | The empty reference counts as a change of its own | `ForgetParts()` |
| A lamp in an inner copy does not follow its file any more | The outer file says the same value again | Take it out if there is no difference |
| `json::value()` throws `type_error` | The entry is `null`, not an empty object | Make an object first, as `CopyValue()` does |

---

## Milestone

**Chapter 70b Complete — Values of Copies**

At this point, your engine has:

**Marks** at each value that is different from the prefab.

**A way back** for one value, one component or one deleted part.

**A way into the file** for one change, with a question that says who follows.

**A list of all changes** in a copy.

**Save as Prefab** in the editor.

---

## Exercises

1. **Only changes.** Add an option to the menu of the inspector that hides all values without a mark. *Check:* a lamp with a new range shows only the section **Point Light** with one row. An entity that is no copy still shows everything.
2. **Who really follows?** Let the question count the copies that have their own value for this change, and say how many of them stay as they are. *Check:* give two street lamps a range of their own, and apply the one of a third lamp. The question says that 2 of the 9 keep their own value.
3. **One part in the list.** Add a button to the lines with the name of an entity that throws away all changes of this part. *Check:* change two values at each of two parts of a lamp. After the click, the list has two lines less, and the other part is still changed.

---

## What's Next

A field can be a number, a color, a text, an entity, a mesh, a material or a sky. It cannot be a texture or a color with alpha. So the values of a material are nowhere to be seen in the inspector.

**Chapter 70c: Values of Materials** adds these types, and a section for the material of an entity.

> **Next:** [Chapter 70c: Values of Materials](70c_ValuesOfMaterials.md)

> **Previous:** [Chapter 70: Inspector and Properties](70_InspectorAndProperties.md)

> **Index:** [Table of Contents](INDEX.md)
