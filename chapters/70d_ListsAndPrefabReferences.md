\newpage

# Chapter 70d: Lists and Prefab References

Our small game has two levels, and somebody has placed each car in them by hand. The third one should fill its street by itself, with cars that are different each time. For this, a component needs a list of prefabs. In this chapter, a field can be a list, a prefab or a scene, and the inspector can edit all of them.

---

## Introduction

This is the component that DuckDuckRun needs:

```cpp
struct Lane : public Behaviour
{
	std::vector<std::shared_ptr<const Prefab>> Cars;
	float Speed = 3.0f;
};
```

C++ has no problem with it. But `ComponentRegistry::Register<Lane>("Lane").Field("Cars", &Lane::Cars)` does not compile, because no field can have this type. Two things are new in it:

1. **A list.** All fields so far have exactly one value. The number of cars is not known when we write the code.
2. **A prefab.** A field can point to a mesh, a material or an entity (**Chapter 58** and **Chapter 59**), but not to a file with a whole branch of entities.

And there is a third one next to it. The component `Level` has the field `Next` with the path of the next scene. It is a plain text. If you make a typing error in it, you notice it when the duck has reached the rug.

**This chapter's solution** makes a list one more type of a field. Each place that works with fields gets to the elements with the code that it has for single values.

The idea to keep from this chapter:

> **A list is one field with many values. Whatever works for one value has to work for each element.**

---

## What We're Building

![The editor with a third level of DuckDuckRun. The street in the room is empty. Six lanes are in the tree, and the first one is selected. The inspector shows its component Lane with a list of three cars, a speed and two gaps](../images/70d-lane.png)

| Class / File | Description |
|---|---|
| **ComponentRegistry** update | `FieldValue` with lists, prefabs and scenes. `ForEachValue()` visits all values of one type. |
| **SceneLink** | The path of a scene, as a type of its own. |
| **ComponentFile** update | Reads and writes lists. |
| **KeptReferences** update | A reference that waits for a missing prefab can be in a list. |
| **Prefab** update | `AddPrefab()` takes the value of a field. A field can point to a missing file. |
| **FieldEditing** update | One element of a list, for several entities. `Arrange()` for all changes of the list itself. |
| **FieldWidgets** update | Widgets for a list, a prefab and a scene. |
| **InspectorPanel** update | A line for each element. You can drag them to another place. |
| **DuckDuckRun** | `Lane`, and a third level. |

---

## Background

### One type becomes two

A `FieldValue` is a pointer to one value. For each type `T` that a field can have, it can now be a `T*` or a `std::vector<T>*`. The code that handles a field is a `std::visit()` with one function per type, so it needs one more function, and that one is a template:

```cpp
template <typename Element>
void operator()(std::vector<Element>* list) const
{
	for (Element& element : *list) (*this)(&element);
}
```

It calls the function for one value, which we have already. This is why a list can have elements of each type without a line for each of them.

### Two ways to ask

Not all code uses `std::visit()`. Some of it looks for one type:

```cpp
if (auto* const* target = std::get_if<entt::entity*>(&value))
```

The two ways fail differently. A visitor without a function for lists does not compile. The code with `std::get_if()` compiles, runs, and finds nothing in a list. If you duplicate a door with a list of locks, the new door still opens the old locks, and nobody gets a message.

The engine and the editor have ten such places. We need a function for them that finds a single value and the elements of a list in the same way.

### What a list is in a copy

A copy of a prefab saves only what is different (**Chapter 60**). For a list, there are two answers:

| | The whole list | Each element |
|---|---|---|
| The copy saves | All elements | "Number 2 is a green car" |
| The prefab gets a new element at the end | The copy does not have it | The copy has it |
| The prefab gets a new element at the start | The copy does not have it | Number 2 is another element now, and the change is at the wrong one |

The last line decides. An element has no ID, only a number, and the number says nothing about what it means. So one changed element makes the whole list a change of the copy, with one mark and one way back.

### Why a pointer to a prefab, and not a path?

A scene is only a path, because `SceneRuntime` loads it at the moment when it is needed, and nobody should have two of them in memory.

A prefab is different. After a scene switch, `Assets::RemoveUnused()` frees everything that nobody holds (**Chapter 65**). With only a path, the first car would read its file in the middle of the game. A `std::shared_ptr<const Prefab>` keeps the prefab, as a mesh field keeps its mesh.

---

## Step 1: A Field with Many Values

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 	class Mesh;
 	class Sky;

+	// For each type, a pointer to one value and a pointer to a list of them (Chapter 70d).
+	// Not for bool: std::vector<bool> stores bits, and there is no pointer to a bit
+	template <typename... Types>
+	using WithLists = std::variant<bool*, Material::AlphaMode*, Types*..., std::vector<Types>*...>;
+
 	// Points to one field of one component. These are the types that a field can have
-	using FieldValue = std::variant<float*, int*, bool*, std::string*, glm::vec3*,
-		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*, entt::entity*, MessageName*,
-		glm::vec4*, std::shared_ptr<Texture>*, Material::AlphaMode*>;  // Chapter 70c: a vec4 is a color with alpha
+	using FieldValue = WithLists<float, int, std::string, glm::vec3, glm::vec4,  // A vec4 is a color with alpha (Chapter 70c)
+		std::shared_ptr<Mesh>, std::shared_ptr<Material>, std::shared_ptr<Sky>, std::shared_ptr<Texture>,
+		entt::entity, MessageName, std::shared_ptr<const Prefab>, SceneLink>;
+
+	// The type of one value of a field (Chapter 70d)
+	template <typename Value> struct ElementOf { using Type = Value; };
+	template <typename Value> struct ElementOf<std::vector<Value>> { using Type = Value; };
+
+	// A new element of a list (Chapter 70d). An entity with the number 0 would be a real one
+	template <typename Type>
+	Type MakeElement()
+	{
+		if constexpr (std::is_same_v<Type, entt::entity>)
+			return entt::null;
+		else
+			return Type();
+	}
+
+	/**
+	 * Visits all values of one type in a field: the value itself, each element of a list, or nothing if the type is another one (Chapter 70d).
+	 * @param function Gets the value and its number in the list, or -1
+	 */
+	template <typename Type, typename Function>
+	void ForEachValue(const FieldValue& field, const Function& function)
+	{
+		if (auto* const* value = std::get_if<Type*>(&field))
+			function(**value, -1);
+		else if (auto* const* list = std::get_if<std::vector<Type>*>(&field))
+		{
+			for (size_t i = 0; i < (*list)->size(); i++)
+				function((**list)[i], static_cast<int>(i));
+		}
+	}

 	// Limits for the mouse in the inspector. Code and files can set other values
 	struct FieldRange
...
 		std::string Help = {};  // Appears under the mouse (Chapter 67c)
 		bool IsMaterial = false;  // In a file, it can be the number of a material (Chapter 69d)
 		TextureUse Use = TextureUse::Data;  // Of a texture (Chapter 70c)
+		bool IsList = false;  // The rest describes each element (Chapter 70d)
 	};

 	// A function of a behaviour that gets a message (Chapter 66b)
...
 		template <typename Value, typename Owner>
 		ComponentBuilder& Field(const std::string& name, Value Owner::* member, const FieldRange& range = {})
 		{
+			using Element = typename ElementOf<Value>::Type;
+			static_assert(std::is_constructible_v<FieldValue, Value*>, "A field cannot have this type. There are no lists of bool");
 			// The compiler knows the type here. Later there is only a void*
 			auto get = [member](void* component) { return FieldValue(&(static_cast<Component*>(component)->*member)); };
 			m_Type.Fields.push_back({ name, get, range });
-			m_Type.Fields.back().IsMaterial = std::is_same_v<Value, std::shared_ptr<Material>>;
+			m_Type.Fields.back().IsMaterial = std::is_same_v<Element, std::shared_ptr<Material>>;
+			m_Type.Fields.back().IsList = !std::is_same_v<Element, Value>;
 			return *this;
 		}

 		// An angle in radians. People see and write degrees
