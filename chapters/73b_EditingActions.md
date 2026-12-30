\newpage

# Chapter 73b: Editing Actions

The project settings get a second kind of page. It shows the actions of the game with their keys, buttons and sticks. You click a field and press a key, and the running game listens to it at once.

---

## Introduction

Since **Chapter 64**, a game asks for an action such as "Jump", and the file `assets/input.json` says which keys do it. This is a line of that file:

```json
"Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, "LeftStick" ] }
```

It is short and easy to read. It is not easy to write. Is it "Shift", "ShiftLeft" or "LeftShift"? Does a stick fit a button? If you guess wrong, there is one warning in the log, and the action does nothing.

There is a second place where names must fit: the code. `IsPressed("Jmup")` compiles without a complaint.

**This chapter's solution**: a page that writes the file for you. It knows all names, sees what does not fit, tests the keys without the game, and looks into the code for actions that nobody has defined.

The idea to keep from this chapter:

> **The game asks for an action, and the file decides about the key. So an editor only has to write the file.**

The engine already looks at the file four times per second, and loads it again (**Chapter 64**). We do not have to tell the game anything.

---

## What We're Building

![The page Actions: Move with two groups of four keys and the left stick, Look with the mouse and the right stick, Jump with two buttons. Below them, a part with the title Only in the Code](../images/73b-actions.png)

| Class / File | Description |
|---|---|
| **InputFile** | Reads and writes `input.json`, word for word. |
| **InputActions** update | Names for all controls, and a function that says what does not fit. A dead zone for each action. |
| **ActionDocument** | The file while somebody changes it, with undo. |
| **ActionWatch** | Finds the actions that the C++ code asks for. |
| **ActionsPage** | The page: a list, "press it", a test. |
| **resources/editor/actions.json** | Actions that most games have. |

---

## Background

### Reading for the game, and reading for an editor

`InputActions::Load()` turns the text into what a game needs: for each action a list of codes with directions. On the way, much is lost. The order of the actions, the groups of four keys, and every name that it does not know. The game never misses them.

An editor would. If it wrote the file from the actions of the game, a mistyped "Spacebar" would simply be gone, and so would the chance to correct it.

So the work is split. `InputFile` only knows the shape of the file. `InputActions` knows what the words mean. Both the game and the editor go through the same first half, so they can never disagree about it.

```mermaid
flowchart LR
    A[input.json] --> B[InputFile]
    B --> C[InputActions]
    C --> D[Game]
    B --> E[ActionDocument]
    E --> F[Page in the editor]
    E --> A
```

### Dead zones

A stick never rests exactly in the middle. The engine treats everything below 0.2 as zero, and starts to count from there (**Chapter 64**). That is a good value for walking. For aiming, it can be too large, and for an old gamepad too small. So an action can have a value of its own.

A button has no zone, but a similar question. A trigger can be pulled halfway. From where on does it count as pressed? The engine says 0.5. The same entry `deadZone` answers this too, as in the input map of Godot.

### Choosing a key by pressing it

This sounds like "wait for a key event". But a stick and a trigger make no events, and a finger may still be on a button from before. So we look at the state of all controls in each frame:

1. When the waiting begins, remember everything that is already held.
2. In each frame, forget the ones that were released.
3. The first control that is held and not remembered is the answer.

---

## Step 1: The File, Word for Word

**Create `VizEngine/src/VizEngine/Core/InputFile.h`:**

```cpp
// VizEngine/src/VizEngine/Core/InputFile.h
// Chapter 73b: Editing Actions — what assets/input.json says, word for word, so that an editor can write it again.

#pragma once

#include "VizEngine/Core.h"

#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace VizEngine
{
	/** One entry in the list "bindings". A name can be wrong, because the file is only read here, and not understood. */
	struct BindingEntry
	{
		// The part and its control, such as { "up", "W" }. A control alone has the part "control"
		std::vector<std::pair<std::string, std::string>> Controls;
		float Speed = 0.0f;  // 0: none

		bool operator==(const BindingEntry&) const = default;
	};

	struct ActionEntry
	{
		std::string Name;
		std::string Type;
		std::optional<float> DeadZone;
		std::vector<BindingEntry> Bindings;

		bool operator==(const ActionEntry&) const = default;
	};

	/** @return False if it is no JSON object. Then the list stays as it is. Empty text is a file without actions */
	VizEngine_API bool ReadInputFile(const std::string& text, std::vector<ActionEntry>& actions);

	/** One line for each action. So version control shows which one has changed. */
	VizEngine_API std::string WriteInputFile(const std::vector<ActionEntry>& actions);
}
```

**Create `VizEngine/src/VizEngine/Core/InputFile.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/InputFile.cpp

#include "InputFile.h"
#include "JsonFiles.h"
#include "VizEngine/Log.h"

#include <spdlog/fmt/fmt.h>

#include <algorithm>

namespace VizEngine
{
	static BindingEntry ReadBinding(const json& entry, const std::string& action)
	{
		BindingEntry binding;
		const json group = entry.is_object() ? entry : json{ { "control", entry } };
		for (const auto& [part, value] : group.items())
		{
			if (part == "speed" && value.is_number()) binding.Speed = value.get<float>();
			else if (value.is_string()) binding.Controls.push_back({ part, value.get<std::string>() });
			else VP_CORE_WARN("Input: {} is no control, in the action \"{}\"", value.dump(), action);
		}
		return binding;
	}

	bool ReadInputFile(const std::string& text, std::vector<ActionEntry>& actions)
	{
		const bool isEmpty = std::all_of(text.begin(), text.end(), [](unsigned char c) { return c <= ' '; });
		const json root = isEmpty ? json::object() : json::parse(text, nullptr, false);  // false: no exception (Chapter 55)
		if (!root.is_object()) return false;

		actions.clear();
		for (const auto& [name, entry] : root.items())
		{
			if (!entry.is_object())
			{
				VP_CORE_WARN("Input: \"{}\" must be a group in braces, not {}", name, entry.dump());
				continue;
			}
			ActionEntry action;
			action.Name = name;
			if (const auto type = entry.find("type"); type != entry.end() && type->is_string()) action.Type = type->get<std::string>();
			if (const auto zone = entry.find("deadZone"); zone != entry.end() && zone->is_number()) action.DeadZone = zone->get<float>();
			if (const auto bindings = entry.find("bindings"); bindings != entry.end() && bindings->is_array())
				for (const json& binding : *bindings) action.Bindings.push_back(ReadBinding(binding, name));
			actions.push_back(std::move(action));
		}
		return true;
	}

	static std::string Quote(const std::string& text) { return json(text).dump(-1, ' ', false, json::error_handler_t::replace); }

	static std::string WriteBinding(const BindingEntry& binding)
	{
		if (binding.Controls.size() == 1 && binding.Controls.front().first == "control" && binding.Speed == 0.0f)
			return Quote(binding.Controls.front().second);

		std::string text;
		for (const auto& [part, control] : binding.Controls)
			text += (text.empty() ? "" : ", ") + Quote(part) + ": " + Quote(control);
		if (binding.Speed != 0.0f)
			text += fmt::format("{}\"speed\": {}", text.empty() ? "" : ", ", binding.Speed);
		return "{ " + text + " }";
	}

	std::string WriteInputFile(const std::vector<ActionEntry>& actions)
	{
		std::string text;
		for (const ActionEntry& action : actions)
		{
			std::string bindings;
			for (const BindingEntry& binding : action.Bindings)
				bindings += (bindings.empty() ? " " : ", ") + WriteBinding(binding);
			text += text.empty() ? "\n" : ",\n";
			text += fmt::format("  {}: {{ \"type\": {}, ", Quote(action.Name), Quote(action.Type));
			if (action.DeadZone) text += fmt::format("\"deadZone\": {}, ", *action.DeadZone);
			text += "\"bindings\": [" + bindings + (bindings.empty() ? "] }" : " ] }");
		}
		return "{" + text + "\n}\n";
	}
}
```

- **Each action is one line.** `dump(2)` from the JSON library would write one line for each key, and "Move" would fill half of the screen. This way, the file looks as if you had written it, and version control shows which action has changed.
- **An empty text is a file without actions.** A project without `input.json` can start on the page like any other.
- **A name that nobody knows stays.** Only something that is no text at all, such as a number, is refused.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Model.cpp
     src/VizEngine/Core/Input.cpp
     src/VizEngine/Core/InputActions.cpp
+    src/VizEngine/Core/InputFile.cpp
     src/VizEngine/Core/Paths.cpp
     src/VizEngine/Core/ProjectSettings.cpp
     src/VizEngine/Core/Image.cpp
...
     src/VizEngine/Core/Material.h
     src/VizEngine/Core/Input.h
     src/VizEngine/Core/InputActions.h
+    src/VizEngine/Core/InputFile.h
     src/VizEngine/Core/Paths.h
     src/VizEngine/Core/ProjectSettings.h
     src/VizEngine/Core/Image.h
```

---

## Step 2: Names, Zones and Reasons

**Update `VizEngine/src/VizEngine/Core/Input.h`:**

```diff
 #include "glm.hpp"

 #include <optional>
+#include <string>

 struct GLFWwindow;

...
         // Nobody hears of this key until the user has released it (Chapter 73)
         static void TakeKey(KeyCode key);

+        // What is printed on this key, such as "Z" for KeyCode::W on a French keyboard. Empty for keys without a letter (Chapter 73b)
+        static std::string GetKeyLabel(KeyCode key);
+
         // Mouse buttons
         static bool IsMouseButtonPressed(MouseCode button);
         static bool IsMouseButtonHeld(MouseCode button);
...
         static bool IsGamepadConnected() { return s_GamepadConnected; }
         static bool IsGamepadButtonHeld(GamepadButton button);
         // Right and up are positive, and the length is at most 1
-        static glm::vec2 GetGamepadStick(GamepadStick stick);
+        static glm::vec2 GetGamepadStick(GamepadStick stick, float deadZone = DeadZone);
         // From 0 to 1
         static float GetGamepadTrigger(GamepadTrigger trigger);

-        static glm::vec2 ApplyDeadZone(const glm::vec2& stick);
+        static glm::vec2 ApplyDeadZone(const glm::vec2& stick, float deadZone = DeadZone);

         // GLFW callbacks (called by GLFWManager)
         static void ScrollCallback(GLFWwindow* window, double xoffset, double yoffset);
```

**Update `VizEngine/src/VizEngine/Core/Input.cpp`:**

```diff
 #include "Input.h"
 #include <GLFW/glfw3.h>
 #include <algorithm>
+#include <cctype>
 #include <cstring>

 namespace VizEngine
...
         s_TakenKey = key;
     }

