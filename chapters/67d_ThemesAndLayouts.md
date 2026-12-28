\newpage

# Chapter 67d: Themes and Layouts

The editor has options for the camera, the console and the keys. But it still looks like each program that has just added ImGui: blue, with a small pixel font, and with one arrangement of the panels. In this chapter, it gets themes that are files, a font that fits the display, and layouts with names.

---

## Introduction

![The editor of the last chapter with its preferences open. Blue titles and sliders, square corners, and a small pixel font](../images/67d-before.png)

ImGui has 64 colors: one for a tab, one for a tab under the mouse, one for the tab in front, one for the tab in front in a panel without the focus. We could write the 64 into a file and call that a theme.

Then somebody wants green instead of blue. Which of the 64 have to change? More than twenty, in several shades. After that comes a light theme, and all 64 have to be found again. And with the next version of ImGui there are 66, and two of them are blue in every theme.

There is a second problem. The colors are also in our own code. The console has a yellow for warnings, written as three numbers. On a white panel, nobody can read it.

**This chapter's solution**: a theme has eleven names for what a color *means*, such as Panel, Text, Accent or Warning. The program calculates everything else from them.

The idea to keep from this chapter:

> **Let people choose what has a meaning, and calculate the rest.**

---

## What We're Building

![The same window in gray and black, with rounded corners and a clear font. Selected rows and sliders are mauve. The page Appearance is open](../images/67d-dark.png)

| Class / File | Description |
|---|---|
| **FieldFile** update | `Read()`, for a file that somebody is still editing. |
| **Theme** | New. Eleven colors, their file, and a function for contrast. |
| `dark`, `light`, `high contrast` | New. The supplied themes. |
| **MakeStyle()** | New. Turns a theme and some sizes into the style of ImGui. |
| **Appearance** | New. Fonts, options, the theme in use, hot reload. |
| **NamedFiles** | New. A folder with files that the user gives names to. |
| **NamePopup** | New. Asks for such a name. |
| **Layout**, **Layouts** | New. Arrangements of the panels, with a menu. |
| **ConsolePanel**, **PreferencesPanel** update | No color of their own any more. |
| **ThemeTests.cpp** | Eight tests. |

---

## Background

### Eleven names

| Name | Where |
|---|---|
| Background | Menu bar, titles, tabs |
| Panel, Popup | The ground of panels and of menus |
| Field, Button | Where you change something, where you start something |
| Line | Borders and separators |
| Text, Dim Text | |
| Accent | What is selected, switched on or moved |
| Warning, Error | In the console, and wherever something is wrong |

The names do not say how a color looks. "Panel" is nearly black in one theme and nearly white in the next one. So code that asks for `theme.Panel` is right in both.

### Shades by mixing

A selected row must not have the full accent color, or its text would be hard to read. It gets a mixture of the panel and the accent:

$$c = p + (a - p)\,t$$

In words: start at the panel color $p$ and go the part $t$ of the way to the accent $a$. A selected row uses $t = 0.33$, a checked box $0.45$, and the handle of a slider $0.64$.

Why mix, and not simply make the accent darker? In a dark theme, darker is right. In a light theme, a selected row has to be *lighter* than the accent. Mixing with the panel is right in both, because it always goes to the color that is behind.

### Can people read it?

This question has an answer that you can calculate. The rules for web pages (WCAG) define the contrast of two colors from their luminance $L$, which is the amount of light, weighted by how sensitive the eye is:

$$C = \frac{L_{light} + 0.05}{L_{dark} + 0.05}$$

The result is 1 for two equal colors, and 21 for black on white. For text, the rules want at least 4.5, and 7 for people who do not see well. The yellow of our console, `(1, 0.8, 0.3)`, has 11.8 on the dark panel, and about 1.2 on the light one.

So this is not a matter of taste, and we do not have to look at each combination ourselves. A test can do it.

### Pixels and points

On a display with 200 %, a letter needs twice as many pixels in each direction to be as large as before. Who takes care of that depends on the system:

- **Wayland** gives the program a window of 1600 x 900 units with a framebuffer of 3200 x 1800 pixels. ImGui counts in units, and everything has the right size.
- **Windows and X11** count in real pixels. They only tell the program the factor, and it has to multiply font, spacing and corners itself.

ImGui knows the factor, and gives it to us as `DpiScale`. On Wayland, it is always 1.

---

## Step 1: Reading Without Consequences

`FieldFile::Load()` from **Chapter 67c** is meant for the start of a program. If the file is broken, it gets another name, because we will write a new one in its place.

For a theme, this would be a bad surprise. You have the file open in a text editor, you save it with half a line in it, and the file is gone, because the program has renamed it. So we take the part that only reads out of `Load()`:

**Update `VizEngine/src/VizEngine/Core/FieldFile.h`:**

```diff
 		 */
 		void Load();

+		/**
+		 * Only take over the values of the file. What it does not mention stays as it is.
+		 * @return False if there is no file or if it is no JSON object. Then nothing changes, also not the file
+		 */
+		bool Read();
+
 		/** Writes only if something is different. What the file has for groups that we do not know stays there. */
 		void Save() const;
```

**Update `VizEngine/src/VizEngine/Core/FieldFile.cpp`:**

```diff
 		std::error_code error;
 		if (!fs::is_regular_file(m_File, error)) return;  // The first start

-		const json root = ReadFile(m_File);
-		if (!root.is_object())
+		if (!Read())
 		{
 			// Somebody may have worked on it, so keep it. We would write over it (Chapter 55b)
 			fs::path broken = m_File;
...
 			fs::rename(m_File, broken, error);
 			VP_CORE_WARN("{} is not a valid JSON object. It is now called {}, and all values are the default ones",
 				Paths::ToUtf8(m_File), Paths::ToUtf8(broken.filename()));
-			return;
 		}
+	}
+
+	bool FieldFile::Read()
+	{
+		const json root = ReadFile(m_File);
+		if (!root.is_object()) return false;

 		for (FieldGroup& group : m_Groups)
 		{
...
 				ReadField(*object, field, field.Get(group.Object));
 		}
 		Clamp();
+		return true;
 	}

 	void FieldFile::Save() const
```

`Load()` does the same as before. That is all the engine needs for this chapter. The rest is in the editor.

**Update `Tests/src/FieldFileTests.cpp`:**

```diff
 	nothing.Load();
 	nothing.Save();
 }
+
+TEST_CASE("Reading again leaves a broken file alone")
+{
+	OptionsFile test;
+	TestOptions options;
+	FieldFile file(test.File);
+	Describe(file, options);
+	CHECK_FALSE(file.Read());  // There is no file
+
+	test.Write(R"({ "Test": { "Speed": 7 } })");
+	CHECK(file.Read());
+	test.Write("{ \"Test\": { \"Speed\": ");
+	CHECK_FALSE(file.Read());
+	CHECK(options.Speed == 7.0f);
+	CHECK(fs::exists(test.File));
+}
```

---

## Step 2: The Theme

**Create `Editor/src/Core/Theme.h`:**

```cpp
// Editor/src/Core/Theme.h
// Chapter 67d: Themes and Layouts — the colors of the editor, by what they mean.

#pragma once

#include <glm.hpp>

#include <filesystem>

namespace VizEngine { class FieldFile; }

namespace Editor
{
	/** Without a file, these are the colors of "dark". */
	struct Theme
	{
		glm::vec3 Background{ 0.055f, 0.055f, 0.063f };  // Behind the panels: menu bar, titles, tabs
		glm::vec3 Panel{ 0.094f, 0.094f, 0.106f };
		glm::vec3 Popup{ 0.118f, 0.118f, 0.133f };       // Menus and help
		glm::vec3 Field{ 0.153f, 0.153f, 0.169f };       // Where a value can be changed
		glm::vec3 Button{ 0.196f, 0.196f, 0.216f };
		glm::vec3 Line{ 0.196f, 0.196f, 0.216f };
		glm::vec3 Text{ 0.894f, 0.886f, 0.902f };
		glm::vec3 DimText{ 0.604f, 0.588f, 0.631f };
		glm::vec3 Accent{ 0.69f, 0.561f, 0.753f };       // What is selected, switched on or moved
		glm::vec3 Warning{ 1.0f, 0.8f, 0.302f };
		glm::vec3 Error{ 1.0f, 0.4f, 0.349f };

		bool operator==(const Theme&) const = default;
	};

	void DescribeTheme(VizEngine::FieldFile& file, Theme& theme);

	/** A color that the file does not have is the one of "dark". If the file is broken, the theme stays as it was. */
	bool ReadTheme(const std::filesystem::path& file, Theme& theme);
	void WriteTheme(const std::filesystem::path& file, Theme theme);

	/** From 1, the same brightness, to 21, black on white. Text needs 4.5 (WCAG 2). */
	float GetContrast(const glm::vec3& a, const glm::vec3& b);

	/** The first color, or black or white if nobody could read it on this background. */
	glm::vec3 MakeReadable(const glm::vec3& color, const glm::vec3& background);
}
```

**The struct has all the values of "dark".** The editor has colors even if it does not find a single file.

**Create `Editor/src/Core/Theme.cpp`:**

```cpp
// Editor/src/Core/Theme.cpp

#include "Theme.h"

#include <VizEngine/Core/FieldFile.h>

#include <cmath>
#include <utility>

namespace Editor
{
	void DescribeTheme(VizEngine::FieldFile& file, Theme& theme)
	{
		file.AddGroup("Colors", theme)
			.Color("Background", &Theme::Background).Help("Menu bar, titles and tabs")
			.Color("Panel", &Theme::Panel)
			.Color("Popup", &Theme::Popup).Help("Menus and help")
			.Color("Field", &Theme::Field).Help("Where a value can be changed")
			.Color("Button", &Theme::Button)
			.Color("Line", &Theme::Line)
			.Color("Text", &Theme::Text)
			.Color("Dim Text", &Theme::DimText)
			.Color("Accent", &Theme::Accent).Help("What is selected, switched on or moved. The shades of it are calculated")
			.Color("Warning", &Theme::Warning)
			.Color("Error", &Theme::Error);
	}

	bool ReadTheme(const std::filesystem::path& file, Theme& theme)
	{
		Theme read;
		VizEngine::FieldFile fields(file);
		DescribeTheme(fields, read);
		if (!fields.Read()) return false;
		theme = read;
		return true;
	}

	void WriteTheme(const std::filesystem::path& file, Theme theme)
	{
		VizEngine::FieldFile fields(file);
		DescribeTheme(fields, theme);
		fields.Save();
	}

	// How bright a color looks. The numbers of a color are not proportional to its light (Chapter 38)
	static float GetLuminance(const glm::vec3& color)
	{
		glm::vec3 light;
		for (int i = 0; i < 3; i++)
			light[i] = color[i] <= 0.04045f ? color[i] / 12.92f : std::pow((color[i] + 0.055f) / 1.055f, 2.4f);
		return glm::dot(light, glm::vec3(0.2126f, 0.7152f, 0.0722f));
	}

	float GetContrast(const glm::vec3& a, const glm::vec3& b)
	{
		float light = GetLuminance(a), dark = GetLuminance(b);
		if (light < dark)
			std::swap(light, dark);
		return (light + 0.05f) / (dark + 0.05f);
	}

	glm::vec3 MakeReadable(const glm::vec3& color, const glm::vec3& background)
	{
		if (GetContrast(color, background) >= 4.5f) return color;
		const glm::vec3 black(0.0f), white(1.0f);
		return GetContrast(black, background) > GetContrast(white, background) ? black : white;
	}
}
```

