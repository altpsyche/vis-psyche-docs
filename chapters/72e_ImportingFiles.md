\newpage

# Chapter 72e: Importing Files

You drop a model from your file manager on the editor. The editor finds the textures that belong to it, shows you where everything will go, and copies it into the project. If you drop it on the viewport, it also stands in the scene.

---

## Introduction

Download a model, for example the [chess set](https://polyhaven.com/a/chess_set) from Poly Haven as glTF. Copy `chess_set_1k.gltf` and `chess_set.bin` into the folder `assets` with your file manager, and put the model into the street:

![A chess set on the street. It has no colors, and all pieces are white](../images/72e-before.png)

The console says why: `File not found : textures/chess_set_board_diff_1k.jpg`, and the same for all other textures. They are still in your download folder.

You would notice it here. But if only one of nine textures is missing, it is not so easy. A chess board without its roughness looks a little wrong, and nobody knows why.

There are more traps. Two models can both have a file `textures/wood.jpg`, and the second one replaces the first. A prefab from your other project names six materials, and each of them names three textures.

**This chapter's solution** makes a list before it copies anything. It has one line for each file: from here, to there. The editor shows you the list with everything that is missing or in the way. When you agree, a thread copies the files, and the names inside of them are repaired.

The idea to keep from this chapter:

> **A file seldom comes alone.** Importing means to find out what else it needs, and to give every part its place.

---

## What We're Building

![The import window with the files of the chess set. One texture is yellow and not found](../images/72e-window.png)

| Class / File | Description |
|---|---|
| **FileDropEvent** | Tells the application which files were dropped on the window. |
| **FileImport** | `PlanImport()` makes the list. `ImportCopy` copies the files in a thread. |
| **SceneFiles** update | The open scene shows the new contents of files that were replaced. |
| **ImportWindow** | Shows the list, asks what to do with files of the same name, and shows the progress. |
| **AssetPanel** update | Knows which folder is below the mouse. |
| **ViewportPanel** update | Places a model without a drag of its own. |

---

## Background

### What does "import" mean?

| Way | Used by | What it means |
|---|---|---|
| Convert | Unreal Engine | Your file stays where it is. The editor reads it and writes a file of its own into the project |
| Copy, and convert in the background | Unity, Godot | Your file is in the project. The editor makes a faster version of it and hides it |
| Copy | This book | Your file is in the project, and the engine reads it as it is |

We load glTF, PNG and JPG files directly, so we only have to copy. The question is the same for all three ways: which files?

### Three kinds of names

A file can name another one in two ways, and this decides where the other file is:

| File | A name in it | Where is it? |
|---|---|---|
| `.gltf`, `.glb` | `textures/wood.jpg` | Next to the model |
| `.scene`, `.prefab`, `.material` | `assets/walls/brick.png` | In *its* project, which is not ours |

For the second kind, we need the folder `assets` of the other project. It must be above the file. If you drop `/home/me/Castle/assets/prefabs/gate.prefab`, then `assets/walls/brick.png` is the file `/home/me/Castle/assets/walls/brick.png`. In our project, it gets the same path as there, so its name stays right.

If there is no such folder, somebody has sent you only the prefab. Then all we can do is to say what is missing.

### Nothing by halves

Copying can take a while, and it can fail in the middle: the disk is full, or you press Cancel. Then the project should be as it was before. So we use the trick of **Chapter 55b** again, this time for many files:

```mermaid
flowchart TD
    A[Drop] --> B[Thread: make the list]
    B --> C[Window: you decide]
    C --> D[Thread: copy each file next to its place, as name.importing]
    D --> E{All there?}
    E -->|no, or Cancel| F[Delete the copies. Nothing has changed]
    E -->|yes| G[Old files into the trash]
    G --> H[Give the copies their names]
    H --> I[Load replaced files again, place the model]
```

The slow part comes first and changes nothing. The part that changes something is only renaming, and takes some milliseconds.

---

## Step 1: Files Fall on the Window

GLFW already tells us about keys, the mouse and the window. It can also tell us about files:

**Update `VizEngine/src/VizEngine/Events/Event.h`:**

```diff
         None = 0,
         WindowClose, WindowResize, WindowFocus, WindowLostFocus,
         KeyPressed, KeyReleased, KeyTyped,
-        MouseButtonPressed, MouseButtonReleased, MouseMoved, MouseScrolled
+        MouseButtonPressed, MouseButtonReleased, MouseMoved, MouseScrolled,
+        FileDrop  // Chapter 72e
     };

     // Event categories (bit flags for filtering)
```

**Update `VizEngine/src/VizEngine/Events/ApplicationEvent.h`:**

```diff
 #pragma once

 #include "Event.h"
+
+#include <utility>
+#include <vector>

 namespace VizEngine
 {
...
         EVENT_CLASS_TYPE(WindowLostFocus)
         EVENT_CLASS_CATEGORY(EventCategoryApplication)
     };
+
+    // Files or folders of another program were dropped on the window (Chapter 72e)
+    class VizEngine_API FileDropEvent : public Event
+    {
+    public:
+        explicit FileDropEvent(std::vector<std::string> paths)
+            : m_Paths(std::move(paths)) {}
+
+        const std::vector<std::string>& GetPaths() const { return m_Paths; }  // Complete, in UTF-8
+
+        EVENT_CLASS_TYPE(FileDrop)
+        EVENT_CLASS_CATEGORY(EventCategoryApplication)
+
+    private:
+        std::vector<std::string> m_Paths;
+    };
 }
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff
         static void WindowCloseCallback(GLFWwindow* window);
         static void WindowFocusCallback(GLFWwindow* window, int focused);
         static void CharCallback(GLFWwindow* window, unsigned int codepoint);
+        static void DropCallback(GLFWwindow* window, int count, const char** paths);  // Chapter 72e
         void Init(unsigned int width, unsigned int height, const std::string& title, bool debugContext, bool maximized);
         void Shutdown();
     };
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff
         glfwSetCursorPosCallback(m_Window, CursorPosCallback);
         glfwSetWindowCloseCallback(m_Window, WindowCloseCallback);
         glfwSetWindowFocusCallback(m_Window, WindowFocusCallback);
+        glfwSetDropCallback(m_Window, DropCallback);  // Chapter 72e

         // Initialize Input system with the new window
         Input::Init(m_Window);
...
         }
     }

+    // Chapter 72e
+    void GLFWManager::DropCallback(GLFWwindow* window, int count, const char** paths)
+    {
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (manager && manager->m_EventCallback)
+        {
+            FileDropEvent event(std::vector<std::string>(paths, paths + count));  // GLFW frees its own ones after this call
+            manager->m_EventCallback(event);
+        }
+    }
+
     void GLFWManager::WindowFocusCallback(GLFWwindow* window, int focused)
     {
         auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
```

The constructor of `std::vector` copies the texts. This is important, because GLFW deletes its own ones as soon as the callback ends.

The event is an application event like all others since **Chapter 25**. A game can use it too, for example to load a picture of the player.

---

## Step 2: What Belongs to It?

First, two more endings. `stb_image` reads TGA and BMP files since **Chapter 11**, but the editor did not list them:

**Update `Editor/src/Core/AssetList.cpp`:**

```diff
 		static constexpr std::pair<const char*, AssetKind> endings[] = {
 			{ ".scene", AssetKind::Scene }, { ".prefab", AssetKind::Prefab }, { ".glb", AssetKind::Model }, { ".gltf", AssetKind::Model },
 			{ ".material", AssetKind::Material }, { ".png", AssetKind::Texture }, { ".jpg", AssetKind::Texture }, { ".jpeg", AssetKind::Texture },
+			{ ".tga", AssetKind::Texture }, { ".bmp", AssetKind::Texture },  // Chapter 72e
 			{ ".hdr", AssetKind::Sky } };
 		for (const auto& [ending, kind] : endings)
 			if (id.ends_with(ending)) return kind;
```

**Update `Editor/src/Core/ComponentEditing.cpp`:**

```diff
 				for (size_t i = 0; i < textures.size(); i++)
 					if (textures[i]) ids.insert(file + "texture/" + std::to_string(i));  // The model has loaded it for this use
 			});
-			for (const char* ending : { ".png", ".jpg", ".jpeg" }) addFiles(ending);
+			for (const char* ending : { ".png", ".jpg", ".jpeg", ".tga", ".bmp" }) addFiles(ending);
 		}
 		else if (std::holds_alternative<std::shared_ptr<const VizEngine::Prefab>*>(value))  // Chapter 70d
 			addFiles(".prefab");
```

Now the list. It consists of `ImportFile`s:

**Create `Editor/src/Core/FileImport.h`:**

```cpp
// Editor/src/Core/FileImport.h
// Chapter 72e: Importing Files — what belongs to a file from outside, and where each part goes.

#pragma once

#include "AssetFiles.h"
#include "AssetList.h"

#include <atomic>
#include <cstdint>
#include <filesystem>
#include <set>
#include <string>
#include <vector>

namespace Editor
{
	/** What is at the place where the file goes. */
	enum class ImportState { New, Same, Other, Missing };  // Missing: somebody needs it, but it is not where it should be
	enum class ImportChoice { Import, KeepBoth, Skip };    // Import takes the place of another one

	struct ImportFile
	{
		std::string From;  // Such as "/home/me/chair.gltf"
		std::string To;    // Such as "assets/models/chair/chair.gltf"
		std::string Root;  // The folder "assets" of the project that it comes from. Empty: from no project
		std::uintmax_t Size = 0;
		ImportState State = ImportState::New;
		ImportChoice Choice = ImportChoice::Import;
		bool IsDropped = false;  // By the user. Otherwise somebody needs it, or it was in a folder
		bool IsNeeded = false;
		bool IsRenamed = false;  // Its own name is not possible in a project
		bool IsUnsaved = false;  // The one in the project has values that nobody has saved
	};

	struct ImportRequest
	{
		std::vector<std::string> Paths;    // Files and folders
		std::string Folder = "assets";
		bool OwnFolder = true;             // For a model of several files
		std::set<std::string> Unsaved;     // Paths in the project
	};

	struct ImportPlan
	{
		std::string Fault;
		std::vector<ImportFile> Files;

		/** Where each file goes with the choices of now. */
		std::vector<std::string> GetTargets() const;
		size_t Count(ImportState state) const;
	};

	/** The ID of a file that is already in this project, or an empty text. */
	std::string GetProjectPath(const std::string& path);

	/** Finds everything that belongs to the files. Copies nothing. Can run in any thread. @param isStopped Then the result has no meaning */
	ImportPlan PlanImport(const ImportRequest& request, const std::atomic<bool>& isStopped);
}
```

- **`ImportState`** is a fact: what is at the place where the file wants to go?
- **`ImportChoice`** is a decision: what do you want to do about it?
- **`IsDropped`** is only true for files that you have dropped yourself. Later, the browser selects these files, and the viewport places them.

**Create `Editor/src/Core/FileImport.cpp`:**

```cpp
// Editor/src/Core/FileImport.cpp

#include "FileImport.h"
#include "FileChanges.h"

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iterator>
#include <map>

namespace fs = std::filesystem;

namespace Editor
{
	using VizEngine::Paths;

	static constexpr size_t MostFiles = 20000;

	static std::string GetName(const std::string& path) { return path.substr(path.rfind('/') + 1); }

	static std::string ToLower(std::string text)
	{
		std::transform(text.begin(), text.end(), text.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
		return text;
	}

	static bool IsThere(const std::string& path)
	{
		std::error_code error;
		return fs::exists(fs::symlink_status(Paths::Resolve(path), error));
	}

	static std::string ReadText(const fs::path& file)
	{
		std::ifstream stream(file, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}

	std::string GetProjectPath(const std::string& path)
	{
		std::error_code error;
		const fs::path file = fs::weakly_canonical(Paths::Resolve(path), error);
		const fs::path way = file.lexically_relative(fs::weakly_canonical(Paths::Resolve("assets"), error));
		return way.empty() || *way.begin() == ".." ? "" : Paths::Clean("assets/" + Paths::ToUtf8(way));
	}

```

`GetProjectPath()` finds files that are in our project already. If you drop one of them, there is nothing to copy.

**Continue `Editor/src/Core/FileImport.cpp`:**

```cpp
	// ----- What belongs to it, and where it goes -----

	// Another system may allow more than ours
	static std::string GetGoodName(std::string name)
	{
		for (char& letter : name)
			if (static_cast<unsigned char>(letter) < 32 || std::string("\\:*?\"<>|").find(letter) != std::string::npos) letter = '_';
		while (!name.empty() && (name.front() == '.' || name.front() == ' ')) name.erase(0, 1);
		while (!name.empty() && (name.back() == '.' || name.back() == ' ')) name.pop_back();
		// "WOOD.JPG" is a texture too
		const std::string ending = name.substr(std::min(name.rfind('.'), name.size()));
		if (GetAssetKind(name) == AssetKind::Other && GetAssetKind(ToLower(ending)) != AssetKind::Other)
			name.replace(name.size() - ending.size(), ending.size(), ToLower(ending));
		if (name.size() > 100) name = name.substr(0, 100 - std::min<size_t>(ending.size(), 20)) + ending.substr(0, 20);
		return CheckFileName(name).empty() ? name : "_" + name;
	}

	static std::string GetGoodPath(const std::string& path)
	{
		std::string good;
		for (size_t begin = 0, end = 0; end != std::string::npos; begin = end + 1)
		{
			end = path.find('/', begin);
			good += (good.empty() ? "" : "/") + GetGoodName(path.substr(begin, end - begin));
		}
		return good;
	}

	// The nearest folder above it with this name. So the names inside of its files are right again
	static std::string FindRoot(const std::string& path)
	{
		const size_t place = path.rfind("/assets/");
		return place != std::string::npos ? path.substr(0, place + 7) : "";
	}

	namespace
	{
		class ImportSearch
		{
		public:
			ImportSearch(const ImportRequest& request, const std::atomic<bool>& isStopped) : m_Request(request), m_IsStopped(isStopped) {}

			void AddFile(const std::string& path)
			{
				const AssetKind kind = GetAssetKind(GetGoodName(GetName(path)));
				const std::string root = FindRoot(path);
				const bool namesAssets = kind == AssetKind::Scene || kind == AssetKind::Prefab || kind == AssetKind::Material;
				std::string to = m_Request.Folder + "/" + GetName(path);
				if (namesAssets && !root.empty())
					to = "assets" + path.substr(root.size());  // As in the other project
				else if (kind == AssetKind::Model && m_Request.OwnFolder && !m_Files.GetUses(path).empty())
				{
					// Unless its own folder is the chosen one, from the last import
					const std::string own = "/" + GetName(path).substr(0, GetName(path).rfind('.'));
					to = m_Request.Folder + (m_Request.Folder.ends_with(own) ? "" : own) + "/" + GetName(path);
				}
				Files[Add(path, to, root)].IsDropped = true;
				Follow();
			}

			void AddFolder(const std::string& path)
			{
				std::error_code error;
				std::vector<std::string> files;
				for (fs::recursive_directory_iterator i(Paths::Resolve(path), fs::directory_options::skip_permission_denied, error), end; !error && i != end; i.increment(error))
				{
					std::error_code unknown;
					if (IsOver()) return;
					if (!i->is_regular_file(unknown)) continue;
					files.push_back(Paths::Clean(Paths::ToUtf8(i->path())));
					if (files.size() > MostFiles) break;
				}
				std::sort(files.begin(), files.end());  // Each system has an order of its own
				for (const std::string& file : files) Add(file, m_Request.Folder + file.substr(GetFolder(path).size()), FindRoot(file));
				Follow();
			}

			std::vector<ImportFile> Files;

		private:
			bool IsOver() const { return m_IsStopped || Files.size() > MostFiles; }

			size_t Add(const std::string& from, const std::string& to, const std::string& root)
			{
				const auto [known, isNew] = m_Known.try_emplace(from, Files.size());
				if (!isNew) return known->second;

				ImportFile file{ from, GetGoodPath(to), root };
				file.IsRenamed = file.To != to;
				std::error_code error;
				const fs::path source = Paths::Resolve(from);
				if (!fs::is_regular_file(source, error)) file.State = ImportState::Missing;
				else file.Size = fs::file_size(source, error);

				// Two files cannot go to the same place. For Windows, "A" and "a" are the same
				const std::string wanted = file.To;
				const size_t end = wanted.size() - (GetName(wanted).find('.') != std::string::npos ? wanted.size() - wanted.rfind('.') : 0);
				for (int i = 2; m_Taken.contains(ToLower(file.To)) || fs::is_directory(Paths::Resolve(file.To), error); i++)
				{
					file.To = wanted.substr(0, end) + "_" + std::to_string(i) + wanted.substr(end);
					file.IsRenamed = true;
				}
				m_Taken.insert(ToLower(file.To));
				Files.push_back(std::move(file));
				return Files.size() - 1;
			}

			// The list grows while we go through it, as in AssetFiles::Look()
			void Follow()
			{
				for (; m_Next < Files.size() && !IsOver(); m_Next++)
				{
					const ImportFile file = Files[m_Next];
					if (file.State == ImportState::Missing) continue;
					for (const std::string& use : m_Files.GetUses(file.From))
					{
						if (use.starts_with("resources/")) continue;
						std::string from = use, to = use;
						if (use.starts_with("assets/"))
						{
							// Without its project, we can only look if this one has it
							if (file.Root.empty() && IsThere(use)) continue;
							if (!file.Root.empty()) from = file.Root + use.substr(6);
						}
						else if (const std::string folder = GetFolder(file.From) + "/"; use.starts_with(folder))
							to = GetFolder(file.To) + "/" + use.substr(folder.size());
						else
							to = GetFolder(file.To) + "/" + GetName(use);  // Not above the folder of the model
						Files[Add(from, to, file.Root)].IsNeeded = true;
					}
				}
			}

			const ImportRequest& m_Request;
			const std::atomic<bool>& m_IsStopped;
			AssetFiles m_Files;
			std::map<std::string, size_t> m_Known;  // By where it is now
			std::set<std::string> m_Taken;
			size_t m_Next = 0;
		};
	}

```

`ImportSearch` is the heart of this chapter. `Files` is a list and a queue at the same time. `Follow()` walks through it, and each file adds what it needs at the end. When it arrives there, everything is complete. **Chapter 72c** has used this pattern to find out if a picture is old.

`AssetFiles` did not have to change at all. `Paths::Clean()` and `Paths::Resolve()` also take complete paths, so it can read files outside of the project.

Let us look at the places:

- **A model with several files gets a folder of its own**, with the name of the model. So the `textures` of two models never meet.
- **A texture above the model**, such as `../metal.jpg`, goes next to the model. If we kept the two dots, it would leave the folder.
- **Bad names become good ones.** Linux allows a file with the name `a:b?.png`, and Windows does not. `wood.JPG` becomes `wood.jpg`, because `GetAssetKind()` only knows small letters.
- **Two files for one place.** The second one gets a number. `Wall.png` and `wall.png` count as the same name, because they are the same file on Windows.
- **More than 20,000 files** are probably a mistake. Somebody has dropped the whole home folder.

**Continue `Editor/src/Core/FileImport.cpp`:**

```cpp
	// The names inside of a file have to lead to the new places
	class NewTexts
	{
	public:
		explicit NewTexts(const ImportPlan& plan)
		{
			const std::vector<std::string> targets = plan.GetTargets();
			for (size_t i = 0; i < targets.size(); i++)
			{
				const ImportFile& file = plan.Files[i];
				m_InModels[file.From] = targets[i];
				if (!file.Root.empty() && file.From.starts_with(file.Root + "/")) m_InProjects[file.Root]["assets" + file.From.substr(file.Root.size())] = targets[i];
			}
		}

		std::string Get(const ImportFile& file)
		{
			const std::string text = ReadText(Paths::Resolve(file.From));
			return GetAssetKind(file.To) == AssetKind::Model ? ReplaceNamesInModel(text, file.From, m_InModels, true) : ReplaceNames(text, m_InProjects[file.Root]);
		}

	private:
		NewNames m_InModels;                          // Complete paths
		std::map<std::string, NewNames> m_InProjects; // For each project that files come from
	};

	static bool HasSameContents(const fs::path& a, const fs::path& b)
	{
		std::error_code error;
		if (fs::file_size(a, error) != fs::file_size(b, error) || error) return false;
		std::ifstream first(a, std::ios::binary), second(b, std::ios::binary);
		std::vector<char> one(1 << 16), two(1 << 16);
		while (first && second)
		{
			first.read(one.data(), static_cast<std::streamsize>(one.size()));
			second.read(two.data(), static_cast<std::streamsize>(two.size()));
			if (first.gcount() != second.gcount() || !std::equal(one.begin(), one.begin() + first.gcount(), two.begin())) return false;
		}
		return first.eof() && second.eof();
	}

	std::vector<std::string> ImportPlan::GetTargets() const
	{
		std::vector<std::string> targets;
		std::set<std::string> taken;
		for (const ImportFile& file : Files) taken.insert(ToLower(file.To));
		for (const ImportFile& file : Files)
		{
			std::string target = file.To;
			if (file.State == ImportState::Other && file.Choice == ImportChoice::KeepBoth)
			{
				const size_t end = std::min(target.rfind('.'), target.size());
				for (int i = 2; taken.contains(ToLower(target)) || IsThere(target); i++)
					target = file.To.substr(0, end) + "_" + std::to_string(i) + file.To.substr(end);
				taken.insert(ToLower(target));
			}
			targets.push_back(target);
		}
		return targets;
	}

	size_t ImportPlan::Count(ImportState state) const
	{
		return static_cast<size_t>(std::count_if(Files.begin(), Files.end(), [&](const ImportFile& file) { return file.State == state; }));
	}

	ImportPlan PlanImport(const ImportRequest& request, const std::atomic<bool>& isStopped)
	{
		ImportSearch search(request, isStopped);
		std::vector<std::string> others;
		std::error_code error;
		// Files that need others come first. A texture that the user has dropped together with its model belongs to the model
		for (const std::string& each : request.Paths)
		{
			const std::string path = Paths::Clean(each);
			if (path.empty()) continue;
			if (fs::is_directory(Paths::Resolve(path), error)) search.AddFolder(path);
			else if (HasNames(path)) search.AddFile(path);
			else others.push_back(path);
		}
		for (const std::string& path : others) search.AddFile(path);

		ImportPlan plan;
		if (search.Files.size() > MostFiles)
		{
			plan.Fault = "These are more than " + std::to_string(MostFiles) + " files. Import a smaller folder";
			return plan;
		}
		plan.Files = std::move(search.Files);
		NewTexts texts(plan);
		for (ImportFile& file : plan.Files)
		{
			if (isStopped) return plan;
			if (file.State != ImportState::Missing && IsThere(file.To))
			{
				const fs::path target = Paths::Resolve(file.To);
				const bool isSame = HasNames(file.From) ? texts.Get(file) == ReadText(target) : HasSameContents(Paths::Resolve(file.From), target);
				file.State = isSame ? ImportState::Same : ImportState::Other;
				file.IsUnsaved = !isSame && request.Unsaved.contains(file.To);
			}
			const bool isUseful = file.IsNeeded || GetAssetKind(file.To) != AssetKind::Other;
			if (file.State == ImportState::Missing || file.State == ImportState::Same || !isUseful) file.Choice = ImportChoice::Skip;
		}
		return plan;
	}
}
```

### The names inside

If `../metal.JPG` goes next to the model as `metal.jpg`, the model has to know. We have written the function for this in **Chapter 72d**: `ReplaceNamesInModel()` takes the old and the new path of each file. This time, the old path is outside of the project, and the new one is inside.

Scenes, prefabs and materials need `ReplaceNames()`. Their old names begin with `assets/`, and mean something else in each project. So `m_InProjects` has one list of names for each of them.

`NewTexts` asks for `GetTargets()`, and not for `To`. If you choose "Keep Both" for a texture, the new one becomes `wood_2.png`, and the new model finds it under this name. The old model keeps its old texture.

### Is it the same file?

You import a chair today, and next week the same chair with one new texture. The model and the other textures have not changed, and nobody wants to answer a question about them.

For a picture, we compare the bytes. For a model, this would be wrong: the copy in our project has other names inside. So we make the new text first, and compare it with the text in the project.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/FieldEditing.h
     src/Core/FileChanges.cpp
     src/Core/FileChanges.h
+    src/Core/FileImport.cpp
+    src/Core/FileImport.h
     src/Core/GameScreen.cpp
     src/Core/GameScreen.h
     src/Core/Gizmo.cpp
```

---

## Step 3: Copying in a Thread

**Update `Editor/src/Core/FileImport.h`:**

```diff
 // Editor/src/Core/FileImport.h
-// Chapter 72e: Importing Files — what belongs to a file from outside, and where each part goes.
+// Chapter 72e: Importing Files — what belongs to a file from outside, where each part goes, and copying all of it.

 #pragma once

...
 #include <atomic>
 #include <cstdint>
 #include <filesystem>
+#include <future>
 #include <set>
 #include <string>
 #include <vector>
...

 	/** Finds everything that belongs to the files. Copies nothing. Can run in any thread. @param isStopped Then the result has no meaning */
 	ImportPlan PlanImport(const ImportRequest& request, const std::atomic<bool>& isStopped);
+
+	/** Copies in a thread. Until Finish(), the project has no new file and no changed one. */
+	class ImportCopy
+	{
+	public:
+		~ImportCopy();
+
+		void Start(const ImportPlan& plan);
+		void Stop() { m_IsStopped = true; }  // It ends after the file that it is copying
+
+		bool IsRunning() const { return m_Result.valid(); }
+		bool IsReady() const;
+		float GetProgress() const { return m_Size > 0 ? static_cast<float>(m_Done) / static_cast<float>(m_Size) : 1.0f; }
+
+		/** Gives the new files their names. Those that they replace go into the trash. @return What went wrong, or an empty text */
+		std::string Finish();
+
+		/** After Finish(): what the user has dropped, also if it was in the project already. */
+		const std::vector<std::string>& GetDropped() const { return m_Dropped; }
+
+	private:
+		struct Copied
+		{
+			std::filesystem::path Temporary;
+			std::string Target;
+			bool IsDropped = false;
+		};
+		struct Result
+		{
+			std::string Fault;
+			std::vector<Copied> Files;
+			std::vector<std::filesystem::path> Folders;  // New ones. The deepest come last
+		};
+		Result Copy(const ImportPlan& plan);
+
+		std::vector<std::string> m_Dropped;
+		std::atomic<bool> m_IsStopped = false;
+		std::atomic<std::uintmax_t> m_Done = 0;
+		std::uintmax_t m_Size = 0;
+		std::future<Result> m_Result;
+	};
 }
