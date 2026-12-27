\newpage

# Chapter 58d: Day and Night

The sky follows the sun, but somebody still has to drag the sun. In this chapter, the hour of the day moves it. The night gets stars, a moon, and moonlight with shadows.

---

## Introduction

Start the Sandbox, open **Lighting** and drag the sun from noon to sunset. You need two or three numbers at once, and the way that the sun takes is a different one each time. Then drag it below the horizon. The night is a dark blue surface, and almost nothing lights the objects.

A game wants to say "it is half past five", and later "make a day take twenty minutes". Everything else should follow.

**This chapter's solution**: the component `Atmosphere` gets the hour, and the renderer finds out where the sun is:

```cpp
auto& atmosphere = registry.emplace<VizEngine::Atmosphere>(computed);
atmosphere.UseTime = true;
atmosphere.Hour = 17.5f;
atmosphere.DayMinutes = 20.0f;
```

The idea to keep from this chapter: **a day is one number. The direction of the sun, its color, the light of the sky, the stars and the moon all follow from it.**

| 7:00 | 12:00 |
|---|---|
| ![Morning: long shadows under a pale blue sky, the sun is behind the camera](../images/58d-morning.png) | ![Noon: a bright blue sky and short shadows](../images/58d-noon.png) |
| **17:30** | **5:00** |
| ![Evening: a warm yellow horizon with the low sun above the sea](../images/58d-sunset.png) | ![Night: a dark blue sky with stars, a full moon, and its reflection on the sea](../images/58d-night.png) |

---

## What We're Building

| Class / File | Description |
|---|---|
| **Atmosphere** update | Hour, length of a day, path of the sun, stars and moon. |
| **SkyAtmosphere** update | `GetSunDirection()`, `AdvanceTime()` and `GetMoonlight()`. Spreads its work over several frames. |
| **atmosphere_screen.shader** update | Draws the stars and the moon. |
| **SceneRenderer** update | Takes the direction from the hour, and changes from sunlight to moonlight. |
| **SandboxApp.cpp** update | Lets the time run, and shows the hour in **Lighting**. |
| **SkyAtmosphereTests.cpp** update | Three tests for the hour and the moonlight. |

There are no new files.

---

## Background

### The path of the sun

Seen from the ground, the sun moves on a circle, once in 24 hours. We only need to know how this circle lies in the world.

Two directions are enough for that. One is where the sun rises, the other is where it stands at noon. They are at a right angle. With the angle *a*, which grows by 15 degrees per hour and is 0 at 6:00:

$$\text{sun} = \cos(a) \cdot \text{east} + \sin(a) \cdot \text{noon}$$

At 6:00 the sine is 0, and the sun is in the east. At 12:00 the cosine is 0, and it is at its highest point. At 18:00 it is opposite to the east, and at midnight it is below us, opposite to noon.

This is simpler than the Earth. There, the circle also moves up and down with the seasons, so days in summer are longer than nights. Ours always rises at 6 and sets at 18. In return, two numbers describe it: how high the sun gets, and where north is. With the second one, you can let the sun set exactly where your level looks best.

### The moon is opposite the sun

A real moon goes its own way, and is often visible by day. Ours is always opposite the sun. It rises when the sun sets, which is what a real full moon does.

That is a decision for the renderer, not for the sky. We have one directional light with one shadow map. If sun and moon are never up at the same time, they can share it.

Then the **phase** of the moon is a lie. A moon opposite the sun is always full. We draw a half moon or a crescent anyway if you want one, because it looks good.

### A night that you can play in

Sunlight is about 400000 times brighter than the light of a full moon. Our eyes adapt to that over many minutes. In **Chapter 58c** we decided to keep one exposure for the whole day, and gave the night a color of its own instead. Stars, moon and moonlight follow the same rule. Their brightness is what looks right next to a sun of 4, and not what a scientist would measure.

---

## Step 1: The Hour

The new fields come first in the component, because they are the ones that you will use most:

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 56b: Shared Materials — many entities can use one material.
 // Chapter 58b: Environment — the sky, and how the picture is finished.
 // Chapter 58c: Sky and Atmosphere — a computed sky.
