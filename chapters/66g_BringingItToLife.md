\newpage

# Chapter 66g: Bringing It to Life

The game from the last chapter has all its rules, and it feels dead. In this chapter, we do not touch a single rule. We only add movement that nobody needs: a duck that stretches, somebody who waits for it, wind outside of the window, a flame that is not quiet, and a camera that comes along. All of it is about 160 lines, and it changes more than anything that we have done to the lighting.

---

## Introduction

Play the game once more, and watch how the duck lands. It stops from one moment to the next. Nothing in the world does that. A thing that lands bends, and a living thing also moves when it has nothing to do.

Your eye knows this. It has looked at moving things for your whole life, and it notices when something is wrong, long before you can say what it is.

**This chapter's solution**: six small behaviours or changes. Each one is a sine or a curve, and none of them changes who wins. The idea to keep is this one:

> **What only looks good must never change the rules. Then you can add as much of it as you like.**

---

## What We're Building

![The living room with the shadow of fern leaves on floor and rug. Three ducklings on the rug look at the big duck](../images/66g-life.png)

| Class / File | Description |
|---|---|
| **Duck** update | Stretches, lands, breathes and looks around. |
| **Duckling**, **ducklings.prefab** | Three ducklings that wait on the rug. |
| **Sway** | Moves an entity a little around its place. |
| **garden.prefab** | Fern outside of the window. We only see its shadow. |
| **car.prefab** update, **night_car.prefab** | Cars that rattle, and headlights for the night. |
| **Flicker** | The light of a flame. |
| **FollowDuck** | A camera that goes a part of the way with the duck, and shakes. |

---

## Background

### Squash and stretch

This is the oldest rule of cartoons. A ball that flies fast is drawn long, and a ball that hits the ground is drawn flat. But if you only make it longer, it seems to grow. It has to become thinner at the same time, so that the **volume stays the same**.

If an object gets $h$ times as high, and $w$ times as wide in both other directions, its volume changes by

$$
h \cdot w \cdot w
$$

This must be 1, so

$$
w = \frac{1}{\sqrt{h}}
$$

In words: twice as high means 0.71 times as wide. This one line makes the difference between something soft and something that changes its size.

### Never the same twice

A sine is perfect for breathing and swinging. But it has a problem: it repeats. After a few seconds, you see the machine behind it. The trick is to put two waves together whose speeds do not fit:

$$
\sin(t) + \frac{1}{2} \sin(2.3\,t)
$$

The first one comes back after 6.28 seconds, the second one after 2.73. Together, they need more than a minute until they are where they were. Nobody watches a leaf for that long.

### Which function?

Things that belong to the rules move in `OnFixedUpdate()`, or in a coroutine with `NextStep` (**Chapter 63b**). They have to be the same on each computer. What only looks good has no such duty. It can move in `OnUpdate()`, once for each picture. Then it is perfectly smooth without `SmoothMotion`.

| | Rules | Looks |
|---|---|---|
| Runs in | Fixed steps | `OnUpdate()` |
| Between two steps | `SmoothMotion` | Not needed |
| Others may read it | Yes | Better not |

The stretching of the duck is the exception. It is a part of the hop, and the hop is a coroutine with fixed steps.

---

## Step 1: A Duck That Is Not Made of Stone

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 // Chapter 65b: The engine draws. What is left is the game.
 // Chapter 66d: The game is a library, and the player starts it.
 // Chapter 66f: A Tiny Complete Game — a duck has to cross the street.
+// Chapter 66g: Life — nothing in the room stands still.

 #include <VizEngine.h>
 #include <cmath>
...
 	void OnStart() override
 	{
 		m_FirstRow = Get<Transform>().Position.z;
+		m_Scale = Get<Transform>().Scale;
 		Run(Play());
 	}

...
 		if (IsHit) return;  // The car sends it in every step
 		IsHit = true;
 		StopAll();  // Also in the middle of a hop
+		Stretch(1.0f);
 		Run(Fly(hit.Speed));
 	}

...
 		return glm::vec3(0.0f, 0.0f, wish.y > 0.0f ? 1.0f : -1.0f);
 	}

