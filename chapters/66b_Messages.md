\newpage

# Chapter 66b: Messages

Our barrier listens to the key **F** by itself. In this chapter, we take the key away from it and give it to a switch at the side of the road. The switch says "somebody has used me". It does not know whether that opens a barrier, turns on a lamp, or does nothing at all.

---

## Introduction

Open `street.scene`, walk to the barrier, and press **F**. The arm goes up. Look at how it does that:

```cpp
	void OnFixedUpdate(float step) override
	{
		if (VizEngine::Engine::Get().GetActions().IsPressed("Interact") && IsCameraNear())
			IsOpen = !IsOpen;
```

The barrier knows a key, and it measures how far away the camera is. Neither has anything to do with barriers. Now we also want to turn a street lamp on and off. So the lamp gets the same action, the same `Range` and the same `IsCameraNear()`. The next door gets them again. And if two of them are near you, **F** works on both.

In the real world, you do not press a key on the barrier. There is a post with a switch beside it. Let us build that, with what we have:

```cpp
	if (auto* barrier = Find<Barrier>(Target)) barrier->IsOpen = !barrier->IsOpen;
	if (auto* lamp = Find<Lamp>(Target)) lamp->IsOn = !lamp->IsOn;
	if (auto* door = Find<Door>(Target)) /* ... */;
```

The key is in one place now. But the switch has to know everything in the game that can be switched, and also *how*. Each new object means a new line in the switch.

**This chapter's solution**: a *message*. The switch sends `Activate` to its target. The barrier has said that it wants to get `Activate`, and what it does then. So has the lamp. If the target is a house, nobody listens, and nothing happens.

The idea to keep from this chapter: **the sender says what happened, the receiver decides what it means.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **Messages** | `Send()` brings a message to all behaviours of one entity that want it. Also the list of messages that have a name. |
| **ComponentRegistry** update | `Receives()`: a class says which messages it wants. A new type of field, `MessageName`. |
| **Scene**, **Behaviour**, **SceneRuntime** update | The scene knows whether somebody can get a message now, and whether it can start somebody. |
| **ComponentFile**, **Inspector** update | A message as a text in files, and as a list in the inspector. |
| **SandboxApp.cpp** update | `Activate`, `Switch` and `Lamp`. `Barrier` loses its key and its `Range`. |
| **switch.prefab** | A post with a switch. |
| **barrier.prefab**, **street_lamp.prefab**, **street.scene** | A barrier without `Range`, a lamp that can be dark, and two switches in the street. |
| **MessageTests.cpp** | 23 tests. |

---

## Background

### A message is a struct

```cpp
struct Activate {};                 // Somebody has used a switch
struct Hit { int Damage = 0; };     // Something has hit you, and this is how hard
```

That is all. There is no base class and no list of numbers. The *type* says what has happened, and the fields say the rest.

The sender calls `Messages::Send()` with a scene, the entity that should get it, the message, and itself. The receiver is an ordinary function of a behaviour:

```cpp
void OnHit(const Hit& hit, entt::entity sender) { m_Health -= hit.Damage; }
```

The second parameter is the entity that has sent the message. An enemy can turn around to the one who has hit it. If the engine itself sends something, it is `entt::null`.

### At once

There are two ways to bring a message to somebody. We can put it into a list and hand all of them out later, or we can call the function directly. We call it directly. When `Send()` returns, everybody has got the message:

- **You can follow it.** The debugger shows the switch, and above it the barrier. With a list, it would show only the list.
- **`Send()` can answer.** It returns how many have received the message. A switch could make a sad sound for 0.
- **The message lives long enough.** It is a local variable of the sender. In a list, we would have to copy it, and `Target` could be gone when its turn comes.

It also has two prices, and both need code. The receiver runs in the middle of the function of the sender, so it may be in a state where nobody expected it. That is Step 2. And two behaviours that answer each other never come to an end. That is Step 3.

```mermaid
flowchart LR
    A["Switch:<br/>F was pressed"] -->|Activate| B{"Who wants Activate<br/>at this entity?"}
    B --> C["Barrier:<br/>open or close"]
    B --> D["Lamp:<br/>on or off"]
    B --> E["Nobody:<br/>Send() returns 0"]
```

### Only this entity

A message goes to all behaviours of *one* entity, and not to its children. A barrier has 15 entities, and only the root has a behaviour that others should talk to. If one of your behaviours wants its children to know, it can send the message on. The other way round, nobody could take it back.

---

## Step 1: Send and Receive

**Create `VizEngine/src/VizEngine/Core/Messages.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Messages.h
// Chapter 66b: Messages — tells an entity that something has happened. Its behaviours decide what that means.

#pragma once

#include "VizEngine/Core.h"
#include <entt/core/type_info.hpp>
#include <entt/entity/entity.hpp>

namespace VizEngine
{
	class Scene;

	/**
	 * A message is a struct. A behaviour says with Receives() which ones it wants, see ComponentBuilder.
	 */
	class VizEngine_API Messages
	{
	public:
		/**
		 * Call the functions of all behaviours of this entity that receive the message, before Send() returns.
		 * Children get nothing.
		 *
		 * Works everywhere, also in a system. What the receivers want to remove goes at the end of the next phase.
		 * @param sender The entity that sends it, entt::null for the engine
		 * @return How many have received it
		 */
		template <typename Message>
		static int Send(Scene& scene, entt::entity receiver, const Message& message, entt::entity sender = entt::null)
		{
			return Deliver(scene, receiver, entt::type_id<Message>(), &message, sender);
		}

	private:
		static int Deliver(Scene& scene, entt::entity receiver, const entt::type_info& type, const void* message, entt::entity sender);
	};
}
```

It is not called `SendMessage()`, because `Windows.h` has a macro with this name. It would replace ours in every file that includes both.

`Send()` is a template, `Deliver()` is not. **This border is the whole trick of the chapter**, so let us go through it slowly.

There can be any number of message types, and the game invents them. If the function that looks for receivers were a template too, all of it would have to be in the header, once for each type. So `Deliver()` is one function for all of them. But then it cannot have a parameter of type `Hit`. It gets a `const void*`, an address without a type.

An address alone is dangerous: nobody can see what is there. So `Send()` puts a second thing next to it. `entt::type_id<Hit>()` describes the type, with a number and a name. It is like a parcel. `Deliver()` does not know what is inside, but it can read the label. And it gives the parcel only to somebody who has asked for exactly this label.

Here is the one who asks:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 // Chapter 59: Scene Files — a field that points to another entity.
 // Chapter 65: Scene Runtime — a function for removed components.
 // Chapter 66: Behaviours — which functions a class has, and the field Enabled.
+// Chapter 66b: Messages — which messages a class receives, and a field that chooses one.

 #pragma once

 #include "VizEngine/Core.h"
 #include "VizEngine/Core/Behaviour.h"
+#include "VizEngine/Core/Messages.h"
 #include "glm.hpp"
 #include <entt/core/type_info.hpp>
 #include <entt/entity/registry.hpp>
...
 		std::vector<std::string> Choices = {};  // Names for the values 0, 1, 2... of an int (Chapter 58b)
 	};

