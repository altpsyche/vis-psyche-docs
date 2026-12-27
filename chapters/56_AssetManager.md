\newpage

# Chapter 56: Asset Manager

A duck, a second duck and a duck in another scene should be three objects, but only one mesh and one texture. In this chapter the engine gets one place that loads files. Whoever asks for a file that is already there gets the same object as everybody else. Every mesh and texture also gets a name, so that we can write down later what an object is made of.

---

## Introduction

Ask for the same model two times. Open `Sandbox/src/SandboxApp.cpp` and add this line above the one that loads the water bottle:

```cpp
		auto second = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb");
```

![Terminal: the log contains the lines "Loading model" and "Loaded" for the water bottle twice](../images/56-twice.png)

`LoadFromFile()` does what its name says. It opens the file again, decodes four large images again, and puts a second copy of all of them on the GPU. In a debug build, this takes a third of a second on our computer. Remove the line again.

The Sandbox has avoided the problem so far by remembering things on its own:

```cpp
	std::shared_ptr<VizEngine::Mesh> m_PyramidMesh;
	std::shared_ptr<VizEngine::Mesh> m_CubeMesh;
	std::shared_ptr<VizEngine::Mesh> m_PlaneMesh;
	std::shared_ptr<VizEngine::Mesh> m_SphereMesh;
	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
	VizEngine::Material m_DuckMaterial;
```

Six members, and all of them exist for one reason: buttons such as "Add Duck" need something that `OnCreate()` has loaded. This works while one class knows everything. It has two limits:

- **Two parts of a program that do not know each other** cannot share. Each one loads its own duck.
- **A pointer has no name.** An object knows that its mesh is at some address in the memory. It cannot tell you that this is the first mesh of `Duck.glb`. So we could not save it into a file and find it again after the next start.

**This chapter's solution** is one idea: **a name on the disk, one object in the memory, many users.** The new class `Assets` keeps a list of names and objects. The six members disappear.

---

## What We're Building

| Class / File | Description |
|---|---|
| **Assets** | Loads models, meshes and textures, each one once. Knows the name of each one, and how many users it has. |
| **Model** update | Remembers its textures, and which part of the file each mesh comes from. |
| **Paths** update | `Clean()` gives every path one spelling. |
| **ForwardRenderPath** update | Does not hold on to the textures of the last object. |
| **Engine** update | Frees all assets before the window closes. |
| **SandboxApp** update | No more meshes in member variables. A section "Assets". |
| **AssetsTests.cpp** | Four tests for the names. |

---

## Background

### What is a good name?

An asset needs a name, its **ID**, that is still correct after the next start of the program. An address in the memory is not. There are three common answers:

| ID | Advantage | Price |
|---|---|---|
| A random number, in a small file next to each asset | You can rename the asset | A second file for each asset, which can get lost. We cannot put files into the folder of the Khronos samples |
| A random number, in one big list for the project | Nothing next to the assets | Everybody who works on the project changes the same file |
| The path | You can read it, and there is nothing extra to keep | After a rename, everything that uses the old path must be changed |

We take the path. We have it already since **Chapter 55**, and `assets/Duck.glb` in a file tells you more than `8412907731`.

### Three kinds of IDs

Not every mesh is a file. The duck is a part of `Duck.glb`, and the cube is calculated by our code. So there are three kinds:

| Kind | Examples |
|---|---|
| A file | `assets/Duck.glb`, `assets/birds/feathers.png` |
| A part of a glTF file | `assets/Duck.glb#mesh/0`, `assets/Duck.glb#texture/0` |
| A shape of the engine | `builtin/cube`, `builtin/pyramid`, `builtin/plane/20/5`, `builtin/sphere/1/32` |

**A part has a number, although glTF files also contain names.** We looked at the sample files of Khronos. In 21 of 266 files, two meshes have the same name. In 35 of 250 files with materials, the name of a material is missing or is used twice. The number always exists, and there is only one of it.

**A shape has its numbers in the ID**, because a plane of 20 meters is not the same mesh as a plane of 5 meters. The numbers of a plane are its size and how often the texture repeats. The numbers of a sphere are its radius and its segments.

### Who owns an asset?

```mermaid
flowchart LR
    A["assets/Duck.glb"] --> B[Model in Assets]
    B --> C["#mesh/0"]
    B --> D["#texture/0"]
    C --> E[Duck]
    C --> F[Duck 2]
    D --> E
    D --> F
```

Everybody gets a `std::shared_ptr` to the same object, as in **Chapter 15**. `Assets` keeps one as well. So a mesh does not disappear when the last duck is deleted, and the next click on "Add Duck" does not have to wait for the disk.

The price is that somebody has to say when it is time to clean up. That is `RemoveUnused()`: it frees what nobody uses except `Assets` itself. A good moment is when the program changes to another scene, not in the middle of one.

### What if a file is missing?

A missing file is normal while people work on a project, and the program should go on. What it shows depends on what is missing:

- **A texture**: a pink one, with a single pixel. No real surface has this color, so you see the mistake at once.
- **A mesh or a model**: `nullptr`. The renderer has always left out objects without a mesh.

The log reports each missing file only once, also if somebody asks for it in every frame.

---

## Step 1: Names

Two texts can mean the same file: `assets/Duck.glb` and `assets/birds/../Duck.glb`. A list that compares texts would load it twice. So every path gets one spelling before we look for it.

**Update `VizEngine/src/VizEngine/Core/Paths.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Paths.h
 // Chapter 55: Projects and Paths — finds the files of the engine, the project and the user.
+// Chapter 56: Asset Manager — Clean added.

 #pragma once

...
 		 */
 		static bool HasRoot(const std::string& path);

+		/**
+		 * One spelling for each path: without detours such as "a/../b", and with / on every system.
+		 * Empty if Resolve() would refuse the path (Chapter 56).
+		 */
+		static std::string Clean(const std::string& path);
+
 		/**
 		 * A file in the user folder, named after the program: ".log" gives "Sandbox.log".
 		 * Creates the folder, not the file. Empty if that is not possible.
```

**Update `VizEngine/src/VizEngine/Core/Paths.cpp`:**