-		ComponentBuilder& Degrees(const std::string& name, glm::vec3 Component::* member)
-		{
+		template <typename Value, typename Owner>
+		ComponentBuilder& Degrees(const std::string& name, Value Owner::* member)
+		{
+			static_assert(std::is_same_v<typename ElementOf<Value>::Type, glm::vec3>, "Angles are a vec3");
 			Field(name, member, { 0.0f, 0.0f, 1.0f });
 			m_Type.Fields.back().Degrees = true;
 			return *this;
 		}

 		// A color from 0 to 1. The picker cannot set brighter ones (Chapter 58b)
-		ComponentBuilder& Color(const std::string& name, glm::vec3 Component::* member)
-		{
+		template <typename Value, typename Owner>
+		ComponentBuilder& Color(const std::string& name, Value Owner::* member)
+		{
+			static_assert(std::is_same_v<typename ElementOf<Value>::Type, glm::vec3>, "A color is a vec3. A vec4 is always one, with alpha");
 			Field(name, member);
 			m_Type.Fields.back().Color = true;
 			return *this;
 		}

 		// The same image can be a color or data. Loading has to know which (Chapter 56b)
-		ComponentBuilder& Texture(const std::string& name, std::shared_ptr<VizEngine::Texture> Component::* member, TextureUse use)
-		{
+		template <typename Value, typename Owner>
+		ComponentBuilder& Texture(const std::string& name, Value Owner::* member, TextureUse use)
+		{
+			static_assert(std::is_same_v<typename ElementOf<Value>::Type, std::shared_ptr<VizEngine::Texture>>, "This field is no texture");
 			Field(name, member);
 			m_Type.Fields.back().Use = use;
 			return *this;
...
 		template <typename Value, typename Owner>
 		ComponentBuilder& Choice(const std::string& name, Value Owner::* member, const std::vector<std::string>& choices)
 		{
-			static_assert(std::is_same_v<Value, int> || std::is_same_v<Value, Material::AlphaMode>, "Only a number or the mode of a material can have names");
+			static_assert(std::is_same_v<typename ElementOf<Value>::Type, int> || std::is_same_v<Value, Material::AlphaMode>, "Only a number or the mode of a material can have names");
 			Field(name, member);
 			m_Type.Fields.back().Choices = choices;
 			return *this;
```

**`WithLists`** writes the variant for us. `Types*...` becomes a pointer for each type, and `std::vector<Types>*...` a pointer to a list of each type. So nobody can add a type and forget its list.

**`bool` is not in the list of types.** `std::vector<bool>` is a special case of C++. It stores eight values in one byte, and there is no pointer to a single bit. The `static_assert` in `Field()` says this in one sentence. Without it, the compiler answers with a page about `std::variant`.

**`MakeElement()`** looks unnecessary, because a new `float` is simply 0. But an `entt::entity` that is 0 is the first entity of the scene. A new element would silently point to the camera.

**`IsMaterial` and `Use` describe the element**, as the limits, the names of a choice and the other notes do. A list of angles is in degrees because each of its angles is.

Two elements have to be comparable, or two lists are not:

**Update `VizEngine/src/VizEngine/Core/Messages.h`:**

```diff
 	struct MessageName
 	{
 		std::string Value;
+		bool operator==(const MessageName&) const = default;  // Chapter 70d
 	};

 	// A message that has a name
```

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff

 namespace VizEngine
 {
+    // Another scene, as a field of a component (Chapter 70d). Empty: none. Nobody keeps it loaded
+    struct SceneLink
+    {
+        std::string Path;  // For SceneRuntime::SwitchScene()
+        bool operator==(const SceneLink&) const = default;
+    };
+
     /**
      * Scene owns the entities of the scene and their components (Chapter 51).
      *
```

`SceneLink` contains nothing but a text. It is there for its type. The inspector can offer a list of scenes, and every other piece of code can see that this text is a file.

The engine does not compile now. Its two visitors do not know the new types, and this is the error that we want.

---

## Step 2: Lists in Files

In a file, a list is a JSON list. That looks like this in a scene:

```json
"Lane": { "Cars": [ "assets/prefabs/night_car.prefab", null, "assets/prefabs/car.prefab" ], "Speed": 3.5 }
```

The ID of a prefab is its path:

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 		static std::string FindID(const std::shared_ptr<Material>& material);
 		static std::string FindID(const std::shared_ptr<Texture>& texture);
 		static std::string FindID(const std::shared_ptr<Sky>& sky);
+		static std::string FindID(const std::shared_ptr<const Prefab>& prefab);  // Its path, also of an older version (Chapter 70d)

 		struct Entry
 		{
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 		return "";
 	}

+	std::string Assets::FindID(const std::shared_ptr<const Prefab>& prefab)
+	{
+		return prefab ? prefab->Path : "";
+	}
+
 	// One pointer is ours. The model does not know who has a pointer to it, only who uses its parts
 	static long CountUsers(const std::shared_ptr<Model>& model)
 	{
```

**Chapter 69d** remembers references to parts of a missing prefab, by the name of the field. In a list, the number belongs to the name:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 	struct KeptReferences
 	{
 		std::map<std::string, UUID> IDs;
+
+		// "Door.Lock", or "Door.Locks.2" for an element of a list (Chapter 70d)
+		static std::string GetKey(const std::string& component, const std::string& field, int element = -1)
+		{
+			return component + "." + field + (element < 0 ? "" : "." + std::to_string(element));
+		}
+		void Forget(const std::string& component, const std::string& field)  // With all its elements
+		{
+			const std::string key = GetKey(component, field);
+			std::erase_if(IDs, [&](const auto& kept) { return kept.first == key || kept.first.starts_with(key + "."); });
+		}
 	};

 	// The entity belongs below a missing part. Scene::SetParent() removes it
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 #include "ComponentRegistry.h"
 #include "Components.h"
 #include "JsonFiles.h"
+#include "Paths.h"
 #include "VizEngine/Log.h"

 #include <algorithm>
...
 		void operator()(const bool* value) const { Object[Field.Name] = *value; }
 		void operator()(const std::string* value) const { Object[Field.Name] = *value; }
 		void operator()(const MessageName* value) const { Object[Field.Name] = value->Value; }  // Chapter 66b
+		void operator()(const SceneLink* value) const { Object[Field.Name] = value->Path; }     // Chapter 70d

 		void operator()(const glm::vec3* value) const
 		{
...
 				VP_CORE_WARN("\"{}\" points to an entity that is not saved", Field.Name);
 		}

-		template <typename Asset>  // Mesh, Material, Sky or Texture
+		// Each element as if it were a field of its own (Chapter 70d)
+		template <typename Element>
+		void operator()(const std::vector<Element>* list) const
+		{
+			json all = json::array();
+			for (const Element& element : *list)
+			{
+				json object = json::object();
+				FieldWriter{ Field, object, Registry, Context }(&element);
+				all.push_back(object.value(Field.Name, json()));  // null keeps the place of an empty element
+			}
+			Object[Field.Name] = std::move(all);
+		}
+
+		template <typename Asset>  // Mesh, Material, Sky, Texture or Prefab
 		void operator()(const std::shared_ptr<Asset>* value) const
 		{
 			if (!*value) return;
...
 			else if (Entry.is_null()) *value = entt::null;
 			else Warn("the ID of an entity in this scene");
 		}
+
+		// Chapter 70d
+		void operator()(std::shared_ptr<const Prefab>* value) const
+		{
+			if (Entry.is_string()) *value = Assets::GetPrefab(Entry.get<std::string>());  // The log says so if it is missing
+			else if (Entry.is_null()) *value = nullptr;
+			else Warn("the path of a prefab");
+		}
+
+		void operator()(SceneLink* value) const
+		{
+			(*this)(&value->Path);
+			if (!value->Path.empty() && !std::filesystem::exists(Paths::Resolve(value->Path)))
+				VP_CORE_WARN("\"{}\" points to a scene that does not exist: {}", Field.Name, value->Path);
+		}
+
+		// The whole list is replaced. What cannot be read keeps its place, but is empty
+		template <typename Element>
+		void operator()(std::vector<Element>* list) const
+		{
+			if (!Entry.is_array())
+			{
+				Warn("a list");
+				return;
+			}
+			std::vector<Element> elements(Entry.size(), MakeElement<Element>());
+			for (size_t i = 0; i < elements.size(); i++)
+				if (!Entry[i].is_null()) FieldReader{ Field, Entry[i], Context }(&elements[i]);
+			*list = std::move(elements);
+		}
 	};

-	// The ID that a scene file has for this field, if it points to a part whose prefab is missing (Chapter 69d)
+	// The IDs that a scene file has for this field, if it points to parts whose prefab is missing (Chapter 69d)
 	static bool WriteKept(json& object, const entt::registry& registry, entt::entity entity, const std::string& type,
+		const ComponentField& field, const FieldValue& value, FileContext& context)
+	{
+		const auto* kept = registry.try_get<KeptReferences>(entity);
+		if (!kept) return false;
+		std::map<int, UUID> missing;  // By the number in a list (Chapter 70d)
+		ForEachValue<entt::entity>(value, [&](entt::entity target, int element)
+		{
+			const auto id = kept->IDs.find(KeptReferences::GetKey(type, field.Name, element));
+			if (!registry.valid(target) && id != kept->IDs.end()) missing[element] = id->second;
+		});
+		if (missing.empty()) return false;
+		if (!context.KeepsMissing)
+		{
+			if (!context.IsQuiet) VP_CORE_WARN("\"{}\" points to a part of a missing prefab, so it is empty in this file", field.Name);
+			return false;
+		}
+
+		std::visit(FieldWriter{ field, object, registry, context }, value);  // The other elements
+		for (const auto& [element, id] : missing)
+			(element < 0 ? object[field.Name] : object[field.Name][element]) = id.ToText();
+		return true;
+	}
+
+	// Remembers IDs that nobody has, and takes them out of the entry
+	static void ReadKept(json& entry, entt::registry& registry, entt::entity entity, const std::string& type,
 		const ComponentField& field, const FieldValue& value, const FileContext& context)
 	{
-		auto* const* target = std::get_if<entt::entity*>(&value);
-		const auto* kept = registry.try_get<KeptReferences>(entity);
-		if (!target || registry.valid(**target) || !kept) return false;
-		const auto id = kept->IDs.find(type + "." + field.Name);
-		if (id == kept->IDs.end()) return false;
-
-		if (context.KeepsMissing)
-			object[field.Name] = id->second.ToText();
-		else if (!context.IsQuiet)
-			VP_CORE_WARN("\"{}\" points to a part of a missing prefab, so it is empty in this file", field.Name);
-		return context.KeepsMissing;
-	}
-
-	static bool ReadKept(const json& entry, entt::registry& registry, entt::entity entity, const std::string& type,
-		const ComponentField& field, const FieldValue& value, const FileContext& context)
-	{
-		auto* const* target = std::get_if<entt::entity*>(&value);
-		if (!target) return false;
-
-		const std::string name = type + "." + field.Name;
-		if (auto* kept = registry.try_get<KeptReferences>(entity)) kept->IDs.erase(name);
-		const auto id = entry.is_string() ? UUID::FromText(entry.get<std::string>()) : std::nullopt;
-		if (!context.KeepsMissing || !id || context.Entities.contains(*id)) return false;
-		registry.get_or_emplace<KeptReferences>(entity).IDs[name] = *id;
-		**target = entt::null;
-		return true;
+		const bool isList = std::holds_alternative<std::vector<entt::entity>*>(value);
+		if (!isList && !std::holds_alternative<entt::entity*>(value)) return;
+
+		if (auto* kept = registry.try_get<KeptReferences>(entity)) kept->Forget(type, field.Name);
+		if (!context.KeepsMissing) return;
+		const auto keep = [&](json& each, int element)
+		{
+			const auto id = each.is_string() ? UUID::FromText(each.get<std::string>()) : std::nullopt;
+			if (!id || context.Entities.contains(*id)) return;
+			registry.get_or_emplace<KeptReferences>(entity).IDs[KeptReferences::GetKey(type, field.Name, element)] = *id;
+			each = nullptr;
+		};
+		if (!isList)
+			keep(entry, -1);
+		else if (entry.is_array())  // Chapter 70d
+		{
+			for (size_t i = 0; i < entry.size(); i++)
+				keep(entry[i], static_cast<int>(i));
+		}
 	}

 	json WriteFields(const ComponentType& type, entt::registry& registry, entt::entity entity, FileContext& context)
...
 			void* component = type->Find(registry, entity);
 			for (const ComponentField& field : type->Fields)
 			{
-				const auto entry = object.find(field.Name);
-				if (entry == object.end()) continue;
+				const auto found = object.find(field.Name);
+				if (found == object.end()) continue;
+				json entry = *found;
 				const FieldValue value = field.Get(component);
-				if (!ReadKept(*entry, registry, entity, name, field, value, context))
-					std::visit(FieldReader{ field, *entry, context }, value);
+				ReadKept(entry, registry, entity, name, field, value, context);
+				std::visit(FieldReader{ field, entry, context }, value);
 			}
 		}
 	}
...
 					std::swap(context.Materials, prefabMaterials);

 					// An entity of the prefab has another ID in each copy, so compare the one from the prefab file
-					if (auto* const* target = std::get_if<entt::entity*>(&value); target && registry.valid(**target))
+					ForEachValue<entt::entity>(value, [&](entt::entity target, int element)
 					{
-						if (**target == root)
-							mine[field.Name] = prefab.RootID.ToText();
-						else if (const auto* part = registry.try_get<PrefabPart>(**target))
-							mine[field.Name] = GetPartID(registry, *part, root).ToText();
-					}
+						if (!registry.valid(target)) return;
+						json& id = element < 0 ? mine[field.Name] : mine[field.Name][element];  // Chapter 70d
+						if (target == root)
+							id = prefab.RootID.ToText();
+						else if (const auto* part = registry.try_get<PrefabPart>(target))
+							id = GetPartID(registry, *part, root).ToText();
+					});
 					if (mine.value(field.Name, json()) == inFile->value(field.Name, json())) continue;
 					object[field.Name] = nullptr;  // Stays if there is nothing to write, such as no sky
 				}
```

**`null` keeps the place.** A single field without a value has no entry in the file. If an element had none, all elements behind it would move up by one, and the third lock would become the second.

**Reading does the same with an error.** `[1, "two", 3]` becomes 1, 0 and 3, and the log says what is wrong. The entry replaces the whole list, also if the component has default elements.

**`FieldWriter` writes an element into a small object of its own.** All its functions write to `Object[Field.Name]`. So we give each element an empty object, and take out what is in it. The functions for single values stay as they are.

**`WriteKept()` writes the list first**, and then puts the remembered IDs into the places that are `null`. `ReadKept()` does the opposite: it takes the IDs that nobody has out of the entry, so the reader finds `null` there and does not warn.

The second visitor is the simple inspector of the Sandbox:

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
 			}
 		}

+		// Chapter 70d
+		void operator()(std::shared_ptr<const Prefab>* value) const
+		{
+			std::string id = Assets::FindID(*value);
+			if (UI.InputID(Field.Name.c_str(), id))
+				*value = id.empty() ? nullptr : Assets::GetPrefab(id);
+		}
+
+		void operator()(SceneLink* value) const
+		{
+			std::string path = value->Path;
+			if (UI.InputID(Field.Name.c_str(), path))
+				value->Path = path;
+		}
+
+		// A line for each element. "Cars 2" is the name of its widget
+		template <typename Element>
+		void operator()(std::vector<Element>* list) const
+		{
+			UI.Text("%s: %d", Field.Name.c_str(), static_cast<int>(list->size()));
+			ComponentField field = Field;
+			for (size_t i = 0; i < list->size(); i++)
+			{
+				field.Name = Field.Name + " " + std::to_string(i + 1);
+				FieldDrawer{ UI, Registry, field, Kept, Name + "." + std::to_string(i) }(&(*list)[i]);
+			}
+			if (UI.Button(("Add##" + Field.Name).c_str()))
+				list->push_back(MakeElement<Element>());
+			UI.SameLine();
+			if (UI.Button(("Remove Last##" + Field.Name).c_str()) && !list->empty())
+			{
+				list->pop_back();
+				if (Kept) Kept->erase(Name + "." + std::to_string(list->size()));
+			}
+		}
+
 		// All messages that have a name (Chapter 66b)
 		void operator()(MessageName* value) const
 		{
```

Now the engine compiles again, and the Sandbox too. The program of the editor does not until Step 6, because its widgets have a visitor as well.

---

## Step 3: Whoever Looks for a Type

These are the places from the background. They compiled all the time, and each of them was wrong for lists. A search for `std::get_if` finds most of them. `ForEachValue()` replaces it.

A copied branch points to its own entities (**Chapter 59**):

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
                 for (const ComponentField& field : type.Fields)
                 {
                     const FieldValue value = field.Get(component);
-                    auto* const* reference = std::get_if<entt::entity*>(&value);
-                    if (!reference) continue;
-
-                    const auto target = copies.find(**reference);
-                    if (target != copies.end()) **reference = target->second;
+                    ForEachValue<entt::entity>(value, [&](entt::entity& reference, int)  // Also in a list (Chapter 70d)
+                    {
+                        const auto target = copies.find(reference);
+                        if (target != copies.end()) reference = target->second;
+                    });
                 }
             }
         }
```

Pasted entities use a material that the scene has already, instead of bringing another one (**Chapter 69b**):

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 				for (const ComponentField& field : type.Fields)
 				{
 					const FieldValue value = field.Get(component);
-					auto* const* known = std::get_if<std::shared_ptr<Material>*>(&value);
-					if (!known || !**known || !Assets::FindID(**known).empty()) continue;
-					for (auto& material : materials)
+					ForEachValue<std::shared_ptr<Material>>(value, [&](const std::shared_ptr<Material>& known, int)
 					{
-						if (material->Name == (**known)->Name && WriteMaterial(*material) == WriteMaterial(***known))
-							material = **known;
-					}
+						if (!known || !Assets::FindID(known).empty()) return;
+						for (auto& material : materials)
+						{
+							if (material->Name == known->Name && WriteMaterial(*material) == WriteMaterial(*known))
+								material = known;
+						}
+					});
 				}
 			}
 		}
```

Options in a file stay inside of their limits (**Chapter 67c**):

**Update `VizEngine/src/VizEngine/Core/FieldFile.cpp`:**

```diff
 			for (const ComponentField& field : group.Type.Fields)
 			{
 				const FieldValue value = field.Get(group.Object);
-				if (int* const* number = std::get_if<int*>(&value); number && !field.Choices.empty())
-					**number = std::clamp(**number, 0, static_cast<int>(field.Choices.size()) - 1);
-				else if (field.Range.Min >= field.Range.Max)
-					continue;  // No limits
-				else if (number)
-					**number = std::clamp(**number, static_cast<int>(field.Range.Min), static_cast<int>(field.Range.Max));
-				else if (float* const* real = std::get_if<float*>(&value))
-					**real = std::clamp(**real, field.Range.Min, field.Range.Max);
+				const bool hasLimits = field.Range.Min < field.Range.Max;
+				ForEachValue<int>(value, [&](int& number, int)
+				{
+					if (!field.Choices.empty())
+						number = std::clamp(number, 0, static_cast<int>(field.Choices.size()) - 1);
+					else if (hasLimits)
+						number = std::clamp(number, static_cast<int>(field.Range.Min), static_cast<int>(field.Range.Max));
+				});
+				ForEachValue<float>(value, [&](float& number, int)
+				{
+					if (hasLimits) number = std::clamp(number, field.Range.Min, field.Range.Max);
+				});
 			}
 		}
 	}
