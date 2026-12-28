\newpage

# Chapter 70: Inspector and Properties

You can select a street lamp, but you cannot make it brighter. In this chapter, the editor gets the panel that shows all values of an entity. It works with ten lamps as well as with one.

---

## Introduction

Open the street in the editor, and select the light of a lamp. Orange lines in the picture show its range. What the range is, the editor does not say, and there is no way to change it. For that you still need the Sandbox, or a text editor and the scene file.

We have had an inspector since **Chapter 58**. `DrawInspector()` draws the components of one entity, and each widget gets a pointer straight into the component. That is short, and good enough for the Sandbox. For the editor, it is not:

1. **It knows one entity.** The street has ten lamps. If all of them are too dark, you change ten numbers.
2. **Nobody knows when a change begins and ends.** The widget writes a new value in each frame in which the mouse moves. You cannot go back to the value from before.
3. **It can do little with a value.** There is no way back to the default, no copy and no search in long lists.

**This chapter's solution** separates two things that `DrawField()` does at once. A widget finds out *what* you want. A function that knows nothing about widgets does it, for all selected entities.

The idea to keep from this chapter:

> **The panel does not change a component. It says which value the selection should get, and one function writes it.**

---

## What We're Building

![The editor with the street at night. At the right is the new panel. It shows the light of a lamp: its name, the prefab that it belongs to, and the values of Transform and Point Light, with a button next to those that are not the default](../images/70-inspector.png)

| Class / File | Description |
|---|---|
| **Calculation** | What somebody types into a number field: `2*(1.5+1)` or `+=0.5`. |
| **FieldEditing** | One value of several entities: compare, write, default. `NumberChange` lasts from the start of a drag to its end. |
| **ComponentEditing** | Which components the entities have in common. Adds, removes and resets them. |
| **SceneFile** update | One component, or one of its values, as text for the clipboard. |
| **Picker** | A list with a search, for entities, files and components. |
| **FieldWidgets** | One widget for each type of field. |
| **InspectorPanel** | The panel, with search, lock and options. |
| **HierarchyPanel** update | An entity can be dragged to a field. |

---

## Background

### Shift, or set?

Five lamps have the ranges 5, 6, 7, 8 and 9. You drag the number. What should happen?

There are two good answers. Either all lamps get the same number, or all get larger by the same amount. Both are useful. If you *type* a number, you know what you want, and everybody gets it. If you *drag*, you look at the picture and want a little more light. Then the lamps should keep their differences. So typing sets, and dragging shifts. An option changes the second one.

The simple way to shift is to add the movement of the mouse in each frame. It goes wrong at the end of the range. Say it ends at 10, and you drag up by 3 and back down by 3:

| | 5 | 9 |
|---|---|---|
| Up by 3, added in each frame | 8 | 10, because it stops there |
| Back by 3 | 5 | **7** |
| Up by 3, counted from the start | 8 | 10 |
| Back by 3 | 5 | **9** |

So we remember the values from the start of the drag, and calculate each time from there. This also gives us the way back: when you press Escape, all entities get their old values.

```mermaid
flowchart LR
    A["Mouse button down"] -->|Begin| B["Remember all values"]
    B --> C["Mouse moves"]
    C -->|Drag| D["Old value + difference"]
    D --> C
    C -->|"button up: End"| E["New values stay"]
    C -->|"Escape: Cancel"| F["Old values are back"]
```

### What is the default?

A button should bring back the default of a value. Where do we find it? Not in `ComponentType`: nobody has told it. But a new component has all its defaults. So we make one, look at it, and throw it away.

It must not be in the scene. The scene has hooks that react to new components, and for a behaviour, they call `OnDestroy()` when it goes (**Chapter 66**). An empty registry of its own has no hooks.

### When may a component come or go?

EnTT keeps components of one type side by side in memory. If one of them goes, another one takes its place. A widget holds a pointer into a component, so nothing may be added or removed while widgets are being drawn. The panel writes down what to do, and does it at the end.

---

## Step 1: Typing a Calculation

**Create `Editor/src/Core/Calculation.h`:**

```cpp
// Editor/src/Core/Calculation.h
// Chapter 70: Inspector — what somebody types into a number field.

#pragma once

#include <optional>
#include <string>

namespace Editor
{
	/** "3*0.25" is a new value. "+= 2" changes the old one, which can be another one in each selected entity. */
	struct Calculation
	{
		char Operator = '\0';  // One of + - * /, or none for a new value
		double Number = 0.0;

		double Apply(double old) const;
	};

	/** Numbers, + - * / and brackets. Nothing if the text makes no sense, or if the result is no number. */
	std::optional<Calculation> ReadCalculation(const std::string& text);
}
```

The two forms are different for several entities. `3*0.25` is one number for all of them. `*=2` doubles each one's own number.

**Create `Editor/src/Core/Calculation.cpp`:**

```cpp
// Editor/src/Core/Calculation.cpp

#include "Calculation.h"

#include <charconv>
#include <cmath>

namespace Editor
{
	double Calculation::Apply(double old) const
	{
		switch (Operator)
		{
			case '+': return old + Number;
			case '-': return old - Number;
			case '*': return old * Number;
			case '/': return old / Number;
			default: return Number;
		}
	}

	// One function for each rank: a sum consists of products, a product of single values, and a value can be a sum in brackets
	class Reader
	{
	public:
		explicit Reader(const std::string& text) : m_Place(text.data()), m_End(text.data() + text.size()) {}

		std::optional<double> ReadAll()
		{
			const double result = ReadSum();
			SkipSpaces();
			if (m_HasFailed || m_Place != m_End || !std::isfinite(result)) return std::nullopt;
			return result;
		}

	private:
		double ReadSum()
		{
			double sum = ReadProduct();
			while (true)
			{
				if (Take('+')) sum += ReadProduct();
				else if (Take('-')) sum -= ReadProduct();
				else return sum;
			}
		}

		double ReadProduct()
		{
			double product = ReadValue();
			while (true)
			{
				if (Take('*')) product *= ReadValue();
				else if (Take('/')) product /= ReadValue();
				else return product;
			}
		}

		double ReadValue()
		{
			if (Take('-')) return -ReadValue();
			if (Take('+')) return ReadValue();
			if (Take('('))
			{
				const double sum = ReadSum();
				m_HasFailed |= !Take(')');
				return sum;
			}
			SkipSpaces();
			double number = 0.0;
			const auto [end, error] = std::from_chars(m_Place, m_End, number);
			m_HasFailed |= error != std::errc();
			m_Place = end;
			return number;
		}

		void SkipSpaces()
		{
			while (m_Place != m_End && *m_Place == ' ') m_Place++;
		}

		bool Take(char wanted)
		{
			SkipSpaces();
			if (m_Place == m_End || *m_Place != wanted) return false;
			m_Place++;
			return true;
		}

		const char* m_Place;
		const char* m_End;
		bool m_HasFailed = false;
	};

	std::optional<Calculation> ReadCalculation(const std::string& text)
	{
		Calculation result;
		std::string rest = text;
		const size_t first = text.find_first_not_of(' ');
		if (first != std::string::npos && first + 1 < text.size() && text[first + 1] == '=' && std::string("+-*/").find(text[first]) != std::string::npos)
		{
			result.Operator = text[first];
			rest = text.substr(first + 2);
		}
		const auto number = Reader(rest).ReadAll();
		if (!number || (result.Operator == '/' && *number == 0.0)) return std::nullopt;
		result.Number = *number;
		return result;
	}
}
```

**Three functions, three ranks.** `ReadSum()` asks `ReadProduct()` for its parts, so `2*3` is finished before anything is added to it. `ReadValue()` can start again from the top when it finds a bracket. This way to read a text is called *recursive descent*, and many compilers do it like this.

**`-2` is a number**, not "two less". Otherwise you could not type a negative position. That is why the short form needs the `=`.

---

## Step 2: One Value of Several Entities

**Create `Editor/src/Core/FieldEditing.h`:**

```cpp
// Editor/src/Core/FieldEditing.h
// Chapter 70: Inspector — one value of several entities.

#pragma once

#include "Calculation.h"

#include <VizEngine/Core/ComponentRegistry.h>

#include <optional>
#include <string>
#include <variant>
#include <vector>

namespace Editor
{
	using Entities = std::vector<entt::entity>;  // In this file, the first one is the main one

	/** FieldValue points to a value in a component. This is the value itself, with the same list of types. */
	template <typename Pointers> struct ValuesOf;
	template <typename... Types> struct ValuesOf<std::variant<Types*...>> { using Type = std::variant<Types...>; };
	using StoredValue = ValuesOf<VizEngine::FieldValue>::Type;

	StoredValue ReadValue(const VizEngine::FieldValue& value);

	/** A field that all these entities have. */
	struct FieldPlace
	{
		const VizEngine::ComponentType* Type = nullptr;
		const VizEngine::ComponentField* Field = nullptr;

		VizEngine::FieldValue Get(entt::registry& registry, entt::entity entity) const { return Field->Get(Type->Find(registry, entity)); }
	};

	/** False if one of them has another value than the main one. */
	bool HasSameValue(entt::registry& registry, const Entities& entities, const FieldPlace& place);
	bool HasValue(entt::registry& registry, const Entities& entities, const FieldPlace& place, const StoredValue& value);

	/** All of them get the value. */
	void SetValue(entt::registry& registry, const Entities& entities, const FieldPlace& place, const StoredValue& value);

	// ----- Defaults -----

	/**
	 * What a new component has there. Makes one each time, because a new build of the game can have other defaults.
	 * Nothing for entities, meshes, materials and skies: an empty field is no useful default.
	 */
	std::optional<StoredValue> GetDefault(const FieldPlace& place);

	// ----- Numbers -----

	/** A vector has three, an angle counts in degrees. 0 if the value is no number, or a color, or stands for a name. */
	int CountNumbers(const FieldPlace& place, const VizEngine::FieldValue& value);
	double GetNumber(const FieldPlace& place, const VizEngine::FieldValue& value, int index);
	void SetNumber(const FieldPlace& place, const VizEngine::FieldValue& value, int index, double number);

	bool HasSameNumber(entt::registry& registry, const Entities& entities, const FieldPlace& place, int index);

	/**
	 * From the moment when the mouse takes a number until it lets go. Remembers the values from before,
	 * because the entities have to keep their distances, also if one of them was at the end of the range for a while.
	 */
	class NumberChange
	{
	public:
		void Begin(entt::registry& registry, const Entities& entities, const FieldPlace& place, int index);

		/**
		 * @param number For the main entity
		 * @param isShift The others change by the same amount. Otherwise, they get the same number
		 * @param keepProportions The other numbers of a vector grow by the same factor
		 */
		void Drag(entt::registry& registry, double number, bool isShift, bool keepProportions);

		/** What somebody has typed. Not limited by the range, which is only for the mouse (Chapter 58). */
		void Type(entt::registry& registry, const Calculation& calculation, bool keepProportions);

		/** The values from before. */
		void Cancel(entt::registry& registry);
		void End() { m_Entities.clear(); }

		bool IsActive() const { return !m_Entities.empty(); }

	private:
		void Set(entt::registry& registry, size_t entity, double number, bool keepProportions);
		// The scene can have changed since Begin()
		bool Exists(const entt::registry& registry, size_t entity) const;

		Entities m_Entities;
		std::vector<StoredValue> m_Before;
		FieldPlace m_Place;
		int m_Index = 0;
	};
}
```

**`StoredValue`** is made from `FieldValue` by the compiler. `FieldValue` is a list of pointer types (**Chapter 58**), and `ValuesOf` takes the star away from each one. If a later type joins the first list, it is in the second one too.

**Create `Editor/src/Core/FieldEditing.cpp`:**

```cpp
// Editor/src/Core/FieldEditing.cpp

#include "FieldEditing.h"

#include <VizEngine/Core/Components.h>

#include <algorithm>
#include <cmath>
#include <type_traits>

namespace Editor
{
	using VizEngine::FieldValue;

	StoredValue ReadValue(const FieldValue& value)
	{
		return std::visit([](const auto* pointer) -> StoredValue { return *pointer; }, value);
	}

	static void WriteValue(const FieldValue& to, const StoredValue& value)
	{
		std::visit([&](auto* pointer)
		{
			// A value of another type changes nothing
			if (const auto* same = std::get_if<std::remove_pointer_t<decltype(pointer)>>(&value)) *pointer = *same;
		}, to);
	}

	static bool IsSame(const FieldValue& a, const StoredValue& b)
	{
		return std::visit([&](const auto* pointer)
		{
			using Type = std::remove_cvref_t<decltype(*pointer)>;
			const Type* other = std::get_if<Type>(&b);
			if constexpr (std::is_same_v<Type, VizEngine::MessageName>)
				return other && pointer->Value == other->Value;
			else
				return other && *pointer == *other;
		}, a);
	}

	bool HasValue(entt::registry& registry, const Entities& entities, const FieldPlace& place, const StoredValue& value)
	{
		return std::all_of(entities.begin(), entities.end(), [&](entt::entity entity) { return IsSame(place.Get(registry, entity), value); });
	}

	bool HasSameValue(entt::registry& registry, const Entities& entities, const FieldPlace& place)
	{
		return HasValue(registry, entities, place, ReadValue(place.Get(registry, entities.front())));
	}

	void SetValue(entt::registry& registry, const Entities& entities, const FieldPlace& place, const StoredValue& value)
	{
		for (entt::entity entity : entities)
		{
			WriteValue(place.Get(registry, entity), value);
			// It does not wait for a missing part any more (Chapter 69d)
			if (auto* kept = registry.try_get<VizEngine::KeptReferences>(entity)) kept->IDs.erase(place.Type->Name + "." + place.Field->Name);
		}
	}

	// =========================================================================
	// Defaults
	// =========================================================================

	std::optional<StoredValue> GetDefault(const FieldPlace& place)
	{
		// A registry of its own, so that no behaviour starts and nobody sees the component
		entt::registry registry;
		const entt::entity entity = registry.create();
		place.Type->Add(registry, entity);
		const FieldValue value = place.Get(registry, entity);
		return std::visit([&](const auto* pointer) -> std::optional<StoredValue>
		{
			using Type = std::remove_cvref_t<decltype(*pointer)>;
			if constexpr (std::is_arithmetic_v<Type> || std::is_same_v<Type, std::string> || std::is_same_v<Type, glm::vec3> || std::is_same_v<Type, VizEngine::MessageName>)
				return *pointer;
			else
				return std::nullopt;
		}, value);
	}
```

`SetValue()` is the function from the box at the start of the chapter. The panel uses it for switches, texts, colors, references, assets, and for the way back to the default. It also forgets an ID that waits for a missing part (**Chapter 69d**), because you have chosen something else now.

**Continue `Editor/src/Core/FieldEditing.cpp`:**

