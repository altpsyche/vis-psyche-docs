\newpage

# Chapter 66: Behaviours

So far, our game logic is a list of systems. A system goes through all entities of a kind and does the same with each of them. In this chapter, one single entity gets logic of its own: a class with functions that the engine calls at the start, in each frame, and at the end. With it, we put a barrier across the street that you can open and close.

---

## Introduction

Open `street.scene` and fly down the road. It looks good, and nothing in it notices that you are there. Let us put a barrier across the road. It should do this:

- When you are near and press **F**, its arm goes up. Press again, and it comes down.
- At the start, the arm is where it belongs, without a movement.
- A red light says that the barrier works. If somebody switches the barrier off, the light goes out.

We can write that as a component and a system, as we did for `Spin` in **Chapter 51**. It looks like this:

```cpp
struct Barrier
{
	bool IsOpen = false;
	bool HasStarted = false;   // Has the arm been set?
	bool WasEnabled = false;   // To notice that it was switched on or off
	entt::entity Arm, Signal;
};

static void UpdateBarriers(Scene& scene, float step)
{
	for (auto [entity, barrier] : scene.GetRegistry().view<Barrier>().each())
	{
		if (!barrier.HasStarted) { /* set the arm */ barrier.HasStarted = true; }
		const bool isEnabled = /* the entity, and all its parents */;
		if (isEnabled != barrier.WasEnabled) { /* switch the light */ barrier.WasEnabled = isEnabled; }
		if (!isEnabled) continue;
		/* and only now, what a barrier does */
	}
}
```

There is a loop for one barrier. Two of the fields are not about barriers at all, they only remember what has happened already. The next object, a door or a switch, needs the same two fields and the same lines again. And one thing is missing: what if the barrier is deleted, and wants to do something at that moment?

**This chapter's solution**: a *behaviour*. It is a component that is a class with functions, such as `OnStart()` and `OnUpdate()`. The engine knows when something starts, is switched off, or goes, and calls the right function.

The idea to keep from this chapter: **a system is for many entities that do the same. A behaviour is for one entity with a story of its own.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **Behaviour** | The base class: seven functions, the field `Enabled`, and access to the entity and to others. |
| **ComponentRegistry** update | Finds out which functions a class has, and gives every behaviour the field `Enabled`. |
| **SceneRuntime** update | Starts behaviours, switches them on and off, and runs them before the systems. |
| **Scene** update | `IsActive()`, and removing that waits while a behaviour runs. |
| **Engine** update | Ends the behaviours before the application. |
| **Prefab** update | Behaviours of a copy end before its file changes them. |
| **SandboxApp.cpp** update | The class `Barrier`, and times of the behaviours in the section **Systems**. |
| **barrier.prefab**, **street.scene**, **input.json** | The barrier across the road, and the action `Interact`. |
| **BehaviourTests.cpp** | 23 tests. |

---

## Background

### A behaviour is a component

A class with functions could live in a list of its own, next to the registry. Many engines do it that way. But then this list needs its own inspector, its own part in the scene file, its own rules for prefabs and for **Duplicate**.

We have all of that already, for everything that is registered (**Chapter 58**). So a behaviour is a component that inherits from a class of the engine. The registry of EnTT keeps it, and files, prefabs, copies and the inspector work from the first minute.

This has a price: an entity can have only one component of each type. If a barrier needed two behaviours of the *same* class, the second one would go on a child entity. Two *different* classes on one entity are no problem.

### The seven functions

| Function | When | For |
|---|---|---|
| `OnStart()` | Once, before all others | Bring everything to its place |
| `OnEnable()` | After `OnStart()`, and each time it is switched on again | Lights and effects that say "I am on" |
| `OnFixedUpdate(step)` | In each fixed step (**Chapter 63b**) | Movement |
| `OnUpdate(deltaTime)` | Once per frame | Most other logic |
| `OnLateUpdate(deltaTime)` | Once per frame, after the world transforms | Reading what others have done |
| `OnDisable()` | When it is switched off, and before `OnDestroy()` if it was on | The other half of `OnEnable()` |
| `OnDestroy()` | Once, at the end | The other half of `OnStart()` |

You write only those that you need. Unity has the same seven, but calls four of them `Start`, `FixedUpdate`, `Update` and `LateUpdate`.

### Five states

To call the right function at the right time, the engine has to know what has already happened to each behaviour. So each one has a *state*:

| State | Comes from | Calls on the way | Gets updates |
|---|---|---|---|
| New | Added, loaded or copied | None | No |
| Starting | New | `OnStart()` | No |
| On | Starting or Off | `OnEnable()` | **Yes** |
| Off | On | `OnDisable()` | No |
| Ended | On or Off | `OnDisable()` if it was on, then `OnDestroy()` | No |

These are the two fields `HasStarted` and `WasEnabled` from the introduction, in a better form. And there is one more rule: a behaviour that ends while it is still New gets no call at all. Who has never started has nothing to clean up.

A behaviour is *active* if three things are true: its own field `Enabled` is set, its entity is not switched off, and none of the parents is. The first one is new. A broken barrier is still visible, but it does nothing.

### Two points of a frame

When does the engine look who is new, and who was switched on or off? Not all the time. There are two points in each frame:

```mermaid
flowchart TD
    A[<b>Point 1</b>: start, switch on, switch off] --> B[Fixed steps:<br/>OnFixedUpdate, then systems]
    B --> C[OnUpdate, then systems]
    C --> D[Hour of the day, prefabs]
    D --> E[<b>Point 2</b>: start, switch on, switch off]
    E --> F[World transforms]
    F --> G[OnLateUpdate, then systems]
    G --> H[Drawing]
    H --> A
```

**Point 1** is for everything that has come since the last frame: a new scene, or an object from a panel. It starts before its first fixed step.

**Point 2** is for what was made in this frame, for example by another behaviour. It comes after everything that can add an entity or move one, and before the world transforms. Imagine a barrier that is open in the scene file. `OnStart()` has to raise its arm. If that happened after the world transforms, you would see the arm closed for one frame. A single wrong picture is short, but it is a flash that you notice.

Between the two points, nothing changes its state. If you clear `Enabled` in `OnUpdate()`, the behaviour is still On until point 2. If you clear it for another barrier, that one still runs in this phase, no matter which of the two comes first.

### Why removing has to wait

A barrier that breaks removes itself. It is an ordinary line:

```cpp
void OnUpdate(float) override
{
	GetScene().Remove(GetEntity());
	m_Count++;
}
```

`Remove()` destroys the entity with all its components. One of them is the object whose function runs at this moment. When `Remove()` returns, `this` points to memory that belongs to nobody, and `m_Count++` writes into it. The worst thing about this error: it often seems to work. EnTT keeps the memory and gives it to the next component of this type. If one was added in between, a value changes in *another* barrier.

This is the door from **Chapter 65** again. There, `SwitchScene()` only wrote down a wish, and the engine fulfilled it when nobody was in a loop. We do the same here: while behaviours run, `Remove()` writes down which entity has to go. After the last one has returned, the engine removes it.

---

## Step 1: The Base Class

**Create `VizEngine/src/VizEngine/Core/Behaviour.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Behaviour.h
// Chapter 66: Behaviours — game logic for a single entity, with functions that the engine calls.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/Scene.h"
#include <entt/entity/registry.hpp>

namespace VizEngine
{
	enum class BehaviourState
	{
		New,       // Nothing has been called yet
		Starting,  // OnStart() runs
		On,        // The only state with updates
		Off,       // Its Enabled is false, or its entity or a parent is disabled
		Ended      // Nothing will be called any more
	};

	/**
	 * A component with functions. Inherit from it, register the class as every other component, and add it to an entity.
	 *
	 * The engine changes between on and off only at two points of a frame: before the fixed steps, and before the
	 * world transforms. While the game is stopped, it calls none of the functions, except for the last two
	 * if somebody removes a behaviour that has started.
	 *
	 * What has to survive saving and a change of the prefab file is a registered field. OnStart() sets up everything else.
	 *
	 * To remove something from inside a behaviour, use Scene::Remove() and Scene::RemoveBehaviour(). They wait until
	 * nobody runs any more. The registry does not wait, and neither do Scene::Clear(), LoadScene(), ApplyToPrefab()
	 * and RevertPrefab().
	 */
	class VizEngine_API Behaviour
	{
	public:
		// EnTT leaves a hole when it removes a component, and moves no other one. So "this" stays valid
		static constexpr bool in_place_delete = true;

		bool Enabled = true;

		Behaviour() = default;
		virtual ~Behaviour() = default;

		// A copy starts for itself
		Behaviour(const Behaviour& other) : Enabled(other.Enabled) {}
		Behaviour& operator=(const Behaviour&) = delete;

		// Write "override" behind your own versions, so that the compiler compares them with these
		virtual void OnStart() {}                 // Once, before everything else
		virtual void OnEnable() {}                // After OnStart(), and each time it is on again
		virtual void OnFixedUpdate(float) {}      // The time of a step (Chapter 63b)
		virtual void OnUpdate(float) {}           // The time of a frame, 0 in a pause
		virtual void OnLateUpdate(float) {}       // After the world transforms. What moves here is seen a frame later
		virtual void OnDisable() {}
		virtual void OnDestroy() {}               // Only if OnStart() has run

		// From OnStart() on
		Scene& GetScene() const { return *m_Scene; }
		entt::entity GetEntity() const { return m_Entity; }

		/** A component of this entity that is certainly there. */
		template <typename Component>
		Component& Get() const { return m_Scene->GetRegistry().get<Component>(m_Entity); }

		/**
		 * A component or another behaviour of any entity. nullptr if it has none, or if the entity is gone.
		 * Keep the entity and not this pointer.
		 */
		template <typename Component>
		Component* Find(entt::entity entity) const
		{
			entt::registry& registry = m_Scene->GetRegistry();
			return registry.valid(entity) ? registry.try_get<Component>(entity) : nullptr;
		}

		// For the engine

		BehaviourState GetState() const { return m_State; }
		void SwitchOn(Scene& scene, entt::entity entity);
		void SwitchOff();

		/**
		 * Call what is left to call.
		 * @param restart It is New again afterwards
		 * @return False if there was nothing to call
		 */
		bool End(bool restart = false);

	private:
		Scene* m_Scene = nullptr;
		entt::entity m_Entity = entt::null;
		BehaviourState m_State = BehaviourState::New;
	};
}
```

