\newpage

# Chapter 58c: Sky and Atmosphere

So far, our sky is a photo. In this chapter we compute it from the direction of the sun. Turn the sun, and the color of the sky, the sunlight and the light from the sky follow. Then we give it colors that no real sky has.

---

## Introduction

Start the Sandbox, open **Lighting** and drag **Direction** of the directional light. The shadows move. The sky does not, because it is a photo from one evening. The highlights in the gold sphere come from a sun that is not where the shadows say it is. And at noon, the scene is still lit by a dusk sky.

You could take a hundred photos, one for each hour. But then you could not change them, and your game would look like the place where the photos were taken.

**This chapter's solution**: a new component, `Atmosphere`. It stands next to `Environment` on the same entity and describes the air. The renderer computes everything else from it and from the sun:

```cpp
const entt::entity computed = m_Scene.Create("Environment");
registry.emplace<VizEngine::Environment>(computed).IBLIntensity = 1.0f;
registry.emplace<VizEngine::Atmosphere>(computed);
```

The idea to keep from this chapter: **the sky is blue and the sunset is red for the same reason. Air scatters blue light more often than red light.**

| Sun at 40 degrees | Sun at 12 degrees |
|---|---|
| ![A clear blue sky that gets paler towards the horizon, over the sea and the objects on the terrace](../images/58c-day.png) | ![The sun as a small white disk, with a bright, warm horizon, a glitter on the sea and long shadows](../images/58c-evening.png) |
| **Sun at 1 degree** | **Sun below the horizon** |
| ![The sun touches the sea. An orange horizon under a dark sky, and the terrace is almost black](../images/58c-sunset.png) | ![A dark blue sky, and only the lamp lights the objects](../images/58c-night.png) |

---

## What We're Building

| Class / File | Description |
|---|---|
| **Atmosphere** | Component: colors and amounts of air and haze, size of the sun, sunset and night. |
| **SkyAtmosphere** | Computes the sunlight, three lookup tables, a cubemap and the maps for IBL. Draws the sky. |
| **atmosphere.glsl** | What all shaders of the sky share: what is in the air, and the light along a ray. |
| **atmosphere_transmittance.shader** | Table 1: how much light gets through the air. |
| **atmosphere_many.shader** | Table 2: light that has scattered more than once. |
| **atmosphere_sky.shader** | Table 3: the whole sky. |
| **atmosphere_cubemap.shader** | The sky as a cubemap, for image-based lighting. |
| **atmosphere_screen.shader** | The background of the picture, with the disk of the sun. |
| **Two IBL shaders** update | The number of samples can be changed. |
| **tonemapping.shader** update | A little noise against bands in dark skies. |
| **SceneRenderer**, **LightManager**, **Shader**, **Sky** update | Small changes that connect it all. |

The method is the one that Sébastien Hillaire described in 2020 (*A Scalable and Production Ready Sky and Atmosphere Rendering Technique*), and that Unreal Engine uses. We leave out the parts for fog over distance and for views from space.

---

## Background

### Why the sky is blue

Space is black. If we see light where there is no sun, something must have sent it to us. That is the air. When a ray of sunlight meets a molecule, a small part of it changes its direction. This is called **scattering**.

How often it happens depends on the color. In one kilometer of air at the ground, 0.6 % of the red light scatters, 1.4 % of the green and 3.3 % of the blue. So most of the light that comes to us from the side is blue.

### Why the sunset is red

What has been scattered is missing in the ray. At noon, the sunlight comes from above, through a few kilometers of dense air. It loses a quarter of its blue and little of its red. In the evening, it comes along the ground, through about 40 times as much air. Almost all of the blue is gone, and the red is left.

It is one effect, seen from two sides: the blue sky has the light that the red sunset has lost.

### How much is left

Light loses the same *share* in each kilometer. After the first one, 97 % of the blue is left, after the second one 97 % of that, and so on. This is an exponential function:

$$T = e^{-\int \sigma(t)\,dt}$$

In words: add up the loss σ over the whole way, and e to the minus this sum is what is left. We call $T$ the **transmittance**. It has a value for each of red, green and blue.

### What is in the air

| What | Where | What it does |
|---|---|---|
| **Air** | Half of it below 5.5 km | Scatters blue more than red |
| **Haze**: dust and small drops | Mostly below 2 km | Scatters all colors, mostly forwards. It makes the bright glow around the sun and the white horizon |
| **Ozone** | A layer around 25 km | Swallows some green and orange. Without it, the sky after sunset is much less blue |

### The light along a ray

For one pixel of the sky, we look along a ray. At each point of it, sunlight arrives, and a part of it scatters into our direction. On the way to us, some of it gets lost:

```mermaid
flowchart LR
    S[Sun] -- "what is left<br>on the way down" --> P[Point on the ray]
    P -- "share that scatters<br>towards us" --> R[Ray]
    R -- "what is left<br>on the way to us" --> E[Eye]
```

Add this up for all points of the ray, and you have the color of the pixel. So there is a loop along the ray. And at each point of it, "what is left on the way down" needs a second loop, towards the sun. For each pixel, that is too much work.

### Tables

So we compute each part once and store it in a small texture:

```mermaid
flowchart LR
    T1["1: What gets through<br>256 x 64"] --> T2["2: Scattered many times<br>32 x 32"]
    T1 --> T3["3: The whole sky<br>192 x 108"]
    T2 --> T3
    T3 --> Screen["Sky on the screen<br>+ disk of the sun"]
    T3 --> C["Cubemap"] --> I["Maps for IBL"]
```

The tables only change when the sun or the component changes. As long as both stay the same, a pixel of the sky costs a few texture lookups.

---

## Step 1: The Color of the Sun

We begin without a sky, and with the one ray that matters most: from the sun to the ground.

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 53: Systems Architecture — Hierarchy, and the results of the world transform system.
 // Chapter 56b: Shared Materials — many entities can use one material.
 // Chapter 58b: Environment — the sky, and how the picture is finished.
+// Chapter 58c: Sky and Atmosphere — a computed sky.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...
 		glm::vec3 Background = glm::vec3(0.1f, 0.1f, 0.15f);
 	};

+	// A sky that is computed from the direction of the sun, the first active DirectionalLight (Chapter 58c).
+	// Only works next to an Environment, whose own sky is then not used. The default is the sky of the Earth
+	struct Atmosphere
+	{
+		glm::vec3 SkyColor = glm::vec3(0.175f, 0.41f, 1.0f);  // The color that air scatters
+		float Air = 1.0f;                                     // Amount
+		glm::vec3 HazeColor = glm::vec3(1.0f);
+		float Haze = 1.0f;                                    // Dust and water near the ground
+		glm::vec3 GroundColor = glm::vec3(0.3f);
+		float SunSize = 0.53f;                                // In degrees
+		float Brightness = 1.0f;                              // Of the sky and its light, not of the sun
+
+		bool operator==(const Atmosphere&) const = default;
+	};
+
 	// What happens to the finished picture (Chapters 39 to 41). Only works next to an Environment.
 	// How bright the display is belongs to the user, so gamma is not here (Chapter 58b)
 	struct PostProcessing
```

**The fields are for people who design a picture**, not for physicists. 1 always means "as on the Earth". `SkyColor` is what air scatters. Twice as much `Air` is a planet with a thicker atmosphere, and you do not have to know any number to try it.

**`operator==`** compares all members, and the compiler writes it for us. We need it to find out whether something has changed.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Color("GroundColor", &Environment::GroundColor)
 			.Field("GroundIntensity", &Environment::GroundIntensity, { 0.0f, 1.0f })
 			.Color("Background", &Environment::Background);
+		ComponentRegistry::Register<Atmosphere>("Atmosphere")
+			.Color("SkyColor", &Atmosphere::SkyColor)
+			.Field("Air", &Atmosphere::Air, { 0.0f, 10.0f })
+			.Color("HazeColor", &Atmosphere::HazeColor)
+			.Field("Haze", &Atmosphere::Haze, { 0.0f, 10.0f })
+			.Color("GroundColor", &Atmosphere::GroundColor)
+			.Field("SunSize", &Atmosphere::SunSize, { 0.1f, 10.0f })
+			.Field("Brightness", &Atmosphere::Brightness, { 0.0f, 10.0f });
 		ComponentRegistry::Register<PostProcessing>("PostProcessing")
 			.Field("Exposure", &PostProcessing::Exposure, { 0.1f, 5.0f })
 			// The order of the numbers in tonemapping.shader
```

That is all it takes to have it in the inspector, in copies and in JSON (**Chapter 58**).

**Create `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h
// Chapter 58c: Sky and Atmosphere — a sky that is computed from the direction of the sun.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/Components.h"
#include "glm.hpp"

namespace VizEngine
{
	/**
	 * Computes the light of an Atmosphere component.
	 */
	class VizEngine_API SkyAtmosphere
	{
	public:
		/**
		 * What is left of sunlight of 1 when it arrives at the ground. Needs no OpenGL.
		 * @param toSun Direction towards the sun, with a length of 1
		 */
		static glm::vec3 GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun);
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp

#include "SkyAtmosphere.h"

#include <algorithm>
#include <cmath>

namespace VizEngine
{
	/**
	 * The component, translated into numbers for the formulas.
	 */
	struct AtmosphereNumbers
	{
		glm::vec3 AirScattering;     // Per kilometer, at the ground
		glm::vec3 OzoneAbsorption;   // Per kilometer, at a height of 25 km
		glm::vec3 HazeScattering;
		float HazeAbsorption;
		float SunRadius;             // In radians
	};

	// Files can contain any number
	static Atmosphere Limit(Atmosphere a)
	{
		for (glm::vec3* color : { &a.SkyColor, &a.HazeColor, &a.GroundColor })
			*color = glm::clamp(*color, 0.0f, 1.0f);
		a.Air = glm::clamp(a.Air, 0.0f, 10.0f);
		a.Haze = glm::clamp(a.Haze, 0.0f, 10.0f);
		a.SunSize = glm::clamp(a.SunSize, 0.1f, 10.0f);
		a.Brightness = glm::clamp(a.Brightness, 0.0f, 10.0f);
		return a;
	}

	static AtmosphereNumbers GetNumbers(const Atmosphere& a)
	{
		AtmosphereNumbers n;
		n.AirScattering = a.SkyColor * a.Air * 0.0331f;
		n.OzoneAbsorption = glm::vec3(0.00065f, 0.00188f, 0.000085f) * a.Air;
		n.HazeScattering = a.HazeColor * a.Haze * 0.004f;
		n.HazeAbsorption = 0.00044f * a.Haze;
		n.SunRadius = glm::radians(0.5f * a.SunSize);
		return n;
	}

	glm::vec3 SkyAtmosphere::GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun)
	{
		const AtmosphereNumbers n = GetNumbers(Limit(atmosphere));
		constexpr float ground = 6360.0f;
		constexpr float top = 6460.0f;

		// Add up what is lost on the way from the ground to the top of the air
		const float up = std::max(toSun.y, 0.0f);
		const float distance = -ground * up + std::sqrt(ground * ground * (up * up - 1.0f) + top * top);
		constexpr int steps = 40;
		glm::vec3 loss(0.0f);
		for (int i = 0; i < steps; i++)
		{
			const float t = distance * (i + 0.5f) / steps;
			const float height = std::sqrt(ground * ground + t * t + 2.0f * ground * t * up) - ground;
			loss += n.AirScattering * std::exp(-height / 8.0f)
				+ (n.HazeScattering + n.HazeAbsorption) * std::exp(-height / 1.2f)
				+ n.OzoneAbsorption * std::max(1.0f - std::abs(height - 25.0f) / 15.0f, 0.0f);
		}
		glm::vec3 light = glm::exp(-loss * distance / static_cast<float>(steps));

		// The sun is a disk, so it does not disappear behind the horizon at once
		light *= glm::smoothstep(-n.SunRadius, n.SunRadius, toSun.y);
		return light;
	}
}
```

**`Limit()`** is there because the sliders of the inspector are only one way to set a value. A file can contain anything.

