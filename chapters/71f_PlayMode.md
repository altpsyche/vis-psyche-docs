\newpage

# Chapter 71f: Play Mode

You can build a street and a level in the editor, but nothing in them moves. In this chapter, you press F5 and the game runs, inside of the editor. You hold it, look at every value, go on one step at a time, and press F8. Then the scene is exactly what it was before.

---

## Introduction

Open the third level of DuckDuckRun in the editor. This is a game about crossing six lanes full of cars:

![The third level in the editor: a duck, a rug, and six signs of a road between them. There is no car](../images/71f-before.png)

There are no cars. Each lane creates its cars in `OnStart()` (**Chapter 70d**), and in the editor no behaviour ever starts, because `EditorApp` has stopped the runtime since **Chapter 67b**. To see if the gaps between the cars are large enough, you save the scene, start the player, look, close it, and go back.

Starting the runtime is one line. The hard part is the way back. After ten seconds of play, there are more than 50 new entities, the clock may be paused, and the game may have opened another level. And if you press Ctrl+S now, all of this is in your scene file.

**This chapter's solution** keeps the scene as a text while the game plays. We have everything for it: `WriteSceneText()` (**Chapter 67e**), a way to load this text (**Chapter 67e**), and IDs that survive it (**Chapter 59**). The rest of the chapter is about the parts that are not in the text, and about a game that throws an exception.

The idea to keep from this chapter:

> **The game plays in the scene itself, not in a copy. The text of the scene is the way back.**

---

## What We're Building

![The game runs in the editor. Cars drive on six lanes, the hierarchy lists them, the menu bar is green, and a green frame is around the viewport](../images/71f-play.png)

| Class / File | Description |
|---|---|
| **GameClock** update | Can be held, and has a speed. The game sees neither of them. |
| **SceneRuntime** update | An exception says which behaviour or system it comes from. |
| **Engine** and **Application** update | An exception of the game goes to the application, which can go on. |
| **GameLibrary** update | Loads the same build again, with new static variables. |
| **PlayMode** | Start, hold, step, stop, and what has to come back. |
| **SceneFiles** update | Stands still while the game plays. |
| **EditorApp** update | The menu Game, buttons, a colored frame. |

The new keys:

| Key | What it does |
|---|---|
| **F5** | Play the open scene |
| **Shift+F5** | Play the first scene of the project |
| **F9** | Hold the game, and go on |
| **F10** | One step |
| **F8** | Stop |
| **K** | Keep the values of what is selected |

You still look through the camera of the editor, and the keys belong to the editor. So you can watch the cars, but not hop. The view through the camera of the game, with its keys and its mouse, is a chapter of its own.

---

## Background

### Three ways back

A game changes its scene all the time, and an editor needs the old one again. There are three common ways:

- **Another program.** The editor starts the game as a second process. Nothing can go wrong in the editor. But it cannot see into the game either, unless both exchange messages.
- **A second scene.** The editor copies all entities into another registry, and the game plays there.
- **The same scene, and a text.** The scene is written down before the start and read again at the end.

The second way has a problem in our engine. `GameLibrary` empties the scene of the runtime before it unloads the game (**Chapter 66e**). It knows no other scene. A second one would keep components whose functions are gone.

The third way needs nothing new. The same text already brings the scene back after a new build of the game (**Chapter 67f**) and after Ctrl+Z (**Chapter 70e**).

### What is not in the text

The text has all entities with their components. These things are somewhere else:

| What | Where it is | How it comes back |
|---|---|---|
| Values of materials | In `Assets`, shared by all scenes | From their files, and unsaved ones from a second text (**Chapter 70c**) |
| Pause and scale | `GameClock` | A new clock |
| The path of the scene | `SceneRuntime` | We remember it |
| Static variables of the game | In its library | We load the library again |
| Settings of the renderer | `SceneRenderer` | It is a new one when the library is loaded again (**Chapter 66e**) |
| What is selected | `Selection` | It consists of IDs, so we keep a copy |

The static variables are easy to forget. DuckDuckRun counts your tries in one, because the scene goes with every try. If the library stayed, the second play in the editor would begin with the tries of the first one. In the player, this never happens.

We load the library at the **stop**, not at the start. Before the first play it is new anyway, so each play finds a new one, and F5 does not have to wait.

### Holding is not pausing

Our clock can be paused since **Chapter 63**. But this pause belongs to the game. In a pause, DuckDuckRun shows "Pause. Escape: go on", and its systems run on with a time of 0. If the editor used the same switch, the game would react to it.

So the clock gets a second level around the first one:

$$\text{unscaled} = \begin{cases} n \cdot \frac{1}{60} & \text{held, with } n \text{ steps} \\ \text{measured} \cdot \text{speed} & \text{otherwise} \end{cases}$$

Below it, pause and scale of the game work as before. For the game, a held clock is a computer on which no time passes.

### Who catches the exception

Until now, an exception in a behaviour ends the program. For a player, this is right: a half-finished game should not go on. For an editor it is wrong, because it takes your scene with it.

The engine cannot decide this, so it asks the application:

```mermaid
flowchart LR
    A[Code of the game] -- throws --> B["Engine::RunGame()"]
    B --> C["Application::OnGameFault()"]
    C -- false --> D[The program ends, as before]
    C -- true --> E[The frame goes on without the game]
```

---

## Step 1: A Clock That Can Be Held

**Update `VizEngine/src/VizEngine/Core/GameClock.h`:**

```diff
 		void SetScale(float scale) { m_Scale = scale > 0.0f ? scale : 0.0f; }
 		float GetScale() const { return m_Scale; }

+		// For an editor around the game (Chapter 71f). The game cannot see it, so its own pause and scale stay as they are
+
+		/** No time passes, except for StepHeld(). */
+		void SetHeld(bool held) { m_Held = held; }
+
+		/** The next frame gets StepTime, whatever the measured time is. Does nothing if the clock is not held. */
+		void StepHeld() { m_HeldSteps++; }
+
+		/** Changes the real time, as if the computer had another clock. */
+		void SetSpeed(float speed) { m_Speed = speed > 0.0f ? speed : 0.0f; }
+
 		/** Game time of this frame, in seconds. Application::OnUpdate() gets the same value. */
 		float GetDelta() const { return m_Delta; }

...
 		int m_WaitingSteps = 0;
 		float m_Scale = 1.0f;

+		// Chapter 71f
+		bool m_Held = false;
+		int m_HeldSteps = 0;
+		float m_Speed = 1.0f;
+
 		float m_Delta = 0.0f;
 		float m_UnscaledDelta = 0.0f;
 		double m_Time = 0.0;
```

**Update `VizEngine/src/VizEngine/Core/GameClock.cpp`:**

```diff
 {
 	void GameClock::Advance(double measuredTime)
 	{
-		const double unscaled = std::clamp(measuredTime, 0.0, MaxFrameTime);
+		const double unscaled = m_Held ? m_HeldSteps * StepTime : std::clamp(measuredTime, 0.0, MaxFrameTime) * m_Speed;  // Chapter 71f
 		const double delta = m_Paused ? m_WaitingSteps * StepTime : unscaled * m_Scale;
-		m_WaitingSteps = 0;
+		m_WaitingSteps = m_HeldSteps = 0;

 		m_UnscaledDelta = static_cast<float>(unscaled);
 		m_Delta = static_cast<float>(delta);
```

`GetUnscaledDelta()` is held too. It is there for the menu of a game (**Chapter 63**), and a menu must stand still when everything does. So the camera of the editor cannot use it any more. We change this in Step 6.

The speed comes after the limit of `MaxFrameTime`. At four times the speed, a frame can count for 0.4 seconds, and the engine then calculates 24 fixed steps for it.

`StepHeld()` counts, as `Step()` does. The steps are used up in the next frame in any case, so a step at the wrong moment does not wait for later.

**Update `Tests/src/GameClockTests.cpp`:**

```diff
 	clock.SetScale(std::numeric_limits<float>::quiet_NaN());
 	CHECK(clock.GetScale() == 0.0f);
 }
+
+TEST_CASE("Holding the clock is no pause of the game")
+{
+	GameClock clock;
+	clock.SetHeld(true);
+	clock.Advance(0.02);
+	CHECK(clock.GetDelta() == 0.0f);
+	CHECK(clock.GetUnscaledDelta() == 0.0f);
+	CHECK_FALSE(clock.IsPaused());
+
+	// Exactly one fixed step, however long the frame was
+	clock.StepHeld();
+	clock.Advance(0.09);
+	CHECK(clock.GetDelta() == doctest::Approx(GameClock::StepTime));
+	CHECK(clock.TakeStep());
+	CHECK_FALSE(clock.TakeStep());
+	clock.Advance(0.02);
+	CHECK(clock.GetDelta() == 0.0f);
+
+	// The own scale and pause of the game still count
+	clock.SetScale(0.5f);
+	clock.StepHeld();
+	clock.Advance(0.02);
+	CHECK(clock.GetDelta() == doctest::Approx(0.5 * GameClock::StepTime));
+	clock.SetPaused(true);
+	clock.StepHeld();
+	clock.Advance(0.02);
+	CHECK(clock.GetDelta() == 0.0f);
+	CHECK(clock.GetUnscaledDelta() == doctest::Approx(GameClock::StepTime));
+
+	// A step without holding does not wait for later
+	clock.SetPaused(false);
+	clock.SetHeld(false);
+	clock.StepHeld();
+	clock.Advance(0.02);
+	CHECK(clock.GetUnscaledDelta() == doctest::Approx(0.02));
+}
+
+TEST_CASE("The speed changes all times")
+{
+	GameClock clock;
+	clock.SetSpeed(4.0f);
+	clock.SetScale(0.5f);
+	clock.Advance(0.02);
+	CHECK(clock.GetUnscaledDelta() == doctest::Approx(0.08));
+	CHECK(clock.GetDelta() == doctest::Approx(0.04));
+	CHECK(clock.GetScale() == 0.5f);
+	clock.SetSpeed(-1.0f);
+	clock.Advance(0.02);
+	CHECK(clock.GetDelta() == 0.0f);
+}
```

---

## Step 2: An Exception That Does Not End the Program

First, the message. "no road" alone does not help if 60 cars run the same class:

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.cpp`:**

```diff
 #include "Behaviour.h"
 #include "CPUTimer.h"
 #include "ComponentRegistry.h"
+#include "Components.h"
 #include "Paths.h"
 #include "Prefab.h"
 #include "SceneFile.h"
 #include "VizEngine/Log.h"
 #include "VizEngine/Renderer/SkyAtmosphere.h"

+#include <stdexcept>
 #include <utility>

 namespace VizEngine
...
 		m_Systems.push_back({ name, phase, std::move(run), whenStopped, "System: " + name });
 	}

