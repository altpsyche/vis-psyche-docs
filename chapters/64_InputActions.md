\newpage

# Chapter 64: Input Actions

Until now, our code asks for keys: is W held, was F8 pressed? In this chapter, it asks what the player wants: move, jump, pause. A file says which keys do that, one place decides whether they are for the game or for a panel, and a fixed step sees each press exactly once. At the end, a gamepad joins in, and the camera does not even notice.

---

## Introduction

Try four things in your program:

1. Click with **Ctrl** on the slider **SSAO Samples**, type a number, and change your mind. You press **Escape**, as in every other program. Our program closes, and everything you have not saved is gone.
2. Hold the right mouse button and look to the right, further and further. When the cursor arrives at the edge of the screen, the camera stops.
3. Hold **W** and **D** together. The camera is faster than with **W** alone.
4. Look for the place where you could change **F5** to another key. It is in the middle of 70 lines in `OnEvent()`.

And there are rules that we have to remember. In **Chapter 26**, every place that polls a key had to ask first whether the UI uses the keyboard. In **Chapter 63b**, single presses had to stay out of fixed steps. Rules like these work until somebody forgets one.

**This chapter's solution**: *actions*. An action has a name, such as "Jump", and a file connects it with keys. The engine updates all actions once per frame, at the right moment, and applies all the rules there.

The idea to keep from this chapter: **the game asks what the player wants, not which key is down.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **InputActions** | All actions with their values, for frames and for fixed steps. |
| **assets/input.json** | Which keys belong to which action. |
| **Input** update | Captures the cursor, loses no short press, reads a gamepad. |
| **GLFWManager** update | Escape no longer closes the window. |
| **Engine** update | Owns the actions, and updates them once per frame. |
| **SandboxApp.cpp** update | Camera and hotkeys with actions, a list of all actions, jumping balls. |
| **InputActionsTests.cpp** | 11 tests. |

---

## Background

### Four kinds of actions

Not every wish is a yes or a no. Unity's Input System gives each action a type, and we do the same:

| Type | Value | Example |
|---|---|---|
| `button` | Pressed, held, released | Jump |
| `axis` | A number from -1 to 1 | Up and down |
| `vector` | Two numbers, together never longer than 1 | Walking |
| `motion` | Two numbers without a limit: how far something has moved in this frame | Looking around with the mouse |

The last two look alike, but they answer different questions. A `vector` says how things *are*: the player holds W. A `motion` says what has *happened*: the mouse has moved by 12 pixels. You multiply the first by the frame time, and you must not do that with the second. This difference will matter when we add the gamepad.

### Who gets the key?

If you type a W into a text field, the camera must not move. So we ask ImGui whether it wants the keyboard. But when do we ask? ImGui decides that at the beginning of its frame, in `BeginFrame()`. So the actions have their fixed place in a frame:

```mermaid
flowchart LR
    A[Poll events] --> B[Input::Update]
    B --> C[Clock]
    C --> D[UI: BeginFrame]
    D --> E[Update actions]
    E --> F[Fixed steps]
    F --> G[OnUpdate]
```

There is one more trap. Imagine that you press Escape in a text field. ImGui ends the input. One frame later, no panel wants the keyboard any more, but your finger is still on the key. If we only look at the current frame, this is a key that was not down for the game before, and is down now. That is a press, and the game reacts to a key that was not meant for it.

So we need a rule: **a key that goes down for a panel belongs to the panel until it is released.**

---

## Step 1: What Input Cannot Do Yet

`Input` stays as it is, and the actions read from it. But three things are missing.

**Update `VizEngine/src/VizEngine/Core/Input.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Input.h
+// Chapter 64: Input Actions — captured cursor, and very short presses are no longer lost.

 #pragma once

...
         // Scroll
         static float GetScrollDelta();

-        // GLFW callback (called by GLFWManager)
+        // Hide the cursor and keep it in the window, so that the mouse can move on forever (Chapter 64)
+        static void SetCursorCaptured(bool captured);
+        static bool IsCursorCaptured() { return s_CursorCaptured; }
+
+        // GLFW callbacks (called by GLFWManager)
         static void ScrollCallback(GLFWwindow* window, double xoffset, double yoffset);
+        static void KeyCallback(int key, int action);
+        static void MouseButtonCallback(int button, int action);

     private:
         static GLFWwindow* s_Window;
...
         static glm::vec2 s_LastMousePosition;
         static float s_ScrollDelta;
         static bool s_FirstMouse;
+
+        // Pressed since the last frame, even if it is already released again (Chapter 64)
+        static bool s_NewKeys[512];
+        static bool s_NewMouseButtons[8];
+        static bool s_CursorCaptured;
     };

 }  // namespace VizEngine
```

**Update `VizEngine/src/VizEngine/Core/Input.cpp`:**

```diff
     glm::vec2 Input::s_LastMousePosition = glm::vec2(0.0f);
     float Input::s_ScrollDelta = 0.0f;
     bool Input::s_FirstMouse = true;
+    bool Input::s_NewKeys[MAX_KEYS] = { false };
+    bool Input::s_NewMouseButtons[MAX_MOUSE_BUTTONS] = { false };
+    bool Input::s_CursorCaptured = false;

     void Input::Init(GLFWwindow* window)
     {
...
         // Update current key states. GLFW has no keys below GLFW_KEY_SPACE or above GLFW_KEY_LAST
         for (int key = GLFW_KEY_SPACE; key <= GLFW_KEY_LAST; key++)
         {
-            s_CurrentKeys[key] = (glfwGetKey(s_Window, key) == GLFW_PRESS);
+            s_CurrentKeys[key] = s_NewKeys[key] || (glfwGetKey(s_Window, key) == GLFW_PRESS);
         }

         // Update current mouse button states
         for (int button = 0; button < MAX_MOUSE_BUTTONS; button++)
         {
-            s_CurrentMouseButtons[button] = (glfwGetMouseButton(s_Window, button) == GLFW_PRESS);
+            s_CurrentMouseButtons[button] = s_NewMouseButtons[button] || (glfwGetMouseButton(s_Window, button) == GLFW_PRESS);
         }
+        std::memset(s_NewKeys, 0, sizeof(s_NewKeys));
+        std::memset(s_NewMouseButtons, 0, sizeof(s_NewMouseButtons));

         // Update mouse position
         s_LastMousePosition = s_MousePosition;
...
         s_ScrollDelta += static_cast<float>(yoffset);  // Accumulates during frame
     }

+    // Update() looks once per frame. In a slow frame, a key can go down and up in between (Chapter 64)
+    void Input::KeyCallback(int key, int action)
+    {
+        if (action == GLFW_PRESS && key >= 0 && key < MAX_KEYS)  // Unknown keys have the number -1
+            s_NewKeys[key] = true;
+    }
+
+    void Input::MouseButtonCallback(int button, int action)
+    {
+        if (action == GLFW_PRESS && button >= 0 && button < MAX_MOUSE_BUTTONS)
+            s_NewMouseButtons[button] = true;
+    }
+
+    void Input::SetCursorCaptured(bool captured)
+    {
+        if (captured == s_CursorCaptured) return;
+        s_CursorCaptured = captured;
+        glfwSetInputMode(s_Window, GLFW_CURSOR, captured ? GLFW_CURSOR_DISABLED : GLFW_CURSOR_NORMAL);
+
+        // GLFW puts a freed cursor back to its old place. That is no movement of the mouse
+        const glm::vec2 delta = GetMouseDelta();
+        double x, y;
+        glfwGetCursorPos(s_Window, &x, &y);
+        s_MousePosition = glm::vec2(static_cast<float>(x), static_cast<float>(y));
+        s_LastMousePosition = s_MousePosition - delta;
+    }
+
 }  // namespace VizEngine
```

**Short presses.** `Update()` looks at each key once per frame. In a slow frame, a quick finger can press a key *and* release it between two looks, and for us nothing has happened. GLFW does tell us about it, in its callback. So the callback leaves a note in `s_NewKeys`, and the key counts as held for one frame, whatever it does afterwards. GLFW has a setting for this, called sticky keys. We cannot use it, because it gives the note only to the first who asks, and ImGui asks too.

**The captured cursor.** With `GLFW_CURSOR_DISABLED`, GLFW hides the cursor and holds it in its place. The position that it reports goes on without a limit, so you can turn around as often as you like.

When we free the cursor, it returns to the place where it was captured. If you had moved the mouse by 1200 pixels, this looks like a movement of 1200 pixels back, and the view would jump. So we read the new position at once, and keep only the movement that this frame already had.

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff
 // VizEngine/src/VizEngine/OpenGL/GLFWManager.h
 // Chapter 54: Debug and Release Builds — debug context on request.
+// Chapter 64: Input Actions — Escape no longer closes the window, Input hears of each press.

 #pragma once