+// Chapter 58d: Day and Night — the hour.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 	// Only works next to an Environment, whose own sky is then not used. The default is the sky of the Earth
 	struct Atmosphere
 	{
+		// The hour decides where the sun is, instead of the Direction of the light (Chapter 58d)
+		bool UseTime = false;
+		float Hour = 17.0f;        // The sun rises at 6 and sets at 18
+		float NoonHeight = 50.0f;  // Of the sun, in degrees
+		float North = 0.0f;        // Turns the path of the sun, in degrees. 0: north is -Z
+
 		glm::vec3 SkyColor = glm::vec3(0.175f, 0.41f, 1.0f);  // The color that air scatters
 		float Air = 1.0f;                                     // Amount
 		glm::vec3 HazeColor = glm::vec3(1.0f);
```

`UseTime` is off by default. A scene from the last chapter keeps the sun where somebody put it.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Field("GroundIntensity", &Environment::GroundIntensity, { 0.0f, 1.0f })
 			.Color("Background", &Environment::Background);
 		ComponentRegistry::Register<Atmosphere>("Atmosphere")
+			.Field("UseTime", &Atmosphere::UseTime)
+			.Field("Hour", &Atmosphere::Hour, { 0.0f, 24.0f })
+			.Field("NoonHeight", &Atmosphere::NoonHeight, { 5.0f, 90.0f })
+			.Field("North", &Atmosphere::North, { -180.0f, 180.0f })
 			.Color("SkyColor", &Atmosphere::SkyColor)
 			.Field("Air", &Atmosphere::Air, { 0.0f, 10.0f })
 			.Color("HazeColor", &Atmosphere::HazeColor)
```

The function for the direction belongs to `SkyAtmosphere`. It is static and needs no OpenGL, so we can test it:

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h
 // Chapter 58c: Sky and Atmosphere — a sky that is computed from the direction of the sun.
+// Chapter 58d: Day and Night — the sun follows the hour.

 #pragma once

...
 		SkyAtmosphere();
 		~SkyAtmosphere() = default;

+		/**
+		 * Direction towards the sun at the hour of the component, with a length of 1.
+		 */
+		static glm::vec3 GetSunDirection(const Atmosphere& atmosphere);
+
 		/**
 		 * What is left of sunlight of 1 when it arrives at the ground. Needs no OpenGL.
 		 * @param toSun Direction towards the sun, with a length of 1
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 		a.SunSize = glm::clamp(a.SunSize, 0.1f, 10.0f);
 		a.Brightness = glm::clamp(a.Brightness, 0.0f, 10.0f);
 		a.Sunset = glm::clamp(a.Sunset, 0.0f, 1.0f);
+		a.NoonHeight = glm::clamp(a.NoonHeight, 5.0f, 90.0f);
 		return a;
 	}

...
 		return n;
 	}

+	/**
+	 * The sky as it stands at this hour. First column: towards the sun. Second: where the sun goes.
+	 * Third: the axis around which everything turns.
+	 */
+	static glm::mat3 GetSkyAxes(const Atmosphere& a)
+	{
+		// Without North, the sun rises at +X, and noon is on the side of +Z
+		const float noon = glm::radians(a.NoonHeight);
+		const glm::mat3 turn = glm::mat3(glm::rotate(glm::mat4(1.0f), glm::radians(a.North), glm::vec3(0.0f, 1.0f, 0.0f)));
+		const glm::vec3 toEast = turn * glm::vec3(1.0f, 0.0f, 0.0f);
+		const glm::vec3 toNoon = turn * glm::vec3(0.0f, std::sin(noon), std::cos(noon));
+
+		// A circle through both, with a full turn in 24 hours
+		const float angle = glm::radians((a.Hour - 6.0f) * 15.0f);
+		const glm::vec3 toSun = std::cos(angle) * toEast + std::sin(angle) * toNoon;
+		const glm::vec3 side = std::cos(angle) * toNoon - std::sin(angle) * toEast;
+		return glm::mat3(toSun, side, glm::cross(toSun, side));
+	}
+
 	SkyAtmosphere::SkyAtmosphere()
 	{
 		try
...
 		return isComplete;
 	}

+	glm::vec3 SkyAtmosphere::GetSunDirection(const Atmosphere& atmosphere)
+	{
+		return glm::normalize(GetSkyAxes(Limit(atmosphere))[0]);
+	}
+
 	glm::vec3 SkyAtmosphere::GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun)
 	{
 		const AtmosphereNumbers n = GetNumbers(Limit(atmosphere), toSun);
```

**`GetSkyAxes()`** is the formula from above, with one addition. It returns three directions instead of one. The second is where the sun moves to at this moment. The third is the axis of the circle, around which the whole sky turns. The three are at right angles, so together they are a matrix that turns the sky. The sun needs only the first column. The stars will need all of them.

**`toNoon`** leans from the horizon towards the zenith by `NoonHeight`. Without `North`, noon is on the side of +Z. North is then -Z, which is the usual choice in OpenGL.

Now the renderer uses it:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		// Without a sun it is night, as if the sun were straight below us
 		glm::vec3 toSun(0.0f, -1.0f, 0.0f);
 		glm::vec3 color(0.0f);
+		DirectionalLight light;  // A copy. The light in the scene keeps its values
 		if (m_LightManager->HasDirectionalLight())
 		{
-			DirectionalLight sun = m_LightManager->GetDirectionalLight();
-			if (glm::length(sun.Direction) > 0.0f)
+			light = m_LightManager->GetDirectionalLight();
+			if (atmosphere.UseTime)  // Chapter 58d
+				light.Direction = -SkyAtmosphere::GetSunDirection(atmosphere);
+			if (glm::length(light.Direction) > 0.0f)
 			{
-				toSun = -sun.GetDirection();
-				color = glm::max(sun.Diffuse, 0.0f);
+				toSun = -light.GetDirection();
+				color = glm::max(light.Diffuse, 0.0f);
 			}
-
-			// The scene gets what arrives at the ground. A sun below the horizon needs no shadows either
-			sun.Diffuse = color * SkyAtmosphere::GetSunlight(atmosphere, toSun);
-			if (sun.Diffuse == glm::vec3(0.0f))
-				m_LightManager->ClearDirectionalLight();
-			else
-				m_LightManager->SetDirectionalLight(sun);
 		}

+		// The scene gets what arrives at the ground
+		light.Diffuse = color * SkyAtmosphere::GetSunlight(atmosphere, toSun);
+
+		// No light needs no shadows either
+		if (light.Diffuse == glm::vec3(0.0f))
+			m_LightManager->ClearDirectionalLight();
+		else
+			m_LightManager->SetDirectionalLight(light);
+
 		{
 			// Both sides use this sky, so it counts for both (Chapter 50)
 			GPUTimer::Scope scope(m_Timer.get(), "Atmosphere");
```

**`light` is a copy**, as `sun` was before. The renderer changes the direction only there. The `DirectionalLight` in the scene keeps its own direction, so the dusk photo still has the shadows that fit to it. The copy now lives outside of the `if`, and has a new name, because at the end of the chapter it will not always be the sun.

In the Sandbox, the hour takes over:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
+		// A field that does nothing needs an explanation (Chapter 58d)
+		if (registry.all_of<VizEngine::DirectionalLight>(entity))
+		{
+			for (auto [sky, atmosphere] : registry.view<VizEngine::Atmosphere>(entt::exclude<VizEngine::Inactive>).each())
+				if (atmosphere.UseTime)
+					uiManager.Text("UseTime is on: Hour replaces Direction");
+		}
+
 		// Everything that is registered (Chapter 58)
 		VizEngine::DrawInspector(uiManager, registry, entity);

...
 	{
 		auto& registry = m_Scene.GetRegistry();

+		// The hour of an atmosphere can decide about the direction of the sun (Chapter 58d)
+		float* hour = nullptr;
+		for (auto [entity, atmosphere] : registry.view<VizEngine::Atmosphere>(entt::exclude<VizEngine::Inactive>).each())
+			if (atmosphere.UseTime)
+				hour = &atmosphere.Hour;
+
 		// The renderer reads the lights from the scene every frame, so it is enough to change them here
 		for (auto [entity, sun] : registry.view<VizEngine::DirectionalLight>().each())
 		{
 			uiManager.Text("Directional Light");
-			uiManager.DragFloat3("Direction", &sun.Direction.x, 0.01f, -1.0f, 1.0f);
+			if (hour)
+				uiManager.SliderFloat("Hour", hour, 0.0f, 24.0f);
+			else
+				uiManager.DragFloat3("Direction", &sun.Direction.x, 0.01f, -1.0f, 1.0f);
 			bool sunChanged = uiManager.SliderFloat("Sun Intensity", &m_SunIntensity, 0.0f, 20.0f);
 			sunChanged |= uiManager.ColorEdit3("Dir Color", &m_SunColor.x);
 			if (sunChanged)
...
 		// A sky that follows the sun (Chapter 58c)
 		const entt::entity computed = m_Scene.Create("Environment");
 		registry.emplace<VizEngine::Environment>(computed).IBLIntensity = 1.0f;
-		registry.emplace<VizEngine::Atmosphere>(computed);
+		auto& atmosphere = registry.emplace<VizEngine::Atmosphere>(computed);
+		atmosphere.UseTime = true;  // Shortly before sunset, in front of the camera (Chapter 58d)
+		atmosphere.North = 59.0f;
 		registry.emplace<VizEngine::PostProcessing>(computed).Exposure = 2.0f;

 		const entt::entity dusk = m_Scene.Create("Dusk Environment");
```

**`Direction` disappears** from the **Lighting** panel while the hour decides. A slider that does nothing is worse than none.

**The inspector still shows it.** It draws every registered field and knows nothing about the hour. So if you select the sun, a line above its components says why **Direction** has no effect.

**17:00 with a `North` of 59 degrees** is almost exactly the evening sun that we had before, so the program starts with the same picture.

And the test. Its values are easy to check in your head:

**Update `Tests/src/SkyAtmosphereTests.cpp`:**

```diff
 // Tests/src/SkyAtmosphereTests.cpp
 // Chapter 58c: Sky and Atmosphere — what the air leaves of the sunlight.
+// Chapter 58d: Day and Night — where the sun is.

 #include <doctest.h>

...
 	pink.SunsetColor = glm::vec3(0.0f);
 	CHECK(SunlightAt(2.0f, pink) == SunlightAt(2.0f));
 }
+
+static void CheckDirection(float hour, const glm::vec3& expected, float north = 0.0f)
+{
+	Atmosphere atmosphere;
+	atmosphere.Hour = hour;
+	atmosphere.NoonHeight = 30.0f;
+	atmosphere.North = north;
+	const glm::vec3 toSun = SkyAtmosphere::GetSunDirection(atmosphere);
+	CHECK(glm::length(toSun - expected) < 0.001f);
+}
+
+TEST_CASE("The hour decides where the sun is")
+{
+	const float side = std::cos(glm::radians(30.0f));
+	CheckDirection(6.0f, { 1.0f, 0.0f, 0.0f });
+	CheckDirection(12.0f, { 0.0f, 0.5f, side });
+	CheckDirection(18.0f, { -1.0f, 0.0f, 0.0f });
+	CheckDirection(0.0f, { 0.0f, -0.5f, -side });
+	CheckDirection(24.0f, { 0.0f, -0.5f, -side });
+
+	// North turns counterclockwise, seen from above
+	CheckDirection(6.0f, { 0.0f, 0.0f, -1.0f }, 90.0f);
+	CheckDirection(12.0f, { side, 0.5f, 0.0f }, 90.0f);
+}
```

**Try it.** Open **Lighting** and drag **Hour** from 0 to 24. The sun rises behind the camera, crosses the sky and sets in front of it.

---

## Step 2: Let It Run

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 		// The hour decides where the sun is, instead of the Direction of the light (Chapter 58d)
 		bool UseTime = false;
 		float Hour = 17.0f;        // The sun rises at 6 and sets at 18
+		float DayMinutes = 0.0f;   // How long a day takes. 0: the time stands still
 		float NoonHeight = 50.0f;  // Of the sun, in degrees
 		float North = 0.0f;        // Turns the path of the sun, in degrees. 0: north is -Z

```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 		ComponentRegistry::Register<Atmosphere>("Atmosphere")
 			.Field("UseTime", &Atmosphere::UseTime)
 			.Field("Hour", &Atmosphere::Hour, { 0.0f, 24.0f })
+			.Field("DayMinutes", &Atmosphere::DayMinutes, { 0.0f, 120.0f })
 			.Field("NoonHeight", &Atmosphere::NoonHeight, { 5.0f, 90.0f })
 			.Field("North", &Atmosphere::North, { -180.0f, 180.0f })
 			.Color("SkyColor", &Atmosphere::SkyColor)
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 	class FullscreenQuad;
 	class Mesh;
 	class Renderer;
+	class Scene;
 	class Shader;
 	class Texture;

...
 		SkyAtmosphere();
 		~SkyAtmosphere() = default;

+		/**
+		 * Move the hour of every active Atmosphere that uses the time (Chapter 58d). Call it once per frame.
+		 * @param deltaTime In seconds
+		 */
+		static void AdvanceTime(Scene& scene, float deltaTime);
+
 		/**
 		 * Direction towards the sun at the hour of the component, with a length of 1.
 		 */
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 #include "VizEngine/OpenGL/VertexArray.h"
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Mesh.h"
+#include "VizEngine/Core/Scene.h"
 #include "VizEngine/Log.h"

 #include <glad/glad.h>
...
 		a.SunSize = glm::clamp(a.SunSize, 0.1f, 10.0f);
 		a.Brightness = glm::clamp(a.Brightness, 0.0f, 10.0f);
 		a.Sunset = glm::clamp(a.Sunset, 0.0f, 1.0f);
+		a.DayMinutes = glm::clamp(a.DayMinutes, 0.0f, 120.0f);
 		a.NoonHeight = glm::clamp(a.NoonHeight, 5.0f, 90.0f);
 		return a;
 	}
...
 		return isComplete;
 	}

