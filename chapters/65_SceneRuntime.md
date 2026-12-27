\newpage

# Chapter 65: Scene Runtime

Until now, the Sandbox owns the scene, and the Sandbox knows what has to happen in each frame, and in which order. In this chapter, both move into the engine. The Sandbox only hands over its game logic, piece by piece, and the engine runs it. With that, we can stop the game, and we can go from one scene to another while the program runs.

---

## Introduction

Look at `OnUpdate()` and `OnFixedUpdate()` in the Sandbox. They have grown since **Chapter 51**, and most of what they hold is not about the Sandbox at all:

- `BeginStep()` before the fixed step and `EndStep()` after it, or nothing moves smoothly.
- `UpdatePrefabs()`, or a changed prefab file does nothing.
- `UpdateWorldTransforms()`, after everything that moves, and with the right fraction, or all objects are gone.
- `SkyAtmosphere::AdvanceTime()`, or the sun stands still.

A second program that uses our engine has to copy these lines, in this order. If it forgets one, there is no error. Something is just wrong.

Now try three things in your program:

1. Open **Scene Controls**, switch **Enable Normal Maps** off, and open the section **Scene**. You cannot save any more. A switch for the *picture* gets in the way of the *file*.
2. Look for a way to stop the game logic, and only that. **F8** stops the time, but the systems still run.
3. Look for a way to open another scene. There is none. The path is a constant in the code.

**This chapter's solution**: a *scene runtime*. It is a part of the engine that owns the active scene, and it has a list of *systems*: functions with a name, and a place in the frame. The application fills the list, and the engine runs it.

The idea to keep from this chapter: **the engine decides when, the game decides what.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **SceneRuntime** | The active scene, the list of systems, start and stop, and the wish for another scene. |
| **Engine** update | Owns the runtime, runs the systems, and loads scenes between two frames. |
| **Application** update | `OnSceneLoaded()`, for everything that is not in a scene file. |
| **ComponentRegistry** update | `OnRemoved()`: a function that belongs to a type of component, and not to one scene. |
| **Paths**, **Sandbox.vizproject** update | The project file names its first scene. |
| **Prefab** update | `ShowMissingPrefabs()`, the pink cubes, moved from the Sandbox. |
| **SceneRenderer** and render paths update | A switch for normal maps, and `ForgetLastFrame()`. |
| **SandboxApp.cpp** update | Hands over its systems. Sections for systems and scenes. |
| **street.scene**, **street_lamp.prefab** | A second scene: a street at night. |
| **SceneRuntimeTests.cpp** | 6 tests. |

---

## Background

### Three phases

A system needs a place in the frame. We could give each one a number, but then you have to know the numbers of all the others. Instead, there are three *phases*. Unity has the same three, under the names `FixedUpdate`, `Update` and `LateUpdate`:

| Phase | How often | For |
|---|---|---|
| `FixedStep` | Never, once or several times per frame | Simulation (**Chapter 63b**) |
| `Update` | Once per frame | Most game logic |
| `LateUpdate` | Once per frame, after the world transforms | What reads the result |

Inside a phase, systems run in the order in which they were added. The engine puts its own work between the phases:

```mermaid
flowchart TD
    A[Load the scene that somebody asked for] --> B[Input, clock, actions]
    B --> C[Fixed steps:<br/>FixedStep systems]
    C --> D[Update systems]
    D --> E[Hour of the day,<br/>prefabs, world transforms]
    E --> F[LateUpdate systems]
    F --> G[Drawing]
    G --> A
```

`LateUpdate` has a catch. The world transforms are done at this point. A system that moves an object here changes its `Transform`, but the picture still shows the old place, until the next frame. So the rule is: **in `LateUpdate`, only read what the others have done.**

### Stopped is not paused

In **Chapter 63**, we built a pause. Now we also want to *stop* the game. That sounds like the same thing, but it is not:

| | Paused | Stopped |
|---|---|---|
| Fixed steps | None | They happen, but no game system runs in them |
| Systems of the game | Run, with a time of 0 | Do not run |
| Tools, such as the camera | Run | Run |
| Hour of the day | Stands still | Stands still |
| Time of the game | Stands still | Goes on, so stars still twinkle |
| Prefabs, world transforms, drawing | Go on | Go on |

A pause belongs to the game. The player presses a key, and the game must see that key to go on again. While the game is stopped, there is no game logic, only a scene that you can look at and change. That is what a tool needs: you drag an object to another place, and no system pulls it back.

How does the engine know what a tool is? A system says so itself, with the flag `RunWhenStopped`.

### Why not at once?

Imagine a door: when the player touches it, another scene begins. The system for doors looks like this:

```cpp
for (auto [entity, transform, door] : registry.view<Transform, Door>().each())
{
	if (IsTouched(door))
		LoadScene("assets/scenes/street.scene", scene);
}
```

`LoadScene()` deletes all entities, and we are in the middle of a loop over them. The next step of this loop reads memory that is gone. If you are lucky, the program crashes.

So nobody may replace the scene while somebody works with it. There is one moment when nobody does: between two frames. **`SwitchScene()` only writes down the wish. The engine fulfills it before the next frame.**

---

## Step 1: A Switch That Belongs to the Renderer

First we repair the switch for normal maps. In **Chapter 56b**, materials became shared objects, and the renderer had no switch. So the Sandbox took the maps out of all materials, and kept them until you switched them on again. Meanwhile, nobody may save a scene, load one, or update a prefab, because the materials are not what they should be. Every chapter since then had to add a check.

If the engine updates prefabs and switches scenes, it would have to know about this trick in the Sandbox. That cannot be. The switch is about the picture, so it belongs to the renderer.

The paths get it with the other data of a frame:

**Update `VizEngine/src/VizEngine/Renderer/RenderPassData.h`:**

```diff
 // Chapter 49: SSR, at the same moment.
 // Chapter 50: A timer, so that the paths can measure their passes.
 // Chapter 62: The list of the objects in the view.
+// Chapter 65: The switch for normal maps.

 #pragma once

...
 		// Screen-space reflections (Chapter 49). Null when they are switched off
 		SSREffect* SSR = nullptr;

+		// False: draw as if no material had a normal map (Chapter 65)
+		bool UseNormalMaps = true;
+
 		// Measures the passes (Chapter 50). May be null
 		GPUTimer* Timer = nullptr;

```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff

 		// Shared material: every map is set or cleared per object, or the previous object's map would leak onto this one
 		material.SetAlbedoTexture(surface.BaseColorTexture);
-		material.SetNormalTexture(surface.NormalTexture);
+		material.SetNormalTexture(data.UseNormalMaps ? surface.NormalTexture : nullptr);
 		material.SetMetallicRoughnessTexture(surface.MetallicRoughnessTexture);
 		material.SetAOTexture(surface.OcclusionTexture);
 		material.SetEmissiveTexture(surface.EmissiveTexture);
```

**Update `VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp`:**

```diff
 			shader.SetVec3("u_EmissiveFactor", glm::max(material.EmissiveFactor, glm::vec3(0.0f)));

 			material.BindAlpha(shader);  // Also binds the albedo texture (Chapter 42c)
-			bindMap("u_UseNormalMap", material.NormalTexture, TextureSlots::Normal);
+			bindMap("u_UseNormalMap", data.UseNormalMaps ? material.NormalTexture : nullptr, TextureSlots::Normal);
 			bindMap("u_UseMetallicRoughnessTexture", material.MetallicRoughnessTexture, TextureSlots::MetallicRoughness);
 			bindMap("u_UseAOTexture", material.OcclusionTexture, TextureSlots::AO);
 			bindMap("u_UseEmissiveTexture", material.EmissiveTexture, TextureSlots::Emissive);
```

Both draw as if the material had no map. The material itself stays as it is. Forward+ uses the code of Forward, so it needs nothing.

There is a third place that reads normal maps. The prepass writes the normals for SSAO and SSR:

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.h
 // Chapter 45: Writes depth and world-space normals of opaque objects before the main pass.
 // Chapter 62: Draws only the objects that it gets, instead of the whole scene.
+// Chapter 65: Can leave out normal maps.

 #pragma once

...
 		 * Render the scene from the camera. Clears depth, stencil and normals first.
 		 * @param objects The objects in the view, all with a mesh (Chapter 62)
 		 * @param drawInstanced False when the main pass does not draw instanced objects
+		 * @param useNormalMaps As in the main pass (Chapter 65)
 		 * @return Depth and normal textures. Normals are in world space, alpha is 0 for the background
 		 */
 		PrepassOutput Process(Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
-			Renderer& renderer, bool drawInstanced = true);
+			Renderer& renderer, bool drawInstanced = true, bool useNormalMaps = true);

 		/**
 		 * Recreate the size-dependent resources.
```

**Update `VizEngine/src/VizEngine/Renderer/DepthNormalPrepass.cpp`:**

