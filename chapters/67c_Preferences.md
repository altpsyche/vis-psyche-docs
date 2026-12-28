\newpage

# Chapter 67c: Preferences

The editor of the last chapter flies at one speed, forgets where you were, and opens a panel again that you have closed. In this chapter, it gets a window with options, and keeps them. We do not write that window option by option. We describe each option in one line, and the window, the file, the search and the reset button come from the description.

---

## Introduction

Start the editor, fly to the back wall of the scene, turn the wheel until the speed is right, and close the console. Then restart the editor. The camera is at the start, the speed is 5 m/s, and the console is back.

One `bool` that is saved is no work. But think about what each option needs:

- a widget, with limits
- an entry in a file, for writing and for reading
- a check, because people edit such files by hand
- a default, and a way back to it
- a sentence that explains it

That makes five places for each option. The engine's own settings (**Chapter 55b**) are written like this, and with ten values it works. An editor soon has a hundred. Somebody will add one, and forget one of the five places.

We have solved this problem before. In **Chapter 58**, the inspector, the scene files and the copies all wanted to know the fields of a component. We described each field once, and the three of them read the description.

**This chapter's solution**: the options are described with the same fields as the components.

The idea to keep from this chapter:

> **Describe an option once. Everything that works with options reads the description, and knows no single one of them.**

---

## What We're Building

![The editor with a window called Preferences. A list on the left has the pages Camera, Viewport, Rendering, Console, Power and Keys. The page Camera is open, with ten options, and two of them have a small button with an x](../images/67c-preferences.png)

| Class / File | Description |
|---|---|
| **FieldFile** | New, in the engine. A JSON file for objects that have fields. |
| **ComponentField** update | A help text. |
| **Inspector** update | Draws fields of objects that are no components. |
| **PreferencesPanel** | New. A page for each group of options, with search and reset. |
| **CameraOptions**, **ViewportOptions**, **ConsoleOptions**, **PowerOptions** | New. Each belongs to the part that uses it. |
| **EditorCamera** update | Smooth movement. The place is kept for each scene. |
| **RenderingOptions** | New. The graphics settings of the engine, as fields. |
| **Command** update | Keys that the user can change. |
| **IdleTimer**, **Engine** update | New. The editor draws less while nothing happens. |
| **Settings** update | A maximized window stays maximized. |
| **FieldFileTests.cpp** and more tests | Five tests for the file, six for the editor. |

---

## Background

### Who owns an option?

The first idea is one large struct `Preferences` with everything in it, which each part of the editor can read. Then every part knows the options of all the others, and a new panel begins with a change in a file that belongs to nobody.

We turn it around. The camera owns the options of the camera. The console owns those of the console. The file only has pointers to them:

```mermaid
flowchart LR
    C[EditorCamera<br/>CameraOptions] --> F[FieldFile<br/>groups of fields]
    V[ViewportPanel<br/>ViewportOptions] --> F
    K[ConsolePanel<br/>ConsoleOptions] --> F
    F --> P[PreferencesPanel<br/>one page per group]
    F <--> D[Editor.preferences.json]
```

The camera reads `Options.Speed` like any other member. It does not know that there is a file, and the file does not know that this number is a speed.

### Settings and preferences

There are two files for the editor now, in the same folder. `Editor.settings.json` belongs to the engine: size of the window, render path, quality. The Sandbox and each game have such a file too. `Editor.preferences.json` belongs to the editor. The rule is simple: **each value has one owner, and only the owner saves it.**

### Smooth movement

Press W, and the camera has its full speed in the same frame. Let go, and it stands still in the next one. In a game this can be right. When you look at a scene, it is a jerk each time.

We let the velocity $v$ follow the wanted velocity $w$. The difference between them shrinks, and the larger it is, the faster:

$$v(t) = w + (v_0 - w) \, e^{-t/s}$$

In words: after the time $s$, about a third of the difference is left, and after $3s$ only 5 %.

A common way to write this is `velocity += (wanted - velocity) * 0.1f` in each frame. But "in each frame" means that it is faster on a faster computer. The exponential function gives the same result however you divide the time. For the *way*, we have to add up the velocity over the frame. There is an exact formula for this sum:

$$x(t) = x_0 + w\,t + (v_0 - w)\, s \, (1 - e^{-t/s})$$

The first part is the way with the wanted velocity. The second one is what is missing at the start, or what is too much after you have let go.

### Doing nothing

A game draws 60 pictures per second, because in each of them something is different. In an editor, you often read, think, or work in another window. The scene stands still, and the graphics card still draws the same picture 60 times. On a laptop, you can hear it.

GLFW has a second function besides `glfwPollEvents()`: `glfwWaitEventsTimeout()` sleeps until something happens, or until a time is over. The program does nothing at all in the meantime.

---

## Step 1: Fields in a File

A field needs one more thing, a sentence for people:

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 		bool Hidden = false;  // Not in the inspector, but copied and saved
 		bool Color = false;   // From 0 to 1, with a color picker (Chapter 58b)
 		std::vector<std::string> Choices = {};  // Names for the values 0, 1, 2... of an int (Chapter 58b)
+		std::string Help = {};  // Appears under the mouse (Chapter 67c)
 	};

 	// A function of a behaviour that gets a message (Chapter 66b)
...
 		{
 			Field(name, member);
 			m_Type.Fields.back().Choices = choices;
+			return *this;
+		}
+
+		// For the field before it: what it does, in a sentence (Chapter 67c)
+		ComponentBuilder& Help(const std::string& text)
+		{
+			m_Type.Fields.back().Help = text;
 			return *this;
 		}
```

`Help()` belongs to the field before it. The inspector will show these texts too, so you can add some to your components.

The code that turns a field into JSON is in `ComponentFile.cpp`, but it is only used for whole components. We open it for a single field:

**Update `VizEngine/src/VizEngine/Core/JsonFiles.h`:**

```diff

 #pragma once

+#include "VizEngine/Core/ComponentRegistry.h"
 #include "VizEngine/Core/UUID.h"
 #include "json.hpp"  // Comes with tinygltf

...
 	FileContext MakeContext(entt::registry& registry);  // With all entities of a scene
 	json WriteComponents(entt::registry& registry, entt::entity entity, FileContext& context);
 	void ReadComponents(const json& components, entt::registry& registry, entt::entity entity, const FileContext& context);
+
+	// One field of any object (Chapter 67c). Without an entry, the value stays
+	void WriteField(json& object, const ComponentField& field, const FieldValue& value);
+	void ReadField(const json& object, const ComponentField& field, const FieldValue& value);

 	// What a prefab file contains (Chapter 60). It never changes: a new version of the file is a new object
 	struct Prefab
```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
+
 #include "ComponentFile.h"
 #include "Assets.h"
 #include "ComponentRegistry.h"
...
 					std::visit(FieldReader{ field, *entry, context }, field.Get(component));
 			}
 		}
+	}
+
+	// =========================================================================
+	// One field of an object that is no component (Chapter 67c). It cannot point to an entity
+	// =========================================================================
+
+	void WriteField(json& object, const ComponentField& field, const FieldValue& value)
+	{
+		const entt::registry noEntities;
+		FileContext context;
+		std::visit(FieldWriter{ field, object, noEntities, context }, value);
+	}
+
+	void ReadField(const json& object, const ComponentField& field, const FieldValue& value)
+	{
+		const auto entry = object.find(field.Name);
+		if (entry != object.end())
+			std::visit(FieldReader{ field, *entry, FileContext() }, value);
 	}

 	// =========================================================================
```

An option can be a number, a text, a color, a choice, but not an entity of the scene. The functions work with an empty registry, in which no entity exists.

Now the file:

**Create `VizEngine/src/VizEngine/Core/FieldFile.h`:**

```cpp
// VizEngine/src/VizEngine/Core/FieldFile.h
// Chapter 67c: Preferences — a JSON file for objects that are described with fields, but are no components.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/ComponentRegistry.h"

#include <deque>
#include <filesystem>
#include <string>
#include <vector>

namespace VizEngine
{
	/** One object. Its fields are described like those of a component (Chapter 58). */
	struct FieldGroup
	{
		ComponentType Type;
		void* Object = nullptr;             // Belongs to somebody else, who keeps it as long as the file
		std::vector<std::string> Defaults;  // One text for each field
	};

	/**
	 * Keeps options for the next start. Add the groups, call Load() once, and Save() after changes.
	 */
	class VizEngine_API FieldFile
	{
	public:
		/** Without a name, nothing is read or written. */
		explicit FieldFile(std::filesystem::path file) : m_File(std::move(file)) {}

		/** @param name Appears in the file, so it must stay the same */
		template <typename Object>
		ComponentBuilder<Object> AddGroup(const std::string& name, Object& object)
		{
			return ComponentBuilder<Object>(AddGroup(name, &object).Type);
		}
		/** For fields that are not in one struct. Add them to the type. */
		FieldGroup& AddGroup(const std::string& name, void* object);

		/**
		 * The values from before the call become the defaults. Then come those of the file.
		 * People edit this file, so a wrong value is a warning, and the default stays.
		 */
		void Load();

		/** Writes only if something is different. What the file has for groups that we do not know stays there. */
		void Save() const;

		/** Values outside of the range of their field go to its nearest end. */
		void Clamp();

		bool IsDefault(const FieldGroup& group, size_t field) const;
		void Reset(FieldGroup& group, size_t field);

		std::deque<FieldGroup>& GetGroups() { return m_Groups; }

	private:
		std::filesystem::path m_File;
		std::deque<FieldGroup> m_Groups;  // Not a vector: a builder points into it
	};
}
```

**A group is a `ComponentType` and a pointer.** Most of a `ComponentType` stays empty here: nobody asks an option whether an entity has it. We use the name, the fields, and the switches `Saved` and `InInspector`. In return, `ComponentBuilder` works without a change. `AddGroup("Camera", options).Field(...)` looks like the registration of a component, because it is the same code.

**The object is not copied.** It has to live as long as the file, and must not move.

**Create `VizEngine/src/VizEngine/Core/FieldFile.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/FieldFile.cpp

#include "FieldFile.h"
#include "JsonFiles.h"
#include "Paths.h"
#include "VizEngine/Log.h"

#include <algorithm>
#include <fstream>

namespace fs = std::filesystem;

namespace VizEngine
{
	// Not an object if there is no file, or if it makes no sense
	static json ReadFile(const fs::path& file)
	{
		std::ifstream stream(file);
		return json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
	}

	static std::string ToText(const FieldGroup& group, size_t field)
	{
		json object = json::object();
		WriteField(object, group.Type.Fields[field], group.Type.Fields[field].Get(group.Object));
		return object.dump();
	}

	FieldGroup& FieldFile::AddGroup(const std::string& name, void* object)
	{
		FieldGroup& group = m_Groups.emplace_back();
		group.Type.Name = name;
		group.Object = object;
		return group;
	}

	void FieldFile::Load()
	{
		for (FieldGroup& group : m_Groups)
		{
			group.Defaults.clear();
			for (size_t i = 0; i < group.Type.Fields.size(); i++)
				group.Defaults.push_back(ToText(group, i));
		}

		std::error_code error;
		if (!fs::is_regular_file(m_File, error)) return;  // The first start

		const json root = ReadFile(m_File);
		if (!root.is_object())
		{
			// Somebody may have worked on it, so keep it. We would write over it (Chapter 55b)
			fs::path broken = m_File;
			broken.replace_extension(".broken.json");
			fs::rename(m_File, broken, error);
			VP_CORE_WARN("{} is not a valid JSON object. It is now called {}, and all values are the default ones",
				Paths::ToUtf8(m_File), Paths::ToUtf8(broken.filename()));
			return;
		}

		for (FieldGroup& group : m_Groups)
		{
			const auto object = root.find(group.Type.Name);
			if (!group.Type.Saved || object == root.end()) continue;
			if (!object->is_object())
			{
				VP_CORE_WARN("\"{}\" must be a group in braces, not {}", group.Type.Name, object->dump());
				continue;
			}
			for (const ComponentField& field : group.Type.Fields)
				ReadField(*object, field, field.Get(group.Object));
		}
		Clamp();
	}

	void FieldFile::Save() const
	{
		if (m_File.empty()) return;  // No user folder (Chapter 55)

		const json old = ReadFile(m_File);
		json root = old.is_object() ? old : json::object();
		for (const FieldGroup& group : m_Groups)
		{
			if (!group.Type.Saved) continue;
			json& object = root[group.Type.Name];
			if (!object.is_object())
				object = json::object();
			for (const ComponentField& field : group.Type.Fields)
				WriteField(object, field, field.Get(group.Object));
		}
		if (root != old)
			WriteJson(m_File, root);
	}

	void FieldFile::Clamp()
	{
		for (FieldGroup& group : m_Groups)
		{
			for (const ComponentField& field : group.Type.Fields)
			{
				const FieldValue value = field.Get(group.Object);
				if (int* const* number = std::get_if<int*>(&value); number && !field.Choices.empty())
					**number = std::clamp(**number, 0, static_cast<int>(field.Choices.size()) - 1);
				else if (field.Range.Min >= field.Range.Max)
					continue;  // No limits
				else if (number)
					**number = std::clamp(**number, static_cast<int>(field.Range.Min), static_cast<int>(field.Range.Max));
				else if (float* const* real = std::get_if<float*>(&value))
					**real = std::clamp(**real, field.Range.Min, field.Range.Max);
			}
		}
	}

	bool FieldFile::IsDefault(const FieldGroup& group, size_t field) const
	{
		return ToText(group, field) == group.Defaults[field];
	}

	void FieldFile::Reset(FieldGroup& group, size_t field)
	{
		const ComponentField& description = group.Type.Fields[field];
		ReadField(json::parse(group.Defaults[field]), description, description.Get(group.Object));
	}
}
```

**The defaults are not written anywhere.** They are what is in the object before the file is read, and that is what you have written in the struct: `float Speed = 5.0f;`. `Load()` notes them as text, one for each field. So `Reset()` is only reading again, from another text.

**`Clamp()`** is new for our fields. In **Chapter 58**, the range is only for the mouse, and code may set any value. That is right for a component: a light may be brighter than the slider allows. But a camera with a speed of 0 never moves again, and the user cannot see why.

**`Save()` reads the file first.** It replaces the groups that it knows, and leaves all others. This has two uses. If you go back to an older version of the editor, it will not delete the options that it has never heard of. The second use comes in Step 3.

**A broken file is renamed**, as in **Chapter 55b**. Somebody has worked on it, and has only forgotten a comma.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Behaviour.cpp
     src/VizEngine/Core/Messages.cpp
     src/VizEngine/Core/ComponentFile.cpp
+    src/VizEngine/Core/FieldFile.cpp
     src/VizEngine/Core/UUID.cpp
     src/VizEngine/Core/SceneFile.cpp
     src/VizEngine/Core/SceneRuntime.cpp
...
     src/VizEngine/Core/Messages.h
     src/VizEngine/Core/Task.h
     src/VizEngine/Core/ComponentFile.h
