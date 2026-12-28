\newpage

# Chapter 67e: Scene Documents

The editor can show a scene, but it cannot keep one. In this chapter, it gets what every program for documents has: New, Open, Save and Save As, a mark for changes that are not saved, and a question before they are lost.

---

## Introduction

Start the editor of the last chapter and open the menu **File**. There are two entries: Preferences and Quit. The editor opens the first scene of the project, and that is the only one you will ever see.

Saving looks easy, because `SaveScene()` exists since **Chapter 59**. The hard part is another question: *is there anything to save?* The editor has to know it when you close the window. If it does not ask, an hour of work is gone. If it always asks, you learn to click it away, and then an hour of work is gone too.

The usual answer is a flag. Each tool that changes something sets it, and saving clears it. This has two weak points:

- **Somebody forgets it.** An editor gets dozens of tools. One that does not set the flag loses work, and nobody notices until it happens.
- **It never goes back.** Move an object, and move it back. The scene is the same as in the file, but the flag says that it has changed.

**This chapter's solution**: we compare. A scene is a text, since we can write it into a file. If we keep the text of the last save in memory, the scene has changed if its text is a different one now. No tool has to report anything.

The idea to keep from this chapter:

> **Do not record that something has changed. Look at whether it is different.**

---

## What We're Building

![The editor with the menu File open: New Scene, Open Scene, Save Scene, Save Scene As, Preferences and Quit. At the right end of the menu bar is the name of the scene with a star](../images/67e-menu.png)

| Class / File | Description |
|---|---|
| **SceneFile.h** update | `WriteSceneText()` and `ReadSceneText()`: a scene without a file. `CheckScene()`: why it cannot be saved. |
| **SceneRuntime** update | `RestoreScene()`: a scene can come from a text. |
| **Application**, **Engine** update | `CanQuit()`: the application may refuse to end. `SetTitle()`. |
| **SceneDocument** | New. What is saved, and what is not. |
| **MakeNewScene()** | New. A camera, a sun and a sky. |
| **ListScenes()**, **ListFolders()** | New. What the popups show. |
| **MoveSceneCamera()** | New. The first change that the editor can make. |
| **SceneFiles** | New. The commands and their popups. |
| **SceneDocumentTests.cpp** | Seven tests. |

---

## Background

### What does it cost to compare?

Writing a whole scene as text only to see if one number is different sounds like a waste. So we measured it, in a release build:

| Scene | Size of the text | Time |
|---|---|---|
| Sandbox | 17 KB | 0.3 ms |
| Street | 19 KB | 0.2 to 0.5 ms |
| Sandbox with 6000 more small entities | 2.7 MB | 11 ms |

For our scenes, it does not matter. For a large one, 11 ms are too much for each frame, but fine once after a click. That decides *when* we compare: after the user has done something, and at most twice per second. Before a question, we always compare, because there the answer has to be exact.

### Which two texts?

It would be natural to compare with the file. But people edit scene files by hand. `0.50` and `0.5` are the same number, and an entry that is missing in the file has a default. The file and our text differ in many places, although nothing has changed.

So we compare our text with our text: the one from right after loading with the one of now. The same function has written both. For this to work, it must give the same text each time, also after the way through a file. Our scene file has had this property since **Chapter 59**: entities and fields have a fixed order, and each number is written so that reading gives the same number back.

### Who may say no?

Until now, the loop of the engine ends if somebody clicks on the X of the window. A program with documents has to be able to answer: wait, I have a question first. The engine cannot ask it, because it does not know what a document is. So it only asks the application, "may I end?", and the application says yes or no.

```mermaid
flowchart TD
    X[X of the window, or Quit] --> C{"CanQuit()"}
    C -->|nothing changed| E[End]
    C -->|changed: no| Q[Question]
    Q -->|Save| S[Save, then Quit again]
    Q -->|Don't Save| D[Quit again]
    Q -->|Cancel| G[Go on]
    S --> E
    D --> E
```

---

## Step 1: A Scene Without a File

`SaveScene()` does three things: it checks if the scene can be saved, makes the JSON, and writes the file. `LoadScene()` reads a file and fills the scene. We take them apart, so that the parts without a file can be used alone:

**Update `VizEngine/src/VizEngine/Core/SceneFile.h`:**

```diff

 #include "VizEngine/Core.h"
 #include <filesystem>
+#include <string>

 namespace VizEngine
 {
...
 	 * @return False if there is no such file, or if it is not a scene. Then the scene is unchanged
 	 */
 	VizEngine_API bool LoadScene(const std::filesystem::path& file, Scene& scene);
+
+	/**
+	 * What SaveScene() would write now, letter by letter (Chapter 67e). Two equal texts are two equal scenes.
+	 * It does not ask CheckScene(), so what a file could not keep is missing in the text.
+	 */
+	VizEngine_API std::string WriteSceneText(Scene& scene);
+
+	/**
+	 * LoadScene() for a text (Chapter 67e).
+	 * @param name Only for the log
+	 */
+	VizEngine_API bool ReadSceneText(const std::string& text, const std::string& name, Scene& scene);
+
+	/** Why SaveScene() would refuse this scene (Chapter 67e). Empty if it can be saved. */
+	VizEngine_API std::string CheckScene(const Scene& scene);
 }
```

**Update `VizEngine/src/VizEngine/Core/SceneFile.cpp`:**

```diff
+
 #include "SceneFile.h"
 #include "Assets.h"
 #include "Components.h"
...
 		root["Entities"] = std::move(entities);
 	}

-	bool SaveScene(const fs::path& file, Scene& scene)
-	{
-		entt::registry& registry = scene.GetRegistry();
-		for (entt::entity entity : registry.view<entt::entity>(entt::exclude<Transient>))
-			scene.GetID(entity);  // Every entity that we save needs one from here on (Chapter 62)
-
+	// Everything that belongs into the file
+	static std::vector<entt::entity> CollectScene(const Scene& scene)
+	{
 		std::vector<entt::entity> saved;
 		for (entt::entity root : scene.GetRoots())
 			Collect(scene, root, saved);
+		return saved;
+	}
+
+	std::string CheckScene(const Scene& scene)
+	{
+		const entt::registry& registry = scene.GetRegistry();
+		const std::vector<entt::entity> saved = CollectScene(scene);

 		// Its parts are not there, so references to them would get lost (Chapter 60)
 		for (entt::entity entity : saved)
 		{
 			const auto* copy = registry.try_get<PrefabCopy>(entity);
-			if (!copy || !copy->Source->IsMissing) continue;
-			VP_CORE_ERROR("The scene is not saved, because {} is missing. Repair it and load the scene again, or delete the copy", copy->Source->Path);
-			return false;
+			if (copy && copy->Source->IsMissing)
+				return copy->Source->Path + " is missing. Repair it and load the scene again, or delete the copy";
 		}

 		// They would be in neither of the two files (Chapter 60b)
 		for (entt::entity entity : saved)
 		{
 			const auto* part = registry.try_get<PrefabPart>(entity);
-			if (!part || !part->IsNew) continue;
-			VP_CORE_ERROR("The scene is not saved, because {} has new parts. Apply them to the prefab, or revert the copy", registry.get<PrefabCopy>(part->Copy).Source->Path);
-			return false;
-		}
+			if (part && part->IsNew)
+				return registry.get<PrefabCopy>(part->Copy).Source->Path + " has new parts. Apply them to the prefab, or revert the copy";
+		}
+		return "";
+	}
+
+	static json WriteScene(Scene& scene)
+	{
+		for (entt::entity entity : scene.GetRegistry().view<entt::entity>(entt::exclude<Transient>))
+			scene.GetID(entity);  // Every entity that we save needs one from here on (Chapter 62)

 		json root;
 		root["Version"] = s_Version;
 		if (const entt::entity camera = scene.GetActiveCamera(); camera != entt::null)
 			root["Camera"] = scene.GetID(camera).ToText();
 		FileContext context;
-		WriteEntities(root, scene, saved, context);
+		WriteEntities(root, scene, CollectScene(scene), context);
+		return root;
+	}
+
+	bool SaveScene(const fs::path& file, Scene& scene)
+	{
+		if (const std::string fault = CheckScene(scene); !fault.empty())
+		{
+			VP_CORE_ERROR("The scene is not saved, because {}", fault);
+			return false;
+		}
+		const json root = WriteScene(scene);
 		if (!WriteJson(file, root)) return false;

 		VP_CORE_INFO("Saved {} entities to {}", root["Entities"].size(), Paths::ToUtf8(file));
 		return true;
+	}
+
+	std::string WriteSceneText(Scene& scene)
+	{
+		return WriteScene(scene).dump(2) + '\n';  // As in WriteJson()
 	}

 	// The ID in an entry of a JSON object. Nothing if it is missing or wrong
...
 		return object != entry.end() && object->is_object() ? *object : s_Empty;
 	}

+	// After parsing, wherever the text came from (Chapter 67e)
+	static bool CheckRoot(const json& root, const std::string& name)
+	{
+		if (!root.is_object() || !root.contains("Entities") || !root["Entities"].is_array())
+		{
+			VP_CORE_ERROR("{} is missing or has no entities", name);
+			return false;
+		}
+		const auto version = root.find("Version");
+		if (version == root.end() || !version->is_number_integer() || version->get<int>() > s_Version)
+		{
+			VP_CORE_ERROR("{} has no version, or comes from a newer engine", name);
+			return false;
+		}
+		return true;
+	}
+
 	bool ReadRoot(const fs::path& file, json& root)
 	{
-		const std::string name = Paths::ToUtf8(file);
 		std::ifstream stream(file);
 		root = json::parse(stream, nullptr, false);  // false: no exception (Chapter 55)
-		if (!root.is_object() || !root.contains("Entities") || !root["Entities"].is_array())
-		{
-			VP_CORE_ERROR("{} is missing or has no entities", name);
-			return false;
-		}
-		const auto version = root.find("Version");
-		if (version == root.end() || !version->is_number_integer() || version->get<int>() > s_Version)
-		{
-			VP_CORE_ERROR("{} has no version, or comes from a newer engine", name);
-			return false;
-		}
-		return true;
+		return CheckRoot(root, Paths::ToUtf8(file));
 	}

 	void ReadMaterials(const json& root, const std::string& file, FileContext& context)
...
 		}
 	}

-	bool LoadScene(const fs::path& file, Scene& scene)
-	{
-		// First look at the text. If something is wrong here, the scene stays as it is
-		const std::string name = Paths::ToUtf8(file);
-		json root;
-		if (!ReadRoot(file, root)) return false;
-
+	static void ReadScene(const json& root, const std::string& name, Scene& scene)
+	{
 		scene.Clear();
 		entt::registry& registry = scene.GetRegistry();
 		FileContext context;
...
 			VP_CORE_WARN("{}: the scene has no camera", name);

 		VP_CORE_INFO("Loaded {} entities from {}", created.size(), name);
+	}
+
+	// Both first look at the text. If something is wrong there, the scene stays as it is
+	bool LoadScene(const fs::path& file, Scene& scene)
+	{
+		json root;
+		if (!ReadRoot(file, root)) return false;
+		ReadScene(root, Paths::ToUtf8(file), scene);
+		return true;
+	}
+
+	bool ReadSceneText(const std::string& text, const std::string& name, Scene& scene)
+	{
+		const json root = json::parse(text, nullptr, false);
+		if (!CheckRoot(root, name)) return false;
+		ReadScene(root, name, scene);
 		return true;
 	}
 }
```