+	void SkyAtmosphere::AdvanceTime(Scene& scene, float deltaTime)
+	{
+		for (auto [entity, atmosphere] : scene.GetRegistry().view<Atmosphere>(entt::exclude<Inactive>).each())
+		{
+			const float minutes = Limit(atmosphere).DayMinutes;
+			if (atmosphere.UseTime && minutes > 0.0f)
+				atmosphere.Hour = std::fmod(atmosphere.Hour + deltaTime * 24.0f / (minutes * 60.0f), 24.0f);
+		}
+	}
+
 	glm::vec3 SkyAtmosphere::GetSunDirection(const Atmosphere& atmosphere)
 	{
 		return glm::normalize(GetSkyAxes(Limit(atmosphere))[0]);
```

**Why is this not in the renderer?** The renderer draws the scene and does not change it. `AdvanceTime()` changes it. So it is a system, like `UpdateSpin()` in the Sandbox or `UpdateWorldTransforms()` in the engine, and the application decides when it runs.

**`Inactive`** is what `UpdateWorldTransforms()` writes for every entity that is switched off (**Chapter 53**). Time stands still there.

**Why at most 120 minutes?** `Hour` is a `float`. Near 24, the next larger number is about 0.000002 away. In a day of two real hours, one frame at 144 Hz adds 0.000023, and rounding makes the time about 1 % too slow. In a day of 24 real hours, one frame would add less than the smallest possible step, or a wrong amount.

The Sandbox calls it next to its own systems, so **Animation Speed** also counts for the time:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		UpdateSpin(deltaTime * m_AnimationSpeed);      // Animation
 		UpdateHover(deltaTime * m_AnimationSpeed);
 		UpdateBlink(deltaTime * m_AnimationSpeed);
+		VizEngine::SkyAtmosphere::AdvanceTime(m_Scene, deltaTime * m_AnimationSpeed);  // Chapter 58d
 		m_Scene.UpdateWorldTransforms();               // Results, for the camera, the lights and all passes

 		// =========================================================================
```

**Update `Tests/src/SkyAtmosphereTests.cpp`:**

```diff

 #include <doctest.h>

+#include <VizEngine/Core/Scene.h>
 #include <VizEngine/Renderer/SkyAtmosphere.h>
 #include <cmath>

...
 	CheckDirection(6.0f, { 0.0f, 0.0f, -1.0f }, 90.0f);
 	CheckDirection(12.0f, { side, 0.5f, 0.0f }, 90.0f);
 }
+
+TEST_CASE("Time runs only where it should")
+{
+	Scene scene;
+	const entt::entity entity = scene.Create("Environment");
+	auto& atmosphere = scene.GetRegistry().emplace<Atmosphere>(entity);
+	atmosphere.UseTime = true;
+	atmosphere.Hour = 23.0f;
+
+	SkyAtmosphere::AdvanceTime(scene, 10.0f);
+	CHECK(atmosphere.Hour == 23.0f);  // A day of 0 minutes stands still
+
+	atmosphere.DayMinutes = 2.0f;     // 5 seconds per hour
+	SkyAtmosphere::AdvanceTime(scene, 10.0f);
+	CHECK(atmosphere.Hour == doctest::Approx(1.0f));
+
+	atmosphere.UseTime = false;
+	SkyAtmosphere::AdvanceTime(scene, 10.0f);
+	CHECK(atmosphere.Hour == doctest::Approx(1.0f));
+
+	atmosphere.UseTime = true;
+	scene.SetEnabled(entity, false);
+	scene.UpdateWorldTransforms();
+	SkyAtmosphere::AdvanceTime(scene, 10.0f);
+	CHECK(atmosphere.Hour == doctest::Approx(1.0f));
+}
```

**Try it.** Select **Environment** and set **DayMinutes** to 1. A day passes in a minute. Now press F1 and look at **Atmosphere** in the statistics.

---

## Step 3: Not Everything in Every Frame

In the last chapter, the tables were computed only after a change. Now the sun changes in every frame. On our RTX 5080, that costs 1.9 ms per frame. That is a lot for a sky, and it is a fast GPU.

Where does the time go? The table of the visible sky takes well below 0.1 ms. Almost everything else is for the light that the sky throws on the objects: the cubemap, the irradiance map and the map for reflections. Nobody sees whether this light is three frames old.

So we do what other engines do. Unreal Engine spreads this work over nine frames, and Godot has a mode for it. The visible sky is new in every frame. Its light follows, one part per frame:

```mermaid
flowchart LR
    S["Every frame:<br/>table of the sky"] --> A["Frame 1:<br/>cubemap,<br/>sharp reflections"]
    A --> B["Frame 2:<br/>irradiance"]
    B --> C["Frame 3:<br/>rough reflections"]
    C --> A
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 		static glm::vec3 GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun);

 		/**
-		 * Compute everything again, if something has changed since the last call.
+		 * Bring the sky up to date. While the sun moves slowly, the light of the sky follows
+		 * over the next frames. After any other change, everything is new at once.
 		 * @param toSun Direction towards the sun, with a length of 1
 		 * @param sunColor Light of the sun above the air
 		 */
...
 	private:
 		bool CreateTextures();

+		// The light of the sky is computed in this many parts (Chapter 58d)
+		static constexpr int s_LightParts = 3;
+		void UpdateLight(int part);
+
 		// Draw a shader into one mip level of all six faces
 		void DrawFaces(Shader& shader, const Texture& cubemap, int level);

...
 		std::shared_ptr<Mesh> m_Cube;
 		std::shared_ptr<Sky> m_Sky;

-		// What the textures were made from
+		// What the tables were made from, and what Render() draws
 		Atmosphere m_LastAtmosphere;
 		glm::vec3 m_LastToSun = glm::vec3(0.0f);
 		glm::vec3 m_LastSunColor = glm::vec3(0.0f);
 		int m_LastShaderCount = 0;  // 0: never

+		// The light of the sky is from this sun. It can be a few frames older (Chapter 58d)
+		glm::vec3 m_LightToSun = glm::vec3(0.0f);
+		int m_NextPart = 0;
+
 		bool m_IsValid = false;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 	{
 		if (!m_IsValid) return;

-		// Edited shaders change the result too (Chapter 57)
-		if (atmosphere == m_LastAtmosphere && toSun == m_LastToSun && sunColor == m_LastSunColor
-			&& Shader::GetBuildCount() == m_LastShaderCount)
-			return;
+		// The hour changes nothing but the direction of the sun, and that one has a test of its own
+		Atmosphere compare = atmosphere;
+		compare.Hour = m_LastAtmosphere.Hour;
+
+		// Edited shaders change the result too (Chapter 57). The sun may only get 2 degrees ahead of its light
+		const bool isNew = compare != m_LastAtmosphere || sunColor != m_LastSunColor
+			|| Shader::GetBuildCount() != m_LastShaderCount
+			|| glm::dot(toSun, m_LightToSun) < std::cos(glm::radians(2.0f));
+
 		m_LastAtmosphere = atmosphere;
 		m_LastToSun = toSun;
 		m_LastSunColor = sunColor;
 		m_LastShaderCount = Shader::GetBuildCount();

+		if (isNew || (m_NextPart == s_LightParts && toSun != m_LightToSun))
+			m_NextPart = 0;
+		if (m_NextPart == s_LightParts) return;
+
 		const Atmosphere a = Limit(atmosphere);
 		const AtmosphereNumbers n = GetNumbers(a, toSun);
 		auto setAir = [&](Shader& shader)
...
 			glBindTexture(GL_TEXTURE_2D, 0);
 		}

-		m_TransmittanceFramebuffer->Bind();
-		setAir(*m_TransmittanceShader);
-		quad.Render();
+		// The first two tables contain all directions of the sun, so they stay when it moves
+		if (isNew)
+		{
+			m_TransmittanceFramebuffer->Bind();
+			setAir(*m_TransmittanceShader);
+			quad.Render();
+		}
 		m_Transmittance->Bind(0);

-		m_ManyFramebuffer->Bind();
-		setAir(*m_ManyShader);
-		m_ManyShader->SetVec3("u_AtmosphereGround", a.GroundColor);
-		m_ManyShader->SetFloat("u_SunRadius", n.SunRadius);
-		quad.Render();
+		if (isNew)
+		{
+			m_ManyFramebuffer->Bind();
+			setAir(*m_ManyShader);
+			m_ManyShader->SetVec3("u_AtmosphereGround", a.GroundColor);
+			m_ManyShader->SetFloat("u_SunRadius", n.SunRadius);
+			quad.Render();
+		}
 		m_Many->Bind(1);

 		m_SkyFramebuffer->Bind();
...
 		quad.Render();
 		m_SkyTable->Bind(2);

-		// The sky as a cubemap, with smaller and smaller versions of it
-		const Texture& cubemap = *m_Sky->GetCubemap();
 		m_CubemapFramebuffer->Bind();
-		m_CubemapShader->Bind();
-		m_CubemapShader->SetVec3("u_SunDirection", toSun);
-		DrawFaces(*m_CubemapShader, cubemap, 0);
-		cubemap.Bind(0);
-		glGenerateMipmap(GL_TEXTURE_CUBE_MAP);
+		do
+			UpdateLight(m_NextPart++);
+		while (isNew && m_NextPart < s_LightParts);
+
+		m_CubemapFramebuffer->Unbind();
+		renderer.EnableDepthTest();
+		renderer.PopViewport();
+	}
+
+	void SkyAtmosphere::UpdateLight(int part)
+	{
+		const Texture& cubemap = *m_Sky->GetCubemap();

 		// The two maps for image-based lighting (Chapter 38), with fewer samples from smaller versions.
 		// The computed sky has no small bright spots, so this is enough
-		m_IrradianceShader->Bind();
-		m_IrradianceShader->SetFloat("u_SampleDelta", 0.1f);
-		m_IrradianceShader->SetFloat("u_SampleLevel", 2.0f);
-		DrawFaces(*m_IrradianceShader, *m_Sky->GetIrradianceMap(), 0);
-
-		m_PrefilterShader->Bind();
-		m_PrefilterShader->SetInt("u_SampleCount", 128);
-		m_PrefilterShader->SetFloat("u_LevelAtFullRoughness", 4.0f);
-		for (int level = 0; level < s_ReflectionLevels; level++)
+		auto drawReflections = [&](int level)
 		{
+			m_PrefilterShader->Bind();
+			// Without roughness, all samples would read the same point
+			m_PrefilterShader->SetInt("u_SampleCount", level == 0 ? 1 : 128);
+			m_PrefilterShader->SetFloat("u_LevelAtFullRoughness", 4.0f);
 			m_PrefilterShader->SetFloat("u_Roughness", level / static_cast<float>(s_ReflectionLevels - 1));
 			DrawFaces(*m_PrefilterShader, *m_Sky->GetPrefilteredMap(), level);
-		}
+		};

-		m_CubemapFramebuffer->Unbind();
-		renderer.EnableDepthTest();
-		renderer.PopViewport();
+		// The parts have about the same cost. All of them use the cubemap of the first one,
+		// so they belong to the same moment
+		if (part == 0)
+		{
+			// The sky as a cubemap, with smaller and smaller versions of it
+			m_LightToSun = m_LastToSun;
+			m_CubemapShader->Bind();
+			m_CubemapShader->SetVec3("u_SunDirection", m_LightToSun);
+			DrawFaces(*m_CubemapShader, cubemap, 0);
+			cubemap.Bind(0);
+			glGenerateMipmap(GL_TEXTURE_CUBE_MAP);
+			drawReflections(0);
+		}
+		else if (part == 1)
+		{
+			cubemap.Bind(0);
+			m_IrradianceShader->Bind();
+			m_IrradianceShader->SetFloat("u_SampleDelta", 0.1f);
+			m_IrradianceShader->SetFloat("u_SampleLevel", 2.0f);
+			DrawFaces(*m_IrradianceShader, *m_Sky->GetIrradianceMap(), 0);
+		}
+		else
+		{
+			cubemap.Bind(0);
+			for (int level = 1; level < s_ReflectionLevels; level++)
+				drawReflections(level);
+		}
 	}

 	void SkyAtmosphere::DrawFaces(Shader& shader, const Texture& cubemap, int level)
```

`Update()` now has three possible results:

| What has changed? | What it does |
|---|---|
| Any field but the hour, the color of the sun, a shader, or the sun has jumped | Everything at once |
| The sun has moved a little, or a round is not finished | The table of the sky, and one part of the light |
| Nothing | Nothing |

**`compare`** makes the first row possible. `Hour` is a field like the others, so a running clock would look like an edit in every frame, and we would never spread anything.

**The limit of 2 degrees** is for jumps. If you drag **Hour** from noon to midnight, the light must not be wrong for three frames. `m_LightToSun` starts with a length of 0. Its dot product with any direction is 0, which is below the limit, so the very first frame also computes everything.

**When does a round end?** A new one starts only when the last one is finished, and only if the sun is no longer where that round began. So when the time stops, the open round ends, one more follows, and then the light belongs exactly to the final sun. We compared this with a sky that was computed at once. The pictures are equal in every pixel.

**All parts use one cubemap**, the one from part 0. If each part read the current sky, the diffuse light and the reflections would come from different moments.

**Each part binds what it reads.** This is easy to miss. Before, each texture was bound because we had just drawn it. Now other passes have run in between, and texture unit 0 contains whatever they left there. For the same reason, the first two tables are always bound, even if we do not draw them.

**One sample instead of 128** for the sharpest level. The prefilter shader sends its samples in random directions around the reflection, wider for rougher surfaces. Without roughness, all 128 go in the same direction and read the same point. We paid for that since the last chapter. Now a full renewal takes about half of the time.

---

## Step 4: Stars

The stars are only on the screen, like the disk of the sun. In the tables they would be blurred, and their light on the objects is too weak to matter.

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 56b: Shared Materials — many entities can use one material.
 // Chapter 58b: Environment — the sky, and how the picture is finished.
 // Chapter 58c: Sky and Atmosphere — a computed sky.
-// Chapter 58d: Day and Night — the hour.
+// Chapter 58d: Day and Night — the hour, the stars and the moon.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 		float Sunset = 0.0f;
 		glm::vec3 NightColor = glm::vec3(0.004f, 0.008f, 0.022f);

+		// The night (Chapter 58d)
+		float Stars = 0.5f;           // Amount
+		float StarBrightness = 1.0f;
+		float Twinkling = 0.5f;
+
 		bool operator==(const Atmosphere&) const = default;
 	};

