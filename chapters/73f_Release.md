\newpage

# Chapter 73f: Release 0.1

The engine becomes a download. One command builds it for Linux and Windows, runs all tests, tries the result on computers that are not ours, and writes the files that you can give to somebody. An example project comes along: the street at night, and now you can walk through it.

---

## Introduction

Copy your `build` folder to a friend's computer and start the editor there. It probably does not start. If it does, it finds no shaders. There are four reasons, and none of them can be seen on your own computer:

- **It is made for your system.** On Linux, a program needs the C library that it was built with, or a newer one. Yours is probably newer than the one of your friend.
- **It contains your computer.** Paths, settings, a library that you installed a year ago and forgot.
- **It contains your day.** The file that you have changed for a test this morning is in there, but not in Git. Nobody can ever make this build again, not even you.
- **It is only for your system.** Your friend has Windows.

**This chapter's solution**: we never build a release on our own computer. We build it *inside* of a computer that exists only for this. It is described by a text file, starts empty each time, and is thrown away at the end. Such a computer is called a **container**, and Docker runs it.

The idea to keep from this chapter:

> **A release is not a build that you have. It is a build that anybody could make again.**

---

## What We're Building

![The street in the editor. Houses with lit windows stand on both sides of a wet road, in the middle is a barrier in red and white, and a rubber duck sits on a gray box at the right side](../images/73f-street.png)

