\newpage

# Chapter 55b: Settings and Quality Levels

Every start of the Sandbox is the first one: the same window, the same render path, the same effects. In this chapter the engine remembers what the user chose, in a small file that people can also edit. The effects that cost the most time get four quality levels, and we measure what each level is worth.

---

## Introduction

Make the window of the Sandbox larger, choose Deferred, close the program and start it again. Everything is back at the values that are written in the code. If you develop the engine, you change the code. A player cannot do that.

**Chapter 55** gave us the place for a file: the folder of the user. What is missing is the file, and three answers:

- **What belongs into it?** The Sandbox has more than sixty controls. The color of the ground is not a setting of the user. It belongs to the scene.
- **What if the file is wrong?** People will edit it. Some of them will make mistakes.
- **What does a player do with "SSR steps: 64"?** Nothing. A player wants to choose between a fast and a beautiful picture.

**This chapter's solution** is one idea with two halves: **the program writes the file, but it does not trust it.** Every value is checked when it comes back, and no file can stop the program. For the third question, we put the values into levels.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Settings.h**, **Settings.cpp** | Plain structs for the settings, and functions that load and save them. |
| **Sandbox.settings.json** | The file, next to the log in the folder of the user. |
| **Engine** update | Loads the settings before it creates the window, saves them at the end. |
| **ShadowPass** update | The size of the shadow map can change while the program runs. |
| **SceneRenderer** update | `ApplyGraphics()` takes all graphics settings at once. |
| **SandboxApp** update | A section "Quality". The comparison of **Chapter 50** gets a section of its own. |
| **SettingsTests.cpp** | Six tests, most of them with files that are wrong. |

---

## Background

### Who decides?

There are now three opinions about the size of the window:

```mermaid
flowchart LR
    A[Defaults of the engine] --> B[CreateApplication]
    B --> C[Settings file]
    C --> D[Window]
```

Each one replaces the one before it. The engine says 800 x 800, because it has to say something. The application knows better. The user knows best.

One consequence will surprise you at least once: after the first run, a new `config.Width` in the code does nothing, because the file already has a value. A button "Reset" goes back to the code.

### What can go wrong in a number?

A library that reads JSON does not protect us from wrong values. These are results of nlohmann/json, which we use since **Chapter 55**, when we ask it directly for a value:

| In the file | We ask for | We get |
|---|---|---|
| `"1280"` | `int` | An exception |
| `-5` | `unsigned int` | 4294967291 |
| `5000000000` | `int` | Another number, without an error |
| `1280.7` | `int` | 1280 |

The exception is the friendly case: at least we notice it. So we do not ask directly. We check the type, read the number as `double`, which is large enough for all of them, compare it with the limits, and only then make an `int`.

### Levels

A quality level is a name for a set of values. Four rules make it work:

- **Medium is the picture that we have.** So nothing in the earlier chapters changes.
- **A single change leaves the level.** If you choose High and then switch off SSR, the level is called Custom.
- **The file keeps the name, the code keeps the values.** If a later version finds better values for High, everybody who chose High gets them. The single values in the file count only for Custom.
- **The render path is not a part of a level.** We saw in **Chapter 50** that it changes the cost, but almost nothing in the picture.

---

## Step 1: The Settings

**Create `VizEngine/src/VizEngine/Core/Settings.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Settings.h
// Chapter 55b: Settings and Quality Levels — what the user chose, kept in a file.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Renderer/RenderPassData.h"  // For RenderPathType

#include <filesystem>
#include <optional>

namespace VizEngine
{
	struct WindowSettings
	{
		// Smaller windows are not kept: nobody could grab them at the next start
		static constexpr int MinSize = 200;
		static constexpr int MaxSize = 16384;

		int Width = 800;
		int Height = 800;
		bool VSync = true;
	};

	enum class QualityLevel
	{
		Low,
		Medium,
		High,
		Custom  // The user has changed single values
	};

	/**
	 * What costs GPU time and does not belong to a scene.
	 */
	struct GraphicsSettings
	{
		RenderPathType Path = RenderPathType::ForwardPlus;  // Not part of a level: the picture is almost the same

		QualityLevel Level = QualityLevel::Medium;  // The values below are the ones of this level
		bool SSAO = true;
		int SSAOSamples = 16;
		bool SSR = true;
		int SSRSteps = 64;
		bool Bloom = true;
		int ShadowMapSize = 2048;

		/**
		 * Set the values of a level. Custom keeps the values as they are.
		 */
		VizEngine_API void SetLevel(QualityLevel level);
	};

	struct Settings
	{
		WindowSettings Window;
		std::optional<bool> DebugContext;  // Without an entry in the file, the build type decides (Chapter 54)
		GraphicsSettings Graphics;
	};

	/**
	 * Replace the settings that the file contains. The others keep their values.
	 * People edit this file, so a wrong value is a warning and never the end of the program.
	 */
	VizEngine_API void LoadSettings(const std::filesystem::path& file, Settings& settings);

	VizEngine_API void SaveSettings(const std::filesystem::path& file, const Settings& settings);
}
```

**`std::optional<bool>`** has three states: true, false, and "nobody said anything". We need the third one for the debug context. The debug and the release build share one file. If we always saved the value, one start of the debug build would switch on the debug context in the release build and spoil its times. So the entry is there only if somebody writes it by hand.

**The functions do not belong to a class.** Settings are data, and everybody may read and copy them.

