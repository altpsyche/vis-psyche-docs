\newpage

# Chapter 71g: Game View

The game runs in the editor, but you can only watch it. In this chapter, you play it there. A second panel shows the picture of the game's own camera, and keys, mouse and cursor go to the game until you take them back.

---

## Introduction

Press F5 in the third level of DuckDuckRun, as you did in **Chapter 71f**:

![The game plays in the editor. The text of the game, "Hop to the rug", lies over the inspector](../images/71g-before.png)

The cars drive, and the text says "Hop to the rug: W A S D or the arrow keys". Press W, and the editor chooses another tool. The duck stays where it is. Three things are missing:

- **The camera.** You look through the camera of the editor. What the players see is another picture.
- **The input.** All keys belong to the editor, and so does the mouse.
- **The place.** The text belongs in the corner of the game, but it lies over the inspector, because the game takes the whole window for its own.

**This chapter's solution** is a panel "Game". It has a view of its own (**Chapter 67**), and the engine learns that a game can have only a part of the window. The hard question is not the picture. It is what a press of W means.

The idea to keep from this chapter:

> **Keys and mouse have one owner at a time: the game or the editor.**

---

## What We're Building

![The panel Game in front of the viewport while the game plays. The duck stands before the first lane, the text of the game is in the corner of the picture, and a line above it says that the game has keys and mouse](../images/71g-play.png)

| Class / File | Description |
|---|---|
| **GameScreen** | Shapes and sizes of screens, and where such a picture is in a panel. |
| **Input** update | An editor can overrule what the game wants to do with the cursor. |
| **UIManager** update | Knows the part of the window that the game has, and who owns the input. |
| **GamePanel** | The picture of the game, and the place where the game gets its input. |
| **Commands** update | While the game has the keys, only a few commands listen. |
| **ViewportPanel** update | Can fill the window, and shows what a selected camera sees. |
| **EditorApp** update | Brings the right panel to the front, and decides about the owner. |

The new keys:

| Key | What it does |
|---|---|
| **Shift+F1** | Takes keys and mouse back from the game, which goes on |
| **F11** | The panel in front fills the window, and goes back |

---

## Background

### Focus is not enough

ImGui already knows an owner of the keyboard: the panel with the focus. **Chapter 71f** could not use it, because all of our commands work in every panel. F5, Ctrl+S and W do not ask where the focus is.

So we need one more question before any key counts: *does the game have the input?* The answer is a single `bool`, and everything else follows from it:

| | The game has it | The editor has it |
|---|---|---|
| Actions of the game (**Chapter 64**) | work | are blocked |
| Commands of the editor | only those for playing | all |
| Arrow keys in ImGui | off | go from button to button |
| Cursor | as the game wants | free |

The input goes to the game when you press F5, or click on its picture. It goes back when you press Shift+F1, click on another panel, or when the game is held, fails or stops.

Why Shift+F1? It must be a key that no game uses. Escape is the menu of nearly every game. The Unreal Editor uses Shift+F1 for the same purpose. You can change it in the preferences, as every key.

### A wish and a decision

A game may capture the cursor (**Chapter 64**), so that a mouse can turn a camera. Some games ask for it once at the start, others in each frame. If the editor simply calls `SetCursorCaptured(false)`, two things go wrong:

- A game that asks in each frame gets it back in the same moment.
- A game that has asked once does not get it back when you return to the picture. It does not even know that it has lost it.

So we keep two values: what the game **wishes**, and what the editor has **decided**. The decision wins while there is one. When it is gone, the old wish counts again:

$$\text{captured} = \begin{cases} \text{decision} & \text{if the editor has made one} \\ \text{wish} & \text{otherwise} \end{cases}$$

The game does not notice any of it.

### The shape of a screen

The field of view of our cameras is an angle from bottom to top. So a wide picture shows more at the sides, and a narrow one cuts them off. A panel in the middle of an editor is much narrower than a screen. If you place your lanes by what you see there, the players see something else.

A picture with the shape 16:9 shows the same part of the scene in every panel. If the panel has another shape, dark bars fill the rest. For a size such as 1920 x 1080, we also draw exactly that many pixels, and scale the result. So you see what the game costs on a real screen.

---

## Step 1: Where the Picture Is

This is only arithmetic, so it goes where the tests can reach it.

**Create `Editor/src/Core/GameScreen.h`:**

```cpp
// Editor/src/Core/GameScreen.h
// Chapter 71g: Game View — the shape and the size of the picture that the players see.

#pragma once

#include <glm.hpp>

#include <string>
#include <vector>

namespace Editor
{
	struct GameScreen
	{
		std::string Name;
		int Width = 0;              // With IsExact, in pixels. Otherwise only the shape. 0: as the panel is
		int Height = 0;
		bool IsExact = false;

		float GetRatio() const { return Width > 0 ? static_cast<float>(Width) / Height : 16.0f / 9.0f; }
	};

	const std::vector<GameScreen>& GetGameScreens();

	/** Where the picture is in its panel, and how many pixels it has. */
	struct ScreenPlace
	{
		glm::vec2 Corner = glm::vec2(0.0f);  // In the units of ImGui
		glm::vec2 Size = glm::vec2(0.0f);
		glm::ivec2 Pixels = glm::ivec2(0);
	};

	/** @param pixels How many pixels one unit of ImGui has */
	ScreenPlace PlaceScreen(const GameScreen& screen, const glm::vec2& corner, const glm::vec2& size, const glm::vec2& pixels);
}
```

**Create `Editor/src/Core/GameScreen.cpp`:**

```cpp
// Editor/src/Core/GameScreen.cpp

#include "GameScreen.h"

#include <algorithm>

namespace Editor
{
	const std::vector<GameScreen>& GetGameScreens()
	{
		static const std::vector<GameScreen> s_Screens = {
			{ "Free" },
			{ "16:9", 16, 9 },
			{ "16:10", 16, 10 },
			{ "21:9", 21, 9 },
			{ "4:3", 4, 3 },
			{ "1280 x 720", 1280, 720, true },
			{ "1920 x 1080", 1920, 1080, true },
			{ "2560 x 1440", 2560, 1440, true },
			{ "3840 x 2160", 3840, 2160, true } };
		return s_Screens;
	}

	ScreenPlace PlaceScreen(const GameScreen& screen, const glm::vec2& corner, const glm::vec2& size, const glm::vec2& pixels)
	{
		if (size.x <= 0.0f || size.y <= 0.0f) return {};
		glm::vec2 fitted = size;
		if (screen.Width > 0)
		{
			// As large as possible. There are bars at two sides
			const float ratio = screen.GetRatio();
			fitted = { std::min(size.x, size.y * ratio), std::min(size.y, size.x / ratio) };
		}

		// On whole pixels, or a picture that fits would be blurred
		const glm::ivec2 shown = glm::round(fitted * pixels);
		fitted = glm::vec2(shown) / pixels;
		const glm::vec2 place = glm::floor((corner + 0.5f * (size - fitted)) * pixels) / pixels;
		return { place, fitted, screen.IsExact ? glm::ivec2(screen.Width, screen.Height) : shown };
	}
}
```

The picture is as wide as the panel, or as high, whichever comes first. There are two units in this function: ImGui places things in units, and a fine display has two pixels for each of them. We round in pixels, because a picture that begins in the middle of a pixel is blurred.

It has to be `round()`. With 21:9 and a height of 108 pixels, the width should be 252, but the `float` is 251.99998. If we cut off the rest, one column is lost, and the picture is stretched a little.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/EditorCamera.h
     src/Core/FieldEditing.cpp
     src/Core/FieldEditing.h
+    src/Core/GameScreen.cpp
+    src/Core/GameScreen.h
     src/Core/Gizmo.cpp
     src/Core/Gizmo.h
     src/Core/HierarchyLines.cpp
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/GizmoTests.cpp
     src/PlacingTests.cpp
     src/PlayModeTests.cpp
+    src/GameScreenTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/GameScreenTests.cpp`:**

```cpp
// Tests/src/GameScreenTests.cpp
// Chapter 71g: Game View — where the picture of the game is in its panel, and how many pixels it has.

#include <doctest.h>

#include <Core/GameScreen.h>

using namespace Editor;

TEST_CASE("Without a shape, the picture fills the panel")
{
	const ScreenPlace place = PlaceScreen({ "Free" }, { 10.0f, 20.0f }, { 701.0f, 333.0f }, glm::vec2(1.0f));
	CHECK(place.Corner == glm::vec2(10.0f, 20.0f));
	CHECK(place.Size == glm::vec2(701.0f, 333.0f));
	CHECK(place.Pixels == glm::ivec2(701, 333));
}

TEST_CASE("A shape leaves bars at two sides")
{
	const GameScreen wide{ "16:9", 16, 9 };
	const ScreenPlace high = PlaceScreen(wide, { 10.0f, 20.0f }, { 640.0f, 600.0f }, glm::vec2(1.0f));
	CHECK(high.Pixels == glm::ivec2(640, 360));
	CHECK(high.Corner == glm::vec2(10.0f, 140.0f));

	const ScreenPlace broad = PlaceScreen(wide, { 10.0f, 20.0f }, { 1000.0f, 360.0f }, glm::vec2(1.0f));
	CHECK(broad.Pixels == glm::ivec2(640, 360));
	CHECK(broad.Corner == glm::vec2(190.0f, 20.0f));
}