**The file costs one line for each color**, because a theme is an object with fields, like the options of the last chapter. The color pickers will come from the same description.

**`ReadTheme()` always begins with a new `Theme`.** Imagine a file with only the line for `Text`. If we read it into the theme in use, the other ten colors would be those of whatever theme was there *before*, and the same file would look different each time.

**`MakeReadable()`** is for places where we do not know the background in advance. We need it soon.

The three supplied themes are resources, like the shaders:

**Create `VizEngine/src/resources/editor/themes/dark.theme.json`:**

```json
{
	"Colors": {
		"Background": [0.055, 0.055, 0.063],
		"Panel": [0.094, 0.094, 0.106],
		"Popup": [0.118, 0.118, 0.133],
		"Field": [0.153, 0.153, 0.169],
		"Button": [0.196, 0.196, 0.216],
		"Line": [0.196, 0.196, 0.216],
		"Text": [0.894, 0.886, 0.902],
		"Dim Text": [0.604, 0.588, 0.631],
		"Accent": [0.69, 0.561, 0.753],
		"Warning": [1.0, 0.8, 0.302],
		"Error": [1.0, 0.4, 0.349]
	}
}
```

**Create `VizEngine/src/resources/editor/themes/light.theme.json`:**

```json
{
	"Colors": {
		"Background": [0.788, 0.776, 0.804],
		"Panel": [0.914, 0.906, 0.925],
		"Popup": [0.965, 0.961, 0.973],
		"Field": [0.984, 0.98, 0.988],
		"Button": [0.847, 0.835, 0.867],
		"Line": [0.725, 0.71, 0.753],
		"Text": [0.114, 0.106, 0.125],
		"Dim Text": [0.373, 0.353, 0.408],
		"Accent": [0.494, 0.333, 0.588],
		"Warning": [0.498, 0.322, 0.0],
		"Error": [0.702, 0.149, 0.118]
	}
}
```

**Create `VizEngine/src/resources/editor/themes/high contrast.theme.json`:**

```json
{
	"Colors": {
		"Background": [0.0, 0.0, 0.0],
		"Panel": [0.0, 0.0, 0.0],
		"Popup": [0.039, 0.039, 0.039],
		"Field": [0.086, 0.086, 0.086],
		"Button": [0.165, 0.165, 0.165],
		"Line": [1.0, 1.0, 1.0],
		"Text": [1.0, 1.0, 1.0],
		"Dim Text": [0.812, 0.812, 0.812],
		"Accent": [0.878, 0.659, 1.0],
		"Warning": [1.0, 0.843, 0.369],
		"Error": [1.0, 0.541, 0.502]
	}
}
```

Look at Warning in the light theme: it is a dark brown. Yellow cannot be read on white, whatever we do.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/LogHistory.h
     src/Core/RenderingOptions.cpp
     src/Core/RenderingOptions.h
+    src/Core/Theme.cpp
+    src/Core/Theme.h
 )
 target_link_libraries(EditorCore PUBLIC VizEngine)
 target_include_directories(EditorCore PUBLIC src)
```

The test asks the two questions that matter for a supplied theme. Is it complete? And can people read it?

**Create `Tests/src/ThemeTests.cpp`:**

```cpp
// Tests/src/ThemeTests.cpp
// Chapter 67d: Themes and Layouts — colors, sizes, names of files and layouts, without a window.

#include <doctest.h>

#include <Core/Theme.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

namespace fs = std::filesystem;
using namespace Editor;

static const fs::path s_Supplied = fs::path(TEST_EDITOR_RESOURCES) / "themes";

struct ThemeFolder
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheThemeTests";

	ThemeFolder()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder);
	}
	~ThemeFolder() { fs::remove_all(Folder); }

	void Write(const std::string& name, const std::string& text) const { std::ofstream(Folder / name) << text; }
	std::string Read(const std::string& name) const
	{
		std::ifstream stream(Folder / name);
		return { std::istreambuf_iterator<char>(stream), {} };
	}
};

TEST_CASE("The supplied themes are complete and can be read by people")
{
	for (const std::string name : { "dark", "high contrast", "light" })
	{
		INFO(name);
		Theme theme;
		theme.Text = glm::vec3(0.5f);
		REQUIRE(ReadTheme(s_Supplied / (name + ".theme.json"), theme));

		// Writing it again adds a color that the file does not have
		ThemeFolder test;
		fs::copy_file(s_Supplied / (name + ".theme.json"), test.Folder / "copy.theme.json");
		const std::string before = test.Read("copy.theme.json");
		WriteTheme(test.Folder / "copy.theme.json", theme);
		CHECK(test.Read("copy.theme.json") == before);

		const float needed = name == "high contrast" ? 7.0f : 4.5f;
		for (const glm::vec3& background : { theme.Background, theme.Panel, theme.Popup, theme.Field, theme.Button })
			CHECK(GetContrast(theme.Text, background) >= needed);
		for (const glm::vec3& color : { theme.DimText, theme.Accent, theme.Warning, theme.Error })
			CHECK(GetContrast(color, theme.Panel) >= needed);
	}

	Theme dark;
	REQUIRE(ReadTheme(s_Supplied / "dark.theme.json", dark));
	CHECK(dark == Theme());  // The editor works without the file
}

TEST_CASE("A theme file can be short, but not broken")
{
	ThemeFolder test;
	const fs::path file = test.Folder / "a.theme.json";
	test.Write("a.theme.json", R"({ "Colors": { "Text": [1, 0, 0] } })");
	Theme theme;
	theme.Panel = glm::vec3(0.5f);
	REQUIRE(ReadTheme(file, theme));
	CHECK(theme.Text == glm::vec3(1.0f, 0.0f, 0.0f));
	CHECK(theme.Panel == Theme().Panel);  // Not of the theme before

	const Theme before = theme;
	test.Write("a.theme.json", R"({ "Colors": { "Text": [0, 1,)");
	CHECK_FALSE(ReadTheme(file, theme));
	CHECK(theme == before);
	CHECK(fs::exists(file));  // Somebody still works on it, so it keeps its name
}
```

For the first question, the test writes the theme into a copy of its own file. `Save()` writes only if something is different. If a color is missing in the file, the copy changes, and the test fails.

**Update `Tests/CMakeLists.txt`:**

```diff
     src/GameLibraryTests.cpp
     src/EditorTests.cpp
     src/FieldFileTests.cpp
+    src/ThemeTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
...
     TEST_GAME_2="$<TARGET_FILE:TestGame2>"
     TEST_WRONG_GAME="$<TARGET_FILE:WrongGame>"
     TEST_ENGINE="$<TARGET_FILE:VizEngine>"
+    TEST_EDITOR_RESOURCES="${CMAKE_SOURCE_DIR}/VizEngine/src/resources/editor"
 )

 # ctest runs the program. Its exit code says if all tests passed
```

---

## Step 3: From Eleven to Sixty-Four

**Create `Editor/src/Core/Style.h`:**

```cpp
// Editor/src/Core/Style.h
// Chapter 67d: Themes and Layouts — everything that ImGui wants to know about the look.

#pragma once

#include "Theme.h"

#include <imgui.h>

namespace Editor
{
	/** The sizes. They are options of the user and stay the same in each theme. */
	struct StyleOptions
	{
		float FontSize = 15.0f;
		float Scale = 1.0f;     // Of the whole interface
		float Corners = 3.0f;   // Radius
		float Spacing = 1.0f;   // Factor
		bool Borders = false;   // Around fields and buttons
	};

	/** A new style each time, so a change never adds to the one before. Needs no window. */
	ImGuiStyle MakeStyle(const Theme& theme, const StyleOptions& options, float displayScale);
}
```

**Sizes are not in the theme.** Whoever wants large letters wants them in each theme. So corners, spacing and font size are options of the user, and a theme is only colors.

**Create `Editor/src/Core/Style.cpp`:**

```cpp
// Editor/src/Core/Style.cpp

#include "Style.h"

#include <algorithm>
#include <initializer_list>