```cpp
	// =========================================================================
	// Numbers
	// =========================================================================

	int CountNumbers(const FieldPlace& place, const FieldValue& value)
	{
		if (place.Field->Color || !place.Field->Choices.empty()) return 0;
		if (std::holds_alternative<glm::vec3*>(value)) return 3;
		return std::holds_alternative<float*>(value) || std::holds_alternative<int*>(value) ? 1 : 0;
	}

	double GetNumber(const FieldPlace& place, const FieldValue& value, int index)
	{
		if (auto* const* number = std::get_if<float*>(&value)) return **number;
		if (auto* const* number = std::get_if<int*>(&value)) return **number;
		const float number = (*std::get<glm::vec3*>(value))[index];
		return place.Field->Degrees ? glm::degrees(number) : number;
	}

	void SetNumber(const FieldPlace& place, const FieldValue& value, int index, double number)
	{
		if (auto* const* target = std::get_if<float*>(&value))
			**target = static_cast<float>(number);
		else if (auto* const* whole = std::get_if<int*>(&value))
			**whole = static_cast<int>(std::lround(std::clamp(number, -2147483648.0, 2147483647.0)));
		else
			(*std::get<glm::vec3*>(value))[index] = static_cast<float>(place.Field->Degrees ? glm::radians(number) : number);
	}

	bool HasSameNumber(entt::registry& registry, const Entities& entities, const FieldPlace& place, int index)
	{
		const double first = GetNumber(place, place.Get(registry, entities.front()), index);
		return std::all_of(entities.begin(), entities.end(),
			[&](entt::entity entity) { return GetNumber(place, place.Get(registry, entity), index) == first; });
	}
```

Everything is a `double` here, also a whole number. So there is only one way to drag and one way to type.

**Continue `Editor/src/Core/FieldEditing.cpp`:**

```cpp
	// =========================================================================
	// From the start of a change to its end
	// =========================================================================

	// A pointer to the stored value, so that the functions above work with it too
	static FieldValue PointTo(StoredValue& value)
	{
		return std::visit([](auto& stored) -> FieldValue { return &stored; }, value);
	}

	void NumberChange::Begin(entt::registry& registry, const Entities& entities, const FieldPlace& place, int index)
	{
		m_Entities = entities;
		m_Place = place;
		m_Index = index;
		m_Before.clear();
		for (entt::entity entity : entities)
			m_Before.push_back(ReadValue(place.Get(registry, entity)));
	}

	bool NumberChange::Exists(const entt::registry& registry, size_t entity) const
	{
		return registry.valid(m_Entities[entity]) && m_Place.Type->Has(registry, m_Entities[entity]);
	}

	void NumberChange::Set(entt::registry& registry, size_t entity, double number, bool keepProportions)
	{
		if (!Exists(registry, entity)) return;
		const FieldValue value = m_Place.Get(registry, m_Entities[entity]);
		const FieldValue before = PointTo(m_Before[entity]);
		const double old = GetNumber(m_Place, before, m_Index);
		WriteValue(value, m_Before[entity]);  // The other numbers start from there too
		if (number == old) return;            // Degrees and back is not always the same number (Chapter 58)

		if (keepProportions && old != 0.0)
		{
			for (int i = 0; i < CountNumbers(m_Place, value); i++)
			{
				if (i != m_Index) SetNumber(m_Place, value, i, GetNumber(m_Place, before, i) * number / old);
			}
		}
		SetNumber(m_Place, value, m_Index, number);
	}

	void NumberChange::Drag(entt::registry& registry, double number, bool isShift, bool keepProportions)
	{
		if (!IsActive()) return;
		const VizEngine::FieldRange& range = m_Place.Field->Range;
		const double difference = number - GetNumber(m_Place, PointTo(m_Before.front()), m_Index);
		for (size_t i = 0; i < m_Entities.size(); i++)
		{
			double wanted = number;
			if (isShift && i > 0)
			{
				const double old = GetNumber(m_Place, PointTo(m_Before[i]), m_Index);
				wanted = old + difference;
				// Code and files can set values outside of the range. Those stay possible
				if (range.Min < range.Max)
					wanted = std::clamp(wanted, std::min<double>(range.Min, old), std::max<double>(range.Max, old));
			}
			Set(registry, i, wanted, keepProportions);
		}
	}

	void NumberChange::Type(entt::registry& registry, const Calculation& calculation, bool keepProportions)
	{
		for (size_t i = 0; i < m_Entities.size(); i++)
			Set(registry, i, calculation.Apply(GetNumber(m_Place, PointTo(m_Before[i]), m_Index)), keepProportions);
	}

	void NumberChange::Cancel(entt::registry& registry)
	{
		for (size_t i = 0; i < m_Entities.size(); i++)
		{
			if (Exists(registry, i)) WriteValue(m_Place.Get(registry, m_Entities[i]), m_Before[i]);
		}
		End();
	}
}
```

**`Set()` first writes the old value**, and then the new number. When you scale with equal proportions, the other two numbers must be calculated from the start as well.

**An unchanged number is not written.** Angles are in radians, and the conversion to degrees and back changes the last digit. Without this line, a click on an angle would be a change of the scene (**Chapter 67e**).

---

## Step 3: A Component as Text

To copy a component, we need it as text. `WriteComponents()` has a loop that writes one component. It becomes a function:

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff
 	};

 	FileContext MakeContext(entt::registry& registry);  // With all entities of a scene
+	json WriteFields(const ComponentType& type, entt::registry& registry, entt::entity entity, FileContext& context);  // One component (Chapter 70)
 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context);
 	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context);

```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 		return true;
 	}

+	json WriteFields(const ComponentType& type, entt::registry& registry, entt::entity entity, FileContext& context)
+	{
+		json object = json::object();  // Stays empty for a type without data
+		void* component = type.Find(registry, entity);
+		for (const ComponentField& field : type.Fields)
+		{
+			const FieldValue value = field.Get(component);
+			if (!WriteKept(object, registry, entity, type.Name, field, value, context))
+				std::visit(FieldWriter{ field, object, registry, context }, value);
+		}
+		return object;
+	}
+
 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context)
 	{
 		ComponentRegistry::WarnAboutUnknown(registry, entity);
...
 		json root = json::object();
 		for (const ComponentType& type : ComponentRegistry::GetAll())
 		{
-			if (!type.Saved || !type.Has(registry, entity)) continue;
-
-			json object = json::object();  // Stays empty for a type without data
-			void* component = type.Find(registry, entity);
-			for (const ComponentField& field : type.Fields)
-			{
-				const FieldValue value = field.Get(component);
-				if (!WriteKept(object, registry, entity, type.Name, field, value, context))
-					std::visit(FieldWriter{ field, object, registry, context }, value);
-			}
-			root[type.Name] = object;
+			if (type.Saved && type.Has(registry, entity))
+				root[type.Name] = WriteFields(type, registry, entity, context);
 		}

 		// What we could not read goes back as it was
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```diff
 	 * Then the scene is unchanged
 	 */
 	VizEngine_API std::vector<entt::entity> ReadBranches(const std::string& text, const std::string& name, Scene& scene);
+
+	/**
+	 * One component of an entity as text, or only one of its fields (Chapter 70). Empty if there is no such component,
+	 * or if it is not saved. The text contains a material without a file too.
+	 */
+	VizEngine_API std::string WriteComponent(Scene& scene, entt::entity entity, const std::string& component, const std::string& field = "");
+
+	/**
+	 * The name of the component in such a text. Empty if it is another text, or if nobody has registered the component.
+	 * @param field The text must have a value for it. Empty: for any field
+	 */
+	VizEngine_API std::string FindComponent(const std::string& text, const std::string& field = "");
+
+	/**
+	 * These entities get the values of the text (Chapter 70). An entity without the component gets a new one.
+	 * @param name Only for the log
+	 * @param field Read only this one. Empty: all that the text contains
+	 */
+	VizEngine_API bool ReadComponent(const std::string& text, const std::string& name, Scene& scene, const std::vector<entt::entity>& entities,
+		const std::string& field = "");
 }
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
 		return saved;
 	}

+	// Those without a file. WriteComponents() has filled the list
+	static json WriteMaterials(const FileContext& context)
+	{
+		json materials = json::array();
+		for (const auto& material : context.Materials)
+		{
+			json entry;
+			entry["name"] = material->Name;
+			entry.update(WriteMaterial(*material));
+			materials.push_back(std::move(entry));
+		}
+		return materials;
+	}
+
 	void WriteEntities(json& root, Scene& scene, const std::vector<entt::entity>& saved, FileContext& context, entt::entity copy)
 	{
 		entt::registry& registry = scene.GetRegistry();
...
 			entities.push_back(std::move(entry));
 		}

-		json materials = json::array();
-		for (const auto& material : context.Materials)  // WriteComponents() has filled it
-		{
-			json entry;
-			entry["name"] = material->Name;
-			entry.update(WriteMaterial(*material));
-			materials.push_back(std::move(entry));
-		}
-
 		root["Version"] = s_Version;
-		root["Materials"] = std::move(materials);
+		root["Materials"] = WriteMaterials(context);
 		root["Entities"] = std::move(entities);
 	}

...
 		}
 		return outermost;
 	}
+
+	// =========================================================================
+	// One component (Chapter 70)
+	// =========================================================================
+
+	std::string WriteComponent(Scene& scene, entt::entity entity, const std::string& component, const std::string& field)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const ComponentType* type = ComponentRegistry::Find(component);
+		if (!type || !type->Saved || !type->Has(registry, entity)) return "";
+
+		// Everything that a field can point to has an ID, also if nobody has asked for it yet
+		for (entt::entity each : registry.view<entt::entity>(entt::exclude<Transient>))
+			scene.GetID(each);
+		FileContext context = MakeContext(registry);
+		context.HasMaterials = true;
+		context.KeepsMissing = true;
+
+		json object = WriteFields(*type, registry, entity, context);
+		for (const ComponentField& each : type->Fields)
+		{
+			if (!field.empty() && each.Name != field)
+				object.erase(each.Name);
+			else if (!object.contains(each.Name))
+				object[each.Name] = nullptr;  // No target or no sky is a value too
+		}
+		json root;
+		root["Component"] = component;
+		root["Values"] = std::move(object);
+		root["Materials"] = WriteMaterials(context);
+		return root.dump(2) + '\n';
+	}
+
+	std::string FindComponent(const std::string& text, const std::string& field)
+	{
+		const json root = json::parse(text, nullptr, false);
+		if (!root.is_object() || !root.contains("Component") || !root.contains("Values")) return "";
+		if (!root["Component"].is_string() || !root["Values"].is_object()) return "";
+		if (!field.empty() && !root["Values"].contains(field)) return "";
+		const std::string name = root["Component"];
+		return ComponentRegistry::Find(name) ? name : "";
+	}
+
+	bool ReadComponent(const std::string& text, const std::string& name, Scene& scene, const std::vector<entt::entity>& entities,
+		const std::string& field)
+	{
+		const std::string component = FindComponent(text, field);
+		if (component.empty())
+		{
+			VP_CORE_ERROR("{} contains no component of this project", name);
+			return false;
+		}
+		const json root = json::parse(text);
+		const json values = field.empty() ? root["Values"] : json{ { field, root["Values"][field] } };
+		entt::registry& registry = scene.GetRegistry();
+		FileContext context = MakeContext(registry);
+		context.KeepsMissing = HasMissing(registry);
+		ReadMaterials(root, name, context);
+		ShareMaterials(scene, context.Materials);
+		for (entt::entity entity : entities)
+			ReadComponents({ { component, values } }, registry, entity, context);
+		return true;
+	}
 }
```

**Nothing is a value too.** A scene file leaves out a reference that points nowhere. A new entity has none anyway. But if you copy a door without a lock and paste its values into a door that has one, the lock should be gone. So the text says `null`.

**A single value** can come from a text with a whole component. Copy a light, choose **Paste Value** at the range of another one, and only the range changes.

---

## Step 4: The Components of a Selection

**Create `Editor/src/Core/ComponentEditing.h`:**

```cpp
// Editor/src/Core/ComponentEditing.h
// Chapter 70: Inspector — the components of several entities.

#pragma once

#include "FieldEditing.h"

#include <VizEngine/Core/Scene.h>

#include <string>
#include <vector>

namespace Editor
{
	/** "IBLIntensity" becomes "IBL Intensity". The names in the files stay as they are. */
	std::string ToWords(const std::string& name);

	struct ComponentList
	{
		std::vector<const VizEngine::ComponentType*> Common;   // All entities have them
		std::vector<const VizEngine::ComponentType*> Partly;   // Only some of them
		std::vector<const VizEngine::ComponentType*> Missing;  // None of them, or only some. These can be added
		std::vector<std::string> Unknown;                      // Kept as text, because nobody has registered them (Chapter 59)
	};
	ComponentList ListComponents(const entt::registry& registry, const Entities& entities);

	/** Those that have the component already keep it as it is. */
	void AddComponent(entt::registry& registry, const Entities& entities, const VizEngine::ComponentType& type);

	/** Why it has to stay. Empty if it can go. */
	std::string CheckRemove(const VizEngine::Scene& scene, const Entities& entities, const VizEngine::ComponentType& type);
	void RemoveComponent(entt::registry& registry, const Entities& entities, const VizEngine::ComponentType& type);

	/** All values that have a default (see GetDefault). */
	void ResetComponent(entt::registry& registry, const Entities& entities, const VizEngine::ComponentType& type);

	/**
	 * The IDs that a field for a mesh, a material or a sky can have: what is loaded, the shapes of the engine,
	 * and the files of the project. Other parts of a glTF file appear when the file is loaded.
	 */
	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value);
}
```

**Create `Editor/src/Core/ComponentEditing.cpp`:**

```cpp
// Editor/src/Core/ComponentEditing.cpp

#include "ComponentEditing.h"
#include "HierarchyLines.h"
#include "SceneDocument.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Model.h>

#include <algorithm>
#include <set>

namespace Editor
{
	using VizEngine::ComponentType;

	std::string ToWords(const std::string& name)
	{
		const auto isUpper = [&](size_t i) { return i < name.size() && name[i] >= 'A' && name[i] <= 'Z'; };
		const auto isLower = [&](size_t i) { return i < name.size() && name[i] >= 'a' && name[i] <= 'z'; };
		std::string words;
		for (size_t i = 0; i < name.size(); i++)
		{
			// A word begins after a small letter, and with the last capital letter of a group
			if (i > 0 && isUpper(i) && (isLower(i - 1) || (isUpper(i - 1) && isLower(i + 1)))) words += ' ';
			words += name[i];
		}
		return words;
	}

