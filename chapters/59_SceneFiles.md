\newpage

# Chapter 59: Scene Files

Everything that we see in the Sandbox is built by C++ code, each time the program starts. In this chapter, the scene moves into a file. We save it once, load it from then on, and delete the code.

---

## Introduction

Start the Sandbox, select the duck, and move it somewhere else. Give the lamp a new color. Now close the program and start it again. Both changes are gone.

To keep them, you would have to type the new numbers into `SandboxApp.cpp`, and compile. Nobody builds a level like that.

**Chapter 58** did most of the work already. `ToJson()` writes the components of one entity, and `FromJson()` reads them. It looks as if we only need a loop. But try to write down this small scene by hand:

> The lamp is below the pivot. The duck looks at the lamp. The camera is the one that we look through.

*Which* lamp? In memory, the answer is a handle, such as entity 14. In the next run, 14 can be the sphere. A material that two objects share is a pointer. In the next run, there is something else at that address.

**This chapter's solution**: everything that something else can point to gets a name that lasts, and the file contains only these names.

```json
{
  "ID": "0a81099b-5c0f-441d-8542-256f43c00a85",
  "Parent": "0b5b06fc-9f5c-4fee-a73b-204c00bd4d12",
  "Components": {
    "Name": { "Value": "Lamp" },
    ...
```

The idea to keep from this chapter: **a pointer or a handle is only true while the program runs. A file needs names that last.**

| The lamp is in front of the duck | A few seconds later |
|---|---|
| ![The duck looks towards the camera, and the lamp floats in front of the golden sphere](../images/59-lookat-1.png) | ![The lamp is on the other side of the sphere now, and the duck has turned its head to look at it](../images/59-lookat-2.png) |

At the end, the duck watches the lamp. No line of C++ connects these two objects. The connection is in the scene file.

---

## What We're Building

| Class / File | Description |
|---|---|
| **UUID.h / UUID.cpp** | A random number with 128 bits, as the name of an entity. |
| **Scene** update | Gives every entity an ID and an order. Knows which camera is active. |
| **JsonFiles.h** | What the code for components, materials and scenes has in common. Not for applications. |
| **ComponentRegistry**, **Inspector** update | A field can point to an entity. |
| **Assets**, **Mesh**, **render passes** update | A missing mesh becomes a pink cube. |
| **MaterialFile**, **ComponentFile** update | Materials inside a scene file. Components that nobody knows are kept. |
| **SceneFile.h / SceneFile.cpp** | `SaveScene()` and `LoadScene()`. |
| **SandboxApp.cpp** update | Gets the component `LookAt` and the section **Scene**. Loses about 200 lines. |
| **SceneFileTests.cpp** | Ten tests. |
| **assets/scenes/sandbox.scene** | The scene. You do not write it, your program does. |

---

## Background

### What is a good name?

| Name | Problem |
|---|---|
| The text in `Name` | Two objects can both be called "Cube", and people rename them |
| The handle of EnTT | Another entity can get the same number in the next run |
| A counter: 1, 2, 3... | Short and easy to read. But if two people add an object to the same scene on two computers, both get number 22 |
| A random number | Nobody has to ask anybody. Hard to read |

Most engines take the last one, and so do we. The usual form is the **UUID**, a universally unique identifier. It has 128 bits, of which 122 are random.

Can two be the same by accident? With *n* IDs, the probability is about

$$p \approx \frac{n^2}{2 \cdot 2^{122}}$$

In words: the number of pairs, divided by the number of possible IDs. For a billion entities, that is about 1 to 10 000 000 000 000 000 000. We do not check for it.

### Three kinds of things in a file

| In memory | In the file | Example |
|---|---|---|
| A value | The value | `"Range": 7.0` |
| A pointer to an asset | Its ID from **Chapter 56** | `"Mesh": "builtin/cube"` |
| A handle of an entity | Its UUID | `"Target": "0a81099b-..."` |

The first two work since the last chapters. The third is new.

### Why loading takes three passes

An entity can point to one that comes later in the file. When we read the duck, there may be no lamp yet. So we go through the list more than once:

```mermaid
flowchart LR
    A[Read the text] --> B[Create all entities,<br/>only with their ID]
    B --> C[Read the components,<br/>translate IDs to handles]
    C --> D[Set the parents]
```

`Scene::Add()` for a model does the same since **Chapter 53**. First it creates all nodes, and then it links them.

---

## Step 1: A Name That Lasts

**Create `VizEngine/src/VizEngine/Core/UUID.h`:**

```cpp
// VizEngine/src/VizEngine/Core/UUID.h
// Chapter 59: Scene Files — a random number that names one entity, in every scene and on every computer.

#pragma once

#include "VizEngine/Core.h"
#include <compare>
#include <cstdint>
#include <optional>
#include <string>

namespace VizEngine
{
	struct VizEngine_API UUID
	{
		uint64_t High = 0;
		uint64_t Low = 0;

		/** A new one. */
		static UUID Create();

		/** 32 hexadecimal digits in groups: f47ac10b-58cc-4372-a567-0e02b2c3d479 */
		std::string ToText() const;

		/** Nothing if the text is not a UUID. */
		static std::optional<UUID> FromText(const std::string& text);

		auto operator<=>(const UUID&) const = default;
	};
}
```

**Create `VizEngine/src/VizEngine/Core/UUID.cpp`:**

```cpp
#include "UUID.h"

#include <cctype>
#include <random>

namespace VizEngine
{
	UUID UUID::Create()
	{
		// Asks the operating system. A generator like std::mt19937 is only as random as its seed
		static std::random_device device;
		std::uniform_int_distribution<uint64_t> random;
		UUID id{ random(device), random(device) };

		// The standard fixes 6 of the 128 bits. They say: version 4, made from random numbers
		id.High = (id.High & 0xFFFFFFFFFFFF0FFFull) | 0x0000000000004000ull;
		id.Low = (id.Low & 0x3FFFFFFFFFFFFFFFull) | 0x8000000000000000ull;
		return id;
	}

	std::string UUID::ToText() const
	{
		std::string text;
		for (int i = 0; i < 32; i++)
		{
			if (i == 8 || i == 12 || i == 16 || i == 20) text += '-';
			const uint64_t half = i < 16 ? High : Low;
			text += "0123456789abcdef"[(half >> (60 - 4 * (i % 16))) & 15];
		}
		return text;
	}

	std::optional<UUID> UUID::FromText(const std::string& text)
	{
		if (text.size() != 36) return {};

		UUID id;
		for (size_t i = 0; i < text.size(); i++)
		{
			const auto c = static_cast<unsigned char>(text[i]);
			if (i == 8 || i == 13 || i == 18 || i == 23)
			{
				if (c != '-') return {};
				continue;
			}
			if (!std::isxdigit(c)) return {};

			// Every digit has 4 bits. The first 16 digits and their 2 hyphens are High
			uint64_t& half = i < 18 ? id.High : id.Low;
			half = half << 4 | static_cast<uint64_t>(std::isdigit(c) ? c - '0' : std::tolower(c) - 'a' + 10);
		}
		return id;
	}
}
```

**`std::random_device`** gets its numbers from the operating system. The generators in `<random>`, such as `std::mt19937`, compute theirs from a start value. If two programs start with the same one, they get the same "random" IDs.

**Text, not a number.** JSON can hold large numbers, but many programs read them as `double`, which is exact only up to 53 bits.

**`operator<=>`** gives us all comparisons. `std::map` needs `<`, and we need `==`.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/FileWatch.cpp
     src/VizEngine/Core/ComponentRegistry.cpp
     src/VizEngine/Core/ComponentFile.cpp
+    src/VizEngine/Core/UUID.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/FileWatch.h
     src/VizEngine/Core/ComponentRegistry.h
     src/VizEngine/Core/ComponentFile.h
+    src/VizEngine/Core/UUID.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

The entity carries its ID in a component:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 58b: Environment — the sky, and how the picture is finished.
 // Chapter 58c: Sky and Atmosphere — a computed sky.
 // Chapter 58d: Day and Night — the hour, the stars and the moon.
+// Chapter 59: Scene Files — the ID of an entity.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 #include "VizEngine/Core/Material.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Transform.h"
+#include "VizEngine/Core/UUID.h"
 #include "VizEngine/OpenGL/VertexBuffer.h"
 #include <entt/entity/entity.hpp>
+#include <cstdint>
 #include <memory>
 #include <string>

...
 	// The renderer leaves out meshes and lights that are disabled, and everything below them
 	struct Disabled {};

+	// The name of an entity in files (Chapter 59). A handle is only valid while the program runs.
+	// Only Scene writes it
+	struct Identity
+	{
+		UUID ID;
+		uint64_t Order = 0;  // Counts up. Random IDs say nothing about which entity was first
+	};
+
 	// Connects an entity with its parent and its children (Chapter 53).
 	// Only Scene::SetParent() writes it, because each link has a counterpart in another entity
 	struct Hierarchy
```

**`Order`** is there because random IDs have none. EnTT cannot help. When you delete an entity, EnTT moves the last one into the gap, so the order in its storage changes. Until now, the object list relied on that order.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 		// Its matrices are only on the GPU. A copy uses the same buffer
 		ComponentRegistry::Register<Instances>("Instances").NotInInspector().NotSaved();

+		ComponentRegistry::Ignore<Identity>();  // A copy gets its own, and a file has it next to the components
+
 		// Scene writes these (Chapter 53)
 		ComponentRegistry::Ignore<Hierarchy>();
 		ComponentRegistry::Ignore<WorldTransform>();
```

`Identity` is not a normal component. If `Duplicate()` copied it, two entities would have the same name. So the registry ignores it, and the scene takes care of it:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 52: Core Components — entities are built from small components. The scene has cameras.
 // Chapter 53: Systems Architecture — parents and children, and the system for world transforms.
 // Chapter 58: Component Registry — Duplicate.
+// Chapter 59: Scene Files — entities have an ID and an order.

 #pragma once

...
         // Create an entity that has only a Name. Add the components it needs (Chapter 52)
         entt::entity Create(const std::string& name);

+        // Create an entity without components that has this ID, for loading (Chapter 59)
+        entt::entity CreateWithID(const UUID& id);
+
         // Add an entity with a Transform and a MeshRenderer. The handle stays correct when other entities are removed
         entt::entity Add(std::shared_ptr<Mesh> mesh, const std::string& name = "Object");

...
         // Returns false if this is not possible, for example below one of its own children
         bool SetParent(entt::entity child, entt::entity parent, bool keepWorld = true);

+        // The name of the entity in files (Chapter 59). It gets one now if it has none,
+        // because somebody has created it directly in the registry
+        UUID GetID(entt::entity entity);
+
+        // The other way round. entt::null if there is no such entity. Looks at all of them
+        entt::entity Find(const UUID& id) const;
+
+        // All entities with an ID and without a parent, in the order in which they were created (Chapter 59)
+        std::vector<entt::entity> GetRoots() const;
+
         // entt::null if the entity has no parent
         entt::entity GetParent(entt::entity entity) const;

...
         std::vector<entt::entity> GetBranch(entt::entity entity) const;

         entt::registry m_Registry;
+        uint64_t m_NextOrder = 0;
     };

 }  // namespace VizEngine
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff

 #include "Scene.h"
 #include "ComponentRegistry.h"
+#include <algorithm>
 #include <cmath>
 #include <map>