+	// Higher and thinner, or lower and wider. The volume stays the same
+	void Stretch(float height)
+	{
+		const float width = 1.0f / std::sqrt(height);
+		Get<Transform>().Scale = m_Scale * glm::vec3(width, height, width);
+	}
+
+	// Breathes, and looks around
+	void Wait(float time)
+	{
+		Stretch(1.0f + 0.03f * std::sin(5.0f * time));
+		Get<Transform>().Rotation.y = m_Direction + 0.35f * std::sin(1.3f * time) * std::sin(0.7f * time);
+	}
+
 	Task Play()
 	{
+		m_Direction = Get<Transform>().Rotation.y;
+		float waiting = 0.0f;
 		while (!HasArrived)
 		{
 			co_await NextStep{};
 			const glm::vec3 step = ReadStep();
 			const glm::vec3 to = Get<Transform>().Position + step;
-			if (step == glm::vec3(0.0f) || std::abs(to.x) > Side || to.z < m_FirstRow) continue;
+			if (step == glm::vec3(0.0f) || std::abs(to.x) > Side || to.z < m_FirstRow)
+			{
+				Wait(waiting += static_cast<float>(GameClock::StepTime));
+				continue;
+			}

 			HasMoved = true;
 			co_await Hop(step);
 			HasArrived = Get<Transform>().Position.z > -0.5f;  // The rug begins there
+			waiting = 0.0f;
 			while (ReadStep() != glm::vec3(0.0f)) co_await NextStep{};  // One press, one hop
 		}
 	}
...
 	Task Hop(glm::vec3 step)
 	{
 		const glm::vec3 from = Get<Transform>().Position;
-		Get<Transform>().Rotation.y = std::atan2(-step.z, step.x);  // The model looks along +x
+		m_Direction = std::atan2(-step.z, step.x);  // The model looks along +x
+		Get<Transform>().Rotation.y = m_Direction;
 		for (float t = 0.0f; t < 1.0f; t += static_cast<float>(GameClock::StepTime) / HopTime)
 		{
 			Get<Transform>().Position = from + step * t;
 			Get<Transform>().Position.y = from.y + Height * 4.0f * t * (1.0f - t);
+			Stretch(1.0f + 0.25f * std::abs(1.0f - 2.0f * t));  // The faster, the longer. At the top, it is slow
 			co_await NextStep{};
 		}
 		Get<Transform>().Position = from + step;  // Exactly on the cell again
+
+		for (float t = 0.0f; t < 1.0f; t += static_cast<float>(GameClock::StepTime) / 0.1f)
+		{
+			Stretch(0.7f + 0.3f * t);  // It lands
+			co_await NextStep{};
+		}
+		Stretch(1.0f);
 	}

 	// Back to the row where it has started, with two somersaults
...
 	}

 	float m_FirstRow = 0.0f;
+	float m_Direction = 0.0f;
+	glm::vec3 m_Scale = glm::vec3(1.0f);
 };

 // Drives along x. At the end of its lane, it comes back on the other side