+    src/VizEngine/Core/FieldFile.h
     src/VizEngine/Core/UUID.h
     src/VizEngine/Core/JsonFiles.h
     src/VizEngine/Core/SceneFile.h
```

The tests write what people write into such files:

**Create `Tests/src/FieldFileTests.cpp`:**

```cpp
// Tests/src/FieldFileTests.cpp
// Chapter 67c: Preferences — options in a file, whatever people write into it.

#include <doctest.h>

#include <VizEngine/Core/FieldFile.h>

#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

namespace fs = std::filesystem;
using namespace VizEngine;

struct TestOptions
{
	float Speed = 5.0f;
	int Count = 3;
	int Color = 0;
	bool IsOn = true;
	std::string Text = "Ctrl+Q";
	glm::vec3 Place = glm::vec3(1.0f, 2.0f, 3.0f);
};

// A file in a folder of its own. The folder is deleted at the end of each test
struct OptionsFile
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheFieldFileTests";
	fs::path File = Folder / "Test.preferences.json";

	OptionsFile()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder);
	}
	~OptionsFile() { fs::remove_all(Folder); }

	void Write(const std::string& text) const { std::ofstream(File) << text; }
	std::string Read() const
	{
		std::ifstream stream(File);
		return { std::istreambuf_iterator<char>(stream), {} };
	}
};

static void Describe(FieldFile& file, TestOptions& options, const std::string& name = "Test")
{
	file.AddGroup(name, options)
		.Field("Speed", &TestOptions::Speed, { 1.0f, 10.0f }).Help("How fast")
		.Field("Count", &TestOptions::Count, { 0.0f, 5.0f })
		.Choice("Color", &TestOptions::Color, { "Red", "Green" })
		.Field("On", &TestOptions::IsOn)
		.Field("Text", &TestOptions::Text)
		.Field("Place", &TestOptions::Place);
}

TEST_CASE("Options survive the way through the file")
{
	OptionsFile test;
	TestOptions options;
	FieldFile file(test.File);
	Describe(file, options);
	file.Load();  // There is no file yet
	CHECK(options.Speed == 5.0f);
	CHECK(file.GetGroups()[0].Type.Fields[0].Help == "How fast");

	options = { 2.5f, 1, 1, false, "F5", glm::vec3(4.0f) };
	file.Save();

	TestOptions loaded;
	FieldFile second(test.File);
	Describe(second, loaded);
	second.Load();
	CHECK(loaded.Speed == 2.5f);
	CHECK(loaded.Count == 1);
	CHECK(loaded.Color == 1);
	CHECK_FALSE(loaded.IsOn);
	CHECK(loaded.Text == "F5");
	CHECK(loaded.Place == glm::vec3(4.0f));
}

TEST_CASE("Wrong options keep their default, and large ones get the limit")
{
	OptionsFile test;
	test.Write(R"({ "Test": { "Speed": 1000, "Count": -7, "Color": "Blue", "On": "yes", "Place": [1, 2] } })");
	TestOptions options;
	FieldFile file(test.File);
	Describe(file, options);
	file.Load();
	CHECK(options.Speed == 10.0f);
	CHECK(options.Count == 0);
	CHECK(options.Color == 0);
	CHECK(options.IsOn);
	CHECK(options.Place == glm::vec3(1.0f, 2.0f, 3.0f));

	options.Color = 7;  // The number of a color that does not exist
	file.Clamp();
	CHECK(options.Color == 1);
}

TEST_CASE("Reset brings back the values from before loading")
{
	OptionsFile test;
	test.Write(R"({ "Test": { "Speed": 7, "Text": "" } })");
	TestOptions options;
	options.Speed = 4.0f;
	FieldFile file(test.File);
	Describe(file, options);
	file.Load();
	FieldGroup& group = file.GetGroups()[0];
	CHECK(options.Speed == 7.0f);
	CHECK_FALSE(file.IsDefault(group, 0));
	CHECK(file.IsDefault(group, 1));

	file.Reset(group, 0);
	file.Reset(group, 4);
	CHECK(options.Speed == 4.0f);
	CHECK(options.Text == "Ctrl+Q");
	CHECK(file.IsDefault(group, 0));
}

TEST_CASE("Saving keeps what the program does not know")
{
	OptionsFile test;
	test.Write(R"({ "Other": { "A": 1 }, "Test": { "Speed": 7, "Newer": true } })");
	TestOptions options, hidden;
	FieldFile file(test.File);
	Describe(file, options);
	Describe(file, hidden, "Hidden");
	file.GetGroups()[1].Type.Saved = false;
	file.Load();
	file.Save();

	const std::string text = test.Read();
	CHECK(text.find("\"Other\"") != std::string::npos);
	CHECK(text.find("\"Newer\"") != std::string::npos);
	CHECK(text.find("\"Speed\": 7") != std::string::npos);
	CHECK(text.find("\"Hidden\"") == std::string::npos);
}

TEST_CASE("A broken file is kept under another name")
{
	OptionsFile test;
	test.Write("{ \"Test\": { \"Speed\": 7, }");
	TestOptions options;
	FieldFile file(test.File);
	Describe(file, options);
	file.Load();
	CHECK(options.Speed == 5.0f);
	CHECK_FALSE(fs::exists(test.File));
	CHECK(fs::exists(test.Folder / "Test.preferences.broken.json"));

	// Without a user folder, there is no name for the file
	FieldFile nothing{ fs::path() };
	Describe(nothing, options);
	nothing.Load();
	nothing.Save();
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/TaskTests.cpp
     src/GameLibraryTests.cpp
     src/EditorTests.cpp
+    src/FieldFileTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

---

## Step 2: The Window

The inspector can draw every type of field already. It gets a second entrance for objects without a registry, and shows the help:

**Update `VizEngine/src/VizEngine/GUI/Inspector.h`:**

```diff
 	 * The widget for one value. The registry is the one that an entity in it belongs to (Chapter 59).
 	 */
 	VizEngine_API void DrawField(UIManager& uiManager, entt::registry& registry, const ComponentField& field, const FieldValue& value);
+
+	/** The same for an object that is no component. It cannot point to an entity (Chapter 67c). */
+	VizEngine_API void DrawField(UIManager& uiManager, const ComponentField& field, const FieldValue& value);
 }
```

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
+
 #include "Inspector.h"
 #include "UIManager.h"
 #include "VizEngine/Core/Assets.h"
...
 	void DrawField(UIManager& uiManager, entt::registry& registry, const ComponentField& field, const FieldValue& value)
 	{
 		std::visit(FieldDrawer{ uiManager, registry, field }, value);
+		if (!field.Help.empty())
+			uiManager.Tooltip(field.Help);  // Chapter 67c
+	}
+
+	void DrawField(UIManager& uiManager, const ComponentField& field, const FieldValue& value)
+	{
+		entt::registry noEntities;
+		DrawField(uiManager, noEntities, field, value);
 	}

 	void DrawInspector(UIManager& uiManager, entt::registry& registry, entt::entity entity)
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 		void ErrorText(const char* fmt, ...);  // In red (Chapter 57)
 		void Separator();
 		void SameLine();
+		void Tooltip(const std::string& text);  // For the last widget, while the mouse rests on it (Chapter 67c)

 		// Input widgets
 		bool Button(const char* label);
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 		ImGui::SameLine();
 	}

+	void UIManager::Tooltip(const std::string& text)
+	{
+		ImGui::SetItemTooltip("%s", text.c_str());
+	}
+
 	bool UIManager::Button(const char* label)
 	{
 		return ImGui::Button(label);
```

The window itself has no idea what it shows:

**Create `Editor/src/Panels/PreferencesPanel.h`:**

```cpp
// Editor/src/Panels/PreferencesPanel.h
// Chapter 67c: Preferences — all options of the editor in one window.

#pragma once

#include <VizEngine/Core/FieldFile.h>

#include <imgui.h>

#include <string>

namespace Editor
{
	/**
	 * A page for each group in the file. It knows no single option, so a new one appears by itself.
	 */
	class PreferencesPanel
	{
	public:
		static constexpr const char* Name = "Preferences";

		void Draw(bool& isOpen, VizEngine::FieldFile& file);

	private:
		void DrawPage(VizEngine::FieldFile& file, VizEngine::FieldGroup& group, bool isSearch);

		std::string m_Page;       // Name of the group. Empty: the first one
		ImGuiTextFilter m_Search;
	};
}
```

**Create `Editor/src/Panels/PreferencesPanel.cpp`:**

```cpp
// Editor/src/Panels/PreferencesPanel.cpp

#include "PreferencesPanel.h"

#include <VizEngine/Engine.h>
#include <VizEngine/GUI/Inspector.h>

#include <algorithm>

namespace Editor
{
	using VizEngine::ComponentField;
	using VizEngine::FieldFile;
	using VizEngine::FieldGroup;

	void PreferencesPanel::Draw(bool& isOpen, FieldFile& file)
	{
		if (!isOpen) return;

		const float unit = ImGui::GetFontSize();
		const ImVec2 room = ImGui::GetMainViewport()->WorkSize;
		ImGui::SetNextWindowSize(ImVec2(std::min(54.0f * unit, room.x), std::min(30.0f * unit, room.y)), ImGuiCond_FirstUseEver);
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_FirstUseEver, ImVec2(0.5f, 0.5f));
		if (!ImGui::Begin(Name, &isOpen))
		{
			ImGui::End();
			return;
		}

		m_Search.Draw("Search", 16.0f * unit);
		const bool isSearch = m_Search.IsActive();

		if (ImGui::BeginChild("Pages", ImVec2(10.0f * unit, 0.0f), ImGuiChildFlags_Borders))
		{
			for (const FieldGroup& group : file.GetGroups())
			{
				if (!group.Type.InInspector) continue;
				if (m_Page.empty())
					m_Page = group.Type.Name;
				if (ImGui::Selectable(group.Type.Name.c_str(), !isSearch && m_Page == group.Type.Name))
				{
					m_Page = group.Type.Name;
					m_Search.Clear();
				}
			}
		}
		ImGui::EndChild();
		ImGui::SameLine();
		if (ImGui::BeginChild("Options", ImVec2(0.0f, 0.0f), ImGuiChildFlags_Borders))
		{
			for (FieldGroup& group : file.GetGroups())
			{
				if (group.Type.InInspector && (isSearch || m_Page == group.Type.Name))
					DrawPage(file, group, isSearch);
			}
		}
		ImGui::EndChild();
		ImGui::End();

		file.Clamp();  // Ctrl and a click on a slider allow any number
	}

	void PreferencesPanel::DrawPage(FieldFile& file, FieldGroup& group, bool isSearch)
	{
		ImGui::PushID(group.Type.Name.c_str());
		bool hasTitle = false;
		bool canReset = false;
		for (size_t i = 0; i < group.Type.Fields.size(); i++)
		{
			const ComponentField& field = group.Type.Fields[i];
			const std::string words = group.Type.Name + " " + field.Name + " " + field.Help;
			if (isSearch && !m_Search.PassFilter(words.c_str())) continue;
			if (!hasTitle)
				ImGui::SeparatorText(group.Type.Name.c_str());
			hasTitle = true;

			// The button for the default comes first. Without it, the place stays empty, so that nothing moves
			ImGui::PushID(static_cast<int>(i));
			const float size = ImGui::GetFrameHeight();
			if (file.IsDefault(group, i))
			{
				ImGui::Dummy(ImVec2(size, size));
			}
			else
			{
				canReset = true;
				if (ImGui::Button("x", ImVec2(size, size)))
					file.Reset(group, i);
				ImGui::SetItemTooltip("Back to the default");
			}
			ImGui::SameLine();

			ImGui::SetNextItemWidth(14.0f * ImGui::GetFontSize());
			VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(group.Object));
			ImGui::PopID();
		}

		if (!isSearch)
		{
			ImGui::Spacing();
			ImGui::BeginDisabled(!canReset);
			if (ImGui::Button("Reset Page"))
			{
				for (size_t i = 0; i < group.Type.Fields.size(); i++)
					file.Reset(group, i);
			}
			ImGui::EndDisabled();
		}
		ImGui::PopID();
	}
}
```

**Look for the word "camera" in this file.** It is not there. When a new panel describes its options in some later year, it gets a page here, and nobody has to open this file.

**The search looks into the help too.** You will seldom remember that an option is called "Smoothing". You look for "still", and find it, because its help text says "stands still". While there is a search, the pages are not divided: all fields that fit are in one list, and you can change them right there.

**The button for the default** is only there if the value is not the default. So you see at a glance what you have changed. Its place stays empty otherwise, or the row would jump to the side while you pull at the slider.

**`Clamp()` in each frame** is necessary because of a feature of ImGui. Ctrl and a click turn a slider into a text field, and there you can type any number.

### The first options

The camera gets a struct with everything that was a fixed number until now:

**Update `Editor/src/Core/EditorCamera.h`:**

```diff
 #pragma once

 #include <VizEngine/Core/Camera.h>
+#include <VizEngine/Core/FieldFile.h>

 namespace Editor
 {
...
 		float Wheel = 0.0f;
 	};

+	// Chapter 67c
+	struct CameraOptions
+	{
+		float Speed = 5.0f;         // Meters per second. The wheel changes it too
+		float SpeedStep = 20.0f;    // Percent
+		float FastFactor = 3.0f;
+		float Sensitivity = 1.0f;
+		bool InvertMouse = false;
+		bool SceneLens = true;      // The values below count only without it
+		float FOV = 60.0f;          // Degrees
+		float NearPlane = 0.1f;
+		float FarPlane = 1000.0f;
+	};
+
 	/**
 	 * One speed is behind everything: flying, shifting and the wheel. So a small room and a whole
 	 * street need only one setting.
...
 	class EditorCamera
 	{
 	public:
+		CameraOptions Options;
+
 		void Update(const CameraInput& input, float deltaTime);

 		/** Take the place, the direction and the lens of another camera. */
...
 		VizEngine::Camera GetCamera(float aspectRatio) const;

 		/** In meters per second. */
-		float GetSpeed() const { return m_Speed; }
+		float GetSpeed() const { return Options.Speed; }
+
+		/** Give the options and their limits to a file (Chapter 67c). */
+		void DescribeOptions(VizEngine::FieldFile& file);

 	private:
-		static constexpr float MinSpeed = 0.1f;
-		static constexpr float MaxSpeed = 200.0f;
-
 		glm::vec3 m_Position = glm::vec3(6.0f, 4.0f, -6.0f);
 		float m_Pitch = -0.44f;  // Radians. Together, it looks at the origin
 		float m_Yaw = -0.785f;
-		float m_FOV = 45.0f;     // Degrees
+
+		// Of the camera in the scene
+		float m_FOV = 45.0f;  // Degrees
 		float m_NearPlane = 0.1f;
 		float m_FarPlane = 100.0f;
-		float m_Speed = 5.0f;
 	};
 }