**`GetNumbers()`** has the numbers of the Earth. All lengths are in kilometers: with `SkyColor.b = 1` and `Air = 1`, 0.0331 of the blue light scatters per kilometer. The limits of the atmosphere are 6360 km (the ground, seen from the center of the Earth) and 6460 km. Above that is too little air to matter.

**The loop** is the formula for the transmittance. We cut the way into 40 pieces, add up what is lost in each one, and take the exponential function at the end. The density of air is `exp(-height / 8)`: every 8 km higher, there is only 37 % of it.

**`height`** needs a square root because the Earth is round. After 100 km along the ground, a straight ray is 800 m above it.

**`smoothstep()`**: the sun is not a point. While it sets, a part of its disk is already behind the horizon.

Now the renderer uses it:

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 52: The lights come from the scene.
 // Chapter 55b: Takes the graphics settings of the user.
 // Chapter 58b: The sky and the post-processing come from the scene. Owns the skybox and the BRDF table.
+// Chapter 58c: The air decides about the color of the sunlight.

 #pragma once

...
 	class Skybox;
 	struct GraphicsSettings;
 	struct Environment;
+	struct Atmosphere;
 	struct PostProcessing;

 	/**
...
 		 */
 		entt::entity FindEnvironment(const Scene& scene);

+		/**
+		 * Change the light of the sun to what arrives at the ground (Chapter 58c).
+		 */
+		void ApplyAtmosphere(const Atmosphere& atmosphere);
+
 		/**
 		 * Create a path that works. Changes the type to Forward if the wanted path does not load.
 		 */
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "LightManager.h"
 #include "Sky.h"
 #include "Skybox.h"
+#include "SkyAtmosphere.h"
 #include "VizEngine/OpenGL/CubemapUtils.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
...
 			environment = registry.get<Environment>(entity);
 			if (const auto* found = registry.try_get<PostProcessing>(entity))
 				look = *found;
+			if (const auto* atmosphere = registry.try_get<Atmosphere>(entity))
+				ApplyAtmosphere(*atmosphere);
 		}
 		const Sky* sky = environment.SkyPtr.get();
 		m_IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();
...
 		m_Timer->EndFrame();
 	}