+    std::string Input::GetKeyLabel(KeyCode key)
+    {
+        const char* name = glfwGetKeyName(static_cast<int>(key), 0);
+        std::string label = name ? name : "";
+        if (label.size() == 1) label[0] = static_cast<char>(std::toupper(static_cast<unsigned char>(label[0])));
+        return label;
+    }
+
     bool Input::IsMouseButtonPressed(MouseCode button)
     {
         int b = static_cast<int>(button);
...
         return s_GamepadButtons[static_cast<int>(button)];
     }

-    glm::vec2 Input::GetGamepadStick(GamepadStick stick)
+    glm::vec2 Input::GetGamepadStick(GamepadStick stick, float deadZone)
     {
         const int first = stick == GamepadStick::Left ? GLFW_GAMEPAD_AXIS_LEFT_X : GLFW_GAMEPAD_AXIS_RIGHT_X;
-        return ApplyDeadZone(glm::vec2(s_GamepadAxes[first], -s_GamepadAxes[first + 1]));  // In GLFW, down is positive
+        return ApplyDeadZone(glm::vec2(s_GamepadAxes[first], -s_GamepadAxes[first + 1]), deadZone);  // In GLFW, down is positive
     }

     float Input::GetGamepadTrigger(GamepadTrigger trigger)
...
         return s_GamepadAxes[trigger == GamepadTrigger::Left ? GLFW_GAMEPAD_AXIS_LEFT_TRIGGER : GLFW_GAMEPAD_AXIS_RIGHT_TRIGGER];
     }

-    glm::vec2 Input::ApplyDeadZone(const glm::vec2& stick)
+    glm::vec2 Input::ApplyDeadZone(const glm::vec2& stick, float deadZone)
     {
         const float length = glm::length(stick);
-        if (length <= DeadZone) return glm::vec2(0.0f);
-
-        // Begin with 0 at the edge of the zone, not with a jump to 0.2
-        const float strength = std::min((length - DeadZone) / (1.0f - DeadZone), 1.0f);
+        if (length <= deadZone) return glm::vec2(0.0f);
+
+        // Begin with 0 at the edge of the zone, not with a jump
+        const float strength = std::min((length - deadZone) / (1.0f - deadZone), 1.0f);
         return stick / length * strength;
     }

```

`GetKeyLabel()` solves a small puzzle. `KeyCode::W` means a place: the key above S. On a French keyboard, a Z is printed there. That is what we want for walking, because the four keys stay in one group. But a French user who reads "W" on the page would search in the wrong corner.

**Update `VizEngine/src/VizEngine/Core/InputActions.h`:**

```diff
 #include <filesystem>
 #include <functional>
 #include <map>
+#include <optional>
 #include <set>
 #include <string>
 #include <vector>
...
 	{
 		InputDevice Device = InputDevice::Key;
 		int Code = 0;  // A KeyCode, MouseCode, GamepadButton and so on
+		float DeadZone = 0.0f;  // Of a stick or a trigger (Chapter 73b)
 	};

 	struct InputBinding
...
 	struct InputAction
 	{
 		ActionType Type = ActionType::Button;
+		float Threshold = 0.5f;  // A button is held from here on (Chapter 73b)
 		std::vector<InputBinding> Bindings;
 		ActionState Frame;  // Since the last frame
 		ActionState Step;   // Since the last fixed step
...
 		bool UIWantsMouse = false;
 		std::function<glm::vec2(InputControl)> Read;  // Up and right are positive. Keys are (1, 0) or (0, 0)
 	};
