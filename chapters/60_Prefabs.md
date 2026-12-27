\newpage

# Chapter 60: Prefabs

A lamp with its pivot and its light is something that you want to use ten times, in three scenes. In this chapter, a branch of the scene becomes a file of its own. The scene contains only a link to it.

---

## Introduction

Start the Sandbox, select **Lamp Pivot**, and press **Duplicate** nine times. You have ten lamps. Press **Save Scene**, and look at the file: every lamp is there completely, with its mesh, its light and its movement. That is about 70 lines for each.

Now you decide that the lamps should be a bit brighter. You select the first lamp, and change **Diffuse**. Then the second one. Then the third. If you have used the lamp in another scene too, you go there and do it again. Forget one, and it stays dark.

The problem is not the work. The problem is that the scene *repeats* what a lamp is.

**This chapter's solution**: the lamp is described once, in the file `lamp.prefab`. The scene says where a lamp is, and what is special about this one.

```json
{
  "ID": "0b5b06fc-9f5c-4fee-a73b-204c00bd4d12",
  "Prefab": "assets/prefabs/lamp.prefab",
  "Components": {
    "Transform": {
      "Position": [ -1.5, -0.6, -4.0 ]
    }
  }
}
```

That is the whole lamp in our scene file.

The idea to keep from this chapter: **a scene should say what it uses, not repeat it.**

| One lamp | The same file, used six times |
|---|---|
| ![The scene at night. A single small lamp lights the stones around the golden sphere](../images/60-one-lamp.png) | ![The same scene with six lamps. They light the duck, the pyramid and the cube, and the golden sphere reflects several of them](../images/60-many-lamps.png) |

For these pictures, we set an **Hour** of 21 in **Atmosphere**, because the lamps are easier to see at night.

The name *prefab* comes from prefabricated houses, whose parts are made in a factory. Unity and many others use it.

---

## What We're Building

| Class / File | Description |
|---|---|
| **UUID** update | `Combine()`: the ID of an entity inside a copy. |
| **SceneFile**, **JsonFiles.h**, **ComponentFile** update | The parts of the scene code that a prefab needs too. Links, and what is different at a copy. |
| **Prefab.h / Prefab.cpp** | `SaveAsPrefab()`, `AddPrefab()`, `UnpackPrefab()`. |
| **Assets** update | Prefabs are assets: loaded once, and noticed when their file changes. |
| **Components.h** update | `PrefabCopy` and `PrefabPart`. |
| **Scene** update | Knows which copy an entity belongs to. `Duplicate()` keeps the link. |
| **SandboxApp.cpp** update | Buttons for all of this. |
| **PrefabTests.cpp** | Twelve tests. |
| **assets/prefabs/lamp.prefab** | The lamp. As before, your program writes it. |

Three words that we will use all the time:

| Word | Meaning |
|---|---|
| **Prefab** | The file, and its contents in memory |
| **Copy** | A branch of the scene that was made from it. It has a **root** |
| **Part** | An entity inside a copy, below the root |

---

## Background

### Who owns what?

The root of a copy belongs to the scene. You can move it, give it a name, and change every value of it. A lamp can turn faster than the others.

The parts belong to the prefab. If you change the light of one lamp, the scene file has no place for that, and the change is gone after loading.

| | Comes from | Saved in the scene |
|---|---|---|
| Root | The prefab, and then the values of the scene on top | What is different |
| Parts | The prefab | Nothing |
| Entities that you put below a copy | The scene | Everything |

Why not save differences for the parts too? Unity does. But the lamp goes up and down all the time. For the program, a part that moves looks the same as a part that you have changed. Each lamp would soon have a height of its own in the scene file.

### The problem with IDs

In **Chapter 59**, the duck got a reference to the lamp. Now the lamp is a part, so it is not in the scene file any more. Which ID should the duck write down?

- **The ID in the prefab file?** All copies have the same one. The duck would not know which lamp.
- **A new random ID?** The part gets another one after each start. The duck would find nobody.

We need an ID that is different in each copy, but the same after every start. So we *compute* it, from two IDs that we have:

$$\text{ID of the part} = \text{hash}(\text{ID of the copy},\ \text{ID in the prefab file})$$

In words: mix the two numbers so well that each pair gives a result of its own. The root has its ID in the scene file. The part has its ID in the prefab file. So the result is the same each time, and nobody has to save it.

```mermaid
flowchart LR
    A[Root of the first lamp<br/>0b5b...] --> C[hash] --> D[Its bulb<br/>4884...]
    B[Bulb in lamp.prefab<br/>0a81...] --> C
    B --> F[hash] --> G[Its bulb<br/>another ID]
    E[Root of the second lamp<br/>another ID] --> F
```

### What is different?

When we save, we have a root with the values that it has now. We want to write only what the prefab does not say already. For that, we compare each field with the prefab.

There are three cases, and it is worth keeping them apart:

| Case | In the scene file |
|---|---|
| The prefab has the component, a field is different | `"Components"`, with only this field |
| The prefab does not have the component | `"Added"`, with all fields |
| The prefab has it, the copy does not | `"Removed"`, only its name |

Why is `Added` not part of `Components`? Think of a lamp whose speed you have changed. Later, somebody takes **Spin** out of the prefab. With one list for both, we could not tell if the speed is a change of something, or something new. The lamp would turn forever, and nobody would know why.

---

## Step 1: The Same ID Every Time

**Update `VizEngine/src/VizEngine/Core/UUID.h`:**

```diff
 // VizEngine/src/VizEngine/Core/UUID.h
 // Chapter 59: Scene Files — a random number that names one entity, in every scene and on every computer.
+// Chapter 60: Prefabs — Combine.

 #pragma once

...
 		/** A new one. */
 		static UUID Create();

+		/**
+		 * The name of an entity inside a copy of a prefab (Chapter 60). It is the same every time.
+		 * Scene files contain the results, so this function must never change.
+		 */
+		static UUID Combine(const UUID& copy, const UUID& part);
+
 		/** 32 hexadecimal digits in groups: f47ac10b-58cc-4372-a567-0e02b2c3d479 */
 		std::string ToText() const;

```

**Update `VizEngine/src/VizEngine/Core/UUID.cpp`:**

```diff

 		// The standard fixes 6 of the 128 bits. They say: version 4, made from random numbers
 		id.High = (id.High & 0xFFFFFFFFFFFF0FFFull) | 0x0000000000004000ull;
+		id.Low = (id.Low & 0x3FFFFFFFFFFFFFFFull) | 0x8000000000000000ull;
+		return id;
+	}
+
+	// Every bit of the result depends on every bit of the number. These are the constants of splitmix64
+	static uint64_t Mix(uint64_t x)
+	{
+		x += 0x9E3779B97F4A7C15ull;
+		x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ull;
+		x = (x ^ (x >> 27)) * 0x94D049BB133111EBull;
+		return x ^ (x >> 31);
+	}
+
+	UUID UUID::Combine(const UUID& copy, const UUID& part)
+	{
+		// Not copy ^ part: with the same copy twice, that would give the part again
+		UUID id;
+		id.High = Mix(Mix(Mix(Mix(copy.High) ^ copy.Low) ^ part.High) ^ part.Low);
+		id.Low = Mix(id.High ^ copy.High ^ Mix(part.Low));
+
+		// Version 8: the program decides how the number is made
+		id.High = (id.High & 0xFFFFFFFFFFFF0FFFull) | 0x0000000000008000ull;
 		id.Low = (id.Low & 0x3FFFFFFFFFFFFFFFull) | 0x8000000000000000ull;
 		return id;
 	}
```

**`Mix()`** is a *hash*. If one bit of the number changes, about half of the bits of the result change. The strange constants were found by trying out many of them. This function is known as *splitmix64*.

**Why not `std::hash`?** The standard does not say which result it gives. The compiler of your colleague can have another one, and then the duck finds no lamp. For numbers in a file, we need a function that we know.

**Why not simply XOR?** `copy ^ part` is also different for each pair. But it can be undone: `copy ^ (copy ^ part)` is `part` again. If you unpack a copy and save the branch as another prefab, you do exactly that, and get an ID that is already in use.

**Version 8.** The standard for UUIDs has a number for "the program knows how it was made". `Create()` writes a 4 at this place.

---

## Step 2: What Both Files Share

A prefab file looks like a scene file. It has a version, materials and entities. So we take `SaveScene()` and `LoadScene()` apart, and give names to the pieces that we need twice. The scene works as before after this step.

There is one real change. Until now, a reference was written with the ID from `Identity`. In a prefab file, a part has another ID than in the scene. So whoever writes a file has to say what each entity is called *in this file*:

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 // VizEngine/src/VizEngine/Core/JsonFiles.h
 // Chapter 59: Scene Files — what the files for components, materials and scenes have in common.
+// Chapter 60: Prefabs — what the file of a prefab has in common with a scene file.
 // Only for the .cpp files of the engine. Applications use ComponentFile.h, Assets.h and SceneFile.h

 #pragma once
...
 #include <filesystem>
 #include <map>
 #include <memory>
+#include <optional>
 #include <string>
 #include <vector>

 namespace VizEngine
 {
 	struct Material;
+	class Scene;

 	// Keeps the order of the entries. With float instead of double, 0.3 is written as 0.3 and not as 0.30000001192092896
 	using json = nlohmann::basic_json<nlohmann::ordered_map, std::vector, std::string, bool, int64_t, uint64_t, float>;
...
 	// What the components of one entity cannot know: the rest of the file
 	struct FileContext
 	{
-		std::map<UUID, entt::entity> Entities;             // Everything that a reference can point to
+		std::map<UUID, entt::entity> Entities;             // For reading: everything that a reference can point to
+		std::map<entt::entity, UUID> IDs;                  // For writing: what each entity is called in this file (Chapter 60)
 		std::vector<std::shared_ptr<Material>> Materials;  // Those without a file of their own
 		bool HasMaterials = false;                         // Only a scene file has a place for them
 	};
...
 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context);
 	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context);

+	// The parts of a scene file that a prefab file has too (Chapter 60)
+	std::vector<entt::entity> CollectSaved(const Scene& scene, entt::entity entity);  // With everything below it
+	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context);
+	bool ReadRoot(const std::filesystem::path& file, json& root);
+	void ReadMaterials(const json& root, const std::string& file, FileContext& context);
+	std::optional<UUID> ReadID(const json& object, const char* key);
+
 	json WriteMaterial(const Material& material);
 	void ReadMaterial(const json& root, const std::string& file, Material& material);  // The file is for the log

```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 		{
 			if (!Registry.valid(*value)) return;

-			const auto* identity = Registry.try_get<Identity>(*value);
-			if (identity && Context.Entities.contains(identity->ID))
-				Object[Field.Name] = identity->ID.ToText();
+			const auto id = Context.IDs.find(*value);
+			if (id != Context.IDs.end())
+				Object[Field.Name] = id->second.ToText();
 			else
 				VP_CORE_WARN("\"{}\" points to an entity that is not saved", Field.Name);
 		}
...
 	{
 		FileContext context;
 		for (auto [entity, identity] : registry.view<Identity>().each())
+		{
 			context.Entities[identity.ID] = entity;
+			context.IDs[entity] = identity.ID;
+		}
 		return context;
 	}

```

Now the pieces of the scene file:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 			Collect(scene, child, saved);
 	}