**`this` has to stay valid.** In **Chapter 51**, we saw what EnTT does when a component is removed: the last one moves into the gap. For a `Transform`, that is fine. But imagine three barriers. The third one runs, and in its function it removes `Barrier` from the first one. Now the third one *itself* moves, in the middle of its own function. With `in_place_delete`, EnTT leaves the gap open, and uses it for the next component that is added. Nobody moves. The price is small: whoever goes through the storage has to jump over the holes.

To be exact, EnTT would do this for our class anyway, because it cannot move a component without an assignment, and we have forbidden that. The line says openly what we rely on.

**The copy constructor takes only `Enabled`.** A class that inherits from this one copies its own fields as usual. But scene, entity and state belong to the original. A copy is New, and starts for itself. If we let the compiler write this constructor, the copy of a running barrier would claim that it has started already, and its `GetEntity()` would be the original.

**Assignment is forbidden.** `barrier = Barrier()` would replace all values of a running behaviour, and nobody would call `OnDestroy()`.

**`Get()` and `Find()`** are the two ways to other components. `Get<Transform>()` is for your own entity, if you are sure. `Find<Transform>(other)` is for all others, and it answers `nullptr` if there is nothing. Because a behaviour is a component, `Find<Barrier>(entity)` finds a behaviour too, and you can call its functions. **Keep the entity, not the pointer.** An entity can go in any frame, and `Find()` notices that.

**The functions are empty, not pure virtual.** So you write only those that you need. Write `override` behind them. If you write `OnUpdate()` and forget the `float`, the compiler then says so.

**Create `VizEngine/src/VizEngine/Core/Behaviour.cpp`:**

```cpp
#include "Behaviour.h"

#include <utility>

namespace VizEngine
{
	void Behaviour::SwitchOn(Scene& scene, entt::entity entity)
	{
		m_Scene = &scene;
		m_Entity = entity;
		if (m_State == BehaviourState::New)
		{
			m_State = BehaviourState::Starting;
			OnStart();
		}
		m_State = BehaviourState::On;
		OnEnable();
	}

	void Behaviour::SwitchOff()
	{
		m_State = BehaviourState::Off;
		OnDisable();
	}

	bool Behaviour::End(bool restart)
	{
		// First the state, so that nothing is called twice
		const BehaviourState before = std::exchange(m_State, BehaviourState::Ended);
		const bool hasStarted = before == BehaviourState::On || before == BehaviourState::Off;
		if (hasStarted)
		{
			if (before == BehaviourState::On) OnDisable();
			OnDestroy();
		}
		if (restart) m_State = BehaviourState::New;
		return hasStarted;
	}
}
```

These three functions are the arrows between the states, and nothing else changes a state. `SwitchOn()` is for New and for Off. Only for New, `OnStart()` comes first.

In `End()`, `std::exchange` sets the new state and gives us the old one, *before* the calls. Somebody can ask twice: `OnDestroy()` might remove its own entity again. The second time, the state is Ended already, and nothing happens. With `restart`, the behaviour is New afterwards. We need that in Step 5.

Is a behaviour active? For the entity and its parents, the scene has to answer:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 60: Prefabs — GetPrefabRoot, and Duplicate copies the link.
 // Chapter 60b: Editing Prefabs — the same for copies inside of copies.
 // Chapter 63b: Fixed Time Step — smooth motion between two fixed steps.
+// Chapter 66: Behaviours — IsActive, and removing while a behaviour runs.

 #pragma once

...
         void SetEnabled(entt::entity entity, bool enabled);
         bool IsEnabled(entt::entity entity) const { return !m_Registry.all_of<Disabled>(entity); }

+        // Neither the entity nor a parent is switched off. Unlike Inactive, it is never one frame old (Chapter 66)
+        bool IsActive(entt::entity entity) const;
+
         // Put an entity below another one, or detach it with entt::null (Chapter 53).
         // From then on its Transform is relative to the parent. Both need a Transform.
         // keepWorld true: the entity stays where it is, and its Transform changes.
```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
             m_Registry.destroy(each);
     }

+    bool Scene::IsActive(entt::entity entity) const
+    {
+        for (; entity != entt::null; entity = GetParent(entity))
+        {
+            if (!IsEnabled(entity)) return false;
+        }
+        return true;
+    }
+
     void Scene::SetEnabled(entt::entity entity, bool enabled)
     {
         // Both calls are fine if the entity is already in that state. emplace() would not be
```

We have a component for this question already, `Inactive` from **Chapter 53**. But it is a *result*. `UpdateWorldTransforms()` calculates it once per frame, after our second point. In the first frame of a scene, it does not exist at all. So a barrier below a disabled parent would start, and go off one frame later. `IsActive()` walks up to the root and looks at how things are now.

Add the files to the build:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/MaterialFile.cpp
     src/VizEngine/Core/FileWatch.cpp
     src/VizEngine/Core/ComponentRegistry.cpp
+    src/VizEngine/Core/Behaviour.cpp
     src/VizEngine/Core/ComponentFile.cpp
     src/VizEngine/Core/UUID.cpp
     src/VizEngine/Core/SceneFile.cpp
...
     src/VizEngine/Core/MaterialFile.h
     src/VizEngine/Core/FileWatch.h
     src/VizEngine/Core/ComponentRegistry.h
+    src/VizEngine/Core/Behaviour.h
     src/VizEngine/Core/ComponentFile.h
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Transform.h"
 #include "VizEngine/Core/Components.h"
 #include "VizEngine/Core/ComponentRegistry.h"
+#include "VizEngine/Core/Behaviour.h"
 #include "VizEngine/Core/ComponentFile.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneFile.h"
```

You can compile after this step, and after each of the next ones.

---

## Step 2: Registering a Behaviour

An application will write what it always writes:

```cpp
ComponentRegistry::Register<Barrier>("Barrier")
	.Field("Range", &Barrier::Range);
```

`Register<Barrier>()` knows the class, and this is the only place where anybody does. Later, the engine has a list of `ComponentType` objects, and none of them can say what a `Barrier` is. So everything that depends on the class has to be found out here.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 // Chapter 58b: Environment — fields for a sky, a color and a choice from a list.
 // Chapter 59: Scene Files — a field that points to another entity.
 // Chapter 65: Scene Runtime — a function for removed components.
+// Chapter 66: Behaviours — which functions a class has, and the field Enabled.

 #pragma once

 #include "VizEngine/Core.h"
+#include "VizEngine/Core/Behaviour.h"
 #include "glm.hpp"
 #include <entt/core/type_info.hpp>
 #include <entt/entity/registry.hpp>
...
 #include <memory>
 #include <string>
 #include <type_traits>
+#include <utility>
 #include <variant>
 #include <vector>

...
 		// The registries can be the same one, or those of two scenes
 		void (*Copy)(const entt::registry& from, entt::entity source, entt::registry& to, entt::entity target) = nullptr;
 		void (*ConnectHook)(entt::registry& registry) = nullptr;  // Only with OnRemoved() (Chapter 65)
+
+		// Only for a class that inherits from Behaviour (Chapter 66)
+		Behaviour* (*FindBehaviour)(entt::registry& registry, entt::entity entity) = nullptr;  // nullptr if there is none, or if the entity is gone
+		bool HasFixedUpdate = false;  // The engine does not visit a class for a function that it does not have
+		bool HasUpdate = false;
+		bool HasLateUpdate = false;
+		std::string Stage;            // Its name in the CPUTimer
 	};

 	/**
```