	ComponentList ListComponents(const entt::registry& registry, const Entities& entities)
	{
		ComponentList list;
		for (const ComponentType& type : VizEngine::ComponentRegistry::GetAll())
		{
			if (!type.InInspector) continue;
			const auto count = std::count_if(entities.begin(), entities.end(), [&](entt::entity entity) { return type.Has(registry, entity); });
			const bool hasAll = count == static_cast<std::ptrdiff_t>(entities.size());
			(hasAll ? list.Common : list.Missing).push_back(&type);
			if (count > 0 && !hasAll) list.Partly.push_back(&type);
		}

		std::set<std::string> unknown;
		for (entt::entity entity : entities)
		{
			if (const auto* texts = registry.try_get<VizEngine::UnknownComponents>(entity))
				for (const auto& [name, text] : texts->Texts) unknown.insert(name);
		}
		list.Unknown.assign(unknown.begin(), unknown.end());
		return list;
	}

	void AddComponent(entt::registry& registry, const Entities& entities, const ComponentType& type)
	{
		for (entt::entity entity : entities)
			if (!type.Has(registry, entity)) type.Add(registry, entity);
	}

	std::string CheckRemove(const VizEngine::Scene& scene, const Entities& entities, const ComponentType& type)
	{
		if (!type.Removable) return "Each entity needs it.";
		if (type.Name != "Transform") return "";

		// The tree is made of Transforms (Chapter 53), and a copy needs its tree (Chapter 60)
		for (entt::entity entity : entities)
		{
			if (scene.GetRegistry().any_of<VizEngine::PrefabCopy, VizEngine::PrefabPart>(entity))
				return "\"" + GetName(scene, entity) + "\" belongs to a copy of a prefab, which needs it.";
			if (scene.GetParent(entity) != entt::null || !scene.GetChildren(entity).empty())
				return "\"" + GetName(scene, entity) + "\" has a parent or children, and their places depend on it.";
		}
		return "";
	}

	void RemoveComponent(entt::registry& registry, const Entities& entities, const ComponentType& type)
	{
		for (entt::entity entity : entities)
			if (type.Has(registry, entity)) type.Remove(registry, entity);
	}

	void ResetComponent(entt::registry& registry, const Entities& entities, const ComponentType& type)
	{
		for (const VizEngine::ComponentField& field : type.Fields)
		{
			const FieldPlace place{ &type, &field };
			if (field.Hidden) continue;
			if (const auto value = GetDefault(place)) SetValue(registry, entities, place, *value);
		}
	}

	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value)
	{
		std::set<std::string> ids;
		// The parts of all glTF files that are loaded
		const auto addParts = [&](const auto& addPartsOf)
		{
			for (const auto& asset : VizEngine::Assets::GetList())
			{
				if (!asset.ID.ends_with(".glb") && !asset.ID.ends_with(".gltf")) continue;
				if (const auto model = VizEngine::Assets::GetModel(asset.ID)) addPartsOf(asset.ID + "#", *model);
			}
		};
		const auto addFiles = [&](const char* ending)
		{
			for (const std::string& file : ListFiles(ending)) ids.insert(file);
		};

		if (std::holds_alternative<std::shared_ptr<VizEngine::Mesh>*>(value))
		{
			ids = { "builtin/cube", "builtin/plane/10/1", "builtin/pyramid", "builtin/sphere/0.5/32" };
			for (const auto& asset : VizEngine::Assets::GetList())
				if (asset.ID.starts_with("builtin/")) ids.insert(asset.ID);  // Also shapes with other sizes
			addParts([&](const std::string& file, const VizEngine::Model& model)
			{
				for (size_t i = 0; i < model.GetMeshCount(); i++) ids.insert(file + model.GetMeshPart(i));
			});
		}
		else if (std::holds_alternative<std::shared_ptr<VizEngine::Material>*>(value))
		{
			addParts([&](const std::string& file, const VizEngine::Model& model)
			{
				for (size_t i = 0; i < model.GetMaterials().size(); i++) ids.insert(file + "material/" + std::to_string(i));
			});
			addFiles(".material");
		}
		else if (std::holds_alternative<std::shared_ptr<VizEngine::Sky>*>(value))
			addFiles(".hdr");
		return { ids.begin(), ids.end() };
	}
}
```

**A Transform can only go if nobody needs it.** The tree is made of Transforms (**Chapter 53**). Without one, a parent would lose its children, and nothing would say so.

**`ListAssets()`** cannot list every mesh of the project. What is inside of a glTF file is known only after it is loaded. The files that are loaded, `Assets::GetList()` knows, but not their parts, so we ask each model.

The function that looks for files with an ending exists. Now others may call it:

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 	/** A camera, a sun and a sky, without any file. */
 	void MakeNewScene(VizEngine::Scene& scene);

+	/** All files of the project with this ending, such as ".material", in the order of the alphabet (Chapter 70). */
+	std::vector<std::string> ListFiles(const std::string& ending);
+
 	/** The scenes of the project, such as "assets/scenes/street.scene", in the order of the alphabet. */
 	std::vector<std::string> ListScenes();

```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff
 		return paths;
 	}