```

**Update `Editor/src/Core/FileImport.cpp`:**

```diff

 #include "FileImport.h"
 #include "FileChanges.h"
+#include "Trash.h"

 #include <VizEngine/Core/Paths.h>

 #include <algorithm>
 #include <cctype>
+#include <chrono>
 #include <fstream>
 #include <iterator>
 #include <map>
...
 		}
 		return plan;
 	}
+
+	// ----- Copying -----
+
+	ImportCopy::~ImportCopy()
+	{
+		Stop();
+		if (IsRunning()) Finish();  // Takes away what is half done
+	}
+
+	void ImportCopy::Start(const ImportPlan& plan)
+	{
+		m_IsStopped = false;
+		m_Dropped.clear();
+		m_Done = m_Size = 0;
+		for (const ImportFile& file : plan.Files)
+		{
+			if (file.Choice != ImportChoice::Skip) m_Size += file.Size;
+			else if (file.IsDropped && file.State == ImportState::Same) m_Dropped.push_back(file.To);
+		}
+		m_Result = std::async(std::launch::async, [this, plan] { return Copy(plan); });
+	}
+
+	bool ImportCopy::IsReady() const
+	{
+		return m_Result.valid() && m_Result.wait_for(std::chrono::seconds(0)) == std::future_status::ready;
+	}
+
+	// Under other names, next to the places where they go
+	ImportCopy::Result ImportCopy::Copy(const ImportPlan& plan)
+	{
+		Result result;
+		const std::vector<std::string> targets = plan.GetTargets();
+		NewTexts texts(plan);
+		for (size_t i = 0; i < plan.Files.size(); i++)
+		{
+			const ImportFile& file = plan.Files[i];
+			if (file.Choice == ImportChoice::Skip) continue;
+			if (m_IsStopped) result.Fault = "Stopped";
+			if (!result.Fault.empty()) break;
+
+			const fs::path target = Paths::Resolve(targets[i]);
+			std::error_code error;
+			std::vector<fs::path> folders;
+			for (fs::path folder = target.parent_path(); folder.has_relative_path() && !fs::exists(folder, error); folder = folder.parent_path()) folders.push_back(folder);
+			for (auto folder = folders.rbegin(); folder != folders.rend(); ++folder)
+				if (fs::create_directory(*folder, error)) result.Folders.push_back(*folder);
+
+			fs::path temporary = target;
+			temporary += ".importing";
+			result.Files.push_back({ temporary, targets[i], file.IsDropped });
+			error.clear();
+			if (HasNames(file.From))
+			{
+				std::ofstream stream(temporary, std::ios::binary);
+				stream << texts.Get(file);
+				stream.close();
+				if (!stream) error = std::make_error_code(std::errc::io_error);
+			}
+			else
+			{
+				fs::copy_file(Paths::Resolve(file.From), temporary, fs::copy_options::overwrite_existing, error);
+				std::error_code ignored;
+				fs::permissions(temporary, fs::perms::owner_write, fs::perm_options::add, ignored);  // From a CD, it would be protected
+			}
+			if (error) result.Fault = GetName(file.From) + " cannot be copied: " + error.message();
+			m_Done += file.Size;
+		}
+		return result;
+	}
+
+	std::string ImportCopy::Finish()
+	{
+		Result result = m_Result.get();
+		std::error_code error;
+		std::string faults;
+		if (m_IsStopped || !result.Fault.empty())
+		{
+			// As if nothing had happened
+			for (const Copied& file : result.Files) fs::remove(file.Temporary, error);
+			for (auto folder = result.Folders.rbegin(); folder != result.Folders.rend(); ++folder) fs::remove(*folder, error);  // Only if it is empty
+			return m_IsStopped ? "" : result.Fault;
+		}
+		for (const Copied& file : result.Files)
+		{
+			const fs::path target = Paths::Resolve(file.Target);
+			error.clear();
+			if (IsThere(file.Target) && !MoveToTrash(target)) error = std::make_error_code(std::errc::permission_denied);
+			if (!error) fs::rename(file.Temporary, target, error);
+			if (!error)
+			{
+				if (file.IsDropped) m_Dropped.push_back(file.Target);
+				continue;
+			}
+			std::error_code ignored;
+			fs::remove(file.Temporary, ignored);
+			faults += (faults.empty() ? "These files could not be replaced:\n" : "\n") + file.Target;
+		}
+		return faults;
+	}
 }