+	// If the function throws, the message says who it was (Chapter 71f)
+	template <typename Function, typename GetWho>
+	static void RunNamed(Function function, GetWho getWho)
+	{
+		try { function(); }
+		catch (const std::exception& e) { throw std::runtime_error(getWho() + ": " + e.what()); }
+	}
+
 	// Calls the function for all behaviours of one class (Chapter 66)
 	template <typename Function>
 	static void ForEachBehaviour(Scene& scene, const ComponentType& type, CPUTimer* timer, Function function)
...
 		const std::vector<entt::entity> entities(storage->begin(), storage->end());
 		for (entt::entity entity : entities)
 		{
-			if (Behaviour* behaviour = type.FindBehaviour(registry, entity)) function(*behaviour, entity);
+			Behaviour* behaviour = type.FindBehaviour(registry, entity);
+			if (!behaviour) continue;
+			RunNamed([&] { function(*behaviour, entity); }, [&]
+			{
+				const Name* name = registry.try_get<Name>(entity);
+				return type.Name + " of \"" + (name ? name->Value : "") + "\"";
+			});
 		}
 	}

...
 			if (system.When != phase || !system.Enabled || !(IsRunning() || system.WhenStopped)) continue;

 			CPUTimer::Scope scope(timer, system.Stage.c_str());
-			system.Run(m_Scene, deltaTime);
+			RunNamed([&] { system.Run(m_Scene, deltaTime); }, [&] { return "System \"" + system.Name + "\""; });
 		}
 	}

```

`RunNamed()` catches the exception and throws another one, whose text begins with the class and the entity. The new exception is a `std::runtime_error` of the engine. Exceptions that do not come from `std::exception` have no text, so they pass.

Now the application gets the last word:

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 		virtual std::string KeepScene() { return ""; }

 		/**
+		 * Called when the game, and not the application, has thrown an exception (Chapter 71f).
+		 * @param fault Who has thrown it, and its text
+		 * @return False: the program ends. True: it goes on, and what has thrown is not repeated in this frame
+		 */
+		virtual bool OnGameFault(const std::string& fault) { (void)fault; return false; }
+
+		/**
 		 * Called once after the game loop ends.
 		 * Use for cleanup (though RAII handles most cases).
 		 */
```

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 #include <string>
 #include <memory>
 #include <cstdint>
+#include <functional>
 #include <vector>
 #include "Core.h"
 #include "Core/Settings.h"
...
 		SceneRuntime& GetSceneRuntime() { return m_SceneRuntime; }    // Chapter 65

 		/**
+		 * Call something that runs code of the game. An exception goes to Application::OnGameFault() (Chapter 71f).
+		 * The engine does this in each frame. An editor needs it too, because deleting an entity calls OnDestroy().
+		 * @return False if there was one
+		 */
+		bool RunGame(const std::function<void()>& function);
+
+		/**
 		 * Draws the active scene into the window, through its active camera (Chapter 65b).
 		 * The first call creates it, from OnCreate() on. An application only needs it to change settings.
 		 * If the game is loaded again, it starts with the default ones, before OnSceneLoaded() (Chapter 66e).
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff

 #include <algorithm>
 #include <exception>
+#include <stdexcept>
+#include <utility>

 namespace VizEngine
 {
...

 				// None, one or several, so that they keep up with the time of the game (Chapter 63b)
 				m_CPUTimer.Begin("Fixed steps");
-				m_SceneRuntime.SwitchBehaviours(&m_CPUTimer);  // Chapter 66
-				while (m_Clock.TakeStep())
+				RunGame([&]  // Chapter 71f
 				{
-					DebugDraw::BeginStep();
-					m_Actions.BeginStep();
-					m_SceneRuntime.GetScene().BeginStep();
-					app->OnFixedUpdate(static_cast<float>(GameClock::StepTime));
-					m_SceneRuntime.RunSystems(Phase::FixedStep, static_cast<float>(GameClock::StepTime), &m_CPUTimer);  // Chapter 65
-					m_SceneRuntime.GetScene().EndStep();
-				}
+					m_SceneRuntime.SwitchBehaviours(&m_CPUTimer);  // Chapter 66
+					while (m_Clock.TakeStep())
+					{
+						DebugDraw::BeginStep();
+						m_Actions.BeginStep();
+						m_SceneRuntime.GetScene().BeginStep();
+						app->OnFixedUpdate(static_cast<float>(GameClock::StepTime));
+						m_SceneRuntime.RunSystems(Phase::FixedStep, static_cast<float>(GameClock::StepTime), &m_CPUTimer);  // Chapter 65
+						m_SceneRuntime.GetScene().EndStep();
+					}
+				});
 				DebugDraw::EndSteps();
 				m_Actions.EndSteps();
 				m_CPUTimer.End();
...
 				// Application hooks
 				m_CPUTimer.Begin("Update");
 				app->OnUpdate(m_Clock.GetDelta());
-				m_SceneRuntime.Update(m_Clock.GetDelta(), m_Clock.GetStepFraction(), &m_CPUTimer);  // Chapter 65
+				RunGame([&] { m_SceneRuntime.Update(m_Clock.GetDelta(), m_Clock.GetStepFraction(), &m_CPUTimer); });  // Chapter 65
 				m_CPUTimer.End();

 				m_CPUTimer.Begin("Drawing");
...

 	bool Engine::SwitchScene()
 	{
-		if (!m_SceneRuntime.LoadWantedScene()) return false;
+		bool isNew = false;
+		RunGame([&] { isNew = m_SceneRuntime.LoadWantedScene(); });  // The old behaviours end (Chapter 71f)
+		if (!isNew) return false;

 		// Both lists. In a pause, the lines of the last fixed step would stay in the new scene
 		DebugDraw::Clear();
...
 		// After loading, so that what both scenes use stays in memory
 		Assets::RemoveUnused();
 		return true;
+	}
+
+	bool Engine::RunGame(const std::function<void()>& function)
+	{
+		// Only the text goes on. The exception can belong to the library of the game, which may be unloaded next
+		std::string fault;
+		try
+		{
+			function();
+			return true;
+		}
+		catch (const std::exception& e) { fault = e.what(); }
+		catch (...) { fault = "Unknown exception"; }
+		if (!m_App->OnGameFault(fault)) throw std::runtime_error(fault);
+		return false;
 	}

 	SceneRenderer& Engine::GetSceneRenderer()
```

`RunGame()` copies the text and leaves the `catch` block before it calls anybody. The class of the exception can be in the library of the game, and the application may unload it next. We had the same problem in **Chapter 66d**.

Three places need it: the end of the old scene in `SwitchScene()`, the fixed steps, and the update. Look at what stays outside of the braces. `DebugDraw::EndSteps()`, `m_Actions.EndSteps()` and `m_CPUTimer.End()` have to run after an exception too, or the next frame would begin inside of a fixed step.

`OnGameFault()` returns `false` if nobody overrides it, and then `RunGame()` throws again. The player and the Sandbox end as before.

---

## Step 3: The Same Library, but New

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 		bool ReloadChanged(const std::function<void()>& beforeUnload = {});

 		/**
+		 * Unload the game and load the same build again, so that its static variables are new (Chapter 71f). Between two frames.
+		 * @param beforeUnload Runs in any case. Without a game, nothing else happens
+		 */
+		void LoadAgain(const std::function<void()>& beforeUnload);
+
+		/**
 		 * Remove everything that has been added since Load(), and then the library. The scene is empty afterwards.
 		 * Pointers to components, and what else comes from the game, must not be used any more.
 		 */
```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 		return true;
 	}

+	void GameLibrary::LoadAgain(const std::function<void()>& beforeUnload)
+	{
+		beforeUnload();
+		if (!m_Library) return;
+		const fs::path file = m_File;  // The copy. The build may be writing the other one
+		Close();
+		Start(file, OpenGame(file, ""));
+	}
+
 	// Calls VP_GAME() of an open library. After a failure, the library and its copy are gone
 	bool GameLibrary::Start(const fs::path& file, void* library)
 	{
```

`LoadAgain()` opens the copy that was loaded before, not a new copy. A build could be writing the original at this moment. The system reads the file again, because `Close()` has removed the library from memory.

The engine has the code for the rest already. After a new build, it asks the application for the scene and loads it at once. Now there are two reasons for that:

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 		bool RunGame(const std::function<void()>& function);

 		/**
+		 * Before the next frame, load the library of the game again, with the scene of Application::KeepScene() (Chapter 71f).
+		 * As after a new build (Chapter 66e), but also if there is none. Without a library, only the scene comes again.
+		 */
+		void ReloadGame() { m_WantsReload = true; }
+
+		/**
 		 * Draws the active scene into the window, through its active camera (Chapter 65b).
 		 * The first call creates it, from OnCreate() on. An application only needs it to change settings.
 		 * If the game is loaded again, it starts with the default ones, before OnSceneLoaded() (Chapter 66e).
...
 		float m_DeltaTime = 0.0f;
 		double m_IdleWait = 0.0;  // Seconds (Chapter 67c)
 		bool m_HasNewEvent = false;  // Ends the wait
+		bool m_WantsReload = false;  // Chapter 71f
 		bool m_Running = false;
 		bool m_SceneInWindow = true;  // Chapter 67b
 		bool m_HasDebugContext = false;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				m_Window->PollEvents();

 				// Between two frames, so that nobody is drawing with what we replace (Chapter 57)
+				std::string text;  // What the application does not want to lose (Chapter 67f)
+				const auto keep = [&] { text = app->KeepScene(); };
+				bool isReloaded = std::exchange(m_WantsReload, false);  // Chapter 71f
+				if (isReloaded)
+					m_Game.LoadAgain(keep);
 				if (config.HotReload && currentTime >= nextFileCheck)
 				{
 					nextFileCheck = currentTime + 0.25;
 					Shader::ReloadChanged();
 					Assets::ReloadChanged();
 					m_Actions.ReloadChanged();  // Chapter 64
-					std::string text;  // What the application does not want to lose (Chapter 67f)
-					if (m_Game.ReloadChanged([&] { text = app->KeepScene(); }))  // Chapter 66e
-					{
-						// At once, or the next picture would be empty. The scene that was open, and not
-						// the one that VP_GAME() asks for: that is where a new game starts. Also without a game,
-						// or an editor would save an empty scene over the file (Chapter 67e)
-						if (!text.empty() || !m_SceneRuntime.GetScenePath().empty())
-							m_SceneRuntime.RestoreScene(std::move(text), m_SceneRuntime.GetScenePath());
-						SwitchScene();
-						prevTime = glfwGetTime();
-					}
+					if (!isReloaded && app->CanReloadGame())  // Chapter 71f
+						isReloaded = m_Game.ReloadChanged(keep);  // Chapter 66e
+				}
+				if (isReloaded)
+				{
+					// At once, or the next picture would be empty. The scene that was open, and not
+					// the one that VP_GAME() asks for: that is where a new game starts. Also without a game,
+					// or an editor would save an empty scene over the file (Chapter 67e)
+					if (!text.empty() || !m_SceneRuntime.GetScenePath().empty())
+						m_SceneRuntime.RestoreScene(std::move(text), m_SceneRuntime.GetScenePath());
+					SwitchScene();
+					prevTime = glfwGetTime();
 				}

 				// Input phase
```

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 		virtual bool OnGameFault(const std::string& fault) { (void)fault; return false; }

 		/**
+		 * Called a few times per second (Chapter 71f).
+		 * @return False: a new build of the game has to wait
+		 */
+		virtual bool CanReloadGame() { return true; }
+
+		/**
 		 * Called once after the game loop ends.
 		 * Use for cleanup (though RAII handles most cases).
 		 */