+	// A function of a behaviour that gets a message (Chapter 66b)
+	struct MessageReceiver
+	{
+		entt::id_type Message = 0;  // The number that EnTT gives to the type of the message
+		void (*Call)(Behaviour& behaviour, const void* message, entt::entity sender) = nullptr;
+	};
+
 	/**
 	 * Describes one type of component. The functions know the type, their callers do not have to.
 	 */
...
 		bool HasUpdate = false;
 		bool HasLateUpdate = false;
 		std::string Stage;            // Its name in the CPUTimer
+		std::vector<MessageReceiver> Receivers;  // Chapter 66b
 	};

 	/**
...
 			return *this;
 		}

+		// A public function of a behaviour: void OnActivate(const Activate& message, entt::entity sender) (Chapter 66b)
+		template <auto Function>
+		ComponentBuilder& Receives()
+		{
+			static_assert(std::is_base_of_v<Behaviour, Component>, "Only a behaviour can receive messages");
+			AddReceiver<Function>(Function);
+			return *this;
+		}
+
 		ComponentBuilder& NotInInspector() { m_Type.InInspector = false; return *this; }
 		ComponentBuilder& NotRemovable() { m_Type.Removable = false; return *this; }
 		ComponentBuilder& NotSaved() { m_Type.Saved = false; return *this; }

 	private:
+		// The compiler takes the type of the message from the function
+		template <auto Function, typename Owner, typename Message>
+		void AddReceiver(void (Owner::*)(const Message&, entt::entity))
+		{
+			m_Type.Receivers.push_back({ entt::type_hash<Message>::value(), [](Behaviour& behaviour, const void* message, entt::entity sender)
+			{
+				(static_cast<Component&>(behaviour).*Function)(*static_cast<const Message*>(message), sender);
+			} });
+		}
+
 		ComponentType& m_Type;
 	};

```

An application will write this:

```cpp
ComponentRegistry::Register<Barrier>("Barrier")
	.Receives<&Barrier::OnActivate>();
```

**`Receives()`** adds one entry to a list in the `ComponentType`: the number on the label, and a function that opens the parcel. That function is the lambda in `AddReceiver()`. Inside of it, the compiler knows both types, and we write them down with two casts:

- `static_cast<const Message*>(message)` turns the address without a type into a `const Hit*` again. This is only right because `Deliver()` has compared the numbers before.
- `static_cast<Component&>(behaviour)` goes from the base class back to the `Barrier`. For this one, we are sure too: `FindBehaviour()` of the same `ComponentType` has found it.

So the type is never lost. It is only not mentioned between two places that both know it.

**Why is the function in `< >` and not in `( )`?** We keep the lambda as an ordinary function pointer, as we do in the whole registry. Such a pointer is only an address, so the lambda may not capture anything. A value in `< >` is a part of the *type*, known while compiling. The compiler makes one lambda for `OnActivate()` and another one for `OnHit()`, and each has its function built in. `auto` in the template means "a value of whatever type".

**Who tells the compiler what `Message` is?** You do not write it. `Receives()` gives the same function a second time, as an ordinary argument. The parameter of `AddReceiver()` is a pattern: *a function of some `Owner` that takes a `const` reference to some `Message`, and an entity*. The compiler puts your function next to it and reads off both names. We need the parameter only for this, so it has no name.

`Owner` is there for a class that inherits from another behaviour. `SlidingDoor` can receive with a function of `Door`.

Now the part between the two:

**Create `VizEngine/src/VizEngine/Core/Messages.cpp`:**

```cpp
#include "Messages.h"
#include "ComponentRegistry.h"

namespace VizEngine
{
	int Messages::Deliver(Scene& scene, entt::entity receiver, const entt::type_info& type, const void* message, entt::entity sender)
	{
		const Scene::HoldRemovals hold(scene);
		int count = 0;
		for (const ComponentType& component : ComponentRegistry::GetAll())
		{
			for (const MessageReceiver& function : component.Receivers)
			{
				if (function.Message != type.hash()) continue;
				Behaviour* behaviour = component.FindBehaviour(scene.GetRegistry(), receiver);
				if (!behaviour || behaviour->GetState() != BehaviourState::On) continue;

				function.Call(*behaviour, message, sender);
				count++;
			}
		}
		return count;
	}
}
```

It goes through all types and all their receivers. `FindBehaviour()` answers `nullptr` if this entity has no such behaviour, or is gone, or was `entt::null` from the start. So the sender does not have to check anything.

**`HoldRemovals`** is from **Chapter 66**. A crate that gets a `Hit` may remove itself, in the middle of its own function. While we are in this loop, that has to wait. If a behaviour has sent the message, the runtime holds the removals already. But you can also call `Send()` from a system, and then nobody else does it.

There is no `scene.RemoveWaiting()` at the end, and that is on purpose. A system often sends from inside a loop over all entities of a kind. If the crate went at that moment, it would go in the middle of that loop. So it stays until the next phase.

Two lines for the build, and one for applications:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/FileWatch.cpp
     src/VizEngine/Core/ComponentRegistry.cpp
     src/VizEngine/Core/Behaviour.cpp
+    src/VizEngine/Core/Messages.cpp
     src/VizEngine/Core/ComponentFile.cpp
     src/VizEngine/Core/UUID.cpp
     src/VizEngine/Core/SceneFile.cpp
...
     src/VizEngine/Core/FileWatch.h
     src/VizEngine/Core/ComponentRegistry.h
     src/VizEngine/Core/Behaviour.h
+    src/VizEngine/Core/Messages.h
     src/VizEngine/Core/ComponentFile.h
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Components.h"
 #include "VizEngine/Core/ComponentRegistry.h"
 #include "VizEngine/Core/Behaviour.h"
+#include "VizEngine/Core/Messages.h"
 #include "VizEngine/Core/ComponentFile.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneFile.h"
```

You can compile after each step.

---

## Step 2: When the Receiver Is Not On

At the moment, only a behaviour in the state On gets messages. That is too simple. Look at this function of a behaviour that throws crates:

```cpp
void OnFixedUpdate(float) override
{
	const entt::entity crate = MakeCrate();  // With a behaviour that receives Hit
	Messages::Send(GetScene(), crate, Hit{ 5 }, GetEntity());
}
```

The crate is a moment old. It is New, because behaviours start only at the two points of a frame (**Chapter 66**). What should happen?

- **Call its function anyway?** `OnStart()` has not run, so nothing is prepared. Even `GetScene()` would crash.
- **Drop the message?** Then the crate has 5 health too many, and nobody ever finds out why. Whether a message arrives would depend on *when* in the frame somebody was born.
- **Start it first.** `OnStart()`, `OnEnable()`, and then the message. That is what we do. At the next point, the runtime finds it On and leaves it alone.

The same is true for a behaviour that is Off, if nothing switches it off any more. Somebody has set `Enabled` a moment ago, and the next point has not come yet.

But **sometimes nobody may start**. When a prefab file changes, all behaviours of a copy end, one after the other, and are New again afterwards. Then the file writes its values into the copy, and later they start. Imagine that the arm says goodbye to its barrier in `OnDestroy()`, with a message. The barrier has ended just before, and is New. If we started it now, it would set its arm in `OnStart()`, and directly afterwards the file would put the arm somewhere else. So while any behaviour is ending, a message starts nobody.

The scene has to know when that is. `HoldRemovals` exists exactly during `OnDisable()` and `OnDestroy()` in `Behaviour::End()`, so it can count this too:

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 60b: Editing Prefabs — the same for copies inside of copies.
 // Chapter 63b: Fixed Time Step — smooth motion between two fixed steps.
 // Chapter 66: Behaviours — IsActive, and removing while a behaviour runs.
+// Chapter 66b: Messages — the scene knows whether somebody can get one now.

 #pragma once

...
         // Behaviours, for the engine (Chapter 66)
         // =========================================================================

-        // As long as one of these exists, nothing is removed, only noted
+        // As long as one of these exists, nothing is removed, only noted.
+        // With isEnding, a message starts nobody (Chapter 66b)
         class HoldRemovals
         {
         public:
-            explicit HoldRemovals(Scene& scene) : m_Scene(scene) { m_Scene.m_Holds++; }
-            ~HoldRemovals() { m_Scene.m_Holds--; }
+            explicit HoldRemovals(Scene& scene, bool isEnding = false) : m_Scene(scene), m_IsEnding(isEnding)
+            {
+                m_Scene.m_Holds++;
+                m_Scene.m_Endings += m_IsEnding;
+            }
+            ~HoldRemovals()
+            {
+                m_Scene.m_Holds--;
+                m_Scene.m_Endings -= m_IsEnding;
+            }

             HoldRemovals(const HoldRemovals&) = delete;
             HoldRemovals& operator=(const HoldRemovals&) = delete;

         private:
             Scene& m_Scene;
+            bool m_IsEnding;
         };

         // Remove what behaviours have asked for
...
         bool EndBehaviours(const std::vector<entt::entity>& entities, bool restart = false);
         void EndBehaviours();

+        // Messages (Chapter 66b). SceneRuntime::SetRunning() is the function for everybody else
+        void SetRunning(bool running) { m_IsRunning = running; }
+        bool IsRunning() const { return m_IsRunning; }
+        bool TakesMessages() const { return m_IsRunning && !m_IsClearing; }
+        bool CanStart() const { return m_Endings == 0; }  // Else a behaviour that has just ended would start again
+
         template <typename Class>
         static void EndNow(entt::registry& registry, entt::entity entity) { registry.get<Class>(entity).End(); }

...
         uint64_t m_NextOrder = 0;
         std::deque<Removal> m_Waiting;
         int m_Holds = 0;
+        int m_Endings = 0;
+        bool m_IsClearing = false;
+        bool m_IsRunning = true;
     };

 }  // namespace VizEngine
```

**Update `VizEngine/src/VizEngine/Core/Behaviour.cpp`:**

```diff
 		const bool hasStarted = before == BehaviourState::On || before == BehaviourState::Off;
 		if (hasStarted)
 		{
-			const Scene::HoldRemovals hold(*m_Scene);
+			const Scene::HoldRemovals hold(*m_Scene, true);
 			if (before == BehaviourState::On) OnDisable();
 			OnDestroy();
 		}
```

`m_Scene.m_Endings += m_IsEnding` adds 1 or 0. It is a number and not a `bool`, because an `OnDestroy()` can end another behaviour.

This rule is in `End()` and not where a branch is removed or a prefab changes. `RemoveBehaviour()` and the button **Remove** in the inspector come through here as well.

A behaviour that ends can still *send*, and whoever is on gets it. So an enemy can tell a counter in its `OnDestroy()` that it is gone.

**There are two more moments when nobody gets anything.** The first one is while the whole scene is being cleared. All behaviours end, one after the other. The first one could still reach the last one, but the last one could not reach the first one. Who gets a message would depend on the order, and there is none. So the answer is the same for all: 0. The second moment is easier: while the game is stopped, no behaviour runs, and a message does not change that.

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff

     void Scene::EndBehaviours()
     {
+        // Until the end, also after an exception. Who gets a message would depend on the order (Chapter 66b)
+        struct Clearing { bool& Flag; ~Clearing() { Flag = false; } } clearing{ m_IsClearing = true };
         const auto all = m_Registry.view<entt::entity>();
         EndBehaviours({ all.begin(), all.end() });
     }
```

`Clearing` is a small struct that lives in one line. It sets the flag now, and its destructor takes it back, also if an `OnDestroy()` throws.

Until now, only the runtime knew that the game is stopped. But `Send()` gets a scene and has never heard of the runtime. We could keep the value in both, and one day they would differ. So it moves:

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.h`:**

```diff
 // VizEngine/src/VizEngine/Core/SceneRuntime.h
 // Chapter 65: Scene Runtime — the active scene, and the systems that run in each frame.
 // Chapter 66: Behaviours — starts them, and runs them before the systems.
+// Chapter 66b: Messages — the scene has to know that the game is stopped.

 #pragma once

...
 		 * While the game is stopped, its systems do not run at all. The scene stays as it is, and is still drawn.
 		 * In a pause (Chapter 63), they run with a time of 0.
 		 */
