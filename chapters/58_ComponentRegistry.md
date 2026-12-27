\newpage

# Chapter 58: Component Registry

The panel, the button "Add Component", a copy of an object, a file: each of them has to know what a component is made of. In this chapter, we describe each component once, with a name and a list of its fields. From this description, the engine draws the inspector, copies entities, and writes and reads them as JSON.

---

## Introduction

Start the Sandbox, open **Scene Objects** and select **Camera**. You find the field of view, but not `NearPlane` and `FarPlane`. Select **Lamp**: a color and a range, but not the three numbers that say how fast the light fades. The values exist. We just did not write a line for each of them.

![The Settings window with the camera selected: its transform, the field of view, and checkboxes for Spin and Hover](../images/58-before.png)

And there are more lines to write. For each component we want to

- show it in the panel,
- add and remove it,
- copy it, when somebody duplicates an object,
- save it into a file, and load it again.

We have about ten components, so that makes about forty pieces of code. Each new component needs four more, and each new field needs a change in two or three places. If you forget one, nothing tells you. The value is just not in the copy.

**This chapter's solution**: the engine keeps a list of all component types, the **registry**. An entry has a name and the fields:

```cpp
ComponentRegistry::Register<Spin>("Spin")
	.Field("Speed", &Spin::Speed, { 0.0f, 5.0f });
```

Everything else is written once, and works with every entry of this list. That also includes components that the engine has never heard of, such as `Spin`, which belongs to the Sandbox.

The idea to keep from this chapter: **describe the data once, and write each tool once.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **ComponentRegistry** | The list: for each type its name, its fields, and functions to add, remove, find and copy it. |
| **Inspector** | `DrawInspector()` shows all components of an entity. |
| **UIManager** update | Widgets for text, and for numbers without limits. |
| **Scene** update | `Duplicate()` copies an entity and everything below it. |
| **ComponentFile** | `ToJson()` and `FromJson()` for the components of one entity. |
| **SandboxApp** update | Describes its components, loses the controls written by hand, and gets a new component `Blink`. |
| **Tests** | Five for the registry and JSON, three for copies. |

---

## Background

### C++ does not know the names

The compiler knows that `Hover` has a field `Height`, a `float` that comes first. In the finished program, all of this is gone. What is left is a number: add 0 to the address. A program that can ask such questions about its own types has **reflection**. C++20 has none, so we have to say it ourselves.

There is one thing that helps us, the **pointer to a member**:

```cpp
float Hover::* field = &Hover::Height;  // Not an address, but "the Height of some Hover"
Hover hover;
hover.*field = 2.0f;                    // The Height of this one
```

It stands for a field without an object. We can store it at the start, and use it later with any `Hover`.

### From a type to a list

A list needs elements of one type. But `Spin` and `Hover` are different types, and `float Spin::*` and `float Hover::*` are too. So how can they be in one list?

```mermaid
flowchart LR
    R["Register&lt;Hover&gt;()<br>knows the type"] --> E["ComponentType<br>name, functions, fields"]
    E --> I[Inspector]
    E --> D[Duplicate]
    E --> J[JSON]
```

`Register<Hover>()` is a template, so the compiler builds one version of it for `Hover`. In there, the type is known. It makes small functions that do something with a `Hover`, but look the same from outside: `void Add(registry, entity)` has no `Hover` in it. The list stores pointers to these functions. Who uses the list does not know the type, and does not have to.

We have seen this before. A virtual function does the same: one call, and the object decides what happens. But a component is a plain struct, and we want to keep it that way.

### A field that can be anything

One more type is in the way: the value of a field. It can be a `float`, a `glm::vec3` or a text. In **Chapter 42**, `std::variant` held one value of several types. Here it holds one **pointer** of several types. Who gets such a pointer can read the field and write to it, right in the component.

---

## Step 1: The Registry

**Create `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```cpp
// VizEngine/src/VizEngine/Core/ComponentRegistry.h
// Chapter 58: Component Registry — what each type of component is called and which fields it has.

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include <entt/core/type_info.hpp>
#include <entt/entity/registry.hpp>
#include <deque>
#include <functional>
#include <memory>
#include <string>
#include <type_traits>
#include <variant>
#include <vector>

namespace VizEngine
{
	class Mesh;
	struct Material;

	// Points to one field of one component. These are the types that a field can have
	using FieldValue = std::variant<float*, int*, bool*, std::string*, glm::vec3*,
		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*>;

	// Limits for the mouse in the inspector. Code and files can set other values
	struct FieldRange
	{
		float Min = 0.0f;
		float Max = 0.0f;     // Both 0: no limits
		float Speed = 0.1f;   // Change per pixel, for fields without a slider
	};

	struct ComponentField
	{
		std::string Name;     // In the inspector and in files
		std::function<FieldValue(void* component)> Get;
		FieldRange Range;
		bool Degrees = false; // Radians in memory, degrees for people
		bool Hidden = false;  // Not in the inspector, but copied and saved
	};

	/**
	 * Describes one type of component. The functions know the type, their callers do not have to.
	 */
	struct ComponentType
	{
		std::string Name;
		entt::id_type ID = 0;  // The number that EnTT gives to the type
		std::vector<ComponentField> Fields;

		bool InInspector = true;
		bool Removable = true;
		bool Saved = true;

		bool (*Has)(const entt::registry& registry, entt::entity entity) = nullptr;
		// For ComponentField::Get. nullptr if the entity has no such component, or if the type has no data
		void* (*Find)(entt::registry& registry, entt::entity entity) = nullptr;
		void (*Add)(entt::registry& registry, entt::entity entity) = nullptr;
		void (*Remove)(entt::registry& registry, entt::entity entity) = nullptr;
		// The registries can be the same one, or those of two scenes
		void (*Copy)(const entt::registry& from, entt::entity source, entt::registry& to, entt::entity target) = nullptr;
	};
```

**`FieldValue`** has seven types: five simple ones, and two for assets. If a component needs another one, such as `glm::vec4`, it is added here, and the compiler then shows us every place that has to deal with it. We will see how.

**`ComponentField::Get`** gets the address of a component as `void*` and returns the address of one field in it. A `void*` is an address without a type. It is correct only if we pass the right component, so we never write one by hand. It always comes from `ComponentType::Find`.

**`FieldRange`** is only for the mouse. A slider needs two ends. This does not mean that 6 is a wrong value for a speed whose slider ends at 5, and code or a file can still set it.

**The five functions** are plain function pointers. Each one has the same type for all components.

Now the part that knows the types:

**Continue `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```cpp
	/**
	 * What Register() returns. Each function adds to the description and returns the builder again.
	 */
	template <typename Component>
	class ComponentBuilder
	{
	public:
		explicit ComponentBuilder(ComponentType& type) : m_Type(type) {}

		template <typename Value>
		ComponentBuilder& Field(const std::string& name, Value Component::* member, const FieldRange& range = {})
		{
			// The compiler knows the type here. Later there is only a void*
			auto get = [member](void* component) { return FieldValue(&(static_cast<Component*>(component)->*member)); };
			m_Type.Fields.push_back({ name, get, range });
			return *this;
		}

		// An angle in radians. People see and write degrees
		ComponentBuilder& Degrees(const std::string& name, glm::vec3 Component::* member)
		{
			Field(name, member, { 0.0f, 0.0f, 1.0f });
			m_Type.Fields.back().Degrees = true;
			return *this;
		}

		// State that only a system changes. A copy without it would be wrong
		template <typename Value>
		ComponentBuilder& Hidden(const std::string& name, Value Component::* member)
		{
			Field(name, member);
			m_Type.Fields.back().Hidden = true;
			return *this;
		}

		ComponentBuilder& NotInInspector() { m_Type.InInspector = false; return *this; }
		ComponentBuilder& NotRemovable() { m_Type.Removable = false; return *this; }
		ComponentBuilder& NotSaved() { m_Type.Saved = false; return *this; }

	private:
		ComponentType& m_Type;
	};
```

**The builder** is what `Register()` returns. Each function changes the entry and returns the builder again, so that we can write one call after the other.

**`Value Component::* member`** is the pointer to a member from above, with both types left open. The compiler finds out that `&Hover::Height` is a `float` in a `Hover`. If you write `&Hover::Heigth`, or use a type that is not in `FieldValue`, the program does not compile. A text such as `"Height"` could not give you that.

**`Hidden()`** is for `Hover::Offset`. `Hover` moves an object up and down by adding to its height, and `Offset` is what it has added so far (**Chapter 51**). Nobody should edit it. But a copy needs it: the `Transform` of the copy already contains the offset, and a new `Hover` that starts at 0 would never take it away. The copy would hang in the air.

**Continue `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```cpp
	/**
	 * All types of components that the program knows, those of the engine and those of the application.
	 * Whoever wants to show, copy or save any component goes through this list.
	 */
	class VizEngine_API ComponentRegistry
	{
	public:
		/**
		 * Describe a component, once and before the first scene uses it.
		 * @param name Appears in files, so it must stay the same
		 */
		template <typename Component>
		static ComponentBuilder<Component> Register(const std::string& name)
		{
			// EnTT stores nothing for a type without data, so there is nothing to point to or to copy
			constexpr bool isEmpty = std::is_empty_v<Component>;

			ComponentType type;
			type.Name = name;
			type.ID = entt::type_hash<Component>::value();
			type.Has = [](const entt::registry& registry, entt::entity entity) { return registry.all_of<Component>(entity); };
			type.Find = [](entt::registry& registry, entt::entity entity) -> void*
			{
				if constexpr (isEmpty)
					return nullptr;
				else
					return registry.try_get<Component>(entity);
			};
			type.Add = [](entt::registry& registry, entt::entity entity) { registry.emplace_or_replace<Component>(entity); };
			type.Remove = [](entt::registry& registry, entt::entity entity) { registry.remove<Component>(entity); };
			type.Copy = [](const entt::registry& from, entt::entity source, entt::registry& to, entt::entity target)
			{
				if constexpr (isEmpty)
				{
					to.emplace_or_replace<Component>(target);
				}
				else
				{
					// A copy first: the storage that the source is in can grow
					Component copy = from.get<Component>(source);
					to.emplace_or_replace<Component>(target, std::move(copy));
				}
			};
			return ComponentBuilder<Component>(AddType(std::move(type)));
		}