namespace Editor
{
	static void SetColors(ImGuiStyle& style, const Theme& theme)
	{
		// What nobody sets is pink. ImGui gets new colors now and then, and a test looks for this one
		std::fill(std::begin(style.Colors), std::end(style.Colors), ImVec4(1.0f, 0.0f, 1.0f, 1.0f));

		const auto set = [&style](const glm::vec3& color, float alpha, std::initializer_list<ImGuiCol> places)
		{
			for (ImGuiCol place : places)
				style.Colors[place] = ImVec4(color.x, color.y, color.z, alpha);
		};
		const auto accent = [&theme](float part) { return glm::mix(theme.Panel, theme.Accent, part); };
		const glm::vec3 black(0.0f);

		set(theme.Background, 1.0f, { ImGuiCol_MenuBarBg, ImGuiCol_DockingEmptyBg, ImGuiCol_TitleBg, ImGuiCol_TitleBgActive,
			ImGuiCol_TitleBgCollapsed, ImGuiCol_Tab, ImGuiCol_TabDimmed });
		set(theme.Panel, 1.0f, { ImGuiCol_WindowBg, ImGuiCol_TabSelected, ImGuiCol_TabDimmedSelected });
		set(theme.Popup, 1.0f, { ImGuiCol_PopupBg });
		set(theme.Field, 1.0f, { ImGuiCol_FrameBg });
		set(glm::mix(theme.Field, theme.Text, 0.08f), 1.0f, { ImGuiCol_FrameBgHovered });
		set(glm::mix(theme.Field, theme.Text, 0.15f), 1.0f, { ImGuiCol_FrameBgActive });
		set(theme.Button, 1.0f, { ImGuiCol_Button, ImGuiCol_TableHeaderBg });
		set(glm::mix(theme.Button, theme.Accent, 0.3f), 1.0f, { ImGuiCol_ButtonHovered, ImGuiCol_TabHovered });
		set(glm::mix(theme.Button, theme.Accent, 0.4f), 1.0f, { ImGuiCol_ButtonActive });

		set(theme.Text, 1.0f, { ImGuiCol_Text, ImGuiCol_InputTextCursor, ImGuiCol_UnsavedMarker });
		set(theme.DimText, 1.0f, { ImGuiCol_TextDisabled });
		set(theme.Text, 0.04f, { ImGuiCol_TableRowBgAlt });

		set(theme.Line, 1.0f, { ImGuiCol_Border, ImGuiCol_Separator, ImGuiCol_TableBorderStrong, ImGuiCol_TreeLines });
		set(theme.Line, 0.5f, { ImGuiCol_TableBorderLight });
		set(glm::mix(theme.Panel, theme.Text, 0.25f), 1.0f, { ImGuiCol_ScrollbarGrab, ImGuiCol_ResizeGrip });

		// From a selected row to the handle of a slider, the accent becomes stronger
		set(accent(0.33f), 1.0f, { ImGuiCol_Header });
		set(accent(0.39f), 1.0f, { ImGuiCol_HeaderHovered });
		set(accent(0.45f), 1.0f, { ImGuiCol_HeaderActive, ImGuiCol_CheckboxSelectedBg });
		set(accent(0.64f), 1.0f, { ImGuiCol_SliderGrab, ImGuiCol_ScrollbarGrabHovered, ImGuiCol_SeparatorHovered,
			ImGuiCol_ResizeGripHovered, ImGuiCol_PlotHistogram });
		set(theme.Accent, 1.0f, { ImGuiCol_SliderGrabActive, ImGuiCol_ScrollbarGrabActive, ImGuiCol_SeparatorActive,
			ImGuiCol_ResizeGripActive, ImGuiCol_TabSelectedOverline, ImGuiCol_PlotLines, ImGuiCol_PlotLinesHovered,
			ImGuiCol_PlotHistogramHovered, ImGuiCol_TextLink, ImGuiCol_DragDropTarget, ImGuiCol_NavCursor, ImGuiCol_NavWindowingHighlight });
		set(theme.Accent, 0.4f, { ImGuiCol_TextSelectedBg, ImGuiCol_DockingPreview });
		set(theme.Accent, 0.15f, { ImGuiCol_DragDropTargetBg });
		set(MakeReadable(theme.Text, accent(0.45f)), 1.0f, { ImGuiCol_CheckMark });

		set(black, 0.5f, { ImGuiCol_NavWindowingDimBg, ImGuiCol_ModalWindowDimBg });
		set(black, 0.0f, { ImGuiCol_ChildBg, ImGuiCol_BorderShadow, ImGuiCol_TableRowBg, ImGuiCol_ScrollbarBg, ImGuiCol_TabDimmedSelectedOverline });
	}

	ImGuiStyle MakeStyle(const Theme& theme, const StyleOptions& options, float displayScale)
	{
		ImGuiStyle style;
		SetColors(style, theme);

		style.WindowRounding = style.ChildRounding = style.PopupRounding = options.Corners;
		style.FrameRounding = style.GrabRounding = style.TabRounding = style.ScrollbarRounding = options.Corners;
		style.FrameBorderSize = options.Borders ? 1.0f : 0.0f;

		for (ImVec2* space : { &style.WindowPadding, &style.FramePadding, &style.CellPadding, &style.ItemSpacing, &style.ItemInnerSpacing })
			*space = ImVec2(space->x * options.Spacing, space->y * options.Spacing);

		// ImGui makes the letters again in each size, so they stay sharp
		const float scale = displayScale * options.Scale;
		style.ScaleAllSizes(scale);
		style.FontSizeBase = options.FontSize;
		style.FontScaleDpi = scale;
		return style;
	}
}
```

**All colors are pink at first.** While we made this chapter, checked boxes were still blue in our gray editor. ImGui 1.92 has a new color for them, `ImGuiCol_CheckboxSelectedBg`, and we did not know it. Now a forgotten color is hard to miss, and a test finds it before you do.

**The mark in a checked box** is on a mixture with the accent, and the accent can be any color that somebody likes. With bright yellow, a light mark would be invisible. `MakeReadable()` takes black then.

**A new `ImGuiStyle` each time**, and not a change of the old one. `ScaleAllSizes()` multiplies what is there, and rounds down. If you called it twice for the same style, everything would be scaled twice. If you scaled up and down again, you would not get back what you had. From fresh values, the result only depends on the input.

This function needs no window and no context, so it is in the core of the editor. The core has to know `imgui.h` for it, but still draws nothing:

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/LogHistory.h
     src/Core/RenderingOptions.cpp
     src/Core/RenderingOptions.h
+    src/Core/Style.cpp
+    src/Core/Style.h
     src/Core/Theme.cpp
     src/Core/Theme.h
 )
-target_link_libraries(EditorCore PUBLIC VizEngine)
+target_link_libraries(EditorCore PUBLIC VizEngineImGui)  # Only Style.cpp needs it, and draws nothing (Chapter 67d)
 target_include_directories(EditorCore PUBLIC src)

 # The program: panels, menus and keys
...
     src/Panels/PreferencesPanel.cpp
     src/Panels/PreferencesPanel.h
 )
-target_link_libraries(Editor PRIVATE EditorCore VizEngineImGui)
+target_link_libraries(Editor PRIVATE EditorCore)

 foreach(target EditorCore Editor)
     if(MSVC)
```

**Update `Tests/src/ThemeTests.cpp`:**

```diff

 #include <doctest.h>

+#include <Core/Style.h>
 #include <Core/Theme.h>

 #include <filesystem>
...
 	CHECK(theme == before);
 	CHECK(fs::exists(file));  // Somebody still works on it, so it keeps its name
 }
+
+TEST_CASE("A theme sets each color of ImGui")
+{
+	const ImGuiStyle style = MakeStyle({}, {}, 1.0f);
+	for (int i = 0; i < ImGuiCol_COUNT; i++)
+	{
+		INFO("Color ", i);
+		const ImVec4& color = style.Colors[i];
+		CHECK_FALSE((color.x == 1.0f && color.y == 0.0f && color.z == 1.0f));
+	}
+}
+
+TEST_CASE("Text stays readable on the shades of the accent")
+{
+	for (const std::string name : { "dark", "high contrast", "light" })
+	{
+		INFO(name);
+		Theme theme;
+		REQUIRE(ReadTheme(s_Supplied / (name + ".theme.json"), theme));
+		const ImGuiStyle style = MakeStyle(theme, {}, 1.0f);
+		for (ImGuiCol place : { ImGuiCol_Header, ImGuiCol_HeaderActive, ImGuiCol_ButtonHovered })
+		{
+			const ImVec4& color = style.Colors[place];
+			CHECK(GetContrast(theme.Text, { color.x, color.y, color.z }) >= 4.5f);
+		}
+	}
+}
+
+TEST_CASE("The scale of the display and of the user are multiplied")
+{
+	StyleOptions options;
+	options.Scale = 1.5f;
+	const ImGuiStyle normal = MakeStyle({}, {}, 1.0f);
+	const ImGuiStyle large = MakeStyle({}, options, 2.0f);
+	CHECK(large.FontScaleDpi == 3.0f);
+	CHECK(large.FontSizeBase == normal.FontSizeBase);
+	CHECK(large.WindowPadding.x == 3.0f * normal.WindowPadding.x);
+	CHECK(large.FrameRounding == 3.0f * normal.FrameRounding);
+}
+
+TEST_CASE("A mark stays visible on any accent")
+{
+	for (const glm::vec3& accent : { glm::vec3(1.0f, 1.0f, 0.0f), glm::vec3(0.0f, 0.0f, 0.5f), glm::vec3(1.0f), glm::vec3(0.0f) })
+	{
+		Theme theme;
+		theme.Accent = accent;
+		const ImGuiStyle style = MakeStyle(theme, {}, 1.0f);
+		const ImVec4& mark = style.Colors[ImGuiCol_CheckMark];
+		const ImVec4& box = style.Colors[ImGuiCol_CheckboxSelectedBg];
+		CHECK(GetContrast({ mark.x, mark.y, mark.z }, { box.x, box.y, box.z }) >= 4.5f);
+	}
+	CHECK(GetContrast(glm::vec3(0.0f), glm::vec3(1.0f)) == doctest::Approx(21.0f));
+}
```

---

## Step 4: Fonts and Sizes

ImGui comes with some fonts that are free to use. They are in the folder that you have had since **Chapter 16**. We copy two of them to our resources:

```bash
# Windows
mkdir VizEngine\src\resources\editor\fonts
copy VizEngine\vendor\imgui\misc\fonts\Roboto-Medium.ttf VizEngine\src\resources\editor\fonts\
copy VizEngine\vendor\imgui\misc\fonts\Cousine-Regular.ttf VizEngine\src\resources\editor\fonts\

# Linux
mkdir -p VizEngine/src/resources/editor/fonts
cp VizEngine/vendor/imgui/misc/fonts/Roboto-Medium.ttf VizEngine/src/resources/editor/fonts/
cp VizEngine/vendor/imgui/misc/fonts/Cousine-Regular.ttf VizEngine/src/resources/editor/fonts/
```

Free does not mean without rules. The licenses want us to say who has made them:

**Create `VizEngine/src/resources/editor/fonts/README.md`:**

```markdown
From the folder `misc/fonts` of Dear ImGui.

- Roboto-Medium.ttf, by Christian Robertson. Apache License 2.0, https://fonts.google.com/specimen/Roboto
- Cousine-Regular.ttf, by Steve Matteson. Copyright (c) 2010 Google Corporation. SIL Open Font License 1.1, https://fonts.google.com/specimen/Cousine
```