```

Prefabs have five of them:

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 			for (const ComponentField& field : type.Fields)
 			{
 				const FieldValue value = field.Get(component);
-				auto* const* material = std::get_if<std::shared_ptr<Material>*>(&value);
-				if (!material) continue;
-
-				const auto other = materials.find(**material);
-				if (other != materials.end()) **material = other->second;
+				ForEachValue<std::shared_ptr<Material>>(value, [&](std::shared_ptr<Material>& material, int)
+				{
+					const auto other = materials.find(material);
+					if (other != materials.end()) material = other->second;
+				});
 			}
 		}
 	}
...
 				for (const ComponentField& field : type.Fields)
 				{
 					const FieldValue value = field.Get(component);
-					auto* const* angles = std::get_if<glm::vec3*>(&value);
-					if (angles && field.Degrees) **angles = glm::radians(glm::degrees(**angles));
+					ForEachValue<glm::vec3>(value, [&](glm::vec3& angles, int) { if (field.Degrees) angles = glm::radians(glm::degrees(angles)); });
 				}
 			}
 		}
...
 				for (const ComponentField& field : type->Fields)
 				{
 					const auto number = object.find(field.Name);
-					if (field.IsMaterial && number != object.end() && number->is_number_unsigned()) function(*number);
+					if (!field.IsMaterial || number == object.end()) continue;
+					if (number->is_number_unsigned()) function(*number);
+					if (!number->is_array()) continue;
+					for (json& element : *number)  // Chapter 70d
+						if (element.is_number_unsigned()) function(element);
 				}
 			}
 		}
...
 				for (const ComponentField& field : type.Fields)
 				{
 					const FieldValue value = field.Get(component);
-					auto* const* target = std::get_if<entt::entity*>(&value);
-					const auto id = target ? kept.IDs.find(type.Name + "." + field.Name) : kept.IDs.end();
-					if (id != kept.IDs.end() && !registry.valid(**target)) **target = find(id->second);
+					ForEachValue<entt::entity>(value, [&](entt::entity& target, int element)
+					{
+						const auto id = kept.IDs.find(KeptReferences::GetKey(type.Name, field.Name, element));
+						if (id != kept.IDs.end() && !registry.valid(target)) target = find(id->second);
+					});
 				}
 			}
 		}
...
 					if (!field.empty()) return "Each copy has its own";
 					continue;
 				}
-				const FieldValue now = each.Get(found);
-				auto* const* target = std::get_if<entt::entity*>(&now);
-				if (!target) continue;
-				const bool isOutside = registry.valid(**target) ? !context.IDs.contains(**target) : kept && kept->IDs.contains(component + "." + each.Name);
+				bool isOutside = false;
+				ForEachValue<entt::entity>(each.Get(found), [&](entt::entity target, int element)
+				{
+					isOutside |= registry.valid(target) ? !context.IDs.contains(target)
+						: kept && kept->IDs.contains(KeptReferences::GetKey(component, each.Name, element));
+				});
 				if (isOutside) return each.Name + " points to an entity that is not in this copy";
 			}
 		}
```

From top to bottom, they are: other materials after **Unpack**, angles that are rounded as in the file, the numbers of materials in entries of a missing prefab, references that wait for it, and the check if a value can go into the prefab.

And the editor has two. One counts the references that a deletion would break (**Chapter 69b**), and one the entities that use a material (**Chapter 70c**):

**Update `Editor/src/Core/SceneEditing.cpp`:**

```diff
 				if (!component) continue;
 				for (const VizEngine::ComponentField& field : type.Fields)
 				{
-					const VizEngine::FieldValue value = field.Get(component);
-					auto* const* target = std::get_if<entt::entity*>(&value);
-					loss.References += target && gone.contains(**target);
+					VizEngine::ForEachValue<entt::entity>(field.Get(component), [&](entt::entity target, int) { loss.References += gone.contains(target); });
 				}
 			}

```

**Update `Editor/src/Core/MaterialEditing.cpp`:**

```diff
 				if (field.IsMaterial) links.emplace_back(&type, &field);
 		for (entt::entity entity : registry.view<entt::entity>())
 		{
-			if (std::any_of(links.begin(), links.end(), [&](const auto& user)
-				{ return user.first->Has(registry, entity) && materials.contains(GetMaterial(registry, entity, *user.first, *user.second)); }))
-				info.Users.push_back(entity);
+			bool isUser = false;
+			for (const auto& [type, field] : links)
+			{
+				if (!type->Has(registry, entity)) continue;
+				VizEngine::ForEachValue<std::shared_ptr<Material>>(field->Get(type->Find(registry, entity)),  // Also in a list (Chapter 70d)
+					[&](const std::shared_ptr<Material>& material, int) { isUser |= materials.contains(material); });
+			}
+			if (isUser) info.Users.push_back(entity);
 		}
 		return info;
 	}
```

---

## Step 4: A Prefab as a Value

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 {
 	class Scene;
 	struct Material;
+	struct Prefab;

 	/**
 	 * Write an entity and everything below it to a new file, and turn the branch into a copy of it.
...
 	 * @return Its root, or entt::null if the file is missing or broken
 	 */
 	VizEngine_API entt::entity AddPrefab(Scene& scene, const std::string& path);
+
+	/** The same for a field of a component (Chapter 70d). It takes the newest version of the file. */
+	VizEngine_API entt::entity AddPrefab(Scene& scene, const std::shared_ptr<const Prefab>& prefab);

 	/**
 	 * Cut the link: from now on the scene file contains the whole branch. The entities keep their IDs.
...
 	/** True for the root of a copy whose file is missing. There is nothing below it. */
 	VizEngine_API bool IsPrefabMissing(const Scene& scene, entt::entity entity);

+	/** The same for a field of a component (Chapter 70d). False if the field is empty. */
+	VizEngine_API bool IsPrefabMissing(const std::shared_ptr<const Prefab>& prefab);
+
 	/** False if the file of the copy is missing, or a file inside of it (Chapter 69d). */
 	VizEngine_API bool IsPrefabComplete(const Scene& scene, entt::entity root);

...
 	/**
 	 * All copies of a missing file become copies of another one, for example because somebody has renamed it (Chapter 69d).
 	 * What they have of their own stays, if the other file has a part with the same ID.
+	 * Fields that point to the missing file get the other one too (Chapter 70d).
 	 * @return False if the other file is missing or broken
 	 */
 	VizEngine_API bool UseOtherPrefab(Scene& scene, const std::string& missing, const std::string& path);
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 	{
 		const auto prefab = Assets::GetPrefab(path);
 		return !IsComplete(*prefab) ? entt::null : CreateCopy(scene, prefab, UUID::Create());
+	}
+
+	entt::entity AddPrefab(Scene& scene, const std::shared_ptr<const Prefab>& prefab)
+	{
+		if (prefab) return AddPrefab(scene, prefab->Path);
+		VP_CORE_ERROR("There is no prefab to add. A field is empty");
+		return entt::null;
 	}

 	void UnpackPrefab(Scene& scene, entt::entity root)
...
 		return result;
 	}

+	// Fields that point to the missing file (Chapter 70d)
+	static void ReplacePrefab(entt::registry& registry, const std::string& missing, const std::shared_ptr<const Prefab>& other)
+	{
+		for (entt::entity entity : registry.view<entt::entity>())
+		{
+			for (const ComponentType& type : ComponentRegistry::GetAll())
+			{
+				void* component = type.Find(registry, entity);
+				if (!component) continue;
+				for (const ComponentField& field : type.Fields)
+				{
+					ForEachValue<std::shared_ptr<const Prefab>>(field.Get(component), [&](std::shared_ptr<const Prefab>& prefab, int)
+					{
+						if (prefab && prefab->Path == missing) prefab = other;
+					});
+				}
+			}
+		}
+	}
+
 	bool UseOtherPrefab(Scene& scene, const std::string& missing, const std::string& path)
 	{
 		const auto prefab = Assets::GetPrefab(path);
...
 		for (entt::entity root : FindCopies(scene, missing))
 			if (registry.valid(root)) UpdateCopy(scene, root, prefab, context, {});
 		FindMissing(scene);
+		ReplacePrefab(registry, missing, prefab);  // Chapter 70d
 		return true;
 	}

...
 		FileContext context = MakeSceneContext(registry);
 		context.IsQuiet = true;
 		const json now = WriteFields(*type, registry, entity, context);
-		const auto describe = [&](const json& each, const auto& materials, const auto& getName) -> std::string
+		const auto known = std::find_if(type->Fields.begin(), type->Fields.end(), [&](const auto& other) { return other.Name == field; });
+		if (known == type->Fields.end()) return {};
+		const auto describeOne = [&](const json& each, const auto& materials, const auto& getName) -> std::string
 		{
 			if (each.is_null()) return "None";
 			if (each.is_boolean()) return each.get<bool>() ? "On" : "Off";
...
 				const auto id = UUID::FromText(each.get<std::string>());
 				return id ? getName(*id) : each.get<std::string>();
 			}
-			const auto known = std::find_if(type->Fields.begin(), type->Fields.end(), [&](const auto& other) { return other.Name == field; });
-			if (known != type->Fields.end() && known->IsMaterial && each.is_number_unsigned() && each.get<size_t>() < materials.size())
+			if (known->IsMaterial && each.is_number_unsigned() && each.get<size_t>() < materials.size())
 				return materials[each.get<size_t>()]->Name;
 			return each.dump();
+		};
+		const auto describe = [&](const json& all, const auto& materials, const auto& getName) -> std::string
+		{
+			if (!known->IsList || !all.is_array()) return describeOne(all, materials, getName);
+			if (all.empty()) return "Empty";
+			std::string text;  // One line for each element, but not for a thousand (Chapter 70d)
+			for (size_t i = 0; i < all.size() && i < 10; i++)
+				text += "\n" + std::to_string(i + 1) + ": " + describeOne(all[i], materials, getName);
+			return all.size() > 10 ? text + "\nand " + std::to_string(all.size() - 10) + " more" : text;
 		};
 		ValueTexts texts;
 		texts.InFile = describe(FindObject(GetOriginal(registry, entity, copy), component.c_str()).value(field, json()), prefab.AllMaterials, [&](const UUID& id)
...
 	{
 		const auto* copy = scene.GetRegistry().try_get<PrefabCopy>(entity);
 		return copy && copy->Source->IsMissing;
+	}
+
+	bool IsPrefabMissing(const std::shared_ptr<const Prefab>& prefab)
+	{
+		return prefab && Assets::GetPrefab(prefab->Path)->IsMissing;
 	}

 	void ShowMissingPrefabs(Scene& scene)
```

**`AddPrefab()` asks `Assets` again**, although it has the prefab already. A prefab is never changed. If its file changes, `Assets` makes a new object (**Chapter 60b**), and the field still holds the old one. The path leads to the newest version.

**A missing file is a value too.** Since **Chapter 69d**, `Assets::GetPrefab()` gives back an empty prefab that knows its path. So the field keeps the path, and saving does not lose it. `AddPrefab()` returns `entt::null` for it, and the log says why.

**Use Another File** (**Chapter 69d**) is what you choose after renaming a prefab. It changes the copies in the scene, and now also the fields.

**`GetValueTexts()`** gives the tooltip of a changed value its two texts. A list gets one line for each element.

---

## Step 5: One Element, Several Entities

**Update `Editor/src/Core/FieldEditing.h`:**

```diff
 		const VizEngine::ComponentType* Owner = nullptr;
 		const VizEngine::ComponentField* Link = nullptr;

+		int Element = -1;  // The number in a list. -1 stands for the whole field (Chapter 70d)
+
 		VizEngine::FieldValue Get(entt::registry& registry, entt::entity entity) const;
-		bool Exists(const entt::registry& registry, entt::entity entity) const { return registry.valid(entity) && (Link ? Owner : Type)->Has(registry, entity); }
+		bool Exists(entt::registry& registry, entt::entity entity) const;  // The list can be shorter now
 	};

 	/** False if one of them has another value than the main one. */
...
 	/** All of them get the value. */
 	void SetValue(entt::registry& registry, const Entities& entities, const FieldPlace& place, const StoredValue& value);

+	// ----- Lists (Chapter 70d) -----
+
+	/** 0 if the field is no list. */
+	int CountElements(entt::registry& registry, entt::entity entity, const FieldPlace& place);
+	bool HasSameCount(entt::registry& registry, const Entities& entities, const FieldPlace& place);
+
+	/**
+	 * Build the list again from its elements. Everything that a list can do is such an order.
+	 * @param order Numbers of the old elements, such as { 1, 0 } to exchange two of them. -1 is a new one. Numbers that a list does not have are left out
+	 */
+	void Arrange(entt::registry& registry, const Entities& entities, const FieldPlace& place, const std::vector<int>& order);
+
+	/** All old elements at their places. Each function changes such an order. */
+	std::vector<int> MakeOrder(int count);
+	std::vector<int> MoveInOrder(std::vector<int> order, int element, int before);
+
 	// ----- Defaults -----

 	/**
 	 * What a new component has there. Makes one each time, because a new build of the game can have other defaults.
-	 * Nothing for entities, meshes, materials, skies and textures: an empty field is no useful default.
+	 * Nothing for entities, meshes, materials, skies, textures and prefabs: an empty field is no useful default.
+	 * Nothing for a single element of a list either.
 	 */
 	std::optional<StoredValue> GetDefault(const FieldPlace& place);

...
 	private:
 		void Set(entt::registry& registry, size_t entity, double number, bool keepProportions);
 		// The scene can have changed since Begin()
-		bool Exists(const entt::registry& registry, size_t entity) const;
+		bool Exists(entt::registry& registry, size_t entity) const;

 		Entities m_Entities;
 		std::vector<StoredValue> m_Before;
```

**Update `Editor/src/Core/FieldEditing.cpp`:**

```diff

 #include "FieldEditing.h"

+#include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Components.h>

 #include <algorithm>
 #include <cmath>
+#include <iterator>
+#include <numeric>
 #include <type_traits>

 namespace Editor
 {
 	using VizEngine::FieldValue;

+	// Chapter 70d
+	template <typename Type> constexpr bool IsList = false;
+	template <typename Element> constexpr bool IsList<std::vector<Element>> = true;
+
+	static int Count(const FieldValue& value)
+	{
+		return std::visit([](const auto* pointer)
+		{
+			if constexpr (IsList<std::remove_cvref_t<decltype(*pointer)>>)
+				return static_cast<int>(pointer->size());
+			else
+				return 0;
+		}, value);
+	}
+
 	FieldValue FieldPlace::Get(entt::registry& registry, entt::entity entity) const
 	{
-		if (!Link) return Field->Get(Type->Find(registry, entity));
-		return Field->Get(std::get<std::shared_ptr<VizEngine::Material>*>(Link->Get(Owner->Find(registry, entity)))->get());
+		void* object = Link ? std::get<std::shared_ptr<VizEngine::Material>*>(Link->Get(Owner->Find(registry, entity)))->get() : Type->Find(registry, entity);
+		const FieldValue value = Field->Get(object);
+		if (Element < 0) return value;
+		return std::visit([&](auto* pointer) -> FieldValue
+		{
+			if constexpr (IsList<std::remove_cvref_t<decltype(*pointer)>>)
+				return &(*pointer)[Element];
+			else
+				return pointer;
+		}, value);
+	}
+
+	bool FieldPlace::Exists(entt::registry& registry, entt::entity entity) const
+	{
+		if (!registry.valid(entity) || !(Link ? Owner : Type)->Has(registry, entity)) return false;
+		return Element < 0 || Element < CountElements(registry, entity, *this);
 	}

 	StoredValue ReadValue(const FieldValue& value)
...
 		}, to);
 	}