TEST_CASE("A panel with the size of a screen shows it without a lost pixel")
{
	for (const GameScreen& screen : GetGameScreens())
	{
		if (!screen.IsExact) continue;
		const glm::vec2 size(screen.Width, screen.Height);
		for (const float pixels : { 1.0f, 2.0f })
		{
			const ScreenPlace place = PlaceScreen(screen, glm::vec2(0.0f), size / pixels, glm::vec2(pixels));
			CHECK(place.Corner == glm::vec2(0.0f));
			CHECK(place.Size == size / pixels);
			CHECK(place.Pixels == glm::ivec2(size));
		}
	}
}

TEST_CASE("An exact size keeps its pixels in a small panel")
{
	const ScreenPlace place = PlaceScreen({ "1920 x 1080", 1920, 1080, true }, glm::vec2(0.0f), { 480.0f, 400.0f }, glm::vec2(1.0f));
	CHECK(place.Pixels == glm::ivec2(1920, 1080));
	CHECK(place.Size == glm::vec2(480.0f, 270.0f));
	CHECK(place.Corner == glm::vec2(0.0f, 65.0f));
}

TEST_CASE("A fine display has more pixels than units, and the picture starts on one")
{
	const ScreenPlace place = PlaceScreen({ "4:3", 4, 3 }, { 0.0f, 0.0f }, { 400.0f, 305.5f }, glm::vec2(2.0f));
	CHECK(place.Pixels == glm::ivec2(800, 600));
	CHECK(place.Size == glm::vec2(400.0f, 300.0f));
	CHECK(place.Corner == glm::vec2(0.0f, 2.5f));
}

TEST_CASE("A panel without room has no picture")
{
	CHECK(PlaceScreen({ "Free" }, glm::vec2(0.0f), { 100.0f, 0.0f }, glm::vec2(1.0f)).Pixels == glm::ivec2(0));
	CHECK(PlaceScreen({ "16:9", 16, 9 }, glm::vec2(0.0f), { -4.0f, 50.0f }, glm::vec2(1.0f)).Pixels == glm::ivec2(0));
}
```

---

## Step 2: One Owner

First the cursor, with a wish and a decision:

**Update `VizEngine/src/VizEngine/Core/Input.h`:**

```diff

 #include "VizEngine/Core.h"
 #include "glm.hpp"
+
+#include <optional>

 struct GLFWwindow;

...
         static void SetCursorCaptured(bool captured);
         static bool IsCursorCaptured() { return s_CursorCaptured; }

+        // For an editor around the game: captured or free, whatever the game wants. None: the wish of the
+        // game counts again, also one from long ago (Chapter 71g)
+        static void OverruleCursor(std::optional<bool> captured);
+
         // Gamepad (Chapter 64)

         // A stick never rests exactly in the middle. Closer than this counts as the middle
...

     private:
         static void UpdateGamepad();
+        static void ApplyCursor();

         static GLFWwindow* s_Window;
         static bool s_CurrentKeys[512];
...
         static bool s_NewKeys[512];
         static bool s_NewMouseButtons[8];
         static bool s_CursorCaptured;
+        static bool s_WantsCursor;  // The game (Chapter 71g)
+        static std::optional<bool> s_OverruledCursor;

         static bool s_GamepadConnected;
         static bool s_GamepadButtons[15];
```

**Update `VizEngine/src/VizEngine/Core/Input.cpp`:**

```diff
     bool Input::s_NewKeys[MAX_KEYS] = { false };
     bool Input::s_NewMouseButtons[MAX_MOUSE_BUTTONS] = { false };
     bool Input::s_CursorCaptured = false;
+    bool Input::s_WantsCursor = false;
+    std::optional<bool> Input::s_OverruledCursor;
     bool Input::s_GamepadConnected = false;
     bool Input::s_GamepadButtons[15] = { false };
     float Input::s_GamepadAxes[6] = { 0.0f };