-	bool SaveScene(const fs::path& file, Scene& scene)
+	std::vector<entt::entity> CollectSaved(const Scene& scene, entt::entity entity)
+	{
+		std::vector<entt::entity> saved;
+		Collect(scene, entity, saved);
+		return saved;
+	}
+
+	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context)
 	{
 		entt::registry& registry = scene.GetRegistry();
-		for (entt::entity entity : registry.view<entt::entity>())
-			scene.GetID(entity);  // Every entity needs one from here on
-
-		std::vector<entt::entity> saved;
-		for (entt::entity root : scene.GetRoots())
-			Collect(scene, root, saved);
-
-		FileContext context;
 		context.HasMaterials = true;
 		for (entt::entity entity : saved)
-			context.Entities[scene.GetID(entity)] = entity;
+			context.IDs[entity] = scene.GetID(entity);

 		json entities = json::array();
 		for (entt::entity entity : saved)
 		{
 			json entry;
 			entry["ID"] = scene.GetID(entity).ToText();
-			if (const entt::entity parent = scene.GetParent(entity); parent != entt::null)
-				entry["Parent"] = scene.GetID(parent).ToText();
+			if (const auto parent = context.IDs.find(scene.GetParent(entity)); parent != context.IDs.end())
+				entry["Parent"] = parent->second.ToText();
 			entry["Components"] = WriteComponents(registry, entity, context);
 			entities.push_back(std::move(entry));
 		}
...
 			materials.push_back(std::move(entry));
 		}

+		root["Version"] = s_Version;
+		root["Materials"] = std::move(materials);
+		root["Entities"] = std::move(entities);
+	}
+
+	bool SaveScene(const fs::path& file, Scene& scene)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		for (entt::entity entity : registry.view<entt::entity>())
+			scene.GetID(entity);  // Every entity needs one from here on
+
+		std::vector<entt::entity> saved;
+		for (entt::entity root : scene.GetRoots())
+			Collect(scene, root, saved);
+
 		json root;
 		root["Version"] = s_Version;
 		if (const entt::entity camera = scene.GetActiveCamera(); camera != entt::null)
 			root["Camera"] = scene.GetID(camera).ToText();
-		root["Materials"] = std::move(materials);
-		root["Entities"] = std::move(entities);
+		FileContext context;
+		WriteEntities(root, scene, saved, context);
 		if (!WriteJson(file, root)) return false;

-		VP_CORE_INFO("Saved {} entities to {}", saved.size(), Paths::ToUtf8(file));
+		VP_CORE_INFO("Saved {} entities to {}", root["Entities"].size(), Paths::ToUtf8(file));
 		return true;
 	}

 	// The ID in an entry of a JSON object. Nothing if it is missing or wrong
-	static std::optional<UUID> ReadID(const json& object, const char* key)
+	std::optional<UUID> ReadID(const json& object, const char* key)
 	{
 		const auto entry = object.find(key);
 		return entry != object.end() && entry->is_string() ? UUID::FromText(entry->get<std::string>()) : std::nullopt;
 	}

-	bool LoadScene(const fs::path& file, Scene& scene)
+	bool ReadRoot(const fs::path& file, json& root)
 	{
-		// First look at the text. If something is wrong here, the scene stays as it is
 		const std::string name = Paths::ToUtf8(file);
 		std::ifstream stream(file);
-		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
+		root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
 		if (!root.is_object() || !root.contains("Entities") || !root["Entities"].is_array())
 		{
-			VP_CORE_ERROR("{} is missing or not a scene", name);
+			VP_CORE_ERROR("{} is missing or has no entities", name);
 			return false;
 		}
 		const auto version = root.find("Version");
...
 			VP_CORE_ERROR("{} has no version, or comes from a newer engine", name);
 			return false;
 		}
+		return true;
+	}
+
+	void ReadMaterials(const json& root, const std::string& file, FileContext& context)
+	{
+		const auto materials = root.find("Materials");
+		if (materials == root.end() || !materials->is_array()) return;
+
+		for (const json& entry : *materials)
+		{
+			auto material = std::make_shared<Material>();
+			if (const auto text = entry.find("name"); text != entry.end() && text->is_string())
+				material->Name = text->get<std::string>();
+			ReadMaterial(entry, file, *material);
+			context.Materials.push_back(std::move(material));
+		}
+	}
+
+	bool LoadScene(const fs::path& file, Scene& scene)
+	{
+		// First look at the text. If something is wrong here, the scene stays as it is
+		const std::string name = Paths::ToUtf8(file);
+		json root;
+		if (!ReadRoot(file, root)) return false;

 		scene.Clear();
+		entt::registry& registry = scene.GetRegistry();
 		FileContext context;
-		if (const auto materials = root.find("Materials"); materials != root.end() && materials->is_array())
-		{
-			for (const json& entry : *materials)
-			{
-				auto material = std::make_shared<Material>();
-				if (const auto text = entry.find("name"); text != entry.end() && text->is_string())
-					material->Name = text->get<std::string>();
-				ReadMaterial(entry, name, *material);
-				context.Materials.push_back(std::move(material));
-			}
-		}
+		ReadMaterials(root, name, context);

 		// First all entities, without anything. A component or a child can come before what it points to
 		std::vector<entt::entity> created;
...
 			created.push_back(context.Entities[*id] = scene.CreateWithID(*id));
 		}

-		entt::registry& registry = scene.GetRegistry();
 		for (size_t i = 0; i < created.size(); i++)
 		{
-			const auto components = root["Entities"][i].find("Components");
-			if (components != root["Entities"][i].end() && components->is_object())
+			const json& entry = root["Entities"][i];
+			if (const auto components = entry.find("Components"); components != entry.end() && components->is_object())
 				ReadComponents(*components, registry, created[i], context);
 		}

```

**`CollectSaved()`** is `Collect()` with a list of its own.

**`WriteEntities()`** writes a parent only if it is in the file too. In a scene, that is always so. In a prefab, the root can have a parent that stays in the scene.

**`ReadRoot()`** contains the checks that a broken file has to pass.

**Try it.** Build, start, save and load. Nothing should be different. This is a good moment to run the tests, because the ones from **Chapter 59** check all of this.

---

## Step 3: A Branch as a File

### Two components

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 58c: Sky and Atmosphere — a computed sky.
 // Chapter 58d: Day and Night — the hour, the stars and the moon.
 // Chapter 59: Scene Files — the ID of an entity, and what is not saved.
+// Chapter 60: Prefabs — copies of a prefab, and the entities inside.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 namespace VizEngine
 {
 	class Sky;
+	struct Prefab;

 	// Display name. The object list of the Sandbox shows the entities that have one
 	struct Name
...
 	struct Disabled {};

 	// The name of an entity in files (Chapter 59). A handle is only valid while the program runs.
-	// Only Scene writes it
+	// Only Scene and the functions in Prefab.h write it
 	struct Identity
 	{
 		UUID ID;
...
 	struct UnknownComponents
 	{
 		std::map<std::string, std::string> Texts;
+	};
+
+	// The root of a copy of a prefab (Chapter 60). A scene file has a link instead of the whole branch
+	struct PrefabCopy
+	{
+		std::shared_ptr<const Prefab> Source;  // What the copy was made from. The file can be newer
+	};
+
+	// An entity inside a copy, below the root. It comes from the prefab file and not from the scene file
+	struct PrefabPart
+	{
+		UUID InFile;  // Its ID in the prefab file
 	};

 	// Connects an entity with its parent and its children (Chapter 53).
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 		ComponentRegistry::Register<UnknownComponents>("UnknownComponents").NotInInspector().NotSaved();
 		ComponentRegistry::Ignore<Identity>();  // A copy gets its own, and a file has it next to the components

+		// Scene::Duplicate() and the scene file treat them in their own way (Chapter 60)
+		ComponentRegistry::Ignore<PrefabCopy>();
+		ComponentRegistry::Ignore<PrefabPart>();
+
 		// Scene writes these (Chapter 53)
 		ComponentRegistry::Ignore<Hierarchy>();
 		ComponentRegistry::Ignore<WorldTransform>();
```

**`PrefabCopy`** has a pointer to the contents of the prefab, not a path. The file can change while the program runs. Then we still know what this copy was made from. We will need that in Step 4.

### Who belongs to whom?

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 53: Systems Architecture — parents and children, and the system for world transforms.
 // Chapter 58: Component Registry — Duplicate.
 // Chapter 59: Scene Files — entities have an ID and an order, and the scene knows its camera.
+// Chapter 60: Prefabs — GetPrefabRoot.

 #pragma once

...
         // From then on its Transform is relative to the parent. Both need a Transform.
         // keepWorld true: the entity stays where it is, and its Transform changes.
         // keepWorld false: its Transform stays, and the entity moves.
-        // Returns false if this is not possible, for example below one of its own children
+        // Returns false if this is not possible, for example below one of its own children,
+        // or for a part of a prefab copy that would leave the copy (Chapter 60)
         bool SetParent(entt::entity child, entt::entity parent, bool keepWorld = true);

         // The name of the entity in files (Chapter 59). It gets one now if it has none,
...

         // The entities directly below this one, in the order in which they were attached
         std::vector<entt::entity> GetChildren(entt::entity entity) const;
+
+        // The root of the prefab copy that the entity belongs to, which can be the entity itself (Chapter 60).
+        // entt::null for an entity of the scene, also if it is below a copy
+        entt::entity GetPrefabRoot(entt::entity entity) const;

         // True if ancestor is the parent of the entity, or the parent of its parent, and so on
         bool IsBelow(entt::entity entity, entt::entity ancestor) const;
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
         }
         if (parent == GetParent(child)) return true;

+        // The next loading would bring the part back, and then it would exist twice (Chapter 60)
+        if (m_Registry.all_of<PrefabPart>(child) && (parent == entt::null || GetPrefabRoot(parent) != GetPrefabRoot(child)))
+            return false;
+
         const glm::mat4 world = ComputeWorldMatrix(child);

         if (m_Registry.all_of<Hierarchy>(child))
...
             }
         }
         return children;
+    }
+
+    entt::entity Scene::GetPrefabRoot(entt::entity entity) const
+    {
+        while (entity != entt::null && !m_Registry.all_of<PrefabCopy>(entity))
+            entity = m_Registry.all_of<PrefabPart>(entity) ? GetParent(entity) : entt::null;
+        return entity;
     }

     bool Scene::IsBelow(entt::entity entity, entt::entity ancestor) const
```

**`GetPrefabRoot()`** goes up until it finds the root. It stops at an entity that is not a part. If you put a cube below a lamp, the cube is an entity of the scene, although a copy is above it.

**`SetParent()` refuses** to take a part out of its copy. The scene would save it as an entity of its own. At the next start, the prefab brings its part again, and there are two lamps.

### The contents of a prefab

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 // VizEngine/src/VizEngine/Core/JsonFiles.h
 // Chapter 59: Scene Files — what the files for components, materials and scenes have in common.
-// Chapter 60: Prefabs — what the file of a prefab has in common with a scene file.
+// Chapter 60: Prefabs — the contents of a prefab, and what its file has in common with a scene file.
 // Only for the .cpp files of the engine. Applications use ComponentFile.h, Assets.h and SceneFile.h

 #pragma once
...
 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context);
 	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context);

+	// What a prefab file contains (Chapter 60). It never changes: a new version of the file is a new object
+	struct Prefab
+	{
+		std::string Path;
+		bool IsMissing = false;  // Or not readable. Then the rest is empty
+
+		json Entities;           // The first one is the root
+		std::vector<std::shared_ptr<Material>> Materials;  // All copies share them
+		UUID RootID;
+		json Root;               // The components of the root, written by us. To see what is different at a copy
+	};
+
+	// False if the file is missing or makes no sense. The log says why
+	bool ReadPrefab(const std::filesystem::path& file, Prefab& prefab);
+
 	// The parts of a scene file that a prefab file has too (Chapter 60)
 	std::vector<entt::entity> CollectSaved(const Scene& scene, entt::entity entity);  // With everything below it
 	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context);
 	bool ReadRoot(const std::filesystem::path& file, json& root);
 	void ReadMaterials(const json& root, const std::string& file, FileContext& context);
 	std::optional<UUID> ReadID(const json& object, const char* key);
+	entt::entity CreateCopy(Scene& scene, const std::shared_ptr<const Prefab>& prefab, const UUID& id);

 	json WriteMaterial(const Material& material);
 	void ReadMaterial(const json& root, const std::string& file, Material& material);  // The file is for the log
```