+	void SceneRenderer::ApplyAtmosphere(const Atmosphere& atmosphere)
+	{
+		// Without a sun it is night, as if the sun were straight below us
+		glm::vec3 toSun(0.0f, -1.0f, 0.0f);
+		glm::vec3 color(0.0f);
+		if (m_LightManager->HasDirectionalLight())
+		{
+			DirectionalLight sun = m_LightManager->GetDirectionalLight();
+			if (glm::length(sun.Direction) > 0.0f)
+			{
+				toSun = -sun.GetDirection();
+				color = glm::max(sun.Diffuse, 0.0f);
+			}
+
+			// The scene gets what arrives at the ground. A sun below the horizon needs no shadows either
+			sun.Diffuse = color * SkyAtmosphere::GetSunlight(atmosphere, toSun);
+			if (sun.Diffuse == glm::vec3(0.0f))
+				m_LightManager->ClearDirectionalLight();
+			else
+				m_LightManager->SetDirectionalLight(sun);
+		}
+	}
+
 	entt::entity SceneRenderer::FindEnvironment(const Scene& scene)
 	{
 		// EnTT visits the newest first, so a copy replaces its original
```

**`Diffuse` of the sun is now the light above the air.** You set it once, and never again for the time of day. The scene gets what is left at the ground.

**`ClearDirectionalLight()`** when nothing is left. A sun below the horizon would shine from below, and it would cost a shadow pass. Without a light, everything that belongs to it is off, as in a scene without a sun.

**A direction of (0, 0, 0)** has no length, so we cannot normalize it. Then it is night.

A scene with two suns would now be confusing: which one decides about the sky? So the log should say it.

**Update `VizEngine/src/VizEngine/Renderer/LightManager.h`:**

```diff
 // to the GPU via a Shader Storage Buffer Object.
 // Chapter 46: Position.w carries the range of the light.
 // Chapter 52: Collects the lights of a scene.
+// Chapter 58c: Warns when a scene has two suns.

 #pragma once

...
     private:
         DirectionalLight         m_DirLight;
         bool                     m_HasDirLight = false;
+        int                      m_DirLightCount = 0;  // Active ones in the last frame (Chapter 58c)

         std::vector<GPUPointLight> m_PointLights;

```

**Update `VizEngine/src/VizEngine/Renderer/LightManager.cpp`:**

```diff

 #include "LightManager.h"
 #include "VizEngine/Core/Scene.h"
+#include "VizEngine/Log.h"

 namespace VizEngine
 {
...
         const auto& registry = scene.GetRegistry();

         ClearDirectionalLight();
+        int count = 0;
         for (auto [entity, light] : registry.view<const DirectionalLight>(entt::exclude<Inactive>).each())
         {
-            SetDirectionalLight(light);
-            break;
+            if (count++ == 0)
+                SetDirectionalLight(light);
         }
+        if (count > 1 && count != m_DirLightCount)
+            VP_CORE_WARN("{} directional lights are active, only the first one counts", count);
+        m_DirLightCount = count;

         ClearPointLights();
         for (auto [entity, world, light] :
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/OpenGL/FullscreenQuad.h"
 #include "VizEngine/OpenGL/CubemapUtils.h"
 #include "VizEngine/Renderer/Sky.h"
+#include "VizEngine/Renderer/SkyAtmosphere.h"
 #include "VizEngine/Renderer/Skybox.h"
 #include "VizEngine/Renderer/Bloom.h"

```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/OpenGL/GPUTimer.cpp
     # Renderer
     src/VizEngine/Renderer/Sky.cpp
+    src/VizEngine/Renderer/SkyAtmosphere.cpp
     src/VizEngine/Renderer/Skybox.cpp
     src/VizEngine/OpenGL/Framebuffer.cpp
     src/VizEngine/OpenGL/CubemapUtils.cpp
...
     src/VizEngine/OpenGL/GPUTimer.h
     # Renderer headers
     src/VizEngine/Renderer/Sky.h
+    src/VizEngine/Renderer/SkyAtmosphere.h
     src/VizEngine/Renderer/Skybox.h
     src/VizEngine/OpenGL/Framebuffer.h
     src/VizEngine/OpenGL/CubemapUtils.h
```

`GetSunlight()` is a plain function without OpenGL, so we can test it:

**Create `Tests/src/SkyAtmosphereTests.cpp`:**

```cpp
// Tests/src/SkyAtmosphereTests.cpp
// Chapter 58c: Sky and Atmosphere — what the air leaves of the sunlight.

#include <doctest.h>

#include <VizEngine/Renderer/SkyAtmosphere.h>
#include <cmath>

using namespace VizEngine;

static glm::vec3 SunlightAt(float degrees, const Atmosphere& atmosphere = {})
{
	const float height = glm::radians(degrees);
	return SkyAtmosphere::GetSunlight(atmosphere, glm::vec3(0.0f, std::sin(height), std::cos(height)));
}

static void CheckColor(const glm::vec3& color, const glm::vec3& expected)
{
	CHECK(color.r == doctest::Approx(expected.r).epsilon(0.02));
	CHECK(color.g == doctest::Approx(expected.g).epsilon(0.02));
	CHECK(color.b == doctest::Approx(expected.b).epsilon(0.02));
}

TEST_CASE("A low sun is weaker and redder than a high one")
{
	CheckColor(SunlightAt(60.0f), { 0.93f, 0.85f, 0.74f });
	CheckColor(SunlightAt(10.0f), { 0.72f, 0.47f, 0.23f });

	const glm::vec3 sunset = SunlightAt(0.0f);
	CHECK(sunset.r > 5.0f * sunset.g);
	CHECK(sunset.g > sunset.b);
}

TEST_CASE("There is no sunlight below the horizon")
{
	CHECK(SunlightAt(-1.0f) == glm::vec3(0.0f));
	CHECK(SkyAtmosphere::GetSunlight({}, { 0.0f, -1.0f, 0.0f }) == glm::vec3(0.0f));
}

TEST_CASE("Without air and haze, all of the light arrives")
{
	Atmosphere space;
	space.Air = 0.0f;
	space.Haze = 0.0f;
	CheckColor(SunlightAt(5.0f, space), glm::vec3(1.0f));
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/MaterialFileTests.cpp
     src/FileWatchTests.cpp
     src/ComponentRegistryTests.cpp
+    src/SkyAtmosphereTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

The expected values come from a second program that we wrote in Python, with more steps.

| Height of the sun | Red | Green | Blue |
|---|---|---|---|
| 60 degrees | 0.93 | 0.85 | 0.74 |
| 10 degrees | 0.72 | 0.47 | 0.23 |
| 0 degrees | 0.12 | 0.01 | 0.00 |

**Try it.** Start the Sandbox, select **Environment** and add an **Atmosphere**. Then drag the second number of **Direction** in **Lighting** from -1 to 0. The sunlight gets orange, then red, and is gone. The sky is still the photo.

---

## Step 2: What Gets Through

For the sky, we need the same number for every height and every direction, many thousand times. So the GPU makes a table of it.

First the file that all shaders of this chapter include. We write it in four parts.

**Create `VizEngine/src/resources/shaders/atmosphere.glsl`:**

```glsl
// Chapter 58c: what the shaders of the computed sky share. All lengths are in kilometers.
// SkyAtmosphere.cpp has some of these numbers too, for the color of the sunlight

const float PI = 3.14159265359;

// Distances from the center of the Earth
const float GROUND = 6360.0;
const float TOP = 6460.0;           // Above this there is almost no air
const float VIEWER = GROUND + 0.2;  // We always look from a height of 200 m

const float HORIZON = -acos(GROUND / VIEWER);  // Seen from there, it is a little below 0

// The tables, in the order in which they are made
layout(binding = 0) uniform sampler2D u_TransmittanceTable;
layout(binding = 2) uniform sampler2D u_SkyTable;

// How much of the light is lost per kilometer, at the height where there is the most of it
uniform vec3 u_AirScattering;
uniform vec3 u_OzoneAbsorption;
uniform vec3 u_HazeScattering;
uniform float u_HazeAbsorption;

uniform vec3 u_AtmosphereGround;  // Color of the ground
uniform vec3 u_SunDirection;      // Towards the sun
uniform vec3 u_SunColor;          // Above the air
uniform float u_SunRadius;        // As an angle, in radians

// ============================================================================
// What is in the air
// ============================================================================

// Air and haze get thinner with the height. Ozone is a layer around 25 km
vec3 AirAt(float height)  { return u_AirScattering * exp(-height / 8.0); }
vec3 HazeAt(float height) { return u_HazeScattering * exp(-height / 1.2); }

vec3 LossAt(float height)
{
    vec3 ozone = u_OzoneAbsorption * max(1.0 - abs(height - 25.0) / 15.0, 0.0);
    float hazeAbsorption = u_HazeAbsorption * exp(-height / 1.2);
    return AirAt(height) + HazeAt(height) + ozone + hazeAbsorption;
}

// ============================================================================
// Distances along a ray. It starts at the radius r, and up is the cosine of its angle to the zenith
// ============================================================================
float DistanceToTop(float r, float up)
{
    return -r * up + sqrt(max(r * r * (up * up - 1.0) + TOP * TOP, 0.0));
}

// Negative if the ray does not hit the ground
float DistanceToGround(float r, float up)
{
    float d = r * r * (up * up - 1.0) + GROUND * GROUND;
    return (d < 0.0 || up >= 0.0) ? -1.0 : -r * up - sqrt(d);
}
```

**These numbers are here a second time.** The shader needs the heights and radii, and so does `GetSunlight()`. If you change one, change the other. The amounts come from C++ as uniforms, so they exist only once.

**`VIEWER`**: we always look from a height of 200 m, wherever the camera is. Our scenes are some meters high, and the air does not notice them.

**`HORIZON`** is -0.45 degrees. From 200 m, you look a little *down* to the horizon.

**Continue `VizEngine/src/resources/shaders/atmosphere.glsl`:**

```glsl
// ============================================================================
// Table 1: how much light gets through from the top of the air
// ============================================================================

// x: distance to the top, from the shortest to the longest one. y: distance to the horizon.
// Most of the texels are near the horizon, where the values change fastest
vec2 TransmittanceUV(float r, float up)
{
    float longest = sqrt(TOP * TOP - GROUND * GROUND);
    float toHorizon = sqrt(max(r * r - GROUND * GROUND, 0.0));
    float low = TOP - r;
    float high = toHorizon + longest;
    return vec2((DistanceToTop(r, up) - low) / (high - low), toHorizon / longest);
}

vec3 Transmittance(float r, float up)
{
    return texture(u_TransmittanceTable, TransmittanceUV(r, up)).rgb;
}

// The sun is a disk, so it does not disappear behind the horizon at once
vec3 Sunlight(float r, float up)
{
    float horizon = -sqrt(max(1.0 - GROUND * GROUND / (r * r), 0.0));
    return Transmittance(r, up) * smoothstep(-u_SunRadius, u_SunRadius, up - horizon);
}
```

The obvious table would have the angle on the x axis. But then nearly all of its texels would be used for directions where nothing happens, and only a few for the horizon, where the value changes fastest. `TransmittanceUV()` uses distances instead of angles, and these are long near the horizon. The method is from Eric Bruneton.

**Create `VizEngine/src/resources/shaders/atmosphere_transmittance.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 58c, table 1: what gets through from the top of the air to a point
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

#include "atmosphere.glsl"

void main()
{
    // TransmittanceUV() backwards: from the texel to the radius and the direction
    vec2 uv = gl_FragCoord.xy / vec2(256.0, 64.0);
    float longest = sqrt(TOP * TOP - GROUND * GROUND);
    float toHorizon = longest * uv.y;
    float r = sqrt(toHorizon * toHorizon + GROUND * GROUND);
    float distance = mix(TOP - r, toHorizon + longest, uv.x);
    float up = (TOP * TOP - r * r - distance * distance) / (2.0 * r * distance);

    // Add up what is lost on the way
    const int STEPS = 40;
    vec3 loss = vec3(0.0);
    for (int i = 0; i < STEPS; ++i)
    {
        float t = distance * (float(i) + 0.5) / float(STEPS);
        float height = sqrt(r * r + t * t + 2.0 * r * t * up) - GROUND;
        loss += LossAt(height) * distance / float(STEPS);
    }
    FragColor = vec4(exp(-loss), 1.0);
}
```

It is the loop of `GetSunlight()` again, once for each texel. `up` comes from the law of cosines, for the triangle between the center of the Earth, our point and the end of the ray.

![Table 1: almost white at the left edge, and orange and dark at the lower right, where the ray runs along the ground](../images/58c-table-transmittance.png)

The bottom row is a point at the ground. From left to right, the way through the air gets longer, and the color goes from white to orange, red and black. This is the sun from noon to evening.

---

## Step 3: The Sky

Now the ray through the sky.

**Continue `VizEngine/src/resources/shaders/atmosphere.glsl`:**

```glsl
// ============================================================================
// The light that reaches us along a ray
// ============================================================================

// Which share goes from the sun into our direction. c is the cosine of the angle between the two
float AirPhase(float c)
{
    return 3.0 / (16.0 * PI) * (1.0 + c * c);
}

float HazePhase(float c)
{
    const float g = 0.8;  // Mostly forwards: the glow around the sun
    return 3.0 / (8.0 * PI) * (1.0 - g * g) * (1.0 + c * c)
        / ((2.0 + g * g) * pow(1.0 + g * g - 2.0 * g * c, 1.5));
}

// For sunlight of 1
vec3 March(vec3 direction, vec3 sun, float height, int steps)
{
    vec3 start = vec3(0.0, GROUND + height, 0.0);
    float toGround = DistanceToGround(start.y, direction.y);
    float distance = toGround > 0.0 ? toGround : DistanceToTop(start.y, direction.y);

    float c = dot(direction, sun);
    float airPhase = AirPhase(c);
    float hazePhase = HazePhase(c);

    vec3 light = vec3(0.0);
    vec3 left = vec3(1.0);  // What gets through from the current point to us
    for (int i = 0; i < steps; ++i)
    {
        // Short steps near us, where the air is dense
        float from = float(i) / float(steps);
        float to = float(i + 1) / float(steps);
        from *= from;
        to *= to;

        vec3 point = start + direction * distance * 0.5 * (from + to);
        float r = length(point);
        float sunUp = dot(point, sun) / r;
        vec3 air = AirAt(r - GROUND);
        vec3 haze = HazeAt(r - GROUND);

        vec3 scattered = Sunlight(r, sunUp) * (air * airPhase + haze * hazePhase);

        // Light is also lost inside of the step. Never divide by 0: there may be no air at all
        vec3 loss = max(LossAt(r - GROUND), 1e-9);
        vec3 through = exp(-loss * distance * (to - from));
        vec3 collected = left * (1.0 - through) / loss;
        light += scattered * collected;
        left *= through;
    }

    if (toGround > 0.0)
    {
        float sunUp = dot(normalize(start + direction * distance), sun);
        light += left * Sunlight(GROUND, sunUp) * max(sunUp, 0.0) * u_AtmosphereGround / PI;
    }
    return light;
}
```

**The phase functions** say how the light is spread. Air sends it forwards and backwards a little more than to the side. Haze sends most of it nearly straight on. That is why the haze glows around the sun and not on the other side.

**`from *= from`** makes the steps grow. The first of 32 steps is about 0.1 % of the way, the last one 6 %.

**`(1.0 - through) / loss`**: inside of one step, light is also lost. If we ignored that, a long step through dense air would give more light than there is. With this formula, 32 steps are enough: compared with 512, we measured a mean error of 0.1 %.

**`max(..., 1e-9)`** because there may be no loss at all. Far up, in a sky with only red air, blue has none, and 0 / 0 is not a number. One such texel is enough to make the whole picture black, as you will see under "Common Pitfalls".

**The ground** is a gray sphere. It gets sunlight, and it also reflects some of it.

**Continue `VizEngine/src/resources/shaders/atmosphere.glsl`:**

```glsl
// ============================================================================
// Table 3: the whole sky, for one position of the sun
// ============================================================================

// x: angle to the side, away from the sun. y: height above the horizon, the ground is the lower half.
// Both are squares, so that most of the texels are near the sun and near the horizon
vec2 SkyUV(vec3 direction, bool isSky)
{
    float height = asin(clamp(direction.y, -1.0, 1.0)) - HORIZON;
    float y = isSky ? sqrt(max(height, 0.0) / (0.5 * PI - HORIZON))
                    : sqrt(max(-height, 0.0) / (0.5 * PI + HORIZON));

    float lengths = length(direction.xz) * length(u_SunDirection.xz);
    float c = dot(direction.xz, u_SunDirection.xz) / max(lengths, 1e-6);
    float x = sqrt(acos(clamp(c, -1.0, 1.0)) / PI);

    // From the center of a texel to the center of another one. Sky and ground never mix
    vec2 size = vec2(textureSize(u_SkyTable, 0));
    float middle = 0.5 * size.y;
    float row = isSky ? mix(middle + 0.5, size.y - 0.5, y) : mix(middle - 0.5, 0.5, y);
    return vec2(mix(0.5, size.x - 0.5, x), row) / size;
}

vec3 SkyDirection(vec2 pixel, vec2 size)
{
    float middle = 0.5 * size.y;
    bool isSky = pixel.y > middle;
    float y = isSky ? (pixel.y - middle - 0.5) / (middle - 1.0) : (middle - 0.5 - pixel.y) / (middle - 1.0);
    float height = HORIZON + (isSky ? y * y * (0.5 * PI - HORIZON) : -y * y * (0.5 * PI + HORIZON));

    float x = (pixel.x - 0.5) / (size.x - 1.0);
    float angle = PI * x * x;
    float sunLength = length(u_SunDirection.xz);
    vec2 sun = sunLength > 1e-6 ? u_SunDirection.xz / sunLength : vec2(1.0, 0.0);
    vec2 side = cos(angle) * sun + sin(angle) * vec2(-sun.y, sun.x);
    return vec3(cos(height) * side.x, sin(height), cos(height) * side.y);
}
```

Again, a square root puts the texels where they are needed: near the horizon and around the sun. The table has only half of the sky in it, because left and right of the sun look the same.

**The upper half of the table is sky, the lower half is ground.** At the horizon, the color jumps. If the GPU mixed the two rows there, as it does with all neighbors, you would see a blurred line. So `SkyUV()` stays away from the middle by half a texel.

**Create `VizEngine/src/resources/shaders/atmosphere_sky.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 58c, table 3: the whole sky, without the disk of the sun
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

#include "atmosphere.glsl"

uniform float u_Brightness;

void main()
{
    vec3 direction = SkyDirection(gl_FragCoord.xy, vec2(192.0, 108.0));

    vec3 light = March(direction, u_SunDirection, VIEWER - GROUND, 32) * u_SunColor;

    FragColor = vec4(light * u_Brightness, 1.0);
}
```

The sun is not in this table. Its disk is about half a degree wide, and that is less than a texel. We draw it in the last shader, for each pixel:

**Create `VizEngine/src/resources/shaders/atmosphere_screen.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 58c: the background of the picture, with the disk of the sun
layout(location = 0) in vec3 aPos;

out vec3 v_Direction;

uniform mat4 u_InverseViewProjection;  // Without the position of the camera

void main()
{
    v_Direction = (u_InverseViewProjection * vec4(aPos.xy, 1.0, 1.0)).xyz;
    gl_Position = vec4(aPos.xy, 1.0, 1.0);  // The largest depth, behind everything
}


#shader fragment
#version 460 core

out vec4 FragColor;

in vec3 v_Direction;

#include "atmosphere.glsl"

// The real sun is brighter than its light by a factor of about 15000. That is too much for bloom
const float DISK_BRIGHTNESS = 8.0;

void main()
{
    vec3 direction = normalize(v_Direction);

    // The horizon and the edge of the sun are one pixel wide, so that they show no steps
    float height = asin(clamp(direction.y, -1.0, 1.0)) - HORIZON;
    float sky = clamp(height / fwidth(height) + 0.5, 0.0, 1.0);
    vec3 color = mix(texture(u_SkyTable, SkyUV(direction, false)).rgb,
                     texture(u_SkyTable, SkyUV(direction, true)).rgb, sky);

    float toSun = length(direction - u_SunDirection);  // Almost the angle, as it is small
    float edge = fwidth(toSun);
    float disk = 1.0 - smoothstep(u_SunRadius - edge, u_SunRadius + edge, toSun);
    vec3 sun = Transmittance(VIEWER, direction.y) * u_SunColor;

    FragColor = vec4(color + sun * DISK_BRIGHTNESS * disk * sky, 1.0);
}
```

**The vertex shader** goes backwards from the screen into the world. A corner of the screen on the far plane is multiplied by the inverse of the camera matrix, and gives the direction of a ray.

**`fwidth()`** says how much a value changes from one pixel to the next. Divided by it, a distance becomes a number of pixels. So the edges are one pixel wide in every window size.

**`DISK_BRIGHTNESS`** is a decision and not physics. With the true value of about 15000, bloom (**Chapter 40**) would cover the picture in white.

![Table 3: the upper half is the sky with the sun at the left, the lower half is the ground](../images/58c-table-sky.png)

This is the finished table for a sun at 12 degrees, four times as bright as it really is. The left edge is the direction of the sun, the right edge the opposite one.

### The class

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 #include "VizEngine/Core.h"
 #include "VizEngine/Core/Components.h"
 #include "glm.hpp"
+#include <memory>

 namespace VizEngine
 {
+	class Camera;
+	class Framebuffer;
+	class FullscreenQuad;
+	class Renderer;
+	class Shader;
+	class Texture;
+
 	/**
-	 * Computes the light of an Atmosphere component.
+	 * Computes the sky of an Atmosphere component, and the light that comes from it.
+	 *
+	 * The work is done in tables, which are small textures. They change only when the sun or the
+	 * component changes. After that, a pixel of the sky costs only one look into a table.
 	 */
 	class VizEngine_API SkyAtmosphere
 	{
 	public:
+		SkyAtmosphere();
+		~SkyAtmosphere() = default;
+
 		/**
 		 * What is left of sunlight of 1 when it arrives at the ground. Needs no OpenGL.
 		 * @param toSun Direction towards the sun, with a length of 1
 		 */
 		static glm::vec3 GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun);
+
+		/**
+		 * Compute everything again, if something has changed since the last call.
+		 * @param toSun Direction towards the sun, with a length of 1
+		 * @param sunColor Light of the sun above the air
+		 */
+		void Update(const Atmosphere& atmosphere, const glm::vec3& toSun, const glm::vec3& sunColor,
+			Renderer& renderer, FullscreenQuad& quad);
+
+		/**
+		 * Draw the sky and the disk of the sun where no object is.
+		 */
+		void Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad);
+
+		/**
+		 * Stands for the computed sky in an Environment. It has no maps yet, so it gives no light.
+		 */
+		const std::shared_ptr<Sky>& GetSky() const { return m_Sky; }
+
+		bool IsValid() const { return m_IsValid; }
+
+	private:
+		bool CreateTextures();
+
+
+		std::shared_ptr<Shader> m_TransmittanceShader;
+		std::shared_ptr<Shader> m_SkyShader;
+		std::shared_ptr<Shader> m_ScreenShader;
+
+		// The tables, see atmosphere.glsl
+		std::shared_ptr<Texture> m_Transmittance;
+		std::shared_ptr<Texture> m_SkyTable;
+		std::shared_ptr<Framebuffer> m_TransmittanceFramebuffer;
+		std::shared_ptr<Framebuffer> m_SkyFramebuffer;
+
+		std::shared_ptr<Sky> m_Sky;
+
+		// What the textures were made from
+		Atmosphere m_LastAtmosphere;
+		glm::vec3 m_LastToSun = glm::vec3(0.0f);
+		glm::vec3 m_LastSunColor = glm::vec3(0.0f);
+		int m_LastShaderCount = 0;  // 0: never
+
+		bool m_IsValid = false;
 	};
 }
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 // VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp

 #include "SkyAtmosphere.h"
+#include "Sky.h"
+#include "VizEngine/OpenGL/Framebuffer.h"
+#include "VizEngine/OpenGL/FullscreenQuad.h"
+#include "VizEngine/OpenGL/Renderer.h"
+#include "VizEngine/OpenGL/Shader.h"
+#include "VizEngine/OpenGL/Texture.h"
+#include "VizEngine/Core/Camera.h"
+#include "VizEngine/Log.h"

+#include <glad/glad.h>
 #include <algorithm>
 #include <cmath>
+#include <exception>

 namespace VizEngine
 {
 	/**
-	 * The component, translated into numbers for the formulas.
+	 * The component, translated into what atmosphere.glsl needs.
 	 */
 	struct AtmosphereNumbers
 	{
...
 		return n;
 	}

+	SkyAtmosphere::SkyAtmosphere()
+	{
+		try
+		{
+			m_TransmittanceShader = std::make_shared<Shader>("resources/shaders/atmosphere_transmittance.shader");
+			m_SkyShader = std::make_shared<Shader>("resources/shaders/atmosphere_sky.shader");
+			m_ScreenShader = std::make_shared<Shader>("resources/shaders/atmosphere_screen.shader");
+		}
+		catch (const std::exception& e)
+		{
+			VP_CORE_ERROR("SkyAtmosphere: Failed to load shaders: {}", e.what());
+			return;
+		}
+
+		m_IsValid = CreateTextures();
+	}
+
+	bool SkyAtmosphere::CreateTextures()
+	{
+		bool isComplete = true;
+		auto createTable = [&](int width, int height, const char* name,
+			std::shared_ptr<Texture>& texture, std::shared_ptr<Framebuffer>& framebuffer)
+		{
+			texture = std::make_shared<Texture>(width, height, GL_RGBA16F, GL_RGBA, GL_FLOAT);
+			texture->SetName(name);
+			framebuffer = std::make_shared<Framebuffer>(width, height);
+			framebuffer->AttachColorTexture(texture);
+			framebuffer->SetName(name);
+			isComplete &= framebuffer->IsComplete();
+		};
+		// The shaders repeat these sizes
+		createTable(256, 64, "Atmosphere transmittance", m_Transmittance, m_TransmittanceFramebuffer);
+		createTable(192, 108, "Atmosphere sky", m_SkyTable, m_SkyFramebuffer);
+
+		m_Sky = std::make_shared<Sky>(nullptr, nullptr, nullptr);
+		m_SkyFramebuffer->Unbind();
+
+		if (!isComplete)
+			VP_CORE_ERROR("SkyAtmosphere: Framebuffers not complete!");
+		return isComplete;
+	}
+
 	glm::vec3 SkyAtmosphere::GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun)
 	{
 		const AtmosphereNumbers n = GetNumbers(Limit(atmosphere));
 		constexpr float ground = 6360.0f;
 		constexpr float top = 6460.0f;

-		// Add up what is lost on the way from the ground to the top of the air
+		// The same as in atmosphere_transmittance.shader, but only for this one ray from the ground
 		const float up = std::max(toSun.y, 0.0f);
 		const float distance = -ground * up + std::sqrt(ground * ground * (up * up - 1.0f) + top * top);
 		constexpr int steps = 40;
...
 		}
 		glm::vec3 light = glm::exp(-loss * distance / static_cast<float>(steps));

-		// The sun is a disk, so it does not disappear behind the horizon at once
+		// Sunlight() in atmosphere.glsl: the disk sets slowly
 		light *= glm::smoothstep(-n.SunRadius, n.SunRadius, toSun.y);
 		return light;
 	}
+
+	void SkyAtmosphere::Update(const Atmosphere& atmosphere, const glm::vec3& toSun, const glm::vec3& sunColor,
+		Renderer& renderer, FullscreenQuad& quad)
+	{
+		if (!m_IsValid) return;
+
+		// Edited shaders change the result too (Chapter 57)
+		if (atmosphere == m_LastAtmosphere && toSun == m_LastToSun && sunColor == m_LastSunColor
+			&& Shader::GetBuildCount() == m_LastShaderCount)
+			return;
+		m_LastAtmosphere = atmosphere;
+		m_LastToSun = toSun;
+		m_LastSunColor = sunColor;
+		m_LastShaderCount = Shader::GetBuildCount();
+
+		const Atmosphere a = Limit(atmosphere);
+		const AtmosphereNumbers n = GetNumbers(a);
+		auto setAir = [&](Shader& shader)
+		{
+			shader.Bind();
+			shader.SetVec3("u_AirScattering", n.AirScattering);
+			shader.SetVec3("u_OzoneAbsorption", n.OzoneAbsorption);
+			shader.SetVec3("u_HazeScattering", n.HazeScattering);
+			shader.SetFloat("u_HazeAbsorption", n.HazeAbsorption);
+		};
+
+		renderer.PushViewport();
+		renderer.DisableDepthTest();
+
+		// Each table needs the ones before it. No table may be readable while a shader writes into it,
+		// and they still are, from the last frame
+		for (int slot : { 0, 2 })
+		{
+			glActiveTexture(GL_TEXTURE0 + slot);
+			glBindTexture(GL_TEXTURE_2D, 0);
+		}
+
+		m_TransmittanceFramebuffer->Bind();
+		setAir(*m_TransmittanceShader);
+		quad.Render();
+		m_Transmittance->Bind(0);
+
+		m_SkyFramebuffer->Bind();
+		setAir(*m_SkyShader);
+		m_SkyShader->SetVec3("u_AtmosphereGround", a.GroundColor);
+		m_SkyShader->SetFloat("u_SunRadius", n.SunRadius);
+		m_SkyShader->SetVec3("u_SunDirection", toSun);
+		m_SkyShader->SetVec3("u_SunColor", sunColor);
+		m_SkyShader->SetFloat("u_Brightness", a.Brightness);
+		quad.Render();
+
+		m_SkyFramebuffer->Unbind();
+		renderer.EnableDepthTest();
+		renderer.PopViewport();
+	}
+
+	void SkyAtmosphere::Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad)
+	{
+		if (!m_IsValid) return;
+
+		const AtmosphereNumbers n = GetNumbers(Limit(m_LastAtmosphere));
+
+		// Without its position, the camera only turns
+		const glm::mat4 view = glm::mat4(glm::mat3(camera.GetViewMatrix()));
+
+		m_Transmittance->Bind(0);
+		m_SkyTable->Bind(2);
+		m_ScreenShader->Bind();
+		m_ScreenShader->SetMatrix4fv("u_InverseViewProjection", glm::inverse(camera.GetProjectionMatrix() * view));
+		m_ScreenShader->SetVec3("u_SunDirection", m_LastToSun);
+		m_ScreenShader->SetVec3("u_SunColor", m_LastSunColor);
+		m_ScreenShader->SetFloat("u_SunRadius", n.SunRadius);
+
+		renderer.SetDepthFunc(GL_LEQUAL);  // The largest depth is allowed
+		renderer.SetDepthMask(false);
+		quad.Render();
+		renderer.SetDepthMask(true);
+		renderer.SetDepthFunc(GL_LESS);
+	}
 }
```

**`Update()` is called in every frame, and nearly always returns at once.** It keeps what the tables were made from, and compares.

**The textures are taken off their units** before we draw. A shader that writes into a texture that it could also read has an undefined result. In the second frame, the tables are still where the last frame left them.

**`GetBuildCount()`** solves a problem that hot reload brings (**Chapter 57**). If you edit a shader, the next frame uses the new one. But our tables would still have the result of the old one, as nothing else has changed. So the shader class counts:

**Update `VizEngine/src/VizEngine/OpenGL/Shader.h`:**

```diff
 // Chapter 47: Deferred Rendering — #include "file" pastes a shared GLSL file.
 // Chapter 55: Projects and Paths — paths begin with resources/ or assets/, also in #include.
 // Chapter 57: Hot Reload — ReloadChanged, remembers the uniforms, right line numbers in errors.
+// Chapter 58c: Sky and Atmosphere — GetBuildCount, for results that somebody keeps.

 #pragma once

...
          */
         static std::set<std::string> GetBrokenFiles();

+        /**
+         * Goes up whenever a shader was loaded or reloaded (Chapter 58c). Who keeps the result of
+         * a shader can see from this number that it may be out of date.
+         */
+        static int GetBuildCount();
+
         // Uniform setters
         void SetBool(const std::string& name, bool value);
         void SetInt(const std::string& name, int value);
```

**Update `VizEngine/src/VizEngine/OpenGL/Shader.cpp`:**

```diff
 namespace VizEngine
 {
     static std::vector<Shader*> s_Shaders;  // All that exist (Chapter 57)
+    static int s_BuildCount = 0;            // Chapter 58c

     Shader::Shader(const std::string& shaderFile)
         : m_shaderPath(shaderFile), m_program(0)
...
         }
         
         ErrorHandling::SetLabel(GL_PROGRAM, program, m_shaderPath);
+        s_BuildCount++;
         return program;
     }

...
         return files;
     }

+    int Shader::GetBuildCount()
+    {
+        return s_BuildCount;
+    }
+
     Shader::~Shader()
     {
         std::erase(s_Shaders, this);
```

**`m_Sky`** is a trick that saves us many changes. The renderer already knows what to do with a `Sky`. So we give it one, and fill it later. For now it has no maps, and the renderer treats it like a sky that gives no light.

**Update `VizEngine/src/VizEngine/Renderer/Sky.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/Sky.h
 // Chapter 58b: Environment — a sky and the light that comes from it.
+// Chapter 58c: Sky and Atmosphere — can also be made from finished maps.

 #pragma once

...
 		 */
 		explicit Sky(std::shared_ptr<Texture> cubemap);

+		/**
+		 * Takes maps that somebody else computes, and may compute again (Chapter 58c).
+		 */
+		Sky(std::shared_ptr<Texture> cubemap, std::shared_ptr<Texture> irradianceMap, std::shared_ptr<Texture> prefilteredMap);
+
 		const std::shared_ptr<Texture>& GetCubemap() const { return m_Cubemap; }

 		// nullptr if a shader is missing. Then the sky is visible, but gives no light
```

**Update `VizEngine/src/VizEngine/Renderer/Sky.cpp`:**

```diff
 		m_IrradianceMap = CubemapUtils::GenerateIrradianceMap(m_Cubemap, 32);
 		m_PrefilteredMap = CubemapUtils::GeneratePrefilteredMap(m_Cubemap, 512);
 	}
+
+	Sky::Sky(std::shared_ptr<Texture> cubemap, std::shared_ptr<Texture> irradianceMap, std::shared_ptr<Texture> prefilteredMap)
+		: m_Cubemap(std::move(cubemap)), m_IrradianceMap(std::move(irradianceMap)), m_PrefilteredMap(std::move(prefilteredMap))
+	{
+	}
 }
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 52: The lights come from the scene.
 // Chapter 55b: Takes the graphics settings of the user.
 // Chapter 58b: The sky and the post-processing come from the scene. Owns the skybox and the BRDF table.
-// Chapter 58c: The air decides about the color of the sunlight.
+// Chapter 58c: Owns the computed sky, which also decides about the color of the sunlight.

 #pragma once

...
 	class FullscreenQuad;
 	class PBRMaterial;
 	class Skybox;
+	class SkyAtmosphere;
 	struct GraphicsSettings;
 	struct Environment;
 	struct Atmosphere;
...
 		entt::entity FindEnvironment(const Scene& scene);

 		/**
-		 * Change the light of the sun to what arrives at the ground (Chapter 58c).
+		 * Replace the sky of the environment by a computed one, and change the light of the sun
+		 * to what arrives at the ground (Chapter 58c).
 		 */
-		void ApplyAtmosphere(const Atmosphere& atmosphere);
+		void ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, Renderer& renderer);

 		/**
 		 * Create a path that works. Changes the type to Forward if the wanted path does not load.
...
 		std::unique_ptr<LightManager> m_LightManager;

 		std::unique_ptr<Skybox> m_Skybox;  // Chapter 58b
+		std::unique_ptr<SkyAtmosphere> m_SkyAtmosphere;  // Chapter 58c
 		bool m_ShowSkybox = true;
 		size_t m_EnvironmentCount = 0;     // Active ones in the last frame

```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 			VP_CORE_ERROR("SceneRenderer: The sky stays invisible: {}", e.what());
 		}

+		// Create the computed sky (Chapter 58c)
+		m_SkyAtmosphere = std::make_unique<SkyAtmosphere>();
+
 		// Create the default render path
 		m_ActivePath = CreatePath(m_CurrentPathType);

...
 			environment = registry.get<Environment>(entity);
 			if (const auto* found = registry.try_get<PostProcessing>(entity))
 				look = *found;
-			if (const auto* atmosphere = registry.try_get<Atmosphere>(entity))
-				ApplyAtmosphere(*atmosphere);
+			if (const auto* atmosphere = registry.try_get<Atmosphere>(entity); atmosphere && m_SkyAtmosphere->IsValid())
+				ApplyAtmosphere(*atmosphere, environment, renderer);
 		}
 		const Sky* sky = environment.SkyPtr.get();
 		m_IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();
...
 		m_Timer->EndFrame();
 	}