-	static std::vector<std::string> ListFiles(const std::string& ending)
+	std::vector<std::string> ListFiles(const std::string& ending)
 	{
 		std::vector<std::string> files;
 		ForEachEntry([&](const fs::directory_entry& entry, const std::string& path)
```

**Update `Editor/CMakeLists.txt`:**

```diff

 # What the editor knows, without any UI (Chapter 67b). The tests use it too, and they have no window
 add_library(EditorCore STATIC
+    src/Core/Calculation.cpp
+    src/Core/Calculation.h
+    src/Core/ComponentEditing.cpp
+    src/Core/ComponentEditing.h
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
+    src/Core/FieldEditing.cpp
+    src/Core/FieldEditing.h
     src/Core/HierarchyLines.cpp
     src/Core/HierarchyLines.h
     src/Core/IdleTimer.h
```

### Tests

None of this needs a window. "Dragging keeps the distances" is the table from above:

**Create `Tests/src/InspectorTests.cpp`:**

```cpp
// Tests/src/InspectorTests.cpp
// Chapter 70: Inspector — calculations, one value of several entities, and components as text.

#include <doctest.h>

#include <Core/Calculation.h>
#include <Core/ComponentEditing.h>
#include <Core/FieldEditing.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Behaviour.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/SceneFile.h>

using namespace VizEngine;
using namespace Editor;

TEST_CASE("Calculations")
{
	const auto value = [](const char* text) { return ReadCalculation(text).value().Apply(10.0); };
	CHECK(value("3") == 3.0);
	CHECK(value(" 3*0.25 ") == 0.75);
	CHECK(value("1 + 2 * 3 - 4 / 2") == 5.0);
	CHECK(value("(1 + 2) * -3") == -9.0);
	CHECK(value("-(2 - -1)") == -3.0);
	CHECK(value("1e3") == 1000.0);
	CHECK(value("-2") == -2.0);  // A new value, not a difference
	CHECK(value("+= 2") == 12.0);
	CHECK(value("-=2*3") == 4.0);
	CHECK(value("*= 1.5") == 15.0);
	CHECK(value("/=4") == 2.5);
	for (const char* text : { "", "=", "+=", "2 +", "2 3", "(2", "2)", "x", "1/0", "/=0", "nan", "inf", "%=2", "1.2.3", "()" })
	{
		CAPTURE(text);
		CHECK_FALSE(ReadCalculation(text));
	}
}

TEST_CASE("Names as words")
{
	CHECK(ToWords("PointLight") == "Point Light");
	CHECK(ToWords("IBLIntensity") == "IBL Intensity");
	CHECK(ToWords("FOV") == "FOV");
	CHECK(ToWords("LUTContribution") == "LUT Contribution");
	CHECK(ToWords("isOpen") == "is Open");
	CHECK(ToWords("Two Words") == "Two Words");
	CHECK(ToWords("") == "");
}

struct InspectorValues
{
	float Speed = 2.0f;
	int Count = 3;
	int Mode = 1;
	glm::vec3 Size{ 1.0f, 2.0f, 4.0f };
	glm::vec3 Angle{ 0.0f };
	glm::vec3 Paint{ 1.0f };
	std::string Text = "new";
	entt::entity Target = entt::null;
	std::shared_ptr<Material> Surface;
};

struct InspectorBehaviour : Behaviour
{
	static inline int s_Ended = 0;
	float Height = 1.5f;
	void OnDestroy() override { s_Ended++; }
};

struct InspectorFixture
{
	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();
	entt::entity A, B, C;

	InspectorFixture()
	{
		static const bool s_Once = []
		{
			ComponentRegistry::Register<InspectorValues>("InspectorValues")
				.Field("Speed", &InspectorValues::Speed, { 0.0f, 10.0f })
				.Field("Count", &InspectorValues::Count)
				.Choice("Mode", &InspectorValues::Mode, { "Off", "On" })
				.Field("Size", &InspectorValues::Size)
				.Degrees("Angle", &InspectorValues::Angle)
				.Color("Paint", &InspectorValues::Paint)
				.Field("Text", &InspectorValues::Text)
				.Field("Target", &InspectorValues::Target)
				.Field("Surface", &InspectorValues::Surface);
			ComponentRegistry::Register<InspectorBehaviour>("InspectorBehaviour").Field("Height", &InspectorBehaviour::Height);
			return true;
		}();
		(void)s_Once;
		for (auto [entity, name] : { std::pair(&A, "A"), std::pair(&B, "B"), std::pair(&C, "C") })
		{
			*entity = TestScene.Create(name);
			Registry.emplace<Transform>(*entity);
			Registry.emplace<InspectorValues>(*entity);
		}
	}

	InspectorValues& Get(entt::entity entity) { return Registry.get<InspectorValues>(entity); }

	static FieldPlace Place(const std::string& name, const char* component = "InspectorValues")
	{
		const ComponentType* type = ComponentRegistry::Find(component);
		for (const ComponentField& field : type->Fields)
			if (field.Name == name) return { type, &field };
		return {};
	}
};

TEST_CASE_FIXTURE(InspectorFixture, "Equal and different values")
{
	CHECK(HasSameValue(Registry, { A, B, C }, Place("Size")));
	Get(C).Size.y = 9.0f;
	CHECK_FALSE(HasSameValue(Registry, { A, B, C }, Place("Size")));
	CHECK(HasSameValue(Registry, { A, B }, Place("Size")));
	CHECK(HasSameNumber(Registry, { A, B, C }, Place("Size"), 0));
	CHECK_FALSE(HasSameNumber(Registry, { A, B, C }, Place("Size"), 1));

	SetValue(Registry, { A, B, C }, Place("Size"), glm::vec3(5.0f));
	CHECK(HasSameValue(Registry, { A, B, C }, Place("Size")));
	SetValue(Registry, { A }, Place("Size"), 7.0f);  // Another type
	CHECK(Get(A).Size == glm::vec3(5.0f));

	CHECK(CountNumbers(Place("Size"), Place("Size").Get(Registry, A)) == 3);
	CHECK(CountNumbers(Place("Speed"), Place("Speed").Get(Registry, A)) == 1);
	CHECK(CountNumbers(Place("Paint"), Place("Paint").Get(Registry, A)) == 0);
	CHECK(CountNumbers(Place("Mode"), Place("Mode").Get(Registry, A)) == 0);
	CHECK(CountNumbers(Place("Text"), Place("Text").Get(Registry, A)) == 0);
}

TEST_CASE_FIXTURE(InspectorFixture, "Dragging keeps the distances")
{
	Get(A).Speed = 2.0f;
	Get(B).Speed = 7.0f;
	Get(C).Speed = 20.0f;  // Outside of the range, as only code can do it
	NumberChange change;
	change.Begin(Registry, { A, B, C }, Place("Speed"), 0);
	change.Drag(Registry, 6.0, true, false);
	CHECK(Get(A).Speed == 6.0f);
	CHECK(Get(B).Speed == 10.0f);  // The end of the range
	CHECK(Get(C).Speed == 20.0f);
	change.Drag(Registry, 3.0, true, false);
	CHECK(Get(B).Speed == 8.0f);  // Not 7: the distance is still 5
	change.Drag(Registry, 1.0, true, false);
	CHECK(Get(C).Speed == 19.0f);
	SUBCASE("Escape")
	{
		change.Cancel(Registry);
		CHECK(Get(A).Speed == 2.0f);
		CHECK(Get(B).Speed == 7.0f);
		CHECK(Get(C).Speed == 20.0f);
		CHECK_FALSE(change.IsActive());
	}
	SUBCASE("The same for all")
	{
		change.Drag(Registry, 4.0, false, false);
		CHECK(Get(B).Speed == 4.0f);
		CHECK(Get(C).Speed == 4.0f);
	}
	SUBCASE("One of them goes in the meantime")
	{
		TestScene.Remove(B);
		Registry.remove<InspectorValues>(C);
		change.Drag(Registry, 5.0, true, false);
		CHECK(Get(A).Speed == 5.0f);
		change.Cancel(Registry);
		CHECK(Get(A).Speed == 2.0f);
	}
}

TEST_CASE_FIXTURE(InspectorFixture, "A typed number, for each entity by itself")
{
	Get(B).Count = 10;
	NumberChange change;
	change.Begin(Registry, { A, B }, Place("Count"), 0);
	change.Type(Registry, *ReadCalculation("*= 2.5"), false);
	CHECK(Get(A).Count == 8);  // 7.5
	CHECK(Get(B).Count == 25);
	change.Type(Registry, *ReadCalculation("1e30"), false);
	CHECK(Get(A).Count == 2147483647);
	change.End();

	change.Begin(Registry, { A, B }, Place("Speed"), 0);
	change.Type(Registry, *ReadCalculation("50"), false);  // The range is only for the mouse
	CHECK(Get(B).Speed == 50.0f);
}

TEST_CASE_FIXTURE(InspectorFixture, "Vectors, angles and proportions")
{
	Get(B).Size = glm::vec3(3.0f, 0.0f, 6.0f);
	NumberChange change;
	change.Begin(Registry, { A, B }, Place("Size"), 0);
	change.Type(Registry, *ReadCalculation("*= 2"), true);
	CHECK(Get(A).Size == glm::vec3(2.0f, 4.0f, 8.0f));
	CHECK(Get(B).Size == glm::vec3(6.0f, 0.0f, 12.0f));
	change.Drag(Registry, 5.0, true, false);
	CHECK(Get(A).Size == glm::vec3(5.0f, 2.0f, 4.0f));
	CHECK(Get(B).Size == glm::vec3(7.0f, 0.0f, 6.0f));
	change.End();

	const glm::vec3 angle(0.1f, 0.7f, 1.3f);
	Get(A).Angle = Get(B).Angle = angle;
	change.Begin(Registry, { A, B }, Place("Angle"), 1);
	change.Type(Registry, *ReadCalculation("90"), false);
	CHECK(Get(B).Angle.y == doctest::Approx(glm::half_pi<float>()));
	CHECK(Get(B).Angle.x == angle.x);  // Not through degrees and back
	change.Drag(Registry, GetNumber(Place("Angle"), &Get(A).Angle, 1), true, false);
	change.Cancel(Registry);
	CHECK(Get(A).Angle == angle);
}

TEST_CASE_FIXTURE(InspectorFixture, "Defaults come from a new component")
{
	CHECK(std::get<float>(*GetDefault(Place("Speed"))) == 2.0f);
	CHECK(GetDefault(Place("Size")));
	CHECK(GetDefault(Place("Text")));
	CHECK(GetDefault(Place("Mode")));
	CHECK_FALSE(GetDefault(Place("Target")));
	CHECK_FALSE(GetDefault(Place("Surface")));

	Get(A).Speed = 9.0f;
	Get(B).Text = "old";
	Get(B).Target = A;
	ResetComponent(Registry, { A, B }, *ComponentRegistry::Find("InspectorValues"));
	CHECK(Get(A).Speed == 2.0f);
	CHECK(Get(B).Text == "new");
	CHECK(Get(B).Target == A);

	// No behaviour starts or ends for it
	InspectorBehaviour::s_Ended = 0;
	CHECK(std::get<float>(*GetDefault(Place("Height", "InspectorBehaviour"))) == 1.5f);
	CHECK(InspectorBehaviour::s_Ended == 0);
}

TEST_CASE_FIXTURE(InspectorFixture, "Components of several entities")
{
	const ComponentType& light = *ComponentRegistry::Find("PointLight");
	const ComponentType& transform = *ComponentRegistry::Find("Transform");
	const auto contains = [](const auto& list, const ComponentType& type) { return std::find(list.begin(), list.end(), &type) != list.end(); };
	Registry.emplace<PointLight>(A).Range = 5.0f;
	Registry.emplace<UnknownComponents>(B).Texts["Lost"] = "{}";

	ComponentList list = ListComponents(Registry, { A, B });
	CHECK(contains(list.Common, transform));
	CHECK(contains(list.Partly, light));
	CHECK(contains(list.Missing, light));
	CHECK_FALSE(contains(list.Common, light));
	CHECK(list.Unknown == std::vector<std::string>{ "Lost" });

	AddComponent(Registry, { A, B }, light);
	CHECK(Registry.get<PointLight>(A).Range == 5.0f);
	CHECK(contains(ListComponents(Registry, { A, B }).Common, light));
	RemoveComponent(Registry, { A, B, C }, light);
	CHECK_FALSE(contains(ListComponents(Registry, { A, B }).Partly, light));

	CHECK(CheckRemove(TestScene, { A }, *ComponentRegistry::Find("Name")) != "");
	CHECK(CheckRemove(TestScene, { A, B }, transform) == "");
	TestScene.SetParent(B, A);
	CHECK(CheckRemove(TestScene, { A }, transform) != "");
	CHECK(CheckRemove(TestScene, { B }, transform) != "");
	CHECK(CheckRemove(TestScene, { C }, transform) == "");
}

TEST_CASE_FIXTURE(InspectorFixture, "A component as text")
{
	Get(A).Speed = 8.0f;
	Get(A).Target = C;
	Get(A).Surface = std::make_shared<Material>();
	Get(A).Surface->Roughness = 0.25f;
	Get(B).Target = B;

	SUBCASE("All of it")
	{
		const std::string text = WriteComponent(TestScene, A, "InspectorValues");
		CHECK(FindComponent(text) == "InspectorValues");
		const entt::entity bare = TestScene.Create("Bare");
		REQUIRE(ReadComponent(text, "Test", TestScene, { B, bare }));
		CHECK(Get(B).Speed == 8.0f);
		CHECK(Get(B).Target == C);
		CHECK(Get(bare).Surface == Get(A).Surface);  // The scene has an equal one

		Get(A).Target = entt::null;
		REQUIRE(ReadComponent(WriteComponent(TestScene, A, "InspectorValues"), "Test", TestScene, { B }));
		CHECK(Get(B).Target == entt::entity(entt::null));  // Nothing is a value too
	}
	SUBCASE("One field")
	{
		REQUIRE(ReadComponent(WriteComponent(TestScene, A, "InspectorValues", "Speed"), "Test", TestScene, { B }));
		CHECK(Get(B).Speed == 8.0f);
		CHECK(Get(B).Target == B);
	}
	SUBCASE("One field of a longer text")
	{
		const std::string text = WriteComponent(TestScene, A, "InspectorValues");
		REQUIRE(ReadComponent(text, "Test", TestScene, { B }, "Speed"));
		CHECK(Get(B).Speed == 8.0f);
		CHECK(Get(B).Target == B);
		CHECK_FALSE(ReadComponent(WriteComponent(TestScene, A, "InspectorValues", "Target"), "Test", TestScene, { B }, "Speed"));
		CHECK(Get(B).Target == B);
	}
	SUBCASE("Other texts")
	{
		CHECK(WriteComponent(TestScene, A, "PointLight") == "");
		for (const char* text : { "", "5", "[]", "{}", R"({"Component":"Nobody","Values":{}})", R"({"Component":"PointLight"})", R"({"Component":5,"Values":{}})" })
		{
			CHECK(FindComponent(text) == "");
			CHECK_FALSE(ReadComponent(text, "Test", TestScene, { B }));
		}
		CHECK(FindComponent(WriteBranches(TestScene, { A })) == "");
		CHECK(ReadBranches(WriteComponent(TestScene, A, "InspectorValues"), "Test", TestScene).empty());
	}
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/SceneDocumentTests.cpp
     src/EditingTests.cpp
     src/HierarchyTests.cpp
+    src/InspectorTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

Build, and run the tests. All of them pass.

---

## Step 5: The Hierarchy Lets Go

You will want to drag an entity from the tree to a field of the inspector. Today that cannot work. The mouse button goes down on the lamp, the lamp is selected, and the inspector shows the lamp. The field where you wanted to drop it is gone.

ImGui has a flag for this. A line is selected when the button goes *up*, and not at all if you drag:

**Update `Editor/src/Panels/HierarchyPanel.h`:**

```diff

 namespace Editor
 {
+	// Chapter 70
+	const char* GetIcon(EntityKind kind);
+	inline constexpr const char* EntityPayload = "Entities";  // While they are dragged: a list of entt::entity
+
 	struct HierarchyOptions : LineOptions
 	{
 		bool ShowIcons = true;
...
 		void CountChanges(VizEngine::Scene& scene, const PartChangeMap& changes);
 		void DrawMark(const Theme& theme, const HierarchyLine& line) const;
 		void ApplyRequests(Selection& selection, const ImGuiMultiSelectIO& io) const;
-		void DropOnLine(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const HierarchyLine& line);
-		void DropBelowAll(VizEngine::Scene& scene, const Selection& selection, const Theme& theme, float top);
-		bool Drop(VizEngine::Scene& scene, const Selection& selection, entt::entity parent, entt::entity before);
+		void DropOnLine(VizEngine::Scene& scene, const Theme& theme, const HierarchyLine& line);
+		void DropBelowAll(VizEngine::Scene& scene, const Theme& theme, float top);
+		bool Drop(VizEngine::Scene& scene, entt::entity parent, entt::entity before);

 		std::vector<HierarchyLine> m_Lines;  // New in each frame
 		std::set<VizEngine::UUID> m_Open;    // The branches
```

**Update `Editor/src/Panels/HierarchyPanel.cpp`:**

```diff
 {
 	using VizEngine::Scene;

-	static constexpr const char* s_Payload = "Entities";  // What is dragged is always the selection
-
 	static ImVec4 ToColor(const glm::vec3& color, float alpha = 1.0f)
 	{
 		return ImVec4(color.x, color.y, color.z, alpha);
 	}

-	static const char* GetIcon(EntityKind kind)
+	const char* GetIcon(EntityKind kind)
 	{
 		switch (kind)
 		{
...
 		ImGui::TableSetupColumn("On", ImGuiTableColumnFlags_WidthFixed | ImGuiTableColumnFlags_NoResize, 1.6f * ImGui::GetFontSize());

 		// ImGui knows the rules for mouse and keyboard, we have the selection. Both sides only exchange requests
-		const ImGuiMultiSelectIO* io = ImGui::BeginMultiSelect(ImGuiMultiSelectFlags_ClearOnEscape | ImGuiMultiSelectFlags_ClearOnClickVoid,
+		const ImGuiMultiSelectIO* io = ImGui::BeginMultiSelect(ImGuiMultiSelectFlags_ClearOnEscape | ImGuiMultiSelectFlags_ClearOnClickVoid
+			| ImGuiMultiSelectFlags_SelectOnClickRelease,  // Else the inspector would lose the field where something is dropped (Chapter 70)
 			static_cast<int>(selection.GetCount()), static_cast<int>(m_Lines.size()));
 		// When the keyboard goes into the text field of a line, ImGui clears the selection. We keep it (Chapter 69b)
 		if (m_Renamed == entt::null || ImGui::GetCurrentContext()->NavJustMovedToId == 0)
...

 		// Near an edge, a dragged entity moves the list
 		const ImGuiPayload* payload = ImGui::GetDragDropPayload();
-		if (payload && payload->IsDataType(s_Payload))
+		if (payload && payload->IsDataType(EntityPayload))
 		{
 			const float edge = 2.0f * ImGui::GetFontSize();
 			const float top = ImGui::GetMousePos().y - ImGui::GetWindowPos().y;
...
 		}
 		const float end = ImGui::GetCurrentTable()->RowPosY2;  // Of the last line
 		ImGui::EndTable();
-		DropBelowAll(scene, selection, theme, end);
+		DropBelowAll(scene, theme, end);
 	}

 	void HierarchyPanel::ApplyRequests(Selection& selection, const ImGuiMultiSelectIO& io) const
...

 		if (ImGui::BeginDragDropSource())
 		{
-			ImGui::SetDragDropPayload(s_Payload, nullptr, 0);
-			if (selection.GetCount() > 1)
-				ImGui::Text("%zu entities", selection.GetCount());
+			// One of the selected lines takes all of them along
+			std::vector<entt::entity> dragged = { line.Entity };
+			if (selection.Contains(line.ID))
+				dragged = selection.GetOutermost(scene);
+			ImGui::SetDragDropPayload(EntityPayload, dragged.data(), dragged.size() * sizeof(entt::entity));
+			if (dragged.size() > 1)
+				ImGui::Text("%zu entities", dragged.size());
 			else
 				ImGui::TextUnformatted(GetName(scene, line.Entity).c_str());
 			if (!m_DropFault.empty())
...
 			}
 			ImGui::EndDragDropSource();
 		}
-		DropOnLine(scene, selection, theme, line);
+		DropOnLine(scene, theme, line);

 		if (Options.ShowGuides)
 		{
...
 	// Dragging
 	// =========================================================================

-	void HierarchyPanel::DropOnLine(Scene& scene, const Selection& selection, const Theme& theme, const HierarchyLine& line)
+	void HierarchyPanel::DropOnLine(Scene& scene, const Theme& theme, const HierarchyLine& line)
 	{
 		const ImVec2 min = ImGui::GetItemRectMin();
 		const ImVec2 max = ImGui::GetItemRectMax();
...
 			before = GetNextSibling(scene, line.Entity);
 		}

-		if (Drop(scene, selection, parent, before))
+		if (Drop(scene, parent, before))
 		{
 			const ImU32 color = ImGui::GetColorU32(ToColor(m_NextDropFault.empty() ? theme.Accent : theme.Error));
 			ImDrawList* list = ImGui::GetWindowDrawList();
...
 	}

 	// The empty space under the last line: no parent, and the last place
-	void HierarchyPanel::DropBelowAll(Scene& scene, const Selection& selection, const Theme& theme, float top)
+	void HierarchyPanel::DropBelowAll(Scene& scene, const Theme& theme, float top)
 	{
 		const ImRect rest(ImVec2(ImGui::GetItemRectMin().x, top), ImGui::GetItemRectMax());  // The last item is the whole table
 		if (rest.GetHeight() <= 0.0f || !ImGui::BeginDragDropTargetCustom(rest, ImGui::GetID("Rest"))) return;
-		if (Drop(scene, selection, entt::null, entt::null))
+		if (Drop(scene, entt::null, entt::null))
 		{
 			ImGui::GetWindowDrawList()->AddLine(rest.Min, ImVec2(rest.Max.x, rest.Min.y),
 				ImGui::GetColorU32(ToColor(m_NextDropFault.empty() ? theme.Accent : theme.Error)), 2.0f);
...
 	}

 	// True as long as the entities are over this place
-	bool HierarchyPanel::Drop(Scene& scene, const Selection& selection, entt::entity parent, entt::entity before)
-	{
-		const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(s_Payload,
+	bool HierarchyPanel::Drop(Scene& scene, entt::entity parent, entt::entity before)
+	{
+		const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(EntityPayload,
 			ImGuiDragDropFlags_AcceptBeforeDelivery | ImGuiDragDropFlags_AcceptNoDrawDefaultRect);
 		if (!payload) return false;

-		const std::vector<entt::entity> entities = selection.GetOutermost(scene);
+		// The scene can come again while somebody drags
+		const auto* first = static_cast<const entt::entity*>(payload->Data);
+		std::vector<entt::entity> entities(first, first + payload->DataSize / sizeof(entt::entity));
+		std::erase_if(entities, [&](entt::entity entity) { return !scene.GetRegistry().valid(entity); });
 		m_NextDropFault = CheckMove(scene, entities, parent, before);
 		if (payload->IsDelivery() && m_NextDropFault.empty())
 		{
```

What you drag is not always the selection any more. So the entities travel in the payload, which until now was empty. ImGui copies the bytes. Between the start and the end of a drag, a new build of the game can load the scene again (**Chapter 67f**), so `Drop()` checks that the entities still exist.

---

## Step 6: A List with a Search

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* Cubes = "\xEF\x86\xB3";       // f1b3 cubes
 	inline constexpr const char* Eye = "\xEF\x81\xAE";         // f06e eye
 	inline constexpr const char* EyeOff = "\xEF\x81\xB0";      // f070 eye-slash
+	inline constexpr const char* Link = "\xEF\x83\x81";        // f0c1 link
+	inline constexpr const char* Lock = "\xEF\x80\xA3";        // f023 lock
+	inline constexpr const char* LockOpen = "\xEF\x8F\x81";    // f3c1 lock-open
+	inline constexpr const char* Menu = "\xEF\x85\x82";        // f142 ellipsis-vertical
 	inline constexpr const char* Options = "\xEF\x87\x9E";     // f1de sliders
+	inline constexpr const char* Reset = "\xEF\x83\xA2";       // f0e2 arrow-rotate-left
 	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
 	inline constexpr const char* Sun = "\xEF\x86\x85";         // f185 sun
+	inline constexpr const char* Target = "\xEF\x81\x9B";      // f05b crosshairs
 }
```

The font of **Chapter 69** contains these icons already.

**Create `Editor/src/Panels/Picker.h`:**

```cpp
// Editor/src/Panels/Picker.h
// Chapter 70: Inspector — a list with a search, for long lists.

#pragma once

#include <entt/entity/entity.hpp>

#include <functional>
#include <string>
#include <vector>

namespace Editor
{
	struct PickerItem
	{
		std::string Name;
		std::string Folder = {};  // Dim, after the name
		const char* Icon = nullptr;
		entt::entity Entity = entt::null;  // If it stands for one
	};

	/** Only one can be open at a time, so one object serves all fields of a panel. */
	class Picker
	{
	public:
		/**
		 * Looks like a field with an arrow, and opens the list.
		 * @param list Runs only when the list opens, because it can look at all entities or files
		 * @param canType What somebody has typed is an item too
		 * @return True if something was chosen. See GetChosen()
		 */
		bool Draw(const char* label, const std::string& preview, const std::function<std::vector<PickerItem>()>& list, bool canType = false);

		const PickerItem& GetChosen() const { return m_Chosen; }

	private:
		std::vector<PickerItem> m_Items;
		PickerItem m_Chosen;
		char m_Search[256] = "";
	};
}
```

**Create `Editor/src/Panels/Picker.cpp`:**

```cpp
// Editor/src/Panels/Picker.cpp

#include "Picker.h"

#include <imgui.h>

#include <algorithm>

namespace Editor
{
	bool Picker::Draw(const char* label, const std::string& preview, const std::function<std::vector<PickerItem>()>& list, bool canType)
	{
		const float width = std::max(ImGui::CalcItemWidth(), 18.0f * ImGui::GetFontSize());
		ImGui::SetNextWindowSizeConstraints(ImVec2(width, 0.0f), ImVec2(FLT_MAX, FLT_MAX));
		if (!ImGui::BeginCombo(label, preview.c_str(), ImGuiComboFlags_HeightLargest)) return false;
		if (ImGui::IsWindowAppearing())
		{
			m_Items = list();
			m_Search[0] = '\0';
			ImGui::SetKeyboardFocusHere();
		}

		ImGui::SetNextItemWidth(-FLT_MIN);
		const bool isEnter = ImGui::InputTextWithHint("##Search", canType ? "Search, or type an ID" : "Search", m_Search, sizeof(m_Search),
			ImGuiInputTextFlags_EnterReturnsTrue);

		ImGuiTextFilter filter(m_Search);
		std::vector<const PickerItem*> found;
		for (const PickerItem& item : m_Items)
			if (filter.PassFilter((item.Folder + item.Name).c_str())) found.push_back(&item);

		const PickerItem* chosen = isEnter && !found.empty() && (!canType || found.size() == 1) ? found.front() : nullptr;
		PickerItem typed;
		typed.Name = m_Search;
		// As high as the whole list, so that it does not jump during a search
		const size_t lines = std::clamp(m_Items.size() + (canType ? 1 : 0), size_t(1), size_t(14));
		if (ImGui::BeginChild("Items", ImVec2(0.0f, static_cast<float>(lines) * ImGui::GetTextLineHeightWithSpacing())))
		{
			if (canType && m_Search[0] != '\0' && (ImGui::Selectable(("Use \"" + typed.Name + "\"").c_str()) || (isEnter && !chosen)))
				chosen = &typed;

			ImGuiListClipper clipper;
			clipper.Begin(static_cast<int>(found.size()));
			while (clipper.Step())
			{
				for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
				{
					ImGui::PushID(i);
					if (ImGui::Selectable("##Item"))
						chosen = found[i];
					ImGui::SameLine(0.0f, 0.0f);
					if (found[i]->Icon)
					{
						// The icons are not equally wide, but the names begin at the same place
						const float left = ImGui::GetCursorPosX();
						ImGui::TextDisabled("%s", found[i]->Icon);
						ImGui::SameLine(left + 1.6f * ImGui::GetFontSize());
					}
					ImGui::TextUnformatted(found[i]->Name.c_str());
					if (!found[i]->Folder.empty())
					{
						ImGui::SetItemTooltip("%s%s", found[i]->Folder.c_str(), found[i]->Name.c_str());
						ImGui::SameLine();
						ImGui::TextDisabled("%s", found[i]->Folder.c_str());
					}
					ImGui::PopID();
				}
			}
			if (found.empty() && !canType)
				ImGui::TextDisabled("Nothing found");
		}
		ImGui::EndChild();
		if (chosen)
		{
			m_Chosen = *chosen;
			ImGui::CloseCurrentPopup();
		}
		ImGui::EndCombo();
		return chosen != nullptr;
	}
}
```

**The list is a function**, not a list. A scene can have thousands of entities, and to find all material files, somebody has to look through folders. That happens once, when the list opens. The clipper (**Chapter 69**) draws only the lines that you see.

**The name comes before the folder.** `assets/gltf-samples/Models/Duck/...` is too long for the panel, and what gets cut off at the right is the part that you are looking for.

---

## Step 7: A Widget for Each Type

**Create `Editor/src/Panels/FieldWidgets.h`:**

```cpp
// Editor/src/Panels/FieldWidgets.h
// Chapter 70: Inspector — a widget for each type of field, for one or several entities.

#pragma once

#include "Core/FieldEditing.h"
#include "Picker.h"

#include <VizEngine/Core/Scene.h>

#include <functional>
#include <string>

namespace Editor
{
	struct FieldOptions
	{
		bool ShiftTogether = true;
		bool KeepProportions = false;
		bool ColorAxes = true;
		int Digits = 3;
	};

	class FieldWidgets
	{
	public:
		/** Selects the entity that a field points to. */
		std::function<void(entt::entity)> Show;

		/** Before the first field of a frame. Ends a change whose widget has lost the mouse or the keyboard, or is gone. */
		void Begin(VizEngine::Scene& scene, const FieldOptions& options);

		/**
		 * As wide as the next item of ImGui, without a label.
		 * @param entities The first one is the main one. If the others have another value, there is a dash
		 */
		void Draw(const Entities& entities, const FieldPlace& place);

		/** The scene is a new one, so a change that has begun belongs to nobody. */
		void Forget();

	private:
		// One for each type in FieldValue
		void DrawValue(float* value);
		void DrawValue(int* value);
		void DrawValue(bool* value);
		void DrawValue(std::string* value);
		void DrawValue(glm::vec3* value);
		void DrawValue(entt::entity* value);
		void DrawValue(VizEngine::MessageName* value);
		template <typename Asset> void DrawValue(std::shared_ptr<Asset>* value);

		void DrawNumber(int index, float width);
		void StartChange(unsigned int id, int index, bool isTyping);
		void EndChange();
		void SetAll(const StoredValue& value);

		// Only while the fields are drawn
		VizEngine::Scene* m_Scene = nullptr;
		const FieldOptions* m_Options = nullptr;
		const Entities* m_Entities = nullptr;
		FieldPlace m_Place;
		bool m_IsMixed = false;

		NumberChange m_Change;
		unsigned int m_ActiveID = 0;  // The widget with the change
		bool m_IsTyping = false;
		bool m_KeepsProportions = false;
		char m_Typed[64] = "";
		std::string m_TypedBefore;

		Picker m_Picker;
	};
}
```

**Create `Editor/src/Panels/FieldWidgets.cpp`:**

```cpp
// Editor/src/Panels/FieldWidgets.cpp

#include "FieldWidgets.h"
#include "Core/ComponentEditing.h"
#include "HierarchyPanel.h"
#include "Icons.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Engine.h>
#include <VizEngine/GUI/UIManager.h>

#include <imgui.h>
#include <imgui_internal.h>  // TempInputText(), ImGuiItemFlags_MixedValue

#include <algorithm>
#include <cstdio>

namespace Editor
{
	static constexpr const char* s_Mixed = "-";

	// =========================================================================
	// From the start of a change to its end
	// =========================================================================

	void FieldWidgets::Begin(VizEngine::Scene& scene, const FieldOptions& options)
	{
		m_Scene = &scene;
		m_Options = &options;
		// Here, because ImGui itself takes the number away from the mouse when somebody presses Escape
		if (m_ActiveID != 0 && !m_IsTyping && ImGui::IsKeyPressed(ImGuiKey_Escape, false))
		{
			m_Change.Cancel(scene.GetRegistry());
			ImGui::ClearActiveID();
			Forget();
		}
		// A click on another entity changes what the panel shows, before the text field knows that it has lost the keyboard
		if (m_ActiveID != 0 && ImGui::GetActiveID() != m_ActiveID)
			EndChange();
	}

	void FieldWidgets::StartChange(unsigned int id, int index, bool isTyping)
	{
		EndChange();
		m_Change.Begin(m_Scene->GetRegistry(), *m_Entities, m_Place, index);
		m_ActiveID = id;
		m_IsTyping = isTyping;
		m_KeepsProportions = m_Options->KeepProportions && m_Place.Type->Name == "Transform" && m_Place.Field->Name == "Scale";
	}

	void FieldWidgets::EndChange()
	{
		// Escape has given back the old text
		if (m_ActiveID != 0 && m_IsTyping && m_Typed != m_TypedBefore)
		{
			if (const auto calculation = ReadCalculation(m_Typed))
				m_Change.Type(m_Scene->GetRegistry(), *calculation, m_KeepsProportions);
		}
		Forget();
	}

	void FieldWidgets::Forget()
	{
		m_Change.End();
		m_ActiveID = 0;
		m_IsTyping = false;
	}

	void FieldWidgets::SetAll(const StoredValue& value)
	{
		SetValue(m_Scene->GetRegistry(), *m_Entities, m_Place, value);
	}

	void FieldWidgets::Draw(const Entities& entities, const FieldPlace& place)
	{
		m_Entities = &entities;
		m_Place = place;
		m_IsMixed = !HasSameValue(m_Scene->GetRegistry(), entities, place);
		std::visit([this](auto* value) { DrawValue(value); }, place.Get(m_Scene->GetRegistry(), entities.front()));
	}
```

**`Begin()` comes before any widget**, because of a click like this one. You type a new height for the duck. Then you click on the cube. In the next frame, the panel shows the cube, and the text field of the duck is not drawn any more. Nobody would tell us that it is finished. So `Begin()` asks if the widget still has the mouse or the keyboard. If not, the change ends, and it knows for which entities.

**Escape** is here too. ImGui itself takes the number away from the mouse when somebody presses it, at the start of the frame. If we looked for the key only next to the widget, the change would already be over, and the new value would stay.

`std::visit` chooses the right `DrawValue()`. If a type has none, the program does not compile.

**Continue `Editor/src/Panels/FieldWidgets.cpp`:**

```cpp
	// =========================================================================
	// Numbers
	// =========================================================================

	void FieldWidgets::DrawNumber(int index, float width)
	{
		entt::registry& registry = m_Scene->GetRegistry();
		const VizEngine::FieldValue value = m_Place.Get(registry, m_Entities->front());
		const VizEngine::FieldRange& range = m_Place.Field->Range;
		const bool isWhole = std::holds_alternative<int*>(value);
		const bool isMixed = !HasSameNumber(registry, *m_Entities, m_Place, index);
		double number = GetNumber(m_Place, value, index);

		ImGui::PushID(index);
		const char* label = "##Number";
		const ImGuiID id = ImGui::GetID(label);
		const ImVec2 place = ImGui::GetCursorScreenPos();
		ImRect box(place, ImVec2(place.x + width, place.y + ImGui::GetFrameHeight()));
		bool isVisible = true;
		if (m_ActiveID == id && m_IsTyping)
		{
			ImGui::ItemSize(box);
			isVisible = ImGui::ItemAdd(box, id, nullptr, ImGuiItemFlags_Inputable);
		}
		else
		{
			char format[8] = "%.0f";
			if (isMixed && m_ActiveID != id)  // While somebody drags it, the number of the main entity helps
				std::snprintf(format, sizeof(format), "%s", s_Mixed);
			else if (!isWhole)
				std::snprintf(format, sizeof(format), "%%.%df", std::clamp(m_Options->Digits, 0, 6));
			const double min = range.Min, max = range.Max;
			const bool isVector = std::holds_alternative<glm::vec3*>(value);
			ImGui::SetNextItemWidth(width);
			if (isVector && m_Options->ColorAxes)
			{
				static constexpr ImU32 colors[] = { IM_COL32(230, 70, 80, 255), IM_COL32(110, 190, 70, 255), IM_COL32(70, 130, 240, 255) };
				ImGui::SetNextItemColorMarker(colors[index]);
			}

			// We do the typing, because ImGui allows no = and no brackets. The flag lets the Tab key stop here
			ImGui::PushItemFlag(ImGuiItemFlags_Inputable, true);
			const ImGuiSliderFlags flags = ImGuiSliderFlags_NoInput | ImGuiSliderFlags_AlwaysClamp;
			const bool isMoved = range.Min < range.Max && !isVector
				? ImGui::SliderScalar(label, ImGuiDataType_Double, &number, &min, &max, format, flags)
				: ImGui::DragScalar(label, ImGuiDataType_Double, &number, isWhole ? 0.1f : range.Speed, range.Min < range.Max ? &min : nullptr,
					range.Min < range.Max ? &max : nullptr, format, flags);
			ImGui::PopItemFlag();

			const ImGuiContext& context = *ImGui::GetCurrentContext();
			const bool isClicked = ImGui::IsItemHovered() && (ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left)
				|| (ImGui::IsMouseClicked(ImGuiMouseButton_Left) && ImGui::GetIO().KeyCtrl));
			if (isClicked || (context.NavActivateId == id && (context.NavActivateFlags & ImGuiActivateFlags_PreferInput)))
			{
				StartChange(id, index, true);
				std::snprintf(m_Typed, sizeof(m_Typed), "%.7g", GetNumber(m_Place, value, index));
				if (isMixed)
					m_Typed[0] = '\0';
				m_TypedBefore = m_Typed;
			}
			else
			{
				if (ImGui::IsItemActivated())
					StartChange(id, index, false);
				if (isMoved)
					m_Change.Drag(registry, number, m_Options->ShiftTogether, m_KeepsProportions);
			}
		}
		if (isVisible && m_ActiveID == id && m_IsTyping)
			ImGui::TempInputText(box, id, label, m_Typed, sizeof(m_Typed));
		ImGui::PopID();
	}

	void FieldWidgets::DrawValue(float*) { DrawNumber(0, ImGui::CalcItemWidth()); }

	void FieldWidgets::DrawValue(int* value)
	{
		const std::vector<std::string>& choices = m_Place.Field->Choices;
		if (choices.empty())
		{
			DrawNumber(0, ImGui::CalcItemWidth());
			return;
		}

		const bool isKnown = *value >= 0 && *value < static_cast<int>(choices.size());
		if (!ImGui::BeginCombo("##Choice", m_IsMixed ? s_Mixed : isKnown ? choices[*value].c_str() : "?")) return;
		for (int i = 0; i < static_cast<int>(choices.size()); i++)
		{
			if (ImGui::Selectable(choices[i].c_str(), !m_IsMixed && i == *value)) SetAll(i);
		}
		ImGui::EndCombo();
	}

	void FieldWidgets::DrawValue(glm::vec3* value)
	{
		if (m_Place.Field->Color)
		{
			glm::vec3 color = *value;
			if (ImGui::ColorEdit3("##Color", &color.x)) SetAll(color);
			if (m_IsMixed)
				ImGui::SetItemTooltip("The entities have different colors. This is the one of the main entity");
			return;
		}
		const float gap = ImGui::GetStyle().ItemInnerSpacing.x;
		const float width = std::max(1.0f, (ImGui::CalcItemWidth() - 2.0f * gap) / 3.0f);
		ImGui::BeginGroup();
		for (int i = 0; i < 3; i++)
		{
			if (i > 0)
				ImGui::SameLine(0.0f, gap);
			DrawNumber(i, width);
		}
		ImGui::EndGroup();
	}
```

**Our own text field.** `DragScalar` turns into a text field when you double-click it. But that one filters what you type: a bracket or a `=` does not get through. So `NoInput` switches it off, and we put `TempInputText()` in the same place. That is the function which ImGui uses for its own. It lives in `imgui_internal.h`, so a new version of ImGui may change it.

**The same label and the same ID.** For ImGui, the number and the text field are one widget. That is why Tab goes from X to Y to Z, and why the frame of the keyboard stays where it is.

**A dash** stands for different values. Only X can be different while Y and Z are the same, so each number has its own. While you drag, you see the number of the main entity.

**Continue `Editor/src/Panels/FieldWidgets.cpp`:**

```cpp
	// =========================================================================
	// Switches and texts
	// =========================================================================

	void FieldWidgets::DrawValue(bool* value)
	{
		bool isOn = *value;
		ImGui::PushItemFlag(ImGuiItemFlags_MixedValue, m_IsMixed);
		if (ImGui::Checkbox("##Switch", &isOn)) SetAll(isOn);
		ImGui::PopItemFlag();
	}

	void FieldWidgets::DrawValue(std::string* value)
	{
		std::string text = m_IsMixed ? "" : *value;
		const ImVec2 place = ImGui::GetCursorScreenPos();
		if (VizEngine::Engine::Get().GetUIManager().InputText("##Text", text)) SetAll(text);
		if (m_IsMixed && !ImGui::IsItemActive())
		{
			const ImVec2 padding = ImGui::GetStyle().FramePadding;
			ImGui::GetWindowDrawList()->AddText(ImVec2(place.x + padding.x, place.y + padding.y), ImGui::GetColorU32(ImGuiCol_Text), s_Mixed);
		}
	}

	// All messages that have a name (Chapter 66b)
	void FieldWidgets::DrawValue(VizEngine::MessageName* value)
	{
		const auto& types = VizEngine::Messages::GetAll();
		const bool isKnown = value->Value.empty() || std::any_of(types.begin(), types.end(), [&](const auto& type) { return type.Name == value->Value; });
		const std::string name = value->Value.empty() ? "None" : value->Value + (isKnown ? "" : " (unknown)");
		if (!ImGui::BeginCombo("##Message", m_IsMixed ? s_Mixed : name.c_str())) return;
		if (ImGui::Selectable("None")) SetAll(VizEngine::MessageName());
		for (const auto& type : types)
		{
			if (ImGui::Selectable(type.Name.c_str(), !m_IsMixed && type.Name == value->Value)) SetAll(VizEngine::MessageName{ type.Name });
		}
		ImGui::EndCombo();
	}
```

**Continue `Editor/src/Panels/FieldWidgets.cpp`:**

```cpp
	// =========================================================================
	// Entities and assets
	// =========================================================================

	void FieldWidgets::DrawValue(entt::entity* value)
	{
		const entt::registry& registry = m_Scene->GetRegistry();
		const bool isValid = registry.valid(*value);
		std::string preview = "None";
		if (m_IsMixed)
			preview = s_Mixed;
		else if (isValid)
			preview = std::string(GetIcon(GetKind(*m_Scene, *value))) + "  " + GetName(*m_Scene, *value);
		else if (const auto* kept = registry.try_get<VizEngine::KeptReferences>(m_Entities->front()); kept && kept->IDs.contains(m_Place.Type->Name + "." + m_Place.Field->Name))
			preview = "Missing";  // Chapter 69d

		const bool canShow = isValid && !m_IsMixed;
		const float button = ImGui::GetFrameHeight();
		const float gap = ImGui::GetStyle().ItemInnerSpacing.x;
		ImGui::SetNextItemWidth(ImGui::CalcItemWidth() - (canShow ? button + gap : 0.0f));
		const bool isChosen = m_Picker.Draw("##Entity", preview, [this]
		{
			std::vector<PickerItem> items = { { "None" } };
			for (auto [entity, name] : m_Scene->GetRegistry().view<VizEngine::Name>().each())
				items.push_back({ name.Value, "", GetIcon(GetKind(*m_Scene, entity)), entity });
			std::stable_sort(items.begin() + 1, items.end(), [](const PickerItem& a, const PickerItem& b) { return a.Name < b.Name; });
			return items;
		});
		if (isChosen && (m_Picker.GetChosen().Entity == entt::null || registry.valid(m_Picker.GetChosen().Entity)))
			SetAll(m_Picker.GetChosen().Entity);

		// A line of the hierarchy
		if (ImGui::BeginDragDropTarget())
		{
			const ImGuiPayload* payload = ImGui::AcceptDragDropPayload(EntityPayload);
			if (payload && payload->DataSize == sizeof(entt::entity))
			{
				const entt::entity dropped = *static_cast<const entt::entity*>(payload->Data);
				if (registry.valid(dropped)) SetAll(dropped);
			}
			ImGui::EndDragDropTarget();
		}
		if (!canShow) return;
		ImGui::SameLine(0.0f, gap);
		if (ImGui::Button(Icons::Target, ImVec2(button, 0.0f)))
			Show(*value);
		ImGui::SetItemTooltip("Select it");
	}

	// The end of an ID says more than the beginning
	static PickerItem ToItem(const std::string& id)
	{
		const size_t slash = id.rfind('/', id.find('#'));
		const size_t name = id.starts_with("builtin/") || slash == std::string::npos ? 0 : slash + 1;
		return { id.substr(name), id.substr(0, name) };
	}

	template <typename Asset>
	void FieldWidgets::DrawValue(std::shared_ptr<Asset>* value)
	{
		constexpr bool isMesh = std::is_same_v<Asset, VizEngine::Mesh>;
		constexpr bool isMaterial = std::is_same_v<Asset, VizEngine::Material>;
		const std::string id = *value ? VizEngine::Assets::FindID(*value) : "";
		std::string preview = id.empty() ? (*value ? "In the scene" : "None") : ToItem(id).Name;
		if (m_IsMixed)
			preview = s_Mixed;

		const bool isChosen = m_Picker.Draw("##Asset", preview, [value]
		{
			std::vector<PickerItem> items;
			if (!isMaterial) items.push_back({ "None" });  // Each surface needs a material
			for (const std::string& asset : ListAssets(value)) items.push_back(ToItem(asset));
			return items;
		}, true);
		if (!id.empty() && !m_IsMixed)
			ImGui::SetItemTooltip("%s", id.c_str());
		if (!isChosen) return;

		const std::string name = m_Picker.GetChosen().Folder + m_Picker.GetChosen().Name;
		if (name == "None" && !isMaterial)
			SetAll(std::shared_ptr<Asset>());
		else if constexpr (isMesh)
		{
			// After a typing error, the old one stays. The console says why
			if (const auto mesh = VizEngine::Assets::GetMesh(name); !mesh->IsMissing()) SetAll(mesh);
		}
		else if constexpr (isMaterial)
			SetAll(VizEngine::Assets::GetMaterial(name));
		else
			SetAll(VizEngine::Assets::GetSky(name));
	}
}
```

**A mesh that does not exist** would become a pink cube (**Chapter 59**). In a file, this is the right answer. While you type, it is not: a typing error should not take away the mesh that is there.

---

## Step 8: The Panel

**Create `Editor/src/Panels/InspectorPanel.h`:**

```cpp
// Editor/src/Panels/InspectorPanel.h
// Chapter 70: Inspector — the components of what is selected.

#pragma once

#include "Core/ComponentEditing.h"
#include "Core/SceneEditing.h"
#include "Core/Selection.h"
#include "Core/Theme.h"
#include "FieldWidgets.h"

#include <VizEngine/Core/FieldFile.h>

#include <functional>
#include <string>

namespace Editor
{
	struct InspectorOptions : FieldOptions
	{
		std::string Closed;  // Names of components, with a comma after each one
	};

	class InspectorPanel
	{
	public:
		InspectorOptions Options;

		static constexpr const char* Name = "Inspector";

		/** @param show Selects an entity that a field points to */
		explicit InspectorPanel(std::function<void(entt::entity)> show) { m_Widgets.Show = std::move(show); }

		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, EditingOptions& editing);
		void DescribeOptions(VizEngine::FieldFile& file);

		/** The entities are new. */
		void OnSceneLoaded() { m_Widgets.Forget(); }

	private:
		void DrawTop(const Selection& selection);
		void DrawHeader(VizEngine::Scene& scene, const Theme& theme);
		void DrawComponents(VizEngine::Scene& scene, const Theme& theme);
		bool DrawSection(VizEngine::Scene& scene, const VizEngine::ComponentType& type, bool isSearch);
		void DrawSectionMenu(VizEngine::Scene& scene, const VizEngine::ComponentType& type);
		void DrawField(VizEngine::Scene& scene, const FieldPlace& place);
		void DrawAddList(VizEngine::Scene& scene, const ComponentList& components);
		void DrawRemoveQuestion(VizEngine::Scene& scene, EditingOptions& editing);
		bool PassesSearch(const VizEngine::ComponentType& type, const VizEngine::ComponentField* field) const;

		FieldWidgets m_Widgets;
		Entities m_Shown;             // New in each frame. The first one is the main one
		std::function<void()> m_Next;  // Adds or removes components, when no widget needs them any more
		char m_Search[128] = "";
		std::string m_NewName;
		bool m_IsNaming = false;

		bool m_IsLocked = false;
		Selection m_Locked;

		std::string m_Removed;  // The component that the question is about
		bool m_IsQuestionNew = false;
		Picker m_AddList;
	};
}
```

**Create `Editor/src/Panels/InspectorPanel.cpp`:**

```cpp
// Editor/src/Panels/InspectorPanel.cpp

#include "InspectorPanel.h"
#include "HierarchyPanel.h"
#include "Icons.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>
#include <VizEngine/Engine.h>
#include <VizEngine/GUI/Inspector.h>
#include <VizEngine/GUI/UIManager.h>

#include <imgui.h>
#include <imgui_internal.h>  // ImGuiItemFlags_MixedValue

#include <algorithm>
#include <utility>

namespace Editor
{
	using VizEngine::ComponentField;
	using VizEngine::ComponentType;
	using VizEngine::Scene;

	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.x, color.y, color.z, 1.0f); }

	static std::string GetClipboard()
	{
		const char* text = ImGui::GetClipboardText();  // nullptr if it contains no text
		return text ? text : "";
	}

	// The next item is in the same line, at its right end
	static void GoRight(float width)
	{
		ImGui::SameLine();
		ImGui::SetCursorPosX(ImGui::GetCursorPosX() + ImGui::GetContentRegionAvail().x - width);
	}

	void InspectorPanel::Draw(bool& isOpen, Scene& scene, const Selection& selection, const Theme& theme, EditingOptions& editing)
	{
		m_Widgets.Begin(scene, Options);  // Also if nobody sees the panel, because a change can wait for its end
		if (!isOpen) return;
		if (!ImGui::Begin(Name, &isOpen))
		{
			ImGui::End();
			return;
		}

		if (m_IsLocked)
			m_Locked.Update(scene);
		m_IsLocked &= m_Locked.GetCount() > 0;  // All of them can be gone
		const Selection& shown = m_IsLocked ? m_Locked : selection;
		m_Shown = shown.GetEntities(scene);
		if (const auto main = std::find(m_Shown.begin(), m_Shown.end(), shown.GetMain()); main != m_Shown.end())
			std::rotate(m_Shown.begin(), main, main + 1);

		DrawTop(selection);
		if (m_Shown.empty())
			ImGui::TextDisabled("Nothing is selected");
		else
		{
			// Another entity has other widgets, so that no text field goes on with the text of the last one
			ImGui::PushID(static_cast<int>(entt::to_integral(m_Shown.front())));
			DrawHeader(scene, theme);
			if (ImGui::BeginChild("Components"))
				DrawComponents(scene, theme);
			ImGui::EndChild();
			DrawRemoveQuestion(scene, editing);
			ImGui::PopID();
		}
		ImGui::End();

		if (m_Next)
			std::exchange(m_Next, nullptr)();
	}