```

The part that restores the scene has moved out of the check of the files. `ReloadGame()` works without a game too: `LoadAgain()` then only asks for the scene, and the engine loads it. So the editor does not need two ways to stop.

**Update `Tests/src/GameLibraryTests.cpp`:**

```diff
 	Game.Unload();
 	CHECK(fs::exists(Built));
 }
+
+TEST_CASE_FIXTURE(GameFixture, "Loading the same build again makes its static variables new")
+{
+	Build(TEST_GAME);
+	REQUIRE(LoadBuild());
+	bool isAsked = false;
+	const auto ask = [&]
+	{
+		isAsked = true;
+		CHECK(Game.IsLoaded());
+		CHECK_FALSE(Registry.view<Name>().empty());  // The scene is still there
+	};
+	Game.LoadAgain(ask);
+	CHECK(isAsked);
+	CHECK(Game.IsLoaded());
+	CHECK(Order.Loads == 1);
+	CHECK(CountCopies() == 1);
+	CHECK(LetGo == 1);
+
+	// A new build is still found
+	Build(TEST_GAME_2);
+	CHECK(Reload());
+	CHECK(Order.Version == 2);
+	CHECK(CountCopies() == 1);
+	Game.Unload();
+	UseScene();
+}
+
+TEST_CASE_FIXTURE(GameFixture, "Without a game, only the question comes")
+{
+	bool isAsked = false;
+	Game.LoadAgain([&] { isAsked = true; });
+	CHECK(isAsked);
+	CHECK_FALSE(Game.IsLoaded());
+}
```

---

## Step 4: Play Mode

The class knows the runtime and the clock, but neither ImGui nor the engine. So the tests can use it without a window.

**Create `Editor/src/Core/PlayMode.h`:**

```cpp
// Editor/src/Core/PlayMode.h
// Chapter 71f: Play Mode — starts the game in the open scene, and brings the scene back afterwards.

#pragma once

#include "Selection.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/GameClock.h>
#include <VizEngine/Core/SceneRuntime.h>

#include <functional>
#include <map>
#include <string>
#include <vector>

namespace Editor
{
	struct PlayOptions
	{
		enum NewBuildChoice { StartAgain, Stop, Wait };
		int NewBuild = StartAgain;   // What a new build of the game does while it plays
		bool StopAtError = false;    // Otherwise the game stands still, and everything can be looked at
		bool FreshLibrary = true;    // Static variables are new in each play, as in the player
		bool ClearConsole = false;
		bool ShowFrame = true;
	};

	enum class PlayState
	{
		Editing,
		Starting,  // Until another scene than the open one is there
		Playing,
		Held,
		Broken,    // Held for good, because the game has thrown an exception
		Stopping   // Until the scene from before the start is there again
	};

	/** What the editor has before the start, and gets back. */
	struct BeforePlay
	{
		std::string Text;       // The scene
		std::string Path;       // The game can open other scenes
		std::string Materials;  // For Assets::ReadChangedMaterials()
		Selection Selected;
	};

	/**
	 * The game plays in the scene that is open, not in a copy. The text of the scene is the way back.
	 */
	class PlayMode
	{
	public:
		PlayOptions Options;
		float Speed = 1.0f;

		/** @param reload Loads the library of the game again, and then the scene of KeepScene(). See Engine::ReloadGame() */
		PlayMode(VizEngine::SceneRuntime& runtime, VizEngine::GameClock& clock, std::function<void()> reload)
			: m_Runtime(runtime), m_Clock(clock), m_Reload(std::move(reload)) {}

		PlayState GetState() const { return m_State; }
		bool IsActive() const { return m_State != PlayState::Editing; }
		bool IsPlaying() const { return m_State == PlayState::Playing; }
		bool CanStep() const { return m_State == PlayState::Playing || m_State == PlayState::Held; }

		/** @param scene Another one to begin with. Empty: the open one */
		void Start(BeforePlay before, const std::string& scene = "");
		void Hold(bool held);
		void Step();  // One frame of GameClock::StepTime. Holds a game that plays
		void Stop();

		/** After each frame of the game. */
		void EndFrame();

		/** @return True if the scene from before the start is there again */
		bool OnSceneLoaded();

		/** For Application::KeepScene(), while the game plays: a new build is there, or Stop() wants the library fresh. */
		std::string KeepScene();
		bool CanReloadGame() const { return !IsActive() || Options.NewBuild != PlayOptions::Wait; }

		/** The game has thrown an exception. */
		void OnFault();

		const BeforePlay& GetBefore() const { return m_Before; }

		/** After the stop: the scene to play again with because there is a new build. */
		bool TakeRestart(std::string& scene);

		/** Remember all values of these entities. They belong to the scene after the stop. */
		void Keep(const std::vector<entt::entity>& entities);

		/** After the stop. @return Those that have their values now. The others are not in the scene, because the game has made them */
		std::vector<entt::entity> ApplyKept();
		size_t GetKeptCount() const { return m_Kept.size(); }

		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		void Begin();

		VizEngine::SceneRuntime& m_Runtime;
		VizEngine::GameClock& m_Clock;
		std::function<void()> m_Reload;

		PlayState m_State = PlayState::Editing;
		BeforePlay m_Before;
		std::string m_FirstScene;
		bool m_IsStepping = false;
		bool m_StartsAgain = false;
		std::map<VizEngine::UUID, std::string> m_Kept;  // As text, because the entities go
	};
}
```

The states and their ways:

```mermaid
flowchart LR
    E[Editing] -- F5 --> P[Playing]
    E -- Shift+F5 --> S[Starting]
    S -- scene is loaded --> P
    P -- F9, F10 --> H[Held]
    H -- F9 --> P
    P -- exception --> B[Broken]
    P -- F8 --> T[Stopping]
    H -- F8 --> T
    B -- F8 --> T
    T -- scene is back --> E
```

**Create `Editor/src/Core/PlayMode.cpp`:**

```cpp
// Editor/src/Core/PlayMode.cpp

#include "PlayMode.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/ComponentFile.h>

#include <utility>

namespace Editor
{
	using VizEngine::Assets;

	void PlayMode::Start(BeforePlay before, const std::string& scene)
	{
		if (IsActive()) return;
		m_Before = std::move(before);
		m_FirstScene = scene;
		m_Kept.clear();
		m_StartsAgain = false;
		if (scene.empty())
			Begin();
		else
		{
			m_State = PlayState::Starting;
			m_Runtime.SwitchScene(scene);
		}
	}

	void PlayMode::Begin()
	{
		m_State = PlayState::Playing;
		m_Clock = {};
		m_Clock.SetSpeed(Speed);
		m_Runtime.SetRunning(true);
	}

	void PlayMode::Hold(bool held)
	{
		if (!CanStep()) return;
		m_State = held ? PlayState::Held : PlayState::Playing;
		m_IsStepping = false;
		m_Clock.SetHeld(held);
		m_Runtime.SetRunning(!held);  // In a pause of the clock, all systems would run on with a time of 0
	}

	void PlayMode::Step()
	{
		if (!CanStep()) return;
		Hold(true);
		m_IsStepping = true;
		m_Clock.StepHeld();
		m_Runtime.SetRunning(true);
	}

	void PlayMode::EndFrame()
	{
		if (m_State == PlayState::Starting)
			Stop();  // The runtime has tried it before this frame, and OnSceneLoaded() did not come
		if (std::exchange(m_IsStepping, false))
			m_Runtime.SetRunning(false);
		if (IsActive())
			m_Clock.SetSpeed(Speed);
	}

	void PlayMode::Stop()
	{
		if (!IsActive() || m_State == PlayState::Stopping) return;
		m_State = PlayState::Stopping;
		m_IsStepping = false;
		m_Runtime.SetRunning(false);
		m_Runtime.SwitchScene("");  // The game may have asked for one in its last frame
		if (Options.FreshLibrary)
			m_Reload();
		else
			m_Runtime.RestoreScene(m_Before.Text, m_Before.Path);
	}

	std::string PlayMode::KeepScene()
	{
		if (m_State != PlayState::Stopping)  // A new build
		{
			m_StartsAgain = Options.NewBuild == PlayOptions::StartAgain;
			m_State = PlayState::Stopping;
			m_IsStepping = false;
			m_Runtime.SetRunning(false);
		}
		m_Runtime.SetScenePath(m_Before.Path);
		return m_Before.Text;
	}

	void PlayMode::OnFault()
	{
		m_IsStepping = false;
		m_Runtime.SetRunning(false);
		if (m_State == PlayState::Stopping)
		{
			// An OnDestroy(), before the scene was read. All behaviours have ended now, so it works the second time
			m_Runtime.RestoreScene(m_Before.Text, m_Before.Path);
			return;
		}
		m_State = PlayState::Broken;
		m_Clock.SetHeld(true);
		m_Runtime.SwitchScene("");
		if (Options.StopAtError)
			Stop();
	}

	bool PlayMode::OnSceneLoaded()
	{
		if (m_State == PlayState::Starting)
			Begin();
		if (m_State != PlayState::Stopping) return false;

		// The scene shares them with its files, so its text does not have them
		for (const std::string& path : Assets::GetChangedMaterials()) Assets::RevertMaterials(path);
		Assets::ReadChangedMaterials(m_Before.Materials);
		m_Clock = {};
		m_State = PlayState::Editing;
		return true;
	}

	bool PlayMode::TakeRestart(std::string& scene)
	{
		scene = m_FirstScene;
		return std::exchange(m_StartsAgain, false);
	}

	void PlayMode::Keep(const std::vector<entt::entity>& entities)
	{
		VizEngine::Scene& scene = m_Runtime.GetScene();
		for (entt::entity entity : entities)
			m_Kept[scene.GetID(entity)] = VizEngine::ToJson(scene.GetRegistry(), entity);
	}

	std::vector<entt::entity> PlayMode::ApplyKept()
	{
		VizEngine::Scene& scene = m_Runtime.GetScene();
		std::vector<entt::entity> entities;
		for (const auto& [id, values] : std::exchange(m_Kept, {}))
		{
			const entt::entity entity = scene.Find(id);
			if (entity != entt::null && VizEngine::FromJson(values, scene.GetRegistry(), entity))
				entities.push_back(entity);
		}
		return entities;
	}