**Nothing new happens here.** Nearly every line existed before and has moved. `SaveScene()` is now these three parts in a row, and does the same as before.

**`CheckScene()` returns a sentence, and not `false`.** `SaveScene()` has refused some scenes since **Chapter 60**, for example if a prefab file is missing. The reason was only in the log. An editor has to show it to somebody who is not looking at the log.

**`WriteSceneText()` does not check.** A scene with a missing prefab cannot be saved, but we still want to know if it has changed. The comment says what this costs: such a text is not complete, so it is good for comparing, and not for keeping.

---

## Step 2: The Runtime Takes a Text

`SwitchScene()` from **Chapter 65** is a request. The scene comes before the next frame, when nobody is in the middle of a loop over the entities. A scene from a text needs the same care, so it goes the same way:

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.h`:**

```diff
 #include "VizEngine/Core/Scene.h"
 #include <functional>
 #include <string>
+#include <utility>
 #include <vector>

 namespace VizEngine
...
 		 * in the middle of a loop. Then it calls Application::OnSceneLoaded().
 		 * The last request counts. If the file is missing or broken, the old scene stays.
 		 */
-		void SwitchScene(const std::string& path) { m_WantedPath = path; }
+		void SwitchScene(const std::string& path) { RestoreScene("", path); }
+
+		/**
+		 * The same with a text from WriteSceneText() instead of a file (Chapter 67e).
+		 * @param path What GetScenePath() says afterwards. Empty for a scene that has no file yet
+		 */
+		void RestoreScene(std::string text, const std::string& path)
+		{
+			m_WantedText = std::move(text);
+			m_WantedPath = path;
+		}
+
+		/** After the scene has been saved under another name (Chapter 67e). */
+		void SetScenePath(const std::string& path) { m_ScenePath = path; }

 		/**
 		 * Add game logic. Not from inside a system.
...
 		Scene m_Scene;
 		std::string m_ScenePath;
 		std::string m_WantedPath;
+		std::string m_WantedText;  // Empty: read the file
 		std::vector<System> m_Systems;
 		bool m_SmoothMotion = true;
 	};
```

**Update `VizEngine/src/VizEngine/Core/SceneRuntime.cpp`:**

```diff

 	bool SceneRuntime::LoadWantedScene()
 	{
-		if (m_WantedPath.empty()) return false;
+		if (m_WantedPath.empty() && m_WantedText.empty()) return false;

 		const std::string path = std::exchange(m_WantedPath, "");
-		if (!LoadScene(Paths::Resolve(path), m_Scene)) return false;
+		const std::string text = std::exchange(m_WantedText, "");  // Chapter 67e
+		if (!text.empty())
+		{
+			if (!ReadSceneText(text, path.empty() ? "a new scene" : path, m_Scene)) return false;
+		}
+		else if (!LoadScene(Paths::Resolve(path), m_Scene)) return false;
 		m_ScenePath = path;
 		return true;
 	}
...
 		m_Scene.Clear();
 		m_ScenePath.clear();
 		m_WantedPath.clear();
+		m_WantedText.clear();
 		SetRunning(true);
 		m_SmoothMotion = true;
 	}
```

**One request, not two.** If path and text had two separate requests, somebody would have to decide which one wins. Now each function replaces both values, and the last call counts, as before.

**An empty path is allowed**, if there is a text. This is a scene that nobody has saved yet.

Everything that follows a new scene still happens in `Engine::SwitchScene()`: it forgets the last frames, calls `OnSceneLoaded()` and frees assets that nobody uses.

---

## Step 3: The Document

Now the class with the idea of this chapter. It draws nothing, so it belongs to the core of the editor, and tests can use it:

**Create `Editor/src/Core/SceneDocument.h`:**

```cpp
// Editor/src/Core/SceneDocument.h
// Chapter 67e: Scene Documents — what is saved of the open scene, and what is not.

#pragma once

#include <VizEngine/Core/SceneRuntime.h>

#include <string>

namespace Editor
{
	/**
	 * Knows the text of the scene when it was saved for the last time. If the scene has another text now, it has changed.
	 * So nobody has to report a change, and undoing one makes the scene clean again.
	 */
	class SceneDocument
	{
	public:
		explicit SceneDocument(VizEngine::SceneRuntime& runtime) : m_Runtime(runtime) {}

		/** After loading. The file can look different, because people edit it. So this is the text of the scene, not of the file. */
		void MarkSaved();

		/** Looks at the whole scene: 0.3 ms for the street, 11 ms for 6000 entities. Not in each frame. */
		void Compare();

		// The results of the last Compare()
		bool IsChanged() const { return m_IsChanged; }
		const std::string& GetFault() const { return m_Fault; }  // Why the scene cannot be saved, or empty

		/**
		 * @param path Such as "assets/scenes/street.scene". It becomes the path of the scene
		 * @return False if nothing was written. The log says why
		 */
		bool Save(const std::string& path);

		/** Without folder and ending. */
		std::string GetName() const;

	private:
		VizEngine::SceneRuntime& m_Runtime;
		std::string m_Saved;
		std::string m_Fault;
		bool m_IsChanged = false;
	};

	/** A camera, a sun and a sky, without any file. */
	void MakeNewScene(VizEngine::Scene& scene);
}
```

**Create `Editor/src/Core/SceneDocument.cpp`:**

```cpp
// Editor/src/Core/SceneDocument.cpp

#include "SceneDocument.h"

#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/SceneFile.h>

namespace Editor
{
	using VizEngine::Paths;

	void SceneDocument::MarkSaved()
	{
		m_Saved = VizEngine::WriteSceneText(m_Runtime.GetScene());
		m_Fault = VizEngine::CheckScene(m_Runtime.GetScene());
		m_IsChanged = false;
	}