| File | Description |
|---|---|
| **Examples/Street/** | The street from **Chapter 65** as a project of its own. |
| **Walker** | A component that walks and looks around. |
| **Editor.rc**, **Editor.ico**, **icon.png** | The editor gets an icon. |
| **Packaging/linux/**, **Packaging/windows/** | One container for each system: how it is made, and what it does. |
| **Packaging/check/** | Two other Linux systems that only try the result. |
| **Packaging/Package.cmake** | The one command. |
| **Packaging/README.txt**, **CHECKLIST.md** | For the people who get the download, and for the one who tries it first. |

---

## Background

### What a container is

A container is a process with its own view of the files. It sees `/usr`, `/bin` and `/lib` of another Linux system, and nothing of yours, but it runs on your kernel. So it starts in a fraction of a second, and it is as fast as a normal program.

| | Contains | How long it lives |
|---|---|---|
| `Dockerfile` | Commands that make a system: which Linux, which packages | In Git |
| Image | The files of the finished system | Until you delete it. Docker makes it again only if the `Dockerfile` changes |
| Container | A process that runs in this system | One run, with `--rm` |

A folder of ours can be shown inside with `--volume`. This is how the source gets in and the finished files get out.

### Old outside, new inside

Which Linux do we take for the build? A program for an older C library runs on newer systems, and never the other way around. So we want the *oldest* system that our users may have. But it must have a compiler that knows C++20.

The compiler has a second effect. A game must be built with the compiler of the engine or a newer one (**Chapter 68**). If we took GCC 14, everybody with the normal compiler of Ubuntu 22.04 or 24.04 could use the editor, but could not build a game.

Ubuntu 22.04 with GCC 11 satisfies both. The result needs glibc 2.34.

### Windows without Windows

The package for Windows must come from Microsoft's compiler, because our users have that one, and games from different kinds of compilers are refused (**Chapter 66d**). There are three ways to get it:

| Way | Problem |
|---|---|
| A computer with Windows | You need one, and it is not empty |
| A service that builds for you, such as GitHub Actions | Works well, but you depend on somebody, and searching for a mistake takes many attempts |
| **The compiler in Wine** | Not a real Windows, so the last test must be on one |

Wine runs programs for Windows on Linux, and `cl.exe` is only a program that reads files and writes files. So the third way is less strange than it sounds. We take it because it works on the computer that we have.

---

## Step 1: The Street Leaves

An example has to look like a project of a user, or it teaches the wrong thing. The street is a scene of the Sandbox, which is built together with the engine, has more than a thousand lines, and shows everything at once. So the street moves out.

Run this in the root of the repository. On Windows, use Git Bash:

```bash
mkdir -p Examples/Street/src Examples/Street/assets/scenes Examples/Street/assets/prefabs Examples/Street/assets/materials
mv Sandbox/assets/scenes/street.scene Examples/Street/assets/scenes/street.scene
mv Sandbox/assets/prefabs/{barrier,house_low,pavement,street_lamp,switch}.prefab Examples/Street/assets/prefabs/
mv Sandbox/assets/materials/{cobblestones,curb,pavement,plaster_grey}.material Examples/Street/assets/materials/
cp Sandbox/assets/prefabs/house_{brick,cream,green,ochre}.prefab Examples/Street/assets/prefabs/
cp Sandbox/assets/materials/{facade_brick,plaster_cream,plaster_green,plaster_ochre,roof,trim}.material Examples/Street/assets/materials/
cp Sandbox/assets/materials/window_{dark,dim,warm,white}.material Examples/Street/assets/materials/
```

Four houses also stand in `sandbox.scene`. They are copied and not shared, because a project cannot reach into another one. Two copies can become different, and that is all right: from now on, they are two different things.

The same with the sets from Poly Haven:

```text
mkdir -p Examples/Street/assets/polyhaven
mv Sandbox/assets/polyhaven/{cobblestone_floor_04,concrete_pavement,street_lamp_01,utility_box_01} Examples/Street/assets/polyhaven/
cp -r Sandbox/assets/polyhaven/{modular_factory_facade,modular_urban_apartments_facade} Examples/Street/assets/polyhaven/
```

These files are still not in the repository:

**Update `.gitignore`:**

```diff
 # Assets from polyhaven.com
 Sandbox/assets/polyhaven/
+Examples/Street/assets/polyhaven/
```

### Another duck

Now we give files to other people, so we need the right to do that. The duck of the Khronos Group is the only thing in the street with a license of its own, the one of Sony from 2006. All others are CC0, which asks for nothing. Poly Haven has a duck too. Download [rubber_duck_toy](https://polyhaven.com/a/rubber_duck_toy) as in **Chapter 56b**, with **1K** and **glTF**, and unpack it into `Examples/Street/assets/polyhaven/rubber_duck_toy/`.

**Update `Examples/Street/assets/scenes/street.scene`:**

```diff
             0.0
           ],
           "Scale": [
-            0.002,
-            0.002,
-            0.002
+            1.0,
+            1.0,
+            1.0
           ]
         },
         "MeshRenderer": {
-          "Mesh": "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb#mesh/0",
-          "Material": "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb#material/0"
+          "Mesh": "assets/polyhaven/rubber_duck_toy/rubber_duck_toy_1k.gltf#mesh/0",
+          "Material": "assets/polyhaven/rubber_duck_toy/rubber_duck_toy_1k.gltf#material/0"
         },
         "Spin": {
           "Speed": 0.5
```

The old duck needed a scale of 0.002, because its file uses other units. This one is made in meters, as glTF wants it.

### The project

These are the files that the editor makes for a new project (**Chapter 72i**), with other names:

**Create `Examples/Street/CMakeLists.txt`:**

```cmake
cmake_minimum_required(VERSION 3.21)
project(Street LANGUAGES CXX)

# Say once where the engine is: cmake -S . -B build -DCMAKE_PREFIX_PATH=<folder of the engine>
find_package(VizPsyche REQUIRED)

# Add your other .cpp files at the end
vizpsyche_add_game(Street Street.vizproject src/Street.cpp)
```

**Create `Examples/Street/Street.vizproject`:**

```json
{
  "name": "Street",
  "engine": "0.1",
  "assets": "assets",
  "startScene": "assets/scenes/street.scene",
  "window": {
    "title": "The Street - VizPsyche"
  }
}
```

**Create `Examples/Street/.gitignore`:**

```text
build/
```

**Create `Examples/Street/assets/input.json`:**

```json
{
  "Interact": { "type": "button", "bindings": [ "F", "GamepadX" ] }
}
```

The code comes from the Sandbox. It is shorter in one way: a game may write `using namespace VizEngine`, since nobody includes it.

**Create `Examples/Street/src/Street.cpp`:**

```cpp
// The street at night: use the switches with F.

#include <VizEngine/Game.h>

#include <cmath>

using namespace VizEngine;

// Turns an object around its vertical axis
struct Spin : Behaviour
{
	float Speed = 0.5f;  // Radians per second

	void OnUpdate(float deltaTime) override { Get<Transform>().Rotation.y += Speed * deltaTime; }
};

// Somebody has used a switch. The receiver decides what that means
struct Activate {};

// Shows or hides a part of a prefab, if there is one
static void ShowPart(Scene& scene, entt::entity part, bool show)
{
	if (scene.GetRegistry().valid(part))
		scene.SetEnabled(part, show);
}

// A barrier across the road. A message opens it, and after a while it closes
class Barrier : public Behaviour
{
public:
	bool IsOpen = false;  // In the file, so an open barrier is open again after loading
	float Speed = 1.2f;   // Of the arm, in radians per second
	float Range = 1.5f;   // It does not close while the camera is closer to the arm, in meters
	entt::entity Arm = entt::null;
	entt::entity Signal = entt::null;  // A light that says that the barrier works

	// At once where it belongs, without a movement at the start
	void OnStart() override
	{
		if (auto* arm = Find<Transform>(Arm))
			arm->Rotation.z = GetWantedAngle();
		if (IsOpen)
			m_Story = Run(OpenAndClose());  // Waiting is not in the file
	}

	void OnEnable() override { ShowPart(GetScene(), Signal, true); }
	void OnDisable() override { ShowPart(GetScene(), Signal, false); }

	// Also while it is open or moves. Then it begins again
	void OnActivate(const Activate&, entt::entity)
	{
		Stop(m_Story);
		IsOpen = true;
		m_Story = Run(OpenAndClose());
	}

private:
	// The whole story of the barrier
	Task OpenAndClose()
	{
		co_await MoveArm();
		co_await Seconds{ 3.0f };
		co_await Until{ [this] { return !IsCameraInTheWay(); } };
		IsOpen = false;
		co_await MoveArm();
	}

	Task MoveArm()
	{
		const Blinking blinking(*this);
		while (TurnArm())
			co_await NextStep{};
	}

	// One step to where IsOpen wants the arm. False if it is already there, or gone
	bool TurnArm()
	{
		auto* arm = Find<Transform>(Arm);
		if (!arm || arm->Rotation.z == GetWantedAngle()) return false;
		const float most = Speed * static_cast<float>(GameClock::StepTime);
		arm->Rotation.z += glm::clamp(GetWantedAngle() - arm->Rotation.z, -most, most);
		return true;
	}

	// The signal blinks as long as this object exists. So it also ends if somebody stops the story
	struct Blinking
	{
		Barrier& Owner;
		bool IsLit = true;
		int Timer = 0;

		explicit Blinking(Barrier& owner) : Owner(owner)
		{
			Timer = Owner.Every(0.3f, [this]
			{
				IsLit = !IsLit;
				ShowPart(Owner.GetScene(), Owner.Signal, IsLit);
			});
		}
		~Blinking()
		{
			Owner.Stop(Timer);
			if (Owner.GetState() == BehaviourState::On)  // Not after OnDisable()
				ShowPart(Owner.GetScene(), Owner.Signal, true);
		}
		Blinking(const Blinking&) = delete;
	};

	bool IsCameraInTheWay() const
	{
		const entt::entity camera = GetScene().GetActiveCamera();
		if (!Find<Transform>(camera)) return false;
		// Seen from the barrier, its closed arm goes from 0 to 5 along X
		const glm::vec3 place = glm::inverse(GetScene().ComputeWorldMatrix(GetEntity())) * GetScene().ComputeWorldMatrix(camera)[3];
		return place.x > -Range && place.x < 5.0f + Range && std::abs(place.z) < Range;
	}

	float GetWantedAngle() const { return IsOpen ? glm::radians(80.0f) : 0.0f; }

	int m_Story = 0;
};

// A post with a switch. It tells its target that somebody has used it, and does not know what the target is
class Switch : public Behaviour
{
public:
	float Range = 4.0f;  // How close the camera has to be, in meters
	entt::entity Target = entt::null;
	MessageName Message;
	entt::entity Light = entt::null;  // On while the camera is near enough

	void OnDisable() override { ShowPart(GetScene(), Light, false); }

	void OnFixedUpdate(float) override
	{
		const bool isNear = IsCameraNear();
		ShowPart(GetScene(), Light, isNear);
		if (isNear && Engine::Get().GetActions().IsPressed("Interact"))
			Messages::Send(GetScene(), Target, Message, GetEntity());
	}

private:
	bool IsCameraNear() const
	{
		const entt::entity camera = GetScene().GetActiveCamera();
		if (!Find<Transform>(camera)) return false;
		const glm::mat4 offset = GetScene().ComputeWorldMatrix(camera) - GetScene().ComputeWorldMatrix(GetEntity());
		return glm::length(glm::vec3(offset[3])) < Range;
	}
};

// A lamp that a message turns on and off
class Lamp : public Behaviour
{
public:
	bool IsOn = true;  // Not Enabled: a behaviour that is off gets no messages
	entt::entity Glow = entt::null;  // The light, and what is bright because of it

	void OnEnable() override { ShowPart(GetScene(), Glow, IsOn); }
	void OnUpdate(float) override { ShowPart(GetScene(), Glow, IsOn); }  // Also after a change in the inspector
	void OnDisable() override { ShowPart(GetScene(), Glow, false); }

	void OnActivate(const Activate&, entt::entity) { IsOn = !IsOn; }
};

VP_GAME(SceneRuntime&)
{
	Messages::Register<Activate>("Activate");
	ComponentRegistry::Register<Spin>("Spin").Field("Speed", &Spin::Speed, { 0.0f, 5.0f });
	ComponentRegistry::Register<Barrier>("Barrier")
		.Field("IsOpen", &Barrier::IsOpen)
		.Field("Speed", &Barrier::Speed, { 0.1f, 5.0f })
		.Field("Range", &Barrier::Range, { 0.0f, 10.0f })
		.Field("Arm", &Barrier::Arm)
		.Field("Signal", &Barrier::Signal)
		.Receives<&Barrier::OnActivate>();
	ComponentRegistry::Register<Switch>("Switch")
		.Field("Range", &Switch::Range, { 0.0f, 20.0f })
		.Field("Target", &Switch::Target)
		.Field("Message", &Switch::Message)
		.Field("Light", &Switch::Light);
	ComponentRegistry::Register<Lamp>("Lamp")
		.Field("IsOn", &Lamp::IsOn)
		.Field("Glow", &Lamp::Glow)
		.Receives<&Lamp::OnActivate>();
}
```

You know all of it from **Chapters 66** to **66c**. `Activate` is registered here too. Without this line, the switch finds no message with this name, and the only sign is a warning in the log.

### What stays in the Sandbox

`Lamp` and `Spin` are still used in `sandbox.scene`. The other two are not:

**Delete these classes from `Sandbox/src/SandboxApp.cpp`:**

- `Barrier`
- `Switch`

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			.Field("InFixedSteps", &Bounce::InFixedSteps)
 			.Hidden("Velocity", &Bounce::Velocity);
 		VizEngine::Messages::Register<Activate>("Activate");  // Chapter 66b
-		ComponentRegistry::Register<Barrier>("Barrier")
-			.Field("IsOpen", &Barrier::IsOpen)
-			.Field("Speed", &Barrier::Speed, { 0.1f, 5.0f })
-			.Field("Range", &Barrier::Range, { 0.0f, 10.0f })
-			.Field("Arm", &Barrier::Arm)
-			.Field("Signal", &Barrier::Signal)
-			.Receives<&Barrier::OnActivate>();
-		ComponentRegistry::Register<Switch>("Switch")
-			.Field("Range", &Switch::Range, { 0.0f, 20.0f })
-			.Field("Target", &Switch::Target)
-			.Field("Message", &Switch::Message)
-			.Field("Light", &Switch::Light);
 		ComponentRegistry::Register<Lamp>("Lamp")
 			.Field("IsOn", &Lamp::IsOn)
 			.Field("Glow", &Lamp::Glow)
```

**Update `Sandbox/assets/input.json`:**

```diff
   "Zoom": { "type": "motion", "bindings": [ "MouseWheel" ] },

   "Jump": { "type": "button", "bindings": [ "Space", "GamepadA" ] },
-  "Interact": { "type": "button", "bindings": [ "F", "GamepadX" ] },
   "Cancel": { "type": "button", "bindings": [ "Escape", "GamepadB" ] },

   "ShowStats": { "type": "button", "bindings": [ "F1" ] },
```

`Examples/Street` is not in our `CMakeLists.txt`, and that is on purpose. It is built with the *installed* engine, like the project of a user. If something is missing in the package, the street finds out before somebody else does.

---

## Step 2: Somebody Walks

In the Sandbox, a camera controller of the program flies through all scenes. A project of its own has none. A street wants somebody who walks.

**Update `Examples/Street/assets/input.json`:**

```diff
 {
-  "Interact": { "type": "button", "bindings": [ "F", "GamepadX" ] }
+  "Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, "LeftStick" ] },
+  "Run": { "type": "button", "bindings": [ "LeftShift", "LeftStickPress" ] },
+  "Look": { "type": "motion", "bindings": [ "MouseMove", { "control": "RightStick", "speed": 900 } ] },
+  "Interact": { "type": "button", "bindings": [ "F", "GamepadX" ] },
+  "LetGo": { "type": "button", "bindings": [ "Escape" ] },
+  "LookAround": { "type": "button", "bindings": [ "MouseLeft" ] }
 }
```

**Update `Examples/Street/src/Street.cpp`:**

```diff
-// The street at night: use the switches with F.
+// The street at night: walk with W A S D and the mouse, and use the switches with F.

 #include <VizEngine/Game.h>

...
 			arm->Rotation.z = GetWantedAngle();
 		if (IsOpen)
 			m_Story = Run(OpenAndClose());  // Waiting is not in the file
+	}
+
+	/** Somebody at this place cannot go on to the other one. Both are in the world. */
+	bool Blocks(const glm::vec3& from, const glm::vec3& to) const
+	{
+		if (IsOpen) return false;
+		const glm::mat4 toBarrier = glm::inverse(GetScene().ComputeWorldMatrix(GetEntity()));
+		const float before = (toBarrier * glm::vec4(from, 1.0f)).z, after = (toBarrier * glm::vec4(to, 1.0f)).z;
+		return before * after <= 0.0f || (std::abs(after) < 1.8f && std::abs(after) < std::abs(before));
 	}

 	void OnEnable() override { ShowPart(GetScene(), Signal, true); }