		/**
		 * For components that a system computes again anyway. Nobody shows, copies or saves them.
		 */
		template <typename Component>
		static void Ignore() { IgnoreType(entt::type_hash<Component>::value()); }

		static const std::deque<ComponentType>& GetAll();

		/** nullptr if there is no type with this name. */
		static const ComponentType* Find(const std::string& name);

		/**
		 * Log each component of the entity that nobody has described. It would be missing in a copy or a file.
		 */
		static void WarnAboutUnknown(const entt::registry& registry, entt::entity entity);

	private:
		static ComponentType& AddType(ComponentType type);
		static void IgnoreType(entt::id_type id);
	};
}
```

Here the types disappear. `[](entt::registry& registry, entt::entity entity) { ... }` is a lambda that captures nothing, so C++ can turn it into a plain function pointer. `Component` is a different type in each version of `Register()`, but the pointer has always the same type.

**`std::is_empty_v`**: `Disabled` and `MainLight` have no data. EnTT stores only which entities have them, not a value. So there is no address, and `Find()` returns `nullptr`.

**`Copy` makes a copy of the value first.** Look at the line without it: `to.emplace_or_replace<Component>(target, from.get<Component>(source))`. The new component goes into the same storage that the source is in. If the storage is full, it moves to a larger place, and the reference to the source points to memory that is gone.

**`Copy` has two registries.** Inside one scene both are the same. But nothing in this function needs that, so an entity can also be copied into another scene.

Now the list itself, and the components of the engine.

**Create `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```cpp
#include "ComponentRegistry.h"
#include "Components.h"
#include "Light.h"
#include "VizEngine/Log.h"

#include <algorithm>
#include <set>

namespace VizEngine
{
	static std::deque<ComponentType> s_Types;   // Builders point into it, and a deque does not move its elements
	static std::set<entt::id_type> s_Ignored;
	static std::set<entt::id_type> s_Warned;    // Already in the log

	static void RegisterEngineComponents()
	{
		ComponentRegistry::Register<Name>("Name")
			.Field("Value", &Name::Value)
			.NotRemovable();  // The object list needs it
		ComponentRegistry::Register<Transform>("Transform")
			.Field("Position", &Transform::Position)
			.Degrees("Rotation", &Transform::Rotation)
			.Field("Scale", &Transform::Scale, { 0.001f, 100.0f, 0.01f });
		ComponentRegistry::Register<MeshRenderer>("MeshRenderer")
			.Field("Mesh", &MeshRenderer::MeshPtr)
			.Field("Material", &MeshRenderer::Surface);
		ComponentRegistry::Register<PointLight>("PointLight")
			.Field("Diffuse", &PointLight::Diffuse, { 0.0f, 100.0f, 0.05f })
			.Field("Constant", &PointLight::Constant, { 0.0f, 2.0f })
			.Field("Linear", &PointLight::Linear, { 0.0f, 1.0f })
			.Field("Quadratic", &PointLight::Quadratic, { 0.0f, 1.0f })
			.Field("Range", &PointLight::Range, { 0.0f, 50.0f });
		ComponentRegistry::Register<DirectionalLight>("DirectionalLight")
			.Field("Direction", &DirectionalLight::Direction, { -1.0f, 1.0f, 0.01f })
			.Field("Diffuse", &DirectionalLight::Diffuse, { 0.0f, 100.0f, 0.05f });
		ComponentRegistry::Register<CameraLens>("CameraLens")
			.Field("FOV", &CameraLens::FOV, { 10.0f, 90.0f })
			.Field("NearPlane", &CameraLens::NearPlane, { 0.01f, 5.0f })
			.Field("FarPlane", &CameraLens::FarPlane, { 10.0f, 1000.0f });

		ComponentRegistry::Register<Disabled>("Disabled").NotInInspector();
		// Its matrices are only on the GPU. A copy uses the same buffer
		ComponentRegistry::Register<Instances>("Instances").NotInInspector().NotSaved();

		// Scene writes these (Chapter 53)
		ComponentRegistry::Ignore<Hierarchy>();
		ComponentRegistry::Ignore<WorldTransform>();
		ComponentRegistry::Ignore<Inactive>();
	}

	const std::deque<ComponentType>& ComponentRegistry::GetAll()
	{
		// At the first use, so that it also works without an Engine, as in the tests
		static bool isFirst = true;
		if (isFirst)
		{
			isFirst = false;  // Before the call, because it comes back here
			RegisterEngineComponents();
		}
		return s_Types;
	}

	const ComponentType* ComponentRegistry::Find(const std::string& name)
	{
		for (const ComponentType& type : GetAll())
		{
			if (type.Name == name) return &type;
		}
		return nullptr;
	}

	ComponentType& ComponentRegistry::AddType(ComponentType type)
	{
		for (const ComponentType& other : GetAll())
		{
			if (other.Name != type.Name && other.ID != type.ID) continue;

			VP_CORE_ERROR("The component \"{}\" is registered twice, or two components have this name", type.Name);
			static ComponentType s_Refused;  // The builder has to write somewhere
			return s_Refused = std::move(type);
		}
		return s_Types.emplace_back(std::move(type));
	}

	void ComponentRegistry::IgnoreType(entt::id_type id)
	{
		s_Ignored.insert(id);
	}

	void ComponentRegistry::WarnAboutUnknown(const entt::registry& registry, entt::entity entity)
	{
		const auto& types = GetAll();
		for (const auto [id, storage] : registry.storage())
		{
			const entt::id_type type = storage.info().hash();
			if (!storage.contains(entity) || s_Ignored.contains(type)) continue;
			if (std::any_of(types.begin(), types.end(), [&](const ComponentType& known) { return known.ID == type; })) continue;

			if (s_Warned.insert(type).second)
				VP_CORE_WARN("Nobody has registered the component {}, so copies and files do not contain it", storage.info().name());
		}
	}
}
```

**`RegisterEngineComponents()`** is the part you will read most often. It is a table: one entry for each type, one line for each field.

