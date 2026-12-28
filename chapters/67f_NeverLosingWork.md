\newpage

# Chapter 67f: Never Losing Work

The editor asks before it throws your work away. But there are three cases in which nobody can ask: the editor crashes, the game is built again, or another program writes into the scene file. In this chapter, your changes survive all three.

---

## Introduction

Start the editor of the last chapter, move the camera of the scene, and then end the program by force, with the task manager or with `pkill -9 Editor`. That is what a crash looks like. Start it again: the change is gone.

An editor crashes more often than you might think. It runs the code of your game, and this code is new every few minutes. A pointer that is null in `VP_GAME()` ends the editor, too, and no `try` block can catch it.

The second case needs no mistake at all. Build your game while the editor is open: the engine unloads the old library and reads the scene from its file again (**Chapter 66e**). Whatever you had not saved is gone, without a word.

The third one is `git pull`. The scene file is new, but the editor still has the old scene. With the next Ctrl+S, you write over the work of somebody else.

Do we save automatically, then? Many programs do. But a scene file is part of a project that you share. You try something, and you do not want it in the file before you have decided. So the scene file stays yours, and only you write into it.

**This chapter's solution**: since **Chapter 67e**, a scene is a text in memory. We keep this text at the right moment: in a second file against a crash, and in a variable while the game is replaced. And we watch the scene file.

The idea to keep from this chapter:

> **Automatic saving must never decide for the user. It keeps a copy, and asks.**

---

## What We're Building

![The editor after a crash. A popup in the middle says that the editor did not end normally, that sandbox.scene had changes that were not saved, and how old the copy is. The buttons are Restore and Discard](../images/67f-recovery.png)

| Class / File | Description |
|---|---|
| **SceneDocument** update | `MarkUnsaved()`: a scene that is in no file. `HasFileChanged()`: somebody else has written into the scene file. |
| **Recovery** | New. The second file: when it is written, when it is deleted, and how old it is. |
| **GameLibrary** update | `ReloadChanged()` says when the old game is about to go. |
| **Application**, **Engine** update | `KeepScene()`: what the scene should be after a new build. |
| **SceneFiles** update | Two new questions, and the order of all of them. |
| **SceneDocumentTests.cpp**, **GameLibraryTests.cpp** | Six new tests. |

---

## Background

### A file that says "crash"

How does a program know that it crashed the last time? It cannot write that down while it crashes. So we turn it around: the file with the copy exists only as long as something is not saved. Saving deletes it, and so does **Don't Save**. A normal end leaves no file. If there is one at the start, the end was not normal.

```mermaid
flowchart LR
    A[Saved: no file] -->|a change| B[Not saved: file]
    B -->|every 10 seconds| B
    B -->|Save, Don't Save, undone| A
    B -->|crash| C[File at the next start]
    C -->|Restore| B
    C -->|Discard| A
```

The program can also crash in the middle of writing this file. Then the new copy is broken, and the old one would be gone. `WriteJson()` has the answer since **Chapter 57**: it writes a second file and renames it at the end. The system does this in one piece, so there is always either the old file or the new one. We tried it: a small program did nothing but write such files, and we killed it 300 times. The file was complete each time.

### What does the copy cost?

| Scene | Size of the text | Writing the copy |
|---|---|---|
| 48 entities | 23 KB | 0.2 ms |
| 6003 entities | 2.6 MB | 7 to 17 ms |

This was measured in a release build on Linux with an SSD. Once every ten seconds, you do not feel it, not even with the large scene.

### Text or file?

After a new build of the game, we could always go on with the text from memory. It is up to date, after all. But the text has a weakness. Imagine that you rename a field in the code, build, notice a mistake, rename it back, and build again:

| | Scene file | Text in memory |
|---|---|---|
| Before | `"Speed": 7` | `"Speed": 7` |
| Build with the new name | `"Speed": 7` | the new field, with its default |
| Build with the old name | `"Speed": 7` | `"Speed": 1`, the default |

The text went through a version of the game that did not know `Speed`. The file did not. So the text is only the better one if it has something that the file does not have. If nothing has changed, the scene comes from its file, as before.

---

## Step 1: A Scene That Is in No File

After a crash, we will load a text that nobody has saved. `OnSceneLoaded()` calls `MarkSaved()` for every new scene, and that would be wrong here: no star, no question at the end, and the work would be lost after all. The document needs a second way to begin:

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 		/** After loading. The file can look different, because people edit it. So this is the text of the scene, not of the file. */
 		void MarkSaved();

+		/** After loading a text that is in no scene file. The scene counts as changed until it is saved (Chapter 67f). */
+		void MarkUnsaved();
+
 		/** Looks at the whole scene: 0.3 ms for the street, 11 ms for 6000 entities. Not in each frame. */
 		void Compare();

 		// The results of the last Compare()
 		bool IsChanged() const { return m_IsChanged; }
 		const std::string& GetFault() const { return m_Fault; }  // Why the scene cannot be saved, or empty
+		const std::string& GetText() const { return m_Text; }    // Chapter 67f

 		/**
 		 * @param path Such as "assets/scenes/street.scene". It becomes the path of the scene
...
 		 */
 		bool Save(const std::string& path);

+		const std::string& GetPath() const { return m_Runtime.GetScenePath(); }
+
 		/** Without folder and ending. */
 		std::string GetName() const;

 	private:
 		VizEngine::SceneRuntime& m_Runtime;
 		std::string m_Saved;
+		std::string m_Text;
 		std::string m_Fault;
 		bool m_IsChanged = false;
 	};
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff

 	void SceneDocument::MarkSaved()
 	{
-		m_Saved = VizEngine::WriteSceneText(m_Runtime.GetScene());
-		m_Fault = VizEngine::CheckScene(m_Runtime.GetScene());
+		m_Saved.clear();
+		Compare();
+		m_Saved = m_Text;
 		m_IsChanged = false;
+	}
+
+	void SceneDocument::MarkUnsaved()
+	{
+		m_Saved.clear();  // No scene has this text
+		Compare();
 	}

 	void SceneDocument::Compare()
 	{
-		m_IsChanged = VizEngine::WriteSceneText(m_Runtime.GetScene()) != m_Saved;
+		m_Text = VizEngine::WriteSceneText(m_Runtime.GetScene());
+		m_IsChanged = m_Text != m_Saved;
 		m_Fault = VizEngine::CheckScene(m_Runtime.GetScene());
 	}