...

     void Input::SetCursorCaptured(bool captured)
     {
+        s_WantsCursor = captured;
+        ApplyCursor();
+    }
+
+    // Chapter 71g
+    void Input::OverruleCursor(std::optional<bool> captured)
+    {
+        s_OverruledCursor = captured;
+        ApplyCursor();
+    }
+
+    void Input::ApplyCursor()
+    {
+        const bool captured = s_OverruledCursor.value_or(s_WantsCursor);
         if (captured == s_CursorCaptured) return;
         s_CursorCaptured = captured;
         glfwSetInputMode(s_Window, GLFW_CURSOR, captured ? GLFW_CURSOR_DISABLED : GLFW_CURSOR_NORMAL);
```

`SetCursorCaptured()` looks the same for the game as before. `std::optional<bool>` has the three answers that we need: captured, free, and "I have no opinion".

`UIManager` stands between ImGui and the game. It learns where the game is, and what it may have:

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff

 #pragma once

+#include <optional>
 #include <string>
 #include "VizEngine/Core.h"

...
 {
 	// Forward declaration for event handling
 	class Event;
+
+	/** Where the picture of the game is, in the units of ImGui. Without a size, nobody sees it (Chapter 71g). */
+	struct GameArea
+	{
+		float X = 0.0f;
+		float Y = 0.0f;
+		float Width = 0.0f;
+		float Height = 0.0f;
+		bool HasKeyboard = false;
+		bool HasMouse = false;
+	};

 	/**
 	 * Manages ImGui integration with the engine.
...
 		// Event handling - marks events as Handled if ImGui wants them
 		void OnEvent(Event& e);

-		// For code that polls Input: true while ImGui uses the keyboard or the mouse
+		// For code that polls Input: true while ImGui uses the keyboard or the mouse.
+		// Inside of an editor, the game area says it (Chapter 71g)
 		bool WantsKeyboard() const;
 		bool WantsMouse() const;
+
+		/** For an editor. None: the game has the whole window. */
+		void SetGameArea(const std::optional<GameArea>& area) { m_GameArea = area; }

 		// Frame lifecycle
 		void BeginFrame();
...
 		// Chapter 50
 		// Place and size of the next window at its first start. After that, the .imgui.ini file remembers them
 		void SetNextWindowPlace(float x, float y, float width, float height);
-		// Text over the scene, in the top right corner. Ignores the mouse. Close it with EndWindow()
+		// Text over the picture of the game, in the top right corner. Ignores the mouse. Close it with EndWindow()
 		void StartOverlay(const std::string& windowName);
 		// A collapsible part of a window. Call EndSection() only if this returns true.
 		// Widgets in different sections may have the same label
...
 	private:
 		void Init(GLFWwindow* window);
 		void Shutdown();
+		std::string GetWindowName(const std::string& name) const;  // Chapter 71g

 		std::string m_IniFile;  // ImGui keeps only a pointer to it (Chapter 55)
+		std::optional<GameArea> m_GameArea;  // Chapter 71g
 	};
 }
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 #include <utility>
 #include <GLFW/glfw3.h>
 #include "imgui.h"
+#include "imgui_internal.h"  // The order of windows (Chapter 71g)
 #include "misc/cpp/imgui_stdlib.h"
 #include "imgui_impl_glfw.h"
 #include "imgui_impl_opengl3.h"
...

 	void UIManager::OnEvent(Event& e)
 	{
-		ImGuiIO& io = ImGui::GetIO();
-
 		// If ImGui wants keyboard, consume keyboard events
-		if (io.WantCaptureKeyboard && e.IsInCategory(EventCategoryKeyboard))
+		if (WantsKeyboard() && e.IsInCategory(EventCategoryKeyboard))
 		{
 			e.Handled = true;
 		}

 		// If ImGui wants mouse, consume mouse events
-		if (io.WantCaptureMouse && e.IsInCategory(EventCategoryMouse))
+		if (WantsMouse() && e.IsInCategory(EventCategoryMouse))
 		{
 			e.Handled = true;
 		}
...

 	bool UIManager::WantsKeyboard() const
 	{
-		return ImGui::GetIO().WantCaptureKeyboard;
+		return m_GameArea ? !m_GameArea->HasKeyboard : ImGui::GetIO().WantCaptureKeyboard;
 	}

 	bool UIManager::WantsMouse() const
 	{
-		return ImGui::GetIO().WantCaptureMouse;
+		return m_GameArea ? !m_GameArea->HasMouse : ImGui::GetIO().WantCaptureMouse;
 	}

 	void UIManager::BeginFrame()
...
 		ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
 	}

+	// A game can have a window "Console", and so can the editor around it. For ImGui, they would be the same one (Chapter 71g)
+	std::string UIManager::GetWindowName(const std::string& name) const
+	{
+		return m_GameArea ? name + "###Of the game: " + name : name;
+	}
+
 	void UIManager::StartWindow(const std::string& windowName)
 	{
-		ImGui::Begin(windowName.c_str());
+		ImGui::Begin(GetWindowName(windowName).c_str());
 	}

 	void UIManager::StartFixedWindow(const std::string& windowName, float width, float height)
 	{
 		ImGui::SetNextWindowSize(ImVec2(width, height), ImGuiCond_FirstUseEver);
-		ImGui::Begin(windowName.c_str(), nullptr, ImGuiWindowFlags_NoResize);
+		ImGui::Begin(GetWindowName(windowName).c_str(), nullptr, ImGuiWindowFlags_NoResize);
 	}

 	void UIManager::EndWindow()
...
 	void UIManager::StartOverlay(const std::string& windowName)
 	{
 		// The last argument says which point of the window is at this position: its top right corner
-		const float right = ImGui::GetIO().DisplaySize.x;
-		ImGui::SetNextWindowPos(ImVec2(right - 10.0f, 10.0f), ImGuiCond_Always, ImVec2(1.0f, 0.0f));
+		// An area without a size puts it to the left of the window, where nobody sees it (Chapter 71g)
+		const GameArea area = m_GameArea.value_or(GameArea{ 0.0f, 0.0f, ImGui::GetIO().DisplaySize.x, 0.0f });
+		ImGui::SetNextWindowPos(ImVec2(area.X + area.Width - 10.0f, area.Y + 10.0f), ImGuiCond_Always, ImVec2(1.0f, 0.0f));
 		ImGui::SetNextWindowBgAlpha(0.6f);
-		ImGui::Begin(windowName.c_str(), nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs
-			| ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings);
+		ImGui::Begin(GetWindowName(windowName).c_str(), nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs
+			| ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings);
+		// The click that gives the input to the game also brings its panel to the front of this text (Chapter 71g)
+		if (m_GameArea && m_GameArea->HasKeyboard)
+			ImGui::BringWindowToDisplayFront(ImGui::GetCurrentWindow());
 	}

 	bool UIManager::StartSection(const char* label, bool openAtFirst)
```

The player and the Sandbox never call `SetGameArea()`. For them, nothing changes.

**`WantsKeyboard()` and `WantsMouse()`** are what `InputActions` asks since **Chapter 64**. With an area, they no longer ask ImGui. This is necessary: our dock space covers the whole window, so ImGui wants the mouse everywhere, and a game would never get a click.

**`StartOverlay()`** counts from the corner of the area. An area without a size is at the left edge of the window, so its text ends up outside, and nobody sees it. That is right when the panel is closed or behind another tab. The last lines bring the text to the front. If the Game panel floats over the others, the click that starts the game also raises the panel, and it would cover the text.

**`GetWindowName()`** solves a problem that is hard to find. For ImGui, two windows with the same name are the same window. DuckDuckRun calls its text "Game", and so do we call our panel. Without this function, the text of the game appears inside of our panel, before the panel has begun. Everything after `###` is the ID of a window, and the part before it is what you read. So the game keeps its names, and gets IDs of its own.

---

## Step 3: The Panel

An icon, and a place in the layout:

**Update `Editor/src/Icons.h`:**

```diff
 	inline constexpr const char* Magnet = "\xEF\x81\xB6";      // f076 magnet
 	inline constexpr const char* Menu = "\xEF\x85\x82";        // f142 ellipsis-vertical
 	inline constexpr const char* Move = "\xEF\x82\xB2";        // f0b2 up-down-left-right
+	inline constexpr const char* Numbers = "\xEF\x82\x80";     // f080 chart-bar
 	inline constexpr const char* Options = "\xEF\x87\x9E";     // f1de sliders
 	inline constexpr const char* Play = "\xEF\x81\x8B";        // f04b play
 	inline constexpr const char* Remove = "\xEF\x80\x8D";      // f00d xmark
```

**Update `Editor/src/Core/Layout.h`:**

```diff
 		bool Inspector = true;  // Chapter 70
 		bool History = true;    // Chapter 70e
 		bool Statistics = false;  // Chapter 71c
+		bool Game = true;         // Chapter 71g
 	};

 	struct Layout
```

**Update `Editor/src/Core/Layout.cpp`:**

```diff
 			.Field("Hierarchy", &OpenPanels::Hierarchy)
 			.Field("Inspector", &OpenPanels::Inspector)
 			.Field("History", &OpenPanels::History)
-			.Field("Statistics", &OpenPanels::Statistics);
+			.Field("Statistics", &OpenPanels::Statistics)
+			.Field("Game", &OpenPanels::Game);
 	}

 	static void DescribeLayout(VizEngine::FieldFile& file, Layout& layout)
...
 	bool ReadLayout(const std::filesystem::path& file, Layout& layout)
 	{
 		Layout read;
-		read.Open = { false, false, false, false, false, false };
+		read.Open = { false, false, false, false, false, false, false };
 		VizEngine::FieldFile fields(file);
 		DescribeLayout(fields, read);
 		if (!fields.Read() || read.Places.empty()) return false;
```

**Update `Tests/src/ThemeTests.cpp`:**

```diff
 	REQUIRE(ReadLayout(file, layout));
 	CHECK_FALSE(layout.Open.Viewport);
 	CHECK(layout.Open.Console);
+	CHECK_FALSE(layout.Open.Game);  // Chapter 71g

 	test.Write("a.layout.json", R"({ "Panels": { "Viewport": true } })");
 	CHECK_FALSE(ReadLayout(file, layout));
```

A panel that fills the window is the same picture in another window:

**Create `Editor/src/Panels/PanelWindow.h`:**

```cpp
// Editor/src/Panels/PanelWindow.h
// Chapter 71g: Game View — a panel that can fill the whole window.

#pragma once

#include <imgui.h>

#include <string>

namespace Editor
{
	/** A panel that fills the window is another window for ImGui, so the one in the layout keeps its place. */
	inline std::string GetWindowName(const char* name, bool isWhole)
	{
		return isWhole ? std::string(name) + "###Whole " + name : name;
	}

	/** As ImGui::Begin(). */
	inline bool BeginPanel(const char* name, bool& isOpen, bool isWhole, ImGuiWindowFlags flags)
	{
		if (!isWhole) return ImGui::Begin(name, &isOpen, flags);
		const ImGuiViewport* window = ImGui::GetMainViewport();
		ImGui::SetNextWindowPos(window->WorkPos);
		ImGui::SetNextWindowSize(window->WorkSize);
		return ImGui::Begin(GetWindowName(name, true).c_str(), nullptr, flags | ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove
			| ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoDocking | ImGuiWindowFlags_NoBringToFrontOnFocus);
	}
}
```

We do not take the panel out of its place. For ImGui, "Viewport" and "Viewport###Whole Viewport" are two windows, and the first one keeps its tab in the layout. `NoSavedSettings` makes ImGui forget the second one.

Both panels show numbers over their picture. The lines that every view has become functions of their own:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		bool ShowObjects = true;
 		bool ShowSelection = true;
 	};
+
+	/** The lines of the overlay that every view has, and a dark ground for them (Chapter 71g). */
+	std::string DescribePicture(const VizEngine::RenderView& view, const ViewportOptions& lines);
+	void DrawPictureText(std::string text, const ImVec2& place);

 	// Chapter 71
 	struct SelectingOptions
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		std::string text;
 		if (Options.ShowOverlay)
 		{
-			const float rate = ImGui::GetIO().Framerate;
 			const glm::vec3& camera = m_Camera.Place.Position;
-			if (Options.ShowFrameTime) text += fmt::format("Frame {:.1f} ms, {:.0f} per second\n", 1000.0f / rate, rate);
-			if (Options.ShowGPUTime) text += fmt::format("GPU {:.2f} ms\n", m_View->Timer.GetTotalMilliseconds());
-			if (Options.ShowSize) text += fmt::format("Picture {} x {}\n", m_View->Width, m_View->Height);
+			text = DescribePicture(*m_View, Options);  // Chapter 71g
 			if (Options.ShowCamera) text += fmt::format("Camera {:.1f}, {:.1f}, {:.1f}\n", camera.x, camera.y, camera.z);
-			// Chapter 71c
-			if (Options.ShowDrawn) text += fmt::format("{} draw calls, {} triangles\n", FormatCount(m_View->Drawn.Calls), FormatCount(m_View->Drawn.Triangles));
-			if (Options.ShowObjects) text += fmt::format("{} of {} objects\n", FormatCount(m_View->VisibleObjects.size()), FormatCount(Engine::Get().GetSceneRenderer().GetObjectCount()));
 			if (Options.ShowSelection && !m_View->Selected.empty())
 				text += fmt::format("{} selected, {} triangles\n", m_View->Selected.size(), FormatCount(CountTriangles(scene, m_View->Selected)));
 		}
 		if (m_IsFlying)
 			text += fmt::format("{:.1f} m/s\n", m_Camera.GetSpeed());