	void SceneDocument::Compare()
	{
		m_IsChanged = VizEngine::WriteSceneText(m_Runtime.GetScene()) != m_Saved;
		m_Fault = VizEngine::CheckScene(m_Runtime.GetScene());
	}

	bool SceneDocument::Save(const std::string& path)
	{
		if (!VizEngine::SaveScene(Paths::Resolve(path), m_Runtime.GetScene())) return false;
		m_Runtime.SetScenePath(path);
		MarkSaved();
		return true;
	}

	std::string SceneDocument::GetName() const
	{
		std::string name = m_Runtime.GetScenePath();
		if (name.empty()) return "New Scene";
		name.erase(0, name.rfind('/') + 1);
		return name.substr(0, name.rfind('.'));
	}

	void MakeNewScene(VizEngine::Scene& scene)
	{
		entt::registry& registry = scene.GetRegistry();

		// The sky takes the direction of the first light (Chapter 58c)
		const entt::entity sky = scene.Create("Sky");
		registry.emplace<VizEngine::Environment>(sky).IBLIntensity = 1.0f;
		registry.emplace<VizEngine::Atmosphere>(sky);
		registry.emplace<VizEngine::PostProcessing>(sky);
		registry.emplace<VizEngine::DirectionalLight>(scene.Create("Sun"), glm::vec3(-0.5f, -0.7f, 0.5f), glm::vec3(4.0f, 3.9f, 3.7f));

		const entt::entity camera = scene.Create("Camera");
		registry.emplace<VizEngine::Transform>(camera, glm::vec3(0.0f, 1.7f, -8.0f));
		registry.emplace<VizEngine::CameraLens>(camera);
		scene.SetActiveCamera(camera);
	}
}
```

**After loading, the scene counts as saved.** `MarkSaved()` writes the text once, and this is what later texts are compared with.

**`Save()` changes the path only if it worked.** If the disk is full, the scene keeps its old name and its mark.

**`MakeNewScene()`** makes the smallest scene in which you can see something: the sky of **Chapter 58c** needs a sun and an `Environment`, and no file. A really empty scene would be black, and the player could not show it without a camera. We could also have supplied a scene file as a template. But then all new scenes would have entities with the same IDs. From code, each one gets new IDs.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/NamedFiles.h
     src/Core/RenderingOptions.cpp
     src/Core/RenderingOptions.h
+    src/Core/SceneDocument.cpp
+    src/Core/SceneDocument.h
     src/Core/Style.cpp
     src/Core/Style.h
     src/Core/Theme.cpp
```

The tests need a project with a folder of its own:

**Create `Tests/src/SceneDocumentTests.cpp`:**

```cpp
// Tests/src/SceneDocumentTests.cpp
// Chapter 67e: Scene Documents — a scene as text, and what the editor knows about it.

#include <doctest.h>

#include <Core/NamedFiles.h>
#include <Core/SceneDocument.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iterator>

namespace fs = std::filesystem;
using namespace VizEngine;
using Editor::SceneDocument;

// A project with one scene. The folder is deleted at the end of each test
struct DocumentFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheDocumentTests";
	SceneRuntime Runtime;
	Scene& TestScene = Runtime.GetScene();
	SceneDocument Document{ Runtime };

	DocumentFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "resources/shaders");
		fs::create_directories(Folder / "assets" / "old");
		std::ofstream(Folder / "Test.vizproject") << R"({ "name": "VizPsyche Tests", "assets": "assets" })";
		std::ofstream(Folder / "Test.paths.json") << R"({ "engine": "resources", "project": "Test.vizproject" })";
		REQUIRE(Paths::Init(Folder / "Test.paths.json") == "");

		Editor::MakeNewScene(TestScene);
		Document.MarkSaved();
	}
	~DocumentFixture()
	{
		Assets::Clear();
		fs::remove_all(Folder);
	}

	std::string Read(const std::string& path)
	{
		std::ifstream stream(Paths::Resolve(path));
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	Transform& GetCamera() { return TestScene.GetRegistry().get<Transform>(TestScene.GetActiveCamera()); }
};

TEST_CASE_FIXTURE(DocumentFixture, "The text of a scene is what its file contains, and gives the same scene")
{
	const std::string text = WriteSceneText(TestScene);
	REQUIRE(SaveScene(Paths::Resolve("assets/a.scene"), TestScene));
	CHECK(Read("assets/a.scene") == text);

	Scene other;
	REQUIRE(ReadSceneText(text, "test", other));
	CHECK(WriteSceneText(other) == text);
	CHECK(other.GetRegistry().valid(other.GetActiveCamera()));

	// A bad text changes nothing
	CHECK_FALSE(ReadSceneText("{ \"Version\": 1", "test", other));
	CHECK_FALSE(ReadSceneText("", "test", other));
	CHECK(WriteSceneText(other) == text);
}

TEST_CASE_FIXTURE(DocumentFixture, "The runtime takes a text instead of a file, and the last request counts")
{
	Scene scene;
	scene.GetRegistry().emplace<Transform>(scene.Create("From a text"));
	const std::string text = WriteSceneText(scene);
	REQUIRE(Document.Save("assets/a.scene"));

	Runtime.RestoreScene(text, "");
	REQUIRE(Runtime.LoadWantedScene());
	CHECK(WriteSceneText(TestScene) == text);
	CHECK(Runtime.GetScenePath().empty());
	CHECK_FALSE(Runtime.LoadWantedScene());

	Runtime.RestoreScene(text, "assets/b.scene");
	Runtime.SwitchScene("assets/a.scene");
	REQUIRE(Runtime.LoadWantedScene());
	CHECK(WriteSceneText(TestScene) != text);
	CHECK(Runtime.GetScenePath() == "assets/a.scene");

	Runtime.SwitchScene("assets/a.scene");
	Runtime.RestoreScene(text, "assets/b.scene");
	REQUIRE(Runtime.LoadWantedScene());
	CHECK(WriteSceneText(TestScene) == text);
	CHECK(Runtime.GetScenePath() == "assets/b.scene");
}

TEST_CASE_FIXTURE(DocumentFixture, "A scene is changed as long as it is different from the saved one")
{
	Document.Compare();
	CHECK_FALSE(Document.IsChanged());
	CHECK(Document.GetName() == "New Scene");

	const glm::vec3 old = GetCamera().Position;
	GetCamera().Position.x += 1.0f;
	Document.Compare();
	CHECK(Document.IsChanged());

	GetCamera().Position = old;  // As if it had been undone
	Document.Compare();
	CHECK_FALSE(Document.IsChanged());

	const entt::entity entity = TestScene.Create("One more");
	Document.Compare();
	CHECK(Document.IsChanged());

	// What code makes is in no file
	TestScene.GetRegistry().emplace<Transient>(entity);
	Document.Compare();
	CHECK_FALSE(Document.IsChanged());
}

TEST_CASE_FIXTURE(DocumentFixture, "Saving gives the scene its path")
{
	GetCamera().Position.x += 1.0f;
	REQUIRE(Document.Save("assets/levels/first room.scene"));
	CHECK_FALSE(Document.IsChanged());
	CHECK(Runtime.GetScenePath() == "assets/levels/first room.scene");
	CHECK(Document.GetName() == "first room");
	CHECK(Read("assets/levels/first room.scene") == WriteSceneText(TestScene));

	// A folder cannot be written as a file
	fs::create_directories(Paths::Resolve("assets/bad.scene/x"));
	GetCamera().Position.x += 1.0f;
	CHECK_FALSE(Document.Save("assets/bad.scene"));
	CHECK(Runtime.GetScenePath() == "assets/levels/first room.scene");
	Document.Compare();
	CHECK(Document.IsChanged());
}

TEST_CASE_FIXTURE(DocumentFixture, "A scene with a missing prefab says why it cannot be saved")
{
	const entt::entity lamp = TestScene.Create("Lamp");
	TestScene.GetRegistry().emplace<Transform>(lamp);
	REQUIRE(SaveAsPrefab(TestScene, lamp, "assets/lamp.prefab"));
	REQUIRE(Document.Save("assets/a.scene"));
	CHECK(Document.GetFault().empty());
	const std::string text = Read("assets/a.scene");

	fs::remove(Paths::Resolve("assets/lamp.prefab"));
	Assets::Clear();
	Runtime.SwitchScene("assets/a.scene");
	REQUIRE(Runtime.LoadWantedScene());
	Document.MarkSaved();
	CHECK(Document.GetFault().starts_with("assets/lamp.prefab is missing"));
	CHECK_FALSE(Document.Save("assets/a.scene"));
	CHECK(Read("assets/a.scene") == text);

	// Nobody has changed anything, so closing the scene needs no question
	Document.Compare();
	CHECK_FALSE(Document.IsChanged());
}
```