```

**`Stretch()`** is the formula from above. `m_Scale` is the scale from the scene file. We multiply it each time, and never the last result. Otherwise, small errors would add up, and the duck would slowly change.

**In the hop**, the height follows the speed. The path is a parabola, so the duck is fast at the beginning and at the end, and stands still for a moment at the top. `std::abs(1 - 2t)` is exactly that: 1, then 0, then 1.

**After the hop**, the duck is flat, with 0.7 of its height, and gets up in a tenth of a second. This is the only change that you can feel in your fingers. The next hop has to wait for it. If you want to be strict, it is a change of the rules. We have tried it with and without, and with it, each hop has some weight.

**`Wait()`** runs in each step without a hop. The duck breathes, 3% up and down, about once per second. And it looks around, sometimes a little and sometimes more, because two waves are multiplied. For this, it has to remember its real direction, or it would slowly turn away.

**When it is hit**, it gets its normal form back. The hit can come in the middle of a landing.

| In the air | Landing |
|---|---|
| ![The duck, longer and thinner than usual](../images/66g-stretch.png) | ![The duck, flat and wide](../images/66g-land.png) |

---

## Step 2: Somebody Is Waiting

Why does the duck cross the street? Until now, because the rules say so. A better reason costs one behaviour.

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 // Chapter 66g: Life — nothing in the room stands still.

 #include <VizEngine.h>
+#include <algorithm>
 #include <cmath>

 using namespace VizEngine;  // Nobody includes this file, so the names cannot get in the way of others
...
 	}
 };

+// Waits on the rug for the duck, and is happy when it comes
+struct Duckling : public Behaviour
+{
+	void OnStart() override
+	{
+		m_Scale = Get<Transform>().Scale;
+		m_Time = Get<Transform>().Position.x;  // Not all three at the same time
+	}
+
+	void OnUpdate(float deltaTime) override
+	{
+		Transform& transform = Get<Transform>();
+		bool isHappy = false;
+		for (auto [entity, duck, place] : GetScene().GetRegistry().view<Duck, Transform>().each())
+		{
+			isHappy = duck.HasArrived;
+			transform.Rotation.y = std::atan2(transform.Position.z - place.Position.z, place.Position.x - transform.Position.x);
+		}
+
+		m_Time += deltaTime * (isHappy ? 9.0f : 3.0f);
+		const bool isRestless = std::sin(0.23f * m_Time) > 0.5f;
+		const float jump = (isHappy ? 1.0f : isRestless ? 0.4f : 0.0f) * std::max(0.0f, std::sin(m_Time));
+		transform.Position.y = 0.45f * jump;
+
+		const float height = 1.0f + 0.25f * jump + 0.03f * std::sin(1.5f * m_Time);
+		transform.Scale = m_Scale * glm::vec3(1.0f / std::sqrt(height), height, 1.0f / std::sqrt(height));
+	}
+
+private:
+	float m_Time = 0.0f;
+	glm::vec3 m_Scale = glm::vec3(1.0f);
+};
+
 // The rules of the game, from top to bottom
 struct Level : public Behaviour
 {
...
 	ComponentRegistry::Register<Car>("Car")
 		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
 		.Field("Range", &Car::Range, { 1.0f, 50.0f });
+	ComponentRegistry::Register<Duckling>("Duckling");
 	ComponentRegistry::Register<Level>("Level")
 		.Field("Next", &Level::Next);
 }
```

**They look at the duck** all the time. `atan2()` gives the angle from one point to another. This is the strongest effect in the whole chapter. Wherever you hop, three heads turn after you.

**They are restless, but only sometimes.** The slow wave decides if they jump at all, and the fast one is the jump. `std::max(0, sin)` cuts off the lower half of the wave. So a duckling jumps, stands for the same time, and jumps again.

**They are happy when the duck arrives.** It is the same movement, three times as fast and more than twice as high. The game does not have to say "well done". You see it.

**Create `../DuckDuckRun/assets/prefabs/ducklings.prefab`:**

```json
{
  "Version": 2,
  "Materials": [],
  "Entities": [
    {
      "ID": "66f00000-0000-4000-8000-000000000300",
      "Components": {
        "Name": { "Value": "Ducklings" },
        "Transform": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000301",
      "Parent": "66f00000-0000-4000-8000-000000000300",
      "Components": {
        "Name": { "Value": "Duckling 1" },
        "Transform": { "Position": [ 1.5, 0.0, 1.6 ], "Scale": [ 0.003, 0.003, 0.003 ] },
        "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" },
        "Duckling": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000302",
      "Parent": "66f00000-0000-4000-8000-000000000300",
      "Components": {
        "Name": { "Value": "Duckling 2" },
        "Transform": { "Position": [ 2.4, 0.0, 1.2 ], "Scale": [ 0.0026, 0.0026, 0.0026 ] },
        "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" },
        "Duckling": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000303",
      "Parent": "66f00000-0000-4000-8000-000000000300",
      "Components": {
        "Name": { "Value": "Duckling 3" },
        "Transform": { "Position": [ 3.1, 0.0, 1.9 ], "Scale": [ 0.0028, 0.0028, 0.0028 ] },
        "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" },
        "Duckling": {}
      }
    }
  ]
}
```

It is the model of the duck, about half as big. The three sizes are a little different, and so are the distances. Three equal ones in a row would look like a shop.

Both levels get them. The rug is at the same place in both, so the entry is the same too:

**Update `../DuckDuckRun/assets/scenes/level1.scene`:**