```

**The empty text is no scene.** Even a scene without entities has a few braces. So if `m_Saved` is empty, each comparison says "changed", until you save. We need no second flag that could disagree with the first one.

We could read the scene file and compare with that instead. Then undoing everything would remove the star. But an entity without an ID in the file gets a new one each time the file is read (**Chapter 59**), so two readings can give two texts. A star that stays too long costs you one needless Ctrl+S. One that is missing costs you your work.

**`Compare()` keeps the text now**, because it is what we want to write into the copy.

---

## Step 2: The Copy

**Create `Editor/src/Core/Recovery.h`:**

```cpp
// Editor/src/Core/Recovery.h
// Chapter 67f: Never Losing Work — a second copy of what is not saved, for the case that the editor crashes.

#pragma once

#include "SceneDocument.h"

#include <VizEngine/Core/FieldFile.h>

#include <filesystem>
#include <string>

namespace Editor
{
	struct RecoveryOptions
	{
		bool Enabled = true;
		int Seconds = 10;
	};

	/**
	 * One file in the folder of the user, never the scene file itself. It exists only as long as something is not saved.
	 * So a file at the start means that the last editor did not end normally.
	 */
	class Recovery
	{
	public:
		RecoveryOptions Options;

		/** @param file Empty: nothing is read or written */
		explicit Recovery(std::filesystem::path file) : m_File(std::move(file)) {}

		/** For the open project. Another folder with a project of the same name has another file. */
		static std::filesystem::path GetProjectFile();

		/** At the start. @return True if there is something to bring back */
		bool Find();

		// What Find() has found
		const std::string& GetPath() const { return m_Path; }  // Of the scene. Empty if it had no file
		const std::string& GetText() const { return m_Text; }
		std::string GetAge() const;       // Such as "3 minutes ago"
		bool IsSceneNewer() const;        // Somebody has written the scene file after the recovery

		/**
		 * Call it in each frame. Writes the file from time to time, and deletes it when the scene is saved.
		 * @param now Seconds, of a clock that never stops
		 */
		void Update(double now, const SceneDocument& document);

		/** At once, before something dangerous. Not if the scene is saved, or if it cannot be. */
		void Write(const SceneDocument& document);

		/** Delete the file, if it is ours. */
		void Clear();

		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		void Describe(VizEngine::FieldFile& file);

		std::filesystem::path m_File;
		std::string m_Path;
		std::string m_Text;     // Of the last writing, or what Find() has found
		bool m_IsOurs = false;  // A second editor does not delete the file of the first one
		double m_Next = 0.0;
	};

	/** @param seconds Less than a minute is "just now" */
	std::string WriteAge(long long seconds);
}
```

**Create `Editor/src/Core/Recovery.cpp`:**

```cpp
// Editor/src/Core/Recovery.cpp

#include "Recovery.h"
#include "NamedFiles.h"

#include <VizEngine/Core/Paths.h>

#include <chrono>
#include <cstdio>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	fs::path Recovery::GetProjectFile()
	{
		const fs::path folder = NamedFiles::GetUserFolder("recovery");
		if (folder.empty()) return {};

		// Two copies of a project have the same name. Mixing them up would write the scene of one over that of the other
		const entt::id_type hash = entt::hashed_string::value(Paths::ToUtf8(Paths::Resolve("assets")).c_str());
		char ending[24];
		std::snprintf(ending, sizeof(ending), "-%08x.json", static_cast<unsigned int>(hash));
		return folder / (Paths::GetProjectName() + ending);
	}

	void Recovery::Describe(VizEngine::FieldFile& file)
	{
		file.AddGroup("Recovery", *this)
			.Field("Scene", &Recovery::m_Path)
			.Field("Text", &Recovery::m_Text);
	}

	bool Recovery::Find()
	{
		VizEngine::FieldFile file(m_File);
		Describe(file);
		m_IsOurs = file.Read() && !m_Text.empty();
		return m_IsOurs;
	}

	void Recovery::Write(const SceneDocument& document)
	{
		if (!Options.Enabled || !document.IsChanged() || !document.GetFault().empty()) return;
		if (m_IsOurs && document.GetText() == m_Text) return;

		m_Path = document.GetPath();
		m_Text = document.GetText();
		m_IsOurs = true;
		VizEngine::FieldFile file(m_File);
		Describe(file);
		file.Save();  // First into a second file, so a crash in this moment leaves the old one (Chapter 57)
	}

	void Recovery::Update(double now, const SceneDocument& document)
	{
		if (!Options.Enabled || !document.IsChanged())
		{
			Clear();
			m_Next = now;
		}
		else if (now >= m_Next)
		{
			Write(document);
			m_Next = now + Options.Seconds;
		}
	}

	void Recovery::Clear()
	{
		std::error_code ignored;
		if (m_IsOurs)
			fs::remove(m_File, ignored);
		m_IsOurs = false;
	}

	std::string Recovery::GetAge() const
	{
		std::error_code error;
		const auto written = fs::last_write_time(m_File, error);
		if (error) return "before";
		return WriteAge(std::chrono::duration_cast<std::chrono::seconds>(fs::file_time_type::clock::now() - written).count());
	}

	bool Recovery::IsSceneNewer() const
	{
		if (m_Path.empty()) return false;
		std::error_code error, sceneError;
		const auto written = fs::last_write_time(m_File, error);
		const auto scene = fs::last_write_time(Paths::Resolve(m_Path), sceneError);
		return !error && !sceneError && scene > written;
	}

	void Recovery::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Recovery", Options)
			.Field("Keep a Copy", &RecoveryOptions::Enabled).Help("Of what is not saved, in your user folder. After a crash, the editor asks whether you want it back")
			.Field("Seconds", &RecoveryOptions::Seconds, { 1.0f, 600.0f }).Help("Between two copies. After a crash, you lose at most so much");
	}

	std::string WriteAge(long long seconds)
	{
		const auto write = [](long long count, const char* unit) { return std::to_string(count) + " " + unit + (count == 1 ? " ago" : "s ago"); };
		if (seconds < 60) return "just now";
		if (seconds < 3600) return write(seconds / 60, "minute");
		if (seconds < 86400) return write(seconds / 3600, "hour");
		return write(seconds / 86400, "day");
	}
}
```

**The file is in your user folder**, next to the preferences. In the project, it would show up in git, and sooner or later somebody would commit it.

**Its name has two parts**, such as `Sandbox-479e2fb3.json`. The number is a hash of the folder of the assets. You may have the same project twice on your disk, for two branches. With the name alone, the editor would offer you the scene of one in the other, and Save would write it over the wrong file. EnTT brings a function for the hash, and it gives the same number in each start.

**The first change is written at once**, and the next ones wait for `m_Next`. You lose at most the ten seconds since the last copy, and not since the last save.

**`Clear()` deletes only our own file.** If you open a second editor for the same project, its scene is saved from the start. Without `m_IsOurs`, it would delete the copy of the first one.

**A scene that cannot be saved is not copied.** Its text is not complete (**Chapter 67e**). The last good copy stays.

**The age comes from the file system.** So the file needs no field for the time, and we do not have to write a date in the way of each country. "3 minutes ago" is what you want to know anyway.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/LogHistory.h
     src/Core/NamedFiles.cpp
     src/Core/NamedFiles.h
+    src/Core/Recovery.cpp
+    src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
     src/Core/RenderingOptions.h
     src/Core/SceneDocument.cpp
```