+#include <utility>

 namespace VizEngine
 {
...

     entt::entity Scene::Create(const std::string& name)
     {
-        const entt::entity entity = m_Registry.create();
+        const entt::entity entity = CreateWithID(UUID::Create());
         m_Registry.emplace<Name>(entity, name);
         return entity;
     }

+    entt::entity Scene::CreateWithID(const UUID& id)
+    {
+        const entt::entity entity = m_Registry.create();
+        m_Registry.emplace<Identity>(entity, id, m_NextOrder++);
+        return entity;
+    }
+
     entt::entity Scene::Add(std::shared_ptr<Mesh> mesh, const std::string& name)
     {
         const entt::entity entity = Create(name);
...
         {
             ComponentRegistry::WarnAboutUnknown(m_Registry, original);

-            const entt::entity copy = m_Registry.create();
+            const entt::entity copy = CreateWithID(UUID::Create());
             for (const ComponentType& type : ComponentRegistry::GetAll())
             {
                 if (type.Has(m_Registry, original))
...
         return true;
     }

+    UUID Scene::GetID(entt::entity entity)
+    {
+        if (!m_Registry.all_of<Identity>(entity))
+            m_Registry.emplace<Identity>(entity, UUID::Create(), m_NextOrder++);
+        return m_Registry.get<Identity>(entity).ID;
+    }
+
+    entt::entity Scene::Find(const UUID& id) const
+    {
+        for (auto [entity, identity] : m_Registry.view<Identity>().each())
+        {
+            if (identity.ID == id) return entity;
+        }
+        return entt::null;
+    }
+
+    std::vector<entt::entity> Scene::GetRoots() const
+    {
+        std::vector<std::pair<uint64_t, entt::entity>> sorted;
+        for (auto [entity, identity] : m_Registry.view<Identity>().each())
+        {
+            if (GetParent(entity) == entt::null) sorted.push_back({ identity.Order, entity });
+        }
+        std::sort(sorted.begin(), sorted.end());
+
+        std::vector<entt::entity> roots;
+        for (const auto& [order, entity] : sorted)
+            roots.push_back(entity);
+        return roots;
+    }
+
     entt::entity Scene::GetParent(entt::entity entity) const
     {
         const auto* links = m_Registry.try_get<Hierarchy>(entity);
```

**`Find()`** looks at every entity. That is fine for a click in a panel. For loading, we will use a `std::map`.

**`GetRoots()`** returns only entities without a parent. Children have an order already: the list in `Hierarchy`.

The object list becomes simpler:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		auto& registry = m_Scene.GetRegistry();

 		// Everything with a Name, also lights and the camera (Chapter 52)
-		auto objects = registry.view<VizEngine::Name>();
-		uiManager.Text("Entities (%zu)", objects.size());
+		uiManager.Text("Entities (%zu)", registry.view<VizEngine::Name>().size());
 		uiManager.Separator();

-		// A view starts with the newest entity, so go backwards to see the oldest first.
-		// Children follow their parent (Chapter 53)
-		for (auto it = objects.rbegin(); it != objects.rend(); ++it)
-		{
-			if (m_Scene.GetParent(*it) == entt::null)
-				DrawBranch(uiManager, *it, 0);
-		}
+		// In the order in which they were created (Chapter 59). Children follow their parent (Chapter 53)
+		for (entt::entity root : m_Scene.GetRoots())
+			DrawBranch(uiManager, root, 0);

 		uiManager.Separator();

```

**Try it.** Delete **Pyramid**. All other objects keep their places in the list. Before, the last one jumped into the gap.

---

## Step 2: An Entity as a Field

A component can now have a field that points to another entity. The first change is one word in the list of types:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 // VizEngine/src/VizEngine/Core/ComponentRegistry.h
 // Chapter 58: Component Registry — what each type of component is called and which fields it has.
 // Chapter 58b: Environment — fields for a sky, a color and a choice from a list.
+// Chapter 59: Scene Files — a field that points to another entity.

 #pragma once

...

 	// Points to one field of one component. These are the types that a field can have
 	using FieldValue = std::variant<float*, int*, bool*, std::string*, glm::vec3*,
-		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*>;
+		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*, entt::entity*>;

 	// Limits for the mouse in the inspector. Code and files can set other values
 	struct FieldRange
```

If you compile now, you get errors, and that is what we wanted in **Chapter 58**. `std::visit()` does not accept a visitor that forgets a type. The compiler lists all the places that have to learn about entities.

The first place is the JSON code. A single number is not enough for it. To write an ID, or to find the entity for one, it must know the other entities. So the functions get a context, and they move into a header of their own, because the scene file will need them too:

**Create `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```cpp
// VizEngine/src/VizEngine/Core/JsonFiles.h
// Chapter 59: Scene Files — how components become JSON.
// Only for the .cpp files of the engine. Applications use ComponentFile.h

#pragma once

#include "VizEngine/Core/UUID.h"
#include "json.hpp"  // Comes with tinygltf

#include <entt/entity/registry.hpp>
#include <map>
#include <string>
#include <vector>

namespace VizEngine
{
	// Keeps the order of the entries. With float instead of double, 0.3 is written as 0.3 and not as 0.30000001192092896
	using json = nlohmann::basic_json<nlohmann::ordered_map, std::vector, std::string, bool, int64_t, uint64_t, float>;

	// What the components of one entity cannot know: the rest of the file
	struct FileContext
	{
		std::map<UUID, entt::entity> Entities;  // Everything that a reference can point to
	};

	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context);
	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context);
}
```

This header is not part of `VizEngine.h`. Applications should not have to know which JSON library we use.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/ComponentRegistry.h
     src/VizEngine/Core/ComponentFile.h
     src/VizEngine/Core/UUID.h
+    src/VizEngine/Core/JsonFiles.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 #include "ComponentFile.h"
 #include "Assets.h"
 #include "ComponentRegistry.h"
+#include "Components.h"
+#include "JsonFiles.h"
 #include "VizEngine/Log.h"

-#include "json.hpp"  // Comes with tinygltf
-
 #include <algorithm>

 namespace VizEngine
 {
-	// The same as for materials: keeps the order, and writes 0.3 as 0.3 (Chapter 56b)
-	using json = nlohmann::basic_json<nlohmann::ordered_map, std::vector, std::string, bool, int64_t, uint64_t, float>;
-
 	// One function for each type in FieldValue. std::visit() calls the right one,
 	// and the program does not compile if one is missing
 	struct FieldWriter
 	{
 		const ComponentField& Field;
 		json& Object;
+		const entt::registry& Registry;
+		FileContext& Context;

 		void operator()(const float* value) const { Object[Field.Name] = *value; }
 		void operator()(const int* value) const
...
 			Object[Field.Name] = { numbers.x, numbers.y, numbers.z };
 		}

+		// The ID of the other entity (Chapter 59). No entry if there is none, or if it was deleted
+		void operator()(const entt::entity* value) const
+		{
+			if (!Registry.valid(*value)) return;
+
+			const auto* identity = Registry.try_get<Identity>(*value);
+			if (identity && Context.Entities.contains(identity->ID))
+				Object[Field.Name] = identity->ID.ToText();
+			else
+				VP_CORE_WARN("\"{}\" points to an entity that is not saved", Field.Name);
+		}
+
 		template <typename Asset>  // Mesh, Material or Sky
 		void operator()(const std::shared_ptr<Asset>* value) const
 		{
...
 	{
 		const ComponentField& Field;
 		const json& Entry;
+		const FileContext& Context;

 		void Warn(const char* expected) const
 		{
...
 			if (Entry.is_string()) *value = Assets::GetSky(Entry.get<std::string>());
 			else Warn("the ID of a sky");
 		}
+
+		void operator()(entt::entity* value) const
+		{
+			const auto id = Entry.is_string() ? UUID::FromText(Entry.get<std::string>()) : std::nullopt;
+			const auto target = id ? Context.Entities.find(*id) : Context.Entities.end();
+			if (target != Context.Entities.end()) *value = target->second;
+			else Warn("the ID of an entity in this scene");
+		}
 	};

-	std::string ToJson(entt::registry& registry, entt::entity entity)
+	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context)
 	{
 		ComponentRegistry::WarnAboutUnknown(registry, entity);

...
 			json object = json::object();  // Stays empty for a type without data
 			void* component = type.Find(registry, entity);
 			for (const ComponentField& field : type.Fields)
-				std::visit(FieldWriter{ field, object }, field.Get(component));
+				std::visit(FieldWriter{ field, object, registry, context }, field.Get(component));
 			root[type.Name] = object;
 		}
-		return root.dump(2);
+		return root;
 	}

-	bool FromJson(const std::string& text, entt::registry& registry, entt::entity entity)
+	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context)
 	{
-		const json root = json::parse(text, nullptr, false);  // false: no exception (Chapter 55)
-		if (!root.is_object())
-		{
-			VP_CORE_ERROR("The components of an entity must be a JSON object");
-			return false;
-		}
-
-		for (const auto& [name, object] : root.items())
+		for (const auto& [name, object] : components.items())
 		{
 			const ComponentType* type = ComponentRegistry::Find(name);
 			if (!type || !type->Saved || !object.is_object())
...
 			{
 				const auto entry = object.find(field.Name);
 				if (entry != object.end())
-					std::visit(FieldReader{ field, *entry }, field.Get(component));
+					std::visit(FieldReader{ field, *entry, context }, field.Get(component));
 			}
 		}
+	}
+
+	// =========================================================================
+	// One entity (Chapter 58)
+	// =========================================================================
+
+	// A single entity can point to all others in its registry (Chapter 59)
+	static FileContext MakeContext(entt::registry& registry)
+	{
+		FileContext context;
+		for (auto [entity, identity] : registry.view<Identity>().each())
+			context.Entities[identity.ID] = entity;
+		return context;
+	}
+
+	std::string ToJson(entt::registry& registry, entt::entity entity)
+	{
+		FileContext context = MakeContext(registry);
+		return WriteComponents(registry, entity, context).dump(2);
+	}
+
+	bool FromJson(const std::string& text, entt::registry& registry, entt::entity entity)
+	{
+		const json root = json::parse(text, nullptr, false);  // false: no exception (Chapter 55)
+		if (!root.is_object())
+		{
+			VP_CORE_ERROR("The components of an entity must be a JSON object");
+			return false;
+		}
+
+		ReadComponents(root, registry, entity, MakeContext(registry));
 		return true;
 	}
 }
```

**A target that was deleted** is no error. `valid()` recognizes it, because a handle contains a version (**Chapter 51**). The field is then not in the file, and stays `entt::null` after loading.

**`ToJson()` and `FromJson()`** still exist and still work with one entity. Their context is everything in the registry.

**Update `VizEngine/src/VizEngine/Core/ComponentFile.h`:**

```diff
 namespace VizEngine
 {
 	/**
-	 * All components of an entity that can be saved. Its parent and children are not part of it.
+	 * All components of an entity that can be saved. Its ID, parent and children are not part of it.
 	 */
 	VizEngine_API std::string ToJson(entt::registry& registry, entt::entity entity);

```

The second place is the inspector:

**Update `VizEngine/src/VizEngine/GUI/Inspector.h`:**

```diff
 // VizEngine/src/VizEngine/GUI/Inspector.h
 // Chapter 58: Component Registry — shows and edits any component that is registered.
+// Chapter 59: Scene Files — a list for a field that points to another entity.

 #pragma once

...
 	VizEngine_API void DrawInspector(UIManager& uiManager, entt::registry& registry, entt::entity entity);

 	/**
-	 * The widget for one value.
+	 * The widget for one value. The registry is the one that an entity in it belongs to (Chapter 59).
 	 */
-	VizEngine_API void DrawField(UIManager& uiManager, const ComponentField& field, const FieldValue& value);
+	VizEngine_API void DrawField(UIManager& uiManager, entt::registry& registry, const ComponentField& field, const FieldValue& value);
 }
```

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
 #include "Inspector.h"
 #include "UIManager.h"
 #include "VizEngine/Core/Assets.h"
+#include "VizEngine/Core/Components.h"

 namespace VizEngine
 {
...
 	struct FieldDrawer
 	{
 		UIManager& UI;
+		entt::registry& Registry;
 		const ComponentField& Field;

 		void operator()(float* value) const
...
 			if (UI.InputID(Field.Name.c_str(), id))
 				*value = Assets::GetSky(id);  // No sky for an empty text (Chapter 58b)
 		}
+
+		// All entities that have a name (Chapter 59)
+		void operator()(entt::entity* value) const
+		{
+			std::vector<entt::entity> targets = { entt::null };
+			std::vector<const char*> names = { "None" };
+			int current = 0;
+			for (auto [target, name] : Registry.view<Name>().each())
+			{
+				if (target == *value) current = static_cast<int>(targets.size());
+				targets.push_back(target);
+				names.push_back(name.Value.c_str());
+			}
+			if (UI.Combo(Field.Name.c_str(), &current, names.data(), static_cast<int>(names.size())))
+				*value = targets[current];
+		}
 	};

-	void DrawField(UIManager& uiManager, const ComponentField& field, const FieldValue& value)
+	void DrawField(UIManager& uiManager, entt::registry& registry, const ComponentField& field, const FieldValue& value)
 	{
-		std::visit(FieldDrawer{ uiManager, field }, value);
+		std::visit(FieldDrawer{ uiManager, registry, field }, value);
 	}

 	void DrawInspector(UIManager& uiManager, entt::registry& registry, entt::entity entity)
...
 			for (const ComponentField& field : type.Fields)
 			{
 				if (!field.Hidden)
-					DrawField(uiManager, field, field.Get(component));
+					DrawField(uiManager, registry, field, field.Get(component));
 			}

 			// After the fields, because component points to nothing from here on
```

The third place gives no compiler error, so it is easy to forget. Imagine a tank whose turret has a field that points to the tank. You duplicate the tank. Where should the new turret point?

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
         entt::entity Add(const Model& model, const std::string& name);

         // Copy an entity and everything below it (Chapter 58). The copy has the same parent and place,
-        // and uses the same meshes and materials. Returns entt::null if the entity is already gone
+        // and uses the same meshes and materials. A reference to an entity inside the branch
+        // points to the copy of that entity (Chapter 59). Returns entt::null if the entity is already gone
         entt::entity Duplicate(entt::entity entity);

         // Remove an entity and everything below it (Chapter 53). Does nothing if it is already gone
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
                 SetParent(copy, parentCopy != copies.end() ? parentCopy->second : parent, false);
             copies[original] = copy;
         }
+
+        // Now every copy exists, so references inside the branch can move to them (Chapter 59)
+        for (const auto& [original, copy] : copies)
+        {
+            for (const ComponentType& type : ComponentRegistry::GetAll())
+            {
+                void* component = type.Find(m_Registry, copy);
+                if (!component) continue;
+                for (const ComponentField& field : type.Fields)
+                {
+                    const FieldValue value = field.Get(component);
+                    auto* const* reference = std::get_if<entt::entity*>(&value);
+                    if (!reference) continue;
+
+                    const auto target = copies.find(**reference);
+                    if (target != copies.end()) **reference = target->second;
+                }
+            }
+        }
         return copies[entity];
     }