```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff

     void GLFWManager::ProcessInput()
     {
-        // Update input state first
+        // What Escape does is a decision of the application (Chapter 64)
         Input::Update();
-
-        // Handle escape key to close window
-        if (Input::IsKeyPressed(KeyCode::Escape))
-        {
-            glfwSetWindowShouldClose(m_Window, true);
-        }
     }

     bool GLFWManager::WindowShouldClose()
...
     {
         (void)scancode;
         (void)mods;
+        Input::KeyCallback(key, action);

         auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
         if (!manager || !manager->m_EventCallback)
...
     void GLFWManager::MouseButtonCallback(GLFWwindow* window, int button, int action, int mods)
     {
         (void)mods;
+        Input::MouseButtonCallback(button, action);

         auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
         if (!manager || !manager->m_EventCallback)
```

**Escape** has closed the window since **Chapter 2**. That was handy as long as there was nothing to lose. Now it is only a key, and each application decides what it does. If you still have the project from **Chapter 55**, you close it with the button of its window from now on.

---

## Step 2: Names in a File

This file belongs to the project, like a scene. For now, it has only the keyboard and the mouse.

**Create `Sandbox/assets/input.json`:**

```json
{
  "Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" } ] },
  "Lift": { "type": "axis", "bindings": [ { "negative": "Q", "positive": "E" } ] },
  "Sprint": { "type": "button", "bindings": [ "LeftShift" ] },

  "LookAround": { "type": "button", "bindings": [ "MouseRight" ] },
  "Look": { "type": "motion", "bindings": [ "MouseMove" ] },
  "Zoom": { "type": "motion", "bindings": [ "MouseWheel" ] },

  "Jump": { "type": "button", "bindings": [ "Space" ] },
  "Cancel": { "type": "button", "bindings": [ "Escape" ] },

  "ShowStats": { "type": "button", "bindings": [ "F1" ] },
  "Compare": { "type": "button", "bindings": [ "F2" ] },
  "ShowDebugViews": { "type": "button", "bindings": [ "F3" ] },
  "ShowSkybox": { "type": "button", "bindings": [ "F4" ] },
  "ShowOutlines": { "type": "button", "bindings": [ "F5" ] },
  "ShowShapes": { "type": "button", "bindings": [ "F6" ] },
  "FreezeCulling": { "type": "button", "bindings": [ "F7" ] },
  "Pause": { "type": "button", "bindings": [ "F8" ] },
  "OneStep": { "type": "button", "bindings": [ "F9" ] }
}
```

`Move` shows why an entry can be a group: four keys make one direction. A name alone is enough for everything else. An action can have several entries, and each of them works.

**Create `VizEngine/src/VizEngine/Core/InputActions.h`:**

```cpp
// VizEngine/src/VizEngine/Core/InputActions.h
// Chapter 64: Input Actions — names for what the player can do. A file says which keys do it.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/FileWatch.h"
#include "glm.hpp"

#include <filesystem>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace VizEngine
{
	enum class ActionType
	{
		Button,  // Pressed, held, released
		Axis,    // From -1 to 1
		Vector,  // Two axes, never longer than 1
		Motion   // How far something moved in this frame. It has no limit
	};

	enum class InputDevice
	{
		Key,
		MouseButton,
		MouseMove,
		MouseWheel
	};

	// One thing on a device that a finger can move
	struct InputControl
	{
		InputDevice Device = InputDevice::Key;
		int Code = 0;  // A KeyCode or a MouseCode
	};

	struct InputBinding
	{
		InputControl Control;
		glm::vec2 Direction = glm::vec2(1.0f, 0.0f);  // Where a key points to. The mouse knows it
		bool Blocked = true;                          // Until it is released once
	};

	struct ActionState
	{
		bool Pressed = false;
		bool Held = false;
		bool Released = false;
		glm::vec2 Value = glm::vec2(0.0f);
	};

	struct InputAction
	{
		ActionType Type = ActionType::Button;
		std::vector<InputBinding> Bindings;
		ActionState Frame;  // Since the last frame
	};

	// What the actions need to know about a frame. The engine fills it in
	struct InputFrame
	{
		bool UIWantsKeyboard = false;
		bool UIWantsMouse = false;
		std::function<glm::vec2(InputControl)> Read;  // Up and right are positive. Keys are (1, 0) or (0, 0)
	};

	/**
	 * Game code asks for an action such as "Jump", and not for a key.
	 *
	 * An unknown name gives a warning, and the answer is that nothing happens.
	 */
	class VizEngine_API InputActions
	{
	public:
		bool IsPressed(const std::string& name) const;
		bool IsHeld(const std::string& name) const;
		bool IsReleased(const std::string& name) const;

		float GetAxis(const std::string& name) const;

		/** For Vector and Motion. Do not multiply a Motion by the frame time, it is a distance already. */
		glm::vec2 GetVector(const std::string& name) const;

		const std::map<std::string, InputAction>& GetAll() const { return m_Actions; }

		/**
		 * Replace all actions with those of a file. If it has a mistake, the old ones stay.
		 * A project without this file has no actions.
		 */
		bool Load(const std::filesystem::path& file);
		void ReloadChanged();                         // As for shaders and assets (Chapter 57)
		bool IsFileBroken() const { return m_IsFileBroken; }

		// For Engine::Run()
		void Update(const InputFrame& frame);
		static glm::vec2 ReadDevice(InputControl control);

	private:
		const ActionState& Get(const std::string& name, ActionType type, ActionType otherType) const;

		std::map<std::string, InputAction> m_Actions;
		mutable std::set<std::string> m_Warned;  // One warning for each name, not one per frame

		std::filesystem::path m_File;
		FileWatch m_Watch;
		bool m_IsFileBroken = false;
	};
}
```

A few words about the types, from small to large:

- An **InputControl** is one key, one mouse button, the movement of the mouse, or its wheel.
- An **InputBinding** connects a control with an action. `Direction` is what makes W an "up" and S a "down".
- An **ActionState** is the answer that the game gets.
- An **InputFrame** has everything that `Update()` needs from outside. `Read` is a function, so that a test can play the keyboard. We do not need a window to test all this.

The names are strings, as in the registry of components (**Chapter 58**). The compiler cannot find a typing mistake in them. So a wrong name gives a warning in the log, but only once, not in each frame.

Now the first half of the implementation: the names, and how we read the file.

**Create `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/InputActions.cpp

#include "InputActions.h"
#include "Input.h"
#include "JsonFiles.h"
#include "Paths.h"
#include "VizEngine/Log.h"

#include <algorithm>
#include <fstream>
#include <iterator>
#include <optional>

namespace fs = std::filesystem;

namespace VizEngine
{
	// =========================================================================
	// The names in the file
	// =========================================================================
	static const char* const s_TypeNames[] = { "button", "axis", "vector", "motion" };  // In the order of the enum

	template <typename Code>
	static InputControl Control(InputDevice device, Code code)
	{
		return { device, static_cast<int>(code) };
	}

	static std::map<std::string, InputControl> MakeControlNames()
	{
		std::map<std::string, InputControl> names = {
			{ "MouseLeft", Control(InputDevice::MouseButton, MouseCode::Left) },
			{ "MouseRight", Control(InputDevice::MouseButton, MouseCode::Right) },
			{ "MouseMiddle", Control(InputDevice::MouseButton, MouseCode::Middle) },
			{ "MouseMove", Control(InputDevice::MouseMove, 0) },
			{ "MouseWheel", Control(InputDevice::MouseWheel, 0) }
		};

		static const std::pair<const char*, KeyCode> keys[] = {
			{ "Space", KeyCode::Space }, { "Apostrophe", KeyCode::Apostrophe }, { "Comma", KeyCode::Comma },
			{ "Minus", KeyCode::Minus }, { "Period", KeyCode::Period }, { "Slash", KeyCode::Slash },
			{ "Semicolon", KeyCode::Semicolon }, { "Equal", KeyCode::Equal },
			{ "LeftBracket", KeyCode::LeftBracket }, { "Backslash", KeyCode::Backslash },
			{ "RightBracket", KeyCode::RightBracket }, { "GraveAccent", KeyCode::GraveAccent },
			{ "Escape", KeyCode::Escape }, { "Enter", KeyCode::Enter }, { "Tab", KeyCode::Tab },
			{ "Backspace", KeyCode::Backspace }, { "Insert", KeyCode::Insert }, { "Delete", KeyCode::Delete },
			{ "Right", KeyCode::Right }, { "Left", KeyCode::Left }, { "Down", KeyCode::Down }, { "Up", KeyCode::Up },
			{ "PageUp", KeyCode::PageUp }, { "PageDown", KeyCode::PageDown }, { "Home", KeyCode::Home }, { "End", KeyCode::End },
			{ "LeftShift", KeyCode::LeftShift }, { "LeftControl", KeyCode::LeftControl }, { "LeftAlt", KeyCode::LeftAlt },
			{ "RightShift", KeyCode::RightShift }, { "RightControl", KeyCode::RightControl }, { "RightAlt", KeyCode::RightAlt }
		};
		for (const auto& [name, key] : keys)
			names[name] = Control(InputDevice::Key, key);

		// These have consecutive numbers
		for (int i = 0; i < 26; i++)
			names[std::string(1, static_cast<char>('A' + i))] = { InputDevice::Key, static_cast<int>(KeyCode::A) + i };
		for (int i = 0; i < 10; i++)
			names[std::to_string(i)] = { InputDevice::Key, static_cast<int>(KeyCode::D0) + i };
		for (int i = 0; i < 12; i++)
			names["F" + std::to_string(i + 1)] = { InputDevice::Key, static_cast<int>(KeyCode::F1) + i };
		return names;
	}
```