-	void SceneRenderer::ApplyAtmosphere(const Atmosphere& atmosphere)
+	void SceneRenderer::ApplyAtmosphere(const Atmosphere& atmosphere, Environment& environment, Renderer& renderer)
 	{
 		// Without a sun it is night, as if the sun were straight below us
 		glm::vec3 toSun(0.0f, -1.0f, 0.0f);
...
 			else
 				m_LightManager->SetDirectionalLight(sun);
 		}
+
+		{
+			// Both sides use this sky, so it counts for both (Chapter 50)
+			GPUTimer::Scope scope(m_Timer.get(), "Atmosphere");
+			GPUTimer::Scope compareScope(m_CompareTimer.get(), "Atmosphere");
+			m_SkyAtmosphere->Update(atmosphere, toSun, color, renderer, *m_FullscreenQuad);
+		}
+		environment.SkyPtr = m_SkyAtmosphere->GetSky();
+		environment.GroundIntensity = 0.0f;  // The computed sky has a ground of its own
 	}

 	entt::entity SceneRenderer::FindEnvironment(const Scene& scene)
...
 		// =====================================================================
 		// 4. Skybox (after opaque so hidden sky is skipped, before transparent so glass blends over it)
 		// =====================================================================
-		if (m_ShowSkybox && m_Skybox && environment.SkyPtr)
+		if (m_ShowSkybox && environment.SkyPtr)
 		{
 			GPUTimer::Scope scope(side.Timer, "Sky");
-			m_Skybox->Render(camera, *environment.SkyPtr->GetCubemap());
+			if (environment.SkyPtr == m_SkyAtmosphere->GetSky())  // Chapter 58c
+				m_SkyAtmosphere->Render(camera, renderer, *m_FullscreenQuad);
+			else if (m_Skybox)
+				m_Skybox->Render(camera, *environment.SkyPtr->GetCubemap());
 		}

 		// Keep this picture for the reflections of the next frame (Chapter 49). Glass and outlines are not