```

If the target is part of the copied branch, the copy points to the copy. If it is outside, both point to the same entity. Two ducks can watch one lamp.

### A duck that watches

The Sandbox gets a component that uses it:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float Time = 0.0f;      // Since the last change
 };

+// Turns an object around its vertical axis, so that it looks at another entity (Chapter 59)
+struct LookAt
+{
+	entt::entity Target = entt::null;
+	float Front = 0.0f;  // Where its face is, in degrees. 0: along +Z, as the camera
+};
+
 static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";

 class Sandbox : public VizEngine::Application
...
 		UpdateSpin(deltaTime * m_AnimationSpeed);      // Animation
 		UpdateHover(deltaTime * m_AnimationSpeed);
 		UpdateBlink(deltaTime * m_AnimationSpeed);
+		UpdateLookAt();                                // Chapter 59
 		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime * m_AnimationSpeed);  // Chapter 58d
 		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes

...
 		ComponentRegistry::Register<Blink>("Blink")
 			.Field("Interval", &Blink::Interval, { 0.5f, 5.0f })  // Faster flashing can be harmful
 			.Hidden("Time", &Blink::Time);
+		ComponentRegistry::Register<LookAt>("LookAt")
+			.Field("Target", &LookAt::Target)
+			.Field("Front", &LookAt::Front, { -180.0f, 180.0f });
 		ComponentRegistry::Register<MainLight>("MainLight");
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
 	}
...
 		}
 	}

+	// Reads the world transforms of the last frame: this frame has none yet, and nobody sees the delay (Chapter 59)
+	void UpdateLookAt()
+	{
+		auto& registry = m_Scene.GetRegistry();
+		for (auto [entity, transform, lookAt] : registry.view<VizEngine::Transform, LookAt>().each())
+		{
+			// The target can be deleted at any time. valid() also knows null
+			if (!registry.valid(lookAt.Target) || !registry.all_of<VizEngine::WorldTransform>(lookAt.Target)) continue;
+
+			// Into the space in which our own Transform is: that of the parent
+			glm::vec4 target = glm::vec4(registry.get<VizEngine::WorldTransform>(lookAt.Target).GetPosition(), 1.0f);
+			const entt::entity parent = m_Scene.GetParent(entity);
+			if (parent != entt::null && registry.all_of<VizEngine::WorldTransform>(parent))
+				target = glm::inverse(registry.get<VizEngine::WorldTransform>(parent).Matrix) * target;
+
+			const glm::vec3 direction = glm::vec3(target) - transform.Position;
+			transform.Rotation.y = std::atan2(direction.x, direction.z) - glm::radians(lookAt.Front);
+		}
+	}
+
 	// =========================================================================
 	// Helpers
 	// =========================================================================
```

**`atan2(x, z)`** is the angle between the Z axis and the direction, seen from above. That is right for a model that looks along +Z. The duck in our file looks along +X, so it needs a **Front** of 90 degrees.

**One frame late.** `LookAt` changes a `Transform`, so it must run before `UpdateWorldTransforms()`. But it needs the world position of its target, which is the result of that function. We take the one of the last frame. The error is the way that the lamp moves in one frame.

**Try it.** Select **Duck**. Remove **Spin**, add **LookAt**, choose **Lamp** as the **Target**, and set **Front** to 90. The duck turns a little to the left and to the right.

---

## Step 3: What the Sandbox Knows

Some facts about the scene are not in the scene. They are members of the class `Sandbox`.

**The camera.** `m_CameraEntity` is a handle, so a file cannot contain it. A component that marks the active camera would be possible, but then two entities could have it. The scene itself stores it:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 52: Core Components — entities are built from small components. The scene has cameras.
 // Chapter 53: Systems Architecture — parents and children, and the system for world transforms.
 // Chapter 58: Component Registry — Duplicate.
-// Chapter 59: Scene Files — entities have an ID and an order.
+// Chapter 59: Scene Files — entities have an ID and an order, and the scene knows its camera.

 #pragma once

...
         // All entities with an ID and without a parent, in the order in which they were created (Chapter 59)
         std::vector<entt::entity> GetRoots() const;

+        // The entity through which the scene is seen. entt::null if there is none, or if it is gone (Chapter 59)
+        entt::entity GetActiveCamera() const { return m_Registry.valid(m_ActiveCamera) ? m_ActiveCamera : entt::null; }
+        void SetActiveCamera(entt::entity camera) { m_ActiveCamera = camera; }
+
         // entt::null if the entity has no parent
         entt::entity GetParent(entt::entity entity) const;

...
         std::vector<entt::entity> GetBranch(entt::entity entity) const;

         entt::registry m_Registry;
+        entt::entity m_ActiveCamera = entt::null;
         uint64_t m_NextOrder = 0;
     };

```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
     {
         // Not m_Registry = {}: a new registry would count from the start, and old handles would seem valid again
         m_Registry.clear();
+        m_ActiveCamera = entt::null;
     }

 }  // namespace VizEngine
```

**The lights.** The panel keeps the color and the intensity of the sun in two members, and writes their product into the light. After loading another scene, the light would have new values, and the panel would still show the old ones. At the first touch of a slider, the old ones would win.

The rule is that every value exists once. The panel now reads the light, takes it apart, and writes it back:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/SSREffect.h>
 #include <VizEngine/Renderer/RenderPath.h>

+#include <algorithm>
 #include <cctype>
 #include <cmath>
 #include <cstdint>
...
 		// The sun is far away: it has a direction, but no Transform
 		auto& sun = registry.emplace<VizEngine::DirectionalLight>(m_Scene.Create("Sun"));
 		sun.Direction = glm::vec3(0.35f, -0.2f, -0.9f);  // Low, in front of the camera (Chapter 58c)
-		sun.Diffuse = m_SunColor * m_SunIntensity;
+		sun.Diffuse = glm::vec3(1.0f, 1.0f, 0.94f) * 4.0f;

 		const glm::vec3 lightPositions[] = {
 			glm::vec3(-10.0f,  10.0f, 10.0f),
...
 			const entt::entity lightEntity = m_Scene.Create("Light " + std::to_string(registry.view<MainLight>().size() + 1));
 			registry.emplace<MainLight>(lightEntity);
 			registry.emplace<VizEngine::Transform>(lightEntity, position);
-			registry.emplace<VizEngine::PointLight>(lightEntity).Diffuse = m_PBRLightColor * m_PBRLightIntensity;
+			registry.emplace<VizEngine::PointLight>(lightEntity).Diffuse = glm::vec3(3.0f);
 		}

 		// =========================================================================
 		// Camera
 		// =========================================================================
-		m_CameraEntity = m_Scene.Create("Camera");
-		registry.emplace<VizEngine::CameraLens>(m_CameraEntity).FarPlane = 500.0f;  // The sea is wide
-		auto& cameraTransform = registry.emplace<VizEngine::Transform>(m_CameraEntity);
+		const entt::entity camera = m_Scene.Create("Camera");
+		m_Scene.SetActiveCamera(camera);
+		registry.emplace<VizEngine::CameraLens>(camera).FarPlane = 500.0f;  // The sea is wide
+		auto& cameraTransform = registry.emplace<VizEngine::Transform>(camera);
 		cameraTransform.Position = glm::vec3(0.0f, 3.4f, -14.5f);
 		cameraTransform.Rotation.x = 0.14f;  // Look slightly down, in radians

...
 		// =========================================================================
 		if (m_SceneRenderer)
 		{
-			VizEngine::Camera camera = m_Scene.GetCamera(m_CameraEntity, GetAspectRatio());
+			VizEngine::Camera camera = m_Scene.GetCamera(m_Scene.GetActiveCamera(), GetAspectRatio());
 			m_SceneRenderer->Render(m_Scene, camera, renderer);
 		}
 	}
...
 	void DrawSelectedObject(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
 		auto& registry = m_Scene.GetRegistry();
-		const bool isCamera = entity == m_CameraEntity;
+		const bool isCamera = entity == m_Scene.GetActiveCamera();

 		uiManager.Text("Selected: %s", registry.get<VizEngine::Name>(entity).Value.c_str());

+		if (registry.all_of<VizEngine::CameraLens>(entity) && !isCamera && uiManager.Button("Look Through This Camera"))
+			m_Scene.SetActiveCamera(entity);
+
 		// We always need a camera, so it cannot be switched off or deleted
 		bool active = m_Scene.IsEnabled(entity);
 		if (!isCamera && uiManager.Checkbox("Active", &active))
...
 		if (uiManager.Button("Delete Object"))
 		{
 			// Everything below the entity goes too, but we always need the camera (Chapter 53)
-			if (m_Scene.IsBelow(m_CameraEntity, entity))
-				m_Scene.SetParent(m_CameraEntity, entt::null);
+			if (m_Scene.IsBelow(m_Scene.GetActiveCamera(), entity))
+				m_Scene.SetParent(m_Scene.GetActiveCamera(), entt::null);
 			m_Scene.Remove(entity);
 			m_SelectedObject = entt::null;
 		}
...
 				uiManager.SliderFloat("Hour", hour, 0.0f, 24.0f);
 			else
 				uiManager.DragFloat3("Direction", &sun.Direction.x, 0.01f, -1.0f, 1.0f);
-			bool sunChanged = uiManager.SliderFloat("Sun Intensity", &m_SunIntensity, 0.0f, 20.0f);
-			sunChanged |= uiManager.ColorEdit3("Dir Color", &m_SunColor.x);
-			if (sunChanged)
-				sun.Diffuse = m_SunColor * m_SunIntensity;
+			EditLight(uiManager, "Sun Intensity", "Dir Color", sun.Diffuse, 20.0f);
 			uiManager.Separator();
 		}

 		uiManager.Text("All main lights (%zu)", registry.view<MainLight>().size());