The tests play the editor before the crash and the one after it:

**Update `Tests/src/SceneDocumentTests.cpp`:**

```diff

 #include <Core/EditorCamera.h>
 #include <Core/NamedFiles.h>
+#include <Core/Recovery.h>
 #include <Core/SceneDocument.h>

 #include <VizEngine/Core/Assets.h>
...
 #include <VizEngine/Core/SceneFile.h>

 #include <algorithm>
+#include <chrono>
 #include <filesystem>
 #include <fstream>
 #include <iterator>
...
 	TestScene.Clear();
 	CHECK(Editor::MoveSceneCamera(TestScene, place) != "");
 }
+
+// ----- Chapter 67f -----
+
+TEST_CASE_FIXTURE(DocumentFixture, "A scene that is in no file counts as changed until it is saved")
+{
+	REQUIRE(Document.Save("assets/a.scene"));
+	Document.MarkUnsaved();
+	CHECK(Document.IsChanged());
+	Document.Compare();
+	CHECK(Document.IsChanged());
+	REQUIRE(Document.Save("assets/a.scene"));
+	CHECK_FALSE(Document.IsChanged());
+}
+
+TEST_CASE_FIXTURE(DocumentFixture, "The copy for a crash exists as long as something is not saved")
+{
+	const fs::path file = Folder / "user" / "recovery" / "test.json";
+	Editor::Recovery recovery(file);
+	CHECK_FALSE(recovery.Find());
+	REQUIRE(Document.Save("assets/a.scene"));
+	recovery.Update(0.0, Document);
+	CHECK_FALSE(fs::exists(file));
+
+	// The first change at once, the next one when the time is over
+	const glm::vec3 old = GetCamera().Position;
+	GetCamera().Position.x += 1.0f;
+	Document.Compare();
+	const std::string first = Document.GetText();
+	recovery.Update(1.0, Document);
+	GetCamera().Position.x += 1.0f;
+	Document.Compare();
+	recovery.Update(10.9, Document);
+
+	Editor::Recovery next(file);  // Of the editor after the crash
+	REQUIRE(next.Find());
+	CHECK(next.GetPath() == "assets/a.scene");
+	CHECK(next.GetText() == first);
+	CHECK(next.GetAge() == "just now");
+	recovery.Update(11.0, Document);
+	REQUIRE(next.Find());
+	CHECK(next.GetText() == Document.GetText());
+
+	// It really brings the scene back
+	Runtime.RestoreScene(next.GetText(), next.GetPath());
+	REQUIRE(Runtime.LoadWantedScene());
+	CHECK(WriteSceneText(TestScene) == next.GetText());
+	CHECK(GetCamera().Position.x == old.x + 2.0f);
+
+	SUBCASE("Undone")
+	{
+		GetCamera().Position = old;
+		Document.Compare();
+	}
+	SUBCASE("Saved") { REQUIRE(Document.Save("assets/a.scene")); }
+	SUBCASE("Switched off") { recovery.Options.Enabled = false; }
+	recovery.Update(11.1, Document);
+	CHECK_FALSE(fs::exists(file));
+	CHECK_FALSE(next.Find());
+}
+
+TEST_CASE_FIXTURE(DocumentFixture, "The copy for a crash is careful")
+{
+	const fs::path file = Folder / "recovery.json";
+	Editor::Recovery recovery(file);
+	REQUIRE(Document.Save("assets/a.scene"));
+
+	SUBCASE("A second editor does not delete the file of the first one")
+	{
+		std::ofstream(file) << "{}";
+		recovery.Update(0.0, Document);
+		CHECK(fs::exists(file));
+	}
+	SUBCASE("A broken file is no recovery")
+	{
+		std::ofstream(file) << R"({ "Recovery": { "Scene": "assets/a.scene", "Te)";
+		CHECK_FALSE(recovery.Find());
+		Document.MarkUnsaved();
+		recovery.Write(Document);
+		CHECK(Editor::Recovery(file).Find());
+	}
+	SUBCASE("The scene file can be newer")
+	{
+		Document.MarkUnsaved();
+		recovery.Write(Document);
+		fs::last_write_time(Paths::Resolve("assets/a.scene"), fs::last_write_time(file) - std::chrono::seconds(5));
+		CHECK_FALSE(recovery.IsSceneNewer());
+		fs::last_write_time(Paths::Resolve("assets/a.scene"), fs::last_write_time(file) + std::chrono::seconds(5));
+		CHECK(recovery.IsSceneNewer());
+	}
+	SUBCASE("A scene that cannot be saved keeps the last good copy")
+	{
+		Document.MarkUnsaved();
+		recovery.Write(Document);
+		const std::string good = Document.GetText();
+		const entt::entity lamp = TestScene.Create("Lamp");
+		TestScene.GetRegistry().emplace<Transform>(lamp);
+		REQUIRE(SaveAsPrefab(TestScene, lamp, "assets/lamp.prefab"));
+		fs::remove(Paths::Resolve("assets/lamp.prefab"));
+		const std::string text = WriteSceneText(TestScene);
+		Assets::Clear();
+		REQUIRE(ReadSceneText(text, "test", TestScene));
+		Document.Compare();
+		REQUIRE(Document.GetFault() != "");
+		recovery.Write(Document);
+		Editor::Recovery next(file);
+		REQUIRE(next.Find());
+		CHECK(next.GetText() == good);
+	}
+	SUBCASE("Without a folder for the user, nothing happens")
+	{
+		Editor::Recovery none{ fs::path() };
+		CHECK_FALSE(none.Find());
+		Document.MarkUnsaved();
+		none.Update(0.0, Document);
+		none.Clear();
+	}
+}
+
+TEST_CASE("The age of a copy, in words")
+{
+	CHECK(Editor::WriteAge(-5) == "just now");  // Somebody has changed the clock
+	CHECK(Editor::WriteAge(59) == "just now");
+	CHECK(Editor::WriteAge(60) == "1 minute ago");
+	CHECK(Editor::WriteAge(3599) == "59 minutes ago");
+	CHECK(Editor::WriteAge(7200) == "2 hours ago");
+	CHECK(Editor::WriteAge(200000) == "2 days ago");
+}
```