```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Field("Brightness", &Atmosphere::Brightness, { 0.0f, 10.0f })
 			.Color("SunsetColor", &Atmosphere::SunsetColor)
 			.Field("Sunset", &Atmosphere::Sunset, { 0.0f, 1.0f })
-			.Color("NightColor", &Atmosphere::NightColor);
+			.Color("NightColor", &Atmosphere::NightColor)
+			.Field("Stars", &Atmosphere::Stars, { 0.0f, 1.0f })
+			.Field("StarBrightness", &Atmosphere::StarBrightness, { 0.0f, 10.0f })
+			.Field("Twinkling", &Atmosphere::Twinkling, { 0.0f, 1.0f });
 		ComponentRegistry::Register<PostProcessing>("PostProcessing")
 			.Field("Exposure", &PostProcessing::Exposure, { 0.1f, 5.0f })
 			// The order of the numbers in tonemapping.shader
```

In `SkyAtmosphere.h`, only comments change:

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h
 // Chapter 58c: Sky and Atmosphere — a sky that is computed from the direction of the sun.
-// Chapter 58d: Day and Night — the sun follows the hour.
+// Chapter 58d: Day and Night — the sun follows the hour, and the night has stars and a moon.

 #pragma once

...
 			Renderer& renderer, FullscreenQuad& quad);

 		/**
-		 * Draw the sky and the disk of the sun where no object is.
+		 * Draw the sky, the sun, the moon and the stars where no object is.
 		 */
 		void Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad);