```diff
         "Transform": { "Position": [ 5.0, 0.0, -1.0 ], "Rotation": [ 0.0, 180.0, 0.0 ] },
         "Car": { "Speed": -2.5 }
       }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000009",
+      "Prefab": "assets/prefabs/ducklings.prefab",
+      "Components": {
+        "Name": { "Value": "Ducklings" },
+        "Transform": { "Position": [ 0.0, 0.03, 0.0 ] }
+      }
     }
   ]
 }
```

**Update `../DuckDuckRun/assets/scenes/level2.scene`:**

```diff
         "Transform": { "Position": [ 7.0, 0.0, -1.0 ], "Rotation": [ 0.0, 180.0, 0.0 ] },
         "Car": { "Speed": -4.0 }
       }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000009",
+      "Prefab": "assets/prefabs/ducklings.prefab",
+      "Components": {
+        "Name": { "Value": "Ducklings" },
+        "Transform": { "Position": [ 0.0, 0.03, 0.0 ] }
+      }
     }
   ]
 }
```

![The duck on the rug. The three ducklings jump, each one at another height](../images/66g-joy.png)

---

## Step 3: Wind

The floor is the biggest thing in the picture, and nothing happens on it. But we already have a window that nobody sees. So let us put a plant behind it that nobody sees either.

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 	glm::vec3 m_Scale = glm::vec3(1.0f);
 };

+// Moves a little around the place that it has in the file
+struct Sway : public Behaviour
+{
+	glm::vec3 Move = glm::vec3(0.0f);  // In meters
+	glm::vec3 Turn = glm::vec3(0.0f);  // In radians, in the file in degrees
+	float Speed = 1.0f;
+
+	void OnStart() override
+	{
+		m_Position = Get<Transform>().Position;
+		m_Rotation = Get<Transform>().Rotation;
+		m_Time = static_cast<float>(entt::to_integral(GetEntity()) % 100);  // Each one begins somewhere else
+	}
+
+	void OnUpdate(float deltaTime) override
+	{
+		m_Time += deltaTime * Speed;
+		const float wave = std::sin(m_Time) + 0.5f * std::sin(2.3f * m_Time);
+		Get<Transform>().Position = m_Position + Move * wave;
+		Get<Transform>().Rotation = m_Rotation + Turn * wave;
+	}
+
+private:
+	float m_Time = 0.0f;
+	glm::vec3 m_Position = glm::vec3(0.0f);
+	glm::vec3 m_Rotation = glm::vec3(0.0f);
+};
+
 // The rules of the game, from top to bottom
 struct Level : public Behaviour
 {
...
 		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
 		.Field("Range", &Car::Range, { 1.0f, 50.0f });
 	ComponentRegistry::Register<Duckling>("Duckling");
+	ComponentRegistry::Register<Sway>("Sway")
+		.Field("Move", &Sway::Move)
+		.Degrees("Turn", &Sway::Turn)
+		.Field("Speed", &Sway::Speed, { 0.0f, 50.0f });
 	ComponentRegistry::Register<Level>("Level")
 		.Field("Next", &Level::Next);
 }
```

**`Sway`** remembers the place from the file, and moves around it. `Move` and `Turn` say how far, for each axis. It knows nothing about plants, and we will use it again in the next step.

**Each one begins at another time.** Otherwise, all twigs would swing together, like soldiers. We take the number of the entity. It is not really random, but it is different for each one, and that is enough.

The plant is seven twigs with 59 pairs of leaves, made from flat spheres. It is a long list again:

```bash
# Windows
curl.exe -L -o ..\DuckDuckRun\assets\prefabs\garden.prefab https://github.com/altpsyche/vis-psyche-docs/raw/d54b18b2d3ca86687b2ee44e70e1203a97b5b980/files/DuckDuckRun/assets/prefabs/garden.prefab

# Linux
curl -L -o ../DuckDuckRun/assets/prefabs/garden.prefab https://github.com/altpsyche/vis-psyche-docs/raw/d54b18b2d3ca86687b2ee44e70e1203a97b5b980/files/DuckDuckRun/assets/prefabs/garden.prefab
```

Only the twigs have a `Sway`, seven in total. The leaves are children, and go along. Each twig turns by a few degrees around the point where it begins, so its tip moves the most, as in reality.

**Update `../DuckDuckRun/assets/scenes/level1.scene`:**

```diff
         "Name": { "Value": "Ducklings" },
         "Transform": { "Position": [ 0.0, 0.03, 0.0 ] }
       }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000010",