+
+	// ----- The names in the file (Chapter 73b) -----
+
+	/** Such as "Space". The names never change, because they are in files. */
+	VizEngine_API const std::map<std::string, InputControl>& GetControls();
+	VizEngine_API std::string GetControlName(const InputControl& control);  // Empty if it has none
+
+	VizEngine_API std::optional<ActionType> FindActionType(const std::string& name);  // Such as "button"
+
+	/**
+	 * Does this control fit an action of this type?
+	 * @param part "control", or a direction such as "up"
+	 * @return Why not, or an empty text
+	 */
+	VizEngine_API std::string CheckControl(ActionType type, const std::string& part, const InputControl& control, float speed);

 	/**
 	 * Game code asks for an action such as "Jump", and not for a key.
```

**Update `VizEngine/src/VizEngine/Core/InputActions.cpp`:**

```diff

 #include "InputActions.h"
 #include "Input.h"
-#include "JsonFiles.h"
+#include "InputFile.h"
 #include "Paths.h"
 #include "VizEngine/Log.h"

...
 			{ "Right", KeyCode::Right }, { "Left", KeyCode::Left }, { "Down", KeyCode::Down }, { "Up", KeyCode::Up },
 			{ "PageUp", KeyCode::PageUp }, { "PageDown", KeyCode::PageDown }, { "Home", KeyCode::Home }, { "End", KeyCode::End },
 			{ "LeftShift", KeyCode::LeftShift }, { "LeftControl", KeyCode::LeftControl }, { "LeftAlt", KeyCode::LeftAlt },
-			{ "RightShift", KeyCode::RightShift }, { "RightControl", KeyCode::RightControl }, { "RightAlt", KeyCode::RightAlt }
+			{ "RightShift", KeyCode::RightShift }, { "RightControl", KeyCode::RightControl }, { "RightAlt", KeyCode::RightAlt },
+			// Chapter 73b
+			{ "CapsLock", KeyCode::CapsLock }, { "ScrollLock", KeyCode::ScrollLock }, { "NumLock", KeyCode::NumLock },
+			{ "PrintScreen", KeyCode::PrintScreen }, { "Pause", KeyCode::Pause }, { "Menu", KeyCode::Menu },
+			{ "LeftSuper", KeyCode::LeftSuper }, { "RightSuper", KeyCode::RightSuper },
+			{ "KeypadDecimal", KeyCode::KPDecimal }, { "KeypadDivide", KeyCode::KPDivide }, { "KeypadMultiply", KeyCode::KPMultiply },
+			{ "KeypadSubtract", KeyCode::KPSubtract }, { "KeypadAdd", KeyCode::KPAdd }, { "KeypadEnter", KeyCode::KPEnter }, { "KeypadEqual", KeyCode::KPEqual }
 		};
 		for (const auto& [name, key] : keys)
 			names[name] = Control(InputDevice::Key, key);
...
 			names[std::to_string(i)] = { InputDevice::Key, static_cast<int>(KeyCode::D0) + i };
 		for (int i = 0; i < 12; i++)
 			names["F" + std::to_string(i + 1)] = { InputDevice::Key, static_cast<int>(KeyCode::F1) + i };
+		// Chapter 73b
+		for (int i = 0; i < 10; i++)
+			names["Keypad" + std::to_string(i)] = { InputDevice::Key, static_cast<int>(KeyCode::KP0) + i };
+		for (int i = 3; i < 8; i++)
+			names["Mouse" + std::to_string(i + 1)] = { InputDevice::MouseButton, i };

 		static const char* const buttons[] = {  // In the order of GamepadButton
 			"GamepadA", "GamepadB", "GamepadX", "GamepadY", "LeftBumper", "RightBumper", "GamepadBack", "GamepadStart",
...
 		return names;
 	}

+	// ----- Chapter 73b -----
+
+	const std::map<std::string, InputControl>& GetControls()
+	{
+		static const std::map<std::string, InputControl> names = MakeControlNames();
+		return names;
+	}
+
+	std::string GetControlName(const InputControl& control)
+	{
+		for (const auto& [name, each] : GetControls())
+			if (each.Device == control.Device && each.Code == control.Code) return name;
+		return "";
+	}
+
+	std::optional<ActionType> FindActionType(const std::string& name)
+	{
+		const auto type = std::find(std::begin(s_TypeNames), std::end(s_TypeNames), name);
+		if (type == std::end(s_TypeNames)) return {};
+		return static_cast<ActionType>(type - std::begin(s_TypeNames));
+	}
+
 	// =========================================================================
 	// Reading the file
 	// =========================================================================
...
 		return device == InputDevice::MouseMove || device == InputDevice::MouseWheel || device == InputDevice::GamepadStick;
 	}

+	// At 1, nobody could ever leave it
+	static float ClampZone(float zone) { return glm::clamp(zone, 0.0f, 0.95f); }
+
 	static bool IsDistance(InputDevice device)
 	{
 		return device == InputDevice::MouseMove || device == InputDevice::MouseWheel;
 	}

-	static std::optional<InputControl> FindControl(const json& text, const std::string& action)
-	{
-		static const std::map<std::string, InputControl> names = MakeControlNames();
-		const auto found = text.is_string() ? names.find(text.get<std::string>()) : names.end();
-		if (found != names.end()) return found->second;
-
-		VP_CORE_WARN("Input: {} is no control, in the action \"{}\"", text.dump(), action);
-		return {};
-	}
-
-	// An entry is the name of a control, or a group with a speed, a stick or keys for directions
-	static void ReadBinding(const json& entry, const std::string& name, InputAction& action)
-	{
-		static const std::pair<const char*, glm::vec2> parts[] = {
+	std::string CheckControl(ActionType type, const std::string& part, const InputControl& control, float speed)
+	{
+		const bool isMotion = type == ActionType::Motion;
+		if (type == ActionType::Button && part != "control") return "is a direction, and a button has none";
+		if (type == ActionType::Axis && (part == "up" || part == "down")) return "is for \"" + part + "\", and an axis has only two directions";
+		if (HasTwoAxes(control.Device) && !isMotion && type != ActionType::Vector) return "has two axes, so it does not fit";
+		if (IsDistance(control.Device) && !isMotion) return "fits only the type \"motion\"";
+		if (isMotion && !IsDistance(control.Device) && speed == 0.0f) return "needs a \"speed\"";
+		return "";
+	}
+
+	// An entry is one control, a stick with a speed, or keys for directions
+	static void ReadBinding(const BindingEntry& entry, const ActionEntry& from, InputAction& action)
+	{
+		static const std::map<std::string, glm::vec2> parts = {
 			{ "control", { 1.0f, 0.0f } },
 			{ "negative", { -1.0f, 0.0f } }, { "positive", { 1.0f, 0.0f } },
 			{ "left", { -1.0f, 0.0f } }, { "right", { 1.0f, 0.0f } },
 			{ "down", { 0.0f, -1.0f } }, { "up", { 0.0f, 1.0f } }
 		};
-
-		const json group = entry.is_object() ? entry : json{ { "control", entry } };
-		const auto speed = group.find("speed");
-
-		for (const auto& [part, direction] : parts)
-		{
-			const auto text = group.find(part);
-			if (text == group.end()) continue;
-			const auto control = FindControl(*text, name);
-			if (!control) continue;
-
-			InputBinding binding{ *control, direction };
-			if (speed != group.end() && speed->is_number())
-				binding.Speed = speed->get<float>();
-
-			const bool isMotion = action.Type == ActionType::Motion;
-			const bool isVector = action.Type == ActionType::Vector;
-			if (HasTwoAxes(control->Device) && !isMotion && !isVector)
-				VP_CORE_WARN("Input: {} has two axes, so it does not fit the action \"{}\"", text->dump(), name);
-			else if (IsDistance(control->Device) && !isMotion)
-				VP_CORE_WARN("Input: {} fits only an action of the type \"motion\", not \"{}\"", text->dump(), name);
-			else if (isMotion && !IsDistance(control->Device) && binding.Speed == 0.0f)
-				VP_CORE_WARN("Input: {} needs a \"speed\" in the action \"{}\"", text->dump(), name);
-			else
-				action.Bindings.push_back(binding);
+		for (const auto& [part, name] : entry.Controls)
+		{
+			const auto direction = parts.find(part);
+			if (direction == parts.end()) continue;
+			const auto control = GetControls().find(name);
+			const std::string fault = control == GetControls().end() ? "is no control" : CheckControl(action.Type, part, control->second, entry.Speed);
+			if (!fault.empty())
+			{
+				VP_CORE_WARN("Input: \"{}\" {}, in the action \"{}\"", name, fault, from.Name);
+				continue;
+			}
+
+			InputBinding binding{ control->second, direction->second };
+			binding.Speed = entry.Speed;
+			// Without an entry, a stick has the usual zone, and a trigger has none. For a button, it is the threshold
+			const bool isStick = binding.Control.Device == InputDevice::GamepadStick;
+			binding.Control.DeadZone = action.Type == ActionType::Button ? 0.0f : ClampZone(from.DeadZone.value_or(isStick ? Input::DeadZone : 0.0f));
+			action.Bindings.push_back(binding);
 		}
 	}

...
 		if (!fs::is_regular_file(file, error)) return false;

 		std::ifstream stream(file);
-		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
-		if (!root.is_object())
+		const std::string text(std::istreambuf_iterator<char>(stream), {});
+		std::vector<ActionEntry> entries;  // Chapter 73b
+		if (!ReadInputFile(text, entries))
 		{
 			VP_CORE_ERROR("{} is not a valid JSON object. The actions stay as they are", Paths::ToUtf8(file));
 			m_IsFileBroken = true;
...
 		}

 		std::map<std::string, InputAction> actions;
-		for (const auto& [name, entry] : root.items())
-		{
-			const auto type = std::find(std::begin(s_TypeNames), std::end(s_TypeNames), FindObject(root, name.c_str()).value("type", json()));
-			if (type == std::end(s_TypeNames))
+		for (const ActionEntry& entry : entries)
+		{
+			const auto type = FindActionType(entry.Type);
+			if (!type)
 			{
-				VP_CORE_WARN("Input: the \"type\" of \"{}\" must be button, axis, vector or motion", name);
+				VP_CORE_WARN("Input: the \"type\" of \"{}\" must be button, axis, vector or motion", entry.Name);
 				continue;
 			}

-			InputAction& action = actions[name];
-			action.Type = static_cast<ActionType>(type - std::begin(s_TypeNames));
-			for (const json& binding : entry.value("bindings", json::array()))
-				ReadBinding(binding, name, action);
+			InputAction& action = actions[entry.Name];
+			action.Type = *type;
+			if (entry.DeadZone) action.Threshold = ClampZone(*entry.DeadZone);
+			for (const BindingEntry& binding : entry.Bindings)
+				ReadBinding(binding, entry, action);
 		}

 		m_Actions = std::move(actions);
...
 			case InputDevice::Key:            return button(Input::IsKeyHeld(static_cast<KeyCode>(control.Code)));
 			case InputDevice::MouseButton:    return button(Input::IsMouseButtonHeld(static_cast<MouseCode>(control.Code)));
 			case InputDevice::GamepadButton:  return button(Input::IsGamepadButtonHeld(static_cast<GamepadButton>(control.Code)));
-			case InputDevice::GamepadStick:   return Input::GetGamepadStick(static_cast<GamepadStick>(control.Code));
-			case InputDevice::GamepadTrigger: return glm::vec2(Input::GetGamepadTrigger(static_cast<GamepadTrigger>(control.Code)), 0.0f);
+			case InputDevice::GamepadStick:   return Input::GetGamepadStick(static_cast<GamepadStick>(control.Code), control.DeadZone);
+			case InputDevice::GamepadTrigger: return Input::ApplyDeadZone(glm::vec2(Input::GetGamepadTrigger(static_cast<GamepadTrigger>(control.Code)), 0.0f), control.DeadZone);
 			case InputDevice::MouseWheel:     return glm::vec2(0.0f, Input::GetScrollDelta());
 			case InputDevice::MouseMove:
 				// A free cursor points at something. Only a captured one looks around. On the screen, down is positive
...
 			if (action.Type == ActionType::Vector && glm::length(sum) > 1.0f)
 				sum = glm::normalize(sum);  // W and D together are not faster than W

-			const bool held = sum.x > 0.5f;  // A trigger can be pulled halfway
+			const bool held = sum.x > action.Threshold;  // A trigger can be pulled halfway
 			action.Frame = { held && !action.Frame.Held, held, !held && action.Frame.Held, sum };

 			// The next fixed step gets everything that happened since the last one
```

- **`CheckControl()`** gives the reason as a text. The engine writes it into the log, and the page shows it next to the field. Before, the three reasons were three lines in the middle of `ReadBinding()`.
- **Two reasons are new.** A button with "up" and "down" was accepted without a word. But a button only looks at the first number, and those keys change the second one. They did nothing.
- **The zone goes with the control.** `ReadDevice()` applies it, and nobody else. If `Update()` did it a second time, a stick would lose another part of its way.
- **`ClampZone()`** stops at 0.95. With a zone of 1, no stick could ever leave it.
- **More names**: the number pad, five more mouse buttons, and keys such as CapsLock. Somebody will press them, and then they need a name.

---

## Step 3: The Document

**Create `Editor/src/Core/ActionDocument.h`:**

```cpp
// Editor/src/Core/ActionDocument.h
// Chapter 73b: Editing Actions — assets/input.json while somebody changes it, and what the code of the game asks for.

#pragma once

#include "AssetUsers.h"
#include "TextHistory.h"

#include <VizEngine/Core/FileWatch.h>
#include <VizEngine/Core/InputActions.h>
#include <VizEngine/Core/InputFile.h>

#include <filesystem>
#include <future>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace Editor
{
	/** Each change is in the file at once, and the engine reads it again by itself (Chapter 64). */
	class ActionDocument
	{
	public:
		std::vector<VizEngine::ActionEntry> Actions;  // Change them, and call Save()

		/** @param file It does not have to exist */
		ActionDocument(std::filesystem::path file, TextHistory& history);

		bool IsChanged() const { return Actions != m_Saved; }
		bool IsBroken() const { return m_IsBroken; }  // Then nothing can be changed, or the work of somebody would be gone

		/** Without controls that are still empty. @return What went wrong, or an empty text */
		std::string Save();
		void Read();    // After an undo
		bool Update();  // As ProjectDocument::Update()

	private:
		std::filesystem::path m_File;
		VizEngine::FileWatch m_Watch;
		TextHistory& m_History;
		std::vector<VizEngine::ActionEntry> m_Saved;
		std::string m_Text;
		bool m_IsBroken = false;
	};

	/** @param index The action that gets the name. @return What is wrong with it, or an empty text */
	std::string CheckActionName(const std::vector<VizEngine::ActionEntry>& actions, size_t index, const std::string& name);

	/** Which actions use each control. */
	std::map<std::string, std::set<std::string>> FindControlUsers(const std::vector<VizEngine::ActionEntry>& actions);

	struct ActionUse
	{
		CodeLine Line;
		VizEngine::ActionType Type = VizEngine::ActionType::Button;  // What this function works with

		bool operator==(const ActionUse&) const = default;
	};
	using ActionUses = std::map<std::string, std::vector<ActionUse>>;  // By the name of the action

	/** Such as IsPressed("Jump"). A name that is in a variable is not found. */
	void FindActions(const std::string& line, const CodeLine& place, ActionUses& uses);

	/** GetVector() also works with a motion. */
	bool FitsType(VizEngine::ActionType asked, const std::string& type);

	/** Searches the code again and again, in a thread of its own. */
	class ActionWatch
	{
	public:
		void Update(double time);  // Once per frame while somebody is interested
		const ActionUses& Get() const { return m_Uses; }

	private:
		ActionUses m_Uses;
		double m_Next = 0.0;
		std::future<ActionUses> m_Result;  // Its destructor waits for the thread
	};
}
```

**Create `Editor/src/Core/ActionDocument.cpp`:**

```cpp
// Editor/src/Core/ActionDocument.cpp