`FindBehaviour` is the bridge. It gets an entity, and returns the `Barrier` on it as a `Behaviour*`. For an ordinary component, it is `nullptr`, and this is also how the engine sees whether a type is a behaviour.

We have a function `Find` that returns a `void*`. Why not cast that? A class can inherit from two classes. Then the part of `Behaviour` is somewhere in the middle of the object, at another address. Only the compiler knows the distance, and only if it knows both types. From a `void*`, it does not.

### Which functions does a class have?

Think of 10000 coins that wait until the player takes them, and have no `OnUpdate()`. Calling an empty function 10000 times in each frame would be a waste. We want to know in advance that there is nothing to call.

The compiler knows it. `&Barrier::OnUpdate` is the address of a function in a class, and its *type* contains the name of the class it comes from. If `Barrier` has its own version, the type is "function of `Barrier`". If not, the name leads to the inherited one, and the type is "function of `Behaviour`". So we compare two types:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 		ComponentType& m_Type;
 	};

+	// Compares &Class::OnUpdate with the function of Behaviour. They are the same if the class has none of its own.
+	// A private function has no address here, so it counts as its own (Chapter 66)
+#define VP_HAS_OWN(Class, Function) \
+	(!requires { requires std::is_same_v<decltype(&Class::Function), decltype(&Behaviour::Function)>; })
+
+	// OnUpdate() without a float would only hide the function of Behaviour, and nobody would call it
+#define VP_CHECK_SIGNATURE(Class, Function, Parameter) \
+	static_assert(!requires { &Class::Function; } \
+		|| requires { requires std::is_convertible_v<decltype(&Class::Function), void (Class::*)(Parameter)>; }, \
+		"This function of a behaviour has to be: void " #Function "(" #Parameter ")")
+
+	// What Register() finds out about a behaviour (Chapter 66)
+	template <typename Class>
+	void DescribeBehaviour(ComponentType& type)
+	{
+		VP_CHECK_SIGNATURE(Class, OnStart, );
+		VP_CHECK_SIGNATURE(Class, OnEnable, );
+		VP_CHECK_SIGNATURE(Class, OnFixedUpdate, float);
+		VP_CHECK_SIGNATURE(Class, OnUpdate, float);
+		VP_CHECK_SIGNATURE(Class, OnLateUpdate, float);
+		VP_CHECK_SIGNATURE(Class, OnDisable, );
+		VP_CHECK_SIGNATURE(Class, OnDestroy, );
+		type.HasFixedUpdate = VP_HAS_OWN(Class, OnFixedUpdate);
+		type.HasUpdate = VP_HAS_OWN(Class, OnUpdate);
+		type.HasLateUpdate = VP_HAS_OWN(Class, OnLateUpdate);
+		type.Stage = "Behaviour: " + type.Name;
+
+		type.FindBehaviour = [](entt::registry& registry, entt::entity entity) -> Behaviour*
+		{
+			return registry.valid(entity) ? registry.try_get<Class>(entity) : nullptr;
+		};
+
+		type.Remove = Scene::RemoveNow<Class>;
+
+		// For somebody who goes straight to the registry. Other components of the entity can be gone then
+		type.ConnectHook = [](entt::registry& registry)
+		{
+			registry.on_destroy<Class>().template connect<&Scene::EndNow<Class>>();
+		};
+	}
+#undef VP_HAS_OWN
+#undef VP_CHECK_SIGNATURE
+
+	// Add a component, or put a new one in the place of the old one. A behaviour ends before (Chapter 66)
+	template <typename Component, typename... Values>
+	void Replace(entt::registry& registry, entt::entity entity, Values&&... values)
+	{
+		if constexpr (std::is_base_of_v<Behaviour, Component>)
+		{
+			Scene::RemoveNow<Component>(registry, entity);
+			registry.emplace<Component>(entity, std::forward<Values>(values)...);
+		}
+		else
+			registry.emplace_or_replace<Component>(entity, std::forward<Values>(values)...);
+	}
+
 	/**
 	 * All types of components that the program knows, those of the engine and those of the application.
 	 * Whoever wants to show, copy or save any component goes through this list.
```

These are the two macros. We need macros here because a template cannot take the *name* of a function, and we want to ask the same questions for several of them.

**`VP_HAS_OWN`** asks the question from above. `requires { ... }` means "does this compile, and is it true?". Read it as: "it is *not* so that both types are the same". Why so complicated? A function of your own can be `private`. Then we may not take its address, the condition does not compile, and the answer is "not the same". That is correct: all functions in `Behaviour` are public, so a private one is certainly not from there.

**`VP_CHECK_SIGNATURE`** finds a typing error that is hard to see. C++ allows this:

```cpp
class Door : public Behaviour
{
public:
	void OnUpdate() {}  // No float, and no override
};
```

It is a new function that happens to have the same name. The engine calls the one with a `float`, which is empty, and nothing happens. With the check, the compiler stops at `Register<Door>()`:

```
error: static assertion failed: This function of a behaviour has to be: void OnUpdate(float)
```

The empty place in `VP_CHECK_SIGNATURE(Class, OnStart, )` is right: there is no parameter. For a private function, the check can see nothing. There, only `override` helps, so write it always.

Both macros are deleted at the end with `#undef`. Whoever includes this header should not see them.

**`Stage`** is the name for the timer. As for systems, it has a prefix, so that it cannot meet a stage of the engine.

**`Remove`** and **`ConnectHook`** make sure that a behaviour never goes without its last calls. `Remove` is what the button in the inspector uses. The hook is for code that uses the registry directly, such as `registry.destroy(entity)`. We built this for `Hover` in **Chapter 65**. There can be only one hook per type, and behaviours need it for themselves:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 		template <void (*Function)(entt::registry&, entt::entity)>
 		ComponentBuilder& OnRemoved()
 		{
+			static_assert(!std::is_base_of_v<Behaviour, Component>, "A behaviour has OnDestroy() for this");
 			m_Type.ConnectHook = [](entt::registry& registry)
 			{
 				registry.on_destroy<Component>().template connect<Function>();
```

You do not lose anything: `OnDestroy()` is the same thing in a better place.

**`Replace()`** is for "add a new one, or replace the old one". For ordinary components, `emplace_or_replace()` assigns the new value. For behaviours, assignment is forbidden, so this line would not even compile. The old one ends and goes, and the new one is New. `if constexpr` is important: the compiler throws the other branch away, so it does not have to compile.

Now `Register()` uses all this:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 				else
 					return registry.try_get<Component>(entity);
 			};
-			type.Add = [](entt::registry& registry, entt::entity entity) { registry.emplace_or_replace<Component>(entity); };
+			type.Add = [](entt::registry& registry, entt::entity entity) { Replace<Component>(registry, entity); };
 			type.Remove = [](entt::registry& registry, entt::entity entity) { registry.remove<Component>(entity); };
 			type.Copy = [](const entt::registry& from, entt::entity source, entt::registry& to, entt::entity target)
 			{
...
 				{
 					// A copy first: the storage that the source is in can grow
 					Component copy = from.get<Component>(source);
-					to.emplace_or_replace<Component>(target, std::move(copy));
+					Replace<Component>(to, target, std::move(copy));
 				}
 			};
-			return ComponentBuilder<Component>(AddType(std::move(type)));
+			if constexpr (std::is_base_of_v<Behaviour, Component>)
+			{
+				// Chapter 66
+				static_assert(std::is_convertible_v<Component*, Behaviour*>, "A behaviour has to inherit in public: class Door : public Behaviour");
+				DescribeBehaviour<Component>(type);
+				return ComponentBuilder<Component>(AddType(std::move(type))).Field("Enabled", &Behaviour::Enabled);
+			}
+			else
+				return ComponentBuilder<Component>(AddType(std::move(type)));
 		}

 		/**
```

`Enabled` becomes the first field of every behaviour, without a line in the application. So you can switch it in the inspector, and it is in the scene file.

If you forget the word `public` in `class Door : public Behaviour`, the inheritance is private, and nobody outside may use a `Door` as a `Behaviour`. The error would come from the middle of EnTT, so the check gives a readable one first.

One line above does not compile yet: `.Field("Enabled", &Behaviour::Enabled)`. The builder is for `Barrier`, and wants a member of `Barrier`. This one is a member of its base class:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 	public:
 		explicit ComponentBuilder(ComponentType& type) : m_Type(type) {}

-		template <typename Value>
-		ComponentBuilder& Field(const std::string& name, Value Component::* member, const FieldRange& range = {})
+		// The member can belong to a class that Component inherits from (Chapter 66)
+		template <typename Value, typename Owner>
+		ComponentBuilder& Field(const std::string& name, Value Owner::* member, const FieldRange& range = {})
 		{
 			// The compiler knows the type here. Later there is only a void*
 			auto get = [member](void* component) { return FieldValue(&(static_cast<Component*>(component)->*member)); };
...
 		}

 		// State that only a system changes. A copy without it would be wrong
-		template <typename Value>
-		ComponentBuilder& Hidden(const std::string& name, Value Component::* member)
+		template <typename Value, typename Owner>
+		ComponentBuilder& Hidden(const std::string& name, Value Owner::* member)
 		{
 			Field(name, member);
 			m_Type.Fields.back().Hidden = true;
```

`Owner` is the class that the member belongs to. The compiler finds it out by itself. This is also useful for your own classes: if `SlidingDoor` inherits from `Door`, it can register the fields of `Door`.

The last piece is in the scene, because it is needed there again in Step 4:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
         // WorldTransform belongs to the last picture (public since Chapter 63b)
         glm::mat4 ComputeWorldMatrix(entt::entity entity) const;

+        // =========================================================================
+        // Behaviours, for the engine (Chapter 66)
+        // =========================================================================
+
+        template <typename Class>
+        static void EndNow(entt::registry& registry, entt::entity entity) { registry.get<Class>(entity).End(); }
+
+        template <typename Class>
+        static void RemoveNow(entt::registry& registry, entt::entity entity)
+        {
+            if (!registry.all_of<Class>(entity)) return;
+            EndNow<Class>(registry, entity);
+            registry.remove<Class>(entity);
+        }
+
     private:
         // The entity and everything below it. Parents come before their children
         std::vector<entt::entity> GetBranch(entt::entity entity) const;
```

`RemoveNow()` first ends the behaviour and then removes it. When it is removed, the hook calls `EndNow()` once more. The state is Ended by then, so nothing is called twice.

---

## Step 3: The Runtime Calls the Functions

The runtime gets two new functions, a public one for the two points and a private one for the phases:

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.h`:**

```diff
 // VizEngine/src/VizEngine/Core/SceneRuntime.h
 // Chapter 65: Scene Runtime — the active scene, and the systems that run in each frame.
+// Chapter 66: Behaviours — starts them, and runs them before the systems.

 #pragma once

...
 		/** @return True if there is a new scene now */
 		bool LoadWantedScene();

+		/**
+		 * Start the behaviours that are new, and switch those on or off whose Enabled or entity has changed (Chapter 66).
+		 * One of the two points of a frame is before the fixed steps, the other one is in Update().
+		 */
+		void SwitchBehaviours(CPUTimer* timer = nullptr);
+
+		/** First the behaviours, then the systems. */
 		void RunSystems(Phase phase, float deltaTime, CPUTimer* timer = nullptr);

 		/** Everything between the input and the picture, except for the fixed steps. */
...
 		void Clear();

 	private:
+		void RunBehaviours(Phase phase, float deltaTime, CPUTimer* timer);
+
 		Scene m_Scene;
 		std::string m_ScenePath;
 		std::string m_WantedPath;
```

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.cpp`:**

```diff
 // VizEngine/src/VizEngine/Core/SceneRuntime.cpp

 #include "SceneRuntime.h"
+#include "Behaviour.h"
 #include "CPUTimer.h"
+#include "ComponentRegistry.h"
 #include "Paths.h"
 #include "Prefab.h"
 #include "SceneFile.h"
...
 		m_Systems.push_back({ name, phase, std::move(run), whenStopped, "System: " + name });
 	}

+	// Calls the function for all behaviours of one class (Chapter 66)
+	template <typename Function>
+	static void ForEachBehaviour(Scene& scene, const ComponentType& type, CPUTimer* timer, Function function)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const auto* storage = registry.storage(type.ID);
+		if (!storage || storage->empty()) return;
+
+		// The function can add others of this class, so first a list. It also contains the holes of EnTT
+		CPUTimer::Scope scope(timer, type.Stage.c_str());
+		const std::vector<entt::entity> entities(storage->begin(), storage->end());
+		for (entt::entity entity : entities)
+		{
+			if (Behaviour* behaviour = type.FindBehaviour(registry, entity)) function(*behaviour, entity);
+		}
+	}
+
+	void SceneRuntime::SwitchBehaviours(CPUTimer* timer)
+	{
+		if (!m_IsRunning) return;
+
+		for (const ComponentType& type : ComponentRegistry::GetAll())
+		{
+			if (!type.FindBehaviour) continue;
+			ForEachBehaviour(m_Scene, type, timer, [this](Behaviour& behaviour, entt::entity entity)
+			{
+				const bool isOn = behaviour.GetState() == BehaviourState::On;
+				if (isOn == (behaviour.Enabled && m_Scene.IsActive(entity))) return;
+				if (isOn)
+					behaviour.SwitchOff();
+				else
+					behaviour.SwitchOn(m_Scene, entity);
+			});
+		}
+	}
+
+	void SceneRuntime::RunBehaviours(Phase phase, float deltaTime, CPUTimer* timer)
+	{
+		for (const ComponentType& type : ComponentRegistry::GetAll())
+		{
+			const bool hasFunction = phase == Phase::FixedStep ? type.HasFixedUpdate
+				: phase == Phase::Update ? type.HasUpdate : type.HasLateUpdate;
+			if (!hasFunction) continue;
+
+			ForEachBehaviour(m_Scene, type, timer, [phase, deltaTime](Behaviour& behaviour, entt::entity)
+			{
+				if (behaviour.GetState() != BehaviourState::On) return;
+				if (phase == Phase::FixedStep) behaviour.OnFixedUpdate(deltaTime);
+				else if (phase == Phase::Update) behaviour.OnUpdate(deltaTime);
+				else behaviour.OnLateUpdate(deltaTime);
+			});
+		}
+	}
+
 	void SceneRuntime::RunSystems(Phase phase, float deltaTime, CPUTimer* timer)
 	{
+		if (m_IsRunning)
+			RunBehaviours(phase, deltaTime, timer);  // Chapter 66
+
 		for (const System& system : m_Systems)
 		{
 			if (system.When != phase || !system.Enabled || !(m_IsRunning || system.WhenStopped)) continue;
...

 		// Who changes a Transform comes before who reads the result
 		UpdatePrefabs(m_Scene);  // Chapter 60b
+		SwitchBehaviours(timer);  // After both, so that nobody is seen before OnStart() (Chapter 66)
 		m_Scene.UpdateWorldTransforms(m_SmoothMotion ? stepFraction : 1.0f);
 		RunSystems(Phase::LateUpdate, deltaTime, timer);
 	}
```

**`ForEachBehaviour()` makes a list first.** A function can add new behaviours of the same class, and then the storage grows while we go through it. The list stays as it was. `registry.storage(type.ID)` is the storage of a type of which we only know the ID.

The list also has the holes, and an entry in it can become wrong during the loop. So `FindBehaviour()` asks again for each one, directly before the call. This is why it checks `valid()`.

**`SwitchBehaviours()` compares** what is with what should be. If a behaviour is On and should be, or is not and should not be, there is nothing to do.

**`RunBehaviours()`** uses the answers of the compiler. A class without the function is left out completely, not even its storage is touched. Only the state On gets a call.

**The order of the classes** is the order in which they were registered. Inside one class, there is *no* order that you can rely on, because EnTT fills the holes with new ones. If it matters who comes first, ask the other one with `Find()`, or put the work into different phases.

**Behaviours come before the systems.** In a fixed step, a behaviour decides something, for example that an object gets faster. A system then moves everything. This way round, the decision counts in the same step.

While the game is stopped, no behaviour runs, starts or is switched. There is no `RunWhenStopped` for them, because they are the game. In a pause (**Chapter 63**), `OnUpdate()` and `OnLateUpdate()` run with a time of 0, as the systems do, and there are no fixed steps.

The second point is in `Update()` now, before the world transforms. The first one is in the engine:

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 64: Input Actions — owns the actions.
 // Chapter 65: Scene Runtime — owns the active scene and runs its systems.
 // Chapter 65b: The Engine Draws — owns the renderer of the window and draws the active scene.
+// Chapter 66: Behaviours — starts them before the fixed steps, and ends them before the application.

 #pragma once

```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff

 				// None, one or several, so that they keep up with the time of the game (Chapter 63b)
 				m_CPUTimer.Begin("Fixed steps");
+				m_SceneRuntime.SwitchBehaviours(&m_CPUTimer);  // Chapter 66
 				while (m_Clock.TakeStep())
 				{
 					DebugDraw::BeginStep();
```

It is not inside of the `while` loop. A frame can have no fixed step at all, or several, and the look at all behaviours costs time.

### What moves belongs before `OnLateUpdate()`

`OnLateUpdate()` comes after the world transforms, like the phase `LateUpdate`. If you change a `Transform` there, everybody sees it one frame later. So change a `Transform` in `OnFixedUpdate()` or `OnUpdate()`. What is `OnLateUpdate()` good for? To read results. This one draws an arrow to a target, and both ends are where you see them in this picture:

```cpp
void OnLateUpdate(float) override
{
	if (const auto* target = Find<WorldTransform>(Target))
		DebugDraw::Arrow(Get<WorldTransform>().GetPosition(), target->GetPosition(), glm::vec4(1.0f, 0.0f, 0.0f, 1.0f));
}
```

Our barrier does not need it. We show it here so that you know when to use it.

---

## Step 4: Removing While They Run

Now the list for what has to wait. First the public part:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 #include "Model.h"
 #include "Transform.h"
 #include <entt/entity/registry.hpp>
+#include <deque>
 #include <memory>
 #include <string>
 #include <vector>
...
         // of it becomes an entity of the scene (Chapter 60). Returns entt::null if the entity is already gone
         entt::entity Duplicate(entt::entity entity);

-        // Remove an entity and everything below it (Chapter 53). Does nothing if it is already gone
-        void Remove(entt::entity entity);
+        // Remove an entity and everything below it (Chapter 53). Does nothing if it is already gone.
+        // Its behaviours end first, while everything is still there. Called from inside a behaviour,
+        // the entity stays until no behaviour runs any more (Chapter 66)
+        void Remove(entt::entity entity) { RemoveLater({ entity }); }
+
+        // The same for a single behaviour, such as RemoveBehaviour<Door>(entity) (Chapter 66)
+        template <typename Class>
+        void RemoveBehaviour(entt::entity entity) { RemoveLater({ entity, RemoveNow<Class> }); }
+
         void Clear();

         // Switch an entity on or off by removing or adding Disabled (Chapter 52)
...
         // Behaviours, for the engine (Chapter 66)
         // =========================================================================

+        // As long as one of these exists, nothing is removed, only noted
+        class HoldRemovals
+        {
+        public:
+            explicit HoldRemovals(Scene& scene) : m_Scene(scene) { m_Scene.m_Holds++; }
+            ~HoldRemovals() { m_Scene.m_Holds--; }
+
+            HoldRemovals(const HoldRemovals&) = delete;
+            HoldRemovals& operator=(const HoldRemovals&) = delete;
+
+        private:
+            Scene& m_Scene;
+        };
+
+        // Remove what behaviours have asked for
+        void RemoveWaiting();
+
+        // End the behaviours of these entities, or of all. An exception comes out only after the last one.
+        // restart true: they start again at the next possible point.
+        // Returns false if there was nothing to end
+        bool EndBehaviours(const std::vector<entt::entity>& entities, bool restart = false);
+        void EndBehaviours();
+
         template <typename Class>
         static void EndNow(entt::registry& registry, entt::entity entity) { registry.get<Class>(entity).End(); }

...
         }

     private:
+        struct Removal
+        {
+            entt::entity Entity;
+            void (*Remove)(entt::registry& registry, entt::entity entity) = nullptr;  // nullptr: the whole entity
+        };
+        void RemoveLater(const Removal& removal);
+
         // The entity and everything below it. Parents come before their children
         std::vector<entt::entity> GetBranch(entt::entity entity) const;

         entt::registry m_Registry;
         entt::entity m_ActiveCamera = entt::null;
         uint64_t m_NextOrder = 0;
+        std::deque<Removal> m_Waiting;
+        int m_Holds = 0;
     };

 }  // namespace VizEngine
```

**`HoldRemovals`** is an object that does its work by existing. The constructor counts up, the destructor counts down. As long as the number is not 0, nothing is removed. The destructor also runs when a function throws an exception, so the count is always right again. A simple `bool` would not be enough: `OnDestroy()` can end another behaviour, and then two of these objects exist at the same time.

**`Remove()` has changed its meaning**, but only a little. Outside of behaviours, the entity is gone when the function returns, as before. Inside, it is still there until the phase is over. So the rest of your function can use it, and all others that run in this phase see it too.

**`RemoveBehaviour<Door>(entity)`** is new. It takes only the behaviour away, and the entity stays. The list has to remember what to remove, and it cannot remember a *type*. But `RemoveNow<Door>` is a function, and we can remember its address.

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 // VizEngine/src/VizEngine/Core/Scene.cpp

 #include "Scene.h"
+#include "Behaviour.h"
 #include "ComponentRegistry.h"
 #include "JsonFiles.h"
 #include "Prefab.h"
 #include "gtc/quaternion.hpp"
 #include <algorithm>
 #include <cmath>
+#include <exception>
 #include <map>
 #include <utility>

...
         return copies[entity];
     }

-    void Scene::Remove(entt::entity entity)
+    // =========================================================================
+    // Removing (Chapter 66)
+    // =========================================================================
+
+    void Scene::RemoveLater(const Removal& removal)
+    {
+        m_Waiting.push_back(removal);
+        RemoveWaiting();
+    }
+
+    void Scene::RemoveWaiting()
     {
-        if (!m_Registry.valid(entity)) return;
+        // OnDestroy() can add to the list, so not a loop over it
+        while (m_Holds == 0 && !m_Waiting.empty())
+        {
+            const Removal next = m_Waiting.front();
+            m_Waiting.pop_front();
+            if (!m_Registry.valid(next.Entity)) continue;

-        for (entt::entity each : GetBranch(entity))
-            m_Registry.destroy(each);
+            if (next.Remove)
+            {
+                next.Remove(m_Registry, next.Entity);
+                continue;
+            }
+            // OnDestroy() can also put another entity into the branch
+            while (EndBehaviours(GetBranch(next.Entity))) {}
+            for (entt::entity each : GetBranch(next.Entity))
+                m_Registry.destroy(each);
+        }
+    }
+
+    bool Scene::EndBehaviours(const std::vector<entt::entity>& entities, bool restart)
+    {
+        bool hasEnded = false;
+        std::exception_ptr error;
+        for (entt::entity entity : entities)
+        {
+            for (const ComponentType& type : ComponentRegistry::GetAll())
+            {
+                Behaviour* behaviour = type.FindBehaviour ? type.FindBehaviour(m_Registry, entity) : nullptr;
+                if (!behaviour) continue;
+                try
+                {
+                    hasEnded |= behaviour->End(restart);
+                }
+                catch (...)
+                {
+                    if (!error) error = std::current_exception();  // The others have to end too
+                }
+            }
+        }
+        if (error) std::rethrow_exception(error);
+        return hasEnded;
+    }
+
+    void Scene::EndBehaviours()
+    {
+        const auto all = m_Registry.view<entt::entity>();
+        EndBehaviours({ all.begin(), all.end() });
     }

     bool Scene::IsActive(entt::entity entity) const
...

     void Scene::Clear()
     {
+        EndBehaviours();  // While everything is still there (Chapter 66)
+        m_Waiting.clear();
+
         // Not m_Registry = {}: a new registry would count from the start, and old handles would seem valid again
         m_Registry.clear();
         m_ActiveCamera = entt::null;
```