```

**Update `Editor/src/Core/EditorCamera.cpp`:**

```diff

 namespace Editor
 {
+	static constexpr float MinSpeed = 0.1f;
+	static constexpr float MaxSpeed = 200.0f;
+
 	void EditorCamera::Update(const CameraInput& input, float deltaTime)
 	{
 		if (input.Flying)
 		{
-			m_Yaw -= input.Turn.x * 0.003f;  // Our right side is -X, see Chapter 53
+			const float turn = 0.003f * Options.Sensitivity;
+			m_Yaw -= input.Turn.x * turn;  // Our right side is -X, see Chapter 53
 			// Straight up, left and right would have no meaning any more
-			m_Pitch = std::clamp(m_Pitch - input.Turn.y * 0.003f, -1.5f, 1.5f);
+			m_Pitch = std::clamp(m_Pitch - input.Turn.y * (Options.InvertMouse ? -turn : turn), -1.5f, 1.5f);

-			// In steps of 20 %, so that slow and fast ones feel the same
-			m_Speed = std::clamp(m_Speed * std::pow(1.2f, input.Wheel), MinSpeed, MaxSpeed);
+			// In steps of some percent, so that slow and fast ones feel the same
+			Options.Speed = std::clamp(Options.Speed * std::pow(1.0f + Options.SpeedStep / 100.0f, input.Wheel), MinSpeed, MaxSpeed);
 		}

 		const VizEngine::Camera camera = GetCamera(1.0f);
...
 			const glm::vec3 way = right * input.Direction.x + up * input.Direction.y + forward * input.Direction.z;
 			const float length = glm::length(way);
 			if (length > 0.0f)  // Two keys together are not faster than one
-				m_Position += way / std::max(length, 1.0f) * m_Speed * (input.Fast ? 3.0f : 1.0f) * deltaTime;
+				m_Position += way / std::max(length, 1.0f) * Options.Speed * (input.Fast ? Options.FastFactor : 1.0f) * deltaTime;
 		}
 		else
 		{
-			m_Position += forward * input.Wheel * m_Speed * 0.2f;
+			m_Position += forward * input.Wheel * Options.Speed * 0.2f;
 		}

 		// The scene follows the mouse, so the camera goes the other way
-		m_Position += (up * input.Shift.y - right * input.Shift.x) * m_Speed * 0.002f;
+		m_Position += (up * input.Shift.y - right * input.Shift.x) * Options.Speed * 0.002f;
 	}

 	void EditorCamera::MoveTo(const VizEngine::Camera& camera, float nearPlane, float farPlane)
...

 	VizEngine::Camera EditorCamera::GetCamera(float aspectRatio) const
 	{
-		VizEngine::Camera camera(m_FOV, aspectRatio, m_NearPlane, m_FarPlane);
+		VizEngine::Camera camera = Options.SceneLens
+			? VizEngine::Camera(m_FOV, aspectRatio, m_NearPlane, m_FarPlane)
+			: VizEngine::Camera(Options.FOV, aspectRatio, Options.NearPlane, Options.FarPlane);
 		camera.SetRotation(m_Pitch, m_Yaw);
 		camera.SetPosition(m_Position);
 		return camera;
 	}
+
+	void EditorCamera::DescribeOptions(VizEngine::FieldFile& file)
+	{
+		file.AddGroup("Camera", Options)
+			.Field("Speed", &CameraOptions::Speed, { MinSpeed, MaxSpeed }).Help("Meters per second. The wheel changes it while you fly")
+			.Field("Speed Step", &CameraOptions::SpeedStep, { 1.0f, 100.0f }).Help("How much one step of the wheel changes the speed, in percent")
+			.Field("Fast Factor", &CameraOptions::FastFactor, { 1.0f, 20.0f }).Help("How much faster you fly with the Shift key")
+			.Field("Mouse Sensitivity", &CameraOptions::Sensitivity, { 0.1f, 5.0f }).Help("How far the camera turns with the mouse")
+			.Field("Invert Mouse", &CameraOptions::InvertMouse).Help("Pull the mouse towards you to look up")
+			.Field("Lens of the Scene", &CameraOptions::SceneLens).Help("Take the field of view and the planes from the camera of the scene")
+			.Field("Field of View", &CameraOptions::FOV, { 10.0f, 120.0f }).Help("Degrees from top to bottom. Only without the lens of the scene")
+			.Field("Near Plane", &CameraOptions::NearPlane, { 0.01f, 1.0f }).Help("Nothing closer is visible. Only without the lens of the scene")
+			.Field("Far Plane", &CameraOptions::FarPlane, { 10.0f, 5000.0f }).Help("Nothing further away is visible. Only without the lens of the scene");
+	}
 }
```

`DescribeOptions()` is the part that this chapter is about. **One line for each option**, with name, member, limits and help. That is all it takes.

**The speed is an option and also what the wheel changes.** There is one variable for both. So the speed that you have found with the wheel is still there tomorrow.

**The lens** has a switch. In **Chapter 67b**, the camera has taken the field of view from the camera of the scene. That is still the default. But a scene for a narrow view, or with a far plane of 50 meters, is hard to work in.

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		/** The panel itself. It also notes how large the next picture has to be. */
 		void Draw(bool& isOpen);

+		// Chapter 67c
+		void DescribeOptions(VizEngine::FieldFile& file);
+
 	private:
 		CameraInput ReadInput();
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 		ImGui::End();
 		ImGui::PopStyleVar();
 	}
+
+	void ViewportPanel::DescribeOptions(VizEngine::FieldFile& file)
+	{
+		m_Camera.DescribeOptions(file);
+	}
 }
```

Then the application puts it together:

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Commands.h"
 #include "Core/LogHistory.h"
 #include "Panels/ConsolePanel.h"
+#include "Panels/PreferencesPanel.h"
 #include "Panels/ViewportPanel.h"

 #include <VizEngine/Application.h>
+#include <VizEngine/Core/FieldFile.h>
+#include <VizEngine/Core/Paths.h>

 #include <memory>
 #include <vector>
...
 		void OnSceneLoaded(VizEngine::Scene& scene) override;
 		void OnUpdate(float deltaTime) override;
 		void OnImGuiRender() override;
+		void OnDestroy() override;

 	private:
 		void AddCommands();
+		void LoadPreferences();
 		void PlacePanels();

 		std::vector<Command> m_Commands;
 		ViewportPanel m_Viewport;
 		ConsolePanel m_Console;

-		bool m_ShowViewport = true;
-		bool m_ShowConsole = true;
+		// Each part has its options, the file only points to them (Chapter 67c)
+		VizEngine::FieldFile m_File{ VizEngine::Paths::GetUserFile(".preferences.json") };
+		PreferencesPanel m_Preferences;
+		bool m_WasWidgetActive = false;
+
+		// Which panels are open
+		struct OpenPanels
+		{
+			bool Viewport = true;
+			bool Console = true;
+		};
+		OpenPanels m_Open;
+		bool m_ShowPreferences = false;
 		bool m_ShowShapes = true;
 		bool m_ResetLayout = false;
 	};
```

**Update `Editor/src/EditorApp.cpp`:**

```diff

 		m_Viewport.Create();
 		AddCommands();
+		LoadPreferences();
 	}

 	void EditorApp::AddCommands()
...
 		{
 			m_Commands.push_back({ menu, name, keys, [&value] { value = !value; }, [&value] { return value; } });
 		};
+		m_Commands.push_back({ "File", "Preferences", ImGuiMod_Ctrl | ImGuiKey_Comma, [this] { m_ShowPreferences = true; } });
 		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
 		addSwitch("View", "Lights and Cameras", ImGuiMod_Ctrl | ImGuiKey_L, m_ShowShapes);
-		addSwitch("Window", ViewportPanel::Name, 0, m_ShowViewport);
-		addSwitch("Window", ConsolePanel::Name, 0, m_ShowConsole);
+		addSwitch("Window", ViewportPanel::Name, 0, m_Open.Viewport);
+		addSwitch("Window", ConsolePanel::Name, 0, m_Open.Console);
 		m_Commands.push_back({ "Window", "Reset Layout", 0, [this] { m_ResetLayout = true; } });
+	}
+
+	// Chapter 67c
+	void EditorApp::LoadPreferences()
+	{
+		m_Viewport.DescribeOptions(m_File);
+		m_File.AddGroup("Panels", m_Open)
+			.NotInInspector()  // The menu does it
+			.Field(ViewportPanel::Name, &OpenPanels::Viewport)
+			.Field(ConsolePanel::Name, &OpenPanels::Console);
+
+		m_File.Load();
+	}
+
+	void EditorApp::OnDestroy()
+	{
+		m_File.Save();
 	}

 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
...
 		DrawMenuBar(m_Commands);
 		RunShortcuts(m_Commands);
 		PlacePanels();
-		m_Viewport.Draw(m_ShowViewport);
-		m_Console.Draw(m_ShowConsole);
+		m_Viewport.Draw(m_Open.Viewport);
+		m_Console.Draw(m_Open.Console);
+
+		m_Preferences.Draw(m_ShowPreferences, m_File);
+
+		// When a slider or a menu is let go, not in each frame in which it moves
+		const bool isWidgetActive = ImGui::IsAnyItemActive();
+		if (m_WasWidgetActive && !isWidgetActive)
+			m_File.Save();
+		m_WasWidgetActive = isWidgetActive;
 	}

 	// The whole window below the menu bar is a place for panels. ImGui keeps the user's own layout in a file