#include "ActionDocument.h"
#include "FileChanges.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <chrono>
#include <fstream>
#include <iterator>
#include <regex>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::ActionEntry;
	using VizEngine::ActionType;
	using VizEngine::Paths;

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}

	ActionDocument::ActionDocument(fs::path file, TextHistory& history)
		: m_File(std::move(file)), m_History(history)
	{
		Read();
	}

	void ActionDocument::Read()
	{
		m_Watch = {};
		m_Watch.Add(m_File);
		m_Text = ReadText(m_File);
		m_IsBroken = !VizEngine::ReadInputFile(m_Text, Actions);
		m_Saved = Actions;
	}

	bool ActionDocument::Update()
	{
		if (!m_Watch.HasChanged()) return false;
		const std::string before = m_Text;
		Read();
		if (m_Text == before) return false;
		m_History.Clear();
		return true;
	}

	std::string ActionDocument::Save()
	{
		if (m_IsBroken || !IsChanged()) return "";
		for (ActionEntry& action : Actions)
		{
			for (VizEngine::BindingEntry& binding : action.Bindings)
				std::erase_if(binding.Controls, [](const auto& control) { return control.second.empty(); });
			std::erase_if(action.Bindings, [](const auto& binding) { return binding.Controls.empty(); });
		}
		if (!IsChanged()) return "";

		const std::string text = VizEngine::WriteInputFile(Actions);
		if (!WriteText(m_File, text))
		{
			Actions = m_Saved;
			return Paths::ToUtf8(m_File.filename()) + " cannot be written";
		}
		m_History.Add(m_File, m_Text, text);
		Read();
		return "";
	}

	std::string CheckActionName(const std::vector<ActionEntry>& actions, size_t index, const std::string& name)
	{
		if (name.empty()) return "Give it a name";
		for (size_t i = 0; i < actions.size(); i++)
			if (i != index && actions[i].Name == name) return "There is already an action with the name " + name;
		return "";
	}

	std::map<std::string, std::set<std::string>> FindControlUsers(const std::vector<ActionEntry>& actions)
	{
		std::map<std::string, std::set<std::string>> users;
		for (const ActionEntry& action : actions)
			for (const VizEngine::BindingEntry& binding : action.Bindings)
				for (const auto& [part, control] : binding.Controls) users[control].insert(action.Name);
		return users;
	}

	// =========================================================================
	// The code of the game
	// =========================================================================
	void FindActions(const std::string& line, const CodeLine& place, ActionUses& uses)
	{
		static const std::regex s_Call(R"re(\b(IsPressed|IsHeld|IsReleased|GetAxis|GetVector)\s*\(\s*"([^"]+)"\s*\))re");
		for (std::sregex_iterator i(line.begin(), line.end(), s_Call), end; i != end; ++i)
		{
			const std::string function = (*i)[1];
			const ActionType type = function == "GetAxis" ? ActionType::Axis : function == "GetVector" ? ActionType::Vector : ActionType::Button;
			uses[(*i)[2]].push_back({ place, type });
		}
	}

	bool FitsType(ActionType asked, const std::string& type)
	{
		const auto own = VizEngine::FindActionType(type);
		return own && (*own == asked || (asked == ActionType::Vector && *own == ActionType::Motion));
	}

	static ActionUses SearchActions()
	{
		ActionUses uses;
		for (const fs::path& file : ListCode())
		{
			const std::u8string name = file.lexically_relative(Paths::GetProjectFile().parent_path()).generic_u8string();
			std::ifstream stream(file);
			int number = 0;
			for (std::string line; std::getline(stream, line);)
			{
				number++;
				if (line.find("(\"") != std::string::npos || line.find("( \"") != std::string::npos)  // Much faster than the search below
					FindActions(line, { std::string(name.begin(), name.end()), number }, uses);
			}
		}
		return uses;
	}

	void ActionWatch::Update(double time)
	{
		if (!m_Result.valid())
		{
			if (time >= m_Next) m_Result = std::async(std::launch::async, SearchActions);
			return;
		}
		if (m_Result.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return;
		m_Uses = m_Result.get();
		m_Next = time + 1.0;
	}
}
```

- **Half of a binding.** You add four directions, and press the first key. The other three are still empty. `Save()` takes empty ones out. The page calls it only when nobody waits for a key, so all four come into the file together.
- **A binding that is only empty is no change.** After the empty parts are gone, `IsChanged()` is asked again. Otherwise, adding a field and going away would be a step for the undo.
- **A broken file is never written.** Somebody has made a mistake in it by hand, and maybe an hour of work is in it. The page says so and waits.
- **`FindActions()`** looks for the five functions of `InputActions` with a text in quotes. Each function also tells us which type it expects.
- **`ActionWatch`** reads all source files once per second, but in a thread, and only while the page is visible.

It uses the list of source files from **Chapter 72d**:

**Update `Editor/src/Core/AssetUsers.h`:**

```diff

 		bool operator==(const CodeLine&) const = default;
 	};
+
+	/** The C++ files of the project: next to the project file and below. */
+	std::vector<std::filesystem::path> ListCode();

 	/** The other direction of AssetFiles. */
 	struct ProjectUses
```

**Update `Editor/src/Core/AssetUsers.cpp`:**

```diff
 	}

 	// Next to the project file and below. Not the assets, and no folder that CMake has filled