```diff
 	}

 	PrepassOutput DepthNormalPrepass::Process(Scene& scene, const std::vector<entt::entity>& objects, Camera& camera,
-		Renderer& renderer, bool drawInstanced)
+		Renderer& renderer, bool drawInstanced, bool useNormalMaps)
 	{
 		PrepassOutput result;

...
 			m_Shader->SetMatrix4fv("u_Model", model);
 			m_Shader->SetMatrix3fv("u_NormalMatrix", glm::transpose(glm::inverse(glm::mat3(model))));

-			m_Shader->SetBool("u_UseNormalMap", surface.NormalTexture != nullptr);
-			if (surface.NormalTexture)
+			const bool hasNormalMap = useNormalMaps && surface.NormalTexture;
+			m_Shader->SetBool("u_UseNormalMap", hasNormalMap);
+			if (hasNormalMap)
 				surface.NormalTexture->Bind(TextureSlots::Normal);

 			// The main pass draws the same fragments and faces (Chapter 42c)
```

Without this one, Forward would show a flat surface with reflections that follow the bumps.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 61: Draws the debug lines on top of the finished picture.
 // Chapter 62: Leaves out the objects that the camera or the sun does not see.
 // Chapter 63: Gets the time of the game, for everything that moves in a shader.
+// Chapter 65: Can leave out normal maps.

 #pragma once

...
 		bool GetUseIBL() const { return m_UseIBL; }
 		bool GetShowSkybox() const { return m_ShowSkybox; }

+		// Without them, all surfaces are as smooth as their triangles (Chapter 65)
+		void SetEnableNormalMaps(bool enable) { m_EnableNormalMaps = enable; }
+		bool GetEnableNormalMaps() const { return m_EnableNormalMaps; }
+
 		// In the last frame. The switch alone is not enough, the scene also needs a sky (Chapter 58b)
 		bool IsUsingIBL() const { return m_IsUsingIBL; }

...
 		// IBL. The table does not depend on the sky, so one is enough (Chapter 58b)
 		std::shared_ptr<Texture> m_BRDFLut;
 		bool m_UseIBL = true;
+		bool m_EnableNormalMaps = true;
 		bool m_IsUsingIBL = false;

 		// Lights (Chapter 44: owned by LightManager)
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 			&& m_DepthPrepass && m_DepthPrepass->IsValid())
 		{
 			GPUTimer::Scope scope(side.Timer, "Prepass");
-			prepassOutput = m_DepthPrepass->Process(scene, m_VisibleObjects, camera, renderer, drawInstanced);
+			prepassOutput = m_DepthPrepass->Process(scene, m_VisibleObjects, camera, renderer, drawInstanced, m_EnableNormalMaps);
 		}

 		// =====================================================================
...
 			passData.Lights = m_LightManager.get();
 			passData.SSAO = useSSAO ? m_SSAO.get() : nullptr;
 			passData.SSR = useSSR ? side.SSR : nullptr;
+			passData.UseNormalMaps = m_EnableNormalMaps;
 			passData.Timer = side.Timer;
 			passData.LowerHemisphereColor = environment.GroundColor;
 			passData.LowerHemisphereIntensity = environment.GroundIntensity;
```

And the Sandbox forgets the whole trick:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <cmath>
 #include <cstdint>
 #include <filesystem>
-#include <map>
 #include <memory>
 #include <string>
 #include <thread>
...
 		UpdateBounce(deltaTime, false);                // Chapter 63b
 		UpdateLookAt();                                // Chapter 59
 		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime);  // Chapter 58d
-		if (m_EnableNormalMaps)                        // Changed prefabs. They wait while their materials have no maps (Chapter 60b)
-			VizEngine::UpdatePrefabs(m_Scene);
+		VizEngine::UpdatePrefabs(m_Scene);             // Changed prefabs (Chapter 60b)
 		// Results, for the camera, the lights and all passes. Between the last two fixed steps (Chapter 63b)
 		m_Scene.UpdateWorldTransforms(m_SmoothMotion ? clock.GetStepFraction() : 1.0f);
 		VizEngine::DrawEntityShapes(m_Scene, m_ShowShapes ? m_SelectedObject : entt::null, m_ShowAllShapes,
...
 	{
 		uiManager.Text("%s", SceneFile);

-		// The switch in Scene Controls has taken the normal maps out of the materials
-		if (!m_EnableNormalMaps)
-		{
-			uiManager.Text("Not possible while the normal maps are off");
-			return;
-		}
-
 		const std::filesystem::path file = VizEngine::Paths::Resolve(SceneFile);
 		if (uiManager.Button("Save Scene"))
 			VizEngine::SaveScene(file, m_Scene);
...
 	// Where the entity comes from, if not from the scene file (Chapter 60), and the way back into that file (Chapter 60b)
 	void DrawPrefab(VizEngine::UIManager& uiManager, entt::entity entity)
 	{
-		// As for the scene: a file or a copy would lose the normal maps now
-		if (!m_EnableNormalMaps)
-		{
-			uiManager.Text("Prefabs: not possible while the normal maps are off");
-			return;
-		}
-
 		auto& registry = m_Scene.GetRegistry();
 		const bool isCopy = registry.all_of<VizEngine::PrefabCopy>(entity);
 		const bool isPart = registry.all_of<VizEngine::PrefabPart>(entity);  // The root of a copy inside another one is both
...
 		uiManager.Separator();

 		uiManager.Text("Normal Mapping");
-		if (uiManager.Checkbox("Enable Normal Maps", &m_EnableNormalMaps))
-		{
-			// The renderer draws what the materials say, so take their maps away and keep them here (Chapter 56b)
-			for (auto [entity, object] : registry.view<VizEngine::MeshRenderer>().each())
-			{
-				if (!m_EnableNormalMaps && object.Surface->NormalTexture)
-					m_HiddenNormalMaps[object.Surface] = std::move(object.Surface->NormalTexture);
-			}
-			if (m_EnableNormalMaps)
-			{
-				for (auto& [material, map] : m_HiddenNormalMaps)
-				{
-					// A reload can have brought a map already (Chapter 57)
-					if (!material->NormalTexture)
-						material->NormalTexture = map;
-				}
-				m_HiddenNormalMaps.clear();
-			}
-		}
+		bool normalMaps = m_SceneRenderer->GetEnableNormalMaps();
+		if (uiManager.Checkbox("Enable Normal Maps", &normalMaps))
+			m_SceneRenderer->SetEnableNormalMaps(normalMaps);

 		// No controls after the instanced object was deleted
 		for (auto [entity, object, instances] : registry.view<VizEngine::MeshRenderer, VizEngine::Instances>().each())
...
 		if (VizEngine::IsPrefabMaterial(m_Scene, entity, surface))  // Chapter 60
 			uiManager.Text("It belongs to the prefab. Changes are lost without Apply");

-		// A copy or a file would lose its normal map now
-		if (!m_EnableNormalMaps) return;
-
 		if (uiManager.Button("Make Unique"))
 			surface = std::make_shared<VizEngine::Material>(*surface);

...
 	glm::vec4 m_OutlineColor = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);  // Orange
 	float m_OutlineScale = 1.05f;

-	// Normal mapping
-	bool m_EnableNormalMaps = true;
-	std::map<std::shared_ptr<VizEngine::Material>, std::shared_ptr<VizEngine::Texture>> m_HiddenNormalMaps;
-
 	// Chapter 35: Instancing
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;

```

This is mostly red, and that is a good sign. A fix in the right place removes the checks in all the wrong ones.

---

## Step 2: The Runtime

**Create `VizEngine/src/VizEngine/Core/SceneRuntime.h`:**

```cpp
// VizEngine/src/VizEngine/Core/SceneRuntime.h
// Chapter 65: Scene Runtime — the active scene, and the systems that run in each frame.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/Scene.h"
#include <functional>
#include <string>
#include <vector>

namespace VizEngine
{
	class CPUTimer;

	// When a system runs. Inside a phase, systems run in the order in which they were added
	enum class Phase
	{
		FixedStep,  // Never, once or several times per frame, always with the same time (Chapter 63b)
		Update,     // Once per frame
		LateUpdate  // After the world transforms, before the picture. Only read here: what moves now is seen a frame later
	};

	// For tools such as the camera of an editor: the system also runs while the game is stopped
	inline constexpr bool RunWhenStopped = true;

	struct System
	{
		std::string Name;
		Phase When = Phase::Update;
		std::function<void(Scene& scene, float deltaTime)> Run;
		bool WhenStopped = false;
		std::string Stage;    // Its name in the CPUTimer
		bool Enabled = true;  // For experiments
	};

	/**
	 * Owns the active scene and knows what happens to it in each frame. The engine has one.
	 *
	 * The game adds its logic as systems. What every scene needs is already there: smooth motion,
	 * the hour of the day, prefabs and world transforms.
	 */
	class VizEngine_API SceneRuntime
	{
	public:
		/** Always the same object. A switch only replaces what is in it. */
		Scene& GetScene() { return m_Scene; }

		/** The file that the scene comes from, such as "assets/scenes/street.scene". Empty without one. */
		const std::string& GetScenePath() const { return m_ScenePath; }

		/**
		 * Ask for another scene. The engine loads it before the next frame, so a system can call this
		 * in the middle of a loop. Then it calls Application::OnSceneLoaded().
		 * The last request counts. If the file is missing or broken, the old scene stays.
		 */
		void SwitchScene(const std::string& path) { m_WantedPath = path; }

		/**
		 * Add game logic. Not from inside a system.
		 * @param name Each system needs its own
		 */
		void AddSystem(const std::string& name, Phase phase, std::function<void(Scene& scene, float deltaTime)> run,
			bool whenStopped = false);

		/** To show them, and to switch them on and off. */
		std::vector<System>& GetSystems() { return m_Systems; }

		/**
		 * While the game is stopped, its systems do not run at all. The scene stays as it is, and is still drawn.
		 * In a pause (Chapter 63), they run with a time of 0.
		 */
		void SetRunning(bool running) { m_IsRunning = running; }
		bool IsRunning() const { return m_IsRunning; }

		/** False: show the last fixed step, and nothing between two steps (Chapter 63b). */
		void SetSmoothMotion(bool smooth) { m_SmoothMotion = smooth; }
		bool GetSmoothMotion() const { return m_SmoothMotion; }

		// For Engine::Run()

		/** @return True if there is a new scene now */
		bool LoadWantedScene();

		void RunSystems(Phase phase, float deltaTime, CPUTimer* timer = nullptr);

		/** Everything between the input and the picture, except for the fixed steps. */
		void Update(float deltaTime, float stepFraction, CPUTimer* timer = nullptr);

		/** Forget everything, while the OpenGL context still exists. */
		void Clear();

	private:
		Scene m_Scene;
		std::string m_ScenePath;
		std::string m_WantedPath;
		std::vector<System> m_Systems;
		bool m_IsRunning = true;
		bool m_SmoothMotion = true;
	};
}
```