```

**The main entity comes first.** The functions of Step 2 take the first entity as the one whose value they show.

**The lock** is a second `Selection`. It knows IDs, so it finds its entities again when the scene is loaded again, and it opens if all of them are gone.

**Continue `Editor/src/Panels/InspectorPanel.cpp`:**

```cpp
	// =========================================================================
	// Top
	// =========================================================================

	void InspectorPanel::DrawTop(const Selection& selection)
	{
		const float button = ImGui::GetFrameHeight();
		const float gap = ImGui::GetStyle().ItemSpacing.x;
		ImGui::SetNextItemWidth(-2.0f * (button + gap));
		ImGui::InputTextWithHint("##Search", "Search component or value", m_Search, sizeof(m_Search), ImGuiInputTextFlags_EscapeClearsAll);

		ImGui::SameLine();
		ImGui::BeginDisabled(!m_IsLocked && m_Shown.empty());
		ImGui::PushStyleColor(ImGuiCol_Text, ImGui::GetStyleColorVec4(m_IsLocked ? ImGuiCol_Text : ImGuiCol_TextDisabled));
		if (ImGui::Button(m_IsLocked ? Icons::Lock : Icons::LockOpen, ImVec2(button, 0.0f)))
		{
			m_IsLocked = !m_IsLocked;
			m_Locked = selection;
		}
		ImGui::PopStyleColor();
		ImGui::EndDisabled();
		ImGui::SetItemTooltip("%s", m_IsLocked ? "Show what is selected" : "Stay with these entities, whatever is selected");

		ImGui::SameLine();
		if (ImGui::Button(Icons::Options, ImVec2(button, 0.0f)))
			ImGui::OpenPopup("Options");
		ImGui::SetItemTooltip("Options, also in the preferences");
		if (!ImGui::BeginPopup("Options")) return;
		VizEngine::FieldFile fields{ std::filesystem::path() };  // Only for the names, as in the hierarchy (Chapter 69)
		DescribeOptions(fields);
		for (const ComponentField& field : fields.GetGroups()[0].Type.Fields)
		{
			if (field.Hidden) continue;
			ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
			VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(&Options));
		}
		ImGui::EndPopup();
	}

	void InspectorPanel::DrawHeader(Scene& scene, const Theme& theme)
	{
		const entt::entity main = m_Shown.front();
		const auto count = std::count_if(m_Shown.begin(), m_Shown.end(), [&](entt::entity entity) { return scene.IsEnabled(entity); });
		bool isOn = count > 0;
		ImGui::PushItemFlag(ImGuiItemFlags_MixedValue, count > 0 && count < static_cast<std::ptrdiff_t>(m_Shown.size()));
		if (ImGui::Checkbox("##On", &isOn))
		{
			for (entt::entity entity : m_Shown)
				scene.SetEnabled(entity, isOn);
		}
		ImGui::PopItemFlag();
		ImGui::SetItemTooltip("On or off, with everything below");

		ImGui::SameLine();
		ImGui::AlignTextToFramePadding();
		if (m_Shown.size() > 1)
		{
			ImGui::Text("%zu entities", m_Shown.size());
			return;
		}

		// The name counts at the end, because an entity needs one while somebody types too
		ImGui::TextUnformatted(GetIcon(GetKind(scene, main)));
		ImGui::SameLine();
		if (!m_IsNaming)
			m_NewName = GetName(scene, main);
		ImGui::SetNextItemWidth(-FLT_MIN);
		VizEngine::Engine::Get().GetUIManager().InputText("##Name", m_NewName);
		m_IsNaming = ImGui::IsItemActive();
		if (ImGui::IsItemDeactivatedAfterEdit())
			RenameEntity(scene, main, m_NewName);

		std::vector<entt::entity> copies = VizEngine::GetPrefabCopies(scene, main);
		if (copies.empty()) return;
		const bool isMissing = VizEngine::IsPrefabMissing(scene, main);
		const std::string text = (copies.front() == main ? "Copy of " : "Part of ") + VizEngine::GetPrefabPath(scene, copies.front())
			+ (isMissing ? ", which is missing" : "");
		ImGui::PushStyleColor(ImGuiCol_Text, isMissing ? ToColor(theme.Error) : ToColor(theme.DimText));
		ImGui::TextWrapped("%s", text.c_str());
		ImGui::PopStyleColor();
	}