...
 		const ImGuiID space = ImHashStr("Editor");
 		if (m_ResetLayout || !ImGui::DockBuilderGetNode(space))
 		{
+			if (m_ResetLayout)
+				m_Open = {};
 			m_ResetLayout = false;
-			m_ShowViewport = m_ShowConsole = true;

 			ImGui::DockBuilderRemoveNode(space);
 			ImGui::DockBuilderAddNode(space, ImGuiDockNodeFlags_DockSpace);
```

**Which panels are open** is a group as well, with `NotInInspector()`. It is saved like the others, but has no page, because the menu **Window** does that.

**When do we save?** Only at the end would be simple. But then a crash takes away everything that you have set up, and people do not set it up twice. In each frame would be a file 60 times per second while you pull at a slider. So we wait for the moment when a widget is let go. `Save()` writes only if something is different, so all other clicks cost nothing but a look into the file.

**`m_Open = {}`** is only for **Reset Layout** now. At the first start there is no layout either, but there may be preferences.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Panels/ViewportPanel.h
     src/Panels/ConsolePanel.cpp
     src/Panels/ConsolePanel.h
+    src/Panels/PreferencesPanel.cpp
+    src/Panels/PreferencesPanel.h
 )
 target_link_libraries(Editor PRIVATE EditorCore VizEngineImGui)
```

**Update `Tests/src/EditorTests.cpp`:**

```diff
 	history->Read(lines, version);
 	CHECK(lines.empty());
 }
+
+// =============================================================================
+// Chapter 67c
+// =============================================================================
+
+TEST_CASE("The options of the camera change what the mouse does")
+{
+	CameraInput input;
+	input.Flying = true;
+	input.Turn = { 0.0f, 10.0f };
+
+	EditorCamera camera, inverted;
+	inverted.Options.InvertMouse = true;
+	const float start = camera.GetCamera(1.0f).GetPitch();
+	camera.Update(input, 0.0f);
+	inverted.Update(input, 0.0f);
+	const float down = start - camera.GetCamera(1.0f).GetPitch();
+	CHECK(down > 0.0f);
+	CHECK(inverted.GetCamera(1.0f).GetPitch() - start == doctest::Approx(down));
+
+	CHECK(camera.GetCamera(1.0f).GetFOV() == doctest::Approx(45.0f));
+	camera.Options.SceneLens = false;
+	CHECK(camera.GetCamera(1.0f).GetFOV() == doctest::Approx(camera.Options.FOV));
+}
```

Build, and press Ctrl+, in the editor. Invert the mouse, close the editor, and look into `Editor.preferences.json`. The folder is `VizPsyche/Editor` in the user folder of **Chapter 55**. Write `"Speed": 100000` into it by hand. The camera will have 200 m/s.

---

## Step 3: A Smooth Flight, and a Place to Return To

Now the two formulas from the Background:

**Update `Editor/src/Core/EditorCamera.h`:**

```diff
 		float FastFactor = 3.0f;
 		float Sensitivity = 1.0f;
 		bool InvertMouse = false;
+		float Smoothing = 0.1f;     // Seconds. 0: at once
 		bool SceneLens = true;      // The values below count only without it
 		float FOV = 60.0f;          // Degrees
 		float NearPlane = 0.1f;
 		float FarPlane = 1000.0f;
+	};
+
+	// Where the camera is (Chapter 67c)
+	struct CameraPlace
+	{
+		glm::vec3 Position = glm::vec3(6.0f, 4.0f, -6.0f);
+		float Pitch = -0.44f;  // Radians. Together, it looks at the origin
+		float Yaw = -0.785f;
 	};

 	/**
...
 	{
 	public:
 		CameraOptions Options;
+		CameraPlace Place;

 		void Update(const CameraInput& input, float deltaTime);

...
 		/** In meters per second. */
 		float GetSpeed() const { return Options.Speed; }

+		/** Also after the last key is up, until it has come to rest (Chapter 67c). */
+		bool IsMoving() const { return m_Velocity != glm::vec3(0.0f); }
+
 		/** Give the options and their limits to a file (Chapter 67c). */
 		void DescribeOptions(VizEngine::FieldFile& file);
+		void DescribePlace(VizEngine::FieldFile& file, const std::string& scene);

 	private:
-		glm::vec3 m_Position = glm::vec3(6.0f, 4.0f, -6.0f);
-		float m_Pitch = -0.44f;  // Radians. Together, it looks at the origin
-		float m_Yaw = -0.785f;
-
 		// Of the camera in the scene
 		float m_FOV = 45.0f;  // Degrees
 		float m_NearPlane = 0.1f;
 		float m_FarPlane = 100.0f;
+
+		glm::vec3 m_Velocity = glm::vec3(0.0f);  // Meters per second (Chapter 67c)
 	};
 }
```

**Update `Editor/src/Core/EditorCamera.cpp`:**

```diff
 		if (input.Flying)
 		{
 			const float turn = 0.003f * Options.Sensitivity;
-			m_Yaw -= input.Turn.x * turn;  // Our right side is -X, see Chapter 53
+			Place.Yaw -= input.Turn.x * turn;  // Our right side is -X, see Chapter 53
 			// Straight up, left and right would have no meaning any more
-			m_Pitch = std::clamp(m_Pitch - input.Turn.y * (Options.InvertMouse ? -turn : turn), -1.5f, 1.5f);
+			Place.Pitch = std::clamp(Place.Pitch - input.Turn.y * (Options.InvertMouse ? -turn : turn), -1.5f, 1.5f);

 			// In steps of some percent, so that slow and fast ones feel the same
 			Options.Speed = std::clamp(Options.Speed * std::pow(1.0f + Options.SpeedStep / 100.0f, input.Wheel), MinSpeed, MaxSpeed);
...
 		const VizEngine::Camera camera = GetCamera(1.0f);
 		const glm::vec3 right = camera.GetRight(), up = camera.GetUp(), forward = camera.GetForward();

+		glm::vec3 wanted(0.0f);
 		if (input.Flying)
 		{
 			const glm::vec3 way = right * input.Direction.x + up * input.Direction.y + forward * input.Direction.z;
-			const float length = glm::length(way);
-			if (length > 0.0f)  // Two keys together are not faster than one
-				m_Position += way / std::max(length, 1.0f) * Options.Speed * (input.Fast ? Options.FastFactor : 1.0f) * deltaTime;
+			// Two keys together are not faster than one
+			wanted = way / std::max(glm::length(way), 1.0f) * Options.Speed * (input.Fast ? Options.FastFactor : 1.0f);
 		}
 		else
 		{
-			m_Position += forward * input.Wheel * Options.Speed * 0.2f;
+			Place.Position += forward * input.Wheel * Options.Speed * 0.2f;
 		}

+		// The difference to the wanted velocity shrinks by the same factor in each second, and the way is
+		// the exact sum of it. So the camera gets equally far with 30 and with 144 frames (Chapter 67c)
+		const float rest = Options.Smoothing > 0.0f ? std::exp(-deltaTime / Options.Smoothing) : 0.0f;
+		const glm::vec3 difference = m_Velocity - wanted;
+		Place.Position += wanted * deltaTime + difference * Options.Smoothing * (1.0f - rest);
+		m_Velocity = wanted + difference * rest;
+		if (!input.Flying && glm::length(m_Velocity) < 0.001f * Options.Speed)
+			m_Velocity = glm::vec3(0.0f);  // Or it would come closer to rest for ever
+
 		// The scene follows the mouse, so the camera goes the other way
-		m_Position += (up * input.Shift.y - right * input.Shift.x) * Options.Speed * 0.002f;
+		Place.Position += (up * input.Shift.y - right * input.Shift.x) * Options.Speed * 0.002f;
 	}

 	void EditorCamera::MoveTo(const VizEngine::Camera& camera, float nearPlane, float farPlane)
 	{
-		m_Position = camera.GetPosition();
-		m_Pitch = std::clamp(camera.GetPitch(), -1.5f, 1.5f);
-		m_Yaw = camera.GetYaw();
+		Place = { camera.GetPosition(), std::clamp(camera.GetPitch(), -1.5f, 1.5f), camera.GetYaw() };
+		m_Velocity = glm::vec3(0.0f);
 		m_FOV = camera.GetFOV();
 		m_NearPlane = nearPlane;
 		m_FarPlane = farPlane;
...
 		VizEngine::Camera camera = Options.SceneLens
 			? VizEngine::Camera(m_FOV, aspectRatio, m_NearPlane, m_FarPlane)
 			: VizEngine::Camera(Options.FOV, aspectRatio, Options.NearPlane, Options.FarPlane);
-		camera.SetRotation(m_Pitch, m_Yaw);
-		camera.SetPosition(m_Position);
+		camera.SetRotation(Place.Pitch, Place.Yaw);
+		camera.SetPosition(Place.Position);
 		return camera;
 	}

...
 			.Field("Fast Factor", &CameraOptions::FastFactor, { 1.0f, 20.0f }).Help("How much faster you fly with the Shift key")
 			.Field("Mouse Sensitivity", &CameraOptions::Sensitivity, { 0.1f, 5.0f }).Help("How far the camera turns with the mouse")
 			.Field("Invert Mouse", &CameraOptions::InvertMouse).Help("Pull the mouse towards you to look up")
+			.Field("Smoothing", &CameraOptions::Smoothing, { 0.0f, 0.5f }).Help("Seconds until the camera has almost reached its speed, or stands still. 0: at once")
 			.Field("Lens of the Scene", &CameraOptions::SceneLens).Help("Take the field of view and the planes from the camera of the scene")
 			.Field("Field of View", &CameraOptions::FOV, { 10.0f, 120.0f }).Help("Degrees from top to bottom. Only without the lens of the scene")
 			.Field("Near Plane", &CameraOptions::NearPlane, { 0.01f, 1.0f }).Help("Nothing closer is visible. Only without the lens of the scene")
 			.Field("Far Plane", &CameraOptions::FarPlane, { 10.0f, 5000.0f }).Help("Nothing further away is visible. Only without the lens of the scene");
 	}
+
+	void EditorCamera::DescribePlace(VizEngine::FieldFile& file, const std::string& scene)
+	{
+		file.AddGroup(scene, Place)
+			.Field("Position", &CameraPlace::Position)
+			.Field("Pitch", &CameraPlace::Pitch, { -1.5f, 1.5f })
+			.Field("Yaw", &CameraPlace::Yaw);
+	}
 }
```

`rest` is the exponential function, and the next three lines are the formulas. **Without smoothing**, `rest` is 0, and what remains is the line from the last chapter: way is velocity times time.

**The last centimeters** need a decision. The exponential function never reaches zero. In theory, the camera would move forever, by less and less. So we stop it when it has less than a thousandth of its speed. `IsMoving()` can then give an honest answer.

**The turning is not smoothed.** The mouse is your hand, and the picture should follow it at once.

Position, pitch and yaw are in a struct of their own now, because they are a group for a file too:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff

 		// Chapter 67c
 		void DescribeOptions(VizEngine::FieldFile& file);
+		void SavePlace();  // Of the camera, in the scene that is open
+		void GoToSceneCamera(VizEngine::Scene& scene);

 	private:
 		CameraInput ReadInput();
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff

 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Input.h>
+#include <VizEngine/Core/Paths.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/UIManager.h>
 #include <VizEngine/OpenGL/Texture.h>
...
 	using VizEngine::Engine;
 	using VizEngine::Input;

+	// Two projects can both have an assets/scenes/main.scene, so the whole path (Chapter 67c)
+	static std::string GetPlaceName(const std::string& scene)
+	{
+		return VizEngine::Paths::ToUtf8(VizEngine::Paths::Resolve(scene));
+	}
+
 	void ViewportPanel::Create()
 	{
 		m_View = &Engine::Get().AddView(Name, 0, 0);  // Draw() knows the size
...
 	{
 		// After each build of the game, the same scene comes again (Chapter 66e). Then the user wants to stay
 		if (path == m_ScenePath) return;
+		SavePlace();
 		m_ScenePath = path;
+		GoToSceneCamera(scene);

+		// Only if the file knows this scene. Otherwise the camera stays where the one of the scene is (Chapter 67c)
+		if (path.empty()) return;
+		VizEngine::FieldFile file(VizEngine::Paths::GetUserFile(".cameras.json"));
+		m_Camera.DescribePlace(file, GetPlaceName(path));
+		file.Load();
+	}
+
+	void ViewportPanel::SavePlace()
+	{
+		if (m_ScenePath.empty()) return;
+		VizEngine::FieldFile file(VizEngine::Paths::GetUserFile(".cameras.json"));
+		m_Camera.DescribePlace(file, GetPlaceName(m_ScenePath));
+		file.Save();
+	}
+
+	void ViewportPanel::GoToSceneCamera(VizEngine::Scene& scene)
+	{
 		const entt::entity entity = scene.GetActiveCamera();
 		const auto* lens = scene.GetRegistry().valid(entity) ? scene.GetRegistry().try_get<VizEngine::CameraLens>(entity) : nullptr;
 		if (!lens) return;
```

**A second file, `Editor.cameras.json`,** with a group for each scene. The name of the group is the path of the scene. This is the second use of "leave what you do not know": when we save one scene, the places in all the others stay.

**The whole path**, and not `assets/scenes/main.scene`. The editor opens many projects, and every second one will have a scene with this name.

**First the camera of the scene, then the file.** `Load()` changes only what is in the file. If the scene is not there, the camera stays where the camera of the scene is. So we need no question "do we know this scene?".

**In the user folder, and not in the project.** If two people work on a game, they do not want to get each other's camera with every commit.

There is one thing that we have taken away. In the last chapter, a restart was the way back to the camera of the scene. Now this needs a command:

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Commands.push_back({ "File", "Preferences", ImGuiMod_Ctrl | ImGuiKey_Comma, [this] { m_ShowPreferences = true; } });
 		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
 		addSwitch("View", "Lights and Cameras", ImGuiMod_Ctrl | ImGuiKey_L, m_ShowShapes);
+		m_Commands.push_back({ "View", "Go to the Camera of the Scene", 0, [this]
+		{
+			m_Viewport.GoToSceneCamera(Engine::Get().GetSceneRuntime().GetScene());
+		} });
 		addSwitch("Window", ViewportPanel::Name, 0, m_Open.Viewport);
 		addSwitch("Window", ConsolePanel::Name, 0, m_Open.Console);
 		m_Commands.push_back({ "Window", "Reset Layout", 0, [this] { m_ResetLayout = true; } });
...
 	void EditorApp::OnDestroy()
 	{
 		m_File.Save();
+		m_Viewport.SavePlace();
 	}

 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
```

And the test for the formula. It flies for a second with 10, 30 and 144 frames per second:

**Update `Tests/src/EditorTests.cpp`:**

```diff
 TEST_CASE("The camera of the editor flies with one speed in all directions")
 {
 	EditorCamera camera;
+	camera.Options.Smoothing = 0.0f;  // Chapter 67c
 	const VizEngine::Camera start = camera.GetCamera(1.0f);

 	CameraInput input;
...
 // Chapter 67c
 // =============================================================================

+TEST_CASE("The camera gets equally far with any frame rate, and comes to rest")
+{
+	const auto fly = [](int framesPerSecond)
+	{
+		EditorCamera camera;
+		camera.Place = { glm::vec3(0.0f), 0.0f, 0.0f };
+		CameraInput input;
+		input.Flying = true;
+		input.Direction = { 0.0f, 0.0f, 1.0f };
+		for (int i = 0; i < framesPerSecond; i++)
+			camera.Update(input, 1.0f / framesPerSecond);
+		CHECK(camera.IsMoving());
+
+		input = {};
+		for (int i = 0; i < 2 * framesPerSecond; i++)
+			camera.Update(input, 1.0f / framesPerSecond);
+		CHECK_FALSE(camera.IsMoving());
+		return glm::length(camera.Place.Position);
+	};
+	CHECK(fly(10) == doctest::Approx(5.0f).epsilon(0.01));  // One second with 5 m/s
+	CHECK(fly(30) == doctest::Approx(fly(144)).epsilon(0.001));
+}
+
 TEST_CASE("The options of the camera change what the mouse does")
 {
 	CameraInput input;
```

---

## Step 4: The Viewport and the Renderer

The panel gets options of its own. The most useful one is the resolution:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff

 namespace Editor
 {
+	// Chapter 67c
+	struct ViewportOptions
+	{
+		int Resolution = 100;  // Percent
+		bool ShowShapes = true;
+		bool ShowOverlay = false;
+		bool ShowFrameTime = true;  // The lines of the overlay
+		bool ShowGPUTime = true;
+		bool ShowSize = true;
+		bool ShowCamera = true;
+	};
+
 	class ViewportPanel
 	{
 	public:
+		ViewportOptions Options;
+
 		static constexpr const char* Name = "Viewport";

 		void Create();
...

 	private:
 		CameraInput ReadInput();
+		void DrawOverlay() const;

 		VizEngine::RenderView* m_View = nullptr;  // Belongs to the engine
 		EditorCamera m_Camera;
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 #include <VizEngine/GUI/UIManager.h>
 #include <VizEngine/OpenGL/Texture.h>

+#define IMGUI_DEFINE_MATH_OPERATORS  // For + with ImVec2
 #include <imgui.h>
+#include <spdlog/fmt/fmt.h>

 namespace Editor
 {
...
 			// ImGui has its own unit of length. On some systems, it is several pixels
 			const ImVec2 size = ImGui::GetContentRegionAvail();
 			const ImVec2 pixels = ImGui::GetIO().DisplayFramebufferScale;
-			m_View->Width = static_cast<int>(size.x * pixels.x);
-			m_View->Height = static_cast<int>(size.y * pixels.y);
+			const float resolution = Options.Resolution / 100.0f;  // Chapter 67c
+			m_View->Width = static_cast<int>(size.x * pixels.x * resolution);
+			m_View->Height = static_cast<int>(size.y * pixels.y * resolution);
 			m_IsVisible = m_View->Width > 0 && m_View->Height > 0;

 			// It was made for the size of the last frame, and there is none in the first one
...
 					reinterpret_cast<void*>(static_cast<uintptr_t>(m_View->Picture->GetID())), size.x, size.y);
 				m_IsHovered = ImGui::IsItemHovered();
 			}
-			if (m_IsFlying)
-			{
-				ImGui::SetCursorPos(ImVec2(10.0f, ImGui::GetFrameHeight() + 10.0f));
-				ImGui::Text("%.1f m/s", m_Camera.GetSpeed());
-			}
+			DrawOverlay();
 		}
 		ImGui::End();
 		ImGui::PopStyleVar();
 	}

+	void ViewportPanel::DrawOverlay() const
+	{
+		std::string text;
+		if (Options.ShowOverlay)
+		{
+			const float rate = ImGui::GetIO().Framerate;
+			const glm::vec3& place = m_Camera.Place.Position;
+			if (Options.ShowFrameTime) text += fmt::format("Frame {:.1f} ms, {:.0f} per second\n", 1000.0f / rate, rate);
+			if (Options.ShowGPUTime) text += fmt::format("GPU {:.2f} ms\n", m_View->Timer.GetTotalMilliseconds());
+			if (Options.ShowSize) text += fmt::format("Picture {} x {}\n", m_View->Width, m_View->Height);
+			if (Options.ShowCamera) text += fmt::format("Camera {:.1f}, {:.1f}, {:.1f}\n", place.x, place.y, place.z);
+		}
+		if (m_IsFlying)
+			text += fmt::format("{:.1f} m/s\n", m_Camera.GetSpeed());
+		if (text.empty()) return;
+		text.pop_back();  // The last end of a line
+
+		// Below the title of the panel, on a dark ground, because the scene can have any color
+		const float padding = 0.5f * ImGui::GetFontSize();
+		const ImVec2 corner = ImGui::GetWindowPos() + ImVec2(padding, ImGui::GetFrameHeight() + padding);
+		const ImVec2 size = ImGui::CalcTextSize(text.c_str());
+		ImDrawList* list = ImGui::GetWindowDrawList();
+		list->AddRectFilled(corner, corner + size + ImVec2(2.0f * padding, 2.0f * padding), IM_COL32(0, 0, 0, 150), 4.0f);
+		list->AddText(corner + ImVec2(padding, padding), IM_COL32_WHITE, text.c_str());
+	}
+
 	void ViewportPanel::DescribeOptions(VizEngine::FieldFile& file)
 	{
 		m_Camera.DescribeOptions(file);
+		file.AddGroup("Viewport", Options)
+			.Field("Resolution", &ViewportOptions::Resolution, { 50.0f, 100.0f }).Help("Percent. Fewer pixels are faster, but less sharp")
+			.Field("Lights and Cameras", &ViewportOptions::ShowShapes).Help("Draw lines for objects without a mesh")
+			.Field("Overlay", &ViewportOptions::ShowOverlay).Help("Numbers in the corner of the viewport")
+			.Field("Overlay: Frame Time", &ViewportOptions::ShowFrameTime)
+			.Field("Overlay: GPU Time", &ViewportOptions::ShowGPUTime).Help("Of the picture of the scene, without the panels")
+			.Field("Overlay: Size", &ViewportOptions::ShowSize).Help("Pixels of the picture")
+			.Field("Overlay: Camera", &ViewportOptions::ShowCamera).Help("Its place in the scene");
 	}
 }
```

**The resolution** is one factor. The view gets fewer pixels, and ImGui stretches the picture to the panel, which it did already. With 50 %, there is a quarter of the pixels.

**The overlay** is drawn with an `ImDrawList`, directly into the panel. The scene behind it can be white or black, so the text gets a dark ground. Its four lines are four options, because one person wants the GPU time and the next one only the size.

| 100 % | 50 % |
|---|---|
| ![A part of the viewport with the overlay. The duck and the bars of the windows are sharp](../images/67c-resolution-100.png) | ![The same part with half of the resolution. The bars of the windows have holes, and the overlay shows a smaller picture](../images/67c-resolution-50.png) |

### Settings that belong to somebody else

Render path and quality are in `GraphicsSettings`, and the engine saves them. The editor has had its own values for them since the last chapter, because it has its own user folder. They were only missing a place where one can change them.

We want them in our window, with search and reset. But their struct has an `enum class`, and our fields know only `int`. And whoever changes a single value should leave the quality level, which is more than a field can do. So there is a copy, only for the widgets:

**Create `Editor/src/Core/RenderingOptions.h`:**

```cpp
// Editor/src/Core/RenderingOptions.h
// Chapter 67c: Preferences — the graphics settings of the engine, as fields.

#pragma once

#include <VizEngine/Core/FieldFile.h>
#include <VizEngine/Core/Settings.h>

namespace Editor
{
	/**
	 * The engine keeps and saves these settings (Chapter 55b). This is only a copy for the widgets.
	 */
	struct RenderingOptions
	{
		int Path = 0;
		int Level = 0;
		bool SSAO = false;
		int SSAOSamples = 0;
		bool SSR = false;
		int SSRSteps = 0;
		bool Bloom = false;
		int ShadowMap = 0;  // 1024, 2048, 4096
		bool VSync = false;

		void Read(const VizEngine::Settings& settings);

		/** @return true if something is different now. Then give it to the renderer */
		bool Write(VizEngine::GraphicsSettings& graphics) const;

		void Describe(VizEngine::FieldFile& file);
	};
}
```

**Create `Editor/src/Core/RenderingOptions.cpp`:**

```cpp
// Editor/src/Core/RenderingOptions.cpp

#include "RenderingOptions.h"

namespace Editor
{
	using VizEngine::QualityLevel;
	using VizEngine::RenderPathType;

	void RenderingOptions::Read(const VizEngine::Settings& settings)
	{
		const VizEngine::GraphicsSettings& graphics = settings.Graphics;
		Path = static_cast<int>(graphics.Path);
		Level = static_cast<int>(graphics.Level);
		SSAO = graphics.SSAO;
		SSAOSamples = graphics.SSAOSamples;
		SSR = graphics.SSR;
		SSRSteps = graphics.SSRSteps;
		Bloom = graphics.Bloom;
		ShadowMap = graphics.ShadowMapSize <= 1024 ? 0 : graphics.ShadowMapSize <= 2048 ? 1 : 2;
		VSync = settings.Window.VSync;
	}

	bool RenderingOptions::Write(VizEngine::GraphicsSettings& graphics) const
	{
		VizEngine::Settings old;
		old.Graphics = graphics;
		RenderingOptions before;
		before.Read(old);

		const bool newLevel = Level != before.Level;
		const bool newValue = SSAO != before.SSAO || SSAOSamples != before.SSAOSamples || SSR != before.SSR
			|| SSRSteps != before.SSRSteps || Bloom != before.Bloom || ShadowMap != before.ShadowMap;
		graphics.Path = static_cast<RenderPathType>(Path);
		if (newLevel)
		{
			graphics.SetLevel(static_cast<QualityLevel>(Level));
		}
		else if (newValue)
		{
			graphics.Level = QualityLevel::Custom;  // Whoever changes a single value leaves the level
			graphics.SSAO = SSAO;
			graphics.SSAOSamples = SSAOSamples;
			graphics.SSR = SSR;
			graphics.SSRSteps = SSRSteps;
			graphics.Bloom = Bloom;
			if (ShadowMap != before.ShadowMap)
				graphics.ShadowMapSize = 1024 << ShadowMap;
		}
		return newLevel || newValue || Path != before.Path;
	}

	void RenderingOptions::Describe(VizEngine::FieldFile& file)
	{
		file.AddGroup("Rendering", *this)
			.NotSaved()  // The engine does it
			.Choice("Render Path", &RenderingOptions::Path, { "Forward", "Forward+", "Deferred" }).Help("How the lights reach the objects. The pictures are almost the same")
			.Choice("Quality", &RenderingOptions::Level, { "Low", "Medium", "High", "Custom" }).Help("Sets all the values below. Only for the editor, not for the game")
			.Field("SSAO", &RenderingOptions::SSAO).Help("Darker corners")
			.Field("SSAO Samples", &RenderingOptions::SSAOSamples, { 1.0f, 64.0f })
			.Field("SSR", &RenderingOptions::SSR).Help("Reflections of what is in the picture")
			.Field("SSR Steps", &RenderingOptions::SSRSteps, { 8.0f, 256.0f })
			.Field("Bloom", &RenderingOptions::Bloom).Help("Light that spreads around bright places")
			.Choice("Shadow Map", &RenderingOptions::ShadowMap, { "1024", "2048", "4096" }).Help("Pixels along one side")
			.Field("VSync", &RenderingOptions::VSync).Help("Wait for the screen, so that no picture is torn");
	}
}
```

**`NotSaved()`** says that another file has these values. Without it, both files would have them, and at the next start the second one would win over the first.

**Update `Editor/src/EditorApp.h`:**

```diff

 #include "Commands.h"
 #include "Core/LogHistory.h"
+#include "Core/RenderingOptions.h"
 #include "Panels/ConsolePanel.h"
 #include "Panels/PreferencesPanel.h"
 #include "Panels/ViewportPanel.h"
...
 	private:
 		void AddCommands();
 		void LoadPreferences();
+		void ApplyRendering();
 		void PlacePanels();

 		std::vector<Command> m_Commands;
...
 		// Each part has its options, the file only points to them (Chapter 67c)
 		VizEngine::FieldFile m_File{ VizEngine::Paths::GetUserFile(".preferences.json") };
 		PreferencesPanel m_Preferences;
+		RenderingOptions m_Rendering;
 		bool m_WasWidgetActive = false;

 		// Which panels are open
...
 		};
 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
