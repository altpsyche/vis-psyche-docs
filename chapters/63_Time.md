\newpage

# Chapter 63: Time

In this chapter, the engine gets a clock for the game. You can pause the game, slow it down, and move it on in single steps, while the camera still flies. And when the program is stuck for a second, the objects no longer jump.

---

## Introduction

Since **Chapter 14**, we multiply every movement by `deltaTime`, the time since the last frame. So the cube turns equally fast at 30 and at 300 frames per second.

This works as long as all frames are short. But a program can get stuck: Windows stops it while you move the window, a debugger stops it at a breakpoint, a large file takes a second to load. Then `deltaTime` is 1.0 instead of 0.016, and everything moves as far as it normally does in 60 frames.

| Before | One long frame later |
|---|---|
| ![The brick cube on the terrace, with one edge towards us](../images/63-jump-start.png) | ![The same scene. The cube has turned by almost 30 degrees, and we see one side nearly from the front](../images/63-jump-before.png) |

For a turning cube, this is ugly. For a ball that flies towards a wall, it is a mistake: in one frame it is in front of the wall, and in the next one behind it.

There is a second problem. How do we pause? **Animation Speed** in **Scene Controls** can be 0, but look at how it works: `OnUpdate()` multiplies `deltaTime` by it, four times by hand. Forget it once, and something moves in the pause. At night, you can even see such a place. The stars twinkle on, because in **Chapter 58d** they got a clock of their own.

**This chapter's solution**: we stop giving the measured time to the game. The engine measures how long the last frame was, and then a clock *decides* how much time passes in the game.

The idea to keep from this chapter: **real time is measured, game time is decided.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **GameClock.h / GameClock.cpp** | Turns measured time into game time: limit, pause, scale, single steps. |
| **Engine** update | Owns the clock, and gives game time to `OnUpdate()`. |
| **SceneRenderer**, **SkyAtmosphere** update | The stars twinkle in game time. |
| **SandboxApp.cpp** update | The section **Time**, and the keys **F8** and **F9**. |
| **GameClockTests.cpp** | 5 tests. |

---

## Background

### Who needs which time?

At first it seems that one number is enough. Let us ask three parts of the Sandbox what they need:

| Who | In a pause | After a freeze of one second |
|---|---|---|
| Spinning cube, lamp, sky | Stands still | Moves on by a small amount |
| Camera | Still flies | Moves on by a small amount |
| Frame rate in the table | Still counts | Wants to know about the whole second |

Each row is different, so there are three times:

```mermaid
flowchart LR
    A[Measured time] --> B[Frame rate]
    A --> C[Limit: 0.1 s]
    C --> D[Unscaled time]
    D --> E[Camera]
    D --> F[Pause and scale]
    F --> G[Game time]
    G --> H[Everything in the game]
```

**Measured time** is the truth. We already have it: `Engine::GetDeltaTime()`.

**Unscaled time** has a limit. If you hold **W** while the program is stuck for a second, you do not want to be 5 meters away afterwards.

**Game time** also knows about the pause and the speed. This is what `OnUpdate()` gets.

### The limit

If a frame takes longer than 0.1 seconds, we act as if it took 0.1 seconds. The rest is lost, and the game is a little behind the clock on your wall. Nobody notices.

Why 0.1? A limit must be longer than a normal frame on a slow computer. With 0.1 seconds, everything is right down to 10 frames per second. Below that, the game runs in slow motion. That is better than a game that jumps.

### Pause is not a speed of 0

We could pause by setting the speed to 0. But then, where do we keep the old speed? You watch something in slow motion, you pause, you go on, and it should still be slow. So the pause is a switch of its own, next to the speed.

---

## Step 1: Make It Go Wrong

Before we repair something, we want to see it. We add a button that stops the program for one second. It goes into a new section, which we fill later.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 #include <algorithm>
 #include <cctype>
+#include <chrono>
 #include <cmath>
 #include <cstdint>
 #include <filesystem>
 #include <map>
 #include <memory>
 #include <string>