**Three entries are special.** `Name` cannot be removed, or the object would disappear from the list. `Disabled` is not in the inspector, because the checkbox "Active" shows it already. `Instances` has its matrices in a buffer on the GPU. A copy can use the same buffer, but we cannot write it into a file.

**`Hierarchy`, `WorldTransform` and `Inactive`** are not in the list. `Scene` writes them (**Chapter 53**). A copied `Hierarchy` would even be harmful: the copy would point to the neighbors of the original, but they would not point back. `Ignore()` says that they are missing on purpose.

**`WarnAboutUnknown()`** is for everybody who forgets to register a component. `registry.storage()` goes through all storages that EnTT has, also those that we know nothing about. If the entity is in one that nobody has described, the log says so, once for each type. A value that is lost without a word is much harder to find.

**The engine components are registered at the first use**, not in `Engine`. The tests of **Chapter 54** run without an `Engine`, and they need the list too. `isFirst` becomes `false` before the call, because `Register()` comes back to `GetAll()` through `AddType()`.

**The lists are in the `.cpp` file.** So there is one list, inside the engine library, and the Sandbox adds to the same one. If they were in the header, on Windows the engine and the Sandbox would each have their own.

**`std::deque`** can grow without moving its elements. The builder keeps a reference to its entry, and with a `std::vector` it would point to nothing after the next `Register()`.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Transform.h"
 #include "VizEngine/Core/Components.h"
+#include "VizEngine/Core/ComponentRegistry.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Light.h"
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Assets.cpp
     src/VizEngine/Core/MaterialFile.cpp
     src/VizEngine/Core/FileWatch.cpp
+    src/VizEngine/Core/ComponentRegistry.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/Assets.h
     src/VizEngine/Core/MaterialFile.h
     src/VizEngine/Core/FileWatch.h
+    src/VizEngine/Core/ComponentRegistry.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

It should build now. There is nothing to see yet.

---

## Step 2: The Inspector

The inspector needs widgets that `UIManager` does not have: a text field, and numbers without limits.

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 // Chapter 50: Render Path Comparison — default window places, overlay and sections added.
 // Chapter 55: Projects and Paths — imgui.ini is in the user folder.
 // Chapter 57: Hot Reload — ErrorText added.
+// Chapter 58: Component Registry — DragFloat, DragInt, InputText and InputID added.

 #pragma once

...
 		bool Button(const char* label);
 		bool Checkbox(const char* label, bool* value);
 		bool SliderFloat(const char* label, float* value, float min, float max);
+		bool DragFloat(const char* label, float* value, float speed = 0.1f);
+		bool DragInt(const char* label, int* value, int min = 0, int max = 0);  // Both 0: no limits
 		bool DragFloat3(const char* label, float* values, float speed = 0.1f, float min = 0.0f, float max = 0.0f);

+		// Text (Chapter 58)
+		bool InputText(const char* label, std::string& text);
+		// For the ID of an asset: true only after Enter, and a long text shows its end
+		bool InputID(const char* label, std::string& id);
+
 		// Color editors
 		bool ColorEdit3(const char* label, float* color);
 		bool ColorEdit4(const char* label, float* color);
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 #include <cstdarg>
 #include <GLFW/glfw3.h>
 #include "imgui.h"
+#include "misc/cpp/imgui_stdlib.h"
 #include "imgui_impl_glfw.h"
 #include "imgui_impl_opengl3.h"

...
 		return ImGui::SliderFloat(label, value, min, max);
 	}

+	bool UIManager::DragFloat(const char* label, float* value, float speed)
+	{
+		return ImGui::DragFloat(label, value, speed);
+	}
+
+	bool UIManager::DragInt(const char* label, int* value, int min, int max)
+	{
+		return ImGui::DragInt(label, value, 0.1f, min, max);
+	}
+
 	bool UIManager::DragFloat3(const char* label, float* values, float speed, float min, float max)
 	{
 		return ImGui::DragFloat3(label, values, speed, min, max);
 	}

+	bool UIManager::InputText(const char* label, std::string& text)
+	{
+		return ImGui::InputText(label, &text);
+	}
+
+	bool UIManager::InputID(const char* label, std::string& id)
+	{
+		return ImGui::InputText(label, &id, ImGuiInputTextFlags_EnterReturnsTrue | ImGuiInputTextFlags_ElideLeft);
+	}
+
 	bool UIManager::ColorEdit3(const char* label, float* color)
 	{
 		return ImGui::ColorEdit3(label, color);
```

ImGui itself knows only text in an array of fixed size. `imgui_stdlib` is a small extra file of ImGui that makes it work with `std::string`. It is in the submodule already, and we only have to compile it.

**`InputID()`** returns `true` only after Enter. While you type `builtin/cube`, there is a moment with `builtin/cu`, and we do not want to look for that. An ID is often longer than the field, and its end says more than its beginning. `ElideLeft` cuts off the beginning.

**Create `VizEngine/src/VizEngine/GUI/Inspector.h`:**

```cpp
// VizEngine/src/VizEngine/GUI/Inspector.h
// Chapter 58: Component Registry — shows and edits any component that is registered.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/ComponentRegistry.h"

namespace VizEngine
{
	class UIManager;

	/**
	 * One section for each component of the entity, and a list to add others.
	 */
	VizEngine_API void DrawInspector(UIManager& uiManager, entt::registry& registry, entt::entity entity);

	/**
	 * The widget for one value.
	 */
	VizEngine_API void DrawField(UIManager& uiManager, const ComponentField& field, const FieldValue& value);
}
```

**Create `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```cpp
#include "Inspector.h"
#include "UIManager.h"
#include "VizEngine/Core/Assets.h"

namespace VizEngine
{
	// One function for each type in FieldValue
	struct FieldDrawer
	{
		UIManager& UI;
		const ComponentField& Field;

		void operator()(float* value) const
		{
			const FieldRange& range = Field.Range;
			if (range.Min < range.Max)
				UI.SliderFloat(Field.Name.c_str(), value, range.Min, range.Max);
			else
				UI.DragFloat(Field.Name.c_str(), value, range.Speed);
		}

		void operator()(int* value) const
		{
			UI.DragInt(Field.Name.c_str(), value, static_cast<int>(Field.Range.Min), static_cast<int>(Field.Range.Max));
		}

		void operator()(bool* value) const { UI.Checkbox(Field.Name.c_str(), value); }
		void operator()(std::string* value) const { UI.InputText(Field.Name.c_str(), *value); }

		void operator()(glm::vec3* value) const
		{
			const FieldRange& range = Field.Range;
			glm::vec3 numbers = Field.Degrees ? glm::degrees(*value) : *value;
			// Write only after a change: degrees and back is not always the same number
			if (UI.DragFloat3(Field.Name.c_str(), &numbers.x, range.Speed, range.Min, range.Max))
				*value = Field.Degrees ? glm::radians(numbers) : numbers;
		}

		void operator()(std::shared_ptr<Mesh>* value) const
		{
			std::string id = Assets::FindID(*value);
			if (!UI.InputID(Field.Name.c_str(), id)) return;
			if (auto mesh = Assets::GetMesh(id))  // The log says so if there is none
				*value = mesh;
		}

		void operator()(std::shared_ptr<Material>* value) const
		{
			std::string id = Assets::FindID(*value);
			if (UI.InputID(Field.Name.c_str(), id))
				*value = Assets::GetMaterial(id);
		}
	};
```

**One struct with a function for each type.** `std::visit()` looks at the type in the variant, and calls the function that fits. In **Chapter 57** we did the same with one lambda and `if constexpr`. This form is longer, but it has an advantage: if you add a type to `FieldValue` and forget it here, the program does not compile.

**Degrees.** In memory, a rotation is in radians. People want degrees, so we convert for the widget, and back only if somebody has changed the number. If we wrote it back in every frame, rounding would change the rotation a little without anybody touching it.

**A mesh and a material** are shown by their asset ID (**Chapter 56**). A mesh that does not exist gives `nullptr`, and then the old one stays. For a material, `GetMaterial()` returns the pink one (**Chapter 56b**), so you see the mistake on the object.

**Continue `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```cpp
	void DrawField(UIManager& uiManager, const ComponentField& field, const FieldValue& value)
	{
		std::visit(FieldDrawer{ uiManager, field }, value);
	}

	void DrawInspector(UIManager& uiManager, entt::registry& registry, entt::entity entity)
	{
		std::vector<const ComponentType*> missing;
		std::vector<const char*> names = { "Choose..." };
		for (const ComponentType& type : ComponentRegistry::GetAll())
		{
			if (!type.InInspector) continue;
			if (!type.Has(registry, entity))
			{
				missing.push_back(&type);
				names.push_back(type.Name.c_str());
				continue;
			}
			if (!uiManager.StartSection(type.Name.c_str(), true)) continue;

			void* component = type.Find(registry, entity);
			for (const ComponentField& field : type.Fields)
			{
				if (!field.Hidden)
					DrawField(uiManager, field, field.Get(component));
			}

			// After the fields, because component points to nothing from here on
			if (type.Removable && uiManager.Button("Remove"))
				type.Remove(registry, entity);
			uiManager.EndSection();
		}

		int choice = 0;
		if (uiManager.Combo("Add Component", &choice, names.data(), static_cast<int>(names.size())) && choice > 0)
			missing[choice - 1]->Add(registry, entity);
	}
}
```

`DrawInspector()` goes through the list once. What the entity has gets a section (**Chapter 50**), and what it does not have goes into the list "Add Component".

**The order inside a section matters.** `component` is an address in the storage of EnTT. After `Remove()` there is nothing useful at that address. So the button comes after all fields.

There is not a single name of a component in this file.

**Update `VizEngine/src/VizEngine.h`:**

```diff

 // Subsystems accessible to applications
 #include "VizEngine/GUI/UIManager.h"