	void PlayMode::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Play Mode", Options)
			.Choice("New Build", &PlayOptions::NewBuild, { "Start Again", "Stop", "Wait" }).Help("What a new build of the game does while it plays. Wait: it is loaded after the stop")
			.Field("Stop at an Error", &PlayOptions::StopAtError).Help("Otherwise the game stands still, and you can look at everything")
			.Field("Fresh Library", &PlayOptions::FreshLibrary).Help("Load the library of the game again after each stop. Its static variables are new then, as in the player")
			.Field("Clear the Console", &PlayOptions::ClearConsole).Help("At each start")
			.Field("Frame", &PlayOptions::ShowFrame).Help("Around the viewport and in the menu bar while the game plays");
	}
}
```

**`Begin()` loads nothing.** The open scene is what its text says, so the behaviours can start in it. Nothing flickers, and your selection stays.

**`Start()` with another scene** has to wait. The runtime loads it before the next frame. Until then, the state is `Starting` and the runtime stands still, or the behaviours of the open scene would start for one frame. If the file is missing, `OnSceneLoaded()` does not come. `EndFrame()` sees this one frame later and stops.

**`Hold()` stops the runtime too, not only the clock.** With a time of 0, each `OnUpdate()` would still run, 60 times per second. Stopping the runtime does not end the behaviours. They are not called, and that is all.

**`Step()`** lets the runtime run for one frame, and `EndFrame()` stops it again. The clock gives this frame exactly 1/60 of a second, however long you have looked at the picture before. So there is one fixed step and one update.

**`Stop()` first calls `SwitchScene("")`.** The game may have asked for the next level in its last frame, and that level would appear instead of your scene. The same is true after an exception.

**`KeepScene()`** answers the engine before the library goes. It is called in two cases. If the state is `Stopping`, we have asked for it. Otherwise there is a new build, and the options say what happens after it. It also sets the path back, because the engine loads the text under the path that the runtime knows. Without this line, you would find your first level under the name of the second one, and the next Ctrl+S would write it there.

**`OnFault()` while it stops** is a special case. An `OnDestroy()` has thrown, so the runtime has dropped the text without reading it. We ask for it again. The second time works, because every behaviour has ended by then, and none ends twice (**Chapter 66**).

**`Keep()`** writes the components of an entity as a text, with `ToJson()` from **Chapter 59**. We cannot keep the entity itself, because it is gone after the stop. The ID is the same, also for a part of a prefab copy.

Add the files to the build:

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/MaterialEditing.h
     src/Core/Picking.cpp
     src/Core/Picking.h
+    src/Core/PlayMode.cpp
+    src/Core/PlayMode.h
     src/Core/Recovery.cpp
     src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/StatisticsTests.cpp
     src/GizmoTests.cpp
     src/PlacingTests.cpp
+    src/PlayModeTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

The fixture of the tests has a `Frame()` that does what `Engine::Run()` does, in the same order:

**Create `Tests/src/PlayModeTests.cpp`:**

```cpp
// Tests/src/PlayModeTests.cpp
// Chapter 71f: Play Mode — the game changes the scene, and the stop brings it back. Works without a window.

#include <doctest.h>

#include <Core/History.h>
#include <Core/PlayMode.h>
#include <Core/SceneDocument.h>
#include <Core/SceneEditing.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Behaviour.h>
#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Material.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>

#include <filesystem>
#include <fstream>
#include <stdexcept>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

struct TestRunner : Behaviour
{
	float Way = 0.0f;
	std::string Fault;  // Where it throws

	static inline int s_Started = 0, s_Updated = 0, s_Destroyed = 0;

	void OnStart() override { s_Started++; }
	void OnUpdate(float deltaTime) override
	{
		s_Updated++;
		Way += deltaTime;
		if (Fault == "update") throw std::runtime_error("no road");
	}
	void OnDestroy() override
	{
		s_Destroyed++;
		if (Fault == "destroy") throw std::runtime_error("no end");
	}
};

struct PlayFixture
{
	static constexpr const char* Brick = "assets/brick.material";
	static constexpr const char* Post = "assets/post.prefab";

	fs::path Folder = fs::temp_directory_path() / "VizPsychePlayTests";
	SceneRuntime Runtime;
	Scene& TestScene = Runtime.GetScene();
	entt::registry& Registry = TestScene.GetRegistry();
	GameClock Clock;
	SceneDocument Document{ Runtime };
	bool WantsReload = false;
	std::string LastFault;
	bool IsBack = false;
	PlayMode Play{ Runtime, Clock, [this] { WantsReload = true; } };

	PlayFixture()
	{
		static const bool s_Once = []
		{
			ComponentRegistry::Register<TestRunner>("TestRunner").Field("Way", &TestRunner::Way).Field("Fault", &TestRunner::Fault);
			return true;
		}();
		(void)s_Once;
		TestRunner::s_Started = TestRunner::s_Updated = TestRunner::s_Destroyed = 0;
		fs::remove_all(Folder);
		fs::create_directories(Folder / "resources/shaders");
		fs::create_directories(Folder / "assets");
		std::ofstream(Folder / "Test.vizproject") << R"({ "name": "VizPsyche Tests", "assets": "assets" })";
		std::ofstream(Folder / "Test.paths.json") << R"({ "engine": "resources", "project": "Test.vizproject" })";
		REQUIRE(Paths::Init(Folder / "Test.paths.json") == "");
		std::ofstream(Folder / Brick) << R"({ "roughness": 0.75 })";

		Add("Second level");
		REQUIRE(SaveScene(Paths::Resolve("assets/b.scene"), TestScene));
		TestScene.Clear();
		Registry.emplace<TestRunner>(Add("Runner"));
		Registry.emplace<PointLight>(Add("Lamp")).Range = 8.0f;
		Registry.emplace<MeshRenderer>(Add("Box")).Surface = Assets::GetMaterial(Brick);
		const entt::entity post = Add("Post");
		TestScene.SetParent(Add("Sign"), post, false);
		REQUIRE(SaveAsPrefab(TestScene, post, Post));
		Runtime.SetRunning(false);
		REQUIRE(Document.Save("assets/a.scene"));
	}
	~PlayFixture()
	{
		Runtime.SetRunning(false);
		for (auto [entity, runner] : Registry.view<TestRunner>().each()) runner.Fault.clear();
		Registry.clear();
		Assets::Clear();
		fs::remove_all(Folder);
	}

	entt::entity Add(const std::string& name)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity);
		return entity;
	}
	entt::entity Get(const std::string& name)
	{
		for (const auto [entity, each] : Registry.view<Name>().each())
			if (each.Value == name) return entity;
		return entt::null;
	}
	TestRunner& GetRunner() { return Registry.get<TestRunner>(Get("Runner")); }

	void Start(const std::string& scene = "")
	{
		Document.Compare();
		Play.Start({ Document.GetText(), Document.GetPath(), Document.GetMaterialText(), {} }, scene);
	}

	template <typename Function>
	void RunGame(Function function)
	{
		try { function(); }
		catch (const std::exception& e)
		{
			LastFault = e.what();
			Play.OnFault();
		}
	}
	// As in Engine::Run()
	void Frame(double time = 0.02)
	{
		const auto load = [this]
		{
			bool isNew = false;
			RunGame([&] { isNew = Runtime.LoadWantedScene(); });
			if (isNew) IsBack |= Play.OnSceneLoaded();
		};
		load();
		if (std::exchange(WantsReload, false))
		{
			const std::string text = Play.KeepScene();
			Runtime.RestoreScene(text, Runtime.GetScenePath());
			load();
		}
		Clock.Advance(time);
		RunGame([&] { Runtime.SwitchBehaviours(); while (Clock.TakeStep()) Runtime.RunSystems(Phase::FixedStep, static_cast<float>(GameClock::StepTime)); });
		RunGame([&] { Runtime.Update(Clock.GetDelta(), Clock.GetStepFraction()); });
		Play.EndFrame();
	}
	std::string GetText() { return WriteSceneText(TestScene); }
};

TEST_CASE_FIXTURE(PlayFixture, "The stop brings back the scene, with and without a fresh library")
{
	SUBCASE("Fresh") { Play.Options.FreshLibrary = true; }
	SUBCASE("Not fresh") { Play.Options.FreshLibrary = false; }
	const std::string before = GetText();
	Start();
	CHECK(Play.IsPlaying());
	Frame();
	Frame();
	CHECK(TestRunner::s_Started == 1);
	CHECK(GetRunner().Way == doctest::Approx(0.04f));
	TestScene.Remove(Get("Lamp"));
	Add("Made by the game");
	Clock.SetScale(0.5f);
	Clock.SetPaused(true);

	Play.Stop();
	CHECK_FALSE(IsBack);
	Frame();
	CHECK(IsBack);
	CHECK(Play.GetState() == PlayState::Editing);
	CHECK(TestRunner::s_Destroyed == 1);
	CHECK_FALSE(Runtime.IsRunning());
	CHECK(GetText() == before);
	CHECK_FALSE(Clock.IsPaused());
	CHECK(Clock.GetScale() == 1.0f);

	// Nothing starts by itself
	Frame();
	CHECK(TestRunner::s_Started == 1);
}

TEST_CASE_FIXTURE(PlayFixture, "The game can open another scene, and play can begin with another one")
{
	const std::string before = GetText();
	SUBCASE("In the game")
	{
		Start();
		Frame();
		Runtime.SwitchScene("assets/b.scene");
	}
	SUBCASE("From the beginning")
	{
		Start("assets/b.scene");
		CHECK(Play.GetState() == PlayState::Starting);
		CHECK_FALSE(Runtime.IsRunning());  // Nothing of the open scene may start
	}
	Frame();
	CHECK(Play.IsPlaying());
	CHECK(Get("Second level") != entt::null);
	CHECK(Runtime.GetScenePath() == "assets/b.scene");
	Runtime.SwitchScene("assets/b.scene");  // Asked for in the last frame
	Play.Stop();
	Frame();
	CHECK(Runtime.GetScenePath() == "assets/a.scene");
	CHECK(GetText() == before);
	Frame();
	CHECK(GetText() == before);
}

TEST_CASE_FIXTURE(PlayFixture, "A scene that cannot be loaded starts nothing")
{
	const std::string before = GetText();
	Start("assets/none.scene");
	Frame();
	Frame();
	CHECK(Play.GetState() == PlayState::Editing);
	CHECK(TestRunner::s_Started == 0);
	CHECK(GetText() == before);
}

TEST_CASE_FIXTURE(PlayFixture, "Materials go back to their values from before the start, saved or not")
{
	const auto material = Assets::GetMaterial(Brick);
	SUBCASE("Saved") {}
	SUBCASE("Not saved") { material->Roughness = 0.5f; }
	const float before = material->Roughness;
	Start();
	Frame();
	material->Roughness = 0.1f;
	Play.Stop();
	Frame();
	CHECK(Registry.get<MeshRenderer>(Get("Box")).Surface->Roughness == doctest::Approx(before));
}