**Everything goes through the list**, also a call from outside. Then it waits for no time at all. This makes a chain harmless: if `OnDestroy()` of one crate removes the next crate, and this goes on for a thousand crates, they stand in a queue. Without the list, each call would be inside of the one before.

**First all behaviours of the branch end, then the entities go.** Why not let `destroy()` call the hook? Because the components of an entity go one after the other. When it is the turn of our behaviour, its `Name` or its `PointLight` may be gone. Here, `OnDestroy()` finds everything in its place: its components, its children and its parent.

**The branch is calculated twice**, because `OnDestroy()` may do what it likes. It can put another entity below this one, even one with a behaviour that runs. So we repeat until nobody is left who has to end. Those that have ended do not count again, so the loop comes to an end.

**`EndBehaviours()` does not stop at an exception.** If one of ten barriers has an error in its `OnDestroy()`, the other nine still have a right to theirs. It keeps the first error, and throws it when all are done.

**`Clear()`** ends everybody before the first component is deleted. So when you load another scene, a behaviour can still see the whole old one.

In the base class, the last calls hold too:

**Update `VizEngine/src/VizEngine/Core/Behaviour.cpp`:**

```diff
 		const bool hasStarted = before == BehaviourState::On || before == BehaviourState::Off;
 		if (hasStarted)
 		{
+			const Scene::HoldRemovals hold(*m_Scene);
 			if (before == BehaviourState::On) OnDisable();
 			OnDestroy();
 		}
```