+#include "VizEngine/GUI/Inspector.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Material.cpp
     # GUI
     src/VizEngine/GUI/UIManager.cpp
+    src/VizEngine/GUI/Inspector.cpp
     # OpenGL
     src/VizEngine/OpenGL/ErrorHandling.cpp
     src/VizEngine/OpenGL/GLFWManager.cpp
...
     src/VizEngine/Events/MouseEvent.h
     # GUI headers
     src/VizEngine/GUI/UIManager.h
+    src/VizEngine/GUI/Inspector.h
     # OpenGL headers
     src/VizEngine/OpenGL/ErrorHandling.h
     src/VizEngine/OpenGL/GLFWManager.h
...
     vendor/imgui/imgui_draw.cpp
     vendor/imgui/imgui_tables.cpp
     vendor/imgui/imgui_widgets.cpp
+    vendor/imgui/misc/cpp/imgui_stdlib.cpp  # InputText with std::string (Chapter 58)
     vendor/imgui/backends/imgui_impl_glfw.cpp
     vendor/imgui/backends/imgui_impl_opengl3.cpp
 )
```

---

## Step 3: The Sandbox

Now the Sandbox describes its components, and loses the code that did this by hand.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		// Build Scene
 		// =========================================================================
+		RegisterComponents();
 		auto& registry = m_Scene.GetRegistry();

 		// Add a ground plane: a terrace of 48 m, and its texture covers 3 m
...
 			m_Scene.SetParent(entity, parents[current]);
 	}

-	// One part for each component that the entity has (Chapter 52)
+	// The inspector of the engine shows the components. What only the Sandbox knows is around it (Chapter 58)
 	void DrawSelectedObject(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
 		auto& registry = m_Scene.GetRegistry();
...
 		if (!isCamera && uiManager.Checkbox("Active", &active))
 			m_Scene.SetEnabled(entity, active);

-		if (auto* transform = registry.try_get<VizEngine::Transform>(entity))
-		{
-			uiManager.Separator();
-			uiManager.Text("Transform, relative to the parent");
+		if (registry.all_of<VizEngine::Transform>(entity))
 			DrawParent(uiManager, entity);
-			uiManager.DragFloat3("Position", &transform->Position.x, 0.1f);

-			glm::vec3 rotDegrees = transform->GetRotationDegrees();
-			if (uiManager.DragFloat3("Rotation", &rotDegrees.x, 1.0f))
-			{
-				transform->SetRotationDegrees(rotDegrees);
-			}
-
-			uiManager.DragFloat3("Scale", &transform->Scale.x, 0.01f, 0.001f, 10.0f);
-		}
+		// Everything that is registered (Chapter 58)
+		VizEngine::DrawInspector(uiManager, registry, entity);

+		// The values of the material belong to an asset, not to a component
 		if (auto* object = registry.try_get<VizEngine::MeshRenderer>(entity))
 		{
 			uiManager.Separator();
-			const std::string mesh = VizEngine::Assets::FindID(object->MeshPtr);
-			uiManager.Text("Mesh: %s", mesh.empty() ? "(no ID)" : Shorten(mesh).c_str());
+			uiManager.Text("Values of the material");
 			DrawMaterialOwner(uiManager, entity, object->Surface);
 			DrawPresets(uiManager, object->Surface);
 			uiManager.ColorEdit4("Color", &object->Surface->BaseColor.x);
...
 			uiManager.Checkbox("Double-Sided", &object->Surface->DoubleSided);
 		}

-		if (auto* light = registry.try_get<VizEngine::PointLight>(entity))
-		{
-			uiManager.Separator();
-			uiManager.Text("Point Light");
-			uiManager.DragFloat3("Light Color", &light->Diffuse.x, 0.05f, 0.0f, 100.0f);  // Not ColorEdit3, which stops at 1
-			uiManager.SliderFloat("Range", &light->Range, 0.0f, 50.0f);
-			uiManager.Text("Range 0: from the brightness");
-		}
-
-		if (auto* sun = registry.try_get<VizEngine::DirectionalLight>(entity))
-		{
-			uiManager.Separator();
-			uiManager.Text("Directional Light");
-			uiManager.DragFloat3("Direction", &sun->Direction.x, 0.01f, -1.0f, 1.0f);
-		}
-
-		if (auto* lens = registry.try_get<VizEngine::CameraLens>(entity))
-		{
-			uiManager.Separator();
-			uiManager.Text("Camera");
-			uiManager.SliderFloat("Field of View", &lens->FOV, 10.0f, 90.0f);
-		}
-
-		// Spin and Hover change a Transform. Instances and the sun have none
-		if (registry.all_of<VizEngine::Transform>(entity))
-		{
-			uiManager.Separator();
-			DrawComponents(uiManager, entity);
-		}
-
 		if (isCamera) return;

 		uiManager.Separator();
...
 			users += object.Surface == surface;

 		std::string id = VizEngine::Assets::FindID(surface);
-		uiManager.Text("Material: %s", id.empty() ? "(no ID)" : Shorten(id, 36).c_str());
 		uiManager.Text("Objects with this material: %d", users);

 		// A copy or a file would lose its normal map now
...
 	}

 private:
+	// What the components of the Sandbox are called and what is in them (Chapter 58).
+	// The engine shows, copies and saves them with this
+	static void RegisterComponents()
+	{
+		using VizEngine::ComponentRegistry;
+		ComponentRegistry::Register<Spin>("Spin")
+			.Field("Speed", &Spin::Speed, { 0.0f, 5.0f });
+		ComponentRegistry::Register<Hover>("Hover")
+			.Field("Height", &Hover::Height, { 0.0f, 2.0f })
+			.Field("Speed", &Hover::Speed, { 0.0f, 5.0f })
+			.Hidden("Time", &Hover::Time)
+			.Hidden("Offset", &Hover::Offset);  // Is already in the Transform, so both belong together
+		ComponentRegistry::Register<MainLight>("MainLight");
+		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
+	}
+
 	// =========================================================================
 	// Systems (Chapter 51)
 	// =========================================================================
```

Nobody calls `DrawComponents()` any more.

**Delete these functions from `Sandbox/src/SandboxApp.cpp`:**

- `DrawComponents()`

**`RegisterComponents()` comes first in `OnCreate()`**, before anything in the scene uses a component.

**`MainLight`** has no field, but you can now make any point light a main light, and the controls for all main lights in **Lighting** then change it too. **`SmallLight`** stays out of the inspector. The number of small lights is a slider, and the Sandbox adds and removes them to match it.