```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 #include <glad/glad.h>
 #include <gtc/matrix_transform.hpp>
 #include <algorithm>
+#include <chrono>
 #include <cmath>
 #include <exception>

...
 		glm::vec3 SunsetColor;       // With a brightness of 1
 		float Sunset;                // 0 while the sun is high
 		glm::vec3 NightColor;        // Black during the day
+		float Night;                 // For the stars and the moon. 0 until the last sunlight is gone
 	};

 	// Files can contain any number
...
 		a.Sunset = glm::clamp(a.Sunset, 0.0f, 1.0f);
 		a.DayMinutes = glm::clamp(a.DayMinutes, 0.0f, 120.0f);
 		a.NoonHeight = glm::clamp(a.NoonHeight, 5.0f, 90.0f);
+		a.Stars = glm::clamp(a.Stars, 0.0f, 1.0f);
+		a.StarBrightness = glm::clamp(a.StarBrightness, 0.0f, 10.0f);
+		a.Twinkling = glm::clamp(a.Twinkling, 0.0f, 1.0f);
 		return a;
 	}

...
 		n.Sunset = brightness > 0.0f ? a.Sunset * (1.0f - glm::smoothstep(2.0f, 16.0f, height)) : 0.0f;

 		n.NightColor = a.NightColor * (1.0f - glm::smoothstep(-8.0f, 4.0f, height));
+
+		const float sunRadius = 0.5f * a.SunSize;
+		n.Night = 1.0f - glm::smoothstep(-sunRadius - 8.0f, -sunRadius, height);
 		return n;
 	}

...
 		m_ScreenShader->SetVec3("u_SunsetColor", n.SunsetColor);
 		m_ScreenShader->SetFloat("u_Sunset", n.Sunset);

+		// The night (Chapter 58d)
+		const glm::mat3 axes = GetSkyAxes(a);
+		const std::chrono::duration<double> time = std::chrono::steady_clock::now().time_since_epoch();
+		m_ScreenShader->SetFloat("u_Night", n.Night);
+		m_ScreenShader->SetMatrix3fv("u_ToStars", glm::transpose(axes));
+		m_ScreenShader->SetFloat("u_Stars", a.Stars);
+		m_ScreenShader->SetFloat("u_StarBrightness", a.StarBrightness);
+		m_ScreenShader->SetFloat("u_Twinkling", a.Twinkling);
+		m_ScreenShader->SetFloat("u_Time", static_cast<float>(std::fmod(time.count(), 3600.0)));  // A float is not exact for large numbers
+
 		renderer.SetDepthFunc(GL_LEQUAL);  // The largest depth is allowed
 		renderer.SetDepthMask(false);
 		quad.Render();
```

**`Night`** starts at 0 when the last piece of the sun has gone, and reaches 1 when the sun is 8 degrees lower. Why not use the fade of `NightColor`? That one begins while the sun is still 4 degrees high, so there would be stars next to a setting sun.

**`u_ToStars`** is the matrix from Step 1. It is a rotation, so its transpose is its inverse. It turns a direction in the world into a direction in the sky as it stands at this hour. That is all we need to make the stars rise and set.

**`u_Time`** comes from a real clock. If it came from `Hour`, the stars would stop twinkling whenever the time stands still. The remainder of an hour keeps the number small. After weeks of running time, a `float` could no longer count single frames.

Now the shader:

**Update `VizEngine/src/resources/shaders/atmosphere_screen.shader`:**