-		void SetRunning(bool running) { m_IsRunning = running; }
-		bool IsRunning() const { return m_IsRunning; }
+		void SetRunning(bool running) { m_Scene.SetRunning(running); }
+		bool IsRunning() const { return m_Scene.IsRunning(); }

 		/** False: show the last fixed step, and nothing between two steps (Chapter 63b). */
 		void SetSmoothMotion(bool smooth) { m_SmoothMotion = smooth; }
...
 		std::string m_ScenePath;
 		std::string m_WantedPath;
 		std::vector<System> m_Systems;
-		bool m_IsRunning = true;
 		bool m_SmoothMotion = true;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.cpp`:**

```diff

 	void SceneRuntime::SwitchBehaviours(CPUTimer* timer)
 	{
-		if (!m_IsRunning) return;
+		if (!IsRunning()) return;
 		{
 			const Scene::HoldRemovals hold(m_Scene);
 			for (const ComponentType& type : ComponentRegistry::GetAll())
...

 	void SceneRuntime::RunSystems(Phase phase, float deltaTime, CPUTimer* timer)
 	{
-		if (m_IsRunning)
+		if (IsRunning())
 			RunBehaviours(phase, deltaTime, timer);  // Chapter 66
 		m_Scene.RemoveWaiting();

 		for (const System& system : m_Systems)
 		{
-			if (system.When != phase || !system.Enabled || !(m_IsRunning || system.WhenStopped)) continue;
+			if (system.When != phase || !system.Enabled || !(IsRunning() || system.WhenStopped)) continue;

 			CPUTimer::Scope scope(timer, system.Stage.c_str());
 			system.Run(m_Scene, deltaTime);
...
 	void SceneRuntime::Update(float deltaTime, float stepFraction, CPUTimer* timer)
 	{
 		RunSystems(Phase::Update, deltaTime, timer);
-		if (m_IsRunning)
+		if (IsRunning())
 			SkyAtmosphere::AdvanceTime(m_Scene, deltaTime);  // Chapter 58d

 		// Who changes a Transform comes before who reads the result
...
 		m_Scene.Clear();
 		m_ScenePath.clear();
 		m_WantedPath.clear();
-		m_IsRunning = true;
+		SetRunning(true);
 		m_SmoothMotion = true;
 	}
 }
```

Whoever uses `SetRunning()` and `IsRunning()` notices nothing. Now `Deliver()` can ask:

**Update `VizEngine/src/VizEngine/Core/Messages.cpp`:**

```diff
 {
 	int Messages::Deliver(Scene& scene, entt::entity receiver, const entt::type_info& type, const void* message, entt::entity sender)
 	{
+		if (!scene.TakesMessages()) return 0;
+
 		const Scene::HoldRemovals hold(scene);
 		int count = 0;
 		for (const ComponentType& component : ComponentRegistry::GetAll())
...
 			{
 				if (function.Message != type.hash()) continue;
 				Behaviour* behaviour = component.FindBehaviour(scene.GetRegistry(), receiver);
-				if (!behaviour || behaviour->GetState() != BehaviourState::On) continue;
+				if (!behaviour) continue;
+
+				// Not only the state, which changes at two points of a frame. Each function can switch the next receiver off
+				const auto isActive = [&] { return behaviour->Enabled && scene.IsActive(receiver); };
+				const auto isOneOf = [&](BehaviourState a, BehaviourState b) { return behaviour->GetState() == a || behaviour->GetState() == b; };
+				if (isActive() && isOneOf(BehaviourState::New, BehaviourState::Off) && scene.CanStart())
+					behaviour->SwitchOn(scene, receiver);
+				if (!isActive() || !isOneOf(BehaviourState::Starting, BehaviourState::On)) continue;

 				function.Call(*behaviour, message, sender);
 				count++;
```

Two lines ask `isActive()`, and each one has a reason. The first asks whether the behaviour *may* start. The second asks again, because `OnStart()` can have switched itself off, or the receiver before this one can have done it.

This is also why we do not only look at the state. A barrier whose `Enabled` was cleared a moment ago is still On until the next point. `OnUpdate()` still runs once in that case (**Chapter 66**). A message does not get through any more. "Switch the barrier off, then activate it" should not open it, not even in the same frame.

**The state Starting** counts too. If a barrier tells a lamp something in its `OnStart()`, and the lamp answers, the barrier is not On yet. But it runs already, so it gets the answer.

The comments say it for everybody who uses this:

**Update `VizEngine/src/VizEngine/Core/Messages.h`:**

```diff
 	public:
 		/**
 		 * Call the functions of all behaviours of this entity that receive the message, before Send() returns.
-		 * Children get nothing.
+		 * Children get nothing. A receiver that has not started yet, or is still off although nothing
+		 * switches it off any more, comes on first.
 		 *
 		 * Works everywhere, also in a system. What the receivers want to remove goes at the end of the next phase.
+		 * Nobody gets a message while the game is stopped or the scene is being cleared, and nobody starts
+		 * because of a message from OnDisable() or OnDestroy() of a behaviour that ends.
 		 * @param sender The entity that sends it, entt::null for the engine
 		 * @return How many have received it
 		 */
```

**Update `VizEngine/src/VizEngine/Core/Behaviour.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Behaviour.h
 // Chapter 66: Behaviours — game logic for a single entity, with functions that the engine calls.
+// Chapter 66b: Messages — they can start a behaviour, except while one ends.

 #pragma once

...
 	 *
 	 * The engine changes between on and off only at two points of a frame: before the fixed steps, and before the
 	 * world transforms. While the game is stopped, it calls none of the functions, except for the last two
-	 * if somebody removes a behaviour that has started.
+	 * if somebody removes a behaviour that has started. A message can switch one on earlier (Chapter 66b).
 	 *
 	 * What has to survive saving and a change of the prefab file is a registered field. OnStart() sets up everything else.
 	 *
```

---

## Step 3: Circles

Two lamps should always do the same. Somebody writes this:

```cpp
void OnActivate(const Activate& message, entt::entity)
{
	IsOn = !IsOn;
	Messages::Send(GetScene(), Partner, message, GetEntity());
}
```

The first lamp tells the second one. The second one tells the first one. Each call is inside of the one before, until the memory for calls is used up, and the program is gone without an error message.

So we count how many `Send()` are running inside of each other. 32 is more than a game needs, and far less than the memory allows.

**Update `VizEngine/src/VizEngine/Core/Messages.h`:**

```diff
 	class VizEngine_API Messages
 	{
 	public:
+		// More messages inside of each other are a circle
+		static constexpr int MaxDepth = 32;
+
 		/**
 		 * Call the functions of all behaviours of this entity that receive the message, before Send() returns.
 		 * Children get nothing. A receiver that has not started yet, or is still off although nothing
```

**Update `VizEngine/src/VizEngine/Core/Messages.cpp`:**

```diff
 #include "Messages.h"
 #include "ComponentRegistry.h"
+#include "VizEngine/Log.h"

 namespace VizEngine
 {
+	static int s_Depth = 0;             // How many Send() are running inside of each other
+	static bool s_IsDropping = false;   // There was a circle, and the first Send() has not returned yet
+
+	// Counts also when a receiver throws
+	struct Level
+	{
+		Level() { s_Depth++; }
+		~Level() { s_Depth--; }
+	};
+
 	int Messages::Deliver(Scene& scene, entt::entity receiver, const entt::type_info& type, const void* message, entt::entity sender)
 	{
 		if (!scene.TakesMessages()) return 0;

+		if (s_Depth == 0) s_IsDropping = false;
+		if (s_Depth == MaxDepth && !s_IsDropping)
+		{
+			// A limit alone would not help: with two messages per function, the calls double with each level
+			VP_CORE_ERROR("{} messages inside of each other, the last one is {}. Do two behaviours answer each other? "
+				"Nobody gets a message until the first one is done", MaxDepth, type.name());
+			s_IsDropping = true;
+		}
+		if (s_IsDropping) return 0;
+
+		const Level level;
 		const Scene::HoldRemovals hold(scene);
 		int count = 0;
 		for (const ComponentType& component : ComponentRegistry::GetAll())
```

**Why is a limit alone not enough?** Because a function can send *two* messages. Then the first call leads to 2, these lead to 4, then 8. In a depth of 32, that is about four billion calls. None of them is deeper than allowed, so the limit is kept all the time. But the program stands still for minutes (an estimate: about two in a release build). That is a crash too, only slower.

So the first message that is too deep changes the rule: **from now on, everything is dropped**, until the outermost `Send()` has returned. The function on level 32 is told 0 and returns. The one on level 31 sends its second message, and gets 0 too. All 32 functions come to their end, one after the other. When the depth is 0 again, the next `Send()` is a new beginning, and it clears the flag.

The error is in the log once per circle, with the name of the last message. That is enough to find it.

**A circle is stopped, not undone.** The 32 messages before the error have arrived. In our example, each lamp has got 16 of them.

**`Level`** counts in its constructor and in its destructor, so the number is right again when a receiver throws. Otherwise, 32 exceptions later, no message would arrive any more.

---

## Step 4: Messages with a Name

A sender in code can write `Activate{}`. But the switch is a prefab. Somebody puts it into a scene and wants to choose in the inspector what it sends. For that, a message needs a name.

**Update `VizEngine/src/VizEngine/Core/Messages.h`:**

```diff
 #include "VizEngine/Core.h"
 #include <entt/core/type_info.hpp>
 #include <entt/entity/entity.hpp>
+#include <string>
+#include <type_traits>
+#include <vector>

 namespace VizEngine
 {
 	class Scene;

+	// A message that the inspector chooses, as a field of a behaviour. Empty: none
+	struct MessageName
+	{
+		std::string Value;
+	};
+
+	// A message that has a name
+	struct MessageType
+	{
+		std::string Name;
+		int (*Send)(Scene& scene, entt::entity receiver, entt::entity sender) = nullptr;
+	};
+
 	/**
 	 * A message is a struct. A behaviour says with Receives() which ones it wants, see ComponentBuilder.
 	 */
...
 			return Deliver(scene, receiver, entt::type_id<Message>(), &message, sender);
 		}

+		/** The same for a message that somebody has chosen in the inspector. 0 without one, or if nobody knows it. */
+		static int Send(Scene& scene, entt::entity receiver, const MessageName& name, entt::entity sender = entt::null);
+
+		/**
+		 * Give a message a name, so that the inspector and files can use it. Before the first scene.
+		 * @param name Appears in files, so it must stay the same
+		 */
+		template <typename Message>
+		static void Register(const std::string& name)
+		{
+			static_assert(std::is_empty_v<Message>, "Only a message without data can have a name. Nobody could fill in the data");
+			AddType({ name, [](Scene& scene, entt::entity receiver, entt::entity sender)
+				{ return Send(scene, receiver, Message{}, sender); } });
+		}
+
+		/** All messages that have a name. */
+		static const std::vector<MessageType>& GetAll();
+
+		/** nullptr if nobody has registered this name. The log says so once. */
+		static const MessageType* Find(const std::string& name);
+
 	private:
 		static int Deliver(Scene& scene, entt::entity receiver, const entt::type_info& type, const void* message, entt::entity sender);
+		static void AddType(const MessageType& type);
 	};
 }
```

**`Register<Activate>("Activate")`** puts a name and a function into a list. The function makes an `Activate` and sends it. It is the pattern of the component registry again: here is the last place that knows the type, so here we build something that remembers it.

It works only for a message without data. Somebody who chooses `Hit` in a list has no place to say how hard. `std::is_empty_v` checks it, and the compiler says so.

**Why a struct `MessageName` and not a `std::string`?** Our fields know their type and nothing else. A `std::string` gets a text box in the inspector. A type of its own gets a list, and no typing errors.

**Why is a text in the file, and not a number?** We have a number already, the one on the label. But EnTT calculates it from the name that the *compiler* gives to the type, and each compiler has its own way to write it. A scene that was saved on Windows might have another number than the same scene on Linux. If you rename the struct, all files would be wrong. A name that we choose ourselves has neither problem, and you can read it. The price: once it is in a file, it has to stay.

**Update `VizEngine/src/VizEngine/Core/Messages.cpp`:**

```diff
 #include "ComponentRegistry.h"
 #include "VizEngine/Log.h"

+#include <algorithm>
+#include <set>
+
 namespace VizEngine
 {
+	static std::vector<MessageType> s_Types;
 	static int s_Depth = 0;             // How many Send() are running inside of each other
 	static bool s_IsDropping = false;   // There was a circle, and the first Send() has not returned yet

...
 		}
 		return count;
 	}
+
+	int Messages::Send(Scene& scene, entt::entity receiver, const MessageName& name, entt::entity sender)
+	{
+		const MessageType* type = name.Value.empty() ? nullptr : Find(name.Value);
+		return type ? type->Send(scene, receiver, sender) : 0;
+	}
+
+	const std::vector<MessageType>& Messages::GetAll() { return s_Types; }
+
+	const MessageType* Messages::Find(const std::string& name)
+	{
+		const auto type = std::find_if(s_Types.begin(), s_Types.end(), [&](const MessageType& each) { return each.Name == name; });
+		if (type != s_Types.end()) return &*type;
+
+		static std::set<std::string> s_Warned;
+		if (s_Warned.insert(name).second)
+			VP_CORE_WARN("Nobody has registered the message \"{}\". It has no effect, but it is kept", name);
+		return nullptr;
+	}
+
+	void Messages::AddType(const MessageType& type)
+	{
+		if (std::any_of(s_Types.begin(), s_Types.end(), [&](const MessageType& each) { return each.Name == type.Name; }))
+		{
+			VP_CORE_ERROR("There is already a message with the name \"{}\"", type.Name);
+			return;
+		}
+		s_Types.push_back(type);
+	}
 }
```

If you call `Send()` with a `MessageName`, the compiler has two candidates: the template would take a `MessageName` as a message of its own. But for the same match, C++ prefers an ordinary function to a template. So the right one is called.

**An unknown name** is no error. Maybe the message comes from a newer version of the game. The name stays in the field and goes back into the file, as unknown components do since **Chapter 59**. Sending it does nothing. `Find()` writes one warning per name, not one per switch.

`FieldValue` gets the new type:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff

 	// Points to one field of one component. These are the types that a field can have
 	using FieldValue = std::variant<float*, int*, bool*, std::string*, glm::vec3*,
-		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*, entt::entity*>;
+		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*, entt::entity*, MessageName*>;

 	// Limits for the mouse in the inspector. Code and files can set other values
 	struct FieldRange
```

If you compile now, there are errors in two files. That is good. Both visit a `FieldValue` with `std::visit`, and it wants an answer for *each* type. So the compiler finds every place that has to know the new one. The first is the file:

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff

 		void operator()(const bool* value) const { Object[Field.Name] = *value; }
 		void operator()(const std::string* value) const { Object[Field.Name] = *value; }
+		void operator()(const MessageName* value) const { Object[Field.Name] = value->Value; }  // Chapter 66b

 		void operator()(const glm::vec3* value) const
 		{
...
 			else Warn("a text");
 		}

+		void operator()(MessageName* value) const
+		{
+			(*this)(&value->Value);
+			if (!value->Value.empty()) Messages::Find(value->Value);  // The log says so if there is none (Chapter 66b)
+		}
+
 		void operator()(glm::vec3* value) const
 		{
 			if (!Entry.is_array() || Entry.size() != 3 ||
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.h`:**

```diff
 // VizEngine/src/VizEngine/Core/ComponentFile.h
 // Chapter 58: Component Registry — writes the components of an entity as JSON and reads them again.
 // Chapter 59: Scene Files — components that nobody has registered are kept.
+// Chapter 66b: Messages — so are messages.

 #pragma once

```

Reading a `MessageName` is reading its text. The version for `std::string*` exists already, and also complains if the file has a number there. Afterwards, we ask for the name once and ignore the answer. `Find()` writes the warning now, while the scene is loaded, and not when somebody uses the switch for the first time.

The second place is the inspector:

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
 			if (UI.Combo(Field.Name.c_str(), &current, names.data(), static_cast<int>(names.size())))
 				*value = targets[current];
 		}
+
+		// All messages that have a name (Chapter 66b)
+		void operator()(MessageName* value) const
+		{
+			const std::vector<MessageType>& types = Messages::GetAll();
+			std::vector<const char*> names = { "None" };
+			int current = 0;
+			for (const MessageType& type : types)
+			{
+				if (type.Name == value->Value) current = static_cast<int>(names.size());
+				names.push_back(type.Name.c_str());
+			}
+
+			// From a file. It stays until somebody chooses another one
+			const std::string unknown = value->Value + " (unknown)";
+			if (current == 0 && !value->Value.empty())
+			{
+				current = static_cast<int>(names.size());
+				names.push_back(unknown.c_str());
+			}
+			if (UI.Combo(Field.Name.c_str(), &current, names.data(), static_cast<int>(names.size())) && current <= static_cast<int>(types.size()))
+				value->Value = current == 0 ? "" : types[current - 1].Name;
+		}
 	};

 	void DrawField(UIManager& uiManager, entt::registry& registry, const ComponentField& field, const FieldValue& value)
```

**Update `VizEngine/src/VizEngine/GUI/Inspector.h`:**

```diff
 // Chapter 58: Component Registry — shows and edits any component that is registered.
 // Chapter 59: Scene Files — a list for a field that points to another entity.
 // Chapter 60: Prefabs — a Transform inside a copy cannot be removed.
+// Chapter 66b: Messages — a list for a field that chooses a message.

 #pragma once

```

An unknown name gets a line of its own at the end, such as `Kick (unknown)`. Without it, the list would show **None** for a switch that has a message. If you choose this line, nothing changes.

---

## Step 5: The Switch

The engine is done. Now the game:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float Velocity = 0.0f;     // Upwards, in meters per second
 };

-// A barrier across the road that the player opens and closes (Chapter 66)
+// Somebody has used a switch. The receiver decides what that means (Chapter 66b)
+struct Activate {};
+
+// Shows or hides a part of a prefab, if there is one (Chapter 66b)
+static void ShowPart(VizEngine::Scene& scene, entt::entity part, bool show)
+{
+	if (scene.GetRegistry().valid(part))
+		scene.SetEnabled(part, show);
+}
+
+// A barrier across the road (Chapter 66). A message opens and closes it (Chapter 66b)
 class Barrier : public VizEngine::Behaviour
 {
 public:
 	bool IsOpen = false;  // The arm follows. In the file, so an open barrier is open again after loading
-	float Range = 8.0f;   // How close the camera has to be, in meters
 	float Speed = 1.2f;   // Of the arm, in radians per second
 	entt::entity Arm = entt::null;
 	entt::entity Signal = entt::null;  // A light that says that the barrier works
...
 			arm->Rotation.z = GetWantedAngle();
 	}

-	void OnEnable() override { ShowSignal(true); }
-	void OnDisable() override { ShowSignal(false); }
+	void OnEnable() override { ShowPart(GetScene(), Signal, true); }
+	void OnDisable() override { ShowPart(GetScene(), Signal, false); }
+
+	void OnActivate(const Activate&, entt::entity) { IsOpen = !IsOpen; }

 	void OnFixedUpdate(float step) override
 	{
-		if (VizEngine::Engine::Get().GetActions().IsPressed("Interact") && IsCameraNear())
-			IsOpen = !IsOpen;
-
 		if (auto* arm = Find<VizEngine::Transform>(Arm))
 			arm->Rotation.z += glm::clamp(GetWantedAngle() - arm->Rotation.z, -Speed * step, Speed * step);
 	}

 private:
 	float GetWantedAngle() const { return IsOpen ? glm::radians(80.0f) : 0.0f; }
+};

-	void ShowSignal(bool show)
+// A post with a switch. It tells its target that somebody has used it, and does not know what the target is (Chapter 66b)
+class Switch : public VizEngine::Behaviour
+{
+public:
+	float Range = 4.0f;  // How close the camera has to be, in meters
+	entt::entity Target = entt::null;
+	VizEngine::MessageName Message;
+	entt::entity Light = entt::null;  // On while the camera is near enough
+
+	void OnDisable() override { ShowPart(GetScene(), Light, false); }
+
+	void OnFixedUpdate(float) override
 	{
-		if (GetScene().GetRegistry().valid(Signal))
-			GetScene().SetEnabled(Signal, show);
+		const bool isNear = IsCameraNear();
+		ShowPart(GetScene(), Light, isNear);
+		if (isNear && VizEngine::Engine::Get().GetActions().IsPressed("Interact"))
+			VizEngine::Messages::Send(GetScene(), Target, Message, GetEntity());
 	}

+private:
 	bool IsCameraNear() const
 	{
 		const entt::entity camera = GetScene().GetActiveCamera();
```

**The barrier loses its key and its `Range`.** Everything that is left is about barriers. `OnActivate()` turns `IsOpen` around, and the arm follows as before. If you want a barrier that only opens, change this one line. No switch has to know it.

**A function that receives a message has to be public.** `Register()` stands outside of the class and wants its address. It has no `override`, because the base class does not have it. But do not worry about typing errors: if the parameters are wrong, `Receives()` does not compile.

**`IsCameraNear()` has moved to the switch**, without a change. The switch looks a bit like the old barrier, and that is right. It is the part that was never about barriers.

**The light on the switch** says "press now". It is green while the camera is near enough. Why not change the color of the small lamp? All copies of a prefab share its materials (**Chapter 60**), so both switches would shine. Instead, there is a small glowing sphere with a light around the dark one, and we switch this entity on and off. The signal of the barrier works the same way, so both use `ShowPart()`.

The light *cannot* say whether the barrier is open. The switch does not know that there is a barrier. That is the other side of our idea: who does not know its receiver cannot show anything about it. Whether it is open, you see at the arm.

**`OnFixedUpdate()`** is the right place for the key, as before: each press counts once, and in a pause nothing happens.

Register everything. The message comes first, so that the name is known before a scene is loaded:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		ComponentRegistry::Register<Bounce>("Bounce")
 			.Field("InFixedSteps", &Bounce::InFixedSteps)
 			.Hidden("Velocity", &Bounce::Velocity);
+		VizEngine::Messages::Register<Activate>("Activate");  // Chapter 66b
 		ComponentRegistry::Register<Barrier>("Barrier")
 			.Field("IsOpen", &Barrier::IsOpen)
-			.Field("Range", &Barrier::Range, { 0.0f, 20.0f })
 			.Field("Speed", &Barrier::Speed, { 0.1f, 5.0f })
 			.Field("Arm", &Barrier::Arm)
-			.Field("Signal", &Barrier::Signal);
+			.Field("Signal", &Barrier::Signal)
+			.Receives<&Barrier::OnActivate>();
+		ComponentRegistry::Register<Switch>("Switch")
+			.Field("Range", &Switch::Range, { 0.0f, 20.0f })
+			.Field("Target", &Switch::Target)
+			.Field("Message", &Switch::Message)
+			.Field("Light", &Switch::Light);
 		ComponentRegistry::Register<MainLight>("MainLight");
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
 		ComponentRegistry::Register<GridCube>("GridCube").NotInInspector();      // The slider in Culling too
```

Then the files. The barrier does not look for the player any more, so its prefab loses the range:

**Update `Sandbox/assets/prefabs/barrier.prefab`:**

```diff
           "IsOpen": false,
           "Speed": 1.2,
-          "Range": 8.0,
           "Arm": "62a74c92-0760-45ce-b035-33c69a951af6",
```

If you forget it, nothing breaks: a value that nobody has registered is ignored, and gone after the next save.

The switch is a new prefab, a post with a small light:

```bash
# Windows
curl.exe -L -o Sandbox\assets\prefabs\switch.prefab https://github.com/altpsyche/vis-psyche/raw/8f1cb064c83d70840b350d55d960eb127103d53f/VizEngine/assets/prefabs/switch.prefab

# Linux
curl -L -o Sandbox/assets/prefabs/switch.prefab https://github.com/altpsyche/vis-psyche/raw/8f1cb064c83d70840b350d55d960eb127103d53f/VizEngine/assets/prefabs/switch.prefab
```

The street gets two of them. Each one says only what is its own: a name, a place, and whom it switches. The message is not there, because it is the one from the prefab:

**Update `Sandbox/assets/scenes/street.scene`:**

```diff
+    {
+      "ID": "f587bb65-f8c1-4c34-9676-3a08161143a3",
+      "Prefab": "assets/prefabs/switch.prefab",
+      "Components": {
+        "Name": {
+          "Value": "Barrier Switch"
+        },
+        "Transform": {
+          "Position": [
+            2.95,
+            0.15,
+            2.2
+          ]
+        },
+        "Switch": {
+          "Target": "99b4bdda-9aa4-4afe-8781-9678ca2c62ea"
+        }
+      }
+    },
+    {
+      "ID": "f97b4abe-de16-4350-8eb9-4e24510d6590",
+      "Prefab": "assets/prefabs/switch.prefab",
+      "Components": {
+        "Name": {
+          "Value": "Lamp Switch"
+        },
+        "Transform": {
+          "Position": [
+            -2.95,
+            0.15,
+            8.9
+          ]
+        },
+        "Switch": {
+          "Target": "df0a3485-ec0d-4cab-bb6e-f5ac3b0cb802"
+        }
+      }
+    },
     {
       "ID": "a2b21334-0ff6-5870-a524-605ed1818d5e",
```

The first `Target` is the barrier from **Chapter 66**, the second one is **Left Lamp 3**. If your barrier has another ID, write that one, or choose the **Target** in the inspector.

Start the program and try it. The post beside the barrier opens it. The post behind the barrier belongs to a lamp. Its light is green when you are near, but **F** does nothing there. The switch sends its message, the lamp has no behaviour that wants it, and `Send()` returns 0. Nothing is broken. It is only that nobody listens yet.

---

## Step 6: The Lamp

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	}
 };

+// A lamp that a message turns on and off (Chapter 66b)
+class Lamp : public VizEngine::Behaviour
+{
+public:
+	bool IsOn = true;  // Not Enabled: a behaviour that is off gets no messages
+	entt::entity Glow = entt::null;  // The light, and what is bright because of it
+
+	void OnEnable() override { ShowPart(GetScene(), Glow, IsOn); }
+	void OnUpdate(float) override { ShowPart(GetScene(), Glow, IsOn); }  // Also after a change in the inspector
+	void OnDisable() override { ShowPart(GetScene(), Glow, false); }
+
+	void OnActivate(const Activate&, entt::entity) { IsOn = !IsOn; }
+};
+
 static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";

 class Sandbox : public VizEngine::Application
...
 			.Field("Target", &Switch::Target)
 			.Field("Message", &Switch::Message)
 			.Field("Light", &Switch::Light);
+		ComponentRegistry::Register<Lamp>("Lamp")
+			.Field("IsOn", &Lamp::IsOn)
+			.Field("Glow", &Lamp::Glow)
+			.Receives<&Lamp::OnActivate>();
 		ComponentRegistry::Register<MainLight>("MainLight");
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
 		ComponentRegistry::Register<GridCube>("GridCube").NotInInspector();      // The slider in Culling too
```

And here is the point of the whole chapter: **`Switch` has not changed.** The lamp says that it wants `Activate`, and from this moment on, the second post works.

**Why `IsOn`, when every behaviour has `Enabled` already?** `Enabled` is the question whether the behaviour works at all. A lamp that sets its own `Enabled` to false gets no messages any more, and the next `Activate` cannot turn it on again. It is the problem of `Blink` from **Chapter 66**. So we need two fields: `Enabled` is false for a *broken* lamp, `IsOn` is false for a lamp that somebody has turned *off*. `IsOn` is registered, so it is in the scene file.

**Why three functions?** `OnDisable()` makes a broken lamp dark. `OnEnable()` shows what `IsOn` says, before anybody sees the lamp. And `OnUpdate()` does it again in each frame, so that the checkbox in the inspector works too. `OnActivate()` only has to change the field.

The lamp is in the scene ten times, but there is only one file to change:

**Update `Sandbox/assets/prefabs/street_lamp.prefab`:**

```diff
             1.0,
             1.0
           ]
+        },
+        "Lamp": {
+          "Enabled": true,
+          "IsOn": true,
+          "Glow": "ed4392a7-8d1f-4291-b16e-d94c875a9fb5"
         }
       }
     },