Now the class that owns the look:

**Create `Editor/src/Appearance.h`:**

```cpp
// Editor/src/Appearance.h
// Chapter 67d: Themes and Layouts — the theme, the fonts and the sizes of the editor.

#pragma once

#include "Core/Style.h"
#include "Core/Theme.h"

#include <VizEngine/Core/FieldFile.h>

namespace Editor
{
	struct AppearanceOptions : StyleOptions
	{
		bool OwnAccent = false;
		glm::vec3 Accent{ 0.69f, 0.561f, 0.753f };
	};

	class Appearance
	{
	public:
		AppearanceOptions Options;

		void LoadFonts();  // Before the first frame
		void DescribeOptions(VizEngine::FieldFile& file);

		/** Between two frames: the sizes must not change while ImGui places something. */
		void ApplyStyle();

		/** With the accent of the user, if there is one. */
		Theme GetTheme() const;

		/** All characters have the same width. nullptr if there is no such font, which leaves the font as it is. */
		ImFont* GetCodeFont() const { return m_CodeFont; }

	private:
		Theme m_Theme;
		StyleOptions m_Sizes;            // Those in use
		ImFont* m_CodeFont = nullptr;
	};
}
```

**Create `Editor/src/Appearance.cpp`:**

```cpp
// Editor/src/Appearance.cpp

#include "Appearance.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Log.h>

#include <imgui.h>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	// =========================================================================
	// Fonts
	// =========================================================================

	static ImFont* AddFont(const char* name, bool merge = false)
	{
		const fs::path file = Paths::Resolve(std::string("resources/editor/fonts/") + name);
		std::error_code error;
		if (!fs::is_regular_file(file, error))
		{
			VP_WARN("There is no font {}", Paths::ToUtf8(file));
			return nullptr;
		}
		ImFontConfig config;
		config.MergeMode = merge;
		return ImGui::GetIO().Fonts->AddFontFromFileTTF(Paths::ToUtf8(file).c_str(), 0.0f, &config);
	}

	void Appearance::LoadFonts()
	{
		// The first font is the one that everything uses
		if (!AddFont("Roboto-Medium.ttf"))
			ImGui::GetIO().Fonts->AddFontDefault();

		// Cousine has only Latin letters. What it does not have comes from Roboto
		m_CodeFont = AddFont("Cousine-Regular.ttf");
		if (m_CodeFont)
			AddFont("Roboto-Medium.ttf", true);
	}

	// =========================================================================
	// Theme and Style
	// =========================================================================

	void Appearance::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Appearance", Options)
			.Field("Font Size", &AppearanceOptions::FontSize, { 10.0f, 30.0f })
			.Field("Scale", &AppearanceOptions::Scale, { 0.5f, 3.0f }).Help("Of the whole interface. The scale of the display is already in it")
			.Field("Corners", &AppearanceOptions::Corners, { 0.0f, 12.0f }).Help("0: not round")
			.Field("Spacing", &AppearanceOptions::Spacing, { 0.5f, 2.0f })
			.Field("Borders", &AppearanceOptions::Borders).Help("Around fields and buttons")
			.Field("Own Accent", &AppearanceOptions::OwnAccent).Help("Use the color below in each theme, instead of the one of the theme")
			.Color("Accent", &AppearanceOptions::Accent);
	}

	Theme Appearance::GetTheme() const
	{
		Theme theme = m_Theme;
		if (Options.OwnAccent)
			theme.Accent = Options.Accent;
		return theme;
	}

	void Appearance::ApplyStyle()
	{
		// A slider for the size would move away under the mouse, so sizes wait until it is let go
		if (!ImGui::IsAnyItemActive())
			m_Sizes = Options;
		const float displayScale = ImGui::GetMainViewport()->DpiScale;  // 0 before the first frame
		ImGui::GetStyle() = MakeStyle(GetTheme(), m_Sizes, displayScale > 0.0f ? displayScale : 1.0f);
	}
}
```

**No size when a font is loaded.** Since version 1.92, ImGui makes the letters when it needs them, in the size that it needs. Before that, one had to choose the sizes at the start, and other sizes were blurred. For us, the font size is a number like any other.

**Cousine** gives each character the same width, so times and paths in the console line up. But it has only Latin letters. With `MergeMode`, ImGui puts Roboto behind it. If a path has a Greek letter, it comes from there, and you do not see a question mark.

**`ApplyStyle()` runs in every frame.** It could remember what has changed, but `MakeStyle()` takes a fraction of a microsecond, and what is made new in each frame can never be out of date. If you move the window to another display, the next frame has the right size.

**Sizes wait.** Without the `if`, you pull at the slider for the scale, the window grows, and the slider moves away under your mouse. That changes the value again, and the window jumps. So the new size comes when you let go. Colors have no such problem, and change at once.

### The right moment

When can the style change? Not while ImGui is placing windows: a menu bar would be made with one height, and the panels below it with another one. It has to be between two frames.

But the application has no function there. `OnUpdate()` and `OnImGuiRender()` both run after `ImGui::NewFrame()`. We could add a function to `Application` for this, and each game would have it, for one caller. ImGui has something that fits better: a hook that it calls at the start of `NewFrame()`, before anything else.

**Update `Editor/src/EditorApp.h`:**

```diff

 #pragma once

+#include "Appearance.h"
 #include "Commands.h"
 #include "Core/IdleTimer.h"
 #include "Core/LogHistory.h"
...
 		bool m_HasFocus = true;  // The window gets the keys
 		bool m_WasWidgetActive = false;

+		// Chapter 67d
+		void BetweenFrames();
+		Appearance m_Appearance;
+		unsigned int m_Hook = 0;
+
 		// Which panels are open
 		struct OpenPanels
 		{
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		}, VizEngine::RunWhenStopped);

 		m_Viewport.Create();
+		m_Appearance.LoadFonts();
 		AddCommands();
 		LoadPreferences();
+
+		// OnUpdate() is too late, because the frame of ImGui has begun by then (Chapter 67d)
+		ImGuiContextHook hook;
+		hook.Type = ImGuiContextHookType_NewFramePre;
+		hook.UserData = this;
+		hook.Callback = [](ImGuiContext*, ImGuiContextHook* self) { static_cast<EditorApp*>(self->UserData)->BetweenFrames(); };
+		m_Hook = ImGui::AddContextHook(ImGui::GetCurrentContext(), &hook);
+	}
+
+	void EditorApp::BetweenFrames()
+	{
+		m_Appearance.ApplyStyle();
 	}

 	void EditorApp::AddCommands()
...
 	// Chapter 67c
 	void EditorApp::LoadPreferences()
 	{
+		m_Appearance.DescribeOptions(m_File);
 		m_Viewport.DescribeOptions(m_File);
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
...

 	void EditorApp::OnDestroy()
 	{
+		ImGui::RemoveContextHook(ImGui::GetCurrentContext(), m_Hook);
 		m_File.Save();
 		m_Viewport.SavePlace();
 	}
...
 			RunShortcuts(m_Commands);
 		PlacePanels();
 		m_Viewport.Draw(m_Open.Viewport);
-		m_Console.Draw(m_Open.Console);
+		m_Console.Draw(m_Open.Console, m_Appearance);

 		m_Rendering.Read(Engine::Get().GetSettings());
-		m_Preferences.Draw(m_ShowPreferences, m_File);
+		m_Preferences.Draw(m_ShowPreferences, m_File, m_Appearance.GetTheme());
 		ApplyRendering();

 		// When a slider or a menu is let go, not in each frame in which it moves
```

**The hook has to go at the end.** It has a pointer to the application, and ImGui lives longer than that.

The console loses its yellow and red, and asks the theme:

**Update `Editor/src/Panels/ConsolePanel.h`:**

```diff

 #pragma once

+#include "Appearance.h"
 #include "Core/LogHistory.h"

 #include <VizEngine/Core/FieldFile.h>
...

 		explicit ConsolePanel(std::shared_ptr<LogHistory> history) : m_History(std::move(history)) {}

-		void Draw(bool& isOpen);
+		void Draw(bool& isOpen, const Appearance& appearance);

 		void DescribeOptions(VizEngine::FieldFile& file);  // Chapter 67c
```

**Update `Editor/src/Panels/ConsolePanel.cpp`:**

```diff
 	static const char* const s_LevelNames[] = { "Everything", "Information", "Warnings", "Errors" };
 	static const spdlog::level::level_enum s_Levels[] = { spdlog::level::trace, spdlog::level::info, spdlog::level::warn, spdlog::level::err };

-	static ImVec4 GetColor(spdlog::level::level_enum level)
+	static glm::vec3 GetColor(const Theme& theme, spdlog::level::level_enum level)
 	{
-		if (level >= spdlog::level::err) return { 1.0f, 0.4f, 0.35f, 1.0f };
-		if (level == spdlog::level::warn) return { 1.0f, 0.8f, 0.3f, 1.0f };
-		if (level == spdlog::level::info) return ImGui::GetStyleColorVec4(ImGuiCol_Text);
-		return ImGui::GetStyleColorVec4(ImGuiCol_TextDisabled);
+		if (level >= spdlog::level::err) return theme.Error;
+		if (level == spdlog::level::warn) return theme.Warning;
+		if (level == spdlog::level::info) return theme.Text;
+		return theme.DimText;
 	}

-	void ConsolePanel::Draw(bool& isOpen)
+	void ConsolePanel::Draw(bool& isOpen, const Appearance& appearance)
 	{
 		if (!isOpen) return;
 		if (!ImGui::Begin(Name, &isOpen))
...
 		ImGui::Separator();
 		if (ImGui::BeginChild("Lines", ImVec2(0.0f, 0.0f), ImGuiChildFlags_None, ImGuiWindowFlags_HorizontalScrollbar))
 		{
+			const Theme theme = appearance.GetTheme();
+			ImGui::PushFont(appearance.GetCodeFont(), 0.0f);  // 0: the same size
+
 			// A thousand lines, but only those that fit into the panel cost time
 			ImGuiListClipper clipper;
 			clipper.Begin(static_cast<int>(m_Shown.size()));
...
 						ImGui::SameLine();
 					}
 					// Not Text(): a message can contain a %
-					ImGui::PushStyleColor(ImGuiCol_Text, GetColor(line->Level));
+					const glm::vec3 color = GetColor(theme, line->Level);
+					ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(color.x, color.y, color.z, 1.0f));
 					ImGui::TextUnformatted(line->Text.c_str());
 					ImGui::PopStyleColor();
 				}
 			}
+
+			ImGui::PopFont();

 			// Follow the end, unless somebody has scrolled up to read
 			if (ImGui::GetScrollY() >= ImGui::GetScrollMaxY())
```

