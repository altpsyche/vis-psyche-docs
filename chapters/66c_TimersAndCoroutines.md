\newpage

# Chapter 66c: Timers and Coroutines

Our barrier opens when somebody uses the switch, and stays open until somebody uses it again. In this chapter, it closes by itself: it goes up, waits three seconds, waits until nobody is in the way, and comes down. For that, a behaviour learns to wait, first with a timer, and then in the middle of a function.

---

## Introduction

Open `street.scene`, press **F** at the switch, and fly on. The barrier stays open behind you. A real one would close. We want this story:

1. The arm goes up.
2. It stays there for three seconds.
3. It waits until nobody stands under it.
4. The arm comes down.
5. While the arm moves, the red light blinks.

It is easy to say in five lines. Now let us write it with what we have. `OnFixedUpdate()` runs many times, and each time it has to know how far the story has come. So we need a field for the time, and a field for what comes next:

```cpp
enum class Part { Closed, GoesUp, Waits, ComesDown };
Part m_Part = Part::Closed;
float m_TimeLeft = 0.0f;

void OnFixedUpdate(float step) override
{
	switch (m_Part)
	{
	case Part::Closed:
		break;
	case Part::GoesUp:
		if (TurnArm(step)) break;       // Still on its way
		m_Part = Part::Waits;
		m_TimeLeft = 3.0f;
		break;
	case Part::Waits:
		m_TimeLeft -= step;
		if (m_TimeLeft > 0.0f || IsCameraInTheWay()) break;
		IsOpen = false;
		m_Part = Part::ComesDown;
		break;
	case Part::ComesDown:
		if (!TurnArm(step)) m_Part = Part::Closed;
		break;
	}
}
```

This works, and the light does not even blink yet. But try to read the story in it. "First up, then three seconds, then down" is not written anywhere. You have to put it together from the places where `m_Part` changes. Each new part needs a new name, a new `case`, and often a new field.

**This chapter's solution**: a *coroutine*. It is the same story, written from top to bottom:

```cpp
VizEngine::Task OpenAndClose()
{
	co_await MoveArm();
	co_await VizEngine::Seconds{ 3.0f };
	co_await VizEngine::Until{ [this] { return !IsCameraInTheWay(); } };
	IsOpen = false;
	co_await MoveArm();
}
```

This function takes more than five seconds. The game does not stand still during this time. At each `co_await`, the function stops, and the engine draws many frames. Then the function goes on in the next line.

The idea to keep from this chapter: **a coroutine is a function that can stop in the middle and go on in a later frame. Its local variables stay alive.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **Behaviour** update | `After()` and `Every()` for timers, `Run()` for coroutines, `Stop()` and `StopAll()`. |
| **Task.h** | `Task`, the type that a coroutine returns, and what it can wait for: `Seconds`, `NextFrame`, `NextStep`, `Until`, and another `Task`. |
| **SceneRuntime** update | Lets everything that waits go on, directly before the update of its behaviour. |
| **SandboxApp.cpp** update | The barrier as a story, and a light that blinks. |
| **barrier.prefab** update | The new field `Range`. |
| **TaskTests.cpp** | 28 tests. |

---

## Background

### An ordinary function cannot stop

When you call a function, its local variables get a place on the *stack*. When it returns, this place is free, and the next call uses it. So a function that returns in the middle has forgotten everything. It cannot go on. It can only start again.

A coroutine has a place of its own for its local variables. It is not on the stack, it is an object on the heap, and it is called the *coroutine frame*. (Do not mix it up with a frame of the game.) In this object, there is also a note about the line where the function has stopped. So it can return to its caller, and somebody can let it go on later.

C++ has had coroutines since C++20. You do not have to mark such a function. **If `co_await` is somewhere in it, it is a coroutine.**

### Try it

This is a complete program without our engine. If you like, write it into a file outside of the project, `coroutine.cpp`:

```cpp
#include <coroutine>
#include <exception>
#include <iostream>

struct Task
{
	struct promise_type
	{
		Task get_return_object() { return { std::coroutine_handle<promise_type>::from_promise(*this) }; }
		std::suspend_always initial_suspend() noexcept { return {}; }
		std::suspend_always final_suspend() noexcept { return {}; }
		void return_void() {}
		void unhandled_exception() { std::terminate(); }
	};
	std::coroutine_handle<promise_type> Coroutine;
};

Task Count()
{
	for (int i = 1; i <= 3; i++)
	{
		std::cout << "  Count: " << i << "\n";
		co_await std::suspend_always{};  // Stop here
	}
	std::cout << "  Count: done\n";
}

int main()
{
	Task task = Count();
	std::cout << "main: nothing has run yet\n";
	while (!task.Coroutine.done())
	{
		std::cout << "main: go on\n";
		task.Coroutine.resume();
	}
	task.Coroutine.destroy();
}
```

Compile it with `g++ -std=c++20 coroutine.cpp` or `cl /std:c++20 /EHsc coroutine.cpp`. It prints:

```
main: nothing has run yet
main: go on
  Count: 1
main: go on
  Count: 2
main: go on
  Count: 3
main: go on
  Count: done
```

Look at the first line. **We have called `Count()`, and nothing of it has run.** The call only made the coroutine frame and gave us a `Task`. Then `main()` and `Count()` take turns. `resume()` jumps into the function, and `co_await` jumps back out. And look at `i`. It counts from 1 to 3, although `Count()` was left in between.

### What the compiler makes of it

There is no magic behind it. The compiler turns the function into an object. If we wrote it by hand, it would look about like this:

```cpp
struct CountFrame
{
	int i = 0;      // The local variable
	int Place = 0;  // Where to go on

	void Resume()
	{
		switch (Place)
		{
		case 0:
			for (i = 1; i <= 3; i++)
			{
				std::cout << "  Count: " << i << "\n";
				Place = 1;
				return;  // co_await
		case 1:;
			}
			std::cout << "  Count: done\n";
			Place = -1;
		}
	}
};
```

The local variable `i` is a field now, so it stays. `Place` is the note about where to go on. `co_await` has become "write down the place, and return". A `case` in the middle of a loop looks strange, but C++ allows it, and this code really works.

Compare it with the `switch` from the introduction. It is the same thing! `Place` is our `m_Part`. So the object with all its parts is still there. But now the compiler writes it, and we write the story.

### Who does what

Three things belong to a coroutine:

| Thing | What it is | In our engine |
|---|---|---|
| The *frame* | The object that the compiler makes: local variables, copies of the parameters, the place | You never see it |
| The *promise* | A part of the frame that *we* write. The compiler calls its functions at the start, at each `co_await`, and at the end | `Task::promise_type` |
| The *handle* | A pointer to the frame, with `resume()`, `done()` and `destroy()` | Inside of `Task` |

The promise is the difficult word. Think of it as the desk where the coroutine and its caller leave notes for each other. The coroutine writes "I wait for three seconds". The caller reads it, and knows when to come back.

```mermaid
flowchart LR
    A["Engine, in each frame:<br/>is it time?"] -->|"yes: resume()"| B["The function runs"]
    B -->|"co_await: leaves a note, stops"| A
    B -->|"last line"| C["The frame is destroyed"]
```

### It is not a thread

A coroutine does not run at the same time as anything else. It runs on the main thread, when the engine calls `resume()`, and until its next `co_await`. Between two `co_await`, nobody can interrupt it. So you need no locks.

This has another side. **A loop without `co_await` inside does not wait, it blocks.** `while (IsCameraInTheWay()) {}` never comes to an end, because the camera cannot move until the function gives control back. The whole program stops.

---

## Step 1: Timers

Before we build a `Task` for the engine, there is something simpler, and you will need it often: call this function in three seconds. With it, the behaviour also gets the list that the coroutines will use later.