`MakeControlNames()` is long, but simple. Letters, digits and the F keys have consecutive numbers, so loops can write them.

**Continue `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```cpp
	// =========================================================================
	// Reading the file
	// =========================================================================
	static bool HasTwoAxes(InputDevice device)
	{
		return device == InputDevice::MouseMove || device == InputDevice::MouseWheel;
	}

	static std::optional<InputControl> FindControl(const json& text, const std::string& action)
	{
		static const std::map<std::string, InputControl> names = MakeControlNames();
		const auto found = text.is_string() ? names.find(text.get<std::string>()) : names.end();
		if (found != names.end()) return found->second;

		VP_CORE_WARN("Input: {} is no control, in the action \"{}\"", text.dump(), action);
		return {};
	}

	// An entry is the name of a control, or a group of keys for directions
	static void ReadBinding(const json& entry, const std::string& name, InputAction& action)
	{
		static const std::pair<const char*, glm::vec2> parts[] = {
			{ "control", { 1.0f, 0.0f } },
			{ "negative", { -1.0f, 0.0f } }, { "positive", { 1.0f, 0.0f } },
			{ "left", { -1.0f, 0.0f } }, { "right", { 1.0f, 0.0f } },
			{ "down", { 0.0f, -1.0f } }, { "up", { 0.0f, 1.0f } }
		};

		const json group = entry.is_object() ? entry : json{ { "control", entry } };

		for (const auto& [part, direction] : parts)
		{
			const auto text = group.find(part);
			if (text == group.end()) continue;
			const auto control = FindControl(*text, name);
			if (!control) continue;

			// The mouse reports a distance, and a key does not
			if (HasTwoAxes(control->Device) != (action.Type == ActionType::Motion))
				VP_CORE_WARN("Input: {} does not fit the type of the action \"{}\"", text->dump(), name);
			else
				action.Bindings.push_back({ *control, direction });
		}
	}

	bool InputActions::Load(const fs::path& file)
	{
		if (file != m_File)
		{
			m_File = file;
			m_Watch = FileWatch();
			m_Watch.Add(file);
			m_Actions.clear();
		}
		m_IsFileBroken = false;

		std::error_code error;
		if (!fs::is_regular_file(file, error)) return false;

		std::ifstream stream(file);
		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
		if (!root.is_object())
		{
			VP_CORE_ERROR("{} is not a valid JSON object. The actions stay as they are", Paths::ToUtf8(file));
			m_IsFileBroken = true;
			return false;
		}

		std::map<std::string, InputAction> actions;
		for (const auto& [name, entry] : root.items())
		{
			const auto type = std::find(std::begin(s_TypeNames), std::end(s_TypeNames), FindObject(root, name.c_str()).value("type", json()));
			if (type == std::end(s_TypeNames))
			{
				VP_CORE_WARN("Input: the \"type\" of \"{}\" must be button, axis, vector or motion", name);
				continue;
			}

			InputAction& action = actions[name];
			action.Type = static_cast<ActionType>(type - std::begin(s_TypeNames));
			for (const json& binding : entry.value("bindings", json::array()))
				ReadBinding(binding, name, action);
		}

		m_Actions = std::move(actions);
		m_Warned.clear();
		return true;
	}

	void InputActions::ReloadChanged()
	{
		if (m_Watch.HasChanged() && Load(m_File))
			VP_CORE_INFO("Reloaded: {}", Paths::ToUtf8(m_File));
	}
```

People edit this file by hand, and people make mistakes. We treat them as in **Chapters 55b** and **57**:

- An unknown key or type is a warning, and everything else in the file works.
- A file that is no valid JSON at all changes nothing. The old actions stay, so you do not lose your controls because of a missing comma.
- No file is no mistake. Then there are no actions.

`ReadBinding()` handles both kinds of entries with the same loop. A single name such as `"Space"` becomes the group `{ "control": "Space" }`.

---

## Step 3: Each Frame

**Continue `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```cpp
	// =========================================================================
	// Each frame
	// =========================================================================
	glm::vec2 InputActions::ReadDevice(InputControl control)
	{
		const auto button = [](bool held) { return glm::vec2(held ? 1.0f : 0.0f, 0.0f); };
		switch (control.Device)
		{
			case InputDevice::Key:            return button(Input::IsKeyHeld(static_cast<KeyCode>(control.Code)));
			case InputDevice::MouseButton:    return button(Input::IsMouseButtonHeld(static_cast<MouseCode>(control.Code)));
			case InputDevice::MouseWheel:     return glm::vec2(0.0f, Input::GetScrollDelta());
			case InputDevice::MouseMove:
				// A free cursor points at something. Only a captured one looks around. On the screen, down is positive
				return Input::IsCursorCaptured() ? Input::GetMouseDelta() * glm::vec2(1.0f, -1.0f) : glm::vec2(0.0f);
		}
		return glm::vec2(0.0f);
	}

	void InputActions::Update(const InputFrame& frame)
	{
		for (auto& [name, action] : m_Actions)
		{
			glm::vec2 sum(0.0f);
			for (InputBinding& binding : action.Bindings)
			{
				const InputDevice device = binding.Control.Device;
				const glm::vec2 value = frame.Read(binding.Control);
				const bool isMouse = device == InputDevice::MouseButton || device == InputDevice::MouseMove || device == InputDevice::MouseWheel;

				// What was pressed for a panel stays with it until it is released. Without this, the Escape
				// that ends the input in a field would be a new press for the game one frame later
				if (value == glm::vec2(0.0f))
					binding.Blocked = false;
				else if ((device == InputDevice::Key && frame.UIWantsKeyboard) || (isMouse && frame.UIWantsMouse))
					binding.Blocked = true;
				if (binding.Blocked) continue;

				sum += HasTwoAxes(device) ? value : value.x * binding.Direction;
			}

			if (action.Type == ActionType::Axis)
				sum = glm::clamp(sum, -1.0f, 1.0f);
			if (action.Type == ActionType::Vector && glm::length(sum) > 1.0f)
				sum = glm::normalize(sum);  // W and D together are not faster than W

			const bool held = sum.x > 0.5f;
			action.Frame = { held && !action.Frame.Held, held, !held && action.Frame.Held, sum };
		}
	}
```

`ReadDevice()` turns every control into two numbers. A key gives 1 or 0 in x. The mouse gives a distance, but only while the cursor is captured. This is the difference between the two uses of a mouse: a free cursor points at something, and a captured one looks around.

`Update()` adds up all bindings of an action:

- **`Blocked`** is the rule from the background. If a panel wants the device while the key is down, the binding is blocked, and only a released key ends that. It also starts with `true`. So a key that is down while you save the file does not count as a press.
- **The length of a vector** is at most 1. W gives (0, 1), and D gives (1, 0). Together they give (1, 1), which has a length of 1.41. This is why the camera was faster on the diagonal.
- **Pressed and released** come from comparing with the last frame, as in **Chapter 21**. But we compare *actions*, not keys. If two keys do the same, the second one is no new press.

The rest answers the questions of the game.

**Continue `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```cpp
	// =========================================================================
	// Questions of the game
	// =========================================================================
	const ActionState& InputActions::Get(const std::string& name, ActionType type, ActionType otherType) const
	{
		const auto found = m_Actions.find(name);
		if (found != m_Actions.end() && (found->second.Type == type || found->second.Type == otherType))
			return found->second.Frame;

		if (m_Warned.insert(name).second)
			VP_CORE_WARN("Input: no action \"{}\" of the type \"{}\"", name, s_TypeNames[static_cast<int>(type)]);
		static const ActionState nothing;
		return nothing;
	}

	bool InputActions::IsPressed(const std::string& name) const
	{
		return Get(name, ActionType::Button, ActionType::Button).Pressed;
	}

	bool InputActions::IsHeld(const std::string& name) const
	{
		return Get(name, ActionType::Button, ActionType::Button).Held;
	}

	bool InputActions::IsReleased(const std::string& name) const
	{
		return Get(name, ActionType::Button, ActionType::Button).Released;
	}

	float InputActions::GetAxis(const std::string& name) const
	{
		return Get(name, ActionType::Axis, ActionType::Axis).Value.x;
	}

	glm::vec2 InputActions::GetVector(const std::string& name) const
	{
		return Get(name, ActionType::Vector, ActionType::Motion).Value;
	}
}
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/TinyGLTF.cpp
     src/VizEngine/Core/Model.cpp
     src/VizEngine/Core/Input.cpp
+    src/VizEngine/Core/InputActions.cpp
     src/VizEngine/Core/Paths.cpp
     src/VizEngine/Core/Settings.cpp
     src/VizEngine/Core/Assets.cpp
...
     src/VizEngine/Core/Model.h
     src/VizEngine/Core/Material.h
     src/VizEngine/Core/Input.h
+    src/VizEngine/Core/InputActions.h
     src/VizEngine/Core/Paths.h
     src/VizEngine/Core/Settings.h
     src/VizEngine/Core/Assets.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Input.h"