```

- **`Copy()`** runs in the thread. It writes `wood.png.importing`, next to the place of `wood.png`. The ending is unknown to the editor, so the browser shows it as an unknown file at most.
- **Why next to it?** Renaming a file inside one folder only changes an entry in a list. From another drive, it would be a second copy.
- **`Finish()`** runs in the main thread, after `Copy()`. The old files go into the trash of **Chapter 72d**, and the new ones get their names. Nobody can see half of an import, not even the hot reload of **Chapter 57**.
- **`Stop()`** only sets a flag. The thread looks at it before each file. `Finish()` then deletes the copies, and also the folders that were made for them. `fs::remove()` does not delete a folder with something in it, so nothing else can get lost.
- **The loop over the parents** has a second condition. If a USB stick with the project is gone, `E:/` does not exist, and the parent of `E:/` is `E:/`. Without `has_relative_path()`, this loop would never end.

### Tests

**Create `Tests/src/FileImportTests.cpp`:**

```cpp
// Tests/src/FileImportTests.cpp
// Chapter 72e: Importing Files — what belongs to a file, files with the same name, other projects, and copying.

#include <doctest.h>

#include <Core/FileImport.h>

#include <VizEngine/Core/Paths.h>

#include <algorithm>
#include <atomic>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;

using List = std::vector<std::string>;