+	// After a change of its file, a prefab is a new object with the same path (Chapter 60)
+	template <typename Type>
+	static bool IsEqual(const Type& a, const Type& b)
+	{
+		if constexpr (std::is_same_v<Type, std::shared_ptr<const VizEngine::Prefab>>)
+			return VizEngine::Assets::FindID(a) == VizEngine::Assets::FindID(b);
+		else if constexpr (IsList<Type>)
+			return std::equal(a.begin(), a.end(), b.begin(), b.end(), [](const auto& one, const auto& other) { return IsEqual(one, other); });
+		else
+			return a == b;
+	}
+
 	static bool IsSame(const FieldValue& a, const StoredValue& b)
 	{
 		return std::visit([&](const auto* pointer)
 		{
-			using Type = std::remove_cvref_t<decltype(*pointer)>;
-			const Type* other = std::get_if<Type>(&b);
-			if constexpr (std::is_same_v<Type, VizEngine::MessageName>)
-				return other && pointer->Value == other->Value;
-			else
-				return other && *pointer == *other;
+			const auto* other = std::get_if<std::remove_cvref_t<decltype(*pointer)>>(&b);
+			return other && IsEqual(*pointer, *other);
 		}, a);
 	}

...
 			WriteValue(place.Get(registry, entity), value);
 			if (place.Link) continue;
 			// It does not wait for a missing part any more (Chapter 69d)
-			if (auto* kept = registry.try_get<VizEngine::KeptReferences>(entity)) kept->IDs.erase(place.Type->Name + "." + place.Field->Name);
-		}
+			auto* kept = registry.try_get<VizEngine::KeptReferences>(entity);
+			if (!kept) continue;
+			if (place.Element < 0)
+				kept->Forget(place.Type->Name, place.Field->Name);
+			else
+				kept->IDs.erase(VizEngine::KeptReferences::GetKey(place.Type->Name, place.Field->Name, place.Element));
+		}
+	}
+
+	// =========================================================================
+	// Lists (Chapter 70d)
+	// =========================================================================
+
+	int CountElements(entt::registry& registry, entt::entity entity, const FieldPlace& place)
+	{
+		FieldPlace whole = place;
+		whole.Element = -1;
+		return Count(whole.Get(registry, entity));
+	}
+
+	bool HasSameCount(entt::registry& registry, const Entities& entities, const FieldPlace& place)
+	{
+		const int count = CountElements(registry, entities.front(), place);
+		return std::all_of(entities.begin(), entities.end(), [&](entt::entity entity) { return CountElements(registry, entity, place) == count; });
+	}
+
+	void Arrange(entt::registry& registry, const Entities& entities, const FieldPlace& place, const std::vector<int>& order)
+	{
+		using VizEngine::KeptReferences;
+		for (entt::entity entity : entities)
+		{
+			std::vector<int> known;  // Without the numbers that this list does not have
+			const int count = CountElements(registry, entity, place);
+			std::copy_if(order.begin(), order.end(), std::back_inserter(known), [&](int element) { return element < count; });
+
+			std::visit([&](auto* pointer)
+			{
+				using List = std::remove_cvref_t<decltype(*pointer)>;
+				if constexpr (IsList<List>)
+				{
+					List list;
+					for (int element : known)
+						list.push_back(element < 0 ? VizEngine::MakeElement<typename List::value_type>() : (*pointer)[element]);
+					*pointer = std::move(list);
+				}
+			}, place.Get(registry, entity));
+
+			// What waits for a missing part moves too (Chapter 69d)
+			auto* kept = registry.try_get<KeptReferences>(entity);
+			if (!kept) continue;
+			const auto old = kept->IDs;
+			kept->Forget(place.Type->Name, place.Field->Name);
+			for (size_t i = 0; i < known.size(); i++)
+			{
+				const auto id = known[i] < 0 ? old.end() : old.find(KeptReferences::GetKey(place.Type->Name, place.Field->Name, known[i]));
+				if (id != old.end()) kept->IDs[KeptReferences::GetKey(place.Type->Name, place.Field->Name, static_cast<int>(i))] = id->second;
+			}
+		}
+	}
+
+	std::vector<int> MakeOrder(int count)
+	{
+		std::vector<int> order(count);
+		std::iota(order.begin(), order.end(), 0);
+		return order;
+	}
+
+	std::vector<int> MoveInOrder(std::vector<int> order, int element, int before)
+	{
+		order.insert(order.begin() + before, order[element]);
+		order.erase(order.begin() + (element < before ? element : element + 1));
+		return order;
 	}

 	// =========================================================================
...

 	std::optional<StoredValue> GetDefault(const FieldPlace& place)
 	{
+		if (place.Element >= 0) return std::nullopt;
 		// A registry of its own, so that no behaviour starts and nobody sees the component
 		entt::registry registry;
 		VizEngine::Material material;  // Chapter 70c
...
 		const FieldValue value = place.Field->Get(place.Link ? &material : place.Type->Find(registry, entity));
 		return std::visit([&](const auto* pointer) -> std::optional<StoredValue>
 		{
-			using Type = std::remove_cvref_t<decltype(*pointer)>;
+			using Type = typename VizEngine::ElementOf<std::remove_cvref_t<decltype(*pointer)>>::Type;
 			if constexpr (std::is_arithmetic_v<Type> || std::is_same_v<Type, std::string> || std::is_same_v<Type, glm::vec3> || std::is_same_v<Type, glm::vec4>
-				|| std::is_same_v<Type, VizEngine::MessageName> || std::is_same_v<Type, VizEngine::Material::AlphaMode>)
+				|| std::is_same_v<Type, VizEngine::MessageName> || std::is_same_v<Type, VizEngine::SceneLink> || std::is_same_v<Type, VizEngine::Material::AlphaMode>)
 				return *pointer;
 			else
 				return std::nullopt;
...
 			m_Before.push_back(ReadValue(place.Get(registry, entity)));
 	}

-	bool NumberChange::Exists(const entt::registry& registry, size_t entity) const
+	bool NumberChange::Exists(entt::registry& registry, size_t entity) const
 	{
 		return m_Place.Exists(registry, m_Entities[entity]);
 	}
```

**`FieldPlace` gets a number.** `Get()` returns a pointer to this one element, and nobody else sees a difference. Dragging, calculations and the dash for different values (**Chapter 70**) work for elements without a change.

**`Exists()`** gets a new question. While you drag the third number of a list, a new build of the game or a change of the prefab can make the list shorter. The pointer would be behind its end.

**`Arrange()` is the only function that changes a list.** Its input is an order, made of the numbers of the old elements:

| What you do with `{ a, b, c }` | Order | Result |
|---|---|---|
| Add | 0, 1, 2, -1 | a, b, c, new |
| Remove the second one | 0, 2 | a, c |
| Move the last one to the top | 2, 0, 1 | c, a, b |
| Duplicate the first one | 0, 0, 1, 2 | a, a, b, c |
| Remove all | | |

We could write a function for each of them. But something else has to move with the elements: a remembered reference with the name `Door.Locks.2` belongs to the element, and not to the number 2. With orders, this is written once.

It also works for several entities at once. All of them get the same order, and each one keeps its own elements.

**Two prefabs are the same if their paths are the same.** Otherwise, two lanes with the same car would show a dash after a change of the prefab, because one of them was made before it.

---

## Step 6: Three Widgets

The files that the new fields can choose from:

**Update `Editor/src/Core/ComponentEditing.h`:**

```diff
 	void ResetComponent(entt::registry& registry, const Entities& entities, const VizEngine::ComponentType& type);

 	/**
-	 * The IDs that a field for a mesh, a material, a sky or a texture can have: what is loaded, the shapes of the engine,
+	 * The IDs that a field for a mesh, a material, a sky, a texture, a prefab or a scene can have: what is loaded, the shapes of the engine,
 	 * and the files of the project. The use is only for textures (Chapter 70c). Other parts of a glTF file appear when the file is loaded.
 	 */
 	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value, VizEngine::TextureUse use = VizEngine::TextureUse::Data);
```

**Update `Editor/src/Core/ComponentEditing.cpp`:**

```diff
 			});
 			for (const char* ending : { ".png", ".jpg", ".jpeg" }) addFiles(ending);
 		}
+		else if (std::holds_alternative<std::shared_ptr<const VizEngine::Prefab>*>(value))  // Chapter 70d
+			addFiles(".prefab");
+		else if (std::holds_alternative<VizEngine::SceneLink*>(value))
+			addFiles(".scene");
 		return { ids.begin(), ids.end() };
 	}
 }
```

**Update `Editor/src/Icons.h`:**

```diff
 // All of them: https://fontawesome.com/v6/search?o=r&ic=free&s=solid
 namespace Editor::Icons
 {
+	inline constexpr const char* Add = "\xEF\x81\xA7";         // f067 plus
 	inline constexpr const char* Bulb = "\xEF\x83\xAB";        // f0eb lightbulb
 	inline constexpr const char* Camera = "\xEF\x80\xBD";      // f03d video
 	inline constexpr const char* Circle = "\xEF\x86\x92";      // f192 circle-dot
...
 	inline constexpr const char* Cubes = "\xEF\x86\xB3";       // f1b3 cubes
 	inline constexpr const char* Eye = "\xEF\x81\xAE";         // f06e eye
 	inline constexpr const char* EyeOff = "\xEF\x81\xB0";      // f070 eye-slash
+	inline constexpr const char* Grip = "\xEF\x96\x8E";        // f58e grip-vertical
 	inline constexpr const char* Link = "\xEF\x83\x81";        // f0c1 link
 	inline constexpr const char* Lock = "\xEF\x80\xA3";        // f023 lock
 	inline constexpr const char* LockOpen = "\xEF\x8F\x81";    // f3c1 lock-open
 	inline constexpr const char* Menu = "\xEF\x85\x82";        // f142 ellipsis-vertical
 	inline constexpr const char* Options = "\xEF\x87\x9E";     // f1de sliders
+	inline constexpr const char* Remove = "\xEF\x80\x8D";      // f00d xmark
 	inline constexpr const char* Reset = "\xEF\x83\xA2";       // f0e2 arrow-rotate-left
 	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
 	inline constexpr const char* Sun = "\xEF\x86\x85";         // f185 sun
```

**Update `Editor/src/Panels/FieldWidgets.h`:**

```diff
 		void DrawValue(VizEngine::MessageName* value);
 		void DrawValue(glm::vec4* value);
 		void DrawValue(VizEngine::Material::AlphaMode* value);
+		void DrawValue(VizEngine::SceneLink* value);
 		template <typename Asset> void DrawValue(std::shared_ptr<Asset>* value);
+		template <typename Element> void DrawValue(std::vector<Element>* list);  // Only the line with the count (Chapter 70d)

 		void DrawNumber(int index, float width);
 		void StartChange(unsigned int id, int index, bool isTyping);
```

**Update `Editor/src/Panels/FieldWidgets.cpp`:**

```diff

 #include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Components.h>
+#include <VizEngine/Core/Paths.h>
+#include <VizEngine/Core/Prefab.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/UIManager.h>

...

 #include <algorithm>
 #include <cstdio>
+#include <filesystem>

 namespace Editor
 {
...
 			preview = s_Mixed;
 		else if (isValid)
 			preview = std::string(GetIcon(GetKind(*m_Scene, *value))) + "  " + GetName(*m_Scene, *value);
-		else if (const auto* kept = registry.try_get<VizEngine::KeptReferences>(m_Entities->front()); kept && kept->IDs.contains(m_Place.Type->Name + "." + m_Place.Field->Name))
+		else if (const auto* kept = registry.try_get<VizEngine::KeptReferences>(m_Entities->front()); kept && kept->IDs.contains(VizEngine::KeptReferences::GetKey(m_Place.Type->Name, m_Place.Field->Name, m_Place.Element)))
 			preview = "Missing";  // Chapter 69d

 		const bool canShow = isValid && !m_IsMixed;
...
 		return "..." + text.substr(start);
 	}

+	// The entities that somebody drops on the last item. A line of the hierarchy stands for one or several (Chapter 70d)
+	static std::vector<entt::entity> TakeDropped(const entt::registry& registry)
+	{
+		std::vector<entt::entity> entities;
+		if (!ImGui::BeginDragDropTarget()) return entities;
+		if (const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(EntityPayload))
+		{
+			const auto* first = static_cast<const entt::entity*>(payload->Data);
+			entities.assign(first, first + payload->DataSize / sizeof(entt::entity));
+			std::erase_if(entities, [&](entt::entity entity) { return !registry.valid(entity); });
+		}
+		ImGui::EndDragDropTarget();
+		return entities;
+	}
+
+	// The files of those that are copies of a prefab (Chapter 70d)
+	static std::vector<std::shared_ptr<const VizEngine::Prefab>> FindPrefabs(const VizEngine::Scene& scene, const std::vector<entt::entity>& entities)
+	{
+		std::vector<std::shared_ptr<const VizEngine::Prefab>> prefabs;
+		for (entt::entity entity : entities)
+			if (scene.GetRegistry().all_of<VizEngine::PrefabCopy>(entity)) prefabs.push_back(VizEngine::Assets::GetPrefab(VizEngine::GetPrefabPath(scene, entity)));
+		return prefabs;
+	}
+
 	template <typename Asset>
 	void FieldWidgets::DrawValue(std::shared_ptr<Asset>* value)
 	{
+		constexpr bool isPrefab = std::is_same_v<Asset, const VizEngine::Prefab>;
 		constexpr bool isMesh = std::is_same_v<Asset, VizEngine::Mesh>;
 		constexpr bool isMaterial = std::is_same_v<Asset, VizEngine::Material>;
 		constexpr bool isTexture = std::is_same_v<Asset, VizEngine::Texture>;
...
 		std::string preview = id.empty() ? (*value ? "In the scene" : "None") : ToItem(id).Name;
 		if constexpr (isMaterial)
 			if (*value && id.empty() && !(*value)->Name.empty()) preview = (*value)->Name;  // It can be in a prefab too (Chapter 70c)
+		if constexpr (isPrefab)
+			if (VizEngine::IsPrefabMissing(*value)) preview += " (missing)";  // Chapter 70d
 		if (m_IsMixed)
 			preview = s_Mixed;

...
 		}, true);
 		if (!id.empty() && !m_IsMixed)
 			ImGui::SetItemTooltip("%s", id.c_str());