+      "Prefab": "assets/prefabs/garden.prefab",
+      "Components": {
+        "Name": { "Value": "Garden" }
+      }
     }
   ]
 }
```

**Update `../DuckDuckRun/assets/scenes/level2.scene`:**

```diff
         "Name": { "Value": "Ducklings" },
         "Transform": { "Position": [ 0.0, 0.03, 0.0 ] }
       }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000010",
+      "Prefab": "assets/prefabs/garden.prefab",
+      "Components": {
+        "Name": { "Value": "Garden" }
+      }
     }
   ]
 }
```

| Before | After |
|---|---|
| ![The floor with the straight shadows of the window](../images/66f-level1.png) | ![The same floor. Shadows of fern leaves lie on the parquet and the rug](../images/66g-life.png) |

A picture cannot show the best part: the shadows move. From one second to the next, there is a world outside of the room.

It is also the best place for something like this. If a leaf were in the picture, everybody would see that it is a flat sphere. A shadow only needs the right outline.

---

## Step 4: Toy Cars

A toy car on a wooden floor is not quiet. Its body shakes a little. We have a behaviour for that:

**Update `../DuckDuckRun/assets/prefabs/car.prefab`:**

```diff
       "Components": {
         "Name": { "Value": "Body" },
         "Transform": { "Position": [ 0.0, -0.04, 0.0 ], "Rotation": [ 90.0, 90.0, 0.0 ], "Scale": [ 0.0042, 0.0042, 0.0042 ] },
-        "MeshRenderer": { "Mesh": "assets/ToyCar.glb#mesh/0", "Material": "assets/ToyCar.glb#material/0" }
+        "MeshRenderer": { "Mesh": "assets/ToyCar.glb#mesh/0", "Material": "assets/ToyCar.glb#material/0" },
+        "Sway": { "Move": [ 0.0, 0.006, 0.0 ], "Turn": [ 0.0, 0.0, 0.6 ], "Speed": 17.0 }
       }
     }
   ]
```

It is the same `Sway` as for the plant, 14 times as fast and very small: 6 mm up and down, and 0.6 degrees to the sides. It is on the child with the model, and not on the root. The root belongs to the rules, because `Car` compares its position with the duck. This is the border from the beginning of the chapter, in the middle of a prefab.

At night, a car needs lights:

```bash
# Windows
copy ..\DuckDuckRun\assets\prefabs\car.prefab ..\DuckDuckRun\assets\prefabs\night_car.prefab

# Linux
cp ../DuckDuckRun/assets/prefabs/car.prefab ../DuckDuckRun/assets/prefabs/night_car.prefab
```

**Update `../DuckDuckRun/assets/prefabs/night_car.prefab`:**

```diff
         "MeshRenderer": { "Mesh": "assets/ToyCar.glb#mesh/0", "Material": "assets/ToyCar.glb#material/0" },
         "Sway": { "Move": [ 0.0, 0.006, 0.0 ], "Turn": [ 0.0, 0.0, 0.6 ], "Speed": 17.0 }
       }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000102",
+      "Parent": "66f00000-0000-4000-8000-000000000100",
+      "Components": {
+        "Name": { "Value": "Headlights" },
+        "Transform": { "Position": [ 1.35, 0.3, 0.0 ] },
+        "PointLight": { "Diffuse": [ 5.0, 3.9, 2.4 ], "Constant": 1.0, "Linear": 0.0, "Quadratic": 3.0, "Range": 3.5 }
+      }
     }
   ]
 }
```

It is a point light, 1.35 m in front of the middle of the car and 0.3 m above the floor. A real headlight is a cone. We have none, but on the floor you see a bright spot that runs in front of the car, and your head adds the rest.

In `level2.scene`, all 15 cars use the new prefab. Replace `car.prefab` with `night_car.prefab` in your text editor, or let a program do it:

```bash
# Windows (PowerShell)
(Get-Content ..\DuckDuckRun\assets\scenes\level2.scene) -replace 'prefabs/car.prefab', 'prefabs/night_car.prefab' | Set-Content ..\DuckDuckRun\assets\scenes\level2.scene