+#include "VizEngine/Core/InputActions.h"

 // Asset loading
 #include "VizEngine/Core/Assets.h"
```

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 62: Bounds and Frustum Culling — measures the stages of a frame on the CPU.
 // Chapter 63: Time — owns the clock of the game.
 // Chapter 63b: Fixed Time Step — runs the fixed steps of each frame.
+// Chapter 64: Input Actions — owns the actions.

 #pragma once

...
 #include "Core/Settings.h"
 #include "Core/CPUTimer.h"
 #include "Core/GameClock.h"
+#include "Core/InputActions.h"

 namespace VizEngine
 {
...
 		// Stop inside the wrong OpenGL call. Use it with a debugger, without one the program ends
 		bool BreakOnGraphicsError = false;

-		// Load shaders, textures and materials again when their files change (Chapter 57)
+		// Load shaders, textures, materials and input actions again when their files change (Chapter 57)
 		bool HotReload = true;
 	};

...
 		UIManager& GetUIManager();
 		CPUTimer& GetCPUTimer() { return m_CPUTimer; }  // Chapter 62
 		GameClock& GetClock() { return m_Clock; }       // Chapter 63
+		const InputActions& GetActions() const { return m_Actions; }  // Chapter 64, from assets/input.json

 		/**
 		 * Get the measured time (seconds) since the last frame. It ignores pause, scale and limit.
...

 		CPUTimer m_CPUTimer;  // Chapter 62
 		GameClock m_Clock;    // Chapter 63
+		InputActions m_Actions;  // Chapter 64

 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 					nextFileCheck = currentTime + 0.25;
 					Shader::ReloadChanged();
 					Assets::ReloadChanged();
+					m_Actions.ReloadChanged();  // Chapter 64
 				}

 				// Input phase
...

 				m_CPUTimer.Begin("Interface");
 				m_UIManager->BeginFrame();
+
+				// Only now ImGui knows whether it needs the keyboard and the mouse (Chapter 64)
+				m_Actions.Update({ m_UIManager->WantsKeyboard(), m_UIManager->WantsMouse(), InputActions::ReadDevice });
 				m_CPUTimer.End();

 				// None, one or several, so that they keep up with the time of the game (Chapter 63b)
...
 		// Create subsystems
 		m_UIManager = std::make_unique<UIManager>(m_Window->GetWindow());
 		m_Renderer = std::make_unique<Renderer>();
+		m_Actions.Load(Paths::Resolve("assets/input.json"));  // Chapter 64

 		VP_CORE_INFO("Engine initialized successfully");
 		return true;
```

The application only gets a `const` reference, because it has nothing to change here. The file is checked together with shaders and assets, four times per second.

---

## Step 4: The Sandbox

First the camera.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// =========================================================================
 	// Systems (Chapter 51)
 	// =========================================================================
-	// Moves the camera with keys and mouse (Chapter 53)
+	// Moves the camera with keys and mouse (Chapters 53, 64)
 	void UpdateCamera(float deltaTime)
 	{
+		// While the right mouse button is held, the mouse turns the camera and not the cursor (Chapter 64)
+		const auto& actions = VizEngine::Engine::Get().GetActions();
+		VizEngine::Input::SetCursorCaptured(actions.IsHeld("LookAround"));
+
 		auto& registry = m_Scene.GetRegistry();
 		// The inspector can remove its components (Chapter 58)
 		const entt::entity camera = m_Scene.GetActiveCamera();
...
 		auto& transform = registry.get<VizEngine::Transform>(camera);
 		auto& lens = registry.get<VizEngine::CameraLens>(camera);

-		// Input is polled, so ask whether ImGui uses it (Chapter 26)
-		auto& uiManager = VizEngine::Engine::Get().GetUIManager();
-
+		// The actions know whether a panel uses the input (Chapter 64)
 		float speed = m_MoveSpeed * deltaTime;
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::LeftShift))
+		if (actions.IsHeld("Sprint"))
 			speed *= m_SprintMultiplier;
-		if (uiManager.WantsKeyboard())
-			speed = 0.0f;  // The keys belong to a panel

 		// The camera looks along its Z axis, and its right side is -X (Chapter 53).
 		// Relative to the parent, like everything in a Transform
...
 		const glm::vec3 right(-local[0]);
 		const glm::vec3 up(local[1]);

-		// WASD movement
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::W)) transform.Position += forward * speed;
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::S)) transform.Position -= forward * speed;
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::A)) transform.Position -= right * speed;
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::D)) transform.Position += right * speed;
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::E)) transform.Position += up * speed;
-		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::Q)) transform.Position -= up * speed;
+		const glm::vec2 move = actions.GetVector("Move");
+		transform.Position += (right * move.x + forward * move.y + up * actions.GetAxis("Lift")) * speed;

-		// Mouse look (hold right mouse button)
-		if (!uiManager.WantsMouse() && VizEngine::Input::IsMouseButtonHeld(VizEngine::MouseCode::Right))
+		// A distance already, so without the time
+		const glm::vec2 look = actions.GetVector("Look") * m_LookSensitivity;
+		if (look != glm::vec2(0.0f))
 		{
-			glm::vec2 delta = VizEngine::Input::GetMouseDelta();
-			transform.Rotation.y -= delta.x * m_LookSensitivity;
-			transform.Rotation.x += delta.y * m_LookSensitivity;  // Positive turns the camera down
-			transform.Rotation.x = glm::clamp(transform.Rotation.x, -1.5f, 1.5f);
+			transform.Rotation.y -= look.x;
+			transform.Rotation.x = glm::clamp(transform.Rotation.x - look.y, -1.5f, 1.5f);  // Positive turns the camera down
 		}

-		// Scroll zoom
-		float scroll = uiManager.WantsMouse() ? 0.0f : VizEngine::Input::GetScrollDelta();
-		if (scroll != 0.0f)
-			lens.FOV = glm::clamp(lens.FOV - scroll * 2.0f, 10.0f, 90.0f);
+		const float zoom = actions.GetVector("Zoom").y;
+		if (zoom != 0.0f)
+			lens.FOV = glm::clamp(lens.FOV - zoom * 2.0f, 10.0f, 90.0f);
 	}

 	// The others visit the entities that have all the components in their view, in no special order.
```

No question to the UI is left, and no key. The line with `SetCursorCaptured()` stands before everything else, so that the cursor becomes free again even if the scene has no camera.

Next, the hotkeys. They leave `OnEvent()` and become a list.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		const auto& clock = VizEngine::Engine::Get().GetClock();

 		// The order matters: who changes a Transform comes before who reads the result
-		UpdateCamera(clock.GetUnscaledDelta());        // Input
+		UpdateHotkeys();                               // Input
+		UpdateCamera(clock.GetUnscaledDelta());
 		UpdateSpin(deltaTime);                         // Animation
 		UpdateHover(deltaTime);
 		UpdateBlink(deltaTime);
...
 				return false;  // Don't consume, allow propagation
 			}
 		);
-
-		// Hotkeys
-		dispatcher.Dispatch<VizEngine::KeyPressedEvent>(
-			[this](VizEngine::KeyPressedEvent& event) {
-				if (event.GetKeyCode() == VizEngine::KeyCode::F1 && !event.IsRepeat())
-				{
-					m_ShowEngineStats = !m_ShowEngineStats;
-					VP_INFO("Engine Stats: {}", m_ShowEngineStats ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F2 toggles the comparison of two render paths
-				if (event.GetKeyCode() == VizEngine::KeyCode::F2 && !event.IsRepeat() && m_SceneRenderer)
-				{
-					m_SceneRenderer->SetEnableComparison(!m_SceneRenderer->GetEnableComparison());
-					VP_INFO("Comparison: {}", m_SceneRenderer->GetEnableComparison() ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F3 toggles the debug views
-				if (event.GetKeyCode() == VizEngine::KeyCode::F3 && !event.IsRepeat())
-				{
-					m_ShowDebugViews = !m_ShowDebugViews;
-					VP_INFO("Debug Views: {}", m_ShowDebugViews ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F4 toggles Skybox
-				if (event.GetKeyCode() == VizEngine::KeyCode::F4 && !event.IsRepeat())
-				{
-					m_ShowSkybox = !m_ShowSkybox;
-					VP_INFO("Skybox: {}", m_ShowSkybox ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F5 toggles Stencil Outlines
-				if (event.GetKeyCode() == VizEngine::KeyCode::F5 && !event.IsRepeat())
-				{
-					m_EnableOutlines = !m_EnableOutlines;
-					VP_INFO("Stencil Outlines: {}", m_EnableOutlines ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F6 toggles the shapes of all lights and cameras
-				if (event.GetKeyCode() == VizEngine::KeyCode::F6 && !event.IsRepeat())
-				{
-					m_ShowAllShapes = !m_ShowAllShapes;
-					VP_INFO("Shapes of all lights and cameras: {}", m_ShowAllShapes ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F7 freezes the view that the culling tests against
-				if (event.GetKeyCode() == VizEngine::KeyCode::F7 && !event.IsRepeat() && m_SceneRenderer)
-				{
-					m_SceneRenderer->SetFreezeCulling(!m_SceneRenderer->GetFreezeCulling());
-					VP_INFO("Frozen culling: {}", m_SceneRenderer->GetFreezeCulling() ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F8 pauses the game
-				auto& clock = VizEngine::Engine::Get().GetClock();
-				if (event.GetKeyCode() == VizEngine::KeyCode::F8 && !event.IsRepeat())
-				{
-					clock.SetPaused(!clock.IsPaused());
-					VP_INFO("Pause: {}", clock.IsPaused() ? "ON" : "OFF");
-					return true;  // Consumed
-				}
-				// F9 moves the paused game on by one step. Held down, it repeats
-				if (event.GetKeyCode() == VizEngine::KeyCode::F9)
-				{
-					clock.Step();
-					return true;  // Consumed
-				}
-				return false;
-			}
-		);
 	}

 	void OnDestroy() override
...
 	// =========================================================================
 	// Systems (Chapter 51)
 	// =========================================================================
+	// What used to be in OnEvent(). The keys are in assets/input.json (Chapter 64)
+	void UpdateHotkeys()
+	{
+		auto& engine = VizEngine::Engine::Get();
+		const auto& actions = engine.GetActions();
+
+		const auto toggle = [&](const char* action, bool& value)
+		{
+			if (!actions.IsPressed(action)) return;
+			value = !value;
+			VP_INFO("{}: {}", action, value ? "ON" : "OFF");
+		};
+		toggle("ShowStats", m_ShowEngineStats);
+		toggle("ShowDebugViews", m_ShowDebugViews);
+		toggle("ShowSkybox", m_ShowSkybox);
+		toggle("ShowOutlines", m_EnableOutlines);
+		toggle("ShowShapes", m_ShowAllShapes);
+
+		bool compare = m_SceneRenderer->GetEnableComparison();
+		toggle("Compare", compare);
+		m_SceneRenderer->SetEnableComparison(compare);
+
+		bool freeze = m_SceneRenderer->GetFreezeCulling();
+		toggle("FreezeCulling", freeze);
+		m_SceneRenderer->SetFreezeCulling(freeze);
+
+		bool paused = engine.GetClock().IsPaused();
+		toggle("Pause", paused);
+		engine.GetClock().SetPaused(paused);
+		if (actions.IsPressed("OneStep"))
+			engine.GetClock().Step();
+
+		if (actions.IsPressed("Cancel"))
+			m_SelectedObject = entt::null;
+	}
+
 	// Moves the camera with keys and mouse (Chapters 53, 64)
 	void UpdateCamera(float deltaTime)
 	{
```