---

## Step 3: Before the Old Game Goes

`ReloadChanged()` unloads the old game and with it the scene. When it returns, it is too late to write a text, because the components of the game are gone. Before the call, it is too early: we do not know yet if there is a new build. So it takes a function that it calls in between:

**Update `VizEngine/src/VizEngine/Core/GameLibrary.h`:**

```diff
 		/**
 		 * If there is a new build that fits, replace the game. Call it between two frames, a few times per second.
 		 * If VP_GAME() of the new one throws, the old one starts again (Chapter 66e).
+		 * @param beforeUnload Runs while the scene and the old game are still there, and only if they will go (Chapter 67f)
 		 * @return True if the game was unloaded. The scene is empty then, and GetScenePath() still knows the file
 		 */
-		bool ReloadChanged();
+		bool ReloadChanged(const std::function<void()>& beforeUnload = {});

 		/**
 		 * Remove everything that has been added since Load(), and then the library. The scene is empty afterwards.
```

**Update `VizEngine/src/VizEngine/Core/GameLibrary.cpp`:**

```diff
 		return Start(next, OpenGame(next, "Build both together again"));
 	}

-	bool GameLibrary::ReloadChanged()
+	bool GameLibrary::ReloadChanged(const std::function<void()>& beforeUnload)
 	{
 		if (!m_Watch.HasChanged()) return false;

...
 			return false;
 		}
 		VP_CORE_INFO("There is a new version of the game");
+		if (beforeUnload) beforeUnload();  // Chapter 67f

 		const fs::path old = m_Library ? m_File : fs::path();
 		Close();
```

**The place matters.** All checks that can refuse the new library are done, so the scene will really go. But `Close()` has not run yet, so the registry still knows every component.

The engine does not know if something is not saved. As with `CanQuit()`, it asks the application:

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 #pragma once

 #include <memory>
+#include <string>
 #include "Core.h"

 namespace VizEngine
...
 		virtual bool CanQuit() { return true; }

 		/**
+		 * Called when there is a new build of the game, before the old one goes and the scene with it (Chapter 67f).
+		 * @return A text from WriteSceneText(), if the scene has something that is not in its file. Empty: the file is enough
+		 */
+		virtual std::string KeepScene() { return ""; }
+
+		/**
 		 * Called once after the game loop ends.
 		 * Use for cleanup (though RAII handles most cases).
 		 */
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 					Shader::ReloadChanged();
 					Assets::ReloadChanged();
 					m_Actions.ReloadChanged();  // Chapter 64
-					if (m_Game.ReloadChanged())  // Chapter 66e
+					std::string text;  // What the application does not want to lose (Chapter 67f)
+					if (m_Game.ReloadChanged([&] { text = app->KeepScene(); }))  // Chapter 66e
 					{
 						// At once, or the next picture would be empty. The scene that was open, and not
 						// the one that VP_GAME() asks for: that is where a new game starts. Also without a game,
 						// or an editor would save an empty scene over the file (Chapter 67e)
-						if (!m_SceneRuntime.GetScenePath().empty())
-							m_SceneRuntime.SwitchScene(m_SceneRuntime.GetScenePath());
+						if (!text.empty() || !m_SceneRuntime.GetScenePath().empty())
+							m_SceneRuntime.RestoreScene(std::move(text), m_SceneRuntime.GetScenePath());
 						SwitchScene();
 						prevTime = glfwGetTime();
 					}
```

An empty text means "read the file", as in `RestoreScene()`. So the player and the Sandbox, which do not know `KeepScene()`, behave as before.

**A scene without a path is possible now.** Until this chapter, a new scene that you had not saved yet was simply empty after a build.

**Update `Tests/src/GameLibraryTests.cpp`:**

```diff

 	Build(TEST_GAME_2);  // Repaired
 	CHECK(Reload());
+	CHECK(Order.Version == 2);
+}
+
+TEST_CASE_FIXTURE(GameFixture, "The application can still read the scene before the old game goes")
+{
+	Build(TEST_GAME);
+	REQUIRE(LoadBuild());
+	const entt::entity entity = TestScene.Create("Mine");
+	int calls = 0;
+	const auto look = [&]
+	{
+		calls++;
+		CHECK(Registry.valid(entity));
+		CHECK(ComponentRegistry::Find("GameValue"));
+		CHECK(Order.Version == 1);
+	};
+
+	Build(TEST_WRONG_GAME);  // Refused, so nothing goes
+	CHECK(!Game.ReloadChanged(look));
+	CHECK(!Game.ReloadChanged(look));
+	CHECK(calls == 0);
+
+	Build(TEST_GAME_2);
+	CHECK(!Game.ReloadChanged(look));
+	CHECK(Game.ReloadChanged(look));
+	CHECK(calls == 1);
+	CHECK(!Registry.valid(entity));
 	CHECK(Order.Version == 2);
 }
```

---

## Step 4: Somebody Else Writes

`FileWatch` from **Chapter 57** says when a file has a new time. For a scene, this is not enough:

**Update `Editor/src/Core/SceneDocument.h`:**

```diff

 #pragma once