# Linux
sed -i 's|prefabs/car.prefab|prefabs/night_car.prefab|' ../DuckDuckRun/assets/scenes/level2.scene
```

![The street at night. In front of each car, there is a small pool of warm light on the parquet](../images/66g-night.png)

Now the lights also help the player: at night, you see a car coming before you see the car.

---

## Step 5: A Flame

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 	glm::vec3 m_Rotation = glm::vec3(0.0f);
 };

+// The light of a flame. Two waves that do not fit together never look the same
+struct Flicker : public Behaviour
+{
+	float Strength = 0.12f;  // Part of the light
+
+	void OnStart() override { m_Diffuse = Get<PointLight>().Diffuse; }
+
+	void OnUpdate(float deltaTime) override
+	{
+		m_Time += deltaTime;
+		const float wave = std::sin(9.0f * m_Time) * std::sin(5.3f * m_Time) + 0.5f * std::sin(23.0f * m_Time);
+		Get<PointLight>().Diffuse = m_Diffuse * (1.0f + Strength * wave);
+	}
+
+private:
+	float m_Time = 0.0f;
+	glm::vec3 m_Diffuse = glm::vec3(0.0f);
+};
+
 // The rules of the game, from top to bottom
 struct Level : public Behaviour
 {
...
 		.Field("Move", &Sway::Move)
 		.Degrees("Turn", &Sway::Turn)
 		.Field("Speed", &Sway::Speed, { 0.0f, 50.0f });
+	ComponentRegistry::Register<Flicker>("Flicker")
+		.Field("Strength", &Flicker::Strength, { 0.0f, 1.0f });
 	ComponentRegistry::Register<Level>("Level")
 		.Field("Next", &Level::Next);
 }
```

**Update `../DuckDuckRun/assets/prefabs/oil_lamp.prefab`:**

```diff
       "Components": {
         "Name": { "Value": "Light" },
         "Transform": { "Position": [ 0.0, 3.3, -0.6 ] },
-        "PointLight": { "Diffuse": [ 34.0, 14.0, 4.0 ], "Constant": 1.0, "Linear": 0.0, "Quadratic": 0.25, "Range": 30.0 }
+        "PointLight": { "Diffuse": [ 34.0, 14.0, 4.0 ], "Constant": 1.0, "Linear": 0.0, "Quadratic": 0.25, "Range": 30.0 },
+        "Flicker": {}
       }
     }
   ]
```

These are three waves. Two are multiplied, so the flame is quiet for a moment and then restless again. The third one is a fast shiver. The light changes by less than a fifth. You will hardly notice it when you look at it, but you notice when it is missing. If you can clearly see the flicker, it is too much, and after ten minutes it is annoying.

---

## Step 6: The Camera

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 #include <VizEngine.h>
 #include <algorithm>
 #include <cmath>
+#include <optional>

 using namespace VizEngine;  // Nobody includes this file, so the names cannot get in the way of others

...
 	glm::vec3 m_Diffuse = glm::vec3(0.0f);
 };