+#include <thread>
 #include <vector>

 // Components of the Sandbox (Chapter 51). The engine does not know them, and does not need to
...
 		}
 		section("Quality", &Sandbox::DrawQuality, true);
 		section("Scene", &Sandbox::DrawScene);
+		section("Time", &Sandbox::DrawTime);
 		section("Comparison", &Sandbox::DrawComparison);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
 		section("Assets", &Sandbox::DrawAssets);
...
 		}
 	}

+	// The clock of the game (Chapter 63)
+	void DrawTime(VizEngine::UIManager& uiManager)
+	{
+		// To see what a long frame does. The window does not react for this second
+		if (uiManager.Button("Freeze for 1 Second"))
+			std::this_thread::sleep_for(std::chrono::seconds(1));
+	}
+
 	// What is loaded, and how many pointers to it exist (Chapter 56)
 	void DrawAssets(VizEngine::UIManager& uiManager)
 	{
```

`sleep_for()` stops the thread, and we have only one. So the window does not react, and the next frame is one second late.

Build and start the Sandbox. Open **Time**, press the button, and watch the brick cube. It stops, and then it stands in another direction.

---

## Step 2: The Clock

**Create `VizEngine/src/VizEngine/Core/GameClock.h`:**

```cpp
// VizEngine/src/VizEngine/Core/GameClock.h
// Chapter 63: Time — turns the measured time into the time of the game.

#pragma once

#include "VizEngine/Core.h"

namespace VizEngine
{
	/**
	 * Decides how far the game moves on in each frame. It can be paused, and run slower or faster.
	 *
	 * All values stay the same during a frame. Engine::Run() brings the clock forward once,
	 * after the input. Whoever changes it later in the frame sees the effect in the next one.
	 */
	class VizEngine_API GameClock
	{
	public:
		/** A frame never counts for more than this, in seconds. */
		static constexpr double MaxFrameTime = 0.1;

		/** What Step() adds, in seconds. */
		static constexpr double StepTime = 1.0 / 60.0;

		/**
		 * Start the next frame.
		 * @param measuredTime Real time since the last frame, in seconds
		 */
		void Advance(double measuredTime);

		void SetPaused(bool paused) { m_Paused = paused; }
		bool IsPaused() const { return m_Paused; }

		/** Move a paused game on by StepTime. Does nothing while the game runs. */
		void Step() { m_WaitingSteps++; }

		/** 1 is normal, 0.5 is half as fast. A pause does not change it. */
		void SetScale(float scale) { m_Scale = scale > 0.0f ? scale : 0.0f; }
		float GetScale() const { return m_Scale; }

		/** Game time of this frame, in seconds. Application::OnUpdate() gets the same value. */
		float GetDelta() const { return m_Delta; }

		/** Without scale and pause, for the camera of a tool or a menu. Has the limit too. */
		float GetUnscaledDelta() const { return m_UnscaledDelta; }

		/** Game time since the start. A double, because a float gets inexact after some hours. */
		double GetTime() const { return m_Time; }

	private:
		bool m_Paused = false;
		int m_WaitingSteps = 0;
		float m_Scale = 1.0f;

		float m_Delta = 0.0f;
		float m_UnscaledDelta = 0.0f;
		double m_Time = 0.0;
	};
}
```

**Create `VizEngine/src/VizEngine/Core/GameClock.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/GameClock.cpp

#include "GameClock.h"
#include <algorithm>

namespace VizEngine
{
	void GameClock::Advance(double measuredTime)
	{
		const double unscaled = std::clamp(measuredTime, 0.0, MaxFrameTime);
		const double delta = m_Paused ? m_WaitingSteps * StepTime : unscaled * m_Scale;
		m_WaitingSteps = 0;

		m_UnscaledDelta = static_cast<float>(unscaled);
		m_Delta = static_cast<float>(delta);
		m_Time += delta;
	}
}
```

**The clock does not measure.** It gets the measured time as a parameter. So a test can say "the last frame took five seconds" without waiting for five seconds.

**The scale comes after the limit.** At a speed of 5, a frame may move the game by half a second. That is what you asked for with this speed. The limit is only there for time that nobody asked for.

**Steps.** During a pause, `Step()` moves the game on by 1/60 of a second, however fast the frames are and whatever the speed is. We count the calls, because a slow frame can contain more than one key press. `Advance()` sets the counter back even when the game runs. Otherwise a press while the game runs would wait there, and move something in the next pause.

**`scale > 0.0f ? scale : 0.0f`** looks like `std::max()`, but it also catches NaN: every comparison with NaN is false, so the result is 0. Time that runs backwards is not possible either. Many formulas in a game do not expect it.

---

## Step 3: The Engine

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 55b: Settings and Quality Levels — loads the settings before the window, saves them at the end.
 // Chapter 57: Hot Reload — looks for changed files a few times per second.
 // Chapter 62: Bounds and Frustum Culling — measures the stages of a frame on the CPU.
+// Chapter 63: Time — owns the clock of the game.

 #pragma once

...
 #include "Core.h"
 #include "Core/Settings.h"
 #include "Core/CPUTimer.h"
+#include "Core/GameClock.h"

 namespace VizEngine
 {
...
 		Renderer& GetRenderer();
 		UIManager& GetUIManager();
 		CPUTimer& GetCPUTimer() { return m_CPUTimer; }  // Chapter 62
+		GameClock& GetClock() { return m_Clock; }       // Chapter 63

 		/**
-		 * Get the delta time (seconds) since the last frame.
+		 * Get the measured time (seconds) since the last frame. It ignores pause, scale and limit.
+		 * For the time of the game, use GetClock() (Chapter 63).
 		 */
 		float GetDeltaTime() const { return m_DeltaTime; }

...
 		std::unique_ptr<UIManager> m_UIManager;

 		CPUTimer m_CPUTimer;  // Chapter 62
+		GameClock m_Clock;    // Chapter 63

 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		}

 		m_Running = true;
+		m_Clock = GameClock();  // Before OnCreate(), which may start with a pause (Chapter 63)
 		bool success = true;

 		bool appCreated = false;
...

 				// Input phase
 				m_Window->ProcessInput();
+				m_Clock.Advance(m_DeltaTime);  // After the input, so that a key for the pause acts at once (Chapter 63)
 				m_CPUTimer.End();

 				m_CPUTimer.Begin("Interface");
...

 				// Application hooks
 				m_CPUTimer.Begin("Update");
-				app->OnUpdate(m_DeltaTime);
+				app->OnUpdate(m_Clock.GetDelta());
 				m_CPUTimer.End();

 				m_CPUTimer.Begin("Drawing");
```

The order is important. `ProcessInput()` and the events before it can pause the game. The clock comes after them, so the pause acts in this frame already. From then on, the values stay the same until the next frame. Imagine that a panel could change them in the middle: the cube has moved in this frame, and the lamp has not.

The clock starts again in each `Run()`, *before* `OnCreate()`. So an application can begin with a pause.

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 // VizEngine/src/VizEngine/Application.h
+// Chapter 63: Time — OnUpdate() gets game time.

 #pragma once

...

 		/**
 		 * Called every frame.
-		 * @param deltaTime Time in seconds since the last frame.
+		 * @param deltaTime Game time in seconds since the last frame: 0 in a pause, and never
+		 * a large jump. For other times, see GameClock (Chapter 63).
 		 * Use for game logic, camera controllers, physics updates.
 		 */
 		virtual void OnUpdate(float deltaTime) { (void)deltaTime; }
```

The parameter of `OnUpdate()` has the same name as before, but **another meaning**. This is a decision. We could also keep the measured time there, and let everybody who needs game time ask the clock. But most of the code in `OnUpdate()` is about the game. If somebody forgets to think about time, the result should be right. So the usual case gets the parameter, and the exceptions have to ask.

Until now, `Engine::GetDeltaTime()` and the parameter were the same number. In **Chapter 24**, we even showed one instead of the other. From now on they are different, so choose with care.

---

## Step 4: The Stars

In `SkyAtmosphere::Render()`, the stars read a clock of the computer. The renderer should not know the engine, so it does not ask our clock either. It gets the time from outside, like the CPU timer in **Chapter 62**.

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h
 // Chapter 58c: Sky and Atmosphere — a sky that is computed from the direction of the sun.
 // Chapter 58d: Day and Night — the sun follows the hour, and the night has stars and a moon.
+// Chapter 63: Time — the stars twinkle in game time.

 #pragma once

...

 		/**
 		 * Draw the sky, the sun, the moon and the stars where no object is.
+		 * @param time Game time in seconds, for the twinkling (Chapter 63)
 		 */
-		void Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad);
+		void Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad, double time);

 		/**
 		 * The computed sky for image-based lighting. Always the same object, Update() writes into its textures.
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 #include <glad/glad.h>
 #include <gtc/matrix_transform.hpp>
 #include <algorithm>
-#include <chrono>
 #include <cmath>
 #include <exception>

...
 		}
 	}

-	void SkyAtmosphere::Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad)
+	void SkyAtmosphere::Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad, double time)
 	{
 		if (!m_IsValid) return;

...
 		// The night (Chapter 58d)
 		const glm::mat3 axes = GetSkyAxes(a);
 		const glm::vec3 right = glm::cross(axes[2], -m_LastToSun);  // No length if both are parallel
-		const std::chrono::duration<double> time = std::chrono::steady_clock::now().time_since_epoch();
 		m_ScreenShader->SetFloat("u_Night", n.Night);
 		m_ScreenShader->SetMatrix3fv("u_ToStars", glm::transpose(axes));
 		m_ScreenShader->SetFloat("u_Stars", a.Stars);
 		m_ScreenShader->SetFloat("u_StarBrightness", a.StarBrightness);
 		m_ScreenShader->SetFloat("u_Twinkling", a.Twinkling);
-		m_ScreenShader->SetFloat("u_Time", static_cast<float>(std::fmod(time.count(), 3600.0)));  // A float is not exact for large numbers
+		m_ScreenShader->SetFloat("u_Time", static_cast<float>(std::fmod(time, 3600.0)));  // A float is not exact for large numbers
 		m_ScreenShader->SetVec3("u_MoonColor", a.MoonColor * a.MoonBrightness);
 		m_ScreenShader->SetFloat("u_MoonRadius", glm::radians(0.5f * a.MoonSize));
 		m_ScreenShader->SetFloat("u_MoonPhase", a.MoonPhase);
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 58c: Owns the computed sky, which also decides about the color of the sunlight.
 // Chapter 61: Draws the debug lines on top of the finished picture.
 // Chapter 62: Leaves out the objects that the camera or the sun does not see.
+// Chapter 63: Gets the time of the game, for everything that moves in a shader.

 #pragma once

...
 		// In the last frame. The switch alone is not enough, the scene also needs a sky (Chapter 58b)
 		bool IsUsingIBL() const { return m_IsUsingIBL; }

+		// Game time in seconds. Without it, the stars do not twinkle (Chapter 63)
+		void SetTime(double seconds) { m_Time = seconds; }
+
 		// Lights of the last frame. To change a light, change its components in the scene (Chapter 52)
 		LightManager* GetLightManager() { return m_LightManager.get(); }
 		const LightManager* GetLightManager() const { return m_LightManager.get(); }  // Chapter 61
...
 		std::unique_ptr<Skybox> m_Skybox;  // Chapter 58b
 		std::unique_ptr<SkyAtmosphere> m_SkyAtmosphere;  // Chapter 58c
 		bool m_ShowSkybox = true;
+		double m_Time = 0.0;               // Chapter 63
 		size_t m_EnvironmentCount = 0;     // Active ones in the last frame

 		// Stencil outlines
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		{
 			GPUTimer::Scope scope(side.Timer, "Sky");
 			if (environment.SkyPtr == m_SkyAtmosphere->GetSky())  // Chapter 58c
-				m_SkyAtmosphere->Render(camera, renderer, *m_FullscreenQuad);
+				m_SkyAtmosphere->Render(camera, renderer, *m_FullscreenQuad, m_Time);
 			else if (m_Skybox)
 				m_Skybox->Render(camera, *environment.SkyPtr->GetCubemap());
 		}
```

In **Chapter 58d**, we said that the stars should not take their time from `Hour`, because they would stop whenever the hour stands still. That is still true. Game time runs on while the hour stands still, and only a pause stops it.

> **Your own programs:** if you made a project outside of the repository in **Chapter 55**, and it uses the sky, it has to call `SetTime()` too. Without it, the stars do not twinkle.

---

## Step 5: The Sandbox

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Engine.h"
 #include "VizEngine/Log.h"
 #include "VizEngine/Core/CPUTimer.h"
+#include "VizEngine/Core/GameClock.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Core/Settings.h"

```

First, everybody gets the right time.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Engine Stats
 		// =========================================================================
 		m_FpsFrameCount++;
-		m_FpsUpdateTimer += deltaTime;
+		m_FpsUpdateTimer += VizEngine::Engine::Get().GetDeltaTime();  // Measured, so a pause does not stop it (Chapter 63)
 		if (m_FpsUpdateTimer >= 0.5f)  // Average of 0.5 seconds
 		{
 			m_CurrentFPS = m_FpsFrameCount / m_FpsUpdateTimer;
...
 		// =========================================================================
 		// Systems (Chapters 51, 53)
 		// =========================================================================
+		// deltaTime is game time. The camera must also fly in a pause, so it asks for another one (Chapter 63)
+		const auto& clock = VizEngine::Engine::Get().GetClock();
+
 		// The order matters: who changes a Transform comes before who reads the result
-		UpdateCamera(deltaTime);                       // Input
-		UpdateSpin(deltaTime * m_AnimationSpeed);      // Animation
-		UpdateHover(deltaTime * m_AnimationSpeed);
-		UpdateBlink(deltaTime * m_AnimationSpeed);
+		UpdateCamera(clock.GetUnscaledDelta());        // Input
+		UpdateSpin(deltaTime);                         // Animation
+		UpdateHover(deltaTime);
+		UpdateBlink(deltaTime);
 		UpdateLookAt();                                // Chapter 59
-		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime * m_AnimationSpeed);  // Chapter 58d
+		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime);  // Chapter 58d
 		if (m_EnableNormalMaps)                        // Changed prefabs. They wait while their materials have no maps (Chapter 60b)
 			VizEngine::UpdatePrefabs(m_Scene);
 		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes
...
 		// =========================================================================
 		if (m_SceneRenderer)
 		{
+			m_SceneRenderer->SetTime(clock.GetTime());  // Chapter 63
 			m_SceneRenderer->SetUseIBL(m_UseIBL);
 			m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
 			m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
...
 	{
 		auto& registry = m_Scene.GetRegistry();

-		uiManager.Text("Animation");
-		uiManager.SliderFloat("Animation Speed", &m_AnimationSpeed, 0.0f, 5.0f);
-		uiManager.Separator();
-
 		uiManager.Text("Camera");
 		const entt::entity camera = m_Scene.GetActiveCamera();
 		if (auto* transform = registry.valid(camera) ? registry.try_get<VizEngine::Transform>(camera) : nullptr)
...
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;

 	// Runtime state
-	float m_AnimationSpeed = 1.0f;  // Factor for the time of all systems
 	entt::entity m_SelectedObject = entt::null;
 	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique
```

`m_AnimationSpeed` is gone, and with it the four multiplications. A new system cannot forget them anymore.

Look at the two exceptions. The frame rate divides the number of frames by the time that they took. With game time, it would divide by almost nothing in slow motion, and in a pause the table would never change again.

Then the panel and the keys.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// The clock of the game (Chapter 63)
 	void DrawTime(VizEngine::UIManager& uiManager)
 	{
+		auto& engine = VizEngine::Engine::Get();
+		auto& clock = engine.GetClock();
+
+		bool paused = clock.IsPaused();
+		if (uiManager.Checkbox("Pause (F8)", &paused))
+			clock.SetPaused(paused);
+		uiManager.SameLine();
+		if (uiManager.Button("One Step (F9)"))
+			clock.Step();
+
+		float scale = clock.GetScale();
+		if (uiManager.SliderFloat("Time Scale", &scale, 0.0f, 5.0f))
+			clock.SetScale(scale);
+		uiManager.Text("Game time: %.2f s", clock.GetTime());
+
 		// To see what a long frame does. The window does not react for this second
 		if (uiManager.Button("Freeze for 1 Second"))
 			std::this_thread::sleep_for(std::chrono::seconds(1));
+
+		// The next frame has other values, so keep them
+		if (engine.GetDeltaTime() > VizEngine::GameClock::MaxFrameTime)
+		{
+			m_LongFrame = engine.GetDeltaTime();
+			m_LongFrameGameTime = clock.GetDelta();
+		}
+		uiManager.Text("Last long frame: %.0f ms, the game moved %.0f ms", m_LongFrame * 1000.0f, m_LongFrameGameTime * 1000.0f);
 	}

 	// What is loaded, and how many pointers to it exist (Chapter 56)
...
 					VP_INFO("Frozen culling: {}", m_SceneRenderer->GetFreezeCulling() ? "ON" : "OFF");
 					return true;  // Consumed
 				}