**Only the lines have the other font.** The buttons above them stay like all other buttons.

**Update `Editor/src/Panels/PreferencesPanel.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Core/Theme.h"

 #include <VizEngine/Core/FieldFile.h>

...
 		/** Keys that make no sense go back to their default. After loading. */
 		void CheckKeys(VizEngine::FieldFile& file);

-		void Draw(bool& isOpen, VizEngine::FieldFile& file);
+		void Draw(bool& isOpen, VizEngine::FieldFile& file, const Theme& theme);

 		/** The next key belongs to this window. No command must run now. */
 		bool IsWaitingForKey() const { return m_WaitingField >= 0; }
...
 		void DrawKey(int field);
 		void ReadKey();

+		glm::vec3 m_WarningColor{ 1.0f };
+
 		std::vector<Command>* m_Commands = nullptr;
 		VizEngine::FieldGroup* m_Keys = nullptr;
 		int m_WaitingField = -1;  // Index of the command
```

**Update `Editor/src/Panels/PreferencesPanel.cpp`:**

```diff
 	using VizEngine::ComponentField;
 	using VizEngine::FieldFile;
 	using VizEngine::FieldGroup;
-
-	static const ImVec4 s_WarningColor = { 1.0f, 0.8f, 0.3f, 1.0f };

 	void PreferencesPanel::AddKeys(FieldFile& file, std::vector<Command>& commands)
 	{
...
 		}
 	}

-	void PreferencesPanel::Draw(bool& isOpen, FieldFile& file)
+	void PreferencesPanel::Draw(bool& isOpen, FieldFile& file, const Theme& theme)
 	{
+		m_WarningColor = theme.Warning;
 		if (!isOpen)
 		{
 			m_WaitingField = -1;
...
 		{
 			if (static_cast<int>(i) == field || ToKeys((*m_Commands)[i].Keys) != ToKeys(keys)) continue;
 			ImGui::SameLine();
-			ImGui::TextColored(s_WarningColor, "also %s", (*m_Commands)[i].Name.c_str());
+			ImGui::TextColored(ImVec4(m_WarningColor.x, m_WarningColor.y, m_WarningColor.z, 1.0f), "also %s", (*m_Commands)[i].Name.c_str());
 		}
 	}
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Main.cpp
     src/EditorApp.cpp
     src/EditorApp.h
+    src/Appearance.cpp
+    src/Appearance.h
     src/Commands.cpp
     src/Commands.h
     src/Panels/ViewportPanel.cpp
```

Build and start it. This is the look for the rest of the book. The preferences have a new first page, **Appearance**, for which we have written seven lines. Switch on **Own Accent** and choose a color: rows, sliders and boxes follow, each in its own shade.

---

## Step 5: Your Own Themes

There are three themes now, and no way to choose one. The user will also want to make their own, so we need a place for files with names. The layouts of the next step need the same thing.

**Create `Editor/src/Core/NamedFiles.h`:**

```cpp
// Editor/src/Core/NamedFiles.h
// Chapter 67d: Themes and Layouts — files in a folder that the user gives names to.

#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace Editor
{
	class NamedFiles
	{
	public:
		/**
		 * @param folder For the files of the user. Empty: there are none
		 * @param ending Such as ".theme.json". The name is what comes before
		 * @param supplied A folder with files that belong to the editor. Nobody changes or deletes them
		 */
		NamedFiles(std::filesystem::path folder, std::string ending, std::filesystem::path supplied = {})
			: m_Folder(std::move(folder)), m_Ending(std::move(ending)), m_Supplied(std::move(supplied)) {}

		/** A folder next to the preferences. Empty if there is no place for files of the user. */
		static std::filesystem::path GetUserFolder(const std::string& name);

		/** First the supplied ones, each part in the order of the alphabet. Reads the folders again. */
		std::vector<std::string> List() const;

		/** Where the file is. Empty if there is none with this name. */
		std::filesystem::path Find(const std::string& name) const;
		bool IsSupplied(const std::string& name) const;

		/** For a new name. @return What is wrong with it, or an empty text */
		std::string Check(const std::string& name) const;

		/** Where a new file goes. Only for a name without a fault. */
		std::filesystem::path GetFile(const std::string& name) const { return m_Folder / (name + m_Ending); }

		bool Delete(const std::string& name) const;

	private:
		std::vector<std::string> ListFolder(const std::filesystem::path& folder) const;

		std::filesystem::path m_Folder;
		std::string m_Ending;
		std::filesystem::path m_Supplied;
	};
}
```

**Create `Editor/src/Core/NamedFiles.cpp`:**

```cpp
// Editor/src/Core/NamedFiles.cpp

#include "NamedFiles.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <cctype>

namespace fs = std::filesystem;

namespace Editor
{
	fs::path NamedFiles::GetUserFolder(const std::string& name)
	{
		const fs::path file = VizEngine::Paths::GetUserFile(".log");
		return file.empty() ? fs::path() : file.parent_path() / name;
	}

	static constexpr size_t s_MaxLength = 40;

	// Two names that differ only here are the same file on Windows
	static std::string ToLower(std::string text)
	{
		for (char& c : text)
			c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
		return text;
	}

	// The same rules on all systems, because people give their themes to others
	static std::string CheckText(const std::string& name)
	{
		if (name.empty()) return "Give it a name";
		if (name.size() > s_MaxLength) return "The name is too long";
		const auto isGood = [](char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == ' ' || c == '-' || c == '_'; };
		if (!std::all_of(name.begin(), name.end(), isGood)) return "Only letters from A to Z, digits, spaces, - and _";
		if (name.front() == ' ' || name.back() == ' ') return "No space at the beginning or the end";

		// Windows keeps these names for devices, with any ending
		const std::string lower = ToLower(name);
		const bool hasNumber = lower.size() == 4 && (lower.starts_with("com") || lower.starts_with("lpt")) && lower[3] >= '1' && lower[3] <= '9';
		if (hasNumber || lower == "con" || lower == "prn" || lower == "aux" || lower == "nul") return "Windows does not allow this name";
		return "";
	}

	std::vector<std::string> NamedFiles::ListFolder(const fs::path& folder) const
	{
		std::vector<std::string> names;
		std::error_code error;  // No folder is an empty list
		for (fs::directory_iterator i(folder, error), end; !error && i != end; i.increment(error))
		{
			std::string name = VizEngine::Paths::ToUtf8(i->path().filename());
			if (!name.ends_with(m_Ending)) continue;
			name.resize(name.size() - m_Ending.size());
			if (CheckText(name).empty())
				names.push_back(name);
		}
		std::sort(names.begin(), names.end(), [](const std::string& a, const std::string& b) { return ToLower(a) < ToLower(b); });
		return names;
	}

	std::vector<std::string> NamedFiles::List() const
	{
		std::vector<std::string> names = ListFolder(m_Supplied);
		for (const std::string& name : ListFolder(m_Folder))
		{
			if (!IsSupplied(name))
				names.push_back(name);
		}
		return names;
	}

	bool NamedFiles::IsSupplied(const std::string& name) const
	{
		for (const std::string& supplied : ListFolder(m_Supplied))
		{
			if (ToLower(supplied) == ToLower(name)) return true;
		}
		return false;
	}

	fs::path NamedFiles::Find(const std::string& name) const
	{
		if (!CheckText(name).empty()) return {};  // Somebody may have written "../x" into the preferences
		std::error_code error;
		for (const fs::path& folder : { m_Supplied, m_Folder })
		{
			const fs::path file = folder / (name + m_Ending);
			if (!folder.empty() && fs::is_regular_file(file, error)) return file;
		}
		return {};
	}

	std::string NamedFiles::Check(const std::string& name) const
	{
		if (m_Folder.empty()) return "There is no folder for your files. The log says why";
		if (const std::string fault = CheckText(name); !fault.empty()) return fault;
		for (const std::string& other : List())
		{
			if (ToLower(other) == ToLower(name)) return "There is one with this name";
		}
		return "";
	}

	bool NamedFiles::Delete(const std::string& name) const
	{
		if (IsSupplied(name)) return false;
		const fs::path file = Find(name);
		std::error_code error;
		return !file.empty() && fs::remove(file, error);
	}
}
```

**Why so strict with names?** A name becomes a file name, and themes are given to other people. `Night: 2` is a good name on Linux, and impossible on Windows. `con` is a device there since the time of DOS. And on Windows, `Mine` and `mine` are one file. With the same rules everywhere, a theme works everywhere.

**`Find()` checks the name again**, although `Check()` has seen it when it was typed. The name of the theme is in the preferences, and those are a file that anybody can edit. `../../something` must not lead out of the folder.

**The supplied themes win.** If your folder has a `dark.theme.json`, it is ignored. Otherwise "dark" would be a different theme for each person, and nobody could say "try it with dark".

A small window asks for the name:

**Create `Editor/src/Panels/NamePopup.h`:**

```cpp
// Editor/src/Panels/NamePopup.h
// Chapter 67d: Themes and Layouts — asks for the name of a new file.

#pragma once

#include "Core/NamedFiles.h"

#include <string>

namespace Editor
{
	class NamePopup
	{
	public:
		/** @param title Also the ID, so each popup needs its own */
		explicit NamePopup(const char* title) : m_Title(title) {}

		void Open(const std::string& name)
		{
			m_Name = name;
			m_IsNew = true;
		}

		/** Call it in each frame. @return True once, when the user has chosen a name that the files allow */
		bool Draw(const NamedFiles& files);
		const std::string& GetName() const { return m_Name; }

	private:
		const char* m_Title;
		std::string m_Name;
		bool m_IsNew = false;
	};
}
```

**Create `Editor/src/Panels/NamePopup.cpp`:**