```diff
 		return (root / clean.lexically_relative(*clean.begin())).lexically_normal();
 	}

+	std::string Paths::Clean(const std::string& path)
+	{
+		const fs::path clean = FromUtf8(path).lexically_normal();
+		if (!clean.is_absolute() && !HasRoot(path))
+			return "";
+
+		const std::u8string text = clean.generic_u8string();
+		return std::string(text.begin(), text.end());
+	}
+
 	fs::path Paths::GetUserFile(const std::string& ending)
 	{
 		// Without a project there is no name for the folder
```

`lexically_normal()` removes the detours. It works only on the text and does not look at the disk. On Windows it also turns every `/` into `\`, and `generic_u8string()` turns them back. An ID must be the same on every system, or a file that is written on Windows would be useless on Linux.

Now the class. You see it as a whole here, and we fill it in the next steps.

**Create `VizEngine/src/VizEngine/Core/Assets.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Assets.h
// Chapter 56: Asset Manager — loads every file once and gives the same object to everybody.

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/Mesh.h"
#include "VizEngine/Core/Model.h"
#include "VizEngine/OpenGL/Texture.h"
#include <memory>
#include <string>
#include <vector>

namespace VizEngine
{
	/**
	 * Owns the models, meshes and textures of the program. The ID of an asset is a text:
	 *   assets/Duck.glb             a file, see Paths (Chapter 55)
	 *   assets/Duck.glb#mesh/0      a part of a glTF file, with its number in the file
	 *   assets/Duck.glb#texture/0
	 *   builtin/cube                a shape of the engine: cube, pyramid,
	 *   builtin/plane/20/5          plane with its size and the repeats of the texture,
	 *   builtin/sphere/1/32         sphere with its radius and segments
	 * Everything here runs on the main thread, because it calls OpenGL.
	 */
	class VizEngine_API Assets
	{
	public:
		/**
		 * nullptr if the file is missing or broken. The log says so once.
		 */
		static std::shared_ptr<Model> GetModel(const std::string& path);

		/**
		 * nullptr if there is no such mesh. The renderer leaves it out.
		 */
		static std::shared_ptr<Mesh> GetMesh(const std::string& id);

		/**
		 * Never nullptr: a pink texture shows where a file is missing.
		 */
		static std::shared_ptr<Texture> GetTexture(const std::string& id);

		/**
		 * The other way round. Empty for an object that does not come from here.
		 */
		static std::string FindID(const std::shared_ptr<Mesh>& mesh);
		static std::string FindID(const std::shared_ptr<Texture>& texture);

		struct Entry
		{
			std::string ID;
			long Users;  // Pointers outside of Assets. For a model, those to its parts count too
		};
		static std::vector<Entry> GetList();

		/**
		 * Free what nobody uses. Until then an asset stays loaded, also without users.
		 */
		static void RemoveUnused();

		/**
		 * Free everything. The engine calls it while the OpenGL context still exists.
		 */
		static void Clear();

		/**
		 * One spelling for each asset, so that "assets/./Duck.glb" is not loaded a second time.
		 * Empty if the text cannot be an ID. Does not look if the asset exists.
		 */
		static std::string CleanID(const std::string& id);
	};
}
```

**Create `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Assets.cpp

#include "Assets.h"
#include "VizEngine/Core/Paths.h"
#include "VizEngine/Log.h"

#include <charconv>
#include <cmath>
#include <map>
#include <optional>
#include <set>
#include <utility>

namespace VizEngine
{
	static std::map<std::string, std::shared_ptr<Model>> s_Models;      // nullptr for a file that failed
	static std::map<std::string, std::shared_ptr<Mesh>> s_Meshes;       // Only shapes. A model owns its meshes
	static std::map<std::string, std::shared_ptr<Texture>> s_Textures;  // Files, and pink ones
	static std::set<std::string> s_MissingMeshes;                       // Already in the log

	// =========================================================================
	// IDs
	// =========================================================================

	struct Shape
	{
		std::string Name;
		std::vector<float> Numbers;
	};

	// "builtin/plane/20/5". Numbers that are missing at the end get their defaults
	static std::optional<Shape> ParseShape(const std::string& id)
	{
		static const std::map<std::string, std::vector<float>> defaults = {
			{ "cube", {} }, { "pyramid", {} }, { "plane", { 1.0f, 1.0f } }, { "sphere", { 1.0f, 32.0f } }
		};

		const std::string text = id.substr(std::string("builtin/").size());
		size_t slash = text.find('/');
		const auto known = defaults.find(text.substr(0, slash));
		if (known == defaults.end()) return {};

		Shape shape{ known->first, known->second };
		for (size_t i = 0; slash != std::string::npos; i++)
		{
			const size_t begin = slash + 1;
			slash = text.find('/', begin);
			const char* end = text.data() + (slash == std::string::npos ? text.size() : slash);

			// Unlike std::stof(), from_chars() reads a point as a point in every country
			float number = 0.0f;
			const auto result = std::from_chars(text.data() + begin, end, number);
			if (result.ec != std::errc() || result.ptr != end || !std::isfinite(number) || number <= 0.0f)
				return {};
			if (i >= shape.Numbers.size()) return {};
			shape.Numbers[i] = number;
		}

		// The segments of a sphere: a whole number, and not one that fills the memory
		if (shape.Name == "sphere")
		{
			const float segments = shape.Numbers[1];
			if (segments != std::floor(segments) || segments < 3.0f || segments > 1024.0f) return {};
		}
		return shape;
	}

	// "assets/Duck.glb#mesh/0" becomes "assets/Duck.glb" and "mesh/0".
	// A file name can have a # too, so look at what comes after it
	static std::pair<std::string, std::string> Split(const std::string& id)
	{
		const size_t hash = id.rfind('#');
		if (hash != std::string::npos &&
			(id.compare(hash, 6, "#mesh/") == 0 || id.compare(hash, 9, "#texture/") == 0))
		{
			return { id.substr(0, hash), id.substr(hash + 1) };
		}
		return { id, "" };
	}