**Create `VizEngine/src/VizEngine/Core/Settings.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Settings.cpp

#include "Settings.h"
#include "Paths.h"
#include "VizEngine/Log.h"

#include "json.hpp"  // Comes with tinygltf

#include <algorithm>
#include <fstream>
#include <iterator>

namespace fs = std::filesystem;
using json = nlohmann::ordered_json;  // Keeps the order in which we add the entries

namespace VizEngine
{
	// The words in the file, in the order of the enums
	static const char* const s_PathNames[] = { "Forward", "Forward+", "Deferred" };
	static const char* const s_LevelNames[] = { "Low", "Medium", "High", "Custom" };

	void GraphicsSettings::SetLevel(QualityLevel level)
	{
		Level = level;
		if (level == QualityLevel::Custom)
			return;

		const bool low = level == QualityLevel::Low;
		const bool high = level == QualityLevel::High;
		SSAO = true;
		SSAOSamples = low ? 8 : 16;  // More cost time, and nobody sees them after the blur
		SSR = !low;
		SSRSteps = high ? 128 : 64;
		Bloom = true;
		ShadowMapSize = low ? 1024 : high ? 4096 : 2048;
	}
```

**`ordered_json`** keeps our order. The normal type sorts the entries by their names, and then `height` would come before `width`.

**The names** are words and not numbers, because a person reads the file. A number would also change its meaning if we ever add a render path in the middle of the enum.

**The values of the levels** come from a measurement, see "What does it cost?".

**Continue `VizEngine/src/VizEngine/Core/Settings.cpp`:**

```cpp

	// =========================================================================
	// Reading: each function changes the value only if the entry makes sense.
	// A missing entry is no mistake, the file can be older than the setting
	// =========================================================================
	template <typename Bool>  // bool or std::optional<bool>
	static void Read(const json& object, const char* key, Bool& value)
	{
		const auto entry = object.find(key);
		if (entry == object.end()) return;

		if (entry->is_boolean())
			value = entry->template get<bool>();
		else
			VP_CORE_WARN("Settings: \"{}\" must be true or false, not {}", key, entry->dump());
	}

	static void Read(const json& object, const char* key, int& value, int min, int max)
	{
		const auto entry = object.find(key);
		if (entry == object.end()) return;

		if (!entry->is_number_integer())
		{
			VP_CORE_WARN("Settings: \"{}\" must be a whole number, not {}", key, entry->dump());
			return;
		}

		// A double holds every number of the file. As an int, a large one would become a different one
		const double number = entry->get<double>();
		value = static_cast<int>(std::clamp<double>(number, min, max));
		if (value != number)
			VP_CORE_WARN("Settings: \"{}\" is {}, the nearest possible value is {}", key, entry->dump(), value);
	}

	// An enum, as one of its names
	template <typename Enum, size_t Count>
	static void Read(const json& object, const char* key, Enum& value, const char* const (&names)[Count])
	{
		const auto entry = object.find(key);
		if (entry == object.end()) return;

		const auto name = std::find(std::begin(names), std::end(names), *entry);
		if (name != std::end(names))
			value = static_cast<Enum>(name - std::begin(names));
		else
			VP_CORE_WARN("Settings: \"{}\" cannot be {}", key, entry->dump());
	}

	// A group of entries. Empty if it is missing
	static json ReadGroup(const json& object, const char* key)
	{
		const auto entry = object.find(key);
		if (entry != object.end() && entry->is_object())
			return *entry;

		if (entry != object.end())
			VP_CORE_WARN("Settings: \"{}\" must be a group in braces, not {}", key, entry->dump());
		return json::object();
	}
```

All four functions work in the same way. The value already has its default when they are called, and they change it only if the entry is good. So there is no code for "use the default": it is what happens if we do nothing.

**A number outside its limits** becomes the nearest limit, because we can guess what the person wanted. For a wrong type we cannot.

**The template for `bool`** also accepts the `std::optional<bool>` of the debug context. A wrong entry leaves it empty.

**Continue `VizEngine/src/VizEngine/Core/Settings.cpp`:**

```cpp

	void LoadSettings(const fs::path& file, Settings& settings)
	{
		std::error_code error;
		if (!fs::is_regular_file(file, error))
			return;  // The first start

		std::ifstream stream(file);
		const json root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
		stream.close();
		if (!root.is_object())
		{
			// Somebody may have worked on it, so keep it. We would write over it at the end
			fs::path broken = file;
			broken.replace_extension(".broken.json");
			fs::rename(file, broken, error);
			VP_CORE_WARN("{} is not a valid JSON object. It is now called {}, and all settings have their default values",
				Paths::ToUtf8(file), Paths::ToUtf8(broken.filename()));
			return;
		}

		const json window = ReadGroup(root, "window");
		Read(window, "width", settings.Window.Width, WindowSettings::MinSize, WindowSettings::MaxSize);
		Read(window, "height", settings.Window.Height, WindowSettings::MinSize, WindowSettings::MaxSize);
		Read(window, "vsync", settings.Window.VSync);

		Read(root, "debugContext", settings.DebugContext);

		GraphicsSettings& graphics = settings.Graphics;
		const json group = ReadGroup(root, "graphics");
		Read(group, "path", graphics.Path, s_PathNames);
		Read(group, "level", graphics.Level, s_LevelNames);
		if (graphics.Level == QualityLevel::Custom)
		{
			Read(group, "ssao", graphics.SSAO);
			Read(group, "ssaoSamples", graphics.SSAOSamples, 1, 64);
			Read(group, "ssr", graphics.SSR);
			Read(group, "ssrSteps", graphics.SSRSteps, 1, 256);
			Read(group, "bloom", graphics.Bloom);
			Read(group, "shadowMapSize", graphics.ShadowMapSize, 256, 8192);
		}
		graphics.SetLevel(graphics.Level);  // The levels are in the code, so a new version can improve them
	}
```

**A broken file** gets another name. If we only used the defaults, we would write them over the file at the end. One forgotten comma, and an hour of careful editing is gone.

**`stream.close()`** comes before the renaming, because Windows does not rename an open file.

**`SetLevel()` in the last line** makes the third rule true. For Custom it does nothing.

**Continue `VizEngine/src/VizEngine/Core/Settings.cpp`:**