-	static std::vector<fs::path> ListCode()
+	std::vector<fs::path> ListCode()
 	{
 		std::vector<fs::path> files;
 		const fs::path assets = Paths::Resolve("assets");
```

**Update `Editor/CMakeLists.txt`:**

```diff

 # What the editor knows, without any UI (Chapter 67b). The tests use it too, and they have no window
 add_library(EditorCore STATIC
+    src/Core/ActionDocument.cpp
+    src/Core/ActionDocument.h
     src/Core/AssetFiles.cpp
     src/Core/AssetFiles.h
     src/Core/AssetList.cpp
```

The actions that most games have are a file as well, in the same format:

**Create `VizEngine/src/resources/editor/actions.json`:**

```json
{
  "Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, { "up": "Up", "down": "Down", "left": "Left", "right": "Right" }, "LeftStick" ] },
  "Look": { "type": "motion", "bindings": [ "MouseMove", { "control": "RightStick", "speed": 600 } ] },
  "Jump": { "type": "button", "bindings": [ "Space", "GamepadA" ] },
  "Sprint": { "type": "button", "bindings": [ "LeftShift", "LeftStickPress" ] },
  "Interact": { "type": "button", "bindings": [ "F", "GamepadX" ] },
  "Fire": { "type": "button", "bindings": [ "MouseLeft", "RightTrigger" ] },
  "Cancel": { "type": "button", "bindings": [ "Escape", "GamepadB" ] }
}
```

---

## Step 4: The Page

**Create `Editor/src/Panels/ActionsPage.h`:**

```cpp
// Editor/src/Panels/ActionsPage.h
// Chapter 73b: Editing Actions — a page of the project settings: actions, their keys, and a test.

#pragma once

#include "Core/ActionDocument.h"
#include "Core/Theme.h"
#include "Picker.h"

#include <VizEngine/Core/InputActions.h>

#include <functional>
#include <optional>
#include <string>
#include <vector>

namespace Editor
{
	class ActionsPage
	{
	public:
		/** A path from the folder of the project. */
		std::function<void(const std::string& file, int line)> OpenCode;

		explicit ActionsPage(TextHistory& history);

		void Draw(const Theme& theme);

		/** In each frame, after Draw(). @param isVisible Has Draw() run in this frame? @return What went wrong, or an empty text */
		std::string Update(bool isVisible);

		void Read();  // After an undo

		/** It waits for a control, or tests the actions. Then no key is a command, and gamepads have to be read. */
		bool TakesInput() const { return m_Waiting || m_IsTesting; }

	private:
		// The place of a control: action, binding and part
		struct Place
		{
			size_t Action = 0, Binding = 0, Part = 0;
			bool operator==(const Place&) const = default;
		};

		void DrawTools();
		void DrawAction(size_t index);
		void DrawName(size_t index);
		void DrawLines(const std::string& name);
		void DrawBinding(size_t action, size_t binding);
		void DrawControl(const Place& place);
		void DrawTest(const VizEngine::ActionEntry& entry);
		void DrawUnknown();

		void AddBinding(size_t action, const std::vector<std::string>& parts);
		void Wait(const Place& place);
		void ReadControl();
		void SetControl(const Place& place, const std::string& name);
		std::string& GetControl(const Place& place) { return m_Document.Actions[place.Action].Bindings[place.Binding].Controls[place.Part].second; }

		ActionDocument m_Document;
		std::vector<VizEngine::ActionEntry> m_Usual;  // For the menu
		std::map<std::string, std::set<std::string>> m_Users;
		ActionWatch m_Code;
		Picker m_Picker;
		char m_Search[128] = "";
		double m_NextLook = 0.0;

		std::optional<Place> m_Waiting;
		std::set<std::string> m_Held;     // Since the waiting has begun. They do not count until they are released
		bool m_IsOnField = false;         // The mouse is on the control that waits
		bool m_IgnoresClick = false;      // Until the left button is up again

		// While somebody types a name
		std::optional<size_t> m_Typed;
		std::string m_Name;
		std::string m_Fault;

		std::optional<size_t> m_Removed;  // After the loop over the actions
		std::optional<size_t> m_New;      // Gets the keyboard

		bool m_IsTesting = false;
		VizEngine::InputActions m_Test;
		const Theme* m_Theme = nullptr;   // While it is drawn
	};
}
```

**Create `Editor/src/Panels/ActionsPage.cpp`:**

```cpp
// Editor/src/Panels/ActionsPage.cpp

#include "ActionsPage.h"
#include "Core/AssetList.h"
#include "Icons.h"

#include <VizEngine/Core/Input.h>
#include <VizEngine/Core/Paths.h>

#include <imgui.h>
#include <misc/cpp/imgui_stdlib.h>
#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <fstream>
#include <iterator>
#include <utility>

namespace Editor
{
	using VizEngine::ActionEntry;
	using VizEngine::ActionType;
	using VizEngine::BindingEntry;
	using VizEngine::InputDevice;
	using VizEngine::Paths;

	static constexpr const char* s_Types[] = { "button", "axis", "vector", "motion" };  // As in the file
	static constexpr const char* s_TypeLabels[] = { "Button", "Axis", "Vector", "Motion" };
	static constexpr float s_UsualSpeed = 600.0f;

	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }

	static std::filesystem::path GetFile() { return Paths::Resolve("assets/input.json"); }

	ActionsPage::ActionsPage(TextHistory& history)
		: m_Document(GetFile(), history)
	{
		std::ifstream stream(Paths::Resolve("resources/editor/actions.json"));
		VizEngine::ReadInputFile(std::string(std::istreambuf_iterator<char>(stream), {}), m_Usual);
	}

	void ActionsPage::Read()
	{
		m_Waiting.reset();
		m_Typed.reset();
		m_Document.Read();
	}

	std::string ActionsPage::Update(bool isVisible)
	{
		if (!isVisible)
		{
			m_Waiting.reset();
			m_Typed.reset();
			m_IsTesting = false;
		}
		std::string fault;
		if (!m_Waiting && !ImGui::IsAnyItemActive()) fault = m_Document.Save();

		if (ImGui::GetTime() >= m_NextLook)
		{
			m_NextLook = ImGui::GetTime() + 0.5;
			if (!m_Waiting && !m_Document.IsChanged()) m_Document.Update();
			if (m_IsTesting) m_Test.ReloadChanged();
		}
		return fault;
	}

	void ActionsPage::Draw(const Theme& theme)
	{
		m_Theme = &theme;
		ImGui::SeparatorText("Actions");
		if (m_Document.IsBroken())
		{
			ImGui::TextColored(ToColor(theme.Error), "assets/input.json is not a valid JSON object.");
			ImGui::TextUnformatted("Correct it by hand, and the actions come back.");
			if (ImGui::Button("Open the File")) OpenCode(Paths::ToUtf8(GetFile().lexically_relative(Paths::GetProjectFile().parent_path())), 0);
			return;
		}

		m_Code.Update(ImGui::GetTime());
		m_Users = FindControlUsers(m_Document.Actions);
		if (m_Waiting) ReadControl();
		m_IsOnField = false;
		DrawTools();

		ImGuiTextFilter filter(m_Search);
		for (size_t i = 0; i < m_Document.Actions.size(); i++)
		{
			std::string words = m_Document.Actions[i].Name;
			for (const BindingEntry& binding : m_Document.Actions[i].Bindings)
				for (const auto& [part, control] : binding.Controls) words += " " + control;
			if (i != m_New && !filter.PassFilter(words.c_str())) continue;
			ImGui::PushID(static_cast<int>(i));
			DrawAction(i);
			ImGui::PopID();
		}
		if (m_Removed)
		{
			m_Document.Actions.erase(m_Document.Actions.begin() + static_cast<std::ptrdiff_t>(*m_Removed));
			m_Removed.reset();
			m_Typed.reset();
		}
		if (m_Document.Actions.empty()) ImGui::TextDisabled("This project has no actions yet.");
		DrawUnknown();
		// A button of ImGui is pressed when the mouse lets go of it. That is too late for a click which was the answer
		if (!ImGui::IsMouseDown(ImGuiMouseButton_Left)) m_IgnoresClick = false;
	}

```

- **`Update()` runs in each frame**, also when the page is hidden. Then it stops the waiting and the test. Otherwise, a window that nobody sees would swallow all keys.
- **`m_Removed`**: an action is removed after the loop. Inside of it, the loop would go on with a list that has moved.

**Continue `Editor/src/Panels/ActionsPage.cpp`:**

```cpp
	void ActionsPage::DrawTools()
	{
		const float unit = ImGui::GetFontSize();
		const auto add = [this](ActionEntry action)
		{
			std::string name = action.Name;
			for (int i = 2; !CheckActionName(m_Document.Actions, m_Document.Actions.size(), action.Name).empty(); i++)
				action.Name = name + " " + std::to_string(i);
			m_Document.Actions.push_back(std::move(action));
			m_Search[0] = '\0';
		};

		if (ImGui::Button((std::string(Icons::Add) + " Action").c_str()))
		{
			add({ "New Action", s_Types[0], {}, {} });
			m_New = m_Document.Actions.size() - 1;
		}
		ImGui::SameLine();
		ImGui::SetNextItemWidth(9.0f * unit);
		if (ImGui::BeginCombo("##Usual", "Usual actions"))
		{
			for (const ActionEntry& action : m_Usual)
			{
				const bool isThere = !CheckActionName(m_Document.Actions, m_Document.Actions.size(), action.Name).empty();
				if (ImGui::Selectable(action.Name.c_str(), isThere, isThere ? ImGuiSelectableFlags_Disabled : ImGuiSelectableFlags_None)) add(action);
			}
			ImGui::EndCombo();
		}
		ImGui::SetItemTooltip("Actions that most games have, with keys and gamepad");

		ImGui::SameLine();
		ImGui::PushStyleColor(ImGuiCol_Button, ImGui::GetStyleColorVec4(m_IsTesting ? ImGuiCol_ButtonActive : ImGuiCol_Button));
		if (ImGui::Button((std::string(Icons::Play) + " Test").c_str()))
		{
			m_IsTesting = !m_IsTesting;
			if (m_IsTesting) m_Test.Load(GetFile());
		}
		ImGui::PopStyleColor();
		ImGui::SetItemTooltip("Press keys, and see what the game would get. Until you switch it off, keys are no commands of the editor");

		ImGui::SameLine();
		ImGui::SetNextItemWidth(-FLT_MIN);
		ImGui::InputTextWithHint("##Search", "Search action or key", m_Search, sizeof(m_Search), ImGuiInputTextFlags_EscapeClearsAll);
		ImGui::Spacing();

		if (!m_IsTesting) return;
		VizEngine::InputFrame frame;
		frame.UnscaledDelta = ImGui::GetIO().DeltaTime;
		frame.Read = [](VizEngine::InputControl control)
		{
			// The game gets the mouse only while it has the cursor, but here the cursor is free
			if (control.Device == InputDevice::MouseMove) return VizEngine::Input::GetMouseDelta() * glm::vec2(1.0f, -1.0f);
			return VizEngine::InputActions::ReadDevice(control);
		};
		m_Test.Update(frame);
	}

```

The test is a second `InputActions` with the same file. It is the real class with the real devices, so the page shows what the game would get. There is one exception. In the game, the mouse moves the view only while the cursor is captured, and here it is free. So the page reads the mouse itself.

**Continue `Editor/src/Panels/ActionsPage.cpp`:**

```cpp
	// =========================================================================
	// One action
	// =========================================================================
	void ActionsPage::DrawAction(size_t index)
	{
		ActionEntry& action = m_Document.Actions[index];
		const float unit = ImGui::GetFontSize(), gap = ImGui::GetStyle().ItemInnerSpacing.x;

		ImGui::SetNextItemOpen(true, ImGuiCond_FirstUseEver);
		const bool isOpen = ImGui::TreeNodeEx("##Open", ImGuiTreeNodeFlags_FramePadding | ImGuiTreeNodeFlags_NoTreePushOnOpen | ImGuiTreeNodeFlags_AllowOverlap);
		ImGui::SameLine(1.8f * unit);
		DrawName(index);

		ImGui::SameLine(0.0f, gap);
		ImGui::SetNextItemWidth(6.0f * unit);
		const auto type = VizEngine::FindActionType(action.Type);
		if (ImGui::BeginCombo("##Type", type ? s_TypeLabels[static_cast<int>(*type)] : action.Type.c_str()))
		{
			for (int i = 0; i < 4; i++)
				if (ImGui::Selectable(s_TypeLabels[i], action.Type == s_Types[i])) action.Type = s_Types[i];
			ImGui::EndCombo();
		}
		ImGui::SetItemTooltip("Button: pressed or not. Axis: from -1 to 1. Vector: two axes. Motion: how far something moves");

		// 0.2 for sticks and 0.5 for buttons, without an entry in the file
		ImGui::SameLine(0.0f, gap);
		ImGui::SetNextItemWidth(5.0f * unit);
		const float usual = type == ActionType::Button ? 0.5f : VizEngine::Input::DeadZone;
		float zone = action.DeadZone.value_or(usual);
		if (ImGui::SliderFloat("##Zone", &zone, 0.0f, 0.95f, "%.2f", ImGuiSliderFlags_AlwaysClamp)) action.DeadZone = zone;
		if (ImGui::IsItemClicked(ImGuiMouseButton_Right)) action.DeadZone.reset();
		ImGui::SetItemTooltip("%s Right click: the usual value", type == ActionType::Button ? "How far a trigger has to be pulled." : "Dead zone: a stick that is closer to its middle counts as 0.");

		ImGui::SameLine(0.0f, gap);
		if (ImGui::Button(Icons::Add)) ImGui::OpenPopup("Add");
		ImGui::SetItemTooltip("Another way to do this");
		if (ImGui::BeginPopup("Add"))
		{
			if (ImGui::MenuItem("One Control")) AddBinding(index, { "control" });
			if (type == ActionType::Axis && ImGui::MenuItem("Two Directions")) AddBinding(index, { "negative", "positive" });
			if ((type == ActionType::Vector || type == ActionType::Motion) && ImGui::MenuItem("Four Directions")) AddBinding(index, { "up", "down", "left", "right" });
			ImGui::EndPopup();
		}
		ImGui::SameLine(0.0f, gap);
		if (ImGui::Button(Icons::Remove)) m_Removed = index;
		ImGui::SetItemTooltip("Remove the action");
		if (m_IsTesting) DrawTest(action);

		// Before the name changes (the editor does not write into the code)
		const auto code = m_Code.Get().find(action.Name);
		if (m_Typed == index && code != m_Code.Get().end() && m_Name != action.Name)
		{
			ImGui::Indent(1.8f * unit);
			ImGui::TextColored(ToColor(m_Theme->Warning), "The code asks for \"%s\". You have to change it there:", action.Name.c_str());
			DrawLines(action.Name);
			ImGui::Unindent(1.8f * unit);
		}
		if (m_Typed == index && !m_Fault.empty()) ImGui::TextColored(ToColor(m_Theme->Error), "%s", m_Fault.c_str());

		if (!isOpen) return;
		ImGui::Indent(1.8f * unit);
		std::optional<size_t> removed;
		for (size_t i = 0; i < action.Bindings.size(); i++)
		{
			ImGui::PushID(static_cast<int>(i));
			DrawBinding(index, i);
			ImGui::SameLine(0.0f, gap);
			if (ImGui::Button(Icons::Remove)) removed = i;
			ImGui::PopID();
		}
		if (removed)
		{
			m_Waiting.reset();
			action.Bindings.erase(action.Bindings.begin() + static_cast<std::ptrdiff_t>(*removed));
		}
		if (action.Bindings.empty()) ImGui::TextDisabled("No controls yet");
		if (code != m_Code.Get().end())
		{
			const bool fits = std::all_of(code->second.begin(), code->second.end(), [&](const ActionUse& use) { return FitsType(use.Type, action.Type); });
			if (!fits) ImGui::TextColored(ToColor(m_Theme->Warning), "The code asks for another type:");
			if (!fits) DrawLines(action.Name);
		}
		ImGui::Unindent(1.8f * unit);
		ImGui::Spacing();
	}

```

- **A name counts when the typing ends.** Until then, `m_Name` has the new text, and the action keeps the old one. So the lines of code can stay below the field while you type.
- **The dead zone is optional.** Only a slider that somebody has moved writes an entry. A right click removes it again.

**Continue `Editor/src/Panels/ActionsPage.cpp`:**

```cpp
	void ActionsPage::DrawName(size_t index)
	{
		ActionEntry& action = m_Document.Actions[index];
		std::string name = m_Typed == index ? m_Name : action.Name;
		ImGui::SetNextItemWidth(11.0f * ImGui::GetFontSize());
		if (m_New == index)
		{
			ImGui::SetKeyboardFocusHere();
			ImGui::SetScrollHereY();
			m_New.reset();
		}
		ImGui::InputText("##Name", &name, ImGuiInputTextFlags_AutoSelectAll);
		if (ImGui::IsItemActive())
		{
			m_Typed = index;
			m_Name = name;
			m_Fault = CheckActionName(m_Document.Actions, index, name);
		}
		else if (m_Typed == index)
		{
			if (m_Fault.empty()) action.Name = m_Name;
			m_Typed.reset();
		}
	}

	void ActionsPage::DrawLines(const std::string& name)
	{
		const auto uses = m_Code.Get().find(name);
		if (uses == m_Code.Get().end()) return;
		for (size_t i = 0; i < uses->second.size(); i++)
		{
			const CodeLine& line = uses->second[i].Line;
			ImGui::PushID(static_cast<int>(i));
			if (ImGui::TextLink((line.File + ":" + std::to_string(line.Line)).c_str())) OpenCode(line.File, line.Line);
			ImGui::PopID();
		}
	}

	// The other direction: the code asks, and no action answers
	void ActionsPage::DrawUnknown()
	{
		bool hasTitle = false;
		for (const auto& [name, uses] : m_Code.Get())
		{
			if (!CheckActionName(m_Document.Actions, m_Document.Actions.size(), name).empty()) continue;
			if (!hasTitle)
			{
				ImGui::Spacing();
				ImGui::SeparatorText("Only in the Code");
			}
			hasTitle = true;
			ImGui::PushID(name.c_str());
			if (ImGui::Button("Add"))
				m_Document.Actions.push_back({ name, s_Types[static_cast<int>(uses.front().Type)], {}, {} });
			ImGui::SameLine();
			ImGui::TextColored(ToColor(m_Theme->Warning), "%s", name.c_str());
			ImGui::Indent(3.0f * ImGui::GetFontSize());
			DrawLines(name);
			ImGui::Unindent(3.0f * ImGui::GetFontSize());
			ImGui::PopID();
		}
	}

	void ActionsPage::DrawTest(const ActionEntry& entry)
	{
		const auto found = m_Test.GetAll().find(entry.Name);
		if (found == m_Test.GetAll().end()) return;
		const VizEngine::InputAction& action = found->second;
		const glm::vec2 value = action.Frame.Value;
		const float width = 7.0f * ImGui::GetFontSize(), height = ImGui::GetFrameHeight();

		ImGui::SameLine();
		const ImVec2 corner = ImGui::GetCursorScreenPos();
		ImGui::Dummy(ImVec2(width, height));
		ImDrawList* list = ImGui::GetWindowDrawList();
		const ImU32 color = ImGui::ColorConvertFloat4ToU32(ToColor(m_Theme->Playing));
		list->AddRectFilled(corner, ImVec2(corner.x + width, corner.y + height), ImGui::GetColorU32(ImGuiCol_FrameBg), ImGui::GetStyle().FrameRounding);

		// A button fills it, an axis grows from the middle, and the others are numbers
		std::string text;
		if (action.Type == ActionType::Button)
		{
			if (action.Frame.Held) list->AddRectFilled(corner, ImVec2(corner.x + width, corner.y + height), color, ImGui::GetStyle().FrameRounding);
			text = action.Frame.Held ? "Held" : "";
		}
		else if (action.Type == ActionType::Axis)
		{
			const float middle = corner.x + 0.5f * width, end = middle + 0.5f * width * value.x;
			list->AddRectFilled(ImVec2(std::min(middle, end), corner.y), ImVec2(std::max(middle, end), corner.y + height), color);
			text = fmt::format("{:.2f}", value.x);
		}
		else
			text = fmt::format("{:.2f}, {:.2f}", value.x, value.y);
		const ImVec2 size = ImGui::CalcTextSize(text.c_str());
		list->AddText(ImVec2(corner.x + 0.5f * (width - size.x), corner.y + 0.5f * (height - size.y)), ImGui::GetColorU32(ImGuiCol_Text), text.c_str());
	}

```

- **The page never changes your code.** An action with a new name breaks `IsPressed("Jump")`. We could replace the text in the file. But a name can also stand in a table, in a variable or in a comment, and an editor that is right in nine of ten cases does more harm than one that shows you the lines. A click opens the code editor (**Chapter 72j**).
- **A new type keeps the old controls.** What does not fit turns red, and the tooltip says why. If you go back to the old type, nothing is lost.
- **"Only in the Code"** is the other direction. The code asks for an action, and the file does not have it. This is where a mistyped name shows up.

**Continue `Editor/src/Panels/ActionsPage.cpp`:**

```cpp
	// =========================================================================
	// Bindings
	// =========================================================================
	void ActionsPage::AddBinding(size_t action, const std::vector<std::string>& parts)
	{
		BindingEntry binding;
		for (const std::string& part : parts) binding.Controls.push_back({ part, "" });
		std::vector<BindingEntry>& bindings = m_Document.Actions[action].Bindings;
		bindings.push_back(std::move(binding));
		Wait({ action, bindings.size() - 1, 0 });
	}

	void ActionsPage::DrawBinding(size_t action, size_t index)
	{
		BindingEntry& binding = m_Document.Actions[action].Bindings[index];
		const float gap = ImGui::GetStyle().ItemInnerSpacing.x;
		bool needsSpeed = binding.Speed != 0.0f;
		for (size_t i = 0; i < binding.Controls.size(); i++)
		{
			const auto& [part, name] = binding.Controls[i];
			const auto control = VizEngine::GetControls().find(name);
			const bool isMouse = control != VizEngine::GetControls().end() && (control->second.Device == InputDevice::MouseMove || control->second.Device == InputDevice::MouseWheel);
			needsSpeed |= m_Document.Actions[action].Type == s_Types[3] && !name.empty() && !isMouse;

			ImGui::PushID(static_cast<int>(i));
			if (i > 0) ImGui::SameLine();
			if (part != "control")
			{
				std::string label = part;
				label[0] = static_cast<char>(label[0] - 'a' + 'A');
				ImGui::AlignTextToFramePadding();
				ImGui::TextDisabled("%s", label.c_str());
				ImGui::SameLine(0.0f, gap);
			}
			DrawControl({ action, index, i });
			ImGui::PopID();
		}
		if (!needsSpeed) return;
		ImGui::SameLine();
		ImGui::SetNextItemWidth(5.0f * ImGui::GetFontSize());
		ImGui::DragFloat("##Speed", &binding.Speed, 5.0f, 0.0f, 10000.0f, "%.0f /s");
		ImGui::SetItemTooltip("How far it moves in one second. The mouse moves about 600 in an easy turn");
	}

	void ActionsPage::DrawControl(const Place& place)
	{
		const ActionEntry& action = m_Document.Actions[place.Action];
		const std::string name = GetControl(place);
		const bool isWaiting = m_Waiting == place;

		// What is wrong with it, or who else has it
		std::string note, fault;
		const auto control = VizEngine::GetControls().find(name);
		if (!name.empty())
		{
			const auto type = VizEngine::FindActionType(action.Type);
			if (control == VizEngine::GetControls().end()) fault = "There is no control with this name";
			else if (type) fault = VizEngine::CheckControl(*type, action.Bindings[place.Binding].Controls[place.Part].first, control->second, action.Bindings[place.Binding].Speed);
			if (!fault.empty() && control != VizEngine::GetControls().end()) fault = name + " " + fault;
			for (const std::string& other : m_Users[name])
				if (other != action.Name) note += (note.empty() ? "Also in " : ", ") + other;
		}
		std::string label = isWaiting ? "Press it..." : name.empty() ? "None" : name;
		if (!isWaiting && control != VizEngine::GetControls().end() && control->second.Device == InputDevice::Key)
		{
			// The names mean places on an American keyboard
			const std::string printed = name.size() == 1 ? VizEngine::Input::GetKeyLabel(static_cast<VizEngine::KeyCode>(control->second.Code)) : "";
			if (!printed.empty() && printed != name) label = printed + " (" + name + ")";
		}

		const float width = (action.Bindings[place.Binding].Controls.size() > 1 ? 5.0f : 9.0f) * ImGui::GetFontSize();
		const bool hasColor = !isWaiting && (!fault.empty() || !note.empty());
		if (hasColor) ImGui::PushStyleColor(ImGuiCol_Text, ToColor(fault.empty() ? m_Theme->Warning : m_Theme->Error));
		if (isWaiting) ImGui::PushStyleColor(ImGuiCol_Button, ImGui::GetStyleColorVec4(ImGuiCol_ButtonActive));
		// All behind ### is the ID, which stays the same with another text
		if (ImGui::Button((label + "###Control").c_str(), ImVec2(std::max(width, ImGui::CalcTextSize(label.c_str()).x + 2.0f * ImGui::GetStyle().FramePadding.x), 0.0f)) && !isWaiting && !m_IgnoresClick)
			Wait(place);
		if (hasColor || isWaiting) ImGui::PopStyleColor();
		if (isWaiting) m_IsOnField = ImGui::IsItemHovered();
		const std::string help = !fault.empty() ? fault : !note.empty() ? note : "Click, then press a key, a mouse button or something on the gamepad";
		if (!isWaiting) ImGui::SetItemTooltip("%s", help.c_str());

		ImGui::SameLine(0.0f, 0.0f);
		ImGui::SetNextItemWidth(ImGui::GetFrameHeight());
		const bool isChosen = m_Picker.Draw("##List", "", []
		{
			std::vector<PickerItem> items;
			for (const auto& [each, device] : VizEngine::GetControls())
			{
				const bool isKey = device.Device == InputDevice::Key;
				const bool isMouse = device.Device == InputDevice::MouseButton || device.Device == InputDevice::MouseMove || device.Device == InputDevice::MouseWheel;
				items.push_back({ each, isKey ? "Keyboard" : isMouse ? "Mouse" : "Gamepad" });
			}
			std::stable_sort(items.begin(), items.end(), [](const PickerItem& a, const PickerItem& b) { return a.Folder > b.Folder; });
			return items;
		});
		if (isChosen) SetControl(place, m_Picker.GetChosen().Name);
	}

```

- **Yellow is no mistake.** Two actions can share a key on purpose, such as "Confirm" in a menu and "Jump" in the game. The color only says: look here.
- **`###Control`**: the text of the button changes from "W" to "Press it..." and back. ImGui makes the ID of a widget from its text. Everything behind `###` is used instead.

**Continue `Editor/src/Panels/ActionsPage.cpp`:**

```cpp
	// =========================================================================
	// Waiting for a control
	// =========================================================================

	// How far a stick or a trigger has to be moved, so that nobody chooses it by accident
	static bool IsUsed(const VizEngine::InputControl& control)
	{
		return control.Device != InputDevice::MouseMove && glm::length(VizEngine::InputActions::ReadDevice(control)) > 0.6f;
	}

	void ActionsPage::Wait(const Place& place)
	{
		m_Waiting = place;
		m_Held.clear();
		for (const auto& [name, control] : VizEngine::GetControls())
			if (IsUsed(control)) m_Held.insert(name);
	}

	void ActionsPage::ReadControl()
	{
		// The left button chooses itself only on the field. Everywhere else, it ends the waiting
		if (ImGui::IsMouseClicked(ImGuiMouseButton_Left) && !m_IsOnField)
		{
			m_Waiting.reset();
			return;
		}
		for (const auto& [name, control] : VizEngine::GetControls())
		{
			if (!IsUsed(control)) m_Held.erase(name);
			else if (!m_Held.contains(name))
			{
				m_IgnoresClick = true;
				return SetControl(*m_Waiting, name);
			}
		}
	}

	void ActionsPage::SetControl(const Place& place, const std::string& name)
	{
		m_Waiting.reset();
		GetControl(place) = name;
		ActionEntry& action = m_Document.Actions[place.Action];
		BindingEntry& binding = action.Bindings[place.Binding];
		const VizEngine::InputDevice device = VizEngine::GetControls().at(name).Device;
		if (action.Type == s_Types[3] && binding.Speed == 0.0f && device != InputDevice::MouseMove && device != InputDevice::MouseWheel) binding.Speed = s_UsualSpeed;

		// Up, down, left, right: one after the other
		if (const size_t next = place.Part + 1; next < binding.Controls.size() && binding.Controls[next].second.empty()) Wait({ place.Action, place.Binding, next });
	}
}
```

- **Escape can be chosen.** In the preferences, Escape ends the waiting. Here it cannot, because many games use this key. A click next to the field ends it.
- **A click on the field** means the left mouse button.
- **`m_IgnoresClick`** closes a trap. We see the mouse button when it goes down, and the waiting is over. But a button of ImGui is pressed when the mouse lets go. That happens a moment later, on the same field, and the waiting would begin again.
- **`MouseMove` is not chosen this way**, or the smallest movement would be the answer. It is in the list next to the field.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Commands.cpp
     src/Commands.h
     src/Icons.h
+    src/Panels/ActionsPage.cpp
+    src/Panels/ActionsPage.h
     src/Panels/AssetDrag.cpp
     src/Panels/AssetDrag.h
     src/Panels/AssetPanel.cpp
```

---

## Step 5: Putting It Together

**Update `Editor/src/CodeCommands.h`:**

```diff

 		bool IsWorking() const { return m_Build.IsWorking(); }

+		/** In the code editor of the user. @param line 0: a folder */
+		void Open(const std::filesystem::path& path, int line);
+
 	private:
 		void OnEnd();
 		void ShowMistake();
 		void DrawState(const Theme& theme);
-		void Open(const std::filesystem::path& path, int line);

 		SceneFiles& m_Files;
 		ConsolePanel& m_Console;
```

**Update `Editor/src/Panels/PreferencesPanel.cpp`:**

```diff
 				part.Draw();
 		}

-		if (!isSearch)
+		if (!isSearch && !group.Type.Fields.empty())  // Chapter 73b
 		{
 			ImGui::Spacing();
 			ImGui::BeginDisabled(!canReset);
```

**Update `Editor/src/ProjectSettingsWindow.h`:**

```diff
 #include "Core/ProjectDocument.h"
 #include "Core/TextHistory.h"
 #include "Core/Theme.h"
+#include "Panels/ActionsPage.h"
 #include "Panels/Picker.h"
 #include "Panels/PreferencesPanel.h"

...

 #include <functional>
 #include <string>
+#include <utility>
 #include <vector>

 namespace Editor
...

 		void SetPictures(PictureSource source) { m_Picker.GetPicture = std::move(source); }

+		/** For ActionsPage (Chapter 73b). */
+		void SetOpenCode(std::function<void(const std::string& file, int line)> open) { m_Actions.OpenCode = std::move(open); }
+
+		/** All keys belong to this window now, and it has to be drawn all the time (Chapter 73b). */
+		bool TakesInput() const { return m_Actions.TakesInput(); }
+
 		/** From the asset browser. */
 		void SetStartScene(const std::string& path);

...

 		TextHistory m_History;
 		ProjectDocument m_Document;
+		ActionsPage m_Actions{ m_History };  // Chapter 73b
+		bool m_ShowsActions = false;         // In this frame
 		VizEngine::FieldFile m_File{ {} };  // Only the description. ProjectDocument reads and writes
 		PreferencesPanel m_Panel{ "Project Settings" };
 		Picker m_Picker;
```

**Update `Editor/src/ProjectSettingsWindow.cpp`:**

```diff
 			.Choice("Start As", &ProjectWindow::Mode, { "Window", "Maximized", "Fullscreen" }).Help("With Alt+Enter, the player goes to fullscreen and back")
 			.Field("Can Be Resized", &ProjectWindow::Resizable).Help("By the player, with the mouse")
 			.Field("VSync", &ProjectWindow::VSync).Help("Wait for the screen, so that no picture is torn");
+		// Chapter 73b
+		m_File.AddGroup("Actions", nullptr);
+		m_Panel.AddPart("Actions", "Actions input keys mouse gamepad", [this]
+		{
+			m_ShowsActions = true;
+			m_Actions.Draw(*m_Theme);
+		});
 		m_Panel.DrawOwn = [this](const VizEngine::ComponentField& field) { return DrawField(field); };
 		m_Panel.AddPart("General", "User Folder settings log", [this] { DrawFolder(); });
 		Take();
...
 				if (!m_HasFocus) return other();
 				m_Fault = run();
 				m_Document.Read();
+				m_Actions.Read();  // Chapter 73b
 				Take();
 				FindShared();
 			};
...
 		m_WasOpen = m_IsOpen;

 		m_Theme = &theme;
+		m_ShowsActions = false;
 		m_Panel.Draw(m_IsOpen, m_File, theme);
+		if (const std::string fault = m_Actions.Update(m_ShowsActions); !fault.empty()) m_Fault = fault;  // Chapter 73b
 		m_HasFocus = m_Panel.HasFocus();
 		if (m_Document.IsChanged() && !ImGui::IsAnyItemActive()) Save();
 	}
