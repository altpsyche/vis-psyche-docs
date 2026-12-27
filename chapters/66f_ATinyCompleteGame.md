\newpage

# Chapter 66f: A Tiny Complete Game

An engine is proven by a game. In this chapter, MyGame becomes one, and gets a real name, **DuckDuckRun**: a rubber duck has to cross a street of toy cars on the floor of a living room. It has a goal, a way to lose, two levels and an end. We do not add a single line to the engine. Whatever is missing goes on a list, and that list is as useful as the game.

---

## Introduction

Start MyGame. A duck jumps on a gray ground, forever. It is nice to look at for ten seconds. Why is it not a game?

- You cannot do anything.
- Nothing can go wrong.
- It never ends.

The engine has everything for the opposite: keys with names (**Chapter 64**), fixed steps (**Chapter 63b**), behaviours that wait (**Chapter 66c**), messages (**Chapter 66b**), prefabs (**Chapter 60**) and a runtime that changes scenes (**Chapter 65**). But so far, each of them was tried alone, in a scene that was made for it. We do not know if they work *together*.

**This chapter's solution**: a complete game that needs all of them, and is small enough to read in one go. Its C++ file has 200 lines. The idea to keep is this one:

> **A game is a small story with rules. Write the story from top to bottom in one place, and let everything else only report what has happened.**

---

## What We're Building

![A living room floor in late sunlight. Toy cars drive in four lanes over wooden parquet. A yellow duck stands in front of them, and behind them is a red rug with old books, two chess pieces and a baseball](../images/66f-level1.png)

| Class / File | Description |
|---|---|
| **room.prefab**, **chess_pieces.prefab** | The living room, used by both levels. |
| **car.prefab**, **oil_lamp.prefab** | A toy car that drives, and a lamp for the night. |
| **Duck** | The player. One key press is one hop. |
| **Car** | Drives along its lane, and notices when the duck is in its way. |
| **Hit** | A message from a car to the duck. |
| **Level** | The rules: wait, win or lose, show a text, load the next scene. |
| **level1.scene**, **level2.scene** | The two levels. The second one needs no new code. |

All of it is in the folder of the game. The repository of the engine does not change in this chapter.

---

## Background

### The rules

Write down the rules before you write code. If they do not fit on a small piece of paper, the first game is too big. Ours are:

1. The duck starts in front of the street. The rug behind it is the goal.
2. One key press is one hop, and one hop is exactly one meter.
3. If a car touches the duck, the level begins again.
4. After the first level comes the second one. After that, you have won, and you see how many tries you needed.

Rule 2 makes the game simple to build and to play. The duck stands on **cells** of one meter, and each lane is one row of cells. "Is the duck in the first lane?" has a clear answer at any time, except in the short moment of the hop. It also makes each hop a decision, and decisions are what a game is made of.

### Who knows what?

The most important question is not how the duck hops, but which part of the program knows what:

```mermaid
flowchart LR
    K["Keys"] --> D["Duck<br/>hops, flies away"]
    C["Car<br/>drives"] -->|Hit| D
    D -->|"IsHit, HasArrived"| L["Level<br/>text, tries, next scene"]
    L -->|SwitchScene| S["The scene<br/>from its file"]
```

- A **car** knows that it has touched the duck. It does not know what that means.
- The **duck** knows what happens to a duck that was hit. It does not know that this ends the level.
- The **level** knows the rules. It does not know how a duck hops or what a car is.

Each arrow goes in one direction. You can throw away the cars and send `Hit` from a falling book, and nothing else changes.

### Losing without cleaning up

When the duck is hit, everything has to go back to its place: the duck, all cars, the text. You could write a function that resets each of them. Then you add something new to the game, forget it in this function, and have a mistake that only shows after the first try.

There is a better way, and we have it already. The file of the scene *is* the first moment of the level. So we load it again. `SwitchScene()` with the name of the open scene does this, and nothing can be forgotten.

Is that not slow? No. The models and textures belong to `Assets`, and they stay loaded, because the new scene has its models before the unused ones are removed (**Chapter 56**).

---

## Step 1: A Name, and Things for the Room

"MyGame" was a good name for a program that only had to start. A real game deserves a real one. Close the player, and rename the folder and the two files with the old name. The `build` folder goes, because CMake writes the whole path of a project into it:

```bash
# Windows
move ..\MyGame ..\DuckDuckRun
move ..\DuckDuckRun\MyGame.vizproject ..\DuckDuckRun\DuckDuckRun.vizproject
move ..\DuckDuckRun\src\MyGame.cpp ..\DuckDuckRun\src\DuckDuckRun.cpp
rmdir /s /q ..\DuckDuckRun\build

# Linux
mv ../MyGame ../DuckDuckRun
mv ../DuckDuckRun/MyGame.vizproject ../DuckDuckRun/DuckDuckRun.vizproject
mv ../DuckDuckRun/src/MyGame.cpp ../DuckDuckRun/src/DuckDuckRun.cpp
rm -r ../DuckDuckRun/build
```

**Update `../DuckDuckRun/CMakeLists.txt`:**

```diff
 cmake_minimum_required(VERSION 3.21)
-project(MyGame LANGUAGES C CXX)
+project(DuckDuckRun LANGUAGES C CXX)

 # The folder of the engine. Give it once: cmake -S . -B build -DVIZPSYCHE_DIR=<path to vis-psyche>
...
 add_subdirectory(${VIZPSYCHE_DIR} vis-psyche)

-vizpsyche_add_game(MyGame MyGame.vizproject src/MyGame.cpp)
+vizpsyche_add_game(DuckDuckRun DuckDuckRun.vizproject src/DuckDuckRun.cpp)
```

**Update `../DuckDuckRun/DuckDuckRun.vizproject`:**

```diff
 {
-  "name": "My Game",
+  "name": "DuckDuckRun",
   "assets": "assets",
```