-		bool lightsChanged = uiManager.SliderFloat("Intensity", &m_PBRLightIntensity, 0.0f, 100.0f);
-		lightsChanged |= uiManager.ColorEdit3("Point Color", &m_PBRLightColor.x);
-		if (lightsChanged)
+		auto mainLights = registry.view<VizEngine::PointLight, MainLight>();
+		if (mainLights.begin() != mainLights.end())
 		{
-			for (auto [entity, light] : registry.view<VizEngine::PointLight, MainLight>().each())
-				light.Diffuse = m_PBRLightColor * m_PBRLightIntensity;
+			// Shows the values of one of them, and changes all
+			glm::vec3 diffuse = registry.get<VizEngine::PointLight>(*mainLights.begin()).Diffuse;
+			if (EditLight(uiManager, "Intensity", "Point Color", diffuse, 100.0f))
+			{
+				for (auto [entity, light] : mainLights.each())
+					light.Diffuse = diffuse;
+			}
 		}
 		uiManager.Separator();

...
 			UpdateSmallLights();
 	}

+	// Diffuse = color * intensity. The panel keeps no copy of the two: after loading it would be wrong (Chapter 59)
+	static bool EditLight(VizEngine::UIManager& uiManager, const char* intensityLabel, const char* colorLabel,
+		glm::vec3& diffuse, float max)
+	{
+		float intensity = std::max({ diffuse.r, diffuse.g, diffuse.b });
+		glm::vec3 color = intensity > 0.0f ? diffuse / intensity : glm::vec3(1.0f);
+
+		// Not down to 0, where the color would be lost
+		bool changed = uiManager.SliderFloat(intensityLabel, &intensity, 0.01f, max);
+		changed |= uiManager.ColorEdit3(colorLabel, &color.x);
+		if (changed)
+			diffuse = color * intensity;
+		return changed;
+	}
+
 	void DrawSceneControls(VizEngine::UIManager& uiManager)
 	{
 		auto& registry = m_Scene.GetRegistry();
...
 		uiManager.Separator();

 		uiManager.Text("Camera");
-		if (auto* transform = registry.try_get<VizEngine::Transform>(m_CameraEntity))  // The camera is never deleted
+		const entt::entity camera = m_Scene.GetActiveCamera();
+		if (auto* transform = registry.valid(camera) ? registry.try_get<VizEngine::Transform>(camera) : nullptr)
 			uiManager.DragFloat3("Camera Pos", &transform->Position.x, 0.1f);
 		uiManager.Separator();

...
 	{
 		auto& registry = m_Scene.GetRegistry();
 		// The inspector can remove its components (Chapter 58)
-		if (!registry.valid(m_CameraEntity) || !registry.all_of<VizEngine::Transform, VizEngine::CameraLens>(m_CameraEntity)) return;
+		const entt::entity camera = m_Scene.GetActiveCamera();
+		if (!registry.valid(camera) || !registry.all_of<VizEngine::Transform, VizEngine::CameraLens>(camera)) return;

-		auto& transform = registry.get<VizEngine::Transform>(m_CameraEntity);
-		auto& lens = registry.get<VizEngine::CameraLens>(m_CameraEntity);
+		auto& transform = registry.get<VizEngine::Transform>(camera);
+		auto& lens = registry.get<VizEngine::CameraLens>(camera);

 		// Input is polled, so ask whether ImGui uses it (Chapter 26)
 		auto& uiManager = VizEngine::Engine::Get().GetUIManager();
...

 	// Scene
 	VizEngine::Scene m_Scene;
-	entt::entity m_CameraEntity = entt::null;  // Chapter 52

-	// Point lights (Chapter 37): Diffuse = color * intensity
-	float m_PBRLightIntensity = 3.0f;
 	int m_SmallLightCount = 0;         // Chapter 46: stress test for Forward+
 	float m_SmallLightRange = 2.5f;
-	glm::vec3 m_PBRLightColor = glm::vec3(1.0f);
-
-	// Directional light: Diffuse = color * intensity
-	glm::vec3 m_SunColor = glm::vec3(1.0f, 1.0f, 0.94f);
-	float m_SunIntensity = 4.0f;

 	// Assets
 	std::shared_ptr<VizEngine::Shader> m_DefaultLitShader;
```

**`EditLight()`** takes the largest of the three channels as the intensity. What remains is the color. If you choose a darker color, the intensity gets lower instead. The light is the same.

As a bonus, there can be more than one camera now. Duplicate **Camera**, select the copy, and press **Look Through This Camera**.

---

## Step 4: A Missing Mesh

If the file of a texture is missing, we see pink. The material still points to a texture with the right ID, so nothing is lost. A missing mesh was different: `GetMesh()` returned `nullptr`, and the ID was gone. If you saved the scene after that, the object would have no mesh, forever. It would be enough to open a scene once while a file is at the wrong place.

So a missing mesh becomes an object too: a cube that knows that it is not the real one.

**Update `VizEngine/src/VizEngine/Core/Mesh.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Mesh.h
+// Chapter 59: Scene Files — a mesh can stand for one that is missing.

 #pragma once

...
         const VertexArray& GetVertexArray() const { return *m_VertexArray; }
         const IndexBuffer& GetIndexBuffer() const { return *m_IndexBuffer; }

+        // It is a cube in the place of a mesh that could not be loaded (Chapter 59)
+        bool IsMissing() const { return m_IsMissing; }
+        void MarkAsMissing() { m_IsMissing = true; }
+
         // Factory methods
         static std::unique_ptr<Mesh> CreatePyramid();
         static std::unique_ptr<Mesh> CreateCube();
...
         std::unique_ptr<VertexArray> m_VertexArray;
         std::unique_ptr<VertexBuffer> m_VertexBuffer;
         std::unique_ptr<IndexBuffer> m_IndexBuffer;
+        bool m_IsMissing = false;
     };

 }  // namespace VizEngine
```

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 // Chapter 56b: Shared Materials — materials, and textures as color or data.
 // Chapter 57: Hot Reload — ReloadChanged and GetBrokenFiles.
 // Chapter 58b: Environment — skies.
+// Chapter 59: Scene Files — a missing mesh is a pink cube.

 #pragma once

...
 		static std::shared_ptr<Model> GetModel(const std::string& path);

 		/**
-		 * nullptr if there is no such mesh. The renderer leaves it out.
+		 * Never nullptr: a pink cube shows where a mesh is missing (Chapter 59). See Mesh::IsMissing().
 		 */
 		static std::shared_ptr<Mesh> GetMesh(const std::string& id);

...
 		static void ReloadChanged();

 		/**
-		 * Files of textures, materials and skies that are missing or have an error (Chapter 57).
+		 * Files of textures, materials and skies that are missing or have an error (Chapter 57),
+		 * and the IDs of missing meshes that somebody uses (Chapter 59).
 		 */
 		static std::set<std::string> GetBrokenFiles();

```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 namespace VizEngine
 {
 	static std::map<std::string, std::shared_ptr<Model>> s_Models;      // nullptr for a file that failed
-	static std::map<std::string, std::shared_ptr<Mesh>> s_Meshes;       // Only shapes. A model owns its meshes
+	static std::map<std::string, std::shared_ptr<Mesh>> s_Meshes;       // Shapes and pink cubes. A model owns its meshes
 	static std::map<std::string, std::shared_ptr<Material>> s_Materials;  // Files, and pink ones
 	static std::map<std::pair<std::string, TextureUse>, std::shared_ptr<Texture>> s_Textures;  // The same
 	static std::map<std::string, std::shared_ptr<Sky>> s_Skies;         // The same (Chapter 58b)
 	static std::set<std::string> s_MissingSkies;                        // Those that are pink
-	static std::set<std::string> s_MissingMeshes;                       // Already in the log

 	// The files behind s_Materials and s_Textures (Chapter 57)
 	struct WatchedFile
...
 	std::shared_ptr<Mesh> Assets::GetMesh(const std::string& id)
 	{
 		const std::string clean = CleanID(id);
-		const auto known = s_Meshes.find(clean);
+		const std::string key = clean.empty() ? id : clean;
+		const auto known = s_Meshes.find(key);
 		if (known != s_Meshes.end())
 			return known->second;

...
 			}
 		}

-		if (s_MissingMeshes.insert(id).second)
-			VP_CORE_ERROR("There is no mesh \"{}\"", id);
-		return nullptr;
+		// As for textures: one per ID, so that FindID() still knows what is missing (Chapter 59)
+		VP_CORE_ERROR("There is no mesh \"{}\", it will be a pink cube", id);
+		std::shared_ptr<Mesh> cube = Mesh::CreateCube();
+		cube->MarkAsMissing();
+		return s_Meshes[key] = cube;
 	}

 	std::shared_ptr<Material> Assets::GetMaterial(const std::string& id)
...
 		{
 			if (file.IsBroken) files.insert(path);
 		}
+		for (const auto& [id, mesh] : s_Meshes)  // Chapter 59
+		{
+			if (mesh->IsMissing() && mesh.use_count() > 1) files.insert(id);
+		}
 		return files;
 	}