```

The page is a group without fields, and a part that draws itself. `TextHistory` stores a file with each step, so both files share one undo, in the order in which you worked.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Project.SetPictures([this](const std::string& id) -> const VizEngine::Texture*
 		{
 			return Previews::CanShow(GetAssetKind(id)) ? m_Assets.Pictures.Get(id, ImGui::GetTime()) : nullptr;
+		});
+		m_Project.SetOpenCode([this](const std::string& file, int line)  // Chapter 73b
+		{
+			m_Code.Open(VizEngine::Paths::GetProjectFile().parent_path() / std::u8string(file.begin(), file.end()), line);
 		});
 		m_Project.OnRenamed = [this] { m_SceneFiles.OnProjectRenamed(); };
 		m_FileCommands.SetStartScene = [this](const std::string& path) { m_Project.SetStartScene(path); };
...

 		// Otherwise the arrow keys would also walk through the buttons of the panel, and Alt would open the menu
 		ImGuiConfigFlags& flags = ImGui::GetIO().ConfigFlags;
-		flags = gameHasInput ? flags & ~ImGuiConfigFlags_NavEnableKeyboard : flags | ImGuiConfigFlags_NavEnableKeyboard;
+		flags = gameHasInput || m_Project.TakesInput() ? flags & ~ImGuiConfigFlags_NavEnableKeyboard : flags | ImGuiConfigFlags_NavEnableKeyboard;
 	}

 	void EditorApp::ToggleWhole()
...
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c).
 		// ImGui would also run it behind a popup that waits for an answer (Chapter 67e)
 		const bool gameHasInput = m_Game.HasInput();  // Chapter 71g
-		if (!m_Preferences.IsWaitingForKey() && (gameHasInput || !Input::IsCursorCaptured()) && !ImGui::GetTopMostPopupModal()
+		if (!m_Preferences.IsWaitingForKey() && !m_Project.TakesInput() && (gameHasInput || !Input::IsCursorCaptured()) && !ImGui::GetTopMostPopupModal()
 			&& !m_Viewport.Handles.GetDragged() && !ImGui::IsDragDropActive())  // Chapters 71d and 72
 			RunShortcuts(m_Commands, gameHasInput);
 		PlacePanels();
...
 		// The trail has everything that ImGui got from mouse and keyboard for this frame
 		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Import.IsBusy();
 		m_Assets.Pictures.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), !m_Play.IsActive());  // Chapter 72b
-		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking() || m_Code.IsWorking(), m_HasFocus);
+		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking() || m_Code.IsWorking() || m_Project.TakesInput(), m_HasFocus);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

```