**A system is a function, not a class.** Most of our systems are a loop with a few lines. `std::function` takes a plain function, or a lambda that remembers `this`. Each system gets the scene as a parameter, so it does not need to know who owns it.

**`RunWhenStopped`** is only another word for `true`. But `AddSystem("Camera", Phase::Update, move, true)` does not tell you what is true.

**`GetScene()` returns the same object forever.** That is a promise, and other code depends on it: whoever has a reference to the scene can keep it. There is a second reason. If we made a new `Scene` for each switch, its first entity would get the same handle as the first entity of the old scene. An old handle would then look valid, and point to something else. A scene that is only *cleared* remembers which handles it has given away, so an old handle stays invalid.

`OnSceneLoaded()` in the comment does not exist yet. It comes in Step 6.

**Create `VizEngine/src/VizEngine/Core/SceneRuntime.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/SceneRuntime.cpp

#include "SceneRuntime.h"
#include "CPUTimer.h"
#include "Paths.h"
#include "Prefab.h"
#include "SceneFile.h"
#include "VizEngine/Log.h"
#include "VizEngine/Renderer/SkyAtmosphere.h"

#include <utility>

namespace VizEngine
{
	void SceneRuntime::AddSystem(const std::string& name, Phase phase, std::function<void(Scene& scene, float deltaTime)> run,
		bool whenStopped)
	{
		for (const System& other : m_Systems)
		{
			if (other.Name != name) continue;
			VP_CORE_ERROR("There is already a system with the name \"{}\"", name);
			return;
		}
		m_Systems.push_back({ name, phase, std::move(run), whenStopped, "System: " + name });
	}

	void SceneRuntime::RunSystems(Phase phase, float deltaTime, CPUTimer* timer)
	{
		for (const System& system : m_Systems)
		{
			if (system.When != phase || !system.Enabled || !(m_IsRunning || system.WhenStopped)) continue;

			CPUTimer::Scope scope(timer, system.Stage.c_str());
			system.Run(m_Scene, deltaTime);
		}
	}

	void SceneRuntime::Update(float deltaTime, float stepFraction, CPUTimer* timer)
	{
		RunSystems(Phase::Update, deltaTime, timer);
		if (m_IsRunning)
			SkyAtmosphere::AdvanceTime(m_Scene, deltaTime);  // Chapter 58d

		// Who changes a Transform comes before who reads the result
		UpdatePrefabs(m_Scene);  // Chapter 60b
		m_Scene.UpdateWorldTransforms(m_SmoothMotion ? stepFraction : 1.0f);
		RunSystems(Phase::LateUpdate, deltaTime, timer);
	}

	bool SceneRuntime::LoadWantedScene()
	{
		if (m_WantedPath.empty()) return false;

		const std::string path = std::exchange(m_WantedPath, "");
		if (!LoadScene(Paths::Resolve(path), m_Scene)) return false;
		m_ScenePath = path;
		return true;
	}

	void SceneRuntime::Clear()
	{
		m_Systems.clear();
		m_Scene.Clear();
		m_ScenePath.clear();
		m_WantedPath.clear();
		m_IsRunning = true;
		m_SmoothMotion = true;
	}
}
```

**Names must be different**, because the name is all that a person sees in a list, and all that the timer has to tell two systems apart. The timer gets the name with `System: ` in front. Otherwise, a system with the name "Drawing" would be added to our own stage "Drawing" (**Chapter 62**).

**`Update()` is the part that every program had to copy.** Read it once more: first who changes something, then the results, then who reads the results. The three calls in the middle are the ones from the introduction, and now nobody can forget them.

**In `LoadWantedScene()`**, `std::exchange` takes the wish and leaves an empty one. So a broken file is tried once, and not in every frame. `LoadScene()` checks the whole file before it touches the scene (**Chapter 59**), so after an error the old scene is still there. That is why `m_ScenePath` changes last.

Add both files to the build:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/ComponentFile.cpp
     src/VizEngine/Core/UUID.cpp
     src/VizEngine/Core/SceneFile.cpp
+    src/VizEngine/Core/SceneRuntime.cpp
     src/VizEngine/Core/Prefab.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
...
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
     src/VizEngine/Core/SceneFile.h
+    src/VizEngine/Core/SceneRuntime.h
     src/VizEngine/Core/Prefab.h
 src/VizEngine/Engine.h
     # Events headers
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/ComponentFile.h"
 #include "VizEngine/Core/Scene.h"
 #include "VizEngine/Core/SceneFile.h"
+#include "VizEngine/Core/SceneRuntime.h"
 #include "VizEngine/Core/Prefab.h"
 #include "VizEngine/Core/Bounds.h"
 #include "VizEngine/Core/Mesh.h"
```

---

## Step 3: The Engine Runs It

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 63: Time — owns the clock of the game.
 // Chapter 63b: Fixed Time Step — runs the fixed steps of each frame.
 // Chapter 64: Input Actions — owns the actions.
+// Chapter 65: Scene Runtime — owns the active scene and runs its systems.

 #pragma once

...
 #include "Core/CPUTimer.h"
 #include "Core/GameClock.h"
 #include "Core/InputActions.h"
+#include "Core/SceneRuntime.h"

 namespace VizEngine
 {
...
 		CPUTimer& GetCPUTimer() { return m_CPUTimer; }  // Chapter 62
 		GameClock& GetClock() { return m_Clock; }       // Chapter 63
 		const InputActions& GetActions() const { return m_Actions; }  // Chapter 64, from assets/input.json
+		SceneRuntime& GetSceneRuntime() { return m_SceneRuntime; }    // Chapter 65

 		/**
 		 * Get the measured time (seconds) since the last frame. It ignores pause, scale and limit.
...
 		GameClock m_Clock;    // Chapter 63
 		InputActions m_Actions;  // Chapter 64

+		// Not a pointer as above: an application can use it in its constructor, before Init() (Chapter 65)
+		SceneRuntime m_SceneRuntime;
+
 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
 		bool m_Running = false;
```

The renderer and the window are pointers, because `Init()` creates them. The runtime is not. An application can then use it from its first line on, even in its constructor, which runs before `Init()`. In Step 4, the Sandbox does that.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				{
 					DebugDraw::BeginStep();
 					m_Actions.BeginStep();
+					m_SceneRuntime.GetScene().BeginStep();
 					app->OnFixedUpdate(static_cast<float>(GameClock::StepTime));
+					m_SceneRuntime.RunSystems(Phase::FixedStep, static_cast<float>(GameClock::StepTime), &m_CPUTimer);  // Chapter 65
+					m_SceneRuntime.GetScene().EndStep();
 				}
 				DebugDraw::EndSteps();
 				m_Actions.EndSteps();
...
 				// Application hooks
 				m_CPUTimer.Begin("Update");
 				app->OnUpdate(m_Clock.GetDelta());
+				m_SceneRuntime.Update(m_Clock.GetDelta(), m_Clock.GetStepFraction(), &m_CPUTimer);  // Chapter 65
 				m_CPUTimer.End();

 				m_CPUTimer.Begin("Drawing");
...
 		if (success)
 			SaveSettings(Paths::GetUserFile(".settings.json"), m_Settings);

+		// Before the application, because the systems use its members (Chapter 65)
+		m_SceneRuntime.Clear();
+
 		// Destroy the application while the OpenGL context still exists: its shaders, textures and
 		// buffers call glDelete* in their destructors
 		m_App = nullptr;