struct FileImportFixture
{
	fs::path Folder = fs::temp_directory_path() / "VizPsycheFileImportTests";
	std::string Downloads = Paths::ToUtf8(Folder.generic_u8string()) + "/downloads";
	std::string Other = Paths::ToUtf8(Folder.generic_u8string()) + "/other/assets";
	std::atomic<bool> IsStopped = false;

	FileImportFixture()
	{
		fs::remove_all(Folder);
		for (const char* folder : { "assets/models", "resources/shaders", "downloads/chair/textures", "other/assets/walls" })
			fs::create_directories(Folder / folder);
		Write("Game.vizproject", R"({ "name": "VizPsyche Tests", "assets": "assets" })");
		Write("paths.json", R"({ "engine": "resources", "project": "Game.vizproject" })");
		REQUIRE(Paths::Init(Folder / "paths.json").empty());
		Write("downloads/chair/chair.gltf", R"({ "images": [ { "uri": "textures/my%20wood.png" }, { "uri": "../metal.JPG" }, { "uri": "gone.png" } ], "buffers": [ { "uri": "chair.bin" } ] })");
		Write("downloads/chair/chair.bin", "bin");
		Write("downloads/chair/textures/my wood.png", "wood");
		Write("downloads/metal.JPG", "metal");
		Write("downloads/chair/read me.txt", "text");
		Write("other/assets/house.prefab", R"({ "Surface": "assets/walls/brick.material", "Shader": "resources/shaders/a.shader" })");
		Write("other/assets/walls/brick.material", R"({ "baseColorTexture": "assets/walls/brick.png" })");
		Write("other/assets/walls/brick.png", "red");
#ifndef _WIN32
		setenv("XDG_DATA_HOME", (Folder / "home").c_str(), 1);  // Not the trash of whoever runs the tests
#endif
	}
	~FileImportFixture() { fs::remove_all(Folder); }