```

**`environment` is a copy**, so we may change it. The component in the scene still has the sky that somebody chose for it.

**`GroundIntensity = 0`**: the ground color of **Chapter 38** repairs photos that have no ground. Our sky has one.

### The Sandbox

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		// The sun is far away: it has a direction, but no Transform
 		auto& sun = registry.emplace<VizEngine::DirectionalLight>(m_Scene.Create("Sun"));
-		sun.Direction = glm::vec3(-0.5f, -1.0f, 0.3f);
+		sun.Direction = glm::vec3(0.35f, -0.2f, -0.9f);  // Low, in front of the camera (Chapter 58c)
 		sun.Diffuse = m_SunColor * m_SunIntensity;

 		const glm::vec3 lightPositions[] = {
...
 		m_CameraEntity = m_Scene.Create("Camera");
 		registry.emplace<VizEngine::CameraLens>(m_CameraEntity).FarPlane = 500.0f;  // The sea is wide
 		auto& cameraTransform = registry.emplace<VizEngine::Transform>(m_CameraEntity);
-		cameraTransform.Position = glm::vec3(0.0f, 6.0f, -15.0f);
-		cameraTransform.Rotation.x = 0.3f;  // Look slightly down, in radians
+		cameraTransform.Position = glm::vec3(0.0f, 3.4f, -14.5f);
+		cameraTransform.Rotation.x = 0.14f;  // Look slightly down, in radians

 		// =========================================================================
 		// Load Assets
...
 			uiManager.Text("%-13s %8s", "GPU ms", m_SceneRenderer->GetRenderPathName());

 		// The names that the engine gives to its passes, in the order of a frame
-		for (const char* name : { "Shadow", "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
+		for (const char* name : { "Atmosphere", "Shadow", "Prepass", "G-buffer", "Light culling", "SSAO", "SSR", "Lighting",
 			"Sky", "Transparent", "Outline", "Bloom", "Tone mapping" })
 		{
 			row(name, timer->GetMilliseconds(name), compareTimer ? compareTimer->GetMilliseconds(name) : 0.0f);
...
 		auto& registry = m_Scene.GetRegistry();
 		const auto sky = VizEngine::Assets::GetSky("assets/polyhaven/qwantani_dusk_2_puresky_2k.hdr");

-		const entt::entity dusk = m_Scene.Create("Environment");
+		// A sky that follows the sun (Chapter 58c)
+		const entt::entity computed = m_Scene.Create("Environment");
+		registry.emplace<VizEngine::Environment>(computed).IBLIntensity = 1.0f;
+		registry.emplace<VizEngine::Atmosphere>(computed);
+		registry.emplace<VizEngine::PostProcessing>(computed).Exposure = 2.0f;
+
+		const entt::entity dusk = m_Scene.Create("Dusk Environment");
 		registry.emplace<VizEngine::Environment>(dusk).SkyPtr = sky;
 		registry.emplace<VizEngine::PostProcessing>(dusk);
+		m_Scene.SetEnabled(dusk, false);  // Only one at a time

 		// Weaker colors and shadows, and a darker picture
 		const entt::entity overcast = m_Scene.Create("Overcast Environment");
...
 		look.LUTContribution = 0.0f;  // The color table of the Sandbox is a warm one
 		look.Saturation = 0.3f;
 		look.Contrast = 0.9f;
-		m_Scene.SetEnabled(overcast, false);  // Only one at a time
+		m_Scene.SetEnabled(overcast, false);
 	}

 	// Create a grid of instanced cubes
```

**The exposure is 2 instead of 1.** The sky is much darker than the sun, and our photo was brighter than a real sky next to a sun of 4.

**The camera looks up a little more**, so that you see what we are building.

Start it. The sky is there, and you can drag the sun through it. But the objects have no light from the sky yet, and the sky itself is too dark. The next step repairs that, and the one after it the light.

---

## Step 4: Light That Scatters Again

So far, light scatters once and then comes to us. In truth, it goes on: some of the blue light that flies past us scatters again, and then reaches us. At noon that is a small part. After sunset it is a large part, because no point near us sees the sun any more.

To follow all of these ways would be hopeless. Hillaire's idea is to say: after the first time, light flies in all directions equally. Then one number per height and sun position is enough.

- Take a point. Look from it in 64 directions, and add up the light that has scattered once. This is what arrives there for the second time.
- Also ask: if the light were 1 everywhere, how much of it would scatter towards this point? Call it $s$. It is less than 1.
- From the second time, a share $s$ comes back as the third time. Of that, a share $s$ as the fourth. So the sum is $1 + s + s^2 + s^3 + \dots = \frac{1}{1 - s}$.

An endless number of bounces, and one division.

**Update `VizEngine/src/resources/shaders/atmosphere.glsl`:**

```diff

 // The tables, in the order in which they are made
 layout(binding = 0) uniform sampler2D u_TransmittanceTable;
+layout(binding = 1) uniform sampler2D u_ManyTable;
 layout(binding = 2) uniform sampler2D u_SkyTable;

 // How much of the light is lost per kilometer, at the height where there is the most of it
...
     return Transmittance(r, up) * smoothstep(-u_SunRadius, u_SunRadius, up - horizon);
 }

+// ============================================================================
+// Table 2: light that has scattered more than once
+// ============================================================================
+vec3 ManyTimes(float height, float sunUp)
+{
+    return texture(u_ManyTable, vec2(sunUp * 0.5 + 0.5, height / (TOP - GROUND))).rgb;
+}
+
 // ============================================================================
 // The light that reaches us along a ray
 // ============================================================================
...
         / ((2.0 + g * g) * pow(1.0 + g * g - 2.0 * g * c, 1.5));
 }

-// For sunlight of 1
-vec3 March(vec3 direction, vec3 sun, float height, int steps)
+// For sunlight of 1. forTable2: light goes equally into all directions, and table 2 is not ready yet.
+// share: how much of a light that is 1 everywhere would scatter towards us
+vec3 March(vec3 direction, vec3 sun, float height, int steps, bool forTable2, out vec3 share)
 {
     vec3 start = vec3(0.0, GROUND + height, 0.0);
     float toGround = DistanceToGround(start.y, direction.y);
     float distance = toGround > 0.0 ? toGround : DistanceToTop(start.y, direction.y);

     float c = dot(direction, sun);
-    float airPhase = AirPhase(c);
-    float hazePhase = HazePhase(c);
+    float airPhase = forTable2 ? 1.0 / (4.0 * PI) : AirPhase(c);
+    float hazePhase = forTable2 ? 1.0 / (4.0 * PI) : HazePhase(c);

     vec3 light = vec3(0.0);
     vec3 left = vec3(1.0);  // What gets through from the current point to us
+    share = vec3(0.0);
     for (int i = 0; i < steps; ++i)
     {
         // Short steps near us, where the air is dense
         float from = float(i) / float(steps);
         float to = float(i + 1) / float(steps);
-        from *= from;
-        to *= to;
+        if (!forTable2)
+        {
+            from *= from;
+            to *= to;
+        }

         vec3 point = start + direction * distance * 0.5 * (from + to);
         float r = length(point);
...
         vec3 haze = HazeAt(r - GROUND);

         vec3 scattered = Sunlight(r, sunUp) * (air * airPhase + haze * hazePhase);
+        if (!forTable2)
+            scattered += ManyTimes(r - GROUND, sunUp) * (air + haze);

         // Light is also lost inside of the step. Never divide by 0: there may be no air at all
         vec3 loss = max(LossAt(r - GROUND), 1e-9);
         vec3 through = exp(-loss * distance * (to - from));
         vec3 collected = left * (1.0 - through) / loss;
         light += scattered * collected;
+        share += (air + haze) * collected;
         left *= through;
     }

```