One thing gets lost: **F9** no longer repeats while you hold it, because an action reports a press only once. Events are not useless now. They are still right for the size of the window, and for text that somebody types.

**Escape** is the action `Cancel`, and it lets go of the selected object. For the end of the program, we add a button. We also add a list of all actions, to see what the engine thinks we want.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		uiManager.SetNextWindowPlace(10.0f, 10.0f, 380.0f, 700.0f);
 		uiManager.StartWindow("Settings");
 		uiManager.Text("F1 stats, F2 compare, F3 debug views");
+		uiManager.SameLine();
+		if (uiManager.Button("Quit"))  // Escape lets go of the selected object instead (Chapter 64)
+			VizEngine::Engine::Get().Quit();
 		// The picture does not show these errors, because the old version stays (Chapter 57)
 		for (const auto& files : { VizEngine::Shader::GetBrokenFiles(), VizEngine::Assets::GetBrokenFiles() })
 		{
 			for (const std::string& file : files)
 				uiManager.ErrorText("Error in %s", Shorten(file).c_str());
 		}
+		if (VizEngine::Engine::Get().GetActions().IsFileBroken())  // Chapter 64
+			uiManager.ErrorText("Error in assets/input.json");
 		section("Quality", &Sandbox::DrawQuality, true);
 		section("Scene", &Sandbox::DrawScene);
 		section("Time", &Sandbox::DrawTime);
+		section("Input", &Sandbox::DrawInput);
 		section("Comparison", &Sandbox::DrawComparison);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
 		section("Assets", &Sandbox::DrawAssets);
...
 		uiManager.Checkbox("Speed as an Arrow", &m_ShowSpeed);
 	}

+	// All actions and what the player does with them (Chapter 64)
+	void DrawInput(VizEngine::UIManager& uiManager)
+	{
+		for (const auto& [name, action] : VizEngine::Engine::Get().GetActions().GetAll())
+		{
+			const glm::vec2 value = action.Frame.Value;
+			if (action.Type == VizEngine::ActionType::Button)
+				uiManager.Text("%-15s %s", name.c_str(), action.Frame.Held ? "held" : "-");
+			else if (action.Type == VizEngine::ActionType::Axis)
+				uiManager.Text("%-15s %6.2f", name.c_str(), value.x);
+			else
+				uiManager.Text("%-15s %6.2f %6.2f", name.c_str(), value.x, value.y);
+		}
+	}
+
 	// What is loaded, and how many pointers to it exist (Chapter 56)
 	void DrawAssets(VizEngine::UIManager& uiManager)
 	{
```

Build and run. Everything from the introduction works now. Select an object in **Scene Objects** and press **Escape**:

| Selected | After Escape |
|---|---|
| ![The rubber duck with a yellow outline](../images/64-cancel-before.png) | ![The same duck without the outline](../images/64-cancel-after.png) |

Now open `assets/input.json`, change `"W"` to `"I"`, and save it while the program runs. The camera moves with **I**. Remove a bracket, and a red line appears in the window, but **I** still works. Then repair the file.

---

## Step 5: A Press in a Fixed Step

We have two balls that bounce, one in fixed steps and one per frame. Let them jump.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		{
 			if (bounce.InFixedSteps != inFixedSteps) continue;

+			// In a fixed step too, each press counts once (Chapter 64)
+			if (VizEngine::Engine::Get().GetActions().IsPressed("Jump"))
+				bounce.Velocity += 4.0f;
+
 			bounce.Velocity -= 9.81f * deltaTime;
 			transform.Position.y += bounce.Velocity * deltaTime;

```

The comment is not true yet. Build, open **Time**, press **Drop Balls**, and wait until both balls lie still. Press **Space**. Both jump, and all is well, because at 60 frames per second there is one step in each frame.

Now set **Slow Frames** to 80 and press **Space** once more. The green ball leaves the picture. Then set **Slow Frames** back to 0, and switch **VSync** off in **Quality**. Press **Space** several times. Now the green ball often stays where it is.

These pictures show both balls shortly after one press:

| 12 frames per second | 240 frames per second |
|---|---|
| ![The green ball is much higher than the red one](../images/64-jump-many.png) | ![The red ball is in the air, the green one is still on the ground](../images/64-jump-lost.png) |

On the left, five steps ran in the frame of the press, and each of them saw it. On the right, that frame had no step, and in the next frame it was no longer a press.

### Once for Each Press

A frame asks: what has happened since the last frame? A step should ask: what has happened since the last *step*? So each action gets a second state.

**Update `VizEngine/src/VizEngine/Core/InputActions.h`:**

```diff
 		ActionType Type = ActionType::Button;
 		std::vector<InputBinding> Bindings;
 		ActionState Frame;  // Since the last frame
+		ActionState Step;   // Since the last fixed step
 	};

 	// What the actions need to know about a frame. The engine fills it in
 	struct InputFrame
 	{
+		bool GameRuns = true;  // False if no game time passes
 		bool UIWantsKeyboard = false;
 		bool UIWantsMouse = false;
 		std::function<glm::vec2(InputControl)> Read;  // Up and right are positive. Keys are (1, 0) or (0, 0)
...
 	/**
 	 * Game code asks for an action such as "Jump", and not for a key.
 	 *
+	 * In OnFixedUpdate(), all functions answer for the time since the last fixed step. So exactly one
+	 * step sees each press, no matter how many steps a frame has.
+	 *
 	 * An unknown name gives a warning, and the answer is that nothing happens.
 	 */
 	class VizEngine_API InputActions
...

 		// For Engine::Run()
 		void Update(const InputFrame& frame);
+		void BeginStep();
+		void EndSteps();
 		static glm::vec2 ReadDevice(InputControl control);

 	private:
 		const ActionState& Get(const std::string& name, ActionType type, ActionType otherType) const;
+		void ForgetStep();

 		std::map<std::string, InputAction> m_Actions;
 		mutable std::set<std::string> m_Warned;  // One warning for each name, not one per frame
+		bool m_InStep = false;
+		bool m_HadStep = false;

 		std::filesystem::path m_File;
 		FileWatch m_Watch;
```

**Update `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```diff

 			const bool held = sum.x > 0.5f;
 			action.Frame = { held && !action.Frame.Held, held, !held && action.Frame.Held, sum };
+
+			// The next fixed step gets everything that happened since the last one
+			action.Step.Pressed |= action.Frame.Pressed;
+			action.Step.Released |= action.Frame.Released;
+			action.Step.Held = held;
+			action.Step.Value = action.Type == ActionType::Motion ? action.Step.Value + sum : sum;
+		}
+
+		// What the player does in a pause must not happen after it
+		if (!frame.GameRuns)
+			ForgetStep();
+	}
+
+	void InputActions::BeginStep()
+	{
+		if (m_HadStep)
+			ForgetStep();  // The step before this one has seen it
+		m_InStep = true;
+		m_HadStep = true;
+	}
+
+	void InputActions::EndSteps()
+	{
+		if (m_HadStep)
+			ForgetStep();
+		m_InStep = false;
+		m_HadStep = false;
+	}
+
+	void InputActions::ForgetStep()
+	{
+		for (auto& [name, action] : m_Actions)
+		{
+			action.Step.Pressed = false;
+			action.Step.Released = false;
+			if (action.Type == ActionType::Motion)
+				action.Step.Value = glm::vec2(0.0f);
 		}
 	}