And the runtime holds while it calls the others. In `SwitchBehaviours()`, the loop gets a block of its own, because `hold` has to be gone before `RemoveWaiting()`:

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.cpp`:**

```diff
 	void SceneRuntime::SwitchBehaviours(CPUTimer* timer)
 	{
 		if (!m_IsRunning) return;
-
-		for (const ComponentType& type : ComponentRegistry::GetAll())
 		{
-			if (!type.FindBehaviour) continue;
-			ForEachBehaviour(m_Scene, type, timer, [this](Behaviour& behaviour, entt::entity entity)
+			const Scene::HoldRemovals hold(m_Scene);
+			for (const ComponentType& type : ComponentRegistry::GetAll())
 			{
-				const bool isOn = behaviour.GetState() == BehaviourState::On;
-				if (isOn == (behaviour.Enabled && m_Scene.IsActive(entity))) return;
-				if (isOn)
-					behaviour.SwitchOff();
-				else
-					behaviour.SwitchOn(m_Scene, entity);
-			});
+				if (!type.FindBehaviour) continue;
+				ForEachBehaviour(m_Scene, type, timer, [this](Behaviour& behaviour, entt::entity entity)
+				{
+					const bool isOn = behaviour.GetState() == BehaviourState::On;
+					if (isOn == (behaviour.Enabled && m_Scene.IsActive(entity))) return;
+					if (isOn)
+						behaviour.SwitchOff();
+					else
+						behaviour.SwitchOn(m_Scene, entity);
+				});
+			}
 		}
+		m_Scene.RemoveWaiting();
 	}

 	void SceneRuntime::RunBehaviours(Phase phase, float deltaTime, CPUTimer* timer)
 	{
+		const Scene::HoldRemovals hold(m_Scene);
 		for (const ComponentType& type : ComponentRegistry::GetAll())
 		{
 			const bool hasFunction = phase == Phase::FixedStep ? type.HasFixedUpdate
...
 	{
 		if (m_IsRunning)
 			RunBehaviours(phase, deltaTime, timer);  // Chapter 66
+		m_Scene.RemoveWaiting();

 		for (const System& system : m_Systems)
 		{
```

Most of the first part has only moved to the right. New are the two lines with `hold`, and the two with `RemoveWaiting()`.

`RunBehaviours()` needs no call at its end, because `RunSystems()` does it directly afterwards. It does it also while the game is stopped. Then no behaviour runs, but you can still delete one in a panel. If it has started before, it gets its `OnDisable()` and `OnDestroy()` even now, and they can ask for more.

### The end of the program

At the end, all behaviours have to end too, and they may use the application. So their turn is before `app->OnDestroy()`. An error in one of them must not keep the rest from cleaning up, so this needs a `try` block of its own. We have one for the application already, and now we need the same one twice:

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		}

 		// Application cleanup: runs once, after a normal exit and after an exception.
-		// It has its own try block, because Shutdown() must run even if OnDestroy() throws
-		if (appCreated)
+		// Each part has its own try block, because Shutdown() must run even if OnDestroy() throws
+		const auto cleanUp = [&success](const char* name, const auto& function)
 		{
 			try
 			{
-				app->OnDestroy();
+				function();
 			}
 			catch (const std::exception& e)
 			{
-				VP_CORE_ERROR("Exception in OnDestroy: {}", e.what());
+				VP_CORE_ERROR("Exception in {}: {}", name, e.what());
 				success = false;
 			}
 			catch (...)
 			{
-				VP_CORE_ERROR("Unknown exception in OnDestroy");
+				VP_CORE_ERROR("Unknown exception in {}", name);
 				success = false;
 			}
+		};
+		if (appCreated)
+		{
+			// The behaviours first, because they can use the application (Chapter 66)
+			cleanUp("OnDestroy of a behaviour", [&] { m_SceneRuntime.GetScene().EndBehaviours(); });
+			cleanUp("OnDestroy", [&] { app->OnDestroy(); });
 		}

 		// Only after a normal end: the settings may be the reason for the failure (Chapter 55b)
```

`cleanUp` is a lambda that takes another lambda, and wraps it into the block.

### What does not wait

`Remove()` and `RemoveBehaviour()` are the only functions that wait. **From inside a behaviour, do not call** `registry.destroy()`, `Scene::Clear()`, `LoadScene()`, `ApplyToPrefab()` or `RevertPrefab()`, and do not take a behaviour away with `registry.remove()`. They act at once, and nothing checks it. For another scene, use `SwitchScene()`, which waits anyway.

### What is `OnDestroy()` for?

It takes back what `OnStart()` has done *outside* of its own entity. For example, a lighthouse that makes a light of its own (its place and color are left out here):

```cpp
class Lighthouse : public VizEngine::Behaviour
{
	void OnStart() override
	{
		auto& registry = GetScene().GetRegistry();
		m_Light = GetScene().Create("Beam");
		registry.emplace<VizEngine::Transform>(m_Light);
		registry.emplace<VizEngine::PointLight>(m_Light);
		registry.emplace<VizEngine::Transient>(m_Light);  // Not in the scene file (Chapter 59)
	}
	void OnDestroy() override { GetScene().Remove(m_Light); }

	entt::entity m_Light = entt::null;
};
```

Do not use it for "the player has destroyed this". `OnDestroy()` also runs when another scene is loaded, when the program ends, and, as you will see now, when a prefab file changes.

Our barrier has nothing to take back. Its arm and its light are children, and they go together with it.

---

## Step 5: A Changed Prefab File

Our barrier will be a prefab. When its file changes, the open scene follows at once (**Chapter 60b**): `UpdateCopy()` writes the values of the file into all parts of each copy. So the arm of an open barrier would go down, and the barrier would not know. It has done its work in `OnStart()`, and that comes only once.

The solution is simple. Before anything changes, all behaviours of the copy end. Afterwards they are New, and start again:

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 	static void UpdateCopy(Scene& scene, entt::entity root, const std::shared_ptr<const Prefab>& prefab, FileContext& context, bool revert)
 	{
 		entt::registry& registry = scene.GetRegistry();
+		{
+			// While everything is still in its place. What they ask for can also remove the copy (Chapter 66)
+			std::vector<entt::entity> parts, others;
+			CollectParts(scene, root, parts, others);
+			scene.EndBehaviours(parts, true);
+			scene.RemoveWaiting();
+			if (!registry.valid(root)) return;
+		}
 		const std::shared_ptr<const Prefab> old = registry.get<PrefabCopy>(root).Source;

 		// First remove, because that can correct the Transform (Chapter 58). Then look at what the root has of its own
...
 			scene.GetID(entity);  // The roots can point to all of them
 		FileContext context = MakeSceneContext(registry);
 		for (entt::entity root : old)
-			UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context, false);
+			if (registry.valid(root))  // The behaviours of another copy can have removed it (Chapter 66)
+				UpdateCopy(scene, root, newest[registry.get<PrefabCopy>(root).Source], context, false);
 	}

 	void RevertPrefab(Scene& scene, entt::entity root)
```

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 // Chapter 60: Prefabs — a branch of a scene as a file, and copies that stay linked to it.
 // Chapter 60b: Editing Prefabs — copies follow their file, changes go back into it, and a prefab can contain others.
 // Chapter 65: Scene Runtime — ShowMissingPrefabs added.
+// Chapter 66: Behaviours — those of a copy end before it changes.

 #pragma once

...
 	 * Bring all copies up to date whose file has changed, or a file inside of it (Chapter 60b). Call it once per frame,
 	 * before Scene::UpdateWorldTransforms(). Entities that are still in the file keep their handle,
 	 * and the roots keep their own values. Other changes of the parts are lost.
+	 * All behaviours of the copy end before, and start again (Chapter 66).
 	 */
 	VizEngine_API void UpdatePrefabs(Scene& scene);

```

`CollectParts()` finds the root and all its parts. `true` is the `restart` from Step 1. Then `RemoveWaiting()` fulfills what the `OnDestroy()` functions have asked for. One of them can remove the copy itself, or another copy that is later in our list. So there are two new questions for `valid()`.

`UpdatePrefabs()` runs before the second point. So the behaviours start again in the same frame, and there is no picture in between.

`RevertPrefab()` and `ApplyToPrefab()` use the same function. If you press **Apply to Prefab** on one barrier, the behaviours in *all* copies start again.

### What survives?

After a restart, the arm is closed, because the file says so. The barrier was open. Who remembers it?

This leads to a rule that is good for all behaviours: **what has to survive is a registered field. `OnStart()` makes everything else from it.** A registered field is in the scene file, in each copy, and at the root of a prefab copy it is one of its own values, which a change of the file leaves alone. `Barrier` has the registered field `IsOpen`, and `OnStart()` puts the arm where it belongs. That one function is then right in four situations: at the first start, after loading a saved scene, for a duplicate, and after a change of the file.

If nobody should see the field in the inspector, register it with `.Hidden()`.

This works at the *root* of a copy only. The parts always follow the file, also with their registered fields. So put a behaviour that has to remember something at the root.

---

## Step 6: The Barrier

First the action. **F** is free, and on a gamepad it is **X**:

**Update `Sandbox/assets/input.json`:**

```diff
   "Zoom": { "type": "motion", "bindings": [ "MouseWheel" ] },

   "Jump": { "type": "button", "bindings": [ "Space", "GamepadA" ] },
+  "Interact": { "type": "button", "bindings": [ "F", "GamepadX" ] },
   "Cancel": { "type": "button", "bindings": [ "Escape", "GamepadB" ] },

   "ShowStats": { "type": "button", "bindings": [ "F1" ] },
```

And here is the whole class:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float Velocity = 0.0f;     // Upwards, in meters per second
 };

+// A barrier across the road that the player opens and closes (Chapter 66)
+class Barrier : public VizEngine::Behaviour
+{
+public:
+	bool IsOpen = false;  // The arm follows. In the file, so an open barrier is open again after loading
+	float Range = 8.0f;   // How close the camera has to be, in meters
+	float Speed = 1.2f;   // Of the arm, in radians per second
+	entt::entity Arm = entt::null;
+	entt::entity Signal = entt::null;  // A light that says that the barrier works
+
+	// At once where it belongs, without a movement at the start
+	void OnStart() override
+	{
+		if (auto* arm = Find<VizEngine::Transform>(Arm))
+			arm->Rotation.z = GetWantedAngle();
+	}
+
+	void OnEnable() override { ShowSignal(true); }
+	void OnDisable() override { ShowSignal(false); }
+
+	void OnFixedUpdate(float step) override
+	{
+		if (VizEngine::Engine::Get().GetActions().IsPressed("Interact") && IsCameraNear())
+			IsOpen = !IsOpen;
+
+		if (auto* arm = Find<VizEngine::Transform>(Arm))
+			arm->Rotation.z += glm::clamp(GetWantedAngle() - arm->Rotation.z, -Speed * step, Speed * step);
+	}
+
+private:
+	float GetWantedAngle() const { return IsOpen ? glm::radians(80.0f) : 0.0f; }
+
+	void ShowSignal(bool show)
+	{
+		if (GetScene().GetRegistry().valid(Signal))
+			GetScene().SetEnabled(Signal, show);
+	}
+
+	bool IsCameraNear() const
+	{
+		const entt::entity camera = GetScene().GetActiveCamera();
+		if (!Find<VizEngine::Transform>(camera)) return false;
+		const glm::mat4 offset = GetScene().ComputeWorldMatrix(camera) - GetScene().ComputeWorldMatrix(GetEntity());
+		return glm::length(glm::vec3(offset[3])) < Range;
+	}
+};
+
 static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";

 class Sandbox : public VizEngine::Application
```

Compare it with the system from the introduction. The fields `HasStarted` and `WasEnabled` are gone, and each function says only one thing.

**The arm is another entity.** It is a child of the barrier, with the bar and the white stripes below it. Its origin is at the hinge, so turning this one entity moves all of it. `Arm` and `Signal` are fields that point to entities (**Chapter 59**). For each copy of the prefab, the engine makes sure that they point to the parts of *this* copy.

**The arm moves in `OnFixedUpdate()`**, and has the component `SmoothMotion` (**Chapter 63b**). Then it moves the same way on every computer. `glm::clamp` limits the way that is left to what is possible in one step, in both directions. In the last step, the arm goes exactly as far as it has to. If you press **F** while it moves, it turns around, without any extra code.

**The key is read there too.** In a fixed step, `IsPressed()` answers for this step, so each press counts exactly once (**Chapter 64**).

**`OnStart()` sets the arm at once.** `OnFixedUpdate()` would bring it there too, but slowly. A barrier that is open in the scene file would go up in front of your eyes at each start.

**`OnEnable()` and `OnDisable()`** switch the entity of the signal light. Note what is *not* there: `OnFixedUpdate()` does not ask whether the barrier is on. If it is off, nobody calls it.

**Each part can be missing.** Somebody can delete the arm in the panel. So the barrier asks each time, and leaves the movement out if there is no arm.

**`IsCameraNear()`** uses `ComputeWorldMatrix()` and not `WorldTransform`, because a fixed step needs the places as they are now. The last column of a world matrix is its position, so the difference of two matrices has the way from one to the other there.

Register it:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		ComponentRegistry::Register<Bounce>("Bounce")
 			.Field("InFixedSteps", &Bounce::InFixedSteps)
 			.Hidden("Velocity", &Bounce::Velocity);
+		ComponentRegistry::Register<Barrier>("Barrier")
+			.Field("IsOpen", &Barrier::IsOpen)
+			.Field("Range", &Barrier::Range, { 0.0f, 20.0f })
+			.Field("Speed", &Barrier::Speed, { 0.1f, 5.0f })
+			.Field("Arm", &Barrier::Arm)
+			.Field("Signal", &Barrier::Signal);
 		ComponentRegistry::Register<MainLight>("MainLight");
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
 		ComponentRegistry::Register<GridCube>("GridCube").NotInInspector();      // The slider in Culling too
```

The section **Systems** gets a line for each class of behaviours, and the table with the times counts them:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		float systems = 0.0f;  // They do not count for "Fixed steps" and "Update" (Chapter 65)
 		for (const auto& system : GetRuntime().GetSystems())
 			systems += cpuTimer.GetMilliseconds(system.Stage);
+		for (const auto& type : VizEngine::ComponentRegistry::GetAll())
+			systems += type.FindBehaviour ? cpuTimer.GetMilliseconds(type.Stage) : 0.0f;  // Chapter 66
 		uiManager.Text("%-18s %8.3f", "Systems", systems);
 		uiManager.Text("%-18s %8.3f", "Total", cpuTimer.GetTotalMilliseconds());
 		uiManager.Separator();
...
 				uiManager.Checkbox((system.Name + (system.WhenStopped ? " (also when stopped)" : "") + "##System").c_str(), &system.Enabled);
 			}
 		}