**What stays by hand.** The parent is a link between two entities, not a value, and only `Scene::SetParent()` may change it. The color and the roughness belong to a material. It is an asset that several objects can share, and not a component.

Build and start the Sandbox, and select the camera again:

| Before | After |
|---|---|
| ![The camera in the old panel: only its field of view](../images/58-before.png) | ![The camera in the generated panel: sections for Name, Transform and CameraLens with FOV, NearPlane and FarPlane, and the list Add Component](../images/58-after.png) |

Everything has the name that it has in the code now. That is not as nice as "Field of View", but the same name is in the panel, in the code and soon in a file.

---

## Step 4: A Component Can Go

Select **Lamp**, wait until it is high up, and click **Remove** in the section **Hover**. The lamp stays in the air. Until now, the code of the checkbox subtracted the offset. The new button does not know that `Hover` is special, and it should not know.

The knowledge belongs to `Hover`, and not to a button. In **Chapter 53**, `Scene` asked EnTT to call a function whenever a `Hierarchy` is removed, no matter by whom. We do the same here.

There is a second problem, and it is worse. The camera has a **Remove** button too. Without its `Transform`, `UpdateCamera()` asks for a component that is not there. In a debug build, the program ends.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		RegisterComponents();
 		auto& registry = m_Scene.GetRegistry();
+		registry.on_destroy<Hover>().connect<&Sandbox::OnHoverRemoved>();

 		// Add a ground plane: a terrace of 48 m, and its texture covers 3 m
 		const entt::entity groundEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/plane/48/16"), "Ground");
...
 		uiManager.Separator();

 		uiManager.Text("Camera");
-		if (registry.valid(m_CameraEntity))
-			uiManager.DragFloat3("Camera Pos", &registry.get<VizEngine::Transform>(m_CameraEntity).Position.x, 0.1f);
+		if (auto* transform = registry.try_get<VizEngine::Transform>(m_CameraEntity))  // The camera is never deleted
+			uiManager.DragFloat3("Camera Pos", &transform->Position.x, 0.1f);
 		uiManager.Separator();

 		uiManager.Text("Normal Mapping");
...
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
 	}

+	// Put the object back to the height it has without Hover (Chapter 58).
+	// EnTT calls this, also when the whole entity goes. Its Transform can be gone first
+	static void OnHoverRemoved(entt::registry& registry, entt::entity entity)
+	{
+		if (auto* transform = registry.try_get<VizEngine::Transform>(entity))
+			transform->Position.y -= registry.get<Hover>(entity).Offset;
+	}
+
 	// =========================================================================
 	// Systems (Chapter 51)
 	// =========================================================================