+		DrawPictureText(text, place);
+	}
+
+	// Chapter 71g
+	std::string DescribePicture(const VizEngine::RenderView& view, const ViewportOptions& lines)
+	{
+		std::string text;
+		const float rate = ImGui::GetIO().Framerate;
+		if (lines.ShowFrameTime) text += fmt::format("Frame {:.1f} ms, {:.0f} per second\n", 1000.0f / rate, rate);
+		if (lines.ShowGPUTime) text += fmt::format("GPU {:.2f} ms\n", view.Timer.GetTotalMilliseconds());
+		if (lines.ShowSize) text += fmt::format("Picture {} x {}\n", view.Width, view.Height);
+		// Chapter 71c
+		if (lines.ShowDrawn) text += fmt::format("{} draw calls, {} triangles\n", FormatCount(view.Drawn.Calls), FormatCount(view.Drawn.Triangles));
+		if (lines.ShowObjects) text += fmt::format("{} of {} objects\n", FormatCount(view.VisibleObjects.size()), FormatCount(Engine::Get().GetSceneRenderer().GetObjectCount()));
+		return text;
+	}
+
+	void DrawPictureText(std::string text, const ImVec2& place)
+	{
 		if (text.empty()) return;
 		text.pop_back();  // The last end of a line

```

And the panel itself:

**Create `Editor/src/Panels/GamePanel.h`:**

```cpp
// Editor/src/Panels/GamePanel.h
// Chapter 71g: Game View — the picture of the game's own camera, and the place where the game gets its input.

#pragma once

#include "Core/GameScreen.h"

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Scene.h>
#include <VizEngine/GUI/UIManager.h>
#include <VizEngine/Renderer/RenderView.h>

#include <functional>
#include <optional>
#include <string>

namespace Editor
{
	struct ViewportOptions;

	struct GameViewOptions
	{
		enum StartChoice { ShowGame, Stay };
		int AtStart = ShowGame;
		int Screen = 0;             // In GetGameScreens()
		bool ShowNumbers = false;
		bool WholeAtStart = false;
	};

	class GamePanel
	{
	public:
		GameViewOptions Options;
		std::optional<glm::vec3> FrameColor;  // While the game plays

		static constexpr const char* Name = "Game";

		void Create();

		/** After Scene::UpdateWorldTransforms(). */
		void Update(const VizEngine::Scene& scene);

		/**
		 * @param isPlaying Otherwise nobody needs the input
		 * @param isWhole It fills the window
		 * @param freeKeys The keys of the command that gives the input back
		 * @param numbers Which numbers the overlay has. The same as in the viewport
		 */
		void Draw(bool& isOpen, bool isPlaying, bool isWhole, const std::string& freeKeys, const ViewportOptions& numbers);

		// The game has it since the start or a click on the picture, until another panel or ReleaseInput() takes it
		void TakeInput() { m_WantsFocus = m_IsTaken = true; }
		void ReleaseInput() { m_WantsFocus = m_IsTaken = false; }
		bool HasInput() const { return m_IsTaken && m_IsPlaying; }

		bool IsVisible() const { return m_IsVisible; }

		/** For UIManager. */
		VizEngine::GameArea GetArea() const;

		const GameScreen& GetScreen() const;
		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		void DrawTools(const std::string& freeKeys);

		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
		ScreenPlace m_Place;
		bool m_IsVisible = false;
		bool m_HasCamera = false;
		bool m_IsPlaying = false;
		bool m_IsTaken = false;     // Stays while the game is held
		bool m_WantsFocus = false;  // In the next frame
		bool m_HasMouse = false;    // On the picture, or pressed there
	};
}
```

**Create `Editor/src/Panels/GamePanel.cpp`:**

```cpp
// Editor/src/Panels/GamePanel.cpp

#define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
#include "GamePanel.h"
#include "Commands.h"
#include "Icons.h"
#include "PanelWindow.h"
#include "ViewportPanel.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Input.h>
#include <VizEngine/Engine.h>
#include <VizEngine/OpenGL/Texture.h>

#include <imgui.h>
#include <imgui_internal.h>  // Items without keyboard

#include <algorithm>

namespace Editor
{
	using VizEngine::Engine;

	void GamePanel::Create()
	{
		m_View = &Engine::Get().AddView(Name, 0, 0);  // Draw() knows the size
	}

	void GamePanel::Update(const VizEngine::Scene& scene)
	{
		const entt::entity camera = scene.GetActiveCamera();
		m_HasCamera = scene.GetRegistry().valid(camera) && scene.GetRegistry().all_of<VizEngine::WorldTransform, VizEngine::CameraLens>(camera);
		if (m_IsVisible && m_HasCamera)
			m_View->ActiveCamera = scene.GetCamera(camera, static_cast<float>(m_View->Width) / m_View->Height);
	}

	const GameScreen& GamePanel::GetScreen() const
	{
		const std::vector<GameScreen>& screens = GetGameScreens();
		return screens[std::clamp(Options.Screen, 0, static_cast<int>(screens.size()) - 1)];
	}

	VizEngine::GameArea GamePanel::GetArea() const
	{
		if (!m_IsVisible) return {};  // Without a size, so nobody sees the text of the game
		// A captured cursor has no place, and belongs to the game wherever it was
		const bool hasMouse = HasInput() && (m_HasMouse || VizEngine::Input::IsCursorCaptured());
		return { m_Place.Corner.x, m_Place.Corner.y, m_Place.Size.x, m_Place.Size.y, HasInput(), hasMouse };
	}

	void GamePanel::Draw(bool& isOpen, bool isPlaying, bool isWhole, const std::string& freeKeys, const ViewportOptions& numbers)
	{
		m_IsPlaying = isPlaying;
		m_IsVisible = m_HasMouse = false;
		if (!isOpen)
		{
			m_IsTaken = false;
			return;
		}

		if (m_WantsFocus)
			ImGui::SetNextWindowFocus();  // Also brings its tab to the front
		ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0.0f, 0.0f));
		const bool isShown = BeginPanel(Name, isOpen, isWhole, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
		ImGui::PopStyleVar();
		if (!m_WantsFocus && !ImGui::IsWindowFocused(ImGuiFocusedFlags_RootAndChildWindows))
		{
			// For ImGui, a captured cursor is nowhere, so a shot is a click next to all panels
			if (HasInput() && VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal())
				ImGui::SetWindowFocus();
			else
				m_IsTaken = false;
		}
		m_WantsFocus = false;
		if (isShown)
		{
			DrawTools(freeKeys);
			const ImVec2 corner = ImGui::GetCursorScreenPos();
			const ImVec2 size = ImGui::GetContentRegionAvail();
			const ImVec2 pixels = ImGui::GetIO().DisplayFramebufferScale;
			m_Place = PlaceScreen(GetScreen(), { corner.x, corner.y }, { size.x, size.y }, { pixels.x, pixels.y });
			m_View->Width = m_Place.Pixels.x;
			m_View->Height = m_Place.Pixels.y;
			m_IsVisible = m_View->Width > 0 && m_View->Height > 0;

			ImDrawList* list = ImGui::GetWindowDrawList();
			list->AddRectFilled(corner, corner + size, IM_COL32(10, 10, 10, 255));  // The bars
			if (m_IsVisible)
			{
				const ImVec2 place(m_Place.Corner.x, m_Place.Corner.y), end = place + ImVec2(m_Place.Size.x, m_Place.Size.y);
				ImGui::SetCursorScreenPos(place);
				if (m_HasCamera && m_View->Picture)
					Engine::Get().GetUIManager().Image(reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), m_Place.Size.x, m_Place.Size.y);
				else if (!m_HasCamera)
					list->AddText(place + ImGui::GetStyle().FramePadding, ImGui::GetColorU32(ImGuiCol_TextDisabled), "The scene has no camera");

				// All buttons, because a game can need each of them. The press that gives the input to the game is not
				// for the game itself: InputActions blocks it until it is released (Chapter 64)
				ImGui::SetCursorScreenPos(place);
				ImGui::PushItemFlag(ImGuiItemFlags_NoNav, true);
				ImGui::InvisibleButton("Picture", end - place, ImGuiButtonFlags_MouseButtonLeft | ImGuiButtonFlags_MouseButtonRight | ImGuiButtonFlags_MouseButtonMiddle);
				ImGui::PopItemFlag();
				if (ImGui::IsItemActivated())
					m_IsTaken = true;
				m_HasMouse = ImGui::IsItemHovered() || ImGui::IsItemActive();

				if (Options.ShowNumbers)
					DrawPictureText(DescribePicture(*m_View, numbers), place);
				if (FrameColor)
					list->AddRect(place, end, ImGui::ColorConvertFloat4ToU32(ImVec4(FrameColor->r, FrameColor->g, FrameColor->b, HasInput() ? 1.0f : 0.35f)),
						0.0f, ImDrawFlags_None, 0.2f * ImGui::GetFontSize());
			}
		}
		ImGui::End();
	}

	void GamePanel::DrawTools(const std::string& freeKeys)
	{
		const ImVec2 padding = 0.5f * ImGui::GetStyle().FramePadding;
		ImGui::SetCursorPos(ImGui::GetCursorPos() + padding);
		ImGui::PushStyleVarY(ImGuiStyleVar_ItemSpacing, padding.y);

		ImGui::SetNextItemWidth(8.0f * ImGui::GetFontSize());
		const std::vector<GameScreen>& screens = GetGameScreens();
		if (ImGui::BeginCombo("##Screen", GetScreen().Name.c_str(), ImGuiComboFlags_HeightLargest))
		{
			for (int i = 0; i < static_cast<int>(screens.size()); i++)
			{
				if (ImGui::Selectable(screens[i].Name.c_str(), i == Options.Screen))
					Options.Screen = i;
			}
			ImGui::EndCombo();
		}
		ImGui::SetItemTooltip("Shape or size of the screen");
		ImGui::SameLine();
		ImGui::PushStyleColor(ImGuiCol_Button, Options.ShowNumbers ? ImGui::GetStyleColorVec4(ImGuiCol_ButtonActive) : ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
		if (ImGui::Button(Icons::Numbers))
			Options.ShowNumbers = !Options.ShowNumbers;
		ImGui::PopStyleColor();
		ImGui::SetItemTooltip("Numbers over the picture. The options of the viewport say which");

		if (m_IsPlaying)
		{
			ImGui::SameLine();
			ImGui::AlignTextToFramePadding();
			if (HasInput())
				ImGui::TextDisabled("%s", ("The game has keys and mouse. Back to the editor: " + freeKeys).c_str());
			else
				ImGui::TextDisabled("Click on the picture to play");
		}
		ImGui::PopStyleVar();
	}

	void GamePanel::DescribeOptions(VizEngine::FieldFile& file)
	{
		std::vector<std::string> names;
		for (const GameScreen& screen : GetGameScreens())
			names.push_back(screen.Name);
		file.AddGroup("Game View", Options)
			.Choice("At the Start", &GameViewOptions::AtStart, { "Show the Game", "Stay" }).Help("Which panel is in front after Play. The game gets keys and mouse only in its own panel")
			.Choice("Screen", &GameViewOptions::Screen, names).Help("Shape or size of the picture. A size is drawn with all its pixels, and then scaled to the panel")
			.Field("Numbers", &GameViewOptions::ShowNumbers).Help("Over the picture. The options of the viewport say which")
			.Field("Whole Window at the Start", &GameViewOptions::WholeAtStart).Help("Until the game stops");
	}
}
```

**`Update()`** gives the view the active camera of the scene. `Engine::DrawScene()` does the same for the window of the player. The view has no grid, no icons and nothing selected, because all of these belong to the view of the viewport (**Chapter 71b**). What you hide in the editor is visible here (**Chapter 71c**), as for the players.

**A hidden tab costs nothing.** `ImGui::Begin()` returns `false` for it. Then `Update()` gives the view no camera, and the engine draws only views that have one.

**`m_WantsFocus`** is there because of the tabs. `SetNextWindowFocus()` brings a tab to the front, but the panel is seen as focused only afterwards. In the frame between, we must not conclude that the user has gone to another panel.

**The captured cursor** has a trap. While it is captured, ImGui gets no mouse (**Chapter 67b**). So for ImGui the cursor is nowhere, and a click is a click next to all panels, which takes the focus away. In a game with a weapon, the first shot would end the game's input. We take the focus back in this case.

**The click that starts the input** does not shoot. `InputActions` has blocked the button while the editor had the mouse, and it stays blocked until you let go (**Chapter 64**).

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Panels/FieldWidgets.h
     src/Panels/FilePlace.cpp
     src/Panels/FilePlace.h
+    src/Panels/GamePanel.cpp
+    src/Panels/GamePanel.h
     src/Panels/HierarchyPanel.cpp
     src/Panels/HierarchyPanel.h
     src/Panels/HistoryPanel.cpp
     src/Panels/HistoryPanel.h
     src/Panels/InspectorPanel.cpp
     src/Panels/InspectorPanel.h
+    src/Panels/PanelWindow.h
     src/Panels/Picker.cpp
     src/Panels/Picker.h
     src/Panels/StatisticsPanel.cpp
```