```diff
 #version 460 core

 // Chapter 58c: the background of the picture, with the disk of the sun
+// Chapter 58d: stars
 layout(location = 0) in vec3 aPos;

 out vec3 v_Direction;
...
 // The real sun is brighter than its light by a factor of about 15000. That is too much for bloom
 const float DISK_BRIGHTNESS = 8.0;

+// Chapter 58d
+uniform float u_Night;           // 0 until the last sunlight is gone
+uniform mat3 u_ToStars;          // The stars turn with the hour
+uniform float u_Stars;
+uniform float u_StarBrightness;
+uniform float u_Twinkling;
+uniform float u_Time;            // In seconds
+
+// ============================================================================
+// Stars: the sky is a cube with 40x40 cells on each side, and each cell has one star or none
+// ============================================================================
+
+// Four random numbers from 0 to 1 that are always the same for the same cell
+vec4 Random(uvec3 cell)
+{
+    uint n = cell.x + cell.y * 40u + cell.z * 1600u;
+    vec4 result;
+    for (int i = 0; i < 4; ++i)
+    {
+        n = n * 747796405u + 2891336453u;
+        uint word = ((n >> ((n >> 28) + 4u)) ^ n) * 277803737u;
+        result[i] = float((word >> 22) ^ word) / 4294967295.0;
+    }
+    return result;
+}
+
+vec3 Stars(vec3 direction, float pixel)
+{
+    // The side of the cube, and where on it. z is the axis that points to this side
+    vec3 size = abs(direction);
+    int z = size.x > size.y && size.x > size.z ? 0 : (size.y > size.z ? 1 : 2);
+    int x = (z + 1) % 3;
+    int y = (z + 2) % 3;
+    uint side = uint(z * 2) + (direction[z] < 0.0 ? 1u : 0u);
+
+    // As angles, or the cells would be small in the corners
+    vec2 position = atan(vec2(direction[x], direction[y]) / size[z]) / (0.25 * PI);
+    vec2 cell = floor((position * 0.5 + 0.5) * 40.0);
+    vec4 random = Random(uvec3(cell, side));
+    vec4 look = Random(uvec3(cell, side + 6u));
+    if (random.x >= u_Stars)
+        return vec3(0.0);
+
+    // Not at the edge of the cell, where the star would be cut
+    vec2 center = tan(((cell + 0.2 + 0.6 * random.yz) / 40.0 * 2.0 - 1.0) * 0.25 * PI);
+    vec3 star;
+    star[x] = center.x;
+    star[y] = center.y;
+    star[z] = sign(direction[z]);
+    star = normalize(star);
+
+    // A smaller star would flicker while it moves from pixel to pixel
+    float radius = max(1.5 * pixel, 0.0006);
+    float shape = 1.0 - smoothstep(0.0, radius, length(direction - star));
+
+    // Few bright ones, many weak ones, from orange to blue
+    float brightness = 0.06 + 0.8 * pow(random.w, 5.0);
+    float twinkle = 1.0 - u_Twinkling * (0.5 + 0.5 * sin(u_Time * (2.0 + 5.0 * look.x) + 2.0 * PI * look.y));
+    return mix(vec3(1.0, 0.75, 0.55), vec3(0.65, 0.8, 1.0), look.z) * brightness * twinkle * shape;
+}
+
 void main()
 {
     vec3 direction = normalize(v_Direction);
...
     float toSun = length(direction - u_SunDirection);  // Almost the angle, as it is small
     float edge = fwidth(toSun);
     float disk = 1.0 - smoothstep(u_SunRadius - edge, u_SunRadius + edge, toSun);
-    vec3 sun = TintSunset(Transmittance(VIEWER, direction.y) * u_SunColor, direction);
+    vec3 sunlight = TintSunset(Transmittance(VIEWER, direction.y) * u_SunColor, direction);
+
+    color += sunlight * DISK_BRIGHTNESS * disk * sky;
+
+    float pixel = length(fwidth(direction));  // Its size as an angle. Not inside of the if (Chapter 58d)
+    if (u_Night > 0.0)
+    {
+        vec3 night = Stars(u_ToStars * direction, pixel) * u_StarBrightness;
+        color += night * Transmittance(VIEWER, direction.y) * u_Night * sky;
+    }

-    FragColor = vec4(color + sun * DISK_BRIGHTNESS * disk * sky, 1.0);
+    FragColor = vec4(color, 1.0);
 }
```

A shader cannot go through a list of 5000 stars for each pixel. So it turns the question around: *which star could be here?* We cut the sky into cells, and each cell has one star or none. A pixel looks only into its own cell.

- **The cells.** A grid of longitude and latitude would crowd at the poles. A cube around us has no poles. `atan()` makes the cells almost equally large. Without it, the ones at the corners of the cube would be much smaller, and full of stars.
- **`Random()`** turns the number of a cell into four values that look random, but are the same in every frame. The first one decides whether there is a star at all, and that is the field `Stars`. This kind of function is called a **hash**. The sample points of the prefilter shader in **Chapter 38** were made in a similar way, by mixing the bits of whole numbers.
- **Not at the edge.** A star in the corner of its cell would be cut, because the pixels on the other side look into another cell. So it stays in the middle 60 %.
- **At least 1.5 pixels.** A real star is a point. If it is smaller than a pixel, it goes on and off while the camera turns. With this size, the brightest star in our test changed by less than 6 % while the camera moved.
- **`pow(random.w, 5.0)`** makes most stars weak and a few bright. With an even distribution, the sky looks like a pattern.
- **`fwidth()` is outside of the `if`.** It compares the pixel with its neighbors. If they have taken another branch, the result is undefined.

`Transmittance()` is Table 1 from the last chapter. It makes stars weak and orange near the horizon, as it does with the sun.

| `Stars` 0 | `Stars` 0.5 |
|---|---|
| ![An even dark blue night sky](../images/58d-stars-off.png) | ![The same sky with many weak and a few bright stars](../images/58d-stars-on.png) |

---

## Step 5: The Moon

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 		float Sunset = 0.0f;
 		glm::vec3 NightColor = glm::vec3(0.004f, 0.008f, 0.022f);

-		// The night (Chapter 58d)
+		// The night (Chapter 58d). The moon is always opposite the sun
 		float Stars = 0.5f;           // Amount
 		float StarBrightness = 1.0f;
 		float Twinkling = 0.5f;
+		glm::vec3 MoonColor = glm::vec3(0.75f, 0.85f, 1.0f);
+		float MoonBrightness = 1.0f;
+		float MoonSize = 0.53f;       // In degrees
+		float MoonPhase = 1.0f;       // How much of it is lit. 1: full moon

 		bool operator==(const Atmosphere&) const = default;
 	};
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Color("NightColor", &Atmosphere::NightColor)
 			.Field("Stars", &Atmosphere::Stars, { 0.0f, 1.0f })
 			.Field("StarBrightness", &Atmosphere::StarBrightness, { 0.0f, 10.0f })
-			.Field("Twinkling", &Atmosphere::Twinkling, { 0.0f, 1.0f });
+			.Field("Twinkling", &Atmosphere::Twinkling, { 0.0f, 1.0f })
+			.Color("MoonColor", &Atmosphere::MoonColor)
+			.Field("MoonBrightness", &Atmosphere::MoonBrightness, { 0.0f, 10.0f })
+			.Field("MoonSize", &Atmosphere::MoonSize, { 0.1f, 20.0f })
+			.Field("MoonPhase", &Atmosphere::MoonPhase, { 0.0f, 1.0f });
 		ComponentRegistry::Register<PostProcessing>("PostProcessing")
 			.Field("Exposure", &PostProcessing::Exposure, { 0.1f, 5.0f })
 			// The order of the numbers in tonemapping.shader
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 	// Files can contain any number
 	static Atmosphere Limit(Atmosphere a)
 	{
-		for (glm::vec3* color : { &a.SkyColor, &a.HazeColor, &a.GroundColor, &a.SunsetColor, &a.NightColor })
+		for (glm::vec3* color : { &a.SkyColor, &a.HazeColor, &a.GroundColor, &a.SunsetColor, &a.NightColor, &a.MoonColor })
 			*color = glm::clamp(*color, 0.0f, 1.0f);
 		a.Air = glm::clamp(a.Air, 0.0f, 10.0f);
 		a.Haze = glm::clamp(a.Haze, 0.0f, 10.0f);
...
 		a.Stars = glm::clamp(a.Stars, 0.0f, 1.0f);
 		a.StarBrightness = glm::clamp(a.StarBrightness, 0.0f, 10.0f);
 		a.Twinkling = glm::clamp(a.Twinkling, 0.0f, 1.0f);
+		a.MoonBrightness = glm::clamp(a.MoonBrightness, 0.0f, 10.0f);
+		a.MoonSize = glm::clamp(a.MoonSize, 0.1f, 20.0f);
+		a.MoonPhase = glm::clamp(a.MoonPhase, 0.0f, 1.0f);
 		return a;
 	}