+// The camera goes a part of the way with the duck, and shakes when a car hits it
+struct FollowDuck : public Behaviour
+{
+	float Part = 0.35f;   // 0: stands still, 1: the duck stays at its place in the picture
+	float Shake = 0.25f;  // In meters
+
+	void OnStart() override { m_Home = Get<Transform>().Position; }
+
+	void OnUpdate(float deltaTime) override
+	{
+		for (auto [entity, duck, place] : GetScene().GetRegistry().view<Duck, Transform>().each())
+		{
+			const glm::vec3 position(place.Position.x, 0.0f, place.Position.z);
+			if (!m_Start) m_Start = position;
+			if (!duck.IsHit)
+				m_Way += (Part * (position - *m_Start) - m_Way) * (1.0f - std::exp(-3.0f * deltaTime));
+			else
+				m_SinceHit += deltaTime;
+		}
+
+		const float shake = m_SinceHit > 0.0f ? Shake * std::exp(-6.0f * m_SinceHit) : 0.0f;
+		Get<Transform>().Position = m_Home + m_Way
+			+ shake * glm::vec3(std::sin(61.0f * m_SinceHit), std::sin(47.0f * m_SinceHit), 0.0f);
+	}
+
+private:
+	glm::vec3 m_Home = glm::vec3(0.0f);
+	std::optional<glm::vec3> m_Start;
+	glm::vec3 m_Way = glm::vec3(0.0f);
+	float m_SinceHit = 0.0f;
+};
+
 // The rules of the game, from top to bottom
 struct Level : public Behaviour
 {
...
 		.Field("Speed", &Sway::Speed, { 0.0f, 50.0f });
 	ComponentRegistry::Register<Flicker>("Flicker")
 		.Field("Strength", &Flicker::Strength, { 0.0f, 1.0f });
+	ComponentRegistry::Register<FollowDuck>("FollowDuck")
+		.Field("Part", &FollowDuck::Part, { 0.0f, 1.0f })
+		.Field("Shake", &FollowDuck::Shake, { 0.0f, 1.0f });
 	ComponentRegistry::Register<Level>("Level")
 		.Field("Next", &Level::Next);
 }