`TakesInput()` has three effects:

- **No shortcuts.** Somebody who tests "Sprint" and "Move Back" holds Shift and S, and does not want to save the scene.
- **No keyboard control of ImGui.** Space would press the button that has the focus.
- **No sleep.** The editor waits for events when nothing happens (**Chapter 67c**). A gamepad makes none, so the editor would never notice the button.

---

## Step 6: Tests

**Update `Tests/src/InputActionsTests.cpp`:**

```diff

 #include <VizEngine/Core/Input.h>
 #include <VizEngine/Core/InputActions.h>
+#include <VizEngine/Core/InputFile.h>

 #include <filesystem>
 #include <fstream>
...
 	CHECK(Input::ApplyDeadZone({ 0.0f, -1.0f }).y == doctest::Approx(-1.0f));
 	CHECK(glm::length(Input::ApplyDeadZone({ 1.0f, 1.0f })) == doctest::Approx(1.0f));
 }
+
+// ----- Chapter 73b -----
+
+TEST_CASE("The file is the same after reading and writing")
+{
+	const std::string text = R"({
+  "Move": { "type": "vector", "bindings": [ { "up": "W", "down": "S", "left": "A", "right": "D" }, "LeftStick" ] },
+  "Look": { "type": "motion", "deadZone": 0.3, "bindings": [ "MouseMove", { "control": "RightStick", "speed": 600 } ] },
+  "Aim \"high\"": { "type": "wings", "bindings": [ "Spacebar" ] },
+  "Sit": { "type": "button", "bindings": [] }
+}
+)";
+	std::vector<ActionEntry> actions;
+	REQUIRE(ReadInputFile(text, actions));
+	REQUIRE(actions.size() == 4);
+	CHECK(actions[0].Name == "Move");  // In the order of the file
+	CHECK(actions[0].Bindings[0].Controls[1] == std::pair<std::string, std::string>("down", "S"));
+	CHECK(actions[1].DeadZone == 0.3f);
+	CHECK(actions[1].Bindings[1].Speed == 600.0f);
+	CHECK(WriteInputFile(actions) == text);
+
+	CHECK_FALSE(ReadInputFile("{ \"Jump\": ", actions));
+	CHECK(actions.size() == 4);
+	CHECK(ReadInputFile(" \n", actions));  // A new file
+	CHECK(actions.empty());
+	CHECK(WriteInputFile(actions) == "{\n}\n");
+}
+
+TEST_CASE("Each control has one name, and each code that a device can send has a control")
+{
+	for (const auto& [name, control] : GetControls())
+	{
+		CAPTURE(name);
+		CHECK(GetControlName(control) == name);
+	}
+	CHECK(GetControlName({ InputDevice::Key, static_cast<int>(KeyCode::KPEnter) }) == "KeypadEnter");
+	CHECK(GetControlName({ InputDevice::MouseButton, 3 }) == "Mouse4");
+	CHECK(GetControlName({ InputDevice::Key, 1 }) == "");
+	CHECK(FindActionType("axis") == ActionType::Axis);
+	CHECK_FALSE(FindActionType("wings"));
+}
+
+TEST_CASE("An action can have a dead zone of its own")
+{
+	Player player;
+	float asked = -1.0f;
+	const auto read = player.Frame.Read;
+	player.Frame.Read = [&](InputControl control)
+	{
+		if (control.Device == InputDevice::GamepadStick) asked = control.DeadZone;
+		return read(control);
+	};
+	REQUIRE(player.Load(R"({
+		"Move": { "type": "vector", "deadZone": 0.4, "bindings": [ "LeftStick" ] },
+		"Jump": { "type": "button", "deadZone": 0.8, "bindings": [ "Space", "RightTrigger" ] }
+	})"));
+	player.Update();
+	CHECK(asked == 0.4f);
+
+	player.Set(InputDevice::GamepadTrigger, 1, { 0.7f, 0.0f });
+	player.Update();
+	CHECK_FALSE(player.Actions.IsHeld("Jump"));
+	player.Set(InputDevice::GamepadTrigger, 1, { 0.9f, 0.0f });
+	player.Update();
+	CHECK(player.Actions.IsHeld("Jump"));
+
+	REQUIRE(player.Load(R"({ "Move": { "type": "vector", "bindings": [ "LeftStick" ] }, "Jump": { "type": "button", "deadZone": 7, "bindings": [ "Space" ] } })"));
+	player.Update();
+	CHECK(asked == Input::DeadZone);
+	player.Key(Space, true);
+	player.Update();
+	CHECK(player.Actions.IsHeld("Jump"));  // A key can always do it
+
+	CHECK(Input::ApplyDeadZone({ 0.4f, 0.0f }, 0.4f) == glm::vec2(0.0f));
+	CHECK(Input::ApplyDeadZone({ 0.7f, 0.0f }, 0.4f).x == doctest::Approx(0.5f));
+	CHECK(Input::ApplyDeadZone({ 0.0f, 0.0f }, 0.0f) == glm::vec2(0.0f));
+}
+
+TEST_CASE("A direction needs a type that has it")
+{
+	const InputControl key = GetControls().at("W");
+	CHECK(CheckControl(ActionType::Vector, "up", key, 0.0f) == "");
+	CHECK(CheckControl(ActionType::Axis, "negative", key, 0.0f) == "");
+	CHECK(CheckControl(ActionType::Axis, "up", key, 0.0f) != "");
+	CHECK(CheckControl(ActionType::Button, "up", key, 0.0f) != "");
+	CHECK(CheckControl(ActionType::Button, "control", key, 0.0f) == "");
+}
```