```cpp
// Editor/src/Panels/NamePopup.cpp

#include "NamePopup.h"

#include <VizEngine/Engine.h>
#include <VizEngine/GUI/UIManager.h>

#include <imgui.h>

namespace Editor
{
	bool NamePopup::Draw(const NamedFiles& files)
	{
		// Not in Open(): the menu that calls it closes at once, and the popup would go with it
		const bool isFirstFrame = m_IsNew;
		if (m_IsNew)
			ImGui::OpenPopup(m_Title);
		m_IsNew = false;

		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		if (!ImGui::BeginPopupModal(m_Title, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings)) return false;

		if (isFirstFrame)
			ImGui::SetKeyboardFocusHere();
		ImGui::SetNextItemWidth(20.0f * ImGui::GetFontSize());
		VizEngine::Engine::Get().GetUIManager().InputText("Name", m_Name);

		// The line has a place even without a fault, so that the buttons do not move
		const std::string fault = files.Check(m_Name);
		ImGui::TextDisabled("%s", fault.c_str());

		ImGui::BeginDisabled(!fault.empty());
		const bool isDone = ImGui::Button("Save") || (fault.empty() && ImGui::IsKeyPressed(ImGuiKey_Enter, false));
		ImGui::EndDisabled();
		ImGui::SameLine();
		if (isDone || ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false))
			ImGui::CloseCurrentPopup();
		ImGui::EndPopup();
		return isDone;
	}
}
```

**It says what is wrong while you type.** The button only works if the name does.

Then `Appearance` gets the rest:

**Update `Editor/src/Appearance.h`:**

```diff

 #pragma once

+#include "Core/NamedFiles.h"
 #include "Core/Style.h"
 #include "Core/Theme.h"
+#include "Panels/NamePopup.h"

 #include <VizEngine/Core/FieldFile.h>
+#include <VizEngine/Core/FileWatch.h>
+
+#include <string>
+#include <vector>

 namespace Editor
 {
 	struct AppearanceOptions : StyleOptions
 	{
+		std::string Theme = "dark";
 		bool OwnAccent = false;
 		glm::vec3 Accent{ 0.69f, 0.561f, 0.753f };
 	};
...
 	public:
 		AppearanceOptions Options;

+		Appearance();
+
 		void LoadFonts();  // Before the first frame
 		void DescribeOptions(VizEngine::FieldFile& file);

+		/** In each frame. Notices another theme, a changed file and a color that was changed here. */
+		void Update();
+
 		/** Between two frames: the sizes must not change while ImGui places something. */
 		void ApplyStyle();
+
+		/** List of the themes and their colors, for the preferences. */
+		void DrawTheme();

 		/** With the accent of the user, if there is one. */
 		Theme GetTheme() const;
...
 		ImFont* GetCodeFont() const { return m_CodeFont; }

 	private:
+		void LoadTheme();
+
+		NamedFiles m_Files;
+		std::vector<std::string> m_Names;
+		NamePopup m_CopyPopup{ "Copy Theme" };
+
+		std::string m_Loaded;            // Name of the theme that we have tried to read
+		std::filesystem::path m_File;
+		bool m_CanChange = false;        // It is one of the user, and it could be read
 		Theme m_Theme;
+		Theme m_Saved;                   // The same as in the file
+		VizEngine::FileWatch m_Watch;
+		double m_NextLook = 0.0;
+
 		StyleOptions m_Sizes;            // Those in use
 		ImFont* m_CodeFont = nullptr;
 	};
```

**Update `Editor/src/Appearance.cpp`:**

```diff
 #include "Appearance.h"

 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Engine.h>
+#include <VizEngine/GUI/Inspector.h>
+#include <VizEngine/GUI/UIManager.h>
 #include <VizEngine/Log.h>

 #include <imgui.h>
...
 namespace Editor
 {
 	using VizEngine::Paths;
+
+	Appearance::Appearance()
+		: m_Files(NamedFiles::GetUserFolder("themes"), ".theme.json", Paths::Resolve("resources/editor/themes"))
+	{
+	}

 	// =========================================================================
 	// Fonts
...
 			.Field("Spacing", &AppearanceOptions::Spacing, { 0.5f, 2.0f })
 			.Field("Borders", &AppearanceOptions::Borders).Help("Around fields and buttons")
 			.Field("Own Accent", &AppearanceOptions::OwnAccent).Help("Use the color below in each theme, instead of the one of the theme")
-			.Color("Accent", &AppearanceOptions::Accent);
+			.Color("Accent", &AppearanceOptions::Accent)
+			.Hidden("Theme", &AppearanceOptions::Theme);  // DrawTheme() has a list for it
 	}

 	Theme Appearance::GetTheme() const
...
 		return theme;
 	}

+	void Appearance::Update()
+	{
+		if (m_Theme != m_Saved && !ImGui::IsAnyItemActive())
+		{
+			WriteTheme(m_File, m_Theme);
+			m_Saved = m_Theme;
+		}
+
+		const double now = ImGui::GetTime();
+		bool isNew = Options.Theme != m_Loaded;
+		if (now >= m_NextLook)
+		{
+			m_NextLook = now + 0.25;
+			isNew |= m_Watch.HasChanged();
+		}
+		if (isNew)
+			LoadTheme();
+	}
+
+	void Appearance::LoadTheme()
+	{
+		m_Names = m_Files.List();
+		m_Loaded = Options.Theme;
+		m_File = m_Files.Find(m_Loaded);
+		m_CanChange = false;
+		m_Watch = {};
+		if (m_File.empty())
+		{
+			VP_WARN("There is no theme \"{}\". The editor uses the colors of \"dark\"", m_Loaded);
+			m_Theme = m_Saved = {};
+			return;
+		}
+
+		m_Watch.Add(m_File);
+		if (ReadTheme(m_File, m_Theme))
+			m_CanChange = !m_Files.IsSupplied(m_Loaded);
+		else
+			VP_WARN("{} is not a valid JSON object. The colors stay as they are until it is one", Paths::ToUtf8(m_File));
+		m_Saved = m_Theme;
+	}
+
 	void Appearance::ApplyStyle()
 	{
 		// A slider for the size would move away under the mouse, so sizes wait until it is let go
...
 		const float displayScale = ImGui::GetMainViewport()->DpiScale;  // 0 before the first frame
 		ImGui::GetStyle() = MakeStyle(GetTheme(), m_Sizes, displayScale > 0.0f ? displayScale : 1.0f);
 	}
+
+	// =========================================================================
+	// Preferences
+	// =========================================================================
+
+	void Appearance::DrawTheme()
+	{
+		ImGui::SeparatorText("Theme");
+		ImGui::SetNextItemWidth(14.0f * ImGui::GetFontSize());
+		if (ImGui::BeginCombo("##Theme", Options.Theme.c_str()))
+		{
+			if (ImGui::IsWindowAppearing())
+				m_Names = m_Files.List();
+			for (const std::string& name : m_Names)
+			{
+				if (ImGui::Selectable(name.c_str(), name == Options.Theme))
+					Options.Theme = name;
+			}
+			ImGui::EndCombo();
+		}
+
+		ImGui::SameLine();
+		if (ImGui::Button("Copy..."))
+			m_CopyPopup.Open("my " + Options.Theme);
+		if (m_CopyPopup.Draw(m_Files))
+		{
+			WriteTheme(m_Files.GetFile(m_CopyPopup.GetName()), m_Theme);
+			Options.Theme = m_CopyPopup.GetName();
+		}
+
+		ImGui::SameLine();
+		ImGui::BeginDisabled(!m_CanChange);
+		if (ImGui::Button("Delete"))
+			ImGui::OpenPopup("Delete Theme");
+		ImGui::EndDisabled();
+		if (ImGui::BeginPopup("Delete Theme"))
+		{
+			if (ImGui::MenuItem(("Delete \"" + m_Loaded + "\" for good").c_str()) && m_Files.Delete(m_Loaded))
+				Options.Theme = AppearanceOptions().Theme;
+			ImGui::EndPopup();
+		}
+
+		if (!m_CanChange)
+			ImGui::TextDisabled("Make a copy to change the colors");
+		if (GetContrast(m_Theme.Text, m_Theme.Panel) < 4.5f)
+			ImGui::TextUnformatted("Text and panel are too similar to read well");
+
+		ImGui::BeginDisabled(!m_CanChange);
+		VizEngine::FieldFile fields{ fs::path() };  // Only for the names
+		DescribeTheme(fields, m_Theme);
+		for (const VizEngine::ComponentField& field : fields.GetGroups()[0].Type.Fields)
+		{
+			ImGui::SetNextItemWidth(14.0f * ImGui::GetFontSize());
+			VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(&m_Theme));
+		}
+		ImGui::EndDisabled();
+	}
 }
```

**One function for three cases.** Another theme was chosen, a text editor has saved the file, or the program starts: `LoadTheme()` is the answer to all of them. It is called when the name in the options is not the name that was loaded. So the list in the preferences only changes a text, and so does the reset button.

**Half a file.** If the JSON is broken, the log says so and the colors stay. `m_CanChange` is false in this case, or the next click on a color picker would write over the work of the text editor.

**Pickers and files** work on the same theme. When you let go of a picker, the file is written. `FileWatch` (**Chapter 57**) sees the change and reads it back, which gives the same colors.

**The supplied themes are gray here.** They belong to the program, and the next version would write over your changes. **Copy...** is one click away.

The preferences know nothing about themes, and it should stay like that. They get a general way to add something to a page:

**Update `Editor/src/Panels/PreferencesPanel.h`:**

```diff

 #include <imgui.h>

+#include <functional>
 #include <string>
 #include <vector>

...
 		/** Keys that make no sense go back to their default. After loading. */
 		void CheckKeys(VizEngine::FieldFile& file);

+		/** Something below the fields of a page (Chapter 67d). The search looks for the words. */
+		void AddPart(const std::string& page, const std::string& words, std::function<void()> draw) { m_Parts.push_back({ page, words, std::move(draw) }); }
+
 		void Draw(bool& isOpen, VizEngine::FieldFile& file, const Theme& theme);

 		/** The next key belongs to this window. No command must run now. */
...
 		void DrawKey(int field);
 		void ReadKey();

+		struct Part
+		{
+			std::string Page;
+			std::string Words;
+			std::function<void()> Draw;
+		};
+		std::vector<Part> m_Parts;
 		glm::vec3 m_WarningColor{ 1.0f };

 		std::vector<Command>* m_Commands = nullptr;
```

**Update `Editor/src/Panels/PreferencesPanel.cpp`:**