...

 		// The night (Chapter 58d)
 		const glm::mat3 axes = GetSkyAxes(a);
+		const glm::vec3 right = glm::cross(axes[2], -m_LastToSun);  // No length if both are parallel
 		const std::chrono::duration<double> time = std::chrono::steady_clock::now().time_since_epoch();
 		m_ScreenShader->SetFloat("u_Night", n.Night);
 		m_ScreenShader->SetMatrix3fv("u_ToStars", glm::transpose(axes));
...
 		m_ScreenShader->SetFloat("u_StarBrightness", a.StarBrightness);
 		m_ScreenShader->SetFloat("u_Twinkling", a.Twinkling);
 		m_ScreenShader->SetFloat("u_Time", static_cast<float>(std::fmod(time.count(), 3600.0)));  // A float is not exact for large numbers
+		m_ScreenShader->SetVec3("u_MoonColor", a.MoonColor * a.MoonBrightness);
+		m_ScreenShader->SetFloat("u_MoonRadius", glm::radians(0.5f * a.MoonSize));
+		m_ScreenShader->SetFloat("u_MoonPhase", a.MoonPhase);
+		m_ScreenShader->SetVec3("u_MoonRight", glm::length(right) > 0.001f ? glm::normalize(right) : glm::vec3(1.0f, 0.0f, 0.0f));

 		renderer.SetDepthFunc(GL_LEQUAL);  // The largest depth is allowed
 		renderer.SetDepthMask(false);
```

**`u_MoonRight`** is the side from which the moon gets its light. It is at a right angle to the axis of the sky, so the crescent turns with the stars. If the axis points to the moon, the cross product has no length. `normalize()` would then make NaN, so we take any other direction.

**Update `VizEngine/src/resources/shaders/atmosphere_screen.shader`:**

```diff
 #version 460 core

 // Chapter 58c: the background of the picture, with the disk of the sun
-// Chapter 58d: stars
+// Chapter 58d: stars and the moon
 layout(location = 0) in vec3 aPos;

 out vec3 v_Direction;
...
 uniform float u_StarBrightness;
 uniform float u_Twinkling;
 uniform float u_Time;            // In seconds
+uniform vec3 u_MoonColor;
+uniform float u_MoonRadius;      // As an angle, in radians
+uniform float u_MoonPhase;
+uniform vec3 u_MoonRight;        // The lit side
+
+const float MOON_BRIGHTNESS = 1.0;

 // ============================================================================
 // Stars: the sky is a cube with 40x40 cells on each side, and each cell has one star or none
...
     float pixel = length(fwidth(direction));  // Its size as an angle. Not inside of the if (Chapter 58d)
     if (u_Night > 0.0)
     {
-        vec3 night = Stars(u_ToStars * direction, pixel) * u_StarBrightness;
+        // On the disk, from -1 to 1. The moon is a ball, and the phase turns the light around it
+        vec3 fromMoon = (direction + u_SunDirection) / u_MoonRadius;
+        float fromCenter = length(fromMoon);
+        float moon = 1.0 - smoothstep(1.0 - pixel / u_MoonRadius, 1.0 + pixel / u_MoonRadius, fromCenter);
+        float x = dot(fromMoon, u_MoonRight);
+        float z = sqrt(max(1.0 - fromCenter * fromCenter, 0.0));
+        float toLight = 2.0 * u_MoonPhase - 1.0;
+        float lit = smoothstep(0.0, 0.2, x * sqrt(1.0 - toLight * toLight) + z * toLight);
+
+        // No star is in front of the dark part
+        vec3 stars = Stars(u_ToStars * direction, pixel) * u_StarBrightness;
+        vec3 night = mix(stars, u_MoonColor * MOON_BRIGHTNESS * lit, moon);
         color += night * Transmittance(VIEWER, direction.y) * u_Night * sky;
     }

```

**`fromMoon`** is the way from the center of the moon to this pixel, measured in moon radii. The distance is 1 at the edge.

**The phase.** The moon is a ball, so each point of the disk has a third coordinate, `z`, which points towards us. That gives us the normal of the ball, and with it the simplest lighting there is: a dot product with the direction of the light. For a full moon, the light comes from where we are. For a half moon, it comes from the side. `MoonPhase` is the part of the disk that is lit, so `2 * phase - 1` is the cosine of the angle between the two.

**`mix()` instead of `+`.** The dark part of a crescent still hides the stars behind it.

![A large crescent moon in a sky with stars, and its reflection on the sea](../images/58d-moon.png)

For this picture we set `MoonSize` to 6 and `MoonPhase` to 0.3.

---

## Step 6: Moonlight

Only the light is missing.

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 		float StarBrightness = 1.0f;
 		float Twinkling = 0.5f;
 		glm::vec3 MoonColor = glm::vec3(0.75f, 0.85f, 1.0f);
-		float MoonBrightness = 1.0f;
+		float MoonBrightness = 1.0f;  // Of the moon and its light
 		float MoonSize = 0.53f;       // In degrees
 		float MoonPhase = 1.0f;       // How much of it is lit. 1: full moon

```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 		 */
 		static glm::vec3 GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun);