...

 	void Assets::RemoveUnused()
 	{
-		// Forget failures too, so a repaired file gets a second chance
-		s_MissingMeshes.clear();
-
 		// Materials first: they are users of textures and models
 		std::erase_if(s_Materials, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Models, [](const auto& entry) { return !entry.second || CountUsers(entry.second) == 0; });
...

 	void Assets::Clear()
 	{
-		s_MissingMeshes.clear();
 		s_Models.clear();
 		s_Meshes.clear();
 		s_Materials.clear();
```

**One cube per ID**, not one for all, for the same reason as with textures. `FindID()` returns the ID of the missing mesh, and saving writes it again.

The cube should be pink, but the material of the object must stay as it is, because it will be saved too. So `MeshRenderer` gets a function that says what to draw with:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 58b: Environment — the sky, and how the picture is finished.
 // Chapter 58c: Sky and Atmosphere — a computed sky.
 // Chapter 58d: Day and Night — the hour, the stars and the moon.
-// Chapter 59: Scene Files — the ID of an entity.
+// Chapter 59: Scene Files — the ID of an entity, and pink for a missing mesh.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 		// Both are shared. A change of the material affects every entity that uses it (Chapter 56b)
 		std::shared_ptr<Mesh> MeshPtr;
 		std::shared_ptr<Material> Surface = std::make_shared<Material>();  // Never nullptr
+
+		// What the renderer draws with: pink for a missing mesh. Surface stays, so that it is saved (Chapter 59)
+		const Material& GetSurface() const
+		{
+			static const Material pink(glm::vec4(1.0f, 0.0f, 1.0f, 1.0f));
+			return MeshPtr && MeshPtr->IsMissing() ? pink : *Surface;
+		}
 	};

 	// Draws the mesh of the MeshRenderer once per matrix in the buffer (Chapter 35).
```

And everything that draws asks this function:

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 		for (auto [entity, world, object] :
 			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			if (!object.MeshPtr || object.Surface->IsTransparent()) continue;
+			const Material& surface = object.GetSurface();  // Pink for a missing mesh (Chapter 59)
+			if (!object.MeshPtr || surface.IsTransparent()) continue;

 			const glm::mat4& model = world.Matrix;
 			m_Shader->SetMatrix4fv("u_Model", model);
 			m_Shader->SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));

-			m_Shader->SetBool("u_UseNormalMap", object.Surface->NormalTexture != nullptr);
-			if (object.Surface->NormalTexture)
-				object.Surface->NormalTexture->Bind(TextureSlots::Normal);
+			m_Shader->SetBool("u_UseNormalMap", surface.NormalTexture != nullptr);
+			if (surface.NormalTexture)
+				surface.NormalTexture->Bind(TextureSlots::Normal);

 			// The main pass draws the same fragments and faces (Chapter 42c)
-			object.Surface->BindAlpha(*m_Shader);
-			object.Surface->DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();
+			surface.BindAlpha(*m_Shader);
+			surface.DoubleSided ? renderer.DisableFaceCulling() : renderer.EnableFaceCulling();

 			object.MeshPtr->Bind();
 			renderer.Draw(object.MeshPtr->GetVertexArray(), object.MeshPtr->GetIndexBuffer(), *m_Shader);
```

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
 			if (!object.MeshPtr) continue;
+			const Material& surface = object.GetSurface();  // Pink for a missing mesh (Chapter 59)

 			const glm::mat4& model = world.Matrix;
 			m_ShadowDepthShader->SetMatrix4fv("u_Model", model);

 			// Depth is all or nothing, so a blended surface casts a shadow from half opacity on (Chapter 42c)
-			object.Surface->BindAlpha(*m_ShadowDepthShader);
-			if (object.Surface->IsTransparent())
+			surface.BindAlpha(*m_ShadowDepthShader);
+			if (surface.IsTransparent())
 				m_ShadowDepthShader->SetFloat("u_AlphaCutoff", 0.5f);

 			object.MeshPtr->Bind();
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 		for (auto [entity, world, object] :
 			data.ScenePtr->GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			if (object.MeshPtr && !object.Surface->IsTransparent())
+			if (object.MeshPtr && !object.GetSurface().IsTransparent())
 				RenderSingleObject(world.Matrix, object, data);
 		}
 		data.RendererPtr->DisableFaceCulling();  // RenderSingleObject() may leave it on (Chapter 42c)
...
 		for (auto [entity, world, object] :
 			registry.view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			if (object.MeshPtr && object.Surface->IsTransparent())
+			if (object.MeshPtr && object.GetSurface().IsTransparent())
 				transparentObjects.push_back(entity);
 		}

...
 	void ForwardRenderPath::RenderSingleObject(const glm::mat4& model, const MeshRenderer& object,
 		const RenderPassData& data)
 	{
-		const Material& surface = *object.Surface;
+		const Material& surface = object.GetSurface();
 		auto& material = *data.Material;
 		auto shader = material.GetShader();
 		auto& renderer = *data.RendererPtr;
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 		for (auto [entity, world, object] :
 			scene.GetRegistry().view<WorldTransform, MeshRenderer>(entt::exclude<Instances, Inactive>).each())
 		{
-			const Material& material = *object.Surface;
+			const Material& material = object.GetSurface();
 			if (!object.MeshPtr || material.IsTransparent()) continue;

 			// Same limits as PBRMaterial
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff

 		const glm::mat4 model = registry.get<WorldTransform>(m_SelectedObject).Matrix;
 		const auto& mesh = registry.get<MeshRenderer>(m_SelectedObject).MeshPtr;
-		const Material& surface = *registry.get<MeshRenderer>(m_SelectedObject).Surface;
+		const Material& surface = registry.get<MeshRenderer>(m_SelectedObject).GetSurface();
 		if (!mesh) return;

 		// The same faces and fragments as in the main pass (Chapter 42c)
```

Every pass has to change. If the prepass still used the glass material of an object, it would leave the cube out as transparent, while the main pass draws it as opaque.

In the inspector, a typing error should not replace a good mesh by a cube:

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
 		{
 			std::string id = Assets::FindID(*value);
 			if (!UI.InputID(Field.Name.c_str(), id)) return;
-			if (auto mesh = Assets::GetMesh(id))  // The log says so if there is none
+			auto mesh = Assets::GetMesh(id);  // The log says so if there is none
+			if (!mesh->IsMissing())           // After a typing error, the old mesh stays
 				*value = mesh;
 		}

```

![The cube and the glass pane are pink, and the settings window lists the two missing meshes in red](../images/59-missing.png)

In this picture, the IDs of two meshes point to files that do not exist. The cube has the size of its object. A duck with a scale of 0.0165 would become a cube of less than 2 cm, which nobody sees. That is why the IDs are also in the **Settings** window.

---

## Step 5: A Material Without a File

Press **Add Sphere** in the Sandbox. The new sphere has a material that was made in C++. It has no file, and so no ID. We could create a file for it, but then the folder would fill with files that nobody asked for. Unity and Unreal save such objects inside the scene, and we do the same.

The entity then contains the number of the material in a list:

```json
"Materials": [ { "name": "Unnamed", "baseColor": [ 0.8, 0.2, 0.2, 1.0 ], ... } ],
...
"MeshRenderer": { "Mesh": "builtin/sphere/1/32", "Material": 0 }
```

A text is the ID of an asset, and a number is a place in this list. If two objects share a material, they have the same number. Without the list, each would get a copy, and changing one would no longer change the other.

The code that turns a material into JSON exists, but it is part of `SaveMaterial()`. We separate the material from its file:

**Update `VizEngine/src/VizEngine/Core/MaterialFile.cpp`:**

```diff

 #include "MaterialFile.h"
 #include "Assets.h"
+#include "JsonFiles.h"
 #include "Material.h"
 #include "Paths.h"
 #include "VizEngine/Log.h"

-#include "json.hpp"  // Comes with tinygltf
-
 #include <algorithm>
 #include <fstream>
 #include <iterator>
...

 namespace VizEngine
 {
-	// Keeps the order of the entries. With float instead of double, 0.3 is written as 0.3 and not as 0.30000001192092896
-	using json = nlohmann::basic_json<nlohmann::ordered_map, std::vector, std::string, bool, int64_t, uint64_t, float>;
-
 	// The words in the file, in the order of the enum
 	static const char* const s_AlphaNames[] = { "Opaque", "Mask", "Blend" };

...

 	bool LoadMaterial(const fs::path& file, Material& material)
 	{
-		const std::string name = Paths::ToUtf8(file.filename());
 		std::ifstream stream(file);
 		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
 		if (!root.is_object())
...
 		}

 		material.Name = Paths::ToUtf8(file.stem());
+		ReadMaterial(root, Paths::ToUtf8(file.filename()), material);
+		return true;
+	}

-		const MaterialReader reader{ root, name };
+	void ReadMaterial(const json& root, const std::string& file, Material& material)
+	{
+		const MaterialReader reader{ root, file };
 		reader.Read("baseColor", &material.BaseColor.x, 4);
 		reader.Read("metallic", &material.Metallic, 1);
 		reader.Read("roughness", &material.Roughness, 1);
...
 		reader.Read("normalTexture", material.NormalTexture, TextureUse::Data);
 		reader.Read("occlusionTexture", material.OcclusionTexture, TextureUse::Data);
 		reader.Read("emissiveTexture", material.EmissiveTexture, TextureUse::Color);
-		return true;
 	}

 	static void WriteTexture(json& root, const char* key, const std::shared_ptr<Texture>& texture)
...
 			VP_CORE_WARN("The texture for \"{}\" does not come from Assets, so it cannot be saved", key);
 	}

-	bool SaveMaterial(const fs::path& file, const Material& material)
+	json WriteMaterial(const Material& material)
 	{
 		const glm::vec4& color = material.BaseColor;
 		const glm::vec3& emissive = material.EmissiveFactor;
...
 		WriteTexture(root, "normalTexture", material.NormalTexture);
 		WriteTexture(root, "occlusionTexture", material.OcclusionTexture);
 		WriteTexture(root, "emissiveTexture", material.EmissiveTexture);
+		return root;
+	}
+
+	bool SaveMaterial(const fs::path& file, const Material& material)
+	{
+		return WriteJson(file, WriteMaterial(material));
+	}

-		// First into a second file: if this fails halfway, the old one is still there (Chapter 55b)
+	bool WriteJson(const fs::path& file, const json& root)
+	{
 		std::error_code error;
 		fs::create_directories(file.parent_path(), error);
 		fs::path temporary = file;
...
 			fs::rename(temporary, file, error);
 		if (!stream || error)
 		{
-			VP_CORE_ERROR("Cannot save the material to {}", Paths::ToUtf8(file));
+			VP_CORE_ERROR("Cannot write {}", Paths::ToUtf8(file));
 			return false;
 		}
 		return true;
```

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 // VizEngine/src/VizEngine/Core/JsonFiles.h
-// Chapter 59: Scene Files — how components become JSON.
-// Only for the .cpp files of the engine. Applications use ComponentFile.h
+// Chapter 59: Scene Files — what the files for components, materials and scenes have in common.
+// Only for the .cpp files of the engine. Applications use ComponentFile.h, Assets.h and SceneFile.h

 #pragma once

...
 #include "json.hpp"  // Comes with tinygltf

 #include <entt/entity/registry.hpp>
+#include <filesystem>
 #include <map>
+#include <memory>
 #include <string>
 #include <vector>

 namespace VizEngine
 {
+	struct Material;
+
 	// Keeps the order of the entries. With float instead of double, 0.3 is written as 0.3 and not as 0.30000001192092896
 	using json = nlohmann::basic_json<nlohmann::ordered_map, std::vector, std::string, bool, int64_t, uint64_t, float>;

 	// What the components of one entity cannot know: the rest of the file
 	struct FileContext
 	{
-		std::map<UUID, entt::entity> Entities;  // Everything that a reference can point to
+		std::map<UUID, entt::entity> Entities;             // Everything that a reference can point to
+		std::vector<std::shared_ptr<Material>> Materials;  // Those without a file of their own
+		bool HasMaterials = false;                         // Only a scene file has a place for them
 	};

 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context);
 	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context);
+
+	json WriteMaterial(const Material& material);
+	void ReadMaterial(const json& root, const std::string& file, Material& material);  // The file is for the log
+
+	// First into a second file: if this fails halfway, the old one is still there (Chapter 55b)
+	bool WriteJson(const std::filesystem::path& file, const json& root);
 }
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff

 			const std::string id = Assets::FindID(*value);
 			if (!id.empty())
+			{
 				Object[Field.Name] = id;
-			else
-				VP_CORE_WARN("\"{}\" does not come from Assets, so it cannot be saved", Field.Name);
+				return;
+			}
+			if constexpr (std::is_same_v<Asset, Material>)
+			{
+				if (Context.HasMaterials)
+				{
+					Object[Field.Name] = AddMaterial(*value);
+					return;
+				}
+			}
+			VP_CORE_WARN("\"{}\" does not come from Assets, so it cannot be saved", Field.Name);
+		}
+
+		// The number of a material in the scene file. Entities that share it get the same one (Chapter 59)
+		size_t AddMaterial(const std::shared_ptr<Material>& material) const
+		{
+			auto& list = Context.Materials;
+			const auto known = std::find(list.begin(), list.end(), material);
+			if (known != list.end()) return known - list.begin();
+			list.push_back(material);
+			return list.size() - 1;
 		}
 	};

...

 		void operator()(std::shared_ptr<Material>* value) const
 		{
+			// A number stands for a material in the same file (Chapter 59)
 			if (Entry.is_string()) *value = Assets::GetMaterial(Entry.get<std::string>());
+			else if (Entry.is_number_unsigned() && Entry.get<size_t>() < Context.Materials.size())
+				*value = Context.Materials[Entry.get<size_t>()];
 			else Warn("the ID of a material");
 		}

```

**`HasMaterials`** is false for `ToJson()`. The text for one entity has no list, so there a material without an ID still gives a warning.

**`if constexpr`** is necessary because this function is a template for three types. A `Mesh` does not fit into a list of materials, so for a mesh the compiler must not even see this line.

---

## Step 6: What We Do Not Know, and What We Do Not Want

### Components from somebody else

You get a scene from a colleague, whose program has a component `Wobble`. Yours does not. You move one tree and save. If we skip what we do not know, every `Wobble` in the scene is gone. Your colleague will not be happy.

So we keep the text as it is, and write it back.

### Entities that code makes

The 1024 small lights come from a slider. The matrices of the instanced cubes are only on the GPU. They do not belong into the file. Unreal calls such objects *transient*, and Unity has the flag `DontSave`. We use a component without data:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 58b: Environment — the sky, and how the picture is finished.
 // Chapter 58c: Sky and Atmosphere — a computed sky.
 // Chapter 58d: Day and Night — the hour, the stars and the moon.
-// Chapter 59: Scene Files — the ID of an entity, and pink for a missing mesh.
+// Chapter 59: Scene Files — the ID of an entity, and what is not saved.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 #include "VizEngine/OpenGL/VertexBuffer.h"
 #include <entt/entity/entity.hpp>
 #include <cstdint>
+#include <map>
 #include <memory>
 #include <string>

...
 		uint64_t Order = 0;  // Counts up. Random IDs say nothing about which entity was first
 	};