**`Entities`** stays JSON. We could turn it into entities in a hidden scene, and copy those. But then there would be two ways to make an entity from a file. Reading the text again for each copy is fast enough, as we will see.

**`Root`** is what we compare with in Step 4.

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 // Chapter 57: Hot Reload — ReloadChanged and GetBrokenFiles.
 // Chapter 58b: Environment — skies.
 // Chapter 59: Scene Files — a missing mesh is a pink cube.
+// Chapter 60: Prefabs — GetPrefab and LoadPrefab.

 #pragma once

...

 namespace VizEngine
 {
+	struct Prefab;
+
 	/**
 	 * Owns the models, meshes, materials, textures and skies of the program. The ID of an asset is a text:
 	 *   assets/Duck.glb             a file, see Paths (Chapter 55)
...
 	 *   assets/Duck.glb#material/0
 	 *   assets/gold.material        a material file (Chapter 56b)
 	 *   assets/evening.hdr          a sky (Chapter 58b)
+	 *   assets/lamp.prefab          a prefab (Chapter 60)
 	 *   builtin/cube                a shape of the engine: cube, pyramid,
 	 *   builtin/plane/20/5          plane with its size and the repeats of the texture,
 	 *   builtin/sphere/1/32         sphere with its radius and segments
...
 		static std::shared_ptr<Sky> GetSky(const std::string& id);

 		/**
+		 * The contents of a prefab file (Chapter 60). Never nullptr, but it can be marked as missing.
+		 * After a change of the file, this returns a new object. A copy keeps the one it was made from.
+		 */
+		static std::shared_ptr<const Prefab> GetPrefab(const std::string& path);
+
+		/**
+		 * Read the file now, also if it is known already.
+		 */
+		static std::shared_ptr<const Prefab> LoadPrefab(const std::string& path);
+
+		/**
 		 * The other way round. Empty for an object that does not come from here.
 		 */
 		static std::string FindID(const std::shared_ptr<Mesh>& mesh);
...
 		static std::vector<Entry> GetList();

 		/**
-		 * Load every texture and material again whose file was written. The objects stay the same and
-		 * get new contents. If the new file has an error, the old contents stay (Chapter 57).
+		 * Load every texture, material and prefab again whose file was written. The objects stay the same and
+		 * get new contents, except for prefabs (Chapter 60). If the new file has an error, the old contents stay (Chapter 57).
 		 * Models and skies are not reloaded.
 		 */
 		static void ReloadChanged();

 		/**
-		 * Files of textures, materials and skies that are missing or have an error (Chapter 57),
+		 * Files of textures, materials, prefabs and skies that are missing or have an error (Chapter 57),
 		 * and the IDs of missing meshes that somebody uses (Chapter 59).
 		 */
 		static std::set<std::string> GetBrokenFiles();
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff

 #include "Assets.h"
 #include "VizEngine/Core/FileWatch.h"
+#include "VizEngine/Core/JsonFiles.h"
 #include "VizEngine/Core/MaterialFile.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Log.h"
...
 	static std::map<std::string, std::shared_ptr<Sky>> s_Skies;         // The same (Chapter 58b)
 	static std::set<std::string> s_MissingSkies;                        // Those that are pink

-	// The files behind s_Materials and s_Textures (Chapter 57)
+	static std::map<std::string, std::shared_ptr<const Prefab>> s_Prefabs;  // Also missing ones (Chapter 60)
+
+	// The files behind s_Materials, s_Textures and s_Prefabs (Chapter 57)
 	struct WatchedFile
 	{
 		FileWatch Watch;
...
 		return s_Skies[key] = cubemap ? std::make_shared<Sky>(cubemap) : nullptr;
 	}

+	std::shared_ptr<const Prefab> Assets::GetPrefab(const std::string& path)
+	{
+		const std::string clean = CleanID(path);
+		const auto known = s_Prefabs.find(clean.empty() ? path : clean);
+		return known != s_Prefabs.end() ? known->second : LoadPrefab(path);
+	}
+
+	std::shared_ptr<const Prefab> Assets::LoadPrefab(const std::string& path)
+	{
+		const std::string clean = CleanID(path);
+		const std::string key = clean.empty() ? path : clean;
+		s_Files.erase(key);
+		WatchedFile& watched = Watch(key);
+
+		auto prefab = std::make_shared<Prefab>();
+		watched.IsBroken = !ReadPrefab(Paths::Resolve(key), *prefab);
+		prefab->Path = key;
+		prefab->IsMissing = watched.IsBroken;
+		return s_Prefabs[key] = prefab;
+	}
+
 	// =========================================================================
 	// Reloading (Chapter 57)
 	// =========================================================================
...
 				Material loaded;
 				if (LoadMaterial(Paths::Resolve(path), loaded))
 					*material->second = std::move(loaded);
+				else
+					file.IsBroken = true;
+			}
+
+			// A new object: what a copy has of its own is what differs from the old contents (Chapter 60)
+			const auto prefab = s_Prefabs.find(path);
+			if (prefab != s_Prefabs.end())
+			{
+				auto loaded = std::make_shared<Prefab>();
+				loaded->Path = path;
+				if (ReadPrefab(Paths::Resolve(path), *loaded))
+					prefab->second = std::move(loaded);
 				else
 					file.IsBroken = true;
 			}
...
 		{
 			if (sky) list.push_back({ id, sky.use_count() - 1 });
 		}
+		for (const auto& [id, prefab] : s_Prefabs)
+			list.push_back({ id, prefab.use_count() - 1 });
 		return list;
 	}

 	void Assets::RemoveUnused()
 	{
-		// Materials first: they are users of textures and models
+		// First what uses other assets: prefabs have materials, and materials have textures
+		std::erase_if(s_Prefabs, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Materials, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Models, [](const auto& entry) { return !entry.second || CountUsers(entry.second) == 0; });
 		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second.use_count() == 1; });
...
 		// Files that nothing comes from any more (Chapter 57)
 		std::erase_if(s_Files, [](const auto& entry)
 		{
-			return !s_Materials.contains(entry.first)
+			return !s_Materials.contains(entry.first) && !s_Prefabs.contains(entry.first)
 				&& !s_Textures.contains({ entry.first, TextureUse::Color })
 				&& !s_Textures.contains({ entry.first, TextureUse::Data });
 		});