...
 	{
 		const auto found = m_Actions.find(name);
 		if (found != m_Actions.end() && (found->second.Type == type || found->second.Type == otherType))
-			return found->second.Frame;
+			return m_InStep ? found->second.Step : found->second.Frame;

 		if (m_Warned.insert(name).second)
 			VP_CORE_WARN("Input: no action \"{}\" of the type \"{}\"", name, s_TypeNames[static_cast<int>(type)]);
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				m_UIManager->BeginFrame();

 				// Only now ImGui knows whether it needs the keyboard and the mouse (Chapter 64)
-				m_Actions.Update({ m_UIManager->WantsKeyboard(), m_UIManager->WantsMouse(), InputActions::ReadDevice });
+				m_Actions.Update({ m_Clock.GetDelta() > 0.0f,
+					m_UIManager->WantsKeyboard(), m_UIManager->WantsMouse(), InputActions::ReadDevice });
 				m_CPUTimer.End();

 				// None, one or several, so that they keep up with the time of the game (Chapter 63b)
...
 				while (m_Clock.TakeStep())
 				{
 					DebugDraw::BeginStep();
+					m_Actions.BeginStep();
 					app->OnFixedUpdate(static_cast<float>(GameClock::StepTime));
 				}
 				DebugDraw::EndSteps();
+				m_Actions.EndSteps();
 				m_CPUTimer.End();

 				// Application hooks
```

The state for steps *collects*. Look at the `|=`: a press stays there, however many frames come and go, until a step has seen it. Then `ForgetStep()` takes it away, before the second step or after the last one. Motion is collected as a sum, so a step gets the whole way of the mouse since the last step.

The game does not have to know any of this. It calls `IsPressed("Jump")` in both places. The actions know who is asking, as `DebugDraw` does since **Chapter 63b**.

**And in a pause?** There are no steps in a pause, so a press would wait for its end, and the ball would jump at a moment when nobody presses anything. That is why a frame without game time forgets everything that waits for a step. `OnUpdate()` still sees the press, because a menu has to work in a pause.

Build, and repeat the experiment:

![Both balls at nearly the same height, at 12 frames per second](../images/64-jump-once.png)

We pressed **Space** 20 times in the running program, and counted how often a fixed step saw a press:

| Frames per second | `Input::IsKeyPressed()` | `IsPressed("Jump")` |
|---|---|---|
| 250 | 13 | 20 |
| 60 | 20 | 20 |
| 16 | 74 | 20 |

---

## Step 6: The Gamepad

If you have no gamepad, type this step in anyway. The tests need it, and so will your players.

**Update `VizEngine/src/VizEngine/Core/Input.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Input.h
-// Chapter 64: Input Actions — captured cursor, and very short presses are no longer lost.
+// Chapter 64: Input Actions — gamepad, captured cursor, and very short presses are no longer lost.

 #pragma once

...
         Middle = Button2
     };

+    // The first gamepad, with the names of an Xbox controller (Chapter 64). Same order as in GLFW
+    enum class GamepadButton : int
+    {
+        A, B, X, Y,
+        LeftBumper, RightBumper,
+        Back, Start, Guide,
+        LeftStick, RightStick,  // Pressed down
+        DpadUp, DpadRight, DpadDown, DpadLeft
+    };
+
+    enum class GamepadStick : int { Left, Right };
+    enum class GamepadTrigger : int { Left, Right };
+
     class VizEngine_API Input
     {
     public:
...
         static void SetCursorCaptured(bool captured);
         static bool IsCursorCaptured() { return s_CursorCaptured; }

+        // Gamepad (Chapter 64)
+
+        // A stick never rests exactly in the middle. Closer than this counts as the middle
+        static constexpr float DeadZone = 0.2f;
+
+        static bool IsGamepadConnected() { return s_GamepadConnected; }
+        static bool IsGamepadButtonHeld(GamepadButton button);
+        // Right and up are positive, and the length is at most 1
+        static glm::vec2 GetGamepadStick(GamepadStick stick);
+        // From 0 to 1
+        static float GetGamepadTrigger(GamepadTrigger trigger);
+
+        static glm::vec2 ApplyDeadZone(const glm::vec2& stick);
+
         // GLFW callbacks (called by GLFWManager)
         static void ScrollCallback(GLFWwindow* window, double xoffset, double yoffset);
         static void KeyCallback(int key, int action);
         static void MouseButtonCallback(int button, int action);

     private:
+        static void UpdateGamepad();
+
         static GLFWwindow* s_Window;
         static bool s_CurrentKeys[512];
         static bool s_PreviousKeys[512];
...
         static bool s_NewKeys[512];
         static bool s_NewMouseButtons[8];
         static bool s_CursorCaptured;
+
+        static bool s_GamepadConnected;
+        static bool s_GamepadButtons[15];
+        static float s_GamepadAxes[6];  // Two for each stick, one for each trigger
     };

 }  // namespace VizEngine
```

**Update `VizEngine/src/VizEngine/Core/Input.cpp`:**

```diff

 #include "Input.h"
 #include <GLFW/glfw3.h>
+#include <algorithm>
 #include <cstring>

 namespace VizEngine
...
     bool Input::s_NewKeys[MAX_KEYS] = { false };
     bool Input::s_NewMouseButtons[MAX_MOUSE_BUTTONS] = { false };
     bool Input::s_CursorCaptured = false;
+    bool Input::s_GamepadConnected = false;
+    bool Input::s_GamepadButtons[15] = { false };
+    float Input::s_GamepadAxes[6] = { 0.0f };

     void Input::Init(GLFWwindow* window)
     {
...
             s_LastMousePosition = s_MousePosition;
             s_FirstMouse = false;
         }
+
+        UpdateGamepad();
     }

     void Input::EndFrame()
...
         s_LastMousePosition = s_MousePosition - delta;
     }

+    void Input::UpdateGamepad()
+    {
+        GLFWgamepadstate state = {};
+        s_GamepadConnected = false;
+        for (int id = GLFW_JOYSTICK_1; id <= GLFW_JOYSTICK_LAST && !s_GamepadConnected; id++)
+            s_GamepadConnected = glfwGetGamepadState(id, &state) == GLFW_TRUE;
+
+        // Keys go only to the window with the focus, a gamepad to all programs
+        const bool active = s_GamepadConnected && glfwGetWindowAttrib(s_Window, GLFW_FOCUSED);
+        for (int i = 0; i <= GLFW_GAMEPAD_BUTTON_LAST; i++)
+            s_GamepadButtons[i] = active && state.buttons[i] == GLFW_PRESS;
+        for (int i = 0; i <= GLFW_GAMEPAD_AXIS_LAST; i++)
+            s_GamepadAxes[i] = active ? state.axes[i] : 0.0f;
+
+        // GLFW gives -1 for a trigger that nobody touches
+        for (int i : { GLFW_GAMEPAD_AXIS_LEFT_TRIGGER, GLFW_GAMEPAD_AXIS_RIGHT_TRIGGER })
+            s_GamepadAxes[i] = active ? 0.5f * (state.axes[i] + 1.0f) : 0.0f;
+    }
+
+    bool Input::IsGamepadButtonHeld(GamepadButton button)
+    {
+        return s_GamepadButtons[static_cast<int>(button)];
+    }
+
+    glm::vec2 Input::GetGamepadStick(GamepadStick stick)
+    {
+        const int first = stick == GamepadStick::Left ? GLFW_GAMEPAD_AXIS_LEFT_X : GLFW_GAMEPAD_AXIS_RIGHT_X;
+        return ApplyDeadZone(glm::vec2(s_GamepadAxes[first], -s_GamepadAxes[first + 1]));  // In GLFW, down is positive
+    }
+
+    float Input::GetGamepadTrigger(GamepadTrigger trigger)
+    {
+        return s_GamepadAxes[trigger == GamepadTrigger::Left ? GLFW_GAMEPAD_AXIS_LEFT_TRIGGER : GLFW_GAMEPAD_AXIS_RIGHT_TRIGGER];
+    }
+
+    glm::vec2 Input::ApplyDeadZone(const glm::vec2& stick)
+    {
+        const float length = glm::length(stick);
+        if (length <= DeadZone) return glm::vec2(0.0f);
+
+        // Begin with 0 at the edge of the zone, not with a jump to 0.2
+        const float strength = std::min((length - DeadZone) / (1.0f - DeadZone), 1.0f);
+        return stick / length * strength;
+    }
+
 }  // namespace VizEngine