+	// The entity and everything below it are not saved, because code makes them (Chapter 59)
+	struct Transient {};
+
+	// Components from a file that this program does not know, by name and as JSON (Chapter 59).
+	// They are kept, so that saving does not delete them
+	struct UnknownComponents
+	{
+		std::map<std::string, std::string> Texts;
+	};
+
 	// Connects an entity with its parent and its children (Chapter 53).
 	// Only Scene::SetParent() writes it, because each link has a counterpart in another entity
 	struct Hierarchy
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 		// Its matrices are only on the GPU. A copy uses the same buffer
 		ComponentRegistry::Register<Instances>("Instances").NotInInspector().NotSaved();

+		// Chapter 59
+		ComponentRegistry::Register<Transient>("Transient").NotSaved();
+		ComponentRegistry::Register<UnknownComponents>("UnknownComponents").NotInInspector().NotSaved();
 		ComponentRegistry::Ignore<Identity>();  // A copy gets its own, and a file has it next to the components

 		// Scene writes these (Chapter 53)
```

`Transient` is in the inspector, so you can also mark an object by hand that you only need for a test. `UnknownComponents` is registered so that `Duplicate()` copies it.

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 #include "VizEngine/Log.h"

 #include <algorithm>
+#include <set>

 namespace VizEngine
 {
...
 				std::visit(FieldWriter{ field, object, registry, context }, field.Get(component));
 			root[type.Name] = object;
 		}
+
+		// What we could not read goes back as it was
+		if (const auto* unknown = registry.try_get<UnknownComponents>(entity))
+		{
+			for (const auto& [name, text] : unknown->Texts)
+				root[name] = json::parse(text);
+		}
 		return root;
 	}

...
 		for (const auto& [name, object] : components.items())
 		{
 			const ComponentType* type = ComponentRegistry::Find(name);
-			if (!type || !type->Saved || !object.is_object())
+			if (!type)
+			{
+				static std::set<std::string> s_Warned;  // Once per name, a scene can have thousands
+				if (s_Warned.insert(name).second)
+					VP_CORE_WARN("Nobody has registered the component \"{}\". It has no effect, but it is kept", name);
+				registry.get_or_emplace<UnknownComponents>(entity).Texts[name] = object.dump();
+				continue;
+			}
+			if (!type->Saved || !object.is_object())
 			{
 				VP_CORE_WARN("\"{}\" is not a component that can be loaded", name);
 				continue;
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.h`:**

```diff
 // VizEngine/src/VizEngine/Core/ComponentFile.h
 // Chapter 58: Component Registry — writes the components of an entity as JSON and reads them again.
+// Chapter 59: Scene Files — components that nobody has registered are kept.

 #pragma once

```

**`ToJson()` does not write `UnknownComponents`** as a component, because it is `NotSaved()`. It puts the texts next to the others, with their own names. When a program that knows `Wobble` opens the file, it finds a normal component.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			// Without a Name, so that they do not fill the object list
 			const entt::entity entity = registry.create();
 			registry.emplace<SmallLight>(entity);
+			registry.emplace<VizEngine::Transient>(entity);  // The slider makes them (Chapter 59)
 			registry.emplace<VizEngine::Transform>(entity);
 			registry.emplace<VizEngine::PointLight>(entity);
 		}
...
 		// The entity is the only owner of mesh and buffer, so both go when it is deleted (Chapter 52)
 		auto& registry = m_Scene.GetRegistry();
 		const entt::entity entity = m_Scene.Create("Instanced Cubes");
+		registry.emplace<VizEngine::Transient>(entity);  // The matrices are only on the GPU (Chapter 59)
 		registry.emplace<VizEngine::Instances>(entity, instanceCount, matrices);
 		auto& object = registry.emplace<VizEngine::MeshRenderer>(entity, mesh);
 		object.Surface->BaseColor = glm::vec4(0.4f, 0.7f, 0.9f, 1.0f);  // Light blue
```

---

## Step 7: Save

Now every part of a scene has a name, and saving is short:

**Create `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```cpp
// VizEngine/src/VizEngine/Core/SceneFile.h
// Chapter 59: Scene Files — a whole scene as one JSON file.

#pragma once

#include "VizEngine/Core.h"
#include <filesystem>

namespace VizEngine
{
	class Scene;

	/**
	 * Write all entities except those that are Transient or below one. The scene is saved as it is now.
	 * Files of materials are not written, see Assets::SaveMaterial().
	 * @return False if that is not possible. Then the old file is unchanged
	 */
	VizEngine_API bool SaveScene(const std::filesystem::path& file, Scene& scene);
}
```

**Create `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```cpp
#include "SceneFile.h"
#include "Components.h"
#include "JsonFiles.h"
#include "Paths.h"
#include "Scene.h"
#include "VizEngine/Log.h"

#include <fstream>

namespace fs = std::filesystem;

namespace VizEngine
{
	// Goes up when an old file can no longer be read as it is
	static constexpr int s_Version = 1;

	// The entity and everything below it, as in the object list. A parent comes before its children
	static void Collect(const Scene& scene, entt::entity entity, std::vector<entt::entity>& saved)
	{
		if (scene.GetRegistry().all_of<Transient>(entity)) return;

		saved.push_back(entity);
		for (entt::entity child : scene.GetChildren(entity))
			Collect(scene, child, saved);
	}

	bool SaveScene(const fs::path& file, Scene& scene)
	{
		entt::registry& registry = scene.GetRegistry();
		for (entt::entity entity : registry.view<entt::entity>())
			scene.GetID(entity);  // Every entity needs one from here on

		std::vector<entt::entity> saved;
		for (entt::entity root : scene.GetRoots())
			Collect(scene, root, saved);

		FileContext context;
		context.HasMaterials = true;
		for (entt::entity entity : saved)
			context.Entities[scene.GetID(entity)] = entity;

		json entities = json::array();
		for (entt::entity entity : saved)
		{
			json entry;
			entry["ID"] = scene.GetID(entity).ToText();
			if (const entt::entity parent = scene.GetParent(entity); parent != entt::null)
				entry["Parent"] = scene.GetID(parent).ToText();
			entry["Components"] = WriteComponents(registry, entity, context);
			entities.push_back(std::move(entry));
		}

		json materials = json::array();
		for (const auto& material : context.Materials)  // WriteComponents() has filled it
		{
			json entry;
			entry["name"] = material->Name;
			entry.update(WriteMaterial(*material));
			materials.push_back(std::move(entry));
		}

		json root;
		root["Version"] = s_Version;
		if (const entt::entity camera = scene.GetActiveCamera(); camera != entt::null)
			root["Camera"] = scene.GetID(camera).ToText();
		root["Materials"] = std::move(materials);
		root["Entities"] = std::move(entities);
		if (!WriteJson(file, root)) return false;

		VP_CORE_INFO("Saved {} entities to {}", saved.size(), Paths::ToUtf8(file));
		return true;
	}
}
```

**First collect, then write.** `context.Entities` contains what will be in the file. When a component points to a `Transient` entity, `FieldWriter` does not find it there, and warns.

**The order in the file** is that of the object list. If you change one object, only a few lines of the file change. That matters as soon as the scene is in Git.

**`Version`** costs one line now. The first time that we have to change the format, it will tell us which kind of file we have.

**`WriteJson()`** writes into a second file first. If the program crashes while it saves, the old scene is still there.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/ComponentRegistry.h"
 #include "VizEngine/Core/ComponentFile.h"
 #include "VizEngine/Core/Scene.h"
+#include "VizEngine/Core/SceneFile.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Input.h"
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/ComponentRegistry.cpp
     src/VizEngine/Core/ComponentFile.cpp
     src/VizEngine/Core/UUID.cpp
+    src/VizEngine/Core/SceneFile.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/ComponentFile.h
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
+    src/VizEngine/Core/SceneFile.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

In the Sandbox, add a section with a button. And at the end of `OnCreate()`, one line that saves the scene before anything has moved:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float Front = 0.0f;  // Where its face is, in degrees. 0: along +Z, as the camera
 };

+static const char* const SceneFile = "assets/scenes/sandbox.scene";
 static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";

 class Sandbox : public VizEngine::Application
...
 		// Chapter 58b: The sky and the look of the scene
 		// =========================================================================
 		CreateEnvironments();
+
+		VizEngine::SaveScene(VizEngine::Paths::Resolve(SceneFile), m_Scene);  // Only once, see Step 9
 	}

 	void OnUpdate(float deltaTime) override
...
 				uiManager.ErrorText("Error in %s", Shorten(file).c_str());
 		}
 		section("Quality", &Sandbox::DrawQuality, true);
+		section("Scene", &Sandbox::DrawScene);
 		section("Comparison", &Sandbox::DrawComparison);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
 		section("Assets", &Sandbox::DrawAssets);
...
 		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
 	}

+	// The scene as a file (Chapter 59)
+	void DrawScene(VizEngine::UIManager& uiManager)
+	{
+		uiManager.Text("%s", SceneFile);
+
+		// The switch in Scene Controls has taken the normal maps out of the materials
+		if (!m_EnableNormalMaps)
+		{
+			uiManager.Text("Not possible while the normal maps are off");
+			return;
+		}
+
+		const std::filesystem::path file = VizEngine::Paths::Resolve(SceneFile);
+		if (uiManager.Button("Save Scene"))
+			VizEngine::SaveScene(file, m_Scene);
+	}
+
 	// What is loaded, and how many pointers to it exist (Chapter 56)
 	void DrawAssets(VizEngine::UIManager& uiManager)
 	{
```

**Try it.** Build and start the program once, then open `Sandbox/assets/scenes/sandbox.scene` in an editor. Find the lamp. Its `Parent` is the ID of **Lamp Pivot**.

---

## Step 8: Load

**Update `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```diff
 	 * @return False if that is not possible. Then the old file is unchanged
 	 */
 	VizEngine_API bool SaveScene(const std::filesystem::path& file, Scene& scene);
+
+	/**
+	 * Replace everything in the scene by the contents of the file. All handles are invalid after this.
+	 * What makes no sense in the file is left out, and the log says why.
+	 * @return False if there is no such file, or if it is not a scene. Then the scene is unchanged
+	 */
+	VizEngine_API bool LoadScene(const std::filesystem::path& file, Scene& scene);
 }
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 		VP_CORE_INFO("Saved {} entities to {}", saved.size(), Paths::ToUtf8(file));
 		return true;
 	}
+
+	// The ID in an entry of a JSON object. Nothing if it is missing or wrong
+	static std::optional<UUID> ReadID(const json& object, const char* key)
+	{
+		const auto entry = object.find(key);
+		return entry != object.end() && entry->is_string() ? UUID::FromText(entry->get<std::string>()) : std::nullopt;
+	}
+
+	bool LoadScene(const fs::path& file, Scene& scene)
+	{
+		// First look at the text. If something is wrong here, the scene stays as it is
+		const std::string name = Paths::ToUtf8(file);
+		std::ifstream stream(file);
+		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
+		if (!root.is_object() || !root.contains("Entities") || !root["Entities"].is_array())
+		{
+			VP_CORE_ERROR("{} is missing or not a scene", name);
+			return false;
+		}
+		const auto version = root.find("Version");
+		if (version == root.end() || !version->is_number_integer() || version->get<int>() > s_Version)
+		{
+			VP_CORE_ERROR("{} has no version, or comes from a newer engine", name);
+			return false;
+		}
+
+		scene.Clear();
+		FileContext context;
+		if (const auto materials = root.find("Materials"); materials != root.end() && materials->is_array())
+		{
+			for (const json& entry : *materials)
+			{
+				auto material = std::make_shared<Material>();
+				if (const auto text = entry.find("name"); text != entry.end() && text->is_string())
+					material->Name = text->get<std::string>();
+				ReadMaterial(entry, name, *material);
+				context.Materials.push_back(std::move(material));
+			}
+		}
+
+		// First all entities, without anything. A component or a child can come before what it points to
+		std::vector<entt::entity> created;
+		for (const json& entry : root["Entities"])
+		{
+			auto id = ReadID(entry, "ID");
+			if (!id || context.Entities.contains(*id))
+			{
+				VP_CORE_WARN("{}: \"ID\" of an entity is missing, wrong or used twice. It gets a new one", name);
+				id = UUID::Create();
+			}
+			created.push_back(context.Entities[*id] = scene.CreateWithID(*id));
+		}
+
+		entt::registry& registry = scene.GetRegistry();
+		for (size_t i = 0; i < created.size(); i++)
+		{
+			const auto components = root["Entities"][i].find("Components");
+			if (components != root["Entities"][i].end() && components->is_object())
+				ReadComponents(*components, registry, created[i], context);
+		}
+
+		// Parents last, because both sides need a Transform. The numbers in it are relative already
+		for (size_t i = 0; i < created.size(); i++)
+		{
+			const json& entry = root["Entities"][i];
+			if (!entry.contains("Parent")) continue;
+
+			const auto id = ReadID(entry, "Parent");
+			const auto parent = id ? context.Entities.find(*id) : context.Entities.end();
+			if (parent == context.Entities.end() || !scene.SetParent(created[i], parent->second, false))
+				VP_CORE_WARN("{}: {} cannot be the parent of an entity. That one gets no parent", name, entry["Parent"].dump());
+		}
+
+		const auto id = ReadID(root, "Camera");
+		if (const auto camera = id ? context.Entities.find(*id) : context.Entities.end(); camera != context.Entities.end())
+			scene.SetActiveCamera(camera->second);
+		else
+			VP_CORE_WARN("{}: the scene has no camera", name);
+
+		VP_CORE_INFO("Loaded {} entities from {}", created.size(), name);
+		return true;
+	}
 }