...
 	void UpdateCamera(float deltaTime)
 	{
 		auto& registry = m_Scene.GetRegistry();
-		if (!registry.valid(m_CameraEntity)) return;
+		// The inspector can remove its components (Chapter 58)
+		if (!registry.valid(m_CameraEntity) || !registry.all_of<VizEngine::Transform, VizEngine::CameraLens>(m_CameraEntity)) return;

 		auto& transform = registry.get<VizEngine::Transform>(m_CameraEntity);
 		auto& lens = registry.get<VizEngine::CameraLens>(m_CameraEntity);
```

**`OnHoverRemoved()`** also runs when the whole object is deleted. EnTT then removes one component after the other, in an order that we do not control. The `Transform` can be gone already, so we use `try_get()`.

**Whatever the inspector can remove, no system may take for granted.** Most of our systems do that already: a view gives them only the entities that have all the components they need. Only the camera is a fixed entity, and there we have to ask.

Build, and try both again. The lamp goes back to its height. Without its `Transform`, the camera becomes the default camera that `Scene::GetCamera()` returns (**Chapter 52**). It stands in the middle of the scene, close to the duck. Add the `Transform` again, and you can fly from there.

---

## Step 5: Duplicate

Copying an entity is a loop over the list.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 51: ECS with EnTT — an entt::registry replaces the vector, handles replace indices.
 // Chapter 52: Core Components — entities are built from small components. The scene has cameras.
 // Chapter 53: Systems Architecture — parents and children, and the system for world transforms.
+// Chapter 58: Component Registry — Duplicate.

 #pragma once

...
         // Returns that new entity. Move it to move the whole model
         entt::entity Add(const Model& model, const std::string& name);

+        // Copy an entity and everything below it (Chapter 58). The copy has the same parent and place,
+        // and uses the same meshes and materials. Returns entt::null if the entity is already gone
+        entt::entity Duplicate(entt::entity entity);
+
         // Remove an entity and everything below it (Chapter 53). Does nothing if it is already gone
         void Remove(entt::entity entity);
         void Clear();
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 // VizEngine/src/VizEngine/Core/Scene.cpp

 #include "Scene.h"
+#include "ComponentRegistry.h"
 #include <cmath>
+#include <map>

 namespace VizEngine
 {
...
         return root;
     }

+    entt::entity Scene::Duplicate(entt::entity entity)
+    {
+        if (!m_Registry.valid(entity)) return entt::null;
+
+        std::map<entt::entity, entt::entity> copies;
+        for (entt::entity original : GetBranch(entity))
+        {
+            ComponentRegistry::WarnAboutUnknown(m_Registry, original);
+
+            const entt::entity copy = m_Registry.create();
+            for (const ComponentType& type : ComponentRegistry::GetAll())
+            {
+                if (type.Has(m_Registry, original))
+                    type.Copy(m_Registry, original, m_Registry, copy);
+            }
+
+            // Parents come first, so theirs is ready. Only the parent of the whole branch has no copy
+            const entt::entity parent = GetParent(original);
+            const auto parentCopy = copies.find(parent);
+            if (parent != entt::null)
+                SetParent(copy, parentCopy != copies.end() ? parentCopy->second : parent, false);
+            copies[original] = copy;
+        }
+        return copies[entity];
+    }
+
     void Scene::Remove(entt::entity entity)
     {
         if (!m_Registry.valid(entity)) return;
```

An object can have others below it, and all of them have to be copied. `GetBranch()` gives us all of them, parents before their children (**Chapter 53**). The components are easy. The links between the copies are the interesting part.

**`copies`** remembers which copy belongs to which original. The parent of a copied child is not the original parent, but its copy. We look it up in the map. Only the top of the branch has a parent that was not copied, so it gets the same parent as the original.

**`SetParent(..., false)`**: the `Transform` is already relative to the parent, and it should stay as it is.

**Mesh and material are shared.** The component has a pointer, and the copy gets the same pointer. This is what we decided in **Chapter 56b**. If the copy should look different, click "Make Unique".

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	void DrawBranch(VizEngine::UIManager& uiManager, entt::entity entity, int depth)
 	{
 		const auto* name = m_Scene.GetRegistry().try_get<VizEngine::Name>(entity);
-		const std::string label = std::string(depth * 4, ' ') + (name ? name->Value : "(no name)");
+		// ImGui does not show what follows ##. It makes the labels of two entities with the same name different (Chapter 58)
+		const std::string label = std::string(depth * 4, ' ') + (name ? name->Value : "(no name)")
+			+ "##" + std::to_string(entt::to_integral(entity));
 		if (uiManager.Selectable(label.c_str(), entity == m_SelectedObject))
 			m_SelectedObject = entity;

...
 		if (isCamera) return;

 		uiManager.Separator();
+		if (uiManager.Button("Duplicate"))
+			DuplicateSelected();
+		uiManager.SameLine();
 		if (uiManager.Button("Delete Object"))
 		{
 			// Everything below the entity goes too, but we always need the camera (Chapter 53)
...
 		}
 	}

+	// Copy the selected object, put the copy next to it and select it (Chapter 58)
+	void DuplicateSelected()
+	{
+		auto& registry = m_Scene.GetRegistry();
+		m_SelectedObject = m_Scene.Duplicate(m_SelectedObject);
+
+		// "Cube 2" becomes "Cube 5", not "Cube 2 5"
+		std::string& name = registry.get<VizEngine::Name>(m_SelectedObject).Value;
+		name = name.substr(0, name.find_last_not_of("0123456789 ") + 1) + " " + std::to_string(m_NextObjectID++);
+
+		if (auto* transform = registry.try_get<VizEngine::Transform>(m_SelectedObject))
+			transform->Position.x += 2.5f;
+	}
+
 	void DrawLighting(VizEngine::UIManager& uiManager)
 	{
 		auto& registry = m_Scene.GetRegistry();
```

**`##` in the label.** ImGui recognizes a widget by its label. Until now, each object in the list had a name of its own. If you duplicate the lamp pivot, there are two entries called "Lamp" below two different parents, and ImGui reports a conflict. It does not show what comes after `##`, but it uses it to tell the two apart. The number of the entity is always different.

**The copy moves aside** by 2.5 units along x. `Duplicate()` puts it exactly on the original, because an engine cannot know where you want it. The Sandbox decides.

**Update `Tests/src/SceneTests.cpp`:**

```diff
 // Tests/src/SceneTests.cpp
 // Chapter 54: Debug and Release Builds — the rules for parents and children (Chapter 53).
+// Chapter 58: Component Registry — copies of entities.

 #include <doctest.h>

...
 	CHECK(Registry.all_of<Inactive>(Child));
 	CHECK(TestScene.IsEnabled(Child));  // Its own switch did not change
 }
+
+TEST_CASE_FIXTURE(SceneFixture, "A copy has everything below the original")
+{
+	const entt::entity first = CreateAt("First", 1.0f);
+	const entt::entity second = CreateAt("Second", 2.0f);
+	REQUIRE(TestScene.SetParent(Child, Parent));
+	REQUIRE(TestScene.SetParent(first, Child));
+	REQUIRE(TestScene.SetParent(second, Child));
+	TestScene.SetEnabled(second, false);
+
+	const entt::entity copy = TestScene.Duplicate(Child);
+
+	// Next to the original, in the same place
+	CHECK(TestScene.GetChildren(Parent) == std::vector<entt::entity>{ Child, copy });
+	CHECK(WorldX(copy) == doctest::Approx(7.0f));
+
+	const std::vector<entt::entity> children = TestScene.GetChildren(copy);
+	REQUIRE(children.size() == 2);
+	CHECK(Registry.get<Name>(children[0]).Value == "First");
+	CHECK(Registry.get<Name>(children[1]).Value == "Second");
+	CHECK(WorldX(children[1]) == doctest::Approx(2.0f));
+	CHECK_FALSE(TestScene.IsEnabled(children[1]));
+
+	// The original has kept its own, and does not follow the copy
+	CHECK(TestScene.GetChildren(Child) == std::vector<entt::entity>{ first, second });
+	Registry.get<Transform>(copy).Position.x += 10.0f;
+	CHECK(WorldX(first) == doctest::Approx(1.0f));
+	CHECK(WorldX(children[0]) == doctest::Approx(11.0f));
+}
+
+TEST_CASE_FIXTURE(SceneFixture, "A copy uses the same material")
+{
+	const auto& object = Registry.emplace<MeshRenderer>(Child);
+	const entt::entity copy = TestScene.Duplicate(Child);
+	CHECK(Registry.get<MeshRenderer>(copy).Surface == object.Surface);
+}
+
+TEST_CASE_FIXTURE(SceneFixture, "An entity that is gone has no copy")
+{
+	TestScene.Remove(Child);
+	CHECK(TestScene.Duplicate(Child) == entt::entity{ entt::null });
+}
```

The first test moves the copy at the end and checks the original. A wrong parent would show itself there: if `First` were below both, it would have moved too.

Build, start, select **Flower Vase** and click **Duplicate**:

| Before | After |
|---|---|
| ![The scene with one vase](../images/58-vase.png) | ![The same scene with a second vase next to it. In the list, the new vase has the same parts below it](../images/58-duplicate.png) |

The vase is a model with several parts, and all of them came along.

---

## Step 6: JSON

The last tool. It turns the components of an entity into text, and text into components. We do not write files yet. A scene has more in it than components: who is whose parent, and which entity is the camera. Here we only settle how one entity looks.

**Create `VizEngine/src/VizEngine/Core/ComponentFile.h`:**

```cpp
// VizEngine/src/VizEngine/Core/ComponentFile.h
// Chapter 58: Component Registry — writes the components of an entity as JSON and reads them again.

#pragma once

#include "VizEngine/Core.h"
#include <entt/entity/registry.hpp>
#include <string>

namespace VizEngine
{
	/**
	 * All components of an entity that can be saved. Its parent and children are not part of it.
	 */
	VizEngine_API std::string ToJson(entt::registry& registry, entt::entity entity);

	/**
	 * Add the components in the text to an entity, or change those it has already.
	 * What is missing or wrong in the text keeps its value.
	 * @return false if the text is not a JSON object
	 */
	VizEngine_API bool FromJson(const std::string& text, entt::registry& registry, entt::entity entity);
}
```

**Create `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```cpp
#include "ComponentFile.h"
#include "Assets.h"
#include "ComponentRegistry.h"
#include "VizEngine/Log.h"

#include "json.hpp"  // Comes with tinygltf

#include <algorithm>

namespace VizEngine
{
	// The same as for materials: keeps the order, and writes 0.3 as 0.3 (Chapter 56b)
	using json = nlohmann::basic_json<nlohmann::ordered_map, std::vector, std::string, bool, int64_t, uint64_t, float>;

	// One function for each type in FieldValue. std::visit() calls the right one,
	// and the program does not compile if one is missing
	struct FieldWriter
	{
		const ComponentField& Field;
		json& Object;

		void operator()(const float* value) const { Object[Field.Name] = *value; }
		void operator()(const int* value) const { Object[Field.Name] = *value; }
		void operator()(const bool* value) const { Object[Field.Name] = *value; }
		void operator()(const std::string* value) const { Object[Field.Name] = *value; }

		void operator()(const glm::vec3* value) const
		{
			const glm::vec3 numbers = Field.Degrees ? glm::degrees(*value) : *value;
			Object[Field.Name] = { numbers.x, numbers.y, numbers.z };
		}

		template <typename Asset>  // Mesh or Material
		void operator()(const std::shared_ptr<Asset>* value) const
		{
			if (!*value) return;

			const std::string id = Assets::FindID(*value);
			if (!id.empty())
				Object[Field.Name] = id;
			else
				VP_CORE_WARN("\"{}\" does not come from Assets, so it cannot be saved", Field.Name);
		}
	};
```

The writer has the same form as the inspector: one function for each type. A mesh or a material is written as its ID. If it has none, because it was made in C++ code, there is nothing that we could write, and the log says so.

**Continue `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```cpp
	struct FieldReader
	{
		const ComponentField& Field;
		const json& Entry;

		void Warn(const char* expected) const
		{
			VP_CORE_WARN("\"{}\" must be {}, not {}", Field.Name, expected, Entry.dump());
		}

		void operator()(float* value) const
		{
			if (Entry.is_number()) *value = Entry.get<float>();
			else Warn("a number");
		}

		void operator()(int* value) const
		{
			if (Entry.is_number_integer()) *value = Entry.get<int>();
			else Warn("a whole number");
		}

		void operator()(bool* value) const
		{
			if (Entry.is_boolean()) *value = Entry.get<bool>();
			else Warn("true or false");
		}

		void operator()(std::string* value) const
		{
			if (Entry.is_string()) *value = Entry.get<std::string>();
			else Warn("a text");
		}

		void operator()(glm::vec3* value) const
		{
			if (!Entry.is_array() || Entry.size() != 3 ||
				!std::all_of(Entry.begin(), Entry.end(), [](const json& number) { return number.is_number(); }))
			{
				Warn("a list of 3 numbers");
				return;
			}
			const glm::vec3 numbers(Entry[0].get<float>(), Entry[1].get<float>(), Entry[2].get<float>());
			*value = Field.Degrees ? glm::radians(numbers) : numbers;
		}

		void operator()(std::shared_ptr<Mesh>* value) const
		{
			if (Entry.is_string()) *value = Assets::GetMesh(Entry.get<std::string>());
			else Warn("the ID of a mesh");
		}

		void operator()(std::shared_ptr<Material>* value) const
		{
			if (Entry.is_string()) *value = Assets::GetMaterial(Entry.get<std::string>());
			else Warn("the ID of a material");
		}
	};
```

Reading is longer, because people edit such a file, and each value can be wrong. As in **Chapter 55b**, we check the type first. A wrong value gives a warning and changes nothing.

**Continue `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```cpp
	std::string ToJson(entt::registry& registry, entt::entity entity)
	{
		ComponentRegistry::WarnAboutUnknown(registry, entity);

		json root = json::object();
		for (const ComponentType& type : ComponentRegistry::GetAll())
		{
			if (!type.Saved || !type.Has(registry, entity)) continue;

			json object = json::object();  // Stays empty for a type without data
			void* component = type.Find(registry, entity);
			for (const ComponentField& field : type.Fields)
				std::visit(FieldWriter{ field, object }, field.Get(component));
			root[type.Name] = object;
		}
		return root.dump(2);
	}

	bool FromJson(const std::string& text, entt::registry& registry, entt::entity entity)
	{
		const json root = json::parse(text, nullptr, false);  // false: no exception (Chapter 55)
		if (!root.is_object())
		{
			VP_CORE_ERROR("The components of an entity must be a JSON object");
			return false;
		}

		for (const auto& [name, object] : root.items())
		{
			const ComponentType* type = ComponentRegistry::Find(name);
			if (!type || !type->Saved || !object.is_object())
			{
				VP_CORE_WARN("\"{}\" is not a component that can be loaded", name);
				continue;
			}

			if (!type->Has(registry, entity))
				type->Add(registry, entity);

			void* component = type->Find(registry, entity);
			for (const ComponentField& field : type->Fields)
			{
				const auto entry = object.find(field.Name);
				if (entry != object.end())
					std::visit(FieldReader{ field, *entry }, field.Get(component));
			}
		}
		return true;
	}
}
```

**What is missing keeps its value.** `Add()` creates the component with its default values, and then we go through the fields that we know and look for each one in the text. So if you add a field to a component next month, an old text still works.

**`FromJson()` adds to the entity.** It removes nothing. You can use it to change a single value of an existing object.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Transform.h"
 #include "VizEngine/Core/Components.h"
 #include "VizEngine/Core/ComponentRegistry.h"
+#include "VizEngine/Core/ComponentFile.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Light.h"
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/MaterialFile.cpp
     src/VizEngine/Core/FileWatch.cpp
     src/VizEngine/Core/ComponentRegistry.cpp
+    src/VizEngine/Core/ComponentFile.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/MaterialFile.h
     src/VizEngine/Core/FileWatch.h
     src/VizEngine/Core/ComponentRegistry.h
+    src/VizEngine/Core/ComponentFile.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

To look at the result, add this line for a moment in `OnCreate()` of `Sandbox/src/SandboxApp.cpp`, after the line that gives the pyramid its material:

```cpp
		VP_INFO("\n{}", VizEngine::ToJson(registry, pyramidEntity));
```

![The JSON object of the pyramid in the terminal. It has the entries Name, Transform, MeshRenderer with the IDs of mesh and material, and Spin](../images/58-json.png)

`Spin` is in there, and nobody told the engine how to write it. Remove the line again.

### Tests

The best test for reading and writing is to do both, and compare.

**Create `Tests/src/ComponentRegistryTests.cpp`:**

```cpp
// Tests/src/ComponentRegistryTests.cpp
// Chapter 58: Component Registry — a component survives the way to JSON and back.

#include <doctest.h>

#include <VizEngine/Core/ComponentFile.h>
#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Scene.h>

using namespace VizEngine;

// A component of an application, with a field of each simple type
struct TestDoor
{
	float Width = 1.5f;
	int Steps = 3;
	bool Locked = false;
	std::string Label = "Exit";
	glm::vec3 Hinge = glm::vec3(0.0f);
	float Angle = 0.0f;  // Hidden
};
struct TestMark {};     // Without data
struct TestStranger { int Value = 0; };  // Nobody registers it

struct ComponentFixture
{
	Scene TestScene;
	entt::registry& Registry = TestScene.GetRegistry();
	entt::entity Entity = Registry.create();

	ComponentFixture()
	{
		static const bool s_Once = []
		{
			ComponentRegistry::Register<TestDoor>("TestDoor")
				.Field("Width", &TestDoor::Width, { 0.0f, 2.0f })
				.Field("Steps", &TestDoor::Steps)
				.Field("Locked", &TestDoor::Locked)
				.Field("Label", &TestDoor::Label)
				.Field("Hinge", &TestDoor::Hinge)
				.Hidden("Angle", &TestDoor::Angle);
			ComponentRegistry::Register<TestMark>("TestMark");
			return true;
		}();
		(void)s_Once;
	}
};

TEST_CASE_FIXTURE(ComponentFixture, "Every kind of field survives JSON")
{
	// 50 is outside of the range, which is only for the slider
	Registry.emplace<TestDoor>(Entity, 50.0f, -7, true, "\"Way out\"\n\xC3\xA4", glm::vec3(0.1f, -2.0f, 1e-7f), 0.3f);
	Registry.emplace<TestMark>(Entity);

	const entt::entity copy = Registry.create();
	REQUIRE(FromJson(ToJson(Registry, Entity), Registry, copy));

	REQUIRE(Registry.all_of<TestDoor, TestMark>(copy));
	const auto& door = Registry.get<TestDoor>(copy);
	CHECK(door.Width == 50.0f);
	CHECK(door.Steps == -7);
	CHECK(door.Locked);
	CHECK(door.Label == "\"Way out\"\n\xC3\xA4");
	CHECK(door.Hinge == glm::vec3(0.1f, -2.0f, 1e-7f));
	CHECK(door.Angle == 0.3f);
}

TEST_CASE_FIXTURE(ComponentFixture, "A rotation is in degrees in the text")
{
	auto& transform = Registry.emplace<Transform>(Entity);
	transform.SetRotationDegrees(glm::vec3(0.0f, -80.0f, 45.0f));

	const std::string text = ToJson(Registry, Entity);
	CHECK(text.find("-80.0") != std::string::npos);

	const entt::entity copy = Registry.create();
	REQUIRE(FromJson(text, Registry, copy));
	const glm::vec3 difference = Registry.get<Transform>(copy).Rotation - transform.Rotation;
	CHECK(glm::length(difference) < 1e-6f);
}

TEST_CASE_FIXTURE(ComponentFixture, "Wrong and missing entries keep their values")
{
	REQUIRE(FromJson(R"({
		"TestDoor": { "Width": "wide", "Steps": 1.5, "Locked": 1, "Label": 5, "Hinge": [1, 2], "Unknown": 1 },
		"PointLight": { "Range": 4 },
		"TestMark": 5, "Nothing": {}, "Instances": {} })", Registry, Entity));

	const auto& door = Registry.get<TestDoor>(Entity);
	CHECK(door.Width == 1.5f);
	CHECK(door.Steps == 3);
	CHECK_FALSE(door.Locked);
	CHECK(door.Label == "Exit");
	CHECK(door.Hinge == glm::vec3(0.0f));
	CHECK(Registry.get<PointLight>(Entity).Range == 4.0f);
	CHECK(Registry.get<PointLight>(Entity).Linear == 0.09f);
	CHECK_FALSE(Registry.any_of<TestMark, Instances>(Entity));

	for (const char* text : { "", "{ \"TestDoor\": ", "[]", "5" })
		CHECK_FALSE(FromJson(text, Registry, Entity));
}

TEST_CASE_FIXTURE(ComponentFixture, "Results of systems and unknown components are not in the text")
{
	const entt::entity parent = TestScene.Create("Parent");
	Registry.emplace<Transform>(parent);
	Registry.emplace<Transform>(Entity);
	Registry.emplace<TestStranger>(Entity);
	REQUIRE(TestScene.SetParent(Entity, parent));
	TestScene.SetEnabled(Entity, false);
	TestScene.UpdateWorldTransforms();

	const std::string text = ToJson(Registry, Entity);
	CHECK(text.find("\"Disabled\"") != std::string::npos);
	for (const char* name : { "Hierarchy", "WorldTransform", "Inactive", "TestStranger" })
		CHECK(text.find(name) == std::string::npos);
}

TEST_CASE_FIXTURE(ComponentFixture, "The first component with a name stays")
{
	const size_t count = ComponentRegistry::GetAll().size();
	ComponentRegistry::Register<TestStranger>("TestDoor").Field("Value", &TestStranger::Value);
	ComponentRegistry::Register<TestDoor>("Gate");

	CHECK(ComponentRegistry::GetAll().size() == count);
	CHECK(ComponentRegistry::Find("Gate") == nullptr);
	CHECK(ComponentRegistry::Find("TestDoor")->Fields.size() == 6);
}
```

**`TestDoor`** is a component that exists only in the tests, with one field for each simple type. The list belongs to the program and not to a test, so the fixture registers it only once.

**Angles are compared with a tolerance**, everything else exactly. A rotation goes from radians to degrees and back, and both steps round. We tried a million angles: about one in ten came back different, but never by more than 0.0000005 radians.

**Update `Tests/CMakeLists.txt`:**

```diff
     src/AssetsTests.cpp
     src/MaterialFileTests.cpp
     src/FileWatchTests.cpp
+    src/ComponentRegistryTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

---

## Step 7: Blink

Now the proof. We add a component that switches an object on and off, and count what we need for it.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 struct MainLight {};
 struct SmallLight {};

+// Switches an object off and on again (Chapter 58)
+struct Blink
+{
+	float Interval = 1.0f;  // Seconds
+	float Time = 0.0f;      // Since the last change
+};
+
 static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";

 class Sandbox : public VizEngine::Application
...
 		UpdateCamera(deltaTime);                       // Input
 		UpdateSpin(deltaTime * m_AnimationSpeed);      // Animation
 		UpdateHover(deltaTime * m_AnimationSpeed);
+		UpdateBlink(deltaTime * m_AnimationSpeed);
 		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes

 		// =========================================================================
...
 			.Field("Speed", &Hover::Speed, { 0.0f, 5.0f })
 			.Hidden("Time", &Hover::Time)
 			.Hidden("Offset", &Hover::Offset);  // Is already in the Transform, so both belong together
+		ComponentRegistry::Register<Blink>("Blink")
+			.Field("Interval", &Blink::Interval, { 0.5f, 5.0f })  // Faster flashing can be harmful
+			.Hidden("Time", &Blink::Time);
 		ComponentRegistry::Register<MainLight>("MainLight");
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
 	}
...
 		}
 	}