```cpp

	void SaveSettings(const fs::path& file, const Settings& settings)
	{
		if (file.empty())
			return;  // No user folder (Chapter 55)

		json root;
		root["window"] = {
			{ "width", settings.Window.Width },
			{ "height", settings.Window.Height },
			{ "vsync", settings.Window.VSync }
		};
		if (settings.DebugContext)
			root["debugContext"] = *settings.DebugContext;

		const GraphicsSettings& graphics = settings.Graphics;
		root["graphics"] = {
			{ "path", s_PathNames[static_cast<int>(graphics.Path)] },
			{ "level", s_LevelNames[static_cast<int>(graphics.Level)] },
			{ "ssao", graphics.SSAO },
			{ "ssaoSamples", graphics.SSAOSamples },
			{ "ssr", graphics.SSR },
			{ "ssrSteps", graphics.SSRSteps },
			{ "bloom", graphics.Bloom },
			{ "shadowMapSize", graphics.ShadowMapSize }
		};

		// First into a second file: if this fails halfway, the old settings are still there
		fs::path temporary = file;
		temporary += ".tmp";
		std::ofstream stream(temporary);
		stream << root.dump(2) << '\n';
		stream.close();

		std::error_code error;
		if (stream)
			fs::rename(temporary, file, error);
		if (!stream || error)
			VP_CORE_WARN("Cannot save the settings to {}", Paths::ToUtf8(file));
	}
}
```

**Why two files?** Writing is not one step. The system creates an empty file and then fills it. If the computer loses its power in between, half a file is left, and the old one is gone. Renaming is one step: at any moment, the name belongs either to the old file or to the new one.

### Tests

**Create `Tests/src/SettingsTests.cpp`:**

```cpp
// Tests/src/SettingsTests.cpp
// Chapter 55b: Settings and Quality Levels — whatever is in the file, the program gets values it can use.

#include <doctest.h>

#include <VizEngine/Core/Settings.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

namespace fs = std::filesystem;
using namespace VizEngine;

// A settings file in a folder of its own. The folder is deleted at the end of each test
struct SettingsFile
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheSettingsTests";
	fs::path File = Folder / "Test.settings.json";

	SettingsFile()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder);
	}
	~SettingsFile() { fs::remove_all(Folder); }

	Settings Load(const std::string& text)
	{
		std::ofstream(File) << text;
		Settings settings;
		LoadSettings(File, settings);
		return settings;
	}
};

TEST_CASE("Settings survive the way through the file")
{
	SettingsFile test;
	Settings settings;
	settings.Window = { 1600, 900, false };
	settings.DebugContext = true;
	settings.Graphics = { RenderPathType::Deferred, QualityLevel::Custom, false, 24, false, 100, false, 1024 };
	SaveSettings(test.File, settings);

	Settings loaded;
	LoadSettings(test.File, loaded);
	CHECK(loaded.Window.Width == 1600);
	CHECK(loaded.Window.Height == 900);
	CHECK_FALSE(loaded.Window.VSync);
	CHECK(loaded.DebugContext == true);
	CHECK(loaded.Graphics.Path == RenderPathType::Deferred);
	CHECK(loaded.Graphics.Level == QualityLevel::Custom);
	CHECK_FALSE(loaded.Graphics.SSAO);
	CHECK(loaded.Graphics.SSAOSamples == 24);
	CHECK_FALSE(loaded.Graphics.SSR);
	CHECK(loaded.Graphics.SSRSteps == 100);
	CHECK_FALSE(loaded.Graphics.Bloom);
	CHECK(loaded.Graphics.ShadowMapSize == 1024);

	// Only the file itself is left, not the second one
	CHECK(std::distance(fs::directory_iterator(test.Folder), fs::directory_iterator()) == 1);
}

TEST_CASE("Missing entries keep the values of the application")
{
	SettingsFile test;
	Settings settings;
	settings.Window.Width = 1000;
	LoadSettings(test.File, settings);  // No file at all
	CHECK(settings.Window.Width == 1000);

	settings = test.Load(R"({ "window": { "height": 700 } })");
	CHECK(settings.Window.Width == 800);
	CHECK(settings.Window.Height == 700);
	CHECK_FALSE(settings.DebugContext.has_value());
	CHECK(settings.Graphics.Level == QualityLevel::Medium);
}

TEST_CASE("A number is moved into its limits, everything else that is wrong is ignored")
{
	SettingsFile test;
	const auto width = [&](const std::string& value)
	{
		return test.Load(R"({ "window": { "width": )" + value + " } }").Window.Width;
	};

	CHECK(width("1280") == 1280);
	CHECK(width("-5") == WindowSettings::MinSize);
	CHECK(width("5000000000") == WindowSettings::MaxSize);            // Does not fit into an int
	CHECK(width("18446744073709551615") == WindowSettings::MaxSize);  // Would be -1
	CHECK(width("1280.7") == 800);
	CHECK(width("\"1280\"") == 800);
	CHECK(width("null") == 800);
}

TEST_CASE("Wrong types and names do not disturb the other entries")
{
	SettingsFile test;
	const Settings settings = test.Load(
		R"({ "window": 5, "debugContext": "yes", "graphics": { "path": "Raytracing", "level": 3, "ssao": 1, "path2": 0 } })");
	CHECK(settings.Window.Width == 800);
	CHECK_FALSE(settings.DebugContext.has_value());
	CHECK(settings.Graphics.Path == RenderPathType::ForwardPlus);
	CHECK(settings.Graphics.Level == QualityLevel::Medium);
	CHECK(settings.Graphics.SSAO);

	CHECK(test.Load(R"({ "window": { "width": "wide", "height": 700 } })").Window.Height == 700);
}

TEST_CASE("A file that is no JSON object is put aside")
{
	SettingsFile test;
	for (const char* text : { "", "{ \"window\": ", "[1, 2]", "{ \"window\": { \"width\": 1e400 } }" })
	{
		CAPTURE(text);
		CHECK(test.Load(text).Window.Width == 800);
		CHECK_FALSE(fs::exists(test.File));
		CHECK(fs::exists(test.Folder / "Test.settings.broken.json"));
		fs::remove(test.Folder / "Test.settings.broken.json");
	}
}

TEST_CASE("Single values count only with the level Custom")
{
	SettingsFile test;
	GraphicsSettings low;
	low.SetLevel(QualityLevel::Low);

	CHECK(test.Load(R"({ "graphics": { "level": "Low", "ssaoSamples": 50 } })").Graphics.SSAOSamples == low.SSAOSamples);
	CHECK(test.Load(R"({ "graphics": { "level": "Custom", "ssaoSamples": 50 } })").Graphics.SSAOSamples == 50);
	CHECK(test.Load(R"({ "graphics": { "ssaoSamples": 50 } })").Graphics.SSAOSamples == 16);
}
```