+		if constexpr (isPrefab)  // Chapter 70d
+		{
+			if (const auto dropped = FindPrefabs(*m_Scene, TakeDropped(m_Scene->GetRegistry())); !dropped.empty()) SetAll(dropped.front());
+		}
 		if (!isChosen) return;

 		const std::string name = m_Picker.GetChosen().Folder + m_Picker.GetChosen().Name;
...
 			SetAll(VizEngine::Assets::GetMaterial(name));
 		else if constexpr (isTexture)
 			SetAll(VizEngine::Assets::GetTexture(name, m_Place.Field->Use));
+		else if constexpr (isPrefab)
+		{
+			if (const auto prefab = VizEngine::Assets::GetPrefab(name); !VizEngine::IsPrefabMissing(prefab)) SetAll(prefab);
+		}
 		else
 			SetAll(VizEngine::Assets::GetSky(name));
 	}
+
+	// Chapter 70d
+	void FieldWidgets::DrawValue(VizEngine::SceneLink* value)
+	{
+		std::string preview = value->Path.empty() ? "None" : ToItem(value->Path).Name;
+		if (!value->Path.empty() && !std::filesystem::exists(VizEngine::Paths::Resolve(value->Path))) preview += " (missing)";
+		if (m_IsMixed) preview = s_Mixed;
+		preview = FitEnd(preview, ImGui::CalcItemWidth() - ImGui::GetFrameHeight() - 2.0f * ImGui::GetStyle().FramePadding.x);
+		const bool isChosen = m_Picker.Draw("##Scene", preview, [value]
+		{
+			std::vector<PickerItem> items = { { "None" } };
+			for (const std::string& scene : ListAssets(value)) items.push_back(ToItem(scene));
+			return items;
+		});
+		if (!value->Path.empty() && !m_IsMixed) ImGui::SetItemTooltip("%s", value->Path.c_str());
+		if (!isChosen) return;
+		const std::string path = m_Picker.GetChosen().Folder + m_Picker.GetChosen().Name;
+		SetAll(VizEngine::SceneLink{ path == "None" ? "" : path });
+	}
+
+	// The panel draws the elements, each one with a line of its own
+	template <typename Element>
+	void FieldWidgets::DrawValue(std::vector<Element>* list)
+	{
+		entt::registry& registry = m_Scene->GetRegistry();
+		const int count = static_cast<int>(list->size());
+		const bool isSameCount = HasSameCount(registry, *m_Entities, m_Place);
+		const std::string text = !isSameCount ? "Different" : count == 0 ? "Empty" : std::to_string(count) + (count == 1 ? " element" : " elements");
+		const char* label = isSameCount ? Icons::Add : "Make Equal";
+		const float button = isSameCount ? ImGui::GetFrameHeight() : ImGui::CalcTextSize(label).x + 2.0f * ImGui::GetStyle().FramePadding.x;
+		const float right = ImGui::GetCursorPosX() + ImGui::CalcItemWidth() - button;
+
+		std::vector<int> order = MakeOrder(count);
+		ImGui::BeginGroup();
+		ImGui::AlignTextToFramePadding();
+		ImGui::TextDisabled("%s", text.c_str());
+		ImGui::SameLine();
+		ImGui::SetCursorPosX(right);
+		const bool isPressed = ImGui::Button(label, ImVec2(button, 0.0f));
+		ImGui::SetItemTooltip("%s", isSameCount ? "Add an element" : "The lists have different lengths. All of them get the one of the main entity");
+		ImGui::EndGroup();
+
+		// Something that is dropped here comes at the end of the list
+		std::vector<Element> added;
+		if constexpr (std::is_same_v<Element, entt::entity>)
+			added = TakeDropped(registry);
+		else if constexpr (std::is_same_v<Element, std::shared_ptr<const VizEngine::Prefab>>)
+			added = FindPrefabs(*m_Scene, TakeDropped(registry));
+
+		if (isPressed && !isSameCount)
+			SetAll(std::vector<Element>(*list));
+		else if (isSameCount && (isPressed || !added.empty()))
+		{
+			order.insert(order.end(), isPressed ? 1 : added.size(), -1);
+			Arrange(registry, *m_Entities, m_Place, order);  // From here on, "list" has other elements
+			for (size_t i = 0; i < added.size() && !isPressed; i++)
+			{
+				FieldPlace place = m_Place;
+				place.Element = count + static_cast<int>(i);
+				SetValue(registry, *m_Entities, place, added[i]);
+			}
+		}
+	}
 }
```

**A prefab uses the picker that meshes and materials have.** Only the last lines of the function are different.

**The hierarchy already lets you drag entities** (**Chapter 69**). If one of them is a copy of a prefab, a prefab field takes its file. That is the shortest way to say "a car like this one". On the line of a list, it is added at the end, and several of them at once.

**The widget of a list is only its first line**, with the number of elements and a button. The elements need rows of the table, and the table belongs to the panel.

**Lists of different lengths** cannot be edited element by element. The third element of one lane has no partner in the other one. So the line says it, and offers to give all of them the list of the main entity.

The editor compiles again.

---

## Step 7: A Line for Each Element

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff
 {
 	struct InspectorOptions : FieldOptions
 	{
-		std::string Closed;  // Names of components, with a comma after each one
+		std::string Closed;  // Names of components and lists, with a comma after each one
+		bool CountFromZero = false;  // As in the code (Chapter 70d)
 	};

 	class InspectorPanel
...
 		bool DrawSection(VizEngine::Scene& scene, const VizEngine::ComponentType& type, const Theme& theme, bool isSearch);
 		void DrawSectionMenu(VizEngine::Scene& scene, const VizEngine::ComponentType& type);
 		void DrawField(VizEngine::Scene& scene, const FieldPlace& place, const Theme& theme);
+		void DrawElements(VizEngine::Scene& scene, const FieldPlace& list, const Theme& theme);  // Chapter 70d
+		void DrawElement(VizEngine::Scene& scene, const FieldPlace& place, int count, unsigned int list, const Theme& theme);
+		void ArrangeLater(VizEngine::Scene& scene, const FieldPlace& list, const std::vector<int>& order);
+		bool IsClosed(const std::string& name) const { return ("," + Options.Closed).find("," + name + ",") != std::string::npos; }
+		void Toggle(const std::string& name);
 		void DrawAddList(VizEngine::Scene& scene, const ComponentList& components);
 		void DrawRemoveQuestion(VizEngine::Scene& scene, EditingOptions& editing);
 		bool PassesSearch(const VizEngine::ComponentType& type, const VizEngine::ComponentField* field) const;
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 			if (type->Name != "Name")  // The header has it
 				hasFound |= DrawSection(scene, *type, theme, isSearch);
 			for (const ComponentField& field : type->Fields)
-				if (field.IsMaterial && !field.Hidden) hasFound |= DrawMaterial(scene, *type, field, theme, isSearch);  // Chapter 70c
+				if (field.IsMaterial && !field.IsList && !field.Hidden) hasFound |= DrawMaterial(scene, *type, field, theme, isSearch);  // Chapter 70c
 		}
 		if (isSearch)
 		{
...
 		DrawAddList(scene, components);
 	}

+	// The state is the same for all entities. It is in the preferences, so it lasts
+	void InspectorPanel::Toggle(const std::string& name)
+	{
+		if (IsClosed(name))
+			Options.Closed.erase(("," + Options.Closed).find("," + name + ","), name.size() + 1);
+		else
+			Options.Closed += name + ",";
+	}
+
 	// The line with the title and the button for the menu "Component"
 	bool InspectorPanel::DrawSectionHeader(const std::string& name, const std::string& title, bool isSearch)
 	{
-		// The state is the same for all entities. It is in the preferences, so it lasts
-		const std::string entry = name + ",";
-		const size_t place = Options.Closed.find(entry);
-		const bool isClosed = place != std::string::npos && (place == 0 || Options.Closed[place - 1] == ',');
-		ImGui::SetNextItemOpen(isSearch || !isClosed);
+		ImGui::SetNextItemOpen(isSearch || !IsClosed(name));
 		const bool isOpen = ImGui::CollapsingHeader((title + "###Header").c_str(), ImGuiTreeNodeFlags_AllowOverlap);
 		if (IsChanged(name))
 			ImGui::SetItemTooltip("The prefab does not have this component");
 		if (ImGui::IsItemToggledOpen() && !isSearch)
-		{
-			if (isClosed)
-				Options.Closed.erase(place, entry.size());
-			else
-				Options.Closed += entry;
-		}
+			Toggle(name);
 		ImGui::OpenPopupOnItemClick("Component", ImGuiPopupFlags_MouseButtonRight);
 		GoRight(ImGui::GetFrameHeight());
 		ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
...
 			DrawMark(theme);
 		ImGui::AlignTextToFramePadding();
 		ImGui::PushStyleColor(ImGuiCol_Text, isChanged ? ToColor(theme.Accent) : ImGui::GetStyleColorVec4(ImGuiCol_Text));
-		ImGui::TextUnformatted(ToWords(field.Name).c_str());
+		bool isOpen = false;
+		if (field.IsList && CountElements(registry, m_Shown.front(), place) > 0 && HasSameCount(registry, m_Shown, place))  // Chapter 70d
+		{
+			ImGui::SetNextItemOpen(!IsClosed(name));
+			isOpen = ImGui::TreeNodeEx("##List", ImGuiTreeNodeFlags_NoTreePushOnOpen | ImGuiTreeNodeFlags_FramePadding | ImGuiTreeNodeFlags_SpanAvailWidth,
+				"%s", ToWords(field.Name).c_str());
+			if (ImGui::IsItemToggledOpen())
+				Toggle(name);
+		}
+		else
+			ImGui::TextUnformatted(ToWords(field.Name).c_str());
 		ImGui::PopStyleColor();
 		if ((isChanged || !field.Help.empty()) && ImGui::IsItemHovered(ImGuiHoveredFlags_ForTooltip) && ImGui::BeginTooltip())
 		{
...
 				m_Next = [this, &scene, name = field.Name] { VizEngine::ReadComponent(GetClipboard(), "The clipboard", scene, m_Shown, name); };
 			if (ImGui::MenuItem("Reset to Default", nullptr, false, canReset))
 				SetValue(registry, m_Shown, place, *standard);
+			if (field.IsList && ImGui::MenuItem("Remove All Elements"))
+				ArrangeLater(scene, place, {});
 			if (!place.Link)
 				DrawChangeMenu(scene, name);
 			ImGui::EndPopup();
 		}
+		if (isOpen)
+			DrawElements(scene, place, theme);
+		ImGui::PopID();
+	}
+
+	// =========================================================================
+	// Lists (Chapter 70d)
+	// =========================================================================
+
+	static constexpr const char* s_ElementPayload = "Element";
+	struct DraggedElement
+	{
+		ImGuiID List = 0;  // Elements cannot move to another list
+		int Number = 0;
+	};
+
+	// After the panel, because its other widgets still count on the old list
+	void InspectorPanel::ArrangeLater(Scene& scene, const FieldPlace& list, const std::vector<int>& order)
+	{
+		m_Next = [this, &scene, list, order] { Arrange(scene.GetRegistry(), m_Shown, list, order); };
+	}
+
+	void InspectorPanel::DrawElements(Scene& scene, const FieldPlace& list, const Theme& theme)
+	{
+		// "Add" can have made it longer since the first line
+		const int count = CountElements(scene.GetRegistry(), m_Shown.front(), list);
+		const ImGuiID id = ImGui::GetID("Elements");
+		ImGuiListClipper clipper;  // Only the lines that somebody can see
+		clipper.Begin(count);
+		while (clipper.Step())
+		{
+			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
+			{
+				FieldPlace place = list;
+				place.Element = i;
+				DrawElement(scene, place, count, id, theme);
+			}
+		}
+	}
+
+	void InspectorPanel::DrawElement(Scene& scene, const FieldPlace& place, int count, unsigned int list, const Theme& theme)
+	{
+		const int number = place.Element;
+		const std::string label = std::to_string(number + (Options.CountFromZero ? 0 : 1));
+		const float button = ImGui::GetFrameHeight();
+		FieldPlace whole = place;
+		whole.Element = -1;
+		ImGui::PushID(number);
+		ImGui::TableNextRow();
+		ImGui::TableNextColumn();
+
+		// The whole cell is the handle
+		const ImVec2 corner = ImGui::GetCursorScreenPos();
+		ImGui::InvisibleButton("Handle", ImVec2(std::max(1.0f, ImGui::GetContentRegionAvail().x), button));
+		const ImU32 color = ImGui::GetColorU32(ImGui::IsItemHovered() || ImGui::IsItemActive() ? ImGuiCol_Text : ImGuiCol_TextDisabled);
+		const float left = corner.x + ImGui::GetTreeNodeToLabelSpacing(), top = corner.y + ImGui::GetStyle().FramePadding.y;
+		ImGui::GetWindowDrawList()->AddText(ImVec2(left, top), color, Icons::Grip);
+		ImGui::GetWindowDrawList()->AddText(ImVec2(left + ImGui::GetFontSize(), top), color, label.c_str());
+		if (ImGui::BeginDragDropSource())
+		{
+			const DraggedElement dragged{ list, number };
+			ImGui::SetDragDropPayload(s_ElementPayload, &dragged, sizeof(dragged));
+			ImGui::Text("%s %s", ToWords(place.Field->Name).c_str(), label.c_str());
+			ImGui::EndDragDropSource();
+		}
+		if (ImGui::BeginPopupContextItem("Element"))
+		{
+			std::vector<int> order = MakeOrder(count);
+			if (ImGui::MenuItem("Duplicate"))
+			{
+				order.insert(order.begin() + number, number);
+				ArrangeLater(scene, whole, order);
+			}
+			if (ImGui::MenuItem("Insert Above"))
+			{
+				order.insert(order.begin() + number, -1);
+				ArrangeLater(scene, whole, order);
+			}
+			if (ImGui::MenuItem("Move to the Top", nullptr, false, number > 0))
+				ArrangeLater(scene, whole, MoveInOrder(order, number, 0));
+			if (ImGui::MenuItem("Move to the Bottom", nullptr, false, number < count - 1))
+				ArrangeLater(scene, whole, MoveInOrder(order, number, count));
+			ImGui::EndPopup();
+		}
+
+		ImGui::TableNextColumn();
+		ImGui::SetNextItemWidth(-(button + ImGui::GetStyle().ItemInnerSpacing.x));
+		m_Widgets.Draw(m_Shown, place);
+		GoRight(button);
+		if (ImGui::Button(Icons::Remove, ImVec2(button, 0.0f)))
+		{
+			std::vector<int> order = MakeOrder(count);
+			order.erase(order.begin() + number);
+			ArrangeLater(scene, whole, order);
+		}
+		ImGui::SetItemTooltip("Remove this element");
+
+		// The upper half of the line stands for the place above, the lower half for the one below
+		ImRect line(corner, ImVec2(ImGui::GetItemRectMax().x, corner.y + button));
+		line.ClipWith(ImGui::GetCurrentWindow()->InnerClipRect);
+		ImGui::PushClipRect(line.Min, line.Max, false);  // Otherwise, only the column with the value would count
+		if (ImGui::BeginDragDropTargetCustom(line, ImGui::GetID("Line")))
+		{
+			const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(s_ElementPayload, ImGuiDragDropFlags_AcceptBeforeDelivery | ImGuiDragDropFlags_AcceptNoDrawDefaultRect);
+			if (const DraggedElement dragged = payload ? *static_cast<const DraggedElement*>(payload->Data) : DraggedElement(); dragged.List == list && dragged.Number < count)
+			{
+				const bool isBelow = ImGui::GetMousePos().y > line.GetCenter().y;
+				const float edge = isBelow ? line.Max.y : line.Min.y;
+				ImGui::GetForegroundDrawList()->AddLine(ImVec2(line.Min.x, edge), ImVec2(line.Max.x, edge), ImGui::GetColorU32(ToColor(theme.Accent)), 2.0f);
+				if (payload->IsDelivery())
+					ArrangeLater(scene, whole, MoveInOrder(MakeOrder(count), dragged.Number, number + isBelow));
+			}
+			ImGui::EndDragDropTarget();
+		}
+		ImGui::PopClipRect();
 		ImGui::PopID();
 	}

...
 			.Field("Keep Proportions", &InspectorOptions::KeepProportions).Help("One number of a scale changes the other two")
 			.Field("Colored Axes", &InspectorOptions::ColorAxes)
 			.Field("Digits", &InspectorOptions::Digits, { 0.0f, 6.0f }).Help("After the decimal point")
+			.Field("Count from Zero", &InspectorOptions::CountFromZero).Help("The first element of a list has the number 0, as in the code")
 			.Hidden("Closed", &InspectorOptions::Closed);
 	}
 }
```