+	void UpdateBlink(float deltaTime)
+	{
+		for (auto [entity, blink] : m_Scene.GetRegistry().view<Blink>().each())
+		{
+			blink.Time += deltaTime;
+			if (blink.Time < blink.Interval) continue;
+
+			blink.Time = 0.0f;
+			m_Scene.SetEnabled(entity, !m_Scene.IsEnabled(entity));
+		}
+	}
+
 	// =========================================================================
 	// Helpers
 	// =========================================================================
```

A struct, a system, a call of the system, and a description. There is no code for the panel, for copies or for JSON, and all three work.

**`Blink` works on everything**, because `SetEnabled()` does. It does not need a `Transform`, so the sun can have it too.

**The slider starts at 0.5 seconds.** Light that flashes several times per second can cause seizures in people with photosensitive epilepsy. A slider with a limit is a small thing, and it keeps you from finding out by accident.

| On | Off |
|---|---|
| ![The lamp shines on the ground. The panel has a section Blink with the field Interval](../images/58-blink-on.png) | ![The same scene. The lamp and its light are gone, and the checkbox Active is empty](../images/58-blink-off.png) |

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

Open **Scene Objects** for all of these.

1. **All fields are there.** Select **Lamp**. The section **PointLight** has `Constant`, `Linear` and `Quadratic` now. Move `Quadratic` to 0, and the light of the lamp reaches the cube, the duck and the pyramid. Move it back to 0.5.
2. **Add a component.** Select **Lamp**, open **Add Component** and choose **Blink**. The lamp goes off after one second, and on again after another one:

   ![The list Add Component of the lamp: DirectionalLight, CameraLens, Spin, Blink and MainLight](../images/58-add.png)

3. **Remove it** while the lamp is off. It stays off, and you can switch it on with **Active**.
4. **Duplicate the lamp** in the middle of its movement. Both move up and down together. Remove **Hover** from the copy, and it goes to the height that it has without `Hover`.
5. **Another mesh.** Select **Cube**, click into the field **Mesh**, replace the text with `builtin/sphere` and press Enter. The brick cube is a brick ball now. Try `builtin/sfere`: the log has an error, and the ball stays.
6. **A light in the duck.** Select **Duck**, add **PointLight** and set `Diffuse` to 0, 20, 20. The light is inside the duck, near its lowest point, so you see it only where the surface faces it: under the head, and on the side of the cube.

---

## Limits of the Method

- **The registry knows the type of a value, not its meaning.** A file with `"NearPlane": 0` is loaded, and the picture is broken. The range of a field is only for the mouse.
- **There are no rules between components.** You can give a `MeshRenderer` to an entity that has no `Transform`, and nothing is drawn. A second `DirectionalLight` has no effect, because the renderer uses only one.
- **A name in a file is a promise.** If you rename `Interval`, old texts have an entry that nobody looks for, and the value goes back to its default.
- **Seven types.** Lists, enums and links to other entities cannot be fields yet.
- **Numbers in degrees are not perfect.** If you type 29.6, a file can later say 29.600002. No rotation moves further with each round, but it does not look nice.
- **Unknown components are lost.** If a text contains a component that this program has not registered, there is a warning, and it is not in the next text.
- **Values of materials** are still drawn by hand in the Sandbox.
- **The panel is generated, and it looks like it.** The old one could explain that a range of 0 is taken from the brightness. The new one has only the names.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `Nobody has registered the component ...` in the log | A new component has no `Register()` | Describe it in `RegisterComponents()` |
| A new field is not in the panel and not in copies as JSON | It has no `.Field()` | Add the line. A copy with `Duplicate()` has it anyway, because that copies the whole struct |
| `The component "..." is registered twice` | `Register()` runs for each new object or scene, or two components have the same name | Call it once, at the start |
| Compile error at `std::visit` | You have added a type to `FieldValue`, and a tool has no function for it | Add it to `FieldDrawer`, `FieldWriter` and `FieldReader` |
| Compile error in `ComponentBuilder::Field()` | The type of the field is not in `FieldValue` | Add the type, or leave the field out |
| The view jumps to the middle of the scene | You have removed the `Transform` or the `CameraLens` of the camera, so the default camera is used | Add it again |
| The parts of a model jump after you removed its `Transform` | Without a `Transform`, an entity cannot be a parent, so its children are detached (**Chapter 53**) | Add the `Transform` again and set the parents again |
| ImGui shows an error about two items with the same ID | Two entries of a list have the same label | Add `##` and something that is different |