Look at the test **A scene is changed as long as it is different from the saved one**. It moves the camera and moves it back, and the mark is gone. With a flag, this test could not pass.

**Update `Tests/CMakeLists.txt`:**

```diff
     src/EditorTests.cpp
     src/FieldFileTests.cpp
     src/ThemeTests.cpp
+    src/SceneDocumentTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

---

## Step 4: Which Scenes Are There?

A popup for opening a file needs a list, and one for saving needs folders. Should we use the file window of the system instead? GLFW has none, so we would need one more library. It would also offer the whole disk, but a scene has to be inside of `assets`, or `Paths::Resolve()` refuses it. In our own list, a wrong place does not exist.

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 #include <VizEngine/Core/SceneRuntime.h>

 #include <string>
+#include <vector>

 namespace Editor
 {
...

 	/** A camera, a sun and a sky, without any file. */
 	void MakeNewScene(VizEngine::Scene& scene);
+
+	/** The scenes of the project, such as "assets/scenes/street.scene", in the order of the alphabet. */
+	std::vector<std::string> ListScenes();
+
+	/** All folders of the project where a scene can be, such as "assets/scenes". That one is always there. */
+	std::vector<std::string> ListFolders();
 }
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff
 #include <VizEngine/Core/Light.h>
 #include <VizEngine/Core/Paths.h>
 #include <VizEngine/Core/SceneFile.h>
+
+#include <algorithm>
+#include <filesystem>
+
+namespace fs = std::filesystem;

 namespace Editor
 {
...
 		registry.emplace<VizEngine::CameraLens>(camera);
 		scene.SetActiveCamera(camera);
 	}
+
+	// Calls the function with each file and folder of the project, as a path that begins with "assets"
+	template <typename Function>
+	static void ForEachEntry(Function function)
+	{
+		const fs::path root = Paths::Resolve("assets");
+		std::error_code error;
+		for (fs::recursive_directory_iterator i(root, fs::directory_options::skip_permission_denied, error), end; !error && i != end; i.increment(error))
+			function(*i, "assets/" + Paths::ToUtf8(i->path().lexically_relative(root)));
+	}
+
+	static std::vector<std::string> Sort(std::vector<std::string> paths)
+	{
+		for (std::string& path : paths)
+			path = Paths::Clean(path);  // With / on every system
+		std::sort(paths.begin(), paths.end());
+		return paths;
+	}
+
+	std::vector<std::string> ListScenes()
+	{
+		std::vector<std::string> scenes;
+		ForEachEntry([&](const fs::directory_entry& entry, const std::string& path)
+		{
+			std::error_code error;
+			if (path.ends_with(".scene") && entry.is_regular_file(error)) scenes.push_back(path);
+		});
+		return Sort(std::move(scenes));
+	}
+
+	std::vector<std::string> ListFolders()
+	{
+		std::vector<std::string> folders = { "assets", "assets/scenes" };
+		ForEachEntry([&](const fs::directory_entry& entry, const std::string& path)
+		{
+			std::error_code error;
+			if (entry.is_directory(error) && path != "assets/scenes") folders.push_back(path);
+		});
+		return Sort(std::move(folders));
+	}
 }
```

**No exceptions.** Each call gets an `error_code`. While we walk through the folders, another program can delete one of them, and that is no reason to end the editor.

**`assets/scenes` is always in the list**, even in a new project without this folder. `SaveScene()` creates it.

The name of a scene follows the same rules as the name of a theme (**Chapter 67d**). The function for it exists, but only `NamedFiles.cpp` could call it:

**Update `Editor/src/Core/NamedFiles.h`:**

```diff
 		std::filesystem::path Find(const std::string& name) const;
 		bool IsSupplied(const std::string& name) const;

+		/** Works as a file on every system? @return What is wrong with it, or an empty text */
+		static std::string CheckName(const std::string& name);
+
 		/** For a new name. @return What is wrong with it, or an empty text */
 		std::string Check(const std::string& name) const;
```

**Update `Editor/src/Core/NamedFiles.cpp`:**

```diff
 	}

 	// The same rules on all systems, because people give their themes to others
-	static std::string CheckText(const std::string& name)
+	std::string NamedFiles::CheckName(const std::string& name)
 	{
 		if (name.empty()) return "Give it a name";
 		if (name.size() > s_MaxLength) return "The name is too long";
...
 			std::string name = VizEngine::Paths::ToUtf8(i->path().filename());
 			if (!name.ends_with(m_Ending)) continue;
 			name.resize(name.size() - m_Ending.size());
-			if (CheckText(name).empty())
+			if (CheckName(name).empty())
 				names.push_back(name);
 		}
 		std::sort(names.begin(), names.end(), [](const std::string& a, const std::string& b) { return ToLower(a) < ToLower(b); });
...

 	fs::path NamedFiles::Find(const std::string& name) const
 	{
-		if (!CheckText(name).empty()) return {};  // Somebody may have written "../x" into the preferences
+		if (!CheckName(name).empty()) return {};  // Somebody may have written "../x" into the preferences
 		std::error_code error;
 		for (const fs::path& folder : { m_Supplied, m_Folder })
 		{
...
 	std::string NamedFiles::Check(const std::string& name) const
 	{
 		if (m_Folder.empty()) return "There is no folder for your files. The log says why";
-		if (const std::string fault = CheckText(name); !fault.empty()) return fault;
+		if (const std::string fault = CheckName(name); !fault.empty()) return fault;
 		for (const std::string& other : List())
 		{
 			if (ToLower(other) == ToLower(name)) return "There is one with this name";
```

**Update `Tests/src/SceneDocumentTests.cpp`:**

```diff
 	// Nobody has changed anything, so closing the scene needs no question
 	Document.Compare();
 	CHECK_FALSE(Document.IsChanged());
 }
+
+TEST_CASE_FIXTURE(DocumentFixture, "The lists contain all scenes and folders of the project")
+{
+	CHECK(Editor::ListScenes().empty());
+	for (const char* path : { "assets/scenes/b.scene", "assets/a.scene", "assets/old/deep/c.scene" })
+		REQUIRE(Document.Save(path));
+	std::ofstream(Paths::Resolve("assets/notes.txt")) << "x";
+	CHECK(Editor::ListScenes() == std::vector<std::string>{ "assets/a.scene", "assets/old/deep/c.scene", "assets/scenes/b.scene" });
+	CHECK(Editor::ListFolders() == std::vector<std::string>{ "assets", "assets/old", "assets/old/deep", "assets/scenes" });
+
+	fs::remove_all(Paths::Resolve("assets"));
+	CHECK(Editor::ListScenes().empty());
+	CHECK(Editor::ListFolders() == std::vector<std::string>{ "assets", "assets/scenes" });
+}
```

---

## Step 5: The First Change

So far, the editor has changed nothing in a scene, so there would be nothing to save. We begin with something small that you will use often: fly to a good view, and put the camera of the scene there.

**Update `Editor/src/Core/EditorCamera.h`:**

```diff

 #include <VizEngine/Core/Camera.h>
 #include <VizEngine/Core/FieldFile.h>
+#include <VizEngine/Core/Scene.h>

 namespace Editor
 {
...
 	};

 	/**
+	 * Move the active camera of the scene (Chapter 67e). It keeps its parent, its scale and its lens.
+	 * @return Why that is not possible, or an empty text
+	 */
+	std::string MoveSceneCamera(VizEngine::Scene& scene, const CameraPlace& place);
+
+	/**
 	 * One speed is behind everything: flying, shifting and the wheel. So a small room and a whole
 	 * street need only one setting.
 	 */
```

**Update `Editor/src/Core/EditorCamera.cpp`:**