```

The name is the only value that does not count at once. While you delete the old name to type a new one, the field is empty for a moment, and `RenameEntity()` refuses that (**Chapter 69b**).

**Continue `Editor/src/Panels/InspectorPanel.cpp`:**

```cpp
	// =========================================================================
	// Components
	// =========================================================================

	bool InspectorPanel::PassesSearch(const ComponentType& type, const ComponentField* field) const
	{
		const ImGuiTextFilter filter(m_Search);
		std::string words = type.Name + " " + ToWords(type.Name);
		if (field)
			words += " " + field->Name + " " + ToWords(field->Name) + " " + field->Help;
		return filter.PassFilter(words.c_str());
	}

	void InspectorPanel::DrawComponents(Scene& scene, const Theme& theme)
	{
		const ComponentList components = ListComponents(scene.GetRegistry(), m_Shown);
		const bool isSearch = m_Search[0] != '\0';
		bool hasFound = false;
		for (const ComponentType* type : components.Common)
		{
			if (type->Name != "Name")  // The header has it
				hasFound |= DrawSection(scene, *type, isSearch);
		}
		if (isSearch)
		{
			if (!hasFound)
				ImGui::TextDisabled("Nothing found");
			return;
		}

		if (!components.Partly.empty())
		{
			std::string names;
			for (const ComponentType* type : components.Partly)
				names += (names.empty() ? "" : ", ") + ToWords(type->Name);
			ImGui::PushStyleColor(ImGuiCol_Text, ToColor(theme.DimText));
			ImGui::TextWrapped("Only in some: %s", names.c_str());
			ImGui::PopStyleColor();
		}
		for (const std::string& name : components.Unknown)
		{
			ImGui::TextDisabled("%s (unknown)", name.c_str());
			ImGui::SetItemTooltip("Nobody has registered this component. It is kept as it is in the file");
		}
		ImGui::Spacing();
		DrawAddList(scene, components);
	}

	bool InspectorPanel::DrawSection(Scene& scene, const ComponentType& type, bool isSearch)
	{
		std::vector<const ComponentField*> fields;
		const bool isWhole = !isSearch || PassesSearch(type, nullptr);
		for (const ComponentField& field : type.Fields)
			if (!field.Hidden && (isWhole || PassesSearch(type, &field))) fields.push_back(&field);
		if (!isWhole && fields.empty()) return false;

		// The state is the same for all entities. It is in the preferences, so it lasts
		const std::string entry = type.Name + ",";
		const size_t place = Options.Closed.find(entry);
		const bool isClosed = place != std::string::npos && (place == 0 || Options.Closed[place - 1] == ',');
		ImGui::PushID(type.Name.c_str());
		ImGui::SetNextItemOpen(isSearch || !isClosed);
		const bool isOpen = ImGui::CollapsingHeader(ToWords(type.Name).c_str(), ImGuiTreeNodeFlags_AllowOverlap);
		if (ImGui::IsItemToggledOpen() && !isSearch)
		{
			if (isClosed)
				Options.Closed.erase(place, entry.size());
			else
				Options.Closed += entry;
		}
		ImGui::OpenPopupOnItemClick("Component", ImGuiPopupFlags_MouseButtonRight);
		GoRight(ImGui::GetFrameHeight());
		ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
		if (ImGui::Button(Icons::Menu, ImVec2(ImGui::GetFrameHeight(), 0.0f)))
			ImGui::OpenPopup("Component");
		ImGui::PopStyleColor();
		DrawSectionMenu(scene, type);
		ImGui::PopID();

		// All sections are one table for ImGui, so that their columns have the same width
		if (isOpen && !fields.empty() && ImGui::BeginTable("Fields", 2, ImGuiTableFlags_Resizable | ImGuiTableFlags_NoBordersInBody))
		{
			ImGui::TableSetupColumn("Label", ImGuiTableColumnFlags_WidthStretch, 0.36f);
			ImGui::TableSetupColumn("Value", ImGuiTableColumnFlags_WidthStretch, 0.64f);
			ImGui::PushID(type.Name.c_str());
			for (const ComponentField* field : fields)
				DrawField(scene, { &type, field });
			ImGui::PopID();
			ImGui::EndTable();
		}
		return true;
	}

	void InspectorPanel::DrawSectionMenu(Scene& scene, const ComponentType& type)
	{
		if (!ImGui::BeginPopup("Component")) return;
		const std::string words = ToWords(type.Name);
		if (ImGui::MenuItem("Copy", nullptr, false, type.Saved))
			ImGui::SetClipboardText(VizEngine::WriteComponent(scene, m_Shown.front(), type.Name).c_str());
		if (ImGui::MenuItem("Paste Values", nullptr, false, VizEngine::FindComponent(GetClipboard()) == type.Name))
			m_Next = [this, &scene] { VizEngine::ReadComponent(GetClipboard(), "The clipboard", scene, m_Shown); };
		if (ImGui::MenuItem("Reset"))
			ResetComponent(scene.GetRegistry(), m_Shown, type);
		ImGui::SetItemTooltip("All values as in a new component. Meshes, materials, skies and entities stay");
		ImGui::Separator();
		const std::string fault = CheckRemove(scene, m_Shown, type);
		if (ImGui::MenuItem(("Remove " + words).c_str(), nullptr, false, fault.empty()))
		{
			m_Removed = type.Name;
			m_IsQuestionNew = true;
		}
		if (!fault.empty() && ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled))
			ImGui::SetTooltip("%s", fault.c_str());
		ImGui::EndPopup();
	}

	void InspectorPanel::DrawField(Scene& scene, const FieldPlace& place)
	{
		entt::registry& registry = scene.GetRegistry();
		const ComponentField& field = *place.Field;
		ImGui::PushID(field.Name.c_str());
		ImGui::TableNextRow();
		ImGui::TableNextColumn();
		ImGui::AlignTextToFramePadding();
		ImGui::TextUnformatted(ToWords(field.Name).c_str());
		if (!field.Help.empty())
			ImGui::SetItemTooltip("%s", field.Help.c_str());
		ImGui::OpenPopupOnItemClick("Field", ImGuiPopupFlags_MouseButtonRight);

		// Without a button, its place stays empty, so that nothing moves
		const float button = ImGui::GetFrameHeight();
		const float gap = ImGui::GetStyle().ItemInnerSpacing.x;
		const std::optional<StoredValue> standard = GetDefault(place);
		const bool canReset = standard && !HasValue(registry, m_Shown, place, *standard);
		if (place.Type->Name == "Transform" && field.Name == "Scale")
		{
			GoRight(button);
			ImGui::PushStyleColor(ImGuiCol_Text, ImGui::GetStyleColorVec4(Options.KeepProportions ? ImGuiCol_Text : ImGuiCol_TextDisabled));
			if (ImGui::Button(Icons::Link, ImVec2(button, 0.0f)))
				Options.KeepProportions = !Options.KeepProportions;
			ImGui::PopStyleColor();
			ImGui::SetItemTooltip("Keep the proportions");
		}

		ImGui::TableNextColumn();
		ImGui::SetNextItemWidth(-(button + gap));
		m_Widgets.Draw(m_Shown, place);
		if (canReset)
		{
			GoRight(button);
			if (ImGui::Button(Icons::Reset, ImVec2(button, 0.0f)))
				SetValue(registry, m_Shown, place, *standard);
			ImGui::SetItemTooltip("Back to the default");
		}

		if (ImGui::BeginPopup("Field"))
		{
			if (ImGui::MenuItem("Copy Value", nullptr, false, place.Type->Saved))
				ImGui::SetClipboardText(VizEngine::WriteComponent(scene, m_Shown.front(), place.Type->Name, field.Name).c_str());
			if (ImGui::MenuItem("Paste Value", nullptr, false, VizEngine::FindComponent(GetClipboard(), field.Name) == place.Type->Name))
				m_Next = [this, &scene, name = field.Name] { VizEngine::ReadComponent(GetClipboard(), "The clipboard", scene, m_Shown, name); };
			if (ImGui::MenuItem("Reset", nullptr, false, canReset))
				SetValue(registry, m_Shown, place, *standard);
			ImGui::EndPopup();
		}
		ImGui::PopID();
	}