	void Write(const std::string& path, const std::string& text) const
	{
		fs::create_directories((Folder / path).parent_path());
		std::ofstream(Folder / path, std::ios::binary) << text;
	}
	std::string Read(const std::string& path) const
	{
		std::ifstream stream(Folder / path, std::ios::binary);
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	ImportPlan Plan(const List& paths, const std::string& folder = "assets/models", bool ownFolder = true) const { return PlanImport({ paths, folder, ownFolder, {} }, IsStopped); }

	static ImportFile& Find(ImportPlan& plan, const std::string& to)
	{
		const auto file = std::find_if(plan.Files.begin(), plan.Files.end(), [&](const ImportFile& each) { return each.To == to; });
		REQUIRE_MESSAGE(file != plan.Files.end(), to);
		return *file;
	}
	static std::string Copy(const ImportPlan& plan)
	{
		ImportCopy copy;
		copy.Start(plan);
		return copy.Finish();
	}
	List GetFiles() const
	{
		List files;
		for (const auto& entry : fs::recursive_directory_iterator(Folder / "assets"))
			if (entry.is_regular_file()) files.push_back(entry.path().lexically_relative(Folder).generic_string());
		std::sort(files.begin(), files.end());
		return files;
	}
};

TEST_CASE_FIXTURE(FileImportFixture, "A model brings its files along, into a folder of its own")
{
	ImportPlan plan = Plan({ Downloads + "/chair/chair.bin", Downloads + "/chair/chair.gltf" });
	CHECK(plan.Files.size() == 5);
	CHECK(Find(plan, "assets/models/chair/chair.gltf").IsDropped);
	CHECK(Find(plan, "assets/models/chair/gone.png").State == ImportState::Missing);
	REQUIRE(Copy(plan).empty());
	CHECK(GetFiles() == List{ "assets/models/chair/chair.bin", "assets/models/chair/chair.gltf", "assets/models/chair/metal.jpg", "assets/models/chair/textures/my wood.png" });
	// Only the name that has changed is written again
	CHECK(Read("assets/models/chair/chair.gltf") == R"({ "images": [ { "uri": "textures/my%20wood.png" }, { "uri": "metal.jpg" }, { "uri": "gone.png" } ], "buffers": [ { "uri": "chair.bin" } ] })");

	// The second time, there is nothing to do
	plan = Plan({ Downloads + "/chair/chair.gltf" });
	CHECK(plan.Count(ImportState::Same) == 4);
	CHECK(plan.Count(ImportState::Other) == 0);
	ImportCopy copy;
	copy.Start(plan);
	CHECK(copy.Finish().empty());
	CHECK(copy.GetDropped() == List{ "assets/models/chair/chair.gltf" });
	Find(plan = Plan({ Downloads + "/chair/chair.gltf" }, "assets/models", false), "assets/models/textures/my wood.png");
	Find(plan = Plan({ Downloads + "/chair/chair.gltf" }, "assets/models/chair"), "assets/models/chair/textures/my wood.png");
}

TEST_CASE_FIXTURE(FileImportFixture, "A .glb file brings its texture along too")
{
	const std::string text = R"({"images":[{"uri":"Textures/color map.png"}]}   )";  // 48 letters
	Write("downloads/box.glb", std::string("glTF\2\0\0\0\x44\0\0\0\x30\0\0\0JSON", 20) + text);
	Write("downloads/Textures/color map.png", "colors");
	REQUIRE(Copy(Plan({ Downloads + "/box.glb" })).empty());
	CHECK(GetFiles() == List{ "assets/models/box/Textures/color map.png", "assets/models/box/box.glb" });
	CHECK(Read("assets/models/box/box.glb") == Read("downloads/box.glb"));
}

TEST_CASE_FIXTURE(FileImportFixture, "A file with the same name is replaced, stays, or gets a neighbor")
{
	Write("assets/models/chair/textures/my wood.png", "old wood");
	Write("assets/models/chair/chair.bin", "bin");
	ImportPlan plan = Plan({ Downloads + "/chair/chair.gltf" });
	CHECK(Find(plan, "assets/models/chair/chair.bin").State == ImportState::Same);
	ImportFile& wood = Find(plan, "assets/models/chair/textures/my wood.png");
	CHECK(wood.State == ImportState::Other);

	SUBCASE("Skip")
	{
		wood.Choice = ImportChoice::Skip;
		REQUIRE(Copy(plan).empty());
		CHECK(Read("assets/models/chair/textures/my wood.png") == "old wood");
	}
	SUBCASE("Keep both, and the model finds the new one")
	{
		wood.Choice = ImportChoice::KeepBoth;
		REQUIRE(Copy(plan).empty());
		CHECK(Read("assets/models/chair/textures/my wood.png") == "old wood");
		CHECK(Read("assets/models/chair/textures/my wood_2.png") == "wood");
		CHECK(Read("assets/models/chair/chair.gltf").find("textures/my%20wood_2.png") != std::string::npos);
	}
#ifndef _WIN32  // There, it would really go into the trash
	SUBCASE("Replace, and the old one is in the trash")
	{
		REQUIRE(Copy(plan).empty());
		CHECK(Read("assets/models/chair/textures/my wood.png") == "wood");
		CHECK(Read("home/Trash/files/my wood.png") == "old wood");
	}
#endif
}

TEST_CASE_FIXTURE(FileImportFixture, "A prefab of another project brings everything along, to the same places")
{
	ImportPlan plan = Plan({ Other + "/house.prefab" });
	REQUIRE(plan.Files.size() == 3);
	REQUIRE(Copy(plan).empty());
	CHECK(GetFiles() == List{ "assets/house.prefab", "assets/walls/brick.material", "assets/walls/brick.png" });

	// This project has another brick
	Write("assets/walls/brick.png", "blue");
	plan = Plan({ Other + "/house.prefab" });
	CHECK(plan.Count(ImportState::Same) == 2);
	Find(plan, "assets/walls/brick.png").Choice = ImportChoice::KeepBoth;
	Find(plan, "assets/walls/brick.material").Choice = ImportChoice::Import;
	ImportCopy copy;
	copy.Start(plan);
#ifndef _WIN32
	REQUIRE(copy.Finish().empty());
	CHECK(Read("assets/walls/brick.material") == R"({ "baseColorTexture": "assets/walls/brick_2.png" })");
	CHECK(Read("assets/walls/brick.png") == "blue");
#else
	copy.Stop();
#endif
}

TEST_CASE_FIXTURE(FileImportFixture, "A prefab without its project says what is missing")
{
	Write("downloads/house.prefab", Read("other/assets/house.prefab"));
	ImportPlan plan = Plan({ Downloads + "/house.prefab" });
	CHECK(plan.Files.size() == 2);
	CHECK(Find(plan, "assets/walls/brick.material").State == ImportState::Missing);
	Write("assets/walls/brick.material", "{}");
	CHECK(Plan({ Downloads + "/house.prefab" }).Files.size() == 1);
}

TEST_CASE_FIXTURE(FileImportFixture, "A folder keeps its order, and only what the engine knows is chosen")
{
	ImportPlan plan = Plan({ Downloads });
	CHECK(plan.Files.size() == 6);
	CHECK(Find(plan, "assets/models/downloads/chair/read me.txt").Choice == ImportChoice::Skip);
	CHECK(Find(plan, "assets/models/downloads/chair/chair.bin").Choice == ImportChoice::Import);
	REQUIRE(Copy(plan).empty());
	CHECK(Read("assets/models/downloads/chair/chair.gltf").find("../metal.jpg") != std::string::npos);
}

TEST_CASE_FIXTURE(FileImportFixture, "Two files with the same name find different places, and bad names become good ones")
{
	Write("downloads/a/wall.png", "a");
	Write("downloads/b/Wall.png", "b");
	Write("downloads/.hidden.png", "c");
	const ImportPlan plan = Plan({ Downloads + "/a/wall.png", Downloads + "/b/Wall.png", Downloads + "/.hidden.png" }, "assets");
	REQUIRE(plan.Files.size() == 3);
	CHECK(plan.Files[0].To == "assets/wall.png");
	CHECK(plan.Files[1].To == "assets/Wall_2.png");
	CHECK(plan.Files[2].To == "assets/hidden.png");
	CHECK(plan.Files[2].IsRenamed);
}

TEST_CASE_FIXTURE(FileImportFixture, "A stopped or broken import leaves nothing behind")
{
	ImportPlan plan = Plan({ Downloads + "/chair/chair.gltf" });
	{
		ImportCopy copy;
		copy.Start(plan);
		copy.Stop();
	}
	CHECK(GetFiles().empty());
	CHECK_FALSE(fs::exists(Folder / "assets/models/chair"));

	fs::remove(Folder / "downloads/chair/textures/my wood.png");  // After the plan
	CHECK(Copy(plan).starts_with("my wood.png cannot be copied"));
	CHECK(GetFiles().empty());
	CHECK_FALSE(fs::exists(Folder / "assets/models/chair"));
}

TEST_CASE_FIXTURE(FileImportFixture, "A file of this project is known")
{
	Write("assets/models/a.glb", "");
	CHECK(GetProjectPath(Paths::ToUtf8(Folder / "assets/models/a.glb")) == "assets/models/a.glb");
	CHECK(GetProjectPath(Downloads + "/metal.JPG").empty());
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/PreviewTests.cpp
     src/ThumbnailTests.cpp
     src/FileChangeTests.cpp
+    src/FileImportTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

The test "A stopped or broken import leaves nothing behind" is the most useful one. A mistake there is invisible: you would only find strange files in your project some weeks later.

---

## Step 4: The Open Scene Shows It

A replaced texture of a material appears in the open scene without any work. `Assets` watches these files since **Chapter 57**. But that chapter also said: models are not reloaded. A new export can have other meshes in another order, and the entities come from the old ones.

Since **Chapter 72d**, we have an answer. `Assets::Rename()` can forget a file, and the scene is loaded again from its text. So a changed model is a file that keeps its name and has other contents:

**Update `Editor/src/SceneFiles.h`:**

```diff
 		std::string ChangeFiles(const NewNames& names, bool isMove);
 		/** Into the trash. @param others Who takes their place, if somebody does */
 		std::string DeleteFiles(const std::vector<std::string>& paths, const NewNames& others);
+		/** These files have new contents. What the engine does not notice itself is loaded again (Chapter 72e). */
+		void TakeContents(const std::vector<std::string>& paths);
 		std::map<std::string, std::string> GetUnsaved() const { return m_Document.GetUnsaved(); }

 	private:
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff
 			return std::any_of(gone.begin(), gone.end(), [&](const std::string& path) { return file == path || file.starts_with(path + "/"); });
 		});
 		return fault;
+	}
+
+	void SceneFiles::TakeContents(const std::vector<std::string>& paths)
+	{
+		if (m_IsPlaying || m_History.IsRestoring()) return;
+		Look(std::exchange(m_HasAction, false));
+
+		// Textures, materials and prefabs are watched (Chapter 57). Models with their textures and skies are not
+		AssetFiles files;
+		Follow({}, [&](const std::string& file)
+		{
+			const AssetKind kind = GetAssetKind(file);
+			const auto isNew = [&](const std::string& path) { return std::find(paths.begin(), paths.end(), path) != paths.end(); };
+			if (kind != AssetKind::Model) return kind == AssetKind::Sky && isNew(file);
+			const std::vector<std::string>& uses = files.GetUses(file);
+			return isNew(file) || std::any_of(uses.begin(), uses.end(), isNew);
+		});
 	}

 	// The files are ready. Now what we have in memory
```

A model also counts as changed if one of its textures was replaced, because the model has loaded them itself.

The scene comes back with its unsaved work, its history and its selection, as after a rename. If a mesh does not exist any more in the new model, you see a pink cube in its place, and the console names it.

---

## Step 5: The Window

The files fall on the window, but on which folder? The browser finds out while it draws. `TakeFiles()` is called for each folder already:

**Update `Editor/src/Panels/AssetPanel.h`:**

```diff
 		const ProjectFiles& GetFiles() const { return m_Watch.Get(); }
 		void OnNewUses() { m_IsListOld |= m_Filter != Filter::All; }

+		/** For files of another program: the one below the mouse, or the open one (Chapter 72e). */
+		const std::string& GetDropFolder() const { return m_Pointed.empty() ? m_Places.GetFolder() : m_Pointed; }
+
 		void DescribeOptions(VizEngine::FieldFile& file);

 	private:
...
 		std::string m_Renamed;       // Its name is a text field
 		std::string m_NewName;       // Without the ending, which says what the file is
 		bool m_IsRenamingNew = false;
+		std::string m_Pointed;       // The folder below the mouse (Chapter 72e)

 		std::function<void()> m_Next;  // After the list, because it can change it
 	};
```

**Update `Editor/src/Panels/AssetPanel.cpp`:**

```diff
 	void AssetPanel::Draw(bool& isOpen, bool canAdd, const Theme& theme)
 	{
 		m_IsVisible = isOpen && ImGui::Begin(Name, &isOpen);
+		m_Pointed.clear();
 		// A menu takes the focus, but its commands are still for this panel (Chapter 72d)
 		const ImGuiWindow* focused = ImGui::GetCurrentContext()->NavWindow;
 		if (m_IsVisible && ImGui::IsWindowFocused(ImGuiFocusedFlags_ChildWindows))
...
 	// The last item is a folder, and files can be dropped on it
 	void AssetPanel::TakeFiles(const std::string& folder)
 	{
+		if (ImGui::IsItemHovered()) m_Pointed = folder;  // Chapter 72e
 		std::vector<std::string> paths = GetDraggedAssets();
 		std::erase_if(paths, [&](const std::string& path) { return GetFile(path) != path || path == folder || GetFolder(path) == folder || !path.starts_with("assets/"); });
 		if (paths.empty() || !ImGui::BeginDragDropTarget()) return;
```

**Create `Editor/src/ImportWindow.h`:**

```cpp
// Editor/src/ImportWindow.h
// Chapter 72e: Importing Files — from the drop on the window to the new files: the question, the progress, and what comes after it.

#pragma once

#include "Core/FileImport.h"
#include "Core/Theme.h"
#include "Panels/AssetPanel.h"
#include "Panels/Picker.h"
#include "SceneFiles.h"

#include <atomic>
#include <future>
#include <map>
#include <string>
#include <vector>

namespace Editor
{
	struct ImportOptions
	{
		bool Ask = true;        // Also if nothing is in the way
		bool OwnFolder = true;  // For a model of several files
	};

	class ImportWindow
	{
	public:
		ImportOptions Options;

		ImportWindow(SceneFiles& scenes, AssetPanel& assets) : m_Scenes(scenes), m_Assets(assets) {}
		~ImportWindow() { m_IsStopped = true; }

		/** From another program. The import begins with the next frames. */
		void OnDrop(const std::vector<std::string>& paths);

		/** Call it in each frame, after the panels. */
		void Draw(bool canChange, const Theme& theme);

		/** Then the editor must not slow down. */
		bool IsBusy() const { return m_Phase != Phase::None; }

		void DescribeOptions(VizEngine::FieldFile& file);

	private:
		enum class Phase { None, Dropped, Searching, Asking, Copying };

		void FindPlace();
		void Search();
		void TakePlan();
		void Copy();
		void End();
		void DrawQuestion(const Theme& theme);
		void DrawFiles(const Theme& theme);
		void DrawProgress();

		SceneFiles& m_Scenes;
		AssetPanel& m_Assets;

		Phase m_Phase = Phase::None;
		double m_Since = 0.0;
		ImportRequest m_Request;
		ImportPlan m_Plan;
		std::vector<std::string> m_Targets;
		std::map<std::string, ImportChoice> m_Choices;  // Of the user, by the source. They stay if the folder changes
		bool m_WantsWindow = false;
		Picker m_Picker;

		ImportCopy m_Copy;
		std::atomic<bool> m_IsStopped = false;
		std::future<ImportPlan> m_Search;  // Its destructor waits for the thread, so it comes last
	};
}
```

An import goes through phases, and the window is only a part of them. If nothing is wrong and you do not want to be asked, no window appears at all.

**Create `Editor/src/ImportWindow.cpp`:**

```cpp
// Editor/src/ImportWindow.cpp

#include "ImportWindow.h"
#include "Panels/AssetDrag.h"

#include <VizEngine/Core/Paths.h>
#include <VizEngine/Log.h>

#include <imgui.h>
#include <imgui_internal.h>  // GetTopMostPopupModal
#include <spdlog/fmt/fmt.h>

#include <algorithm>
#include <chrono>
#include <utility>

namespace Editor
{
	using VizEngine::Paths;

	static std::string GetName(const std::string& path) { return path.substr(path.rfind('/') + 1); }

	static std::string FormatSize(std::uintmax_t size)
	{
		const double kilobytes = static_cast<double>(size) / 1024.0;
		return kilobytes < 1024.0 ? fmt::format("{:.0f} KB", std::max(kilobytes, 1.0)) : fmt::format("{:.1f} MB", kilobytes / 1024.0);
	}

	static ImVec4 ToColor(const glm::vec3& color) { return ImVec4(color.r, color.g, color.b, 1.0f); }

	// ----- From the drop to the list -----

	void ImportWindow::OnDrop(const std::vector<std::string>& paths)
	{
		if (m_Phase != Phase::None)
		{
			VP_WARN("Another import is not finished yet. Drop the files again after it");
			return;
		}
		m_Request = {};
		m_Request.Paths = paths;
		m_Choices.clear();
		m_Phase = Phase::Dropped;
		m_Since = ImGui::GetTime();
	}

	// The folder below the mouse, or the open one
	void ImportWindow::FindPlace()
	{
		m_Request.Folder = m_Assets.GetDropFolder();

		// Files of this project have their place already
		std::string own;
		std::erase_if(m_Request.Paths, [&](const std::string& path)
		{
			const std::string id = GetProjectPath(path);
			if (!id.empty()) own = id;
			return !id.empty();
		});
		if (!m_Request.Paths.empty())
			Search();
		else
		{
			m_Phase = Phase::None;
			m_Assets.Show(own);
		}
	}

	void ImportWindow::Search()
	{
		m_Phase = Phase::Searching;
		m_Since = ImGui::GetTime();
		m_IsStopped = false;
		m_Request.OwnFolder = Options.OwnFolder;
		m_Request.Unsaved.clear();
		for (const auto& [path, text] : m_Scenes.GetUnsaved()) m_Request.Unsaved.insert(path);
		m_Search = std::async(std::launch::async, [this, request = m_Request] { return PlanImport(request, m_IsStopped); });
	}

	void ImportWindow::TakePlan()
	{
		m_Plan = m_Search.get();
		const std::string fault = m_IsStopped ? "" : !m_Plan.Fault.empty() ? m_Plan.Fault + "." : m_Plan.Files.empty() ? "There is no file in it." : "";
		if (m_IsStopped || !fault.empty())
		{
			m_Phase = Phase::None;
			if (!fault.empty()) m_Scenes.ShowMessage(fault);
			return;
		}
		const auto isKind = [](const ImportFile& file) { return GetAssetKind(file.To) != AssetKind::Other; };
		if (std::none_of(m_Plan.Files.begin(), m_Plan.Files.end(), isKind))
		{
			m_Phase = Phase::None;
			m_Scenes.ShowMessage("The engine cannot read " + (m_Plan.Files.size() == 1 ? GetName(m_Plan.Files.front().From) : "any of these files")
				+ ".\nIt knows models as .glb and .gltf, images as .png, .jpg, .tga and .bmp, and skies as .hdr.\nBlender and other programs can export models as glTF.");
			return;
		}
		for (ImportFile& file : m_Plan.Files)
			if (const auto choice = m_Choices.find(file.From); choice != m_Choices.end() && file.State != ImportState::Missing && file.State != ImportState::Same)
				file.Choice = choice->second;

		const bool isKnown = m_Plan.Count(ImportState::Same) + m_Plan.Count(ImportState::Missing) == m_Plan.Files.size();
		const bool hasDropped = std::any_of(m_Plan.Files.begin(), m_Plan.Files.end(), [](const ImportFile& file) { return file.IsDropped && file.State == ImportState::Same; });
		if (isKnown && hasDropped)
		{
			Copy();  // Nothing, but the browser shows it
			return;
		}
		const bool isEasy = m_Plan.Count(ImportState::Missing) == 0 && m_Plan.Count(ImportState::Other) == 0
			&& std::all_of(m_Plan.Files.begin(), m_Plan.Files.end(), [&](const ImportFile& file) { return isKind(file) || file.IsNeeded; });
		if (!Options.Ask && isEasy && !m_WantsWindow)
			Copy();
		else
		{
			m_Phase = Phase::Asking;
			m_WantsWindow = true;
		}
	}

```

`OnDrop()` does almost nothing. It remembers the files, and `Draw()` continues 0.15 seconds later. There is a reason for the pause. While you drag a file over the window, the mouse belongs to the other program. On Windows and X11, GLFW reports the position with the drop. On Wayland, the window hears nothing about the mouse during the drag. It learns the position only when the drag is over and the mouse enters the window again. This comes shortly after the drop.

`TakePlan()` decides what happens with the list. Three cases do not need the window:

- **The engine cannot read any of these files**, such as an `.fbx` file. The message says what you can do.
- **Everything is there already.** The browser shows it.
- **Nothing is in the way**, and you have switched the question off.

**Continue `Editor/src/ImportWindow.cpp`:**

```cpp
	// ----- After the question -----

	void ImportWindow::Copy()
	{
		m_Phase = Phase::Copying;
		m_Since = ImGui::GetTime();
		m_Targets = m_Plan.GetTargets();  // Later, a free name is taken
		m_Copy.Start(m_Plan);
	}

	void ImportWindow::End()
	{
		m_Phase = Phase::None;
		const std::string fault = m_Copy.Finish();
		if (!m_IsStopped) m_Scenes.TakeContents(m_Targets);
		m_Assets.Refresh();
		if (!fault.empty()) m_Scenes.ShowMessage(fault);
		if (m_IsStopped || m_Copy.GetDropped().empty()) return;
		m_Assets.Show(m_Copy.GetDropped().front());
	}

	// ----- What the user sees -----

	void ImportWindow::Draw(bool canChange, const Theme& theme)
	{
		if (m_Phase == Phase::Dropped && !canChange)
		{
			m_Phase = Phase::None;
			m_Scenes.ShowMessage("Files cannot be imported while the game plays.");
		}
		// On Wayland, the window only hears after the drop where the mouse is. Another question comes first
		if (m_Phase == Phase::Dropped && ImGui::GetTime() - m_Since > 0.15 && !ImGui::GetTopMostPopupModal())
			FindPlace();
		if (m_Phase == Phase::Searching && m_Search.wait_for(std::chrono::seconds(0)) == std::future_status::ready)
			TakePlan();
		if (m_Phase == Phase::Copying && m_Copy.IsReady())
			End();

		// What takes long gets a window too
		if ((m_Phase == Phase::Searching || m_Phase == Phase::Copying) && ImGui::GetTime() - m_Since > 0.3) m_WantsWindow = true;
		static constexpr const char* title = "Import Files";
		if (m_Phase == Phase::None) m_WantsWindow = false;
		if (m_WantsWindow && !ImGui::IsPopupOpen(title)) ImGui::OpenPopup(title);
		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
		ImGui::SetNextWindowSize(ImVec2(52.0f * ImGui::GetFontSize(), 0.0f));
		if (!ImGui::BeginPopupModal(title, nullptr, ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoSavedSettings)) return;
		if (m_Phase == Phase::None)
			ImGui::CloseCurrentPopup();
		else if (m_Phase == Phase::Copying || (m_Phase == Phase::Searching && m_Plan.Files.empty()))
			DrawProgress();
		else
			DrawQuestion(theme);
		ImGui::EndPopup();
	}

	void ImportWindow::DrawProgress()
	{
		const bool isCopying = m_Phase == Phase::Copying;
		ImGui::TextUnformatted(isCopying ? "Copying..." : "Looking for the files...");
		ImGui::ProgressBar(isCopying ? m_Copy.GetProgress() : -static_cast<float>(ImGui::GetTime()), ImVec2(-1.0f, 0.0f), isCopying ? nullptr : "");
		if (ImGui::Button("Cancel") || ImGui::IsKeyPressed(ImGuiKey_Escape, false))
		{
			m_IsStopped = true;
			m_Copy.Stop();
		}
	}

```

Look at the order in `End()`. `TakeContents()` comes before `Refresh()`, because the browser makes new pictures after a refresh. If the old model was still loaded, we would get a new picture of the old model.

A search or a copy that ends within 0.3 seconds shows no progress. A window that flashes up for a moment only disturbs.

**Continue `Editor/src/ImportWindow.cpp`:**

```cpp
	void ImportWindow::DrawQuestion(const Theme& theme)
	{
		const bool isSearching = m_Phase == Phase::Searching;  // The folder has changed. The old list stays until the new one is there
		ImGui::BeginDisabled(isSearching);

		ImGui::SetNextItemWidth(30.0f * ImGui::GetFontSize());
		const auto list = [&]
		{
			std::vector<PickerItem> items;
			for (const std::string& folder : ListProject().Folders) items.push_back({ folder });
			return items;
		};
		bool isOther = false;
		if (m_Picker.Draw("Into the Folder", m_Request.Folder, list, true))
		{
			// A new one can be typed
			const std::string folder = Paths::Clean(m_Picker.GetChosen().Name);
			const bool isInside = folder == "assets" || folder.starts_with("assets/");
			m_Request.Folder = isInside ? folder : "assets/" + m_Picker.GetChosen().Name;
			if (!Paths::Clean(m_Request.Folder).starts_with("assets")) m_Request.Folder = "assets";
			while (m_Request.Folder.ends_with('/')) m_Request.Folder.pop_back();
			isOther = true;
		}
		const auto isModel = [](const ImportFile& file) { return file.IsDropped && GetAssetKind(file.To) == AssetKind::Model; };
		if (m_Plan.Files.size() > 1 && std::any_of(m_Plan.Files.begin(), m_Plan.Files.end(), isModel))
			isOther |= ImGui::Checkbox("A folder of its own for a model with several files", &Options.OwnFolder);
		DrawFiles(theme);

		// One choice for all
		if (const size_t others = m_Plan.Count(ImportState::Other); others > 1)
		{
			ImGui::AlignTextToFramePadding();
			ImGui::TextUnformatted("All with the same name:");
			for (const auto& [name, choice] : { std::pair("Replace", ImportChoice::Import), std::pair("Keep Both", ImportChoice::KeepBoth), std::pair("Skip", ImportChoice::Skip) })
			{
				ImGui::SameLine();
				if (!ImGui::Button(name)) continue;
				for (ImportFile& file : m_Plan.Files)
					if (file.State == ImportState::Other) m_Choices[file.From] = file.Choice = choice;
			}
		}

		std::uintmax_t size = 0;
		size_t count = 0;
		for (const ImportFile& file : m_Plan.Files)
			if (file.Choice != ImportChoice::Skip) size += file.Size, count++;
		ImGui::Text("%s", count == 0 ? "Nothing to import" : fmt::format("{} {}, {}", count, count == 1 ? "file" : "files", FormatSize(size)).c_str());
		if (const size_t missing = m_Plan.Count(ImportState::Missing); missing > 0)
		{
			ImGui::SameLine();
			ImGui::TextColored(ToColor(theme.Warning), "%zu missing", missing);
		}
		bool isQuiet = !Options.Ask;
		if (ImGui::Checkbox("Only ask if something is missing or in the way", &isQuiet)) Options.Ask = !isQuiet;
		ImGui::Spacing();

		ImGui::BeginDisabled(count == 0);
		const bool isDone = ImGui::Button("Import") || (count > 0 && !isSearching && ImGui::IsKeyPressed(ImGuiKey_Enter, false) && ImGui::IsWindowFocused() && !ImGui::IsAnyItemFocused());
		ImGui::SetItemDefaultFocus();
		ImGui::EndDisabled();
		ImGui::EndDisabled();
		ImGui::SameLine();
		const bool isCancelled = ImGui::Button("Cancel") || (ImGui::IsKeyPressed(ImGuiKey_Escape, false) && ImGui::IsWindowFocused());

		if (isCancelled)
		{
			m_IsStopped = true;
			if (!isSearching) m_Phase = Phase::None;
			m_Plan = {};
		}
		else if (isDone)
			Copy();
		else if (isOther)
			Search();
	}

	void ImportWindow::DrawFiles(const Theme& theme)
	{
		const float letter = ImGui::GetFontSize();
		const float height = (static_cast<float>(std::clamp<size_t>(m_Plan.Files.size(), 1, 12)) + 1.0f) * ImGui::GetFrameHeightWithSpacing();
		if (!ImGui::BeginTable("Files", 4, ImGuiTableFlags_ScrollY | ImGuiTableFlags_RowBg | ImGuiTableFlags_BordersOuter, ImVec2(0.0f, height))) return;
		ImGui::TableSetupScrollFreeze(0, 1);
		ImGui::TableSetupColumn("File", ImGuiTableColumnFlags_WidthStretch);
		ImGui::TableSetupColumn("Size", ImGuiTableColumnFlags_WidthFixed, 4.5f * letter);
		ImGui::TableSetupColumn("In the Project", ImGuiTableColumnFlags_WidthFixed, 9.0f * letter);
		ImGui::TableSetupColumn("Import", ImGuiTableColumnFlags_WidthFixed, 7.0f * letter);
		ImGui::TableHeadersRow();

		ImGuiListClipper clipper;
		clipper.Begin(static_cast<int>(m_Plan.Files.size()), ImGui::GetFrameHeightWithSpacing());
		while (clipper.Step())
		{
			for (int i = clipper.DisplayStart; i < clipper.DisplayEnd; i++)
			{
				ImportFile& file = m_Plan.Files[i];
				const bool isMissing = file.State == ImportState::Missing;
				ImGui::PushID(i);
				ImGui::TableNextRow();
				ImGui::TableNextColumn();
				ImGui::AlignTextToFramePadding();
				ImGui::TextDisabled("%s", GetIcon(GetAssetKind(file.To)));
				ImGui::SameLine(1.8f * letter);
				// Below the chosen folder, only the rest is interesting
				const std::string folder = m_Request.Folder + "/";
				const std::string name = file.To.starts_with(folder) ? file.To.substr(folder.size()) : file.To;
				if (isMissing) ImGui::TextColored(ToColor(theme.Warning), "%s", name.c_str());
				else if (file.Choice == ImportChoice::Skip) ImGui::TextDisabled("%s", name.c_str());
				else ImGui::TextUnformatted(name.c_str());
				ImGui::SetItemTooltip("%s\n%s%s", file.From.c_str(), file.To.c_str(), file.IsRenamed ? "\nIts own name is not possible there" : "");

				ImGui::TableNextColumn();
				if (!isMissing) ImGui::TextDisabled("%s", FormatSize(file.Size).c_str());

				ImGui::TableNextColumn();
				if (isMissing) ImGui::TextColored(ToColor(theme.Warning), "Not found");
				else if (file.State == ImportState::Same) ImGui::TextDisabled("Already there");
				else if (file.State == ImportState::New) ImGui::TextDisabled("New");
				else if (file.IsUnsaved) ImGui::TextColored(ToColor(theme.Warning), "Not saved");
				else ImGui::TextUnformatted("Another one");
				if (file.IsUnsaved) ImGui::SetItemTooltip("The file in the project has changes that you have not saved. They can get lost");

				ImGui::TableNextColumn();
				if (file.State == ImportState::New)
				{
					bool isChosen = file.Choice != ImportChoice::Skip;
					if (ImGui::Checkbox("##Import", &isChosen)) m_Choices[file.From] = file.Choice = isChosen ? ImportChoice::Import : ImportChoice::Skip;
				}
				else if (file.State == ImportState::Other)
				{
					int choice = static_cast<int>(file.Choice);
					ImGui::SetNextItemWidth(-1.0f);
					if (ImGui::Combo("##Choice", &choice, "Replace\0Keep Both\0Skip\0")) m_Choices[file.From] = file.Choice = static_cast<ImportChoice>(choice);
				}
				ImGui::PopID();
			}
		}
		ImGui::EndTable();
	}

	void ImportWindow::DescribeOptions(VizEngine::FieldFile& file)
	{
		file.AddGroup("Importing Files", Options)
			.Field("Always Ask", &ImportOptions::Ask).Help("Otherwise only if a file is missing, or another one has its name")
			.Field("Own Folder for Models", &ImportOptions::OwnFolder).Help("If a model consists of several files");
	}
}
```

If you choose another folder, the whole list has to be made again: other files are in the way there. During this time, the old list stays visible, but grey. Without this, the window would jump. Your choices are kept in `m_Choices`, by the source of each file, and `TakePlan()` puts them into the new list.

**Update `Editor/src/EditorApp.h`:**

```diff
 #include "Core/Visibility.h"
 #include "EntityCommands.h"
 #include "FileCommands.h"
+#include "ImportWindow.h"
 #include "Layouts.h"
 #include "Panels/AssetPanel.h"
 #include "Panels/ConsolePanel.h"
...
 		void ShowAsset(const std::string& id);
 		AssetPanel m_Assets;
 		FileCommands m_FileCommands{ m_SceneFiles, m_Assets, m_Visibility };  // Chapter 72d
+		ImportWindow m_Import{ m_SceneFiles, m_Assets };  // Chapter 72e

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

**Update `Editor/src/EditorApp.cpp`:**

```diff
 		m_Rendering.Describe(m_File);
 		m_Assets.DescribeOptions(m_File);  // Chapter 72
 		m_FileCommands.DescribeOptions(m_File);  // Chapter 72d
+		m_Import.DescribeOptions(m_File);  // Chapter 72e
 		m_Console.DescribeOptions(m_File);
 		m_Idle.DescribeOptions(m_File);
 		m_Preferences.AddKeys(m_File, m_Commands);
...
 			m_HasFocus = false;
 		else if (event.GetEventType() == VizEngine::EventType::WindowClose)
 			m_WantsQuit = true;  // Chapter 71f
+		else if (event.GetEventType() == VizEngine::EventType::FileDrop)
+			m_Import.OnDrop(static_cast<VizEngine::FileDropEvent&>(event).GetPaths());  // Chapter 72e
 	}