	std::string Assets::CleanID(const std::string& id)
	{
		if (id.starts_with("builtin/"))
		{
			const auto shape = ParseShape(id);
			if (!shape) return "";

			std::string clean = "builtin/" + shape->Name;
			for (float number : shape->Numbers)
			{
				char digits[32];
				clean += "/" + std::string(digits, std::to_chars(digits, digits + sizeof(digits), number).ptr);
			}
			return clean;
		}

		const auto [file, part] = Split(id);
		const std::string path = Paths::Clean(file);
		return path.empty() || part.empty() ? path : path + "#" + part;
	}
```

The three lists connect an ID with its object. They are `static` variables of this file, not members, so that no other file has to know about them.

**`ParseShape()`** starts with the default numbers and replaces those that the text contains. It refuses everything that would give a strange mesh: a negative size, `nan`, a sphere with half a segment, or one with a million of them, which would fill the memory.

**`std::from_chars()`** has an advantage over `std::stof()`. In Germany and many other countries, people write 0,5 instead of 0.5. If a program is set to such a language, `std::stof()` stops at the point and reads `0.5` as 0. `std::from_chars()` always reads it in the same way. It also tells us where it stopped, so `5m` is not a number.

**`CleanID()`** takes a shape apart and writes it again. The numbers are always complete afterwards: `builtin/plane` becomes `builtin/plane/1/1`, and `builtin/plane/20.0/5` becomes `builtin/plane/20/5`. `std::to_chars()` writes the shortest text that gives the same number again.

**The part is cut off before the path is cleaned**, because it is not a path. The `/` in `#mesh/0` does not mean that there is a folder.

### Tests

Names are only text, so we can test them without a window.

**Create `Tests/src/AssetsTests.cpp`:**

```cpp
// Tests/src/AssetsTests.cpp
// Chapter 56: Asset Manager — every asset has one ID, however it is written.
// Loading needs OpenGL, so only the IDs are tested here.

#include <doctest.h>

#include <VizEngine/Core/Assets.h>

using VizEngine::Assets;

TEST_CASE("Different spellings give the same ID")
{
	CHECK(Assets::CleanID("assets/Duck.glb") == "assets/Duck.glb");
	CHECK(Assets::CleanID("./assets//birds/../Duck.glb") == "assets/Duck.glb");
	CHECK(Assets::CleanID("assets/birds/../Duck.glb#mesh/0") == "assets/Duck.glb#mesh/0");
	CHECK(Assets::CleanID("assets/Duck.glb#mesh/2/1") == "assets/Duck.glb#mesh/2/1");
}

TEST_CASE("A # in a file name is not a part")
{
	CHECK(Assets::CleanID("assets/C#/../take #2.png") == "assets/take #2.png");
	CHECK(Assets::CleanID("assets/take #2.glb#texture/0") == "assets/take #2.glb#texture/0");
}

TEST_CASE("A shape has all its numbers in the ID")
{
	CHECK(Assets::CleanID("builtin/cube") == "builtin/cube");
	CHECK(Assets::CleanID("builtin/plane") == "builtin/plane/1/1");
	CHECK(Assets::CleanID("builtin/plane/20.0/5") == "builtin/plane/20/5");
	CHECK(Assets::CleanID("builtin/plane/0.5") == "builtin/plane/0.5/1");
	CHECK(Assets::CleanID("builtin/sphere/2") == "builtin/sphere/2/32");
}

TEST_CASE("What cannot be an ID is refused")
{
	for (const char* id : { "", "Duck.glb", "../assets/Duck.glb", "#mesh/0", "Duck.glb#mesh/0",
		"builtin/", "builtin/duck", "builtin/cube/2", "builtin/plane/", "builtin/plane/20/", "builtin/plane/20/5/1",
		"builtin/plane/-1", "builtin/plane/0", "builtin/plane/nan", "builtin/plane/inf", "builtin/plane/5m",
		"builtin/sphere/1/2", "builtin/sphere/1/2.5", "builtin/sphere/1/1000000" })
	{
		CAPTURE(id);
		CHECK(Assets::CleanID(id) == "");
	}
}
```

**Update `Tests/CMakeLists.txt`:**

```diff
     src/SceneTests.cpp
     src/PathsTests.cpp
     src/SettingsTests.cpp
+    src/AssetsTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine)
```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Input.cpp
     src/VizEngine/Core/Paths.cpp
     src/VizEngine/Core/Settings.cpp
+    src/VizEngine/Core/Assets.cpp
 src/VizEngine/Engine.cpp
     src/VizEngine/Core/Material.cpp
     # GUI
...
     src/VizEngine/Core/Input.h
     src/VizEngine/Core/Paths.h
     src/VizEngine/Core/Settings.h
+    src/VizEngine/Core/Assets.h
 src/VizEngine/Engine.h
     # Events headers
     src/VizEngine/Events/Event.h
```

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Input.h"

 // Asset loading
+#include "VizEngine/Core/Assets.h"
 #include "VizEngine/Core/Model.h"
 #include "VizEngine/Core/Material.h"

```

Do not build yet. `Assets.cpp` is complete at the end of Step 5.

---

## Step 2: The Parts of a Model

To find `#mesh/2`, a model must know which of its meshes that is. This is not simply the third one. In **Chapter 19** we saw that a glTF mesh consists of one or more **primitives**, usually one for each material, and each of them becomes a `Mesh` of ours. The loader also skips primitives that are not triangles. If we used our own numbers, they would all move on the day when the loader learns to read lines. So we use the numbers of the file.

**Update `VizEngine/src/VizEngine/Core/Model.h`:**

```diff
 // VizEngine/src/VizEngine/Core/Model.h
 // Chapter 53: Systems Architecture — nodes: which mesh belongs where.
 // Chapter 55: Projects and Paths — paths begin with assets/.
+// Chapter 56: Asset Manager — names of the parts, list of the textures, number of users.

 #pragma once

...
         // Nodes (Chapter 53)
         const std::vector<Node>& GetNodes() const { return m_Nodes; }

+        // By their number in the file. nullptr if no material uses it, or if it could not be loaded (Chapter 56)
+        const std::vector<std::shared_ptr<Texture>>& GetTextures() const { return m_Textures; }
+
+        // The second half of an asset ID (Chapter 56). "mesh/2" is mesh 2 of the file. A mesh with
+        // several materials becomes several of ours: "mesh/2", "mesh/2/1", "mesh/2/2"
+        const std::string& GetMeshPart(size_t meshIndex) const { return m_MeshParts[meshIndex]; }
+
         const std::string& GetName() const { return m_Name; }
         bool IsValid() const { return !m_Meshes.empty(); }

...
         std::string m_Name;

         std::vector<std::shared_ptr<Mesh>> m_Meshes;
+        std::vector<std::string>           m_MeshParts;  // One for each mesh
         std::vector<Material>              m_Materials;
+        std::vector<std::shared_ptr<Texture>> m_Textures;
         std::vector<size_t>                m_MeshMaterialIndices;
         std::vector<Node>                  m_Nodes;

```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
 #include <cstdint>
 #include <filesystem>
 #include <type_traits>
-#include <unordered_map>