```

**One table for ImGui.** Each section has a table with the name "Fields". Tables with the same ID in one window share their columns. If you make the labels wider in one section, they are wider in all of them. So `PushID()` comes after `BeginTable()`.

**The button for the default** appears only where a value is different. Its place is always free. Otherwise a slider would get shorter at the first movement, and jump away under the mouse.

**Closed sections** are a text with names. They are remembered by component, so the Transform stays closed for all entities if you close it once. The preferences file keeps the text, but `Hidden()` keeps it out of the window.

**Continue `Editor/src/Panels/InspectorPanel.cpp`:**

```cpp
	// =========================================================================
	// Adding and removing
	// =========================================================================

	void InspectorPanel::DrawAddList(Scene& scene, const ComponentList& components)
	{
		ImGui::SetNextItemWidth(-FLT_MIN);
		const bool isChosen = m_AddList.Draw("##Add", "Add Component", [&components]
		{
			std::vector<PickerItem> items;
			for (const ComponentType* type : components.Missing)
				items.push_back({ ToWords(type->Name) });
			return items;
		});
		if (isChosen)
		{
			for (const ComponentType* type : components.Missing)
			{
				if (ToWords(type->Name) == m_AddList.GetChosen().Name)
					m_Next = [this, &scene, type] { AddComponent(scene.GetRegistry(), m_Shown, *type); };
			}
		}

		ImGui::SetItemTooltip("Right click: paste a copied component");

		// Also a component that is not here yet
		if (ImGui::BeginPopupContextItem("Paste"))
		{
			if (ImGui::MenuItem("Paste Component", nullptr, false, !VizEngine::FindComponent(GetClipboard()).empty()))
				m_Next = [this, &scene] { VizEngine::ReadComponent(GetClipboard(), "The clipboard", scene, m_Shown); };
			ImGui::EndPopup();
		}
	}

	void InspectorPanel::DrawRemoveQuestion(Scene& scene, EditingOptions& editing)
	{
		const ComponentType* type = VizEngine::ComponentRegistry::Find(m_Removed);
		const auto remove = [&] { m_Next = [this, &scene, type] { RemoveComponent(scene.GetRegistry(), m_Shown, *type); }; };
		if (std::exchange(m_IsQuestionNew, false))
		{
			if (editing.AskBeforeDelete)
				ImGui::OpenPopup("Remove?");
			else if (type)
				remove();
		}
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		if (!ImGui::BeginPopupModal("Remove?", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return;

		if (m_Shown.size() == 1)
			ImGui::Text("Remove %s from \"%s\"?", ToWords(m_Removed).c_str(), GetName(scene, m_Shown.front()).c_str());
		else
			ImGui::Text("Remove %s from %zu entities?", ToWords(m_Removed).c_str(), m_Shown.size());
		ImGui::TextDisabled("This cannot be undone.");
		ImGui::Spacing();
		bool isQuiet = !editing.AskBeforeDelete;
		if (ImGui::Checkbox("Do not ask again", &isQuiet))
			editing.AskBeforeDelete = !isQuiet;
		const bool isDone = ImGui::Button("Remove") || (ImGui::IsKeyPressed(ImGuiKey_Enter, false) && !ImGui::IsAnyItemFocused());
		ImGui::SetItemDefaultFocus();
		ImGui::SameLine();
		const bool isCancelled = ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false);
		if (isDone && type)
			remove();
		if (isDone || isCancelled || !type)  // A new build of the game can come without it
			ImGui::CloseCurrentPopup();
		ImGui::EndPopup();
	}

	void InspectorPanel::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Inspector", Options)
			.Field("Shift Together", &InspectorOptions::ShiftTogether).Help("Dragging a number changes it by the same amount for all selected entities. Otherwise, all get the same number")
			.Field("Keep Proportions", &InspectorOptions::KeepProportions).Help("One number of a scale changes the other two")
			.Field("Colored Axes", &InspectorOptions::ColorAxes)
			.Field("Digits", &InspectorOptions::Digits, { 0.0f, 6.0f }).Help("After the decimal point")
			.Hidden("Closed", &InspectorOptions::Closed);
	}
}
```

`AskBeforeDelete` is the option of **Chapter 69b**. Whoever does not want to be asked about entities does not want to be asked about components.

---

## Step 9: Into the Editor

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Commands.cpp
     src/Commands.h
     src/Icons.h
+    src/Panels/FieldWidgets.cpp
+    src/Panels/FieldWidgets.h
     src/Panels/HierarchyPanel.cpp
     src/Panels/HierarchyPanel.h
+    src/Panels/InspectorPanel.cpp
+    src/Panels/InspectorPanel.h
+    src/Panels/Picker.cpp
+    src/Panels/Picker.h
     src/Panels/ViewportPanel.cpp
     src/Panels/ViewportPanel.h
     src/Panels/ConsolePanel.cpp
```