-		bool m_ShowShapes = true;
 		bool m_ResetLayout = false;
 	};
 }
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 #include <VizEngine/Core/SceneRuntime.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/Renderer/EntityShapes.h>
+#include <VizEngine/Renderer/SceneRenderer.h>

 #include <imgui.h>
 #include <imgui_internal.h>  // DockBuilder
...
 		// Lights and cameras have no mesh (Chapter 61). The long name, because the game may have a system "Shapes"
 		runtime.AddSystem("Editor: Shapes", VizEngine::Phase::LateUpdate, [this](VizEngine::Scene& scene, float)
 		{
-			if (m_ShowShapes)
+			if (m_Viewport.Options.ShowShapes)
 				VizEngine::DrawEntityShapes(scene, entt::null, true, 16.0f / 9.0f, &Engine::Get().GetSceneRenderer(), true);
 		}, VizEngine::RunWhenStopped);

...
 		};
 		m_Commands.push_back({ "File", "Preferences", ImGuiMod_Ctrl | ImGuiKey_Comma, [this] { m_ShowPreferences = true; } });
 		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
-		addSwitch("View", "Lights and Cameras", ImGuiMod_Ctrl | ImGuiKey_L, m_ShowShapes);
+		addSwitch("View", "Lights and Cameras", ImGuiMod_Ctrl | ImGuiKey_L, m_Viewport.Options.ShowShapes);
+		addSwitch("View", "Overlay", 0, m_Viewport.Options.ShowOverlay);
 		m_Commands.push_back({ "View", "Go to the Camera of the Scene", 0, [this]
 		{
 			m_Viewport.GoToSceneCamera(Engine::Get().GetSceneRuntime().GetScene());
...
 	void EditorApp::LoadPreferences()
 	{
 		m_Viewport.DescribeOptions(m_File);
+		m_Rendering.Read({});  // The values before Load() are the defaults
+		m_Rendering.Describe(m_File);
 		m_File.AddGroup("Panels", m_Open)
 			.NotInInspector()  // The menu does it
 			.Field(ViewportPanel::Name, &OpenPanels::Viewport)
...
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console);

+		m_Rendering.Read(Engine::Get().GetSettings());
 		m_Preferences.Draw(m_ShowPreferences, m_File);
+		ApplyRendering();

 		// When a slider or a menu is let go, not in each frame in which it moves
 		const bool isWidgetActive = ImGui::IsAnyItemActive();
 		if (m_WasWidgetActive && !isWidgetActive)
 			m_File.Save();
 		m_WasWidgetActive = isWidgetActive;
+	}
+
+	void EditorApp::ApplyRendering()
+	{
+		Engine& engine = Engine::Get();
+		if (m_Rendering.Write(engine.GetGraphicsSettings()))
+			engine.GetSceneRenderer().ApplyGraphics(engine.GetGraphicsSettings());
+		if (m_Rendering.VSync != engine.GetSettings().Window.VSync)
+			engine.SetVSync(m_Rendering.VSync);
 	}

 	// The whole window below the menu bar is a place for panels. ImGui keeps the user's own layout in a file
```

In each frame: read from the engine, draw the window, write back what is different. The copy is never older than one frame. In `LoadPreferences()`, it gets the values of an empty `Settings`. These become the defaults for the reset button, and not what the user has chosen the last time.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/EditorCamera.h
     src/Core/LogHistory.cpp
     src/Core/LogHistory.h
+    src/Core/RenderingOptions.cpp
+    src/Core/RenderingOptions.h
 )
 target_link_libraries(EditorCore PUBLIC VizEngine)
 target_include_directories(EditorCore PUBLIC src)
```

**Update `Tests/src/EditorTests.cpp`:**

```diff

 #include <Core/EditorCamera.h>
 #include <Core/LogHistory.h>
+#include <Core/RenderingOptions.h>

 #include <spdlog/logger.h>

...
 	camera.Options.SceneLens = false;
 	CHECK(camera.GetCamera(1.0f).GetFOV() == doctest::Approx(camera.Options.FOV));
 }
+
+TEST_CASE("A single value leaves the quality level, a level sets all values")
+{
+	VizEngine::Settings settings;
+	Editor::RenderingOptions options;
+	options.Read(settings);
+	CHECK_FALSE(options.Write(settings.Graphics));
+
+	options.SSAO = false;
+	CHECK(options.Write(settings.Graphics));
+	CHECK(settings.Graphics.Level == VizEngine::QualityLevel::Custom);
+	CHECK_FALSE(settings.Graphics.SSAO);
+
+	options.Read(settings);
+	options.Level = static_cast<int>(VizEngine::QualityLevel::High);
+	CHECK(options.Write(settings.Graphics));
+	CHECK(settings.Graphics.SSAO);
+	CHECK(settings.Graphics.ShadowMapSize == 4096);
+}
```

---

## Step 5: The Console

Two things are annoying in our console. Pull at the edge of the viewport for a second: the engine makes new framebuffers for each size, and the same messages fill the panel again and again. And the number of lines is fixed.

**Update `Editor/src/Core/LogHistory.h`:**

```diff
 #include <deque>
 #include <mutex>
 #include <string>
+#include <vector>

 namespace Editor
 {
...
 		std::string Text;    // One line. A message with several lines becomes several of these
 	};

+	// Chapter 67c
+	struct CountedLine
+	{
+		const LogLine* Line = nullptr;
+		int Count = 1;
+	};
+
+	/** Only the last one of equal lines, with their number. The time does not matter. */
+	std::vector<CountedLine> MergeEqual(const std::vector<CountedLine>& lines);
+
 	/**
 	 * Give it to Log::Init(). Then it gets each message, also those from before there is a window.
 	 * When it is full, warnings and errors stay longer than the rest.
...
 	class LogHistory : public spdlog::sinks::base_sink<std::mutex>
 	{
 	public:
-		static constexpr size_t MaxLines = 1000;
+		static constexpr size_t MaxLines = 1000;  // Until somebody calls SetLimit()
+
+		void SetLimit(size_t lines);  // Chapter 67c

 		/**
 		 * Copy the lines, if there is something new. The console can then log mistakes while it shows them.
...
 		void flush_() override {}

 	private:
+		void RemoveOld();
+
 		std::deque<LogLine> m_Lines;
+		size_t m_Limit = MaxLines;
 		uint64_t m_Version = 1;  // Grows with each change
 	};
 }
```

**Update `Editor/src/Core/LogHistory.cpp`:**

```diff
 #include <algorithm>
 #include <chrono>
 #include <sstream>
+#include <unordered_map>

 namespace Editor
 {
...
 		std::istringstream text(std::string(message.payload.data(), message.payload.size()));
 		while (std::getline(text, line.Text))
 			m_Lines.push_back(line);
+		RemoveOld();
+		m_Version++;
+	}

-		// Make room, but not at the cost of a warning. A debug build writes thousands of small notes at its start
-		while (m_Lines.size() > MaxLines)
+	// Make room, but not at the cost of a warning. A debug build writes thousands of small notes at its start
+	void LogHistory::RemoveOld()
+	{
+		while (m_Lines.size() > m_Limit)
 		{
 			const auto note = std::find_if(m_Lines.begin(), m_Lines.end(),
 				[](const LogLine& old) { return old.Level < spdlog::level::warn; });
 			m_Lines.erase(note != m_Lines.end() ? note : m_Lines.begin());
 		}
+	}
+
+	void LogHistory::SetLimit(size_t lines)
+	{
+		const std::lock_guard<std::mutex> lock(mutex_);
+		if (lines == m_Limit) return;
+		m_Limit = lines;
+		RemoveOld();
 		m_Version++;
 	}

...
 		m_Lines.clear();
 		m_Version++;
 	}
+
+	std::vector<CountedLine> MergeEqual(const std::vector<CountedLine>& lines)
+	{
+		// From the end, because the newest one of them stays
+		std::vector<CountedLine> merged;
+		std::unordered_map<std::string, size_t> known;
+		for (auto line = lines.rbegin(); line != lines.rend(); ++line)
+		{
+			const auto [place, isNew] = known.try_emplace(line->Line->Logger + '\n' + line->Line->Text, merged.size());
+			if (isNew)
+				merged.push_back(*line);
+			else
+				merged[place->second].Count += line->Count;
+		}
+		std::reverse(merged.begin(), merged.end());
+		return merged;
+	}
 }
```

**The last one of equal lines stays**, and not the first. The end of the list is where you look for news. If a warning comes again, it moves down to the end with a higher number.

**The time is not compared**, or no two lines would ever be equal.

**Update `Editor/src/Panels/ConsolePanel.h`:**

```diff

 #include "Core/LogHistory.h"

+#include <VizEngine/Core/FieldFile.h>
+
 #include <imgui.h>

 #include <memory>

 namespace Editor
 {
+	// Chapter 67c
+	struct ConsoleOptions
+	{
+		int Level = 0;  // Index of the lowest one that is shown
+		bool Merge = false;
+		bool ShowTime = true;
+		bool ShowLogger = false;
+		int MaxLines = static_cast<int>(LogHistory::MaxLines);
+
+		bool operator==(const ConsoleOptions&) const = default;
+	};
+
 	class ConsolePanel
 	{
 	public:
+		ConsoleOptions Options;
+
 		static constexpr const char* Name = "Console";

 		explicit ConsolePanel(std::shared_ptr<LogHistory> history) : m_History(std::move(history)) {}

 		void Draw(bool& isOpen);

+		void DescribeOptions(VizEngine::FieldFile& file);  // Chapter 67c
+
 	private:
 		std::shared_ptr<LogHistory> m_History;
 		std::deque<LogLine> m_Lines;
 		uint64_t m_Version = 0;

-		int m_Level = 0;           // Index of the lowest one that is shown
+		// What the panel shows. Made again only if one of its reasons changes (Chapter 67c)
+		void ChooseLines();
+		std::vector<CountedLine> m_Shown;
+		ConsoleOptions m_ShownOptions;
+
 		ImGuiTextFilter m_Filter;  // Understands several words, and -word to leave something out
 	};
 }
```

**Update `Editor/src/Panels/ConsolePanel.cpp`:**

```diff

 namespace Editor
 {
+	static const char* const s_LevelNames[] = { "Everything", "Information", "Warnings", "Errors" };
+	static const spdlog::level::level_enum s_Levels[] = { spdlog::level::trace, spdlog::level::info, spdlog::level::warn, spdlog::level::err };
+
 	static ImVec4 GetColor(spdlog::level::level_enum level)
 	{
 		if (level >= spdlog::level::err) return { 1.0f, 0.4f, 0.35f, 1.0f };
...
 			ImGui::End();  // Also if Begin() says that nobody sees the panel
 			return;
 		}
+		m_History->SetLimit(Options.MaxLines);
+		const uint64_t oldVersion = m_Version;
 		m_History->Read(m_Lines, m_Version);

-		static const char* const s_LevelNames[] = { "Everything", "Information", "Warnings", "Errors" };
-		static const spdlog::level::level_enum s_Levels[] = { spdlog::level::trace, spdlog::level::info, spdlog::level::warn, spdlog::level::err };
 		ImGui::SetNextItemWidth(9.0f * ImGui::GetFontSize());
-		ImGui::Combo("##Level", &m_Level, s_LevelNames, IM_ARRAYSIZE(s_LevelNames));
+		ImGui::Combo("##Level", &Options.Level, s_LevelNames, IM_ARRAYSIZE(s_LevelNames));
 		ImGui::SameLine();
-		m_Filter.Draw("Search", 16.0f * ImGui::GetFontSize());
+		const bool newFilter = m_Filter.Draw("Search", 16.0f * ImGui::GetFontSize());
 		ImGui::SameLine();
 		if (ImGui::Button("Clear"))
 			m_History->Clear();
 		ImGui::SameLine();
 		const bool copy = ImGui::Button("Copy");

-		std::vector<const LogLine*> shown;
-		for (const LogLine& line : m_Lines)
-		{
-			if (line.Level >= s_Levels[m_Level] && m_Filter.PassFilter(line.Text.c_str()))
-				shown.push_back(&line);
-		}
+		if (newFilter || m_Version != oldVersion || Options != m_ShownOptions)
+			ChooseLines();
 		if (copy)
 		{
 			std::string text;
-			for (const LogLine* line : shown)
-				text += line->Time + " [" + line->Logger + "] " + line->Text + "\n";
+			for (const auto& [line, count] : m_Shown)
+				text += line->Time + " [" + line->Logger + "] " + line->Text + (count > 1 ? " (" + std::to_string(count) + " times)\n" : "\n");
 			ImGui::SetClipboardText(text.c_str());
 		}

...
 		{
 			// A thousand lines, but only those that fit into the panel cost time
 			ImGuiListClipper clipper;
-			clipper.Begin(static_cast<int>(shown.size()));
+			clipper.Begin(static_cast<int>(m_Shown.size()));
 			while (clipper.Step())
 			{
 				for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
 				{
-					ImGui::TextDisabled("%s", shown[i]->Time.c_str());
-					ImGui::SameLine();
+					const auto& [line, count] = m_Shown[i];
+					if (Options.ShowTime)
+					{
+						ImGui::TextDisabled("%s", line->Time.c_str());
+						ImGui::SameLine();
+					}
+					if (Options.ShowLogger)
+					{
+						ImGui::TextDisabled("%s", line->Logger.c_str());
+						ImGui::SameLine();
+					}
+					if (count > 1)
+					{
+						ImGui::TextDisabled("%dx", count);
+						ImGui::SameLine();
+					}
 					// Not Text(): a message can contain a %
-					ImGui::PushStyleColor(ImGuiCol_Text, GetColor(shown[i]->Level));
-					ImGui::TextUnformatted(shown[i]->Text.c_str());
+					ImGui::PushStyleColor(ImGuiCol_Text, GetColor(line->Level));
+					ImGui::TextUnformatted(line->Text.c_str());
 					ImGui::PopStyleColor();
 				}
 			}
...
 		ImGui::EndChild();
 		ImGui::End();
 	}
+
+	void ConsolePanel::ChooseLines()
+	{
+		m_ShownOptions = Options;
+		m_Shown.clear();
+		for (const LogLine& line : m_Lines)
+		{
+			if (line.Level >= s_Levels[Options.Level] && m_Filter.PassFilter(line.Text.c_str()))
+				m_Shown.push_back({ &line });
+		}
+		if (Options.Merge)
+			m_Shown = MergeEqual(m_Shown);
+	}
+
+	void ConsolePanel::DescribeOptions(VizEngine::FieldFile& file)
+	{
+		file.AddGroup("Console", Options)
+			.Choice("Lowest Level", &ConsoleOptions::Level, { std::begin(s_LevelNames), std::end(s_LevelNames) }).Help("The list in the console changes it too")
+			.Field("Merge Equal Lines", &ConsoleOptions::Merge).Help("Show only the last one of them, with their number")
+			.Field("Show Time", &ConsoleOptions::ShowTime)
+			.Field("Show Source", &ConsoleOptions::ShowLogger).Help("Who has written the line: the engine or the game")
+			.Field("Lines", &ConsoleOptions::MaxLines, { 100.0f, 20000.0f }).Help("How many the console keeps. Warnings and errors stay longest");
+	}
 }
```

**The chosen lines are kept now.** Until now, the panel has gone through all lines in each frame. For 1000 lines that was fine. With 20,000 of them and a table for equal ones, it would not be. There are three reasons to choose again: a new line, another filter, another option. `operator==` with `= default` compares all options, so a new one cannot be forgotten.

**The list for the level is the same option** as on the page. If you choose Warnings in the console, it is Warnings tomorrow.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Viewport.DescribeOptions(m_File);
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
+		m_Console.DescribeOptions(m_File);
 		m_File.AddGroup("Panels", m_Open)
 			.NotInInspector()  // The menu does it
 			.Field(ViewportPanel::Name, &OpenPanels::Viewport)
```

**Update `Tests/src/EditorTests.cpp`:**

```diff
 	CHECK(camera.GetCamera(1.0f).GetFOV() == doctest::Approx(camera.Options.FOV));
 }

+TEST_CASE("Of equal lines, the last one stays with their number")
+{
+	const LogLine a{ spdlog::level::info, "1", "Engine", "same" }, b{ spdlog::level::info, "2", "Engine", "other" };
+	const LogLine c{ spdlog::level::info, "3", "Engine", "same" }, d{ spdlog::level::info, "4", "Game", "same" };
+	const auto merged = Editor::MergeEqual({ { &a }, { &b }, { &c }, { &d } });
+	REQUIRE(merged.size() == 3);
+	CHECK(merged[0].Line == &b);
+	CHECK(merged[1].Line == &c);
+	CHECK(merged[1].Count == 2);
+	CHECK(merged[2].Count == 1);  // Somebody else has written it
+}
+
+TEST_CASE("The history can get another limit")
+{
+	const auto history = std::make_shared<LogHistory>();
+	spdlog::logger logger("Test", history);
+	for (int i = 0; i < 10; i++)
+		logger.info("{}", i);
+	history->SetLimit(3);
+
+	std::deque<LogLine> lines;
+	uint64_t version = 0;
+	history->Read(lines, version);
+	REQUIRE(lines.size() == 3);
+	CHECK(lines[0].Text == "7");
+}
+
 TEST_CASE("A single value leaves the quality level, a level sets all values")
 {
 	VizEngine::Settings settings;
```

| Before | Merged |
|---|---|
| ![The console after pulling at the edge of the viewport. Seven lines about framebuffers](../images/67c-console-all.png) | ![The same log with equal lines in one. Gray numbers such as 20x stand before them](../images/67c-console-merged.png) |

---

## Step 6: Keys

All commands are in one table since the last chapter, with their keys. The menu and the shortcuts read it. If the user changes a key in the table, both follow. We only need a page that writes into it, and a form that can be saved.

`ImGuiKeyChord` is a number. Numbers like 4658, for Ctrl+Q, are no good in a file that people read, and they can change with a new version of ImGui. So the table has text now:

**Update `Editor/src/Commands.h`:**

```diff
 	{
 		std::string Menu;                // Such as "File". A new name makes a new menu
 		std::string Name;
-		ImGuiKeyChord Keys = 0;          // Such as ImGuiMod_Ctrl | ImGuiKey_Q. 0: only in the menu
+		std::string Keys;                // Such as "Ctrl+Q". Empty: only in the menu
 		std::function<void()> Run;
 		std::function<bool()> IsOn = {};  // For a switch, which gets a check mark
 	};
+
+	/** The keys for a text such as "Ctrl+Shift+S", or 0 if it makes no sense (Chapter 67c). */
+	ImGuiKeyChord ToKeys(const std::string& text);

 	/** The menu bar, with the menus in the order of the list. */
 	void DrawMenuBar(const std::vector<Command>& commands);
```

**Update `Editor/src/Commands.cpp`:**

```diff

 #include "Commands.h"

-#include <imgui_internal.h>  // GetKeyChordName()
+#include <map>
+#include <sstream>

 namespace Editor
 {
+	ImGuiKeyChord ToKeys(const std::string& text)
+	{
+		// ImGui knows the name of each key, but not the key of a name
+		static const std::map<std::string, ImGuiKeyChord> s_Keys = []
+		{
+			std::map<std::string, ImGuiKeyChord> keys = {
+				{ "Ctrl", ImGuiMod_Ctrl }, { "Shift", ImGuiMod_Shift }, { "Alt", ImGuiMod_Alt }, { "Super", ImGuiMod_Super } };
+			for (int key = ImGuiKey_NamedKey_BEGIN; key < ImGuiKey_GamepadStart; key++)  // The keyboard comes first
+				keys.emplace(ImGui::GetKeyName(static_cast<ImGuiKey>(key)), key);
+			return keys;
+		}();
+
+		ImGuiKeyChord result = 0;
+		std::istringstream stream(text);
+		std::string name;
+		while (std::getline(stream, name, '+'))
+		{
+			const auto key = s_Keys.find(name);
+			if (key == s_Keys.end()) return 0;
+			if ((result & ~ImGuiMod_Mask_) && (key->second & ~ImGuiMod_Mask_)) return 0;  // Two keys
+			result |= key->second;
+		}
+		return (result & ~ImGuiMod_Mask_) ? result : 0;  // Ctrl alone is no command
+	}
+
 	void DrawMenuBar(const std::vector<Command>& commands)
 	{
 		if (!ImGui::BeginMainMenuBar()) return;
...
 		for (const Command& command : commands)
 		{
 			if (!ImGui::BeginMenu(command.Menu.c_str())) continue;
-			const char* keys = command.Keys ? ImGui::GetKeyChordName(command.Keys) : nullptr;
-			if (ImGui::MenuItem(command.Name.c_str(), keys, command.IsOn && command.IsOn()))
+			if (ImGui::MenuItem(command.Name.c_str(), command.Keys.c_str(), command.IsOn && command.IsOn()))
 				command.Run();
 			ImGui::EndMenu();
 		}
...
 	{
 		for (const Command& command : commands)
 		{
-			if (command.Keys && ImGui::Shortcut(command.Keys, ImGuiInputFlags_RouteGlobal))
+			const ImGuiKeyChord keys = ToKeys(command.Keys);
+			if (keys && ImGui::Shortcut(keys, ImGuiInputFlags_RouteGlobal))
 				command.Run();
 		}
 	}
```

ImGui has a function that gives the name of a key, but none for the other direction. We ask it once for the names of all keys of the keyboard, and turn the list around.

**Update `Editor/src/Panels/PreferencesPanel.h`:**

```diff
 // Chapter 67c: Preferences — all options of the editor in one window.

 #pragma once
+
+#include "Commands.h"

 #include <VizEngine/Core/FieldFile.h>

 #include <imgui.h>

 #include <string>
+#include <vector>

 namespace Editor
 {
...
 	public:
 		static constexpr const char* Name = "Preferences";

+		/** One more page, with the keys of all commands. The list must not grow after this. */
+		void AddKeys(VizEngine::FieldFile& file, std::vector<Command>& commands);
+
+		/** Keys that make no sense go back to their default. After loading. */
+		void CheckKeys(VizEngine::FieldFile& file);
+
 		void Draw(bool& isOpen, VizEngine::FieldFile& file);
+
+		/** The next key belongs to this window. No command must run now. */
+		bool IsWaitingForKey() const { return m_WaitingField >= 0; }

 	private:
 		void DrawPage(VizEngine::FieldFile& file, VizEngine::FieldGroup& group, bool isSearch);
+		void DrawKey(int field);
+		void ReadKey();
+
+		std::vector<Command>* m_Commands = nullptr;
+		VizEngine::FieldGroup* m_Keys = nullptr;
+		int m_WaitingField = -1;  // Index of the command

 		std::string m_Page;       // Name of the group. Empty: the first one
 		ImGuiTextFilter m_Search;
```

**Update `Editor/src/Panels/PreferencesPanel.cpp`:**

```diff

 #include <VizEngine/Engine.h>
 #include <VizEngine/GUI/Inspector.h>
+#include <VizEngine/Log.h>
+
+#include <imgui_internal.h>  // GetKeyChordName()

 #include <algorithm>

...
 	using VizEngine::FieldFile;
 	using VizEngine::FieldGroup;

+	static const ImVec4 s_WarningColor = { 1.0f, 0.8f, 0.3f, 1.0f };
+
+	void PreferencesPanel::AddKeys(FieldFile& file, std::vector<Command>& commands)
+	{
+		m_Commands = &commands;
+		m_Keys = &file.AddGroup("Keys", nullptr);
+		for (Command& command : commands)
+		{
+			ComponentField field;
+			field.Name = command.Menu + ": " + command.Name;
+			field.Get = [&command](void*) { return &command.Keys; };  // Not in one struct, so without the object
+			m_Keys->Type.Fields.push_back(field);
+		}
+	}
+
+	void PreferencesPanel::CheckKeys(FieldFile& file)
+	{
+		for (size_t i = 0; i < m_Commands->size(); i++)
+		{
+			const std::string& keys = (*m_Commands)[i].Keys;
+			if (keys.empty() || ToKeys(keys)) continue;
+			VP_WARN("\"{}\" cannot be the keys for \"{}\"", keys, m_Keys->Type.Fields[i].Name);
+			file.Reset(*m_Keys, i);
+		}
+	}
+
 	void PreferencesPanel::Draw(bool& isOpen, FieldFile& file)
 	{
-		if (!isOpen) return;
+		if (!isOpen)
+		{
+			m_WaitingField = -1;
+			return;
+		}

 		const float unit = ImGui::GetFontSize();
 		const ImVec2 room = ImGui::GetMainViewport()->WorkSize;
...
 		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_FirstUseEver, ImVec2(0.5f, 0.5f));
 		if (!ImGui::Begin(Name, &isOpen))
 		{
+			m_WaitingField = -1;
 			ImGui::End();
 			return;
 		}
+		if (IsWaitingForKey())
+			ReadKey();

 		m_Search.Draw("Search", 16.0f * unit);
 		const bool isSearch = m_Search.IsActive();
...
 			ImGui::SameLine();

 			ImGui::SetNextItemWidth(14.0f * ImGui::GetFontSize());
-			VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(group.Object));
+			if (&group == m_Keys)
+				DrawKey(static_cast<int>(i));
+			else
+				VizEngine::DrawField(VizEngine::Engine::Get().GetUIManager(), field, field.Get(group.Object));
 			ImGui::PopID();
 		}

...
 		}
 		ImGui::PopID();
 	}
+
+	// =========================================================================
+	// Keys
+	// =========================================================================
+
+	void PreferencesPanel::DrawKey(int field)
+	{
+		const std::string& keys = (*m_Commands)[field].Keys;
+		const bool isWaiting = m_WaitingField == field;
+		const char* label = isWaiting ? "Press the keys..." : keys.empty() ? "None" : keys.c_str();
+		// All behind ### is the ID, which stays the same with another text
+		if (ImGui::Button((std::string(label) + "###Keys").c_str(), ImVec2(14.0f * ImGui::GetFontSize(), 0.0f)))
+			m_WaitingField = isWaiting ? -1 : field;
+		ImGui::SetItemTooltip("Click, then press the new keys. Escape: leave them. Backspace: none");
+		ImGui::SameLine();
+		ImGui::TextUnformatted(m_Keys->Type.Fields[field].Name.c_str());
+
+		for (size_t i = 0; i < m_Commands->size() && !keys.empty(); i++)
+		{
+			if (static_cast<int>(i) == field || ToKeys((*m_Commands)[i].Keys) != ToKeys(keys)) continue;
+			ImGui::SameLine();
+			ImGui::TextColored(s_WarningColor, "also %s", (*m_Commands)[i].Name.c_str());
+		}
+	}
+
+	void PreferencesPanel::ReadKey()
+	{
+		std::string& keys = (*m_Commands)[m_WaitingField].Keys;
+		for (int i = ImGuiKey_NamedKey_BEGIN; i < ImGuiKey_GamepadStart; i++)
+		{
+			const ImGuiKey key = static_cast<ImGuiKey>(i);
+			const bool isModifier = key >= ImGuiKey_LeftCtrl && key <= ImGuiKey_RightSuper;
+			if (isModifier || !ImGui::IsKeyPressed(key, false)) continue;
+
+			if (key == ImGuiKey_Backspace)
+				keys.clear();
+			else if (key != ImGuiKey_Escape)
+				keys = ImGui::GetKeyChordName(ImGui::GetIO().KeyMods | key);
+			m_WaitingField = -1;
+			return;
+		}
+	}
 }