`1e400` in the last group of broken files is correct JSON, but larger than any `double`. The library reports it as an error of the whole file, and so we put the file aside.

Add the new files.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Model.cpp
     src/VizEngine/Core/Input.cpp
     src/VizEngine/Core/Paths.cpp
+    src/VizEngine/Core/Settings.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/Material.h
     src/VizEngine/Core/Input.h
     src/VizEngine/Core/Paths.h
+    src/VizEngine/Core/Settings.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/TransformTests.cpp
     src/SceneTests.cpp
     src/PathsTests.cpp
+    src/SettingsTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Engine.h"
 #include "VizEngine/Log.h"
 #include "VizEngine/Core/Paths.h"
+#include "VizEngine/Core/Settings.h"

 // Subsystems accessible to applications
 #include "VizEngine/GUI/UIManager.h"
```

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

---

## Step 2: The Engine Remembers

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // VizEngine/src/VizEngine/Engine.h
 // Chapter 54: Debug and Release Builds — result of Run(), debug context.
+// Chapter 55b: Settings and Quality Levels — loads the settings before the window, saves them at the end.

 #pragma once

...
 #include <memory>
 #include <cstdint>
 #include "Core.h"
+#include "Core/Settings.h"

 namespace VizEngine
 {
...
 	/**
 	 * Configuration for the Engine.
 	 * Pass to CreateApplication() to customize window and rendering settings.
+	 * The settings file of the user comes after it and can replace Width, Height, VSync,
+	 * GraphicsDebug and Graphics (Chapter 55b).
 	 */
 	struct EngineConfig
 	{
...
 		uint32_t Width = 800;
 		uint32_t Height = 800;
 		bool VSync = true;
+		GraphicsSettings Graphics;  // Chapter 55b

 		// Let OpenGL report mistakes (Chapter 54). A release build can switch it on too
 #ifdef VP_DEBUG_BUILD
...
 		bool HasDebugContext() const { return m_HasDebugContext; }

 		/**
+		 * The settings of the user (Chapter 55b). The engine saves them when the program ends.
+		 */
+		const Settings& GetSettings() const { return m_Settings; }
+
+		/**
+		 * To change the graphics settings. The engine only keeps them, so give them to
+		 * SceneRenderer::ApplyGraphics() too.
+		 */
+		GraphicsSettings& GetGraphicsSettings() { return m_Settings.Graphics; }
+
+		void SetVSync(bool enable);
+
+		/**
+		 * Back to the values of CreateApplication(), also for the size of the window.
+		 */
+		void ResetSettings();
+
+		/**
 		 * Handle an event from the window system.
 		 * Routes to the application's OnEvent handler.
 		 */
...
 		 */
 		void Shutdown();

+		void RememberWindowSize();
+
+		// Settings (Chapter 55b)
+		Settings m_Settings;
+		Settings m_DefaultSettings;
+
 		// Subsystems
 		std::unique_ptr<GLFWManager> m_Window;
 		std::unique_ptr<Renderer> m_Renderer;
```

`EngineConfig` gets the graphics settings too, so an application can have defaults of its own.

**Why two functions to get the settings?** If you change the size of the window in the struct, nothing happens to the window. So `GetSettings()` is `const`. The graphics settings are different: the engine does not use them at all, it only keeps them for the application.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "OpenGL/ErrorHandling.h"
 #include "GUI/UIManager.h"
 #include "Core/Input.h"
+#include "Core/Paths.h"
+#include "Events/ApplicationEvent.h"
 #include "Renderer/MaterialFactory.h"

 #include <glad/glad.h>
 #include <GLFW/glfw3.h>

+#include <algorithm>
 #include <exception>

 namespace VizEngine
...

 		VP_CORE_INFO("Initializing Engine...");

+		// The application chooses the defaults, the file of the user replaces them (Chapter 55b)
+		m_DefaultSettings.Window = { static_cast<int>(config.Width), static_cast<int>(config.Height), config.VSync };
+		m_DefaultSettings.Graphics = config.Graphics;
+		m_Settings = m_DefaultSettings;
+		LoadSettings(Paths::GetUserFile(".settings.json"), m_Settings);
+		const bool graphicsDebug = m_Settings.DebugContext.value_or(config.GraphicsDebug);
+
 		// Create window
 		try
 		{
 			m_Window = std::make_unique<GLFWManager>(
-				config.Width,
-				config.Height,
+				m_Settings.Window.Width,
+				m_Settings.Window.Height,
 				config.Title.c_str(),
-				config.GraphicsDebug
+				graphicsDebug
 			);
 		}
 		catch (const std::exception& e)
...
 		}

 		// First of all the debug output, so that it sees every call after this one (Chapter 54)
-		if (config.GraphicsDebug)
+		if (graphicsDebug)
 			ErrorHandling::HandleErrors(config.BreakOnGraphicsError);

 		// We only asked for a debug context. This is what we got