...
 	void OnDisable() override { ShowPart(GetScene(), Glow, false); }

 	void OnActivate(const Activate&, entt::entity) { IsOn = !IsOn; }
+};
+
+// For the camera: somebody who walks through the street
+struct Walker : Behaviour
+{
+	float Speed = 2.0f;           // Meters per second
+	float RunSpeed = 4.5f;
+	float LookSpeed = 0.12f;      // Degrees for each pixel of the mouse
+	glm::vec3 From{ -2.4f, 0.0f, -18.0f };  // The corners of the area where they can walk. The height is not used
+	glm::vec3 To{ 2.4f, 0.0f, 26.0f };
+
+	void OnStart() override { m_IsLooking = true; }
+	void OnDisable() override { Input::SetCursorCaptured(false); }
+
+	void OnUpdate(float deltaTime) override
+	{
+		const InputActions& actions = Engine::Get().GetActions();
+		if (actions.IsPressed("LetGo")) m_IsLooking = false;  // To reach the frame of the window
+		if (actions.IsPressed("LookAround")) m_IsLooking = true;
+		Input::SetCursorCaptured(m_IsLooking);
+
+		Transform& transform = Get<Transform>();
+		if (m_IsLooking)
+		{
+			const glm::vec2 look = glm::radians(LookSpeed) * actions.GetVector("Look");
+			transform.Rotation.y -= look.x;
+			transform.Rotation.x = glm::clamp(transform.Rotation.x - look.y, -1.4f, 1.4f);
+		}
+
+		// Only the direction of the body counts, so nobody walks into the ground. The right side of the camera is -x
+		const glm::vec2 move = actions.GetVector("Move");
+		const float angle = transform.Rotation.y;
+		const glm::vec3 forward(std::sin(angle), 0.0f, std::cos(angle)), right(-forward.z, 0.0f, forward.x);
+		glm::vec3 next = transform.Position + (forward * move.y + right * move.x) * (actions.IsHeld("Run") ? RunSpeed : Speed) * deltaTime;
+		next.x = glm::clamp(next.x, From.x, To.x);
+		next.z = glm::clamp(next.z, From.z, To.z);
+		for (const auto [entity, barrier] : GetScene().GetRegistry().view<Barrier>().each())
+			if (barrier.Blocks(transform.Position, next)) next.z = transform.Position.z;  // Along the arm they can still move
+		transform.Position = next;
+	}
+
+private:
+	bool m_IsLooking = false;
 };

 VP_GAME(SceneRuntime&)