---

## Step 4: Everything Together

Commands get a mark:

**Update `Editor/src/Commands.h`:**

```diff
 		bool Repeats = false;             // While the keys are held. Never while the user holds something else

 		std::function<std::string()> Icon = {};  // For the toolbar (Chapter 71d)
+		bool WhileGameHasInput = false;   // All other keys belong to the game then (Chapter 71g)
 	};

 	/** The keys for a text such as "Ctrl+Shift+S", or 0 if it makes no sense (Chapter 67c). */
...
 	/** The commands of one menu that have an icon, as buttons in a row (Chapter 71d). */
 	void DrawToolbar(const std::vector<Command>& commands, const std::string& menu);

-	/** Run the commands whose keys were pressed, whichever panel has the focus. */
-	void RunShortcuts(const std::vector<Command>& commands);
+	/**
+	 * Run the commands whose keys were pressed, whichever panel has the focus.
+	 * @param gameHasInput Only those with WhileGameHasInput (Chapter 71g)
+	 */
+	void RunShortcuts(const std::vector<Command>& commands, bool gameHasInput);
 }
```

**Update `Editor/src/Commands.cpp`:**

```diff
 		}
 	}

-	void RunShortcuts(const std::vector<Command>& commands)
+	void RunShortcuts(const std::vector<Command>& commands, bool gameHasInput)
 	{
 		for (const Command& command : commands)
 		{
+			if (gameHasInput && !command.WhileGameHasInput) continue;  // Chapter 71g
 			const ImGuiKeyChord keys = ToKeys(command.Keys);
 			// In a text field, Delete belongs to the text. ImGui knows that only for keys that write something (Chapter 69b)
 			if (!(keys & ImGuiMod_Mask_) && ImGui::GetIO().WantTextInput) continue;
```

The viewport can fill the window. It also stops deciding about the cursor. It only says when it needs it:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		void AddHelpers(const VizEngine::Scene& scene, const Visibility& visibility, const Theme& theme);

 		/** The panel itself. It also notes how large the next picture has to be. */
-		void Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility,
+		void Draw(bool& isOpen, bool isWhole, VizEngine::Scene& scene, Selection& selection, Visibility& visibility,
 			const std::vector<Command>& commands, const Theme& theme);

 		/** nullptr if nobody sees it (Chapter 71c). */
...
 		void SavePlace();  // Of the camera, in the scene that is open
 		void GoToSceneCamera(VizEngine::Scene& scene);
 		bool IsMoving() const { return m_Camera.IsMoving() || m_View->IsWaiting(); }
+		bool NeedsCursor() const { return m_IsFlying || m_IsShifting || m_IsOrbiting; }  // Chapter 71g
+		bool IsVisible() const { return m_IsVisible; }

 		// Chapter 67e
 		const CameraPlace& GetCameraPlace() const { return m_Camera.Place; }
...
 		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
 		EditorCamera m_Camera;
 		std::string m_ScenePath;
+		bool m_IsWhole = false;  // Chapter 71g

 		bool m_IsVisible = false;  // Not closed, and not behind another tab
 		bool m_IsHovered = false;
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 #include "Core/Surfaces.h"
 #include "HierarchyPanel.h"
 #include "Icons.h"
+#include "PanelWindow.h"

 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Input.h>
...
 		if (canBegin && !m_IsShifting && !m_IsOrbiting && !io.KeyCtrl && ImGui::IsMouseClicked(ImGuiMouseButton_Right))
 		{
 			m_IsFlying = true;
-			ImGui::SetWindowFocus(Name);  // Or a text field would get the keys too
+			ImGui::SetWindowFocus(GetWindowName(Name, m_IsWhole).c_str());  // Or a text field would get the keys too
 		}
 		if (canBegin && !m_IsFlying && !m_IsOrbiting && ImGui::IsMouseClicked(ImGuiMouseButton_Middle))
 			m_IsShifting = true;
...
 		m_IsFlying = m_IsFlying && ImGui::IsMouseDown(ImGuiMouseButton_Right);
 		m_IsShifting = m_IsShifting && ImGui::IsMouseDown(ImGuiMouseButton_Middle);
 		m_IsOrbiting = m_IsOrbiting && ImGui::IsMouseDown(ImGuiMouseButton_Left);
-		Input::SetCursorCaptured(m_IsFlying || m_IsShifting || m_IsOrbiting);

 		CameraInput input;
 		input.Flying = m_IsFlying;
...
 		ImGui::EndPopup();
 	}

-	void ViewportPanel::Draw(bool& isOpen, VizEngine::Scene& scene, Selection& selection, Visibility& visibility,
+	void ViewportPanel::Draw(bool& isOpen, bool isWhole, VizEngine::Scene& scene, Selection& selection, Visibility& visibility,
 		const std::vector<Command>& commands, const Theme& theme)
 	{
 		m_IsVisible = m_IsHovered = false;
+		m_IsWhole = isWhole;  // Chapter 71g
 		if (!isOpen) return;

 		// The picture goes up to the edge
 		ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0.0f, 0.0f));