+
+		// One line for each class, with all of its functions (Chapter 66)
+		uiManager.Separator();
+		uiManager.Text("Behaviours, CPU ms");
+		for (const VizEngine::ComponentType& type : VizEngine::ComponentRegistry::GetAll())
+		{
+			if (type.FindBehaviour)
+				uiManager.Text("%.3f  %s", VizEngine::Engine::Get().GetCPUTimer().GetMilliseconds(type.Stage), type.Name.c_str());
+		}
 	}

 	// The clock of the game (Chapter 63)
```

The barrier itself is a prefab with 15 entities. The most important ones are a gray box, an arm with a beam and five stripes, a dark lamp, and a glowing signal around it. Download it:

```bash
# Windows
curl.exe -L -o Sandbox\assets\prefabs\barrier.prefab https://github.com/altpsyche/vis-psyche/raw/f88bd5c0155efc7d9a6acd1c2a252f15a4050bc6/VizEngine/assets/prefabs/barrier.prefab

# Linux
curl -L -o Sandbox/assets/prefabs/barrier.prefab https://github.com/altpsyche/vis-psyche/raw/f88bd5c0155efc7d9a6acd1c2a252f15a4050bc6/VizEngine/assets/prefabs/barrier.prefab
```

The street gets one copy of it. The scene file needs only a place and a direction, everything else is in the prefab:

**Update `Sandbox/assets/scenes/street.scene`:**

```diff
+    {
+      "ID": "99b4bdda-9aa4-4afe-8781-9678ca2c62ea",
+      "Prefab": "assets/prefabs/barrier.prefab",
+      "Components": {
+        "Transform": {
+          "Position": [
+            2.95,
+            0.15,
+            4.0
+          ],
+          "Rotation": [
+            0.0,
+            180.0,
+            0.0
+          ]
+        }
+      }
+    },
     {
       "ID": "a2b21334-0ff6-5870-a524-605ed1818d5e",
```

The ID is any new one. We have written ours down, because the next chapter refers to it.

You can also let the program do this. In the section **Scene Objects**, write `assets/prefabs/barrier.prefab` next to **Prefab**, press **Add Prefab**, and set `Position` to (2.95, 0.15, 4) and the second value of `Rotation` to 180. Then press **Save Scene**. Your barrier has another ID.

Look into the prefab. This is what a behaviour looks like in a file:

```json
"Barrier": {
  "Enabled": true,
  "IsOpen": false,
  "Range": 8.0,
  "Speed": 1.2,
  "Arm": "62a74c92-0760-45ce-b035-33c69a951af6",
  "Signal": "f85d524b-6071-4ab5-864e-93d5ded2d899"
}
```

We have not written a line of code for this.

### Should the others become behaviours too?

No. `Spin`, `Hover` and `Look At` do the same with many entities, and they have no start and no end. They are good systems.

`Blink` could not even be one. It switches its *own entity* off and on. As a behaviour, it would be off together with its entity, and a behaviour that is off gets no calls. It would never switch itself on again. A system does not have this problem, because it stands outside.

---

## Step 7: Tests

Behaviours need no window. The base class, the scene and the runtime can be tested completely:

```bash
# Windows
curl.exe -L -o Tests\src\BehaviourTests.cpp https://github.com/altpsyche/vis-psyche/raw/16dcede6679200625aa00e0e8b5bf78903350ba9/Tests/src/BehaviourTests.cpp

# Linux
curl -L -o Tests/src/BehaviourTests.cpp https://github.com/altpsyche/vis-psyche/raw/16dcede6679200625aa00e0e8b5bf78903350ba9/Tests/src/BehaviourTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/FixedStepTests.cpp
     src/InputActionsTests.cpp
     src/SceneRuntimeTests.cpp
+    src/BehaviourTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

All tests use one behaviour that writes a letter for each call:

```cpp
	void OnStart() override { s_Calls += "S"; if (InStart) InStart(*this); }
	void OnEnable() override { s_Calls += "E"; }
	void OnFixedUpdate(float) override { s_Calls += "f"; }
```

So a test can compare a whole story with a short text. This one adds a behaviour in the middle of a frame:

```cpp
	Runtime.Update(0.1f, 1.0f);  // It was not there before the fixed steps
	CHECK(s_Calls == "1SEl2");
```

`1` and `2` are systems. Read it aloud: the first system runs, then the behaviour starts and is switched on, then comes its `OnLateUpdate()`, and then the second system. That is the diagram from the background.

One test deserves a closer look. A behaviour removes itself, and then writes a value:

```cpp
		self.Value = 7;
	};
	...
	CHECK(value == 8);  // The function came to its end
```

It is not enough to check that nothing crashes. Without the list, this would run without a crash too, because EnTT keeps the memory. Even AddressSanitizer, a tool that finds such errors, does not see this one. Only the value tells the truth.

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

1. **The barrier.** Open **Scene**, and click on `street.scene`. A little behind the duck, there is a barrier across the road, with a red light. Press **F**: nothing happens, you are about 11 meters away, and `Range` is 8.
2. **Open it.** Fly closer, and press **F** again. The arm goes up. Press it while the arm moves, and it turns around.

   | Closed | Open |
   |---|---|
   | ![The street at night. A red and white arm lies across the road, on a gray box with a red light](../images/66-closed.png) | ![The same view. The arm points up, and the road is free](../images/66-open.png) |

   For these pictures, the camera is at (0, 1.7, -1.7), looks up a little, and the `FOV` of its `CameraLens` is 60.
3. **The inspector.** Open **Scene Objects**, and select **Barrier**. All its fields are there, and **Enabled** is the first one:

   ![The inspector with the section Barrier: Enabled, IsOpen, Range, Speed, and Arm and Signal as lists of entities](../images/66-inspector.png)

   Click on **IsOpen**. That does the same as the key, because the arm only follows this field.
4. **Switch it off.** Clear **Enabled**. The light goes out, and **F** does nothing. If the arm was moving, it stops where it is.

   | On | Off |
   |---|---|
   | ![The gray box of the barrier with a glowing red light on top](../images/66-enabled.png) | ![The same box with a dark lamp](../images/66-disabled.png) |

   Set it again: the light is on, and the arm goes on from there.
5. **A copy.** Open the barrier, and press **Duplicate**. Move the copy to the side. It is open too, and from now on each one goes its own way.
6. **Save and load.** Save the scene with an open barrier, and click on the scene to load it again. The barrier is open from the first picture on, without a movement.
7. **Change the file.** Leave the program running with an open barrier. In `barrier.prefab`, change `"baseColor"` of the material `Red`, and save. The arm has another color, and is still open.
8. **Stop and pause.** Clear **Run the Game** in the section **Systems**, and press **F**. Nothing happens. Set it again, and press **F8**: also in a pause, the barrier does not react, because there are no fixed steps.
9. **The times.** At the end of the section **Systems**, each class of behaviours has a line:

   ![The section Systems. Below the three groups of systems, there is a group Behaviours with one line for Barrier](../images/66-systems.png)

### What does it cost?

The barrier takes 0.005 milliseconds in a debug build. To see more, we have measured 10000 behaviours, each with a parent, on a Ryzen 9 7950X3D:

| 10000 behaviours | Release | Debug |
|---|---|---|
| One look at who is on and who is off | 0.14 ms | 10 ms |
| One call of `OnUpdate()` for each | 0.05 ms | 3.3 ms |
| The same for a class without `OnUpdate()` | 0 ms | 0 ms |

The look happens twice per frame, and walks up to the root for each behaviour. So 10000 of them cost about 0.3 milliseconds per frame in a release build. For a level with a few hundred doors, switches and enemies, you will not notice it. For 10000 falling leaves, use a system.

---

## Limits of the Method

- **One behaviour of each class per entity.** A second one goes on a child.
- **No order that you can choose.** Classes run in the order of `Register()`, and inside a class there is none.
- **`Find<Door>()` finds only a `Door`.** If `SlidingDoor` inherits from `Door`, it is another type for EnTT, and `Find<Door>()` answers `nullptr`.
- **A change of a prefab file, Apply and Revert start all behaviours of the copies again.** What is not a registered field at the root is lost.
- **While the game is stopped, nothing starts.** If you load a scene with an open barrier then, its arm is down until you let the game run, because `OnStart()` has not put it up.
- **An exception in a behaviour ends the program**, with an error in the log. That is the same as in a system.
- **A removed component can still ask for something.** If you press **Remove** in the inspector, `OnDestroy()` runs at once, but an entity that it removes stays until the end of the next phase.
- **`Enabled` in `OnStart()`** comes too late. If you set it to false there, `OnEnable()` still follows, and `OnDisable()` at the next point.
- **A `Scene` without a runtime calls nothing at its end.** If you make one yourself, call `Clear()` before it goes, or `OnDestroy()` never runs.
- **Each barrier listens to the key by itself.** With two of them near you, **F** opens both.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A function is never called | The class is not registered, or a private function has the wrong parameters | Register it in `OnCreate()`, and write `override` |
| `This function of a behaviour has to be: ...` | Wrong parameters, for example `OnUpdate()` without `float` | Write it as the message says |
| `A behaviour has to inherit in public` | `class Door : Behaviour` | `class Door : public Behaviour` |
| `A behaviour has OnDestroy() for this` | `OnRemoved()` for a behaviour | Put the code into `OnDestroy()` |
| A crash in the constructor of a behaviour | `GetScene()` and `GetEntity()` work only from `OnStart()` on | Move the code to `OnStart()` |
| Values of another behaviour change by magic | `registry.destroy()` or `registry.remove()` from inside a behaviour | `Scene::Remove()` and `Scene::RemoveBehaviour()` |
| A crash with a pointer from `Find()` | It was kept for longer than one function, and the component is gone | Keep the entity, and call `Find()` each time |
| An object is one frame behind | `OnLateUpdate()` moves it | Move it in `OnUpdate()` or `OnFixedUpdate()` |
| The arm jumps back when the prefab file changes | Its state is only in the arm, which is a part | A registered field at the root, and `OnStart()` |
| Something new appears when a prefab file changes | `OnDestroy()` creates it. It does not only run when the player destroys something | Create it where the player does it |
| A behaviour that switches its entity off never comes back | When it is off, nobody calls it | Let somebody else switch it, or a system |

---

## Milestone

**Chapter 66 Complete — Behaviours**

At this point, your engine has:

**Logic for a single entity**, in a class with seven functions, which the engine calls at the right time.

**A clear state** for each behaviour, and two points in a frame where it can change.

**Safe removal** at any moment, also of yourself.

**A barrier** that saves, copies and reloads without a line of code for it.

---

## Exercises

1. **An elevator.** Write a behaviour for a platform that moves between two heights when the camera is near and somebody presses **F**. Register its fields, and make a prefab of it. *Check:* load the scene while the platform is up. Switch the behaviour off halfway, and on again. Put three copies into the street.
2. **Only the nearest one.** Two barriers next to you both open. Change `Barrier`, so that only the nearest one reacts. *Check:* put two of them side by side. Then describe what your solution costs with a hundred barriers, and who should answer this question instead.

---

## What's Next

The barrier looks at the key itself. But in a real game, there is a switch on the wall. If the switch calls the barrier, it has to know what a barrier is. The next switch turns on a lamp, so it has to know lamps too.

**Chapter 66b: Messages** lets one behaviour say what has happened, without knowing who listens.

> **Next:** [Chapter 66b: Messages](66b_Messages.md)

> **Previous:** [Chapter 65b: The Engine Draws](65b_TheEngineDraws.md)

> **Index:** [Table of Contents](INDEX.md)