...
 		.Field("IsOn", &Lamp::IsOn)
 		.Field("Glow", &Lamp::Glow)
 		.Receives<&Lamp::OnActivate>();
+	ComponentRegistry::Register<Walker>("Walker")
+		.Field("Speed", &Walker::Speed, { 0.0f, 20.0f })
+		.Field("RunSpeed", &Walker::RunSpeed, { 0.0f, 20.0f })
+		.Field("LookSpeed", &Walker::LookSpeed, { 0.0f, 2.0f })
+		.Field("From", &Walker::From)
+		.Field("To", &Walker::To);
 }
```

- **`forward` comes from the angle around Y only.** If we took the direction of the view, a player who looks down would walk slower, because a part of the movement would go into the ground.
- **`right` has a minus.** Our camera looks along +Z, and then the right side of the picture is -X.
- **`Blocks()` asks in the space of the barrier**, where its arm lies on the X axis. So `z` alone says on which side you are. The first condition is true if you have changed sides in this step. That matters when somebody runs and the computer is slow: one step could be longer than the space in front of the arm. The second one keeps a distance of 1.8 m, since closer than that, the arm disappears below the edge of the picture. You would stand there and not see why.
- **Only steps toward the arm are blocked.** Who stands too close when it closes can still go away.
- **The mouse is captured.** Escape lets it go, a click takes it back. In the editor, the panel of the game has the last word (**Chapter 71g**).

A box as the limit and one special case for the barrier: that is a small trick for one street, and not a system. It knows nothing about the lamps, and you can walk through them if you make the box larger.

The camera gets the component:

**Update `Examples/Street/assets/scenes/street.scene`:**

```diff
           "FOV": 50.0,
           "NearPlane": 0.1,
           "FarPlane": 100.0
-        }
+        },
+        "Walker": {}
       }
     }
   ]
```

`{}` is enough. All fields that are not in the file have their default (**Chapter 58**).

---

## Step 3: An Icon and Two Licenses

```bash
# Windows (PowerShell)
curl.exe -L -o Editor/Editor.ico https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Editor/Editor.ico
curl.exe -L -o VizEngine/src/resources/editor/icon.png https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/VizEngine/src/resources/editor/icon.png
curl.exe -L -o VizEngine/src/resources/editor/fonts/Roboto-LICENSE.txt https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/VizEngine/src/resources/editor/fonts/Roboto-LICENSE.txt
curl.exe -L -o VizEngine/src/resources/editor/fonts/Cousine-LICENSE.txt https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/VizEngine/src/resources/editor/fonts/Cousine-LICENSE.txt

# Linux
curl -L -o Editor/Editor.ico https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Editor/Editor.ico
curl -L -o VizEngine/src/resources/editor/icon.png https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/VizEngine/src/resources/editor/icon.png
curl -L -o VizEngine/src/resources/editor/fonts/Roboto-LICENSE.txt https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/VizEngine/src/resources/editor/fonts/Roboto-LICENSE.txt
curl -L -o VizEngine/src/resources/editor/fonts/Cousine-LICENSE.txt https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/VizEngine/src/resources/editor/fonts/Cousine-LICENSE.txt
```

![The icon: a letter V made of two mauve bars, on a dark square with round corners](../images/73f-icon.png)

Our own engine has rendered this picture. It shows two boxes with a mauve material, in front of a dark background. The icon belongs to this engine, so if yours has another name, make one of your own.

There are two files, because two programs want to see it. The window takes a picture, as the window of a game does (**Chapter 73**):

**Update `Editor/src/Main.cpp`:**

```diff
 	VizEngine::EngineConfig config;
 	config.Width = 1600;
 	config.Height = 900;
+	config.Icon = "resources/editor/icon.png";  // Chapter 73f
 	config.SceneInWindow = false;  // The viewport shows it
 	config.NeedsGame = false;      // Its code can have a mistake that somebody wants to correct (Chapter 72j)

```

The file manager of Windows does not start our program to ask. It looks into the `.exe`, where a **resource file** puts the icon:

**Create `Editor/Editor.rc`:**

```text
// Editor/Editor.rc
// Chapter 73f: Release 0.1 — what Windows shows for the program. GLFW looks for this name too.
GLFW_ICON ICON "Editor.ico"
```

The name `GLFW_ICON` is not our choice. GLFW looks for it, and uses this icon for the window until we set another one.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Panels/PreferencesPanel.h
 )
 target_link_libraries(Editor PRIVATE EditorCore)
+if(WIN32)
+    target_sources(Editor PRIVATE Editor.rc)  # The icon of the file (Chapter 73f)
+endif()

 foreach(target EditorCore Editor)
     if(MSVC)
```

### The fonts

Roboto and Cousine have been in the editor since **Chapter 67d**. Both licenses say that their text has to come along with the font. In a repository, a link did not hurt anybody. In a download, the text must be there.

**Update `VizEngine/src/resources/editor/fonts/README.md`:**

```diff
 From the folder `misc/fonts` of Dear ImGui.

-- Roboto-Medium.ttf, by Christian Robertson. Apache License 2.0, https://fonts.google.com/specimen/Roboto
-- Cousine-Regular.ttf, by Steve Matteson. Copyright (c) 2010 Google Corporation. SIL Open Font License 1.1, https://fonts.google.com/specimen/Cousine
+- Roboto-Medium.ttf, by Christian Robertson. Copyright 2011 Google Inc. Apache License 2.0, see Roboto-LICENSE.txt, https://fonts.google.com/specimen/Roboto
+- Cousine-Regular.ttf, by Steve Matteson. Copyright (c) 2010 Google Corporation. SIL Open Font License 1.1, see Cousine-LICENSE.txt, https://fonts.google.com/specimen/Cousine

 From https://github.com/FortAwesome/Font-Awesome, version 6.7.2.

```

The About window finds them without a change.

---

## Step 4: Linux in a Container