+#include <VizEngine/Core/FileWatch.h>
 #include <VizEngine/Core/SceneRuntime.h>

 #include <string>
...
 		 */
 		bool Save(const std::string& path);

+		/**
+		 * True once after somebody else has written other contents into the scene file (Chapter 67f).
+		 * Call it a few times per second.
+		 */
+		bool HasFileChanged();
+
 		const std::string& GetPath() const { return m_Runtime.GetScenePath(); }

 		/** Without folder and ending. */
 		std::string GetName() const;

 	private:
+		void WatchFile();
+
 		VizEngine::SceneRuntime& m_Runtime;
 		std::string m_Saved;
 		std::string m_Text;
 		std::string m_Fault;
 		bool m_IsChanged = false;
+
+		// Chapter 67f
+		VizEngine::FileWatch m_Watch;
+		std::string m_WatchedPath;
+		std::string m_FileText;
 	};

 	/** A camera, a sun and a sky, without any file. */
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff

 #include <algorithm>
 #include <filesystem>
+#include <fstream>
+#include <iterator>
+#include <utility>

 namespace fs = std::filesystem;

...
 		Compare();
 		m_Saved = m_Text;
 		m_IsChanged = false;
+		WatchFile();
 	}

 	void SceneDocument::MarkUnsaved()
 	{
 		m_Saved.clear();  // No scene has this text
 		Compare();
+		WatchFile();
 	}

 	void SceneDocument::Compare()
...
 	{
 		if (!VizEngine::SaveScene(Paths::Resolve(path), m_Runtime.GetScene())) return false;
 		m_Runtime.SetScenePath(path);
+		m_WatchedPath.clear();  // This change is our own
 		MarkSaved();
 		return true;
+	}
+
+	// Not the scene in it: git also writes files again that are the same as before
+	static std::string ReadFile(const std::string& path)
+	{
+		std::ifstream stream(Paths::Resolve(path), std::ios::binary);
+		return std::string(std::istreambuf_iterator<char>(stream), {});
+	}
+
+	void SceneDocument::WatchFile()
+	{
+		// The same file goes on. Otherwise we would miss a change that comes together with a new build of the game
+		if (GetPath() == m_WatchedPath) return;
+		m_WatchedPath = GetPath();
+		m_Watch = {};
+		m_FileText.clear();
+		if (m_WatchedPath.empty()) return;
+		m_Watch.Add(Paths::Resolve(m_WatchedPath));
+		m_FileText = ReadFile(m_WatchedPath);
+	}
+
+	bool SceneDocument::HasFileChanged()
+	{
+		if (!m_Watch.HasChanged()) return false;
+		const std::string old = std::exchange(m_FileText, ReadFile(m_WatchedPath));
+		return m_FileText != old;
 	}

 	std::string SceneDocument::GetName() const
```

**A new time is not a new content.** If you switch to another branch with git and back again, the scene file has been written twice, and it is the same as before. Nobody wants a question about that. So we keep the content and compare, as the whole document does.

**Our own Save changes the file too.** `Save()` forgets the watched path, and `MarkSaved()` starts to watch again, with the new content. Otherwise, the editor would load what it has just written.

**If the same scene is loaded again, the watch goes on.** This line looks like a small saving, but it is important. A `git pull` often brings a new scene *and* new code. You build, the game is replaced, and the scene is loaded again. If we started a new watch here, the change of the scene file would count as known, and your next Save would write over it.

**Update `Tests/src/SceneDocumentTests.cpp`:**

```diff
 		std::ifstream stream(Paths::Resolve(path));
 		return std::string(std::istreambuf_iterator<char>(stream), {});
 	}
+
+	// As another program does it. The time moves on, also if two writings are too close together (Chapter 67f)
+	void Write(const std::string& path, const std::string& text)
+	{
+		const fs::path file = Paths::Resolve(path);
+		const auto old = fs::last_write_time(file);
+		std::ofstream(file, std::ios::binary) << text;
+		fs::last_write_time(file, old + std::chrono::seconds(1));
+	}
+	// Two calls, because FileWatch waits until a file is quiet
+	bool HasFileChanged()
+	{
+		const bool isEarly = Document.HasFileChanged();
+		CHECK_FALSE(isEarly);
+		return Document.HasFileChanged();
+	}
+
 	Transform& GetCamera() { return TestScene.GetRegistry().get<Transform>(TestScene.GetActiveCamera()); }
 };

...
 	CHECK(Document.IsChanged());
 	REQUIRE(Document.Save("assets/a.scene"));
 	CHECK_FALSE(Document.IsChanged());
+}
+
+TEST_CASE_FIXTURE(DocumentFixture, "Only others change the scene file, and only with other contents")
+{
+	CHECK_FALSE(HasFileChanged());  // There is none
+	REQUIRE(Document.Save("assets/a.scene"));
+	CHECK_FALSE(HasFileChanged());
+	const std::string text = Read("assets/a.scene");
+
+	GetCamera().Position.x += 1.0f;
+	REQUIRE(Document.Save("assets/a.scene"));  // Our own change
+	CHECK_FALSE(HasFileChanged());
+
+	Write("assets/a.scene", text);
+	CHECK(HasFileChanged());
+	CHECK_FALSE(HasFileChanged());  // Once
+	Write("assets/a.scene", text);  // Written again, but the same
+	CHECK_FALSE(HasFileChanged());
+
+	// A change that comes together with a new build of the game. The scene is loaded again before anybody has asked
+	Write("assets/a.scene", text + "\n");
+	Document.MarkUnsaved();
+	CHECK(HasFileChanged());
+
+	// The old file does not matter any more
+	REQUIRE(Document.Save("assets/b.scene"));
+	Write("assets/a.scene", text);
+	CHECK_FALSE(HasFileChanged());
+	Write("assets/b.scene", text);
+	CHECK(HasFileChanged());
+
+	fs::remove(Paths::Resolve("assets/b.scene"));
+	CHECK_FALSE(HasFileChanged());
 }

 TEST_CASE_FIXTURE(DocumentFixture, "The copy for a crash exists as long as something is not saved")