...

 	void Assets::Clear()
 	{
+		s_Prefabs.clear();
 		s_Models.clear();
 		s_Meshes.clear();
 		s_Materials.clear();
```

**A new object after each change.** A texture keeps its object, and gets new contents (**Chapter 57**). For a prefab that would be wrong. Say the file had a speed of 0.8, and now it has 1.0. A lamp in the open scene still has 0.8. If we compared it with the new contents, 0.8 would look like something that you have chosen, and the lamp would keep it forever. The old contents say: no, 0.8 was just the default.

**`RemoveUnused()`** frees prefabs first, because they have materials. The last lines of the function matter too. They forget each file that nobody needs. Without the change, one click on **Remove Unused** would stop the reloading of prefabs.

### Saving

**Create `VizEngine/src/VizEngine/Core/Prefab.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Prefab.h
// Chapter 60: Prefabs — a branch of a scene as a file, and copies that stay linked to it.

#pragma once

#include "VizEngine/Core.h"
#include <entt/entity/entity.hpp>
#include <memory>
#include <string>

namespace VizEngine
{
	class Scene;
	struct Material;

	/**
	 * Write an entity and everything below it to a new file, and turn the branch into a copy of it.
	 * The entities stay the same. Refused if the file exists, or if there is already a copy of a prefab in the branch.
	 * @param path Such as "assets/prefabs/lamp.prefab"
	 */
	VizEngine_API bool SaveAsPrefab(Scene& scene, entt::entity entity, const std::string& path);

	/**
	 * Add a copy at the origin, with the rotation and the scale that the prefab has.
	 * @return Its root, or entt::null if the file is missing or broken
	 */
	VizEngine_API entt::entity AddPrefab(Scene& scene, const std::string& path);

	/** The file that the entity comes from. Empty for an entity of the scene. */
	VizEngine_API std::string GetPrefabPath(const Scene& scene, entt::entity entity);

	/** True for the root of a copy whose file is missing. There is nothing below it, and the scene cannot be saved. */
	VizEngine_API bool IsPrefabMissing(const Scene& scene, entt::entity entity);

	/** True if the material has no file of its own and all copies of this prefab share it. */
	VizEngine_API bool IsPrefabMaterial(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material);
}
```

**Create `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```cpp
#include "Prefab.h"
#include "Assets.h"
#include "ComponentRegistry.h"
#include "Components.h"
#include "JsonFiles.h"
#include "Paths.h"
#include "Scene.h"
#include "VizEngine/Log.h"

#include <algorithm>
#include <map>

namespace fs = std::filesystem;

namespace VizEngine
{
	using MaterialMap = std::map<std::shared_ptr<Material>, std::shared_ptr<Material>>;

	// Every field of the entity that points to a material in the map gets the new one
	static void ReplaceMaterials(entt::registry& registry, entt::entity entity, const MaterialMap& materials)
	{
		for (const ComponentType& type : ComponentRegistry::GetAll())
		{
			void* component = type.Find(registry, entity);
			if (!component) continue;
			for (const ComponentField& field : type.Fields)
			{
				const FieldValue value = field.Get(component);
				auto* const* material = std::get_if<std::shared_ptr<Material>*>(&value);
				if (!material) continue;

				const auto other = materials.find(**material);
				if (other != materials.end()) **material = other->second;
			}
		}
	}

	bool SaveAsPrefab(Scene& scene, entt::entity entity, const std::string& path)
	{
		entt::registry& registry = scene.GetRegistry();
		const fs::path file = Paths::Resolve(Assets::CleanID(path));
		if (file.empty() || fs::exists(file))
		{
			VP_CORE_ERROR("Cannot save a prefab as \"{}\". The file exists already, or the path is wrong", path);
			return false;
		}
		if (!registry.valid(entity)) return false;

		const std::vector<entt::entity> saved = CollectSaved(scene, entity);
		if (saved.empty() || std::any_of(saved.begin(), saved.end(), [&](entt::entity each) { return registry.any_of<PrefabCopy, PrefabPart>(each); }))
		{
			VP_CORE_ERROR("Cannot save this as a prefab. It is not saved with the scene, or there is a copy of a prefab in it");
			return false;
		}

		json root;
		FileContext context;
		WriteEntities(root, scene, saved, context);

		// The place and what is going on right now belong to this copy, not to the prefab
		json& components = root["Entities"][0]["Components"];
		if (components.contains("Transform"))
			components["Transform"]["Position"] = { 0.0f, 0.0f, 0.0f };
		for (const ComponentType& type : ComponentRegistry::GetAll())
		{
			for (const ComponentField& field : type.Fields)
			{
				if (field.Hidden && components.contains(type.Name))
					components[type.Name].erase(field.Name);
			}
		}
		if (!WriteJson(file, root)) return false;

		const auto prefab = Assets::LoadPrefab(path);
		if (prefab->IsMissing) return false;

		// The same as in every other copy: the IDs, and the materials that all copies share
		MaterialMap materials;
		for (size_t i = 0; i < context.Materials.size(); i++)
			materials[context.Materials[i]] = prefab->Materials[i];
		const UUID id = scene.GetID(entity);
		for (entt::entity each : saved)
		{
			ReplaceMaterials(registry, each, materials);
			if (each == entity) continue;

			UUID& partID = registry.get<Identity>(each).ID;
			registry.emplace<PrefabPart>(each, partID);
			partID = UUID::Combine(id, partID);
		}
		registry.emplace<PrefabCopy>(entity, prefab);
		VP_CORE_INFO("Saved {} entities to {}", saved.size(), prefab->Path);
		return true;
	}
```

**The branch becomes a copy of its own file.** Its entities stay. So every handle in the program is still valid, and the duck does not notice anything. Only the IDs of the parts change.

**Position and hidden fields.** Where this lamp is has nothing to do with lamps in general. The same is true for hidden fields, such as the time in **Hover**. They say what is going on right now. A new copy should start from the beginning.

**The materials.** A material without a file goes into the prefab, and all copies share it. The branch that we have just saved still has its old object. `ReplaceMaterials()` gives it the shared one.

### Reading

**Continue `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```cpp
	bool ReadPrefab(const fs::path& file, Prefab& prefab)
	{
		const std::string name = Paths::ToUtf8(file);
		json root;
		if (!ReadRoot(file, root)) return false;

		// Every copy needs the same IDs each time, so we cannot invent one for an entity
		entt::registry registry;  // Only for the root, see below
		FileContext context;
		context.HasMaterials = true;
		for (const json& entry : root["Entities"])
		{
			const auto id = ReadID(entry, "ID");
			if (!id || context.Entities.contains(*id))
			{
				VP_CORE_ERROR("{}: \"ID\" of an entity is missing, wrong or used twice", name);
				return false;
			}
			if (entry.contains("Prefab"))
			{
				VP_CORE_ERROR("{}: a prefab cannot contain another one yet", name);
				return false;
			}
			const entt::entity entity = registry.create();
			context.Entities[*id] = entity;
			context.IDs[entity] = *id;
		}
		if (context.Entities.empty())
		{
			VP_CORE_ERROR("{} has no entities", name);
			return false;
		}
		ReadMaterials(root, name, context);
		prefab.Entities = std::move(root["Entities"]);
		prefab.Materials = context.Materials;
		prefab.RootID = *ReadID(prefab.Entities[0], "ID");

		// Not the text in the file: an angle can come back with another last digit (Chapter 58),
		// and what the file leaves out has a default
		const entt::entity first = context.Entities[prefab.RootID];
		if (const auto components = prefab.Entities[0].find("Components"); components != prefab.Entities[0].end() && components->is_object())
			ReadComponents(*components, registry, first, context);
		prefab.Root = WriteComponents(registry, first, context);
		return true;
	}
```

**No new IDs here.** `LoadScene()` gives a new ID to an entity whose own is broken. If we did that for a prefab, each start would give another ID, and references would break without a word. So we refuse the file.

**Why do we read the root and write it again?** Because we will compare text with text, and the text in the file can be different from ours. Somebody could leave out a field that has its default value. And in **Chapter 59** we saw that an angle can change its last digit on the way through radians. After one round, both sides have the same digits.

### A copy

**Continue `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```cpp
	entt::entity CreateCopy(Scene& scene, const std::shared_ptr<const Prefab>& prefab, const UUID& id)
	{
		// As in LoadScene(): entities, components, parents. The IDs in the context are those of the prefab file
		entt::registry& registry = scene.GetRegistry();
		FileContext context;
		context.Materials = prefab->Materials;
		std::vector<entt::entity> created;
		for (const json& entry : prefab->Entities)
		{
			const UUID inFile = *ReadID(entry, "ID");
			created.push_back(scene.CreateWithID(created.empty() ? id : UUID::Combine(id, inFile)));
			context.Entities[inFile] = created.back();
		}

		if (created.empty())  // The file is missing. Keep the place for it
		{
			created.push_back(scene.CreateWithID(id));
			registry.emplace<Name>(created[0], prefab->Path);
			registry.emplace<Transform>(created[0]);
		}
		const entt::entity root = created[0];

		for (size_t i = 0; i < prefab->Entities.size(); i++)
		{
			const auto components = prefab->Entities[i].find("Components");
			if (components != prefab->Entities[i].end() && components->is_object())
				ReadComponents(*components, registry, created[i], context);
		}

		for (size_t i = 1; i < created.size(); i++)
		{
			// Everything has to be below the root
			const auto parentID = ReadID(prefab->Entities[i], "Parent");
			const auto parent = parentID ? context.Entities.find(*parentID) : context.Entities.end();
			if (parent == context.Entities.end() || !scene.SetParent(created[i], parent->second, false))
			{
				VP_CORE_WARN("{}: an entity has no parent that is possible. It is now below the root", prefab->Path);
				scene.SetParent(created[i], root, false);
			}
		}

		for (size_t i = 1; i < created.size(); i++)
			registry.emplace<PrefabPart>(created[i], *ReadID(prefab->Entities[i], "ID"));
		registry.emplace<PrefabCopy>(root, prefab);
		return root;
	}

	entt::entity AddPrefab(Scene& scene, const std::string& path)
	{
		const auto prefab = Assets::GetPrefab(path);
		return prefab->IsMissing ? entt::null : CreateCopy(scene, prefab, UUID::Create());
	}
```

This has the same three passes as `LoadScene()`. The map in the context has the IDs *of the prefab file*, so a reference between two parts finds the right one in each copy.

**`PrefabPart` comes last.** If it came first, `SetParent()` would refuse to attach the parts, because they are not in the copy yet.

**A missing file** gives a root without parts. The place is kept, and you will see it in the object list with the path as its name.

**Continue `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```cpp
	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
	{
		const entt::entity root = scene.GetPrefabRoot(entity);
		return root != entt::null ? scene.GetRegistry().get<PrefabCopy>(root).Source->Path : "";
	}

	bool IsPrefabMissing(const Scene& scene, entt::entity entity)
	{
		const auto* copy = scene.GetRegistry().try_get<PrefabCopy>(entity);
		return copy && copy->Source->IsMissing;
	}

	bool IsPrefabMaterial(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material)
	{
		const entt::entity root = scene.GetPrefabRoot(entity);
		if (root == entt::null || !Assets::FindID(material).empty()) return false;
		const auto& materials = scene.GetRegistry().get<PrefabCopy>(root).Source->Materials;
		return std::find(materials.begin(), materials.end(), material) != materials.end();
	}
}
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/ComponentFile.cpp
     src/VizEngine/Core/UUID.cpp
     src/VizEngine/Core/SceneFile.cpp
+    src/VizEngine/Core/Prefab.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
     src/VizEngine/Core/SceneFile.h
+    src/VizEngine/Core/Prefab.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/ComponentFile.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneFile.h"
+#include "VizEngine/Core/Prefab.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Input.h"
```

---

## Step 4: What Is Different?

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 	// False if the file is missing or makes no sense. The log says why
 	bool ReadPrefab(const std::filesystem::path& file, Prefab& prefab);

+	// The root of a copy as an entry of a scene file: only what is different from the prefab (Chapter 60)
+	void WriteDifferences(json& entry, entt::registry& registry, entt::entity root, const Prefab& prefab, FileContext& context);
+	void ReadDifferences(const json& entry, entt::registry& registry, entt::entity root, const FileContext& context);
+
 	// The parts of a scene file that a prefab file has too (Chapter 60)
 	std::vector<entt::entity> CollectSaved(const Scene& scene, entt::entity entity);  // With everything below it
 	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context);
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 		void operator()(std::shared_ptr<Mesh>* value) const
 		{
 			if (Entry.is_string()) *value = Assets::GetMesh(Entry.get<std::string>());
+			else if (Entry.is_null()) *value = nullptr;  // None, although the prefab has one (Chapter 60)
 			else Warn("the ID of a mesh");
 		}

...
 		void operator()(std::shared_ptr<Sky>* value) const
 		{
 			if (Entry.is_string()) *value = Assets::GetSky(Entry.get<std::string>());
+			else if (Entry.is_null()) *value = nullptr;
 			else Warn("the ID of a sky");
 		}

...
 			const auto id = Entry.is_string() ? UUID::FromText(Entry.get<std::string>()) : std::nullopt;
 			const auto target = id ? Context.Entities.find(*id) : Context.Entities.end();
 			if (target != Context.Entities.end()) *value = target->second;
+			else if (Entry.is_null()) *value = entt::null;
 			else Warn("the ID of an entity in this scene");
 		}
 	};
...
 				static std::set<std::string> s_Warned;  // Once per name, a scene can have thousands
 				if (s_Warned.insert(name).second)
 					VP_CORE_WARN("Nobody has registered the component \"{}\". It has no effect, but it is kept", name);
-				registry.get_or_emplace<UnknownComponents>(entity).Texts[name] = object.dump();
+
+				// Like every component: what is not in the text keeps its value (Chapter 60)
+				std::string& text = registry.get_or_emplace<UnknownComponents>(entity).Texts[name];
+				json merged = text.empty() ? json() : json::parse(text);
+				if (merged.is_object() && object.is_object())
+					merged.update(object);
+				else
+					merged = object;
+				text = merged.dump();
 				continue;
 			}
 			if (!type->Saved || !object.is_object())
...
 					std::visit(FieldReader{ field, *entry, context }, field.Get(component));
 			}
 		}
+	}
+
+	// =========================================================================
+	// The root of a copy (Chapter 60)
+	// =========================================================================
+
+	void WriteDifferences(json& entry, entt::registry& registry, entt::entity root, const Prefab& prefab, FileContext& context)
+	{
+		ComponentRegistry::WarnAboutUnknown(registry, root);
+		json components = json::object(), added = json::object(), removed = json::array();
+
+		// While we compare, a material of the prefab has the number that it has there
+		std::vector<std::shared_ptr<Material>> prefabMaterials = prefab.Materials;
+
+		for (const ComponentType& type : ComponentRegistry::GetAll())
+		{
+			if (!type.Saved) continue;
+			const auto inFile = prefab.Root.find(type.Name);
+			if (!type.Has(registry, root))
+			{
+				if (inFile != prefab.Root.end()) removed.push_back(type.Name);
+				continue;
+			}
+
+			json object = json::object();
+			void* component = type.Find(registry, root);
+			for (const ComponentField& field : type.Fields)
+			{
+				const FieldValue value = field.Get(component);
+				if (inFile != prefab.Root.end() && !field.Hidden)  // Hidden fields always belong to the copy
+				{
+					json mine = json::object();
+					std::swap(context.Materials, prefabMaterials);
+					std::visit(FieldWriter{ field, mine, registry, context }, value);
+					std::swap(context.Materials, prefabMaterials);
+
+					// A reference to an entity of the prefab has another ID in each copy
+					json file = inFile->value(field.Name, json());
+					if (std::holds_alternative<entt::entity*>(value) && file.is_string())
+					{
+						const UUID id = *UUID::FromText(file.get<std::string>());
+						file = (id == prefab.RootID ? context.IDs[root] : UUID::Combine(context.IDs[root], id)).ToText();
+					}
+					if (mine.value(field.Name, json()) == file) continue;
+					object[field.Name] = nullptr;  // Stays if there is nothing to write, such as no sky
+				}
+				std::visit(FieldWriter{ field, object, registry, context }, value);
+			}
+
+			if (inFile == prefab.Root.end())
+				added[type.Name] = object;
+			else if (!object.empty())
+				components[type.Name] = object;
+		}
+
+		// Nobody can change these, so they differ only if the scene file said so
+		if (const auto* unknown = registry.try_get<UnknownComponents>(root))
+		{
+			for (const auto& [name, text] : unknown->Texts)
+			{
+				const json object = json::parse(text);
+				const auto inFile = prefab.Root.find(name);
+				if (inFile == prefab.Root.end())
+					added[name] = object;
+				else if (object != *inFile)
+					components[name] = object;
+			}
+		}
+		for (const auto& [name, object] : prefab.Root.items())
+		{
+			const auto* unknown = registry.try_get<UnknownComponents>(root);
+			if (!ComponentRegistry::Find(name) && !(unknown && unknown->Texts.contains(name)))
+				removed.push_back(name);
+		}
+
+		entry["Components"] = std::move(components);
+		if (!added.empty()) entry["Added"] = std::move(added);
+		if (!removed.empty()) entry["Removed"] = std::move(removed);
+	}
+
+	void ReadDifferences(const json& entry, entt::registry& registry, entt::entity root, const FileContext& context)
+	{
+		auto has = [&](const std::string& name)
+		{
+			if (const ComponentType* type = ComponentRegistry::Find(name)) return type->Has(registry, root);
+			const auto* unknown = registry.try_get<UnknownComponents>(root);
+			return unknown && unknown->Texts.contains(name);
+		};
+
+		if (const auto removed = entry.find("Removed"); removed != entry.end() && removed->is_array())
+		{
+			for (const json& name : *removed)
+			{
+				// Without a Transform, the parts would have no parent
+				if (!name.is_string() || name == "Transform" || !has(name.get<std::string>())) continue;
+
+				if (const ComponentType* type = ComponentRegistry::Find(name.get<std::string>()))
+					type->Remove(registry, root);
+				else
+					registry.get<UnknownComponents>(root).Texts.erase(name.get<std::string>());
+			}
+		}
+
+		// If somebody has taken a component out of the prefab file, a different value must not bring it back
+		if (const auto components = entry.find("Components"); components != entry.end() && components->is_object())
+		{
+			json existing = json::object();
+			for (const auto& [name, object] : components->items())
+			{
+				if (has(name)) existing[name] = object;
+			}
+			ReadComponents(existing, registry, root, context);
+		}
+		if (const auto added = entry.find("Added"); added != entry.end() && added->is_object())
+			ReadComponents(*added, registry, root, context);
 	}

 	// =========================================================================
```

