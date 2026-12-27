\newpage

# Chapter 63b: Fixed Time Step

In this chapter, a ball falls to the ground and bounces. That sounds easy, but on a fast computer it bounces higher than on a slow one. We repair this with steps that always have the same length, and then we repair what the steps do to the picture.

---

## Introduction

In **Chapter 63**, we made sure that no frame is too long. But frames still have *different* lengths. For the brick cube, this makes no difference: 12 long frames turn it as far as 60 short ones.

A falling ball is another matter. In each frame, gravity makes it a little faster, and then it moves as far as its new speed says. Let us take two balls. The red one does this once per frame, the green one always 60 times per second. Both fall from the same height at the same moment, and we look at them 1.5 seconds later:

| At 60 frames per second | At 12 frames per second |
|---|---|
| ![A red and a green ball in the air, at nearly the same height](../images/63b-balls-fast.png) | ![The same moment. The green ball is where it was, the red one is lower](../images/63b-balls-slow.png) |

The green ball is in the same place in both pictures. The red one is not. In a game, this means that somebody with a slow computer cannot jump onto a box that everybody else can reach.

**This chapter's solution**: the engine collects game time, and spends it in steps of 1/60 of a second. In some frames there is no step, in others there are several. Because the steps no longer fit to the frames, we also calculate where an object is *between* two steps, and draw it there.

The idea to keep from this chapter: **a simulation has its own rhythm, and the picture shows a moment between two of its steps.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **GameClock** update | Collects game time and hands it out in steps. |
| **Application**, **Engine** update | `OnFixedUpdate()`, and the loop that calls it. |
| **Components.h** update | `SmoothMotion`, for objects that move in fixed steps. |
| **Scene** update | Remembers the last two results, and shows a moment between them. |
| **DebugDraw** update | Lines from a step stay until the next step. |
| **SandboxApp.cpp** update | Two balls, slow frames, and switches to compare. |
| **FixedStepTests.cpp** | 9 tests. |

---

## Background

### Why the length of a step matters

Each step does two things:

$$v \leftarrow v - g \cdot \Delta t \qquad\qquad y \leftarrow y + v \cdot \Delta t$$

In words: gravity $g$ changes the speed $v$, and the speed changes the height $y$. During the step, we act as if the speed were constant. In reality it changes all the time, so each step makes a small mistake, and longer steps make larger ones. This is how far the ball falls in one second:

| Steps per second | Distance |
|---|---|
| 12 | 5.31 m |
| 60 | 4.99 m |
| 1000 | 4.91 m |
| Exact | 4.905 m |

The bounce adds to this. We notice the ground only at the end of a step, and by then the ball has been below it for a while.

The turning cube has no such problem. Its speed is constant, so our assumption is true.

### Collecting time

We want steps of 16.7 ms, but the frames come when they want. So we put the game time of each frame into a store. Whenever there is enough for a step, we take one out. At 144 frames per second, a frame is 6.9 ms long:

| Frame | In the store | Steps | Left |
|---|---|---|---|
| 1 | 6.9 ms | 0 | 6.9 ms |
| 2 | 13.9 ms | 0 | 13.9 ms |
| 3 | 20.8 ms | 1 | 4.2 ms |
| 4 | 11.1 ms | 0 | 11.1 ms |
| 5 | 18.1 ms | 1 | 1.4 ms |

At 12 frames per second it is the other way round: a frame is 83 ms long, and needs five steps. No time gets lost, because the rest stays in the store.

### Between two steps

Look at the column **Steps** again. In more than half of these frames, the ball does not move at all. In the others it moves by a whole step. The simulation is right, but the picture is not smooth.

The store knows how to repair this. In frame 4, 11.1 of 16.7 ms have passed since the last step, which is a *fraction* of 0.67. So we show the ball at 67% of the way between two places.

But which two? The next step has not happened yet, and we do not know where it will lead. So we take the last two results. The picture is then one step behind the simulation. At 60 steps per second, nobody notices.

```mermaid
flowchart LR
    A[Game time] --> B[Store]
    B -->|whole steps| C[OnFixedUpdate]
    C --> D[Last two results]
    B -->|the rest| E[Fraction]
    D --> F[Blend]
    E --> F
    F --> G[Picture]
```

---

## Step 1: Two Balls

First we build the experiment. There is a new component `Bounce`, a button that drops two balls, and a slider that makes our frames slow.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float Front = 0.0f;  // Where its face is, in degrees. 0: along +Z, as the camera
 };

+// Falls, and bounces off the ground (Chapter 63b)
+struct Bounce
+{
+	bool InFixedSteps = true;  // False: once per frame, to compare
+	float Velocity = 0.0f;     // Upwards, in meters per second
+};
+
 static const char* const SceneFile = "assets/scenes/sandbox.scene";
 static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";

...

 	void OnUpdate(float deltaTime) override
 	{
+		// For the experiment in the section Time (Chapter 63b)
+		if (m_SlowFrames > 0)
+			std::this_thread::sleep_for(std::chrono::milliseconds(m_SlowFrames));
+
 		// =========================================================================
 		// Engine Stats
 		// =========================================================================
...
 		UpdateSpin(deltaTime);                         // Animation
 		UpdateHover(deltaTime);
 		UpdateBlink(deltaTime);
+		UpdateBounce(deltaTime, false);                // Chapter 63b
 		UpdateLookAt();                                // Chapter 59
 		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime);  // Chapter 58d
 		if (m_EnableNormalMaps)                        // Changed prefabs. They wait while their materials have no maps (Chapter 60b)