**Create `VizEngine/src/resources/shaders/atmosphere_many.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 58c, table 2: light that has scattered more than once
layout(location = 0) in vec3 aPos;

void main()
{
    gl_Position = vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

#include "atmosphere.glsl"

void main()
{
    // x: height of the sun, y: height above the ground
    vec2 uv = gl_FragCoord.xy / 32.0;
    float sunUp = uv.x * 2.0 - 1.0;
    float height = uv.y * (TOP - GROUND);
    vec3 sun = vec3(sqrt(1.0 - sunUp * sunUp), sunUp, 0.0);

    // Average over directions that are spread evenly, in a spiral from pole to pole
    const int DIRECTIONS = 64;
    vec3 twice = vec3(0.0);
    vec3 again = vec3(0.0);
    for (int i = 0; i < DIRECTIONS; ++i)
    {
        float y = 1.0 - 2.0 * (float(i) + 0.5) / float(DIRECTIONS);
        float angle = 2.39996 * float(i);  // Golden angle
        float side = sqrt(1.0 - y * y);

        vec3 share;
        twice += March(vec3(side * cos(angle), y, side * sin(angle)), sun, height, 20, true, share) / float(DIRECTIONS);
        again += share / float(DIRECTIONS);
    }

    // Each further time gives the same share again: 1 + s + s^2 + s^3 + ... = 1 / (1 - s)
    FragColor = vec4(twice / (1.0 - again), 1.0);
}
```

`March()` does both jobs. For table 2, it spreads the light equally, and it cannot use table 2.

**Update `VizEngine/src/resources/shaders/atmosphere_sky.shader`:**

```diff
 {
     vec3 direction = SkyDirection(gl_FragCoord.xy, vec2(192.0, 108.0));

-    vec3 light = March(direction, u_SunDirection, VIEWER - GROUND, 32) * u_SunColor;
+    vec3 share;
+    vec3 light = March(direction, u_SunDirection, VIEWER - GROUND, 32, false, share) * u_SunColor;

     FragColor = vec4(light * u_Brightness, 1.0);
 }
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff


 		std::shared_ptr<Shader> m_TransmittanceShader;
+		std::shared_ptr<Shader> m_ManyShader;
 		std::shared_ptr<Shader> m_SkyShader;
 		std::shared_ptr<Shader> m_ScreenShader;

-		// The tables, see atmosphere.glsl
+		// The three tables, see atmosphere.glsl
 		std::shared_ptr<Texture> m_Transmittance;
+		std::shared_ptr<Texture> m_Many;
 		std::shared_ptr<Texture> m_SkyTable;
 		std::shared_ptr<Framebuffer> m_TransmittanceFramebuffer;
+		std::shared_ptr<Framebuffer> m_ManyFramebuffer;
 		std::shared_ptr<Framebuffer> m_SkyFramebuffer;

 		std::shared_ptr<Sky> m_Sky;
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 		try
 		{
 			m_TransmittanceShader = std::make_shared<Shader>("resources/shaders/atmosphere_transmittance.shader");
+			m_ManyShader = std::make_shared<Shader>("resources/shaders/atmosphere_many.shader");
 			m_SkyShader = std::make_shared<Shader>("resources/shaders/atmosphere_sky.shader");
 			m_ScreenShader = std::make_shared<Shader>("resources/shaders/atmosphere_screen.shader");
 		}
...
 		};
 		// The shaders repeat these sizes
 		createTable(256, 64, "Atmosphere transmittance", m_Transmittance, m_TransmittanceFramebuffer);
+		createTable(32, 32, "Atmosphere many times", m_Many, m_ManyFramebuffer);
 		createTable(192, 108, "Atmosphere sky", m_SkyTable, m_SkyFramebuffer);

 		m_Sky = std::make_shared<Sky>(nullptr, nullptr, nullptr);
...
 		renderer.DisableDepthTest();

 		// Each table needs the ones before it. No table may be readable while a shader writes into it,
-		// and they still are, from the last frame
-		for (int slot : { 0, 2 })
+		// and all three still are, from the last frame
+		for (int slot = 0; slot < 3; slot++)
 		{
 			glActiveTexture(GL_TEXTURE0 + slot);
 			glBindTexture(GL_TEXTURE_2D, 0);
...
 		quad.Render();
 		m_Transmittance->Bind(0);

+		m_ManyFramebuffer->Bind();
+		setAir(*m_ManyShader);
+		m_ManyShader->SetVec3("u_AtmosphereGround", a.GroundColor);
+		m_ManyShader->SetFloat("u_SunRadius", n.SunRadius);
+		quad.Render();
+		m_Many->Bind(1);
+
 		m_SkyFramebuffer->Bind();
 		setAir(*m_SkyShader);
 		m_SkyShader->SetVec3("u_AtmosphereGround", a.GroundColor);
```

| Scattered once | Scattered many times |
|---|---|
| ![The sun touches the sea, and the sky above it is dark and gray](../images/58c-once.png) | ![The same view, with a brighter and bluer sky](../images/58c-many.png) |

The sun is at 1 degree in both pictures. Look at the sky far from the sun.

---

## Step 5: The Light of the Sky

The sky should light the scene. We have everything for that since **Chapter 38**: a cubemap, a blurred map for diffuse light and one for reflections. But `CubemapUtils` compiles a shader and makes new textures for each call, and its shaders take about 36 ms on our GPU. That is fine for a photo, and too slow for a sun that you drag.

Two changes make it fast. We keep the shaders and textures. And the shaders get fewer samples:

**Update `VizEngine/src/resources/shaders/irradiance_convolution.shader`:**

```diff

 uniform samplerCube u_EnvironmentMap;

+// Fewer samples from a smaller picture give almost the same result (Chapter 58c)
+uniform float u_SampleDelta = 0.025;  // Angular step size
+uniform float u_SampleLevel = 0.0;    // Mip level
+
 const float PI = 3.14159265359;

 void main()
...
     up = normalize(cross(N, right));
     
     // Hemisphere sampling parameters
-    float sampleDelta = 0.025;  // Angular step size
     float nrSamples = 0.0;
     
     // Sample hemisphere aligned with N
-    for (float phi = 0.0; phi < 2.0 * PI; phi += sampleDelta)
+    for (float phi = 0.0; phi < 2.0 * PI; phi += u_SampleDelta)
     {
-        for (float theta = 0.0; theta < 0.5 * PI; theta += sampleDelta)
+        for (float theta = 0.0; theta < 0.5 * PI; theta += u_SampleDelta)
         {
             // Spherical to Cartesian (tangent space)
             vec3 tangentSample = vec3(
...
             // Sample environment and weight by cos(theta) * sin(theta)
             // cos(theta) = Lambert's law
             // sin(theta) = solid angle correction (more area near equator)
-            // Mip 0: texture() would pick a blurry mip where the basis turns quickly
-            irradiance += textureLod(u_EnvironmentMap, sampleVec, 0.0).rgb * 
+            // A fixed mip level: texture() would pick a blurry mip where the basis turns quickly
+            irradiance += textureLod(u_EnvironmentMap, sampleVec, u_SampleLevel).rgb * 
                           cos(theta) * sin(theta);
             nrSamples++;
         }
```

**Update `VizEngine/src/resources/shaders/prefilter_environment.shader`:**

```diff
 uniform samplerCube u_EnvironmentMap;
 uniform float u_Roughness;

+// Fewer samples need a smaller picture for a rough surface, or they show as dots (Chapter 58c)
+uniform int u_SampleCount = 1024;
+uniform float u_LevelAtFullRoughness = 0.0;  // Mip level
+
 const float PI = 3.14159265359;
-const uint SAMPLE_COUNT = 1024u;

 // ----------------------------------------------------------------------------
 // Van der Corput radical inverse (bit manipulation for low-discrepancy)
...
     vec3 prefilteredColor = vec3(0.0);
     float totalWeight = 0.0;
     
-    for (uint i = 0u; i < SAMPLE_COUNT; ++i)
+    uint sampleCount = uint(u_SampleCount);
+    for (uint i = 0u; i < sampleCount; ++i)
     {
-        vec2 Xi = Hammersley(i, SAMPLE_COUNT);
+        vec2 Xi = Hammersley(i, sampleCount);
         vec3 H = ImportanceSampleGGX(Xi, N, u_Roughness);
         vec3 L = normalize(2.0 * dot(V, H) * H - V);
         
...
         if (NdotL > 0.0)
         {
             // Sample environment at reflected direction
-            // Mip 0: texture() would pick a blurry mip where the basis turns quickly
-            prefilteredColor += textureLod(u_EnvironmentMap, L, 0.0).rgb * NdotL;
+            // A fixed mip level: texture() would pick a blurry mip where the basis turns quickly
+            prefilteredColor += textureLod(u_EnvironmentMap, L, u_Roughness * u_LevelAtFullRoughness).rgb * NdotL;
             totalWeight += NdotL;
         }
     }
```

**The old numbers are the default values** of the uniforms, so photos give the same result as before.

**Fewer samples need a smaller picture.** If 128 samples look at a large cubemap, they miss most of it. In a smaller mip level, each texel is already the average of many. That works because our sky is smooth. In a photo with a small bright sun, it would not be exact enough. With the sun at 40 degrees, the result differs from the slow way by 1.5 % in the mean.

**Create `VizEngine/src/resources/shaders/atmosphere_cubemap.shader`:**

```glsl
#shader vertex
#version 460 core

// Chapter 58c: the sky as a cubemap, for image-based lighting.
// The sun is not in it, because the directional light has its light already
layout(location = 0) in vec3 aPos;

out vec3 v_WorldPos;

uniform mat4 u_Projection;
uniform mat4 u_View;

void main()
{
    v_WorldPos = aPos;
    gl_Position = u_Projection * u_View * vec4(aPos, 1.0);
}


#shader fragment
#version 460 core

out vec4 FragColor;

in vec3 v_WorldPos;

#include "atmosphere.glsl"

void main()
{
    vec3 direction = normalize(v_WorldPos);
    bool isSky = asin(direction.y) > HORIZON;
    FragColor = vec4(texture(u_SkyTable, SkyUV(direction, isSky)).rgb, 1.0);
}
```

**The sun is not in the cubemap.** The directional light is the sun already. With the disk in the cubemap, the scene would get its light twice.

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h`:**

```diff
 	class Camera;
 	class Framebuffer;
 	class FullscreenQuad;
+	class Mesh;
 	class Renderer;
 	class Shader;
 	class Texture;
...
 		void Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad);

 		/**
-		 * Stands for the computed sky in an Environment. It has no maps yet, so it gives no light.
+		 * The computed sky for image-based lighting. Always the same object, Update() writes into its textures.
 		 */
 		const std::shared_ptr<Sky>& GetSky() const { return m_Sky; }

...
 	private:
 		bool CreateTextures();

+		// Draw a shader into one mip level of all six faces
+		void DrawFaces(Shader& shader, const Texture& cubemap, int level);

 		std::shared_ptr<Shader> m_TransmittanceShader;
 		std::shared_ptr<Shader> m_ManyShader;
 		std::shared_ptr<Shader> m_SkyShader;
+		std::shared_ptr<Shader> m_CubemapShader;
+		std::shared_ptr<Shader> m_IrradianceShader;
+		std::shared_ptr<Shader> m_PrefilterShader;
 		std::shared_ptr<Shader> m_ScreenShader;

 		// The three tables, see atmosphere.glsl
...
 		std::shared_ptr<Framebuffer> m_ManyFramebuffer;
 		std::shared_ptr<Framebuffer> m_SkyFramebuffer;