...
 		VP_CORE_INFO("GPU: {}, debug context: {}", reinterpret_cast<const char*>(glGetString(GL_RENDERER)),
 			m_HasDebugContext ? "yes" : "no");

-		// VSync: wait for 1 screen refresh per swap, or 0 to swap immediately
-		glfwSwapInterval(config.VSync ? 1 : 0);
+		SetVSync(m_Settings.Window.VSync);

 		// OpenGL state setup
 		glEnable(GL_DEPTH_TEST);
```

**The order in `Init()`** follows from the picture above. The settings must be complete before the window exists, because its size and the debug context cannot come later.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 		return true;
 	}

+	void Engine::SetVSync(bool enable)
+	{
+		m_Settings.Window.VSync = enable;
+
+		// Wait for 1 screen refresh per swap, or 0 to swap immediately
+		glfwSwapInterval(enable ? 1 : 0);
+	}
+
+	void Engine::ResetSettings()
+	{
+		m_Settings = m_DefaultSettings;
+		SetVSync(m_Settings.Window.VSync);
+		glfwRestoreWindow(m_Window->GetWindow());  // A maximized window has no size of its own
+		glfwSetWindowSize(m_Window->GetWindow(), m_Settings.Window.Width, m_Settings.Window.Height);
+	}
+
+	// Keeps the size for the next start. Not the one of the event: on a scaled display that is
+	// the framebuffer, which is larger, so the window would grow with every start
+	void Engine::RememberWindowSize()
+	{
+		int width = 0, height = 0;
+		glfwGetWindowSize(m_Window->GetWindow(), &width, &height);
+
+		// A minimized window can have the size 0
+		const bool maximized = glfwGetWindowAttrib(m_Window->GetWindow(), GLFW_MAXIMIZED) == GLFW_TRUE;
+		if (maximized || std::min(width, height) < WindowSettings::MinSize)
+			return;
+
+		m_Settings.Window.Width = width;
+		m_Settings.Window.Height = height;
+	}
+
 	void Engine::OnEvent(Event& e)
 	{
+		if (e.GetEventType() == EventType::WindowResize)
+			RememberWindowSize();
+
 		// Give ImGui first chance to handle events
 		m_UIManager->OnEvent(e);

```

**`RememberWindowSize()`** has to answer which size is the right one:

- *Window or framebuffer?* On a display with a scale of 200 %, a window of 1280 x 720 has a framebuffer of 2560 x 1440. The event contains the framebuffer, because that is what we draw into. `glfwCreateWindow()` wants the window. If we mixed them, the window would double its size with each start.
- *Maximized?* That size belongs to the screen. We keep the last size before it.
- *Minimized?* On Windows the size is 0 then.

**One event at the start.** The Sandbox has a member with the value 1280, and so has our `MyGame`. Until now this was correct, because the window had the size that they had asked for. Now the file may say something else. We could change every application. Instead, the engine sends the event that they all understand already.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 			app->OnCreate();
 			appCreated = true;

+			// The window can have another size than the application asked for, because of the settings
+			// file or a scaled display. So tell the real size once (Chapter 55b)
+			int width = 0, height = 0;
+			glfwGetFramebufferSize(m_Window->GetWindow(), &width, &height);
+			WindowResizeEvent sizeEvent(width, height);
+			OnEvent(sizeEvent);
+
 			double prevTime = glfwGetTime();

 			// Main game loop
...
 			}
 		}

+		// Only after a normal end: the settings may be the reason for the failure (Chapter 55b)
+		if (success)
+			SaveSettings(Paths::GetUserFile(".settings.json"), m_Settings);
+
 		// Destroy the application while the OpenGL context still exists: its shaders, textures and
 		// buffers call glDelete* in their destructors
 		m_App = nullptr;
```

**Saving only after a normal end** protects the user from a trap. Imagine a shadow map so large that the driver gives up. If the engine saved it, the next start would fail as well.

Build and run. Change the size of the window, close it, and start again: the size is back.

---

## Step 3: Applying the Quality

Almost all values of a level already have a setter. Only the shadow map has a fixed size.

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/ShadowPass.h
 // Chapter 43: Encapsulates shadow map generation (extracted from SandboxApp).
+// Chapter 55b: The resolution can change at runtime.

 #pragma once

...
 		                   bool drawInstanced = true);

 		bool IsValid() const { return m_IsValid; }
+
+		/**
+		 * The next call of Process() makes the new shadow map (Chapter 55b).
+		 */
+		void SetResolution(int resolution) { m_Resolution = resolution; }
 		int GetResolution() const { return m_Resolution; }
 		std::shared_ptr<Texture> GetShadowMap() const { return m_ShadowMapDepth; }

 	private:
+		bool CreateShadowMap();
 		glm::mat4 ComputeLightSpaceMatrix(const DirectionalLight& light) const;

 		std::shared_ptr<Framebuffer> m_ShadowMapFramebuffer;
```

**Update `VizEngine/src/VizEngine/Renderer/ShadowPass.cpp`:**