This name is in the title of the window. It is also the name of the folder of the user (**Chapter 55**), so the window and the settings begin with their first values again. Now build everything once under the new name:

```bash
# Windows
cd ..\DuckDuckRun
cmake -B build -DVIZPSYCHE_DIR=../VizPsyche
cmake --build build --config Debug
cd ..\VizPsyche

# Linux
cd ../DuckDuckRun
cmake -B build -DVIZPSYCHE_DIR=../VizPsyche
cmake --build build
cd ../VizPsyche
```

No engine file mentions the game, so none has to change. That is the reward for **Chapter 55**.

### Things for the room

A game is also what it looks like. This one takes place on the floor of a living room, seen by somebody who plays with toys.

The car is from the Khronos samples. Two photos of a living room, which serve as the light and the reflections, are from Poly Haven. Both are CC0:

```bash
# Windows
mkdir ..\DuckDuckRun\assets\prefabs ..\DuckDuckRun\assets\polyhaven
curl.exe -L -o ..\DuckDuckRun\assets\ToyCar.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/ToyCar/glTF-Binary/ToyCar.glb
curl.exe -L -o ..\DuckDuckRun\assets\polyhaven\lythwood_lounge_1k.hdr https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/lythwood_lounge_1k.hdr
curl.exe -L -o ..\DuckDuckRun\assets\polyhaven\lythwood_room_1k.hdr https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/lythwood_room_1k.hdr

# Linux
mkdir -p ../DuckDuckRun/assets/prefabs ../DuckDuckRun/assets/polyhaven
curl -L -o ../DuckDuckRun/assets/ToyCar.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/ToyCar/glTF-Binary/ToyCar.glb
curl -L -o ../DuckDuckRun/assets/polyhaven/lythwood_lounge_1k.hdr https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/lythwood_lounge_1k.hdr
curl -L -o ../DuckDuckRun/assets/polyhaven/lythwood_room_1k.hdr https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/lythwood_room_1k.hdr
```