+				// F8 pauses the game
+				auto& clock = VizEngine::Engine::Get().GetClock();
+				if (event.GetKeyCode() == VizEngine::KeyCode::F8 && !event.IsRepeat())
+				{
+					clock.SetPaused(!clock.IsPaused());
+					VP_INFO("Pause: {}", clock.IsPaused() ? "ON" : "OFF");
+					return true;  // Consumed
+				}
+				// F9 moves the paused game on by one step. Held down, it repeats
+				if (event.GetKeyCode() == VizEngine::KeyCode::F9)
+				{
+					clock.Step();
+					return true;  // Consumed
+				}
 				return false;
 			}
 		);
...
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;

 	// Runtime state
+	float m_LongFrame = 0.0f;          // Seconds, for the panel Time (Chapter 63)
+	float m_LongFrameGameTime = 0.0f;
 	entt::entity m_SelectedObject = entt::null;
 	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique
```

**The last long frame** is kept in two variables. The panel shows the values of the current frame, and the long one is replaced 16 milliseconds later. Nobody can read that fast.

**F9 has no `!event.IsRepeat()`**, unlike the other keys. If you hold it down, the system repeats the key, and the game moves on slowly.

---

## Step 6: Build Files and Tests

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Mesh.cpp
     src/VizEngine/Core/Bounds.cpp
     src/VizEngine/Core/CPUTimer.cpp
+    src/VizEngine/Core/GameClock.cpp
     src/VizEngine/Core/TimeAverages.cpp
     src/VizEngine/Core/Camera.cpp
     src/VizEngine/Core/Scene.cpp
...
     src/VizEngine/Core/Camera.h
     src/VizEngine/Core/Scene.h
     src/VizEngine/Core/Components.h
+    src/VizEngine/Core/GameClock.h
     src/VizEngine/Core/Light.h
     src/VizEngine/Core/Model.h
     src/VizEngine/Core/Material.h
```