```

**`field.Get` is a function**, and that helps us here. The keys are not in one struct, but each in its own command. `ComponentBuilder` cannot describe that. But a field only has to return a pointer when somebody asks, so we write the function ourselves. The file, the search and the reset button see no difference.

**The commands must not move.** The function has a reference to a command in the vector. If the vector grew later, it would point into freed memory. `AddKeys()` is therefore called after the last command.

**Two commands with the same keys** are allowed, with a warning on both rows. If we refused, you could not swap two keys without a detour.

**Keys that make no sense**, such as `Ctrl+Banana`, go back to their default when the file is loaded, with a line in the log. Without this, a typing error in the file would mean that Quit has no key.

![The page Keys. Preferences and Quit both have F5, and a yellow text behind each of them names the other one](../images/67c-keys.png)

**Update `Editor/src/EditorApp.cpp`:**

```diff

 #include "EditorApp.h"

+#include <VizEngine/Core/Input.h>
 #include <VizEngine/Core/SceneRuntime.h>
 #include <VizEngine/Engine.h>
 #include <VizEngine/Renderer/EntityShapes.h>
...
 	void EditorApp::AddCommands()
 	{
 		// A command that switches something on and off
-		const auto addSwitch = [this](const char* menu, const char* name, ImGuiKeyChord keys, bool& value)
+		const auto addSwitch = [this](const char* menu, const char* name, const char* keys, bool& value)
 		{
 			m_Commands.push_back({ menu, name, keys, [&value] { value = !value; }, [&value] { return value; } });
 		};
-		m_Commands.push_back({ "File", "Preferences", ImGuiMod_Ctrl | ImGuiKey_Comma, [this] { m_ShowPreferences = true; } });
-		m_Commands.push_back({ "File", "Quit", ImGuiMod_Ctrl | ImGuiKey_Q, [] { Engine::Get().Quit(); } });
-		addSwitch("View", "Lights and Cameras", ImGuiMod_Ctrl | ImGuiKey_L, m_Viewport.Options.ShowShapes);
-		addSwitch("View", "Overlay", 0, m_Viewport.Options.ShowOverlay);
-		m_Commands.push_back({ "View", "Go to the Camera of the Scene", 0, [this]
+		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
+		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
+		addSwitch("View", "Lights and Cameras", "Ctrl+L", m_Viewport.Options.ShowShapes);
+		addSwitch("View", "Overlay", "", m_Viewport.Options.ShowOverlay);
+		m_Commands.push_back({ "View", "Go to the Camera of the Scene", "", [this]
 		{
 			m_Viewport.GoToSceneCamera(Engine::Get().GetSceneRuntime().GetScene());
 		} });
-		addSwitch("Window", ViewportPanel::Name, 0, m_Open.Viewport);
-		addSwitch("Window", ConsolePanel::Name, 0, m_Open.Console);
-		m_Commands.push_back({ "Window", "Reset Layout", 0, [this] { m_ResetLayout = true; } });
+		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
+		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
+		m_Commands.push_back({ "Window", "Reset Layout", "", [this] { m_ResetLayout = true; } });
 	}

 	// Chapter 67c
...
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
 		m_Console.DescribeOptions(m_File);
+		m_Preferences.AddKeys(m_File, m_Commands);
 		m_File.AddGroup("Panels", m_Open)
 			.NotInInspector()  // The menu does it
 			.Field(ViewportPanel::Name, &OpenPanels::Viewport)
 			.Field(ConsolePanel::Name, &OpenPanels::Console);

 		m_File.Load();
+		m_Preferences.CheckKeys(m_File);
 	}

 	void EditorApp::OnDestroy()
...
 	void EditorApp::OnImGuiRender()
 	{
 		DrawMenuBar(m_Commands);
-		RunShortcuts(m_Commands);
+		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c)
+		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured())
+			RunShortcuts(m_Commands);
 		PlacePanels();
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console);
```

**There are two moments when no command may run.** The first is while the page waits for a key. If you pressed Ctrl+Q there, you would want to assign it, and not to leave. The second is while you fly. You may put a command on the single key W now, and then it would run with each step forward.

---

## Step 7: Doing Nothing

When is an editor idle? If the user has not touched anything for some seconds, and nothing moves. Or at once, if another window has the focus. This is a small piece of logic with a clock, so it goes into the core, where a test can give it any time it likes:

**Create `Editor/src/Core/IdleTimer.h`:**

```cpp
// Editor/src/Core/IdleTimer.h
// Chapter 67c: Preferences — decides when the editor can draw fewer pictures.