 namespace VizEngine
 {
...
         std::string m_FilePath;  // Names the textures inside a .glb file (Chapter 54)
         std::string m_Directory;

-        // Multiple materials can reference the same texture — load each once.
-        std::unordered_map<int, std::shared_ptr<Texture>> m_TextureCache;
-
         // Where the meshes of each glTF mesh are in m_Meshes. A glTF mesh can become several of ours
         struct MeshRange { size_t First; size_t Count; };
         std::vector<MeshRange> m_MeshRanges;
...
             textureIndex >= static_cast<int>(gltfModel.textures.size()))
             return nullptr;

-        // Return cached texture if already loaded
-        auto it = m_TextureCache.find(textureIndex);
-        if (it != m_TextureCache.end())
-            return it->second;
+        // Several materials can use the same texture
+        m_Model->m_Textures.resize(gltfModel.textures.size());
+        if (m_Model->m_Textures[textureIndex])
+            return m_Model->m_Textures[textureIndex];

         const auto& texture = gltfModel.textures[textureIndex];

...
         if (tex)
         {
             tex->SetName(image.uri.empty() ? m_FilePath + ", texture " + std::to_string(textureIndex) : image.uri);
-            m_TextureCache[textureIndex] = tex;
+            m_Model->m_Textures[textureIndex] = tex;
         }