The clock needs no window. Download the tests:

```bash
# Windows
curl.exe -L -o Tests\src\GameClockTests.cpp https://github.com/altpsyche/vis-psyche/raw/7f148b057f7d4084c44b6b4a6c939a15d7255520/Tests/src/GameClockTests.cpp

# Linux
curl -L -o Tests/src/GameClockTests.cpp https://github.com/altpsyche/vis-psyche/raw/7f148b057f7d4084c44b6b4a6c939a15d7255520/Tests/src/GameClockTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/PrefabEditingTests.cpp
     src/DebugDrawTests.cpp
     src/CullingTests.cpp
+    src/GameClockTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

This one is about the pause:

```cpp
TEST_CASE("A pause stops the game, but not the unscaled time")
{
	GameClock clock;
	clock.SetScale(0.5f);
	clock.SetPaused(true);
	clock.Advance(0.02);
	CHECK(clock.GetDelta() == 0.0f);
	CHECK(clock.GetUnscaledDelta() == doctest::Approx(0.02));
	CHECK(clock.GetTime() == 0.0);

	// The scale is still there
	clock.SetPaused(false);
	clock.Advance(0.02);
	CHECK(clock.GetDelta() == doctest::Approx(0.01));
}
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

1. **Freeze.** Open **Time**, and press **Freeze for 1 Second**. The cube stops, and then goes on from where it was. The last line shows both times.
2. **Pause.** Press **F8**. The cube, the bottle and the lamp stand still. Fly around with the camera. The frame rate in the table is still counted.
3. **Single steps.** Press **F9** a few times, then hold it down. Every press adds 0.02 to **Game time**, which is 1/60 of a second, rounded.
4. **Slow motion.** Press **F8** again, and set **Time Scale** to 0.2. Pause and go on: it is still slow.
5. **Stars.** Set **Hour** in **Lighting** to 0, and look up. The stars twinkle. Press **F8**, and they stop.