```

---

## Step 5: The Questions

Now `SceneFiles` connects the parts:

**Update `Editor/src/SceneFiles.h`:**

```diff
 #pragma once

 #include "Commands.h"
+#include "Core/Recovery.h"
 #include "Core/SceneDocument.h"
 #include "Core/Theme.h"

...
 		/** For Application::CanQuit(). If something is not saved, it asks, and quits after the answer. */
 		bool CanQuit();

+		/** For Application::KeepScene(). */
+		std::string KeepScene();
+
 		void ShowMessage(const std::string& text);
+		void DescribeOptions(VizEngine::FieldFile& file) { m_Recovery.DescribeOptions(file); }

 	private:
-		enum class Popup { None, Open, SaveAs, Question, Message };
+		enum class Popup { None, Open, SaveAs, Question, Message, Recovery, FileChange };

 		void New();
 		void Open(const std::string& path);
...
 		void DrawSaveAs();
 		void DrawQuestion();
 		void DrawMessage();
+		void DrawRecovery();
+		void DrawFileChange();
 		void DrawName(const Theme& theme);
+
+		// Chapter 67f
+		void CheckFile();
+		bool WaitsForAnswer() const { return !m_ChangedPath.empty() && m_ChangedPath == m_Document.GetPath(); }

 		SceneDocument m_Document;
 		std::string m_Title;
...
 		std::function<void()> m_Next;  // What the user wanted to do, before the question came
 		std::string m_Opening;         // Empty as soon as the scene is there
 		bool m_CanQuit = false;
+
+		// Chapter 67f
+		Recovery m_Recovery{ Recovery::GetProjectFile() };
+		bool m_HasRecovery = false;    // The user has not answered yet
+		bool m_IsUnsaved = false;      // The scene that comes next is in no file
+		std::string m_ChangedPath;     // A scene that has two versions now, ours and the one in the file
+		double m_NextFileCheck = 0.0;

 		// Only one is open at a time
 		Popup m_Popup = Popup::None;
```

`m_ChangedPath` is a path, and not a `bool`. If you save your version under another name, or open another scene, the question has no meaning any more. `WaitsForAnswer()` notices that by itself.

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 	SceneFiles::SceneFiles() : m_Document(GetRuntime())
 	{
 		m_Document.MarkSaved();  // A project without a first scene starts with an empty one
+		m_HasRecovery = m_Recovery.Find();  // Chapter 67f
 	}

 	void SceneFiles::AddCommands(std::vector<Command>& commands)
...
 	void SceneFiles::OnSceneLoaded()
 	{
 		m_Opening.clear();
+		if (m_IsUnsaved)
+		{
+			m_Document.MarkUnsaved();
+			return;
+		}
+		m_ChangedPath.clear();
 		m_Document.MarkSaved();
 	}

```

The constructor looks for a copy. `OnSceneLoaded()` now has two ways, and only one of them says that the scene is the same as its file.

**Update `Editor/src/SceneFiles.cpp`:**

```diff

 	void SceneFiles::SaveTo(const std::string& path)
 	{
+		// Not over the changes of somebody else. That question comes first (Chapter 67f)
+		if (WaitsForAnswer() && path == m_ChangedPath)
+		{
+			m_Next = {};
+			return;
+		}
 		if (m_Document.Save(path))
 		{
 			RunNext();
...

 	bool SceneFiles::CanQuit()
 	{
+		if (WaitsForAnswer()) return false;
 		if (!m_CanQuit)
-			WhenSaved([this] { m_CanQuit = true; Engine::Get().Quit(); });
+		{
+			WhenSaved([this]
+			{
+				m_CanQuit = true;
+				if (!m_HasRecovery)
+					m_Recovery.Clear();  // Not in OnDestroy(), which also runs after an exception (Chapter 67f)
+				Engine::Get().Quit();
+			});
+		}
 		return m_CanQuit;
+	}
+
+	// ----- What happens without a command (Chapter 67f) -----
+
+	std::string SceneFiles::KeepScene()
+	{
+		m_Document.Compare();
+		const std::string& path = m_Document.GetPath();
+		const bool isChanged = m_Document.IsChanged();
+		if (!path.empty() && !(isChanged && m_Document.GetFault().empty()))
+		{
+			// The text of a scene with a missing prefab is not complete, and saving it later would make that final
+			if (isChanged)
+				ShowMessage("There is a new build of the game. The changes of " + path + " are lost, because it cannot be saved: " + m_Document.GetFault() + ".");
+			else
+				m_Opening = path;
+			return "";
+		}
+
+		if (!m_HasRecovery)
+			m_Recovery.Write(m_Document);  // The new code runs for the first time now
+		m_IsUnsaved = isChanged;
+		return m_Document.GetText();
+	}
+
+	void SceneFiles::CheckFile()
+	{
+		if (ImGui::GetTime() < m_NextFileCheck) return;
+		m_NextFileCheck = ImGui::GetTime() + 0.25;
+		if (!m_Document.HasFileChanged()) return;
+
+		m_Document.Compare();
+		if (m_Document.IsChanged())
+			m_ChangedPath = m_Document.GetPath();
+		else
+			Open(m_Document.GetPath());
 	}

 	// ----- The popups -----
```

**Save does nothing while there are two versions.** You might be in the question of `WhenSaved()` when the file changes. A click on **Save** there would write over the new file, and you would never hear of it. So the popup closes, and the other question comes first. For the same reason, `CanQuit()` says no.

**The copy is deleted when the user wants to quit**, and not in `OnDestroy()`. That function also runs after an exception (**Chapter 23**). This is exactly when we need the copy.

**`KeepScene()` has three answers:**

1. *Nothing has changed.* It returns nothing, and the scene comes from its file. `m_Opening` is the check from **Chapter 67e**: if the file cannot be loaded, a message says so.
2. *Something has changed.* It returns the text. Before that, it writes the copy, no matter how much of the ten seconds is left. In a moment, `VP_GAME()` of the new build runs for the first time, and no moment is more dangerous.
3. *Something has changed, but the scene cannot be saved*, because a prefab is missing. This is the bad case. The text does not contain the copies of this prefab. If we went on with it, nothing would be missing any more, Save would work again, and it would delete all these copies from your file. So the scene comes from its file, your changes are lost, and a message tells you.