There are a few traps in this function:

**References.** The root could have a **LookAt** that points to its own bulb. In the prefab, that is the ID of the prefab file. In the copy, it is the computed one. We translate before we compare, or every copy would have a "different" target.

**Materials** without a file are numbers in the list of a file. Number 0 in the prefab and number 0 in the scene are two different materials. While we compare, the context has the list of the prefab. Then the same number means the same material. After that, we write the difference with the list of the scene.

**Nothing** is also a value. The prefab has a target, and you set it to **None** in one copy. The writer leaves out an empty reference, so the file would say nothing, and the target would come back. So we write `null`, and the readers for references, meshes and skies understand it.

**Hidden fields** are always written. They belong to this copy, like its place.

**`ReadDifferences()`** goes through the three lists in the order removed, changed, added. A change of a component that the prefab no longer has is left out.

**Unknown components.** `ReadComponents()` used to replace the whole text of a component that it does not know. Now it merges, as it always did for the others: what is not in the text keeps its value.

---

## Step 5: The Link

Everything is ready, and the scene file needs only a few lines:

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 #include "SceneFile.h"
+#include "Assets.h"
 #include "Components.h"
 #include "JsonFiles.h"
 #include "Paths.h"
...

 namespace VizEngine
 {
-	// Goes up when an old file can no longer be read as it is
-	static constexpr int s_Version = 1;
+	// Goes up when an older engine would read a new file in the wrong way. 2: links to prefabs (Chapter 60)
+	static constexpr int s_Version = 2;

 	// The entity and everything below it, as in the object list. A parent comes before its children
 	static void Collect(const Scene& scene, entt::entity entity, std::vector<entt::entity>& saved)
...
 		json entities = json::array();
 		for (entt::entity entity : saved)
 		{
+			if (registry.all_of<PrefabPart>(entity)) continue;  // The link stands for it (Chapter 60)
+
 			json entry;
 			entry["ID"] = scene.GetID(entity).ToText();
 			if (const auto parent = context.IDs.find(scene.GetParent(entity)); parent != context.IDs.end())
 				entry["Parent"] = parent->second.ToText();
-			entry["Components"] = WriteComponents(registry, entity, context);
+
+			if (const auto* copy = registry.try_get<PrefabCopy>(entity))
+			{
+				entry["Prefab"] = copy->Source->Path;
+				WriteDifferences(entry, registry, entity, *copy->Source, context);
+			}
+			else
+				entry["Components"] = WriteComponents(registry, entity, context);
 			entities.push_back(std::move(entry));
 		}

...
 		std::vector<entt::entity> saved;
 		for (entt::entity root : scene.GetRoots())
 			Collect(scene, root, saved);
+
+		// Its parts are not there, so references to them would get lost (Chapter 60)
+		for (entt::entity entity : saved)
+		{
+			const auto* copy = registry.try_get<PrefabCopy>(entity);
+			if (!copy || !copy->Source->IsMissing) continue;
+			VP_CORE_ERROR("The scene is not saved, because {} is missing. Repair it and load the scene again, or delete the copy", copy->Source->Path);
+			return false;
+		}

 		json root;
 		root["Version"] = s_Version;
...
 				VP_CORE_WARN("{}: \"ID\" of an entity is missing, wrong or used twice. It gets a new one", name);
 				id = UUID::Create();
 			}
-			created.push_back(context.Entities[*id] = scene.CreateWithID(*id));
+
+			const auto link = entry.find("Prefab");
+			if (link == entry.end() || !link->is_string())
+			{
+				created.push_back(context.Entities[*id] = scene.CreateWithID(*id));
+				continue;
+			}
+
+			// The whole copy, because the scene can point to what is inside (Chapter 60)
+			created.push_back(CreateCopy(scene, Assets::GetPrefab(link->get<std::string>()), *id));
+			for (entt::entity part : CollectSaved(scene, created.back()))
+				context.Entities[scene.GetID(part)] = part;
 		}

 		for (size_t i = 0; i < created.size(); i++)
 		{
 			const json& entry = root["Entities"][i];
-			if (const auto components = entry.find("Components"); components != entry.end() && components->is_object())
+			if (registry.all_of<PrefabCopy>(created[i]))
+				ReadDifferences(entry, registry, created[i], context);
+			else if (const auto components = entry.find("Components"); components != entry.end() && components->is_object())
 				ReadComponents(*components, registry, created[i], context);
 		}

```

**Update `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```diff
 // VizEngine/src/VizEngine/Core/SceneFile.h
 // Chapter 59: Scene Files — a whole scene as one JSON file.
+// Chapter 60: Prefabs — copies of a prefab are links, and a scene with a missing one is not saved.

 #pragma once

...
 	/**
 	 * Write all entities except those that are Transient or below one. The scene is saved as it is now.
 	 * Files of materials are not written, see Assets::SaveMaterial().
+	 * A copy of a prefab is saved as a link with the values of its root (Chapter 60). Changes of the entities
+	 * inside are lost. If the prefab file is missing, nothing is saved, because something would get lost.
 	 * @return False if that is not possible. Then the old file is unchanged
 	 */
 	VizEngine_API bool SaveScene(const std::filesystem::path& file, Scene& scene);
```

**In the first pass, the whole copy is created**, and all its parts go into the map. When the duck is read in the second pass, the lamp is already there under its computed ID.

**Version 2.** An engine from **Chapter 59** does not know links. It would load a scene without lamps, and the next click on **Save Scene** would make that permanent. With the new number, it refuses the file. We can still read version 1, because nothing in it has another meaning now.

**A missing prefab stops the saving.** In **Chapter 59**, we promised that nothing gets lost. But if `lamp.prefab` is not there, the lamp has no parts, and the target of the duck is empty. Saving would write that down. It is better to refuse, and to say why.

The test for broken files has a file with version 2. That is no longer a version from the future:

**Update `Tests/src/SceneFileTests.cpp`:**

```diff
 	const entt::entity entity = Add("Still here");
 	CHECK_FALSE(LoadScene(File, TestScene));  // There is no file yet
 	for (const char* text : { "", "{ \"Version\": 1, \"Entities\": [", "[]", "{}", "{ \"Version\": 1, \"Entities\": 5 }",
-		"{ \"Entities\": [] }", "{ \"Version\": 2, \"Entities\": [] }" })
+		"{ \"Entities\": [] }", "{ \"Version\": 3, \"Entities\": [] }" })
 	{
 		CAPTURE(text);
 		CHECK_FALSE(Load(text));
```

---

## Step 6: Duplicate and Unpack

If you duplicate a copy, you expect another copy. It needs the link, and its parts need the IDs that fit to the new root:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 53: Systems Architecture — parents and children, and the system for world transforms.
 // Chapter 58: Component Registry — Duplicate.
 // Chapter 59: Scene Files — entities have an ID and an order, and the scene knows its camera.
-// Chapter 60: Prefabs — GetPrefabRoot.
+// Chapter 60: Prefabs — GetPrefabRoot, and Duplicate copies the link.

 #pragma once

...

         // Copy an entity and everything below it (Chapter 58). The copy has the same parent and place,
         // and uses the same meshes and materials. A reference to an entity inside the branch
-        // points to the copy of that entity (Chapter 59). Returns entt::null if the entity is already gone
+        // points to the copy of that entity (Chapter 59). A copy of a prefab stays one, but a single part
+        // of it becomes an entity of the scene (Chapter 60). Returns entt::null if the entity is already gone
         entt::entity Duplicate(entt::entity entity);

         // Remove an entity and everything below it (Chapter 53). Does nothing if it is already gone
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
         for (entt::entity original : GetBranch(entity))
         {
             ComponentRegistry::WarnAboutUnknown(m_Registry, original);
+            // A part of a copied prefab has the ID that fits the new root (Chapter 60).
+            // Parents come first, so the root is ready
+            UUID id = UUID::Create();
+            const auto* part = m_Registry.try_get<PrefabPart>(original);
+            const auto prefabRoot = copies.find(GetPrefabRoot(original));
+            const bool isPart = part && prefabRoot != copies.end();
+            if (isPart)
+                id = UUID::Combine(GetID(prefabRoot->second), part->InFile);

-            const entt::entity copy = CreateWithID(UUID::Create());
+            const entt::entity copy = CreateWithID(id);
             for (const ComponentType& type : ComponentRegistry::GetAll())
             {
                 if (type.Has(m_Registry, original))
...
             if (parent != entt::null)
                 SetParent(copy, parentCopy != copies.end() ? parentCopy->second : parent, false);
             copies[original] = copy;
+
+            // After SetParent(), which does not let a part go to another copy
+            if (isPart)
+                m_Registry.emplace<PrefabPart>(copy, PrefabPart(m_Registry.get<PrefabPart>(original)));
+            if (m_Registry.all_of<PrefabCopy>(original))
+                m_Registry.emplace<PrefabCopy>(copy, PrefabCopy(m_Registry.get<PrefabCopy>(original)));
         }

         // Now every copy exists, so references inside the branch can move to them (Chapter 59)
```

If you duplicate only the bulb, the new one cannot be a part, because the prefab has only one bulb. It becomes an entity of the scene, below the same pivot.

Sometimes you want a lamp that is really different. Then you cut the link:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 	 */
 	VizEngine_API entt::entity AddPrefab(Scene& scene, const std::string& path);

+	/**
+	 * Cut the link: from now on the scene file contains the whole branch. The entities keep their IDs.
+	 * @param root The root of a copy
+	 */
+	VizEngine_API void UnpackPrefab(Scene& scene, entt::entity root);
+
 	/** The file that the entity comes from. Empty for an entity of the scene. */
 	VizEngine_API std::string GetPrefabPath(const Scene& scene, entt::entity entity);

```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return prefab->IsMissing ? entt::null : CreateCopy(scene, prefab, UUID::Create());
 	}