```

The post and its dark lantern are always there. **Glow** is a child with everything that shines: the light, a bulb, and a second, bright copy of the glass that hides the dark one. If we switch this one entity off, all of that is gone.

All ten lamps of the street are copies of this file, so all ten can receive `Activate` now. Only one has a switch.

---

## Step 7: Tests

```bash
# Windows
curl.exe -L -o Tests\src\MessageTests.cpp https://github.com/altpsyche/vis-psyche/raw/f0011d2e997111363d76907681dff1162a0546c4/Tests/src/MessageTests.cpp

# Linux
curl -L -o Tests/src/MessageTests.cpp https://github.com/altpsyche/vis-psyche/raw/f0011d2e997111363d76907681dff1162a0546c4/Tests/src/MessageTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/InputActionsTests.cpp
     src/SceneRuntimeTests.cpp
     src/BehaviourTests.cpp
+    src/MessageTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

As in **Chapter 66**, a behaviour writes a letter for each call. This is a message to somebody who has not started yet:

```cpp
	const entt::entity receiver = CreateReceiver();
	CHECK(Push(receiver) == 1);
	CHECK(s_Calls == "SEp");
```

Start, enable, push. The next lines call `SwitchBehaviours()` and check that the text is still the same: nobody starts twice.

The most important test is the one for circles. Two behaviours answer each other, and each one sends *twice*:

```cpp
	Get(first).InPush = [=, this](TestReceiver&) { Push(second); Push(second); };
	Get(second).InPush = [=, this](TestReceiver&) { Push(first); Push(first); };
	s_Calls.clear();
	CHECK(Push(first) == 1);
	CHECK(s_Calls == std::string(Messages::MaxDepth, 'p'));
```

Exactly 32 letters. With one `Push()` in each function, this test would also pass if we forgot to drop the rest. With two, it does not come to an end.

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

1. **The start.** Open **Scene**, and click on `street.scene`. Press **F**: nothing happens. The barrier has no key any more, and the switch beside it is almost 10 meters away.
2. **The barrier.** Fly to the switch on the left side of the road, a small gray box on a post. When you are nearer than 4 meters, a green light goes on above its button. Press **F**, and the arm goes up.

   | Closed | Open |
   |---|---|
   | ![A switch with a green light stands in front of the barrier, and the arm lies across the road](../images/66b-closed.png) | ![The same view after one message. The arm points up](../images/66b-open.png) |

   For these pictures, the camera is at (1.3, 1.7, -0.7), and the `FOV` of its `CameraLens` is 60.
3. **The lamp.** Fly under the arm, to the switch on the right side of the road. **F** turns the lamp behind it off, and on again:

   | On | Off |
   |---|---|
   | ![A street lamp shines. In front of it stands a switch with a green light](../images/66b-lamp-on.png) | ![The same lamp is dark. The green light of the switch is still on](../images/66b-lamp-off.png) |

   Here, the camera is at (-0.9, 1.7, 6.7), also with 60.