**Update `VizEngine/src/VizEngine/Core/Behaviour.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Behaviour.h
 // Chapter 66: Behaviours — game logic for a single entity, with functions that the engine calls.
 // Chapter 66b: Messages — they can start a behaviour, except while one ends.
+// Chapter 66c: Timers and Coroutines — a behaviour can wait, and go on later.

 #pragma once

 #include "VizEngine/Core.h"
 #include "VizEngine/Core/Scene.h"
 #include <entt/entity/registry.hpp>
+#include <functional>
+#include <list>
+#include <memory>

 namespace VizEngine
 {
...
 			return registry.valid(entity) ? registry.try_get<Component>(entity) : nullptr;
 		}

+		// ----- Waiting (Chapter 66c) -----
+		// All of it stands still while the behaviour is off, and goes on when it is on again. It is
+		// not saved and not copied, so OnStart() has to begin it again.
+
+		/** Call a function once, before the first OnUpdate() after this time of the game. */
+		int After(float seconds, std::function<void()> function);
+
+		/** Call a function again and again, but at most once per frame. */
+		int Every(float seconds, std::function<void()> function);
+
 		// For the engine

 		BehaviourState GetState() const { return m_State; }
...
 		 */
 		bool End(bool restart = false);

+		/** Before each OnFixedUpdate() and each OnUpdate() (Chapter 66c). */
+		void GoOn(float deltaTime, bool isFixedStep);
+
+		/** False: nothing waits in any behaviour, so nobody has to look. */
+		static bool IsAnyWaiting();
+
 	private:
+		// A timer (Chapter 66c)
+		struct Waiting
+		{
+			int Number = 0;
+			std::function<void()> Function = nullptr;
+			float Time = 0.0f;                         // Until the next call
+			float Interval = 0.0f;
+			bool Repeats = false;
+		};
+		using WaitingList = std::list<Waiting>;  // Nothing in it moves when others come and go
+
+		int Add(Waiting waiting);
+		WaitingList::iterator Erase(WaitingList::iterator waiting);
+
 		Scene* m_Scene = nullptr;
 		entt::entity m_Entity = entt::null;
 		BehaviourState m_State = BehaviourState::New;
+		std::unique_ptr<WaitingList> m_Waiting;  // Only a pointer, because most behaviours never wait
 	};
 }
```

A behaviour will write `After(3.0f, [this] { IsOpen = false; });`. `std::function` can keep any function without parameters, also a lambda with everything that it has captured.

**Why a pointer to the list, and not the list?** Most behaviours never wait. The pointer costs 8 bytes in each of them. The list itself is made when somebody waits for the first time.

**Why `std::list`?** We go through it and call functions, and each of these functions can add something new. A `std::vector` that has to grow moves all its elements to another place, and with them the function that runs at this moment. In a `std::list`, each element stays where it is.

**Update `VizEngine/src/VizEngine/Core/Behaviour.cpp`:**

```diff

 namespace VizEngine
 {
+	// Chapter 66c
+	static int s_LastNumber = 0;
+	static int s_WaitingCount = 0;
+
 	void Behaviour::SwitchOn(Scene& scene, entt::entity entity)
 	{
 		m_Scene = &scene;
...
 		if (restart) m_State = BehaviourState::New;
 		return hasStarted;
 	}
+
+	// =========================================================================
+	// Waiting (Chapter 66c)
+	// =========================================================================
+
+	int Behaviour::After(float seconds, std::function<void()> function)
+	{
+		return Add({ .Function = std::move(function), .Time = seconds });
+	}
+
+	int Behaviour::Every(float seconds, std::function<void()> function)
+	{
+		return Add({ .Function = std::move(function), .Time = seconds, .Interval = seconds, .Repeats = true });
+	}
+
+	int Behaviour::Add(Waiting waiting)
+	{
+		if (m_State == BehaviourState::Ended) return 0;  // OnDestroy() is too late
+
+		if (!m_Waiting) m_Waiting = std::make_unique<WaitingList>();
+		waiting.Number = ++s_LastNumber;
+		m_Waiting->push_back(std::move(waiting));
+		s_WaitingCount++;
+		return s_LastNumber;
+	}
+
+	Behaviour::WaitingList::iterator Behaviour::Erase(WaitingList::iterator waiting)
+	{
+		s_WaitingCount--;
+		return m_Waiting->erase(waiting);
+	}
+
+	void Behaviour::GoOn(float deltaTime, bool isFixedStep)
+	{
+		if (!m_Waiting) return;
+
+		const int last = s_LastNumber;  // What comes from now on waits for the next time
+		for (auto each = m_Waiting->begin(); each != m_Waiting->end() && each->Number <= last;)
+		{
+			bool isOver = false;
+			if (!isFixedStep && (each->Time -= deltaTime) <= 0.0f)
+			{
+				each->Time += each->Interval;  // With the rest, or it would get slower with each call
+				if (each->Time <= 0.0f) each->Time = each->Interval;  // A frame was too long. What is missed is missed
+				isOver = !each->Repeats;
+				each->Function();
+			}
+			each = isOver ? Erase(each) : std::next(each);
+		}
+	}
+
+	bool Behaviour::IsAnyWaiting() { return s_WaitingCount > 0; }
 }
```

**`Add()`** gives each entry a number that nobody else in the whole program has. We need it for stopping. In the state Ended, nothing can be added, and the answer is 0. An `OnDestroy()` that starts a timer would leave something behind that never gets its turn.

**`GoOn()`** is the heart. Go through it slowly:

- **`last`** is the number of the newest entry at the beginning. If a function adds another one, its number is higher, and the loop ends before it. So what is new waits for the next frame. Without this, a function that starts itself again with `After(0.0f, ...)` would never come to an end.
- **`isFixedStep`**: timers count only in frames. The time of the fixed steps is a part of the time of the frames, so counting both would count it twice.
- **`each->Time += each->Interval`** and not `=`. Imagine a call every 0.1 seconds, with 0.0625 seconds per frame. After two frames, 0.125 seconds are over, and 0.025 too many. `+=` keeps this rest, and the next call comes a little earlier. With `=`, we would lose the rest each time, and get a call every 0.125 seconds.
- **At most one call per frame.** After a very long frame, an `Every(0.01f, ...)` would have to catch up with many calls. We forget what is missed. This is also what makes `Every(0.0f, ...)` work: it calls once per frame.