...
 			m_LongFrameGameTime = clock.GetDelta();
 		}
 		uiManager.Text("Last long frame: %.0f ms, the game moved %.0f ms", m_LongFrame * 1000.0f, m_LongFrameGameTime * 1000.0f);
+		uiManager.Separator();
+
+		// Fixed steps (Chapter 63b)
+		uiManager.Text("Red: once per frame. Green: fixed steps");
+		if (uiManager.Button("Drop Balls"))
+			DropBalls();
+		// Not up to 100 ms: there, the limit of the clock begins, and both balls are slow
+		uiManager.SliderInt("Slow Frames (ms)", &m_SlowFrames, 0, 80);
 	}

 	// What is loaded, and how many pointers to it exist (Chapter 56)
...
 		ComponentRegistry::Register<LookAt>("LookAt")
 			.Field("Target", &LookAt::Target)
 			.Field("Front", &LookAt::Front, { -180.0f, 180.0f });
+		ComponentRegistry::Register<Bounce>("Bounce")
+			.Field("InFixedSteps", &Bounce::InFixedSteps)
+			.Hidden("Velocity", &Bounce::Velocity);
 		ComponentRegistry::Register<MainLight>("MainLight");
 		ComponentRegistry::Register<SmallLight>("SmallLight").NotInInspector();  // The slider in Lighting counts them
 		ComponentRegistry::Register<GridCube>("GridCube").NotInInspector();      // The slider in Culling too
...
 		}
 	}

+	// Speed and height grow in small steps, so the result depends on the length of a step (Chapter 63b)
+	void UpdateBounce(float deltaTime, bool inFixedSteps)
+	{
+		for (auto [entity, transform, bounce] : m_Scene.GetRegistry().view<VizEngine::Transform, Bounce>().each())
+		{
+			if (bounce.InFixedSteps != inFixedSteps) continue;
+
+			bounce.Velocity -= 9.81f * deltaTime;
+			transform.Position.y += bounce.Velocity * deltaTime;
+
+			// The ground is at -1, and the sphere has a radius of 1 without its scale
+			const float lowest = -1.0f + transform.Scale.y;
+			if (transform.Position.y < lowest)
+			{
+				transform.Position.y = lowest;
+				bounce.Velocity *= -0.8f;  // Some speed is lost
+			}
+		}
+	}
+
 	// Reads the world transforms of the last frame: this frame has none yet, and nobody sees the delay (Chapter 59)
 	void UpdateLookAt()
 	{
...
 		}
 	}

+	// Two balls that fall from the same height, for the comparison (Chapter 63b)
+	void DropBalls()
+	{
+		auto& registry = m_Scene.GetRegistry();
+		for (entt::entity old : { m_FrameBall, m_StepBall })
+			m_Scene.Remove(old);
+
+		const auto add = [&](const char* name, float x, const glm::vec4& color, bool inFixedSteps)
+		{
+			const entt::entity ball = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), name);
+			registry.emplace<VizEngine::Transient>(ball);
+			registry.emplace<Bounce>(ball).InFixedSteps = inFixedSteps;
+			registry.get<VizEngine::Transform>(ball) = VizEngine::Transform(glm::vec3(x, 2.5f, -3.0f), glm::vec3(0.0f), glm::vec3(0.5f));
+			registry.get<VizEngine::MeshRenderer>(ball).Surface->BaseColor = color;
+			return ball;
+		};
+		m_FrameBall = add("Ball per Frame", 1.1f, glm::vec4(0.8f, 0.1f, 0.1f, 1.0f), false);
+		m_StepBall = add("Ball in Fixed Steps", 0.0f, glm::vec4(0.1f, 0.6f, 0.1f, 1.0f), true);
+	}
+
 	// Chapter 46: many small lights spread over the ground in a spiral
 	void UpdateSmallLights()
 	{
...
 	// Runtime state
 	float m_LongFrame = 0.0f;          // Seconds, for the panel Time (Chapter 63)
 	float m_LongFrameGameTime = 0.0f;
+
+	// Fixed steps (Chapter 63b)
+	entt::entity m_FrameBall = entt::null;
+	entt::entity m_StepBall = entt::null;
+	int m_SlowFrames = 0;  // Milliseconds of extra waiting in each frame
+
 	entt::entity m_SelectedObject = entt::null;
 	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique
```

**First the speed, then the height.** This order is not random. If you change the height first, the ball gets a little energy with each step, and bounces too high. At 60 steps per second, the fourth bounce would then reach 0.73 m instead of 0.43 m.

**`InFixedSteps`** says who moves the ball. `OnUpdate()` asks for the balls where it is false. Nobody asks for the others yet.

**The sphere** from `Assets` has a radius of 1, so its scale is also its radius. When the center is lower than that above the ground, the ball touches it.

The balls are `Transient` (**Chapter 59**), so a scene file does not contain them.

Build and start the Sandbox, open **Time**, and press **Drop Balls**. The red ball bounces. The green one hangs in the air. Set **Slow Frames** to 80 and press the button again: now the red ball does not come up as high as before.

---

## Step 2: Collect Time

**Update `VizEngine/src/VizEngine/Core/GameClock.h`:**

```diff
 // VizEngine/src/VizEngine/Core/GameClock.h
 // Chapter 63: Time — turns the measured time into the time of the game.
+// Chapter 63b: Fixed Time Step — splits game time into steps of the same length.

 #pragma once

...
 		/** A frame never counts for more than this, in seconds. */
 		static constexpr double MaxFrameTime = 0.1;

-		/** What Step() adds, in seconds. */
+		/** The length of a fixed step in seconds, and what Step() adds. */
 		static constexpr double StepTime = 1.0 / 60.0;

 		/**
...
 		/** Without scale and pause, for the camera of a tool or a menu. Has the limit too. */
 		float GetUnscaledDelta() const { return m_UnscaledDelta; }

+		/**
+		 * True as long as there is game time for one more fixed step, and takes this time away (Chapter 63b).
+		 * Engine::Run() asks until the answer is false.
+		 */
+		bool TakeStep();
+
+		/** How much of the next fixed step has passed, from 0 to 1. */
+		float GetStepFraction() const { return static_cast<float>(m_StepRest / StepTime); }
+
 		/** Game time since the start. A double, because a float gets inexact after some hours. */
 		double GetTime() const { return m_Time; }

...
 		float m_Delta = 0.0f;
 		float m_UnscaledDelta = 0.0f;
 		double m_Time = 0.0;
+		double m_StepRest = 0.0;  // Game time that is not in a fixed step yet (Chapter 63b)
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/GameClock.cpp`:**

```diff
 		m_UnscaledDelta = static_cast<float>(unscaled);
 		m_Delta = static_cast<float>(delta);
 		m_Time += delta;
+		m_StepRest += delta;
+	}
+
+	bool GameClock::TakeStep()
+	{
+		if (m_StepRest < StepTime) return false;
+
+		m_StepRest -= StepTime;
+		return true;
 	}
 }