TEST_CASE_FIXTURE(PlayFixture, "Hold, one step, and on")
{
	Start();
	Frame();
	Play.Hold(true);
	const int updates = TestRunner::s_Updated;
	Frame();
	Frame();
	CHECK(TestRunner::s_Updated == updates);
	CHECK(TestRunner::s_Destroyed == 0);

	const float way = GetRunner().Way;
	Play.Step();
	Frame(0.09);
	Frame(0.09);
	CHECK(TestRunner::s_Updated == updates + 1);
	CHECK(GetRunner().Way == doctest::Approx(way + GameClock::StepTime));

	Play.Hold(false);
	Frame();
	CHECK(TestRunner::s_Updated == updates + 2);
	CHECK(TestRunner::s_Started == 1);

	// A step also holds a game that plays
	Play.Step();
	Frame();
	Frame();
	CHECK(Play.GetState() == PlayState::Held);
	CHECK(TestRunner::s_Updated == updates + 3);
	Play.Speed = 2.0f;
	Play.Hold(false);
	Frame();
	const float slow = GetRunner().Way;
	Frame(0.02);
	CHECK(GetRunner().Way == doctest::Approx(slow + 0.04f));
}

TEST_CASE_FIXTURE(PlayFixture, "An exception holds the game for good, and says who it was")
{
	const std::string before = GetText();
	SUBCASE("Hold")
	{
		Start();
		Frame();
		GetRunner().Fault = "update";
		Frame();
		CHECK(LastFault == "TestRunner of \"Runner\": no road");
		CHECK(Play.GetState() == PlayState::Broken);
		CHECK_FALSE(Play.CanStep());
		Play.Hold(false);
		Play.Step();
		const int updates = TestRunner::s_Updated;
		Frame();
		CHECK(TestRunner::s_Updated == updates);
		CHECK(Get("Runner") != entt::null);
		Play.Stop();
	}
	SUBCASE("Stop")
	{
		Play.Options.StopAtError = true;
		Start();
		Frame();
		GetRunner().Fault = "update";
		Frame();
	}
	SUBCASE("While it stops")
	{
		Play.Options.FreshLibrary = false;
		Start();
		Frame();
		GetRunner().Fault = "destroy";
		Play.Stop();
		Frame();
		CHECK(LastFault == "no end");
	}
	SUBCASE("A system")
	{
		Runtime.AddSystem("Rain", Phase::Update, [](Scene&, float) { throw std::runtime_error("no clouds"); });
		Start();
		Frame();
		CHECK(LastFault == "System \"Rain\": no clouds");
		Play.Stop();
	}
	Frame();
	CHECK(Play.GetState() == PlayState::Editing);
	CHECK(GetText() == before);
}

TEST_CASE_FIXTURE(PlayFixture, "A new build of the game while it plays")
{
	const std::string before = GetText();
	std::string first;
	CHECK(Play.CanReloadGame());
	Start("assets/b.scene");
	Frame();
	SUBCASE("Start again") { CHECK(Play.CanReloadGame()); }
	SUBCASE("Stop") { Play.Options.NewBuild = PlayOptions::Stop; }
	SUBCASE("Wait")
	{
		Play.Options.NewBuild = PlayOptions::Wait;
		CHECK_FALSE(Play.CanReloadGame());
	}
	const bool isAgain = Play.Options.NewBuild == PlayOptions::StartAgain;
	WantsReload = true;
	Frame();
	CHECK(Play.GetState() == PlayState::Editing);
	CHECK(GetText() == before);
	CHECK(Play.TakeRestart(first) == isAgain);
	CHECK(first == "assets/b.scene");
	CHECK_FALSE(Play.TakeRestart(first));  // Once
}

TEST_CASE_FIXTURE(PlayFixture, "Values can be kept, also those of a part of a prefab copy")
{
	Start();
	Frame();
	Registry.get<PointLight>(Get("Lamp")).Range = 3.0f;
	Registry.get<Transform>(Get("Sign")).Position.x = 7.0f;
	Registry.get<Transform>(Get("Box")).Position.x = 9.0f;  // Not kept
	const entt::entity made = Add("Made by the game");
	Play.Keep({ Get("Lamp"), Get("Sign"), made });
	Registry.get<PointLight>(Get("Lamp")).Range = 1.0f;  // Too late
	CHECK(Play.GetKeptCount() == 3);
	Play.Stop();
	Frame();
	CHECK(Registry.get<PointLight>(Get("Lamp")).Range == 8.0f);
	CHECK(Play.ApplyKept().size() == 2);
	CHECK(Registry.get<PointLight>(Get("Lamp")).Range == 3.0f);
	CHECK(Registry.get<Transform>(Get("Sign")).Position.x == 7.0f);
	CHECK(Registry.get<Transform>(Get("Box")).Position.x == 0.0f);
	CHECK(Get("Made by the game") == entt::null);
	CHECK(Play.ApplyKept().empty());
}

TEST_CASE_FIXTURE(PlayFixture, "The history goes on after the stop as if nothing had happened")
{
	Editor::History history(Runtime);
	Selection selection;
	history.Clear(GetText());
	Registry.get<PointLight>(Get("Lamp")).Range = 5.0f;
	history.Look(GetText(), selection, true);
	Start();
	Frame();
	TestScene.Remove(Get("Lamp"));
	Play.Stop();
	Frame();
	history.OnSceneRestored(GetText(), selection);
	CHECK_FALSE(history.Look(GetText(), selection, true));
	history.GoTo(0);
	Frame();
	CHECK(Registry.get<PointLight>(Get("Lamp")).Range == 8.0f);
}

TEST_CASE_FIXTURE(PlayFixture, "Fifty plays leave nothing behind")
{
	const std::string before = GetText();
	const size_t entities = Registry.view<Name>().size();
	for (int i = 0; i < 50; i++)
	{
		Start();
		Frame();
		Add("Made by the game");
		Play.Stop();
		Frame();
	}
	CHECK(TestRunner::s_Started == 50);
	CHECK(TestRunner::s_Destroyed == 50);
	CHECK(GetText() == before);
	CHECK(Registry.view<Name>().size() == entities);
}
```

---

## Step 5: What Has to Stand Still

`SceneFiles` compares the scene after each click, sets the star, writes the copy for a crash, and looks whether somebody has changed the scene file. While the game plays, each of these would work with the wrong scene. A copy for a crash from the middle of a game is worse than none.

**Update `Editor/src/SceneFiles.h`:**

```diff

 #include "Commands.h"
 #include "Core/History.h"
+#include "Core/PlayMode.h"
 #include "Core/Recovery.h"
 #include "Core/SceneDocument.h"
 #include "Core/Theme.h"
...

 		/** For Application::KeepScene(). */
 		std::string KeepScene();
+
+		// Chapter 71f
+		/** The game begins to change the scene. Until EndPlaying(), nothing is compared, and nothing is written. */
+		BeforePlay StartPlaying();
+		/** The scene is as before the start, with the same history. */
+		void EndPlaying();
+		/** A step for something that no input has caused. */
+		void AddStep(const std::string& name) { Look(true, name); }

 		void ShowMessage(const std::string& text);
 		void DescribeOptions(VizEngine::FieldFile& file) { m_Recovery.DescribeOptions(file); m_History.DescribeOptions(file); }
...

 		SceneDocument m_Document;
 		std::string m_Title;
+		bool m_IsPlaying = false;  // Chapter 71f
 		bool m_MayHaveChanged = false;
 		double m_NextCompare = 0.0;

```

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 		m_Looks = 1;
 	}

+	// ----- Play mode (Chapter 71f) -----
+
+	BeforePlay SceneFiles::StartPlaying()
+	{
+		Look(m_HasAction);
+		if (!m_HasRecovery)
+			m_Recovery.Write(m_Document);  // The game can crash
+		m_IsPlaying = true;
+		return { m_Document.GetText(), m_Document.GetPath(), m_Document.GetMaterialText(), m_Selection };
+	}
+
+	void SceneFiles::EndPlaying()
+	{
+		m_IsPlaying = false;
+		if (m_Document.IsSceneChanged())
+			m_Document.Compare();  // Saved is still what was saved
+		else
+			m_Document.MarkSaved();  // A new build of the game can have new fields
+		m_History.OnSceneRestored(m_Document.GetText(), m_Selection);
+		m_HasAction = false;
+		m_Looks = 1;
+	}
+
 	// ----- Undo (Chapter 70e) -----

 	bool SceneFiles::Look(bool isAction, const std::string& name)
...

 	void SceneFiles::GoTo(size_t count)
 	{
-		if (m_History.IsRestoring()) return;
+		if (m_History.IsRestoring() || m_IsPlaying) return;
 		Look(false);
 		m_History.GoTo(count);
 	}
...
 		m_IsUnsaved = m_IsSame = false;

 		// Questions that nobody has asked for wait until the user is done with the others (Chapter 67f)
-		CheckFile();
+		if (!m_IsPlaying)
+			CheckFile();
 		if (m_Popup == Popup::None && m_HasRecovery)
 			Show(Popup::Recovery);
 		else if (m_Popup == Popup::None && WaitsForAnswer())
...
 			ImGui::EndPopup();
 		}

-		LookForChanges(hasInput, isBusy);  // Chapter 70e
-		if (!m_HasRecovery)
+		if (!m_IsPlaying)
+			LookForChanges(hasInput, isBusy);  // Chapter 70e
+		if (!m_HasRecovery && !m_IsPlaying)
 			m_Recovery.Update(ImGui::GetTime(), m_Document);
 		DrawName(theme);
 	}
...

 	void SceneFiles::DrawName(const Theme& theme)
 	{
-		const std::string name = m_Document.GetName() + (m_Document.IsChanged() ? "*" : "");
+		const std::string name = m_Document.GetName() + (m_IsPlaying ? " (playing)" : m_Document.IsChanged() ? "*" : "");
 		const std::string title = name + " - " + VizEngine::Paths::GetProjectName() + " - VizPsyche Editor";
 		if (title != m_Title)
 			Engine::Get().SetTitle(title);
```

`StartPlaying()` looks one last time, so that a change from a moment ago gets its step in the history. Then it writes the copy for a crash at once. If the game crashes the editor, your work is there at the next start.

`EndPlaying()` must not call `MarkUnsaved()`. That function forgets what was saved, and the star would never go away again, not even with Ctrl+Z. If the scene had no changes before the start, `MarkSaved()` is right: a new build may have added a field, and this is no change of yours.

The history needs nothing else. It keeps texts, and the text of the scene is the same as before.

Prefab files are not part of the scene, so the way back does not include them. While the game plays, nobody may write them:

**Update `Editor/src/EntityCommands.h`:**