 	void EditorApp::OnImGuiRender()
...
 		m_Game.Draw(show(GamePanel::Name, m_Open.Game), m_Play.IsPlaying(), m_Whole == GamePanel::Name, GetKeys("Free the Mouse"), m_Viewport.Options);
 		m_Assets.Draw(show(AssetPanel::Name, m_Open.Assets), !m_Play.IsActive(), theme);  // Chapter 72
 		m_FileCommands.Draw(!m_Play.IsActive(), theme);  // Chapter 72d
+		m_Import.Draw(!m_Play.IsActive(), theme);  // Chapter 72e
 		m_Console.Draw(show(ConsolePanel::Name, m_Open.Console), m_Appearance);
 		m_History.Draw(show(HistoryPanel::Name, m_Open.History), m_SceneFiles);
 		m_Statistics.Draw(show(StatisticsPanel::Name, m_Open.Statistics), scene, m_Viewport.GetView(), m_Visibility, m_Selection.GetEntities(scene));  // Chapter 71c
...
 	void EditorApp::UpdateIdle()
 	{
 		// The trail has everything that ImGui got from mouse and keyboard for this frame
-		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown();
+		const bool hasInput = !ImGui::GetCurrentContext()->InputEventsTrail.empty() || ImGui::IsAnyMouseDown() || m_Import.IsBusy();
 		m_Assets.Pictures.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving(), !m_Play.IsActive());  // Chapter 72b
 		m_Idle.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving() || m_Play.IsPlaying() || m_Assets.Pictures.IsWorking(), m_HasFocus);
 		Engine::Get().SetIdleWait(m_Idle.GetWait());