```

**Nothing happens to the scene until the text is read.** If the file is broken, `LoadScene()` returns before `Clear()`, and you still have what you had.

**Problems inside a valid file** are treated in another way. A scene with one bad line should still open. So each problem gets a warning and a harmless replacement: a new ID, no parent, a default value.

**The same registry.** We clear it instead of making a new one. The function that the Sandbox has connected to `on_destroy<Hover>` stays connected.

**Parents are last**, and with `keepWorld` false. The numbers in the file are already relative to the parent. `SetParent()` also refuses circles, so we do not have to look for them.

### The button

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 		uiManager.Separator();

-		// Edit selected object
-		if (registry.valid(m_SelectedObject))
+		// Edit selected object. In a file, an entity can be without a name (Chapter 59)
+		if (registry.valid(m_SelectedObject) && registry.all_of<VizEngine::Name>(m_SelectedObject))
 		{
 			DrawSelectedObject(uiManager, m_SelectedObject);
 		}
...
 		const std::filesystem::path file = VizEngine::Paths::Resolve(SceneFile);
 		if (uiManager.Button("Save Scene"))
 			VizEngine::SaveScene(file, m_Scene);
+		uiManager.SameLine();
+		if (uiManager.Button("Load Scene"))
+		{
+			// The handle will be invalid, but the ID stays
+			const VizEngine::UUID selected = m_Scene.GetRegistry().valid(m_SelectedObject) ? m_Scene.GetID(m_SelectedObject) : VizEngine::UUID();
+			if (VizEngine::LoadScene(file, m_Scene))
+				CreateGenerated();
+			m_SelectedObject = m_Scene.Find(selected);
+		}
 	}

 	// What is loaded, and how many pointers to it exist (Chapter 56)
...
 		return std::make_unique<VizEngine::Texture3D>(size, size, size, data.data());
 	}

+	// What is not in the scene file, because code makes it (Chapter 59)
+	void CreateGenerated()
+	{
+		SetupInstancingDemo();
+		UpdateSmallLights();
+	}
+
 	// Chapter 46: many small lights spread over the ground in a spiral
 	void UpdateSmallLights()
 	{
```

**The selected object.** All handles are invalid after loading, so the panel would lose the selection. Its ID is still true. We ask for it before, and look for it after. This is the idea of the whole chapter in three lines.

**`CreateGenerated()`** makes again what is not in the file.

**An entity without a name** was not possible in the object list before. In a file it is, so the panel checks for it.

### Tests

**Update `Tests/CMakeLists.txt`:**

```diff
     src/FileWatchTests.cpp
     src/ComponentRegistryTests.cpp
     src/SkyAtmosphereTests.cpp
+    src/SceneFileTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

**Create `Tests/src/SceneFileTests.cpp`:**

```cpp
// Tests/src/SceneFileTests.cpp
// Chapter 59: Scene Files — a scene survives the way through its file, also through a bad one.
// Meshes and textures need OpenGL, so the scenes here have none.

#include <doctest.h>

#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Scene.h>
#include <VizEngine/Core/SceneFile.h>
#include <VizEngine/Core/UUID.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <set>
#include <string>

namespace fs = std::filesystem;
using namespace VizEngine;

struct TestPointer { entt::entity Target = entt::null; };

// A scene file in a folder of its own. The folder is deleted at the end of each test
struct SceneFileFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheSceneTests";
	fs::path File = Folder / "test.scene";
	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();

	SceneFileFixture()
	{
		static const bool s_Once = []
		{
			ComponentRegistry::Register<TestPointer>("TestPointer").Field("Target", &TestPointer::Target);
			return true;
		}();
		(void)s_Once;
		fs::remove_all(Folder);
	}
	~SceneFileFixture() { fs::remove_all(Folder); }

	entt::entity Add(const std::string& name, entt::entity parent = entt::null)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity);
		TestScene.SetParent(entity, parent);
		return entity;
	}

	entt::entity Find(const std::string& name)
	{
		for (auto [entity, other] : Registry.view<Name>().each())
			if (other.Value == name) return entity;
		return entt::null;
	}

	std::string Read() const
	{
		std::ifstream stream(File);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}

	bool Load(const std::string& text)
	{
		fs::create_directories(Folder);
		std::ofstream(File) << text;
		return LoadScene(File, TestScene);
	}

	// "Lamp(Bulb(),Shade())" for each root
	std::string Tree(entt::entity entity)
	{
		std::string text = Registry.get<Name>(entity).Value + "(";
		for (entt::entity child : TestScene.GetChildren(entity)) text += Tree(child);
		return text + ")";
	}
	std::string Tree()
	{
		std::string text;
		for (entt::entity root : TestScene.GetRoots()) text += Tree(root);
		return text;
	}
};

TEST_CASE("A UUID survives as text")
{
	std::set<UUID> ids;
	for (int i = 0; i < 1000; i++)
	{
		const UUID id = UUID::Create();
		const std::string text = id.ToText();
		REQUIRE(text.size() == 36);
		CHECK(text[14] == '4');  // The version
		CHECK(std::string("89ab").find(text[19]) != std::string::npos);
		CHECK(UUID::FromText(text) == id);
		ids.insert(id);
	}
	CHECK(ids.size() == 1000);

	const auto id = UUID::FromText("F47AC10B-58cc-4372-a567-0e02b2c3d479");
	REQUIRE(id);
	CHECK(id->High == 0xf47ac10b58cc4372ull);
	CHECK(id->Low == 0xa5670e02b2c3d479ull);
	for (const char* text : { "", "f47ac10b", "f47ac10b-58cc-4372-a567-0e02b2c3d47", "f47ac10b-58cc-4372-a567-0e02b2c3d47g",
		"f47ac10b058cc-4372-a567-0e02b2c3d479", "f47ac10b-58cc-4372-a567-0e02b2c3d4790" })
	{
		CAPTURE(text);
		CHECK_FALSE(UUID::FromText(text));
	}
}

TEST_CASE_FIXTURE(SceneFileFixture, "Save, load and save give the same text")
{
	const entt::entity lamp = Add("Lamp");
	Add("Ground");
	const entt::entity bulb = Add("Bulb", lamp);
	Add("Shade", lamp);
	Registry.get<Transform>(bulb).Position = glm::vec3(0.1f, -2.0f, 1e-7f);
	Registry.emplace<PointLight>(bulb).Range = 4.0f;
	auto& air = Registry.emplace<Atmosphere>(TestScene.Create("Sky"));
	air.UseTime = true;
	air.Hour = 3.3f;
	const Atmosphere before = air;
	TestScene.SetEnabled(lamp, false);
	TestScene.SetActiveCamera(bulb);
	const UUID id = TestScene.GetID(bulb);

	REQUIRE(SaveScene(File, TestScene));
	const std::string text = Read();
	const std::string tree = Tree();
	CHECK(tree == "Lamp(Bulb()Shade())Ground()Sky()");

	REQUIRE(LoadScene(File, TestScene));
	CHECK_FALSE(Registry.valid(lamp));
	CHECK(Tree() == tree);
	CHECK(TestScene.Find(id) == Find("Bulb"));
	CHECK(TestScene.GetActiveCamera() == Find("Bulb"));
	CHECK_FALSE(TestScene.IsEnabled(Find("Lamp")));
	CHECK(Registry.get<PointLight>(Find("Bulb")).Range == 4.0f);
	CHECK(Registry.get<Transform>(Find("Bulb")).Position == glm::vec3(0.1f, -2.0f, 1e-7f));
	CHECK(Registry.get<Atmosphere>(Find("Sky")) == before);

	REQUIRE(SaveScene(File, TestScene));
	CHECK(Read() == text);
}

TEST_CASE_FIXTURE(SceneFileFixture, "The order does not depend on what was deleted")
{
	const entt::entity first = Add("A");
	for (const char* name : { "B", "C", "D" }) Add(name);
	TestScene.Remove(first);  // EnTT puts the last one in its place
	Add("E");
	CHECK(Tree() == "B()C()D()E()");

	REQUIRE(SaveScene(File, TestScene));
	REQUIRE(LoadScene(File, TestScene));
	CHECK(Tree() == "B()C()D()E()");
}

TEST_CASE_FIXTURE(SceneFileFixture, "A reference finds its target again")
{
	const entt::entity a = Add("A");
	const entt::entity b = Add("B");
	const entt::entity c = Add("C");
	const entt::entity gone = Add("Gone");
	Registry.emplace<TestPointer>(a, b);     // Forwards
	Registry.emplace<TestPointer>(b, a);     // Backwards
	Registry.emplace<TestPointer>(c, gone);  // To nothing
	TestScene.Remove(gone);

	REQUIRE(SaveScene(File, TestScene));
	REQUIRE(LoadScene(File, TestScene));
	CHECK(Registry.get<TestPointer>(Find("A")).Target == Find("B"));
	CHECK(Registry.get<TestPointer>(Find("B")).Target == Find("A"));
	CHECK(Registry.get<TestPointer>(Find("C")).Target == entt::entity(entt::null));
}

TEST_CASE_FIXTURE(SceneFileFixture, "A copied branch points to itself")
{
	const entt::entity outside = Add("Outside");
	const entt::entity root = Add("Root");
	const entt::entity child = Add("Child", root);
	Registry.emplace<TestPointer>(root, child);
	Registry.emplace<TestPointer>(child, outside);

	const entt::entity copy = TestScene.Duplicate(root);
	const entt::entity childCopy = TestScene.GetChildren(copy).front();
	CHECK(Registry.get<TestPointer>(copy).Target == childCopy);
	CHECK(Registry.get<TestPointer>(childCopy).Target == outside);
	CHECK(Registry.get<TestPointer>(root).Target == child);
	CHECK(TestScene.GetID(copy) != TestScene.GetID(root));
}

TEST_CASE_FIXTURE(SceneFileFixture, "What is transient is not in the file")
{
	const entt::entity made = Add("Made");
	Registry.emplace<Transient>(made);
	Add("Below", made);
	Registry.emplace<TestPointer>(Add("Kept"), made);
	Registry.emplace<Transform>(Registry.create());  // Nobody gave it an ID, but it is part of the scene

	REQUIRE(SaveScene(File, TestScene));
	REQUIRE(LoadScene(File, TestScene));
	CHECK(Registry.view<Identity>().size() == 2);
	CHECK(Registry.get<TestPointer>(Find("Kept")).Target == entt::entity(entt::null));
}

TEST_CASE_FIXTURE(SceneFileFixture, "Entities still share a material after loading")
{
	auto shared = std::make_shared<Material>(glm::vec4(0.1f, 0.2f, 0.3f, 1.0f), 0.6f, 0.7f);
	shared->Name = "Shared";
	Registry.emplace<MeshRenderer>(Add("A")).Surface = shared;
	Registry.emplace<MeshRenderer>(Add("B"));
	Registry.emplace<MeshRenderer>(Add("C")).Surface = shared;

	REQUIRE(SaveScene(File, TestScene));
	REQUIRE(LoadScene(File, TestScene));
	const auto& surface = Registry.get<MeshRenderer>(Find("A")).Surface;
	CHECK(surface != shared);
	CHECK(surface == Registry.get<MeshRenderer>(Find("C")).Surface);
	CHECK(surface != Registry.get<MeshRenderer>(Find("B")).Surface);
	CHECK(surface->Name == "Shared");
	CHECK(surface->BaseColor == shared->BaseColor);
	CHECK(surface->Roughness == 0.7f);
}