**`ArrangeLater()`** waits until the panel is finished, as **Paste** and **Make Unique** do. The next lines of the same frame would otherwise ask for elements that are gone.

**`ImGuiListClipper`** calls us only for the lines that are visible. A list of a thousand numbers costs as much as one with ten.

**The whole left cell is the handle.** The small icon shows that there is one, but it would be hard to hit.

**A line has two halves.** The upper one means "above this element", the lower one "below it". So you can reach each place in the list, the first and the last one too. While the mouse is down, a line shows where the element will go. `AcceptBeforeDelivery` tells us about it before the button is released.

**A list of materials has no section below** as a `MeshRenderer` has (**Chapter 70c**). That section shows the values of one material, and `!field.IsList` keeps it away from a list, where `std::get()` would throw an exception.

**Numbers start at 1**, for people who make levels. The option **Count from Zero** is for those who also write the code.

---

## Step 8: Tests

**Update `Tests/CMakeLists.txt`:**

```diff
     src/HierarchyTests.cpp
     src/InspectorTests.cpp
     src/MaterialEditingTests.cpp
+    src/ListFieldTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/ListFieldTests.cpp`:**

```cpp
// Tests/src/ListFieldTests.cpp
// Chapter 70d: Lists and Prefab References — what works for one value has to work for each element of a list.

#include <doctest.h>

#include <Core/ComponentEditing.h>
#include <Core/FieldEditing.h>
#include <Core/MaterialEditing.h>
#include <Core/SceneEditing.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/ComponentFile.h>
#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>

#include <algorithm>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iterator>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

struct ListHolder
{
	std::vector<float> Numbers;
	std::vector<int> Kinds;
	std::vector<std::string> Words;
	std::vector<glm::vec3> Angles;
	std::vector<entt::entity> Targets;
	std::vector<std::shared_ptr<Material>> Surfaces;
	std::vector<std::shared_ptr<const Prefab>> Cars;
	std::shared_ptr<const Prefab> Car;
	SceneLink Next;
};

struct ListFixture
{
	static constexpr const char* Lamp = "assets/lamp.prefab";
	static constexpr const char* Desk = "assets/desk.prefab";
	static constexpr const char* File = "assets/test.scene";
	static constexpr entt::entity Nobody = entt::null;

	fs::path Folder = fs::temp_directory_path() / "VizPsycheListFieldTests";
	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();

	ListFixture()
	{
		static const bool s_Once = []
		{
			ComponentRegistry::Register<ListHolder>("ListHolder")
				.Field("Numbers", &ListHolder::Numbers)
				.Choice("Kinds", &ListHolder::Kinds, { "Car", "Bus" })
				.Field("Words", &ListHolder::Words)
				.Degrees("Angles", &ListHolder::Angles)
				.Field("Targets", &ListHolder::Targets)
				.Field("Surfaces", &ListHolder::Surfaces)
				.Field("Cars", &ListHolder::Cars)
				.Field("Car", &ListHolder::Car)
				.Field("Next", &ListHolder::Next);
			return true;
		}();
		(void)s_Once;
		fs::remove_all(Folder);
		fs::create_directories(Folder / "resources/shaders");
		fs::create_directories(Folder / "assets");
		std::ofstream(Folder / "Test.vizproject") << R"({ "name": "VizPsyche Tests", "assets": "assets" })";
		std::ofstream(Folder / "Test.paths.json") << R"({ "engine": "resources", "project": "Test.vizproject" })";
		REQUIRE(Paths::Init(Folder / "Test.paths.json") == "");
	}
	~ListFixture()
	{
		Registry.clear();
		Assets::Clear();
		fs::remove_all(Folder);
	}

	entt::entity Add(const std::string& name, entt::entity parent = entt::null)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity);
		if (parent != Nobody) TestScene.SetParent(entity, parent);
		return entity;
	}
	entt::entity FindByName(const std::string& name, entt::entity parent = entt::null)
	{
		for (const auto [entity, each] : Registry.view<Name>().each())
			if (each.Value == name && (parent == Nobody || TestScene.GetParent(entity) == parent)) return entity;
		FAIL("No entity " << name);
		return entt::null;
	}
	ListHolder& Get(entt::entity entity) { return Registry.get<ListHolder>(entity); }

	static std::string Read(const std::string& path)
	{
		std::ifstream stream(Paths::Resolve(path));
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	void SaveAndLoad()
	{
		REQUIRE(SaveScene(Paths::Resolve(File), TestScene));
		REQUIRE(LoadScene(Paths::Resolve(File), TestScene));
	}

	// A prefab with a child, and a holder at the root that points to both and to nobody
	void WriteLamp()
	{
		const entt::entity root = Add("Lamp"), bulb = Add("Bulb", root);
		Registry.emplace<PointLight>(bulb);
		Registry.emplace<ListHolder>(root).Targets = { root, Nobody, bulb };
		Get(root).Numbers = { 1.0f, 2.0f };
		REQUIRE(SaveAsPrefab(TestScene, root, Lamp));
		TestScene.Clear();
	}

	static FieldPlace Place(const std::string& name, int element = -1)
	{
		const ComponentType& type = *ComponentRegistry::Find("ListHolder");
		const auto field = std::find_if(type.Fields.begin(), type.Fields.end(), [&](const ComponentField& each) { return each.Name == name; });
		REQUIRE(field != type.Fields.end());
		FieldPlace place{ &type, &*field };
		place.Element = element;
		return place;
	}
	std::vector<std::string> Changes(entt::entity entity) { return GetPartChanges(TestScene)[TestScene.GetID(entity)].Values; }
};

// =============================================================================
// Files
// =============================================================================

TEST_CASE_FIXTURE(ListFixture, "Lists come back from a scene file")
{
	std::ofstream(Folder / "assets/other.scene") << "{}";
	WriteLamp();
	const entt::entity holder = Add("Holder"), other = Add("Other");
	ListHolder& lists = Registry.emplace<ListHolder>(holder);
	lists.Numbers = { 0.3f, -2.0f };
	lists.Kinds = { 1, 0, 7 };
	lists.Words = { "a", "" };
	lists.Angles = { glm::radians(glm::vec3(0.0f, 90.0f, 0.0f)) };
	lists.Targets = { other, Nobody, holder };
	const auto shared = std::make_shared<Material>(glm::vec4(1.0f), 0.0f, 0.25f);
	lists.Surfaces = { shared, nullptr, shared };
	lists.Cars = { Assets::GetPrefab(Lamp), nullptr };
	lists.Car = Assets::GetPrefab(Lamp);
	lists.Next.Path = "assets/other.scene";
	SaveAndLoad();

	const ListHolder& now = Get(FindByName("Holder"));
	CHECK(now.Numbers == std::vector<float>{ 0.3f, -2.0f });
	CHECK(now.Kinds == std::vector<int>{ 1, 0, 7 });
	CHECK(now.Words == std::vector<std::string>{ "a", "" });
	REQUIRE(now.Angles.size() == 1);
	CHECK(now.Angles[0].y == doctest::Approx(glm::radians(90.0f)));
	CHECK(now.Targets == std::vector<entt::entity>{ FindByName("Other"), Nobody, FindByName("Holder") });
	REQUIRE(now.Surfaces.size() == 3);
	CHECK(now.Surfaces[0]->Roughness == 0.25f);
	CHECK(now.Surfaces[0] == now.Surfaces[2]);
	CHECK_FALSE(now.Surfaces[1]);
	REQUIRE(now.Cars.size() == 2);
	CHECK(Assets::FindID(now.Cars[0]) == Lamp);
	CHECK_FALSE(now.Cars[1]);
	CHECK(now.Car == now.Cars[0]);
	CHECK(now.Next.Path == "assets/other.scene");
	CHECK(Read(File).find("\"Bus\"") != std::string::npos);  // Names, as for a single number
}

TEST_CASE_FIXTURE(ListFixture, "A broken element keeps its place")
{
	const entt::entity holder = Add("Holder");
	Registry.emplace<ListHolder>(holder).Words = { "stays" };
	REQUIRE(FromJson(R"({ "ListHolder": { "Numbers": [1, "two", 3], "Targets": ["nobody"], "Words": "no list" } })", Registry, holder));
	CHECK(Get(holder).Numbers == std::vector<float>{ 1.0f, 0.0f, 3.0f });
	CHECK(Get(holder).Targets == std::vector<entt::entity>{ Nobody });
	CHECK(Get(holder).Words == std::vector<std::string>{ "stays" });
}

TEST_CASE_FIXTURE(ListFixture, "An older file with a text can be a scene now")
{
	const entt::entity holder = Add("Holder");
	Registry.emplace<ListHolder>(holder);
	REQUIRE(FromJson(R"({ "ListHolder": { "Next": "assets/gone.scene" } })", Registry, holder));
	CHECK(Get(holder).Next.Path == "assets/gone.scene");  // Missing, but not forgotten
	CHECK(ToJson(Registry, holder).find("\"Next\": \"assets/gone.scene\"") != std::string::npos);
}

TEST_CASE_FIXTURE(ListFixture, "Limits of options hold for each element")
{
	struct Options { std::vector<float> Sizes; std::vector<int> Kinds; } options;
	const fs::path file = Folder / "options.json";
	std::ofstream(file) << R"({ "Test": { "Sizes": [-1, 0.5, 9], "Kinds": [5] } })";
	FieldFile fields(file);
	fields.AddGroup("Test", options).Field("Sizes", &Options::Sizes, { 0.0f, 1.0f }).Choice("Kinds", &Options::Kinds, { "A", "B" });
	REQUIRE(fields.Read());
	CHECK(options.Sizes == std::vector<float>{ 0.0f, 0.5f, 1.0f });
	CHECK(options.Kinds == std::vector<int>{ 1 });
}

// =============================================================================
// References in lists
// =============================================================================

TEST_CASE_FIXTURE(ListFixture, "A copied branch points to its own entities")
{
	const entt::entity root = Add("Root"), child = Add("Child", root), other = Add("Other");
	Registry.emplace<ListHolder>(root).Targets = { child, other, root };
	const entt::entity copy = TestScene.Duplicate(root);
	CHECK(Get(copy).Targets == std::vector<entt::entity>{ TestScene.GetChildren(copy)[0], other, copy });
	CHECK(Get(root).Targets == std::vector<entt::entity>{ child, other, root });

	CHECK(CountLoss(TestScene, { child }).References == 1);
	CHECK(CountLoss(TestScene, { other }).References == 2);
}

TEST_CASE_FIXTURE(ListFixture, "In a copy of a prefab, a list is one value")
{
	WriteLamp();
	const entt::entity copy = AddPrefab(TestScene, Lamp), second = AddPrefab(TestScene, Lamp);
	const entt::entity bulb = TestScene.GetChildren(copy)[0];
	CHECK(Get(copy).Targets == std::vector<entt::entity>{ copy, Nobody, bulb });
	CHECK(Changes(copy).empty());

	Get(copy).Targets[1] = bulb;
	Get(copy).Numbers.push_back(3.0f);
	CHECK(Changes(copy) == std::vector<std::string>{ "ListHolder.Numbers", "ListHolder.Targets" });
	const ValueTexts texts = GetValueTexts(TestScene, copy, copy, "ListHolder.Targets");
	CHECK(texts.InFile == "\n1: Lamp\n2: None\n3: Bulb");
	CHECK(texts.InCopy == "\n1: Lamp\n2: Bulb\n3: Bulb");

	SaveAndLoad();
	const entt::entity again = TestScene.GetRoots()[0], other = TestScene.GetRoots()[1];
	CHECK(Get(again).Targets[1] == TestScene.GetChildren(again)[0]);
	CHECK(Get(again).Numbers.size() == 3);
	CHECK(Get(other).Numbers.size() == 2);

	REQUIRE(RevertValue(TestScene, again, "ListHolder.Numbers"));
	CHECK(Get(again).Numbers == std::vector<float>{ 1.0f, 2.0f });
	CHECK(CheckApply(TestScene, again, again, "ListHolder.Targets") == "");
	REQUIRE(ApplyValue(TestScene, again, again, "ListHolder.Targets"));
	CHECK(Get(other).Targets == std::vector<entt::entity>{ other, TestScene.GetChildren(other)[0], TestScene.GetChildren(other)[0] });
	CHECK(Changes(again).empty());

	Get(again).Targets[0] = Add("Outside");
	CHECK(CheckApply(TestScene, again, again, "ListHolder.Targets") == "Targets points to an entity that is not in this copy");
	(void)second;
}

TEST_CASE_FIXTURE(ListFixture, "Elements wait for a missing prefab")
{
	WriteLamp();
	const entt::entity copy = AddPrefab(TestScene, Lamp), watcher = Add("Watcher");
	Registry.emplace<ListHolder>(watcher).Targets = { watcher, TestScene.GetChildren(copy)[0], Nobody, copy };
	SaveAndLoad();
	const std::string text = Read(Lamp), before = Read(File);

	TestScene.Clear();
	Assets::Clear();
	fs::remove(Paths::Resolve(Lamp));
	REQUIRE(LoadScene(Paths::Resolve(File), TestScene));
	const entt::entity now = FindByName("Watcher");
	REQUIRE(Get(now).Targets.size() == 4);
	CHECK(Get(now).Targets[0] == now);
	CHECK(Get(now).Targets[1] == Nobody);
	SaveAndLoad();
	CHECK(Read(File) == before);

	const entt::entity again = FindByName("Watcher");
	int expected = 1;
	SUBCASE("The list stays") {}
	SUBCASE("The element moves")
	{
		Arrange(Registry, { again }, Place("Targets"), { 3, 0, 1 });
		expected = 2;
	}
	SUBCASE("The element gets a value")
	{
		SetValue(Registry, { again }, Place("Targets", 1), again);
		expected = -1;
	}
	std::ofstream(Paths::Resolve(Lamp)) << text;
	Assets::LoadPrefab(Lamp);
	UpdatePrefabs(TestScene);
	const entt::entity bulb = FindByName("Bulb");
	const auto& targets = Get(again).Targets;
	CHECK(std::count(targets.begin(), targets.end(), bulb) == (expected < 0 ? 0 : 1));
	if (expected >= 0) CHECK(targets[expected] == bulb);
	CHECK(Registry.view<KeptReferences>().empty());
}

TEST_CASE_FIXTURE(ListFixture, "Materials in a list")
{
	const auto mine = std::make_shared<Material>(glm::vec4(1.0f), 0.0f, 0.125f);
	mine->Name = "Mine";
	const entt::entity root = Add("Root"), user = Add("User");
	Registry.emplace<ListHolder>(root).Surfaces = { mine, mine };
	Registry.emplace<MeshRenderer>(user).Surface = mine;
	const ComponentType& owner = *ComponentRegistry::Find("MeshRenderer");
	const ComponentField& link = *std::find_if(owner.Fields.begin(), owner.Fields.end(), [](const auto& field) { return field.IsMaterial; });
	CHECK(DescribeMaterials(TestScene, { user }, owner, link).Users.size() == 2);

	REQUIRE(SaveAsPrefab(TestScene, root, Lamp));
	const entt::entity copy = AddPrefab(TestScene, Lamp);
	REQUIRE(Get(copy).Surfaces.size() == 2);
	CHECK(Get(copy).Surfaces[0] == Get(root).Surfaces[1]);  // All copies share it
	CHECK(Changes(copy).empty());
	UnpackPrefab(TestScene, copy);
	CHECK(Get(copy).Surfaces[0] != Get(root).Surfaces[0]);
	CHECK(Get(copy).Surfaces[0] == Get(copy).Surfaces[1]);
}

// =============================================================================
// Prefabs as values
// =============================================================================

TEST_CASE_FIXTURE(ListFixture, "A field takes the newest version of a prefab")
{
	WriteLamp();
	const auto old = Assets::GetPrefab(Lamp);
	const entt::entity copy = AddPrefab(TestScene, old), holder = Add("Holder"), other = Add("Other");
	REQUIRE(copy != Nobody);
	Registry.emplace<ListHolder>(holder).Cars = { old };
	Get(copy).Numbers = { 5.0f };
	REQUIRE(ApplyValue(TestScene, copy, copy, "ListHolder.Numbers"));
	CHECK(Get(AddPrefab(TestScene, Get(holder).Cars[0])).Numbers == std::vector<float>{ 5.0f });

	// The same file, although the objects are different
	Registry.emplace<ListHolder>(other).Cars = { Assets::GetPrefab(Lamp) };
	REQUIRE(Get(other).Cars[0] != old);
	CHECK(HasSameValue(Registry, { holder, other }, Place("Cars")));
	CHECK(HasSameValue(Registry, { holder, other }, Place("Cars", 0)));

	CHECK(AddPrefab(TestScene, std::shared_ptr<const Prefab>()) == Nobody);
	CHECK_FALSE(IsPrefabMissing(std::shared_ptr<const Prefab>()));
}

TEST_CASE_FIXTURE(ListFixture, "A field keeps a missing prefab, and follows to another file")
{
	WriteLamp();
	const entt::entity holder = Add("Holder");
	Registry.emplace<ListHolder>(holder).Cars = { Assets::GetPrefab(Desk), Assets::GetPrefab(Lamp) };
	CHECK(IsPrefabMissing(Get(holder).Cars[0]));
	CHECK_FALSE(IsPrefabMissing(Get(holder).Cars[1]));
	CHECK(AddPrefab(TestScene, Get(holder).Cars[0]) == Nobody);
	SaveAndLoad();
	const entt::entity now = FindByName("Holder");
	CHECK(Assets::FindID(Get(now).Cars[0]) == Desk);

	REQUIRE(UseOtherPrefab(TestScene, Desk, Lamp));
	CHECK(Assets::FindID(Get(now).Cars[0]) == Lamp);
	CHECK(AddPrefab(TestScene, Get(now).Cars[0]) != Nobody);
}

TEST_CASE_FIXTURE(ListFixture, "A prefab can have a field that points to itself")
{
	WriteLamp();
	const entt::entity copy = AddPrefab(TestScene, Lamp);
	Get(copy).Car = Assets::GetPrefab(Lamp);
	REQUIRE(ApplyValue(TestScene, copy, copy, "ListHolder.Car"));
	SaveAndLoad();
	Assets::Clear();
	const entt::entity again = AddPrefab(TestScene, Lamp);
	REQUIRE(again != Nobody);
	CHECK_FALSE(IsPrefabMissing(Get(again).Car));
	CHECK(AddPrefab(TestScene, Get(again).Car) != Nobody);
	CHECK(Changes(again).empty());
}

TEST_CASE_FIXTURE(ListFixture, "Only a field keeps a prefab loaded")
{
	WriteLamp();
	const auto isLoaded = []
	{
		const auto list = Assets::GetList();
		return std::any_of(list.begin(), list.end(), [](const auto& entry) { return entry.ID == Lamp; });
	};
	const entt::entity holder = Add("Holder");
	Registry.emplace<ListHolder>(holder).Cars = { Assets::GetPrefab(Lamp) };
	Assets::RemoveUnused();
	CHECK(isLoaded());
	Get(holder).Cars.clear();
	Assets::RemoveUnused();
	CHECK_FALSE(isLoaded());
}

// =============================================================================
// Editing
// =============================================================================

TEST_CASE("An order says what a list becomes")
{
	CHECK(MakeOrder(3) == std::vector<int>{ 0, 1, 2 });
	CHECK(MoveInOrder(MakeOrder(4), 0, 3) == std::vector<int>{ 1, 2, 0, 3 });
	CHECK(MoveInOrder(MakeOrder(4), 0, 4) == std::vector<int>{ 1, 2, 3, 0 });
	CHECK(MoveInOrder(MakeOrder(4), 3, 0) == std::vector<int>{ 3, 0, 1, 2 });
	CHECK(MoveInOrder(MakeOrder(4), 2, 2) == MakeOrder(4));
	CHECK(MoveInOrder(MakeOrder(4), 2, 3) == MakeOrder(4));
}

TEST_CASE_FIXTURE(ListFixture, "Elements of several entities")
{
	const entt::entity a = Add("A"), b = Add("B"), c = Add("C");
	Registry.emplace<ListHolder>(a).Numbers = { 1.0f, 2.0f };
	Registry.emplace<ListHolder>(b).Numbers = { 1.0f, 5.0f };
	Registry.emplace<ListHolder>(c).Numbers = { 1.0f };
	const Editor::Entities both = { a, b };
	CHECK(HasSameCount(Registry, both, Place("Numbers")));
	CHECK_FALSE(HasSameCount(Registry, { a, b, c }, Place("Numbers")));
	CHECK(HasSameValue(Registry, both, Place("Numbers", 0)));
	CHECK_FALSE(HasSameValue(Registry, both, Place("Numbers", 1)));
	CHECK_FALSE(HasSameValue(Registry, both, Place("Numbers")));

	// A shift keeps the distance, as for a single number (Chapter 70)
	NumberChange change;
	change.Begin(Registry, both, Place("Numbers", 1), 0);
	change.Drag(Registry, 3.0, true, false);
	CHECK(Get(a).Numbers[1] == 3.0f);
	CHECK(Get(b).Numbers[1] == 6.0f);

	// Somebody makes one list shorter in the middle of it
	Get(b).Numbers.pop_back();
	change.Drag(Registry, 4.0, true, false);
	change.Cancel(Registry);
	CHECK(Get(a).Numbers[1] == 2.0f);
	CHECK(Get(b).Numbers.size() == 1);
}

TEST_CASE_FIXTURE(ListFixture, "Rearranging lists")
{
	const entt::entity a = Add("A"), b = Add("B");
	Registry.emplace<ListHolder>(a).Words = { "x", "y", "z" };
	Registry.emplace<ListHolder>(b).Words = { "1", "2" };
	Arrange(Registry, { a, b }, Place("Words"), { 2, 1, 1, -1 });
	CHECK(Get(a).Words == std::vector<std::string>{ "z", "y", "y", "" });
	CHECK(Get(b).Words == std::vector<std::string>{ "2", "2", "" });

	Get(a).Targets = { b };
	Arrange(Registry, { a }, Place("Targets"), { 0, -1 });
	CHECK(Get(a).Targets == std::vector<entt::entity>{ b, Nobody });
	CHECK(CountElements(Registry, a, Place("Car")) == 0);
	CHECK(CountElements(Registry, a, Place("Words", 1)) == 4);

	CHECK(GetDefault(Place("Words")).has_value());
	CHECK_FALSE(GetDefault(Place("Words", 0)).has_value());
	CHECK_FALSE(GetDefault(Place("Cars")).has_value());
}

TEST_CASE_FIXTURE(ListFixture, "Lists of prefabs and scenes to choose from")
{
	WriteLamp();
	std::ofstream(Folder / "assets/next.scene") << "{}";
	const entt::entity holder = Add("Holder");
	Registry.emplace<ListHolder>(holder).Cars = { nullptr };
	CHECK(ListAssets(Place("Cars", 0).Get(Registry, holder)) == std::vector<std::string>{ Lamp });
	CHECK(ListAssets(Place("Next").Get(Registry, holder)) == std::vector<std::string>{ "assets/next.scene" });
}
```