```

`m_StepRest` is the store. It gets *game* time, so everything from **Chapter 63** works for the steps as well, without another line of code. In a pause, nothing comes in, so there are no steps. In slow motion, the steps are as long as always, but they come less often. And **F9** adds exactly one step, because both use `StepTime`.

**The limit protects us.** Imagine steps that take longer to calculate than the time they stand for. Then the frame gets long, the next frame needs more steps, gets even longer, and so on until the program no longer answers. But a frame never counts for more than 0.1 seconds, so there are at most 6 steps per frame, or 30 at a **Time Scale** of 5. If the computer cannot keep up, the game gets slow, but it goes on.

---

## Step 3: The Loop

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 // VizEngine/src/VizEngine/Application.h
 // Chapter 63: Time — OnUpdate() gets game time.
+// Chapter 63b: Fixed Time Step — OnFixedUpdate added.

 #pragma once

...
 		 */
 		virtual void OnCreate() {}

+		/**
+		 * Called for each fixed step, before OnUpdate(). In one frame, this can be never or several times.
+		 * Use for what adds up small changes, such as speed and gravity (Chapter 63b).
+		 * @param step Always GameClock::StepTime
+		 */
+		virtual void OnFixedUpdate(float step) { (void)step; }
+
 		/**
 		 * Called every frame.
 		 * @param deltaTime Game time in seconds since the last frame: 0 in a pause, and never
```

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 57: Hot Reload — looks for changed files a few times per second.
 // Chapter 62: Bounds and Frustum Culling — measures the stages of a frame on the CPU.
 // Chapter 63: Time — owns the clock of the game.
+// Chapter 63b: Fixed Time Step — runs the fixed steps of each frame.

 #pragma once

```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				m_UIManager->BeginFrame();
 				m_CPUTimer.End();

+				// None, one or several, so that they keep up with the time of the game (Chapter 63b)
+				m_CPUTimer.Begin("Fixed steps");
+				while (m_Clock.TakeStep())
+					app->OnFixedUpdate(static_cast<float>(GameClock::StepTime));
+				m_CPUTimer.End();
+
 				// Application hooks
 				m_CPUTimer.Begin("Update");
 				app->OnUpdate(m_Clock.GetDelta());
```

The steps come *before* `OnUpdate()`. So everything in `OnUpdate()` that follows an object sees its newest place. They come *after* `BeginFrame()`, so that a step can ask whether the UI uses the keyboard, and gets the answer for this frame.

The parameter `step` is always the same number. It is there so that the code of a system looks the same in both places, and our two balls can share one function.

Now the green ball gets its steps.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		VP_INFO("Scene Renderer initialized: {}", m_SceneRenderer->GetRenderPathName());
 	}