```

The editor sleeps when nobody touches it (**Chapter 67c**). A drop is not an input for ImGui, and a thread cannot wake us up. So the editor stays awake while `IsBusy()` is true.

**Update `Editor/CMakeLists.txt`:**

```diff
     src/EntityCommands.h
     src/FileCommands.cpp
     src/FileCommands.h
+    src/ImportWindow.cpp
+    src/ImportWindow.h
     src/Layouts.cpp
     src/Layouts.h
     src/SceneFiles.cpp
```

Build it now, and drop a folder with a model on the asset browser.

---

## Step 6: Into the Scene

What does a drop on the viewport mean? You want to see the model there. The viewport can already do this for a tile from the browser. `DraggedObject` from **Chapter 72** moves the object with the mouse. Now we do the same in a single moment:

**Update `Editor/src/Panels/ViewportPanel.h`:**

```diff
 		std::function<void(const EditResult&)> OnDropped;  // Chapter 72
 		bool CanAddAssets = true;             // Not while the game plays

+		// Chapter 72e
+		bool IsHovered() const { return m_IsVisible && m_IsHovered; }
+		/** As if the asset had been dropped there. @param mouse In the window */
+		void Place(VizEngine::Scene& scene, const std::string& id, const glm::vec2& mouse);
+
 		static constexpr const char* Name = "Viewport";

 		/**
```

**Update `Editor/src/Panels/ViewportPanel.cpp`:**

```diff
 				ShowDropFault("Only this one. The hierarchy takes several.");
 		}
 		ImGui::EndDragDropTarget();
+	}
+
+	// Chapter 72e
+	void ViewportPanel::Place(VizEngine::Scene& scene, const std::string& id, const glm::vec2& mouse)
+	{
+		DraggedObject object;
+		object.Move(scene, id, GetGizmoView().GetRay(mouse), Grid.Height, m_View->Hidden, Handles.Options, Handles.Options.Steps, *m_Editing);
+		OnDropped(object.Drop(scene));
 	}

 	// The object below the mouse gets it. A locked one lets it through, like a click
```

**Update `Editor/src/ImportWindow.h`:**

```diff
 #include "Core/Theme.h"
 #include "Panels/AssetPanel.h"
 #include "Panels/Picker.h"
+#include "Panels/ViewportPanel.h"
 #include "SceneFiles.h"
+
+#include <glm.hpp>

 #include <atomic>
 #include <future>
 #include <map>
+#include <optional>
 #include <string>
 #include <vector>

...
 	{
 		bool Ask = true;        // Also if nothing is in the way
 		bool OwnFolder = true;  // For a model of several files
+		bool Place = true;      // What was dropped on the viewport
 	};

 	class ImportWindow
...
 	public:
 		ImportOptions Options;

-		ImportWindow(SceneFiles& scenes, AssetPanel& assets) : m_Scenes(scenes), m_Assets(assets) {}
+		ImportWindow(SceneFiles& scenes, AssetPanel& assets, ViewportPanel& viewport) : m_Scenes(scenes), m_Assets(assets), m_Viewport(viewport) {}
 		~ImportWindow() { m_IsStopped = true; }

 		/** From another program. The import begins with the next frames. */
...
 		void DescribeOptions(VizEngine::FieldFile& file);

 	private:
-		enum class Phase { None, Dropped, Searching, Asking, Copying };
+		enum class Phase { None, Dropped, Searching, Asking, Copying, Placing };

 		void FindPlace();
 		void Search();
 		void TakePlan();
 		void Copy();
 		void End();
+		void Place();
 		void DrawQuestion(const Theme& theme);
 		void DrawFiles(const Theme& theme);
 		void DrawProgress();

 		SceneFiles& m_Scenes;
 		AssetPanel& m_Assets;