-		const bool isShown = ImGui::Begin(Name, &isOpen, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
+		const bool isShown = BeginPanel(Name, isOpen, isWhole, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
 		ImGui::PopStyleVar();  // Not for popups and help
 		if (isShown)
 		{
```

And the application:

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "EntityCommands.h"
 #include "Layouts.h"
 #include "Panels/ConsolePanel.h"
+#include "Panels/GamePanel.h"
 #include "Panels/HierarchyPanel.h"
 #include "Panels/HistoryPanel.h"
 #include "Panels/InspectorPanel.h"
...
 #include <VizEngine/Engine.h>

 #include <memory>
+#include <optional>
+#include <string>
 #include <vector>

 namespace Editor
...
 		void OnPlayEnd(VizEngine::Scene& scene);
 		void DrawPlayBar();
 		glm::vec3 GetPlayColor() const;
+
+		// Chapter 71g
+		void ShowPanelsForGame();
+		void ReturnFromGame();
+		void UpdateInput();
+		void ToggleWhole();
+		std::string GetKeys(const std::string& command) const;

 		void LoadPreferences();
 		void ApplyRendering();
...
 		bool m_IsDrawing = false;    // In OnImGuiRender()
 		bool m_WantsQuit = false;    // The user, and not the game

+		// Chapter 71g
+		GamePanel m_Game;
+		std::string m_Whole;         // Name of the panel that fills the window. Empty: none
+		struct PanelsBefore
+		{
+			bool HasGame = false;
+			bool ShowsViewport = false;
+			std::string Whole;
+		};
+		std::optional<PanelsBefore> m_PanelsBefore;  // While the game plays
+		bool m_IsPlayOver = false;                   // The panels go back in the next frame
+
 		HierarchyPanel m_Hierarchy;  // Chapter 69
 		EntityCommands m_Entities{ m_Selection, m_Visibility, m_Hierarchy, m_Viewport, m_SceneFiles.GetHistory(), [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); } };  // Chapter 69b
 		InspectorPanel m_Inspector{ [this](entt::entity entity) { SelectEntity(entity); },  // Chapter 70
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 namespace Editor
 {
 	using VizEngine::Engine;
+	using VizEngine::Input;

 	void EditorApp::OnCreate()
 	{
...
 		{
 			m_Visibility.Update(scene);  // Chapter 71c
 			m_Viewport.AddHelpers(scene, m_Visibility, m_Appearance.GetTheme());  // Chapter 71b
+			m_Game.Update(scene);  // Chapter 71g
 		}, VizEngine::RunWhenStopped);

 		m_Viewport.Create(m_Entities.Options, [this](const std::string& fault) { m_SceneFiles.ShowMessage(fault); });
+		m_Game.Create();  // Chapter 71g
 		m_Appearance.LoadFonts();
 		AddCommands();
 		LoadPreferences();
...
 	{
 		m_Layouts.ApplyNext(m_Open);
 		m_Appearance.ApplyStyle();
+		UpdateInput();  // Chapter 71g
 	}

 	void EditorApp::AddCommands()
...
 		addSwitch("Window", HierarchyPanel::Name, "", m_Open.Hierarchy);
 		addSwitch("Window", InspectorPanel::Name, "", m_Open.Inspector);
 		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
+		addSwitch("Window", GamePanel::Name, "", m_Open.Game);  // Chapter 71g
 		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
 		addSwitch("Window", HistoryPanel::Name, "", m_Open.History);
 		addSwitch("Window", StatisticsPanel::Name, "", m_Open.Statistics);  // Chapter 71c
+		// Chapter 71g
+		m_Commands.push_back({ "Window", "Whole Window", "F11", [this] { ToggleWhole(); }, [this] { return !m_Whole.empty(); }, [this] { return !m_Whole.empty() || m_Viewport.IsVisible() || m_Game.IsVisible(); } });
+		m_Commands.back().WhileGameHasInput = true;
 		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
 	}

...
 			m_Commands.push_back({ "Game", name, keys, std::move(run), std::move(isOn), std::move(isPossible) });
 			if (icon)
 				m_Commands.back().Icon = [icon] { return icon; };
+			m_Commands.back().WhileGameHasInput = true;  // Chapter 71g
 		};
 		add("Play", "F5", Icons::Play, [this] { Play(); }, isEditing);
 		add("Play the First Scene", "Shift+F5", nullptr, [this] { Play(VizEngine::Paths::GetStartScene()); },
...
 		add("Stop", "F8", Icons::Stop, [this] { m_Play.Stop(); }, [this] { return m_Play.IsActive(); });
 		add("Keep Changes", "K", Icons::Keep, [this] { m_Play.Keep(m_Selection.GetEntities(Engine::Get().GetSceneRuntime().GetScene())); },
 			[this] { return m_Play.IsActive() && m_Selection.GetCount() > 0; });
+		m_Commands.back().WhileGameHasInput = false;  // K is a key of games
 		m_Commands.back().Label = [this] { return m_Play.GetKeptCount() > 0 ? fmt::format("Keep Changes ({} kept)", m_Play.GetKeptCount()) : std::string("Keep Changes"); };
+		add("Free the Mouse", "Shift+F1", nullptr, [this] { m_Game.ReleaseInput(); }, [this] { return m_Game.HasInput(); });  // Chapter 71g
+	}
+
+	// ----- The panel of the game (Chapter 71g) -----
+
+	void EditorApp::ShowPanelsForGame()
+	{
+		m_IsPlayOver = false;
+		if (!m_PanelsBefore)  // Otherwise a new build of the game starts it again
+			m_PanelsBefore = { m_Open.Game, m_Viewport.IsVisible(), m_Whole };
+		if (m_Game.Options.AtStart == GameViewOptions::Stay) return;
+		m_Open.Game = true;
+		m_Game.TakeInput();
+		if (m_Game.Options.WholeAtStart || !m_Whole.empty())
+			m_Whole = GamePanel::Name;
+	}
+
+	void EditorApp::ReturnFromGame()
+	{
+		if (!std::exchange(m_IsPlayOver, false) || !m_PanelsBefore) return;
+		const PanelsBefore before = *std::exchange(m_PanelsBefore, std::nullopt);
+		m_Whole = before.Whole;
+		m_Open.Game = m_Open.Game && before.HasGame;
+		if (before.ShowsViewport && !m_Viewport.IsVisible())
+			ImGui::SetWindowFocus(ViewportPanel::Name);
+	}
+
+	// Before the frame of ImGui and the input of the game
+	void EditorApp::UpdateInput()
+	{
+		const bool gameHasInput = m_Game.HasInput();
+		Engine::Get().GetUIManager().SetGameArea(m_Game.GetArea());
+
+		// Otherwise the arrow keys would also walk through the buttons of the panel, and Alt would open the menu
+		ImGuiConfigFlags& flags = ImGui::GetIO().ConfigFlags;
+		flags = gameHasInput ? flags & ~ImGuiConfigFlags_NavEnableKeyboard : flags | ImGuiConfigFlags_NavEnableKeyboard;
+	}
+
+	void EditorApp::ToggleWhole()
+	{
+		if (!m_Whole.empty())
+			m_Whole.clear();
+		else if (m_Game.HasInput() || !m_Viewport.IsVisible())
+			m_Whole = GamePanel::Name;
+		else
+			m_Whole = ViewportPanel::Name;
+		if (m_Game.HasInput())
+			m_Game.TakeInput();  // Its new window needs the focus too
+	}
+
+	std::string EditorApp::GetKeys(const std::string& name) const
+	{
+		const auto command = std::find_if(m_Commands.begin(), m_Commands.end(), [&](const Command& each) { return each.Name == name; });
+		return command != m_Commands.end() ? command->Keys : "";
 	}

 	void EditorApp::Play(const std::string& scene)
...
 		m_WantsQuit = false;  // An earlier wish, which the user has taken back
 		if (m_Play.Options.ClearConsole)
 			m_Console.Clear();
+		VizEngine::Input::SetCursorCaptured(false);  // Nobody has asked for it yet (Chapter 71g)
+		ShowPanelsForGame();
 		m_Play.Start(m_SceneFiles.StartPlaying(), scene);
 	}

...
 		m_Selection = m_Play.GetBefore().Selected;
 		m_Selection.Update(scene);
 		m_SceneFiles.EndPlaying();
+		m_Game.ReleaseInput();  // Chapter 71g
+		m_IsPlayOver = true;

 		const size_t kept = m_Play.GetKeptCount();
 		if (const std::vector<entt::entity> entities = m_Play.ApplyKept(); !entities.empty())
...
 		m_Entities.DescribeOptions(m_File);
 		m_Inspector.DescribeOptions(m_File);
 		m_Viewport.DescribeOptions(m_File);
+		m_Game.DescribeOptions(m_File);  // Chapter 71g
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
 		m_Console.DescribeOptions(m_File);
...
 		m_HasPicked = m_Viewport.Update(scene, m_Selection, m_Appearance.GetTheme());
 		if (m_HasPicked && m_Selection.GetMain() != entt::null)
 			m_Hierarchy.ShowMain(scene, m_Selection);
+
+		// Chapter 71g
+		Input::OverruleCursor(m_Viewport.NeedsCursor() ? std::optional(true) : m_Game.HasInput() ? std::nullopt : std::optional(false));
 	}

 	void EditorApp::OnEvent(VizEngine::Event& event)
...
 		m_Play.EndFrame();
 		if (wasStarting && !m_Play.IsPlaying())
 			m_SceneFiles.ShowMessage("The first scene cannot be loaded. The console says why.");
-		if (m_Play.IsActive())
-		{
-			// All keys belong to the editor. ImGui alone would give them to the game while no panel has the focus
-			ImGui::SetNextFrameWantCaptureKeyboard(true);
-			if (!m_Viewport.IsMoving())
-				VizEngine::Input::SetCursorCaptured(false);  // The game must not take the mouse either
-		}
+		ReturnFromGame();  // Chapter 71g
 		m_Entities.CanWriteFiles = !m_Play.IsActive();
 		m_Viewport.FrameColor = m_Play.IsActive() && m_Play.Options.ShowFrame ? std::optional(GetPlayColor()) : std::nullopt;
+		m_Game.FrameColor = m_Viewport.FrameColor;  // Chapter 71g

 		m_Appearance.Update();
 		if (m_Viewport.FrameColor)
...
 		m_ResetLayout |= m_Layouts.DrawMenu(m_Open);
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c).
 		// ImGui would also run it behind a popup that waits for an answer (Chapter 67e)
-		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal()
+		const bool gameHasInput = m_Game.HasInput();  // Chapter 71g
+		if (!m_Preferences.IsWaitingForKey() && (gameHasInput || !Input::IsCursorCaptured()) && !ImGui::GetTopMostPopupModal()
 			&& !m_Viewport.Handles.GetDragged())  // Chapter 71d
-			RunShortcuts(m_Commands);
+			RunShortcuts(m_Commands, gameHasInput);
 		PlacePanels();
-		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
-		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
-		m_Viewport.Draw(m_Open.Viewport, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Visibility, m_Commands, m_Appearance.GetTheme());
-		m_Console.Draw(m_Open.Console, m_Appearance);
-		m_History.Draw(m_Open.History, m_SceneFiles);
-		const VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
-		m_Statistics.Draw(m_Open.Statistics, scene, m_Viewport.GetView(), m_Visibility, m_Selection.GetEntities(scene));  // Chapter 71c
+		if ((m_Whole == ViewportPanel::Name && !m_Open.Viewport) || (m_Whole == GamePanel::Name && !m_Open.Game))
+			m_Whole.clear();  // Closed in the menu
+		// Next to a panel that fills the window, all others are closed for a while (Chapter 71g)
+		bool isClosed = false;
+		const auto show = [&](const char* name, bool& isOpen) -> bool& { return m_Whole.empty() || m_Whole == name ? isOpen : isClosed; };
+		const Theme& theme = m_Appearance.GetTheme();
+		VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
+		m_Hierarchy.Draw(show(HierarchyPanel::Name, m_Open.Hierarchy), scene, m_Selection, m_Visibility, theme, m_SceneFiles.GetPartChanges());
+		m_Inspector.Draw(show(InspectorPanel::Name, m_Open.Inspector), scene, m_Selection, theme, m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
+		m_Viewport.Draw(show(ViewportPanel::Name, m_Open.Viewport), m_Whole == ViewportPanel::Name, scene, m_Selection, m_Visibility, m_Commands, theme);
+		m_Game.Draw(show(GamePanel::Name, m_Open.Game), m_Play.IsPlaying(), m_Whole == GamePanel::Name, GetKeys("Free the Mouse"), m_Viewport.Options);
+		m_Console.Draw(show(ConsolePanel::Name, m_Open.Console), m_Appearance);
+		m_History.Draw(show(HistoryPanel::Name, m_Open.History), m_SceneFiles);
+		m_Statistics.Draw(show(StatisticsPanel::Name, m_Open.Statistics), scene, m_Viewport.GetView(), m_Visibility, m_Selection.GetEntities(scene));  // Chapter 71c

 		m_Rendering.Read(Engine::Get().GetSettings());
 		m_Preferences.Draw(m_ShowPreferences, m_File, m_Appearance.GetTheme());
...
 			ImGui::DockBuilderDockWindow(HierarchyPanel::Name, left);
 			ImGui::DockBuilderDockWindow(InspectorPanel::Name, right);
 			ImGui::DockBuilderDockWindow(ViewportPanel::Name, rest);
+			ImGui::DockBuilderDockWindow(GamePanel::Name, rest);  // Chapter 71g
 			ImGui::DockBuilderDockWindow(ConsolePanel::Name, bottom);
 			ImGui::DockBuilderDockWindow(HistoryPanel::Name, history);
 			ImGui::DockBuilderDockWindow(StatisticsPanel::Name, bottom);  // A tab next to the console (Chapter 71c)
...
 			PlaceNewPanel(space, InspectorPanel::Name, ViewportPanel::Name, ImGuiDir_Right);
 			PlaceNewPanel(space, HistoryPanel::Name, ConsolePanel::Name, ImGuiDir_Right);
 			PlaceNewPanel(space, StatisticsPanel::Name, ConsolePanel::Name, ImGuiDir_None);
+			PlaceNewPanel(space, GamePanel::Name, ViewportPanel::Name, ImGuiDir_None);  // Chapter 71g
 		}
-		ImGui::DockSpaceOverViewport(space);
+		// Only kept alive while one panel fills the window: the others know their places, and nothing is drawn (Chapter 71g)
+		ImGui::DockSpaceOverViewport(space, nullptr, m_Whole.empty() ? ImGuiDockNodeFlags_None
+			: ImGuiDockNodeFlags_KeepAliveOnly | ImGuiDockNodeFlags_PassthruCentralNode);
 	}
 }
```

**Who sets the camera?** Our system in `LateUpdate`, next to the helpers of the viewport. The behaviours have moved the camera by then, and the world transforms are new. The system also runs while the game stands still. So the panel shows the camera of the scene before you play. Move the camera in the viewport, and you see what changes.

**When does the owner change?** `UpdateInput()` runs between two frames, before ImGui begins and before the actions are read. The game and the editor get the same answer for a whole frame.

**Why switch off the keyboard navigation?** Since **Chapter 67b**, the arrow keys go from button to button, and Alt opens the menu. DuckDuckRun hops with the arrow keys. Each hop would also walk through our toolbar.

**Which commands listen?** All of the menu Game, and Whole Window. K is an exception. It is a letter, and it can belong to a game.

**Who decides about the cursor?** The line in `OnUpdate()` has three cases. You fly through the viewport, so it is captured. The game has the input, so its wish counts. In all other cases it is free. The old lines of **Chapter 71f** that claimed the keyboard and the cursor are gone.

**What was in front before?** F5 brings the Game panel to the front, and the stop brings back what was there. `ReturnFromGame()` waits until the next frame of ImGui, because `EndPlaying()` is called between two frames, where no panel can get the focus. If a new build starts the game again (**Chapter 71f**), the first memory counts, so `ShowPanelsForGame()` does not overwrite it.

**What happens to the other panels** while one fills the window? We tell each of them that it is closed. But a dock space forgets panels when it is not there itself. `KeepAliveOnly` keeps it without drawing it, and `PassthruCentralNode` stops its background from covering the panel.

---

## Step 5: What Does This Camera See?

You select a camera in the hierarchy and turn it. For the active one, the Game panel shows the result. For any other, you can only guess. A third view helps:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		bool ShowDrawn = true;      // Chapter 71c
 		bool ShowObjects = true;
 		bool ShowSelection = true;
+		bool ShowPreview = true;    // Chapter 71g
+		int PreviewSize = 30;       // Percent of the width
 	};

 	/** The lines of the overlay that every view has, and a dark ground for them (Chapter 71g). */
...
 		GridOptions Grid;
 		Gizmo Handles;               // Chapter 71d
 		std::optional<glm::vec3> FrameColor;  // Chapter 71f
+		float PreviewRatio = 16.0f / 9.0f;    // Chapter 71g

 		static constexpr const char* Name = "Viewport";

...
 		void DrawOverlay(const VizEngine::Scene& scene, const ImVec2& place) const;
 		void DrawIsolation(const ImVec2& corner, const ImVec2& size, Visibility& visibility);  // Chapter 71c
 		void UpdateIcons(const VizEngine::Scene& scene, const Theme& theme);  // Chapter 71b
+		void UpdatePreview(const VizEngine::Scene& scene);  // Chapter 71g
+		void DrawPreview(const ImVec2& corner, const ImVec2& size) const;

 		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
 		EditorCamera m_Camera;
 		std::string m_ScenePath;
 		bool m_IsWhole = false;  // Chapter 71g
+		VizEngine::RenderView* m_Preview = nullptr;
+		std::string m_PreviewName;  // Of the camera. Empty: nothing to show

 		bool m_IsVisible = false;  // Not closed, and not behind another tab
 		bool m_IsHovered = false;
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		m_Editing = &editing;  // Chapter 71e
 		m_ShowFault = std::move(showFault);
 		m_View = &Engine::Get().AddView(Name, 0, 0);  // Draw() knows the size
+		m_Preview = &Engine::Get().AddView("Preview", 0, 0);  // Chapter 71g
 	}

 	void ViewportPanel::OnSceneLoaded(VizEngine::Scene& scene, const std::string& path)
...
 		VizEngine::DrawEntityShapes(*m_View, scene, m_View->Selected, Options.ShowShapes, 16.0f / 9.0f,
 			&Engine::Get().GetSceneRenderer(), true);
 		UpdateIcons(scene, theme);
+		UpdatePreview(scene);  // Chapter 71g
 		m_View->Grid.reset();
 		if (Grid.Show)
 			m_View->Grid = VizEngine::GridLook{ theme.Grid, Grid.Opacity, Grid.Step, Grid.LinesPerStep, Grid.Height, Grid.Distance };
...
 			if (area != m_IconAreas.end())
 				m_View->Icons.push_back({ icon.Position, icon.Entity, glm::vec4(icon.Color, 1.0f), area->second });
 		}