```diff
 		for (size_t i = 0; i < group.Type.Fields.size(); i++)
 		{
 			const ComponentField& field = group.Type.Fields[i];
+			if (field.Hidden)
+			{
+				canReset |= !file.IsDefault(group, i);  // The page shows it in another way (Chapter 67d)
+				continue;
+			}
 			const std::string words = group.Type.Name + " " + field.Name + " " + field.Help;
 			if (isSearch && !m_Search.PassFilter(words.c_str())) continue;
 			if (!hasTitle)
...
 			else
 				VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(group.Object));
 			ImGui::PopID();
+		}
+
+		// Chapter 67d
+		for (const Part& part : m_Parts)
+		{
+			if (part.Page == group.Type.Name && (!isSearch || m_Search.PassFilter(part.Words.c_str())))
+				part.Draw();
 		}

 		if (!isSearch)
```

`Hidden` is from **Chapter 58**: a field that is saved and copied, but not shown. The name of the theme is such a field, because a text field would be a poor way to choose it. **Reset Page** still resets it.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 	void EditorApp::LoadPreferences()
 	{
 		m_Appearance.DescribeOptions(m_File);
+		m_Preferences.AddPart("Appearance", "Appearance Theme Colors", [this] { m_Appearance.DrawTheme(); });
 		m_Viewport.DescribeOptions(m_File);
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
...

 	void EditorApp::OnImGuiRender()
 	{
+		m_Appearance.Update();
 		DrawMenuBar(m_Commands);
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c)
 		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured())
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/IdleTimer.h
     src/Core/LogHistory.cpp
     src/Core/LogHistory.h
+    src/Core/NamedFiles.cpp
+    src/Core/NamedFiles.h
     src/Core/RenderingOptions.cpp
     src/Core/RenderingOptions.h
     src/Core/Style.cpp
...
     src/Panels/ViewportPanel.h
     src/Panels/ConsolePanel.cpp
     src/Panels/ConsolePanel.h
+    src/Panels/NamePopup.cpp
+    src/Panels/NamePopup.h
     src/Panels/PreferencesPanel.cpp
     src/Panels/PreferencesPanel.h
 )
```

**Update `Tests/src/ThemeTests.cpp`:**

```diff

 #include <doctest.h>

+#include <Core/NamedFiles.h>
 #include <Core/Style.h>
 #include <Core/Theme.h>

+#include <algorithm>
 #include <filesystem>
 #include <fstream>
 #include <iterator>
...
 	}
 	CHECK(GetContrast(glm::vec3(0.0f), glm::vec3(1.0f)) == doctest::Approx(21.0f));
 }
+
+TEST_CASE("Names of files work on each system")
+{
+	ThemeFolder test;
+	const NamedFiles files(test.Folder, ".theme.json", s_Supplied);
+	CHECK(files.Check("My theme_2-b").empty());
+	for (const char* name : { "", " a", "a ", "../a", "a/b", "a.b", "a:b", "ä", "CON", "nul", "Com1", "Dark", "dark" })
+	{
+		INFO(name);
+		CHECK_FALSE(files.Check(name).empty());
+	}
+	CHECK_FALSE(files.Check(std::string(41, 'a')).empty());
+	CHECK(files.Find("../dark").empty());
+
+	test.Write("Mine.theme.json", "{}");
+	test.Write("dark.theme.json", "{}");  // Hidden behind the supplied one
+	test.Write("other.txt", "");
+	CHECK(files.List() == std::vector<std::string>{ "dark", "high contrast", "light", "Mine" });
+	CHECK_FALSE(files.Check("mine").empty());
+	CHECK(files.Find("dark").parent_path() == s_Supplied);
+	CHECK_FALSE(files.Delete("dark"));
+	CHECK(files.Delete("Mine"));
+	CHECK_FALSE(files.Delete("Mine"));
+	CHECK_FALSE(NamedFiles(fs::path(), ".theme.json").Check("a").empty());
+}
```

---

## Step 6: Layouts

While you build a scene, you want a large viewport. While you look for a mistake, you want a large console. ImGui remembers one arrangement in its `.ini` file (**Chapter 67b**). We want several, with names.

ImGui can also write this text into memory, and read it from there. So most of the work is done. But the text says only *where* a panel is, and not if it is open. This is our own information from the last chapter:

**Create `Editor/src/Core/Layout.h`:**

```cpp
// Editor/src/Core/Layout.h
// Chapter 67d: Themes and Layouts — which panels are open, and where.

#pragma once

#include <filesystem>
#include <string>

namespace VizEngine
{
	class FieldFile;
	template <typename Component> class ComponentBuilder;
}

namespace Editor
{
	// Which panels are open (Chapter 67c)
	struct OpenPanels
	{
		bool Viewport = true;
		bool Console = true;
	};

	struct Layout
	{
		OpenPanels Open;
		std::string Places;  // What ImGui writes into its .ini file
	};

	/** For the preferences, and for the file of a layout. */
	VizEngine::ComponentBuilder<OpenPanels> DescribePanels(VizEngine::FieldFile& file, OpenPanels& open);

	/** A panel that the file does not know is closed. If the file is broken, the layout stays as it was. */
	bool ReadLayout(const std::filesystem::path& file, Layout& layout);
	void WriteLayout(const std::filesystem::path& file, Layout layout);
}
```

**Create `Editor/src/Core/Layout.cpp`:**

```cpp
// Editor/src/Core/Layout.cpp

#include "Layout.h"

#include <VizEngine/Core/FieldFile.h>

namespace Editor
{
	VizEngine::ComponentBuilder<OpenPanels> DescribePanels(VizEngine::FieldFile& file, OpenPanels& open)
	{
		return file.AddGroup("Panels", open)
			.NotInInspector()  // The menu does it
			.Field("Viewport", &OpenPanels::Viewport)
			.Field("Console", &OpenPanels::Console);
	}

	static void DescribeLayout(VizEngine::FieldFile& file, Layout& layout)
	{
		DescribePanels(file, layout.Open);
		file.AddGroup("Layout", layout).Field("Places", &Layout::Places);
	}

	bool ReadLayout(const std::filesystem::path& file, Layout& layout)
	{
		Layout read;
		read.Open = { false, false };
		VizEngine::FieldFile fields(file);
		DescribeLayout(fields, read);
		if (!fields.Read() || read.Places.empty()) return false;
		layout = read;
		return true;
	}

	void WriteLayout(const std::filesystem::path& file, Layout layout)
	{
		VizEngine::FieldFile fields(file);
		DescribeLayout(fields, layout);
		fields.Save();
	}
}
```

**`DescribePanels()` is used twice**, by the preferences and by the file of a layout. If a panel is added, there is one place for it.

**A panel that the file does not know is closed.** The file is older than the panel. When you saved the layout, the panel was not on your screen, so it should not be there when the layout comes back.

**Create `Editor/src/Layouts.h`:**

```cpp
// Editor/src/Layouts.h
// Chapter 67d: Themes and Layouts — arrangements of the panels, with names.

#pragma once

#include "Core/Layout.h"
#include "Core/NamedFiles.h"
#include "Panels/NamePopup.h"

#include <VizEngine/Core/FieldFile.h>

#include <optional>
#include <string>

namespace Editor
{
	/**
	 * A saved layout changes only when the user saves it again. ImGui keeps the panels as they are now
	 * in its own file, as before.
	 */
	class Layouts
	{
	public:
		struct LayoutOptions
		{
			std::string Current;  // The last one that was chosen. Empty: the default one
		} Options;

		Layouts();
		void DescribeOptions(VizEngine::FieldFile& file);

		/** Adds to the menu "Window". @return True if the user wants the default layout */
		bool DrawMenu(const OpenPanels& open);

		/** Between two frames: ImGui builds its windows again. */
		void ApplyNext(OpenPanels& open);

	private:
		void Save(const std::string& name, const OpenPanels& open);

		NamedFiles m_Files;
		NamePopup m_SavePopup{ "Save Layout" };
		std::optional<Layout> m_Next;
	};
}
```

**Create `Editor/src/Layouts.cpp`:**

```cpp
// Editor/src/Layouts.cpp

#include "Layouts.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Log.h>

#include <imgui.h>
#include <imgui_internal.h>  // MarkIniSettingsDirty()

namespace Editor
{
	Layouts::Layouts() : m_Files(NamedFiles::GetUserFolder("layouts"), ".layout.json") {}