#pragma once

#include <VizEngine/Core/FieldFile.h>

namespace Editor
{
	struct PowerOptions
	{
		bool SlowDown = true;
		float Delay = 3.0f;  // Seconds
		int FrameRate = 10;
	};

	class IdleTimer
	{
	public:
		PowerOptions Options;

		/**
		 * Call it in each frame.
		 * @param now Seconds, of a clock that never stops
		 * @param isBusy The user does something, or something still moves
		 */
		void Update(double now, bool isBusy, bool hasFocus)
		{
			if (isBusy)
				m_LastBusy = now;
			// Without the focus, there is no reason to wait. But the mouse can still move over the window
			m_IsIdle = Options.SlowDown && !isBusy && (!hasFocus || now - m_LastBusy >= Options.Delay);
		}

		bool IsIdle() const { return m_IsIdle; }

		/** For Engine::SetIdleWait() */
		double GetWait() const { return m_IsIdle ? 1.0 / Options.FrameRate : 0.0; }

		void DescribeOptions(VizEngine::FieldFile& file)
		{
			file.AddGroup("Power", Options)
				.Field("Slow Down", &PowerOptions::SlowDown).Help("Draw fewer pictures while another window has the focus, or while you do nothing")
				.Field("Delay", &PowerOptions::Delay, { 0.5f, 60.0f }).Help("Seconds without mouse and keys, before the editor slows down")
				.Field("Pictures per Second", &PowerOptions::FrameRate, { 1.0f, 60.0f }).Help("While it is slow. Any input ends this at once");
		}

	private:
		double m_LastBusy = 0.0;
		bool m_IsIdle = false;
	};
}
```

The engine only gets the ability to wait. When to use it is a decision of the program:

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff
     class VizEngine_API GLFWManager
     {
     public:
-        GLFWManager(unsigned int width, unsigned int height, const std::string& title, bool debugContext = false);
+        GLFWManager(unsigned int width, unsigned int height, const std::string& title, bool debugContext = false,
+            bool maximized = false);
         ~GLFWManager();

         void PollEvents();
+        void WaitEvents(double seconds);  // Returns after the first event, or when the time is over (Chapter 67c)
         void ProcessInput();
         bool WindowShouldClose();
         void SwapBuffers();
...
         static void WindowCloseCallback(GLFWwindow* window);
         static void WindowFocusCallback(GLFWwindow* window, int focused);
         static void CharCallback(GLFWwindow* window, unsigned int codepoint);
-        void Init(unsigned int width, unsigned int height, const std::string& title, bool debugContext);
+        void Init(unsigned int width, unsigned int height, const std::string& title, bool debugContext, bool maximized);
         void Shutdown();
     };
 }
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff

 namespace VizEngine
 {
-    GLFWManager::GLFWManager(unsigned int width, unsigned int height, const std::string& title, bool debugContext)
+    GLFWManager::GLFWManager(unsigned int width, unsigned int height, const std::string& title, bool debugContext, bool maximized)
         : m_Window(nullptr)
     {
-        Init(width, height, title, debugContext);
+        Init(width, height, title, debugContext, maximized);
     }

     GLFWManager::~GLFWManager()
...
         Shutdown();
     }

-    void GLFWManager::Init(unsigned int width, unsigned int height, const std::string& title, bool debugContext)
+    void GLFWManager::Init(unsigned int width, unsigned int height, const std::string& title, bool debugContext, bool maximized)
     {
         // Initialize GLFW
         if (!glfwInit())
...
         glfwWindowHint(GLFW_OPENGL_FORWARD_COMPAT, GL_TRUE);
 #endif
         glfwWindowHint(GLFW_OPENGL_DEBUG_CONTEXT, debugContext ? GLFW_TRUE : GLFW_FALSE);
+        glfwWindowHint(GLFW_MAXIMIZED, maximized ? GLFW_TRUE : GLFW_FALSE);  // Chapter 67c

         // Create window
         m_Window = glfwCreateWindow(width, height, title.c_str(), NULL, NULL);
...
         glfwPollEvents();
     }

+    void GLFWManager::WaitEvents(double seconds)
+    {
+        glfwWaitEventsTimeout(seconds);
+    }
+
     void GLFWManager::SwapBuffers()
     {
         glfwSwapBuffers(m_Window);
```

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 		void SetVSync(bool enable);

 		/**
+		 * Wait before each frame until something happens, but at most this long (Chapter 67c). 0: never wait.
+		 * For programs in which nothing moves by itself. The clock of the game stands still while we wait.
+		 */
+		void SetIdleWait(double seconds) { m_IdleWait = seconds; }
+
+		/**
 		 * Back to the values of CreateApplication(), also for the size of the window.
 		 */
 		void ResetSettings();
...

 		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
+		double m_IdleWait = 0.0;  // Seconds (Chapter 67c)
+		bool m_HasNewEvent = false;  // Ends the wait
 		bool m_Running = false;
 		bool m_SceneInWindow = true;  // Chapter 67b
 		bool m_HasDebugContext = false;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 				// Nobody is in a loop over the entities now. The time for loading is no time of the game (Chapter 65)
 				if (SwitchScene())
 					prevTime = glfwGetTime();
+
+				// Waiting is no time of the game either (Chapter 67c)
+				if (m_IdleWait > 0.0)
+				{
+					// Again and again, because Wayland also wakes us for messages that are no input
+					m_HasNewEvent = false;
+					const double end = glfwGetTime() + m_IdleWait;
+					for (double rest = m_IdleWait; rest > 0.0 && !m_HasNewEvent; rest = end - glfwGetTime())
+						m_Window->WaitEvents(rest);
+					prevTime = glfwGetTime();
+				}

 				// Delta time calculation
 				double currentTime = glfwGetTime();