+	}
+
+	// ----- The selected camera (Chapter 71g) -----
+
+	void ViewportPanel::UpdatePreview(const VizEngine::Scene& scene)
+	{
+		m_PreviewName.clear();
+		const entt::entity main = m_View->Selected.empty() ? entt::null : m_View->Selected.back();
+		if (!Options.ShowPreview || !m_IsVisible || !scene.GetRegistry().valid(main)
+			|| !scene.GetRegistry().all_of<VizEngine::WorldTransform, VizEngine::CameraLens>(main)) return;
+
+		m_Preview->Width = std::max(m_View->Width * Options.PreviewSize / 100, 1);
+		m_Preview->Height = std::max(static_cast<int>(m_Preview->Width / PreviewRatio), 1);
+		m_Preview->ActiveCamera = scene.GetCamera(main, PreviewRatio);
+		m_PreviewName = GetName(scene, main);
+	}
+
+	void ViewportPanel::DrawPreview(const ImVec2& corner, const ImVec2& size) const
+	{
+		if (m_PreviewName.empty() || !m_Preview->Picture) return;
+		const float space = 0.5f * ImGui::GetFontSize();
+		const ImVec2 picture = ImVec2(size.x, size.x / PreviewRatio) * (Options.PreviewSize / 100.0f);
+		const ImVec2 end = corner + size - ImVec2(space, space);
+		ImDrawList* list = ImGui::GetWindowDrawList();
+		// OpenGL counts from the bottom. Only drawn, so a click goes to the scene behind it
+		list->AddImage(static_cast<ImTextureID>(m_Preview->Picture->GetID()), end - picture, end, ImVec2(0.0f, 1.0f), ImVec2(1.0f, 0.0f));
+		list->AddRect(end - picture, end, ImGui::GetColorU32(ImGuiCol_Border));
+		DrawPictureText(m_PreviewName + "\n", end - picture);
 	}

 	// ----- Selecting (Chapter 71) -----