```

**`OnFixedUpdate()` and `OnUpdate()` stay.** They run before the systems of their phase, also while the game is stopped. For a small program with one loop, they are still the shortest way.

**`Clear()` comes before `app.reset()`.** Our systems will be lambdas that remember `this`, the Sandbox. After `app.reset()`, that pointer is worth nothing. And the scene has to go while the OpenGL context exists, because its last users of a mesh or a texture delete them on the GPU.

You can compile and start the program now. Nothing has changed: the scene of the engine is empty, and its list of systems too.

---

## Step 4: The Sandbox Hands Over Its Systems

Now the Sandbox lets go of its scene. `m_Scene` becomes a reference to the one of the engine, so the rest of the file stays as it is:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// Scene Renderer (Chapter 43)
 	std::unique_ptr<VizEngine::SceneRenderer> m_SceneRenderer;

-	// Scene
-	VizEngine::Scene m_Scene;
+	// The one of the engine. It stays the same object when another scene is loaded (Chapter 65)
+	VizEngine::Scene& m_Scene = GetRuntime().GetScene();

 	int m_SmallLightCount = 0;         // Chapter 46: stress test for Forward+
 	float m_SmallLightRange = 2.5f;
...
 	entt::entity m_FrameBall = entt::null;
 	entt::entity m_StepBall = entt::null;
 	int m_SlowFrames = 0;  // Milliseconds of extra waiting in each frame
-	bool m_SmoothMotion = true;
 	bool m_ShowSpeed = false;

 	entt::entity m_SelectedObject = entt::null;
```

The old order in `OnUpdate()` goes away, and `OnFixedUpdate()` completely:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		RegisterComponents();
 		m_Scene.GetRegistry().on_destroy<Hover>().connect<&Sandbox::OnHoverRemoved>();
+		AddSystems();

 		// Everything else that is in the scene is in this file (Chapter 59)
 		VizEngine::LoadScene(VizEngine::Paths::Resolve(SceneFile), m_Scene);
...
 		VP_INFO("Scene Renderer initialized: {}", m_SceneRenderer->GetRenderPathName());
 	}

-	// The simulation. In one frame, this can run never or several times (Chapter 63b)
-	void OnFixedUpdate(float step) override
-	{
-		m_Scene.BeginStep();
-		UpdateBounce(step, true);
-		m_Scene.EndStep();
-	}
-
-	void OnUpdate(float deltaTime) override
+	void OnUpdate(float) override
 	{
 		// For the experiment in the section Time (Chapter 63b)
 		if (m_SlowFrames > 0)
...
 			m_FpsFrameCount = 0;
 			m_FpsUpdateTimer = 0.0f;
 		}
-
-		// =========================================================================
-		// Systems (Chapters 51, 53)
-		// =========================================================================
-		// deltaTime is game time. The camera must also fly in a pause, so it asks for another one (Chapter 63)
-		const auto& clock = VizEngine::Engine::Get().GetClock();
-
-		// The order matters: who changes a Transform comes before who reads the result
-		UpdateHotkeys();                               // Input
-		UpdateCamera(clock.GetUnscaledDelta());
-		UpdateSpin(deltaTime);                         // Animation
-		UpdateHover(deltaTime);
-		UpdateBlink(deltaTime);
-		UpdateBounce(deltaTime, false);                // Chapter 63b
-		UpdateLookAt();                                // Chapter 59
-		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime);  // Chapter 58d
-		VizEngine::UpdatePrefabs(m_Scene);             // Changed prefabs (Chapter 60b)
-		// Results, for the camera, the lights and all passes. Between the last two fixed steps (Chapter 63b)
-		m_Scene.UpdateWorldTransforms(m_SmoothMotion ? clock.GetStepFraction() : 1.0f);
-		VizEngine::DrawEntityShapes(m_Scene, m_ShowShapes ? m_SelectedObject : entt::null, m_ShowAllShapes,
-			GetAspectRatio(), m_SceneRenderer.get());  // Chapter 61
-
-		// =========================================================================
-		// Sync settings to SceneRenderer (in case ImGui changed them)
-		// =========================================================================
-		if (m_SceneRenderer)
-		{
-			m_SceneRenderer->SetTime(clock.GetTime());  // Chapter 63
-			m_SceneRenderer->SetUseIBL(m_UseIBL);
-			m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
-			m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
-			m_SceneRenderer->SetOutlineColor(m_OutlineColor);
-			m_SceneRenderer->SetOutlineScale(m_OutlineScale);
-			m_SceneRenderer->SetSelectedObject(m_SelectedObject);
-		}
 	}

 	void OnRender() override
```

In its place, there is a list:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// =========================================================================
 	// Systems (Chapter 51)
 	// =========================================================================
+	static VizEngine::SceneRuntime& GetRuntime() { return VizEngine::Engine::Get().GetSceneRuntime(); }
+
+	// The engine runs them (Chapter 65). Inside a phase, the order here counts
+	void AddSystems()
+	{
+		using VizEngine::Phase;
+		using VizEngine::RunWhenStopped;
+		using VizEngine::Scene;
+		auto& runtime = GetRuntime();
+
+		// The tools of the Sandbox. The camera must also fly in a pause, so it asks for another time (Chapter 63)
+		runtime.AddSystem("Hotkeys", Phase::Update, [this](Scene&, float) { UpdateHotkeys(); }, RunWhenStopped);
+		runtime.AddSystem("Camera", Phase::Update, [this](Scene&, float)
+			{ UpdateCamera(VizEngine::Engine::Get().GetClock().GetUnscaledDelta()); }, RunWhenStopped);
+
+		// The game
+		runtime.AddSystem("Spin", Phase::Update, UpdateSpin);
+		runtime.AddSystem("Hover", Phase::Update, UpdateHover);
+		runtime.AddSystem("Blink", Phase::Update, UpdateBlink);
+		runtime.AddSystem("Bounce per Frame", Phase::Update, [this](Scene&, float time) { UpdateBounce(time, false); });
+		runtime.AddSystem("Look At", Phase::Update, UpdateLookAt);
+		runtime.AddSystem("Bounce", Phase::FixedStep, [this](Scene&, float step) { UpdateBounce(step, true); });
+
+		// Tools that need the world transforms, or the result of the hotkeys
+		runtime.AddSystem("Shapes", Phase::LateUpdate, [this](Scene& scene, float)
+			{
+				VizEngine::DrawEntityShapes(scene, m_ShowShapes ? m_SelectedObject : entt::null, m_ShowAllShapes,
+					GetAspectRatio(), m_SceneRenderer.get());  // Chapter 61
+			}, RunWhenStopped);
+		runtime.AddSystem("Picture", Phase::LateUpdate, [this](Scene&, float) { UpdatePicture(); }, RunWhenStopped);
+	}
+
+	// What the renderer needs to know (Chapter 43)
+	void UpdatePicture()
+	{
+		m_SceneRenderer->SetTime(VizEngine::Engine::Get().GetClock().GetTime());  // Chapter 63
+		m_SceneRenderer->SetUseIBL(m_UseIBL);
+		m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
+		m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
+		m_SceneRenderer->SetOutlineColor(m_OutlineColor);
+		m_SceneRenderer->SetOutlineScale(m_OutlineScale);
+		m_SceneRenderer->SetSelectedObject(m_SelectedObject);
+	}
+
 	// What used to be in OnEvent(). The keys are in assets/input.json (Chapter 64)
 	void UpdateHotkeys()
 	{
```

Compare this list with the code that you have just deleted. It says the same, but now the engine can read it. It can show the systems, measure them, and leave some out.

**What is a tool, and what is the game?** The camera and the hotkeys must work while the game is stopped, or you could not start it again with a key, and not look around. The animations belong to the game.

**"Bounce" is there twice**, because the experiment of **Chapter 63b** compares two balls: one moves in each frame, one in fixed steps. A system has one phase, so these are two systems.

**"Picture" is in `LateUpdate`**, although it does not read any world transform. The hotkeys change what it copies, for example the selected object. In `OnUpdate()`, it would run *before* them, and each key would act one frame late.

Five systems need nothing from the Sandbox except the scene. They become `static`, so we can pass them as they are, without a lambda:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff

 	// The others visit the entities that have all the components in their view, in no special order.
 	// They only ask for a Transform, so they also move lights and cameras (Chapter 52)
-	void UpdateSpin(float deltaTime)
+	static void UpdateSpin(VizEngine::Scene& scene, float deltaTime)
 	{
-		for (auto [entity, transform, spin] : m_Scene.GetRegistry().view<VizEngine::Transform, Spin>().each())
+		for (auto [entity, transform, spin] : scene.GetRegistry().view<VizEngine::Transform, Spin>().each())
 			transform.Rotation.y += spin.Speed * deltaTime;
 	}

-	void UpdateHover(float deltaTime)
+	static void UpdateHover(VizEngine::Scene& scene, float deltaTime)
 	{
-		for (auto [entity, transform, hover] : m_Scene.GetRegistry().view<VizEngine::Transform, Hover>().each())
+		for (auto [entity, transform, hover] : scene.GetRegistry().view<VizEngine::Transform, Hover>().each())
 		{
 			hover.Time += hover.Speed * deltaTime;

...
 		}
 	}