If a link to a photo does not work, take it from its page: [lythwood_lounge](https://polyhaven.com/a/lythwood_lounge) and [lythwood_room](https://polyhaven.com/a/lythwood_room), with **1K** and **HDR**.

The other things are sets. Download each one as in **Chapter 56b**, with **1K** and **glTF**, and unpack it into a folder with its name in `../DuckDuckRun/assets/polyhaven/`:

| Set | For |
|---|---|
| [herringbone_parquet](https://polyhaven.com/a/herringbone_parquet) | The floor |
| [quatrefoil_jacquard_fabric](https://polyhaven.com/a/quatrefoil_jacquard_fabric) | The rug |
| [book_encyclopedia_set_01](https://polyhaven.com/a/book_encyclopedia_set_01) | The books |
| [chess_set](https://polyhaven.com/a/chess_set) | Chess pieces |
| [baseball_01](https://polyhaven.com/a/baseball_01) | A ball |
| [vintage_oil_lamp](https://polyhaven.com/a/vintage_oil_lamp) | The lamp of the second level |

All of it together is about 31 MB. As before, it is only decoration. Without it, the game works and is very pink. With sets of your own, it is *your* room.

The room itself is a prefab, and the four chess pieces in front are another one. They are long lists of positions, so download them:

```bash
# Windows
curl.exe -L -o "../DuckDuckRun/assets/prefabs/#1.prefab" "https://github.com/altpsyche/vis-psyche-docs/raw/d54b18b2d3ca86687b2ee44e70e1203a97b5b980/files/DuckDuckRun/assets/prefabs/{room,chess_pieces}.prefab"

# Linux
curl -L -o "../DuckDuckRun/assets/prefabs/#1.prefab" "https://github.com/altpsyche/vis-psyche-docs/raw/d54b18b2d3ca86687b2ee44e70e1203a97b5b980/files/DuckDuckRun/assets/prefabs/{room,chess_pieces}.prefab"
```

Open `room.prefab`. Three things in it are worth a look.

**A model can be taken apart.** The set of books is one file with 20 books. Each book is a mesh with two parts, the cover and the pages. The prefab uses them one by one, with the names from **Chapter 56**: `#mesh/3` is the cover of the fourth book, `#mesh/3/1` is its paper.

**All things have their real size, times eleven.** The files of Poly Haven are in meters, and a book is 24 cm high. The duck should be about as high as a cell is wide. So the whole room is eleven times bigger than in reality, and a book is 2.6 m high. A duck that is smaller than a book is believable. If each thing had a scale of its own, you would feel that something is wrong, without knowing what.

**The window is not in the picture.** It is ten gray cubes on the left side, outside of what the camera sees. Four of them are the wall around a hole, and six are the bars. They are there for one reason, their shadow. This is the cheapest beautiful thing in the whole chapter. A shadow tells you about a window, a wall and a sunny evening, and none of them has to look good.

---

## Step 2: The First Level

**Create `../DuckDuckRun/assets/scenes/level1.scene`:**

```json
{
  "Version": 2,
  "Camera": "66f00000-0000-4000-8000-000000000001",
  "Materials": [],
  "Entities": [
    {
      "ID": "66f00000-0000-4000-8000-000000000001",
      "Components": {
        "Name": { "Value": "Camera" },
        "Transform": { "Position": [ 0.0, 11.6, -14.4 ], "Rotation": [ 38.0, 0.0, 0.0 ] },
        "CameraLens": { "FOV": 34.0 }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000002",
      "Components": {
        "Name": { "Value": "Look" },
        "Environment": { "Sky": "assets/polyhaven/lythwood_lounge_1k.hdr", "IBLIntensity": 0.45 },
        "PostProcessing": { "BloomThreshold": 1.2, "BloomIntensity": 0.05 }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000003",
      "Components": {
        "Name": { "Value": "Sun" },
        "DirectionalLight": { "Direction": [ -0.72, -0.6, 0.28 ], "Diffuse": [ 9.0, 6.6, 4.2 ] }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000004",
      "Prefab": "assets/prefabs/room.prefab",
      "Components": {
        "Name": { "Value": "Room" }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000005",
      "Prefab": "assets/prefabs/chess_pieces.prefab",
      "Components": {
        "Name": { "Value": "Chess Pieces" },
        "Transform": { "Position": [ 0.0, 0.0, -6.3 ] }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000006",
      "Components": {
        "Name": { "Value": "Duck" },
        "Transform": { "Position": [ 0.0, 0.0, -5.0 ], "Rotation": [ 0.0, -90.0, 0.0 ], "Scale": [ 0.0054, 0.0054, 0.0054 ] },
        "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" }
      }
    }
  ]
}
```

The IDs only have to be different from each other in this file. If you write a scene by hand, you can simply count.

The light needs some words, because it decides if the picture is beautiful:

- **One strong light, and its opposite.** The sun is warm and low. Its three numbers go from 9.0 to 4.2, so it is more than twice as red as blue. The photo of the room fills the shadows, with an `IBLIntensity` of only 0.45. With 1.0, the shadows would be nearly as bright as the sun, and the picture would be flat.
- **The sun comes from the side.** Its shadows run across the picture, and you see the shape of each thing. From behind the camera, the shadows would hide behind the things that cast them.
- **The camera looks down by 38 degrees.** Lower is more dramatic, but then the cars hide the lanes behind them. This is a game, and the player has to see where it is safe. `FOV` is 34, less than the usual 45. It makes the lanes more parallel, as if you looked from further away.

The project should start with this scene:

**Update `../DuckDuckRun/DuckDuckRun.vizproject`:**

```diff
   "name": "DuckDuckRun",
   "assets": "assets",
-  "startScene": "assets/scenes/duck.scene"
+  "startScene": "assets/scenes/level1.scene"
 }
```

The old scene is not needed any more:

```bash
# Windows
del ..\DuckDuckRun\assets\scenes\duck.scene

# Linux
rm ../DuckDuckRun/assets/scenes/duck.scene
```

Start the player with DuckDuckRun. You do not have to build again, because no code has changed:

![The room without cars. The duck stands alone on the parquet, in the shadow of a window bar](../images/66f-room.png)

---

## Step 3: One Press, One Hop

First, the keys. Until now, the game had none.

**Create `../DuckDuckRun/assets/input.json`:**

```json
{
  "Hop": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, { "up": "Up", "down": "Down", "left": "Left", "right": "Right" }, "LeftStick" ] }
}
```

One action with three ways to use it: letters, arrows and a gamepad.

Now the code. `Spin` and the old `Hop` go, and a player comes. It is a new file from the first line to the last:

**Replace `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```cpp
// DuckDuckRun/src/DuckDuckRun.cpp
// Chapter 65b: The engine draws. What is left is the game.
// Chapter 66d: The game is a library, and the player starts it.
// Chapter 66f: A Tiny Complete Game — a duck has to cross the street.

#include <VizEngine.h>
#include <cmath>

using namespace VizEngine;  // Nobody includes this file, so the names cannot get in the way of others

// The player. It stands on cells of one meter, and hops from one to the next
struct Duck : public Behaviour
{
	float Height = 0.5f;   // Of a hop, in meters
	float HopTime = 0.2f;  // In seconds
	float Side = 5.0f;     // So far it can go to the left and to the right

	void OnStart() override
	{
		m_FirstRow = Get<Transform>().Position.z;
		Run(Play());
	}

private:
	// The camera looks along +z, so the right side of the picture is -x
	static glm::vec3 ReadStep()
	{
		const glm::vec2 wish = Engine::Get().GetActions().GetVector("Hop");
		if (glm::length(wish) < 0.5f) return glm::vec3(0.0f);
		if (std::abs(wish.x) > std::abs(wish.y))
			return glm::vec3(wish.x > 0.0f ? -1.0f : 1.0f, 0.0f, 0.0f);
		return glm::vec3(0.0f, 0.0f, wish.y > 0.0f ? 1.0f : -1.0f);
	}

	Task Play()
	{
		while (true)
		{
			co_await NextStep{};
			const glm::vec3 step = ReadStep();
			const glm::vec3 to = Get<Transform>().Position + step;
			if (step == glm::vec3(0.0f) || std::abs(to.x) > Side || to.z < m_FirstRow) continue;

			co_await Hop(step);
			while (ReadStep() != glm::vec3(0.0f)) co_await NextStep{};  // One press, one hop
		}
	}

	Task Hop(glm::vec3 step)
	{
		const glm::vec3 from = Get<Transform>().Position;
		Get<Transform>().Rotation.y = std::atan2(-step.z, step.x);  // The model looks along +x
		for (float t = 0.0f; t < 1.0f; t += static_cast<float>(GameClock::StepTime) / HopTime)
		{
			Get<Transform>().Position = from + step * t;
			Get<Transform>().Position.y = from.y + Height * 4.0f * t * (1.0f - t);
			co_await NextStep{};
		}
		Get<Transform>().Position = from + step;  // Exactly on the cell again
	}

	float m_FirstRow = 0.0f;
};

VP_GAME(SceneRuntime&)
{
	ComponentRegistry::Register<Duck>("Duck")
		.Field("Height", &Duck::Height, { 0.0f, 3.0f })
		.Field("HopTime", &Duck::HopTime, { 0.05f, 2.0f })
		.Field("Side", &Duck::Side, { 0.0f, 20.0f });
}
```

**`Play()` is the whole life of the duck.** Read it aloud: wait for a step, look for a wish, hop, wait until the key is up, and again. Without a coroutine, you would need a variable for "is hopping", one for "how far", one for "from where", and one for "has released the key". Here, the place in the function says all of it.

**`Hop()` is a task of its own**, and `Play()` waits for it with `co_await` (**Chapter 66c**). It gets `step` by value. A reference would point to a variable that may be gone when the coroutine goes on.

**During a hop, the duck does not listen.** That is a rule, not an accident. The place where it lands is always the place that the player has decided. The loop after the hop waits until the key is up. Without it, a held key would carry the duck over the street, and nobody would have to think.

**`Position.y`** is the parabola from **Chapter 66d**. At `t = 0.5`, the bracket is 0.25, and 4 times 0.25 is 1. So `Height` is really the height.

**Right is -x.** The camera looks along +z, and then +x is on the left side of the picture. Everybody gets this wrong once. It is easy to see and easy to turn around.

The duck in the scene gets the behaviour. It moves in fixed steps, so it also needs `SmoothMotion` from **Chapter 63b**:

**Update `../DuckDuckRun/assets/scenes/level1.scene`:**

```diff
       "Components": {
         "Name": { "Value": "Duck" },
         "Transform": { "Position": [ 0.0, 0.0, -5.0 ], "Rotation": [ 0.0, -90.0, 0.0 ], "Scale": [ 0.0054, 0.0054, 0.0054 ] },
-        "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" }
+        "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" },
+        "SmoothMotion": {},
+        "Duck": {}
       }
     }
   ]
```

Build DuckDuckRun, start the player, and hop around. The duck cannot leave the picture to the sides, and it cannot go back behind its first row. But the rug does not mean anything yet, and there is nothing to be afraid of.

![The duck in the air above the parquet, with its shadow on the floor next to it](../images/66f-hop.png)

---

## Step 4: Cars

A car drives along x. When it leaves the picture on one side, it comes back on the other. So we never create or remove one while the game runs, and a lane is always the same: if you wait, the same gap comes again. The player can learn it.

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 	float m_FirstRow = 0.0f;
 };

+// Drives along x. At the end of its lane, it comes back on the other side
+struct Car : public Behaviour
+{
+	float Speed = 2.0f;   // Meters per second. Negative: to -x
+	float Range = 11.0f;  // Half of the lane
+
+	void OnFixedUpdate(float step) override
+	{
+		glm::vec3& position = Get<Transform>().Position;
+		position.x += Speed * step;
+		if (std::abs(position.x) > Range && position.x * Speed > 0.0f)
+		{
+			position.x -= std::copysign(2.0f * Range, Speed);
+			GetScene().SkipSmoothing(GetEntity());  // It has not driven back through the picture
+		}
+	}
+};
+
 VP_GAME(SceneRuntime&)
 {
 	ComponentRegistry::Register<Duck>("Duck")
 		.Field("Height", &Duck::Height, { 0.0f, 3.0f })
 		.Field("HopTime", &Duck::HopTime, { 0.05f, 2.0f })
 		.Field("Side", &Duck::Side, { 0.0f, 20.0f });
+	ComponentRegistry::Register<Car>("Car")
+		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
+		.Field("Range", &Car::Range, { 1.0f, 50.0f });
 }
```

**Why `-=`, and not `= -Range`?** The car is a little bit behind the end when we notice it. How much depends on its speed. If we threw this rest away, each car would lose a few centimeters in each round, fast cars more than slow ones. The gaps in a lane stay the same only if nothing is lost.

**`position.x * Speed > 0`** asks if the car drives *away* from the middle. Without it, a car that somebody has placed outside of the lane would jump there and back in every step.

**`SkipSmoothing()`** is the function from **Chapter 63b** for things that do not move, but appear somewhere else. Leave it out, and for one short moment you see the car in the middle of the picture, on its way back.

The prefab has two entities. The root drives, and the model is below it:

**Create `../DuckDuckRun/assets/prefabs/car.prefab`:**

```json
{
  "Version": 2,
  "Materials": [],
  "Entities": [
    {
      "ID": "66f00000-0000-4000-8000-000000000100",
      "Components": {
        "Name": { "Value": "Car" },
        "Transform": {},
        "SmoothMotion": {},
        "Car": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000101",
      "Parent": "66f00000-0000-4000-8000-000000000100",
      "Components": {
        "Name": { "Value": "Body" },
        "Transform": { "Position": [ 0.0, -0.04, 0.0 ], "Rotation": [ 90.0, 90.0, 0.0 ], "Scale": [ 0.0042, 0.0042, 0.0042 ] },
        "MeshRenderer": { "Mesh": "assets/ToyCar.glb#mesh/0", "Material": "assets/ToyCar.glb#material/0" }
      }
    }
  ]
}
```

The model lies on its side and is 380 units long, so its own entity turns it, makes it small and puts it on the floor. The root stays clean: its x is the direction in which the car drives. `ToyCar.glb` also has a cloth and a glass. We only use `#mesh/0`, the car.

Nine cars in four lanes. Each one is a link, a place and a speed:

**Update `../DuckDuckRun/assets/scenes/level1.scene`:**

```diff
         "SmoothMotion": {},
         "Duck": {}
       }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000021",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 1" },
+        "Transform": { "Position": [ -8.0, 0.0, -4.0 ] },
+        "Car": { "Speed": 2.0 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000022",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 2" },
+        "Transform": { "Position": [ -1.0, 0.0, -4.0 ] },
+        "Car": { "Speed": 2.0 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000023",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 3" },
+        "Transform": { "Position": [ 6.0, 0.0, -4.0 ] },
+        "Car": { "Speed": 2.0 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000024",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 4" },
+        "Transform": { "Position": [ -4.0, 0.0, -3.0 ], "Rotation": [ 0.0, 180.0, 0.0 ] },
+        "Car": { "Speed": -3.0 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000025",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 5" },
+        "Transform": { "Position": [ 4.0, 0.0, -3.0 ], "Rotation": [ 0.0, 180.0, 0.0 ] },
+        "Car": { "Speed": -3.0 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000026",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 6" },
+        "Transform": { "Position": [ -7.0, 0.0, -2.0 ] },
+        "Car": { "Speed": 4.0 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000027",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 7" },
+        "Transform": { "Position": [ 1.0, 0.0, -2.0 ] },
+        "Car": { "Speed": 4.0 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000028",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 8" },
+        "Transform": { "Position": [ -9.0, 0.0, -1.0 ], "Rotation": [ 0.0, 180.0, 0.0 ] },
+        "Car": { "Speed": -2.5 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000029",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 9" },
+        "Transform": { "Position": [ -2.0, 0.0, -1.0 ], "Rotation": [ 0.0, 180.0, 0.0 ] },
+        "Car": { "Speed": -2.5 }
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000030",
+      "Prefab": "assets/prefabs/car.prefab",
+      "Components": {
+        "Name": { "Value": "Car 10" },
+        "Transform": { "Position": [ 5.0, 0.0, -1.0 ], "Rotation": [ 0.0, 180.0, 0.0 ] },
+        "Car": { "Speed": -2.5 }
+      }
     }
   ]
 }
```

Cars with a negative speed are turned by 180 degrees, so that they do not drive backwards. All cars of a lane have the same speed. If one were faster, it would drive through the others one day.

Build, and start. The street is alive, and the duck walks through the cars like a ghost.

---

## Step 5: Hit

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff

 using namespace VizEngine;  // Nobody includes this file, so the names cannot get in the way of others

+// A message to the duck: a car is where you are
+struct Hit
+{
+	float Speed = 0.0f;  // Of the car
+};
+
 // The player. It stands on cells of one meter, and hops from one to the next
 struct Duck : public Behaviour
 {
 	float Height = 0.5f;   // Of a hop, in meters
 	float HopTime = 0.2f;  // In seconds
 	float Side = 5.0f;     // So far it can go to the left and to the right
+	glm::vec3 HalfSize = glm::vec3(0.25f, 0.0f, 0.2f);  // For the cars. No height, because it stands on its position

 	void OnStart() override
 	{
 		m_FirstRow = Get<Transform>().Position.z;
 		Run(Play());
 	}
+
+	void OnHit(const Hit& hit, entt::entity)
+	{
+		if (IsHit) return;  // The car sends it in every step
+		IsHit = true;
+		StopAll();  // Also in the middle of a hop
+		Run(Fly(hit.Speed));
+	}
+
+	bool IsHit = false;

 private:
 	// The camera looks along +z, so the right side of the picture is -x
...
 		Get<Transform>().Position = from + step;  // Exactly on the cell again
 	}

+	// Back to the row where it has started, with two somersaults
+	Task Fly(float speed)
+	{
+		const glm::vec3 from = Get<Transform>().Position;
+		const glm::vec3 to(from.x + 0.5f * speed, 0.0f, m_FirstRow);
+		for (float t = 0.0f; t < 1.0f; t += static_cast<float>(GameClock::StepTime) / 0.8f)
+		{
+			Get<Transform>().Position = glm::mix(from, to, t) + glm::vec3(0.0f, 2.0f * 4.0f * t * (1.0f - t), 0.0f);
+			Get<Transform>().Rotation.z = glm::radians(720.0f) * t;
+			co_await NextStep{};
+		}
+		Get<Transform>().Position = to;
+		Get<Transform>().Rotation.z = 0.0f;
+	}
+
 	float m_FirstRow = 0.0f;
 };

...
 {
 	float Speed = 2.0f;   // Meters per second. Negative: to -x
 	float Range = 11.0f;  // Half of the lane
+	glm::vec3 HalfSize = glm::vec3(0.8f, 0.5f, 0.4f);

 	void OnFixedUpdate(float step) override
 	{
...
 			position.x -= std::copysign(2.0f * Range, Speed);
 			GetScene().SkipSmoothing(GetEntity());  // It has not driven back through the picture
 		}
+
+		for (auto [entity, duck, transform] : GetScene().GetRegistry().view<Duck, Transform>().each())
+		{
+			const glm::vec3 distance = glm::abs(transform.Position - position);
+			if (glm::all(glm::lessThan(distance, HalfSize + duck.HalfSize)))
+				Messages::Send(GetScene(), entity, Hit{ Speed }, GetEntity());
+		}
 	}
 };

...
 	ComponentRegistry::Register<Duck>("Duck")
 		.Field("Height", &Duck::Height, { 0.0f, 3.0f })
 		.Field("HopTime", &Duck::HopTime, { 0.05f, 2.0f })
-		.Field("Side", &Duck::Side, { 0.0f, 20.0f });
+		.Field("Side", &Duck::Side, { 0.0f, 20.0f })
+		.Receives<&Duck::OnHit>();
 	ComponentRegistry::Register<Car>("Car")
 		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
 		.Field("Range", &Car::Range, { 1.0f, 50.0f });
```

**The test** compares two boxes. Two boxes overlap if their centers are closer than the two half sizes together, on each axis. On one axis alone, that says nothing: the duck may be next to the car, or above it. `glm::all()` asks for all three. We have measured the sizes by hand. The car is 1.6 m long, 0.8 m wide and 0.5 m high.

**The duck is smaller than it looks.** In reality it is almost 1 m deep. Its box has less than half of that. Many games do this on purpose. If a car touches you that you did not see, you are angry at the game. If a car misses you by nothing, you feel like a hero.

**The car sends, the duck decides.** `Hit` is a struct with one number. It says how fast the car was, because the duck flies further if the car was fast. In every step in which the boxes touch, the message comes again, so the duck listens only to the first one.

**`StopAll()`** ends `Play()`, wherever it is, also in the middle of a hop. Then `Fly()` is the only thing that moves the duck. This is why the rules for losing are not in `Play()`: it does not even know that there are cars.

**Why does the duck fly?** In our first version, it was squashed flat, as in a cartoon. That was funny in the code and invisible in the game, because the car stood on it. A player has to *see* why the game is lost. So the duck flies high above the cars, where nothing hides it.

![The duck tumbles through the air above a car, with its shadow on the floor and the text "Ouch!" in the corner](../images/66f-hit.png)

---

## Step 6: The Rules

All that is missing is somebody who knows the rules.

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 	}

 	bool IsHit = false;
+	bool HasMoved = false;
+	bool HasArrived = false;

 private:
 	// The camera looks along +z, so the right side of the picture is -x
...

 	Task Play()
 	{
-		while (true)
+		while (!HasArrived)
 		{
 			co_await NextStep{};
 			const glm::vec3 step = ReadStep();
 			const glm::vec3 to = Get<Transform>().Position + step;
 			if (step == glm::vec3(0.0f) || std::abs(to.x) > Side || to.z < m_FirstRow) continue;

+			HasMoved = true;
 			co_await Hop(step);
+			HasArrived = Get<Transform>().Position.z > -0.5f;  // The rug begins there
 			while (ReadStep() != glm::vec3(0.0f)) co_await NextStep{};  // One press, one hop
 		}
 	}
...
 	}
 };

+// The rules of the game, from top to bottom
+struct Level : public Behaviour
+{
+	void OnStart() override { Run(Play()); }
+
+	void OnUpdate(float) override
+	{
+		if (m_Text.empty()) return;
+		UIManager& ui = Engine::Get().GetUIManager();
+		ui.StartOverlay("Game");
+		ui.Text("%s", m_Text.c_str());
+		ui.EndWindow();
+	}
+
+private:
+	Task Play()
+	{
+		const entt::entity player = GetScene().GetRegistry().view<Duck>().front();
+		if (player == entt::null) co_return;  // A scene without a duck
+		const auto duck = [this, player]() -> const Duck& { return *Find<Duck>(player); };
+
+		m_Text = "Hop to the rug: W A S D or the arrow keys";
+		co_await Until{ [=] { return duck().HasMoved; } };
+		m_Text.clear();
+
+		co_await Until{ [=] { return duck().IsHit || duck().HasArrived; } };
+		m_Text = duck().IsHit ? "Ouch!" : "You made it!";
+		co_await Seconds{ 1.2f };
+
+		SceneRuntime& runtime = Engine::Get().GetSceneRuntime();
+		runtime.SwitchScene(runtime.GetScenePath());
+	}
+
+	std::string m_Text;
+};
+
 VP_GAME(SceneRuntime&)
 {
 	ComponentRegistry::Register<Duck>("Duck")
...
 	ComponentRegistry::Register<Car>("Car")
 		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
 		.Field("Range", &Car::Range, { 1.0f, 50.0f });
+	ComponentRegistry::Register<Level>("Level");
 }
```

`Play()` in `Level` is the story of a level, from top to bottom: show the help, wait for the first hop, wait for one of two ends, say what has happened, wait a moment, begin again.

**The duck does not tell the level.** It only has two more variables, `HasMoved` and `HasArrived`, and the level looks at them. We could have sent messages here as well. But a message needs a receiver that is there at the right moment, and `Until` is a question that can be asked at any time. Rule of thumb: a message for something that *happens*, a variable for something that *is*.

**`duck` is a function, not a reference.** A coroutine lives long, and a component can move or go while it waits (**Chapter 66c**). So we keep the entity, and ask for the component each time.

**The text** is an overlay of ImGui, made for tools. It is small, and it is always in the top right corner. It works from a behaviour, because the frame of the interface begins before the game runs. For now, it is enough.

**1.2 seconds** is a compromise. The player must see what has happened, and wants to try again. More than two seconds feel like a punishment.

The level is an entity like all others:

**Update `../DuckDuckRun/assets/scenes/level1.scene`:**

```diff
         "MeshRenderer": { "Mesh": "assets/Duck.glb#mesh/0", "Material": "assets/Duck.glb#material/0" },
         "SmoothMotion": {},
         "Duck": {}
+      }
+    },
+    {
+      "ID": "66f00000-0000-4000-8000-000000000007",
+      "Components": {
+        "Name": { "Value": "Level" },
+        "Level": {}
       }
     },
     {
```

Build, and play. This is the moment when it becomes a game. You will notice it, because you start again without thinking about why.

---

## Step 7: A Second Level, and an End

**Update `../DuckDuckRun/src/DuckDuckRun.cpp`:**

```diff
 // The rules of the game, from top to bottom
 struct Level : public Behaviour
 {
+	std::string Next;  // The scene of the next level. Empty: this is the last one
+
 	void OnStart() override { Run(Play()); }

 	void OnUpdate(float) override
 	{
-		if (m_Text.empty()) return;
+		GameClock& clock = Engine::Get().GetClock();
+		if (Engine::Get().GetActions().IsPressed("Pause")) clock.SetPaused(!clock.IsPaused());
+
+		const std::string text = clock.IsPaused() ? "Pause. Escape: go on" : m_Text;
+		if (text.empty()) return;
 		UIManager& ui = Engine::Get().GetUIManager();
 		ui.StartOverlay("Game");
-		ui.Text("%s", m_Text.c_str());
+		ui.Text("%s", text.c_str());
 		ui.EndWindow();
 	}

...
 		m_Text.clear();

 		co_await Until{ [=] { return duck().IsHit || duck().HasArrived; } };
-		m_Text = duck().IsHit ? "Ouch!" : "You made it!";
-		co_await Seconds{ 1.2f };
-
 		SceneRuntime& runtime = Engine::Get().GetSceneRuntime();
-		runtime.SwitchScene(runtime.GetScenePath());
+		if (duck().IsHit)
+		{
+			s_Tries++;
+			m_Text = "Ouch!";
+			co_await Seconds{ 1.2f };
+			runtime.SwitchScene(runtime.GetScenePath());
+		}
+		else if (!Next.empty())
+		{
+			m_Text = "You made it!";
+			co_await Seconds{ 1.2f };
+			runtime.SwitchScene(Next);
+		}
+		else
+		{
+			m_Text = "You win! Tries: " + std::to_string(s_Tries) + ". Space: play again";
+			co_await Until{ [] { return Engine::Get().GetActions().IsPressed("Start"); } };
+			s_Tries = 1;
+			runtime.SwitchScene(Paths::GetStartScene());
+		}
 	}

 	std::string m_Text;
+	static inline int s_Tries = 1;  // Not in the scene, because the scene goes with every try
 };

 VP_GAME(SceneRuntime&)
...
 	ComponentRegistry::Register<Car>("Car")
 		.Field("Speed", &Car::Speed, { -10.0f, 10.0f })
 		.Field("Range", &Car::Range, { 1.0f, 50.0f });
-	ComponentRegistry::Register<Level>("Level");
+	ComponentRegistry::Register<Level>("Level")
+		.Field("Next", &Level::Next);
 }
```

The story of the level now has three ends instead of two. Compare it with the rules on the piece of paper.

**Where do the tries live?** Not in the scene, because the scene goes with each try. Not in the duck, for the same reason. `s_Tries` is a static variable of the game library. It lives as long as the library, over all scenes. It also means that a new build of the game (**Chapter 66e**) begins at 1 again, because then the old library is gone.

**The pause** is in `OnUpdate()`, and not in a fixed step. In a pause there are no fixed steps, so nobody would ever read the key that ends it. `OnUpdate()` still runs, with a time of 0. All that we have built stands still by itself, because it counts in game time (**Chapter 63**).

Two more keys:

**Update `../DuckDuckRun/assets/input.json`:**

```diff
 {
-  "Hop": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, { "up": "Up", "down": "Down", "left": "Left", "right": "Right" }, "LeftStick" ] }
+  "Hop": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, { "up": "Up", "down": "Down", "left": "Left", "right": "Right" }, "LeftStick" ] },
+  "Start": { "type": "button", "bindings": [ "Space", "GamepadA" ] },
+  "Pause": { "type": "button", "bindings": [ "Escape", "GamepadStart" ] }
 }
```

The first level has to know which one is next:

**Update `../DuckDuckRun/assets/scenes/level1.scene`:**

```diff
       "ID": "66f00000-0000-4000-8000-000000000007",
       "Components": {
         "Name": { "Value": "Level" },
-        "Level": {}
+        "Level": { "Next": "assets/scenes/level2.scene" }
       }
     },
     {
```

For the second level, we need a lamp:

**Create `../DuckDuckRun/assets/prefabs/oil_lamp.prefab`:**

```json
{
  "Version": 2,
  "Materials": [],
  "Entities": [
    {
      "ID": "66f00000-0000-4000-8000-000000000200",
      "Components": {
        "Name": { "Value": "Oil Lamp" },
        "Transform": {}
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000201",
      "Parent": "66f00000-0000-4000-8000-000000000200",
      "Components": {
        "Name": { "Value": "Lamp" },
        "Transform": { "Scale": [ 6.0, 6.0, 6.0 ] },
        "MeshRenderer": { "Mesh": "assets/polyhaven/vintage_oil_lamp/vintage_oil_lamp_1k.gltf#mesh/1", "Material": "assets/polyhaven/vintage_oil_lamp/vintage_oil_lamp_1k.gltf#material/1" }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000202",
      "Parent": "66f00000-0000-4000-8000-000000000200",
      "Components": {
        "Name": { "Value": "Flame" },
        "Transform": { "Scale": [ 6.0, 6.0, 6.0 ] },
        "MeshRenderer": { "Mesh": "assets/polyhaven/vintage_oil_lamp/vintage_oil_lamp_1k.gltf#mesh/2", "Material": "assets/polyhaven/vintage_oil_lamp/vintage_oil_lamp_1k.gltf#material/2" }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000203",
      "Parent": "66f00000-0000-4000-8000-000000000200",
      "Components": {
        "Name": { "Value": "Glass" },
        "Transform": { "Scale": [ 6.0, 6.0, 6.0 ] },
        "MeshRenderer": { "Mesh": "assets/polyhaven/vintage_oil_lamp/vintage_oil_lamp_1k.gltf#mesh/0", "Material": "assets/polyhaven/vintage_oil_lamp/vintage_oil_lamp_1k.gltf#material/0" }
      }
    },
    {
      "ID": "66f00000-0000-4000-8000-000000000204",
      "Parent": "66f00000-0000-4000-8000-000000000200",
      "Components": {
        "Name": { "Value": "Light" },
        "Transform": { "Position": [ 0.0, 3.3, -0.6 ] },
        "PointLight": { "Diffuse": [ 34.0, 14.0, 4.0 ], "Constant": 1.0, "Linear": 0.0, "Quadratic": 0.25, "Range": 30.0 }
      }
    }
  ]
}
```

The lamp is a model with three meshes. The flame has an emissive texture, so it looks bright, but it does not light anything. The light comes from the fifth entity. It is 0.6 m in front of the flame, so that it also shines on the lamp itself.

And the level:

```bash
# Windows
curl.exe -L -o ..\DuckDuckRun\assets\scenes\level2.scene https://github.com/altpsyche/vis-psyche-docs/raw/d54b18b2d3ca86687b2ee44e70e1203a97b5b980/files/DuckDuckRun/assets/scenes/level2.scene

# Linux
curl -L -o ../DuckDuckRun/assets/scenes/level2.scene https://github.com/altpsyche/vis-psyche-docs/raw/d54b18b2d3ca86687b2ee44e70e1203a97b5b980/files/DuckDuckRun/assets/scenes/level2.scene
```

It is a copy of the first one with other values:

| | Level 1 | Level 2 |
|---|---|---|
| Lanes, cars | 4 lanes, 9 cars | 6 lanes, 15 cars, faster |
| Photo | `lythwood_lounge_1k.hdr`, 0.45 | `lythwood_room_1k.hdr`, 0.12 |
| Light through the window | Warm sun: 9.0, 6.6, 4.2 | Blue moon: 1.3, 2.3, 4.8 |
| Lamp | None | Orange, next to the rug |
| Camera | 14.4 m in front of the rug | 17 m, a little higher |

![The same room at night. Blue moonlight falls through the window, and an oil lamp on the right lights the books and the floor in orange](../images/66f-level2.png)

It is the same room, the same window and the same shadows. Only the light is different, and it feels like another place. Two lights with opposite colors do most of the work: blue from the left, orange from the right.

**And there is not one line of C++ for it.** A level designer who has never seen our code can make a third level. That is what all the work since **Chapter 58** was for.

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

### Check it

1. **The first hop.** The help text disappears.
2. **Hold a key.** The duck hops once, and not again until you release the key.
3. **Get hit.** The duck flies, "Ouch!" appears, and after a moment the level begins again.
4. **The end of the street.** Watch one car leave the picture. It comes back on the other side, and never flashes through the middle.
5. **Reach the rug.** After "You made it!", it is night.
6. **Pause.** Press Escape in the middle of a hop. The duck hangs in the air. Press it again, and it lands.
7. **Win.** The text shows how many tries you have needed. Press Space, and you are back in the first level.

   ![The duck on the rug at night, and the text "You win! Tries: 1. Space: play again" in the corner](../images/66f-win.png)
8. **Change the rules while you play.** Set `HopTime` in the class `Duck` to `0.6f`, and build. The level begins again with a new duck (**Chapter 66e**), and it is a slow one. The same street is suddenly much harder. Find the value that you like best.

### What does it cost?

Measured in a debug build with an RTX 5080, in a window of 1280 x 720: a frame takes 2.5 ms in the first level, and 2.9 ms in the second one. One toy car has 88,837 triangles, so in the second level there are 1.3 million triangles in cars alone. For toys, that is far too much. A game for slower computers would need a simpler model.

---

## What Was Missing

The game was the test, and here is the result. No part of the engine had to be repaired. But again and again, we had to work around something that an engine for games should have:

| Missing | What we did instead |
|---|---|
| Text of the game | An overlay for tools: one size, one corner, no pictures |
| Sound | Silence. It is the biggest gap. A hit without a sound is only half a hit |
| Collisions | A test for two boxes in the game, with sizes that we have measured by hand |
| An editor | We typed the place of each car, and started the game to see if it is right |
| Smooth edges | Nothing. Look at the edges of the books |
| Shadows of a point light | Nothing. The oil lamp shines through the books |
| Colors for a copy | All cars are green, because the color is in the texture of the model |

The most tiring one was the editor. Between two positions of a chess piece, there was always a text file.

---

## Limits of the Method

- **The box of a car does not turn.** A car that drives along z would need another box.
- **The test looks at one moment.** A step is 1/60 of a second, and in this time a car moves 8 cm. A very fast or very thin car could jump over the duck between two steps.
- **Each car asks for each duck in each step.** With 15 cars and one duck, that is nothing. With 1000 of each, it would be a million questions.
- **The tries are gone when you close the game**, and also after a new build.
- **There is no way out of the game** except for the button of the window.
- **`Level` expects exactly one duck.** Without one, nothing happens. With two, it looks at only one of them.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A thing is pink | Its set is missing, or the folder has another name | The log names the file. Compare it with the table in Step 1 |
| `no matching function for call to ... empty()` | `view<Duck>()` with a behaviour cannot say if it is empty, because removed ones leave holes | `front()` returns `entt::null` if there is none |
| Left and right are exchanged | +x is on the left if the camera looks along +z | Turn the sign in `ReadStep()` |
| A car flashes through the picture | `SkipSmoothing()` is missing | Call it after each jump to another place |
| The duck jitters | `SmoothMotion` is missing at the duck | Add it to the scene |
| The game stays paused, and Escape does nothing | The key is read in `OnFixedUpdate()` | Read it in `OnUpdate()` |
| Nothing happens on the rug | The scene has no entity with `Level`, or the class is not registered | Look into the log for an unknown component |
| `'Duck' was not declared` in `Car` | C++ reads the file from top to bottom | Write `Duck` above `Car`, and `Level` below both |

---

## Milestone

**Chapter 66f Complete — A Tiny Complete Game**

At this point, you have:

**DuckDuckRun**, a game with a beginning, two levels, a way to lose and an end.

**Rules in one place**, as a function that you can read from top to bottom.

**A level that is only a file.** The second one looks like another place, and has no code.

**A list of what is missing**, from somebody who has really tried.

---

## Exercises

1. **A third level.** Make one from a copy of the second scene, without C++. Change the lanes, and give it a light of its own. Take care that there is always a way through. *Check:* you do not have to build anything, and "You win!" appears after the third level and not after the second.
2. **A hop that waits.** Fast players press the next key before the duck has landed, and the game ignores them. Remember one press during a hop, and use it after the landing. *Check:* press W twice, very quickly: two hops. Hold W: still only one.
3. **A clock.** Give `Level` a field `Time` in seconds. If the duck needs longer, the try is lost, and the text says why. Show the time that is left. *Check:* the clock stands still in a pause. In a level where the field is 0, there is no clock.

---

## What's Next

Play it for some minutes, and then look at the room and not at the duck. Nothing moves except for the cars. They glide as if they were on rails. The duck is a piece of plastic that changes its position. All rules are right, and still something is missing.

**Chapter 66g: Bringing It to Life** adds nothing to the rules. The duck stretches and lands, somebody waits for it on the rug, and outside of the window there is wind.

> **Next:** [Chapter 66g: Bringing It to Life](66g_BringingItToLife.md)

> **Previous:** [Chapter 66e: Reloading the Game](66e_ReloadingTheGame.md)

> **Index:** [Table of Contents](INDEX.md)