![The section Time. Last long frame: 1000 ms, the game moved 100 ms](../images/63-time-panel.png)

This is the cube from the introduction, with the same long frame:

| Without the limit | With the limit |
|---|---|
| ![The cube has turned by almost 30 degrees](../images/63-jump-before.png) | ![The cube has turned so little that it looks the same as before](../images/63-jump-after.png) |

It has moved on by 3 degrees instead of 29.

---

## Limits of the Method

- **Below 10 frames per second, the game is slower than it should be.** Raise `MaxFrameTime` if you need less than that.
- **There is one clock for everything.** You cannot pause the game and let one object move, unless that object asks for unscaled time.
- **In a pause, the picture can still change a little.** The reflections come from the last frame (**Chapter 49**), so they need a moment until they stand still.
- **Steps still have different lengths.** Most frames are shorter than the limit, and each one has a different length. For something that turns with a constant speed, that makes no difference.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The camera stands still in a pause | It uses the parameter of `OnUpdate()` | `GetClock().GetUnscaledDelta()` |
| Something moves in a pause | It uses `GetDeltaTime()` or a clock of its own | Use the parameter of `OnUpdate()` |
| The frame rate stands still in a pause | It adds up game time | `Engine::GetDeltaTime()` |
| The stars do not twinkle anymore | Nobody calls `SceneRenderer::SetTime()` | Call it in each frame with `GetClock().GetTime()` |
| A division by zero in a pause | `deltaTime` is 0 now. That was never the case before | Check it before you divide |
| **F9** does nothing | The game is not paused | Press **F8** first |