```

GLFW knows the layout of many hundred gamepads, and translates them all to that of an Xbox controller. So "A" is always the lowest of the four buttons, whatever is printed on it. We take the first gamepad that GLFW finds. You can connect it while the program runs.

**Focus.** If you work in another window, that window gets the keys. A gamepad has no such rule: every program can read it at any time. So we ignore it when our window does not have the focus. Otherwise, the camera would fly around while you play something else.

**The dead zone.** A stick never returns exactly to its middle. A value of 0.03 looks harmless, but the camera would creep away slowly. So everything up to 0.2 counts as nothing. But if we only cut it off, the value would jump from 0 to 0.2 at the edge, and you could not move slowly. So we stretch the rest: 0.2 becomes 0, and 1 stays 1.

The test uses the *length* of the stick, not x and y separately. With two separate tests, the dead zone would be a cross, and small movements would stick to the axes.

### Distance and speed

`Move` is easy: a stick is a vector. `Look` is not.

The mouse says: *I have moved by 12 pixels.* It says that once, and at 144 frames per second, the same movement is only split into more parts. The stick says: *I am pushed to the right.* It says that in every frame. If we add its value to the angle, a computer with 144 frames per second turns more than twice as fast as one with 60.

So the stick gives us a speed, and we need a distance:

$$\text{distance} = \text{stick} \cdot \text{speed} \cdot \Delta t$$

In words: how far it is pushed, times how fast a full push should be, times the length of the frame. The speed comes from the file. With 600 units per second and the sensitivity of our camera, 0.003, a full push turns the camera by 1.8 radians per second, or half a turn in 1.75 seconds. The time is the unscaled one, because the camera also moves in a pause (**Chapter 63**).

Many engines leave this to the game. Then each game needs two actions, one for each device, and the mistake shows only on a computer with another frame rate.

**Update `VizEngine/src/VizEngine/Core/InputActions.h`:**

```diff
 		Key,
 		MouseButton,
 		MouseMove,
-		MouseWheel
+		MouseWheel,
+		GamepadButton,
+		GamepadStick,
+		GamepadTrigger
 	};

 	// One thing on a device that a finger can move
 	struct InputControl
 	{
 		InputDevice Device = InputDevice::Key;
-		int Code = 0;  // A KeyCode or a MouseCode
+		int Code = 0;  // A KeyCode, MouseCode, GamepadButton and so on
 	};

 	struct InputBinding
 	{
 		InputControl Control;
-		glm::vec2 Direction = glm::vec2(1.0f, 0.0f);  // Where a key points to. The mouse knows it
+		glm::vec2 Direction = glm::vec2(1.0f, 0.0f);  // Where a key or a trigger points to. Sticks and the mouse know it
+		float Speed = 0.0f;                           // Only for Motion: distance per second. 0 if the device reports a distance
 		bool Blocked = true;                          // Until it is released once
 	};