A new scene has no file, so its text is always returned.

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 		// The runtime has tried it before this frame, and OnSceneLoaded() did not come
 		if (!m_Opening.empty())
 			ShowMessage(std::exchange(m_Opening, "") + " cannot be loaded. The console says why.");
-
-		static const char* const titles[] = { "", "Open Scene", "Save Scene As", "Save the changes?", "Scene" };
+		m_IsUnsaved = false;
+
+		// Questions that nobody has asked for wait until the user is done with the others (Chapter 67f)
+		CheckFile();
+		if (m_Popup == Popup::None && m_HasRecovery)
+			Show(Popup::Recovery);
+		else if (m_Popup == Popup::None && WaitsForAnswer())
+			Show(Popup::FileChange);
+
+		static const char* const titles[] = { "", "Open Scene", "Save Scene As", "Save the changes?", "Scene", "Bring back your work?", "The file has changed" };
 		const Popup popup = m_Popup;
 		const char* title = titles[static_cast<int>(popup)];

...
 			if (popup == Popup::SaveAs) DrawSaveAs();
 			if (popup == Popup::Question) DrawQuestion();
 			if (popup == Popup::Message) DrawMessage();
-			if (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && !m_IsNew)
+			if (popup == Popup::Recovery) DrawRecovery();
+			if (popup == Popup::FileChange) DrawFileChange();
+			const bool needsAnswer = popup == Popup::Recovery || popup == Popup::FileChange;
+			if (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && !m_IsNew && !needsAnswer)
 			{
 				m_Popup = Popup::None;
 				m_Next = {};
...
 			m_MayHaveChanged = false;
 			m_NextCompare = ImGui::GetTime() + 0.5;
 		}
+		if (!m_HasRecovery)
+			m_Recovery.Update(ImGui::GetTime(), m_Document);
 		DrawName(theme);
 	}

```

**The new questions wait for their turn.** The others come after something that you did. These two come on their own, so they appear only when no other popup is open. If one of them is replaced by the question for closing the window, it comes back, because `m_HasRecovery` and `m_ChangedPath` still have their values.

**Escape is no answer** to them. A key that you press out of habit should not decide about your work. But you can close the editor while it asks about the copy: the file stays, and the question comes again at the next start.

**As long as the question about the copy is open, nothing is written or deleted.** The file on the disk is all that is left of your work.

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 		ImGui::Spacing();
 		if (ImGui::Button("OK") || ImGui::IsKeyPressed(ImGuiKey_Enter, false))
 			m_Popup = Popup::None;
+	}
+
+	// Chapter 67f
+	void SceneFiles::DrawRecovery()
+	{
+		const std::string& path = m_Recovery.GetPath();
+		const std::string name = path.empty() ? "A new scene" : path;
+		ImGui::Text("The editor did not end normally. %s had changes that were not saved.", name.c_str());
+		ImGui::Text("The copy of them was made %s.", m_Recovery.GetAge().c_str());
+		if (m_Recovery.IsSceneNewer())
+			ImGui::Text("The scene file is newer than that. If you restore the copy and save it, it replaces the file.");
+		ImGui::Spacing();
+
+		const bool isRestored = ImGui::Button("Restore");
+		ImGui::SameLine();
+		const bool isDiscarded = ImGui::Button("Discard");
+		if (!isRestored && !isDiscarded) return;
+
+		m_Popup = Popup::None;
+		m_HasRecovery = false;
+		if (isRestored)
+		{
+			m_IsUnsaved = true;
+			m_Opening = name;
+			GetRuntime().RestoreScene(m_Recovery.GetText(), path);
+		}
+		else
+			m_Recovery.Clear();
+	}
+
+	void SceneFiles::DrawFileChange()
+	{
+		ImGui::Text("Another program has changed %s, and you have changes that are not saved.", m_ChangedPath.c_str());
+		ImGui::Text("With yours, the next Save replaces the file.");
+		ImGui::Spacing();
+
+		const bool isLoaded = ImGui::Button("Load the File");
+		ImGui::SameLine();
+		const bool isKept = ImGui::Button("Keep Mine");
+		if (!isLoaded && !isKept) return;
+
+		m_Popup = Popup::None;
+		const std::string path = std::exchange(m_ChangedPath, "");
+		if (isLoaded)
+			Open(path);
+		else
+			m_Document.MarkUnsaved();  // Undoing the changes does not lead to the file any more
 	}

 	// ----- The name of the scene -----
```

**Keep Mine** calls `MarkUnsaved()`. The file has changed, so the text that we compared with is not in it any more. Even if you undo all your changes now, the scene is not the one in the file.

Last, the application passes the call on:

**Update `Editor/src/EditorApp.h`:**

```diff
 		void OnEvent(VizEngine::Event& event) override;
 		void OnImGuiRender() override;
 		bool CanQuit() override { return m_SceneFiles.CanQuit(); }
+		std::string KeepScene() override;
 		void OnDestroy() override;

 	private:
...
 		unsigned int m_Hook = 0;

 		SceneFiles m_SceneFiles;  // Chapter 67e
+		bool m_IsSameScene = false;  // It comes again after a new build of the game (Chapter 67f)

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Idle.DescribeOptions(m_File);
 		m_Preferences.AddKeys(m_File, m_Commands);
 		m_Layouts.DescribeOptions(m_File);
+		m_SceneFiles.DescribeOptions(m_File);
 		DescribePanels(m_File, m_Open);

 		m_File.Load();
...

 	void EditorApp::OnSceneLoaded(VizEngine::Scene& scene)
 	{
-		m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
+		if (!m_IsSameScene)
+			m_Viewport.OnSceneLoaded(scene, Engine::Get().GetSceneRuntime().GetScenePath());
 		m_SceneFiles.OnSceneLoaded();
 	}

+	std::string EditorApp::KeepScene()
+	{
+		m_IsSameScene = true;  // A new scene has no path, so the viewport cannot know it
+		return m_SceneFiles.KeepScene();
+	}
+
 	void EditorApp::OnUpdate(float)
 	{
+		m_IsSameScene = false;
 		m_Viewport.Update();
 	}
```

The viewport stays where it is if the path is the same (**Chapter 67e**). A new scene has no path, so after a build, your view would jump to its camera. `m_IsSameScene` prevents that. It lives only until the next `OnUpdate()`: if the scene could not be loaded, it must not count for the scene after that.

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