...
 				m_Settings.Window.Width,
 				m_Settings.Window.Height,
 				config.Title.c_str(),
-				graphicsDebug
+				graphicsDebug,
+				m_Settings.Window.Maximized
 			);
 		}
 		catch (const std::exception& e)
...
 		glfwGetWindowSize(m_Window->GetWindow(), &width, &height);

 		// A minimized window can have the size 0
-		const bool maximized = glfwGetWindowAttrib(m_Window->GetWindow(), GLFW_MAXIMIZED) == GLFW_TRUE;
-		if (maximized || std::min(width, height) < WindowSettings::MinSize)
+		if (std::min(width, height) < WindowSettings::MinSize)
+			return;
+
+		// A maximized one has the size of the screen. Keep the one from before (Chapter 67c)
+		m_Settings.Window.Maximized = glfwGetWindowAttrib(m_Window->GetWindow(), GLFW_MAXIMIZED) == GLFW_TRUE;
+		if (m_Settings.Window.Maximized)
 			return;

 		m_Settings.Window.Width = width;
...

 	void Engine::OnEvent(Event& e)
 	{
+		m_HasNewEvent = true;  // Chapter 67c
+
 		if (e.GetEventType() == EventType::WindowResize)
 		{
 			RememberWindowSize();
```

**Why is there a loop around the waiting?** Our first version had one call to `WaitEvents()`. The timer said "idle", and the editor still made 60 frames per second. On Wayland, the function also returns for messages between the window and the desktop, for example when a picture has been shown. After each picture there was such a message, so each picture caused the next one. Now only what arrives in `OnEvent()` ends the wait: keys, mouse, size, focus.

**The time of the wait does not count.** This is the line that you know from loading a scene (**Chapter 65**). Without it, the first frame after a break would have a time step of a tenth of a second, and the camera would begin with a jump.

A game never calls `SetIdleWait()`, so nothing changes for it.

Did you see the other change in this file? `GLFWManager` can open a window that is already maximized. It belongs to the engine's settings, so all programs get it:

**Update `VizEngine/src/VizEngine/Core/Settings.h`:**

```diff
 		int Width = 800;
 		int Height = 800;
 		bool VSync = true;
+		bool Maximized = false;  // Then Width and Height are those from before (Chapter 67c)
 	};

 	enum class QualityLevel
```

**Update `VizEngine/src/VizEngine/Core/Settings.cpp`:**

```diff
 		Read(window, "width", settings.Window.Width, WindowSettings::MinSize, WindowSettings::MaxSize);
 		Read(window, "height", settings.Window.Height, WindowSettings::MinSize, WindowSettings::MaxSize);
 		Read(window, "vsync", settings.Window.VSync);
+		Read(window, "maximized", settings.Window.Maximized);  // Chapter 67c

 		Read(root, "debugContext", settings.DebugContext);

...
 		root["window"] = {
 			{ "width", settings.Window.Width },
 			{ "height", settings.Window.Height },
-			{ "vsync", settings.Window.VSync }
+			{ "vsync", settings.Window.VSync },
+			{ "maximized", settings.Window.Maximized }
 		};
 		if (settings.DebugContext)
 			root["debugContext"] = *settings.DebugContext;
```

**Update `Tests/src/SettingsTests.cpp`:**

```diff
 {
 	SettingsFile test;
 	Settings settings;
-	settings.Window = { 1600, 900, false };
+	settings.Window = { 1600, 900, false, true };
 	settings.DebugContext = true;
 	settings.Graphics = { RenderPathType::Deferred, QualityLevel::Custom, false, 24, false, 100, false, 1024 };
 	SaveSettings(test.File, settings);
...
 	CHECK(loaded.Window.Width == 1600);
 	CHECK(loaded.Window.Height == 900);
 	CHECK_FALSE(loaded.Window.VSync);
+	CHECK(loaded.Window.Maximized);  // Chapter 67c
 	CHECK(loaded.DebugContext == true);
 	CHECK(loaded.Graphics.Path == RenderPathType::Deferred);
 	CHECK(loaded.Graphics.Level == QualityLevel::Custom);
```

`Width` and `Height` stay those of the window before. If you make it smaller again, it has a sensible size. The window is created maximized, and not enlarged afterwards. Otherwise you would see it jump at each start. We do not store the *place* of the window: on Wayland, a program does not know it.

In the editor, the pieces come together:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		void DescribeOptions(VizEngine::FieldFile& file);
 		void SavePlace();  // Of the camera, in the scene that is open
 		void GoToSceneCamera(VizEngine::Scene& scene);
+		bool IsMoving() const { return m_Camera.IsMoving(); }

 	private:
 		CameraInput ReadInput();
```

**Update `Editor/src/EditorApp.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Core/IdleTimer.h"
 #include "Core/LogHistory.h"
 #include "Core/RenderingOptions.h"
 #include "Panels/ConsolePanel.h"
...
 		void OnCreate() override;
 		void OnSceneLoaded(VizEngine::Scene& scene) override;
 		void OnUpdate(float deltaTime) override;
+		void OnEvent(VizEngine::Event& event) override;
 		void OnImGuiRender() override;
 		void OnDestroy() override;

...
 		void AddCommands();
 		void LoadPreferences();
 		void ApplyRendering();
+		void UpdateIdle();
 		void PlacePanels();

 		std::vector<Command> m_Commands;
...
 		VizEngine::FieldFile m_File{ VizEngine::Paths::GetUserFile(".preferences.json") };
 		PreferencesPanel m_Preferences;
 		RenderingOptions m_Rendering;
+		IdleTimer m_Idle;
+		bool m_HasFocus = true;  // The window gets the keys
 		bool m_WasWidgetActive = false;

 		// Which panels are open
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 #include <VizEngine/Core/Input.h>
 #include <VizEngine/Core/SceneRuntime.h>
 #include <VizEngine/Engine.h>
+#include <VizEngine/Events/ApplicationEvent.h>
 #include <VizEngine/Renderer/EntityShapes.h>
 #include <VizEngine/Renderer/SceneRenderer.h>

...
 		m_Rendering.Read({});  // The values before Load() are the defaults
 		m_Rendering.Describe(m_File);
 		m_Console.DescribeOptions(m_File);
+		m_Idle.DescribeOptions(m_File);
 		m_Preferences.AddKeys(m_File, m_Commands);
 		m_File.AddGroup("Panels", m_Open)
 			.NotInInspector()  // The menu does it
...
 		m_Viewport.Update();
 	}

+	void EditorApp::OnEvent(VizEngine::Event& event)
+	{
+		if (event.GetEventType() == VizEngine::EventType::WindowFocus)
+			m_HasFocus = true;
+		else if (event.GetEventType() == VizEngine::EventType::WindowLostFocus)
+			m_HasFocus = false;
+	}
+
 	void EditorApp::OnImGuiRender()
 	{
 		DrawMenuBar(m_Commands);
...
 		if (m_WasWidgetActive && !isWidgetActive)
 			m_File.Save();
 		m_WasWidgetActive = isWidgetActive;
+		UpdateIdle();
 	}

 	void EditorApp::ApplyRendering()
...
 			engine.GetSceneRenderer().ApplyGraphics(engine.GetGraphicsSettings());
 		if (m_Rendering.VSync != engine.GetSettings().Window.VSync)
 			engine.SetVSync(m_Rendering.VSync);
+	}
+
+	void EditorApp::UpdateIdle()
+	{
+		// The trail has everything that ImGui got from mouse and keyboard for this frame
+		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown();
+		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), m_HasFocus);
+		Engine::Get().SetIdleWait(m_Idle.GetWait());
 	}

 	// The whole window below the menu bar is a place for panels. ImGui keeps the user's own layout in a file
```

**`InputEventsTrail`** is a list that ImGui keeps for itself, in `imgui_internal.h`. It has every event of this frame. Without it, we would have to compare the mouse, the wheel, and a hundred keys with the last frame.

**A camera that still glides is not idle.** That is why `IsMoving()` had to be honest.

**Update `Editor/CMakeLists.txt`:**

```diff
 add_library(EditorCore STATIC
     src/Core/EditorCamera.cpp
     src/Core/EditorCamera.h
+    src/Core/IdleTimer.h
     src/Core/LogHistory.cpp
     src/Core/LogHistory.h
     src/Core/RenderingOptions.cpp
```

**Update `Tests/src/EditorTests.cpp`:**

```diff
 #include <doctest.h>

 #include <Core/EditorCamera.h>
+#include <Core/IdleTimer.h>
 #include <Core/LogHistory.h>
 #include <Core/RenderingOptions.h>

...
 	CHECK(lines[0].Text == "7");
 }

+TEST_CASE("The editor slows down without input or without the focus")
+{
+	Editor::IdleTimer timer;
+	timer.Update(10.0, true, true);
+	CHECK_FALSE(timer.IsIdle());
+	CHECK(timer.GetWait() == 0.0);
+	timer.Update(12.0, false, true);
+	CHECK_FALSE(timer.IsIdle());
+	timer.Update(13.0, false, true);
+	CHECK(timer.IsIdle());
+	CHECK(timer.GetWait() == doctest::Approx(0.1));
+
+	timer.Update(13.1, true, true);
+	CHECK_FALSE(timer.IsIdle());
+	timer.Update(13.2, false, false);  // At once
+	CHECK(timer.IsIdle());
+
+	timer.Options.SlowDown = false;
+	timer.Update(99.0, false, false);
+	CHECK_FALSE(timer.IsIdle());
+}
+
 TEST_CASE("A single value leaves the quality level, a level sets all values")
 {
 	VizEngine::Settings settings;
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

1. **The window.** Press Ctrl+, and pull at **Speed**. A small **x** appears in front of it. Click on it, and the speed is 5 again.
2. **Search.** Type `time`:

   ![The preferences with the word time in the search field. Three options from two pages are left](../images/67c-search.png)

3. **Smoothing.** Fly with 0, with 0.1 and with 0.5, and let go of W each time. Take what you like best.
4. **Back again.** Fly to the duck, close the console with its **x**, and restart the editor. You are at the duck, and the console is closed. **View > Go to the Camera of the Scene** brings you back to the start, and **Window > Reset Layout** brings the console.
5. **Numbers.** Switch on **View > Overlay**. Set the resolution to 50, and watch the size of the picture and the GPU time.
6. **Quality.** On the page **Rendering**, switch SSAO off. The quality is now Custom. Choose Medium, and SSAO is on again. Start the Sandbox: its quality has not changed.
7. **Keys.** Click on the button of **View: Overlay**, and press O. The menu shows the new key, and O switches the overlay. Hold the right mouse button and press O: nothing happens.
8. **Idle.** With the overlay on, take your hand off the mouse and wait. After three seconds, the number of pictures falls to 10. It is an average, so it needs a moment. Move the mouse, and it is back.
9. **A mistake.** Close the editor, delete a comma in `Editor.preferences.json`, and start it. The log has a warning with the new name of the file, and all options have their defaults.

---

## What Does It Cost?

Measured in a release build with VSync at 60 Hz, with an RTX 5080 and a window of 1600 x 900.

| | |
|---|---|
| CPU time of the editor in 8 seconds, without slowing down | 0.65 s |
| The same while idle | 0.12 s |

The resolution, without VSync, in a window of 2560 x 1440. The viewport has 2560 x 1040 pixels of it:

| Resolution | GPU time of the viewport |
|---|---|
| 100 % | 1.56 ms |
| 50 % | 0.50 ms |

A quarter of the pixels needs a third of the time. The shadow maps, for example, are as large as before. In a small window, there is hardly any difference on this card. On a laptop, it can decide whether flying is smooth.

---

## Limits of the Method

- **The keys for flying are fixed.** W, A, S, D, Q and E are not commands. They are held, and not pressed once.
- **Two editors at the same time** still overwrite each other. For each group, the last one that saves wins.
- **Nothing is saved after a key.** If you switch the overlay with a key, it is in the file only after the next click on a widget, or at the end.
- **The file only grows.** A place for the camera stays, also when its scene is deleted or has another name.
- **Options do not know each other.** The field of view has no effect while **Lens of the Scene** is on. Only the help text says so. The slider is not gray.
- **While idle, things that move by themselves would stutter.** In our editor, there are none.
- **The names are part of the file.** If you call "Speed" something else in the code, everybody loses their speed.
- **`imgui_internal.h`** may change with each version of ImGui. We use it for the trail of events and for the names of keys.
- **Windows.** All tests pass in a build with Clang, in Wine on Linux. We have not tried Visual Studio or a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The reset button brings back the last values, not the defaults | The object was changed before `Load()` | `Load()` comes first. What is in the object before it is the default |
| A crash on the page **Keys** | A command was added after `AddKeys()`, and the vector has moved | All commands first, then `AddKeys()` |
| The editor is idle, but still draws 60 frames per second | One call to `WaitEvents()`, without the loop | Wait until `m_HasNewEvent` is true or the time is over |
| Ctrl+Q closes the editor while you want to assign it | Commands run while the page waits | Ask `IsWaitingForKey()` before `RunShortcuts()` |
| `GLFW/glfw3.h` not found in the editor | A file of the editor includes `GLFWManager.h` | The editor does not link GLFW. Use the events, as in `EditorApp::OnEvent()` |
| The camera jumps at the first key after a break | The time of the wait counts as a frame | Set `prevTime` after the wait |
| The quality is always the one from the first start | The group **Rendering** is saved in both files | `NotSaved()` |

---

## Milestone

**Chapter 67c Complete — Preferences**

At this point, your engine has:

**A file for any object with fields**, with limits, defaults, and respect for what it does not know.

**Options in one line.** The window, the search, the help and the reset button come from it.

**An editor that remembers**: the camera in each scene, the speed, the panels, the keys, the window.

**An editor that rests** when you do.

---

## Exercises

1. **One more option.** Without flying, one step of the wheel moves the camera by a fifth of the speed. Make this number an option with limits and a help text. *Check:* you have changed two files, `EditorCamera.h` and `EditorCamera.cpp`. The option has a slider, is found by the search, and survives a restart.
2. **Where have I changed something?** Show the number of options that are not the default behind the name of each page, such as `Camera (2)`. *Check:* pull at two sliders of the camera, and the number is 2. After **Reset Page**, it is gone. The list must not jump when the text changes: remember `###`.
3. **Say that you rest.** Write `Idle` into the first line of the overlay while the editor slows down, instead of the number of pictures. *Check:* wait for three seconds without touching anything, and the word appears. It is gone with the first movement of the mouse.

---

## What's Next

The editor does what you want now, but it still looks the way ImGui looks at its first start: blue, with a small pixel font, and with one arrangement of the panels.

**Chapter 67d: Themes and Layouts** gives it colors that you can choose, a font that fits your display, and layouts with names.

> **Next:** [Chapter 67d: Themes and Layouts](67d_ThemesAndLayouts.md)

> **Previous:** [Chapter 67b: The Editor Program](67b_TheEditorProgram.md)

> **Index:** [Table of Contents](INDEX.md)