**Update `Tests/src/ProjectSettingsTests.cpp`:**

```diff

 #include <doctest.h>

+#include <Core/ActionDocument.h>
 #include <Core/AssetUsers.h>
 #include <Core/FileChanges.h>
 #include <Core/ProjectDocument.h>
...
 	CHECK(shared[0].starts_with("pond ("));
 	CHECK(shared[1].starts_with("Lake ("));
 }
+
+// ----- Chapter 73b -----
+
+TEST_CASE("Actions are in their file at once")
+{
+	ProjectSettingsFixture test;
+	const fs::path file = test.Folder / "assets/input.json";
+	TextHistory history;
+	ActionDocument document(file, history);  // There is no file yet
+	CHECK_FALSE(document.IsBroken());
+	CHECK(document.Actions.empty());
+
+	// The third direction is still empty, and the second binding too
+	document.Actions.push_back({ "Move", "vector", {}, { { { { "up", "W" }, { "down", "S" }, { "left", "" } }, 0.0f }, { { { "control", "" } }, 0.0f } } });
+	CHECK(document.Save() == "");
+	CHECK(test.Read("assets/input.json") == "{\n  \"Move\": { \"type\": \"vector\", \"bindings\": [ { \"up\": \"W\", \"down\": \"S\" } ] }\n}\n");
+	CHECK(document.Actions[0].Bindings.size() == 1);
+
+	document.Actions[0].Bindings.push_back({ { { "control", "" } }, 0.0f });
+	CHECK(document.Save() == "");
+	CHECK(document.Actions[0].Bindings.size() == 1);
+	CHECK(history.CanUndo());
+	history.Undo();
+	document.Read();
+	CHECK(document.Actions.empty());
+	CHECK_FALSE(history.CanUndo());  // The empty one was no step
+
+	test.WriteLater("assets/input.json", "{ \"Move\": ");
+	document.Update();
+	CHECK(document.Update());
+	CHECK(document.IsBroken());
+	document.Actions.push_back({ "Jump", "button", {}, {} });
+	CHECK(document.Save() == "");
+	CHECK(test.Read("assets/input.json") == "{ \"Move\": ");  // Somebody still works on it
+}
+
+TEST_CASE("Names of actions, and controls that several of them have")
+{
+	const std::vector<ActionEntry> actions = {
+		{ "Jump", "button", {}, { { { { "control", "Space" } }, 0.0f } } },
+		{ "Fly", "axis", {}, { { { { "negative", "Q" }, { "positive", "Space" } }, 0.0f } } }
+	};
+	CHECK(CheckActionName(actions, 0, "Jump") == "");  // Its own
+	CHECK(CheckActionName(actions, 1, "Jump") != "");
+	CHECK(CheckActionName(actions, 1, "") != "");
+	CHECK(FindControlUsers(actions).at("Space") == std::set<std::string>{ "Fly", "Jump" });
+	CHECK(FindControlUsers(actions).at("Q").size() == 1);
+}
+
+TEST_CASE("Actions in the code of the game")
+{
+	ActionUses uses;
+	FindActions(R"(	if (actions.IsPressed("Jump") || actions.IsHeld( "Jump" )) Move(actions.GetVector("Move"));)", { "src/Game.cpp", 5 }, uses);
+	FindActions(R"(	Play("Jump"); actions.IsPressed(name); GetAxisName("Lift");)", { "src/Game.cpp", 6 }, uses);
+	REQUIRE(uses.size() == 2);
+	CHECK(uses.at("Jump").size() == 2);
+	CHECK(uses.at("Jump")[0].Line.Line == 5);
+	CHECK(uses.at("Move")[0].Type == ActionType::Vector);
+
+	CHECK(FitsType(ActionType::Vector, "vector"));
+	CHECK(FitsType(ActionType::Vector, "motion"));
+	CHECK_FALSE(FitsType(ActionType::Axis, "vector"));
+	CHECK_FALSE(FitsType(ActionType::Button, "wings"));
+}
```

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

### Check it

1. **Open "First Game"**, and then File > Project Settings... > Actions. "Move" is there, with its keys.
2. **Click "+" next to Move, and choose Four Directions.** Press I, K, J and L, one after the other:

   ![The fourth line of Move. Up is I and Down is K. Left says Press it, and Right is still empty](../images/73b-press.png)

3. **Play the game.** The ball now also moves with these four keys. Leave the game running, change one of them, and try again. There is no need to start it again.
4. **Choose Jump from "Usual actions"**, click "+" next to it, and press W. The W of both actions turns yellow, and the tooltip says who else has it.
5. **Click "Test"**, and hold W and D:

   ![Behind each action stands what the game would get. Move says 0.71, 0.71, and Jump is green with the word Held](../images/73b-test.png)

   In the picture, Space is held too. Both numbers are 0.71 and not 1, because a diagonal step must not be faster (**Chapter 64**). Press Ctrl+S: nothing is saved. Switch the test off.
6. **Give "Move" another name:**

   ![While the name Walk is typed, a yellow line says that the code asks for Move, with a link to the line of the source file](../images/73b-code.png)

   Click the link. Your code editor opens the line. Then undo the new name with Ctrl+Z.
7. **Write `IsPressed("Hop")`** into the code of the game. After a second, "Hop" is on the page, below "Only in the Code". One click adds it.
8. **Delete the last brace of `input.json`** in a text editor. The page says what is wrong, and the game goes on with the old keys. Put it back, and the page is back too.

---

## Limits of the Method

- **A name in a variable is not found.** `IsPressed(name)` tells nobody which action it means. A call that goes over two lines is not found either.
- **The players cannot choose their own keys.** This page belongs to the people who make the game.
- **One gamepad.** `Input` reads the first one (**Chapter 64**).
- **No combinations.** "Ctrl and S" cannot be one binding.
- **A comment counts as code.** `// IsPressed("Old")` is found like a real call.
- **Not tried with a real gamepad**, and not with a keyboard that is not American. The tests use values that are made up, and the live test was tried with keys and the mouse.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| After choosing the left mouse button, the field waits again | ImGui reacts when the button goes up | `m_IgnoresClick` |
| The key that opened the page is chosen at once | It was still held | `m_Held` |
| A gamepad button is noticed only when the mouse moves | The editor sleeps | `TakesInput()` in the call of `m_Idle.Update()` |
| Space presses buttons during the test | The keyboard control of ImGui is on | Switch `NavEnableKeyboard` off |
| A button with "up" never reacts | A button has no directions | `CheckControl()` |
| Unknown names disappear from the file | The editor writes what the game has understood | Write from `InputFile` |
| The stick feels slow in the beginning | The zone is applied twice | Only in `ReadDevice()` |
| A field loses its state while it waits | Its text is its ID | `###` |

---

## Milestone

**Chapter 73b Complete — Editing Actions**

At this point, your editor has:

**All keys of a game on one page**, chosen by pressing them.

**A test** that shows what the game would get.

**A look into the code**, for names and types that do not fit.

You can now make a project, write its code, set it up and play it, and no file has to be edited by hand except the code.

---

## Exercises

1. **Another order.** Let the user drag an action to another place in the list, as in the hierarchy (**Chapter 69c**). *Check:* the file has the new order, version control shows only moved lines, and one undo brings the old order back.
2. **Only what is missing.** Add a button to "Usual actions" that adds all of them that are not there yet, in one step. *Check:* in a project with "Move", it adds six actions, and one undo removes all six. Add a test for the function that chooses them.
3. **Which one is pressed?** While the test is on, draw each binding that is active in the color of "Held". `ReadDevice()` tells you the state of one control. *Check:* hold W. The field with W is green, and the stick below it is not.

---

## What's Next

The game has a name, an icon, a window and its keys. But it still needs the engine, the project folder and a paths file with absolute paths. Your friends have none of them.

**Chapter 73c: Export** makes a folder that you can give away.

> **Next:** [Chapter 73c: Export](73c_Export.md)

> **Previous:** [Chapter 73: Project Settings](73_ProjectSettings.md)

> **Index:** [Table of Contents](INDEX.md)