---

## Step 9: A Lane That Fills Itself

Now the game. A lane is one entity in the middle of its row, and it creates the cars when the level starts.

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 // Chapter 66d: The game is a library, and the player starts it.
 // Chapter 66f: A Tiny Complete Game — a duck has to cross the street.
 // Chapter 66g: Life — nothing in the room stands still.
+// Chapter 70d: Lists and Prefab References — lanes with cars that are different each time.

 #include <VizEngine/Game.h>
 #include <algorithm>
 #include <cmath>
 #include <optional>
+#include <random>

 using namespace VizEngine;  // Nobody includes this file, so the names cannot get in the way of others

...
 	}
 };

+// Creates the cars of one row when the level starts. They come at random, from a list of prefabs
+struct Lane : public Behaviour
+{
+	std::vector<std::shared_ptr<const Prefab>> Cars;  // More often in the list, more often in the street
+	float Speed = 3.0f;    // Of all of them. Negative: to -x
+	float MinGap = 4.0f;   // In meters, from the middle of a car to the next one
+	float MaxGap = 8.0f;
+
+	void OnStart() override
+	{
+		if (Cars.empty()) return;
+		static std::mt19937 s_Random{ std::random_device{}() };
+		std::uniform_int_distribution<size_t> pickCar(0, Cars.size() - 1);
+		std::uniform_real_distribution<float> pickGap(MinGap, std::max(MinGap, MaxGap));
+
+		const float range = Car().Range;
+		const float first = -range + pickGap(s_Random) - MinGap;
+		// The last car is also the one before the first, because it comes back on the other side
+		for (float x = first; x <= first + 2.0f * range - MinGap; x += pickGap(s_Random))
+		{
+			const entt::entity entity = AddPrefab(GetScene(), Cars[pickCar(s_Random)]);
+			Car* car = Find<Car>(entity);
+			if (!car) continue;  // The prefab is missing, or it is no car
+			car->Speed = Speed;
+			Transform& transform = *Find<Transform>(entity);
+			transform.Position = Get<Transform>().Position + glm::vec3(x, 0.0f, 0.0f);
+			transform.Rotation.y = Speed < 0.0f ? glm::radians(180.0f) : 0.0f;
+			GetScene().GetRegistry().emplace<Transient>(entity);  // Not in a file, or the lane would create them twice
+		}
+	}
+};
+
 // Waits on the rug for the duck, and is happy when it comes
 struct Duckling : public Behaviour
 {
...
 // The rules of the game, from top to bottom
 struct Level : public Behaviour
 {
-	std::string Next;  // The scene of the next level. Empty: this is the last one
+	SceneLink Next;  // The next level. Empty: this is the last one

 	void OnStart() override { Run(Play()); }

...
 			co_await Seconds{ 1.2f };
 			runtime.SwitchScene(runtime.GetScenePath());
 		}
-		else if (!Next.empty())
+		else if (!Next.Path.empty())
 		{
 			m_Text = "You made it!";
 			co_await Seconds{ 1.2f };
-			runtime.SwitchScene(Next);
+			runtime.SwitchScene(Next.Path);
 		}
 		else
 		{
...
 	ComponentRegistry::Register<Car>("Car")
 		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
 		.Field("Range", &Car::Range, { 1.0f, 50.0f });
+	ComponentRegistry::Register<Lane>("Lane")
+		.Field("Cars", &Lane::Cars)
+		.Field("Speed", &Lane::Speed, { -10.0f, 10.0f })
+		.Field("MinGap", &Lane::MinGap, { 2.0f, 20.0f })
+		.Field("MaxGap", &Lane::MaxGap, { 2.0f, 20.0f });
 	ComponentRegistry::Register<Duckling>("Duckling");
 	ComponentRegistry::Register<Sway>("Sway")
 		.Field("Move", &Sway::Move)
```

**The gaps are random, and not the places.** With random places, two cars could be inside of each other, or a row could be closed. A gap between 4 and 8 meters is never too small for the duck. The limits are fields, so a level can be harder without a line of code.

**Why does the loop end before the street does?** A car that leaves on one side comes back on the other. So the last car drives in front of the first one, and there has to be a gap between those two as well.

**`Transient`** (**Chapter 60**) keeps the cars out of files. When you build the game while it runs, the scene is written and read again (**Chapter 66e**). The cars would be in this text, the lane would start again, and there would be twice as many.

**A car more often in the list is more often in the street.** Two night cars and one normal car give one car in three with its lights off. A number for each car would need a list of pairs. To write the same prefab twice is simpler, and everybody understands it.

**`Next` was a text and is a `SceneLink` now.** The files stay as they are, because both are written as a text.

---

## Step 10: Level 3, Made in the Editor

Install the engine again, and build the game with it, as in **Chapter 68**:

```bash
# Windows
cmake -B build
cmake --build build --config RelWithDebInfo
cmake --install build --config RelWithDebInfo --prefix ../VizPsycheEngine
cd ..\DuckDuckRun
cmake --build build --config Debug
..\VizPsycheEngine\bin\Editor.exe build\Debug\DuckDuckRun.paths.json

# Linux
cmake -B build-release -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build-release
cmake --install build-release --prefix ../VizPsycheEngine
cd ../DuckDuckRun
cmake --build build
../VizPsycheEngine/bin/Editor build/DuckDuckRun.paths.json
```

**Chapter 66f** had a list of what was missing. One line of it was: "We typed the place of each car, and started the game to see if it is right." This level needs no typing.

1. Open `level2.scene`, choose **File > Save Scene As...**, and give it the name `level3`.
2. Choose **Create > Empty**, and name the new entity `Lane 1`. Set its **Position** to 0, 0 and -6, the first row of the street.
3. Add the component **Lane** to it.
4. Drag **Car 1** from the tree onto the line **Cars**, and do it again. The list has two elements, both `night_car.prefab`.
5. Click the plus at the end of the line **Cars**. The new element is empty. Open its list, and choose `car.prefab`:

   ![The third element of the list Cars is open, and shows the files of the game with a search field](../images/70d-prefab.png)

6. Set **Speed** to 3.5.
7. Select **Lane 1**, and press Ctrl+D five times. Each copy has the same list. Give them these values:

   | | Lane 1 | Lane 2 | Lane 3 | Lane 4 | Lane 5 | Lane 6 |
   |---|---|---|---|---|---|---|
   | Z of **Position** | -6 | -5 | -4 | -3 | -2 | -1 |
   | **Speed** | 3.5 | -4 | 5 | -3 | 5.5 | -4.5 |

8. Select **Car 1**, hold Shift and click on the last car. Press Delete, and confirm it. The street is empty, and it stays like that in the editor, because the lanes do nothing until the game runs.
9. Save with Ctrl+S.
10. Open `level2.scene`, select **Level**, and choose `level3.scene` for **Next**. Save again.

Your file has other IDs than ours. This is the one that we use for the pictures, if you want to compare:

**Create `../DuckDuckRun/assets/scenes/level3.scene`:**

```json
{
  "Version": 2,
  "Camera": "66f00000-0000-4000-8000-000000000001",
  "Materials": [],
  "Entities": [
    {
      "ID": "66f00000-0000-4000-8000-000000000001",
      "Components": {
        "Name": { "Value": "Camera" },
        "Transform": { "Position": [ 0.0, 13.2, -17.0 ], "Rotation": [ 41.0, 0.0, 0.0 ] },
        "CameraLens": { "FOV": 34.0 },
        "FollowDuck": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000002",
      "Components": {
        "Name": { "Value": "Look" },
        "Environment": { "Sky": "assets/polyhaven/lythwood_room_1k.hdr", "IBLIntensity": 0.12 },
        "PostProcessing": { "Exposure": 1.15, "BloomThreshold": 1.0, "BloomIntensity": 0.08 }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000003",
      "Components": {
        "Name": { "Value": "Moon" },
        "DirectionalLight": { "Direction": [ -0.72, -0.62, 0.2 ], "Diffuse": [ 1.3, 2.3, 4.8 ] }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000004",
      "Prefab": "assets/prefabs/room.prefab",
      "Components": {
        "Name": { "Value": "Room" }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000005",
      "Prefab": "assets/prefabs/chess_pieces.prefab",
      "Components": {
        "Name": { "Value": "Chess Pieces" },
        "Transform": { "Position": [ 0.0, 0.0, -8.3 ] }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000006",
      "Components": {
        "Name": { "Value": "Duck" },
        "Transform": { "Position": [ 0.0, 0.0, -7.0 ], "Rotation": [ 0.0, -90.0, 0.0 ], "Scale": [ 0.0054, 0.0054, 0.0054 ] },
        "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" },
        "SmoothMotion": {},
        "Duck": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000007",
      "Components": {
        "Name": { "Value": "Level" },
        "Level": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000008",
      "Prefab": "assets/prefabs/oil_lamp.prefab",
      "Components": {
        "Name": { "Value": "Oil Lamp" },
        "Transform": { "Position": [ -7.6, 0.0, 2.6 ] }
      }
    },
    {
      "ID": "70d00000-0000-4000-8000-000000000001",
      "Components": {
        "Name": { "Value": "Lane 1" },
        "Transform": { "Position": [ 0.0, 0.0, -6.0 ] },
        "Lane": {
          "Cars": [ "assets/prefabs/night_car.prefab", "assets/prefabs/night_car.prefab", "assets/prefabs/car.prefab" ],
          "Speed": 3.5
        }
      }
    },
    {
      "ID": "70d00000-0000-4000-8000-000000000002",
      "Components": {
        "Name": { "Value": "Lane 2" },
        "Transform": { "Position": [ 0.0, 0.0, -5.0 ] },
        "Lane": {
          "Cars": [ "assets/prefabs/night_car.prefab", "assets/prefabs/night_car.prefab", "assets/prefabs/car.prefab" ],
          "Speed": -4.0
        }
      }
    },
    {
      "ID": "70d00000-0000-4000-8000-000000000003",
      "Components": {
        "Name": { "Value": "Lane 3" },
        "Transform": { "Position": [ 0.0, 0.0, -4.0 ] },
        "Lane": {
          "Cars": [ "assets/prefabs/night_car.prefab", "assets/prefabs/night_car.prefab", "assets/prefabs/car.prefab" ],
          "Speed": 5.0
        }
      }
    },
    {
      "ID": "70d00000-0000-4000-8000-000000000004",
      "Components": {
        "Name": { "Value": "Lane 4" },
        "Transform": { "Position": [ 0.0, 0.0, -3.0 ] },
        "Lane": {
          "Cars": [ "assets/prefabs/night_car.prefab", "assets/prefabs/night_car.prefab", "assets/prefabs/car.prefab" ],
          "Speed": -3.0
        }
      }
    },
    {
      "ID": "70d00000-0000-4000-8000-000000000005",
      "Components": {
        "Name": { "Value": "Lane 5" },
        "Transform": { "Position": [ 0.0, 0.0, -2.0 ] },
        "Lane": {
          "Cars": [ "assets/prefabs/night_car.prefab", "assets/prefabs/night_car.prefab", "assets/prefabs/car.prefab" ],
          "Speed": 5.5
        }
      }
    },
    {
      "ID": "70d00000-0000-4000-8000-000000000006",
      "Components": {
        "Name": { "Value": "Lane 6" },
        "Transform": { "Position": [ 0.0, 0.0, -1.0 ] },
        "Lane": {
          "Cars": [ "assets/prefabs/night_car.prefab", "assets/prefabs/night_car.prefab", "assets/prefabs/car.prefab" ],
          "Speed": -4.5
        }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000009",
      "Prefab": "assets/prefabs/ducklings.prefab",
      "Components": {
        "Name": { "Value": "Ducklings" },
        "Transform": { "Position": [ 0.0, 0.03, 0.0 ] }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000010",
      "Prefab": "assets/prefabs/garden.prefab",
      "Components": {
        "Name": { "Value": "Garden" }
      }
    }
  ]
}
```

**Update `../DuckDuckRun/assets/scenes/level2.scene`:**

```diff
       "ID": "66f00000-0000-4000-8000-000000000007",
       "Components": {
         "Name": { "Value": "Level" },
-        "Level": {}
+        "Level": { "Next": "assets/scenes/level3.scene" }
       }
     },
     {
```

---

## Build and Run

The engine with its tests:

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

And the game:

```bash
# Windows
cd ..\DuckDuckRun
..\VizPsycheEngine\bin\Player.exe build\Debug\DuckDuckRun.paths.json

# Linux
cd ../DuckDuckRun
../VizPsycheEngine/bin/Player build/DuckDuckRun.paths.json
```

### Check it

Start with the editor and `level3.scene`:

1. **Move an element.** Take the third car of **Lane 1** at its number, and drag it up:

   ![The list Cars with three elements. The third one is under the mouse, and a line between the first and the second one shows where it will go](../images/70d-list.png)

   Then open the menu of an element with the right button. **Duplicate**, **Insert Above** and the two moves do the same without dragging.
2. **Several lanes.** Select two lanes, and change the **Speed** of both. Now remove one car from only one of them, and select both again:

   ![Two lanes are selected. The line Cars says Different, and has the button Make Equal](../images/70d-mixed.png)

   **Make Equal** gives both the list of the lane that you have selected last.
3. **A list in a copy.** Choose **Prefab > Save as Prefab...** for **Lane 1**, and create a second copy of it. Remove a car from its list, and hold the mouse over **Cars**:

   ![A copy of a lane. Cars has a mark and two elements, and a tooltip lists the three cars of the prefab](../images/70d-copy.png)

   The arrow brings the list of the prefab back. Close the scene with **Don't Save**, and delete the new prefab file.
4. **A missing file.** Rename `car.prefab` in the folder of the game, and start the editor again. The third element says **(missing)**, and saving keeps it. Give the file its old name back.
5. **Play it.** Set the scene in `DuckDuckRun.vizproject` to `level3.scene` for a moment, and start the player:

   ![The third level in the player. The room is dark, and six rows of toy cars drive over the floor, some with headlights and some without](../images/70d-game.png)

   Start it again. The cars are at other places.
6. **From the beginning.** Bring back `level1.scene` in the project file, and cross all three streets.

---

## What Does It Cost?

Measured with a Release build on a Ryzen 9 7950X3D:

| | Time |
|---|---|
| First copy of a car | 32 ms, because its model is loaded only now |
| Each other copy | about 0.1 ms |
| Inspector with a list of 1000 numbers | 0.08 ms per frame |

The first line is no problem here, because the lanes start together with the level. In the middle of a game, it would be a visible stop.

We have also asked if the level can always be won. A small program has made 200 random levels, and has searched a way for the duck in each of them. It has found one every time, and the slowest took 4.7 seconds. With gaps between 3 and 6 meters, there was still always a way, but one of them took 11 seconds.

---

## Limits of the Method

- **No lists of `bool`.** A list of numbers with two names (`Choice()`) does the same.
- **No lists of groups**, such as a car *and* its speed. An entity for each group works today, and each lane is one.
- **A changed list in a copy does not follow its prefab.** If the prefab gets a new car, this copy does not have it.
- **A prefab in a field is loaded, but its meshes and textures are not.** They come with the first copy.
- **The lanes are empty in the editor.** The code of a game runs only in the player.
- **Elements cannot move from one list to another.**
- **Renaming a file** does not change the fields that point to it. For a prefab, **Use Another File** does it, if the scene has a copy of it too. For a scene, you choose it again.
- **Not tried:** Visual Studio and a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A new element of a list of entities points to the camera | `entt::entity()` is entity 0 | `MakeElement()` |
| A duplicated object still uses the parts of the old one | The code asks with `std::get_if()`, which finds no list | `ForEachValue()` |
| Elements move up after loading | Empty ones have no entry in the file | Write `null` |
| `std::bad_variant_access` when an entity with a list of materials is selected | `std::get()` for a single material | Ask `IsList` first |
| A button after `SameLine(x)` is outside of the window | In a table, `x` counts from the column | `SameLine()`, then `SetCursorPosX()` |
| Dropping works only over the right column | ImGui cuts the drop area at the current column | `PushClipRect()` for the whole line |
| Twice as many cars after a new build | The cars are saved, and the lane makes them again | `Transient` |

---

## Milestone

**Chapter 70d Complete — Lists and Prefab References**

At this point, your engine has:

**Lists as fields**, for each type except `bool`, in files, copies and prefabs.

**Prefabs and scenes as fields**, which survive a missing file.

**An editor for lists**, with adding, removing and dragging, also for several entities.

**A game with three levels**, and the last one was made without typing a single number into a file.

---

## Exercises

1. **An element for each side.** Give `Lane` a second list with the name `Trucks` that is used only if `Speed` is negative. *Check:* only the lanes to the left show the cars from this list.
2. **Shuffle.** Add **Shuffle** to the menu of a field with a list. All that you need is an order. *Check:* two lanes with different cars and the same length are selected. After the shuffle, both have the same new order, and each one still has its own cars.
3. **A level that repeats.** Give `Level` a field `Seed`, and let the lanes use it for their random numbers, unless it is 0. Give each lane its own numbers, or all rows look the same. *Check:* start the level three times with the same number. The cars are at the same places each time.

---

## What's Next

You can now change everything in a scene with the mouse. That also means that you can break everything with the mouse. If you remove the wrong car from a list, the only way back is to open the scene again.

**Chapter 70e: Undo System** gives each change a way back.

> **Next:** [Chapter 70e: Undo System](70e_UndoSystem.md)

> **Previous:** [Chapter 70c: Values of Materials](70c_ValuesOfMaterials.md)

> **Index:** [Table of Contents](INDEX.md)