```diff
 	{
 	public:
 		EditingOptions Options;
+
+		bool CanWriteFiles = true;  // Not while the game plays (Chapter 71f)

 		/** @param showFault Tells the user why something is impossible */
 		EntityCommands(Selection& selection, Visibility& visibility, HierarchyPanel& hierarchy, const ViewportPanel& viewport, History& history,
...
 		// Chapter 69c
 		entt::entity GetOuterCopy() const;  // That the main entity belongs to, or entt::null
 		void RevertParts();
+		void DrawFileMenus();  // Chapter 71f
 		void DrawApplyMenu();
 		void DrawApplyQuestion(const Theme& theme);
 		void DrawAddMenu();        // Chapter 69d
```

**Update `Editor/src/EntityCommands.cpp`:**

```diff
 		// Chapter 69c
 		const auto isCopy = [this] { return GetOuterCopy() != entt::null && VizEngine::IsPrefabComplete(GetScene(), GetOuterCopy()); };
 		const auto isPart = [this, isCopy] { return isCopy() && m_Selection.GetMain() != GetOuterCopy(); };
-		commands.push_back({ "Prefab", "Save as Prefab...", "", [this] { SaveAsPrefab(); }, {}, isSelected });  // Chapter 70b
+		commands.push_back({ "Prefab", "Save as Prefab...", "", [this] { SaveAsPrefab(); }, {}, [this, isSelected] { return CanWriteFiles && isSelected(); } });  // Chapter 70b
 		commands.push_back({ "Prefab", "Revert Part", "", [this] { RevertParts(); }, {}, isPart });
 		commands.push_back({ "Prefab", "Revert Whole Copy", "", [this] { VizEngine::RevertPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
 		commands.push_back({ "Prefab", "Unpack", "", [this] { VizEngine::UnpackPrefab(GetScene(), GetOuterCopy()); }, {}, isCopy });
...
 		if (const Loss loss = CountLoss(GetScene(), entities); !Options.AskBeforeDelete && (loss.References > 0 || loss.HasActiveCamera))
 			VP_WARN("Deleted {} entities. References of others that are empty now: {}{}", loss.Entities, loss.References,
 				loss.HasActiveCamera ? ". The scene has no camera any more" : "");  // Chapter 70e
-		const entt::entity next = DeleteEntities(GetScene(), entities);
+		entt::entity next = entt::null;
+		VizEngine::Engine::Get().RunGame([&] { next = DeleteEntities(GetScene(), entities); });  // Chapter 71f

 		// Nothing that the user cannot see, because the next Delete would hit it
 		const bool isVisible = next != entt::null && m_Hierarchy.HasLine(GetScene(), next);
...

 	void EntityCommands::Apply(const ChangeLine& change, entt::entity copy)
 	{
+		if (!CanWriteFiles)
+		{
+			m_ShowFault("Prefab files cannot change while the game plays. Keep the changes, and apply them after the stop.");  // Chapter 71f
+			return;
+		}
 		m_Value = change.Value;
 		m_ValueName = change.Name;
 		m_ValueEntity = GetScene().GetID(change.Entity);
...
 		ImGui::EndMenu();
 	}

+	void EntityCommands::DrawFileMenus()
+	{
+		if (!CanWriteFiles) return;  // Chapter 71f
+		DrawApplyMenu();
+		DrawAddMenu();
+		DrawOtherFileMenu();
+	}
+
 	void EntityCommands::DrawMenu(const std::vector<Command>& commands, bool isOnLine)
 	{
 		m_IsBelow = isOnLine;
...
 		ImGui::Separator();
 		if (!ImGui::BeginMenu("Prefab##Copy")) return;
 		DrawMenuItems(commands, "Prefab");
-		DrawApplyMenu();
-		DrawAddMenu();
-		DrawOtherFileMenu();
+		DrawFileMenus();
 		ImGui::EndMenu();
 	}

...
 			}
 			if (ImGui::BeginMenu("Prefab"))
 			{
-				DrawApplyMenu();
-				DrawAddMenu();
-				DrawOtherFileMenu();
+				DrawFileMenus();
 				ImGui::EndMenu();
 			}
 			ImGui::EndMainMenuBar();
```

You can still delete entities. But this calls their `OnDestroy()`, in the middle of our own menus. An exception from there has to go to `RunGame()` too. The same is true for the inspector, which can remove a component:

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 		ImGui::End();

 		if (m_Next)
-			std::exchange(m_Next, nullptr)();
+			VizEngine::Engine::Get().RunGame(std::exchange(m_Next, nullptr));  // It can end behaviours (Chapter 71f)
 	}

 	// =========================================================================
```

And one function for an option of the next step:

**Update `Editor/src/Panels/ConsolePanel.h`:**

```diff

 		void DescribeOptions(VizEngine::FieldFile& file);  // Chapter 67c

+		void Clear() { m_History->Clear(); }  // Chapter 71f
+
 	private:
 		std::shared_ptr<LogHistory> m_History;
 		std::deque<LogLine> m_Lines;
```

---

## Step 6: Buttons, Keys and a Frame

New icons, and a color:

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* EyeOff = "\xEF\x81\xB0";      // f070 eye-slash
 	inline constexpr const char* Globe = "\xEF\x82\xAC";       // f0ac globe
 	inline constexpr const char* Grip = "\xEF\x96\x8E";        // f58e grip-vertical
+	inline constexpr const char* Hold = "\xEF\x81\x8C";        // f04c pause
+	inline constexpr const char* Keep = "\xEF\x82\x8D";        // f08d thumbtack
 	inline constexpr const char* Link = "\xEF\x83\x81";        // f0c1 link
 	inline constexpr const char* Lock = "\xEF\x80\xA3";        // f023 lock
 	inline constexpr const char* LockOpen = "\xEF\x8F\x81";    // f3c1 lock-open
...
 	inline constexpr const char* Menu = "\xEF\x85\x82";        // f142 ellipsis-vertical
 	inline constexpr const char* Move = "\xEF\x82\xB2";        // f0b2 up-down-left-right
 	inline constexpr const char* Options = "\xEF\x87\x9E";     // f1de sliders
+	inline constexpr const char* Play = "\xEF\x81\x8B";        // f04b play
 	inline constexpr const char* Remove = "\xEF\x80\x8D";      // f00d xmark
 	inline constexpr const char* Reset = "\xEF\x83\xA2";       // f0e2 arrow-rotate-left
 	inline constexpr const char* Scale = "\xEF\x90\xA4";       // f424 up-right-and-down-left-from-center
 	inline constexpr const char* Select = "\xEF\x89\x85";      // f245 arrow-pointer
 	inline constexpr const char* Sky = "\xEF\x9B\x84";         // f6c4 cloud-sun
+	inline constexpr const char* Step = "\xEF\x81\x91";        // f051 forward-step
+	inline constexpr const char* Stop = "\xEF\x81\x8D";        // f04d stop
 	inline constexpr const char* Sun = "\xEF\x86\x85";         // f185 sun
 	inline constexpr const char* Surface = "\xEF\x97\xBD";     // f5fd layer-group
 	inline constexpr const char* Target = "\xEF\x81\x9B";      // f05b crosshairs
```

**Update `Editor/src/Core/Theme.h`:**

```diff
 		glm::vec3 AxisX{ 0.93f, 0.27f, 0.32f };          // Handles (Chapter 71d)
 		glm::vec3 AxisY{ 0.47f, 0.78f, 0.25f };
 		glm::vec3 AxisZ{ 0.27f, 0.53f, 0.96f };
+		glm::vec3 Playing{ 0.25f, 0.65f, 0.42f };        // Around the game (Chapter 71f)

 		bool operator==(const Theme&) const = default;
 	};
```

**Update `Editor/src/Core/Theme.cpp`:**

```diff
 			.Color("Grid", &Theme::Grid).Help("On the ground in the viewport")
 			.Color("X Axis", &Theme::AxisX).Help("Of the handles in the viewport")
 			.Color("Y Axis", &Theme::AxisY)
-			.Color("Z Axis", &Theme::AxisZ);
+			.Color("Z Axis", &Theme::AxisZ)
+			.Color("Playing", &Theme::Playing).Help("Around the viewport and in the menu bar while the game plays. Held: the color of a warning, after an error: that of an error");
 	}

 	bool ReadTheme(const std::filesystem::path& file, Theme& theme)
```

**Update `VizEngine/src/resources/editor/themes/dark.theme.json`:**

```diff
 		"Grid": [0.75, 0.75, 0.75],
 		"X Axis": [0.93, 0.27, 0.32],
 		"Y Axis": [0.47, 0.78, 0.25],
-		"Z Axis": [0.27, 0.53, 0.96]
+		"Z Axis": [0.27, 0.53, 0.96],
+		"Playing": [0.25, 0.65, 0.42]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/light.theme.json`:**

```diff
 		"Grid": [0.75, 0.75, 0.75],
 		"X Axis": [0.93, 0.27, 0.32],
 		"Y Axis": [0.47, 0.78, 0.25],
-		"Z Axis": [0.27, 0.53, 0.96]
+		"Z Axis": [0.27, 0.53, 0.96],
+		"Playing": [0.25, 0.65, 0.42]
 	}
 }
```

**Update `VizEngine/src/resources/editor/themes/high contrast.theme.json`:**

```diff
 		"Grid": [1.0, 1.0, 1.0],
 		"X Axis": [1.0, 0.3, 0.3],
 		"Y Axis": [0.4, 1.0, 0.2],
-		"Z Axis": [0.35, 0.65, 1.0]
+		"Z Axis": [0.35, 0.65, 1.0],
+		"Playing": [0.2, 1.0, 0.5]
 	}
 }
```

The toolbar of **Chapter 71d** has only known commands that are always possible. Hold is not:

**Update `Editor/src/Commands.cpp`:**

```diff
 			if (command.Menu != menu || !command.Icon) continue;
 			const bool isOn = command.IsOn && command.IsOn();
 			ImGui::PushStyleColor(ImGuiCol_Button, isOn ? ImGui::GetStyleColorVec4(ImGuiCol_ButtonActive) : ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
+			ImGui::BeginDisabled(command.IsPossible && !command.IsPossible());  // Chapter 71f
 			if (ImGui::Button((command.Icon() + "###" + command.Name).c_str()))
 				command.Run();
+			ImGui::EndDisabled();
 			ImGui::PopStyleColor();
 			const std::string name = command.Label ? command.Label() : command.Name;
 			ImGui::SetItemTooltip("%s", (command.Keys.empty() ? name : name + " (" + command.Keys + ")").c_str());
```

The viewport gets the frame. Its camera now uses the measured time, with the limit of the clock:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 #include <VizEngine/Renderer/RenderView.h>

 #include <functional>
+#include <optional>
 #include <map>
 #include <optional>
 #include <set>
...
 		IconOptions Icons;           // Chapter 71b
 		GridOptions Grid;
 		Gizmo Handles;               // Chapter 71d
+		std::optional<glm::vec3> FrameColor;  // Chapter 71f

 		static constexpr const char* Name = "Viewport";