+	// The simulation. In one frame, this can run never or several times (Chapter 63b)
+	void OnFixedUpdate(float step) override
+	{
+		UpdateBounce(step, true);
+	}
+
 	void OnUpdate(float deltaTime) override
 	{
 		// For the experiment in the section Time (Chapter 63b)
...
 		// The stages of the whole frame. A comparison counts both sides (Chapter 62)
 		const auto& cpuTimer = VizEngine::Engine::Get().GetCPUTimer();
 		uiManager.Text("%-18s %8s", "CPU ms", "");
-		for (const char* name : { "Update", "Object culling", "Drawing", "Interface", "Waiting for screen" })
+		for (const char* name : { "Fixed steps", "Update", "Object culling", "Drawing", "Interface", "Waiting for screen" })
 			uiManager.Text("%-18s %8.3f", name, cpuTimer.GetMilliseconds(name));
 		uiManager.Text("%-18s %8.3f", "Total", cpuTimer.GetTotalMilliseconds());
 		uiManager.Separator();
```

Build, and drop the balls again. Without slow frames, both do nearly the same. With **Slow Frames** at 80, the green ball still bounces as before, and the red one does not.

---

## Step 4: Smooth Motion

Set **Slow Frames** back to 0 and **Time Scale** to 0.1, and drop the balls. The red ball glides down. The green one moves in little jumps, because now there is only one step in ten frames. This is what we described in the background. A screen with 144 Hz has the same problem at normal speed, only smaller.

We need the last two results of each object that moves in steps. That is a component.

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 59: Scene Files — the ID of an entity, and what is not saved.
 // Chapter 60: Prefabs — copies of a prefab, and the entities inside.
 // Chapter 60b: Editing Prefabs — a part knows its copy.
+// Chapter 63b: Fixed Time Step — SmoothMotion.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 		entt::entity Next = entt::null;
 	};

+	// For an object that moves in fixed steps (Chapter 63b). The picture shows it between its last two
+	// places, so that it also moves in frames without a step. Only Scene writes the values
+	struct SmoothMotion
+	{
+		Transform Previous;  // Before the last step
+		Transform Current;   // After it
+		bool IsValid = false;  // False: do not blend, show the Transform as it is
+	};
+
 	// Scene::UpdateWorldTransforms() writes the next two. Everybody else only reads them (Chapter 53)

-	// Where the entity is in the world. Transform says where it is relative to its parent
+	// Where the picture shows the entity in the world. With SmoothMotion, that is a little behind the
+	// Transform, see Scene::ComputeWorldMatrix() (Chapter 63b). Transform says where it is relative to its parent
 	struct WorldTransform
 	{
 		glm::mat4 Matrix = glm::mat4(1.0f);
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Field("NearPlane", &CameraLens::NearPlane, { 0.01f, 5.0f })
 			.Field("FarPlane", &CameraLens::FarPlane, { 10.0f, 1000.0f });

+		ComponentRegistry::Register<SmoothMotion>("SmoothMotion");  // Its values are only for the next picture (Chapter 63b)
+
 		ComponentRegistry::Register<Environment>("Environment")
 			.Field("Sky", &Environment::SkyPtr)
 			.Field("IBLIntensity", &Environment::IBLIntensity, { 0.0f, 2.0f })
```

It has no fields for the inspector or for the file. But it is registered, so you can add it in the inspector, and a scene file remembers which objects have it.

From here on, `Transform` and `WorldTransform` have different jobs. **`Transform` is the truth.** The steps read and write it, and we never blend it. **`WorldTransform` is the picture.** Only there we use the moment between two steps. If we blended the `Transform` itself, the next step would go on from a place where the ball never was.

**Update `VizEngine/src/VizEngine/Core/Scene.h`:**

```diff
 // Chapter 59: Scene Files — entities have an ID and an order, and the scene knows its camera.
 // Chapter 60: Prefabs — GetPrefabRoot, and Duplicate copies the link.
 // Chapter 60b: Editing Prefabs — the same for copies inside of copies.
+// Chapter 63b: Fixed Time Step — smooth motion between two fixed steps.

 #pragma once

...
         Camera GetCamera(entt::entity entity, float aspectRatio) const;

         // Compute WorldTransform and Inactive for all entities (Chapter 53). Call it once per frame,
-        // after everything that changes a Transform and before everything that draws
-        void UpdateWorldTransforms();
+        // after everything that changes a Transform and before everything that draws.
+        // stepFraction: where the picture is between the last two fixed steps, for entities with
+        // SmoothMotion. 1 shows the last one (Chapter 63b)
+        void UpdateWorldTransforms(float stepFraction = 1.0f);

-    private:
-        // The world matrix as it is now, without waiting for UpdateWorldTransforms()
+        // Call these two at the start and at the end of OnFixedUpdate(). They remember where the
+        // entities with SmoothMotion have been (Chapter 63b)
+        void BeginStep();
+        void EndStep();
+
+        // Show the entity at its new place at once. For jumps inside a fixed step (Chapter 63b)
+        void SkipSmoothing(entt::entity entity);
+
+        // The world matrix of the Transforms as they are now. A fixed step needs this one, because
+        // WorldTransform belongs to the last picture (public since Chapter 63b)
         glm::mat4 ComputeWorldMatrix(entt::entity entity) const;

+    private:
         // The entity and everything below it. Parents come before their children
         std::vector<entt::entity> GetBranch(entt::entity entity) const;

```

**Update `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```diff
 #include "ComponentRegistry.h"
 #include "JsonFiles.h"
 #include "Prefab.h"
+#include "gtc/quaternion.hpp"
 #include <algorithm>
 #include <cmath>
 #include <map>
...
         // world = parentWorld * local. A parent with a scale of 0 has no inverse
         if (keepWorld && glm::determinant(parentWorld) != 0.0f)
             m_Registry.get<Transform>(child) = Transform::FromMatrix(glm::inverse(parentWorld) * world);
+        SkipSmoothing(child);  // The old places were relative to the old parent (Chapter 63b)
         return true;
     }