```diff
 		Place.Position += (up * input.Shift.y - right * input.Shift.x) * Options.Speed * 0.002f;
 	}

+	std::string MoveSceneCamera(VizEngine::Scene& scene, const CameraPlace& place)
+	{
+		entt::registry& registry = scene.GetRegistry();
+		const entt::entity camera = scene.GetActiveCamera();
+		if (!registry.valid(camera) || !registry.all_of<VizEngine::Transform>(camera)) return "The scene has no camera.";
+		if (registry.all_of<VizEngine::PrefabPart>(camera))
+			return "The camera belongs to a prefab. A scene does not save where the parts of a copy are.";
+
+		// Looking up is a negative angle around the x axis (Chapter 53)
+		VizEngine::Transform world(place.Position, glm::vec3(-place.Pitch, place.Yaw, 0.0f));
+		if (const entt::entity parent = scene.GetParent(camera); parent != entt::null)
+		{
+			const glm::mat4 parentWorld = scene.ComputeWorldMatrix(parent);
+			if (glm::determinant(parentWorld) == 0.0f) return "A parent of the camera has a scale of 0.";
+			world = VizEngine::Transform::FromMatrix(glm::inverse(parentWorld) * world.GetModelMatrix());
+		}
+		auto& transform = registry.get<VizEngine::Transform>(camera);
+		transform.Position = world.Position;
+		transform.Rotation = world.Rotation;
+		scene.SkipSmoothing(camera);  // A jump, and no movement (Chapter 63b)
+		return "";
+	}
+
 	void EditorCamera::MoveTo(const VizEngine::Camera& camera, float nearPlane, float farPlane)
 	{
 		Place = { camera.GetPosition(), std::clamp(camera.GetPitch(), -1.5f, 1.5f), camera.GetYaw() };
```

**A camera can have a parent.** Its `Transform` is relative to it (**Chapter 53**), but we know where it should be in the world. The inverse of the parent's matrix takes us from one to the other. Without a parent, we do not go through a matrix at all, so the numbers in the file are exactly those of the editor camera.

**The scale stays.** A camera does not care about it, but something may be attached to the camera.

**A camera inside a prefab copy is refused.** A scene file has no place for changed parts of a copy (**Chapter 60**). We could move it, and you would see it, and after the next start it would be back. It is better to say no.

**Update `Tests/src/SceneDocumentTests.cpp`:**

```diff

 #include <doctest.h>

+#include <Core/EditorCamera.h>
 #include <Core/NamedFiles.h>
 #include <Core/SceneDocument.h>

...
 	CHECK(Editor::ListScenes().empty());
 	CHECK(Editor::ListFolders() == std::vector<std::string>{ "assets", "assets/scenes" });
 }
+
+TEST_CASE_FIXTURE(DocumentFixture, "The camera of the scene comes to the camera of the editor")
+{
+	const Editor::CameraPlace place{ glm::vec3(3.0f, 2.0f, -5.0f), 0.4f, 2.5f };
+	const auto isThere = [&]
+	{
+		TestScene.UpdateWorldTransforms();
+		const Camera camera = TestScene.GetCamera(TestScene.GetActiveCamera(), 1.0f);
+		return glm::length(camera.GetPosition() - place.Position) < 0.001f
+			&& camera.GetPitch() == doctest::Approx(place.Pitch) && camera.GetYaw() == doctest::Approx(place.Yaw);
+	};
+	CHECK(Editor::MoveSceneCamera(TestScene, place) == "");
+	CHECK(isThere());
+
+	// Below a parent that is somewhere else
+	const entt::entity parent = TestScene.Create("Crane");
+	TestScene.GetRegistry().emplace<Transform>(parent, glm::vec3(1.0f, 5.0f, 2.0f), glm::vec3(0.3f, 1.0f, 0.0f), glm::vec3(2.0f));
+	REQUIRE(TestScene.SetParent(TestScene.GetActiveCamera(), parent, false));
+	const glm::vec3 scale = GetCamera().Scale;
+	CHECK_FALSE(isThere());
+	CHECK(Editor::MoveSceneCamera(TestScene, place) == "");
+	CHECK(isThere());
+	CHECK(GetCamera().Scale == scale);
+
+	// The same place again is no change
+	Document.MarkSaved();
+	CHECK(Editor::MoveSceneCamera(TestScene, place) == "");
+	Document.Compare();
+	CHECK_FALSE(Document.IsChanged());
+
+	// A part of a prefab copy would not be saved
+	REQUIRE(SaveAsPrefab(TestScene, parent, "assets/crane.prefab"));
+	Document.MarkSaved();
+	CHECK(Editor::MoveSceneCamera(TestScene, {}) != "");
+	CHECK(isThere());
+
+	TestScene.Clear();
+	CHECK(Editor::MoveSceneCamera(TestScene, place) != "");
+}
```

---

## Step 6: An Application That Can Refuse

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 		virtual void OnEvent(Event& e) { (void)e; }

 		/**
+		 * Called when the user closes the window, and after Engine::Quit() (Chapter 67e).
+		 * @return False: the program goes on. It can ask the user something first, and then call Quit() again
+		 */
+		virtual bool CanQuit() { return true; }
+
+		/**
 		 * Called once after the game loop ends.
 		 * Use for cleanup (though RAII handles most cases).
 		 */
```

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff

 		/**
 		 * Request the engine to quit at the end of the current frame.
+		 * The application can refuse it, see Application::CanQuit() (Chapter 67e).
 		 */
 		void Quit();

...
 		 */
 		GraphicsSettings& GetGraphicsSettings() { return m_Settings.Graphics; }

+		void SetTitle(const std::string& title);  // Of the window (Chapter 67e)
 		void SetVSync(bool enable);

 		/**
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 			double nextFileCheck = prevTime;

 			// Main game loop
-			while (m_Running && !m_Window->WindowShouldClose())
+			while (success)
 			{
+				// The button of the window is a wish like Quit(). The application may refuse both (Chapter 67e)
+				if (!m_Running || m_Window->WindowShouldClose())
+				{
+					if (app->CanQuit()) break;
+					m_Running = true;
+					m_Window->KeepOpen();
+				}
+
 				// Nobody is in a loop over the entities now. The time for loading is no time of the game (Chapter 65)
 				if (SwitchScene())
 					prevTime = glfwGetTime();
...
 					if (m_Game.ReloadChanged())  // Chapter 66e
 					{
 						// At once, or the next picture would be empty. The scene that was open, and not
-						// the one that VP_GAME() asks for: that is where a new game starts
-						if (m_Game.IsLoaded() && !m_SceneRuntime.GetScenePath().empty())
+						// the one that VP_GAME() asks for: that is where a new game starts. Also without a game,
+						// or an editor would save an empty scene over the file (Chapter 67e)
+						if (!m_SceneRuntime.GetScenePath().empty())
 							m_SceneRuntime.SwitchScene(m_SceneRuntime.GetScenePath());
 						SwitchScene();
 						prevTime = glfwGetTime();
...
 		return true;
 	}

+	void Engine::SetTitle(const std::string& title)
+	{
+		GetWindow().SetTitle(title);
+	}
+
 	void Engine::SetVSync(bool enable)
 	{
 		m_Settings.Window.VSync = enable;
```

**One place for both ways out.** The X of the window sets a flag in GLFW, and `Quit()` sets one of ours. The loop looks at both, and takes both back if the application says no. Without `KeepOpen()`, GLFW would still say "close" in the next frame, and the question would come sixty times per second.

**`CanQuit()` says yes by default.** The Sandbox and the games do not notice anything.

**`while (success)`** looks strange, because nothing in the loop changes it. If the game could not be loaded, it is `false` before the loop begins, and there is nothing to ask.

The last change in this file is a line that has become dangerous. After a new build of the game, the engine loads the scene again (**Chapter 66e**), but it only did so if the game had started. Imagine a build that throws an exception at its start: the scene stays empty, and the path is still that of your scene. Until now, you saw a black window. With a Save command, one key would write an empty scene over your file. So the scene comes back in any case. Components of the missing game are kept as text (**Chapter 59**).

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff
         void WaitEvents(double seconds);  // Returns after the first event, or when the time is over (Chapter 67c)
         void ProcessInput();
         bool WindowShouldClose();
+        void KeepOpen();                          // After WindowShouldClose() (Chapter 67e)
+        void SetTitle(const std::string& title);  // Chapter 67e
         void SwapBuffers();
         GLFWwindow* GetWindow() const;
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff
         return glfwWindowShouldClose(m_Window);
     }