+		/**
+		 * Light of the moon when it arrives at the ground. Black until the last sunlight is gone (Chapter 58d).
+		 */
+		static glm::vec3 GetMoonlight(const Atmosphere& atmosphere, const glm::vec3& toSun);
+
 		/**
 		 * Bring the sky up to date. While the sun moves slowly, the light of the sky follows
 		 * over the next frames. After any other change, everything is new at once.
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 		return glm::mix(light, n.SunsetColor * brightness, n.Sunset * std::exp(-height / glm::radians(14.0f)));
 	}

+	glm::vec3 SkyAtmosphere::GetMoonlight(const Atmosphere& atmosphere, const glm::vec3& toSun)
+	{
+		// The air does the same to it as to sunlight, but the sunset is only for the sun
+		Atmosphere a = Limit(atmosphere);
+		const float night = GetNumbers(a, toSun).Night;
+		a.SunSize = a.MoonSize;
+		a.Sunset = 0.0f;
+
+		// Much brighter than a real moon next to this sun, because the exposure stays the same at night
+		constexpr float brightness = 0.2f;
+		return a.MoonColor * a.MoonBrightness * a.MoonPhase * brightness * night * GetSunlight(a, -toSun);
+	}
+
 	void SkyAtmosphere::Update(const Atmosphere& atmosphere, const glm::vec3& toSun, const glm::vec3& sunColor,
 		Renderer& renderer, FullscreenQuad& quad)
 	{
```

The moon is a light above the air, like the sun. So `GetSunlight()` can do the work, with the size of the moon and without the sunset color.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 			}
 		}

-		// The scene gets what arrives at the ground
+		// The scene gets what arrives at the ground. After the last sunlight, the moon takes over (Chapter 58d).
+		// It is opposite the sun, so its light travels towards the sun
 		light.Diffuse = color * SkyAtmosphere::GetSunlight(atmosphere, toSun);
+		if (light.Diffuse == glm::vec3(0.0f))
+		{
+			light.Direction = toSun;
+			light.Diffuse = SkyAtmosphere::GetMoonlight(atmosphere, toSun);
+		}

 		// No light needs no shadows either
 		if (light.Diffuse == glm::vec3(0.0f))
```

**The change from sun to moon** happens in one frame. The direction of the light turns around completely, and with it every shadow. Why does nobody see it? The sunlight has faded to exactly 0 at that moment, and `Night` also starts at exactly 0. There is no light, so there is no shadow that could jump.

Everything behind this function is unchanged. The shadow pass, the three render paths and the debug views get a directional light, and do not ask where it comes from.

The test goes through the whole day in steps of 0.1 degrees, with a small and with a very large sun:

**Update `Tests/src/SkyAtmosphereTests.cpp`:**

```diff
 // Tests/src/SkyAtmosphereTests.cpp
 // Chapter 58c: Sky and Atmosphere — what the air leaves of the sunlight.
-// Chapter 58d: Day and Night — where the sun is.
+// Chapter 58d: Day and Night — where the sun is, and when the moon shines.

 #include <doctest.h>

...
 	CheckDirection(12.0f, { side, 0.5f, 0.0f }, 90.0f);
 }

+TEST_CASE("The moon shines only when the sun does not")
+{
+	Atmosphere atmosphere;
+	for (float sunSize : { 0.53f, 10.0f })
+	{
+		atmosphere.SunSize = sunSize;
+		for (float degrees = -90.0f; degrees <= 90.0f; degrees += 0.1f)
+		{
+			const float height = glm::radians(degrees);
+			const glm::vec3 toSun(0.0f, std::sin(height), std::cos(height));
+			// Red, because it is the last color at the horizon
+			const float sun = SkyAtmosphere::GetSunlight(atmosphere, toSun).r;
+			const float moon = SkyAtmosphere::GetMoonlight(atmosphere, toSun).r;
+			CHECK((sun < 0.00001f || moon < 0.00001f));
+		}
+	}
+	CHECK(SkyAtmosphere::GetMoonlight(atmosphere, { 0.0f, -1.0f, 0.0f }).g > 0.05f);
+
+	atmosphere.MoonPhase = 0.0f;
+	CHECK(SkyAtmosphere::GetMoonlight(atmosphere, { 0.0f, -1.0f, 0.0f }) == glm::vec3(0.0f));
+}
+
 TEST_CASE("Time runs only where it should")
 {
 	Scene scene;
```

| Without moonlight | With moonlight |
|---|---|
| ![At midnight, only the lamp lights the objects, and the rest of the terrace is dark](../images/58d-moonlight-off.png) | ![The moon lights the terrace, and the duck, the sphere and the other objects throw shadows](../images/58d-moonlight-on.png) |

Both pictures show midnight. On the left, `MoonBrightness` is 0. On the right, it is 3, so that the shadows are easy to see.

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

1. **Drag the hour.** Open **Lighting** and move **Hour** from 0 to 24. The sun rises at 6 and sets at 18. After that, the stars come out.
2. **Let it run.** Select **Environment** in **Scene Objects** and set **DayMinutes** to 1. Watch the shadows around 18:00. The ones of the sun fade out, and the ones of the moon fade in.
3. **Find the moon.** Set **DayMinutes** to 0 and **Hour** to 5. The moon is where the sun was at 17:00.
4. **Change the path.** **North** turns it. With **NoonHeight** at 5, the sun stays low all day, as in a winter far in the north. With 90, it goes through the zenith.
5. **Your own night.** Try **Stars** at 1, **StarBrightness** at 4, a large **MoonSize**, and other colors for **MoonColor** and **NightColor**.
6. **Without the time.** Clear **UseTime**. **Lighting** shows **Direction** again, and the sun is where it was in the last chapter.

![A purple night sky full of stars with a large pink moon](../images/58d-style.png)

This night has `Stars` 1, `StarBrightness` 4, `MoonSize` 5, a pink `MoonColor` and a purple `NightColor`.

---

## What does it cost?

Measured on an NVIDIA RTX 5080, in the Sandbox:

| What | GPU time |
|---|---|
| **Atmosphere**, the time stands still | 0.004 ms |
| **Atmosphere**, a day of 10 minutes | 0.53 ms |
| **Atmosphere**, everything in every frame | 1.0 ms. It was 1.9 ms before Step 3 |
| **Sky** on the screen at noon, 1920x1080 | 0.02 ms |
| **Sky** on the screen at night, 1920x1080 | 0.04 ms |
| **Sky** on the screen at night, 3840x2160 | 0.17 ms |

For the two night rows, the camera looks up, so that the sky fills most of the picture.

Is the light too old? We stopped a running day in the evening and compared the picture with one that was computed at once. In a day of 10 minutes, no value differed by more than 1 of 255. In a day of 1 minute, less than 0.1 % of the values differed by more than that.

---

## Limits of the Method

- **Days longer than two hours** are not possible, because a `float` is not exact enough. At very high frame rates or a very low **Animation Speed**, shorter days get inexact too. A game with a day in real time would store the time in another way.
- **No seasons and no places.** Every day has 12 hours of light.
- **Sun and moon are never up together**, and the phase does not change by itself. It also cannot say whether the moon is growing or shrinking. The lit side is always the same.
- **The stars are not the real ones.** For constellations, you would need a list or a picture of the sky.
- **Moon and stars are not in reflections.** They are not in the cubemap.
- **Very long shadows** still end at the border of the shadow map, now twice a day. While the time runs, the shadow map turns with the light, so the edges of shadows can tremble a little.
- **The instanced cubes** glow in the night, as before.
- **Twinkling does not stop** when the time does.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| All objects are black for a moment, about once per day | The sky has one value that is not a number, and image-based lighting spreads it. Here, `pow()` got a number slightly below 0, exactly opposite the sun | `max(..., 0.0)` in `TintSunset()`, see **Chapter 58c**. A sun that moves by itself finds every such place sooner or later |
| The sky is black while the time runs, and right when it stands still | A table is not bound when it was not drawn in the same frame | Bind the first two tables outside of the `if` |
| The time runs, and **Atmosphere** still costs as much as before | The whole component is compared, and the hour is a part of it | `compare.Hour` in `Update()` |
| A shadow flashes when the sun sets | The moonlight starts before the sunlight ends | Use `Night`, not the fade of `NightColor` |
| Straight lines in the sky, or stars that are cut in half | Stars are too near to the edge of their cell, or `fwidth()` was used on the cell instead of the direction | Keep them in the middle, and take the size of a pixel from `direction` |
| Stars flicker when the camera turns | They are smaller than a pixel | At least 1.5 pixels |
| A thin ring around a new moon | The lit part starts before the light reaches it | `smoothstep()` starts at 0 |
| Changing **Direction** of the sun has no effect | `UseTime` is on | Clear it, or change **Hour** |

---

## Milestone

**Chapter 58d Complete — Day and Night**

At this point, your engine has:

**An hour** that decides about the sun, and with it about everything in the sky.

**Time that runs**, for a cost of about half a millisecond instead of two.

**A night** with stars, a moon in every phase, and moonlight with shadows. All of it can have the style of your game.

**Three more tests**, for the path of the sun, the time and the moonlight.

---

## Exercises

1. **A moon that changes.** Let **MoonPhase** go from new moon to full moon and back within eight days. You have to notice when a new day begins. *Check:* let the days last a few seconds, and count them. Then drag the hour to 24 while the days run, and hold it there: only one new day may begin. Which hour is better than midnight for changing the moon?
2. **Summer and winter.** Let **NoonHeight** follow the day of the year, high in summer and low in winter. Then look at the length of the day: it is still 12 hours. *Check:* describe what has to change in the path of the sun so that summer days get longer. Implement it if you like to work with angles.

---

## What's Next

Our scene has a camera, lamps, materials, a sky and an hour. All of it is still C++ in `SandboxApp.cpp`. If you move a lamp in the inspector and close the program, the change is lost.

**Chapter 59: Scene Files** saves a whole scene to a file, and loads it again.

> **Next:** [Chapter 59: Scene Files](59_SceneFiles.md)

> **Previous:** [Chapter 58c: Sky and Atmosphere](58c_SkyAndAtmosphere.md)

> **Index:** [Table of Contents](INDEX.md)