4. **The inspector.** Open **Scene Objects**, and select **Barrier Switch**:

   ![The inspector with the section Switch: Enabled, Range, Target with the value Barrier, Message with the value Activate, and Light](../images/66b-switch.png)

   Set **Target** to **Left Lamp 1**. Now this post turns on a lamp. Nobody has written a line of code for that. Set it back to **Barrier**.
5. **No message.** Set **Message** to **None**. The green light still comes, but **F** does nothing. Set it back to **Activate**.
6. **A broken barrier.** Select **Barrier**, and clear **Enabled**. Its red light goes out, and **F** at the switch does nothing. The switch does not know that, so its green light is still on.
7. **By hand.** Select **Left Lamp 3**, and click on **IsOn**. That does the same as the switch.
8. **An unknown name.** In `street.scene`, find `Barrier Switch`, and give it a message of its own:

   ```json
   "Switch": {
     "Message": "Kick",
     "Target": "99b4bdda-9aa4-4afe-8781-9678ca2c62ea"
   }
   ```

   Click on `street.scene` again to load it. The log says once:

   ```
   Nobody has registered the message "Kick". It has no effect, but it is kept
   ```

   In the inspector, the name is still there, and **F** does nothing at this post:

   ![The same section. The field Message has the value Kick, with the word unknown behind it in brackets](../images/66b-unknown.png)

   Take the line out of the file, and load the scene again. The switch works.