+    void GLFWManager::KeepOpen()
+    {
+        glfwSetWindowShouldClose(m_Window, GLFW_FALSE);
+    }
+
+    void GLFWManager::SetTitle(const std::string& title)
+    {
+        glfwSetWindowTitle(m_Window, title.c_str());
+    }
+
     void GLFWManager::PollEvents()
     {
         glfwPollEvents();
```

The editor calls `Engine::SetTitle()`, and not the function of `GLFWManager`. This header includes the one of GLFW, and the editor does not link that library.

---

## Step 7: The Menu

All parts are there. `SceneFiles` connects them with commands and popups:

**Create `Editor/src/SceneFiles.h`:**

```cpp
// Editor/src/SceneFiles.h
// Chapter 67e: Scene Documents — New, Open, Save and Save As, with their popups.

#pragma once

#include "Commands.h"
#include "Core/SceneDocument.h"
#include "Core/Theme.h"

#include <functional>
#include <string>
#include <vector>

namespace Editor
{
	class SceneFiles
	{
	public:
		SceneFiles();

		void AddCommands(std::vector<Command>& commands);
		void OnSceneLoaded();

		/**
		 * The name of the scene in the menu bar, and the popup that is open.
		 * @param hasInput The user has pressed something, so the scene may have changed
		 * @param isBusy Something is held or moves. The comparison waits until it is over
		 */
		void Draw(const Theme& theme, bool hasInput, bool isBusy);

		/** For Application::CanQuit(). If something is not saved, it asks, and quits after the answer. */
		bool CanQuit();

		void ShowMessage(const std::string& text);

	private:
		enum class Popup { None, Open, SaveAs, Question, Message };

		void New();
		void Open(const std::string& path);
		void Save();
		void SaveTo(const std::string& path);

		/** At once, or after the question whether to save. Not at all if the user cancels. */
		void WhenSaved(std::function<void()> next);
		void RunNext();

		void Show(Popup popup);
		void DrawOpen();
		void DrawSaveAs();
		void DrawQuestion();
		void DrawMessage();
		void DrawName(const Theme& theme);

		SceneDocument m_Document;
		std::string m_Title;
		bool m_MayHaveChanged = false;
		double m_NextCompare = 0.0;

		std::function<void()> m_Next;  // What the user wanted to do, before the question came
		std::string m_Opening;         // Empty as soon as the scene is there
		bool m_CanQuit = false;

		// Only one is open at a time
		Popup m_Popup = Popup::None;
		bool m_IsNew = false;
		std::string m_Message;
		std::vector<std::string> m_Paths;  // Scenes or folders, read when the popup opens
		ImGuiTextFilter m_Search;
		std::string m_Folder;
		std::string m_Name;
	};
}
```

**One popup at a time.** After the question can come Save As, and after that a message. With a `bool` for each popup, two could be open at once. With one value, this cannot happen.

First the commands:

**Create `Editor/src/SceneFiles.cpp`:**

```cpp
// Editor/src/SceneFiles.cpp

#include "SceneFiles.h"

#include "Core/NamedFiles.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/SceneFile.h>
#include <VizEngine/Engine.h>
#include <VizEngine/GUI/UIManager.h>

#include <algorithm>
#include <utility>

namespace Editor
{
	using VizEngine::Engine;

	static VizEngine::SceneRuntime& GetRuntime() { return Engine::Get().GetSceneRuntime(); }

	SceneFiles::SceneFiles() : m_Document(GetRuntime())
	{
		m_Document.MarkSaved();  // A project without a first scene starts with an empty one
	}

	void SceneFiles::AddCommands(std::vector<Command>& commands)
	{
		commands.push_back({ "File", "New Scene", "Ctrl+N", [this] { WhenSaved([this] { New(); }); } });
		commands.push_back({ "File", "Open Scene...", "Ctrl+O", [this] { Show(Popup::Open); } });
		commands.push_back({ "File", "Save Scene", "Ctrl+S", [this] { m_Next = {}; Save(); } });
		commands.push_back({ "File", "Save Scene As...", "Ctrl+Shift+S", [this] { m_Next = {}; Show(Popup::SaveAs); } });
	}

	void SceneFiles::OnSceneLoaded()
	{
		m_Opening.clear();
		m_Document.MarkSaved();
	}

	// ----- What the commands do -----

	void SceneFiles::New()
	{
		// Through a text, like every scene that has no file. The runtime loads it before the next frame
		VizEngine::Scene scene;
		MakeNewScene(scene);
		GetRuntime().RestoreScene(VizEngine::WriteSceneText(scene), "");
	}

	void SceneFiles::Open(const std::string& path)
	{
		m_Opening = path;
		GetRuntime().SwitchScene(path);
	}

	void SceneFiles::Save()
	{
		const std::string path = GetRuntime().GetScenePath();
		if (path.empty())
			Show(Popup::SaveAs);
		else
			SaveTo(path);
	}

	void SceneFiles::SaveTo(const std::string& path)
	{
		if (m_Document.Save(path))
		{
			RunNext();
			return;
		}
		m_Document.Compare();
		ShowMessage(m_Document.GetFault().empty() ? path + " cannot be written. The console says why."
			: "The scene cannot be saved: " + m_Document.GetFault() + ".");
	}

	void SceneFiles::WhenSaved(std::function<void()> next)
	{
		m_Next = std::move(next);
		m_Document.Compare();  // The mark can be half a second old, and that would be too late here
		if (m_Document.IsChanged())
			Show(Popup::Question);
		else
			RunNext();
	}

	void SceneFiles::RunNext()
	{
		// First out of the member, because it can ask for the next popup
		if (const auto next = std::exchange(m_Next, {})) next();
	}

	bool SceneFiles::CanQuit()
	{
		if (!m_CanQuit)
			WhenSaved([this] { m_CanQuit = true; Engine::Get().Quit(); });
		return m_CanQuit;
	}
```

**`WhenSaved()` is the center of this class.** New, Open and Quit are different things, but they all throw away the scene. So each of them hands over what it wants to do as a function. If nothing has changed, it runs at once. Otherwise, it waits in `m_Next` until the question has an answer.

**A scene without a name.** You choose Quit and then Save, but the scene is new. `Save()` opens Save As, `m_Next` still waits, and after the name was entered, the scene is written and the editor ends. If you cancel anywhere on this way, `m_Next` is empty, and nothing happens.

**`CanQuit()` calls `Quit()`**, which looks like a circle. The first time, it says no and asks. The answer sets `m_CanQuit` and wishes to quit again, and the second time it says yes.

Then the code that all popups share:

**Continue `Editor/src/SceneFiles.cpp`:**

```cpp
	// ----- The popups -----

	void SceneFiles::Show(Popup popup)
	{
		m_Popup = popup;
		m_IsNew = true;
		m_Search.Clear();
		if (popup == Popup::Open)
			m_Paths = ListScenes();
		if (popup == Popup::SaveAs)
		{
			const std::string path = GetRuntime().GetScenePath();
			m_Paths = ListFolders();
			m_Folder = path.empty() ? "assets/scenes" : path.substr(0, path.rfind('/'));
			m_Name = path.empty() ? "" : m_Document.GetName();
		}
	}

	void SceneFiles::ShowMessage(const std::string& text)
	{
		m_Next = {};
		m_Message = text;
		Show(Popup::Message);
	}

	void SceneFiles::Draw(const Theme& theme, bool hasInput, bool isBusy)
	{
		// The runtime has tried it before this frame, and OnSceneLoaded() did not come
		if (!m_Opening.empty())
			ShowMessage(std::exchange(m_Opening, "") + " cannot be loaded. The console says why.");

		static const char* const titles[] = { "", "Open Scene", "Save Scene As", "Save the changes?", "Scene" };
		const Popup popup = m_Popup;
		const char* title = titles[static_cast<int>(popup)];

		// Not where a command asks for it: its menu closes at once, and the popup would go with it (Chapter 67d)
		if (std::exchange(m_IsNew, false))
			ImGui::OpenPopup(title);
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		if (popup != Popup::None && ImGui::BeginPopupModal(title, nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings))
		{
			if (popup == Popup::Open) DrawOpen();
			if (popup == Popup::SaveAs) DrawSaveAs();
			if (popup == Popup::Question) DrawQuestion();
			if (popup == Popup::Message) DrawMessage();
			if (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && !m_IsNew)
			{
				m_Popup = Popup::None;
				m_Next = {};
			}

			// Done, or another one is next. That one opens in the next frame
			if (m_Popup == Popup::None || m_IsNew)
				ImGui::CloseCurrentPopup();
			ImGui::EndPopup();
		}

		m_MayHaveChanged |= hasInput;
		if (m_MayHaveChanged && !isBusy && ImGui::GetTime() >= m_NextCompare)
		{
			m_Document.Compare();
			m_MayHaveChanged = false;
			m_NextCompare = ImGui::GetTime() + 0.5;
		}
		DrawName(theme);
	}
```

**How do we notice that a scene could not be loaded?** `SwitchScene()` is only a request and returns nothing. But the order is fixed: the engine tries it at the start of the next frame, and calls `OnSceneLoaded()` if it worked. If `m_Opening` still has a path when we draw that frame, it did not work.

**The comparison waits while something is held.** If you pull at a slider, the scene changes in each frame, and one look at the end is enough.

Now the two popups for files:

**Continue `Editor/src/SceneFiles.cpp`:**

```cpp
	void SceneFiles::DrawOpen()
	{
		if (ImGui::IsWindowAppearing())
			ImGui::SetKeyboardFocusHere();
		const float width = 30.0f * ImGui::GetFontSize();
		ImGui::SetNextItemWidth(width);
		const bool isEntered = ImGui::InputTextWithHint("##Search", "Search", m_Search.InputBuf, IM_ARRAYSIZE(m_Search.InputBuf), ImGuiInputTextFlags_EnterReturnsTrue);
		m_Search.Build();

		std::string chosen;
		if (ImGui::BeginChild("Scenes", ImVec2(width, 15.0f * ImGui::GetTextLineHeightWithSpacing()), ImGuiChildFlags_Borders))
		{
			for (const std::string& path : m_Paths)
			{
				if (!m_Search.PassFilter(path.c_str())) continue;
				const bool isFirst = isEntered && chosen.empty();  // Enter takes the first one of the list
				if (ImGui::Selectable(path.c_str(), path == GetRuntime().GetScenePath()) || isFirst)
					chosen = path;
			}
		}
		ImGui::EndChild();
		if (!chosen.empty())
		{
			m_Popup = Popup::None;
			WhenSaved([this, chosen] { Open(chosen); });
		}
		if (ImGui::Button("Cancel"))
			m_Popup = Popup::None;
	}

	void SceneFiles::DrawSaveAs()
	{
		ImGui::SetNextItemWidth(24.0f * ImGui::GetFontSize());
		if (ImGui::BeginCombo("Folder", m_Folder.c_str()))
		{
			for (const std::string& folder : m_Paths)
			{
				if (ImGui::Selectable(folder.c_str(), folder == m_Folder))
					m_Folder = folder;
			}
			ImGui::EndCombo();
		}
		if (ImGui::IsWindowAppearing())
			ImGui::SetKeyboardFocusHere();
		ImGui::SetNextItemWidth(24.0f * ImGui::GetFontSize());
		Engine::Get().GetUIManager().InputText("Name", m_Name);

		const std::string path = m_Folder + "/" + m_Name + ".scene";
		const std::string fault = NamedFiles::CheckName(m_Name);
		std::error_code error;
		const bool exists = fault.empty() && std::filesystem::exists(VizEngine::Paths::Resolve(path), error);
		ImGui::TextDisabled("%s", exists ? "This scene is there already" : fault.c_str());

		// Enter does not replace a file. That needs the mouse
		ImGui::BeginDisabled(!fault.empty());
		const bool isDone = ImGui::Button(exists ? "Replace" : "Save")
			|| (fault.empty() && !exists && ImGui::IsKeyPressed(ImGuiKey_Enter, false));
		ImGui::EndDisabled();
		ImGui::SameLine();
		const bool isCancelled = ImGui::Button("Cancel");
		if (isDone || isCancelled)
			m_Popup = Popup::None;
		if (isDone)
			SaveTo(path);
		else if (isCancelled)
			m_Next = {};
	}
```

**Enter opens the first scene of the list**, so Ctrl+O, a few letters and Enter are enough.

**Enter does not replace a file.** While you type, a name can be the one of an existing scene for a moment. To write over it, you have to click on a button that says **Replace**.

The question and the message are short:

**Continue `Editor/src/SceneFiles.cpp`:**

```cpp
	void SceneFiles::DrawQuestion()
	{
		const std::string& fault = m_Document.GetFault();
		ImGui::Text("\"%s\" has changes that are not saved.", m_Document.GetName().c_str());
		if (!fault.empty())
			ImGui::Text("It cannot be saved: %s.", fault.c_str());
		ImGui::Spacing();

		// Each answer closes the popup. What follows can open another one
		ImGui::BeginDisabled(!fault.empty());
		if (ImGui::Button("Save"))
		{
			m_Popup = Popup::None;
			Save();
		}
		ImGui::EndDisabled();
		ImGui::SameLine();
		if (ImGui::Button("Don't Save"))
		{
			m_Popup = Popup::None;
			RunNext();
		}
		ImGui::SameLine();
		if (ImGui::Button("Cancel"))
		{
			m_Popup = Popup::None;
			m_Next = {};
		}
	}

	void SceneFiles::DrawMessage()
	{
		ImGui::PushTextWrapPos(30.0f * ImGui::GetFontSize());
		ImGui::TextUnformatted(m_Message.c_str());
		ImGui::PopTextWrapPos();
		ImGui::Spacing();
		if (ImGui::Button("OK") || ImGui::IsKeyPressed(ImGuiKey_Enter, false))
			m_Popup = Popup::None;
	}
```

If the scene cannot be saved, the button **Save** is gray, and the reason is above it. You can still leave without saving, or cancel and repair it.

Last, the name of the scene:

**Continue `Editor/src/SceneFiles.cpp`:**

```cpp
	// ----- The name of the scene -----

	void SceneFiles::DrawName(const Theme& theme)
	{
		const std::string name = m_Document.GetName() + (m_Document.IsChanged() ? "*" : "");
		const std::string title = name + " - " + VizEngine::Paths::GetProjectName() + " - VizPsyche Editor";
		if (title != m_Title)
			Engine::Get().SetTitle(title);
		m_Title = title;

		// Also in the menu bar, because a window without a frame has no title
		if (!ImGui::BeginMainMenuBar()) return;
		const std::string& fault = m_Document.GetFault();
		const std::string text = fault.empty() ? name : name + " (cannot be saved)";
		const float place = ImGui::GetWindowWidth() - ImGui::CalcTextSize(text.c_str()).x - ImGui::GetFontSize();
		ImGui::SetCursorPosX(std::max(place, ImGui::GetCursorPosX()));  // Not over the menus of a narrow window
		const glm::vec3& color = fault.empty() ? theme.DimText : theme.Warning;
		ImGui::TextColored(ImVec4(color.x, color.y, color.z, 1.0f), "%s", text.c_str());
		if (!fault.empty())
			ImGui::SetItemTooltip("%s", fault.c_str());
		ImGui::EndMainMenuBar();
	}
}
```

The viewport needs two small changes:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		void GoToSceneCamera(VizEngine::Scene& scene);
 		bool IsMoving() const { return m_Camera.IsMoving(); }

+		// Chapter 67e
+		const CameraPlace& GetCameraPlace() const { return m_Camera.Place; }
+		void SetScenePath(const std::string& path) { m_ScenePath = path; }  // After saving. The camera stays
+
 	private:
 		CameraInput ReadInput();
 		void DrawOverlay() const;
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 	void ViewportPanel::OnSceneLoaded(VizEngine::Scene& scene, const std::string& path)
 	{
 		// After each build of the game, the same scene comes again (Chapter 66e). Then the user wants to stay
-		if (path == m_ScenePath) return;
+		if (!path.empty() && path == m_ScenePath) return;
 		SavePlace();
 		m_ScenePath = path;
 		GoToSceneCamera(scene);
```

If the same scene comes again, the camera of the editor stays where it is (**Chapter 67b**). But two new scenes both have an empty path, and they are not the same scene.

And the application puts it together:

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Panels/ConsolePanel.h"
 #include "Panels/PreferencesPanel.h"
 #include "Panels/ViewportPanel.h"
+#include "SceneFiles.h"

 #include <VizEngine/Application.h>
 #include <VizEngine/Core/FieldFile.h>
...
 		void OnUpdate(float deltaTime) override;
 		void OnEvent(VizEngine::Event& event) override;
 		void OnImGuiRender() override;
+		bool CanQuit() override { return m_SceneFiles.CanQuit(); }
 		void OnDestroy() override;

 	private:
...
 		void ApplyRendering();
 		void UpdateIdle();
 		void PlacePanels();
+		void DrawSceneFiles(bool isWidgetActive);

 		std::vector<Command> m_Commands;
 		ViewportPanel m_Viewport;
...
 		Layouts m_Layouts;
 		unsigned int m_Hook = 0;

+		SceneFiles m_SceneFiles;  // Chapter 67e
+
 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
 		bool m_ResetLayout = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		{
 			m_Commands.push_back({ menu, name, keys, [&value] { value = !value; }, [&value] { return value; } });
 		};
+		m_SceneFiles.AddCommands(m_Commands);
 		m_Commands.push_back({ "File", "Preferences", "Ctrl+Comma", [this] { m_ShowPreferences = true; } });
 		m_Commands.push_back({ "File", "Quit", "Ctrl+Q", [] { Engine::Get().Quit(); } });
 		addSwitch("View", "Lights and Cameras", "Ctrl+L", m_Viewport.Options.ShowShapes);
...
 		m_Commands.push_back({ "View", "Go to the Camera of the Scene", "", [this]
 		{
 			m_Viewport.GoToSceneCamera(Engine::Get().GetSceneRuntime().GetScene());
+		} });
+		m_Commands.push_back({ "View", "Move the Camera of the Scene Here", "", [this]
+		{
+			const std::string fault = MoveSceneCamera(Engine::Get().GetSceneRuntime().GetScene(), m_Viewport.GetCameraPlace());
+			if (!fault.empty())
+				m_SceneFiles.ShowMessage(fault);
 		} });
 		addSwitch("Window", ViewportPanel::Name, "", m_Open.Viewport);
 		addSwitch("Window", ConsolePanel::Name, "", m_Open.Console);
...
 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
 	{
 		m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
+		m_SceneFiles.OnSceneLoaded();
 	}

 	void EditorApp::OnUpdate(float)
...
 		m_Appearance.Update();
 		DrawMenuBar(m_Commands);
 		m_ResetLayout |= m_Layouts.DrawMenu(m_Open);
-		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c)
-		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured())
+		// A key without Ctrl may be a command now, but not while it moves the camera (Chapter 67c).
+		// ImGui would also run it behind a popup that waits for an answer (Chapter 67e)
+		if (!m_Preferences.IsWaitingForKey() && !VizEngine::Input::IsCursorCaptured() && !ImGui::GetTopMostPopupModal())
 			RunShortcuts(m_Commands);
 		PlacePanels();
 		m_Viewport.Draw(m_Open.Viewport);