```diff
 	ShadowPass::ShadowPass(int resolution)
 		: m_Resolution(resolution)
 	{
-		// Create depth texture for shadow map
-		m_ShadowMapDepth = std::make_shared<Texture>(
-			resolution, resolution,
-			GL_DEPTH_COMPONENT24,
-			GL_DEPTH_COMPONENT,
-			GL_FLOAT
-		);
-
-		// Configure for shadow sampling
-		m_ShadowMapDepth->SetWrap(GL_CLAMP_TO_BORDER, GL_CLAMP_TO_BORDER);
-		float borderColor[] = { 1.0f, 1.0f, 1.0f, 1.0f };
-		m_ShadowMapDepth->SetBorderColor(borderColor);
-
-		// Create depth-only framebuffer
-		m_ShadowMapFramebuffer = std::make_shared<Framebuffer>(resolution, resolution);
-		m_ShadowMapFramebuffer->AttachDepthTexture(m_ShadowMapDepth);
-		m_ShadowMapDepth->SetName("Shadow map");
-		m_ShadowMapFramebuffer->SetName("Shadow");
-
-		if (!m_ShadowMapFramebuffer->IsComplete())
-		{
-			VP_CORE_ERROR("ShadowPass: Framebuffer not complete!");
-			m_IsValid = false;
+		if (!CreateShadowMap())
 			return;
-		}

 		// Load shadow depth shader. The Shader constructor throws on failure, so catch it here:
 		// without it the scene still renders, just without shadows.
...
 		VP_CORE_INFO("ShadowPass created: {}x{}", resolution, resolution);
 	}

+	bool ShadowPass::CreateShadowMap()
+	{
+		// Create depth texture for shadow map
+		m_ShadowMapDepth = std::make_shared<Texture>(
+			m_Resolution, m_Resolution,
+			GL_DEPTH_COMPONENT24,
+			GL_DEPTH_COMPONENT,
+			GL_FLOAT
+		);
+
+		// Configure for shadow sampling
+		m_ShadowMapDepth->SetWrap(GL_CLAMP_TO_BORDER, GL_CLAMP_TO_BORDER);
+		float borderColor[] = { 1.0f, 1.0f, 1.0f, 1.0f };
+		m_ShadowMapDepth->SetBorderColor(borderColor);
+
+		// Create depth-only framebuffer
+		m_ShadowMapFramebuffer = std::make_shared<Framebuffer>(m_Resolution, m_Resolution);
+		m_ShadowMapFramebuffer->AttachDepthTexture(m_ShadowMapDepth);
+		m_ShadowMapDepth->SetName("Shadow map");
+		m_ShadowMapFramebuffer->SetName("Shadow");
+
+		if (!m_ShadowMapFramebuffer->IsComplete())
+		{
+			VP_CORE_ERROR("ShadowPass: Framebuffer not complete!");
+			return false;
+		}
+		return true;
+	}
+
 	ShadowData ShadowPass::Process(Scene& scene, const DirectionalLight& light, Renderer& renderer,
 	                               bool drawInstanced)
 	{
...
 			return result;
 		}

+		// Here and not in SetResolution(), so that no pass and no debug view sees an empty map (Chapter 55b)
+		if (m_ShadowMapDepth->GetWidth() != m_Resolution && !CreateShadowMap())
+		{
+			m_IsValid = false;
+			return result;
+		}
+
 		glm::mat4 lightSpaceMatrix = ComputeLightSpaceMatrix(light);

 		renderer.PushViewport();
```

The code for the texture moves from the constructor into a function, with `m_Resolution` instead of the parameter.

**`SetResolution()` only writes down a number.** The user changes it in the middle of a frame, while ImGui is collecting its widgets. A new shadow map at this moment would have no content yet, and the debug views would show whatever is in the memory. In `Process()`, the new map is filled immediately.

The shaders need no change. The filter from **Chapter 29** asks for the size with `textureSize()`.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 50: Can draw two render paths next to each other, and measures the passes of both.
 // Chapter 51: The selected object is an entity instead of an index.
 // Chapter 52: The lights come from the scene.
+// Chapter 55b: Takes the graphics settings of the user.

 #pragma once

...
 	class FullscreenQuad;
 	class PBRMaterial;
 	class Skybox;
+	struct GraphicsSettings;

 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
...
 		const char* GetRenderPathName() const;

 		/**
+		 * Use the graphics settings of the user (Chapter 55b). Call it at the start and when they change.
+		 * The setters below stay free for experiments, which nobody saves.
+		 */
+		void ApplyGraphics(const GraphicsSettings& settings);
+
+		/**
+		 * False if a setter, or a path that does not load, has changed one of the values since then.
+		 */
+		bool UsesGraphics(const GraphicsSettings& settings) const;
+
+		/**
 		 * Handle window resize.
 		 */
 		void OnResize(int width, int height);
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "VizEngine/Core/Camera.h"
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Mesh.h"
+#include "VizEngine/Core/Settings.h"
 #include "VizEngine/Renderer/Skybox.h"
 #include "VizEngine/Log.h"

...
 		VP_CORE_INFO("Render path switched to: {}", m_ActivePath->GetName());
 	}

+	void SceneRenderer::ApplyGraphics(const GraphicsSettings& settings)
+	{
+		SetRenderPath(settings.Path);
+		m_EnableSSAO = settings.SSAO;
+		m_SSAO->SetSampleCount(settings.SSAOSamples);
+		m_EnableSSR = settings.SSR;
+		m_SSR->SetStepCount(settings.SSRSteps);
+		m_PostProcess->SetEnableBloom(settings.Bloom);
+		m_ShadowPass->SetResolution(settings.ShadowMapSize);
+	}
+
+	bool SceneRenderer::UsesGraphics(const GraphicsSettings& settings) const
+	{
+		return m_CurrentPathType == settings.Path
+			&& m_EnableSSAO == settings.SSAO
+			&& m_SSAO->GetSampleCount() == settings.SSAOSamples
+			&& m_EnableSSR == settings.SSR
+			&& m_SSR->GetStepCount() == settings.SSRSteps
+			&& m_PostProcess->GetEnableBloom() == settings.Bloom
+			&& m_ShadowPass->GetResolution() == settings.ShadowMapSize;
+	}
+
 	std::unique_ptr<RenderPath> SceneRenderer::CreatePath(RenderPathType& type) const
 	{
 		std::unique_ptr<RenderPath> path;
```

We call `ApplyGraphics()` when something has changed, not in every frame. Otherwise the sections "SSAO" and "SSR" would do nothing: whatever you set there would be gone in the next frame.

---

## Step 4: The Section "Quality"

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		if (auto* postProcess = m_SceneRenderer->GetPostProcess())
 			postProcess->SetColorGradingLUT(CreateTealOrangeLUT());

+		// Render path and quality level, as the user left them (Chapter 55b)
+		m_SceneRenderer->ApplyGraphics(VizEngine::Engine::Get().GetGraphicsSettings());
+
 		VP_INFO("Scene Renderer initialized: {}", m_SceneRenderer->GetRenderPathName());

 		// =========================================================================
...
 		uiManager.SetNextWindowPlace(10.0f, 10.0f, 380.0f, 700.0f);
 		uiManager.StartWindow("Settings");
 		uiManager.Text("F1 stats, F2 compare, F3 debug views");
-		section("Render Path", &Sandbox::DrawRenderPath, true);
+		section("Quality", &Sandbox::DrawQuality, true);
+		section("Comparison", &Sandbox::DrawComparison);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
 		section("Lighting", &Sandbox::DrawLighting);
 		section("Scene Controls", &Sandbox::DrawSceneControls);
```

The old section "Render Path" had two jobs: it chose the path, and it compared two of them. The first one is a setting now, the second one stays an experiment. So we split it.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			ssr->SetThickness(thickness);
 	}