```

**Update `../DuckDuckRun/assets/scenes/level1.scene`:**

```diff
       "Components": {
         "Name": { "Value": "Camera" },
         "Transform": { "Position": [ 0.0, 11.6, -14.4 ], "Rotation": [ 38.0, 0.0, 0.0 ] },
-        "CameraLens": { "FOV": 34.0 }
+        "CameraLens": { "FOV": 34.0 },
+        "FollowDuck": {}
       }
     },
     {
```

**Update `../DuckDuckRun/assets/scenes/level2.scene`:**

```diff
       "Components": {
         "Name": { "Value": "Camera" },
         "Transform": { "Position": [ 0.0, 13.2, -17.0 ], "Rotation": [ 41.0, 0.0, 0.0 ] },
-        "CameraLens": { "FOV": 34.0 }
+        "CameraLens": { "FOV": 34.0 },
+        "FollowDuck": {}
       }
     },
     {
```

**It goes a third of the way.** With `Part` at 1, the duck would stand still in the picture, and the room would jump below it with each hop. With 0, the camera is a photo. A third is enough to feel that somebody is watching.

**It is late on purpose.** In each frame, the camera goes a part of what is left. The part comes from `std::exp()`, and not from a fixed number such as 0.05. With a fixed number, the camera would be faster on a computer with more frames per second. After the time $t$, the part that is *left* is

$$
e^{-3t}
$$

After half a second, it is 22%, and after one second 5%. Two short frames leave as much as one long one, because $e^{-3a} \cdot e^{-3b} = e^{-3(a + b)}$.

**The height of the duck is left out.** The camera should not jump with each hop.

**When a car hits**, the camera stands still and shakes, 25 cm at the beginning and almost nothing after half a second. It does not follow the flying duck, because then the duck would hardly seem to fly.

---

## Build and Run

```bash
# Windows
cd ..\DuckDuckRun
cmake --build build --config Debug
build\bin\Debug\Player.exe build\bin\Debug\DuckDuckRun.paths.json

# Linux
cd ../DuckDuckRun
cmake --build build
./build/bin/Player build/bin/DuckDuckRun.paths.json
```

The finished game has its own repository: [DuckDuckRun](https://github.com/altpsyche/DuckDuckRun/tree/6fe43b257a488fb642848d547bd73c8ecd6a627f). The link shows it exactly as it is at the end of this chapter, so you can compare your files if something does not work. The models and photos are not in it. Its README lists where to get them, as **Chapter 66f** does.

### Check it

1. **Wait.** Do not press anything for ten seconds. The duck breathes and looks around, the ducklings look at it and hop now and then, and the shadows of the leaves swing.
2. **Hop to the left and right.** The ducklings turn their heads, and the camera comes along, a little late.
3. **Get hit.** The picture shakes for a moment.
4. **Arrive.** The ducklings jump for joy.
5. **Pause.** Everything stands still: the wind, the flame, the ducklings. All of it uses the time of the game (**Chapter 63**), so nobody had to think of the pause.
6. **The rules are the same.** Set the field `Enabled` of the behaviours `Sway`, `Duckling`, `Flicker` and `FollowDuck` to `false` in the files. The game can be won and lost exactly as before.

### What does it cost?

Measured in a debug build with an RTX 5080, in a window of 1280 x 720:

| | Level 1 | Level 2 |
|---|---|---|
| The game of Chapter 66f | 2.5 ms | 2.9 ms |
| With everything from this chapter | 4.0 ms | 4.4 ms |
| Without the garden | 2.7 ms | 3.1 ms |
| Without the headlights | | 4.3 ms |

**The garden costs 1.3 ms, more than half of the whole game before.** And you do not even see it. It has 133 entities, and each leaf is drawn on its own into the shadow map. The 15 lights that everybody notices cost 0.1 ms. You cannot guess this. Measure it.

It could be much cheaper. All leaves have the same mesh and the same material, which is exactly what instancing is for (**Chapter 35**). A scene file has no words for it yet.

---

## Limits of the Method

- **Every behaviour writes to `Transform`.** `Sway` and `Duckling` on the same entity would overwrite each other. Whoever writes last wins. If you need both, put one of them on a parent.
- **`Sway` knows no wind.** The twigs swing next to each other, but no gust runs through all of them.
- **The shadow of the garden is exact.** In reality, the shadow of a leaf that is 20 m away is soft, because the sun is not a point.
- **The headlight is a ball of light and not a cone.** It also shines backwards, on the front of its own car.
- **The ducklings are not in danger.** They stand on the rug, where no car drives. If they followed the duck over the street, somebody would have to answer some hard questions.
- **Movement is not for everybody.** A shaking picture makes some people feel sick. A finished game has a switch for it. Here, it is the field `Shake`.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The duck gets smaller and smaller | The scale is multiplied with its last value | Multiply the one from `OnStart()` |
| All twigs swing together | `m_Time` begins at 0 for all | Begin with something that is different for each one |
| The duck is hit a little too early or too late | `Sway` is on the root of the prefab, so it moves the box of the rules | Put it on the child with the model |
| The model of the car disappears or lies on its side | `Turn` was meant in degrees, but the field is registered without `.Degrees()` | Register it as in Step 3 |
| The camera is at the wrong place after a change of the scene | `m_Home` is from `OnStart()` | Change the scene file and not the running camera |
| Everything looks nervous | Too much of everything | Halve all numbers, and halve them again |

---

## Milestone

**Chapter 66g Complete — Bringing It to Life**

At this point, you have:

**A duck with weight**, that stretches, lands and breathes.

**A reason to cross the street**, with three heads that turn after you.

**A world outside of the picture**, made from seven twigs that nobody sees.

**A border between rules and looks**, so that you can add more without breaking the game.

This is also the end of **Part XIV**. When it began, the scene was made in C++ code, and each change needed a new program. Now a scene is a file with entities, prefabs, materials and a sky. The logic is in behaviours, in a library that can change while the game runs. And there is a game that proves it.

---

## Exercises

1. **A gust of wind.** Give `Sway` a field `Gust`. Every few seconds, a wave of stronger movement should run over all twigs, from one side to the other, and not at the same moment. *Check:* look at the shadows on the floor. You can say from which side the wind comes.
2. **The king is afraid.** Let the white chess king tremble when a car is near. It needs a way to know that, but the car must not know anything about kings. *Check:* it stands still as long as no car is within 2.5 m, and the file of the car does not change.
3. **Less for more people.** Add an action `Calm` to the keys. It switches the shaking and the following of the camera off and on. *Check:* the key works in the middle of a level and in a pause, and the setting survives a new try.

---

## What's Next

You have placed ducklings and lamps with numbers in a text file. You changed a number, started the game, looked, and changed it again. Everything that a real editor needs is there, except the editor.

**Part XV: Editor** builds it. It becomes a program with docked panels, and a play mode: when you stop the game, your scene is as you left it. But an editor shows more than one picture, for example the scene and the game next to each other, and our renderer is made for one window. **Chapter 67: Views** changes that first.

> **Next:** [Chapter 67: Views](67_Views.md)

> **Previous:** [Chapter 66f: A Tiny Complete Game](66f_ATinyCompleteGame.md)

> **Index:** [Table of Contents](INDEX.md)