	void Layouts::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Layouts", Options)
			.NotInInspector()
			.Field("Current", &LayoutOptions::Current);
	}

	bool Layouts::DrawMenu(const OpenPanels& open)
	{
		bool wantsDefault = false;
		if (ImGui::BeginMainMenuBar())
		{
			if (ImGui::BeginMenu("Window"))
			{
				ImGui::Separator();
				if (ImGui::BeginMenu("Layouts"))
				{
					const std::vector<std::string> names = m_Files.List();
					wantsDefault = ImGui::MenuItem("Default", nullptr, Options.Current.empty());
					for (const std::string& name : names)
					{
						if (!ImGui::MenuItem(name.c_str(), nullptr, name == Options.Current)) continue;
						Layout layout;
						if (ReadLayout(m_Files.Find(name), layout))
						{
							m_Next = layout;
							Options.Current = name;
						}
						else
							VP_WARN("The file of the layout \"{}\" is broken", name);
					}
					ImGui::Separator();
					if (!Options.Current.empty() && ImGui::MenuItem(("Save \"" + Options.Current + "\"").c_str()))
						Save(Options.Current, open);
					if (ImGui::MenuItem("Save As..."))
						m_SavePopup.Open("");
					if (ImGui::BeginMenu("Delete", !names.empty()))
					{
						for (const std::string& name : names)
						{
							if (ImGui::MenuItem(name.c_str()) && m_Files.Delete(name) && name == Options.Current)
								Options.Current.clear();
						}
						ImGui::EndMenu();
					}
					ImGui::EndMenu();
				}
				ImGui::EndMenu();
			}
			ImGui::EndMainMenuBar();
		}

		if (m_SavePopup.Draw(m_Files))
		{
			Options.Current = m_SavePopup.GetName();
			Save(Options.Current, open);
		}
		return wantsDefault;
	}

	void Layouts::Save(const std::string& name, const OpenPanels& open)
	{
		WriteLayout(m_Files.GetFile(name), { open, ImGui::SaveIniSettingsToMemory() });
	}

	void Layouts::ApplyNext(OpenPanels& open)
	{
		if (!m_Next) return;
		open = m_Next->Open;
		ImGui::LoadIniSettingsFromMemory(m_Next->Places.c_str(), m_Next->Places.size());
		ImGui::MarkIniSettingsDirty();  // Its own file has the old places
		m_Next.reset();
	}
}
```

**A layout changes only when you save it.** Move panels as you like: they are still there after a restart, because ImGui has its own file. But "Work" stays as it was, and choosing it again brings it back. The other way, in which each layout follows every change, means that a panel moved by accident is moved for good.

**`m_Next` waits for the hook.** The menu is drawn in the middle of a frame. If ImGui got a new arrangement there, half of the panels would be in the old one.

**The menu "Window" already exists**, made from the table of commands. In ImGui, a second `BeginMenu()` with the same name adds to it.

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Appearance.h"
 #include "Commands.h"
 #include "Core/IdleTimer.h"
+#include "Core/Layout.h"
 #include "Core/LogHistory.h"
 #include "Core/RenderingOptions.h"
+#include "Layouts.h"
 #include "Panels/ConsolePanel.h"
 #include "Panels/PreferencesPanel.h"
 #include "Panels/ViewportPanel.h"
...
 		// Chapter 67d
 		void BetweenFrames();
 		Appearance m_Appearance;
+		Layouts m_Layouts;
 		unsigned int m_Hook = 0;

-		// Which panels are open
-		struct OpenPanels
-		{
-			bool Viewport = true;
-			bool Console = true;
-		};
 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
 		bool m_ResetLayout = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff

 	void EditorApp::BetweenFrames()
 	{
+		m_Layouts.ApplyNext(m_Open);
 		m_Appearance.ApplyStyle();
 	}

...
 		m_Console.DescribeOptions(m_File);
 		m_Idle.DescribeOptions(m_File);
 		m_Preferences.AddKeys(m_File, m_Commands);
-		m_File.AddGroup("Panels", m_Open)
-			.NotInInspector()  // The menu does it
-			.Field(ViewportPanel::Name, &OpenPanels::Viewport)
-			.Field(ConsolePanel::Name, &OpenPanels::Console);
+		m_Layouts.DescribeOptions(m_File);
+		DescribePanels(m_File, m_Open);

 		m_File.Load();
 		m_Preferences.CheckKeys(m_File);
...
 	{
 		m_Appearance.Update();
 		DrawMenuBar(m_Commands);
+		m_ResetLayout |= m_Layouts.DrawMenu(m_Open);
 		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c)
 		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured())
 			RunShortcuts(m_Commands);
...
 		if (m_ResetLayout || !ImGui::DockBuilderGetNode(space))
 		{
 			if (m_ResetLayout)
+			{
 				m_Open = {};
+				m_Layouts.Options.Current.clear();
+			}
 			m_ResetLayout = false;

 			ImGui::DockBuilderRemoveNode(space);
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
     src/Core/IdleTimer.h
+    src/Core/Layout.cpp
+    src/Core/Layout.h
     src/Core/LogHistory.cpp
     src/Core/LogHistory.h
     src/Core/NamedFiles.cpp
...
     src/EditorApp.h
     src/Appearance.cpp
     src/Appearance.h
+    src/Layouts.cpp
+    src/Layouts.h
     src/Commands.cpp
     src/Commands.h
     src/Panels/ViewportPanel.cpp
```

**Update `Tests/src/ThemeTests.cpp`:**

```diff

 #include <doctest.h>

+#include <Core/Layout.h>
 #include <Core/NamedFiles.h>
 #include <Core/Style.h>
 #include <Core/Theme.h>
...
 	CHECK_FALSE(files.Delete("Mine"));
 	CHECK_FALSE(NamedFiles(fs::path(), ".theme.json").Check("a").empty());
 }
+
+TEST_CASE("A layout brings back its panels, and closes those that it does not know")
+{
+	ThemeFolder test;
+	const fs::path file = test.Folder / "a.layout.json";
+	WriteLayout(file, { { true, false }, "[Window][Viewport]\nPos=1,2\n" });
+	Layout layout;
+	REQUIRE(ReadLayout(file, layout));
+	CHECK(layout.Open.Viewport);
+	CHECK_FALSE(layout.Open.Console);
+	CHECK(layout.Places == "[Window][Viewport]\nPos=1,2\n");
+
+	test.Write("a.layout.json", R"({ "Panels": { "Console": true }, "Layout": { "Places": "[Docking][Data]" } })");
+	REQUIRE(ReadLayout(file, layout));
+	CHECK_FALSE(layout.Open.Viewport);
+	CHECK(layout.Open.Console);
+
+	test.Write("a.layout.json", R"({ "Panels": { "Viewport": true } })");
+	CHECK_FALSE(ReadLayout(file, layout));
+	CHECK(layout.Open.Console);
+}
```

---

## Build and Run

```bash
# Windows
cmake -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
build\bin\Debug\Editor.exe

# Linux
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
./build/bin/Editor
```

### Check it

1. **Themes.** Press Ctrl+, and choose the other themes on the page **Appearance**:

   | Light | High contrast |
   |---|---|
   | ![The editor with pale gray panels and dark text. The accent is a dark mauve](../images/67d-light.png) | ![The editor with black panels, white lines and white text](../images/67d-contrast.png) |

2. **A theme of your own.** Click on **Copy...** and give it a name. The colors are no longer gray. Change **Panel**, and watch the whole editor while you pull. Then switch on **Own Accent**:

   ![The page Appearance with a copied theme. The panels are dark green, and rows, slider and check mark have an orange accent](../images/67d-appearance.png)

3. **From outside.** Open the file in a text editor. It is in `VizPsyche/Editor/themes` in the user folder. Change a number and save: the editor follows. Delete a bracket and save: the console has a warning, and the colors stay. Repair it, and all is well.
4. **Size.** Pull **Scale** to 2. Nothing happens until you let go. All letters are sharp:

   ![The upper left part of the editor with a scale of 2. Letters, spacing and tabs are twice as large, and sharp](../images/67d-scale.png)

5. **A name that is not allowed.** Copy a theme and type `con`, `a/b` or `Dark`. Each time, the window says what is wrong.
6. **Layouts.** Pull the console to the left side of the window. Choose **Window > Layouts > Save As...** and call it `Debug`. Then **Default**, and then `Debug` again:

   ![The editor with the console on the left and the viewport on the right. The menu Window is open, with the layouts Default and Debug](../images/67d-layouts.png)

7. **A saved layout is safe.** Close the console, and choose `Debug` once more. The console is back.
8. **Restart.** Theme, sizes and layout are still there.

---

## What Does It Cost?

`MakeStyle()` needs about 0.1 microseconds in a release build. In a frame of 16 milliseconds, that is nothing, so it is not worth an `if`.

The two fonts have about 200 KB together.

---

## Limits of the Method

- **The theme is for the editor only.** The Sandbox and the games keep the look of ImGui.
- **The lines in the viewport** for lights and cameras, and the overlay, have fixed colors. They are in front of the scene, and not in front of a panel.
- **Colors in a file are numbers from 0 to 1**, and not the `#B08FC0` that you know from web pages. See the first exercise.
- **The editor does not follow the system** when that changes between light and dark. GLFW cannot tell us.
- **An own accent is not checked**, except for the mark in a box. A gray accent gives a selected row that you can hardly see.
- **Floating windows** are in a layout with their place in pixels. In a much smaller main window, ImGui moves them so that a part is visible, but not more.
- **A layout that was damaged by hand** can crash the editor. We notice broken JSON. But the text of ImGui inside of it is read by ImGui, which trusts it. If a panel there belongs to a place that does not exist, that is a null pointer.
- **Hooks and `imgui_internal.h`** may change with each version of ImGui.
- **Windows.** All tests pass in a build with Clang, in Wine on Linux, and the editor runs there. We have not tried Visual Studio, a real Windows, or a move between two displays with different scales.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Something is bright pink | A color of ImGui that no name sets, perhaps after an update | Add it to `SetColors()`. The test **A theme sets each color of ImGui** gives its number |
| Everything has no size in the first frame, and ImGui complains about an "Invalid style setting" | `DpiScale` is 0 before the first frame | Use 1 in that case, as in `ApplyStyle()` |
| The interface grows with each frame | `ScaleAllSizes()` on the style that is already scaled | Begin with a new `ImGuiStyle` |
| A slider for a size jumps under the mouse | The size changes while the slider is held | Wait for `IsAnyItemActive()` to be false |
| The window for the name closes at once, or never opens | `OpenPopup()` was called inside of the menu | Remember the wish, and open it outside, as in `NamePopup::Draw()` |
| A crash when the editor closes | The hook is still there, and its application is gone | `RemoveContextHook()` in `OnDestroy()` |
| A theme is in the folder, but not in the list | Its name has a character that we do not allow, or belongs to a supplied theme | Rename the file |

---

## Milestone

**Chapter 67d Complete — Themes and Layouts**

At this point, your engine has:

**A theme with eleven names**, from which all colors of the interface are calculated.

**A test that reads for you**: whether a text can be read is a number.

**Themes as files**, changed with pickers or with a text editor, while the editor runs.

**Text in the right size** on each display.

**Layouts with names**, which stay as you have saved them.

---

## Exercises

1. **Colors as on the web.** Let a color field also accept a text such as `"#B08FC0"`. The place is the function for `glm::vec3*` in `ReadField()`, and only for fields with `Color`. *Check:* write `"Accent": "#40C080"` into a theme of your own, and the editor turns green when you save. `"#40C0"` gives a warning in the log, and the color of "dark".
2. **Show the contrast.** Write the contrast with **Panel** behind the pickers for Text, Dim Text, Accent, Warning and Error, and use the warning color if it is less than 4.5. *Check:* in a copy of "dark", make Dim Text darker. The number falls, and changes its color at 4.5.
3. **A key for the next theme.** Add a command **View > Next Theme** that goes through the list, and back to the first one after the last. *Check:* give it the key F8 in the preferences. Each press changes the theme, and after as many presses as there are themes, you are back.

---

## What's Next

The editor knows how you like to work. But it still cannot do any work: it opens the start scene of a project, and cannot save it.

**Chapter 67e: Scene Documents** gives it New, Open and Save, a mark for changes that are not saved, and a question before they are lost.

> **Next:** [Chapter 67e: Scene Documents](67e_SceneDocuments.md)

> **Previous:** [Chapter 67c: Preferences](67c_Preferences.md)

> **Index:** [Table of Contents](INDEX.md)