You will change a scene of the Sandbox here. If you want the old one back, use `git checkout Sandbox/assets/scenes`.

1. **A crash.** Fly a little to the side, and choose **View > Move the Camera of the Scene Here**. Wait a second. Then end the editor by force, from another terminal:

   ```bash
   # Windows
   taskkill /F /IM Editor.exe

   # Linux
   pkill -9 Editor
   ```

   Start it again. The question from the beginning of this chapter is there. Choose **Restore**: the lines of the camera are at the new place, and the name has a star. Save the scene.
2. **A normal end.** Move the camera once more, close the window, and choose **Don't Save**. At the next start, there is no question. The folder `VizPsyche/Editor/recovery` of the user is empty.
3. **Another program, without your own changes.** Leave the editor open. Open `Sandbox/assets/scenes/sandbox.scene` in a text editor, search for `"Value": "Duck"`, and change the first number of the `Position` below it. Save the file. The duck is at the new place at once, and your view has not moved.
4. **Another program, and you.** Move the camera of the scene, and do not save. Then change the number in the text editor again:

   ![The popup: another program has changed sandbox.scene, and you have changes that are not saved. The buttons are Load the File and Keep Mine](../images/67f-file.png)

   Try to close the window. It stays, until you have answered.
5. **A broken file.** Delete a bracket in the scene file and save it. A message says that the scene cannot be loaded, and the one in the editor is still there. Repair it, and the editor loads it.
6. **The options.** They are on the page **Recovery** of the preferences:

   ![The preferences with the page Recovery: a check mark for Keep a Copy, and a number for the seconds](../images/67f-options.png)

### A new build

Open DuckDuckRun from **Chapter 66g** with the editor of its own build folder, as in **Chapter 67b**:

```bash
# Windows
cd ..\DuckDuckRun
cmake -B build
cmake --build build --config Debug
build\bin\Debug\Editor.exe build\bin\Debug\DuckDuckRun.paths.json

# Linux
cd ../DuckDuckRun
cmake -B build
cmake --build build
./build/bin/Editor build/bin/DuckDuckRun.paths.json
```

Move the camera of the scene, and do not save. Change something small in `src/DuckDuckRun.cpp` and build the game from another terminal. The console says **There is a new version of the game**. The star is still there, and so is the new place of the camera.

Then the worst case. Write `std::abort();` as the first line of `VP_GAME()`, include `<cstdlib>`, and build. The editor is gone. Remove the line, build again, and start the editor. It asks, and nothing is lost.

---

## Limits of the Method

- **A missing prefab.** If a scene cannot be saved, there is no new copy, and a new build of the game throws the changes away. The menu bar says that the scene cannot be saved, so repair it soon.
- **The star can stay too long.** After **Restore**, **Keep Mine**, or a new build with changes, it goes away only when you save.
- **There is only one copy**, the last one. It is not a history. Older versions of a scene are the job of git.
- **Power failure.** The system can keep a file in memory for some seconds before it is on the disk. A crash of the editor does no harm to it, but a loss of power can.
- **Two editors with the same project** share one file. The second one asks about the work of the first one, although that is still running. Then close the second one without an answer.
- **A deleted scene file** is no change. The scene stays open, and Save writes the file again.
- **Load the File or Keep Mine**: the editor cannot mix two versions. If you need both, choose **Keep Mine**, save under another name, and compare the files with git.
- **Not tried:** Visual Studio, a real Windows, and a power failure. All tests pass in a build with Clang, in Wine on Linux.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| After **Restore**, there is no star, and closing loses the work | `OnSceneLoaded()` calls `MarkSaved()` for every scene | `MarkUnsaved()`, if the text comes from no file |
| The editor always says that it did not end normally | The copy is not deleted at the end | `Clear()` in `CanQuit()`, after the answer |
| After a crash with an exception, there is no copy | It is deleted in `OnDestroy()` | Only in `CanQuit()` |
| After each Save, the scene is loaded again | The watch sees our own change | Forget `m_WatchedPath` in `Save()` |
| The change of a `git pull` is not noticed after a build | The watch starts again with each loading | Return early if the path is the same |
| Copies of a prefab are gone from the scene file | The text of a scene with a missing prefab was loaded, and saved later | Look at `GetFault()` before you use the text |
| A new scene is empty after a build | There is neither a path nor a text | `KeepScene()` always returns the text of a scene without a file |

---

## Milestone

**Chapter 67f Complete — Never Losing Work**

At this point, your engine has:

**A copy of what is not saved**, never older than ten seconds, and never in your project.

**A file that tells of a crash** by being there.

**A game that can be built again** without a thought about the open scene.

**Two versions, and a question**, instead of the last one that writes.

---

## Exercises

1. **A copy when you leave.** You switch to your code editor, and that is when the next build comes. Write the copy when the window loses the focus. `EditorApp::OnEvent()` already knows this moment, and `Recovery::Write()` does the rest. Do not write while the question about an old copy is open. *Check:* set **Seconds** to 600. Move the camera of the scene twice, with a few seconds in between, click on another window, and kill the editor. After **Restore**, the camera is at the second place.
2. **A second chance for Discard.** One wrong click, and the copy is gone. Let **Discard** rename the file to `.old.json` instead of deleting it, and add a command **File > Restore Discarded Copy**. Use `WhenSaved()`. *Check:* crash, discard, and choose the command. The change is back, with a star.
3. **What is different?** Show in the popup **The file has changed** how many lines the text of the editor and the scene in the file have in different places. Read the file into a second `Scene`, so that both texts come from `WriteSceneText()`. *Check:* save the scene once with the editor. Move its camera, and change one number of the duck with a text editor. The popup shows a small number, and not hundreds.

---

## What's Next

You can now work on a scene without fear. But a game still needs the whole source code of the engine next to it, and it compiles its own copy. Nobody else could use the engine like that.

**Chapter 68: Installed Engine** makes a package of it: a folder with the library, the programs and the headers, which a game only has to find.

> **Next:** [Chapter 68: Installed Engine](68_InstalledEngine.md)

> **Previous:** [Chapter 67e: Scene Documents](67e_SceneDocuments.md)

> **Index:** [Table of Contents](INDEX.md)