**Create `Packaging/linux/Dockerfile`:**

```dockerfile
# Chapter 73f: the oldest Linux that we support. What is built here runs on all newer ones
FROM ubuntu:22.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    g++ cmake make ninja-build pkg-config xz-utils \
    libgl1-mesa-dev libwayland-dev libxkbcommon-dev wayland-protocols \
    libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev
```

The first line is the system, and the rest are the packages that our own build needs (**Chapter 3**). This file is now also the only complete list of them. If one is missing, the build fails here and not at the computer of a reader.

**Create `Packaging/linux/build.sh`:**

```bash
# Packaging/linux/build.sh
# Chapter 73f: Release 0.1 — runs in the container. /source: the repository, /work: for us, /out: the downloads
set -e
export HOME=/tmp/home LC_ALL=C.UTF-8 XZ_OPT=-T0  # Pack with all cores
mkdir -p $HOME

cmake -S /source -B /work/build -G Ninja -DGIT_SUBMODULE=OFF -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_FLAGS=-g -DCMAKE_CXX_FLAGS=-g  # With debug information
cmake --build /work/build
ctest --test-dir /work/build --output-on-failure --parallel 4

cmake --install /work/build --prefix "/work/$NAME" > /dev/null
cd "/work/$NAME"
sed "s/@NAME@/$NAME/" /source/Packaging/README.txt > README.txt
cp /source/VizEngine/src/resources/licenses.txt LICENSES.txt

# The debug information goes into files of its own. A debugger looks for them next to the program
for file in bin/Editor bin/Player lib/libVizEngine.so; do
    mkdir -p "/work/debug/$NAME/$(dirname $file)"
    objcopy --only-keep-debug $file "/work/debug/$NAME/$file.debug"
    objcopy --strip-all --add-gnu-debuglink="/work/debug/$NAME/$file.debug" $file
done

tar -C /work --owner=0 --group=0 --sort=name -cJf "/out/$NAME-linux-x64.tar.xz" "$NAME"
tar -C /work/debug --owner=0 --group=0 --sort=name -cJf "/out/$NAME-linux-x64-debug.tar.xz" "$NAME"
```

- **`set -e`** ends the script at the first command that fails. This is the most important line. Tests that fail and a package that is made anyway would be worse than no tests.
- **`/source` is read-only** later, when we start the container. So the build cannot change what it builds.
- **`-g` in a Release build** does not make the program slower. It only adds a description of the code for debuggers, and that is large: more than 80 MB packed, and the engine itself has 3.6 MB.
- **`objcopy`** separates the two. If somebody sends you a crash, you unpack the file with the same version next to the program, and the debugger shows names and lines again. The link that `--add-gnu-debuglink` writes contains a checksum, so files of another build are refused.
- **`--owner=0`**: otherwise the archive contains the number of your user.

Look at `ctest` again. One of our tests installs the package and builds a small game with it (**Chapter 68**). So here it runs with GCC 11 on an old system, without any work from us.

---

## Step 5: Windows in a Container

**Create `Packaging/windows/Dockerfile`:**

```dockerfile
# Chapter 73f: the compiler of Visual Studio 2022 on Linux. Wine runs it, and msvc-wine downloads it from Microsoft
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    wine wine64 cmake ninja-build python3 msitools ca-certificates git curl unzip

ARG ACCEPT_MICROSOFT_LICENSE=no
RUN test "$ACCEPT_MICROSOFT_LICENSE" = yes \
    && git clone --quiet https://github.com/mstorsjo/msvc-wine.git /opt/msvc-wine \
    && cd /opt/msvc-wine && git checkout --quiet 38ecd7f1e1d8a0d247e68e1c35499ae089b4fe02 \
    && python3 vsdownload.py --accept-license --major 17 --msvc-version 17.14 --architecture x64 --only-host yes \
        --with-atl no --with-mfc no --with-asan no --with-dia no --dest /msvc \
    && sh install.sh /msvc

# For the tests: they are programs for Windows, and start a CMake for Windows
RUN mkdir /tools && cd /tools \
    && curl -sSLO https://github.com/Kitware/CMake/releases/download/v3.31.6/cmake-3.31.6-windows-x86_64.zip \
    && curl -sSLO https://github.com/ninja-build/ninja/releases/download/v1.12.1/ninja-win.zip \
    && echo "d163cd3ab4959b0a53fa8988f2ddbd2e6c501658201e6a154386bad9dbe4f836  cmake-3.31.6-windows-x86_64.zip" | sha256sum --check \
    && echo "f550fec705b6d6ff58f2db3c374c2277a37691678d6aba463adcbb129108467a  ninja-win.zip" | sha256sum --check \
    && unzip -q cmake-3.31.6-windows-x86_64.zip && mv cmake-3.31.6-windows-x86_64 cmake \
    && unzip -q ninja-win.zip -d cmake/bin && rm ./*.zip
```

**msvc-wine** is a project that downloads the parts of Visual Studio from the servers of Microsoft, and writes small scripts around them, so that `cl` can be called on Linux. We name one commit of it, and check the sum of the two other downloads. Who runs this next year should get the same tools.