And who calls `GoOn()`? The runtime, directly before the update of the same behaviour:

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.cpp`:**

```diff
 		{
 			const bool hasFunction = phase == Phase::FixedStep ? type.HasFixedUpdate
 				: phase == Phase::Update ? type.HasUpdate : type.HasLateUpdate;
-			if (!hasFunction) continue;
+			// If something waits anywhere, look at every class (Chapter 66c)
+			const bool canWait = type.FindBehaviour && phase != Phase::LateUpdate && Behaviour::IsAnyWaiting();
+			if (!hasFunction && !canWait) continue;

 			ForEachBehaviour(m_Scene, type, timer, [phase, deltaTime](Behaviour& behaviour, entt::entity)
 			{
 				if (behaviour.GetState() != BehaviourState::On) return;
+				if (phase != Phase::LateUpdate) behaviour.GoOn(deltaTime, phase == Phase::FixedStep);
 				if (phase == Phase::FixedStep) behaviour.OnFixedUpdate(deltaTime);
 				else if (phase == Phase::Update) behaviour.OnUpdate(deltaTime);
 				else behaviour.OnLateUpdate(deltaTime);
```

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.h`:**

```diff
 // Chapter 65: Scene Runtime — the active scene, and the systems that run in each frame.
 // Chapter 66: Behaviours — starts them, and runs them before the systems.
 // Chapter 66b: Messages — the scene has to know that the game is stopped.
+// Chapter 66c: Timers and Coroutines — what waits in a behaviour goes on before its update.

 #pragma once

...
 		 */
 		void SwitchBehaviours(CPUTimer* timer = nullptr);

-		/** First the behaviours, then the systems. */
+		/** First the behaviours, each one after what waits in it (Chapter 66c), then the systems. */
 		void RunSystems(Phase phase, float deltaTime, CPUTimer* timer = nullptr);

 		/** Everything between the input and the picture, except for the fixed steps. */
```

**The line with `BehaviourState::On` was there already**, and now it does a second job. A behaviour that is off gets no `GoOn()`, so its timers stand still. When it is on again, they go on with the time that was left. The rule is simple: who is off does nothing, and waiting is something too.

**Until now, the runtime left out a class without an update function.** But such a class can have a timer. So if anything waits anywhere, the runtime visits all classes of behaviours. `IsAnyWaiting()` looks at one number for the whole program, and as long as it is 0, nothing costs more than before. For a class without `OnUpdate()`, the call after `GoOn()` reaches the empty function of the base class.

It compiles, but do not use it yet. If a behaviour is removed while a timer waits, nobody counts down. And nobody can stop a timer.

---

## Step 2: Stopping, and the End

**Update `VizEngine/src/VizEngine/Core/Behaviour.h`:**

```diff
 		}

 		// ----- Waiting (Chapter 66c) -----
-		// All of it stands still while the behaviour is off, and goes on when it is on again. It is
-		// not saved and not copied, so OnStart() has to begin it again.
+		// All of it stands still while the behaviour is off, and goes on when it is on again. It ends between
+		// OnDisable() and OnDestroy(). It is not saved and not copied, so OnStart() has to begin it again.
+		// The numbers are for Stop(), and never 0.

 		/** Call a function once, before the first OnUpdate() after this time of the game. */
 		int After(float seconds, std::function<void()> function);
...
 		/** Call a function again and again, but at most once per frame. */
 		int Every(float seconds, std::function<void()> function);

+		/**
+		 * It never goes on. If it runs at the moment, only after it has returned. Does nothing with 0,
+		 * or if it is already over.
+		 */
+		void Stop(int number);
+		void StopAll();
+
 		// For the engine

 		BehaviourState GetState() const { return m_State; }
...
 		// A timer (Chapter 66c)
 		struct Waiting
 		{
-			int Number = 0;
+			int Number = 0;                            // 0: stopped
 			std::function<void()> Function = nullptr;
 			float Time = 0.0f;                         // Until the next call
 			float Interval = 0.0f;
 			bool Repeats = false;
+			bool IsRunning = false;
 		};
 		using WaitingList = std::list<Waiting>;  // Nothing in it moves when others come and go

```

**Update `VizEngine/src/VizEngine/Core/Behaviour.cpp`:**

```diff
 #include "Behaviour.h"

 #include <utility>
+#include <vector>

 namespace VizEngine
 {
...
 		{
 			const Scene::HoldRemovals hold(*m_Scene, true);
 			if (before == BehaviourState::On) OnDisable();
+			StopAll();  // Chapter 66c
 			OnDestroy();
 		}
+		else
+			StopAll();  // Also what is left after an exception in OnDisable()
 		if (restart) m_State = BehaviourState::New;
 		return hasStarted;
 	}
...

 	Behaviour::WaitingList::iterator Behaviour::Erase(WaitingList::iterator waiting)
 	{
+		// First the content: what the function has captured can stop others when it goes, also the next one in the list
+		waiting->Number = 0;
+		waiting->Function = nullptr;
 		s_WaitingCount--;
 		return m_Waiting->erase(waiting);
 	}

+	void Behaviour::Stop(int number)
+	{
+		if (number == 0 || !m_Waiting) return;
+		for (auto each = m_Waiting->begin(); each != m_Waiting->end(); ++each)
+		{
+			if (each->Number != number) continue;
+			each->Number = 0;
+			if (!each->IsRunning) Erase(each);  // Else GoOn() does it. Nobody can destroy the function that runs
+			return;
+		}
+	}
+
+	void Behaviour::StopAll()
+	{
+		if (!m_Waiting) return;
+		std::vector<int> numbers;  // Each Stop() can stop others too
+		for (const Waiting& each : *m_Waiting) numbers.push_back(each.Number);
+		for (int number : numbers) Stop(number);
+	}
+
 	void Behaviour::GoOn(float deltaTime, bool isFixedStep)
 	{
 		if (!m_Waiting) return;
...
 		for (auto each = m_Waiting->begin(); each != m_Waiting->end() && each->Number <= last;)
 		{
 			bool isOver = false;
-			if (!isFixedStep && (each->Time -= deltaTime) <= 0.0f)
+			each->IsRunning = true;
+			try
+			{
+				if (!isFixedStep && (each->Time -= deltaTime) <= 0.0f)
+				{
+					each->Time += each->Interval;  // With the rest, or it would get slower with each call
+					if (each->Time <= 0.0f) each->Time = each->Interval;  // A frame was too long. What is missed is missed
+					isOver = !each->Repeats;
+					each->Function();
+				}
+			}
+			catch (...)
 			{
-				each->Time += each->Interval;  // With the rest, or it would get slower with each call
-				if (each->Time <= 0.0f) each->Time = each->Interval;  // A frame was too long. What is missed is missed
-				isOver = !each->Repeats;
-				each->Function();
+				Erase(each);  // It cannot go on
+				throw;
 			}
-			each = isOver ? Erase(each) : std::next(each);
+			each->IsRunning = false;
+			each = isOver || each->Number == 0 ? Erase(each) : std::next(each);
 		}
 	}

```

**What runs cannot be destroyed.** A timer may stop itself: `Every(0.5f, [this] { if (IsDone()) Stop(m_Timer); })`. If `Stop()` deleted the entry at once, the lambda would be gone, with its `this`, while it still runs. So `Stop()` looks at `IsRunning`. If it is set, the entry only gets the number 0, as a mark. After the function has returned, `GoOn()` sees the mark and removes the entry.

It also works when the way is longer: the timer sends a message, the receiver sends one back, and *that* function calls `Stop()`. The entry still knows that it runs.

**First the content, then the place in the list.** `Erase()` empties the entry before it takes it out. Why not simply `m_Waiting->erase(waiting)`? What a lambda has captured is destroyed together with it, and a destructor can do anything. It can also call `Stop()` for the next entry. `erase()` tells us which entry comes next, and it may have looked that up *before* the destructor ran. We would go on with an entry that is gone. In our order, all destructors have run before anybody asks who is next. And because the number is 0 by then, nobody finds this entry a second time.

**`StopAll()`** has the same problem, so it writes down the numbers first. `Stop()` with the number of an entry that is gone does nothing.

**`End()`** calls it between `OnDisable()` and `OnDestroy()`. Then everything of the behaviour is still there. The `else` is for a behaviour that has never started, and for one whose `OnDisable()` has thrown an exception.

**`catch (...)`** removes the timer that has thrown, and lets the exception go on. As before, an error in a behaviour goes up to the engine.

Now the barrier can close:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	void OnEnable() override { ShowPart(GetScene(), Signal, true); }
 	void OnDisable() override { ShowPart(GetScene(), Signal, false); }

-	void OnActivate(const Activate&, entt::entity) { IsOpen = !IsOpen; }
+	void OnActivate(const Activate&, entt::entity)
+	{
+		Stop(m_Timer);
+		IsOpen = true;
+		m_Timer = After(3.0f, [this] { IsOpen = false; });
+	}

 	void OnFixedUpdate(float step) override
 	{
...

 private:
 	float GetWantedAngle() const { return IsOpen ? glm::radians(80.0f) : 0.0f; }
+
+	int m_Timer = 0;
 };

 // A post with a switch. It tells its target that somebody has used it, and does not know what the target is (Chapter 66b)
```

`Stop(m_Timer)` comes first. If somebody uses the switch again after two seconds, the old timer has to go, or the barrier would close one second later. The first time, `m_Timer` is 0, and `Stop(0)` does nothing.

Compile, start, and use the switch. The arm goes up, and a moment later it comes down again. You could stop reading here, and for many things a timer is all you need.

### Where timers get hard

But look closer. The three seconds begin when you press **F**, not when the arm is up. The arm needs almost 1.2 seconds for its way, so it stays up for less than two. And if you stand under it, it comes down on your head. Let us repair both, with timers:

```cpp
	m_Timer = After(1.2f, [this]                 // The arm is up now, we hope
	{
		m_Timer = After(3.0f, [this]
		{
			m_Timer = Every(0.0f, [this]         // Ask in each frame
			{
				if (IsCameraInTheWay()) return;
				Stop(m_Timer);
				IsOpen = false;
			});
		});
	});
```

Each "and then" is one level deeper. The 1.2 is wrong as soon as somebody changes `Speed`. A loop over several parts is hard to write, and so is a local variable that all of them share. A timer is good for *one* thing that comes later. For a story, we want one function.

---

## Step 3: A Function That Stops

**Create `VizEngine/src/VizEngine/Core/Task.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Task.h
// Chapter 66c: Coroutines — a function that can stop in the middle and go on in a later frame.

#pragma once

#include <coroutine>
#include <exception>
#include <utility>

namespace VizEngine
{
	// What a Task can wait for, such as: co_await NextFrame{};
	struct NextFrame {};

	/**
	 * What a function returns that contains co_await. The call alone runs nothing of it.
	 * Give the Task to Behaviour::Run().
	 *
	 * Parameters by value: what a reference points to can be gone when the function goes on.
	 * For the same reason, no lambda with captures.
	 */
	class [[nodiscard]] Task
	{
	public:
		struct promise_type;  // The compiler looks for this name
		using Coroutine = std::coroutine_handle<promise_type>;

		Task(Task&& other) noexcept : m_Coroutine(std::exchange(other.m_Coroutine, nullptr)) {}
		~Task() { if (m_Coroutine) m_Coroutine.destroy(); }  // Also its local objects, if it still waits

		/**
		 * Go on. The first call starts it. An exception of the function comes out here.
		 * @return True if the function has come to its end
		 */
		bool GoOn();

	private:
		explicit Task(Coroutine coroutine) : m_Coroutine(coroutine) {}

		Coroutine m_Coroutine;
	};

	/**
	 * Lives as long as the coroutine. The compiler calls these functions, so their names are fixed.
	 */
	struct Task::promise_type
	{
		std::exception_ptr Error;

		Task get_return_object()
		{
			return Task(Coroutine::from_promise(*this));
		}
		std::suspend_always initial_suspend() noexcept { return {}; }  // Do not start yet
		void return_void() {}
		void unhandled_exception() { Error = std::current_exception(); }

		// ----- co_await -----

		std::suspend_always await_transform(NextFrame) { return {}; }  // Stop here, and return to GoOn()

		// ----- The end -----

		std::suspend_always final_suspend() noexcept { return {}; }
	};

	inline bool Task::GoOn()
	{
		m_Coroutine.resume();  // Returns when it waits again, or at the end
		if (!m_Coroutine.done()) return false;
		if (m_Coroutine.promise().Error) std::rethrow_exception(m_Coroutine.promise().Error);
		return true;
	}
}
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/ComponentRegistry.h
     src/VizEngine/Core/Behaviour.h
     src/VizEngine/Core/Messages.h
+    src/VizEngine/Core/Task.h
     src/VizEngine/Core/ComponentFile.h
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/ComponentRegistry.h"
 #include "VizEngine/Core/Behaviour.h"
 #include "VizEngine/Core/Messages.h"
+#include "VizEngine/Core/Task.h"
 #include "VizEngine/Core/ComponentFile.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneFile.h"
```

It is the `Task` of our small program, with better manners. Most of the names are not our choice. The compiler looks for them. Imagine that somebody calls `MoveArm()`, a coroutine that returns a `Task`. Then this happens, in this order:

1. The compiler has seen `co_await` in the function, and uses `Task::promise_type`. It makes the frame on the heap, with the promise in it, and copies the parameters into it.
2. **`get_return_object()`** makes what the caller gets. `from_promise()` turns the address of the promise into a handle of the frame.
3. **`initial_suspend()`** decides whether the function starts at once. `std::suspend_always` means: stop here. So the caller has the `Task` in its hands before the first line runs, and it decides when to begin.
4. `GoOn()` calls `resume()`, and the function runs to its first `co_await`.
5. **`await_transform(NextFrame)`** is called for `co_await NextFrame{}`. It also returns `suspend_always`, so the function stops, and `resume()` returns.
6. At the end of the function, the compiler calls **`return_void()`**, or **`unhandled_exception()`** if something was thrown.
7. **`final_suspend()`** stops once more. Without this last stop, the frame would destroy itself, and our handle would point to nothing. So it waits until we have asked `done()`, and have read the error.

**The `Task` owns the frame.** Its destructor destroys it, also if the function has stopped in the middle. Then *its local variables are destroyed too*, as if it had returned at this place. Remember this, we will use it in Step 8. There can be only one owner, so a `Task` can be moved, but not copied.

**An exception** does not fly straight to the caller. `unhandled_exception()` puts it into the promise. `GoOn()` takes it out and throws it again. In Step 5, you will see why we want it to wait there.

**`[[nodiscard]]`** finds a mistake that everybody makes once. `MoveArm();` alone makes a coroutine, runs nothing of it, and destroys it again. With this word, the compiler warns.

### Two rules for safety

**Parameters by value.** The frame has copies of all parameters. But the copy of a reference is a reference:

```cpp
Task Say(const std::string& text) { co_await NextFrame{}; VP_INFO("{}", text); }  // Wrong

Run(Say("Hello"));  // The std::string is gone at the end of this line
```

In the next frame, `text` points to memory that belongs to nobody. Write `std::string text`, and the frame has a text of its own.

**No lambda with captures as a coroutine.** This is the same mistake, but harder to see. What a lambda has captured belongs to the lambda object, and *not* to the frame:

```cpp
Run([this]() -> Task { co_await NextFrame{}; IsOpen = false; }());  // Wrong
```

The lambda is gone at the end of the line, and with it the captured `this`. Use a member function. There, `this` is the behaviour itself, and it lives longer than its coroutines.

This is only about a lambda that *is* a coroutine, so one with `co_await` in it. The lambdas for `After()`, `Every()` and `Until` have none, and the engine keeps them for as long as it needs them. They may capture what they like.

---

## Step 4: What It Can Wait For

A frame is not enough. We want to wait for a time, for a fixed step, and for a condition:

| Code | Goes on | In a pause |
|---|---|---|
| `co_await Seconds{ 3.0f }` | When this much time of the game has passed | Stands still |
| `co_await NextFrame{}` | In the next frame | Goes on, as `OnUpdate(0)` |
| `co_await Until{ condition }` | When the condition is true. It is asked once per frame | Goes on |
| `co_await NextStep{}` | In the next fixed step (**Chapter 63b**) | Stands still, because there are no steps |

**Update `VizEngine/src/VizEngine/Core/Task.h`:**

```diff

 #include <coroutine>
 #include <exception>
+#include <functional>
 #include <utility>

 namespace VizEngine
 {
-	// What a Task can wait for, such as: co_await NextFrame{};
-	struct NextFrame {};
+	// What a Task can wait for, such as: co_await Seconds{ 3.0f };
+	// It goes on directly before OnUpdate(), and after NextStep directly before OnFixedUpdate()
+
+	struct Seconds { float Value = 0.0f; };                 // Time of the game, so a pause stops it. 0 is the same as NextFrame
+	struct NextFrame {};                                    // Also in a pause, as OnUpdate()
+	struct NextStep {};                                     // The next fixed step (Chapter 63b)
+	struct Until { std::function<bool()> Condition; };      // Asks once per frame, for the first time in the next one

 	/**
 	 * What a function returns that contains co_await. The call alone runs nothing of it.
...
 		~Task() { if (m_Coroutine) m_Coroutine.destroy(); }  // Also its local objects, if it still waits

 		/**
-		 * Go on. The first call starts it. An exception of the function comes out here.
+		 * Go on if the time has come. The first call starts it. An exception of the function comes out here.
+		 * @param isFixedStep Where the call comes from: before a fixed step, or before the update of a frame
 		 * @return True if the function has come to its end
 		 */
-		bool GoOn();
+		bool GoOn(float deltaTime, bool isFixedStep);

 	private:
 		explicit Task(Coroutine coroutine) : m_Coroutine(coroutine) {}
...
 	 */
 	struct Task::promise_type
 	{
+		struct Wait
+		{
+			float Time = 0.0f;
+			bool InFixedStep = false;
+			std::function<bool()> Condition = nullptr;
+		};
+
+		Wait Own;
 		std::exception_ptr Error;

 		Task get_return_object()
...

 		// ----- co_await -----

-		std::suspend_always await_transform(NextFrame) { return {}; }  // Stop here, and return to GoOn()
+		std::suspend_always await_transform(Seconds seconds) { return WaitFor({ .Time = seconds.Value }); }
+		std::suspend_always await_transform(NextFrame) { return WaitFor({}); }
+		std::suspend_always await_transform(NextStep) { return WaitFor({ .InFixedStep = true }); }
+		std::suspend_always await_transform(Until until) { return WaitFor({ .Condition = std::move(until.Condition) }); }
+
+		std::suspend_always WaitFor(Wait wait)
+		{
+			Own = std::move(wait);
+			return {};  // Stop here, and return to GoOn()
+		}

 		// ----- The end -----

 		std::suspend_always final_suspend() noexcept { return {}; }
 	};

-	inline bool Task::GoOn()
+	inline bool Task::GoOn(float deltaTime, bool isFixedStep)
 	{
+		promise_type::Wait& wait = m_Coroutine.promise().Own;
+		if (wait.InFixedStep != isFixedStep) return false;
+
+		wait.Time -= deltaTime;
+		if (wait.Time > 0.0f || (wait.Condition && !wait.Condition())) return false;
+
 		m_Coroutine.resume();  // Returns when it waits again, or at the end
 		if (!m_Coroutine.done()) return false;
 		if (m_Coroutine.promise().Error) std::rethrow_exception(m_Coroutine.promise().Error);
```

The compiler turns `co_await x` into `co_await promise.await_transform(x)`. So we write one `await_transform()` for each thing that a task can wait for. Each one leaves a different note, and all of them stop. **`Wait` is the note**, and `GoOn()` is the one who reads it.

`GoOn()` will be called for each frame with `isFixedStep` false, and for each fixed step with true. First it asks whether this is the right kind of call. Then it counts the time down. `NextFrame` has a time of 0, so it goes on at once. The condition comes last, so nobody asks it before its time.

**Why `Seconds{ 3.0f }` and not only `3.0f`?** Three what? Frames, steps, seconds? And if we allowed a number, `co_await GetSpeed()` would compile too. Each thing has a type of its own, and everything else is an error:

```
error: no matching function for call to 'VizEngine::Task::promise_type::await_transform(float)'
```

Below it, the compiler lists all the types that it knows for this place.

A few details that you may stumble over:

- **`Seconds{ 0.0f }`** is the same as `NextFrame`. Each of these four always stops, also if there is nothing to wait for.
- **`Until` asks for the first time in the next frame**, even if the condition is true already.
- **`Seconds` does not keep the rest.** It goes on in the first frame after the time is over. So a loop with `co_await Seconds{ 0.1f }` is a little slower than ten times per second. If you need a clean rhythm, use `Every()`.
- **After a `NextStep`, `Seconds` begins to count in the same frame**, because the update comes after the steps. So it can be up to one frame short.

---

## Step 5: A Task That Waits for Another One

The barrier moves its arm twice, up and down. We want to write that once, and use it as one part of the story: `co_await MoveArm();`. Then two coroutines have stopped at the same time. `MoveArm()` waits for a step, and `OpenAndClose()` waits for `MoveArm()`.

The engine should not have to know that. It has only the outer task, and calls `GoOn()` for it. So there is one note for the whole chain, in the promise of the outermost task. Whoever waits writes into it, and also writes down who wants to go on:

```mermaid
flowchart LR
    G["GoOn()"] -->|"reads"| O["The note of<br/>OpenAndClose"]
    O -->|"Next: resume()"| M["MoveArm runs"]
    M -->|"NextStep: a new note"| O
    M -->|"at its end: Outer"| P["OpenAndClose<br/>goes on"]
```

**Update `VizEngine/src/VizEngine/Core/Task.h`:**

```diff

 	/**
 	 * What a function returns that contains co_await. The call alone runs nothing of it.
-	 * Give the Task to Behaviour::Run().
+	 * Give the Task to Behaviour::Run(), or wait for it in another one: co_await MoveArm();
 	 *
 	 * Parameters by value: what a reference points to can be gone when the function goes on.
 	 * For the same reason, no lambda with captures.
...
 	{
 		struct Wait
 		{
+			Coroutine Next = nullptr;  // Who goes on: this task, or one that it waits for
 			float Time = 0.0f;
 			bool InFixedStep = false;
 			std::function<bool()> Condition = nullptr;
 		};

 		Wait Own;
+		Wait* Shared = &Own;       // That of the outermost task. Only one of them all waits for something
+		Coroutine Outer = nullptr; // The task that waits for this one
 		std::exception_ptr Error;

 		Task get_return_object()
 		{
-			return Task(Coroutine::from_promise(*this));
+			Own.Next = Coroutine::from_promise(*this);
+			return Task(Own.Next);
 		}
 		std::suspend_always initial_suspend() noexcept { return {}; }  // Do not start yet
 		void return_void() {}
...

 		std::suspend_always WaitFor(Wait wait)
 		{
-			Own = std::move(wait);
+			*Shared = std::move(wait);
+			Shared->Next = Coroutine::from_promise(*this);
 			return {};  // Stop here, and return to GoOn()
 		}

+		// Another task: it runs now, and this one goes on after its end
+		struct InnerTask
+		{
+			Coroutine Inner;
+			bool await_ready() noexcept { return false; }
+			Coroutine await_suspend(Coroutine outer) noexcept
+			{
+				Inner.promise().Outer = outer;
+				Inner.promise().Shared = outer.promise().Shared;
+				return Inner;  // Who runs next
+			}
+			void await_resume() { if (Inner.promise().Error) std::rethrow_exception(Inner.promise().Error); }
+		};
+		InnerTask await_transform(Task&& task) { return { task.m_Coroutine }; }
+
 		// ----- The end -----

-		std::suspend_always final_suspend() noexcept { return {}; }
+		struct End
+		{
+			bool await_ready() noexcept { return false; }
+			std::coroutine_handle<> await_suspend(Coroutine ended) noexcept
+			{
+				if (ended.promise().Outer) return ended.promise().Outer;
+				return std::noop_coroutine();  // Nobody. Return to GoOn()
+			}
+			void await_resume() noexcept {}
+		};
+		End final_suspend() noexcept { return {}; }
 	};

 	inline bool Task::GoOn(float deltaTime, bool isFixedStep)
...
 		wait.Time -= deltaTime;
 		if (wait.Time > 0.0f || (wait.Condition && !wait.Condition())) return false;

-		m_Coroutine.resume();  // Returns when it waits again, or at the end
+		wait.Next.resume();  // Returns when somebody waits again, or at the end
 		if (!m_Coroutine.done()) return false;
 		if (m_Coroutine.promise().Error) std::rethrow_exception(m_Coroutine.promise().Error);
 		return true;
```

**`Own`, `Shared` and `Outer`.** Each promise has an `Own` note, but only that of the outermost task is used. `Shared` points to it from everywhere in the chain. A task that nobody waits for points to its own. `Outer` is the way back: the task that waits for this one.

**`InnerTask`** is the first thing to wait for that is not just "stop". The compiler asks such an object three questions, and their names are fixed too:

- **`await_ready()`**: is the result there already, so that we do not have to stop? No.
- **`await_suspend(outer)`**: the outer task has stopped now. What next? We connect the two promises, and return the handle of the inner task. That means: *let this one run now*. So the inner task starts at once, not in the next frame.
- **`await_resume()`**: the outer task goes on. This is where a result would come from. We have none, but we look for an error. If the inner task has thrown, the exception comes out *here*, at the `co_await`. So the outer one can catch it with an ordinary `try`. That is why it had to wait in the promise.

**`End`** answers the same questions at the last stop. If there is an `Outer`, it is the next one to run. If not, `noop_coroutine()` is a coroutine that does nothing, and we are back in `GoOn()`.

**Why do we return a handle, and do not call `resume()` ourselves?** Each call would be inside of the one before. A task that waits for a thousand short ones would go deeper with each of them. If we return the handle, the compiler can *jump* to it, and the depth stays the same.

**Who owns the inner task?** `co_await MoveArm()` makes a `Task` without a name. It lives in the frame of the outer one until the `co_await` is over. If we destroy the outer frame, this `Task` is destroyed with it, and destroys the inner frame. So one `destroy()` takes the whole chain, from the inside to the outside.

This is also why `await_transform()` takes a `Task&&`. With a variable, `co_await task;` does not compile ("cannot bind rvalue reference" with GCC, "expects an rvalue" with Clang). `co_await std::move(task);` does. But a task runs only once, so wait for it only once.

---

## Step 6: The Behaviour Runs Its Tasks

The hard part is done. A task goes into the same list as the timers:

**Update `VizEngine/src/VizEngine/Core/Behaviour.h`:**

```diff

 #include "VizEngine/Core.h"
 #include "VizEngine/Core/Scene.h"
+#include "VizEngine/Core/Task.h"
 #include <entt/entity/registry.hpp>
 #include <functional>
 #include <list>
 #include <memory>
+#include <optional>

 namespace VizEngine
 {
...
 		/** Call a function again and again, but at most once per frame. */
 		int Every(float seconds, std::function<void()> function);

+		/** Run a coroutine. It starts before the next OnUpdate(). */
+		int Run(Task task);
+
 		/**
-		 * It never goes on. If it runs at the moment, only after it has returned. Does nothing with 0,
-		 * or if it is already over.
+		 * It never goes on, and its local objects are destroyed. If it runs at the moment, only after it has returned
+		 * or waits again. Does nothing with 0, or if it is already over.
 		 */
 		void Stop(int number);
 		void StopAll();
...
 		static bool IsAnyWaiting();

 	private:
-		// A timer (Chapter 66c)
+		// A timer or a coroutine (Chapter 66c)
 		struct Waiting
 		{
 			int Number = 0;                            // 0: stopped
-			std::function<void()> Function = nullptr;
+			std::optional<Task> Story = std::nullopt;  // Without one, it is a timer
+			std::function<void()> Function = nullptr;  // The rest is for a timer
 			float Time = 0.0f;                         // Until the next call
 			float Interval = 0.0f;
 			bool Repeats = false;
```

**Update `VizEngine/src/VizEngine/Core/Behaviour.cpp`:**

```diff
 		return Add({ .Function = std::move(function), .Time = seconds, .Interval = seconds, .Repeats = true });
 	}

+	int Behaviour::Run(Task task)
+	{
+		return Add({ .Story = std::move(task) });
+	}
+
 	int Behaviour::Add(Waiting waiting)
 	{
 		if (m_State == BehaviourState::Ended) return 0;  // OnDestroy() is too late
...

 	Behaviour::WaitingList::iterator Behaviour::Erase(WaitingList::iterator waiting)
 	{
-		// First the content: what the function has captured can stop others when it goes, also the next one in the list
+		// First the content: the local objects of a coroutine can stop others, also the next one in the list
 		waiting->Number = 0;
+		waiting->Story.reset();
 		waiting->Function = nullptr;
 		s_WaitingCount--;
 		return m_Waiting->erase(waiting);
...
 			each->IsRunning = true;
 			try
 			{
-				if (!isFixedStep && (each->Time -= deltaTime) <= 0.0f)
+				if (each->Story)
+					isOver = each->Story->GoOn(deltaTime, isFixedStep);
+				else if (!isFixedStep && (each->Time -= deltaTime) <= 0.0f)
 				{
 					each->Time += each->Interval;  // With the rest, or it would get slower with each call
 					if (each->Time <= 0.0f) each->Time = each->Interval;  // A frame was too long. What is missed is missed
```

That is all. Everything from Step 2 holds for coroutines too:

- **`Run()` only writes the task down.** It starts directly before the next `OnUpdate()`, even if its first line waits for a `NextStep`. So you can call `Run()` from anywhere, also from a message, and always know when the first line runs.
- **`Stop()`** destroys a task that waits, and its local objects, at once. If the task runs at this moment, it only gets the mark. It comes to its next `co_await`, or to its end, and goes then.
- **`Erase()`** needs its order now more than before. A coroutine has local objects, and you will see one whose destructor stops a timer in the same list.
- **Removing** waits, as in every function of a behaviour (**Chapter 66**). A story can call `GetScene().Remove(GetEntity())`, and still comes to its next `co_await`.
- **A copy** has nothing that waits. The copy constructor from **Chapter 66** takes only `Enabled`, so this needs no new line.

---

## Step 7: The Barrier as a Story

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		scene.SetEnabled(part, show);
 }

-// A barrier across the road (Chapter 66). A message opens and closes it (Chapter 66b)
+// A barrier across the road (Chapter 66). A message opens it (Chapter 66b), and after a while it closes (Chapter 66c)
 class Barrier : public VizEngine::Behaviour
 {
 public:
-	bool IsOpen = false;  // The arm follows. In the file, so an open barrier is open again after loading
+	bool IsOpen = false;  // In the file, so an open barrier is open again after loading
 	float Speed = 1.2f;   // Of the arm, in radians per second
+	float Range = 1.5f;   // It does not close while the camera is closer to the arm, in meters
 	entt::entity Arm = entt::null;
 	entt::entity Signal = entt::null;  // A light that says that the barrier works

...
 	{
 		if (auto* arm = Find<VizEngine::Transform>(Arm))
 			arm->Rotation.z = GetWantedAngle();
+		if (IsOpen)
+			m_Story = Run(OpenAndClose());  // Waiting is not in the file
 	}

 	void OnEnable() override { ShowPart(GetScene(), Signal, true); }
 	void OnDisable() override { ShowPart(GetScene(), Signal, false); }

+	// Also while it is open or moves. Then it begins again
 	void OnActivate(const Activate&, entt::entity)
 	{
-		Stop(m_Timer);
+		Stop(m_Story);
 		IsOpen = true;
-		m_Timer = After(3.0f, [this] { IsOpen = false; });
+		m_Story = Run(OpenAndClose());
 	}

-	void OnFixedUpdate(float step) override
+private:
+	// The whole story of the barrier (Chapter 66c)
+	VizEngine::Task OpenAndClose()
 	{
-		if (auto* arm = Find<VizEngine::Transform>(Arm))
-			arm->Rotation.z += glm::clamp(GetWantedAngle() - arm->Rotation.z, -Speed * step, Speed * step);
+		co_await MoveArm();
+		co_await VizEngine::Seconds{ 3.0f };
+		co_await VizEngine::Until{ [this] { return !IsCameraInTheWay(); } };
+		IsOpen = false;
+		co_await MoveArm();
+	}
+
+	VizEngine::Task MoveArm()
+	{
+		while (TurnArm())
+			co_await VizEngine::NextStep{};
+	}
+
+	// One step to where IsOpen wants the arm. False if it is already there, or gone
+	bool TurnArm()
+	{
+		auto* arm = Find<VizEngine::Transform>(Arm);
+		if (!arm || arm->Rotation.z == GetWantedAngle()) return false;
+		const float most = Speed * static_cast<float>(VizEngine::GameClock::StepTime);
+		arm->Rotation.z += glm::clamp(GetWantedAngle() - arm->Rotation.z, -most, most);
+		return true;
+	}
+
+	bool IsCameraInTheWay() const
+	{
+		const entt::entity camera = GetScene().GetActiveCamera();
+		if (!Find<VizEngine::Transform>(camera)) return false;
+		// Seen from the barrier, its closed arm goes from 0 to 5 along X
+		const glm::vec3 place = glm::inverse(GetScene().ComputeWorldMatrix(GetEntity())) * GetScene().ComputeWorldMatrix(camera)[3];
+		return place.x > -Range && place.x < 5.0f + Range && std::abs(place.z) < Range;
 	}

-private:
 	float GetWantedAngle() const { return IsOpen ? glm::radians(80.0f) : 0.0f; }

-	int m_Timer = 0;
+	int m_Story = 0;
 };

 // A post with a switch. It tells its target that somebody has used it, and does not know what the target is (Chapter 66b)
...
 		ComponentRegistry::Register<Barrier>("Barrier")
 			.Field("IsOpen", &Barrier::IsOpen)
 			.Field("Speed", &Barrier::Speed, { 0.1f, 5.0f })
+			.Field("Range", &Barrier::Range, { 0.0f, 10.0f })
 			.Field("Arm", &Barrier::Arm)
 			.Field("Signal", &Barrier::Signal)
 			.Receives<&Barrier::OnActivate>();
```

`OnFixedUpdate()` is gone. The barrier has no function any more that runs all the time. When nobody uses it, it does nothing at all.

**`OpenAndClose()`** is the story from the beginning of the chapter. You can read it aloud.

**`MoveArm()`** is a loop: turn a little, wait for a step, and again. An ordinary loop with an ordinary condition, only that it takes 70 steps. If the arm is where it belongs already, the function comes to its end at once.

**`TurnArm()` looks for the arm in each step.** Why not once, in front of the loop?

```cpp
	auto* arm = Find<VizEngine::Transform>(Arm);
	while (...)
	{
		arm->Rotation.z += ...;
		co_await VizEngine::NextStep{};  // Is the arm still there afterwards?
	}
```

At a `co_await`, the whole game goes on. Somebody can delete the arm, or remove another object, and EnTT moves a component into the gap. **Never keep a pointer or a reference to a component across a `co_await`.** The compiler does not warn. Keep the entity, and ask with `Find()` after each stop. It is the rule from **Chapter 66**, but in a coroutine it is easier to forget, because the function looks as if nothing had happened in between.

**`GameClock::StepTime`** is the length of a step. `co_await` gives us no value, and a fixed step always has the same length.

**`OnActivate()`** ends the old story and begins a new one. It does not matter where the old one was. If the arm is on its way down, `IsOpen` is true again, and the new `MoveArm()` goes up from there. If it waits, the three seconds begin again. So a message always *opens* the barrier now. It cannot close it.

**`OnStart()`** begins the story if the barrier is open. Waiting is not in the scene file, only `IsOpen` is. If you load a scene with an open barrier, the arm is up at once, `MoveArm()` has nothing to do, and three seconds later it closes. This is the rule from **Chapter 66** again: what has to survive is a registered field, and `OnStart()` makes the rest from it.

**`IsCameraInTheWay()`** has to know how far the camera is from an arm of 5 meters, which can point in any direction. The trick is to change the point of view. `inverse()` of the world matrix turns a place in the world into a place as the barrier sees it. There, the closed arm always goes from 0 to 5 along the X axis. So a few simple comparisons are enough. `Range` is the distance in front of the arm, behind it, and at its two ends. The height does not count.

`Range` is back, but it means something else than in **Chapter 66**. There, it was for the key. Now it is for safety. The prefab gets it too:

**Update `Sandbox/assets/prefabs/barrier.prefab`:**

```diff
           "Enabled": true,
           "IsOpen": false,
           "Speed": 1.2,
+          "Range": 1.5,
           "Arm": "62a74c92-0760-45ce-b035-33c69a951af6",
           "Signal": "f85d524b-6071-4ab5-864e-93d5ded2d899"
         }
```

Without this line, a barrier would take the value from the class, which is the same.

---

## Step 8: A Light That Blinks

The light should blink while the arm moves. That is exactly as long as `MoveArm()` runs. So we make an object that lives there:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 	VizEngine::Task MoveArm()
 	{
+		const Blinking blinking(*this);
 		while (TurnArm())
 			co_await VizEngine::NextStep{};
 	}
...
 		return true;
 	}

+	// The signal blinks as long as this object exists. So it also ends if somebody stops the story
+	struct Blinking
+	{
+		Barrier& Owner;
+		bool IsLit = true;
+		int Timer = 0;
+
+		explicit Blinking(Barrier& owner) : Owner(owner)
+		{
+			Timer = Owner.Every(0.3f, [this]
+			{
+				IsLit = !IsLit;
+				ShowPart(Owner.GetScene(), Owner.Signal, IsLit);
+			});
+		}
+		~Blinking()
+		{
+			Owner.Stop(Timer);
+			if (Owner.GetState() == VizEngine::BehaviourState::On)  // Not after OnDisable()
+				ShowPart(Owner.GetScene(), Owner.Signal, true);
+		}
+		Blinking(const Blinking&) = delete;
+	};
+
 	bool IsCameraInTheWay() const
 	{
 		const entt::entity camera = GetScene().GetActiveCamera();
```

The constructor starts a timer, the destructor stops it. Between them, the light changes every 0.3 seconds. In `MoveArm()`, it is one line.

We could write `Every()` before the loop and `Stop()` after it. But what if somebody uses the switch while the arm moves? `Stop(m_Story)` destroys the story in the middle of the loop. *The line after the loop never runs.* The timer would go on, and the light would blink forever. A destructor always runs, because destroying a coroutine destroys its local objects. **What has to be cleaned up at the end of a story belongs in a destructor.**

**`Every(0.3f, [this] ...)`**: this `this` is the `Blinking` object. It is a local variable in the coroutine frame, and the frame does not move. So the address stays right until the destructor runs, and that one stops the timer. A copy would have another address, so copying is forbidden.

**Why does the destructor ask for the state On?** Think of somebody who takes the behaviour away while the arm moves, and leaves the post. `End()` calls `OnDisable()`, and the light goes out. Then `StopAll()` destroys the story, and with it `Blinking`. If it switched the light on now, the light would shine for a barrier that does not work any more. But by then, the state is Ended, so the destructor leaves the light alone.

### When something interrupts the story

| What happens | What the barrier does |
|---|---|
| Another message | The old story ends, a new one begins |
| **Enabled** is cleared | The story stands still, also in the middle of a movement. The light goes out |
| **Enabled** is set again | The light is on, and the story goes on where it was |
| Pause | The arm and the three seconds stand still, because there are no steps and no time |
| The scene is saved and loaded | `IsOpen` is in the file. An open barrier starts its three seconds again |
| The barrier is duplicated | The copy starts for itself, in the same way |
| The prefab file changes | All its copies end and start again. An open one starts its three seconds again |
| The barrier is removed | `OnDisable()`, then the local objects of the story, then `OnDestroy()` |

---

## Step 9: Tests

```bash
# Windows
curl.exe -L -o Tests\src\TaskTests.cpp https://github.com/altpsyche/vis-psyche/raw/f06b9b3ade43d55250997c4b59bbcd1f61bdf0e5/Tests/src/TaskTests.cpp

# Linux
curl -L -o Tests/src/TaskTests.cpp https://github.com/altpsyche/vis-psyche/raw/f06b9b3ade43d55250997c4b59bbcd1f61bdf0e5/Tests/src/TaskTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/SceneRuntimeTests.cpp
     src/BehaviourTests.cpp
     src/MessageTests.cpp
+    src/TaskTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

Again, everything that happens writes a letter. This task has a local object that writes `~` in its destructor:

```cpp
	Task Letters()
	{
		const Local local;
		s_Calls += "a";
		co_await NextFrame{};
		s_Calls += "b";
		co_await Seconds{ 1.0f };
		s_Calls += "c";
	}
```

And this is its life, one line per frame. The number is the time of the frame:

```cpp
	CHECK(Frame() == "a");
	CHECK(Frame() == "b");
	CHECK(Frame(0.5f) == "");
	CHECK(Frame(0.5f) == "c~");
	CHECK(Frame() == "");
```

Another test is about the end. There are four ways to remove a behaviour, and in each of them the order has to be the same:

```cpp
		CHECK(s_Calls == "D~X");
```

`OnDisable()`, the local object, `OnDestroy()`. After *every* test with a scene, the destructor of its fixture asks `Behaviour::IsAnyWaiting()`. So if one single entry is not counted down, a test notices.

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

1. **The story.** Open **Scene**, and click on `street.scene`. Fly to the switch beside the barrier, press **F** once, and wait:

   | After 0.6 seconds | After 2.7 seconds | After 6.7 seconds |
   |---|---|---|
   | ![The street at night. The arm of the barrier is halfway up](../images/66c-moving.png) | ![The same view. The arm points up and waits](../images/66c-waiting.png) | ![The same view. The arm lies across the road again](../images/66c-closed.png) |

   For these pictures, the message was sent without the key, so the camera could stay at (0, 1.7, -1.7). The `FOV` of its `CameraLens` is 60.
2. **The light.** Do it again, and look at the light on the box while the arm moves. It goes off and on. When the arm stands still, it is on.

   | Off | On |
   |---|---|
   | ![The box of the barrier from close by. The arm is on its way up, and the lamp on the box is dark](../images/66c-light-off.png) | ![One frame later, the same lamp glows](../images/66c-light-on.png) |

   There is only one frame between these two pictures. The camera is behind the arm, at (1.2, 1.9, 6), with 40.
3. **Again.** Press **F** while the arm is up. It stays for another three seconds. Press **F** while it comes down. It turns around.
4. **In the way.** Press **F**, fly under the arm, and stay there. It does not close:

   ![The barrier from close by, seen from the road. The arm points up](../images/66c-under.png)

   This is 6.7 seconds after the message, the same time as in the last picture of the first row. The camera is at (-1.2, 1.7, 2.7), with 60. That is one meter in front of the arm, so closer than `Range`. Fly away, and the arm comes down.
5. **Off and on.** Open **Scene Objects**, and select **Barrier**. Use the switch, and clear **Enabled** while the arm moves. The arm stops, and the light goes out. Wait as long as you like, and set it again. The arm goes on.
6. **Pause.** Press **F8** while the arm is up, and wait for ten seconds. Press **F8** again. The arm still waits for the rest of its three seconds.
7. **Save and load.** Press **F**, and save the scene while the arm is up. Click on the scene to load it again. The arm is up from the first picture on, and closes after three seconds.
8. **The inspector.** Select **Barrier** while it is open. `IsOpen` is set, and there is the new field `Range`:

   ![The inspector with the section Barrier: Enabled, IsOpen with a check mark, Speed, Range with the value 1.5, Arm and Signal](../images/66c-inspector.png)

   Wait until it is closed, and click on **IsOpen**. The arm does *not* move. In **Chapter 66**, it followed this field in every step. Now, only the story moves it. The field counts at the next start.

### What does it cost?

Measured with 10000 behaviours, on a Ryzen 9 7950X3D:

| | Release | Debug |
|---|---|---|
| A coroutine that is called, runs and ends | 8 ns | 83 ns |
| `co_await` of a task that ends at once | 9 ns | 138 ns |
| One that waits, for each frame, and again for each fixed step | 9 ns | 0.5 µs |
| 10000 behaviours without a function, while one other waits, for each phase | 0.06 ms | 3.7 ms |
| The same while nobody waits | 0 ms | 0 ms |

A virtual call takes 1 ns. So 8 ns are little, but each call of a coroutine also takes memory from the heap, about 100 bytes for a small one. With `Run()`, it is 224 bytes in three pieces, and 30 to 90 ns. For doors, enemies and effects, that does not matter. Do not call a coroutine ten thousand times in each frame.

---

## Limits of the Method

- **Waiting is not saved.** After loading, `OnStart()` has to begin the story again from what is in the fields. It cannot begin in the middle.
- **An endless loop without `co_await` stops the whole program.** Nobody can interrupt it.
- **A message always opens the barrier.** Nobody can close it early.
- **`IsOpen` in the inspector does not move the arm.** It counts at the next start.
- **No message to wait for.** A task cannot wait until a message comes. Let the message set a field, and wait with `Until`.
- **No results.** A `Task` cannot give a value to the one that waits for it. Use a field of the behaviour.
- **Only inside of behaviours.** A system has nobody who could own its tasks.
- **An exception ends the program**, as in every function of a behaviour, unless an outer task catches it.
- **In a debug build with GCC, very many tasks that end at once need much stack.** One task that waits for 60000 of them, one after the other, works. With 100000, the program crashes. In a release build, a million is no problem.
- **`Stop()` from a system acts at once.** If a system calls a function of a behaviour that stops a story, the local objects are destroyed inside the loop of this system. If one of them removes something, that does not wait for the end of a phase.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Nothing happens, and there is a warning about `nodiscard` | `MoveArm();` makes a task, and nobody runs it | `Run(MoveArm());`, or `co_await MoveArm();` inside of another task |
| It does not wait | `Seconds{ 3.0f };` without `co_await`. Clang warns, GCC does not | `co_await Seconds{ 3.0f };` |
| `no matching function for call to ... await_transform(float)` | `co_await 3.0f` | `co_await Seconds{ 3.0f }` |
| `cannot bind rvalue reference` or `expects an rvalue` | `co_await task` with a variable | `co_await std::move(task)`, but only once |
| `unable to find the promise type for this coroutine` | The function has `co_await`, but returns `void` | Return `Task` |
| The program does not react any more | A loop in a coroutine without `co_await` | `co_await NextFrame{};` in the loop |
| A crash, or strange values, after a `co_await` | A pointer to a component, a parameter by reference, or a lambda with captures as a coroutine | `Find()` after each stop, parameters by value, a member function |
| Something goes on after the story was stopped | The code to clean up is at the end of the function | Put it into the destructor of a local object |
| A light shines although its behaviour is gone | A destructor in a story switches it on, after `OnDisable()` | Ask for `GetState()` first |
| After loading, the barrier stays open | Waiting is not in the file | Start the story in `OnStart()` |
| Two stories fight for the same arm | A second `Run()` without `Stop()` | Keep the number, and stop the old one first |
| A timer never calls | The behaviour is off, the game is paused, or `After()` was called in `OnDestroy()` | It goes on when the behaviour and the game do. In `OnDestroy()`, it is too late |

---

## Milestone

**Chapter 66c Complete — Timers and Coroutines**

At this point, your engine has:

**Timers**: `After()` calls a function later, and `Every()` again and again.

**Coroutines**: functions that wait in the middle for seconds, frames, steps, conditions and each other.

**A clear owner**: the behaviour. What waits stands still with it, and ends with it, with all its local objects.

**A barrier** that opens, waits, looks, and closes, in a function that you can read from top to bottom.

---

## Exercises

1. **Close early.** While the barrier is open, a second message should close it at once. While it closes, a message opens it again. Change only `Barrier`. *Check:* press **F** at every point of the story. The arm must never jump, and it must not close on the camera. Also decide what happens if somebody walks under the arm while it comes down.
2. **A traffic light.** Tell the story of a traffic light in one coroutine: red, red and yellow, green, yellow, and again. Then add a pedestrian: a message makes the green end sooner, but not before it has lasted two seconds. *Check:* pause the game during yellow. Save and load during green: what does your `OnStart()` have to do?

---

## What's Next

The barrier, the switch and the lamp are game logic. But they are inside of the Sandbox, a program with its own `main()`, together with all its panels for testing. Another program that wants to show the street would need a copy of them.

**Chapter 66d: The Game as a Library** takes the game out of the program.

> **Next:** [Chapter 66d: The Game as a Library](66d_TheGameAsALibrary.md)

> **Previous:** [Chapter 66b: Messages](66b_Messages.md)

> **Index:** [Table of Contents](INDEX.md)