+	void UnpackPrefab(Scene& scene, entt::entity root)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		if (!registry.valid(root) || !registry.all_of<PrefabCopy>(root)) return;
+
+		// Materials without a file belong to the prefab and all its copies, so this branch needs its own
+		MaterialMap materials;
+		for (const auto& material : registry.get<PrefabCopy>(root).Source->Materials)
+			materials[material] = std::make_shared<Material>(*material);
+
+		std::vector<entt::entity> parts;
+		for (entt::entity part : registry.view<PrefabPart>())
+		{
+			if (scene.GetPrefabRoot(part) == root) parts.push_back(part);
+		}
+		for (entt::entity part : parts)
+		{
+			ReplaceMaterials(registry, part, materials);
+			registry.remove<PrefabPart>(part);
+		}
+		ReplaceMaterials(registry, root, materials);
+		registry.remove<PrefabCopy>(root);
+	}
+
 	std::string GetPrefabPath(const Scene& scene, entt::entity entity)
 	{
 		const entt::entity root = scene.GetPrefabRoot(entity);
```

**The IDs stay**, so the duck still looks at its lamp. **The materials** become copies. Otherwise a new color for the unpacked lamp would also change all the others.

One thing is left. In the inspector, you can remove a **Transform**. Then the entity loses its place in the hierarchy (**Chapter 53**), and the parts would fall out of their copy:

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
 			}

 			// After the fields, because component points to nothing from here on
-			if (type.Removable && uiManager.Button("Remove"))
+			// A copy of a prefab needs its hierarchy, and that needs each Transform (Chapter 60)
+			const bool isNeeded = type.Name == "Transform" && registry.any_of<PrefabCopy, PrefabPart>(entity);
+			if (type.Removable && !isNeeded && uiManager.Button("Remove"))
 				type.Remove(registry, entity);
 			uiManager.EndSection();
 		}
```

**Update `VizEngine/src/VizEngine/GUI/Inspector.h`:**

```diff
 // VizEngine/src/VizEngine/GUI/Inspector.h
 // Chapter 58: Component Registry — shows and edits any component that is registered.
 // Chapter 59: Scene Files — a list for a field that points to another entity.
+// Chapter 60: Prefabs — a Transform inside a copy cannot be removed.

 #pragma once

```

---

## Step 7: The Sandbox

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		}
 		uiManager.Separator();

+		// Copies of a prefab (Chapter 60). The button above, at the selected object, uses the same path
+		uiManager.InputText("Prefab", m_PrefabPath);
+		if (uiManager.Button("Add Prefab"))
+		{
+			const entt::entity copy = VizEngine::AddPrefab(m_Scene, m_PrefabPath);
+			if (copy != entt::null)
+			{
+				m_SelectedObject = copy;
+				if (auto* transform = registry.try_get<VizEngine::Transform>(copy))
+					transform->Position = glm::vec3(0.0f, 0.0f, -7.0f);
+			}
+		}
+		uiManager.Separator();
+
 		uiManager.Text("Outline of the selected object (F5)");
 		uiManager.Checkbox("Enable Outlines", &m_EnableOutlines);
 		uiManager.ColorEdit4("Outline Color", &m_OutlineColor.x);
...
 	{
 		const auto* name = m_Scene.GetRegistry().try_get<VizEngine::Name>(entity);
 		// ImGui does not show what follows ##. It makes the labels of two entities with the same name different (Chapter 58)
-		const std::string label = std::string(depth * 4, ' ') + (name ? name->Value : "(no name)")
+		const bool isCopy = m_Scene.GetRegistry().all_of<VizEngine::PrefabCopy>(entity);  // Chapter 60
+		const std::string label = std::string(depth * 4, ' ') + (name ? name->Value : "(no name)") + (isCopy ? " [prefab]" : "")
 			+ "##" + std::to_string(entt::to_integral(entity));
 		if (uiManager.Selectable(label.c_str(), entity == m_SelectedObject))
 			m_SelectedObject = entity;
...
 			m_Scene.SetParent(entity, parents[current]);
 	}

+	// Where the entity comes from, if not from the scene file (Chapter 60)
+	void DrawPrefab(VizEngine::UIManager& uiManager, entt::entity entity)
+	{
+		const std::string path = VizEngine::GetPrefabPath(m_Scene, entity);
+		if (path.empty())
+		{
+			// The normal maps are missing in the materials while they are off
+			if (m_EnableNormalMaps && uiManager.Button("Save as Prefab"))
+				VizEngine::SaveAsPrefab(m_Scene, entity, m_PrefabPath);
+			return;
+		}
+
+		uiManager.Text("From %s", Shorten(path).c_str());
+		if (m_Scene.GetPrefabRoot(entity) != entity)
+			uiManager.Text("Changes here are lost when the scene is loaded");
+		else if (uiManager.Button("Unpack"))
+			VizEngine::UnpackPrefab(m_Scene, entity);
+	}
+
 	// The inspector of the engine shows the components. What only the Sandbox knows is around it (Chapter 58)
 	void DrawSelectedObject(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
...
 		const bool isCamera = entity == m_Scene.GetActiveCamera();

 		uiManager.Text("Selected: %s", registry.get<VizEngine::Name>(entity).Value.c_str());
+		DrawPrefab(uiManager, entity);

 		if (registry.all_of<VizEngine::CameraLens>(entity) && !isCamera && uiManager.Button("Look Through This Camera"))
 			m_Scene.SetActiveCamera(entity);
...

 		std::string id = VizEngine::Assets::FindID(surface);
 		uiManager.Text("Objects with this material: %d", users);
+		if (VizEngine::IsPrefabMaterial(m_Scene, entity, surface))  // Chapter 60
+			uiManager.Text("It belongs to the prefab. Changes are lost");

 		// A copy or a file would lose its normal map now
 		if (!m_EnableNormalMaps) return;
...
 	{
 		SetupInstancingDemo();
 		UpdateSmallLights();
+
+		// A pink cube shows where the file of a prefab is missing (Chapter 60)
+		std::vector<entt::entity> missing;
+		for (entt::entity copy : m_Scene.GetRegistry().view<VizEngine::PrefabCopy>())
+		{
+			if (VizEngine::IsPrefabMissing(m_Scene, copy)) missing.push_back(copy);
+		}
+		for (entt::entity copy : missing)
+		{
+			const entt::entity cube = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Missing");
+			m_Scene.GetRegistry().get<VizEngine::MeshRenderer>(cube).Surface->BaseColor = glm::vec4(1.0f, 0.0f, 1.0f, 1.0f);
+			m_Scene.GetRegistry().emplace<VizEngine::Transient>(cube);
+			m_Scene.SetParent(cube, copy, false);
+		}
 	}

 	// Chapter 46: many small lights spread over the ground in a spiral
...
 	// Runtime state
 	float m_AnimationSpeed = 1.0f;  // Factor for the time of all systems
 	entt::entity m_SelectedObject = entt::null;
+	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique

 	// Engine stats
```

**The pink cube** is `Transient`, so it can never get into a file. It is made here and not in the engine, because it is something that only an application with a window needs. The tests run without OpenGL.

**The warning at a part** is always there. The program cannot know if you have changed something, because Hover changes the lamp all the time.

### The lamp moves into a file

Build and start the program. Then:

1. In **Scene Controls**, set **Animation Speed** to 0. In **Scene**, press **Load Scene**, so that the lamp is at its start.
2. In **Scene Objects**, select **Lamp Pivot**, and press **Save as Prefab**. The path is the one in the field **Prefab** further down, `assets/prefabs/lamp.prefab`.
3. The object list now shows **Lamp Pivot [prefab]**.
4. Press **Save Scene**.

![The object list with Lamp Pivot marked as a prefab. Its part Lamp is selected, and the panel says that changes are lost when the scene is loaded](../images/60-panel.png)

Open `sandbox.scene`. The entry of the lamp is as short as in the introduction. Then look for `Target` in the entry of the duck. It has a new ID, which is nowhere else in the file.

### Houses

*Prefab* comes from houses, so let us put some behind the scene. Each house is one file: a cube for the body, and walls, doors and windows from a glTF model in front of it. `house_brick.prefab` has 33 entities. The scene file needs one entry with a position.

The parts are from two models on Poly Haven, and all of this is only decoration again. Without the models, the houses are pink. If you do not want them, skip this section, or build a house of your own from cubes and save it as a prefab.

Download these two as in **Chapter 56b**, with **1K** and **glTF**, and unpack each one into a folder with its name in `Sandbox/assets/polyhaven/`:

- [modular_factory_facade](https://polyhaven.com/a/modular_factory_facade)
- [modular_urban_apartments_facade](https://polyhaven.com/a/modular_urban_apartments_facade)

The materials and the prefabs are ours. `curl` downloads each file in the braces and puts its name in place of `#1`:

```bash
# Windows
curl.exe -L --create-dirs -o "Sandbox/assets/materials/#1.material" "https://github.com/altpsyche/vis-psyche/raw/c14966881439728c77714b684ec4c30a3dde2a0d/VizEngine/assets/materials/{facade_brick,plaster_cream,plaster_green,plaster_ochre,roof,trim,window_dark,window_dim,window_warm,window_white}.material"
curl.exe -L --create-dirs -o "Sandbox/assets/prefabs/#1.prefab" "https://github.com/altpsyche/vis-psyche/raw/c14966881439728c77714b684ec4c30a3dde2a0d/VizEngine/assets/prefabs/{house_brick,house_cream,house_green,house_ochre}.prefab"

# Linux
curl -L --create-dirs -o "Sandbox/assets/materials/#1.material" "https://github.com/altpsyche/vis-psyche/raw/c14966881439728c77714b684ec4c30a3dde2a0d/VizEngine/assets/materials/{facade_brick,plaster_cream,plaster_green,plaster_ochre,roof,trim,window_dark,window_dim,window_warm,window_white}.material"
curl -L --create-dirs -o "Sandbox/assets/prefabs/#1.prefab" "https://github.com/altpsyche/vis-psyche/raw/c14966881439728c77714b684ec4c30a3dde2a0d/VizEngine/assets/prefabs/{house_brick,house_cream,house_green,house_ochre}.prefab"
```

Start the program, and press **Load Scene** with an **Animation Speed** of 0. Write the path of the first house into the field **Prefab**, press **Add Prefab**, and set **Position** and the second number of **Rotation**. Then do the same with the others:

| Prefab | Position | Rotation |
|---|---|---|
| `assets/prefabs/house_brick.prefab` | 9, -1, 14 | 0, 180, 0 |
| `assets/prefabs/house_green.prefab` | 19.5, -1, 14 | 0, 180, 0 |
| `assets/prefabs/house_ochre.prefab` | -9, -1, 14 | 0, 180, 0 |
| `assets/prefabs/house_cream.prefab` | -19.5, -1, 14 | 0, 180, 0 |

The houses hide the low sun, and we would see only their dark side. So select **Environment**, and set **Hour** to 16.3 and **North** to -58. Now the sun shines from the side of the camera. Press **Save Scene**.

![The objects on the terrace in warm sunlight. Behind them stand a brick house and an ochre house, with the sea between them](../images/60-houses.png)

### Our files

If you want exactly our scene, download it with its lamp. They belong together, because the IDs do:

```bash
# Windows
curl.exe -L --create-dirs -o Sandbox\assets\prefabs\lamp.prefab https://github.com/altpsyche/vis-psyche/raw/c14966881439728c77714b684ec4c30a3dde2a0d/VizEngine/assets/prefabs/lamp.prefab
curl.exe -L -o Sandbox\assets\scenes\sandbox.scene https://github.com/altpsyche/vis-psyche/raw/e3dca3485b205cbcb9cadde6212e42bc50d2010f/Sandbox/assets/scenes/sandbox.scene

# Linux
curl -L --create-dirs -o Sandbox/assets/prefabs/lamp.prefab https://github.com/altpsyche/vis-psyche/raw/c14966881439728c77714b684ec4c30a3dde2a0d/VizEngine/assets/prefabs/lamp.prefab
curl -L -o Sandbox/assets/scenes/sandbox.scene https://github.com/altpsyche/vis-psyche/raw/e3dca3485b205cbcb9cadde6212e42bc50d2010f/Sandbox/assets/scenes/sandbox.scene
```

---

## Step 8: Tests

**Update `Tests/CMakeLists.txt`:**

```diff
     src/ComponentRegistryTests.cpp
     src/SkyAtmosphereTests.cpp
     src/SceneFileTests.cpp
+    src/PrefabTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

**Create `Tests/src/PrefabTests.cpp`:**

```cpp
// Tests/src/PrefabTests.cpp
// Chapter 60: Prefabs — copies stay linked to their file and keep what is their own.
// Meshes need OpenGL, so the prefabs here have none.

#include <doctest.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/Scene.h>
#include <VizEngine/Core/SceneFile.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <set>
#include <string>

namespace fs = std::filesystem;
using namespace VizEngine;

struct PrefabTestPointer { entt::entity Target = entt::null; };
struct PrefabTestCounter { int Limit = 5; int Count = 0; };

// A lamp: Pivot(Bulb()), where the bulb points to the pivot. An absolute path works as the path of an asset too
struct PrefabFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsychePrefabTests";
	fs::path SceneFile = Folder / "test.scene";
	std::string Path = Paths::ToUtf8(Folder / "lamp.prefab");
	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();
	entt::entity Pivot, Bulb;

	PrefabFixture()
	{
		static const bool s_Once = []
		{
			ComponentRegistry::Register<PrefabTestPointer>("PrefabTestPointer").Field("Target", &PrefabTestPointer::Target);
			ComponentRegistry::Register<PrefabTestCounter>("PrefabTestCounter")
				.Field("Limit", &PrefabTestCounter::Limit).Hidden("Count", &PrefabTestCounter::Count);
			return true;
		}();
		(void)s_Once;
		fs::remove_all(Folder);
		Pivot = Add("Pivot");
		Bulb = Add("Bulb", Pivot);
		Registry.get<Transform>(Pivot).Position = glm::vec3(1.0f, 2.0f, 3.0f);
		Registry.get<Transform>(Pivot).Rotation = glm::vec3(0.0f, 0.08f, 0.0f);
		Registry.emplace<PrefabTestCounter>(Pivot, 5, 3);
		Registry.emplace<PointLight>(Bulb);
		Registry.emplace<PrefabTestPointer>(Bulb, Pivot);
	}
	~PrefabFixture()
	{
		Assets::Clear();
		fs::remove_all(Folder);
	}

	entt::entity Add(const std::string& name, entt::entity parent = entt::null)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity);
		TestScene.SetParent(entity, parent, false);
		return entity;
	}

	entt::entity Find(const std::string& name)
	{
		for (auto [entity, other] : Registry.view<Name>().each())
			if (other.Value == name) return entity;
		return entt::null;
	}

	entt::entity Child(entt::entity entity) { return TestScene.GetChildren(entity).at(0); }

	static std::string Read(const fs::path& file)
	{
		std::ifstream stream(file);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	static void Replace(const fs::path& file, const std::string& from, const std::string& to)
	{
		std::string text = Read(file);
		REQUIRE(text.find(from) != std::string::npos);
		text.replace(text.find(from), from.size(), to);
		std::ofstream(file) << text;
	}
	bool Has(const std::string& text) const { return Read(SceneFile).find(text) != std::string::npos; }

	// The first copy in the scene file
	std::string Link() const
	{
		const std::string text = Read(SceneFile);
		const size_t begin = text.find("\"Prefab\"");
		return text.substr(begin, text.find("\"ID\"", begin) - begin);
	}

	void SaveAndLoad()
	{
		REQUIRE(SaveScene(SceneFile, TestScene));
		REQUIRE(LoadScene(SceneFile, TestScene));
	}
};