...
         return false;
     }

-    void Scene::UpdateWorldTransforms()
+    void Scene::BeginStep()
+    {
+        for (auto [entity, transform, motion] : m_Registry.view<Transform, SmoothMotion>().each())
+        {
+            motion.Previous = transform;
+            motion.IsValid = true;
+        }
+    }
+
+    void Scene::EndStep()
+    {
+        for (auto [entity, transform, motion] : m_Registry.view<Transform, SmoothMotion>().each())
+            motion.Current = transform;
+    }
+
+    void Scene::SkipSmoothing(entt::entity entity)
+    {
+        if (auto* motion = m_Registry.try_get<SmoothMotion>(entity))
+            motion->IsValid = false;
+    }
+
+    static glm::quat GetRotation(const Transform& transform)
+    {
+        // Through the matrix, so that the angles have the order of our Transform. Without scale
+        return glm::quat_cast(glm::mat3(Transform(glm::vec3(0.0f), transform.Rotation).GetModelMatrix()));
+    }
+
+    // Where the picture shows an entity between its last two steps (Chapter 63b)
+    static Transform Blend(const SmoothMotion& motion, const Transform& now, float fraction)
+    {
+        Transform result = now;
+        if (!motion.IsValid) return result;
+
+        // Only what the step has changed, and nobody else after it. mix() of two equal numbers can be
+        // a little off, and then an object at rest would be calculated again in each frame
+        const auto isMoving = [&](glm::vec3 Transform::* field)
+        {
+            return motion.Previous.*field != motion.Current.*field && now.*field == motion.Current.*field;
+        };
+        if (isMoving(&Transform::Position))
+            result.Position = glm::mix(motion.Previous.Position, now.Position, fraction);
+        if (isMoving(&Transform::Scale))
+            result.Scale = glm::mix(motion.Previous.Scale, now.Scale, fraction);
+        if (isMoving(&Transform::Rotation))
+        {
+            // The same rotation can have different angles, so they cannot be mixed
+            const glm::quat rotation = glm::slerp(GetRotation(motion.Previous), GetRotation(now), fraction);
+            result.Rotation = Transform::FromMatrix(glm::mat4_cast(rotation)).Rotation;
+        }
+        return result;
+    }
+
+    void Scene::UpdateWorldTransforms(float stepFraction)
     {
         // Inactive: every entity that is disabled, and everything below it
         m_Registry.clear<Inactive>();
...
                 const auto [entity, parentChanged] = open.back();
                 open.pop_back();

-                const auto& local = m_Registry.get<Transform>(entity);
+                Transform local = m_Registry.get<Transform>(entity);
+                const auto* motion = m_Registry.try_get<SmoothMotion>(entity);
+                if (motion && stepFraction < 1.0f)
+                    local = Blend(*motion, local, stepFraction);  // Chapter 63b
                 const auto* links = m_Registry.try_get<Hierarchy>(entity);
                 const entt::entity parent = links ? links->Parent : entt::null;

```

`BeginStep()` keeps the old place, `EndStep()` the new one. If a frame has five steps, only the last pair is left, and that is the one we need.

The change in `UpdateWorldTransforms()` is small, and everything else follows from it. Children, cameras and lights below a smooth object use its matrix, so they are smooth too. And `world.Local` now stores the blend. So the comparison "has anything changed?" from **Chapter 53** asks about the picture, which is the right question: a ball that has come to rest in the simulation may still need one more frame to get there in the picture.

`Blend()` has three rules:

**1. Only what the step has changed.** Position, scale and rotation are looked at one by one. A character could walk in fixed steps and turn with the mouse in each frame. Then its position is blended, and its rotation is not.

**2. Only while nobody else has changed it.** You drag an object in the inspector, while its steps go on. Without this rule, the picture would pull it back to where the last step left it. In a pause, it would never arrive. So if the value is no longer the one that the step wrote, we show it as it is.

**3. Only if it is one movement.** An object that was created inside a step has no old place. An object that jumps to another place should not fly through the room in one frame. `IsValid` is false for the first one from the start. For the second one, you call `SkipSmoothing()`. `SetParent()` does this for you, because the numbers in a `Transform` have another meaning below another parent.

**Rotations** cannot be mixed like positions. 179 degrees and -179 degrees are almost the same direction, but the middle between the two numbers is 0, which is the opposite one. With three angles it gets worse, because the same rotation can be written in different ways. A *quaternion* describes a rotation with four numbers that do not have this problem, and `glm::slerp()` turns from one to the other on the shortest way. We do not need to know more about them here: we convert our angles, blend, and convert back. The conversion goes through the matrix. The constructor `glm::quat(angles)` would be shorter, but it turns around the axes in another order than our `Transform`.

Last, the Sandbox has to say where a step begins and ends, and which moment it wants to see.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// The simulation. In one frame, this can run never or several times (Chapter 63b)
 	void OnFixedUpdate(float step) override
 	{
+		m_Scene.BeginStep();
 		UpdateBounce(step, true);
+		m_Scene.EndStep();
 	}

 	void OnUpdate(float deltaTime) override
...
 		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime);  // Chapter 58d
 		if (m_EnableNormalMaps)                        // Changed prefabs. They wait while their materials have no maps (Chapter 60b)
 			VizEngine::UpdatePrefabs(m_Scene);
-		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes
+		// Results, for the camera, the lights and all passes. Between the last two fixed steps (Chapter 63b)
+		m_Scene.UpdateWorldTransforms(m_SmoothMotion ? clock.GetStepFraction() : 1.0f);
 		VizEngine::DrawEntityShapes(m_Scene, m_ShowShapes ? m_SelectedObject : entt::null, m_ShowAllShapes,
 			GetAspectRatio(), m_SceneRenderer.get());  // Chapter 61

...
 			DropBalls();
 		// Not up to 100 ms: there, the limit of the clock begins, and both balls are slow
 		uiManager.SliderInt("Slow Frames (ms)", &m_SlowFrames, 0, 80);
+		uiManager.Checkbox("Smooth Motion", &m_SmoothMotion);
 	}

 	// What is loaded, and how many pointers to it exist (Chapter 56)
...
 			const entt::entity ball = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), name);
 			registry.emplace<VizEngine::Transient>(ball);
 			registry.emplace<Bounce>(ball).InFixedSteps = inFixedSteps;
+			if (inFixedSteps)
+				registry.emplace<VizEngine::SmoothMotion>(ball);
 			registry.get<VizEngine::Transform>(ball) = VizEngine::Transform(glm::vec3(x, 2.5f, -3.0f), glm::vec3(0.0f), glm::vec3(0.5f));
 			registry.get<VizEngine::MeshRenderer>(ball).Surface->BaseColor = color;
 			return ball;
...
 	entt::entity m_FrameBall = entt::null;
 	entt::entity m_StepBall = entt::null;
 	int m_SlowFrames = 0;  // Milliseconds of extra waiting in each frame
+	bool m_SmoothMotion = true;

 	entt::entity m_SelectedObject = entt::null;
 	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
```

Drop the balls in slow motion once more, and switch **Smooth Motion** off and on while they fall.

To see the difference in a picture, we made a mark at the place of the green ball in each frame, and moved each mark a little to the right of the last one. The marks are a temporary change that is not in your code:

| Smooth Motion off | Smooth Motion on |
|---|---|
| ![Marks that form a stair: ten next to each other, then a jump down](../images/63b-stutter.png) | ![Marks that form an even curve](../images/63b-smooth.png) |

---

## Step 5: Lines From a Step

A simulation is where you need debug lines the most. Let us show the speed of each ball as an arrow.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Not up to 100 ms: there, the limit of the clock begins, and both balls are slow
 		uiManager.SliderInt("Slow Frames (ms)", &m_SlowFrames, 0, 80);
 		uiManager.Checkbox("Smooth Motion", &m_SmoothMotion);
+		uiManager.Checkbox("Speed as an Arrow", &m_ShowSpeed);
 	}

 	// What is loaded, and how many pointers to it exist (Chapter 56)