-	void UpdateBlink(float deltaTime)
+	static void UpdateBlink(VizEngine::Scene& scene, float deltaTime)
 	{
-		for (auto [entity, blink] : m_Scene.GetRegistry().view<Blink>().each())
+		for (auto [entity, blink] : scene.GetRegistry().view<Blink>().each())
 		{
 			blink.Time += deltaTime;
 			if (blink.Time < blink.Interval) continue;

 			blink.Time = 0.0f;
-			m_Scene.SetEnabled(entity, !m_Scene.IsEnabled(entity));
+			scene.SetEnabled(entity, !scene.IsEnabled(entity));
 		}
 	}

...
 	}

 	// Reads the world transforms of the last frame: this frame has none yet, and nobody sees the delay (Chapter 59)
-	void UpdateLookAt()
+	static void UpdateLookAt(VizEngine::Scene& scene, float)
 	{
-		auto& registry = m_Scene.GetRegistry();
+		auto& registry = scene.GetRegistry();
 		for (auto [entity, transform, lookAt] : registry.view<VizEngine::Transform, LookAt>().each())
 		{
 			// The target can be deleted at any time. valid() also knows null
...

 			// Into the space in which our own Transform is: that of the parent
 			glm::vec4 target = glm::vec4(registry.get<VizEngine::WorldTransform>(lookAt.Target).GetPosition(), 1.0f);
-			const entt::entity parent = m_Scene.GetParent(entity);
+			const entt::entity parent = scene.GetParent(entity);
 			if (parent != entt::null && registry.all_of<VizEngine::WorldTransform>(parent))
 				target = glm::inverse(registry.get<VizEngine::WorldTransform>(parent).Matrix) * target;

```

Look at what `static` tells you: such a function cannot touch the Sandbox. It would work in any other program.

The rest is for the windows. A list of all systems with their times:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			uiManager.ErrorText("Error in assets/input.json");
 		section("Quality", &Sandbox::DrawQuality, true);
 		section("Scene", &Sandbox::DrawScene);
+		section("Systems", &Sandbox::DrawSystems);
 		section("Time", &Sandbox::DrawTime);
 		section("Input", &Sandbox::DrawInput);
 		section("Comparison", &Sandbox::DrawComparison);
...
 		uiManager.Text("%-18s %8s", "CPU ms", "");
 		for (const char* name : { "Fixed steps", "Update", "Object culling", "Drawing", "Interface", "Waiting for screen" })
 			uiManager.Text("%-18s %8.3f", name, cpuTimer.GetMilliseconds(name));
+		float systems = 0.0f;  // They do not count for "Fixed steps" and "Update" (Chapter 65)
+		for (const auto& system : GetRuntime().GetSystems())
+			systems += cpuTimer.GetMilliseconds(system.Stage);
+		uiManager.Text("%-18s %8.3f", "Systems", systems);
 		uiManager.Text("%-18s %8.3f", "Total", cpuTimer.GetTotalMilliseconds());
 		uiManager.Separator();

...
 		}
 	}

+	// What runs in each frame, and how long it takes (Chapter 65)
+	void DrawSystems(VizEngine::UIManager& uiManager)
+	{
+		bool running = GetRuntime().IsRunning();
+		if (uiManager.Checkbox("Run the Game", &running))
+			GetRuntime().SetRunning(running);
+
+		const char* const phases[] = { "Fixed Step", "Update", "Late Update" };
+		for (int phase = 0; phase < 3; phase++)
+		{
+			uiManager.Separator();
+			uiManager.Text("%s, CPU ms", phases[phase]);
+			for (VizEngine::System& system : GetRuntime().GetSystems())
+			{
+				if (static_cast<int>(system.When) != phase) continue;
+				uiManager.Text("%.3f", VizEngine::Engine::Get().GetCPUTimer().GetMilliseconds(system.Stage));
+				uiManager.SameLine();
+				uiManager.Checkbox((system.Name + (system.WhenStopped ? " (also when stopped)" : "") + "##System").c_str(), &system.Enabled);
+			}
+		}
+	}
+
 	// The clock of the game (Chapter 63)
 	void DrawTime(VizEngine::UIManager& uiManager)
 	{
...
 			DropBalls();
 		// Not up to 100 ms: there, the limit of the clock begins, and both balls are slow
 		uiManager.SliderInt("Slow Frames (ms)", &m_SlowFrames, 0, 80);
-		uiManager.Checkbox("Smooth Motion", &m_SmoothMotion);
+		bool smooth = GetRuntime().GetSmoothMotion();
+		if (uiManager.Checkbox("Smooth Motion", &smooth))
+			GetRuntime().SetSmoothMotion(smooth);
 		uiManager.Checkbox("Speed as an Arrow", &m_ShowSpeed);
 	}

```

**The row "Systems"** is there because the timer counts each moment only once. When a system starts inside of "Update", its time counts for the system and no longer for "Update". Without this row, the sum would not fit.

Start the program and open **Systems**:

![The section Systems, with three groups and a time in front of each system. Four systems of the game are switched off](../images/65-systems.png)

Switch systems off, one after the other, and look at what stops. In this picture, **Spin**, **Hover**, **Blink** and **Look At** are off. This is also a way to search for errors: if something moves and you do not know why, switch systems off until it stands still.

Now clear **Run the Game**. Here is the same moment, three seconds after the start, once with the game running and once stopped from the beginning:

| Running | Stopped |
|---|---|
| ![The scene after three seconds: the lamp is behind the gold sphere, and the duck and the cube have turned](../images/65-running.png) | ![The scene after three seconds: the lamp is still in front of the gold sphere](../images/65-stopped.png) |

The easiest thing to compare is the lamp: on the left it has flown around the gold sphere, and on the right it has never left. The camera still flies, and you can still select objects and change them.

---

## Step 5: Functions for Removed Components

In **Chapter 58**, we connected a function to `on_destroy<Hover>`. When `Hover` is removed, it puts the object back to its height. The Sandbox did that for its own scene, in `OnCreate()`. But now the scene belongs to the engine. And a function that belongs to a *type* should be where the rest of the type is: in the registration.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 // Chapter 58: Component Registry — what each type of component is called and which fields it has.
 // Chapter 58b: Environment — fields for a sky, a color and a choice from a list.
 // Chapter 59: Scene Files — a field that points to another entity.
+// Chapter 65: Scene Runtime — a function for removed components.

 #pragma once

...
 		void (*Remove)(entt::registry& registry, entt::entity entity) = nullptr;
 		// The registries can be the same one, or those of two scenes
 		void (*Copy)(const entt::registry& from, entt::entity source, entt::registry& to, entt::entity target) = nullptr;
+		void (*ConnectHook)(entt::registry& registry) = nullptr;  // Only with OnRemoved() (Chapter 65)
 	};

 	/**
...
 			return *this;
 		}

+		// A function that EnTT calls before a component of this type goes, also with its whole entity (Chapter 65)
+		template <void (*Function)(entt::registry&, entt::entity)>
+		ComponentBuilder& OnRemoved()
+		{
+			m_Type.ConnectHook = [](entt::registry& registry)
+			{
+				registry.on_destroy<Component>().template connect<Function>();
+			};
+			return *this;
+		}
+
 		ComponentBuilder& NotInInspector() { m_Type.InInspector = false; return *this; }
 		ComponentBuilder& NotRemovable() { m_Type.Removable = false; return *this; }
 		ComponentBuilder& NotSaved() { m_Type.Saved = false; return *this; }
...

 		static const std::deque<ComponentType>& GetAll();

+		/**
+		 * Connect the functions of OnRemoved() to a scene (Chapter 65). The engine does it for the active scene.
+		 * A second call changes nothing.
+		 */
+		static void ConnectHooks(entt::registry& registry);
+
 		/** nullptr if there is no type with this name. */
 		static const ComponentType* Find(const std::string& name);

```

The function is a *template parameter*, not a normal one. EnTT wants it like this, and it helps us too. The lambda needs to remember nothing, so it can be a plain function pointer, as `Remove` and `Copy` are.

`template` in the middle of `.template connect<Function>()` looks strange. `Component` is not known yet when the compiler reads this line, so it cannot know that `connect` is a template. Without the word, it would read `<` as "less than".

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 		return nullptr;
 	}

+	void ComponentRegistry::ConnectHooks(entt::registry& registry)
+	{
+		for (const ComponentType& type : GetAll())
+		{
+			if (type.ConnectHook) type.ConnectHook(registry);
+		}
+	}
+
 	ComponentType& ComponentRegistry::AddType(ComponentType type)
 	{
 		for (const ComponentType& other : GetAll())
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "OpenGL/ErrorHandling.h"
 #include "GUI/UIManager.h"
 #include "Core/Assets.h"
+#include "Core/ComponentRegistry.h"
 #include "Core/Input.h"
 #include "Core/Paths.h"
 #include "Events/ApplicationEvent.h"
...
 			// Application initialization
 			app->OnCreate();
 			appCreated = true;
+			ComponentRegistry::ConnectHooks(m_SceneRuntime.GetScene().GetRegistry());  // OnCreate() has registered its components

 			// The window can have another size than the application asked for, because of the settings
 			// file or a scaled display. So tell the real size once (Chapter 55b)
```

**Why here?** Before `OnCreate()`, nobody has registered `Hover`. And once is enough: the scene is always the same object, and the connections survive when it is cleared.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// Scene
 		// =========================================================================
 		RegisterComponents();
-		m_Scene.GetRegistry().on_destroy<Hover>().connect<&Sandbox::OnHoverRemoved>();
 		AddSystems();

 		// Everything else that is in the scene is in this file (Chapter 59)
...
 			.Field("Height", &Hover::Height, { 0.0f, 2.0f })
 			.Field("Speed", &Hover::Speed, { 0.0f, 5.0f })
 			.Hidden("Time", &Hover::Time)
-			.Hidden("Offset", &Hover::Offset);  // Is already in the Transform, so both belong together
+			.Hidden("Offset", &Hover::Offset)  // Is already in the Transform, so both belong together
+			.OnRemoved<&Sandbox::OnHoverRemoved>();  // Chapter 65
 		ComponentRegistry::Register<Blink>("Blink")
 			.Field("Interval", &Blink::Interval, { 0.5f, 5.0f })  // Faster flashing can be harmful
 			.Hidden("Time", &Blink::Time);
```

---

## Step 6: Another Scene

### The first scene

Which scene comes first? This is not a question for the C++ code. It is a property of the project, like its name and its folder of assets, so it belongs into the same file (**Chapter 55**):

**Update `Sandbox/Sandbox.vizproject`:**

```diff
 {
   "name": "Sandbox",
-  "assets": "assets"
+  "assets": "assets",
+  "startScene": "assets/scenes/sandbox.scene"
 }
```

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Paths.h
 // Chapter 55: Projects and Paths — finds the files of the engine, the project and the user.
 // Chapter 56: Asset Manager — Clean added.
+// Chapter 65: Scene Runtime — GetStartScene added.

 #pragma once

...

 		static const std::string& GetProjectName() { return s_ProjectName; }

+		/** The first scene of the project, such as "assets/scenes/sandbox.scene". Can be empty (Chapter 65). */
+		static const std::string& GetStartScene() { return s_StartScene; }
+
 		/**
 		 * Text for the log and for libraries. On Windows, path.string() loses some characters.
 		 */
...
 		static std::filesystem::path s_Resources;
 		static std::filesystem::path s_Assets;
 		static std::string s_ProjectName;
+		static std::string s_StartScene;
 		static std::string s_ProgramName;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 	fs::path Paths::s_Resources;
 	fs::path Paths::s_Assets;
 	std::string Paths::s_ProjectName;
+	std::string Paths::s_StartScene;
 	std::string Paths::s_ProgramName;

 	// JSON files and our source code are UTF-8. A path made from a std::string is not, on Windows
...
 		if (!fs::is_directory(s_Resources / "shaders", ignored))
 			return "No shaders of the engine in " + ToUtf8(s_Resources);

-		// The project file: its name and its assets
+		// The project file: its name, its assets and its first scene
 		json project;
 		error = ReadObject(projectFile, project);
 		if (!error.empty())
...
 			return "\"" + name + "\" cannot be the name of a project, see " + ToUtf8(projectFile);
 		s_ProjectName = name;
 		s_Assets = projectFile.parent_path() / FromUtf8(ReadText(project, "assets"));
+		s_StartScene = ReadText(project, "startScene");  // Chapter 65

 		return "";
 	}
```

If there is no `"startScene"`, `ReadText()` returns an empty text, and the program starts with an empty scene. So an older project still works.

### What the application adds

Some things are in no file, such as the instanced cubes and the small lights. The Sandbox makes them after loading, in `CreateGenerated()`. Now the engine loads, so it has to say when it is done:

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 // VizEngine/src/VizEngine/Application.h
 // Chapter 63: Time — OnUpdate() gets game time.
 // Chapter 63b: Fixed Time Step — OnFixedUpdate added.
+// Chapter 65: Scene Runtime — OnSceneLoaded added.

 #pragma once

...
 	// Forward declarations
 	struct EngineConfig;
 	class Event;
+	class Scene;

 	/**
 	 * Base class for game applications.
...
 		 */
 		virtual void OnCreate() {}

+		/**
+		 * Called when the engine has loaded a scene file: at the start, if the project file names a scene,
+		 * and after each SceneRuntime::SwitchScene() that worked (Chapter 65).
+		 * Use for entities that are not in the file. What OnCreate() adds to the scene is deleted by the loading.
+		 */
+		virtual void OnSceneLoaded(Scene& scene) { (void)scene; }
+
 		/**
 		 * Called for each fixed step, before OnUpdate(). In one frame, this can be never or several times.
 		 * Use for what adds up small changes, such as speed and gravity (Chapter 63b).
```

### Pink cubes

One part of `CreateGenerated()` is useful for every program: the pink cube where the file of a prefab is missing. In **Chapter 60**, it stayed in the Sandbox, because it needs a mesh, a mesh needs OpenGL, and our tests load scenes without OpenGL. That is still true. So `LoadScene()` does not make the cubes. It becomes a function of its own, and the engine calls it, because the engine has a window:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Prefab.h
 // Chapter 60: Prefabs — a branch of a scene as a file, and copies that stay linked to it.
 // Chapter 60b: Editing Prefabs — copies follow their file, changes go back into it, and a prefab can contain others.
+// Chapter 65: Scene Runtime — ShowMissingPrefabs added.

 #pragma once

...
 	/** True for the root of a copy whose file is missing. There is nothing below it, and the scene cannot be saved. */
 	VizEngine_API bool IsPrefabMissing(const Scene& scene, entt::entity entity);

+	/** Put a pink cube at each copy whose file is missing. The engine calls it after loading (Chapter 65). */
+	VizEngine_API void ShowMissingPrefabs(Scene& scene);
+
 	/** True if the material has no file of its own and all copies of this prefab share it. */
 	VizEngine_API bool IsPrefabMaterial(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material);
 }
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff
 		return copy && copy->Source->IsMissing;
 	}