-	// Path selection (Chapter 46) and comparison (Chapter 50)
-	void DrawRenderPath(VizEngine::UIManager& uiManager)
-	{
-		const char* const paths[] = { "Forward", "Forward+", "Deferred" };
-		int path = static_cast<int>(m_SceneRenderer->GetRenderPathType());
-		if (uiManager.Combo("Path", &path, paths, 3))
-			m_SceneRenderer->SetRenderPath(static_cast<VizEngine::RenderPathType>(path));
-
+	// The settings that the engine saves (Chapter 55b). The other sections are for experiments
+	void DrawQuality(VizEngine::UIManager& uiManager)
+	{
+		auto& engine = VizEngine::Engine::Get();
+		VizEngine::GraphicsSettings& graphics = engine.GetGraphicsSettings();
+		bool changed = false;
+
+		const char* const paths[] = { "Forward", "Forward+", "Deferred" };
+		int path = static_cast<int>(graphics.Path);
+		if (uiManager.Combo("Path", &path, paths, 3))
+		{
+			graphics.Path = static_cast<VizEngine::RenderPathType>(path);
+			changed = true;
+		}
+
+		const char* const levels[] = { "Low", "Medium", "High", "Custom" };
+		int level = static_cast<int>(graphics.Level);
+		if (uiManager.Combo("Level", &level, levels, 4))
+		{
+			graphics.SetLevel(static_cast<VizEngine::QualityLevel>(level));
+			changed = true;
+		}
+
+		// Whoever changes a single value leaves the level
+		bool custom = uiManager.Checkbox("SSAO", &graphics.SSAO);
+		custom |= uiManager.SliderInt("SSAO Samples", &graphics.SSAOSamples, 1, VizEngine::SSAOEffect::MaxSamples);
+		custom |= uiManager.Checkbox("SSR", &graphics.SSR);
+		custom |= uiManager.SliderInt("SSR Steps", &graphics.SSRSteps, 8, 256);
+		custom |= uiManager.Checkbox("Bloom", &graphics.Bloom);
+
+		const char* const sizes[] = { "1024", "2048", "4096" };
+		int size = graphics.ShadowMapSize <= 1024 ? 0 : graphics.ShadowMapSize <= 2048 ? 1 : 2;
+		if (uiManager.Combo("Shadow Map", &size, sizes, 3))
+		{
+			graphics.ShadowMapSize = 1024 << size;
+			custom = true;
+		}
+		if (custom)
+			graphics.Level = VizEngine::QualityLevel::Custom;
+
+		bool vsync = engine.GetSettings().Window.VSync;
+		if (uiManager.Checkbox("VSync", &vsync))
+			engine.SetVSync(vsync);
+
+		if (uiManager.Button("Reset"))
+		{
+			engine.ResetSettings();
+			changed = true;
+		}
+
+		if (changed || custom)
+			m_SceneRenderer->ApplyGraphics(graphics);
+		else if (!m_SceneRenderer->UsesGraphics(graphics))
+			uiManager.Text("Another section has changed the picture");
+	}
+
+	// Two render paths in one picture (Chapter 50)
+	void DrawComparison(VizEngine::UIManager& uiManager)
+	{
 		bool compare = m_SceneRenderer->GetEnableComparison();
 		if (uiManager.Checkbox("Compare", &compare))
 			m_SceneRenderer->SetEnableComparison(compare);
...
 			m_SceneRenderer->SetSeam(seam);

 		uiManager.Text("Side B, right of the seam:");
+		const char* const paths[] = { "Forward", "Forward+", "Deferred" };
 		int comparePath = static_cast<int>(m_SceneRenderer->GetComparePathType());
 		if (uiManager.Combo("Path B", &comparePath, paths, 3))
 			m_SceneRenderer->SetComparePath(static_cast<VizEngine::RenderPathType>(comparePath));
```

**`custom |= ...`** must not be `custom = custom || ...`. The second one stops at the first true value, and then the widgets after it would not be drawn in this frame.

**The last line** is the price for keeping the old sections. SSAO can now be switched in two places, and only one of them is saved. If the values differ, the section says so.

One more detail. If you hold Ctrl and click on a slider, ImGui lets you type a number, and it accepts every number. Until now that did no harm, because the setters have limits. Now the number would land in the file.

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff

 	bool UIManager::SliderInt(const char* label, int* value, int min, int max)
 	{
-		return ImGui::SliderInt(label, value, min, max);
+		// AlwaysClamp: Ctrl and a click allow typing a number, also one outside the limits (Chapter 55b)
+		return ImGui::SliderInt(label, value, min, max, "%d", ImGuiSliderFlags_AlwaysClamp);
 	}

 	bool UIManager::Selectable(const char* label, bool selected)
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

1. **The section.** Choose High, then switch the shadow map to 1024. The level becomes Custom:

   ![The section Quality with the path Forward+, the level Custom, SSAO with 16 samples, SSR with 128 steps, bloom, and a shadow map of 1024](../images/55b-quality.png)

2. **Restart.** Close the window and start again. The section shows the same values. The file is in the folder of the user from **Chapter 55**, as `Sandbox.settings.json`.
3. **The levels.** Look at the gold sphere and at the edges of the shadows:

   | Low | Medium | High |
   |---|---|---|
   | ![The gold sphere without the reflections of the objects near it, and shadows with soft, coarse edges](../images/55b-low.png) | ![The gold sphere reflects the bright ground and the objects around it, and the edges of the shadows are clearer](../images/55b-medium.png) | ![Like Medium, with sharper edges of the shadows](../images/55b-high.png) |

4. **Edit the file.** Close the program and write nonsense into it. Then destroy it completely:

   ![Terminal: a settings file with wrong values gives one warning for each of them. A file with only half of its content gets the name Sandbox.settings.broken.json](../images/55b-broken.png)

   The Sandbox starts each time.
5. **Reset** brings back the size from `CreateApplication()`, also for a maximized window.

---

## What does it cost?

GPU times in milliseconds, measured on an NVIDIA GeForce RTX 5080 with Forward+ at 3840 x 2160, with the camera at its start position:

| | SSAO | SSR | Shadow | Whole frame |
|---|---|---|---|---|
| **Low**: SSAO 8, no SSR, shadow map 1024 | 0.67 | 0 | 0.01 | 1.7 |
| **Medium**: SSAO 16, SSR 64, shadow map 2048 | 1.16 | 2.16 | 0.02 | 4.3 |
| **High**: SSAO 16, SSR 128, shadow map 4096 | 1.17 | 3.68 | 0.05 | 5.9 |

We began with 32 samples for SSAO in High. Twice the samples must be better, so we thought. Then we compared the pictures:

- **SSAO with 32 or 64 samples** never differs from 16 by more than 5 of 255 in any pixel. The blur of **Chapter 48** hides the difference, and it would cost one more millisecond. So High keeps 16. The same is true for 8, and that is why Low can use it.
- **SSR with 128 steps** corrects few pixels, but clearly. We used 256 steps as the best possible picture. With 64 steps, up to 0.1 % of the pixels were visibly different from it, the worst one by 80 of 255. With 128 steps, about a quarter of them were left. Those are the places where a long step jumps over a thin object.
- **SSR on or off** is the largest difference between the levels, in the time and in the picture.
- **The shadow map** takes almost no time on this GPU. It takes memory: 4, 16 and 64 MB. The larger one gives sharper edges.

The rule that we follow: a level has to be clearly cheaper or visibly better. A value that is neither does not belong into it. On your GPU and with your scene the numbers will differ, so measure again before you choose your own.

---

## Limits of the Method

- **A crash loses the changes** since the start, because we save only at the end.
- **Changes in an editor** while the program runs are overwritten when it ends.
- **Entries that we do not know** are lost when the file is saved. This also happens if you start an older version of the program.
- **Two running programs**: the last one that ends wins.
- **The levels do not know your GPU.** Everybody starts with Medium.
- **Smaller shadow maps** need more bias to avoid stripes. At 1024 we saw none, but our bias is a fixed number, and another scene can need more.
- **Scaled displays**: we wrote the code for them by the documentation of GLFW, but could not try it.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A new `config.Width` has no effect | The file already has a value, and it wins | Press Reset, or delete the file |
| Single values in the file are ignored | The level is not Custom | Set `"level": "Custom"` |
| The window grows with every start | The size of the framebuffer was saved | Use `glfwGetWindowSize()` |
| The picture has the wrong size after a restart | The application uses its own numbers and ignores the resize event | Handle `WindowResizeEvent` in `OnEvent()` |
| The sections SSAO and SSR do nothing | `ApplyGraphics()` runs in every frame | Call it only after a change |
| Widgets flicker while you drag a slider | `custom = custom \|\| ...` skips the widgets after it | Use `custom \|= ...` |
| Nothing is saved | The program ended with an exception, or there is no folder of the user | Look into the log |
| The debug context is off in the debug build | Somebody wrote `debugContext` into the file | Delete the entry |

---

## Milestone

**Chapter 55b Complete — Settings and Quality Levels**

At this point, your engine has:

**A memory**: window, VSync, render path and quality survive the end of the program.

**A file that cannot hurt it.** Every value is checked, and a broken file is kept for its owner.

**Three quality levels and Custom**, with values that come from measurements.

**A shadow map whose size can change** while the program runs.

**Six more tests.**

---

## Exercises

1. **Safe from a crash.** Save the settings two seconds after the last change, and not only at the end. *Check:* change the quality level, wait, and end the program by force. The next start has the new level. While you drag a slider, the file must not be written in every frame.
2. **Keep what you do not know.** Our program throws away entries that it does not know. Keep them when you save. *Check:* write a test: load a file with an entry `"future": 1`, save the settings, and read the file again. The entry is still there, and the known entries have the new values.

---

## What's Next

The engine knows where its files are, but it loads them carelessly. Whoever loads the same model twice has it twice in memory, and nobody can say what an object is made of.

**Chapter 56: Asset Manager** loads everything once, gives everybody the same one, and gives it a name.

> **Next:** [Chapter 56: Asset Manager](56_AssetManager.md)

> **Previous:** [Chapter 55: Projects and Paths](55_ProjectsAndPaths.md)

> **Index:** [Table of Contents](INDEX.md)