TEST_CASE("The ID of a part is always the same and never used twice")
{
	const UUID copy = *UUID::FromText("f47ac10b-58cc-4372-a567-0e02b2c3d479");
	const UUID part = *UUID::FromText("0a81099b-5c0f-441d-8542-256f43c00a85");
	CHECK(UUID::Combine(copy, part).ToText() == "a684e91b-3ccd-84b1-9d33-9a2379426b52");  // Files contain it
	CHECK(UUID::Combine(copy, UUID::Combine(copy, part)) != part);

	std::set<UUID> ids;
	for (uint64_t a = 0; a < 200; a++)
		for (uint64_t b = 0; b < 200; b++)
			ids.insert(UUID::Combine({ 0, a }, { 0, b }));
	CHECK(ids.size() == 200 * 200);
}
```

The first test contains an ID as text. If somebody improves `Combine()` one day, all references into copies break, in every scene that was ever saved. This line will stop them.

**Continue `Tests/src/PrefabTests.cpp`:**

```cpp
TEST_CASE_FIXTURE(PrefabFixture, "A branch becomes a copy of its own prefab")
{
	const UUID id = TestScene.GetID(Pivot);
	const UUID bulb = TestScene.GetID(Bulb);
	const entt::entity watcher = Add("Watcher");
	Registry.emplace<PrefabTestPointer>(watcher, Bulb);
	const entt::entity below = Add("Below", Bulb);
	Registry.get<Transform>(below).Position.x = 7.0f;
	Registry.emplace<Transient>(Add("Generated", Pivot));
	TestScene.SetParent(below, entt::null, false);

	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	CHECK(TestScene.GetID(Pivot) == id);
	CHECK(TestScene.GetID(Bulb) == UUID::Combine(id, bulb));
	CHECK(TestScene.GetPrefabRoot(Bulb) == Pivot);
	CHECK(GetPrefabPath(TestScene, Bulb) == GetPrefabPath(TestScene, Pivot));
	CHECK_FALSE(SaveAsPrefab(TestScene, watcher, Path));                          // The file exists
	CHECK_FALSE(SaveAsPrefab(TestScene, Pivot, Path + "2"));                      // Is a copy
	CHECK_FALSE(SaveAsPrefab(TestScene, Bulb, Path + "2"));                       // Is a part
	CHECK(Read(Path).find("Generated") == std::string::npos);
	CHECK(Read(Path).find("\"Count\"") == std::string::npos);

	TestScene.SetParent(below, Bulb, false);  // An entity of the scene below a part
	for (int i = 0; i < 2; i++)
	{
		SaveAndLoad();
		CHECK_FALSE(Has("Bulb"));
		// 0.08 is not the same after its first way through degrees, but from then on it is
		CHECK((Link().find("Rotation") == std::string::npos || i == 0));
		CHECK_FALSE(Has("Limit"));
		CHECK(Has("\"Count\": 3"));
		Pivot = Find("Pivot");
		Bulb = Find("Bulb");
		CHECK(TestScene.GetID(Bulb) == UUID::Combine(id, bulb));
		CHECK(Registry.get<PrefabTestPointer>(Find("Watcher")).Target == Bulb);
		CHECK(Registry.get<PrefabTestPointer>(Bulb).Target == Pivot);
		CHECK(TestScene.GetParent(Find("Below")) == Bulb);
		CHECK(Registry.get<Transform>(Find("Below")).Position.x == 7.0f);
		CHECK(TestScene.GetPrefabRoot(Find("Below")) == entt::entity(entt::null));
		CHECK(Registry.get<Transform>(Pivot).Position == glm::vec3(1.0f, 2.0f, 3.0f));
	}
}

TEST_CASE_FIXTURE(PrefabFixture, "A change of the file reaches the copies, except for their own values")
{
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	const entt::entity other = AddPrefab(TestScene, Path);
	REQUIRE(other != entt::entity(entt::null));
	CHECK(Registry.get<Transform>(other).Position == glm::vec3(0.0f));
	CHECK(Registry.get<PrefabTestCounter>(other).Count == 0);
	Registry.get<Name>(other).Value = "Other";
	Registry.get<PrefabTestCounter>(other).Limit = 9;
	REQUIRE(SaveScene(SceneFile, TestScene));

	Replace(Path, "\"Limit\": 5", "\"Limit\": 6");
	Replace(Path, "\"Range\": 0", "\"Range\": 4");
	Assets::LoadPrefab(Path);
	REQUIRE(Assets::GetBrokenFiles().empty());
	REQUIRE(SaveScene(SceneFile, TestScene));  // Still compares with the old contents
	REQUIRE(LoadScene(SceneFile, TestScene));
	CHECK(Registry.get<PrefabTestCounter>(Find("Pivot")).Limit == 6);
	CHECK(Registry.get<PrefabTestCounter>(Find("Other")).Limit == 9);
	CHECK(Registry.get<PointLight>(Child(Find("Pivot"))).Range == 4.0f);
	CHECK(Registry.get<PointLight>(Child(Find("Other"))).Range == 4.0f);
}

TEST_CASE_FIXTURE(PrefabFixture, "Components of the root can be added and removed")
{
	Registry.emplace<PointLight>(Pivot);
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	Registry.remove<PointLight>(Pivot);
	Registry.emplace<CameraLens>(Pivot).FOV = 30.0f;
	TestScene.SetEnabled(Pivot, false);
	SaveAndLoad();
	Pivot = Find("Pivot");
	CHECK_FALSE(Registry.all_of<PointLight>(Pivot));
	CHECK_FALSE(TestScene.IsEnabled(Pivot));
	CHECK(Registry.get<CameraLens>(Pivot).FOV == 30.0f);

	// The hidden Count is in the scene. It must not bring back a component that the file has lost
	Replace(Path, "\"PrefabTestCounter\"", "\"Nobody\"");
	Assets::LoadPrefab(Path);
	REQUIRE(LoadScene(SceneFile, TestScene));
	CHECK_FALSE(Registry.all_of<PrefabTestCounter>(Find("Pivot")));
	SaveAndLoad();
	CHECK_FALSE(Has("Nobody"));  // Unknown, but the same as in the prefab
}

TEST_CASE_FIXTURE(PrefabFixture, "References of the root")
{
	const entt::entity watcher = Add("Watcher");
	Registry.emplace<PrefabTestPointer>(Pivot, Bulb);
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	SaveAndLoad();
	CHECK_FALSE(Has("Target"));  // Every copy points to its own bulb
	Pivot = Find("Pivot");
	CHECK(Registry.get<PrefabTestPointer>(Pivot).Target == Child(Pivot));

	Registry.get<PrefabTestPointer>(Pivot).Target = Find("Watcher");
	SaveAndLoad();
	CHECK(Registry.get<PrefabTestPointer>(Find("Pivot")).Target == Find("Watcher"));

	Registry.get<PrefabTestPointer>(Find("Pivot")).Target = entt::null;
	SaveAndLoad();
	CHECK(Has("\"Target\": null"));
	CHECK(Registry.get<PrefabTestPointer>(Find("Pivot")).Target == entt::entity(entt::null));
	(void)watcher;
}

TEST_CASE_FIXTURE(PrefabFixture, "An unknown component of the root")
{
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	Replace(Path, "\"Name\": {", "\"Door\": { \"Speed\": 1, \"Width\": 3 },\n\"Name\": {");
	Assets::LoadPrefab(Path);
	REQUIRE(SaveScene(SceneFile, TestScene));
	Replace(SceneFile, "\"Components\": {", "\"Components\": { \"Door\": { \"Speed\": 2 }, ");
	REQUIRE(LoadScene(SceneFile, TestScene));
	SaveAndLoad();
	const std::string text = Registry.get<UnknownComponents>(Find("Pivot")).Texts.at("Door");
	CHECK(text == "{\"Speed\":2,\"Width\":3}");
}

TEST_CASE_FIXTURE(PrefabFixture, "A part stays in its copy")
{
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	const entt::entity other = AddPrefab(TestScene, Path);
	CHECK_FALSE(TestScene.SetParent(Bulb, entt::null));
	CHECK_FALSE(TestScene.SetParent(Bulb, other));
	CHECK(TestScene.GetParent(Bulb) == Pivot);
	CHECK(TestScene.SetParent(Pivot, Add("Table")));  // The whole copy can move
}

TEST_CASE_FIXTURE(PrefabFixture, "Duplicate and Unpack")
{
	const UUID bulb = TestScene.GetID(Bulb);
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));

	const entt::entity copy = TestScene.Duplicate(Pivot);
	CHECK(TestScene.GetPrefabRoot(Child(copy)) == copy);
	CHECK(TestScene.GetID(Child(copy)) == UUID::Combine(TestScene.GetID(copy), bulb));
	CHECK(Registry.get<PrefabTestPointer>(Child(copy)).Target == copy);

	const entt::entity single = TestScene.Duplicate(Bulb);
	CHECK(TestScene.GetParent(single) == Pivot);
	CHECK(TestScene.GetPrefabRoot(single) == entt::entity(entt::null));

	Registry.get<Name>(copy).Value = "Copy";
	const UUID before = TestScene.GetID(Child(copy));
	UnpackPrefab(TestScene, copy);
	CHECK(TestScene.GetID(Child(copy)) == before);
	CHECK(TestScene.SetParent(Child(copy), entt::null));
	SaveAndLoad();
	CHECK(TestScene.Find(before) != entt::entity(entt::null));
	CHECK(GetPrefabPath(TestScene, Find("Copy")) == "");
	CHECK(TestScene.GetChildren(Find("Pivot")).size() == 2);
}