+	void ShowMissingPrefabs(Scene& scene)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		std::vector<entt::entity> missing;
+		for (entt::entity copy : registry.view<PrefabCopy>())
+		{
+			if (IsPrefabMissing(scene, copy)) missing.push_back(copy);
+		}
+		for (entt::entity copy : missing)
+		{
+			const entt::entity cube = scene.Add(Assets::GetMesh("builtin/cube"), "Missing");
+			registry.get<MeshRenderer>(cube).Surface->BaseColor = glm::vec4(1.0f, 0.0f, 1.0f, 1.0f);
+			registry.emplace<Transient>(cube);
+			scene.SetParent(cube, copy, false);
+		}
+	}
+
 	bool IsPrefabMaterial(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material)
 	{
 		if (!Assets::FindID(material).empty()) return false;
```

### The switch

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff

 		void RememberWindowSize();

+		// Loads the scene that somebody has asked for (Chapter 65)
+		bool SwitchScene();
+
 		// Settings (Chapter 55b)
 		Settings m_Settings;
 		Settings m_DefaultSettings;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Core/ComponentRegistry.h"
 #include "Core/Input.h"
 #include "Core/Paths.h"
+#include "Core/Prefab.h"
 #include "Events/ApplicationEvent.h"
 #include "Renderer/DebugDraw.h"
 #include "Renderer/MaterialFactory.h"
...
 		try
 		{
 			// Application initialization
+			m_SceneRuntime.SwitchScene(Paths::GetStartScene());  // Before OnCreate(), which can ask for another one (Chapter 65)
 			app->OnCreate();
 			appCreated = true;
 			ComponentRegistry::ConnectHooks(m_SceneRuntime.GetScene().GetRegistry());  // OnCreate() has registered its components
...
 			// Main game loop
 			while (m_Running && !m_Window->WindowShouldClose())
 			{
+				// Nobody is in a loop over the entities now. The time for loading is no time of the game (Chapter 65)
+				if (SwitchScene())
+					prevTime = glfwGetTime();
+
 				// Delta time calculation
 				double currentTime = glfwGetTime();
 				m_DeltaTime = static_cast<float>(currentTime - prevTime);
...
 		return success;
 	}

+	bool Engine::SwitchScene()
+	{
+		if (!m_SceneRuntime.LoadWantedScene()) return false;
+
+		// Both lists. In a pause, the lines of the last fixed step would stay in the new scene
+		DebugDraw::Clear();
+		DebugDraw::BeginStep();
+		DebugDraw::EndSteps();
+
+		ShowMissingPrefabs(m_SceneRuntime.GetScene());
+		m_App->OnSceneLoaded(m_SceneRuntime.GetScene());
+
+		// After loading, so that what both scenes use stays in memory
+		Assets::RemoveUnused();
+		return true;
+	}
+
 	void Engine::Quit()
 	{
 		m_Running = false;
```

The first scene takes the same way as all others: somebody asks for it, and the loop loads it. The engine asks *before* `OnCreate()`. The last wish counts, so an application can ask for another scene in `OnCreate()`, for example one that the player has saved.

Loading a scene is easy. The rest of these lines is about **what must not come along from the old scene**:

- **The time.** Loading can take a good part of a second. If that counted as game time, the first frame would be as long as the clock allows, 0.1 seconds, with 6 fixed steps in it. A ball would have fallen before you see it for the first time. So we read the clock of the computer again, and the loading never happened.
- **The debug lines.** Lines of a fixed step stay until the next one (**Chapter 63b**). In a pause there is no next one, and the arrows of the old scene would hang in the new one. `BeginStep()` and `EndSteps()` together are a step without lines.
- **The assets.** `RemoveUnused()` (**Chapter 56**) removes what only the old scene has used. It comes *after* loading. The other way round, the duck would be deleted and loaded again, although it is in both scenes.

Two more things are left, and the engine does not know about either of them: the last picture, and the selected object. They follow in the next step. Until then, the program does not work correctly, because the Sandbox still loads the scene too.

---

## Step 7: The Sandbox and Its Scenes

### The last picture

SSR reflects the *last* frame (**Chapter 49**). After a switch, the last frame shows the old scene. So in the first picture of the street at night, the reflections would be those of a sunny day. One frame is short, but it is a flash that you can see. `SSREffect` can forget its picture already. We only have to pass that on:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 61: Draws the debug lines on top of the finished picture.
 // Chapter 62: Leaves out the objects that the camera or the sun does not see.
 // Chapter 63: Gets the time of the game, for everything that moves in a shader.
-// Chapter 65: Can leave out normal maps.
+// Chapter 65: Can leave out normal maps, and forget the last frame.

 #pragma once

...
 		void SetEnableNormalMaps(bool enable) { m_EnableNormalMaps = enable; }
 		bool GetEnableNormalMaps() const { return m_EnableNormalMaps; }

+		// Call it when the picture jumps to something else. Otherwise the next one reflects the old one (Chapter 65)
+		void ForgetLastFrame();
+
 		// In the last frame. The switch alone is not enough, the scene also needs a sky (Chapter 58b)
 		bool IsUsingIBL() const { return m_IsUsingIBL; }

```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 			m_ComparePath->OnDetach();
 	}

+	void SceneRenderer::ForgetLastFrame()
+	{
+		m_SSR->ForgetFrame();
+		if (m_CompareSSR) m_CompareSSR->ForgetFrame();
+	}
+
 	void SceneRenderer::Render(Scene& scene, Camera& camera, Renderer& renderer)
 	{
 		if (!m_HDREnabled || !m_HDRFramebuffer || !m_PBRMaterial)
```

Both sides of a comparison (**Chapter 50**) have an effect of their own. With this, the first frame has no reflections at all, and the second one has the right ones.

### The selected object

`m_SelectedObject` is a handle, and all old handles are invalid after loading. If you load the *same* scene again, the object is still there, with the same ID (**Chapter 59**). So before the switch, we write down the ID, and afterwards we search for it.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	float Velocity = 0.0f;     // Upwards, in meters per second
 };