### What does it cost?

One message to one entity, on a Ryzen 9 7950X3D:

| | Release | Debug |
|---|---|---|
| A direct call of the function | 3 ns | 0.2 µs |
| `Send()` with a struct | 26 ns | 1.0 µs |
| `Send()` with a name | 33 ns | 1.2 µs |

So a thousand messages in one frame take 0.03 milliseconds in a release build. Nearly all of it is the way through the list of all component types. For switches, hits and doors, that does not matter. If 10000 objects tell each other something in every frame, write a system.

---

## Limits of the Method

- **Two messages need two functions with different names.** With `OnMessage(const Activate&, ...)` and `OnMessage(const Hit&, ...)`, `&Door::OnMessage` could be either of them, and the compiler gives up.
- **`Send()` counts functions, not behaviours.** A class that receives the same message with two functions counts twice.
- **Somebody who may not start misses the message.** If a behaviour is New or Off while another one ends, it does not get what that one sends. Nobody sends it again later.
- **A circle is stopped, not undone.** The first 32 messages have arrived.
- **A message from the inspector has no data.** The receiver knows only what happened, and who has sent it.
- **What is saved while it is switched off still shines.** Clear **Enabled** of a lamp, save the scene, and load it. The lamp shines, although its behaviour is off. It has never started, so there is no `OnDisable()`. It is the same with the light of the barrier. The light of the switch does not have this problem, because it is off in its prefab.
- **While the game is stopped, no lamp follows its `IsOn`**, because behaviours do not run then.
- **Two switches near you both send.** Ours are 9.8 meters apart, so it never happens here. To choose the one that you *look at*, the game would need to know what is in front of the camera.
- **Only on the main thread.** `Send()` has no protection against two threads at the same time.
- **A message goes to one entity.** If you want to tell something to everybody, go through them in a loop, as a system does.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `Send()` returns 0 | No `Receives()` for this message, the receiver is off, or the behaviour is on a child and not on this entity | Check `Register()`, and the target |
| `Send()` returns 0 for everybody | The game is stopped, or the scene is being cleared | Send while the game runs |
| `no matching function for call to 'AddReceiver'` | The function has other parameters | `void OnHit(const Hit& hit, entt::entity sender)` |
| `is private within this context` | The function that receives is private | Make it public |
| `Only a message without data can have a name` | `Messages::Register<Hit>()` | Send it from code. Only an empty struct can have a name |
| `Only a behaviour can receive messages` | `Receives()` for a component that is a simple struct | Inherit from `Behaviour` |
| `Nobody has registered the message` although it is registered | `Messages::Register()` comes after the first scene was loaded, or the name is written in another way | Register it in `OnCreate()`, and compare the text |
| `32 messages inside of each other` | Two behaviours answer each other | Compare `sender` with your partner, and do not send it back |
| A lamp cannot be turned on again | The message clears `Enabled` | A field of its own, such as `IsOn` |
| `SendMessageA` in an error on Windows | A function with the name `SendMessage()` | Another name. This one is a macro in `Windows.h` |