TEST_CASE_FIXTURE(PrefabFixture, "A missing or broken file")
{
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	REQUIRE(SaveScene(SceneFile, TestScene));
	const std::string good = Read(Path);
	const std::string scene = Read(SceneFile);
	const std::string id = "\"ID\": \"";
	const std::string first = good.substr(good.find(id), id.size() + 37);

	std::set<std::string> bad = { "", "{}", "{ \"Version\": 2, \"Entities\": [] }",
		"{ \"Version\": 2, \"Entities\": [ {} ] }", "{ \"Version\": 2, \"Entities\": [ 5 ] }",
		"{ \"Version\": 2, \"Entities\": [ {" + first + "}, {" + first + "} ] }",
		"{ \"Version\": 2, \"Entities\": [ {" + first + ", \"Prefab\": \"a\" } ] }" };
	for (const std::string& text : bad)
	{
		CAPTURE(text);
		std::ofstream(Path) << text;
		CHECK(Assets::LoadPrefab(Path) != nullptr);
		CHECK(Assets::GetBrokenFiles().size() == 1);
		CHECK(AddPrefab(TestScene, Path) == entt::entity(entt::null));

		REQUIRE(LoadScene(SceneFile, TestScene));
		const entt::entity copy = TestScene.GetRoots().at(0);
		CHECK(IsPrefabMissing(TestScene, copy));
		CHECK(Registry.all_of<Name, Transform>(copy));
		CHECK_FALSE(SaveScene(SceneFile, TestScene));
		CHECK(Read(SceneFile) == scene);
	}

	std::ofstream(Path) << good;
	Assets::LoadPrefab(Path);
	CHECK(Assets::GetBrokenFiles().empty());
	REQUIRE(LoadScene(SceneFile, TestScene));
	CHECK(SaveScene(SceneFile, TestScene));
	CHECK(Read(SceneFile) == scene);
}

TEST_CASE_FIXTURE(PrefabFixture, "Materials without a file")
{
	// MeshRenderer works without a mesh
	Registry.emplace<MeshRenderer>(Pivot).Surface->Roughness = 0.25f;
	Registry.emplace<MeshRenderer>(Bulb).Surface = Registry.get<MeshRenderer>(Pivot).Surface;
	Registry.emplace<MeshRenderer>(Add("Own")).Surface->Roughness = 0.75f;
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	const entt::entity other = AddPrefab(TestScene, Path);
	Registry.get<Name>(other).Value = "Other";
	CHECK(IsPrefabMaterial(TestScene, other, Registry.get<MeshRenderer>(other).Surface));
	CHECK(Registry.get<MeshRenderer>(other).Surface == Registry.get<MeshRenderer>(Pivot).Surface);
	CHECK(Registry.get<MeshRenderer>(Child(other)).Surface == Registry.get<MeshRenderer>(Bulb).Surface);

	Registry.get<MeshRenderer>(other).Surface = Registry.get<MeshRenderer>(Find("Own")).Surface;
	SaveAndLoad();
	CHECK(Registry.get<MeshRenderer>(Find("Other")).Surface == Registry.get<MeshRenderer>(Find("Own")).Surface);
	CHECK(Registry.get<MeshRenderer>(Find("Other")).Surface->Roughness == 0.75f);
	CHECK(Registry.get<MeshRenderer>(Find("Pivot")).Surface->Roughness == 0.25f);

	UnpackPrefab(TestScene, Find("Pivot"));
	CHECK(Registry.get<MeshRenderer>(Find("Pivot")).Surface != Registry.get<MeshRenderer>(Child(Find("Other"))).Surface);
	CHECK(Registry.get<MeshRenderer>(Find("Pivot")).Surface == Registry.get<MeshRenderer>(Child(Find("Pivot"))).Surface);
}

TEST_CASE_FIXTURE(PrefabFixture, "A scene of Chapter 59 still loads")
{
	REQUIRE(SaveScene(SceneFile, TestScene));
	Replace(SceneFile, "\"Version\": 2", "\"Version\": 1");
	REQUIRE(LoadScene(SceneFile, TestScene));
	CHECK(TestScene.GetParent(Find("Bulb")) == Find("Pivot"));
}

TEST_CASE_FIXTURE(PrefabFixture, "A saved file is noticed, also after RemoveUnused")
{
	REQUIRE(SaveAsPrefab(TestScene, Pivot, Path));
	REQUIRE(SaveScene(SceneFile, TestScene));
	Assets::RemoveUnused();  // The copy still uses the prefab
	const std::string first = "\"ID\": \"" + TestScene.GetID(Pivot).ToText() + "\"";
	Replace(Path, "\"Limit\": 5", "\"Limit\": 6");
	Assets::ReloadChanged();
	Assets::ReloadChanged();  // The second call sees that nobody writes any more
	REQUIRE(LoadScene(SceneFile, TestScene));
	CHECK(Registry.get<PrefabTestCounter>(Find("Pivot")).Limit == 6);

	std::ofstream(Path) << "broken";
	Assets::ReloadChanged();
	Assets::ReloadChanged();
	CHECK(Assets::GetBrokenFiles().size() == 1);
	REQUIRE(LoadScene(SceneFile, TestScene));  // The old contents stay
	CHECK(Registry.get<PrefabTestCounter>(Find("Pivot")).Limit == 6);
	CHECK(SaveScene(SceneFile, TestScene));

	// The file is gone, and comes back
	fs::rename(Path, Path + ".away");
	std::ofstream(Path + ".away") << "{ \"Version\": 2, \"Entities\": [ {" << first << "} ] }";
	Assets::LoadPrefab(Path);
	CHECK(AddPrefab(TestScene, Path) == entt::entity(entt::null));
	fs::rename(Path + ".away", Path);
	Assets::ReloadChanged();
	Assets::ReloadChanged();
	CHECK(Assets::GetBrokenFiles().empty());
	CHECK(AddPrefab(TestScene, Path) != entt::entity(entt::null));

	TestScene.Clear();
	Assets::RemoveUnused();
	CHECK(Assets::GetList().empty());
	CHECK(Assets::GetBrokenFiles().empty());
}
```

The `Count` in the fourth test shows why `Added` is a list of its own. Hidden fields are always in the scene file, so *every* copy has a difference there. Without the separate list, nobody could ever remove **Hover** from a prefab again.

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

### Check it

1. **Start again.** Everything is in its place, and the duck watches the lamp.
2. **Add copies.** Press **Add Prefab**, and move the new lamp with **Position**. Give it another **Speed** in **Spin**. Do this a few times, and press **Save Scene**.
3. **Change all of them.** Open `lamp.prefab` in an editor. Change `Diffuse` from `8.0, 5.2, 2.7` to `1.0, 4.0, 12.0`, and save. Press **Load Scene**. All lamps shine blue, and each one still has its own speed.
4. **Lose a change.** Select a **Lamp** below a copy, and change its **Range**. Press **Save Scene** and **Load Scene**. The old value is back.
5. **Take a part away.** Select a **Lamp**, and set its **Parent** to **None**. It stays where it is. Press **Unpack** at its **Lamp Pivot**, and try again.
6. **Lose the file.** Close the program, rename `lamp.prefab`, and start again. There are pink cubes instead of lamps, and the path is in red at the top of **Settings**. **Save Scene** writes an error into the log. Give the file its name back, wait a second, and press **Load Scene**.

![The scene in daylight without its lamp. A pink cube stands next to the bottle, and the Settings window shows the path of the file in red](../images/60-missing.png)

The pivot of our lamp is inside the golden sphere, and so is most of its pink cube. For the picture, we moved it to the front.

---

## What does it cost?

Measured with 1000 lamps in the scene, as copies and after **Unpack**, in a release build:

| | Copies | Unpacked |
|---|---|---|
| Save | 2.6 ms | 8.4 ms |
| Load | 5.4 ms | 12.9 ms |
| Size of the file | 276 KB | 1.5 MB |

A copy is faster to load than the same branch in the scene file, because its text is read only once.

There was a surprise. *Adding* 1000 copies took 124 ms, more than twenty times as long as loading them. The reason is `UUID::Create()`. Each new root needs a random ID, and the operating system takes about 0.12 ms for one on our computer. The parts cost nothing, because their IDs are computed. For a click on a button, all of this does not matter.

---

## Limits of the Method

- **The open scene does not follow the file.** You have to press **Load Scene**.
- **Parts cannot be changed in the program.** For now, the ways are an editor for text, or **Unpack**.
- **"Save as Prefab" does not overwrite.** To replace a prefab, delete its file first. References to the parts of its copies break then, because the new file has other IDs.
- **No prefab inside a prefab.** A branch with a copy in it is refused.
- **The movement of parts starts again after loading.** The scene is saved "as it is now" only for its own entities and for the roots.
- **A material of a prefab without a file** is shared by all copies. If you change its color in the panel, you see it everywhere, but it is not saved. The panel says so. **Make Unique** gives the root of a copy its own.
- **The same by chance.** If you give a lamp the speed 1.0, and later the prefab gets 1.0 too, the lamp follows the prefab from the next saving on.
- **A missing prefab loses references while the program runs.** Do not try to repair the duck by hand. Bring the file back, and load again.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The duck finds the lamp after saving, but not after a new start | The parts get random IDs | `UUID::Combine()` |
| A reference between two parts is empty in every copy | The prefab file has IDs of the scene | `FileContext::IDs`, with the names in *this* file |
| The parts of a new copy have no parent | `PrefabPart` was added before `SetParent()`, which then refuses | Add it at the end |
| Every copy has a `Rotation` in the scene file, although nobody turned it | The value was compared with the text of the prefab file | Compare with `Prefab::Root`, which we have written |
| All copies keep an old value after a change of the file | The copy was compared with the new contents | `PrefabCopy` keeps the old ones |
| A component comes back after it was removed from the prefab | One list for changed and for added components | `Added` |
| A target that was set to **None** comes back | Nothing was written for it | `null` |
| A prefab is no longer reloaded after **Remove Unused** | `s_Files` has forgotten the file | The condition at the end of `RemoveUnused()` |
| New copies are too low or too high | `Offset` of **Hover** is in the prefab, but its height is not | Hidden fields of the root stay with the copy |

---

## Milestone

**Chapter 60 Complete — Prefabs**

At this point, your engine has:

**Prefabs**: a branch of a scene as a file, used as often as you want.

**Links** instead of repetition, with values of its own for each copy.

**IDs that are computed**, so that something outside can point into a copy.

---

## Exercises

1. **Furniture.** Make a prefab of a table: one top and four legs, all of the built-in cube. Put five copies into the scene, and give each root its own place and rotation. Then make the legs longer in the file. *Check:* after **Load Scene**, all five tables are higher, and still stand where you put them.
2. **Who uses it?** List all prefabs that the open scene uses, with the number of copies, and mark the ones whose file is missing. *Check:* add, unpack and delete copies, and watch the numbers.

---

## What's Next

You change the file, and press **Load Scene**. That is still one step too many. And who wants to edit a lamp in a text editor?

**Chapter 60b: Editing Prefabs** lets all copies in the open scene follow the file at once. You will change one lamp in the inspector, and give the change to all of them. Then prefabs can also contain other prefabs.

> **Next:** [Chapter 60b: Editing Prefabs](60b_EditingPrefabs.md)

> **Previous:** [Chapter 59: Scene Files](59_SceneFiles.md)

> **Index:** [Table of Contents](INDEX.md)