-static const char* const SceneFile = "assets/scenes/sandbox.scene";
 static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";

 class Sandbox : public VizEngine::Application
...
 	void OnCreate() override
 	{
 		// =========================================================================
-		// Scene
+		// Components and Systems. The engine loads the scene after this (Chapter 65)
 		// =========================================================================
 		RegisterComponents();
 		AddSystems();

-		// Everything else that is in the scene is in this file (Chapter 59)
-		VizEngine::LoadScene(VizEngine::Paths::Resolve(SceneFile), m_Scene);
-		CreateGenerated();
-		if (const auto roots = m_Scene.GetRoots(); !roots.empty())
-			m_SelectedObject = roots.front();
-
 		// =========================================================================
 		// Load Assets
 		// =========================================================================
...
 		m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
 		m_SceneRenderer->SetOutlineColor(m_OutlineColor);
 		m_SceneRenderer->SetOutlineScale(m_OutlineScale);
-		m_SceneRenderer->SetSelectedObject(m_SelectedObject);
 		m_SceneRenderer->SetInstancedShader(m_InstancedShader);
 		m_SceneRenderer->SetCPUTimer(&VizEngine::Engine::Get().GetCPUTimer());  // Chapter 62

...
 		VP_INFO("Scene Renderer initialized: {}", m_SceneRenderer->GetRenderPathName());
 	}

+	// What is not in the file, and what still knows the old scene (Chapter 65)
+	void OnSceneLoaded(VizEngine::Scene&) override
+	{
+		CreateGenerated();
+		m_SceneRenderer->ForgetLastFrame();
+
+		// The old handles are invalid, but in the same scene the ID is the same
+		m_SelectedObject = m_Scene.Find(m_SelectedID);
+		if (const auto roots = m_Scene.GetRoots(); m_SelectedObject == entt::null && !roots.empty())
+			m_SelectedObject = roots.front();
+	}
+
 	void OnUpdate(float) override
 	{
 		// For the experiment in the section Time (Chapter 63b)
```

`OnCreate()` has lost its scene completely. It registers components, adds systems, and creates the renderer. At this point, the scene is still empty. Whatever `OnCreate()` put into it would be deleted by the loading.

If the ID is not in the new scene, `Find()` returns `null`, and the first object of the scene is selected. At the start, `m_SelectedID` is empty, so this is also what happens then.

The pink cubes leave, and the ID gets its member:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		SetupInstancingDemo();
 		UpdateSmallLights();
 		UpdateGrid();
-
-		// A pink cube shows where the file of a prefab is missing (Chapter 60)
-		std::vector<entt::entity> missing;
-		for (entt::entity copy : m_Scene.GetRegistry().view<VizEngine::PrefabCopy>())
-		{
-			if (VizEngine::IsPrefabMissing(m_Scene, copy)) missing.push_back(copy);
-		}
-		for (entt::entity copy : missing)
-		{
-			const entt::entity cube = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Missing");
-			m_Scene.GetRegistry().get<VizEngine::MeshRenderer>(cube).Surface->BaseColor = glm::vec4(1.0f, 0.0f, 1.0f, 1.0f);
-			m_Scene.GetRegistry().emplace<VizEngine::Transient>(cube);
-			m_Scene.SetParent(cube, copy, false);
-		}
 	}

 	// Two balls that fall from the same height, for the comparison (Chapter 63b)
...
 	bool m_ShowSpeed = false;

 	entt::entity m_SelectedObject = entt::null;
+	VizEngine::UUID m_SelectedID;  // Before another scene is loaded (Chapter 65)
 	std::string m_PrefabPath = "assets/prefabs/lamp.prefab";  // Chapter 60
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique

```

### A list of scenes

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
 	}

-	// The scene as a file (Chapter 59)
+	// The scenes of the project as files (Chapters 59, 65)
 	void DrawScene(VizEngine::UIManager& uiManager)
 	{
-		uiManager.Text("%s", SceneFile);
+		const std::string current = GetRuntime().GetScenePath();
+		if (!current.empty() && uiManager.Button("Save Scene"))
+			VizEngine::SaveScene(VizEngine::Paths::Resolve(current), m_Scene);

-		const std::filesystem::path file = VizEngine::Paths::Resolve(SceneFile);
-		if (uiManager.Button("Save Scene"))
-			VizEngine::SaveScene(file, m_Scene);
-		uiManager.SameLine();
-		if (uiManager.Button("Load Scene"))
+		uiManager.Text("Click to load. Unsaved changes are lost");
+		std::error_code ignored;  // Without the folder, the list is empty
+		for (const auto& file : std::filesystem::directory_iterator(VizEngine::Paths::Resolve("assets/scenes"), ignored))
 		{
-			// The handle will be invalid, but the ID stays
-			const VizEngine::UUID selected = m_Scene.GetRegistry().valid(m_SelectedObject) ? m_Scene.GetID(m_SelectedObject) : VizEngine::UUID();
-			if (VizEngine::LoadScene(file, m_Scene))
-				CreateGenerated();
-			m_SelectedObject = m_Scene.Find(selected);
+			const std::string path = "assets/scenes/" + VizEngine::Paths::ToUtf8(file.path().filename());
+			if (!path.ends_with(".scene") || !uiManager.Selectable(path.c_str(), path == current)) continue;
+
+			m_SelectedID = m_Scene.GetRegistry().valid(m_SelectedObject) ? m_Scene.GetID(m_SelectedObject) : VizEngine::UUID();
+			GetRuntime().SwitchScene(path);
 		}
 	}

```

**Save Scene** writes into the file that the scene came from. `GetScenePath()` changes only after a scene was really loaded, so you can never write one scene into the file of another one.

There is no button for loading any more. A click on a file loads it, and a click on the current one loads that again. Note that this click happens in `OnImGuiRender()`, in the middle of a frame, and we do not have to think about that.

`directory_iterator` throws an exception if the folder does not exist, unless you give it a place for the error. Then the list is empty.

---

## Step 8: A Street at Night

A list with one entry is not much of a list. The second scene is a street with ten lamps, a small duck, and a sky full of stars. The houses are the prefabs from **Chapter 60**, with one more for the two ends of the street. Download our files:

```bash
# Windows
curl.exe -L -o "Sandbox/assets/scenes/street.scene" "https://github.com/altpsyche/vis-psyche/raw/e7f34c62521682c340d0c1e08520c94f514a50fb/VizEngine/assets/scenes/street.scene"
curl.exe -L -o "Sandbox/assets/prefabs/#1.prefab" "https://github.com/altpsyche/vis-psyche/raw/e7f34c62521682c340d0c1e08520c94f514a50fb/VizEngine/assets/prefabs/{street_lamp,house_low,pavement}.prefab"
curl.exe -L -o "Sandbox/assets/materials/#1.material" "https://github.com/altpsyche/vis-psyche/raw/e7f34c62521682c340d0c1e08520c94f514a50fb/VizEngine/assets/materials/{cobblestones,pavement,curb,plaster_grey}.material"