...
 				transform.Position.y = lowest;
 				bounce.Velocity *= -0.8f;  // Some speed is lost
 			}
+
+			if (m_ShowSpeed)
+				VizEngine::DebugDraw::Arrow(transform.Position, transform.Position + glm::vec3(0.0f, 0.3f * bounce.Velocity, 0.0f), glm::vec4(1.0f, 1.0f, 0.0f, 1.0f));
 		}
 	}

...
 	entt::entity m_StepBall = entt::null;
 	int m_SlowFrames = 0;  // Milliseconds of extra waiting in each frame
 	bool m_SmoothMotion = true;
+	bool m_ShowSpeed = false;

 	entt::entity m_SelectedObject = entt::null;
 	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
```

Build, switch on **Speed as an Arrow**, and drop the balls with a **Time Scale** of 0.1. The arrow of the red ball is fine. The arrow of the green one flickers. A line exists for one frame (**Chapter 61**), and nine of ten frames have no step that could draw it again.

So a line from a step has to live until the next step. `DebugDraw` gets a second list for them.

**Update `VizEngine/src/VizEngine/Renderer/DebugDraw.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/DebugDraw.h
 // Chapter 61: Debug Drawing — lines and shapes that are in the picture for one frame.
+// Chapter 63b: Fixed Time Step — lines from a fixed step stay until the next one.

 #pragma once

...
 	 *
 	 * A line exists for one frame. Whoever wants to see it for longer draws it in every frame,
 	 * so nobody has to delete it. Works without OpenGL.