...
 	// What the actions need to know about a frame. The engine fills it in
 	struct InputFrame
 	{
+		float UnscaledDelta = 0.0f;
 		bool GameRuns = true;  // False if no game time passes
 		bool UIWantsKeyboard = false;
 		bool UIWantsMouse = false;
```

**Update `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```diff
 			{ "MouseRight", Control(InputDevice::MouseButton, MouseCode::Right) },
 			{ "MouseMiddle", Control(InputDevice::MouseButton, MouseCode::Middle) },
 			{ "MouseMove", Control(InputDevice::MouseMove, 0) },
-			{ "MouseWheel", Control(InputDevice::MouseWheel, 0) }
+			{ "MouseWheel", Control(InputDevice::MouseWheel, 0) },
+			{ "LeftStick", Control(InputDevice::GamepadStick, GamepadStick::Left) },
+			{ "RightStick", Control(InputDevice::GamepadStick, GamepadStick::Right) },
+			{ "LeftTrigger", Control(InputDevice::GamepadTrigger, GamepadTrigger::Left) },
+			{ "RightTrigger", Control(InputDevice::GamepadTrigger, GamepadTrigger::Right) }
 		};

 		static const std::pair<const char*, KeyCode> keys[] = {
...
 			names[std::to_string(i)] = { InputDevice::Key, static_cast<int>(KeyCode::D0) + i };
 		for (int i = 0; i < 12; i++)
 			names["F" + std::to_string(i + 1)] = { InputDevice::Key, static_cast<int>(KeyCode::F1) + i };
+
+		static const char* const buttons[] = {  // In the order of GamepadButton
+			"GamepadA", "GamepadB", "GamepadX", "GamepadY", "LeftBumper", "RightBumper", "GamepadBack", "GamepadStart",
+			"GamepadGuide", "LeftStickPress", "RightStickPress", "DpadUp", "DpadRight", "DpadDown", "DpadLeft"
+		};
+		for (int i = 0; i < static_cast<int>(std::size(buttons)); i++)
+			names[buttons[i]] = { InputDevice::GamepadButton, i };
 		return names;
 	}

...
 	// Reading the file
 	// =========================================================================
 	static bool HasTwoAxes(InputDevice device)
+	{
+		return device == InputDevice::MouseMove || device == InputDevice::MouseWheel || device == InputDevice::GamepadStick;
+	}
+
+	static bool IsDistance(InputDevice device)
 	{
 		return device == InputDevice::MouseMove || device == InputDevice::MouseWheel;
 	}
...
 		return {};
 	}

-	// An entry is the name of a control, or a group of keys for directions
+	// An entry is the name of a control, or a group with a speed, a stick or keys for directions
 	static void ReadBinding(const json& entry, const std::string& name, InputAction& action)
 	{
 		static const std::pair<const char*, glm::vec2> parts[] = {
...
 		};

 		const json group = entry.is_object() ? entry : json{ { "control", entry } };
+		const auto speed = group.find("speed");

 		for (const auto& [part, direction] : parts)
 		{
...
 			const auto control = FindControl(*text, name);
 			if (!control) continue;

-			// The mouse reports a distance, and a key does not
-			if (HasTwoAxes(control->Device) != (action.Type == ActionType::Motion))
-				VP_CORE_WARN("Input: {} does not fit the type of the action \"{}\"", text->dump(), name);
+			InputBinding binding{ *control, direction };
+			if (speed != group.end() && speed->is_number())
+				binding.Speed = speed->get<float>();
+
+			const bool isMotion = action.Type == ActionType::Motion;
+			const bool isVector = action.Type == ActionType::Vector;
+			if (HasTwoAxes(control->Device) && !isMotion && !isVector)
+				VP_CORE_WARN("Input: {} has two axes, so it does not fit the action \"{}\"", text->dump(), name);
+			else if (IsDistance(control->Device) && !isMotion)
+				VP_CORE_WARN("Input: {} fits only an action of the type \"motion\", not \"{}\"", text->dump(), name);
+			else if (isMotion && !IsDistance(control->Device) && binding.Speed == 0.0f)
+				VP_CORE_WARN("Input: {} needs a \"speed\" in the action \"{}\"", text->dump(), name);
 			else
-				action.Bindings.push_back({ *control, direction });
+				action.Bindings.push_back(binding);
 		}
 	}

...
 		{
 			case InputDevice::Key:            return button(Input::IsKeyHeld(static_cast<KeyCode>(control.Code)));
 			case InputDevice::MouseButton:    return button(Input::IsMouseButtonHeld(static_cast<MouseCode>(control.Code)));
+			case InputDevice::GamepadButton:  return button(Input::IsGamepadButtonHeld(static_cast<GamepadButton>(control.Code)));
+			case InputDevice::GamepadStick:   return Input::GetGamepadStick(static_cast<GamepadStick>(control.Code));
+			case InputDevice::GamepadTrigger: return glm::vec2(Input::GetGamepadTrigger(static_cast<GamepadTrigger>(control.Code)), 0.0f);
 			case InputDevice::MouseWheel:     return glm::vec2(0.0f, Input::GetScrollDelta());
 			case InputDevice::MouseMove:
 				// A free cursor points at something. Only a captured one looks around. On the screen, down is positive
...
 					binding.Blocked = true;
 				if (binding.Blocked) continue;

-				sum += HasTwoAxes(device) ? value : value.x * binding.Direction;
+				const glm::vec2 part = HasTwoAxes(device) ? value : value.x * binding.Direction;
+				// A mouse says how far it moved, a stick how fast it wants to go
+				const bool isSpeed = action.Type == ActionType::Motion && !IsDistance(device);
+				sum += isSpeed ? part * binding.Speed * frame.UnscaledDelta : part;
 			}

 			if (action.Type == ActionType::Axis)
...
 			if (action.Type == ActionType::Vector && glm::length(sum) > 1.0f)
 				sum = glm::normalize(sum);  // W and D together are not faster than W

-			const bool held = sum.x > 0.5f;
+			const bool held = sum.x > 0.5f;  // A trigger can be pulled halfway
 			action.Frame = { held && !action.Frame.Held, held, !held && action.Frame.Held, sum };

 			// The next fixed step gets everything that happened since the last one
```

The panels do not use the gamepad, so nothing blocks it. The new warnings in `ReadBinding()` catch what makes no sense, such as a stick for a button, or a stick for a motion without a speed. A trigger is a button and an axis at the same time: it gives a number from 0 to 1, and counts as held from the middle on.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				m_UIManager->BeginFrame();

 				// Only now ImGui knows whether it needs the keyboard and the mouse (Chapter 64)
-				m_Actions.Update({ m_Clock.GetDelta() > 0.0f,
+				m_Actions.Update({ m_Clock.GetUnscaledDelta(), m_Clock.GetDelta() > 0.0f,
 					m_UIManager->WantsKeyboard(), m_UIManager->WantsMouse(), InputActions::ReadDevice });
 				m_CPUTimer.End();

```

**Update `Sandbox/assets/input.json`:**

```diff
 {
-  "Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" } ] },
-  "Lift": { "type": "axis", "bindings": [ { "negative": "Q", "positive": "E" } ] },
-  "Sprint": { "type": "button", "bindings": [ "LeftShift" ] },
+  "Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, "LeftStick" ] },
+  "Lift": { "type": "axis", "bindings": [ { "negative": "Q", "positive": "E" }, { "negative": "LeftBumper", "positive": "RightBumper" } ] },
+  "Sprint": { "type": "button", "bindings": [ "LeftShift", "LeftStickPress" ] },

   "LookAround": { "type": "button", "bindings": [ "MouseRight" ] },
-  "Look": { "type": "motion", "bindings": [ "MouseMove" ] },
+  "Look": { "type": "motion", "bindings": [ "MouseMove", { "control": "RightStick", "speed": 600 } ] },
   "Zoom": { "type": "motion", "bindings": [ "MouseWheel" ] },

-  "Jump": { "type": "button", "bindings": [ "Space" ] },
-  "Cancel": { "type": "button", "bindings": [ "Escape" ] },
+  "Jump": { "type": "button", "bindings": [ "Space", "GamepadA" ] },
+  "Cancel": { "type": "button", "bindings": [ "Escape", "GamepadB" ] },

   "ShowStats": { "type": "button", "bindings": [ "F1" ] },
   "Compare": { "type": "button", "bindings": [ "F2" ] },
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	// All actions and what the player does with them (Chapter 64)
 	void DrawInput(VizEngine::UIManager& uiManager)
 	{
+		uiManager.Text("Gamepad: %s", VizEngine::Input::IsGamepadConnected() ? "connected" : "not connected");
 		for (const auto& [name, action] : VizEngine::Engine::Get().GetActions().GetAll())
 		{
 			const glm::vec2 value = action.Frame.Value;
...
 			m_SelectedObject = entt::null;
 	}

-	// Moves the camera with keys and mouse (Chapters 53, 64)
+	// Moves the camera with keys, mouse and gamepad (Chapters 53, 64)
 	void UpdateCamera(float deltaTime)
 	{
 		// While the right mouse button is held, the mouse turns the camera and not the cursor (Chapter 64)
```

Look at what is *not* in this list. In the Sandbox, one line of text and one comment have changed. The camera, the hotkeys and the balls work with the gamepad, and none of them knows it.

---

## Step 7: Tests

`InputFrame::Read` is a function, so the tests can press keys that do not exist. Download them:

```bash
# Windows
curl.exe -L -o Tests\src\InputActionsTests.cpp https://github.com/altpsyche/vis-psyche/raw/2b580e86512da8ee982114595dcac368ee67e6c5/Tests/src/InputActionsTests.cpp

# Linux
curl -L -o Tests/src/InputActionsTests.cpp https://github.com/altpsyche/vis-psyche/raw/2b580e86512da8ee982114595dcac368ee67e6c5/Tests/src/InputActionsTests.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/CullingTests.cpp
     src/GameClockTests.cpp
     src/FixedStepTests.cpp
+    src/InputActionsTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

This one looks around for one second, with half a push of the stick, in 10 frames and in 100:

```cpp
TEST_CASE("A motion is the same distance at every frame rate")
{
	for (int frames : { 10, 100 })
	{
		Player player;
		player.Frame.UnscaledDelta = 1.0f / static_cast<float>(frames);
		player.Set(InputDevice::GamepadStick, 1, { 0.5f, 0.0f });
		float distance = 0.0f;
		for (int i = 0; i < frames; i++)
		{
			player.Update();
			distance += player.Actions.GetVector("Look").x;
		}
		CHECK(distance == doctest::Approx(300.0f));  // Half of 600 for one second
	}

	// The mouse reports a distance already
	Player player;
	player.Set(InputDevice::MouseMove, 0, { 7.0f, -3.0f });
	player.Update();
	CHECK(player.Actions.GetVector("Look") == glm::vec2(7.0f, -3.0f));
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

![The section Input: Move is 0.71 and 0.71, Sprint is held, and all other actions are at rest](../images/64-panel.png)

1. **The list.** Open **Input**. Hold **W**, **D** and the left **Shift**. `Move` shows 0.71 twice, and `Sprint` is held. Together, 0.71 and 0.71 have a length of 1.
2. **Escape in a field.** Click with **Ctrl** on a slider, type something, and press **Escape**. The old value is back, the selected object stays selected, and the program goes on. Press it again, and the object is no longer selected.
3. **Typing.** While the field is open, press **W** and **F1**. Nothing happens in the scene.
4. **Looking around.** Hold the right mouse button. The cursor disappears, and you can turn around several times. Release it, and the cursor is where it was.
5. **On a panel.** Press the right mouse button on a panel. The cursor stays.
6. **Jumping.** Drop the balls, and wait until they lie still. **Space** gives both the same jump, with **Slow Frames** at 0 and at 80.
7. **Pause.** Press **F8**, then **Space**, then **F8** again. No jump.
8. **Gamepad.** Connect one. The left stick moves, the right one looks around, **A** jumps, and **B** does what Escape does. Pull the plug while you push the stick: the camera stops.
9. **Quit.** The new button closes the program.

---

## Limits of the Method

- **A name of a key means its place on a US keyboard.** On a French keyboard, the key at the place of W has a Z on it. For walking that is good, because the four keys stay together. For a shortcut such as "Q for quit" it is not.
- **No combinations.** Ctrl and S together cannot be an action.
- **No groups.** You cannot switch off all actions of the game while a menu is open.
- **The player cannot choose keys** in the program, only in the file.
- **Released and pressed again within one frame** is no new press. Between two looks, the key was never up.
- **In slow motion, a press can wait.** With a **Time Scale** of 0.1, the next step can be 0.17 seconds away.
- **The mouse keeps the acceleration of the system.** GLFW can switch it off with raw mouse motion, if the computer supports it.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| An action does nothing, and the log has a warning about it | The name or the type is wrong, for example `IsHeld()` for a vector | Compare it with the file |
| No action works | `assets/input.json` is missing, or in the wrong folder | It belongs into the `assets` folder of the project (**Chapter 55**) |
| Escape in a field also clears the selection | `Blocked` ends when the panel is done, not when the key is released | Set it to `false` only for a control that is at rest |
| A panel gets the key and the game too, for one frame | `Update()` runs before `BeginFrame()` | After it |
| The view jumps when you release the right mouse button | The cursor has moved back, and `Input` counts that | Read the position again in `SetCursorCaptured()` |
| The mouse does not look around | The cursor is not captured | `Input::SetCursorCaptured(true)` |
| The stick turns faster on a fast computer | A vector, and nobody multiplies it by the time | The type `motion`, with a speed |
| The mouse turns faster on a slow computer | Somebody multiplies a motion by the time | Do not do that. It is a distance already |

---

## Milestone

**Chapter 64 Complete — Input Actions**

At this point, your engine has:

**Actions with names**, in a file that you can change while the program runs.

**One place for all rules**: panels come first, a held key belongs to who got it, and each press counts once in a fixed step.

**A cursor that can be captured**, and an Escape key that no longer ends the program.

**A gamepad** that works everywhere, without a line for it in the game.

---

## Exercises

1. **Groups.** Let an action in `input.json` name a group, and let the program switch a whole group off. *Check:* switch off everything that moves the camera with one call, while **F1** still works. Hold a key while you switch the group on again: this must not count as a new press.
2. **Two keys at once.** Allow `"Ctrl+S"` as a binding of a button. *Check:* write a test. S alone does nothing, and Ctrl first and then S is a press. Decide what happens if somebody presses S first, and whether another action on S alone may react too.

---

## What's Next

Look at `OnUpdate()` and `OnFixedUpdate()` in the Sandbox. They hold the order of all systems, and calls such as `BeginStep()` that nobody may forget. The scene itself belongs to the Sandbox too. Another project that uses our engine has to copy all this.

**Chapter 65: Scene Runtime** moves it into the engine: one active scene, one order of systems, start, stop, and switching to another scene.

> **Next:** [Chapter 65: Scene Runtime](65_SceneRuntime.md)

> **Previous:** [Chapter 63b: Fixed Time Step](63b_FixedTimeStep.md)

> **Index:** [Table of Contents](INDEX.md)