**Update `Editor/src/Core/Layout.h`:**

```diff
 		bool Viewport = true;
 		bool Console = true;
 		bool Hierarchy = true;  // Chapter 69
+		bool Inspector = true;  // Chapter 70
 	};

 	struct Layout
```

**Update `Editor/src/Core/Layout.cpp`:**

```diff
 			.NotInInspector()  // The menu does it
 			.Field("Viewport", &OpenPanels::Viewport)
 			.Field("Console", &OpenPanels::Console)
-			.Field("Hierarchy", &OpenPanels::Hierarchy);
+			.Field("Hierarchy", &OpenPanels::Hierarchy)
+			.Field("Inspector", &OpenPanels::Inspector);
 	}

 	static void DescribeLayout(VizEngine::FieldFile& file, Layout& layout)
...
 	bool ReadLayout(const std::filesystem::path& file, Layout& layout)
 	{
 		Layout read;
-		read.Open = { false, false, false };
+		read.Open = { false, false, false, false };
 		VizEngine::FieldFile fields(file);
 		DescribeLayout(fields, read);
 		if (!fields.Read() || read.Places.empty()) return false;
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Layouts.h"
 #include "Panels/ConsolePanel.h"
 #include "Panels/HierarchyPanel.h"
+#include "Panels/InspectorPanel.h"
 #include "Panels/PreferencesPanel.h"
 #include "Panels/ViewportPanel.h"
 #include "SceneFiles.h"
...
 		Selection m_Selection;
 		HierarchyPanel m_Hierarchy;
 		EntityCommands m_Entities{ m_Selection, m_Hierarchy, m_Viewport, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
+		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); } };  // Chapter 70
+		void SelectEntity(entt::entity entity);

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 				m_SceneFiles.ShowMessage(fault);
 		} });
 		addSwitch("Window", HierarchyPanel::Name, "", m_Open.Hierarchy);
+		addSwitch("Window", InspectorPanel::Name, "", m_Open.Inspector);
 		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
 		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
 		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
...
 		m_Preferences.AddPart("Appearance", "Appearance Theme Colors", [this] { m_Appearance.DrawTheme(); });
 		m_Hierarchy.DescribeOptions(m_File);
 		m_Entities.DescribeOptions(m_File);
+		m_Inspector.DescribeOptions(m_File);
 		m_Viewport.DescribeOptions(m_File);
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
...
 			m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
 		m_SceneFiles.OnSceneLoaded();
 		m_Selection.Update(scene);  // The entities are new, also if it is the same scene (Chapter 69)
+		m_Inspector.OnSceneLoaded();
 	}

 	std::string EditorApp::KeepScene()
...
 			RunShortcuts(m_Commands);
 		PlacePanels();
 		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
+		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_Entities.Options);
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console, m_Appearance);

...
 		UpdateIdle();
 	}

+	// Chapter 70
+	void EditorApp::SelectEntity(entt::entity entity)
+	{
+		VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
+		m_Selection.Clear();
+		m_Selection.Add(scene.GetID(entity));
+		m_Selection.Update(scene);
+		m_Hierarchy.ShowMain(scene, m_Selection);
+	}
+
 	// Chapter 67e
 	void EditorApp::DrawSceneFiles(bool isWidgetActive)
 	{
...
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

+	// If the layout is older than the panel, it gets a place next to the viewport (Chapter 69)
+	static void PlaceNewPanel(ImGuiID space, const char* name, ImGuiDir side)
+	{
+		if (ImGui::FindWindowSettingsByID(ImHashStr(name))) return;
+		const ImGuiWindowSettings* viewport = ImGui::FindWindowSettingsByID(ImHashStr(ViewportPanel::Name));
+		const ImGuiDockNode* node = viewport ? ImGui::DockBuilderGetNode(viewport->DockId) : nullptr;
+		if (!node) return;
+		ImGui::DockBuilderSetNodeSize(node->ID, node->SizeRef);  // The one in the file. It has no other before the first frame
+		ImGuiID place = 0, rest = 0;
+		ImGui::DockBuilderSplitNode(viewport->DockId, side, 0.25f, &place, &rest);
+		ImGui::DockBuilderDockWindow(name, place);
+		ImGui::DockBuilderFinish(space);
+	}
+
 	// The whole window below the menu bar is a place for panels. ImGui keeps the user's own layout in a file
 	void EditorApp::PlacePanels()
 	{
...
 			ImGui::DockBuilderRemoveNode(space);
 			ImGui::DockBuilderAddNode(space, ImGuiDockNodeFlags_DockSpace);
 			ImGui::DockBuilderSetNodeSize(space, ImGui::GetMainViewport()->WorkSize);
-			ImGuiID bottom = 0, left = 0, rest = 0;
-			ImGui::DockBuilderSplitNode(space, ImGuiDir_Down, 0.25f, &bottom, &rest);
-			ImGui::DockBuilderSplitNode(rest, ImGuiDir_Left, 0.25f, &left, &rest);
+			ImGuiID bottom = 0, left = 0, right = 0, rest = 0;
+			ImGui::DockBuilderSplitNode(space, ImGuiDir_Right, 0.25f, &right, &rest);
+			ImGui::DockBuilderSplitNode(rest, ImGuiDir_Down, 0.25f, &bottom, &rest);
+			ImGui::DockBuilderSplitNode(rest, ImGuiDir_Left, 0.3f, &left, &rest);
 			ImGui::DockBuilderDockWindow(HierarchyPanel::Name, left);
+			ImGui::DockBuilderDockWindow(InspectorPanel::Name, right);
 			ImGui::DockBuilderDockWindow(ViewportPanel::Name, rest);
 			ImGui::DockBuilderDockWindow(ConsolePanel::Name, bottom);
 			ImGui::DockBuilderFinish(space);
 		}
-		else if (!ImGui::FindWindowSettingsByID(ImHashStr(HierarchyPanel::Name)))
-		{
-			// The layout is older than the panel. It gets a place next to the viewport (Chapter 69)
-			const ImGuiWindowSettings* viewport = ImGui::FindWindowSettingsByID(ImHashStr(ViewportPanel::Name));
-			if (const ImGuiDockNode* node = viewport ? ImGui::DockBuilderGetNode(viewport->DockId) : nullptr)
-			{
-				ImGui::DockBuilderSetNodeSize(node->ID, node->SizeRef);  // The one in the file. It has no other before the first frame
-				ImGuiID left = 0, rest = 0;
-				ImGui::DockBuilderSplitNode(viewport->DockId, ImGuiDir_Left, 0.25f, &left, &rest);
-				ImGui::DockBuilderDockWindow(HierarchyPanel::Name, left);
-				ImGui::DockBuilderFinish(space);
-			}
+		else
+		{
+			PlaceNewPanel(space, HierarchyPanel::Name, ImGuiDir_Left);
+			PlaceNewPanel(space, InspectorPanel::Name, ImGuiDir_Right);
 		}
 		ImGui::DockSpaceOverViewport(space);
 	}
```

In **Chapter 69**, `PlacePanels()` found a place for the hierarchy in layouts that are older than it. Now there is a second panel with this problem, so the code becomes a function.

`OnSceneLoaded()` ends a change that has begun. After a new build of the game, the old descriptions of its components do not exist any more, and `FieldPlace` points to them.

One test makes an `OpenPanels` by hand:

**Update `Tests/src/ThemeTests.cpp`:**

```diff
 {
 	ThemeFolder test;
 	const fs::path file = test.Folder / "a.layout.json";
-	WriteLayout(file, { { true, false }, "[Window][Viewport]\nPos=1,2\n" });
+	WriteLayout(file, { { true, false, true, false }, "[Window][Viewport]\nPos=1,2\n" });
 	Layout layout;
 	REQUIRE(ReadLayout(file, layout));
 	CHECK(layout.Open.Viewport);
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

1. **One value.** Select **Duck** in the sandbox scene. Drag its first **Rotation** number, and press Escape before you let go. The duck turns back.
2. **A calculation.** Double-click the second number of **Position**, type `+=0.5`, and press Tab. The duck is half a meter higher, and the third number waits for you. Now type a number and click on the **Cube** in the tree instead. Select the duck again: the number is there.
3. **The default.** Click the arrow at the right of **Position**. The duck goes to the origin.
4. **Another material.** Open the list of **Material**, type `gold`, and press Enter:

   ![The list under the field Material of the duck, with the search text gold. It offers the text itself as an ID, and gold.material in the folder assets/materials](../images/70-list.png)

   Only one file fits, so Enter takes it, and the duck is made of gold. If there were several, you would have to choose, because the text can be an ID too.
5. **Another component.** Select **Light 3**, click **Add Component**, type `cam`, and press Enter:

   ![The list under Add Component with the search text cam and one result: Camera Lens](../images/70-add.png)

   The light has a camera now, and its icon in the tree says so. Open the menu with the three dots in the line **Camera Lens**, and choose **Remove Camera Lens**.
6. **Five lamps.** Open the street. Select **Right Lamp 1**, hold Ctrl, and select the other four right lamps:

   ![The panel for 5 entities. Position has a dash for the third number, all other numbers are the same](../images/70-several.png)

   They stand in a row, so only the last number of **Position** is different. In the picture, this row is at the left, because the camera looks from the other end. Drag the second number:

   | Before | While you drag |
   |---|---|
   | ![The street at night. A row of lamps stands at the left side, another one at the right](../images/70-before.png) | ![The same street. All lamps at the left side float high over the pavement](../images/70-shift.png) |

   Press Escape. All of them stand on the pavement again.
7. **Copy.** Open **Left Lamp 1**, select **Glow** in it, and choose **Copy** in the menu of **Point Light**. Paste it into a text editor to see what it is. Then select the duck of the street, click with the right button on **Add Component**, and choose **Paste Component**. The duck shines.
8. **The lock.** Select a lamp, click the lock at the top of the panel, and select something else. The panel stays with the lamp.
9. **A game.** Install the engine again, build DuckDuckRun with it, and open it with the editor of the package, as in **Chapter 68**. The components of the game are there, with their ranges and names:

   ![DuckDuckRun in the editor. The duck is selected, and the panel shows its component Duck with Enabled, Height, Hop Time and Side](../images/70-game.png)

Close the editor with **Don't Save**, if you do not want to keep the shining duck.

---

## What Does It Cost?

The panel looks at all selected entities in each frame, to know if they have the same values. In a Release build on a Ryzen 9 7950X3D:

| Selected | Time per frame |
|---|---|
| Nothing | 0.005 ms |
| 1 entity | 0.05 ms |
| 1000 entities with 14 fields in common | 0.46 ms |

It could look only when something has changed. But then somebody has to say so, also the engine and the game. For half a millisecond, that is not worth it.

---

## Limits of the Method

- **No undo.** Escape helps only until you let go.
- **The components of the Sandbox are gray**, such as **Spin (unknown)**. They are a part of the program Sandbox, and the editor has not loaded that program. A game library has no such problem (**Chapter 66d**).
- **Different colors** show the color of the main entity, and only the tooltip says so. The color widget of ImGui has no dash.
- **Values of a material** cannot be changed here, only which material an entity has.
- **Meshes of files that are not loaded** are not in the list. You can type their ID.
- **A reference to an entity in the clipboard** is an ID. In another scene, nobody has it. The field is empty then, and the log has a warning.
- **A changed value in a copy of a prefab** has no mark in the inspector. The hierarchy marks the whole part (**Chapter 69c**).
- **`TempInputText()`** is internal to ImGui and can change with a new version.
- **Not tried:** a new build of the game while you drag a number, Visual Studio and a real Windows. In a build with Clang, in Wine on Linux, the panel appears, and typing and Tab work.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| After dragging to the end of the range and back, all entities have the same value | The step of each frame is added to the last value | Count from the values at the start |
| Escape does not bring back the old value | ImGui has ended the drag before the widget is drawn | Look at the key before the first widget, as `Begin()` does |
| A typed number is lost when you click on another entity | The text field is not drawn any more, and never reports its end | Finish the change at the start of the next frame |
| The button at the right end is invisible | In a table, `SameLine(x)` counts from the column, and other functions count from the window | `SameLine()`, and move the cursor by what is left, as `GoRight()` does |
| A crash after **Remove** | The next widget points to a component that has moved | Remove at the end, with `m_Next` |
| The inspector switches to the lamp that you wanted to drop | The line is selected when the button goes down | `ImGuiMultiSelectFlags_SelectOnClickRelease` |
| Labels have another width in each section | `PushID()` before `BeginTable()` makes different tables | First the table, then the ID |

---

## Milestone

**Chapter 70 Complete — Inspector and Properties**

At this point, your engine has:

**An inspector in the editor** for one entity or for a thousand.

**Changes with a start and an end**, which Escape can cancel.

**Number fields that calculate.**

**Lists with a search** for entities, assets and components.

**Components as text**, to copy them between entities, scenes and programs.

---

## Exercises

1. **Pi.** Let `ReadValue()` understand the word `pi`. *Check:* `2*pi` gives 6.283 in a **Position**, a new test says so, and `p` is still refused.
2. **Close the others.** Add **Close All Others** to the menu of a section. *Check:* only this section is open. Select another entity, close the editor and start it again: it is still so.
3. **An even row.** Add **Spread Evenly** to the menu of a label for fields with one number. The entity with the lowest value and the one with the highest keep theirs, and the others get equal steps between them. Write the calculation into EditorCore, with a test. *Check:* give four lights in the sandbox scene the ranges 1, 2, 3 and 10. After the command, they are 1, 4, 7 and 10.

---

## What's Next

If you change the light of one street lamp, the hierarchy marks it, because it is a copy of a prefab. But which of its values are different? And how do you bring back only one of them?

**Chapter 70b: Values of Copies** answers that in the inspector.

> **Next:** [Chapter 70b: Values of Copies](70b_ValuesOfCopies.md)

> **Previous:** [Chapter 69d: Missing Prefabs](69d_MissingPrefabs.md)

> **Index:** [Table of Contents](INDEX.md)