---

## Milestone

**Chapter 63 Complete — Time**

At this point, your engine has:

**A clock for the game**, which can be paused, slowed down, and moved on in steps.

**A limit for long frames**, so nothing jumps when the program was stuck.

**Three times**: measured time for the frame rate, unscaled time for the camera, and game time for everything else.

---

## Exercises

1. **A clock for one object.** Write a component with a speed that `Spin` and `Hover` multiply with their time. *Check:* one object runs in slow motion, the others at normal speed. In a pause, all of them stand still.
2. **A picture of the last frames.** Draw the lengths of the last 200 frames as a curve, with `ImGui::PlotLines()` behind a function of `UIManager`. Show the measured time and the game time, both with the same scale up to 200 ms. *Check:* click **Freeze for 1 Second**. You must see where the limit cuts off the peak.

---

## What's Next

A spinning cube does not care how long the steps are. A falling ball does. It gets faster in each step, and with steps of another length it lands at another moment and bounces to another height. So the same game would play differently on a fast and on a slow computer.

**Chapter 63b: Fixed Time Step** gives such code steps that always have the same length.

> **Next:** [Chapter 63b: Fixed Time Step](63b_FixedTimeStep.md)

> **Previous:** [Chapter 62: Bounds and Frustum Culling](62_BoundsAndFrustumCulling.md)

> **Index:** [Table of Contents](INDEX.md)