+		std::shared_ptr<Framebuffer> m_CubemapFramebuffer;
+		std::shared_ptr<Mesh> m_Cube;
 		std::shared_ptr<Sky> m_Sky;

 		// What the textures were made from
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 #include "Sky.h"
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/FullscreenQuad.h"
+#include "VizEngine/OpenGL/IndexBuffer.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
+#include "VizEngine/OpenGL/VertexArray.h"
 #include "VizEngine/Core/Camera.h"
+#include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Log.h"

 #include <glad/glad.h>
+#include <gtc/matrix_transform.hpp>
 #include <algorithm>
 #include <cmath>
 #include <exception>

 namespace VizEngine
 {
+	// Mip levels of the map for reflections, one per roughness. As in CubemapUtils (Chapter 38)
+	static constexpr int s_ReflectionLevels = 5;
+
 	/**
 	 * The component, translated into what atmosphere.glsl needs.
 	 */
...
 			m_TransmittanceShader = std::make_shared<Shader>("resources/shaders/atmosphere_transmittance.shader");
 			m_ManyShader = std::make_shared<Shader>("resources/shaders/atmosphere_many.shader");
 			m_SkyShader = std::make_shared<Shader>("resources/shaders/atmosphere_sky.shader");
+			m_CubemapShader = std::make_shared<Shader>("resources/shaders/atmosphere_cubemap.shader");
+			m_IrradianceShader = std::make_shared<Shader>("resources/shaders/irradiance_convolution.shader");
+			m_PrefilterShader = std::make_shared<Shader>("resources/shaders/prefilter_environment.shader");
 			m_ScreenShader = std::make_shared<Shader>("resources/shaders/atmosphere_screen.shader");
 		}
 		catch (const std::exception& e)
...
 			return;
 		}

+		m_Cube = Mesh::CreateCube();
 		m_IsValid = CreateTextures();
 	}

...
 		createTable(32, 32, "Atmosphere many times", m_Many, m_ManyFramebuffer);
 		createTable(192, 108, "Atmosphere sky", m_SkyTable, m_SkyFramebuffer);

-		m_Sky = std::make_shared<Sky>(nullptr, nullptr, nullptr);
-		m_SkyFramebuffer->Unbind();
+		auto createCubemap = [](int size, bool hasLevels, const char* name)
+		{
+			auto cubemap = std::make_shared<Texture>(size, true);
+			cubemap->SetName(name);
+			if (hasLevels)
+			{
+				glBindTexture(GL_TEXTURE_CUBE_MAP, cubemap->GetID());
+				glTexParameteri(GL_TEXTURE_CUBE_MAP, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
+				glGenerateMipmap(GL_TEXTURE_CUBE_MAP);
+				glBindTexture(GL_TEXTURE_CUBE_MAP, 0);
+			}
+			return cubemap;
+		};
+		m_Sky = std::make_shared<Sky>(createCubemap(128, true, "Atmosphere cubemap"),
+			createCubemap(32, false, "Atmosphere irradiance"), createCubemap(128, true, "Atmosphere reflections"));
+
+		// DrawFaces() attaches the faces, one after the other
+		m_CubemapFramebuffer = std::make_shared<Framebuffer>(128, 128);
+		m_CubemapFramebuffer->Bind();
+		m_CubemapFramebuffer->SetName("Atmosphere cubemap");
+		m_CubemapFramebuffer->Unbind();

 		if (!isComplete)
 			VP_CORE_ERROR("SkyAtmosphere: Framebuffers not complete!");
...
 		m_SkyShader->SetVec3("u_SunColor", sunColor);
 		m_SkyShader->SetFloat("u_Brightness", a.Brightness);
 		quad.Render();
+		m_SkyTable->Bind(2);
+
+		// The sky as a cubemap, with smaller and smaller versions of it
+		const Texture& cubemap = *m_Sky->GetCubemap();
+		m_CubemapFramebuffer->Bind();
+		m_CubemapShader->Bind();
+		m_CubemapShader->SetVec3("u_SunDirection", toSun);
+		DrawFaces(*m_CubemapShader, cubemap, 0);
+		cubemap.Bind(0);
+		glGenerateMipmap(GL_TEXTURE_CUBE_MAP);
+
+		// The two maps for image-based lighting (Chapter 38), with fewer samples from smaller versions.
+		// The computed sky has no small bright spots, so this is enough
+		m_IrradianceShader->Bind();
+		m_IrradianceShader->SetFloat("u_SampleDelta", 0.1f);
+		m_IrradianceShader->SetFloat("u_SampleLevel", 2.0f);
+		DrawFaces(*m_IrradianceShader, *m_Sky->GetIrradianceMap(), 0);
+
+		m_PrefilterShader->Bind();
+		m_PrefilterShader->SetInt("u_SampleCount", 128);
+		m_PrefilterShader->SetFloat("u_LevelAtFullRoughness", 4.0f);
+		for (int level = 0; level < s_ReflectionLevels; level++)
+		{
+			m_PrefilterShader->SetFloat("u_Roughness", level / static_cast<float>(s_ReflectionLevels - 1));
+			DrawFaces(*m_PrefilterShader, *m_Sky->GetPrefilteredMap(), level);
+		}

-		m_SkyFramebuffer->Unbind();
+		m_CubemapFramebuffer->Unbind();
 		renderer.EnableDepthTest();
 		renderer.PopViewport();
 	}

+	void SkyAtmosphere::DrawFaces(Shader& shader, const Texture& cubemap, int level)
+	{
+		// Forward and up for each face, as in CubemapUtils (Chapter 30)
+		static const glm::vec3 s_Forward[] = { { 1, 0, 0 }, { -1, 0, 0 }, { 0, 1, 0 }, { 0, -1, 0 }, { 0, 0, 1 }, { 0, 0, -1 } };
+		static const glm::vec3 s_Up[] = { { 0, -1, 0 }, { 0, -1, 0 }, { 0, 0, 1 }, { 0, 0, -1 }, { 0, -1, 0 }, { 0, -1, 0 } };
+
+		const int size = cubemap.GetWidth() >> level;
+		glViewport(0, 0, size, size);
+		shader.SetMatrix4fv("u_Projection", glm::perspective(glm::radians(90.0f), 1.0f, 0.1f, 10.0f));
+		m_Cube->Bind();
+		for (int face = 0; face < 6; face++)
+		{
+			shader.SetMatrix4fv("u_View", glm::lookAt(glm::vec3(0.0f), s_Forward[face], s_Up[face]));
+			glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0,
+				GL_TEXTURE_CUBE_MAP_POSITIVE_X + face, cubemap.GetID(), level);
+			glDrawElements(GL_TRIANGLES, m_Cube->GetIndexBuffer().GetCount(), GL_UNSIGNED_INT, nullptr);
+		}
+	}
+
 	void SkyAtmosphere::Render(const Camera& camera, Renderer& renderer, FullscreenQuad& quad)
 	{
 		if (!m_IsValid) return;
```

**`Mesh::CreateCube()`** gives us a cube without another list of 36 corners. Its faces are flat, and our shaders need only the direction to a point on them.

`m_Sky` now has its maps, and nothing in the renderer had to change. IBL and SSR are back.

---

## Step 6: Sunset and Night

The physical sky has two problems for somebody who wants to design a picture.

**The night is black.** That is correct: without the moon and without cities, it is many million times darker than the day. But nobody can play in it.

**The sunset has the opposite color of the sky.** That is our idea from the beginning, and it holds for every color. If you make the sky pink, the air takes the red away from the sunlight, and the sunset is green:

| `Sunset` 0 | `Sunset` 1 |
|---|---|
| ![A pink sky with a green sunset](../images/58c-style-physical.png) | ![The same pink sky with a golden sunset](../images/58c-style-sunset.png) |

Both pictures have a `SkyColor` of (1, 0.27, 0.6) and the sun at 3 degrees.

So the component gets three more fields. They are not physics, and the comments say so.

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 		float SunSize = 0.53f;                                // In degrees
 		float Brightness = 1.0f;                              // Of the sky and its light, not of the sun

+		// Physics decides about the color of the sunset, unless Sunset is above 0
+		glm::vec3 SunsetColor = glm::vec3(1.0f, 0.42f, 0.1f);
+		float Sunset = 0.0f;
+		glm::vec3 NightColor = glm::vec3(0.004f, 0.008f, 0.022f);
+
 		bool operator==(const Atmosphere&) const = default;
 	};

```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Field("Haze", &Atmosphere::Haze, { 0.0f, 10.0f })
 			.Color("GroundColor", &Atmosphere::GroundColor)
 			.Field("SunSize", &Atmosphere::SunSize, { 0.1f, 10.0f })
-			.Field("Brightness", &Atmosphere::Brightness, { 0.0f, 10.0f });
+			.Field("Brightness", &Atmosphere::Brightness, { 0.0f, 10.0f })
+			.Color("SunsetColor", &Atmosphere::SunsetColor)
+			.Field("Sunset", &Atmosphere::Sunset, { 0.0f, 1.0f })
+			.Color("NightColor", &Atmosphere::NightColor);
 		ComponentRegistry::Register<PostProcessing>("PostProcessing")
 			.Field("Exposure", &PostProcessing::Exposure, { 0.1f, 5.0f })
 			// The order of the numbers in tonemapping.shader
```

**Update `VizEngine/src/resources/shaders/atmosphere.glsl`:**

```diff
 uniform vec3 u_SunColor;          // Above the air
 uniform float u_SunRadius;        // As an angle, in radians

+uniform vec3 u_SunsetColor;       // Has a brightness of 1
+uniform float u_Sunset;           // 0 while the sun is high
+
 // ============================================================================
 // What is in the air
 // ============================================================================
...
     vec2 side = cos(angle) * sun + sin(angle) * vec2(-sun.y, sun.x);
     return vec3(cos(height) * side.x, sin(height), cos(height) * side.y);
 }
+
+// ============================================================================
+// Not physics: a sunset in the color that somebody wants. The brightness stays
+// ============================================================================
+vec3 TintSunset(vec3 light, vec3 direction)
+{
+    float height = abs(asin(clamp(direction.y, -1.0, 1.0)));
+    // Opposite the sun, rounding can give a little less than 0, and pow() would make NaN from it
+    float towardsSun = pow(max(0.5 + 0.5 * dot(direction, u_SunDirection), 0.0), 4.0);
+    float amount = u_Sunset * exp(-height / radians(14.0)) * mix(0.35, 1.0, towardsSun);
+    return mix(light, u_SunsetColor * dot(light, vec3(0.2126, 0.7152, 0.0722)), amount);
+}
```

**The brightness stays, only the color changes.** `dot()` with these three numbers gives the brightness that the eye sees. The effect is strongest near the horizon and near the sun, so it goes over into the sky without an edge.

**Update `VizEngine/src/resources/shaders/atmosphere_sky.shader`:**

```diff

 #include "atmosphere.glsl"

+uniform vec3 u_NightColor;  // Black during the day
 uniform float u_Brightness;

 void main()
...

     vec3 share;
     vec3 light = March(direction, u_SunDirection, VIEWER - GROUND, 32, false, share) * u_SunColor;
+    light = TintSunset(light, direction);
+
+    // Not physics either: brighter near the horizon, and darker on the ground
+    float height = asin(direction.y);
+    light += u_NightColor * (height > HORIZON ? 0.6 + 0.8 * exp(-max(height, 0.0) / radians(15.0)) : 0.3);

     FragColor = vec4(light * u_Brightness, 1.0);
 }
```

**Update `VizEngine/src/resources/shaders/atmosphere_screen.shader`:**

```diff
     float toSun = length(direction - u_SunDirection);  // Almost the angle, as it is small
     float edge = fwidth(toSun);
     float disk = 1.0 - smoothstep(u_SunRadius - edge, u_SunRadius + edge, toSun);
-    vec3 sun = Transmittance(VIEWER, direction.y) * u_SunColor;
+    vec3 sun = TintSunset(Transmittance(VIEWER, direction.y) * u_SunColor, direction);

     FragColor = vec4(color + sun * DISK_BRIGHTNESS * disk * sky, 1.0);
 }
```

**Update `VizEngine/src/VizEngine/Renderer/SkyAtmosphere.cpp`:**

```diff
 		glm::vec3 HazeScattering;
 		float HazeAbsorption;
 		float SunRadius;             // In radians