+		ViewportPanel& m_Viewport;

 		Phase m_Phase = Phase::None;
 		double m_Since = 0.0;
 		ImportRequest m_Request;
+		std::optional<glm::vec2> m_Place;  // Of the mouse, over the viewport
 		ImportPlan m_Plan;
 		std::vector<std::string> m_Targets;
 		std::map<std::string, ImportChoice> m_Choices;  // Of the user, by the source. They stay if the folder changes
```

**Update `Editor/src/ImportWindow.cpp`:**

```diff
 // Editor/src/ImportWindow.cpp

 #include "ImportWindow.h"
+#include "Core/SceneEditing.h"
 #include "Panels/AssetDrag.h"

 #include <VizEngine/Core/Paths.h>
+#include <VizEngine/Engine.h>
 #include <VizEngine/Log.h>

 #include <imgui.h>
...
 	void ImportWindow::FindPlace()
 	{
 		m_Request.Folder = m_Assets.GetDropFolder();
+		m_Place.reset();
+		if (Options.Place && m_Viewport.IsHovered()) m_Place = glm::vec2(ImGui::GetMousePos().x, ImGui::GetMousePos().y);

 		// Files of this project have their place already
 		std::string own;
...
 		const bool hasDropped = std::any_of(m_Plan.Files.begin(), m_Plan.Files.end(), [](const ImportFile& file) { return file.IsDropped && file.State == ImportState::Same; });
 		if (isKnown && hasDropped)
 		{
-			Copy();  // Nothing, but the browser shows it
+			Copy();  // Nothing, but the scene still gets it
 			return;
 		}
 		const bool isEasy = m_Plan.Count(ImportState::Missing) == 0 && m_Plan.Count(ImportState::Other) == 0
...
 		if (!fault.empty()) m_Scenes.ShowMessage(fault);
 		if (m_IsStopped || m_Copy.GetDropped().empty()) return;
 		m_Assets.Show(m_Copy.GetDropped().front());
+		if (m_Place) m_Phase = Phase::Placing;
+	}
+
+	void ImportWindow::Place()
+	{
+		m_Phase = Phase::None;
+		std::string name;
+		for (const std::string& id : m_Copy.GetDropped())
+		{
+			if (!CanCreateFrom(id)) continue;
+			m_Viewport.Place(VizEngine::Engine::Get().GetSceneRuntime().GetScene(), id, *m_Place);
+			name = name.empty() ? GetName(id) : "several files";
+		}
+		if (!name.empty()) m_Scenes.AddStep("Import " + name);
 	}

 	// ----- What the user sees -----
...
 			FindPlace();
 		if (m_Phase == Phase::Searching && m_Search.wait_for(std::chrono::seconds(0)) == std::future_status::ready)
 			TakePlan();
+		if (m_Phase == Phase::Placing && !m_Scenes.GetHistory().IsRestoring())  // The scene may be loading with the new contents
+			Place();
 		if (m_Phase == Phase::Copying && m_Copy.IsReady())
 			End();

 		// What takes long gets a window too
 		if ((m_Phase == Phase::Searching || m_Phase == Phase::Copying) && ImGui::GetTime() - m_Since > 0.3) m_WantsWindow = true;
 		static constexpr const char* title = "Import Files";
-		if (m_Phase == Phase::None) m_WantsWindow = false;
+		const bool isOver = m_Phase == Phase::None || m_Phase == Phase::Placing;
+		if (isOver) m_WantsWindow = false;
 		if (m_WantsWindow && !ImGui::IsPopupOpen(title)) ImGui::OpenPopup(title);
 		ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetWorkCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
 		ImGui::SetNextWindowSize(ImVec2(52.0f * ImGui::GetFontSize(), 0.0f));
 		if (!ImGui::BeginPopupModal(title, nullptr, ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoSavedSettings)) return;
-		if (m_Phase == Phase::None)
+		if (isOver)
 			ImGui::CloseCurrentPopup();
 		else if (m_Phase == Phase::Copying || (m_Phase == Phase::Searching && m_Plan.Files.empty()))
 			DrawProgress();
...
 	{
 		file.AddGroup("Importing Files", Options)
 			.Field("Always Ask", &ImportOptions::Ask).Help("Otherwise only if a file is missing, or another one has its name")
-			.Field("Own Folder for Models", &ImportOptions::OwnFolder).Help("If a model consists of several files");
+			.Field("Own Folder for Models", &ImportOptions::OwnFolder).Help("If a model consists of several files")
+			.Field("Place in the Scene", &ImportOptions::Place).Help("Models and prefabs that are dropped on the viewport");
 	}
 }
```

**Update `Editor/src/EditorApp.h`:**

```diff
 		void ShowAsset(const std::string& id);
 		AssetPanel m_Assets;
 		FileCommands m_FileCommands{ m_SceneFiles, m_Assets, m_Visibility };  // Chapter 72d
-		ImportWindow m_Import{ m_SceneFiles, m_Assets };  // Chapter 72e
+		ImportWindow m_Import{ m_SceneFiles, m_Assets, m_Viewport };  // Chapter 72e

 		OpenPanels m_Open;
 		bool m_ShowPreferences = false;
```

There is one more phase, `Placing`. Imagine that you drop a newer version of a chair on a scene that contains this chair already. `TakeContents()` loads the scene again before the next frame. If we placed the new chair at once, it would be gone with the old scene. So we wait until the scene is back.

Only models and prefabs are placed. For a texture, `CanCreateFrom()` says no, and it is only imported.

The model is one step of the history. Ctrl+Z removes it from the scene. The files stay in the project, as in **Chapter 72d**.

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

Delete the two files from the introduction first, and take the chess set out of the scene.

1. **Drop the model.** Drag `chess_set_1k.gltf` from the file manager on the folder `assets` in the browser. The window lists the model, the `.bin` file and all textures. Click "Import". The model has a folder of its own, and all its colors:

   ![The asset browser with the new folder chess_set_1k, the folder textures and the model with its picture](../images/72e-folder.png)

2. **Hide a texture.** Rename one of the textures in your download folder, and drop the model on another folder. The line of this texture is yellow, as in the picture above. You can import the rest anyway.
3. **Drop it again** on the same folder, with all textures in place. No window appears, because everything is there. The browser selects the model.
4. **Change a texture.** Open one of the textures in your download folder with a paint program, change it, and drop the model again:

   ![Two of the files have the same name as files of the project, and each has a choice: Replace, Keep Both or Skip](../images/72e-conflict.png)

   Only changed files are a question. In the picture, there are two of them. Choose "Replace". If the model is in the open scene, it changes there at once, and the old texture is in the trash.
5. **Drop it on the viewport.** The model stands where you let it go:

   ![The chess set with all its colors on the street, selected. The history says Import chess_set_1k.gltf](../images/72e-viewport.png)

6. **Take a prefab of another project.** Drag it out of the `assets` folder there. The window shows the prefab, its materials and their textures, with the same paths as in the other project:

   ![A prefab of another project with its material and three textures](../images/72e-project.png)

7. **Drop a file that we cannot read**, such as a text file. A message says what the engine can read.
8. **Play the game** with F5, and drop a file. It is refused, because the scene of the game goes away again.

---

## What Does It Cost?

Measured in Release on Linux. The files were in memory, so your disk will need longer for the copy:

| What | List | Copy, in a thread | Last part, in the main thread |
|---|---|---|---|
| Chess set, 10 files | under 1 ms | 7 ms | 0.1 ms |
| 2,000 pictures of 20 KB | 27 ms | 63 ms | 14 ms |
| 3,000 models of 52 KB | 333 ms | 414 ms | 21 ms |

Models are slower because we read them and write their text again. If the 3,000 models are in the project already, the list takes 824 ms: the new text of each one is made and compared.

---

## Limits of the Method

- **No FBX, OBJ or Blender files.** Blender and most other programs can export glTF.
- **No settings for an import**, such as another scale. The file is copied as it is.
- **Undo does not take back the import**, only the object in the scene. The replaced files are in the trash.
- **Unsaved values of a material** that you replace can get lost. The window warns you with "Not saved" in its line.
- **Two programs can disturb each other.** If another program writes a file with the same name between the list and the last part, this file goes into the trash too.
- **Not tried on a real Windows**, and not with a real drag on Wayland. For the pictures of this chapter, code has started the import.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The paths are garbage a moment after the drop | GLFW has freed its texts | Copy them in the callback |
| Files go into the wrong folder on Wayland | The position of the mouse is still an old one | Wait a moment after the drop |
| The import only continues when you move the mouse | The editor sleeps | It is busy during an import |
| A model that has not changed is always "Another one" | The bytes of the source were compared, but the copy has other names inside | Compare the new text |
| After "Keep Both", the new model has the old texture | Its text was written with the old name | `GetTargets()` before the texts |
| The scene still shows the old texture of a model | Models are not watched | `TakeContents()` |
| The placed model is gone after one frame | The scene was loaded again after it | The phase `Placing` |
| Each import makes one more folder, `chair/chair/chair` | The open folder is already the one of the model | Compare the end of the folder with the name |

---

## Milestone

**Chapter 72e Complete — Importing Files**

At this point, your editor has:

**Files from outside**, one, many or whole folders, dropped on a folder or on the scene.

**Everything that belongs to them**, for models and for prefabs of other projects.

**No surprises:** you see what is missing and what is in the way before anything changes.

**All or nothing:** a stopped import leaves the project as it was.

---

## Exercises

1. **Only what is interesting.** With 2,000 files, the three missing ones are hard to find. Add a checkbox "Only Questions" that hides all lines with "New" and "Already there". *Check:* drop a folder with a conflict. With the checkbox, only this line is left, and "Import" still copies all files.
2. **A place for each kind.** Many projects have one folder for all textures. Add a preference for a folder that single textures go to, if you drop them without a model. In which function is this decided? *Check:* drop a PNG file alone and then a model. The PNG file is in your folder, and the textures of the model are next to the model.
3. **Will it fit?** `std::filesystem::space()` says how much of a drive is free. Compare it with the size of the list and show a warning. *Check:* write a test with a limit that you can set, and an import that is larger than it.

---

## What's Next

You need a file manager next to the editor for all of this. If the editor fills your screen, there is no place to drag from. And next week, the artist sends you a new version of the chess set. Where on your disk did the old one come from?

**Chapter 72f: File Dialog** opens files from the menu, with a dialog that we draw ourselves. The editor remembers the source of each file, and can import it again.

> **Next:** [Chapter 72f: File Dialog](72f_FileDialog.md)

> **Previous:** [Chapter 72d: Changing Files](72d_ChangingFiles.md)

> **Index:** [Table of Contents](INDEX.md)