```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		look.Width = Selecting.OutlineWidth;
 		look.HiddenOpacity = Selecting.HiddenOpacity;

-		// Not the time of the game, which can stand still (Chapter 63)
-		m_Camera.Update(ReadInput(scene, selection), Engine::Get().GetClock().GetUnscaledDelta());
+		// Not the time of the game, which can stand still (Chapter 63). The clock can be held as a whole (Chapter 71f)
+		m_Camera.Update(ReadInput(scene, selection), std::min(Engine::Get().GetDeltaTime(), static_cast<float>(VizEngine::GameClock::MaxFrameTime)));

 		// Before the picture, or the object would be one frame behind its handles (Chapter 71d)
 		UpdateDrag(scene, selection);
...
 				DrawHandles(theme);
 				DrawIsolation(corner, size, visibility);
 			}
+			if (FrameColor)  // Chapter 71f
+				ImGui::GetWindowDrawList()->AddRect(corner, corner + size, ImGui::ColorConvertFloat4ToU32(ImVec4(FrameColor->r, FrameColor->g, FrameColor->b, 1.0f)),
+					0.0f, ImDrawFlags_None, 0.2f * ImGui::GetFontSize());
 			DrawOverlay(scene, corner);
 			DrawList(scene, selection);
 		}
```

Now everything comes together in the application:

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/IdleTimer.h"
 #include "Core/Layout.h"
 #include "Core/LogHistory.h"
+#include "Core/PlayMode.h"
 #include "Core/RenderingOptions.h"
 #include "Core/Selection.h"
 #include "Core/Visibility.h"
...
 #include <VizEngine/Application.h>
 #include <VizEngine/Core/FieldFile.h>
 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Engine.h>

 #include <memory>
 #include <vector>
...
 		void OnUpdate(float deltaTime) override;
 		void OnEvent(VizEngine::Event& event) override;
 		void OnImGuiRender() override;
-		bool CanQuit() override { return m_SceneFiles.CanQuit(); }
+		bool CanQuit() override;
 		std::string KeepScene() override;
+		bool OnGameFault(const std::string& fault) override;  // Chapter 71f
+		bool CanReloadGame() override { return m_Play.CanReloadGame(); }
 		void OnDestroy() override;

 	private:
 		void AddCommands();
 		void AddTools();  // Chapter 71d
 		void DropSelection();  // Chapter 71e
+
+		// Chapter 71f
+		void AddPlayCommands();
+		void Play(const std::string& scene = "");
+		void OnPlayEnd(VizEngine::Scene& scene);
+		void DrawPlayBar();
+		glm::vec3 GetPlayColor() const;
+
 		void LoadPreferences();
 		void ApplyRendering();
 		void UpdateIdle();
...
 		SceneFiles m_SceneFiles{ m_Selection };  // Chapter 67e
 		bool m_IsSameScene = false;  // It comes again after a new build of the game (Chapter 67f)

+		// Chapter 71f
+		PlayMode m_Play{ VizEngine::Engine::Get().GetSceneRuntime(), VizEngine::Engine::Get().GetClock(), [] { VizEngine::Engine::Get().ReloadGame(); } };
+		float m_PlayBarWidth = 0.0f;
+		bool m_IsDrawing = false;    // In OnImGuiRender()
+		bool m_WantsQuit = false;    // The user, and not the game
+
 		HierarchyPanel m_Hierarchy;  // Chapter 69
 		EntityCommands m_Entities{ m_Selection, m_Visibility, m_Hierarchy, m_Viewport, m_SceneFiles.GetHistory(), [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
 		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); },  // Chapter 70
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 #include <VizEngine/Core/SceneRuntime.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/Events/ApplicationEvent.h>
+#include <VizEngine/Log.h>
 #include <VizEngine/Renderer/EntityShapes.h>
 #include <VizEngine/Renderer/SceneRenderer.h>

 #include <imgui.h>
 #include <imgui_internal.h>  // DockBuilder
-
+#include <spdlog/fmt/fmt.h>
+
+#include <algorithm>
 #include <utility>

 namespace Editor
...
 			m_Commands.push_back({ menu, name, keys, [&value] { value = !value; }, [&value] { return value; } });
 		};
 		m_SceneFiles.AddCommands(m_Commands);
+		// They belong to the scene as it was before the start (Chapter 71f)
+		for (Command& command : m_Commands)
+			command.IsPossible = [this, isPossible = command.IsPossible] { return !m_Play.IsActive() && (!isPossible || isPossible()); };
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
-		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
+		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [this] { m_WantsQuit = true; Engine::Get().Quit(); } });
 		m_Entities.AddCommands(m_Commands);
 		m_Hierarchy.DrawMenu = [this](bool isOnLine) { m_Entities.DrawMenu(m_Commands, isOnLine); };
 		AddTools();  // Chapter 71d
+		AddPlayCommands();  // Chapter 71f
 		addSwitch("View", "Grid", "G", m_Viewport.Grid.Show);  // Chapter 71b
 		addSwitch("View", "Icons", "", m_Viewport.Icons.Show);
 		addSwitch("View", "All Shapes", "Ctrl+L", m_Viewport.Options.ShowShapes);
...
 			names += "\n" + name;
 		if (!names.empty())
 			m_SceneFiles.ShowMessage("There is nothing below:" + names);
+	}
+
+	// ----- Play mode (Chapter 71f) -----
+
+	void EditorApp::AddPlayCommands()
+	{
+		const auto isEditing = [this] { return !m_Play.IsActive(); };
+		const auto isRunning = [this] { return m_Play.CanStep(); };
+		const auto add = [this](const char* name, const char* keys, const char* icon, std::function<void()> run, std::function<bool()> isPossible, std::function<bool()> isOn = {})
+		{
+			m_Commands.push_back({ "Game", name, keys, std::move(run), std::move(isOn), std::move(isPossible) });
+			if (icon)
+				m_Commands.back().Icon = [icon] { return icon; };
+		};
+		add("Play", "F5", Icons::Play, [this] { Play(); }, isEditing);
+		add("Play the First Scene", "Shift+F5", nullptr, [this] { Play(VizEngine::Paths::GetStartScene()); },
+			[isEditing] { return isEditing() && !VizEngine::Paths::GetStartScene().empty(); });
+		add("Hold", "F9", Icons::Hold, [this] { m_Play.Hold(m_Play.IsPlaying()); }, isRunning, [this] { return m_Play.GetState() == PlayState::Held; });
+		add("One Step", "F10", Icons::Step, [this] { m_Play.Step(); }, isRunning);
+		m_Commands.back().Repeats = true;
+		add("Stop", "F8", Icons::Stop, [this] { m_Play.Stop(); }, [this] { return m_Play.IsActive(); });
+		add("Keep Changes", "K", Icons::Keep, [this] { m_Play.Keep(m_Selection.GetEntities(Engine::Get().GetSceneRuntime().GetScene())); },
+			[this] { return m_Play.IsActive() && m_Selection.GetCount() > 0; });
+		m_Commands.back().Label = [this] { return m_Play.GetKeptCount() > 0 ? fmt::format("Keep Changes ({} kept)", m_Play.GetKeptCount()) : std::string("Keep Changes"); };
+	}
+
+	void EditorApp::Play(const std::string& scene)
+	{
+		m_WantsQuit = false;  // An earlier wish, which the user has taken back
+		if (m_Play.Options.ClearConsole)
+			m_Console.Clear();
+		m_Play.Start(m_SceneFiles.StartPlaying(), scene);
+	}
+
+	// The scene is as before the start
+	void EditorApp::OnPlayEnd(VizEngine::Scene& scene)
+	{
+		m_Selection = m_Play.GetBefore().Selected;
+		m_Selection.Update(scene);
+		m_SceneFiles.EndPlaying();
+
+		const size_t kept = m_Play.GetKeptCount();
+		if (const std::vector<entt::entity> entities = m_Play.ApplyKept(); !entities.empty())
+			m_SceneFiles.AddStep(entities.size() == 1 ? "Kept changes of " + GetName(scene, entities.front()) : fmt::format("Kept changes of {} entities", entities.size()));
+		else if (kept > 0)
+			m_SceneFiles.ShowMessage("Nothing was kept. The game has made these entities, so the scene does not have them.");
+
+		if (std::exchange(m_WantsQuit, false))
+			Engine::Get().Quit();
+		else if (std::string first; m_Play.TakeRestart(first))
+			Play(first);
+	}
+
+	bool EditorApp::OnGameFault(const std::string& fault)
+	{
+		if (!m_Play.IsActive()) return false;
+		VP_ERROR("The game has thrown an exception. {}", fault);
+		m_Play.OnFault();
+
+		// It may have left windows open that it has begun. In OnImGuiRender(), they would be our own
+		ImGuiContext& context = *ImGui::GetCurrentContext();
+		if (!m_IsDrawing && context.WithinFrameScope)
+		{
+			const bool canAssert = std::exchange(context.IO.ConfigErrorRecoveryEnableAssert, false);
+			ImGui::ErrorRecoveryTryToRecoverState(&context.StackSizesInNewFrame);
+			context.IO.ConfigErrorRecoveryEnableAssert = canAssert;
+		}
+		return true;
+	}
+
+	bool EditorApp::CanQuit()
+	{
+		if (!m_Play.IsActive()) return m_SceneFiles.CanQuit();
+		m_Play.Stop();  // If the user wants to quit, OnPlayEnd() goes on with it. Quit() in the game only ends the game
+		return false;
+	}
+
+	glm::vec3 EditorApp::GetPlayColor() const
+	{
+		const Theme& theme = m_Appearance.GetTheme();
+		return m_Play.GetState() == PlayState::Broken ? theme.Error : m_Play.GetState() == PlayState::Held ? theme.Warning : theme.Playing;
+	}
+
+	// In the middle of the menu bar
+	void EditorApp::DrawPlayBar()
+	{
+		if (!ImGui::BeginMainMenuBar()) return;
+		const float slider = 5.0f * ImGui::GetFontSize();
+		ImGui::SetCursorPosX(std::max(0.5f * (ImGui::GetWindowWidth() - m_PlayBarWidth), ImGui::GetCursorPosX()));  // Not over the menus of a narrow window
+		const float begin = ImGui::GetCursorPosX();
+		DrawToolbar(m_Commands, "Game");
+		ImGui::SetNextItemWidth(slider);
+		ImGui::SliderFloat("##Speed", &m_Play.Speed, 0.1f, 4.0f, "%.2f x", ImGuiSliderFlags_Logarithmic | ImGuiSliderFlags_AlwaysClamp);
+		if (ImGui::IsItemClicked(ImGuiMouseButton_Right))
+			m_Play.Speed = 1.0f;
+		ImGui::SetItemTooltip("Speed of the game. Right click: normal");
+		ImGui::SameLine();
+		m_PlayBarWidth = ImGui::GetCursorPosX() - begin;  // For the next frame
+		ImGui::EndMainMenuBar();
 	}

 	// Chapter 67c
...
 		m_Preferences.AddKeys(m_File, m_Commands);
 		m_Layouts.DescribeOptions(m_File);
 		m_SceneFiles.DescribeOptions(m_File);