+		glm::vec3 SunsetColor;       // With a brightness of 1
+		float Sunset;                // 0 while the sun is high
+		glm::vec3 NightColor;        // Black during the day
 	};

 	// Files can contain any number
 	static Atmosphere Limit(Atmosphere a)
 	{
-		for (glm::vec3* color : { &a.SkyColor, &a.HazeColor, &a.GroundColor })
+		for (glm::vec3* color : { &a.SkyColor, &a.HazeColor, &a.GroundColor, &a.SunsetColor, &a.NightColor })
 			*color = glm::clamp(*color, 0.0f, 1.0f);
 		a.Air = glm::clamp(a.Air, 0.0f, 10.0f);
 		a.Haze = glm::clamp(a.Haze, 0.0f, 10.0f);
 		a.SunSize = glm::clamp(a.SunSize, 0.1f, 10.0f);
 		a.Brightness = glm::clamp(a.Brightness, 0.0f, 10.0f);
+		a.Sunset = glm::clamp(a.Sunset, 0.0f, 1.0f);
 		return a;
 	}

-	static AtmosphereNumbers GetNumbers(const Atmosphere& a)
+	static AtmosphereNumbers GetNumbers(const Atmosphere& a, const glm::vec3& toSun)
 	{
 		AtmosphereNumbers n;
 		n.AirScattering = a.SkyColor * a.Air * 0.0331f;
...
 		n.HazeScattering = a.HazeColor * a.Haze * 0.004f;
 		n.HazeAbsorption = 0.00044f * a.Haze;
 		n.SunRadius = glm::radians(0.5f * a.SunSize);
+
+		const float height = glm::degrees(std::asin(glm::clamp(toSun.y, -1.0f, 1.0f)));
+
+		// A black color has no brightness that we could bring to 1
+		const float brightness = glm::dot(a.SunsetColor, glm::vec3(0.2126f, 0.7152f, 0.0722f));
+		n.SunsetColor = brightness > 0.0f ? a.SunsetColor / brightness : glm::vec3(1.0f);
+		n.Sunset = brightness > 0.0f ? a.Sunset * (1.0f - glm::smoothstep(2.0f, 16.0f, height)) : 0.0f;
+
+		n.NightColor = a.NightColor * (1.0f - glm::smoothstep(-8.0f, 4.0f, height));
 		return n;
 	}

...

 	glm::vec3 SkyAtmosphere::GetSunlight(const Atmosphere& atmosphere, const glm::vec3& toSun)
 	{
-		const AtmosphereNumbers n = GetNumbers(Limit(atmosphere));
+		const AtmosphereNumbers n = GetNumbers(Limit(atmosphere), toSun);
 		constexpr float ground = 6360.0f;
 		constexpr float top = 6460.0f;

...

 		// Sunlight() in atmosphere.glsl: the disk sets slowly
 		light *= glm::smoothstep(-n.SunRadius, n.SunRadius, toSun.y);
-		return light;
+
+		// TintSunset() in atmosphere.glsl, in the direction of the sun
+		const float height = std::abs(std::asin(glm::clamp(toSun.y, -1.0f, 1.0f)));
+		const float brightness = glm::dot(light, glm::vec3(0.2126f, 0.7152f, 0.0722f));
+		return glm::mix(light, n.SunsetColor * brightness, n.Sunset * std::exp(-height / glm::radians(14.0f)));
 	}

 	void SkyAtmosphere::Update(const Atmosphere& atmosphere, const glm::vec3& toSun, const glm::vec3& sunColor,
...
 		m_LastShaderCount = Shader::GetBuildCount();

 		const Atmosphere a = Limit(atmosphere);
-		const AtmosphereNumbers n = GetNumbers(a);
+		const AtmosphereNumbers n = GetNumbers(a, toSun);
 		auto setAir = [&](Shader& shader)
 		{
 			shader.Bind();
...
 		m_SkyShader->SetFloat("u_SunRadius", n.SunRadius);
 		m_SkyShader->SetVec3("u_SunDirection", toSun);
 		m_SkyShader->SetVec3("u_SunColor", sunColor);
+		m_SkyShader->SetVec3("u_SunsetColor", n.SunsetColor);
+		m_SkyShader->SetFloat("u_Sunset", n.Sunset);
+		m_SkyShader->SetVec3("u_NightColor", n.NightColor);
 		m_SkyShader->SetFloat("u_Brightness", a.Brightness);
 		quad.Render();
 		m_SkyTable->Bind(2);
...
 	{
 		if (!m_IsValid) return;

-		const AtmosphereNumbers n = GetNumbers(Limit(m_LastAtmosphere));
+		const Atmosphere a = Limit(m_LastAtmosphere);
+		const AtmosphereNumbers n = GetNumbers(a, m_LastToSun);

 		// Without its position, the camera only turns
 		const glm::mat4 view = glm::mat4(glm::mat3(camera.GetViewMatrix()));
...
 		m_ScreenShader->SetVec3("u_SunDirection", m_LastToSun);
 		m_ScreenShader->SetVec3("u_SunColor", m_LastSunColor);
 		m_ScreenShader->SetFloat("u_SunRadius", n.SunRadius);
+		m_ScreenShader->SetVec3("u_SunsetColor", n.SunsetColor);
+		m_ScreenShader->SetFloat("u_Sunset", n.Sunset);

 		renderer.SetDepthFunc(GL_LEQUAL);  // The largest depth is allowed
 		renderer.SetDepthMask(false);
```

**The night begins before the sun is down.** It fades in from 4 degrees above the horizon to 8 degrees below. It is a color of the sky, so the cubemap has it too, and the scene gets a weak blue light.

**The sunlight gets the same tint**, in C++. A golden sunset with green light on the objects would look wrong.

A night sky is a very slow change between two dark colors, and a display has only 256 steps. So you would see wide bands. A little noise hides them:

**Update `VizEngine/src/resources/shaders/tonemapping.shader`:**

```diff

     // Apply gamma correction (linear -> sRGB)
     vec3 srgbColor = pow(ldrColor, vec3(1.0 / u_Gamma));
+
+    // The display has only 256 steps, which shows as bands in a dark sky. Noise of half a step
+    // up or down hides them (Chapter 58c)
+    float noise = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
+    srgbColor += (noise - 0.5) / 255.0;
     
     FragColor = vec4(srgbColor, 1.0);
 }
```

This is called **dithering**. The noise is smaller than one step of the display, so you cannot see it. But a value between two steps now gives a mix of both, and the eye takes the average. It changes every picture of the engine by at most one step of 255.

**Update `Tests/src/SkyAtmosphereTests.cpp`:**

```diff
 	space.Haze = 0.0f;
 	CheckColor(SunlightAt(5.0f, space), glm::vec3(1.0f));
 }
+
+TEST_CASE("The sunset color changes a low sun, but not a high one")
+{
+	Atmosphere pink;
+	pink.SunsetColor = { 1.0f, 0.2f, 0.6f };
+	CHECK(SunlightAt(2.0f, pink) == SunlightAt(2.0f));  // The amount is still 0
+
+	pink.Sunset = 1.0f;
+	CHECK(SunlightAt(2.0f, pink).b > SunlightAt(2.0f, pink).g);
+	CHECK(SunlightAt(40.0f, pink) == SunlightAt(40.0f));
+
+	pink.SunsetColor = glm::vec3(0.0f);
+	CHECK(SunlightAt(2.0f, pink) == SunlightAt(2.0f));
+}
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

1. **Turn the sun.** Open **Lighting** and drag the second number of **Direction** slowly from -1 to 0.3. The sky, the shadows, the sunlight and the reflections in the gold sphere change together. After the sunset, only the lamp and a weak blue light are left.
2. **Change the air.** Select **Environment** in **Scene Objects**. More **Haze** makes the lower sky pale and the glow around the sun stronger. **Air** at 5 is a thick atmosphere, in which even a high sun is orange. With **Air** and **Haze** at 0, you are on the moon.
3. **Make it your own.** Set **SkyColor** to a pink and lower the sun until it touches the horizon. Then move **Sunset** from 0 to 1, and choose a **SunsetColor**.
4. **A large sun.** Set **SunSize** to 10.
5. **No sun.** Select **Sun** and clear **Active**. It is night.
6. **The photo is still there.** Switch **Environment** off and **Dusk Environment** on.
7. **Edit the sky while it runs.** Open `atmosphere.glsl`, change `8.0` in `AirAt()` to `40.0` and save. The sky and the light on the objects change at once. The sunlight does not: its function is in C++.

---

## What does it cost?

Measured on an NVIDIA RTX 5080, in the Sandbox:

| What | GPU time |
|---|---|
| A frame in which nothing has changed: **Atmosphere** in the statistics | 0.004 ms |
| A frame in which the sun has moved | 1.9 ms |
| The sky on the screen, 1280x720 | 0.003 ms |

Of the 1.9 ms, the three tables take about 0.2 ms (measured in a test program), and the cubemap with its two maps takes the rest. We moved the sun in each of 6000 frames. The time and the memory stayed the same.

We also measured a test program on a very small GPU, the one inside an AMD Ryzen processor (Radeon 610M). There, the third table shows its value. With a ray of 32 steps for each pixel, a picture of 1920x1080 took 36 ms. From the table, it took 1 ms.

---

## Limits of the Method

- **No fog over distance.** Mountains far away should get blue. Our objects are too near for that.
- **We always look from 200 m**, wherever the camera is. You cannot fly out of the atmosphere.
- **Shadows at a low sun** get longer than the area of the shadow map, and end there.
- **The ground is an even sphere.** The sky knows nothing about our sea. It has its own ground, with one color.
- **The night has no stars and no moon.**
- **The instanced cubes** have a fixed weak light of their own. At this exposure, they glow in the night.
- **One sun.** With two directional lights, only the first one counts.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The whole picture is black for some colors of the sky | One texel is not a number. The cubemap spreads it over the scene, and bloom over the screen | `max(LossAt(...), 1e-9)` in `March()` |
| Colored blocks in the sky | A shader reads the table that it writes | Take the tables off their units before you draw, and bind each one when it is finished |
| The sky is right, but nothing changes when you edit `atmosphere.glsl` | The tables are not computed again | Compare `Shader::GetBuildCount()` |
| Rings around the sun, or a blurred horizon | `SkyUV()` and `SkyDirection()` do not fit together | One must be the exact inverse of the other, with the half texels |
| The picture goes black when the sun is exactly above | `normalize()` of a horizontal direction with length 0 | The test for `sunLength` in `SkyDirection()` |
| The evening is much too bright | The sun is in the cubemap, or `Diffuse` was made orange by hand | Leave `Diffuse` white. The air makes it orange |
| `Atmosphere` does nothing | There is no `Environment` on the same entity | Add one |

---

## Milestone

**Chapter 58c Complete — Sky and Atmosphere**

At this point, your engine has:

**A sky that follows the sun**, with the color of the sunlight and the image-based light from the same formula.

**Three tables** that are computed only after a change, so that the sky costs almost nothing in all other frames.

**Style fields**: every color of the sky can be changed in the inspector, with a sunset and a night that physics would not give you.

**Four more tests**, for the light of the sun.

---

## Exercises

1. **Another planet.** Make three skies without a line of C++: one with very thin air, one full of dust, and one that cannot exist on Earth. Write down which field you changed for which effect. *Check:* move the sun from noon to the horizon in each of them. Explain why the color near the sun changes so differently.
2. **Fog.** Mix the color of a fragment with a color of the horizon, the more the farther away it is: `1.0 - exp(-distance * density)`. Begin with the Forward path. *Check:* with a density of 0 the picture is the same as before. Then look at the objects, the sky and the glass one after the other: which of them get fog, and which should?

---

## What's Next

The sun moves when you drag it. In a game, it should move by itself, and the night should have something to look at.

**Chapter 58d: Day and Night** turns the sun, and adds stars, a moon and moonlight.

> **Next:** [Chapter 58d: Day and Night](58d_DayAndNight.md)

> **Previous:** [Chapter 58b: Environment](58b_Environment.md)

> **Index:** [Table of Contents](INDEX.md)