# Linux
curl -L -o "Sandbox/assets/scenes/street.scene" "https://github.com/altpsyche/vis-psyche/raw/e7f34c62521682c340d0c1e08520c94f514a50fb/VizEngine/assets/scenes/street.scene"
curl -L -o "Sandbox/assets/prefabs/#1.prefab" "https://github.com/altpsyche/vis-psyche/raw/e7f34c62521682c340d0c1e08520c94f514a50fb/VizEngine/assets/prefabs/{street_lamp,house_low,pavement}.prefab"
curl -L -o "Sandbox/assets/materials/#1.material" "https://github.com/altpsyche/vis-psyche/raw/e7f34c62521682c340d0c1e08520c94f514a50fb/VizEngine/assets/materials/{cobblestones,pavement,curb,plaster_grey}.material"
```

The surfaces, the lamps and the gray boxes at the walls are from Poly Haven again. Download these four as in **Chapter 56b**, with **1K** and **glTF**, and unpack each one into a folder with its name in `Sandbox/assets/polyhaven/`. Without them, the street works too, with pink in their place.

- [cobblestone_floor_04](https://polyhaven.com/a/cobblestone_floor_04)
- [concrete_pavement](https://polyhaven.com/a/concrete_pavement)
- [street_lamp_01](https://polyhaven.com/a/street_lamp_01)
- [utility_box_01](https://polyhaven.com/a/utility_box_01)

Why a second prefab for a lamp? The one from **Chapter 60** turns, and its light hovers around it. A copy can have its own values only at its root, so in the street we cannot switch the hovering off. A lamp that stands still is another lamp.

Open the file, and look at how short it is for ten lamps. Each copy is a link, a name and a position. The hour, the stars, the exposure and the camera are in the file too. That is the reward for **Chapter 58b** and **Chapter 59**: a scene brings its own look, and no line of C++ knows that it is night.

---

## Step 9: Tests

`SceneRuntime` calls no OpenGL function, so we can test it without a window:

```bash
# Windows
curl.exe -L -o Tests\src\SceneRuntimeTests.cpp https://github.com/altpsyche/vis-psyche/raw/ce1446a3f4102f3cbfd9ff607ecee39e73de6620/Tests/src/SceneRuntimeTests.cpp

# Linux
curl -L -o Tests/src/SceneRuntimeTests.cpp https://github.com/altpsyche/vis-psyche/raw/ce1446a3f4102f3cbfd9ff607ecee39e73de6620/Tests/src/SceneRuntimeTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/GameClockTests.cpp
     src/FixedStepTests.cpp
     src/InputActionsTests.cpp
+    src/SceneRuntimeTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

The project file has a new entry, so its tests get two new checks:

**Update `Tests/src/PathsTests.cpp`:**

```diff
 	REQUIRE(folder.Init() == "");

 	CHECK(Paths::GetProjectName() == "VizPsyche Tests");
+	CHECK(Paths::GetStartScene() == "");  // Not every project has one (Chapter 65)
 	CHECK(Paths::Resolve("resources/shaders/ssr.shader") == folder.Root / "engine/shaders/ssr.shader");
 	CHECK(Paths::Resolve("assets/Duck.glb") == folder.Root / "game/art/Duck.glb");
 	CHECK(Paths::Resolve("./assets//Duck.glb") == folder.Root / "game/art/Duck.glb");
...

 	CHECK(folder.Init() != "");
 }
+
+TEST_CASE("The project file can name the first scene")  // Chapter 65
+{
+	TestFolder folder;
+	folder.Write("game/Game.vizproject", R"({ "name": "VizPsyche Tests", "assets": "art", "startScene": "assets/scenes/first.scene" })");
+	REQUIRE(folder.Init() == "");
+	CHECK(Paths::GetStartScene() == "assets/scenes/first.scene");
+}
```

This is the door from the beginning of the chapter, as a test:

```cpp
	Runtime.AddSystem("Door", Phase::Update, [this](Scene& scene, float)
	{
		for (auto [entity, name] : scene.GetRegistry().view<Name>().each())
		{
			Runtime.SwitchScene(GetPath("Night"));
			CHECK(name.Value == "Day");
		}
	});
	Runtime.Update(0.1f, 1.0f);
	CHECK(GetContent() == "Day");

	REQUIRE(Runtime.LoadWantedScene());
	CHECK(GetContent() == "Night");
```

After the call of `SwitchScene()`, the loop goes on, and `name` is still there.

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

1. **The start.** The program looks as before.
2. **Another scene.** Open **Scene**, and click on `street.scene`. Then go back.

   | `sandbox.scene` | `street.scene` |
   |---|---|
   | ![The first scene in daylight](../images/65-sandbox.png) | ![The street at night. Warm lamps on both sides light the cobblestones and the houses, and a small duck sits on a gray box](../images/65-street.png) |

3. **The assets.** Switch ten times, and look at the list of assets after each switch to the street. It always has the same length.
4. **Same scene, same object.** Select the duck, and click on the current scene. The duck is still selected.
5. **Stop.** Clear **Run the Game** in the section **Systems**. Everything stands still, and you can still fly. Now press **F8** too, and look at the stars in the street: only the pause stops their twinkling.
6. **Normal maps.** Switch them off in **Scene Controls**. **Save Scene** still works. Load the scene again: the maps are still off, because the switch belongs to the renderer now.
7. **A broken scene.** Write a letter in front of the first `{` in `street.scene`, and click on it. The old scene stays, and there is an error in the log. Take the letter away again.
8. **A missing prefab.** Close the program, rename `lamp.prefab`, and start again. The pink cubes are there, although the Sandbox no longer has a line about them. Give the file its name back.

![A pink cube next to the bottle, in the place of the lamp](../images/65-missing-prefab.png)

In this picture, we have moved the lamp to the side after loading. In your program, the cube is partly hidden by the gold sphere.

### What does it cost?

Almost nothing. In the Sandbox, each system takes less than 0.01 milliseconds, and calling it through a `std::function` disappears in that.

---

## Limits of the Method

- **The window stands still while a scene is loading.** The engine loads everything at once, on the main thread.
- **One scene at a time.** Nothing survives a switch: no player who walks through a door with a full bag. The game has to keep such things outside of the scene.
- **No way back after a stop.** Systems stop, and what they have done stays. To get the scene as it was at the start, you have to load it again.
- **Unsaved changes are lost**, also those of a material that only the old scene uses. Nobody asks you first.
- **A system cannot add another system.** The list would change while the engine goes through it.
- **The order inside a phase is the order of the calls.** With twenty systems from different places in the code, that will be hard to see.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Objects from `OnCreate()` are gone | The engine loads the first scene after it | Create them in `OnSceneLoaded()` |
| An object is always one frame behind | A system in `LateUpdate` moves it | Move it in `Update` |
| The camera is dead while the game is stopped | Its system has no `RunWhenStopped` | Add it |
| A system never runs, and the log has an error at the start | There is another one with the same name | Choose another name |
| After a switch, objects have already moved in the first picture | The loading time counts as game time | Read `prevTime` again after loading |
| A crash at the end of the program | A system with `this` is alive longer than the application | `m_SceneRuntime.Clear()` before `app.reset()` |
| Reflections of the old scene, for one frame | SSR reflects the last picture | `ForgetLastFrame()` in `OnSceneLoaded()` |
| A crash after a switch, in your own code | It uses a handle from the old scene | Ask `valid()`, or keep the ID and use `Find()` |
| An object stays at the wrong height after **Remove** on `Hover` | `OnRemoved()` is missing, or the type is registered after `OnCreate()` | Register it in `OnCreate()` |

---

## Milestone

**Chapter 65 Complete — Scene Runtime**

At this point, your engine has:

**An owner for the scene.** A new program needs no code for prefabs, world transforms or smooth motion.

**Systems with names**, in three phases, which you can see, measure and switch off.

**A stop** that leaves the tools alone.

**Scenes that you can switch** at any moment, from any place in the code.

---

## Exercises

1. **Something survives.** Count how often the player has changed the scene, and show the number. The count must not be in a scene, because that one goes. *Check:* switch five times, also to a file that does not exist (call `SwitchScene()` for that one). Which of the two should count?
2. **An order with reasons.** Let `AddSystem()` take the name of a system that must run before this one, and report an error if that system is missing or comes later. *Check:* swap two calls of `AddSystem()` on purpose. The log must name both systems.

---

## What's Next

The Sandbox still creates the renderer, tells it the size of the window, and calls it in each frame. It even has to remember that SSR must forget its last picture. The scene has a camera, a sky and a look, so the engine knows everything that it needs to draw.

**Chapter 65b: The Engine Draws** moves this part too. After that, a program without a single line about rendering shows its first scene.

> **Next:** [Chapter 65b: The Engine Draws](65b_TheEngineDraws.md)

> **Previous:** [Chapter 64: Input Actions](64_InputActions.md)

> **Index:** [Table of Contents](INDEX.md)