TEST_CASE_FIXTURE(SceneFileFixture, "Unknown components are kept, also in a copy")
{
	REQUIRE(Load(R"({ "Version": 1, "Entities": [ { "ID": "f47ac10b-58cc-4372-a567-0e02b2c3d479", "Components": {
		"Name": { "Value": "Door" }, "FromAPlugin": { "Speed": 0.3, "Names": ["a", "b"] } } } ] })"));
	const entt::entity copy = TestScene.Duplicate(Find("Door"));
	TestScene.Remove(TestScene.GetRoots().front());
	REQUIRE(Registry.valid(copy));

	REQUIRE(SaveScene(File, TestScene));
	const std::string text = Read();
	CHECK(text.find("\"FromAPlugin\"") != std::string::npos);
	CHECK(text.find("\"Speed\": 0.3,") != std::string::npos);
}

TEST_CASE_FIXTURE(SceneFileFixture, "A file with mistakes loads as far as possible")
{
	const std::string a = "00000000-0000-4000-8000-00000000000a", b = "00000000-0000-4000-8000-00000000000b";
	const std::string end = R"(", "Components": { "Transform": {}, "Name": { "Value": )";
	REQUIRE(Load(R"({ "Version": 1, "Camera": 7, "Materials": [ 5 ], "Entities": [ 3, {},
		{ "ID": ")" + a + R"(", "Parent": ")" + b + end + R"("A" } } },
		{ "ID": ")" + b + R"(", "Parent": ")" + a + end + R"("B" } } },
		{ "ID": ")" + a + R"(", "Parent": "nobody)" + end + R"("Twin" }, "TestPointer": { "Target": "x" }, "MeshRenderer": { "Material": 9 } } }
		] })"));

	CHECK(Registry.view<Identity>().size() == 5);
	CHECK(TestScene.GetParent(Find("A")) == Find("B"));   // The first one wins, the second would be a circle
	CHECK(TestScene.GetParent(Find("B")) == entt::entity(entt::null));
	CHECK(TestScene.GetID(Find("A")).ToText() == a);
	CHECK(TestScene.GetID(Find("Twin")).ToText() != a);
	CHECK(Registry.get<MeshRenderer>(Find("Twin")).Surface != nullptr);
	CHECK(TestScene.GetActiveCamera() == entt::entity(entt::null));
	CHECK_FALSE(TestScene.IsBelow(TestScene.GetActiveCamera(), Find("A")));
}

TEST_CASE_FIXTURE(SceneFileFixture, "A broken file leaves the scene alone")
{
	const entt::entity entity = Add("Still here");
	CHECK_FALSE(LoadScene(File, TestScene));  // There is no file yet
	for (const char* text : { "", "{ \"Version\": 1, \"Entities\": [", "[]", "{}", "{ \"Version\": 1, \"Entities\": 5 }",
		"{ \"Entities\": [] }", "{ \"Version\": 2, \"Entities\": [] }" })
	{
		CAPTURE(text);
		CHECK_FALSE(Load(text));
		CHECK(Registry.valid(entity));
	}
}
```

The most useful one is **"Save, load and save give the same text"**. It does not have to know what is in the text. If you add a component one day and forget something, it can find that.

---

## Step 9: Delete the Code

Start the program once more, so that the file is up to date. Look at it, because it will be the only place where the scene is.

Now `OnCreate()` can lose more than half of its lines:

**Replace `OnCreate()` in `Sandbox/src/SandboxApp.cpp`:**

```cpp
	void OnCreate() override
	{
		// =========================================================================
		// Scene
		// =========================================================================
		RegisterComponents();
		m_Scene.GetRegistry().on_destroy<Hover>().connect<&Sandbox::OnHoverRemoved>();

		// Everything else that is in the scene is in this file (Chapter 59)
		VizEngine::LoadScene(VizEngine::Paths::Resolve(SceneFile), m_Scene);
		CreateGenerated();
		if (const auto roots = m_Scene.GetRoots(); !roots.empty())
			m_SelectedObject = roots.front();

		// =========================================================================
		// Load Assets
		// =========================================================================
		m_DefaultLitShader = std::make_shared<VizEngine::Shader>("resources/shaders/defaultlit.shader");
		m_InstancedShader = std::make_shared<VizEngine::Shader>("resources/shaders/instanced.shader");

		// =========================================================================
		// Material System Setup (Chapter 42)
		// =========================================================================
		m_PBRMaterial = std::make_shared<VizEngine::PBRMaterial>(m_DefaultLitShader, "Scene PBR Material");

		// =========================================================================
		// Create Scene Renderer (Chapter 43)
		// =========================================================================
		m_SceneRenderer = std::make_unique<VizEngine::SceneRenderer>(m_WindowWidth, m_WindowHeight);

		// Wire up external resources
		m_SceneRenderer->SetPBRMaterial(m_PBRMaterial);

		// Outline settings
		auto outlineShader = std::make_shared<VizEngine::Shader>("resources/shaders/outline.shader");
		m_SceneRenderer->SetOutlineShader(outlineShader);
		m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
		m_SceneRenderer->SetOutlineColor(m_OutlineColor);
		m_SceneRenderer->SetOutlineScale(m_OutlineScale);
		m_SceneRenderer->SetSelectedObject(m_SelectedObject);
		m_SceneRenderer->SetInstancedShader(m_InstancedShader);

		// Color grading LUT (Chapter 41)
		if (auto* postProcess = m_SceneRenderer->GetPostProcess())
			postProcess->SetColorGradingLUT(CreateTealOrangeLUT());

		// Render path and quality level, as the user left them (Chapter 55b)
		m_SceneRenderer->ApplyGraphics(VizEngine::Engine::Get().GetGraphicsSettings());

		VP_INFO("Scene Renderer initialized: {}", m_SceneRenderer->GetRenderPathName());
	}
```

**Delete these functions from `Sandbox/src/SandboxApp.cpp`:**

- `CreateVase()`
- `CreateLamp()`
- `CreateEnvironments()`

Build, and start the program. It looks as before.

### The first change without C++

From now on, you change the scene in the program. Let us do that with the duck. Set **Animation Speed** in **Scene Controls** to 0, so that nothing moves while you work. Then select **Duck**:

1. Press **Remove** in **Spin**.
2. Add **LookAt**, with **Lamp** as the **Target** and a **Front** of 90.
3. Open **Scene** and press **Save Scene**.

![The inspector shows the component LookAt of the duck, with Lamp as the Target and a Front of 90](../images/59-inspector.png)

Close the program and start it again. The duck watches the lamp.

Your file is as good as ours. The IDs are different, and we have rounded a few numbers. If you want to have exactly the scene from this book, download it:

```bash
# Windows
curl.exe -L -o Sandbox\assets\scenes\sandbox.scene https://github.com/altpsyche/vis-psyche/raw/0353d1261c4ee91ac0346abe500b281604c32117/Sandbox/assets/scenes/sandbox.scene

# Linux
curl -L -o Sandbox/assets/scenes/sandbox.scene https://github.com/altpsyche/vis-psyche/raw/0353d1261c4ee91ac0346abe500b281604c32117/Sandbox/assets/scenes/sandbox.scene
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

### Check it

1. **Go back.** Move a few objects and delete the sphere. Press **Load Scene**. Everything is as in the file.
2. **Share a material.** Press **Add Sphere** and **Duplicate**. Save and load. Change the color of one sphere, and the other one changes too.
3. **Break a reference.** Delete **Lamp Pivot**. The lamp goes with it, and the duck stops where it is. Do not save.
4. **Lose a mesh.** In the file, change `"builtin/cube"` of **Cube** to `"builtin/cub"`. After **Load Scene**, there is a pink cube, and its ID is in red at the top of **Settings**. Save, look at the file, and the wrong ID is still there. Correct it and load again.
5. **Add something unknown.** Write `"Wobble": { "Speed": 3 },` in front of a `"Transform"`. Load, save, and look: it is still there. The log has a warning.
6. **Break the file.** Delete the first `{`. **Load Scene** writes an error into the log, and the scene stays.

---

## What does it cost?

Measured with 10000 more cubes in the scene, each with a mesh, a material and a `LookAt`:

| | Release | Debug |
|---|---|---|
| Save | 37 ms | 438 ms |
| Load | 48 ms | 664 ms |

The file has 6.7 MB. Most of it is spaces and line breaks. The Sandbox scene has 22 entities and 16 KB.

We also loaded the scene 351 times in one run. The program needed as much memory as at the beginning, and the picture was the same as after a single load.

**Is the loaded scene exactly the same?** Almost. Ten pixels of the picture differ by up to 2 of 255, which you cannot see. The reason is that the file has degrees and the memory has radians, so the last digit of a number can change on the way. An angle of 0.08, for example, comes back as 0.080000006. This happens only once. After that, saving and loading does not change the text any more.

---

## Limits of the Method

- **The scene is saved as it is now.** If the lamp is halfway around the sphere, it will start there. Set **Animation Speed** to 0 and load, if you want to edit the original.
- **No question about unsaved changes.** **Load Scene** and closing the window throw them away.
- **Material files are not saved with the scene.** If you change `gold.material` in the inspector, press **Save** at the material. Changes to a material inside a glTF file are lost.
- **Models are saved as entities.** If somebody adds a node to the glTF file later, it does not appear in the scene.
- **One scene at a time.**
- **References inside unknown components** are only text for us. `Duplicate()` cannot translate them.
- **A repaired mesh file** is not reloaded. Start the program again.
- **Two active environments** are still a bad idea. The renderer takes the newest, and after loading that can be another one than before.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A reference works only if the target comes first in the file | Components are read while the entities are created | Create all entities first |
| Children are at the wrong place after loading | `SetParent()` with `keepWorld`. It changes numbers that were already right | Pass `false` |
| Two entities with the same ID after **Duplicate** | `Identity` was registered, and so it was copied | `Ignore<Identity>()` |
| A copied object still points into the original | The references were not translated | The second loop in `Duplicate()` |
| The object list has another order after a deletion | A view has the order of the storage | `GetRoots()` |
| The sliders of the light jump back to old values after loading | The panel has a copy of the values | Read them from the light |
| The program crashes after **Load Scene** | A handle from the old scene is used without `valid()` | Keep the ID and use `Find()` |
| A missing object with a glass material is there, but has no shadow or no normals | One pass still uses `Surface` | `GetSurface()` in every pass |
| The scene is empty, and the log says that the file is missing | The code was deleted before the file was written | Step 7. Your version control has the code |

---

## Milestone

**Chapter 59 Complete — Scene Files**

At this point, your engine has:

**Names that last** for entities, meshes, materials and skies.

**References** between entities, which survive saving, loading and copying.

**A scene file** that people can read, edit and compare, and that loses nothing when a file is missing or a component is unknown.

**A Sandbox without a scene in its code.**

---

## Exercises

1. **A scene without the program.** Write a scene file in a text editor: a ground, two cubes, a sun, an environment and a camera. Use only the names that you find in `sandbox.scene`. *Check:* load it, save it under another name, and compare the two files. Explain each difference.
2. **Unsaved changes.** Show whether the scene has changed since it was saved. The simplest way is to compare the text that **Save Scene** would write with the one that it wrote last. *Check:* set **Animation Speed** to 0 and save. Change a value and change it back. Then let the objects spin again: why does the scene never stay unchanged, and what would you leave out of the comparison?

---

## What's Next

A scene file contains a whole scene. But a lamp with its pivot and its light is something that you want to use ten times, in three scenes.

**Chapter 60: Prefabs** saves a branch of the scene as a file, and adds copies of it.

> **Next:** [Chapter 60: Prefabs](60_Prefabs.md)

> **Previous:** [Chapter 58d: Day and Night](58d_DayAndNight.md)

> **Index:** [Table of Contents](INDEX.md)