+	 *
+	 * A line from a fixed step stays until the next step, because most frames may have none (Chapter 63b).
 	 */
 	class VizEngine_API DebugDraw
 	{
...

 		/** Engine::Run() calls this after OnRender(). */
 		static void Clear();
+
+		/** Engine::Run() calls this before each fixed step. Forgets the lines of the last one (Chapter 63b). */
+		static void BeginStep();
+
+		/** Engine::Run() calls this in every frame, after the last step or without one. */
+		static void EndSteps();
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/DebugDraw.cpp`:**

```diff
 namespace VizEngine
 {
 	static std::vector<DebugLine> s_Lines;
+	static std::vector<DebugLine> s_StepLines;  // Of the last fixed step (Chapter 63b)
+	static bool s_IsInStep = false;

 	void DebugDraw::Line(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
 	{
-		s_Lines.push_back({ glm::vec4(from, 1.0f), glm::vec4(to, 1.0f), color });
+		(s_IsInStep ? s_StepLines : s_Lines).push_back({ glm::vec4(from, 1.0f), glm::vec4(to, 1.0f), color });
 	}

 	void DebugDraw::Arrow(const glm::vec3& from, const glm::vec3& to, const glm::vec4& color)
...
 	{
 		s_Lines.clear();
 	}
+
+	void DebugDraw::BeginStep()
+	{
+		s_StepLines.clear();
+		s_IsInStep = true;
+	}
+
+	void DebugDraw::EndSteps()
+	{
+		s_IsInStep = false;
+		s_Lines.insert(s_Lines.end(), s_StepLines.begin(), s_StepLines.end());
+	}
 }
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				// None, one or several, so that they keep up with the time of the game (Chapter 63b)
 				m_CPUTimer.Begin("Fixed steps");
 				while (m_Clock.TakeStep())
+				{
+					DebugDraw::BeginStep();
 					app->OnFixedUpdate(static_cast<float>(GameClock::StepTime));
+				}
+				DebugDraw::EndSteps();
 				m_CPUTimer.End();

 				// Application hooks
```

`BeginStep()` forgets the lines of the last step, so two steps in one frame do not draw two arrows. `EndSteps()` runs in every frame, with or without a step. It *copies* the lines into the list of the frame, which is empty after each picture. The originals stay for the next frame.

This also works in a pause: the arrow of the last step stays, and you can look at it from all sides. Nothing else has to know about it. `Line()` finds out by itself who is calling, and the pass that draws the lines has not changed.

---

## Step 6: Which Code Goes Where?

You could now move everything into `OnFixedUpdate()`. Please do not. A step costs time and needs smoothing, and most code gets nothing for it.

| In a fixed step | In `OnUpdate()` |
|---|---|
| Code that adds up speed: gravity, bouncing, springs | A constant speed: our `Spin` and `Hover` |
| | The camera, which also has to move in a pause |
| | Code that follows a picture: our `LookAt` |

Ask yourself: **does it matter whether I do this once with 0.1, or ten times with 0.01?** For `Spin`, it does not.

`Blink` from **Chapter 58** is a case in between. It waits until its interval is over, and then starts again from 0. The time by which it was too late is lost, so in slow frames it blinks more slowly. It does not need steps for that. Subtracting the interval would be enough, as `TakeStep()` does it.

There are three rules for code in a step:

**Read single key presses in `OnUpdate()`.** `Input::IsKeyPressed()`, `IsKeyReleased()`, `GetMouseDelta()` and `GetScrollDelta()` are valid for one *frame*. If the frame has no step, a step misses the key. If it has five, the player jumps five times. Remember the press in a variable, and let the next step use it. `IsKeyHeld()` is fine.

**Do not read `WorldTransform` in a step.** It belongs to the last picture, and which moment that shows depends on the frame rate. Then your steps would depend on it too. `ComputeWorldMatrix()` calculates the exact place. In `OnUpdate()` it is the other way round: a camera that follows the ball should use what the picture shows, or the ball trembles in front of it.

**One owner for each value.** If a step and `OnUpdate()` both move the same object, the second rule of `Blend()` switches the smoothing off.

---

## Step 7: Tests

None of this needs a window. Download the tests:

```bash
# Windows
curl.exe -L -o Tests\src\FixedStepTests.cpp https://github.com/altpsyche/vis-psyche/raw/61237835010e4f0c5ade76da5af01053192f8d0d/Tests/src/FixedStepTests.cpp

# Linux
curl -L -o Tests/src/FixedStepTests.cpp https://github.com/altpsyche/vis-psyche/raw/61237835010e4f0c5ade76da5af01053192f8d0d/Tests/src/FixedStepTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/DebugDrawTests.cpp
     src/CullingTests.cpp
     src/GameClockTests.cpp
+    src/FixedStepTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

The first test runs ten seconds of game time at five frame rates, and counts:

```cpp
TEST_CASE("Fixed steps keep up with the game time")
{
	GameClock clock;
	clock.Advance(1.0 / 144.0);  // Too short for a step
	CHECK(CountSteps(clock) == 0);
	CHECK(clock.GetStepFraction() == doctest::Approx(60.0 / 144.0));

	// The number of frames does not matter
	for (const int framesPerSecond : { 20, 59, 60, 144, 1000 })
	{
		GameClock other;
		int steps = 0;
		for (int i = 0; i < framesPerSecond * 10; i++)
		{
			other.Advance(1.0 / framesPerSecond);
			steps += CountSteps(other);
		}
		CHECK(steps >= 599);  // The last one can be a tiny bit too late
		CHECK(steps <= 600);
	}
}
```

Why 599 *or* 600? 1/60 has no exact value in a computer. After ten seconds, the store can contain a tiny bit less than a whole step. Then the last step comes one frame later. It is not lost.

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

![The section Time with the button Drop Balls, the slider Slow Frames, and the switches Smooth Motion and Speed as an Arrow](../images/63b-panel.png)

1. **Two balls.** Open **Time**, and press **Drop Balls**. Both bounce to nearly the same height. The green one is a little late, because its picture is one step behind.
2. **Slow frames.** Set **Slow Frames** to 80, and drop them again. The red ball stays lower with each bounce, and the green one bounces as before.
3. **Slow motion.** Set **Slow Frames** to 0 and **Time Scale** to 0.1. Both balls glide. Switch **Smooth Motion** off, and the green one moves in jumps.
4. **Arrows.** Switch on **Speed as an Arrow**. Both arrows are there all the time, without flickering.
5. **Pause.** Press **F8** while the balls are in the air. The arrows stay. Each **F9** moves the balls on by one step.
6. **The table.** Press **F1**. There is a new row **Fixed steps**.

These are the heights of the first three bounces, measured in the running program:

| Frames per second | Red, once per frame | Green, fixed steps |
|---|---|---|
| 12 | 1.53, 0.83, 0.34 m | 1.87, 1.18, 0.70 m |
| 20 | 1.85, 1.05, 0.58 m | 1.88, 1.18, 0.71 m |
| 60 | 1.88, 1.18, 0.71 m | 1.88, 1.18, 0.71 m |

The green ball always takes the same path. At 12 and 20 frames per second we look at it less often, so we do not always catch the highest point.

---

## What Does It Cost?

We measured `UpdateWorldTransforms()` with 10,000 entities, on a Ryzen 9 7950X3D in a release build:

| Scene | Time |
|---|---|
| Before this chapter, nothing moves | 0.16 ms |
| Now, nothing moves and nobody has `SmoothMotion` | 0.18 ms |
| All have `SmoothMotion`, and move and turn | 2.2 ms |

Most of the last row is the way from angles to quaternions and back. So give the component only to objects that move in fixed steps.

---

## Limits of the Method

- **Always the same is not the same as right.** In the first table, 60 steps are not as good as 1000. We get the same small mistake everywhere, and that is what a game needs. More exact ways to add up motion exist.
- **It is not exactly the same on every computer.** Another compiler rounds in another way, and nobody presses a key at precisely the same moment twice. If you want to send only the key presses over a network, you need more than this.
- **The picture is up to one step behind.** That is at most 17 ms.
- **Lines from a step show the truth, objects the picture.** So the arrow of a fast ball starts a little ahead of its center.
- **An object that turns by more than half a turn in one step** is drawn turning the wrong way, because `slerp()` takes the shortest one.
- **Only the `Transform` is smooth.** A color or a brightness that a step changes still jumps.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| An object moves in little jumps, mostly in slow motion | It moves in steps, but has no `SmoothMotion` | Add the component |
| It has `SmoothMotion`, and still jumps | The code is not between `BeginStep()` and `EndStep()`, or `OnUpdate()` moves the object too | One owner for each value |
| It flies through the room when it should be somewhere else at once | The jump happened inside a step | `SkipSmoothing()` |
| A jump with the space bar is sometimes missing, or too high | A step reads `IsKeyPressed()` | Read it in `OnUpdate()`, and keep it for the next step |
| The camera follows a ball, and the ball trembles | The camera uses the `Transform` | Use the `WorldTransform` |
| Both balls are slow with slow frames | A frame takes longer than 0.1 seconds, and the limit of the clock begins | Shorter frames. This is why the slider ends at 80 |

---

## Milestone

**Chapter 63b Complete — Fixed Time Step**

At this point, your engine has:

**Steps that always have the same length**, so a ball bounces equally high on every computer.

**Smooth motion** between two steps, for every object with one small component, and for everything below it.

**Debug lines from a step**, which stay until the next one.

---

## Exercises

1. **A better step.** Move the ball with the average of the speed before and after the step, instead of the new one. *Check:* calculate the table of this chapter again, for a fall without the ground. All rows must be exact now. Then let the ball bounce, and find out where the rest of the mistake comes from.
2. **A light in fixed steps.** Change the brightness of a lamp in fixed steps, from 0 to full in half a second. Then make it smooth, in the same way as the `Transform`: remember the last two values, and show something between them. *Check:* slow the game down to a tenth, and compare the lamp with and without your change.

---

## What's Next

We have a rule that is easy to forget: read single key presses in `OnUpdate()`. And there is more like it. Every place that reads a key has to ask first whether the UI is using the keyboard, and Escape closes the program whether we want it or not.

**Chapter 64: Input Actions** gives names such as "jump" to keys, and one place that answers all these questions.

> **Next:** [Chapter 64: Input Actions](64_InputActions.md)

> **Previous:** [Chapter 63: Time](63_Time.md)

> **Index:** [Table of Contents](INDEX.md)