...
 				m_Size = ToGlm(size);
 				Handles.Update(scene, selection, m_View->Hidden, GetGizmoView());  // Chapter 71d
 				HandleMouse(scene, selection, corner, size);  // Chapter 71
+				DrawPreview(corner, size);  // Chapter 71g
 				DrawHandles(theme);
 				DrawIsolation(corner, size, visibility);
 			}
...
 			.Field("Overlay: Camera", &ViewportOptions::ShowCamera).Help("Its place in the scene")
 			.Field("Overlay: Draw Calls", &ViewportOptions::ShowDrawn).Help("How often the graphics card gets an object to draw, and how many triangles they have. Without the shadow map")
 			.Field("Overlay: Objects", &ViewportOptions::ShowObjects).Help("In the view of the camera, and in the whole scene")
-			.Field("Overlay: Selection", &ViewportOptions::ShowSelection);
+			.Field("Overlay: Selection", &ViewportOptions::ShowSelection)
+			.Field("Camera Preview", &ViewportOptions::ShowPreview).Help("What the selected camera sees, in the corner of the viewport")
+			.Field("Preview Size", &ViewportOptions::PreviewSize, { 10.0f, 60.0f }).Help("Percent of the viewport");
 		file.AddGroup("Selecting", Selecting)
 			.Field("Parts at Once", &SelectingOptions::PartsAtOnce).Help("A click selects the part of a prefab copy. Otherwise the whole copy first, and the part with the next click")
 			.Field("Highlight below the Mouse", &SelectingOptions::ShowPointed).Help("Show what a click would select")
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		VizEngine::Scene& scene = Engine::Get().GetSceneRuntime().GetScene();
 		m_Hierarchy.Draw(show(HierarchyPanel::Name, m_Open.Hierarchy), scene, m_Selection, m_Visibility, theme, m_SceneFiles.GetPartChanges());
 		m_Inspector.Draw(show(InspectorPanel::Name, m_Open.Inspector), scene, m_Selection, theme, m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
+		m_Viewport.PreviewRatio = m_Game.GetScreen().GetRatio();
 		m_Viewport.Draw(show(ViewportPanel::Name, m_Open.Viewport), m_Whole == ViewportPanel::Name, scene, m_Selection, m_Visibility, m_Commands, theme);
 		m_Game.Draw(show(GamePanel::Name, m_Open.Game), m_Play.IsPlaying(), m_Whole == GamePanel::Name, GetKeys("Free the Mouse"), m_Viewport.Options);
 		m_Console.Draw(show(ConsolePanel::Name, m_Open.Console), m_Appearance);
```

The small picture has the shape that you have chosen in the Game panel, or 16:9 if that is free. It is only drawn into the panel and is no button. So a click on it goes to the scene behind it.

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

Then build DuckDuckRun and open it in the editor, as in **Chapter 70d**.

### Check it

Open the scene `level3.scene`:

1. **Click on the tab Game.** You see the camera of the players, without grid and icons.
2. **Press F5, and hop** with W or the arrow keys. The text of the game is in the corner of the picture.
3. **Press Shift+F1.** The game goes on. The frame gets darker, and the line above the picture says how to come back. Press W: the duck does not move.

   ![After Shift+F1: the frame is dark green, and the line says "Click on the picture to play"](../images/71g-free.png)

4. **Click on the picture,** and hop on.
5. **Press F11.** The game fills the window. Press it again, and all panels are at their places.

   ![The game fills the window below the menu bar](../images/71g-whole.png)

6. **Press F8.** The viewport is in front again.
7. **Choose 21:9** in the Game panel, and switch the numbers on:

   ![The panel with a picture of 21:9. There are dark bars above and below it, and numbers in its corner](../images/71g-shape.png)

8. **Choose Free again, and pull the tab Game** to the right side of the viewport, and let go on the sign for "right". Press F5. Now you see both pictures: the game with its camera, and the scene with yours. For more room, the inspector is closed here:

   ![Two pictures side by side while the game plays: the viewport with icons and grid, and the game without them](../images/71g-both.png)

9. **Stop, and select "Camera"** in the hierarchy. Its picture is in the corner of the viewport:

   ![The camera is selected. A small picture with its name is in the lower right corner of the viewport](../images/71g-preview.png)

The options are in the preferences, group **Game View**. The size of the small picture is in the group **Viewport**.

![The options of the game view: At the Start, Screen, Numbers, Whole Window at the Start](../images/71g-options.png)

---

## What Does It Cost?

Measured in Release with an RTX 5080, in level 3 before the start of the game. The time is that of the graphics card for each picture:

| What | Time |
|---|---|
| Viewport, 838 x 607 pixels | 0.45 ms |
| Game panel next to it, same size | 0.42 ms more |
| Preview of a camera, 251 x 141 | 0.20 ms more |
| Game panel alone, 1920 x 1080 | 1.2 ms |
| Game panel alone, 3840 x 2160 | 5.7 ms |

As tabs, only one of both pictures is drawn. Side by side, you pay for both.

The picture of 3840 x 2160 also takes about 420 MB more memory on the graphics card than the small one.

---

## Limits of the Method

- **Windows that the game opens itself** with `StartWindow()` are windows of the editor, not parts of the picture. A click on one takes the input from the game.
- **`Input::GetMousePosition()`** counts from the corner of the whole window. A game that shows its own cursor needs the place in the picture.
- **No text while the game is held.** The game writes it anew in each frame, and its code does not run then.
- **A gamepad always belongs to the game,** whoever has the keys.
- **A large picture in a small panel** is scaled down in one step, so thin lines can flicker.
- **One game panel.** You cannot compare two shapes side by side.
- **Not tried:** Windows, a gamepad, and a display with two pixels for each unit. The tests cover only the arithmetic of the last one.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The text of the game is inside of the toolbar of the panel | Both windows have the name "Game" | An ID of its own, in `GetWindowName()` |
| The first shot ends the input of the game | With a captured cursor, a click is next to all panels for ImGui | Take the focus back |
| The game does not capture the cursor again after Shift+F1 | The editor has overwritten the wish of the game | `OverruleCursor()` |
| The game never gets a click | The dock space covers the window, so ImGui wants the mouse | `SetGameArea()` |
| The duck hops, and a button in the toolbar lights up | ImGui goes through the buttons with the arrow keys | Switch off `NavEnableKeyboard` |
| The text disappears after a click on a floating panel | The click has raised the panel over it | `BringWindowToDisplayFront()` |
| After F11, all panels float around | The dock space was not there for some frames | `KeepAliveOnly` |
| After F11, the window is empty | The background of the dock space covers the panel | `PassthruCentralNode` |

---

## Milestone

**Chapter 71g Complete — Game View**

At this point, your engine has:

**A panel for the game** with the camera, the shape and the resolution of a real screen.

**One owner for keys, mouse and cursor**, and a key that always gives them back.

**Text of the game in its own picture**, and not over the panels of the editor.

**A panel that fills the window**, and a small picture of each camera that you select.

---

## Exercises

1. **A shape of your own.** Add the shape of a phone that is held upright, 9:16, to `GetGameScreens()`. *Check:* the bars are at the left and the right, and the sides of the street are cut off. Add a test for the place of the picture.
2. **Which camera?** Write the name of the active camera into the toolbar of the Game panel. `GetName()` in `Core/HierarchyLines.h` knows it. *Check:* give the scene a second camera and make it the active one. The name changes.
3. **Hold at Shift+F1.** Add an option that holds the game when you take the input back, and lets it go on after a click on the picture. *Check:* press Shift+F1. The frame is yellow and the cars stand still. After a click on the picture, they drive.

---

## What's Next

You can place, change and play everything in a scene. But where do the things come from? To add a model, you still type its path or look for it in a list of names.

**Chapter 72: Asset Browser** shows the files of your project with small pictures. You drag them into the scene, and rename them without breaking it.

> **Next:** Chapter 72: Asset Browser *(planned)*

> **Previous:** [Chapter 71f: Play Mode](71f_PlayMode.md)

> **Index:** [Table of Contents](INDEX.md)