         return tex;
...
         {
             const size_t firstMesh = m_Model->m_Meshes.size();

-            for (const auto& primitive : gltfMesh.primitives)
+            for (size_t part = 0; part < gltfMesh.primitives.size(); part++)
             {
+                const auto& primitive = gltfMesh.primitives[part];
+
                 // We only handle triangle primitives.
                 // mode == -1 means the default, which is triangles.
                 if (primitive.mode != TINYGLTF_MODE_TRIANGLES && primitive.mode != -1)
...

                 m_Model->m_Meshes.push_back(std::make_shared<Mesh>(vertices, indices));

+                // Numbers of the file, not ours: they stay the same when we skip a part (Chapter 56)
+                std::string name = "mesh/" + std::to_string(m_MeshRanges.size());
+                if (part > 0)
+                    name += "/" + std::to_string(part);
+                m_Model->m_MeshParts.push_back(name);
+
                 // SIZE_MAX is never a valid index, so GetMaterialForMesh returns the default material
                 size_t materialIndex = SIZE_MAX;
                 if (primitive.material >= 0)
```

The loader had a list of its textures already, but threw it away at the end. Now the list belongs to the model. It has one place for each texture of the file, and the place stays empty if the texture could not be loaded.

The loop needs its index now, because `part` is a piece of the name. `m_MeshRanges` gets one entry at the end of each glTF mesh, so its size is the number of the mesh that we are reading.

---

## Step 3: Loading

**Continue `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```cpp
	// =========================================================================
	// Loading
	// =========================================================================

	std::shared_ptr<Model> Assets::GetModel(const std::string& path)
	{
		const std::string clean = CleanID(path);
		const std::string key = clean.empty() ? path : clean;
		const auto known = s_Models.find(key);
		if (known != s_Models.end())
			return known->second;

		// Also remember a failure, or the next call would read the file and fill the log again
		return s_Models[key] = Model::LoadFromFile(key);
	}

	std::shared_ptr<Mesh> Assets::GetMesh(const std::string& id)
	{
		const std::string clean = CleanID(id);
		const auto known = s_Meshes.find(clean);
		if (known != s_Meshes.end())
			return known->second;

		if (clean.starts_with("builtin/"))
		{
			const Shape shape = *ParseShape(clean);
			auto& mesh = s_Meshes[clean];
			if (shape.Name == "cube") mesh = Mesh::CreateCube();
			if (shape.Name == "pyramid") mesh = Mesh::CreatePyramid();
			if (shape.Name == "plane") mesh = Mesh::CreatePlane(shape.Numbers[0], shape.Numbers[1]);
			if (shape.Name == "sphere") mesh = Mesh::CreateSphere(shape.Numbers[0], static_cast<int>(shape.Numbers[1]));
			return mesh;
		}

		const auto [file, part] = Split(clean);
		if (!part.empty())
		{
			if (const auto model = GetModel(file))
			{
				for (size_t i = 0; i < model->GetMeshCount(); i++)
				{
					if (model->GetMeshPart(i) == part)
						return model->GetMeshes()[i];
				}
			}
		}

		if (s_MissingMeshes.insert(id).second)
			VP_CORE_ERROR("There is no mesh \"{}\"", id);
		return nullptr;
	}

	std::shared_ptr<Texture> Assets::GetTexture(const std::string& id)
	{
		const std::string clean = CleanID(id);
		const std::string key = clean.empty() ? id : clean;
		const auto known = s_Textures.find(key);
		if (known != s_Textures.end())
			return known->second;

		std::shared_ptr<Texture> texture;
		const auto [file, part] = Split(key);
		if (part.empty())
		{
			texture = std::make_shared<Texture>(file);
		}
		else if (const auto model = GetModel(file))
		{
			const auto& textures = model->GetTextures();
			for (size_t i = 0; i < textures.size(); i++)
			{
				if (textures[i] && part == "texture/" + std::to_string(i))
					return textures[i];
			}
		}

		// One pink texture per ID, not one for all: FindID() must still know what is missing
		if (!texture || texture->GetID() == 0)
		{
			VP_CORE_ERROR("There is no texture \"{}\", it will be pink", id);
			const unsigned char pink[] = { 255, 0, 255 };
			texture = std::make_shared<Texture>(pink, 1, 1, 3);
			texture->SetName(key);
		}
		return s_Textures[key] = texture;
	}
```

All three functions follow the same pattern: clean the ID, look into the list, and only then do the work.

**A failure goes into the list as well.** If `GetModel()` only returned `nullptr`, the next call would try the file again. In a loop that runs 60 times per second, the log would be full in a moment.

**`GetMesh()` and `GetTexture()` ask `GetModel()` for a part.** They never load a part alone. That way, a mesh and its model cannot become two copies.

**Each missing texture gets a pink one of its own.** One for all would be enough for the picture. But then nobody could say which file is missing where, because all of them would be the same object.

**`GetTexture(path)` is not the same as the texture of a model.** `Texture(path)` flips the image, as in **Chapter 11**, and the loader of the models does not, as in **Chapter 20**. If a `.gltf` file uses an image next to it, the ID of the texture is `...gltf#texture/0`. If you ask for the image with its own path, you get another texture, upside down compared with the first one.

---

## Step 4: Who Uses What?

**Continue `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```cpp
	// =========================================================================
	// What is there?
	// =========================================================================

	std::string Assets::FindID(const std::shared_ptr<Mesh>& mesh)
	{
		if (!mesh) return "";
		for (const auto& [id, shape] : s_Meshes)
		{
			if (shape == mesh) return id;
		}
		for (const auto& [path, model] : s_Models)
		{
			for (size_t i = 0; model && i < model->GetMeshCount(); i++)
			{
				if (model->GetMeshes()[i] == mesh) return path + "#" + model->GetMeshPart(i);
			}
		}
		return "";
	}

	std::string Assets::FindID(const std::shared_ptr<Texture>& texture)
	{
		if (!texture) return "";
		for (const auto& [id, loaded] : s_Textures)
		{
			if (loaded == texture) return id;
		}
		for (const auto& [path, model] : s_Models)
		{
			for (size_t i = 0; model && i < model->GetTextures().size(); i++)
			{
				if (model->GetTextures()[i] == texture) return path + "#texture/" + std::to_string(i);
			}
		}
		return "";
	}

	// One pointer is ours. The model does not know who has a pointer to it, only who uses its parts
	static long CountUsers(const std::shared_ptr<Model>& model)
	{
		return model.use_count() - 1 + model->CountPartUsers();
	}

	std::vector<Assets::Entry> Assets::GetList()
	{
		std::vector<Entry> list;
		for (const auto& [id, model] : s_Models)
		{
			if (model) list.push_back({ id, CountUsers(model) });
		}
		for (const auto& [id, mesh] : s_Meshes)
			list.push_back({ id, mesh.use_count() - 1 });
		for (const auto& [id, texture] : s_Textures)
			list.push_back({ id, texture.use_count() - 1 });
		return list;
	}
```

`FindID()` is the way back, from the object to its name. It looks through everything, which is fast enough for a panel. Do not call it for every object in every frame.

**A `shared_ptr` counts for us.** `use_count()` says how many pointers to an object exist, and we subtract the one in our own list. For a shape or a file with a texture, that is all.

**For a model, it is not enough.** Look at the duck again. The entity holds the mesh and the texture, but not the `Model`. So the count of the model is 1, as if nobody needed it. If we freed it, the duck would survive, because its parts survive. But the next `GetModel()` would load a second copy next to it, which is what we wanted to avoid. A model is in use as long as one of its parts is.

**Update `VizEngine/src/VizEngine/Core/Model.h`:**

```diff
         // several materials becomes several of ours: "mesh/2", "mesh/2/1", "mesh/2/2"
         const std::string& GetMeshPart(size_t meshIndex) const { return m_MeshParts[meshIndex]; }

+        // How many pointers to the meshes and textures exist outside of this model (Chapter 56)
+        long CountPartUsers() const;
+
         const std::string& GetName() const { return m_Name; }
         bool IsValid() const { return !m_Meshes.empty(); }

```

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
         return s_DefaultMaterial;
     }

+    long Model::CountPartUsers() const
+    {
+        long users = 0;
+        for (const auto& mesh : m_Meshes)
+            users += mesh.use_count() - 1;
+        for (const auto& texture : m_Textures)
+            users += texture ? texture.use_count() - 1 : 0;
+
+        // Our own materials use the textures too
+        for (const Material& material : m_Materials)
+        {
+            for (const auto* texture : { &material.BaseColorTexture, &material.MetallicRoughnessTexture,
+                &material.NormalTexture, &material.OcclusionTexture, &material.EmissiveTexture })
+            {
+                if (*texture) users--;
+            }
+        }
+        return users;
+    }
+
     //==========================================================================
     // Accessor helpers
     //==========================================================================
```

The model itself holds each mesh once and each texture once, and its own materials hold textures too. These pointers are not users, so they are subtracted. A texture can be in two places of one material: the water bottle has one image for occlusion, roughness and metal. The loop looks at every place, so it subtracts two.

**Users are pointers, not objects.** One duck counts as 2: one pointer to the mesh and one to the texture.

---

## Step 5: Cleaning Up

**Continue `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```cpp
	void Assets::RemoveUnused()
	{
		// Forget failures too, so a repaired file gets a second chance
		s_MissingMeshes.clear();
		std::erase_if(s_Models, [](const auto& entry) { return !entry.second || CountUsers(entry.second) == 0; });
		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second.use_count() == 1; });
		std::erase_if(s_Textures, [](const auto& entry) { return entry.second.use_count() == 1; });
	}

	void Assets::Clear()
	{
		s_MissingMeshes.clear();
		s_Models.clear();
		s_Meshes.clear();
		s_Textures.clear();
	}
}
```

`RemoveUnused()` also forgets the failures. If you put a missing model into its place, the program finds it the next time somebody asks. For a texture, this works only when no object uses the pink one any more.

`Clear()` is for the end of the program. The lists are static variables, and C++ destroys those after `main()`. By then the window is closed and its OpenGL context is gone, but each `Mesh` and `Texture` calls OpenGL in its destructor. The materials of **Chapter 42** had the same problem, and the solution is the same.

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "OpenGL/Renderer.h"
 #include "OpenGL/ErrorHandling.h"
 #include "GUI/UIManager.h"
+#include "Core/Assets.h"
 #include "Core/Input.h"
 #include "Core/Paths.h"
 #include "Events/ApplicationEvent.h"
...
 	{
 		VP_CORE_INFO("Shutting down Engine...");

-		// The factory caches its shaders in static variables. Free them while the OpenGL context exists
+		// Both keep their objects in static variables. Free them while the OpenGL context exists
 		MaterialFactory::ClearCache();
+		Assets::Clear();

 		// Reset subsystems in reverse order of creation
 		m_Renderer.reset();
```

### Somebody still has a pointer