---

## Milestone

**Chapter 66b Complete — Messages**

At this point, your engine has:

**Messages** as simple structs, which arrive at once and only where somebody wants them.

**A receiver that is ready**: it is started first if it has to be, and never while something ends.

**Protection against circles**, also against those that branch.

**Names for messages**, so that the inspector and files can choose them.

**One switch** for a barrier, for a lamp, and for everything that you will add.

---

## Exercises

1. **Three times, then once.** Write a behaviour that counts the messages that it receives, and passes every third one on to its own target. Put it between a switch and a barrier. *Check:* neither the switch nor the barrier has to change.
2. **Lights out.** Write a message `Nightfall`, and a behaviour that sends it once to each lamp when the hour passes 18. The lamps switch themselves on. *Check:* turn all lamps off and let the days run quickly. Turn one lamp off with **IsOn** and another one with **Enabled**, and predict which of them gets the message.

---

## What's Next

A real barrier does not wait for a second press. It opens, stays up for three seconds, and closes by itself. With what we have, that needs a field that counts the time, and a field for what comes next. With each part of the story, there are more of them.

**Chapter 66c: Timers and Coroutines** lets a behaviour wait in the middle of a function.

> **Next:** [Chapter 66c: Timers and Coroutines](66c_TimersAndCoroutines.md)

> **Previous:** [Chapter 66: Behaviours](66_Behaviours.md)

> **Index:** [Table of Contents](INDEX.md)