+		m_Play.DescribeOptions(m_File);  // Chapter 71f
 		DescribePanels(m_File, m_Open);

 		m_File.Load();
...

 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
 	{
+		// Chapter 71f
+		const bool isBack = m_Play.OnSceneLoaded();
+		if (isBack || m_Play.IsActive())
+		{
+			m_Viewport.ForgetEntities();
+			if (isBack) OnPlayEnd(scene);
+			else m_Selection.Update(scene);  // The game has opened it. The rest still belongs to the scene from before the start
+			m_Inspector.OnSceneLoaded();
+			return;
+		}
+
 		if (!m_IsSameScene && !m_SceneFiles.GetHistory().IsRestoring())  // Chapter 70e
 		{
 			m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
...

 	std::string EditorApp::KeepScene()
 	{
+		if (m_Play.IsActive()) return m_Play.KeepScene();  // Chapter 71f
 		m_IsSameScene = true;  // A new scene has no path, so the viewport cannot know it
 		return m_SceneFiles.KeepScene();
 	}
...
 			m_HasFocus = true;
 		else if (event.GetEventType() == VizEngine::EventType::WindowLostFocus)
 			m_HasFocus = false;
+		else if (event.GetEventType() == VizEngine::EventType::WindowClose)
+			m_WantsQuit = true;  // Chapter 71f
 	}

 	void EditorApp::OnImGuiRender()
 	{
+		// Chapter 71f
+		m_IsDrawing = true;
+		const bool wasStarting = m_Play.GetState() == PlayState::Starting;
+		m_Play.EndFrame();
+		if (wasStarting && !m_Play.IsPlaying())
+			m_SceneFiles.ShowMessage("The first scene cannot be loaded. The console says why.");
+		if (m_Play.IsActive())
+		{
+			// All keys belong to the editor. ImGui alone would give them to the game while no panel has the focus
+			ImGui::SetNextFrameWantCaptureKeyboard(true);
+			if (!m_Viewport.IsMoving())
+				VizEngine::Input::SetCursorCaptured(false);  // The game must not take the mouse either
+		}
+		m_Entities.CanWriteFiles = !m_Play.IsActive();
+		m_Viewport.FrameColor = m_Play.IsActive() && m_Play.Options.ShowFrame ? std::optional(GetPlayColor()) : std::nullopt;
+
 		m_Appearance.Update();
+		if (m_Viewport.FrameColor)
+		{
+			const glm::vec3 color = glm::mix(m_Appearance.GetTheme().Background, *m_Viewport.FrameColor, 0.35f);
+			ImGui::PushStyleColor(ImGuiCol_MenuBarBg, ImVec4(color.r, color.g, color.b, 1.0f));
+		}
 		DrawMenuBar(m_Commands);
+		if (m_Viewport.FrameColor)
+			ImGui::PopStyleColor();
+		DrawPlayBar();
 		m_Entities.Draw(m_Appearance.GetTheme());
 		m_ResetLayout |= m_Layouts.DrawMenu(m_Open);
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c).
...
 		m_WasWidgetActive = isWidgetActive;
 		DrawSceneFiles(isWidgetActive);
 		UpdateIdle();
+		m_IsDrawing = false;
 	}

 	// Chapter 70
...
 		if (last && typed && typed != last)
 			isWidgetActive = false;
 		m_SceneFiles.Draw(m_Appearance.GetTheme(), hasInput, isWidgetActive || VizEngine::Input::IsCursorCaptured());
+		if (m_Play.IsActive()) return;  // The game can open other scenes (Chapter 71f)
 		m_Viewport.SetScenePath(Engine::Get().GetSceneRuntime().GetScenePath());  // Save As changes it
 		m_Visibility.SetPath(Engine::Get().GetSceneRuntime().GetScenePath());
 	}
...
 	{
 		// The trail has everything that ImGui got from mouse and keyboard for this frame
 		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown();
-		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), m_HasFocus);
+		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying(), m_HasFocus);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

```

This is much code, but each part answers one question.

**Which commands are possible?** All commands of `SceneFiles` get one more condition: New, Open, Save, Undo and Redo wait until the stop. We add it from outside, so `SceneFiles` does not have to know why.

**Whose scene is loaded?** `OnSceneLoaded()` now has three cases. The scene from before is back. Or the game has opened a level, and then the camera, the hidden entities and the history must not notice. Or you have opened a scene, as always.

**Who gets the keys?** ImGui tells the engine whether it wants the keyboard, and `InputActions` blocks the game then (**Chapter 64**). But it does not always want it, for example after a popup has closed. Then W would choose a tool and move the duck. `SetNextFrameWantCaptureKeyboard()` makes this clear in each frame. The cursor belongs to the editor too, so a game cannot capture it. A gamepad is not blocked. With one, the duck should hop.

**What is left of an exception?** DuckDuckRun opens a window for its text with `StartOverlay()`, and closes it with `EndWindow()`. If something throws in between, ImGui has a window that nobody closes, and all of our panels would land in it. ImGui 1.92 can go back to the state that it had at the start of the frame. But only between the frame's start and our own panels. If the exception comes from a click in our menu, this would close our own windows. `m_IsDrawing` tells the two cases apart.

**Who wants to quit?** When you close the window, play mode stops first, and then the usual question about unsaved changes comes. When the game calls `Quit()`, only play mode ends. Both arrive in `CanQuit()`, so `m_WantsQuit` remembers if it was you.

---

## Build and Run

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

Then build DuckDuckRun and open it in the editor, as in **Chapter 70d**.

### Check it

Open the scene `level3.scene`:

1. **Press F5.** The cars drive. They are in the hierarchy, and the text of the game is in the corner of the window.
2. **Fly around** with the right mouse button. The game goes on.
3. **Press F9.** Everything stands still, and the frame is yellow. Click on a car and look at its values:

   ![The game is held. The menu bar and the frame are yellow, a car is selected, and the inspector shows its values](../images/71f-held.png)

4. **Hold F10.** The cars move on, 1/60 of a second at a time.
5. **Pull the slider** in the menu bar to 0.25, and press F9. The cars crawl. A right click on the slider brings back the normal speed.
6. **Press F8.** The cars are gone, and the title has no star:

   ![After the stop: no cars, no frame, and the history has only the line Opened level3](../images/71f-stop.png)

7. **Press F5, select "Look", and change its Exposure** in the inspector. The room gets brighter while the cars drive. Press **K** and then F8. The room stays bright, and the history has a step for it:

   ![The scene after the stop. The room is brighter than before, and the history says Kept changes of Look](../images/71f-keep.png)

8. **Press Ctrl+Z.** The room is dark again.

Now let the game fail. Add two lines to `Flicker` in DuckDuckRun:

```text
#include <stdexcept>            at the top of the file
throw std::runtime_error("the lamp is broken");      in Flicker::OnUpdate()
```

Press F5 in the editor first, and then build the game. The editor finds the new build, brings the scene back, and starts to play again. A moment later, the frame is red:

![The game has stopped after an exception. The frame is red, and the console names the behaviour Flicker, its entity, and the text of the exception](../images/71f-fault.png)

Everything is still there, and you can look at it. The game cannot go on, so only Stop is possible. Remove both lines and build again. The new build starts by itself, without F8.

The options are in the preferences, group **Play Mode**:

![The options of play mode: New Build, Stop at an Error, Fresh Library, Clear the Console and Frame](../images/71f-options.png)

---

## What Does It Cost?

Measured in Release:

| What | Time |
|---|---|
| Stop in level 3 of DuckDuckRun | 210 to 235 ms |
| The same without **Fresh Library** | about 10 ms |
| Stop in a project with one behaviour and eight entities | 6 to 8 ms |

Loading a library takes a few milliseconds. The rest is the price of an empty scene: when nobody uses a model or a texture any more, `Assets` lets go of it, and a moment later it is loaded again. If this is too slow for a large level, switch off **Fresh Library**. Then models and textures stay, and the static variables too. After 30 plays in a row, the editor uses as much memory as after the first one.

---

## Limits of the Method

- **A crash is no exception.** A null pointer or an endless loop in the game still takes the editor with it. The copy for a crash from the start is there at the next start.
- **K keeps everything.** It also keeps where the game has moved the entity, not only what you have changed.
- **New and deleted entities cannot be kept,** and materials neither.
- **No undo while the game plays.**
- **No keys for the game,** and its text is in the corner of the window instead of the picture.
- **Files stay changed.** If the game writes a file, the stop does not bring the old one back.
- **`thread_local` variables** can keep a library in memory (**Chapter 66e**). Then its static variables stay too, and the console has a warning.
- **Not tried:** Windows, a gamepad, and a game that captures the cursor.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| After the stop, the scene has the name of another level | The runtime keeps the path of the scene that the game has opened | `SetScenePath()` in `KeepScene()` |
| After the stop, another level is open | The game has asked for it in its last frame | `SwitchScene("")` in `Stop()` |
| The star stays after the stop, even after Ctrl+Z | `MarkUnsaved()` has forgotten the saved text | `Compare()` |
| The second play is different from the first | Static variables of the game | Load the library again |
| A step moves everything too far | The clock used the measured time, and you have looked at the picture for a while | `SetHeld()` with `StepHeld()` |
| After an exception, all panels are inside of a small gray window | The game has not closed its window | `ErrorRecoveryTryToRecoverState()` |
| The editor crashes after an exception | The exception belongs to a library that is gone | Copy the text, and leave the `catch` block first |
| W moves the duck and chooses a tool | ImGui does not always want the keyboard | `SetNextFrameWantCaptureKeyboard()` |

---

## Milestone

**Chapter 71f Complete — Play Mode**

At this point, your engine has:

**A game that plays inside of the editor**, with hold, single steps and speed.

**A way back** for the scene, the materials, the clock, the selection and the history.

**Errors with a name** that do not end the editor.

**14 more tests**, none of which needs a window.

---

## Exercises

1. **Held from the beginning.** Add an option that holds the game in its first frame, so that you can go through the start step by step. *Check:* press F5 and then F10 a few times. The cars appear with the first step, and the duck is at its place.
2. **Until something happens.** Add a command that plays until the console has a new warning, and then holds. `LogHistory` knows its lines. *Check:* let a behaviour write a warning after three seconds. The game stands still, and the last line of the console is this warning.
3. **Only what you have changed.** K keeps all values. Remember the text of an entity from the start, and at K leave out each value that you did not touch in the inspector. *Check:* let the duck turn, change its **Height**, press K and stop. The height is new, and the rotation is the old one.

---

## What's Next

The game runs, but you watch it from the outside, and you cannot play it.

**Chapter 71g: Game View** adds a second panel with the picture of the game's own camera. It gives keys, mouse and cursor to the game, and takes them back.

> **Next:** [Chapter 71g: Game View](71g_GameView.md)

> **Previous:** [Chapter 71e: Placing](71e_Placing.md)

> **Index:** [Table of Contents](INDEX.md)