The compiler has a license, and you have to accept it yourself. The `ARG` stops the build if you did not. Read it first: the [license of the Build Tools](https://visualstudio.microsoft.com/license-terms/vs2022-ga-diagnosticbuildtools/) says who may use them and for what. Do not upload the finished image anywhere, because it contains the files of Microsoft.

**Create `Packaging/windows/build.sh`:**

```bash
# Packaging/windows/build.sh
# Chapter 73f: Release 0.1 — runs in the container. /source: the repository, /work: for us, /out: the downloads
set -e
export HOME=/tmp/home LC_ALL=C.UTF-8 WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
mkdir -p $HOME
wineboot --init > /dev/null 2>&1
wineserver --wait
wineserver --persistent  # Otherwise, each call of the compiler starts Wine again

# The CMake of Linux calls the compiler for Windows
export PATH=/msvc/bin/x64:$PATH
link="/DEBUG /OPT:REF /OPT:ICF"
CC=cl CXX=cl cmake -S /source -B /work/build -G Ninja -DCMAKE_SYSTEM_NAME=Windows -DGIT_SUBMODULE=OFF \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_TRY_COMPILE_CONFIGURATION=Release \
    -DCMAKE_POLICY_DEFAULT_CMP0141=NEW -DCMAKE_MSVC_DEBUG_INFORMATION_FORMAT=Embedded \
    "-DCMAKE_SHARED_LINKER_FLAGS=$link" "-DCMAKE_EXE_LINKER_FLAGS=$link"
cmake --build /work/build --parallel 12  # With 34 at once, cl.exe sometimes crashes in Wine

cmake --install /work/build --prefix "/work/$NAME" > /dev/null
cd "/work/$NAME"
sed "s/@NAME@/$NAME/; s/\$/\r/" /source/Packaging/README.txt > README.txt
sed "s/\$/\r/" /source/VizEngine/src/resources/licenses.txt > LICENSES.txt
mkdir -p "/work/debug/$NAME/bin"
rm -f bin/*.pdb
cp /work/build/bin/{Editor,Player,VizEngine}.pdb "/work/debug/$NAME/bin"

# The tests run as on a computer with Visual Studio: with its compiler, its libraries, and a CMake for Windows
runtime=$(echo /msvc/VC/Redist/MSVC/*/x64/*.CRT)
redist=$(echo "Z:${runtime%/x64/*}")
source /msvc/bin/x64/msvcenv.sh
export WINEPATH="$WINEPATH;Z:\\tools\\cmake\\bin" CMAKE_GENERATOR=Ninja
export WINEDLLOVERRIDES="mscoree,mshtml=;msvcp140,vcruntime140,vcruntime140_1=n"
cp "$runtime"/*.dll /work/build/bin
(cd /work/build/bin && wine VizEngineTests.exe)

# The package exports the street
cp -r "/work/$NAME" /tmp/engine
cp "$runtime"/*.dll /tmp/engine/bin
cp -r /source/Examples/Street /tmp/street
settings="$HOME/.wine/drive_c/users/$(whoami)/AppData/Roaming/VizPsyche/Editor"
mkdir -p "$settings"
echo "{ \"Code\": { \"Arguments for CMake\": \"-DMSVC_REDIST_DIR=$redist -DCMAKE_TRY_COMPILE_CONFIGURATION=Release\" } }" > "$settings/Editor.preferences.json"
wine /tmp/engine/bin/Editor.exe --export Release Z:/tmp/street/Street.vizproject --to Z:/tmp/export
ls /tmp/export/*/*.exe /tmp/export/*/msvcp140.dll

cd /work
cmake -E tar cf "/out/$NAME-windows-x64.zip" --format=zip "$NAME"
cd debug
cmake -E tar cf "/out/$NAME-windows-x64-debug.zip" --format=zip "$NAME"
```

The first half builds, and the second half tests. They are very different from each other:

| | Building | Testing |
|---|---|---|
| CMake | The one of Linux | The one of Windows |
| Who calls `cl.exe` | A script of msvc-wine | A program for Windows, as at your user's |
| Paths | `/source/...` | `Z:\source\...` |

- **The Wine server** starts with the first program and ends after the last. Between two calls of the compiler it would do so hundreds of times. `--wait` is necessary, because the server of `wineboot` still runs for a moment, and a second one refuses to start.
- **`CMAKE_TRY_COMPILE_CONFIGURATION=Release`**: CMake tries the compiler with a Debug program at first. That needs a tool that fails in Wine.
- **`Embedded` debug information** goes into each `.obj` file. The other way is one database for all, and many compilers at the same time do not share it well in Wine. The linker collects everything into a `.pdb` with `/DEBUG`. This option also switches off two others that make the program smaller, so `/OPT:REF` and `/OPT:ICF` bring them back.
- **`--parallel 12`** is a limit. Ninja starts a few more compilers than you have processors, 34 on ours. Then `cl.exe` crashed in three of four builds, each time at another file. With 12, it did not.
- **`msvcp140=n`** means "native": take the file of Microsoft and not the one that Wine has written itself. Wine 9 looks for it only next to the program. That is why we copy it.
- **Then the package exports the street**, with the runtime of Visual C++ in it (**Chapter 73e**). `ls` fails if one of the files is not there, and with `set -e` the script fails too.

We copy the DLLs of Microsoft next to the *copies*, never into the package. An old one in our folder would win over a newer one of the system, and a game from a newer Visual Studio could crash because of it. Who builds games has Visual Studio, and so has the runtime.

---

## Step 6: Computers That Are Not Ours

The container of Step 4 has many packages that a user does not have. So it cannot notice if one of them is missing. We need a third kind of computer, with only what the editor asks for on its first screen:

**Create `Packaging/check/Dockerfile`:**

```dockerfile
# Chapter 73f: a Linux with nothing but what the start screen of the editor asks for (Chapter 73e)
ARG SYSTEM
FROM $SYSTEM
RUN if command -v apt-get; then apt-get update && apt-get install -y --no-install-recommends cmake make g++ xz-utils; \
    else dnf install -y cmake make gcc-c++ xz tar; fi
```

`ARG SYSTEM` stands before `FROM`, so one file makes both systems.

**Create `Packaging/check/check.sh`:**

```bash
# Packaging/check/check.sh
# Chapter 73f: Release 0.1 — what somebody does after the download, on a computer that has never seen the engine
set -e
tar -C /opt -xf "/out/$NAME-linux-x64.tar.xz"
cp -r /source/Examples/Street /tmp/street
"/opt/$NAME/bin/Editor" --export Release /tmp/street/Street.vizproject --to /tmp/export
ls /tmp/export/*/libStreet.so
```

That is all that a user does, without the clicking. `Editor --export` needs no window (**Chapter 73c**), so it also needs no graphics card, and a container has none. Debian 12 is older and careful, Fedora 43 is new. Between them are most of the systems that people have.

---

## Step 7: One Command

Now the script that calls all of this. It is written in CMake, because every reader has CMake. There will be no "it works with Python 3.9 only".

**Create `Packaging/Package.cmake`:**

```cmake
# Packaging/Package.cmake
# Chapter 73f: Release 0.1 — makes all downloads of one version, and tests them. It needs Docker, Git and CMake:
#
#   cmake -DACCEPT_MICROSOFT_LICENSE=ON -P Packaging/Package.cmake
#
# The Windows part downloads the compiler of Visual Studio, whose license you accept with this option:
# https://visualstudio.microsoft.com/license-terms/vs2022-ga-diagnosticbuildtools/
#
#   -DSYSTEMS=linux   only this one
#   -DDRAFT=ON        with changes that are not committed, to try something. The names end in -draft
cmake_minimum_required(VERSION 3.21)

if(NOT DEFINED SYSTEMS)
    set(SYSTEMS linux windows)
endif()
get_filename_component(root "${CMAKE_CURRENT_LIST_DIR}/.." ABSOLUTE)
set(work "${root}/build/release")

# Stops at the first command that fails
function(run)
    execute_process(COMMAND ${ARGN} WORKING_DIRECTORY "${root}" COMMAND_ERROR_IS_FATAL ANY)
endfunction()

if("windows" IN_LIST SYSTEMS AND NOT ACCEPT_MICROSOFT_LICENSE)
    message(FATAL_ERROR "Read the license of Microsoft first, see the top of this file. Or take -DSYSTEMS=linux")
endif()

```

`execute_process()` goes on after an error if you do not say otherwise. The function `run()` makes sure that nobody forgets it.

**Continue `Packaging/Package.cmake`:**

```cmake
# ----- The source: what is committed, and nothing else -----

file(STRINGS "${root}/CMakeLists.txt" line REGEX "^project\\(VizPsyche VERSION")
string(REGEX MATCH "[0-9]+\\.[0-9]+\\.[0-9]+" version "${line}")
execute_process(COMMAND git status --porcelain WORKING_DIRECTORY "${root}" OUTPUT_VARIABLE changes COMMAND_ERROR_IS_FATAL ANY)
if(DRAFT)
    string(APPEND version "-draft")
elseif(changes)
    message(FATAL_ERROR "These files are not committed, so nobody could make this release again:\n${changes}")
endif()
set(name "VizPsyche-${version}")
message(STATUS "Making ${name} for ${SYSTEMS}")

file(REMOVE_RECURSE "${work}")
file(MAKE_DIRECTORY "${work}/source" "${work}/out")
execute_process(COMMAND git -c core.quotepath=off ls-files --recurse-submodules -- . ":!VizEngine/docs"
    WORKING_DIRECTORY "${root}" OUTPUT_FILE "${work}/files.txt" COMMAND_ERROR_IS_FATAL ANY)
if(DRAFT)  # Also new files, but none that are gone
    execute_process(COMMAND git -c core.quotepath=off ls-files --others --exclude-standard
        WORKING_DIRECTORY "${root}" OUTPUT_VARIABLE others COMMAND_ERROR_IS_FATAL ANY)
    file(APPEND "${work}/files.txt" "${others}")
    file(STRINGS "${work}/files.txt" files)
    file(WRITE "${work}/files.txt" "")
    foreach(file ${files})
        if(EXISTS "${root}/${file}")
            file(APPEND "${work}/files.txt" "${file}\n")
        endif()
    endforeach()
endif()
run("${CMAKE_COMMAND}" -E tar cf "${work}/source.tar" "--files-from=${work}/files.txt")
execute_process(COMMAND "${CMAKE_COMMAND}" -E tar xf "${work}/source.tar" WORKING_DIRECTORY "${work}/source" COMMAND_ERROR_IS_FATAL ANY)

# Only these are not in the repository. The materials and scenes say which ones are needed
set(assets Examples/Street/assets)
file(GLOB_RECURSE texts "${work}/source/${assets}/*.material" "${work}/source/${assets}/*.prefab" "${work}/source/${assets}/*.scene")
foreach(text ${texts})
    file(STRINGS "${text}" lines REGEX "assets/polyhaven/")
    foreach(line ${lines})
        string(REGEX MATCH "polyhaven/[a-z0-9_]+" set "${line}")
        list(APPEND sets "${set}")
    endforeach()
endforeach()
list(REMOVE_DUPLICATES sets)
foreach(set ${sets})
    if(NOT EXISTS "${root}/${assets}/${set}")
        message(FATAL_ERROR "${assets}/${set} is missing. Examples/Street/README.md says where it comes from")
    endif()
    file(COPY "${root}/${assets}/${set}" DESTINATION "${work}/source/${assets}/polyhaven")
endforeach()

```

- **`git ls-files` decides what is in a release**, not the folder. A file that you forgot to add is missing here, the build fails, and you notice it before your users do. `--recurse-submodules` brings the libraries.
- **`git status --porcelain`** prints one line for each change, and nothing if there is none. So the same number of a version always means the same source.
- **`DRAFT`** is for you, while you work on this. Its files have `-draft` in their names, so nobody can mistake them for the real ones.
- **The Poly Haven sets are the exception.** They cannot come from Git. The script reads their names from the scene, the prefabs and the materials. So a set that you do not use any more stays out, and one that you have forgotten stops the script.

**Continue `Packaging/Package.cmake`:**

```cmake
# ----- Build, test and pack, each system in its own container -----

if(CMAKE_HOST_UNIX)  # Otherwise, the files would belong to root
    execute_process(COMMAND id -u OUTPUT_VARIABLE user OUTPUT_STRIP_TRAILING_WHITESPACE)
    execute_process(COMMAND id -g OUTPUT_VARIABLE group OUTPUT_STRIP_TRAILING_WHITESPACE)
    set(user_option "--user=${user}:${group}")
endif()

foreach(system ${SYSTEMS})
    set(license)
    if(system STREQUAL "windows")
        set(license --build-arg ACCEPT_MICROSOFT_LICENSE=yes)
    endif()
    run(docker build --tag vizpsyche-release-${system} ${license} "Packaging/${system}")
    file(MAKE_DIRECTORY "${work}/${system}")
    run(docker run --rm ${user_option} --env "NAME=${name}"
        --volume "${work}/source:/source:ro" --volume "${work}/${system}:/work" --volume "${work}/out:/out"
        vizpsyche-release-${system} bash /source/Packaging/${system}/build.sh)
endforeach()

```

In a container, you are `root` if you say nothing, and then `root` also owns the finished files. You could not delete them without `sudo`. With `--user`, they are yours.

**Continue `Packaging/Package.cmake`:**

```cmake
# ----- Computers that are not ours -----

if("linux" IN_LIST SYSTEMS)
    foreach(other debian:12 fedora:43)
        string(REPLACE ":" "-" tag "vizpsyche-check-${other}")
        run(docker build --tag ${tag} --build-arg "SYSTEM=${other}" Packaging/check)
        run(docker run --rm --volume "${work}/source:/source:ro" --volume "${work}/out:/out:ro" --env "NAME=${name}"
            ${tag} bash /source/Packaging/check/check.sh)
    endforeach()
endif()

```

**Continue `Packaging/Package.cmake`:**

```cmake
# ----- The example, and the checksums -----

file(RENAME "${work}/source/Examples/Street" "${work}/Street")
execute_process(COMMAND "${CMAKE_COMMAND}" -E tar cf "${work}/out/${name}-street.zip" --format=zip Street WORKING_DIRECTORY "${work}" COMMAND_ERROR_IS_FATAL ANY)

file(GLOB downloads RELATIVE "${work}/out" "${work}/out/VizPsyche-*")
set(sums)
foreach(download ${downloads})
    file(SHA256 "${work}/out/${download}" sum)
    file(SIZE "${work}/out/${download}" size)
    math(EXPR size "${size} / 100000")
    string(REGEX REPLACE "(.)$" ".\\1" size "0${size}")
    string(REGEX REPLACE "^0+([1-9])" "\\1" size "${size}")
    message(STATUS "${download}: ${size} MB")
    string(APPEND sums "${sum}  ${download}\n")
endforeach()
file(WRITE "${work}/out/SHA256SUMS" "${sums}")
message(STATUS "Everything is in ${work}/out")
```

**Checksums** say if a download is complete and is the one that you have made. They do not say who you are: somebody who can replace the file can replace the sum next to it too. For that, you would need a signature.

### For the people

Three texts are for others. Download them, and change them if your engine has another name:

```bash
# Windows (PowerShell)
curl.exe -L -o Packaging/README.txt https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Packaging/README.txt
curl.exe -L -o Packaging/CHECKLIST.md https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Packaging/CHECKLIST.md
curl.exe -L -o Examples/Street/README.md https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Examples/Street/README.md

# Linux
curl -L -o Packaging/README.txt https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Packaging/README.txt
curl -L -o Packaging/CHECKLIST.md https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Packaging/CHECKLIST.md
curl -L -o Examples/Street/README.md https://github.com/altpsyche/vis-psyche/raw/e2f06b2c57f4f248792bbc87fe4b81f44aae3ce7/Examples/Street/README.md
```

- **`README.txt`** is in the package. It says how to start, what you need for building a game, and why Windows shows a warning. It is a `.txt`, because on Windows a double click on a `.md` file opens nothing useful.
- **`CHECKLIST.md`** is for a person with a real computer. No container has a screen, a graphics card, a task bar or a real Windows. The list has 14 points, each with something to do and what should happen. Give it to somebody who does not know the engine. You would not notice what is missing, because you know what to do.
- **`README.md`** of the street names the keys, the components and the origin of all models.

---

## Build and Run

First the normal build, as always:

```bash
# Windows
cmake -B build
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure

# Linux
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
```

Then the release. You need Docker, and your user must be allowed to use it. On Windows, work in a Linux of WSL, with a copy of the repository inside of it. We have not tried that.

```text
cmake -DSYSTEMS=linux -DDRAFT=ON -P Packaging/Package.cmake
```

If this works, read the license, and make everything:

```text
git add .
git commit -m "Release 0.1"
cmake -DACCEPT_MICROSOFT_LICENSE=ON -P Packaging/Package.cmake
```

![A terminal with the finished files: the engine for Linux and Windows, the debug information of both, the street, and the file SHA256SUMS with the sum of each one](../images/73f-release.png)

The first run takes longer, because it makes the images. The one for Windows has 6.6 GB. After that, the whole command took between three and five minutes on our computer, with all tests.

### Check it

1. **Unpack the engine for your system** somewhere outside of the repository, and start `bin/Editor`. In the task bar is the new icon. On Linux with Wayland, it may be missing, see below.
2. **Unpack the street, and choose "Add a Project..."** in the list. The editor builds the code, and then you see the picture from the beginning of this chapter.
3. **Press F5 and walk.** At the barrier you cannot go on. Press **F**, and the arm goes up:

   ![The game: the closed barrier across the road, a rubber duck on a gray box at the right side, and the houses in the light of the lamps](../images/73f-game.png)

4. **Click "About" in the menu Help.** Roboto and Cousine are in the list of licenses.
5. **Open the Sandbox.** `street.scene` is gone from the list, and the log has no new warnings.
6. **Break something.** Change the expected value of one test, and run the script with `DRAFT`. It stops, and there is no package. Then change it back.
7. **Change a file, and run it without `DRAFT`.** It names the file, and stops.

### When do we publish it?

Not today. We have a package that builds one street, and we have made both. The first real user finds more in an hour than we do in a week. So we will be that user ourselves: the next chapter begins a new game, and it uses only the download. Then we upload it.

---

## Limits of the Method

- **No real Windows has seen it.** The tests and the export have run in Wine. The checklist is there for the rest.
- **Windows warns at the first start.** Our program is not signed, so SmartScreen does not know it. A certificate costs money each year. `README.txt` tells people what to do.
- **No icon on Linux with Wayland.** There, the desktop takes the icon from a `.desktop` file in the system, and our package installs nothing. A window cannot bring its own picture.
- **The same source does not give the same bytes.** The compiler, the libraries and the options are the same, but the packages of Ubuntu get updates, and the archives contain the time. Projects like Debian go further. This is called a *reproducible build*.
- **Only x64.** No ARM, no macOS.
- **No updates.** Somebody has to download the next version. The editor then asks about their projects (**Chapter 73e**).

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `/source/Packaging/linux/build.sh: No such file or directory` | `.gitignore` ignores the folder, so it is not in the release. Many templates for Visual Studio ignore each folder with the name `Release` | `git check-ignore -v` names the line. That is why our folder is called `Packaging` |
| `GLIBC_2.38 not found` when a user starts the editor | It was built on your own system | Take the package from the container |
| `permission denied` for the Docker socket | Your user may not use Docker | See "Linux post-installation steps" in the manual of Docker |
| The files in `build/release` belong to `root` | No `--user` | `Package.cmake` sets it on Linux |
| The Windows part ends at once with exit code 2 | A Wine server already runs | `wineserver --wait` |
| Tests that read their own source file fail in the container | `-ffile-prefix-map` changes `__FILE__` too | Leave it out. `/source/...` in a program says nothing about you |
| `fatal error C1001: Internal compiler error`, each time in another file | Too many compilers at the same time in Wine | A smaller number after `--parallel` |
| All tests crash in Wine at the start | It takes its own `msvcp140.dll` | Copy the ones of Microsoft next to the program, and `=n` |
| The street is fine in the editor, and pink in the exported game | The Poly Haven folders are links. The export leaves them out, with a warning for each file | Copy them |
| F has no effect at the switch | `Activate` is not registered | `Messages::Register<Activate>("Activate")` |

---

## Milestone

**Chapter 73f Complete — Release 0.1**

At this point, your engine has:

**Two packages**, for Linux and Windows, that work without your computer.

**An example** that people can open, walk through and change.

**One command** that does not make a release if a test fails.

The engine is no longer a folder on your computer. It is something that you can give away.

---

## Exercises

1. **One more system.** Add `ubuntu:24.04` to the systems that try the package. *Check:* the log has a third export, and the line with the compiler shows another version than the ones of Debian and Fedora.
2. **What is in the archive?** Let `build.sh` for Linux stop if the package contains the path of your home folder or a file with more than 20 MB. *Check:* put `/home/` followed by a name into a text of the editor, and make a draft. It must fail and name the file.
3. **Read a crash without the source.** Make a draft for Linux, write `*(volatile int*)nullptr = 1;` into the code behind the button "The Book" before, and start the finished editor in `gdb`. Click the button, and type `bt`. *Check:* the function has no name of its file and no line. Now unpack the debug information over the package, and try again: the line of your mistake is there.

---

## What's Next

The package waits for its first user.

**Chapter 73g: Dune Permit Begins** starts a new game with nothing but the download, and the engine is no longer allowed to help from the inside.

> **Next:** [Chapter 73g: Dune Permit Begins](73g_DunePermitBegins.md)

> **Previous:** [Chapter 73e: Versions and Tools](73e_VersionsAndTools.md)

> **Index:** [Table of Contents](INDEX.md)