...
 		if (m_WasWidgetActive && !isWidgetActive)
 			m_File.Save();
 		m_WasWidgetActive = isWidgetActive;
+		DrawSceneFiles(isWidgetActive);
 		UpdateIdle();
+	}
+
+	// Chapter 67e
+	void EditorApp::DrawSceneFiles(bool isWidgetActive)
+	{
+		// Only what can change a scene. Moving the mouse is no reason to look at all entities
+		bool hasInput = false;
+		for (const ImGuiInputEvent& event : ImGui::GetCurrentContext()->InputEventsTrail)
+			hasInput |= event.Type == ImGuiInputEventType_MouseButton || event.Type == ImGuiInputEventType_Key;
+		m_SceneFiles.Draw(m_Appearance.GetTheme(), hasInput, isWidgetActive || VizEngine::Input::IsCursorCaptured());
+		m_Viewport.SetScenePath(Engine::Get().GetSceneRuntime().GetScenePath());  // Save As changes it
 	}

 	void EditorApp::ApplyRendering()
```

**A popup does not stop our keys.** ImGui keeps the mouse away from everything behind a modal popup. But our shortcuts are global, and they work anyway: while the question was open, Ctrl+O replaced it with another popup. So we ask for an open popup ourselves.

**Which input counts?** Buttons and keys. If moving the mouse counted too, a large scene would be compared twice per second all the time.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Appearance.h
     src/Layouts.cpp
     src/Layouts.h
+    src/SceneFiles.cpp
+    src/SceneFiles.h
     src/Commands.cpp
     src/Commands.h
     src/Panels/ViewportPanel.cpp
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

You will write into the scenes of the Sandbox here. If you want the old ones back, use `git checkout Sandbox/assets/scenes`.

1. **The mark.** Fly a little to the side, and choose **View > Move the Camera of the Scene Here**. The name of the scene gets a star, in the menu bar and in the title of the window.
2. **The question.** Press Ctrl+N:

   ![The question in the middle of the editor: sandbox has changes that are not saved. The buttons are Save, Don't Save and Cancel](../images/67e-question.png)

   Choose **Cancel**. Then click on the X of the window. The same question comes, and the window stays.
3. **A new scene.** Press Ctrl+N again and choose **Don't Save**:

   ![A new scene: a blue sky above a brown ground, and the lines of the sun and of the camera](../images/67e-new.png)

   Nobody has changed anything in it, so it has no star, and closing it needs no question.
4. **Save As.** Press Ctrl+S. The scene has no name yet, so the editor asks for one. Type `sandbox` first, and look at the button. Then take another name:

   ![The popup Save Scene As with the folder assets/scenes and the name sandbox. It says that this scene is there already, and the button is called Replace](../images/67e-saveas.png)

5. **Open.** Press Ctrl+O, type `str` and press Enter:

   ![The popup Open Scene with the search text str. Only the street is in the list](../images/67e-open.png)

6. **A scene that cannot be saved.** Close the editor. In `sandbox.scene`, change the link `assets/prefabs/lamp.prefab` to `assets/prefabs/lamp2.prefab`, which does not exist. Start the editor again. The menu bar says it, and with the mouse over it, you see why:

   ![The right end of the menu bar: sandbox, cannot be saved. The help below says that the prefab lamp2 is missing](../images/67e-refused.png)

   Try Ctrl+S. A message gives the reason again, and the file is not touched. Then repair the link.
7. **A broken scene.** Make a file `broken.scene` in the folder of the scenes, with only `{` in it, and open it. A message says that it cannot be loaded, and the old scene is still there.

---

## Limits of the Method

- **A crash still loses everything** since the last save. So does a new build of the game: the scene comes from its file again.
- **Another program** can change the scene file while it is open. The editor does not notice, and Save writes over it.
- **Changed parts of a prefab copy** are not in a scene file, so they are not in the text either. They have no star, and they are lost. The Sandbox can make such changes, the editor cannot.
- **A scene with a missing prefab** cannot be saved until the file is back.
- **The first save of a scene that was written by hand** changes more lines than you did. An angle can get another last digit, because the file has degrees and the engine has radians (**Chapter 58**). A copy of a prefab loses the values that are the same as in the prefab (**Chapter 60**).
- **Large scenes.** The time for a comparison grows with the scene. With 100,000 entities, you would feel it.
- **Materials** with a file of their own are not part of the scene, so a change of them would have no star.
- **One scene at a time.** The runtime has one, and so has the editor.
- **Not tried:** Visual Studio and a real Windows. The tests pass in a build with Clang, in Wine on Linux, and closing the editor works there.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The star is there right after loading | The text was compared with the file | Compare two texts from `WriteSceneText()`, as in `MarkSaved()` |
| The question comes again and again | The flag of GLFW is still set | `KeepOpen()` after `CanQuit()` has said no |
| The window closes without a question | The loop still checks `WindowShouldClose()` in its condition | Check it inside of the loop, and ask first |
| **Don't Save** opens the question again | `CanQuit()` forgets the answer | Remember it, as `m_CanQuit` does |
| A popup never opens, or closes at once | `OpenPopup()` was called in a menu | Remember the wish, and open it in `Draw()` (**Chapter 67d**) |
| On Windows, `GLFW/glfw3.h` is not found | The editor includes `GLFWManager.h` | Use `Engine::SetTitle()`. On Linux, this mistake can stay hidden, if GLFW is also installed in the system |
| Ctrl+N works while a popup is open | Global shortcuts ignore popups | Ask `ImGui::GetTopMostPopupModal()` |

---

## Milestone

**Chapter 67e Complete — Scene Documents**

At this point, your engine has:

**A scene as a text**, in memory or in a file.

**A mark that is always right**, because it compares and does not count.

**New, Open, Save and Save As**, with a list that offers only what works.

**A question before anything is lost**, also when the window closes.

**A reason**, wherever something is refused.

---

## Exercises

1. **Back to the saved scene.** Add a command **File > Revert Scene**, which loads the scene from its file again. A new scene has no file, so nothing happens there. Use `WhenSaved()`, or your changes are gone after one wrong click. *Check:* move the camera of the scene, revert, and choose **Don't Save**. The star is gone, the old place is back, and the camera of the editor has not moved.
2. **Save a copy.** Add **File > Save a Copy...**. It writes the scene under another name, but you go on working on the old one. *Check:* change something and save a copy. The new file is in the list of Ctrl+O, but the name in the menu bar is the old one, and it still has its star.
3. **What has changed?** Show the first line that is different as help over the name of the scene. `SceneDocument` has both texts. *Check:* move the camera of the scene. The help shows a number from its `Position`. Create a new scene, and there is no help.

---

## What's Next

The editor asks before you lose your work. But a crash does not ask, and neither does a new build of the game.

**Chapter 67f: Never Losing Work** uses the text of the scene once more: a copy of it comes back after a crash, and it survives a new build.

> **Next:** [Chapter 67f: Never Losing Work](67f_NeverLosingWork.md)

> **Previous:** [Chapter 67d: Themes and Layouts](67d_ThemesAndLayouts.md)

> **Index:** [Table of Contents](INDEX.md)