---

## Milestone

**Chapter 58 Complete — Component Registry**

At this point, your engine has:

**A description of each component**, with its name and its fields, for the engine and for the application.

**An inspector that writes itself**, and can add and remove every component.

**`Scene::Duplicate()`**, for an object with everything below it.

**Entities as JSON**, and back.

**Eight more tests**, and `Blink`, a component that got all of this from one description.

---

## Exercises

1. **Ranges that count.** A file with `"NearPlane": 0` breaks the picture. Move numbers into the range of their field when they are loaded, and log a warning. A range where both ends are 0 has no limits. *Check:* write a test with a value that is too small, one that is too large, and one without limits. A test of this chapter now fails: decide whether the test or your change is wrong. Then load a `Scale` of -1, which mirrors an object, and decide what its range must be.
2. **New name, old files.** Let a field have a former name that is used if the current one is missing in the file. *Check:* write a test: rename a field, and load a text with the old name. The value arrives. The next text that you write has only the new name.

---

## What's Next

An entity can become a text. A scene is more than its entities: it also has a sky, and colors that somebody chose for it. These are still values in the renderer and in the Sandbox.

**Chapter 58b: Environment** makes components of them, so that the inspector, `Duplicate()` and JSON work with them too.

> **Next:** [Chapter 58b: Environment](58b_Environment.md)

> **Previous:** [Chapter 57: Hot Reload](57_HotReload.md)

> **Index:** [Table of Contents](INDEX.md)