One more change is needed, or a duck can stay in the list with one user after you have deleted it. The object that nobody thinks of is in the renderer. It draws everything with one shared `PBRMaterial`, and puts the textures of each object into it. The material keeps them until the next object comes. After the last object, no other one comes. If the last one was the duck, its texture is still there when the duck is gone. We tried it without this change, and the duck stayed.

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff
 			renderer.SetDepthMask(true);
 			renderer.DisableBlending();
 		}
+
+		// The shared material would keep the maps of the last object alive, also after somebody has
+		// deleted that object. Every path ends here, so once is enough (Chapter 56)
+		data.Material->SetAlbedoTexture(nullptr);
+		data.Material->SetNormalTexture(nullptr);
+		data.Material->SetMetallicRoughnessTexture(nullptr);
+		data.Material->SetAOTexture(nullptr);
+		data.Material->SetEmissiveTexture(nullptr);
 	}

 	void ForwardRenderPath::RenderSingleObject(const glm::mat4& model, const MeshRenderer& object,
```

This is a typical mistake with `shared_ptr`. Nothing crashes, and no memory is lost for ever. An object only lives longer than you think, because one more pointer to it exists somewhere. A list with the number of users makes such a pointer visible.

---

## Step 6: The Sandbox

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 struct MainLight {};
 struct SmallLight {};

+static const char* const DuckFile = "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb";
+
 class Sandbox : public VizEngine::Application
 {
 public:
 	void OnCreate() override
 	{
-		// =========================================================================
-		// Create Shared Meshes
-		// =========================================================================
-		m_PyramidMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreatePyramid().release());
-		m_CubeMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreateCube().release());
-		m_PlaneMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreatePlane(20.0f, 5.0f).release());
-		m_SphereMesh = std::shared_ptr<VizEngine::Mesh>(VizEngine::Mesh::CreateSphere(1.0f, 32).release());
-
 		// =========================================================================
 		// Load Texture Sets
 		// =========================================================================
...
 		auto& registry = m_Scene.GetRegistry();

 		// Add a ground plane
-		const entt::entity groundEntity = m_Scene.Add(m_PlaneMesh, "Ground");
+		const entt::entity groundEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/plane/20/5"), "Ground");
 		registry.get<VizEngine::Transform>(groundEntity).Position = glm::vec3(0.0f, -1.0f, 0.0f);
 		auto& ground = registry.get<VizEngine::MeshRenderer>(groundEntity);
 		ground.Surface = m_Marble;
...
 		m_SelectedObject = groundEntity;

 		// Add a pyramid
-		const entt::entity pyramidEntity = m_Scene.Add(m_PyramidMesh, "Pyramid");
+		const entt::entity pyramidEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/pyramid"), "Pyramid");
 		auto& pyramid = registry.get<VizEngine::Transform>(pyramidEntity);
 		registry.emplace<Spin>(pyramidEntity);
 		pyramid.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
...
 		registry.get<VizEngine::MeshRenderer>(pyramidEntity).Surface = m_Damask;

 		// Add a cube
-		const entt::entity cubeEntity = m_Scene.Add(m_CubeMesh, "Cube");
+		const entt::entity cubeEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Cube");
 		auto& cube = registry.get<VizEngine::Transform>(cubeEntity);
 		registry.emplace<Spin>(cubeEntity);
 		cube.Position = glm::vec3(3.0f, 0.0f, 0.0f);
...
 		// =========================================================================
 		// Load glTF Model
 		// =========================================================================
-		auto duckModel = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb");
+		auto duckModel = VizEngine::Assets::GetModel(DuckFile);
 		if (duckModel)
 		{
 			VP_INFO("Duck model loaded: {} meshes", duckModel->GetMeshCount());

-			// Store mesh and material properties for reuse (Add Duck button)
-			if (duckModel->GetMeshCount() > 0)
-			{
-				m_DuckMesh = duckModel->GetMeshes()[0];
-				m_DuckMaterial = duckModel->GetMaterialForMesh(0);
-			}
-
 			// Add initial duck to scene
 			for (size_t i = 0; i < duckModel->GetMeshCount(); i++)
 			{
...
 		}

 		// Add a water bottle, which uses every glTF material map
-		auto bottleModel = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb");
+		auto bottleModel = VizEngine::Assets::GetModel("assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb");
 		if (bottleModel && bottleModel->GetMeshCount() > 0)
 		{
 			const entt::entity bottleEntity = m_Scene.Add(bottleModel->GetMeshes()[0], "Water Bottle");
...
 		}

 		// Add a sphere
-		const entt::entity sphereEntity = m_Scene.Add(m_SphereMesh, "Sphere");
+		const entt::entity sphereEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), "Sphere");
 		auto& sphere = registry.get<VizEngine::Transform>(sphereEntity);
 		registry.emplace<Spin>(sphereEntity);
 		sphere.Position = glm::vec3(-1.5f, 0.0f, -4.0f);
 		registry.get<VizEngine::MeshRenderer>(sphereEntity).Surface = m_Gold;

 		// Add a transparent glass pane
-		const entt::entity glassEntity = m_Scene.Add(m_CubeMesh, "Glass Pane");
+		const entt::entity glassEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Glass Pane");
 		auto& glassTransform = registry.get<VizEngine::Transform>(glassEntity);
 		glassTransform.Position = glm::vec3(0.0f, 3.0f, -2.0f);
 		glassTransform.Scale = glm::vec3(4.0f, 4.0f, 0.1f);
...
 		const std::string folder = "assets/gltf-samples/Models/";

 		VizEngine::Material material;
-		material.BaseColorTexture = std::make_shared<VizEngine::Texture>(folder + color);
-		material.NormalTexture = std::make_shared<VizEngine::Texture>(folder + normal);
-		material.MetallicRoughnessTexture = std::make_shared<VizEngine::Texture>(folder + orm);
+		material.BaseColorTexture = VizEngine::Assets::GetTexture(folder + color);
+		material.NormalTexture = VizEngine::Assets::GetTexture(folder + normal);
+		material.MetallicRoughnessTexture = VizEngine::Assets::GetTexture(folder + orm);
 		material.OcclusionTexture = material.MetallicRoughnessTexture;

 		// The maps scale these factors, so 1 keeps the values of the maps
...
 	// Chapter 42c: one model with both kinds of alpha. The leaves are cut out, the glass is blended
 	void CreateVase()
 	{
-		auto model = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb");
+		auto model = VizEngine::Assets::GetModel("assets/gltf-samples/Models/GlassVaseFlowers/glTF-Binary/GlassVaseFlowers.glb");
 		if (!model)
 		{
 			VP_ERROR("Failed to load Glass Vase model!");
...
 		auto& registry = m_Scene.GetRegistry();
 		const glm::vec3 color(1.0f, 0.3f, 0.05f);

-		const entt::entity lamp = m_Scene.Add(m_SphereMesh, "Lamp");
+		const entt::entity lamp = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), "Lamp");
 		auto& transform = registry.get<VizEngine::Transform>(lamp);
 		transform.Position = glm::vec3(0.0f, 0.0f, -1.7f);  // Relative to the pivot
 		transform.Scale = glm::vec3(0.2f);
...
 	VizEngine::Material m_Damask;
 	VizEngine::Material m_Wicker;
 	VizEngine::Material m_Gold;
-	std::shared_ptr<VizEngine::Mesh> m_PyramidMesh;
-	std::shared_ptr<VizEngine::Mesh> m_CubeMesh;
-	std::shared_ptr<VizEngine::Mesh> m_PlaneMesh;

 	// Shadow map, normals, occlusion and other textures (Chapter 50)
 	bool m_ShowDebugViews = false;
...

 	// Normal mapping
 	bool m_EnableNormalMaps = true;
-	std::shared_ptr<VizEngine::Mesh> m_SphereMesh;

 	// Chapter 35: Instancing
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;

-	// Duck model assets (for spawning)
-	std::shared_ptr<VizEngine::Mesh> m_DuckMesh;
-	VizEngine::Material m_DuckMaterial;
-
 	// Runtime state
 	float m_ClearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
 	float m_AnimationSpeed = 1.0f;  // Factor for the time of all systems
```

Everything that was in a member is now an ID at the place where it is used. `Mesh::CreateSphere()` was called with `1.0f, 32`, and those are the default numbers, so `builtin/sphere` is enough. The cube and the glass pane ask for the same `builtin/cube` and share it, as before.

**The instanced cubes keep `Mesh::CreateCube()`.** In **Chapter 35** we linked the buffer with their matrices to the vertex array of the mesh. If we did that with `builtin/cube`, we would change the mesh of every cube in the program. A mesh that you want to change must belong to you alone.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		section("Quality", &Sandbox::DrawQuality, true);
 		section("Comparison", &Sandbox::DrawComparison);
 		section("Scene Objects", &Sandbox::DrawSceneObjects);
+		section("Assets", &Sandbox::DrawAssets);
 		section("Lighting", &Sandbox::DrawLighting);
 		section("Scene Controls", &Sandbox::DrawSceneControls);
 		section("Skybox", &Sandbox::DrawSkybox);
...
 		// Add new objects
 		if (uiManager.Button("Add Pyramid"))
 		{
-			const entt::entity newEntity = m_Scene.Add(m_PyramidMesh, "Pyramid " + std::to_string(m_NextObjectID++));
+			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/pyramid"), "Pyramid " + std::to_string(m_NextObjectID++));
 			registry.emplace<Spin>(newEntity);
 			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f, 4.0f, 2.0f);
 			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_Damask;
...
 		uiManager.SameLine();
 		if (uiManager.Button("Add Cube"))
 		{
-			const entt::entity newEntity = m_Scene.Add(m_CubeMesh, "Cube " + std::to_string(m_NextObjectID++));
+			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Cube " + std::to_string(m_NextObjectID++));
 			registry.emplace<Spin>(newEntity);
 			registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(2.0f);
 			registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_Wicker;
 		}
-		if (m_DuckMesh)
+		uiManager.SameLine();
+		if (uiManager.Button("Add Duck"))
 		{
-			uiManager.SameLine();
-			if (uiManager.Button("Add Duck"))
+			// Reads the file only if nobody has loaded the duck before (Chapter 56)
+			if (auto duck = VizEngine::Assets::GetModel(DuckFile); duck && duck->IsValid())
 			{
-				const entt::entity newEntity = m_Scene.Add(m_DuckMesh, "Duck " + std::to_string(m_NextObjectID++));
+				const entt::entity newEntity = m_Scene.Add(duck->GetMeshes()[0], "Duck " + std::to_string(m_NextObjectID++));
 				registry.emplace<Spin>(newEntity);
 				registry.get<VizEngine::Transform>(newEntity).Scale = glm::vec3(0.02f);
-				registry.get<VizEngine::MeshRenderer>(newEntity).Surface = m_DuckMaterial;
+				registry.get<VizEngine::MeshRenderer>(newEntity).Surface = duck->GetMaterialForMesh(0);
 			}
 		}
 		uiManager.SameLine();
 		if (uiManager.Button("Add Sphere"))
 		{
-			const entt::entity newEntity = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
+			const entt::entity newEntity = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/sphere"), "Sphere " + std::to_string(m_NextObjectID++));
 			registry.emplace<Spin>(newEntity);
 			auto& surface = registry.get<VizEngine::MeshRenderer>(newEntity).Surface;
 			surface.BaseColor = glm::vec4(0.8f, 0.2f, 0.2f, 1.0f);
...
 		uiManager.SliderFloat("Outline Scale", &m_OutlineScale, 1.01f, 1.3f);
 	}

+	// What is loaded, and how many pointers to it exist (Chapter 56)
+	void DrawAssets(VizEngine::UIManager& uiManager)
+	{
+		uiManager.Text("Users  ID");
+		for (const auto& asset : VizEngine::Assets::GetList())
+			uiManager.Text("%5ld  %s", asset.Users, Shorten(asset.ID).c_str());
+
+		if (uiManager.Button("Remove Unused"))
+			VizEngine::Assets::RemoveUnused();
+	}
+
+	// The end of a long ID, with the name of the file, says more than its beginning
+	static std::string Shorten(const std::string& id)
+	{
+		const size_t length = 40;
+		return id.size() <= length ? id : "..." + id.substr(id.size() - (length - 3));
+	}
+
 	// One line for the entity, and one for everything below it (Chapter 53)
 	void DrawBranch(VizEngine::UIManager& uiManager, entt::entity entity, int depth)
 	{
...
 		if (auto* object = registry.try_get<VizEngine::MeshRenderer>(entity))
 		{
 			uiManager.Separator();
+			const std::string mesh = VizEngine::Assets::FindID(object->MeshPtr);
+			uiManager.Text("Mesh: %s", mesh.empty() ? "(no ID)" : Shorten(mesh).c_str());
 			uiManager.Text("Material");
 			DrawPresets(uiManager, object->Surface);
 			uiManager.ColorEdit4("Color", &object->Surface.BaseColor.x);
```

The buttons ask for their mesh when you click. "Add Duck" is always there now. If the duck is loaded, it costs nothing. If it is not, the program reads the file at this moment, and you may notice a short stop.

The new section draws one line for each asset. The paths of the samples are longer than the window, so `Shorten()` cuts them at the front. `%5ld` writes a `long` with a width of five characters.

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

1. **The picture** is the same as in **Chapter 55b**. We only changed who owns what.
2. **The list.** Open the section "Assets":

   ![The section Assets: a table with the number of users and the ID of each asset. Three models, four shapes and twelve textures, and the button Remove Unused](../images/56-list.png)

   The cube has two users, "Cube" and "Glass Pane". The duck has two as well, but this is one duck, with a pointer to its mesh and one to its texture. Most textures have two: one from the object, and one from a member such as `m_Marble`, which the buttons and presets use. The images with occlusion, roughness and metal are in two places of each material, so some of them have four. In "Scene Objects", select an object: above its material, you see the ID of its mesh.
3. **More ducks.** Click "Add Duck" two times and give the new ducks other positions. There are three ducks in the scene, and still one line in the list, now with six users. The picture shows them from behind the scene:

   ![Three yellow ducks next to each other. At the left, the section Assets shows six users for Duck.glb](../images/56-users.png)

4. **No ducks.** Select each duck and click "Delete Object". The model has no users, but it is still loaded. "Remove Unused" frees it:

   | Before "Remove Unused" | After |
   |---|---|
   | ![The first lines of the list. Duck.glb has 0 users](../images/56-unused-before.png) | ![The same lines without Duck.glb](../images/56-unused-after.png) |

   "Add Duck" loads it again. You can see it in the log.
5. **A missing file.** In `OnCreate()`, change `wicker_basecolor.png` to `wicker_basecolour.png`:

   ![The cube is pink where it was brown, and still has the bumps of the wicker](../images/56-missing.png)

   The log has two lines about it: one from `Texture`, with the place on the disk, and one from `Assets`, with the ID. Undo the change.

---

## What does it cost?

Measured with the water bottle in a debug build, on our computer:

| | Time |
|---|---|
| `Model::LoadFromFile()`, every time | 337 ms |
| `Assets::GetModel()`, if the model is loaded | 0.005 ms |

The bottle has four textures with 2048 x 2048 pixels. With their mipmaps, a second copy would need about 85 MB on the GPU. We calculated this number and did not measure it.

0.005 ms is little, but it is not nothing: each call cleans a path and compares texts. With 1000 objects, that would be 5 ms in each frame. So ask once, and keep the pointer in the component. That is what `MeshRenderer` does.

---

## Limits of the Method

- **If you rename or move a file, its ID changes.** Everything that uses the old name gets a pink texture or no mesh.
- **A new export can change the numbers in a glTF file.** If somebody adds a mesh in front of the others, `#mesh/0` is another mesh.
- **Unused textures of a glTF file are not loaded.** The loader reads only what a material needs, so `#texture/3` can be pink although the file contains it.
- **Every object still has its own copy of its material.** The copy is small, because the textures are shared. But if you change the gold of one sphere, the other ones do not change.
- **Loading stops the program** until the file is read and the data is on the GPU.
- **Everything runs on the main thread.** The lists are not protected against two threads.
- **There is no limit for the memory.** If you never call `RemoveUnused()`, everything stays.
- **Shaders are not in `Assets`.** A program object keeps the values of its uniforms, so two users of one shader would see the values of each other.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| A pink surface | The file of the texture is missing | Look for `There is no texture` in the log |
| An object is in the list of the scene, but not in the picture | Its mesh is missing | Look for `There is no mesh` in the log |
| The file is there now, but the surface is still pink | The object still has the pink texture, and "Remove Unused" keeps what is in use | Start the program again |
| Two groups of instanced cubes appear at the same places | Both linked their buffer to `builtin/cube`, and the last one wins | Use `Mesh::CreateCube()` for a mesh that you change |
| A model stays after "Remove Unused" | Somebody still has a pointer to a mesh or a texture, perhaps a material that you copied | Look at the number of its users |
| OpenGL errors or a crash after the window has closed | Assets are destroyed after the context | Call `Assets::Clear()` in `Engine::Shutdown()`, before the window is reset |
| A file is loaded twice | `assets/Duck.glb` and `assets/duck.glb`, on Windows | Write the name exactly as it is on the disk |
| The program becomes slow with many objects | `GetMesh()` or `FindID()` in every frame | Ask once and keep the pointer |

---

## Milestone

**Chapter 56 Complete — Asset Manager**

At this point, your engine has:

**One place that loads files.** Each model, mesh and texture is in the memory once, however many objects use it.

**A name for everything**, also for the parts of a glTF file and for the shapes of the engine, and a way back from the object to its name.

**A clear answer for missing files**: pink, or nothing, and a report in the log.

**A list of what is loaded**, with the number of users and a button that cleans up.

**Four more tests.**

---

## Exercises

1. **How much memory?** Show an estimate of the memory next to each texture and each model in the list of the assets, and the sum below. The memory of a model is the sum of its textures. Width times height times 4 bytes is enough, and the mipmaps add a third. *Check:* add a second copy of a model. The sum must not change.
2. **Did you mean ...?** If a file is missing, look for a file in the same folder whose name differs only in upper and lower case, and write it into the log. *Check:* ask for the duck as `duck.glb` instead of `Duck.glb`. On Windows the file is found anyway, so there you need another test.

---

## What's Next

Meshes and textures are shared now. Materials are not: each object has its own copy, and nobody can give it a name.

**Chapter 56b: Shared Materials** makes them assets too, with files of their own, and tells the engine which textures contain colors and which contain numbers.

> **Next:** [Chapter 56b: Shared Materials](56b_SharedMaterials.md)

> **Previous:** [Chapter 55b: Settings and Quality Levels](55b_SettingsAndQualityLevels.md)

> **Index:** [Table of Contents](INDEX.md)
