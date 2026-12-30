\newpage

# Chapter 73g: Dune Permit Begins

We unpack the release and become its first user. We start a new game with it: you sit in a booth in a desert, compare visitors with their papers, and stamp them. Whatever you stamp becomes true. The engine is not allowed to help from the inside. We change none of its files, and whatever we miss goes on a list.

---

## Introduction

**Chapter 73f** ended with a package that nobody has used. We know that it starts, and that it exports a street that we had before. We do not know if somebody can *make* something with it.

The honest test is a game that does not exist yet. A user has no Sandbox, no source of the engine and no idea what it looks like inside. They have a folder with `bin/Editor`, and an idea. In this chapter, that user is you.

The idea is called **Dune Permit**. It is more than a test, because the game stays with us for the rest of this book. So it needs one thought that makes it worth finishing:

> **The stamp does not check the truth. It makes the truth.**

Somebody arrives at noon with a paper that says "Arrived: at night". That is wrong, and you can deny it. Or you approve it. Then the paper is right, because the sun goes down.

---

## What We're Building

![Noon in a desert, seen from a desk. A man with a red shirt and a tall hat stands behind it. His paper says that he has arrived at night. On the desk are a clipboard, a green stamp and a red stamp](../images/73g-day.png)

| Class / File | Description |
|---|---|
| **DunePermit/** | A project of its own, made by the editor. Nothing of it is in the folder of the engine. |
| **Head** | Turns the camera with the mouse. |
| **Stamp** | Lights up when you look at it, and sends a message when you click. |
| **Visitor** | Has a paper, and walks where it is told to. |
| **Day** | The rules: one visitor after the other, the change of the world, the report. |
| **main.scene** | You build it in the editor. |

---

## Background

### The puzzle on paper

As in **Chapter 66f**, the rules come before the code. If they do not fit on a small piece of paper, the game is too big:

1. Three visitors come, one after the other. Each has a paper.
2. You see the visitor, the world and the paper. You approve or deny.
3. Who is approved goes in. Who is denied goes back.
4. If an approved paper says something wrong about the world, the world changes, and stays like this.
5. After the third visitor there is a report. It gives no points. Then you can begin another day.

The three visitors look like three equal tasks, but they are one story:

| Visitor | The paper says | At noon | At night |
|---|---|---|---|
| Ilse | Clothes: purple. Luggage: one suitcase | right | right |
| Otto | Arrived: at night | **wrong** | right |
| Vera | Weather: the sun is shining | right | **wrong** |

Ilse shows how it works, and nothing strange happens. Otto is the first mistake. If you deny him, Vera's paper is right. If you approve him, *her* paper is wrong now, although nobody has changed it. And if you approve her too, the sun comes back.

So one decision has an effect on the next one. This is the smallest version of what we want, and it needs no more than three people. The report must not say "2 of 3 correct", because there is no correct. It says what you have done, and how the world is now.

### The work of other people

The models in this game are made by artists. They give them away for free, but "free" has two meanings here:

| License | You may | You must |
|---|---|---|
| **CC0** | Everything: use, change, sell | Nothing |
| **CC BY** | Everything: use, change, sell | Name the artist, the work and the license, and say if you have changed it |

We name everybody, also where we do not have to. Somebody has built each cactus. The names belong in three places: in a file next to the models, in the finished game, and on the screen where a player can find them.

There are other licenses that look similar. **NC** forbids to earn money with it, and **ND** forbids to change it. With both, you find the problem on the day when you want to sell the game. Look at the license before you like the model.

### Who knows what?

```mermaid
flowchart LR
    H["Head<br/>where the player looks"] --> S["Stamp<br/>lights up, is pressed"]
    S -->|Stamped| D["Day<br/>the rules"]
    D -->|WalkTo| V["Visitor<br/>paper, way"]
    D -->|Hour| W["Sky"]
```

It has the same shape as in **Chapter 66f**. A stamp does not know what it means to be approved. A visitor does not know if their paper is right. Only `Day` knows the rules, and all of them stand in one function that you can read from top to bottom.

---

## Step 1: A User

Unpack the package for your system from **Chapter 73f** beside the folder of the engine, and start `bin/Editor` in it. From now on, forget the other one in your `build` folder.

Press **Ctrl+N** in the list of projects. The name is `DunePermit`, the place is the folder in which your engine folder is, and the template is **Empty**. Click "Create and Open". You could take any other place, but the paths in this chapter begin with `../DunePermit`, as those of DuckDuckRun did.

As with DuckDuckRun, the name has no space, because the folder, the library and the C++ file get it too. Players should see a better one: open **File > Project Settings...**, and write `Dune Permit` into **Title**.

The editor builds the code of the template, and shows a sky, a sun and a camera. That is the whole start.

The game gets a repository of its own. It is not a part of the engine, and somebody who wants the one does not want the other:

```text
cd ../DunePermit
git init
```

---

## Step 2: Models with Names

The models are collected already, with materials, and put together into prefabs. You can leave the editor open. It finds new files by itself.

```text
# Windows (PowerShell) and Linux, in the folder of the game. On Windows, write curl.exe
curl -L -o models.tar.gz https://github.com/altpsyche/DunePermit/archive/5d056f7b25c5faca27e29671029466850e32406b.tar.gz
tar -xf models.tar.gz --strip-components=1
```

You can delete `models.tar.gz` now. Look around in the panel "Assets":

![The asset browser with pictures of the prefabs: a booth, a clipboard, the desert, a fence, a lamp post, lights, a stamp, a suitcase, a top hat, a visitor and a wide hat](../images/73g-prefabs.png)

| Folder | From | License |
|---|---|---|
| `models/characters`, `nature`, `furniture`, `building`, `graveyard` | [Kenney](https://kenney.nl) | CC0 |
| `models/polypizza` | Seven models by Poly by Google, jeremy, William Murphy, Ryan Dewalt, smallbigsquare and Quaternius, from [Poly Pizza](https://poly.pizza) | CC BY 3.0, and two of them CC0 |

Open `assets/CREDITS.md`. It has a line for each model with the artist, the license and the address where we have found it. It also says what we have changed: sizes, and most of the colors. When you add a model of your own, write its line *before* you use it. After two weeks, nobody remembers where the nice chair came from.

The visitor and the stamp are only looks. They have no components of a game, because there is no game yet.

---

## Step 3: A Place

Drag `desert.prefab` and then `booth.prefab` from the asset browser onto the empty space in the hierarchy. They appear in front of the camera, because the editor does not know where you want them (**Chapter 72**). Both belong into the origin: select one, and click the arrow behind **Position** in the inspector. Then the other one.

Now the values. The left column is the entity:

| Entity | Component | Values |
|---|---|---|
| Camera | Transform | Position 0, 1.62, -0.25. Rotation 9, 0, 0 |
| Camera | Camera Lens | FOV 52, Near Plane 0.05, Far Plane 300 |
| Sun | Directional Light | Diffuse 5.2, 4.5, 3.6 |
| Sky | Environment | IBL Intensity 0.75 |
| Sky | Atmosphere | Use Time on, Hour 12, Noon Height 24, North -108, Haze 2, Sunset 0.25 |

Then choose **View > Go to the Camera of the Scene**, and save with Ctrl+S:

![The editor. The viewport shows a brown desk with books, and behind it a road, a wooden fence and violet statues in the desert. The hierarchy has five entries: Sky, Sun, Camera, Desert and Booth](../images/73g-booth.png)

- **The desk is in front of you, not below you.** The eyes are at 1.62 meters and look 9 degrees down. So the face of a visitor and the stamps are both in the picture.
- **Noon Height 24** is a winter sun. With a low sun, the shadows are long, the faces are bright, and the statues have a dark side.
- **North** turns the path of the sun until it shines from behind the player at noon.
- **Use Time** is the important one. The sun does not follow its arrow any more, but the hour (**Chapter 58d**). In Step 6, the game only changes this one number.

---

## Step 4: Looking Around

The player stands. Walking needs walls that stop you, and we do not have them yet. For a desk, turning the head is enough.

**Replace `../DunePermit/assets/input.json`:**

```json
{
  "Look": { "type": "motion", "bindings": [ "MouseMove", { "control": "RightStick", "speed": 900 } ] },
  "Use": { "type": "button", "bindings": [ "MouseLeft", "GamepadA" ] },
  "LetGo": { "type": "button", "bindings": [ "Escape" ] }
}
```

The template has this file already, with nothing in it. You could also make the three actions in the project settings (**Chapter 73b**).

Then open the code with **Game > Open the Code**, and replace everything in the file:

**Replace `../DunePermit/src/DunePermit.cpp`:**

```cpp
// Dune Permit: compare the visitor with the paper, and stamp it. What is stamped becomes true.

#include <VizEngine/Game.h>

#include <cmath>

using namespace VizEngine;

// For the camera: the player stands behind the desk and looks around
struct Head : Behaviour
{
	float LookSpeed = 0.12f;  // Degrees for each pixel of the mouse
	float MostAside = 75.0f;  // Degrees to each side
	float MostUp = 35.0f;
	float MostDown = 45.0f;

	void OnStart() override
	{
		m_IsLooking = true;
		m_Middle = Get<Transform>().Rotation.y;
	}
	void OnDisable() override { Input::SetCursorCaptured(false); }

	void OnUpdate(float) override
	{
		const InputActions& actions = Engine::Get().GetActions();
		if (actions.IsPressed("LetGo")) m_IsLooking = false;
		Input::SetCursorCaptured(m_IsLooking);
		if (!m_IsLooking) return;

		const glm::vec2 look = glm::radians(LookSpeed) * actions.GetVector("Look");
		glm::vec3& rotation = Get<Transform>().Rotation;
		rotation.x = glm::clamp(rotation.x - look.y, -glm::radians(MostUp), glm::radians(MostDown));  // Down is positive
		rotation.y = glm::clamp(rotation.y - look.x, m_Middle - glm::radians(MostAside), m_Middle + glm::radians(MostAside));
	}

	// Later than everybody else: the click that takes the mouse back is not for them
	void OnLateUpdate(float) override
	{
		if (Engine::Get().GetActions().IsPressed("Use")) m_IsLooking = true;
	}

private:
	bool m_IsLooking = false;
	float m_Middle = 0.0f;
};

VP_GAME(SceneRuntime&)
{
	ComponentRegistry::Register<Head>("Head")
		.Field("LookSpeed", &Head::LookSpeed, { 0.0f, 2.0f })
		.Field("MostAside", &Head::MostAside, { 0.0f, 180.0f })
		.Field("MostUp", &Head::MostUp, { 0.0f, 89.0f })
		.Field("MostDown", &Head::MostDown, { 0.0f, 89.0f });
}
```

- **A motion is not multiplied by the time.** The mouse reports a way, not a speed (**Chapter 64**).
- **The limits count from the first direction.** `m_Middle` is the angle that the camera has in the scene. If you turn the booth one day, the head still looks to its window.
- **Escape gives the mouse back**, and a click takes it again. `OnLateUpdate()` runs after `OnUpdate()` of everybody else. So the click that takes the mouse back does nothing in the game: when the others see it, the player is not looking yet.

Save the file. The editor builds it, and the component exists. Select the camera, click **Add Component**, and take **Head**. Press **F5**, click into the picture, and look around. The game has the keys now, also F5. **Shift+F1** gives them back to the editor (**Chapter 71g**), and then F5 stops the game.

---

## Step 5: Two Stamps

Which stamp does the player mean? In most games, a ray goes from the eye into the scene, and the first thing that it hits is the answer. For objects in a game, we have no such ray. But we know where the camera is, where it looks and where the stamp is. So we can ask a simpler question: *how large is the angle between the view and the way to the stamp?*

$$
\cos \alpha = \hat{v} \cdot \hat{w}
$$

In words: for two directions of length 1, the dot product is the cosine of the angle between them. It is 1 if you look directly at the stamp, and becomes smaller the more you look past it.

**Update `../DunePermit/src/DunePermit.cpp`:**

```diff

 using namespace VizEngine;

+// Shows or hides a part of the scene, if there is one
+static void ShowPart(Scene& scene, entt::entity part, bool show)
+{
+	if (scene.GetRegistry().valid(part))
+		scene.SetEnabled(part, show);
+}
+
 // For the camera: the player stands behind the desk and looks around
 struct Head : Behaviour
 {
...
 	float MostAside = 75.0f;  // Degrees to each side
 	float MostUp = 35.0f;
 	float MostDown = 45.0f;
+
+	bool IsLooking() const { return m_IsLooking; }

 	void OnStart() override
 	{
...
 	float m_Middle = 0.0f;
 };

+// A stamp on the desk. It lights up while the player looks at it
+struct Stamp : Behaviour
+{
+	bool Approves = false;
+	float Reach = 6.5f;  // Degrees between the view and the stamp
+	entt::entity Glow = entt::null;
+
+	void OnStart() override { m_Height = Get<Transform>().Position.y; }
+	void OnDisable() override { ShowPart(GetScene(), Glow, false); }
+
+	void OnUpdate(float) override
+	{
+		const bool isSeen = IsSeen();
+		ShowPart(GetScene(), Glow, isSeen);
+		if (isSeen && Engine::Get().GetActions().IsPressed("Use"))
+		{
+			Stop(m_Story);
+			m_Story = Run(Press());
+		}
+	}
+
+private:
+	bool IsSeen() const
+	{
+		const entt::entity camera = GetScene().GetActiveCamera();
+		const Head* head = Find<Head>(camera);
+		if (!head || !head->IsLooking()) return false;
+		const glm::mat4 view = GetScene().ComputeWorldMatrix(camera);
+		const glm::vec3 way(GetScene().ComputeWorldMatrix(GetEntity())[3] - view[3]);
+		return glm::dot(glm::normalize(way), glm::normalize(glm::vec3(view[2]))) > std::cos(glm::radians(Reach));
+	}
+
+	Task Press()
+	{
+		constexpr int steps = 18;
+		for (int i = 1; i <= steps; i++)
+		{
+			const float part = static_cast<float>(i) / steps;
+			Get<Transform>().Position.y = m_Height + 0.12f * std::sin(part * glm::two_pi<float>()) * (part < 0.5f ? 1.0f : 0.1f);
+			co_await NextStep{};
+		}
+		Get<Transform>().Position.y = m_Height;
+	}
+
+	float m_Height = 0.0f;
+	int m_Story = 0;
+};
+
 VP_GAME(SceneRuntime&)
 {
 	ComponentRegistry::Register<Head>("Head")
...
 		.Field("MostAside", &Head::MostAside, { 0.0f, 180.0f })
 		.Field("MostUp", &Head::MostUp, { 0.0f, 89.0f })
 		.Field("MostDown", &Head::MostDown, { 0.0f, 89.0f });
+	ComponentRegistry::Register<Stamp>("Stamp")
+		.Field("Approves", &Stamp::Approves)
+		.Field("Reach", &Stamp::Reach, { 1.0f, 45.0f })
+		.Field("Glow", &Stamp::Glow);
 }
```

- **`view[2]`** is the third column of the matrix of the camera: its own z axis, given in the world. Our camera looks along +z.
- **`Reach`** is an angle, so every stamp is equally easy to hit, near or far. From the camera, the two stamps are 13 degrees apart. With 6.5 for each, there is no direction in which both shine, and a click could never use both.
- **`Glow`** is a slightly larger copy of the wood that shines. It only has to be switched on and off, so the stamp does not need to know anything about materials.
- **The way down is one swing of a sine.** The first half goes up, as if a hand takes the stamp. The second half goes down and is ten times smaller, because there is the desk.
- **`Stop(m_Story)`** ends the last press if you click quickly. Two coroutines that move the same stamp would fight.

After the build, put the first stamp onto the desk:

1. Drag `stamp.prefab` into the hierarchy. Call it `Stamp Approve`, with the position -0.22, 0.9, 0.92.
2. Add the component **Stamp**. Switch **Approves** on. For **Glow**, take the part `Glow` of this stamp.
3. This should be true for every stamp, so it belongs into the file. Click "1 change in this copy", then the three dots behind **Stamp**, and choose the file below **Apply to** (**Chapter 70b**).

![The inspector shows the entity Stamp Approve with the component Stamp. A small window lists one change in this copy, and its menu Apply to offers the file stamp.prefab](../images/73g-apply.png)

Now the second one:

1. Press Ctrl+D. Call the copy `Stamp Deny`, move it to -0.56, 0.9, 0.92, and switch **Approves** off.
2. Open its branch, and the branch `Look` in it. Click on `Block`, hold Shift, and click on `Cap_2`. The inspector shows five entities. Choose `red.material` as their material.
3. Do the same with the five parts below `Glow`, and take `glow_red.material`.

The second stamp has kept its component, its glow and its model, and differs in a few values. Press **F5**, and look at one after the other:

![The game. The green stamp shines brightly, because the player looks at it. The red one beside it is dark](../images/73g-stamp.png)

---

## Step 6: Somebody Comes

A visitor needs a paper and legs. The legs are a coroutine that others can wait for. The paper is a list of lines.

**Update `../DunePermit/src/DunePermit.cpp`:**

```diff
 	float m_Middle = 0.0f;
 };

+// The player has used a stamp
+struct Stamped { bool IsApproved = false; };
+
 // A stamp on the desk. It lights up while the player looks at it
 struct Stamp : Behaviour
 {
 	bool Approves = false;
 	float Reach = 6.5f;  // Degrees between the view and the stamp
 	entt::entity Glow = entt::null;
+	entt::entity Target = entt::null;  // Who wants to know it

 	void OnStart() override { m_Height = Get<Transform>().Position.y; }
 	void OnDisable() override { ShowPart(GetScene(), Glow, false); }
...
 		{
 			Stop(m_Story);
 			m_Story = Run(Press());
+			Messages::Send(GetScene(), Target, Stamped{ Approves }, GetEntity());
 		}
 	}

...

 	float m_Height = 0.0f;
 	int m_Story = 0;
+};
+
+// Somebody with a paper
+struct Visitor : Behaviour
+{
+	std::vector<std::string> Lines;  // What stands in the paper
+	float Speed = 1.6f;              // Meters per second
+
+	Task WalkTo(glm::vec3 place)
+	{
+		constexpr float step = static_cast<float>(GameClock::StepTime);
+		Transform& body = Get<Transform>();
+		const float ground = body.Position.y;
+		for (float time = 0.0f; ; time += step)
+		{
+			const glm::vec2 way(place.x - body.Position.x, place.z - body.Position.z);
+			const float distance = glm::length(way);
+			if (distance <= Speed * step) break;
+			const glm::vec2 next = Speed * step * way / distance;
+			body.Position += glm::vec3(next.x, 0.0f, next.y);
+			body.Position.y = ground + 0.04f * std::abs(std::sin(7.0f * time));
+			body.Rotation.y = std::atan2(-way.x, -way.y);  // The face is at -z
+			co_await NextStep{};
+		}
+		body.Position = glm::vec3(place.x, ground, place.z);
+		body.Rotation.y = 0.0f;
+	}
+};
+
+// The rules of the game, from top to bottom
+struct Day : Behaviour
+{
+	std::vector<entt::entity> Visitors;  // In the order in which they come
+	entt::entity Paper = entt::null;     // Lies on the desk while somebody waits
+	glm::vec3 Window{ 0.0f, 0.0f, 3.3f };
+	glm::vec3 WayIn{ -9.0f, 0.0f, 7.5f };  // For those who are approved
+	glm::vec3 WayBack{ 11.0f, 0.0f, 4.2f };
+
+	void OnStart() override
+	{
+		Run(Live());
+	}
+
+	void OnStamped(const Stamped& stamped, entt::entity)
+	{
+		if (m_IsWaiting) m_Answer = stamped.IsApproved;
+	}
+
+	void OnUpdate(float) override
+	{
+		if (m_Text.empty()) return;
+		UIManager& ui = Engine::Get().GetUIManager();
+		ui.StartOverlay("Paper");
+		for (const std::string& line : m_Text) ui.Text("%s", line.c_str());
+		ui.EndWindow();
+	}
+
+private:
+	Task Live()
+	{
+		for (entt::entity entity : Visitors)
+		{
+			Visitor* visitor = Find<Visitor>(entity);
+			if (!visitor) continue;
+			co_await visitor->WalkTo(Window);
+
+			ShowPart(GetScene(), Paper, true);
+			m_Text = visitor->Lines;
+			m_Text.insert(m_Text.end(), { "", "Is the paper right? Look at a stamp, and click." });
+			m_Answer.reset();
+			m_IsWaiting = true;
+			co_await Until{ [this] { return m_Answer.has_value(); } };
+			m_IsWaiting = false;
+			m_Text.clear();
+			co_await Seconds{ 0.6f };
+			ShowPart(GetScene(), Paper, false);
+
+			const bool isApproved = *m_Answer;
+			co_await visitor->WalkTo(isApproved ? WayIn : WayBack);
+		}
+	}
+
+	std::vector<std::string> m_Text;
+	std::optional<bool> m_Answer;
+	bool m_IsWaiting = false;
 };

 VP_GAME(SceneRuntime&)
...
 	ComponentRegistry::Register<Stamp>("Stamp")
 		.Field("Approves", &Stamp::Approves)
 		.Field("Reach", &Stamp::Reach, { 1.0f, 45.0f })
-		.Field("Glow", &Stamp::Glow);
+		.Field("Glow", &Stamp::Glow)
+		.Field("Target", &Stamp::Target);
+	ComponentRegistry::Register<Visitor>("Visitor")
+		.Field("Lines", &Visitor::Lines)
+		.Field("Speed", &Visitor::Speed, { 0.1f, 10.0f });
+	ComponentRegistry::Register<Day>("Day")
+		.Field("Visitors", &Day::Visitors)
+		.Field("Paper", &Day::Paper)
+		.Field("Window", &Day::Window)
+		.Field("WayIn", &Day::WayIn)
+		.Field("WayBack", &Day::WayBack)
+		.Receives<&Day::OnStamped>();
 }
```

Read `Live()` again, slowly. It is the game: somebody comes, the paper lies on the desk, we wait, the paper is gone, somebody goes. There is no variable with the name of a state, and no function that asks in each frame which state it is. `co_await` keeps our place in the story (**Chapter 66c**).

- **`Until` waits for `m_Answer`**, and a message fills it. `std::optional` has three states in one variable: no answer yet, approved, denied.
- **`m_IsWaiting`** ignores a stamp that somebody uses while nobody stands at the desk.
- **`WalkTo()` moves in fixed steps**, so everybody needs the same time on every computer. The picture between two steps comes from **Smooth Motion** (**Chapter 63b**).
- **The small hop** with `std::sin` is everything that we have instead of moving legs. It is surprising how much it helps.
- **The text is an overlay.** It lies over the picture and not on the paper.

In the editor:

1. Drag `clipboard.prefab` into the hierarchy. Call it `Paper`, with the position 0.33, 0.905, 0.8. Switch it off with **Visibility > Switch Off in the Game**.
2. Drag `visitor.prefab` into the hierarchy, and call it `Vera`. Add **Smooth Motion** and **Visitor**, and apply both to `visitor.prefab`, as with the stamp.
3. Make two copies with Ctrl+D, `Otto` and `Ilse`. Each one gets their own values:

| | Position | Scale | Lines |
|---|---|---|---|
| Ilse | 4.6, 0, 3.8 | 0.98 | `ILSE`, `Clothes: purple`, `Luggage: one suitcase` |
| Otto | 6, 0, 3.8 | 1.06 | `OTTO`, `Clothes: red`, `Hat: tall`, `Arrived: at night` |
| Vera | 7.3, 0, 3.8 | 0.94 | `VERA`, `Clothes: green`, `Hat: wide`, `Weather: the sun is shining` |

4. All three look like Vera. Open the branch `Character` of Otto, select its six parts, and choose `skin_man.material`. Ilse gets `skin_womanAlternative.material`.
5. Drag things *onto* a visitor in the hierarchy, and they walk along:

| Prefab | Onto | Position |
|---|---|---|
| `suitcase.prefab` | Ilse | -0.42, 0.1, -0.05 |
| `top_hat.prefab` | Otto | 0, 1.745, 0 |
| `wide_hat.prefab` | Vera | 0, 1.7, 0 |

6. Make an empty entity, call it `Day`, and add the component **Day**. Drag Ilse, Otto and Vera into the list **Visitors**, in this order, and `Paper` into its field.
7. Select both stamps, and choose `Day` as their **Target**.

![The editor with Vera selected. The inspector shows the components Smooth Motion and Visitor, with four lines of text. Paper, Ilse, Otto, Vera, Day and the two stamps are in the hierarchy](../images/73g-visitor.png)

Press **F5**. Ilse comes, you decide, and she goes. Then Otto, then Vera. It works, and it is boring. The stamps have no meaning yet: approved and denied differ only in the direction.

---

## Step 7: The Stamp Makes It True

Now the thought from the beginning. A paper can claim something about the world, and the rules make it true.

**Update `../DunePermit/src/DunePermit.cpp`:**

```diff
 // Somebody with a paper
 struct Visitor : Behaviour
 {
+	enum Claims { Nothing, Night, Day };
+
 	std::vector<std::string> Lines;  // What stands in the paper
+	int Claim = Nothing;             // What it says about the world
 	float Speed = 1.6f;              // Meters per second

 	Task WalkTo(glm::vec3 place)
...
 struct Day : Behaviour
 {
 	std::vector<entt::entity> Visitors;  // In the order in which they come
+	entt::entity Sky = entt::null;       // Has the hour
 	entt::entity Paper = entt::null;     // Lies on the desk while somebody waits
+	entt::entity Lamps = entt::null;     // Shine at night
 	glm::vec3 Window{ 0.0f, 0.0f, 3.3f };
 	glm::vec3 WayIn{ -9.0f, 0.0f, 7.5f };  // For those who are approved
 	glm::vec3 WayBack{ 11.0f, 0.0f, 4.2f };
+	float ChangeTime = 5.0f;  // Seconds between noon and midnight

 	void OnStart() override
 	{
...

 	void OnUpdate(float) override
 	{
+		ShowPart(GetScene(), Lamps, IsNight(0.8f));  // Already at sunset
 		if (m_Text.empty()) return;
 		UIManager& ui = Engine::Get().GetUIManager();
 		ui.StartOverlay("Paper");
...
 			ShowPart(GetScene(), Paper, false);

 			const bool isApproved = *m_Answer;
+			if (isApproved) co_await MakeTrue(visitor->Claim);
 			co_await visitor->WalkTo(isApproved ? WayIn : WayBack);
 		}
+	}
+
+	// The world follows the paper
+	Task MakeTrue(int claim)
+	{
+		Atmosphere* sky = Find<Atmosphere>(Sky);
+		if (!sky || claim == Visitor::Nothing || (claim == Visitor::Night) == IsNight()) co_return;
+		const float start = sky->Hour;
+		const float hours = std::fmod((claim == Visitor::Night ? 24.0f : 12.0f) - start + 24.0f, 24.0f);
+		const int steps = static_cast<int>(ChangeTime / GameClock::StepTime);
+		for (int i = 1; i <= steps; i++)
+		{
+			sky->Hour = std::fmod(start + hours * glm::smoothstep(0.0f, 1.0f, static_cast<float>(i) / steps), 24.0f);
+			co_await NextStep{};
+		}
+	}
+
+	bool IsNight(float early = 0.0f) const
+	{
+		const Atmosphere* sky = Find<Atmosphere>(Sky);
+		return sky && (sky->Hour < 6.0f + early || sky->Hour > 18.0f - early);
 	}

 	std::vector<std::string> m_Text;
...
 		.Field("Target", &Stamp::Target);
 	ComponentRegistry::Register<Visitor>("Visitor")
 		.Field("Lines", &Visitor::Lines)
+		.Choice("Claim", &Visitor::Claim, { "Nothing", "Night", "Day" })
 		.Field("Speed", &Visitor::Speed, { 0.1f, 10.0f });
 	ComponentRegistry::Register<Day>("Day")
 		.Field("Visitors", &Day::Visitors)
+		.Field("Sky", &Day::Sky)
 		.Field("Paper", &Day::Paper)
+		.Field("Lamps", &Day::Lamps)
 		.Field("Window", &Day::Window)
 		.Field("WayIn", &Day::WayIn)
 		.Field("WayBack", &Day::WayBack)
+		.Field("ChangeTime", &Day::ChangeTime, { 0.1f, 60.0f })
 		.Receives<&Day::OnStamped>();
 }
```

- **One line in `Live()`** is the whole idea of the game: `if (isApproved) co_await MakeTrue(visitor->Claim);`. The visitor waits until the world fits, and then goes in.
- **The time never runs backwards.** `hours` is the way *forward* to the wanted hour. From noon to midnight, it goes through the evening. From midnight to noon, it goes through the morning, and you see a sunrise.
- **Midnight is 24 and also 0.** The outer `std::fmod()` makes one out of the other, and the first condition of `IsNight()` is true for it.
- **It takes five seconds, and not one frame.** The player must see that *their* stamp has done this. If the light just changed, it would look like a mistake.
- **`IsNight(0.8f)`** switches the lamps on 48 minutes before sunset. If they came on exactly with the last light, there would be a moment that is completely dark.

In the editor:

1. Drag `night_lights.prefab` into the hierarchy, and set its position back to the origin. Call it `Night Lights`, and switch it off in the game, as the paper.
2. Give Otto the **Claim** `Night`, and Vera the claim `Day`.
3. Select `Day`, and fill **Sky** and **Lamps**.
4. Select `Sky`. The night of a desert has more stars: **Night Color** 0.01, 0.02, 0.052, **Stars** 0.8, **Star Brightness** 2, **Moon Brightness** 3.5. To see what you do, set **Hour** to 0, and back to 12 at the end.

Approve Otto:

| Before | After |
|---|---|
| ![Noon in the desert. Otto stands at the desk](../images/73g-day.png) | ![The same view at night. Stars are in the sky, the lamp posts and the lamp on the desk shine, and Otto stands in warm light](../images/73g-night.png) |

---

## Step 8: The Report

After Vera, nothing happens, and the player does not know if the game is over. It needs an end, and a reason to try the other stamp.

**Update `../DunePermit/assets/input.json`:**

```diff
   "Use": { "type": "button", "bindings": [ "MouseLeft", "GamepadA" ] },
-  "LetGo": { "type": "button", "bindings": [ "Escape" ] }
+  "LetGo": { "type": "button", "bindings": [ "Escape" ] },
+  "Credits": { "type": "button", "bindings": [ "C", "GamepadBack" ] },
+  "NextDay": { "type": "button", "bindings": [ "Enter", "GamepadStart" ] }
 }
```

`Live()` gets a loop for the days around the one for the visitors, so all of its lines move:

**Replace `Live()` in `../DunePermit/src/DunePermit.cpp`:**

```cpp
	Task Live()
	{
		while (true)
		{
			std::vector<std::string> report = { "REPORT OF THE DAY", "" };
			m_HasChanged = false;
			for (entt::entity entity : Visitors)
			{
				Visitor* visitor = Find<Visitor>(entity);
				if (!visitor) continue;
				co_await visitor->WalkTo(Window);

				ShowPart(GetScene(), Paper, true);
				m_Text = visitor->Lines;
				m_Text.insert(m_Text.end(), { "", "Is the paper right? Look at a stamp, and click." });
				m_Answer.reset();
				m_IsWaiting = true;
				co_await Until{ [this] { return m_Answer.has_value(); } };
				m_IsWaiting = false;
				m_Text.clear();
				co_await Seconds{ 0.6f };
				ShowPart(GetScene(), Paper, false);

				const bool isApproved = *m_Answer;
				report.push_back(Find<Name>(entity)->Value + (isApproved ? ": approved" : ": denied"));
				if (isApproved) co_await MakeTrue(visitor->Claim);
				co_await visitor->WalkTo(isApproved ? WayIn : WayBack);
			}

			report.insert(report.end(), { "", IsNight() ? "It is night at the checkpoint." : "The sun shines at the checkpoint.",
				m_HasChanged ? "It has always been like this." : "It was a day like every other.", "", "Enter: another day", "Hold C: credits" });
			m_Text = report;
			co_await Until{ [] { return Engine::Get().GetActions().IsPressed("NextDay"); } };
			m_Text.clear();
			for (size_t i = 0; i < Visitors.size(); i++)
				if (Transform* place = Find<Transform>(Visitors[i])) place->Position = m_Queue[i];
		}
	}
```

The rest are small additions:

**Update `../DunePermit/src/DunePermit.cpp`:**

```diff
 	entt::entity Sky = entt::null;       // Has the hour
 	entt::entity Paper = entt::null;     // Lies on the desk while somebody waits
 	entt::entity Lamps = entt::null;     // Shine at night
+	std::vector<std::string> Credits;    // Who has made the models
 	glm::vec3 Window{ 0.0f, 0.0f, 3.3f };
 	glm::vec3 WayIn{ -9.0f, 0.0f, 7.5f };  // For those who are approved
 	glm::vec3 WayBack{ 11.0f, 0.0f, 4.2f };
...

 	void OnStart() override
 	{
+		for (entt::entity visitor : Visitors)
+			m_Queue.push_back(Find<Transform>(visitor) ? Find<Transform>(visitor)->Position : glm::vec3(0.0f));
 		Run(Live());
 	}

...
 	void OnUpdate(float) override
 	{
 		ShowPart(GetScene(), Lamps, IsNight(0.8f));  // Already at sunset
-		if (m_Text.empty()) return;
+		const std::vector<std::string>& text = Engine::Get().GetActions().IsHeld("Credits") ? Credits : m_Text;
+		if (text.empty()) return;
 		UIManager& ui = Engine::Get().GetUIManager();
 		ui.StartOverlay("Paper");
-		for (const std::string& line : m_Text) ui.Text("%s", line.c_str());
+		for (const std::string& line : text) ui.Text("%s", line.c_str());
 		ui.EndWindow();
 	}

...
 	{
 		Atmosphere* sky = Find<Atmosphere>(Sky);
 		if (!sky || claim == Visitor::Nothing || (claim == Visitor::Night) == IsNight()) co_return;
+		m_HasChanged = true;
 		const float start = sky->Hour;
 		const float hours = std::fmod((claim == Visitor::Night ? 24.0f : 12.0f) - start + 24.0f, 24.0f);
 		const int steps = static_cast<int>(ChangeTime / GameClock::StepTime);
...
 		return sky && (sky->Hour < 6.0f + early || sky->Hour > 18.0f - early);
 	}

+	std::vector<glm::vec3> m_Queue;
 	std::vector<std::string> m_Text;
 	std::optional<bool> m_Answer;
 	bool m_IsWaiting = false;
+	bool m_HasChanged = false;  // The world is not the same as in the morning
 };

 VP_GAME(SceneRuntime&)
...
 		.Field("Sky", &Day::Sky)
 		.Field("Paper", &Day::Paper)
 		.Field("Lamps", &Day::Lamps)
+		.Field("Credits", &Day::Credits)
 		.Field("Window", &Day::Window)
 		.Field("WayIn", &Day::WayIn)
 		.Field("WayBack", &Day::WayBack)
```

- **"It has always been like this."** The report does not explain, and it does not judge. If nothing has changed, it says "It was a day like every other". This is the only hint that there are other days.
- **`m_HasChanged`** is a variable of its own. At first, we compared the morning with the evening. But if you approve all three, the sun goes down *and comes back*, and the report said that nothing had happened.
- **The world stays as it is.** Only the visitors go back to their places. If the second day begins at night, Otto's paper is right and Vera's is wrong. We get a second puzzle from the same three people.
- **The credits** are in the game, not only in a file. `Day` shows them as long as the key is held.

Select `Day`, and fill the list **Credits**. You can copy these lines into a text editor, and from there one after the other:

```text
DUNE PERMIT

Characters, booth, desk, fence, plants, stones, books, radio, lamp posts:
  Kenney (kenney.nl), CC0
Rubber stamp, cowboy hat: Poly by Google, CC BY 3.0
Top hat: jeremy, CC BY 3.0
Clipboard: William Murphy, CC BY 3.0
File folder: Ryan Dewalt, CC BY 3.0
Suitcase: smallbigsquare, CC0
Desk lamp: Quaternius, CC0

Most colors were changed. Details: LICENSES.txt
```

An empty line is an empty element. Then play until the end:

![The report at night. Ilse: approved. Otto: approved. Vera: denied. It is night at the checkpoint. It has always been like this. Below are the keys for another day and for the credits](../images/73g-report.png)

---

## Build and Run

You have built it a dozen times already, without a terminal. What is left is the game for others. Press **Ctrl+Shift+E**, choose a folder, and export a Release (**Chapter 73c**). Or, in a terminal:

```text
<folder of the package>/bin/Editor --export Release ../DunePermit/DunePermit.vizproject --to <folder>
```

### Check it

1. **Start the exported game** from another folder. We have tried this for Linux, and for Windows in Wine. Ilse comes to the desk.
2. **Deny everybody.** The report says that it was a day like every other.
3. **Press Enter, and approve Otto.** The sun goes down, and the lamps come on before it is dark. Vera's paper is wrong now.
4. **Approve Vera.** The sun rises, and does not go backwards.
5. **Press Escape** while the green stamp shines. The cursor is there, and the stamp is dark. Click: the cursor is gone, and nobody was approved.
6. **Open `LICENSES.txt`** in the exported folder. Your `CREDITS.md` is in it, together with the licenses of Kenney's packs. The export has found them (**Chapter 73c**).
7. **Stop the game in the editor** at night. It is noon again, because the play mode brings the scene back (**Chapter 71f**).
8. **Let somebody play it** who has not read this chapter, and say nothing. Write down where they stop. This is the most valuable point of the list.

If something does not work, compare your project with the [finished one](https://github.com/altpsyche/DunePermit/tree/f9fcb886b980d7f4dc6c1d72b6b6353473324a8d).

---

## What Was Missing

We were the first user. The package has passed: project, scene, code, play mode and export work without the source of the engine. But not everything worked at the first try.

**One real fault.** Kenney's newer packs are `.glb` files with a picture *beside* them. The exported game had no textures there, because the export did not read the names inside of a `.glb`. Renaming and importing had the same gap. In a fault like this, the engine is repaired, and not the game. If you have followed the book, you have this already: the repair is in **Chapter 72d**, where the mistake was.

The rest is not wrong, but missing:

| Missing | What we did instead |
|---|---|
| Text on the paper and in the report | An overlay in the corner, with one size |
| A ray against objects | The angle between the view and the stamp. It also "sees" through a wall |
| Walls and a floor for the player | The player cannot walk |
| Shadows of lamps | None. The lamp on the desk shines through the wall of the booth |
| Animation | A small hop |
| Sound | Silence. A stamp without a sound is half a stamp |
| A place for a window in the game view | `SetNextWindowPlace()` counts from the corner of the editor, so the text can only be in a corner |
| A quiet first start | The console warns about four unknown components when you open the project for the first time. The game is not built yet at this moment |

Compare it with the list in **Chapter 66f**. "An editor" was on it, and called the most tiring one. It is gone.

---

## Limits of the Method

- **The angle works because nothing stands between you and the desk.** A stamp behind the radio would light up too.
- **The world has two states.** `Claim` is a list of three words. A paper that says "the statue has two heads" would need another way to describe the world.
- **`Day` knows everything.** For three visitors, that is an advantage. For thirty, their claims should not be in the rules.
- **The game forgets.** Close it at night, and it is noon again.
- **A new build begins the day again** (**Chapter 66e**).
- **The visitors walk through things.** Their ways are straight lines, and we have chosen the places so that nothing is in between.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The component is not in the list of **Add Component** | The build has not finished, or has failed | Look into the console, and press Ctrl+B |
| The stamp shines and moves, but nobody goes | **Target** is empty | Choose `Day` in both stamps |
| Both stamps approve | **Approves** is still on in the copy | Switch it off in `Stamp Deny` |
| The stamp does not shine | **Glow** is empty, or points to a part of the other stamp | Choose the `Glow` below the same stamp |
| Nobody comes | The list **Visitors** is empty | Drag the three visitors into it |
| Otto is approved, and it stays noon | **Claim** is `Nothing`, or **Sky** is empty in `Day` | Fill both |
| The hour changes, but the sun does not | **Use Time** is off | Switch it on at `Sky` |
| The visitors jitter | **Smooth Motion** is missing | Add it, and apply it to the prefab |
| A hat is a giant or a dot | Its scale was changed to 1 | The arrow behind **Scale** brings the one of the file back |
| The paper lies on the desk from the start | It is switched on | **Visibility > Switch Off in the Game** |

---

## Milestone

**Chapter 73g Complete — Dune Permit Begins**

At this point, you have:

**A game that was made like others will make theirs**, with the package, the editor and one C++ file of 270 lines.

**A puzzle with a thought in it.** A stamp changes the world, and the changed world changes the next question.

**Credits** for everybody whose work is in it.

**A list** of what the engine still has to learn, in the order in which the game needs it.

The part about the editor ends here. It has taken us from an empty window to a program in which we have just made a game.

---

## Exercises

1. **A fourth visitor.** Her name is Mara, and her paper is always right. Make her in the editor, without C++. *Check:* the report has four lines, and you have not started a build.
2. **A short memory.** Vera should say something else if it was *your* stamp that has made the night. Give `Visitor` a second list of lines, for a world that has changed. *Check:* after Otto was approved, her paper has another text. On the next day, which begins at night, it has the normal one again.
3. **A third claim.** Otto's cousin has a paper that says "Waited next to the cactus", but there is none at the road. Add the claim, a cactus that is switched off, and a field for it in `Day`. *Check:* denied, nothing happens. Approved, the cactus grows out of the ground before the cousin goes in.

---

## What's Next

Push the radio from the desk. You cannot. Everything in our world stands where somebody has put it, and nothing has weight.

**Chapter 74: Physics World** gives it one, and things begin to fall.

> **Next:** Chapter 74: Physics World *(planned)*

> **Previous:** [Chapter 73f: Release 0.1](73f_Release.md)

> **Index:** [Table of Contents](INDEX.md)
