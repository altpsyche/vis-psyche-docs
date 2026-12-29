\newpage

# Chapter 70c: Values of Materials

It has rained, and the road of the street should shine. The inspector shows which material the road has, but not one value of it. In this chapter, it shows all of them. It also says which other objects will change too, and Save writes the new values to the place that they come from.

---

## Introduction

Since **Chapter 70**, you can give an entity another material. To change the material itself, you have to open its file in a text editor.

Two things are missing for this in the inspector:

1. **Types of values.** A material has a color with alpha, five textures, and a mode for transparent surfaces. None of them can be a field yet.
2. **A place for them.** The inspector shows components of entities, and it writes into the scene. A material is no component. The brick of a wall is in `facade_brick.material`, the bulb of a street lamp is inside of `street_lamp.prefab`, and other scenes use both.

The second one is the harder one. If the editor writes only the scene when you save, the road looks right until you open the scene again. If it writes the material with each movement of the mouse, a short try changes all scenes that use it.

**This chapter's solution** describes the values of a material with the same fields as a component. The engine remembers what the file of each material said, so it can tell which ones have changed. The editor saves them together with the scene.

The idea to keep from this chapter:

> **A material belongs to nobody in the scene. Whoever changes it has to know where it lives and who shares it.**

---

## What We're Building

![The editor with the street at night. A wall of the first house is selected. Below Mesh Renderer, the inspector has a section Material: facade_brick with the path of its file, the line Used by 14 entities, a button Make Unique, and the values. The textures have small pictures](../images/70c-material.png)

| Class / File | Description |
|---|---|
| **ComponentRegistry** update | Fields for a color with alpha, a texture and the alpha mode. |
| **MaterialFile** update | `GetMaterialType()` describes the values of a material. |
| **Assets** update | Which materials have other values than their files. Saves them, or brings the old values back. |
| **Texture** update | `GetPictureID()` for showing a texture in ImGui. |
| **FieldEditing** update | A value that belongs to the material of an entity. |
| **MaterialEditing** | Where a material lives, who shares it, and a copy that nobody shares. |
| **SceneDocument** and **Recovery** update | Changed materials belong to what is not saved. |
| **InspectorPanel** update | A section for the material. |

---

## Background

### Three places

A material can be saved in three places, and one that nobody can write to:

| Place | Example | Who shares it |
|---|---|---|
| A material file | `facade_brick.material` | Each entity in each scene that uses the file |
| A prefab file | The bulb in `street_lamp.prefab` | All copies of the prefab |
| The scene file | After **Make Unique** | The entities of this scene that point to it |
| A glTF file | The metal of the street lamp | Everybody who uses the model |

We do not write glTF files. They come from another program, and the next export would overwrite our changes. So the values of such a material are gray, and the editor offers a copy.

The third place needs no work. Since **Chapter 59**, the text of a scene contains all materials without a file, so a new value there is a change of the scene.

### What has changed?

**Chapter 67e** has answered this question for scenes. We do not note each change. We keep the text of the last saving, and compare. A value that goes back to its old number is no change any more, and code that changes a material without telling anybody is found too.

It works for materials in the same way:

```mermaid
flowchart LR
    F["File"] -->|"load"| M["Material in memory"]
    F -->|"load"| T["Remembered text"]
    M <-->|"different?"| T
    M -->|"SaveMaterials()"| F
    T -->|"RevertMaterials()"| M
```

### One value, many entities

In **Chapter 70**, a change goes to a list of entities. You select three walls, and drag their roughness. Two of them share a material.

The entities stay the target. Each value is found by way of the material of its entity. So the shared material gets its new number twice. That does no harm, because dragging counts from the value at the start and not from the last one. Both times, it is the same number.

---

## Step 1: A Material as Fields

A field points to one value of a component, and `FieldValue` lists the types that are possible. Three new ones come at the end.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff

 #include "VizEngine/Core.h"
 #include "VizEngine/Core/Behaviour.h"
+#include "VizEngine/Core/Material.h"
 #include "VizEngine/Core/Messages.h"
 #include "glm.hpp"
 #include <entt/core/type_info.hpp>
...
 namespace VizEngine
 {
 	class Mesh;
-	struct Material;
 	class Sky;

 	// Points to one field of one component. These are the types that a field can have
 	using FieldValue = std::variant<float*, int*, bool*, std::string*, glm::vec3*,
-		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*, entt::entity*, MessageName*>;
+		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*, entt::entity*, MessageName*,
+		glm::vec4*, std::shared_ptr<Texture>*, Material::AlphaMode*>;  // Chapter 70c: a vec4 is a color with alpha

 	// Limits for the mouse in the inspector. Code and files can set other values
 	struct FieldRange
...
 		std::vector<std::string> Choices = {};  // Names for the values 0, 1, 2... of an int (Chapter 58b)
 		std::string Help = {};  // Appears under the mouse (Chapter 67c)
 		bool IsMaterial = false;  // In a file, it can be the number of a material (Chapter 69d)
+		TextureUse Use = TextureUse::Data;  // Of a texture (Chapter 70c)
 	};

 	// A function of a behaviour that gets a message (Chapter 66b)
...
 			return *this;
 		}

+		// The same image can be a color or data. Loading has to know which (Chapter 56b)
+		ComponentBuilder& Texture(const std::string& name, std::shared_ptr<VizEngine::Texture> Component::* member, TextureUse use)
+		{
+			Field(name, member);
+			m_Type.Fields.back().Use = use;
+			return *this;
+		}
+
 		// A number that stands for one of these names. Files contain the name (Chapter 58b)
-		ComponentBuilder& Choice(const std::string& name, int Component::* member, const std::vector<std::string>& choices)
-		{
+		template <typename Value, typename Owner>
+		ComponentBuilder& Choice(const std::string& name, Value Owner::* member, const std::vector<std::string>& choices)
+		{
+			static_assert(std::is_same_v<Value, int> || std::is_same_v<Value, Material::AlphaMode>, "Only a number or the mode of a material can have names");
 			Field(name, member);
 			m_Type.Fields.back().Choices = choices;
 			return *this;
```

**The alpha mode is an `enum class`.** `Choice()` wanted an `int` until now. It would be easy to cast the pointer, but C++ does not allow us to read an enum through a pointer to `int`. As a type of its own, each place that works with fields has to say what it does with it, and the compiler finds those that do not.

**`Choice()` gets a second template parameter**, the owner of the member. `Field()` has it already. Without it, `HierarchyOptions` does not compile, because its `Order` is in the struct that it inherits from.

**A texture knows what it is for.** The same image can be loaded as a color or as data (**Chapter 56b**). A list of files cannot tell, but the field can.

The file format of a component needs to know the new types too:

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 			Object[Field.Name] = { numbers.x, numbers.y, numbers.z };
 		}

+		// Chapter 70c
+		void operator()(const glm::vec4* value) const { Object[Field.Name] = { value->r, value->g, value->b, value->a }; }
+		void operator()(const Material::AlphaMode* value) const { Object[Field.Name] = Field.Choices[static_cast<int>(*value)]; }
+
 		// The ID of the other entity (Chapter 59). No entry if there is none, or if it was deleted
 		void operator()(const entt::entity* value) const
 		{
...
 				VP_CORE_WARN("\"{}\" points to an entity that is not saved", Field.Name);
 		}

-		template <typename Asset>  // Mesh, Material or Sky
+		template <typename Asset>  // Mesh, Material, Sky or Texture
 		void operator()(const std::shared_ptr<Asset>* value) const
 		{
 			if (!*value) return;
...
 			if (Entry.is_string()) *value = Assets::GetSky(Entry.get<std::string>());
 			else if (Entry.is_null()) *value = nullptr;
 			else Warn("the ID of a sky");
+		}
+
+		// Chapter 70c
+		void operator()(std::shared_ptr<Texture>* value) const
+		{
+			if (Entry.is_string()) *value = Assets::GetTexture(Entry.get<std::string>(), Field.Use);
+			else if (Entry.is_null()) *value = nullptr;
+			else Warn("the ID of a texture");
+		}
+
+		void operator()(glm::vec4* value) const
+		{
+			if (!Entry.is_array() || Entry.size() != 4 ||
+				!std::all_of(Entry.begin(), Entry.end(), [](const json& number) { return number.is_number(); }))
+			{
+				Warn("a list of 4 numbers");
+				return;
+			}
+			*value = glm::vec4(Entry[0].get<float>(), Entry[1].get<float>(), Entry[2].get<float>(), Entry[3].get<float>());
+		}
+
+		void operator()(Material::AlphaMode* value) const
+		{
+			const auto& choices = Field.Choices;
+			const auto choice = Entry.is_string() ? std::find(choices.begin(), choices.end(), Entry.get<std::string>()) : choices.end();
+			if (choice != choices.end()) *value = static_cast<Material::AlphaMode>(choice - choices.begin());
+			else Warn("one of the names in the list");
 		}

 		void operator()(entt::entity* value) const
```

And so does the simple inspector in the Sandbox (**Chapter 58**):

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff
 			std::string id = Assets::FindID(*value);
 			if (UI.InputID(Field.Name.c_str(), id))
 				*value = Assets::GetSky(id);  // No sky for an empty text (Chapter 58b)
+		}
+
+		// Chapter 70c
+		void operator()(glm::vec4* value) const { UI.ColorEdit4(Field.Name.c_str(), &value->x); }
+
+		void operator()(std::shared_ptr<Texture>* value) const
+		{
+			std::string id = Assets::FindID(*value);
+			if (UI.InputID(Field.Name.c_str(), id))
+				*value = id.empty() ? nullptr : Assets::GetTexture(id, Field.Use);
+		}
+
+		void operator()(Material::AlphaMode* value) const
+		{
+			std::vector<const char*> names;
+			for (const std::string& choice : Field.Choices)
+				names.push_back(choice.c_str());
+			int current = static_cast<int>(*value);
+			if (UI.Combo(Field.Name.c_str(), &current, names.data(), static_cast<int>(names.size())))
+				*value = static_cast<Material::AlphaMode>(current);
 		}

 		// All entities that have a name (Chapter 59)
```

Now we can describe a material:

**Update `VizEngine/src/VizEngine/Core/MaterialFile.h`:**

```diff
 namespace VizEngine
 {
 	struct Material;
+	struct ComponentType;

 	/**
 	 * Read a file. A value that is missing or makes no sense keeps its default, and the log says why.
...
 	 * @return False if that is not possible
 	 */
 	VizEngine_API bool SaveMaterial(const std::filesystem::path& file, const Material& material);
+
+	/**
+	 * The values of a material, described like the fields of a component (Chapter 70c).
+	 * It is no component, so only Name and Fields are filled in. ComponentField::Get takes a Material*.
+	 */
+	VizEngine_API const ComponentType& GetMaterialType();
 }
```

**Update `VizEngine/src/VizEngine/Core/MaterialFile.cpp`:**

```diff

 #include "MaterialFile.h"
 #include "Assets.h"
+#include "ComponentRegistry.h"
 #include "JsonFiles.h"
 #include "Material.h"
 #include "Paths.h"
...
 {
 	// The words in the file, in the order of the enum
 	static const char* const s_AlphaNames[] = { "Opaque", "Mask", "Blend" };
+
+	const ComponentType& GetMaterialType()
+	{
+		static const ComponentType s_Type = []
+		{
+			ComponentType type;
+			type.Name = "Material";
+			ComponentBuilder<Material>(type)
+				.Field("BaseColor", &Material::BaseColor).Help("Multiplied with the texture. An alpha below 1 makes the surface transparent, except for Mask")
+				.Field("Metallic", &Material::Metallic, { 0.0f, 1.0f })
+				.Field("Roughness", &Material::Roughness, { 0.0f, 1.0f })
+				.Field("AO", &Material::AO, { 0.0f, 1.0f }).Help("How much ambient light arrives")
+				.Field("Emissive", &Material::EmissiveFactor, { 0.0f, 100.0f, 0.05f }).Help("Light that the surface sends out. It does not light other objects")
+				.Choice("AlphaMode", &Material::Alpha, { std::begin(s_AlphaNames), std::end(s_AlphaNames) }).Help("Mask cuts holes, Blend lets the background through")
+				.Field("AlphaCutoff", &Material::AlphaCutoff, { 0.0f, 1.0f }).Help("Only for Mask: below this alpha, there is a hole")
+				.Field("DoubleSided", &Material::DoubleSided)
+				.Texture("BaseColorTexture", &Material::BaseColorTexture, TextureUse::Color)
+				.Texture("MetallicRoughnessTexture", &Material::MetallicRoughnessTexture, TextureUse::Data).Help("Green: roughness. Blue: metallic. Multiplied with the two values")
+				.Texture("NormalTexture", &Material::NormalTexture, TextureUse::Data)
+				.Texture("OcclusionTexture", &Material::OcclusionTexture, TextureUse::Data).Help("Red: how much ambient light arrives")
+				.Texture("EmissiveTexture", &Material::EmissiveTexture, TextureUse::Color).Help("Multiplied with Emissive, so it needs a value above 0");
+			return type;
+		}();
+		return s_Type;
+	}

 	// Reads the entries of one file. As in Settings.cpp, each function changes the value only if the entry makes sense
 	struct MaterialReader
```

**It is not registered.** `ComponentRegistry` contains what an entity can have. If a material was in it, **Add Component** would offer one. Options of the editor use the same trick (**Chapter 67c**).

**The files stay as they are.** They have keys such as `baseColor`, and they limit each number to what makes sense. The fields are only for the inspector.

`EditorCore` still compiles. The panels of the editor do not until Step 6, because their widgets have to draw the new types. That is the compiler doing its work.

---

## Step 2: What Has Changed

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 		 * Write a material to a file. The path becomes its ID (Chapter 56b).
 		 */
 		static bool SaveMaterial(const std::shared_ptr<Material>& material, const std::string& path);
+
+		// ----- Changed materials (Chapter 70c). A file is a material file, or a prefab with materials inside -----
+
+		/** Files whose materials have other values in memory. Compares all of them, so not for each frame. RemoveUnused() forgets those that nobody uses. */
+		static std::vector<std::string> GetChangedMaterials();
+
+		/** Write the changed values into this file. In a prefab, everything else stays as it is. */
+		static bool SaveMaterials(const std::string& path);
+
+		/** The materials get the values of the file again. */
+		static void RevertMaterials(const std::string& path);

 		/**
 		 * Never nullptr: a pink texture shows where a file is missing.
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff

 #include <charconv>
 #include <cmath>
+#include <fstream>
 #include <map>
 #include <optional>
 #include <set>
...

 	static std::map<std::string, std::shared_ptr<const Prefab>> s_Prefabs;  // Also missing ones (Chapter 60)

+	// What the materials of a file were when we read or wrote it for the last time (Chapter 70c)
+	static std::map<std::string, json> s_SavedMaterials;
+	static void RememberMaterials(const std::string& path);
+
 	// The files behind s_Materials, s_Textures and s_Prefabs (Chapter 57)
 	struct WatchedFile
 	{
...
 		{
 			WatchedFile& watched = Watch(file);
 			if (LoadMaterial(Paths::Resolve(file), *material))
-				return s_Materials[key] = material;
+			{
+				s_Materials[key] = material;
+				RememberMaterials(key);
+				return material;
+			}
 			watched.IsBroken = true;
 		}
 		else if (const auto model = GetModel(file))
...
 		// We know what is in it, so start again with the time it has now (Chapter 57)
 		s_Files.erase(clean);
 		Watch(clean);
+		RememberMaterials(clean);
 		return true;
 	}

...
 		watched.IsBroken = !ReadPrefab(Paths::Resolve(key), *prefab);
 		if (watched.IsBroken) *prefab = missing;
 		SetPrefab(prefab);
+		RememberMaterials(key);
 		return prefab;
+	}
+
+	// =========================================================================
+	// Changed materials (Chapter 70c)
+	// =========================================================================
+
+	// One for a material file, all that are inside for a prefab
+	static std::vector<std::shared_ptr<Material>> FindMaterials(const std::string& path)
+	{
+		if (const auto prefab = s_Prefabs.find(path); prefab != s_Prefabs.end()) return prefab->second->Materials;
+		if (const auto material = s_Materials.find(path); material != s_Materials.end()) return { material->second };
+		return {};
+	}
+
+	static json WriteMaterials(const std::string& path)
+	{
+		json list = json::array();
+		for (const auto& material : FindMaterials(path)) list.push_back(WriteMaterial(*material));
+		return list;
+	}
+
+	static void ReadMaterials(const std::string& path, const json& list)
+	{
+		const auto materials = FindMaterials(path);
+		for (size_t i = 0; i < materials.size() && i < list.size(); i++)
+		{
+			Material material;  // A new one, because a texture that is not in the text is no texture
+			material.Name = materials[i]->Name;
+			ReadMaterial(list[i], path, material);
+			*materials[i] = std::move(material);
+		}
+	}
+
+	static void RememberMaterials(const std::string& path)
+	{
+		s_SavedMaterials[path] = WriteMaterials(path);
+	}
+
+	static bool HasChangedMaterials(const std::string& path)
+	{
+		const auto saved = s_SavedMaterials.find(path);
+		return saved != s_SavedMaterials.end() && saved->second != WriteMaterials(path);
+	}
+
+	std::vector<std::string> Assets::GetChangedMaterials()
+	{
+		std::vector<std::string> paths;
+		for (const auto& [path, saved] : s_SavedMaterials)
+			if (HasChangedMaterials(path)) paths.push_back(path);
+		return paths;
+	}
+
+	bool Assets::SaveMaterials(const std::string& path)
+	{
+		if (!HasChangedMaterials(path)) return true;
+		const bool isPrefab = s_Prefabs.contains(path);
+		json root;
+		std::ifstream stream(Paths::Resolve(path));
+		if (isPrefab ? !ReadRoot(Paths::Resolve(path), root) : (root = json::parse(stream, nullptr, false)).is_discarded())
+		{
+			VP_CORE_ERROR("{} cannot be read, so its materials are not saved", path);
+			return false;
+		}
+		stream.close();
+
+		// Only the values that have changed. Somebody can have written the rest by hand
+		const json& saved = s_SavedMaterials[path];
+		const json now = WriteMaterials(path);
+		for (size_t i = 0; i < now.size(); i++)
+		{
+			if (now[i] == saved[i]) continue;
+			json* entry = !isPrefab ? &root : root["Materials"].is_array() && i < root["Materials"].size() ? &root["Materials"][i] : nullptr;
+			if (!entry || !entry->is_object())
+			{
+				VP_CORE_ERROR("{} does not have the materials any more that it had when it was loaded", path);
+				return false;
+			}
+			for (const auto& [key, value] : now[i].items())
+				if (value != saved[i].value(key, json())) (*entry)[key] = value;
+			for (const auto& [key, value] : saved[i].items())
+				if (!now[i].contains(key)) entry->erase(key);  // A texture that is gone
+		}
+		if (!WriteJson(Paths::Resolve(path), root)) return false;
+		s_Files.erase(path);  // We know what is in it (Chapter 56b)
+		Watch(path);
+		RememberMaterials(path);
+		return true;
+	}
+
+	void Assets::RevertMaterials(const std::string& path)
+	{
+		if (HasChangedMaterials(path)) ReadMaterials(path, s_SavedMaterials[path]);
 	}

 	// =========================================================================
...
 		// Until nothing is left to do, because a prefab can use another one (Chapter 60b)
 		while (std::erase_if(s_Prefabs, [](const auto& entry) { return entry.second.use_count() == 1; }) > 0) {}
 		std::erase_if(s_Materials, [](const auto& entry) { return entry.second.use_count() == 1; });
+		std::erase_if(s_SavedMaterials, [](const auto& entry) { return FindMaterials(entry.first).empty(); });
 		std::erase_if(s_Models, [](const auto& entry) { return !entry.second || CountUsers(entry.second) == 0; });
 		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Textures, [](const auto& entry) { return entry.second.use_count() == 1; });
...
 	void Assets::Clear()
 	{
 		s_Prefabs.clear();
+		s_SavedMaterials.clear();
 		s_Models.clear();
 		s_Meshes.clear();
 		s_Materials.clear();
```

**The key is a file, not a material.** A prefab has a list of materials inside. The user saves files, and the question before closing lists files, so a prefab counts as one.

**`SaveMaterials()` reads the file first** and puts only the changed values into it. If we wrote the whole material, a file with two lines would get all the defaults. Notes that somebody has added would be gone. And in a prefab, the entities are not our business here at all.

**A texture that is gone** has no key in the new text. Then the key has to leave the file too. Otherwise, the texture would be back after loading.

**`ReadMaterials()` starts with a new material** for the same reason. A key that is missing would leave the old texture where it is.

**`FindMaterials()` returns pointers**, and the values are written into the objects that exist. All entities point to these objects, so nobody has to be told.

---

## Step 3: Do Not Lose Them

Three things can throw unsaved values away without asking: a file that is loaded again, a prefab that is written, and a crash.

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 		/** The materials get the values of the file again. */
 		static void RevertMaterials(const std::string& path);

+		/** All changed materials as one text, for a second copy of what is not saved. Empty if there are none. */
+		static std::string WriteChangedMaterials();
+		static void ReadChangedMaterials(const std::string& text);
+
 		/**
 		 * Never nullptr: a pink texture shows where a file is missing.
 		 * @param use If two materials use one image in different ways, it is loaded twice (Chapter 56b)
...

 		/**
 		 * Load every texture, material and prefab again whose file was written. The objects stay the same and
-		 * get new contents, except for prefabs (Chapter 60). If the new file has an error, the old contents stay (Chapter 57).
+		 * get new contents, except for prefabs (Chapter 60). A material with unsaved values keeps them (Chapter 70c). If the new file has an error, the old contents stay (Chapter 57).
 		 * Models and skies are not reloaded.
 		 */
 		static void ReloadChanged();
```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 		if (HasChangedMaterials(path)) ReadMaterials(path, s_SavedMaterials[path]);
 	}

+	std::string Assets::WriteChangedMaterials()
+	{
+		json root = json::object();
+		for (const std::string& path : GetChangedMaterials()) root[path] = WriteMaterials(path);
+		return root.empty() ? "" : root.dump();
+	}
+
+	void Assets::ReadChangedMaterials(const std::string& text)
+	{
+		const json root = json::parse(text, nullptr, false);
+		if (!root.is_object()) return;
+		for (const auto& [path, list] : root.items())
+		{
+			// They have to be loaded first
+			if (path.ends_with(".prefab")) GetPrefab(path);
+			else GetMaterial(path);
+			if (list.is_array()) ReadMaterials(path, list);
+		}
+	}
+
 	// =========================================================================
 	// Reloading (Chapter 57)
 	// =========================================================================
...
 			if (material != s_Materials.end())
 			{
 				Material loaded;
-				if (LoadMaterial(Paths::Resolve(path), loaded))
+				if (!LoadMaterial(Paths::Resolve(path), loaded))
+					file.IsBroken = true;
+				else if (HasChangedMaterials(path))
+				{
+					// Chapter 70c
+					s_SavedMaterials[path] = json::array({ WriteMaterial(loaded) });
+					VP_CORE_WARN("Another program has written {}. Your unsaved values stay", path);
+					continue;
+				}
+				else
+				{
 					*material->second = std::move(loaded);
-				else
-					file.IsBroken = true;
+					RememberMaterials(path);
+				}
 			}

 			// A new object: what a copy has of its own is what differs from the old contents (Chapter 60)
 			if (s_Prefabs.contains(path))
 			{
+				if (HasChangedMaterials(path))
+					VP_CORE_WARN("Another program has written {}. The unsaved values of its materials are lost", path);
 				auto loaded = std::make_shared<Prefab>();
 				loaded->Path = path;
 				if (ReadPrefab(Paths::Resolve(path), *loaded))
+				{
 					SetPrefab(loaded);
+					RememberMaterials(path);
+				}
 				else
 					file.IsBroken = true;
 			}
```

**A material file from another program** (**Chapter 57**) does not replace values that you have not saved. Instead, its contents become the remembered text. So **Back to the File** gives you the new file, and Save writes only your own changes into it.

**For a prefab, the file wins.** Its list of materials can have another order now, and we could not say which value belongs to which. The console says that something was lost.

**The text for a crash** has the same form as the files. `ReadChangedMaterials()` loads each file first, so that the remembered text is the one of the file. Then it puts the unsaved values on top, and they count as changed again.

The prefab is the third one:

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff

 		MaterialMap materials;
 		for (size_t i = 0; i < context.Materials.size(); i++)
+		{
 			materials[context.Materials[i]] = prefab->Materials[i];
+			if (i < known) *prefab->Materials[i] = *context.Materials[i];  // Unsaved values stay unsaved (Chapter 70c)
+		}
 		for (const auto& [part, id] : context.IDs)
 			ReplaceMaterials(registry, part, materials);
 		UpdatePrefabs(scene);
```

`WriteEntries()` (**Chapter 70b**) loads the prefab again after writing one change, and new materials come from the file. You apply the range of a light, and the roughness that you were trying out would jump back. It must not go into the file either, because you did not ask for that. So the new materials take over the values, and they are still not saved.

---

## Step 4: A Picture for ImGui

The field of a texture should show what is in it. ImGui can draw any OpenGL texture, but colors would be too dark.

A base color is stored as sRGB, and the GPU turns it into linear values when a shader reads it (**Chapter 56b**). The renderer needs that, and it turns the result back at the end. ImGui does not. It writes what it reads straight to the window.

A second copy without sRGB would cost as much memory again. OpenGL has something better, a *view*: a second texture object with the same pixels and another format.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
         inline int GetWidth() const { return m_Width; }
         inline int GetHeight() const { return m_Height; }
         inline unsigned int GetID() const { return m_texture; }
+        /**
+         * For ImGui, which writes colors straight to the window (Chapter 70c). It is the same image,
+         * but the GPU does not turn sRGB into linear values. Made at the first call.
+         */
+        unsigned int GetPictureID() const;
+
         inline bool IsCubemap() const { return m_IsCubemap; }
         inline bool IsHDR() const { return m_IsHDR; }

     private:
         unsigned int m_texture;
+        mutable unsigned int m_Picture = 0;
+        unsigned int m_PictureFormat = 0;  // Without sRGB. 0: the texture itself is good enough
         std::string m_FilePath;
         int m_Width, m_Height, m_BPP;
         bool m_IsCubemap = false;
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
 #include "VizEngine/Log.h"
 #include "VizEngine/Core/Paths.h"
 #include "stb_image.h"
+
+#include <algorithm>
+#include <bit>
+#include <utility>

 namespace VizEngine
 {
...
         // OpenGL expects every row to start at a multiple of 4 bytes, but our rows have no padding.
         // With 1 to 3 channels that skews the image, so read tightly packed rows, then restore the default
         glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
-        glTexImage2D(GL_TEXTURE_2D, 0, internalFormat, m_Width, m_Height, 0, dataFormat, GL_UNSIGNED_BYTE, data);
+        // The number of levels is fixed from the beginning. Only such a texture can have a second view (Chapter 70c)
+        const int levels = static_cast<int>(std::bit_width(static_cast<unsigned int>(std::max(m_Width, m_Height))));
+        glTexStorage2D(GL_TEXTURE_2D, levels, internalFormat, m_Width, m_Height);
+        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, m_Width, m_Height, dataFormat, GL_UNSIGNED_BYTE, data);
         glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
         glGenerateMipmap(GL_TEXTURE_2D);
         glBindTexture(GL_TEXTURE_2D, 0);
+        m_PictureFormat = internalFormat == GL_SRGB8_ALPHA8 ? GL_RGBA8 : internalFormat == GL_SRGB8 ? GL_RGB8 : 0;
+    }
+
+    unsigned int Texture::GetPictureID() const
+    {
+        if (m_PictureFormat == 0) return m_texture;
+        if (m_Picture == 0)
+        {
+            const int levels = static_cast<int>(std::bit_width(static_cast<unsigned int>(std::max(m_Width, m_Height))));
+            glGenTextures(1, &m_Picture);
+            glTextureView(m_Picture, GL_TEXTURE_2D, m_texture, m_PictureFormat, 0, levels, 0, 1);
+            glTextureParameteri(m_Picture, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
+        }
+        return m_Picture;
     }

     Texture::Texture(int width, int height, unsigned int internalFormat, unsigned int format, unsigned int dataType)
...
         {
             glDeleteTextures(1, &m_texture);
         }
+        if (m_Picture != 0)
+            glDeleteTextures(1, &m_Picture);
     }

     Texture::Texture(Texture&& other) noexcept
         : m_texture(other.m_texture)
+        , m_Picture(std::exchange(other.m_Picture, 0))
+        , m_PictureFormat(other.m_PictureFormat)
         , m_FilePath(std::move(other.m_FilePath))
         , m_Width(other.m_Width)
         , m_Height(other.m_Height)
...
         {
             if (m_texture != 0)
                 glDeleteTextures(1, &m_texture);
-
+            if (m_Picture != 0)
+                glDeleteTextures(1, &m_Picture);
+
+            m_Picture = std::exchange(other.m_Picture, 0);
+            m_PictureFormat = other.m_PictureFormat;
             m_texture = other.m_texture;
             m_FilePath = std::move(other.m_FilePath);
             m_Width = other.m_Width;
```

**`glTextureView()` needs a texture whose size is fixed.** `glTexImage2D()` can be called again with another size, and a view of it would point to nothing. `glTexStorage2D()` promises that this never happens. In return, it wants to know the number of mipmap levels at once. An image with 1024 pixels has 11 of them: 1024, 512, and so on down to 1. That is the number of binary digits of 1024, and `std::bit_width()` counts them.

**The view is made at the first call**, because most textures never appear in the editor.

---

## Step 5: By Way of the Material

**Update `Editor/src/Core/FieldEditing.h`:**

```diff
 		const VizEngine::ComponentType* Type = nullptr;
 		const VizEngine::ComponentField* Field = nullptr;

-		VizEngine::FieldValue Get(entt::registry& registry, entt::entity entity) const { return Field->Get(Type->Find(registry, entity)); }
+		// For a value of a material: the field of the component that points to the material (Chapter 70c)
+		const VizEngine::ComponentType* Owner = nullptr;
+		const VizEngine::ComponentField* Link = nullptr;
+
+		VizEngine::FieldValue Get(entt::registry& registry, entt::entity entity) const;
+		bool Exists(const entt::registry& registry, entt::entity entity) const { return registry.valid(entity) && (Link ? Owner : Type)->Has(registry, entity); }
 	};

 	/** False if one of them has another value than the main one. */
...

 	/**
 	 * What a new component has there. Makes one each time, because a new build of the game can have other defaults.
-	 * Nothing for entities, meshes, materials and skies: an empty field is no useful default.
+	 * Nothing for entities, meshes, materials, skies and textures: an empty field is no useful default.
 	 */
 	std::optional<StoredValue> GetDefault(const FieldPlace& place);

```

**Update `Editor/src/Core/FieldEditing.cpp`:**

```diff
 namespace Editor
 {
 	using VizEngine::FieldValue;
+
+	FieldValue FieldPlace::Get(entt::registry& registry, entt::entity entity) const
+	{
+		if (!Link) return Field->Get(Type->Find(registry, entity));
+		return Field->Get(std::get<std::shared_ptr<VizEngine::Material>*>(Link->Get(Owner->Find(registry, entity)))->get());
+	}

 	StoredValue ReadValue(const FieldValue& value)
 	{
...
 		for (entt::entity entity : entities)
 		{
 			WriteValue(place.Get(registry, entity), value);
+			if (place.Link) continue;
 			// It does not wait for a missing part any more (Chapter 69d)
 			if (auto* kept = registry.try_get<VizEngine::KeptReferences>(entity)) kept->IDs.erase(place.Type->Name + "." + place.Field->Name);
 		}
...
 	{
 		// A registry of its own, so that no behaviour starts and nobody sees the component
 		entt::registry registry;
+		VizEngine::Material material;  // Chapter 70c
 		const entt::entity entity = registry.create();
-		place.Type->Add(registry, entity);
-		const FieldValue value = place.Get(registry, entity);
+		if (!place.Link) place.Type->Add(registry, entity);
+		const FieldValue value = place.Field->Get(place.Link ? &material : place.Type->Find(registry, entity));
 		return std::visit([&](const auto* pointer) -> std::optional<StoredValue>
 		{
 			using Type = std::remove_cvref_t<decltype(*pointer)>;
-			if constexpr (std::is_arithmetic_v<Type> || std::is_same_v<Type, std::string> || std::is_same_v<Type, glm::vec3> || std::is_same_v<Type, VizEngine::MessageName>)
+			if constexpr (std::is_arithmetic_v<Type> || std::is_same_v<Type, std::string> || std::is_same_v<Type, glm::vec3> || std::is_same_v<Type, glm::vec4>
+				|| std::is_same_v<Type, VizEngine::MessageName> || std::is_same_v<Type, VizEngine::Material::AlphaMode>)
 				return *pointer;
 			else
 				return std::nullopt;
...

 	bool NumberChange::Exists(const entt::registry& registry, size_t entity) const
 	{
-		return registry.valid(m_Entities[entity]) && m_Place.Type->Has(registry, m_Entities[entity]);
+		return m_Place.Exists(registry, m_Entities[entity]);
 	}

 	void NumberChange::Set(entt::registry& registry, size_t entity, double number, bool keepProportions)
```

A `FieldPlace` was a component and a field. For a value of a material, two more pointers say how to get there: the component that has the material, and the field in it. With `MeshRenderer`, `Material` and `Roughness`, `Get()` finds the roughness of a wall.

All other functions ask `Get()`. So dragging, typing a calculation, and the check for different values work for materials without a change.

**`Exists()`** is for a drag during which an entity goes away. The type of the value is no component here, so the owner has to answer.

**Kept references** (**Chapter 69d**) belong to components. A material does not have any.

The lists of files need the images:

**Update `Editor/src/Core/ComponentEditing.h`:**

```diff
 	void ResetComponent(entt::registry& registry, const Entities& entities, const VizEngine::ComponentType& type);

 	/**
-	 * The IDs that a field for a mesh, a material or a sky can have: what is loaded, the shapes of the engine,
-	 * and the files of the project. Other parts of a glTF file appear when the file is loaded.
+	 * The IDs that a field for a mesh, a material, a sky or a texture can have: what is loaded, the shapes of the engine,
+	 * and the files of the project. The use is only for textures (Chapter 70c). Other parts of a glTF file appear when the file is loaded.
 	 */
-	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value);
+	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value, VizEngine::TextureUse use = VizEngine::TextureUse::Data);
 }
```

**Update `Editor/src/Core/ComponentEditing.cpp`:**

```diff
 		}
 	}

-	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value)
+	std::vector<std::string> ListAssets(const VizEngine::FieldValue& value, VizEngine::TextureUse use)
 	{
 		std::set<std::string> ids;
 		// The parts of all glTF files that are loaded
...
 		}
 		else if (std::holds_alternative<std::shared_ptr<VizEngine::Sky>*>(value))
 			addFiles(".hdr");
+		else if (std::holds_alternative<std::shared_ptr<VizEngine::Texture>*>(value))  // Chapter 70c
+		{
+			addParts([&](const std::string& file, const VizEngine::Model& model)
+			{
+				const auto& textures = model.GetTextures(use);
+				for (size_t i = 0; i < textures.size(); i++)
+					if (textures[i]) ids.insert(file + "texture/" + std::to_string(i));  // The model has loaded it for this use
+			});
+			for (const char* ending : { ".png", ".jpg", ".jpeg" }) addFiles(ending);
+		}
 		return { ids.begin(), ids.end() };
 	}
 }
```

A model loads an image as a color or as data, whichever its materials need. The list offers only those that exist for the wanted use.

---

## Step 6: Three Widgets

**Update `Editor/src/Panels/FieldWidgets.h`:**

```diff
 		void DrawValue(glm::vec3* value);
 		void DrawValue(entt::entity* value);
 		void DrawValue(VizEngine::MessageName* value);
+		void DrawValue(glm::vec4* value);
+		void DrawValue(VizEngine::Material::AlphaMode* value);
 		template <typename Asset> void DrawValue(std::shared_ptr<Asset>* value);

 		void DrawNumber(int index, float width);
```

**Update `Editor/src/Panels/FieldWidgets.cpp`:**

```diff
 		ImGui::EndGroup();
 	}

+	// Chapter 70c
+	void FieldWidgets::DrawValue(glm::vec4* value)
+	{
+		glm::vec4 color = *value;
+		if (ImGui::ColorEdit4("##Color", &color.x, ImGuiColorEditFlags_AlphaPreviewHalf)) SetAll(color);
+		if (m_IsMixed)
+			ImGui::SetItemTooltip("The entities have different colors. This is the one of the main entity");
+	}
+
+	void FieldWidgets::DrawValue(VizEngine::Material::AlphaMode* value)
+	{
+		const std::vector<std::string>& choices = m_Place.Field->Choices;
+		if (!ImGui::BeginCombo("##Mode", m_IsMixed ? s_Mixed : choices[static_cast<int>(*value)].c_str())) return;
+		for (int i = 0; i < static_cast<int>(choices.size()); i++)
+		{
+			const auto mode = static_cast<VizEngine::Material::AlphaMode>(i);
+			if (ImGui::Selectable(choices[i].c_str(), !m_IsMixed && mode == *value)) SetAll(mode);
+		}
+		ImGui::EndCombo();
+	}
+
 	// =========================================================================
 	// Switches and texts
 	// =========================================================================
...
 		return { id.substr(name), id.substr(0, name) };
 	}

+	// Files of one set often differ only at the end, such as brick_diff.jpg and brick_rough.jpg (Chapter 70c)
+	static std::string FitEnd(const std::string& text, float width)
+	{
+		if (ImGui::CalcTextSize(text.c_str()).x <= width) return text;
+		size_t start = 0;
+		do
+		{
+			start++;
+			while (start < text.size() && (static_cast<unsigned char>(text[start]) & 0xC0) == 0x80) start++;  // Not inside of a letter
+		} while (start < text.size() && ImGui::CalcTextSize(("..." + text.substr(start)).c_str()).x > width);
+		return "..." + text.substr(start);
+	}
+
 	template <typename Asset>
 	void FieldWidgets::DrawValue(std::shared_ptr<Asset>* value)
 	{
 		constexpr bool isMesh = std::is_same_v<Asset, VizEngine::Mesh>;
 		constexpr bool isMaterial = std::is_same_v<Asset, VizEngine::Material>;
+		constexpr bool isTexture = std::is_same_v<Asset, VizEngine::Texture>;
 		const std::string id = *value ? VizEngine::Assets::FindID(*value) : "";
 		std::string preview = id.empty() ? (*value ? "In the scene" : "None") : ToItem(id).Name;
+		if constexpr (isMaterial)
+			if (*value && id.empty() && !(*value)->Name.empty()) preview = (*value)->Name;  // It can be in a prefab too (Chapter 70c)
 		if (m_IsMixed)
 			preview = s_Mixed;

-		const bool isChosen = m_Picker.Draw("##Asset", preview, [value]
+		if constexpr (isTexture)  // Chapter 70c
+		{
+			const float size = ImGui::GetFrameHeight(), gap = ImGui::GetStyle().ItemInnerSpacing.x;
+			const float width = ImGui::CalcItemWidth() - size - gap;
+			if (*value && !m_IsMixed)
+			{
+				const auto picture = static_cast<ImTextureID>((*value)->GetPictureID());
+				ImGui::Image(picture, ImVec2(size, size));
+				if (ImGui::BeginItemTooltip())
+				{
+					const float side = 16.0f * ImGui::GetFontSize();
+					const float scale = side / static_cast<float>(std::max({ (*value)->GetWidth(), (*value)->GetHeight(), 1 }));
+					ImGui::Image(picture, ImVec2(scale * static_cast<float>((*value)->GetWidth()), scale * static_cast<float>((*value)->GetHeight())));
+					ImGui::Text("%d x %d", (*value)->GetWidth(), (*value)->GetHeight());
+					ImGui::EndTooltip();
+				}
+			}
+			else
+				ImGui::Dummy(ImVec2(size, size));
+			ImGui::SameLine(0.0f, gap);
+			ImGui::SetNextItemWidth(width);
+		}
+
+		preview = FitEnd(preview, ImGui::CalcItemWidth() - ImGui::GetFrameHeight() - 2.0f * ImGui::GetStyle().FramePadding.x);
+		const bool isChosen = m_Picker.Draw("##Asset", preview, [this, value]
 		{
 			std::vector<PickerItem> items;
 			if (!isMaterial) items.push_back({ "None" });  // Each surface needs a material
-			for (const std::string& asset : ListAssets(value)) items.push_back(ToItem(asset));
+			for (const std::string& asset : ListAssets(value, m_Place.Field->Use)) items.push_back(ToItem(asset));
 			return items;
 		}, true);
 		if (!id.empty() && !m_IsMixed)
...
 		}
 		else if constexpr (isMaterial)
 			SetAll(VizEngine::Assets::GetMaterial(name));
+		else if constexpr (isTexture)
+			SetAll(VizEngine::Assets::GetTexture(name, m_Place.Field->Use));
 		else
 			SetAll(VizEngine::Assets::GetSky(name));
 	}
```

**The picture is as high as the row.** That is enough to tell a normal map from a color. Hold the mouse over it for a large one.

**`FitEnd()` cuts the beginning of a long name.** The textures of one set are `modular_factory_facade_brick_diff_1k.jpg`, `..._nor_gl_1k.jpg` and `..._arm_1k.jpg`. ImGui cuts the end, and then all of them look the same. Meshes in glTF files had this problem too.

**A material without a file shows its name.** Until now, the field said "In the scene" for each of them, and for the ones in a prefab this was wrong.

The editor compiles again.

---

## Step 7: Where It Lives, and Who Shares It

`IsPrefabMaterial()` (**Chapter 70b**) knows whether a material is in a prefab. Now we need to know in which one:

**Update `VizEngine/src/VizEngine/Core/Prefab.h`:**

```diff

 	/** True if the material has no file of its own and all copies of this prefab share it. */
 	VizEngine_API bool IsPrefabMaterial(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material);
+
+	/**
+	 * Where the values of a material are saved (Chapter 70c): the ID of the asset, or the path of the prefab around the entity.
+	 * Empty if they are in the scene file.
+	 */
+	VizEngine_API std::string FindMaterialFile(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material);
 }
```

**Update `VizEngine/src/VizEngine/Core/Prefab.cpp`:**

```diff

 	bool IsPrefabMaterial(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material)
 	{
-		if (!Assets::FindID(material).empty()) return false;
+		return Assets::FindID(material).empty() && !FindMaterialFile(scene, entity, material).empty();
+	}
+
+	std::string FindMaterialFile(const Scene& scene, entt::entity entity, const std::shared_ptr<Material>& material)
+	{
+		if (const std::string id = Assets::FindID(material); !id.empty()) return id;
 		for (entt::entity root : GetPrefabCopies(scene, entity))
 		{
-			const auto& materials = scene.GetRegistry().get<PrefabCopy>(root).Source->Materials;
-			if (std::find(materials.begin(), materials.end(), material) != materials.end()) return true;
-		}
-		return false;
+			const Prefab& prefab = *scene.GetRegistry().get<PrefabCopy>(root).Source;
+			if (std::find(prefab.Materials.begin(), prefab.Materials.end(), material) != prefab.Materials.end()) return prefab.Path;
+		}
+		return "";
 	}
 }
```

**Create `Editor/src/Core/MaterialEditing.h`:**

```cpp
// Editor/src/Core/MaterialEditing.h
// Chapter 70c: Values of Materials — where the materials of some entities live, and who shares them.

#pragma once

#include "FieldEditing.h"

#include <VizEngine/Core/Scene.h>

#include <string>
#include <vector>

namespace Editor
{
	struct MaterialInfo
	{
		std::string Name;                // Of the main one
		int Count = 0;                   // How many different ones
		std::vector<std::string> Files;  // Material files and prefabs. Those in the scene file have none
		Entities Users;                  // Everybody in the scene who has one of them
		std::string Fault;               // Why their values cannot be changed. Empty if they can
	};

	/** @param link The field of the owner that points to the material, such as MeshRenderer and Material */
	MaterialInfo DescribeMaterials(VizEngine::Scene& scene, const Entities& entities, const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link);

	/** The entities get copies that belong to the scene. Those that share a material now still do afterwards. */
	void MakeUnique(entt::registry& registry, const Entities& entities, const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link);
}
```

**Create `Editor/src/Core/MaterialEditing.cpp`:**

```cpp
// Editor/src/Core/MaterialEditing.cpp

#include "MaterialEditing.h"

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Prefab.h>

#include <algorithm>
#include <map>
#include <memory>
#include <set>
#include <utility>

namespace Editor
{
	using VizEngine::ComponentField;
	using VizEngine::ComponentType;
	using VizEngine::Material;

	static std::shared_ptr<Material>& GetMaterial(entt::registry& registry, entt::entity entity, const ComponentType& owner, const ComponentField& link)
	{
		return *std::get<std::shared_ptr<Material>*>(link.Get(owner.Find(registry, entity)));
	}

	MaterialInfo DescribeMaterials(VizEngine::Scene& scene, const Entities& entities, const ComponentType& owner, const ComponentField& link)
	{
		entt::registry& registry = scene.GetRegistry();
		MaterialInfo info;
		std::set<std::shared_ptr<Material>> materials;
		std::set<std::string> files;
		for (entt::entity entity : entities)
		{
			const std::shared_ptr<Material>& material = GetMaterial(registry, entity, owner, link);
			if (!material)
			{
				info.Fault = "There is no material";
				return info;
			}
			if (materials.empty()) info.Name = material->Name;
			if (!materials.insert(material).second) continue;

			const std::string file = VizEngine::FindMaterialFile(scene, entity, material);
			if (file.empty()) continue;
			files.insert(file);
			if (file.find('#') != std::string::npos)
				info.Fault = "It is in a glTF file, and the engine does not write those";
			else if (VizEngine::Assets::GetBrokenFiles().contains(file))
				info.Fault = "Its file is missing or has an error";
		}
		info.Count = static_cast<int>(materials.size());
		info.Files = { files.begin(), files.end() };

		std::vector<std::pair<const ComponentType*, const ComponentField*>> links;
		for (const ComponentType& type : VizEngine::ComponentRegistry::GetAll())
			for (const ComponentField& field : type.Fields)
				if (field.IsMaterial) links.emplace_back(&type, &field);
		for (entt::entity entity : registry.view<entt::entity>())
		{
			if (std::any_of(links.begin(), links.end(), [&](const auto& user)
				{ return user.first->Has(registry, entity) && materials.contains(GetMaterial(registry, entity, *user.first, *user.second)); }))
				info.Users.push_back(entity);
		}
		return info;
	}

	void MakeUnique(entt::registry& registry, const Entities& entities, const ComponentType& owner, const ComponentField& link)
	{
		std::map<std::shared_ptr<Material>, std::shared_ptr<Material>> copies;
		for (entt::entity entity : entities)
		{
			std::shared_ptr<Material>& material = GetMaterial(registry, entity, owner, link);
			std::shared_ptr<Material>& copy = copies[material];
			if (!copy && material) copy = std::make_shared<Material>(*material);
			material = copy;
		}
	}
}
```

**Update `Editor/CMakeLists.txt`:**

```diff
     src/Core/LogHistory.h
     src/Core/NamedFiles.cpp
     src/Core/NamedFiles.h
+    src/Core/MaterialEditing.cpp
+    src/Core/MaterialEditing.h
     src/Core/Recovery.cpp
     src/Core/Recovery.h
     src/Core/RenderingOptions.cpp
```

**Each component can have a material**, not only `MeshRenderer`. A component of a game with such a field is found by its description, so it counts as a user, and it gets a section of its own in Step 9.

**`MakeUnique()` makes one copy for each material**, not for each entity. If you select the four parts of a wall that share a brick, they still share one afterwards. In a prefab copy, the new material is a change of the field **Material**, so it has a mark and a way back (**Chapter 70b**).

---

## Step 8: Save Them with the Scene

**Update `Editor/src/Core/SceneDocument.h`:**

```diff
 #include <VizEngine/Core/SceneRuntime.h>

 #include <map>
+#include <memory>
 #include <set>
 #include <string>
 #include <vector>
...
 		/** After loading a text that is in no scene file. The scene counts as changed until it is saved (Chapter 67f). */
 		void MarkUnsaved();

-		/** Looks at the whole scene: about 1 ms for the street with 468 entities (Chapter 69c). Not in each frame. */
+		/** Looks at the whole scene and at all materials: about 1 ms for the street with 468 entities (Chapter 69c). Not in each frame. */
 		void Compare();

 		// The results of the last Compare()
-		bool IsChanged() const { return m_IsChanged; }
+		bool IsChanged() const { return IsSceneChanged() || !m_ChangedMaterials.empty(); }
+		bool IsSceneChanged() const { return m_IsChanged; }  // Without materials (Chapter 70c)
+		const std::vector<std::string>& GetChangedMaterials() const { return m_ChangedMaterials; }  // Material files and prefabs
+		const std::string& GetMaterialText() const { return m_MaterialText; }
 		const std::string& GetText() const { return m_Text; }    // Chapter 67f
 		const PartChangeMap& GetPartChanges() const { return m_PartChanges; }  // Chapter 69c
 		const std::set<std::string>& GetMissingPrefabs() const { return m_MissingPrefabs; }  // Chapter 69d

+		/** All materials get the values of their files again (Chapter 70c). */
+		void RevertMaterials();
+
 		/**
+		 * Also writes the changed materials.
 		 * @param path Such as "assets/scenes/street.scene". It becomes the path of the scene
-		 * @return False if nothing was written. The log says why
+		 * @return False if something was not written. The log says why
 		 */
 		bool Save(const std::string& path);

...
 		bool m_IsChanged = false;
 		PartChangeMap m_PartChanges;  // Chapter 69c
 		std::set<std::string> m_MissingPrefabs;  // Chapter 69d
+
+		// Chapter 70c
+		std::vector<std::string> m_ChangedMaterials;
+		std::string m_MaterialText;
+		std::vector<std::shared_ptr<const void>> m_Kept;  // Nobody else may use a changed material any more. It has to stay until it is saved

 		// Chapter 67f
 		VizEngine::FileWatch m_Watch;
```

**Update `Editor/src/Core/SceneDocument.cpp`:**

```diff

 #include "SceneDocument.h"

+#include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Components.h>
 #include <VizEngine/Core/Light.h>
 #include <VizEngine/Core/Paths.h>
...

 namespace Editor
 {
+	using VizEngine::Assets;
 	using VizEngine::Paths;

 	void SceneDocument::MarkSaved()
...
 		m_Text = std::move(text);
 		m_IsChanged = m_Text != m_Saved;
 		m_MissingPrefabs = VizEngine::GetMissingPrefabs(m_Runtime.GetScene());
+
+		// Chapter 70c
+		m_ChangedMaterials = Assets::GetChangedMaterials();
+		m_MaterialText = Assets::WriteChangedMaterials();
+		m_Kept.clear();
+		for (const std::string& path : m_ChangedMaterials)
+		{
+			if (path.ends_with(".prefab")) m_Kept.push_back(Assets::GetPrefab(path));
+			else m_Kept.push_back(Assets::GetMaterial(path));
+		}
+	}
+
+	void SceneDocument::RevertMaterials()
+	{
+		for (const std::string& path : Assets::GetChangedMaterials()) Assets::RevertMaterials(path);
+		Compare();
 	}

 	bool SceneDocument::Save(const std::string& path)
...
 		if (!VizEngine::SaveScene(Paths::Resolve(path), m_Runtime.GetScene())) return false;
 		m_Runtime.SetScenePath(path);
 		m_WatchedPath.clear();  // This change is our own
+		bool isDone = true;
+		for (const std::string& material : Assets::GetChangedMaterials()) isDone &= Assets::SaveMaterials(material);
 		MarkSaved();
-		return true;
+		return isDone;
 	}

 	// Not the scene in it: git also writes files again that are the same as before
```

**Two kinds of changes.** The star, the question and the crash copy look at both. But if somebody else has written the scene file, only changes of the scene are in danger. `IsSceneChanged()` is for these places.

**`m_Kept` holds what nobody uses any more.** You change the brick, and then delete the wall. `Assets::RemoveUnused()` would throw the material away, and the change with it. The engine does the right thing here, because a game wants its memory back. So the editor, which knows about saving, keeps a pointer. Pointers to materials and to prefabs fit into one list, because it only holds them: a `shared_ptr<const void>` still knows how to delete its object.

**The scene comes first.** If its file cannot be written, the materials are not written either. If a material fails, `Save()` returns false, and the star stays, because the comparison still finds a difference.

**Update `Editor/src/Core/Recovery.h`:**

```diff
 		// What Find() has found
 		const std::string& GetPath() const { return m_Path; }  // Of the scene. Empty if it had no file
 		const std::string& GetText() const { return m_Text; }
+		const std::string& GetMaterialText() const { return m_Materials; }  // For Assets::ReadChangedMaterials() (Chapter 70c)
 		std::string GetAge() const;       // Such as "3 minutes ago"
 		bool IsSceneNewer() const;        // Somebody has written the scene file after the recovery

...
 		std::filesystem::path m_File;
 		std::string m_Path;
 		std::string m_Text;     // Of the last writing, or what Find() has found
+		std::string m_Materials;
 		bool m_IsOurs = false;  // A second editor does not delete the file of the first one
 		double m_Next = 0.0;
 	};
```

**Update `Editor/src/Core/Recovery.cpp`:**

```diff
 	{
 		file.AddGroup("Recovery", *this)
 			.Field("Scene", &Recovery::m_Path)
-			.Field("Text", &Recovery::m_Text);
+			.Field("Text", &Recovery::m_Text)
+			.Field("Materials", &Recovery::m_Materials);
 	}

 	bool Recovery::Find()
...
 	void Recovery::Write(const SceneDocument& document)
 	{
 		if (!Options.Enabled || !document.IsChanged()) return;
-		if (m_IsOurs && document.GetText() == m_Text) return;
+		if (m_IsOurs && document.GetText() == m_Text && document.GetMaterialText() == m_Materials) return;

 		m_Path = document.GetPath();
 		m_Text = document.GetText();
+		m_Materials = document.GetMaterialText();
 		m_IsOurs = true;
 		VizEngine::FieldFile file(m_File);
 		Describe(file);
```

A new roughness does not change the text of the scene, so `Write()` has to compare both texts. Otherwise, the copy for a crash would keep the first value that you have tried.

**Update `Editor/src/SceneFiles.h`:**

```diff

 		/** What is different at the parts of prefab copies. Up to half a second old (Chapter 69c). */
 		const PartChangeMap& GetPartChanges() const { return m_Document.GetPartChanges(); }
+		const std::vector<std::string>& GetChangedMaterials() const { return m_Document.GetChangedMaterials(); }  // Chapter 70c

 	private:
 		enum class Popup { None, Open, SaveAs, Question, Message, Recovery, FileChange };
```

**Update `Editor/src/SceneFiles.cpp`:**

```diff

 #include "SceneFiles.h"

+#include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Paths.h>
 #include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Engine.h>
...
 			RunNext();
 			return;
 		}
-		ShowMessage(path + " cannot be written. The console says why.");
+		ShowMessage("Not everything could be written. The console says why.");
 	}

 	void SceneFiles::WhenSaved(std::function<void()> next)
...
 	{
 		m_Document.Compare();
 		const std::string& path = m_Document.GetPath();
-		const bool isChanged = m_Document.IsChanged();
+		const bool isChanged = m_Document.IsSceneChanged();
+		if (!m_HasRecovery)
+			m_Recovery.Write(m_Document);  // The new code runs for the first time now
 		if (!path.empty() && !isChanged)
 		{
 			m_Opening = path;
 			return "";
 		}

-		if (!m_HasRecovery)
-			m_Recovery.Write(m_Document);  // The new code runs for the first time now
 		m_IsUnsaved = isChanged;
 		return m_Document.GetText();
 	}
...
 		if (!m_Document.HasFileChanged()) return;

 		m_Document.Compare();
-		if (m_Document.IsChanged())
+		if (m_Document.IsSceneChanged())
 			m_ChangedPath = m_Document.GetPath();
 		else
 			Open(m_Document.GetPath());
...
 	void SceneFiles::DrawQuestion()
 	{
 		ImGui::Text("\"%s\" has changes that are not saved.", m_Document.GetName().c_str());
+		if (const auto& materials = m_Document.GetChangedMaterials(); !materials.empty())
+		{
+			ImGui::TextUnformatted("These files have materials with new values:");  // Chapter 70c
+			for (const std::string& path : materials) ImGui::BulletText("%s", path.c_str());
+		}
 		ImGui::Spacing();

 		// Each answer closes the popup. What follows can open another one
...
 		if (ImGui::Button("Don't Save"))
 		{
 			m_Popup = Popup::None;
+			m_Document.RevertMaterials();  // They stay in memory when another scene opens
 			RunNext();
 		}
 		ImGui::SameLine();
...
 		{
 			m_IsUnsaved = true;
 			m_Opening = name;
+			VizEngine::Assets::ReadChangedMaterials(m_Recovery.GetMaterialText());  // Chapter 70c
 			GetRuntime().RestoreScene(m_Recovery.GetText(), path);
 		}
 		else
```

**Don't Save has to do something now.** For a scene, it was enough to open the next one. But `Assets` keeps materials that the next scene uses too, and the bad roughness would come along.

**Restoring starts with the materials.** The scene finds them already loaded, with the unsaved values.

**`KeepScene()`** runs when a new build of the game arrives (**Chapter 67f**). If only a material has changed, the scene can be loaded from its file. The copy for a crash is still written, because the new code can fail.

---

## Step 9: The Section

**Update `Editor/src/Panels/InspectorPanel.h`:**

```diff

 #include "Core/ComponentEditing.h"
 #include "Core/CopyChanges.h"
+#include "Core/MaterialEditing.h"
 #include "Core/SceneEditing.h"
 #include "Core/Selection.h"
 #include "Core/Theme.h"
...
 		InspectorPanel(std::function<void(entt::entity)> show, std::function<void(const ChangeLine&, entt::entity)> apply)
 			: m_Apply(std::move(apply)) { m_Widgets.Show = std::move(show); }

-		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, EditingOptions& editing);
+		void Draw(bool& isOpen, VizEngine::Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, const std::vector<std::string>& changedMaterials, EditingOptions& editing);
 		void DescribeOptions(VizEngine::FieldFile& file);

 		/** The entities are new. */
...
 		std::function<void(const ChangeLine&, entt::entity)> m_Apply;
 		std::map<std::string, Entities> m_Changed;  // Of the shown entities, by the name of the value. New in each frame

+		// Chapter 70c
+		std::vector<std::string> m_ChangedMaterials;  // Files with materials that are not saved
+		bool DrawMaterial(VizEngine::Scene& scene, const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link, const Theme& theme, bool isSearch);
+		void DrawMaterialPlace(VizEngine::Scene& scene, const MaterialInfo& info, bool isChanged, const VizEngine::ComponentType& owner, const VizEngine::ComponentField& link, const Theme& theme);
+		bool DrawSectionHeader(const std::string& name, const std::string& title, bool isSearch);
+
 		FieldWidgets m_Widgets;
 		Entities m_Shown;             // New in each frame. The first one is the main one
 		std::function<void()> m_Next;  // Adds or removes components, when no widget needs them any more
```

**Update `Editor/src/Panels/InspectorPanel.cpp`:**

```diff
 #include "HierarchyPanel.h"
 #include "Icons.h"

+#include <VizEngine/Core/Assets.h>
 #include <VizEngine/Core/Components.h>
+#include <VizEngine/Core/MaterialFile.h>
 #include <VizEngine/Core/Prefab.h>
 #include <VizEngine/Core/SceneFile.h>
 #include <VizEngine/Engine.h>
...
 		list->PopClipRect();
 	}

-	void InspectorPanel::Draw(bool& isOpen, Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, EditingOptions& editing)
+	void InspectorPanel::Draw(bool& isOpen, Scene& scene, const Selection& selection, const Theme& theme, const PartChangeMap& changes, const std::vector<std::string>& changedMaterials, EditingOptions& editing)
 	{
 		m_Widgets.Begin(scene, Options);  // Also if nobody sees the panel, because a change can wait for its end
 		if (!isOpen) return;
...
 		if (const auto main = std::find(m_Shown.begin(), m_Shown.end(), shown.GetMain()); main != m_Shown.end())
 			std::rotate(m_Shown.begin(), main, main + 1);
 		m_Changed = CollectChanges(scene, m_Shown, changes);  // Chapter 70b
+		m_ChangedMaterials = changedMaterials;

 		DrawTop(selection);
 		if (m_Shown.empty())
...
 		{
 			if (type->Name != "Name")  // The header has it
 				hasFound |= DrawSection(scene, *type, theme, isSearch);
+			for (const ComponentField& field : type->Fields)
+				if (field.IsMaterial && !field.Hidden) hasFound |= DrawMaterial(scene, *type, field, theme, isSearch);  // Chapter 70c
 		}
 		if (isSearch)
 		{
...
 		DrawAddList(scene, components);
 	}

-	bool InspectorPanel::DrawSection(Scene& scene, const ComponentType& type, const Theme& theme, bool isSearch)
-	{
-		std::vector<const ComponentField*> fields;
-		const bool isWhole = !isSearch || PassesSearch(type, nullptr);
-		for (const ComponentField& field : type.Fields)
-			if (!field.Hidden && (isWhole || PassesSearch(type, &field))) fields.push_back(&field);
-		if (!isWhole && fields.empty()) return false;
-
+	// The line with the title and the button for the menu "Component"
+	bool InspectorPanel::DrawSectionHeader(const std::string& name, const std::string& title, bool isSearch)
+	{
 		// The state is the same for all entities. It is in the preferences, so it lasts
-		const std::string entry = type.Name + ",";
+		const std::string entry = name + ",";
 		const size_t place = Options.Closed.find(entry);
 		const bool isClosed = place != std::string::npos && (place == 0 || Options.Closed[place - 1] == ',');
-		ImGui::PushID(type.Name.c_str());
 		ImGui::SetNextItemOpen(isSearch || !isClosed);
-		if (HasChange(type.Name))
-			DrawMark(theme);
-		const bool isOpen = ImGui::CollapsingHeader(ToWords(type.Name).c_str(), ImGuiTreeNodeFlags_AllowOverlap);
-		if (IsChanged(type.Name))
+		const bool isOpen = ImGui::CollapsingHeader((title + "###Header").c_str(), ImGuiTreeNodeFlags_AllowOverlap);
+		if (IsChanged(name))
 			ImGui::SetItemTooltip("The prefab does not have this component");
 		if (ImGui::IsItemToggledOpen() && !isSearch)
 		{
...
 		if (ImGui::Button(Icons::Menu, ImVec2(ImGui::GetFrameHeight(), 0.0f)))
 			ImGui::OpenPopup("Component");
 		ImGui::PopStyleColor();
+		return isOpen;
+	}
+
+	bool InspectorPanel::DrawSection(Scene& scene, const ComponentType& type, const Theme& theme, bool isSearch)
+	{
+		std::vector<const ComponentField*> fields;
+		const bool isWhole = !isSearch || PassesSearch(type, nullptr);
+		for (const ComponentField& field : type.Fields)
+			if (!field.Hidden && (isWhole || PassesSearch(type, &field))) fields.push_back(&field);
+		if (!isWhole && fields.empty()) return false;
+
+		ImGui::PushID(type.Name.c_str());
+		if (HasChange(type.Name))
+			DrawMark(theme);
+		const bool isOpen = DrawSectionHeader(type.Name, ToWords(type.Name), isSearch);
 		DrawSectionMenu(scene, type);
 		ImGui::PopID();

...
 		ImGui::TableNextRow();
 		ImGui::TableNextColumn();
 		const std::string name = place.Type->Name + "." + field.Name;
-		const bool isChanged = IsChanged(name);  // Chapter 70b
+		const bool isChanged = !place.Link && IsChanged(name);  // Chapter 70b
 		if (isChanged)
 			DrawMark(theme);
 		ImGui::AlignTextToFramePadding();
...
 		ImGui::TableNextColumn();
 		ImGui::SetNextItemWidth(-(button + gap));
 		m_Widgets.Draw(m_Shown, place);
-		const bool isFromFile = IsFromFile(scene, m_Shown.front(), place.Type->Name) && !IsChanged(place.Type->Name);
+		const bool isFromFile = !place.Link && IsFromFile(scene, m_Shown.front(), place.Type->Name) && !IsChanged(place.Type->Name);
 		if (isChanged)
 		{
 			GoRight(button);
...

 		if (ImGui::BeginPopup("Field"))
 		{
-			if (ImGui::MenuItem("Copy Value", nullptr, false, place.Type->Saved))
+			if (!place.Link && ImGui::MenuItem("Copy Value", nullptr, false, place.Type->Saved))
 				ImGui::SetClipboardText(VizEngine::WriteComponent(scene, m_Shown.front(), place.Type->Name, field.Name).c_str());
-			if (ImGui::MenuItem("Paste Value", nullptr, false, VizEngine::FindComponent(GetClipboard(), field.Name) == place.Type->Name))
+			if (!place.Link && ImGui::MenuItem("Paste Value", nullptr, false, VizEngine::FindComponent(GetClipboard(), field.Name) == place.Type->Name))
 				m_Next = [this, &scene, name = field.Name] { VizEngine::ReadComponent(GetClipboard(), "The clipboard", scene, m_Shown, name); };
 			if (ImGui::MenuItem("Reset to Default", nullptr, false, canReset))
 				SetValue(registry, m_Shown, place, *standard);
-			DrawChangeMenu(scene, name);
+			if (!place.Link)
+				DrawChangeMenu(scene, name);
 			ImGui::EndPopup();
 		}
 		ImGui::PopID();
+	}
+
+	// =========================================================================
+	// Materials (Chapter 70c)
+	// =========================================================================
+
+	// Its values look like those of a component, but they belong to a file that others use too
+	bool InspectorPanel::DrawMaterial(Scene& scene, const ComponentType& owner, const ComponentField& link, const Theme& theme, bool isSearch)
+	{
+		const ComponentType& type = VizEngine::GetMaterialType();
+		std::vector<const ComponentField*> fields;
+		const bool isWhole = !isSearch || PassesSearch(type, nullptr);
+		for (const ComponentField& field : type.Fields)
+			if (isWhole || PassesSearch(type, &field)) fields.push_back(&field);
+		if (fields.empty()) return false;
+
+		const MaterialInfo info = DescribeMaterials(scene, m_Shown, owner, link);
+		ImGui::PushID((owner.Name + "." + link.Name).c_str());
+		const bool isChanged = std::any_of(info.Files.begin(), info.Files.end(), [this](const std::string& file)
+			{ return std::find(m_ChangedMaterials.begin(), m_ChangedMaterials.end(), file) != m_ChangedMaterials.end(); });
+		const std::string title = info.Count == 0 ? "Material" : info.Count == 1 ? "Material: " + info.Name : std::to_string(info.Count) + " Materials";
+		const bool isOpen = DrawSectionHeader(type.Name, title, isSearch);
+		if (ImGui::BeginPopup("Component"))
+		{
+			if (ImGui::MenuItem("Make Unique", nullptr, false, info.Count > 0))
+				m_Next = [this, &scene, &owner, &link] { MakeUnique(scene.GetRegistry(), m_Shown, owner, link); };
+			if (ImGui::MenuItem("Back to the File", nullptr, false, isChanged))
+				m_Next = [files = info.Files] { for (const std::string& file : files) VizEngine::Assets::RevertMaterials(file); };
+			ImGui::SetItemTooltip("Throw away the values that are not saved");
+			ImGui::EndPopup();
+		}
+		if (isOpen)
+			DrawMaterialPlace(scene, info, isChanged, owner, link, theme);
+		ImGui::PopID();
+
+		if (isOpen && info.Count > 0 && ImGui::BeginTable("Fields", 2, ImGuiTableFlags_Resizable | ImGuiTableFlags_NoBordersInBody))
+		{
+			ImGui::TableSetupColumn("Label", ImGuiTableColumnFlags_WidthStretch, 0.36f);
+			ImGui::TableSetupColumn("Value", ImGuiTableColumnFlags_WidthStretch, 0.64f);
+			ImGui::PushID((owner.Name + "." + link.Name).c_str());
+			ImGui::BeginDisabled(!info.Fault.empty());
+			for (const ComponentField* field : fields)
+				DrawField(scene, { &type, field, &owner, &link }, theme);
+			ImGui::EndDisabled();
+			ImGui::PopID();
+			ImGui::EndTable();
+		}
+		return true;
+	}
+
+	// Where the values are saved, and who else gets them
+	void InspectorPanel::DrawMaterialPlace(Scene& scene, const MaterialInfo& info, bool isChanged, const ComponentType& owner, const ComponentField& link, const Theme& theme)
+	{
+		if (info.Count == 0)
+		{
+			ImGui::TextDisabled("%s", info.Fault.c_str());
+			return;
+		}
+		const std::string place = info.Files.empty() ? "In the scene" : info.Files.size() == 1 ? info.Files[0] : std::to_string(info.Files.size()) + " files";
+		ImGui::PushStyleColor(ImGuiCol_Text, ToColor(theme.DimText));
+		ImGui::TextWrapped("%s%s", place.c_str(), isChanged ? " (not saved)" : "");
+		if (info.Files.size() > 1 && ImGui::BeginItemTooltip())
+		{
+			for (const std::string& file : info.Files) ImGui::TextUnformatted(file.c_str());
+			ImGui::EndTooltip();
+		}
+		if (!info.Fault.empty())
+			ImGui::TextWrapped("%s", info.Fault.c_str());
+		ImGui::AlignTextToFramePadding();
+		if (info.Users.size() > 1)
+			ImGui::Text("Used by %zu entities", info.Users.size());
+		else
+			ImGui::TextUnformatted("Used only here");
+		ImGui::PopStyleColor();
+		if (info.Users.size() > 1 && ImGui::BeginItemTooltip())
+		{
+			for (size_t i = 0; i < info.Users.size() && i < 20; i++)
+				ImGui::TextUnformatted(GetName(scene, info.Users[i]).c_str());
+			if (info.Users.size() > 20)
+				ImGui::Text("and %zu more", info.Users.size() - 20);
+			ImGui::EndTooltip();
+		}
+
+		// If all users are selected, there is nobody to be different from. But a file can have users in other scenes
+		if (info.Files.empty() && info.Users.size() <= m_Shown.size()) return;
+		ImGui::SameLine();
+		if (ImGui::Button("Make Unique"))
+			m_Next = [this, &scene, &owner, &link] { MakeUnique(scene.GetRegistry(), m_Shown, owner, link); };
+		ImGui::SetItemTooltip("A material of its own, in the scene. The others keep the old one");
 	}

 	// =========================================================================
```

**`DrawSectionHeader()`** is the part of `DrawSection()` that both kinds of sections need. The title has `###Header` at its end. ImGui makes the ID only from what follows the three signs, so the section stays open if you select a wall with another material.

**The rows are the same as for a component.** `DrawField()` gets the way through the material and draws the label, the widget and the button for the default. Three things do not fit, and `place.Link` switches them off:

- **Marks.** A mark says that a copy is different from its prefab. A material is the same for all copies.
- **Copy and Paste**, which write a component as text.
- **The menu Apply to.** Save does that.

**`Make Unique` waits until the end of the frame**, as all changes of what is shown (**Chapter 70**). The rows below still use the old material.

**The button is missing if nobody else is there.** The entities have a material in the scene, and all of its users are selected. A file always has the button, because another scene can use it.

**Update `Editor/src/EditorApp.cpp`:**

```diff
 			RunShortcuts(m_Commands);
 		PlacePanels();
 		m_Hierarchy.Draw(m_Open.Hierarchy, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges());
-		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_Entities.Options);
+		m_Inspector.Draw(m_Open.Inspector, Engine::Get().GetSceneRuntime().GetScene(), m_Selection, m_Appearance.GetTheme(), m_SceneFiles.GetPartChanges(), m_SceneFiles.GetChangedMaterials(), m_Entities.Options);
 		m_Viewport.Draw(m_Open.Viewport);
 		m_Console.Draw(m_Open.Console, m_Appearance);

```

---

## Step 10: Tests

Textures need OpenGL, and the test program has none. So its materials have only numbers.

**Update `Tests/CMakeLists.txt`:**

```diff
     src/EditingTests.cpp
     src/HierarchyTests.cpp
     src/InspectorTests.cpp
+    src/MaterialEditingTests.cpp
 )

 target_link_libraries(VizEngineTests PRIVATE VizEngine EditorCore)
```

**Create `Tests/src/MaterialEditingTests.cpp`:**

```cpp
// Tests/src/MaterialEditingTests.cpp
// Chapter 70c: Values of Materials — where values live, who shares them, and how they reach the file.
// Textures need OpenGL, so the materials here have none.

#include <doctest.h>

#include <Core/FieldEditing.h>
#include <Core/MaterialEditing.h>
#include <Core/Recovery.h>
#include <Core/SceneDocument.h>

#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/ComponentRegistry.h>
#include <VizEngine/Core/Components.h>
#include <VizEngine/Core/Light.h>
#include <VizEngine/Core/Material.h>
#include <VizEngine/Core/MaterialFile.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>

#include <chrono>
#include <filesystem>
#include <fstream>
#include <iterator>

namespace fs = std::filesystem;
using namespace VizEngine;
using namespace Editor;
using Names = std::vector<std::string>;

// Two boxes share a material file. A lamp has a material inside of its prefab. The last box has one in the scene
struct MaterialFixture
{
	static constexpr const char* Brick = "assets/brick.material";
	static constexpr const char* Lamp = "assets/lamp.prefab";

	fs::path Folder = fs::temp_directory_path() / "VizPsycheMaterialEditingTests";
	SceneRuntime Runtime;
	Scene& TestScene = Runtime.GetScene();
	entt::registry& Registry = TestScene.GetRegistry();
	SceneDocument Document{ Runtime };
	entt::entity A, B, Copy, Own;

	MaterialFixture()
	{
		fs::remove_all(Folder);
		fs::create_directories(Folder / "resources/shaders");
		fs::create_directories(Folder / "assets");
		std::ofstream(Folder / "Test.vizproject") << R"({ "name": "VizPsyche Tests", "assets": "assets" })";
		std::ofstream(Folder / "Test.paths.json") << R"({ "engine": "resources", "project": "Test.vizproject" })";
		REQUIRE(Paths::Init(Folder / "Test.paths.json") == "");
		std::ofstream(Folder / Brick) << R"({ "roughness": 0.75, "note": "by hand" })";

		A = Add("A", Assets::GetMaterial(Brick));
		B = Add("B", Assets::GetMaterial(Brick));
		Copy = Add("Lamp", MakeMaterial("Glass"));
		Own = Add("Own", MakeMaterial("Mine"));
		REQUIRE(SaveAsPrefab(TestScene, Copy, Lamp));
		REQUIRE(Document.Save("assets/a.scene"));
		REQUIRE_FALSE(Document.IsChanged());
	}
	~MaterialFixture()
	{
		Registry.clear();
		Assets::Clear();
		fs::remove_all(Folder);
	}

	static std::shared_ptr<Material> MakeMaterial(const std::string& name)
	{
		auto material = std::make_shared<Material>(glm::vec4(1.0f), 0.0f, 0.5f);
		material->Name = name;
		return material;
	}
	entt::entity Add(const std::string& name, std::shared_ptr<Material> material)
	{
		const entt::entity entity = TestScene.Create(name);
		Registry.emplace<Transform>(entity);
		Registry.emplace<MeshRenderer>(entity).Surface = std::move(material);
		return entity;
	}
	Material& Get(entt::entity entity) { return *Registry.get<MeshRenderer>(entity).Surface; }

	entt::entity FindByName(const std::string& name)
	{
		for (const auto [entity, each] : Registry.view<Name>().each())
			if (each.Value == name) return entity;
		FAIL("No entity " << name);
		return entt::null;
	}

	std::string Read(const std::string& path)
	{
		std::ifstream stream(Paths::Resolve(path));
		return std::string(std::istreambuf_iterator<char>(stream), {});
	}
	// As another program does it (Chapter 67f)
	void Write(const std::string& path, const std::string& text)
	{
		const fs::path file = Paths::Resolve(path);
		const auto old = fs::last_write_time(file);
		std::ofstream(file, std::ios::binary) << text;
		fs::last_write_time(file, old + std::chrono::seconds(1));
		Assets::ReloadChanged();
		Assets::ReloadChanged();  // FileWatch waits until a file is quiet
	}

	static const ComponentType& Owner() { return *ComponentRegistry::Find("MeshRenderer"); }
	static const ComponentField& Find(const ComponentType& type, const std::string& name)
	{
		for (const ComponentField& field : type.Fields)
			if (field.Name == name) return field;
		FAIL("No field " << name);
		return type.Fields.front();
	}
	static const ComponentField& Link() { return Find(Owner(), "Material"); }
	static FieldPlace Place(const std::string& name) { return { &GetMaterialType(), &Find(GetMaterialType(), name), &Owner(), &Link() }; }
};

TEST_CASE_FIXTURE(MaterialFixture, "A material says where it lives and who shares it")
{
	MaterialInfo info = DescribeMaterials(TestScene, { A }, Owner(), Link());
	CHECK(info.Name == "brick");
	CHECK(info.Count == 1);
	CHECK(info.Files == Names{ Brick });
	CHECK(info.Users.size() == 2);
	CHECK(info.Fault == "");

	info = DescribeMaterials(TestScene, { Copy }, Owner(), Link());
	CHECK(info.Files == Names{ Lamp });
	CHECK(info.Users == Entities{ Copy });

	info = DescribeMaterials(TestScene, { Own }, Owner(), Link());
	CHECK(info.Files.empty());

	info = DescribeMaterials(TestScene, { A, B, Copy, Own }, Owner(), Link());
	CHECK(info.Count == 3);
	CHECK(info.Files == Names{ Brick, Lamp });
	CHECK(info.Users.size() == 4);

	const entt::entity none = Add("None", nullptr);
	info = DescribeMaterials(TestScene, { A, none }, Owner(), Link());
	CHECK(info.Count == 0);
	CHECK(info.Fault != "");
	const entt::entity broken = Add("Broken", Assets::GetMaterial("assets/gone.material"));
	CHECK(DescribeMaterials(TestScene, { broken }, Owner(), Link()).Fault != "");
}

TEST_CASE_FIXTURE(MaterialFixture, "A value reaches the material through its entity")
{
	const FieldPlace roughness = Place("Roughness");
	CHECK(HasSameValue(Registry, { A, B }, roughness));
	CHECK_FALSE(HasSameValue(Registry, { A, Own }, roughness));
	SetValue(Registry, { A }, roughness, 0.25f);
	CHECK(Get(B).Roughness == 0.25f);
	CHECK(Get(Own).Roughness == 0.5f);
	CHECK(std::get<float>(GetDefault(roughness).value()) == Material().Roughness);
	CHECK(std::get<glm::vec4>(GetDefault(Place("BaseColor")).value()) == Material().BaseColor);
	CHECK(std::get<Material::AlphaMode>(GetDefault(Place("AlphaMode")).value()) == Material::AlphaMode::Opaque);
	CHECK_FALSE(GetDefault(Place("BaseColorTexture")));

	// Both have the same material, so it must not move twice
	NumberChange change;
	change.Begin(Registry, { A, B, Own }, roughness, 0);
	change.Drag(Registry, 0.5, true, false);
	CHECK(Get(A).Roughness == doctest::Approx(0.5f));
	CHECK(Get(Own).Roughness == doctest::Approx(0.75f));
	change.Cancel(Registry);
	CHECK(Get(A).Roughness == 0.25f);
	change.Begin(Registry, { A, B }, roughness, 0);
	change.Type(Registry, ReadCalculation("*=2").value(), false);
	CHECK(Get(A).Roughness == doctest::Approx(0.5f));
	change.Begin(Registry, { A }, roughness, 0);
	Registry.destroy(A);
	change.Drag(Registry, 0.1, true, false);
	CHECK(Get(B).Roughness == doctest::Approx(0.5f));
}

TEST_CASE_FIXTURE(MaterialFixture, "Make Unique")
{
	const auto shared = Registry.get<MeshRenderer>(A).Surface;
	const entt::entity third = Add("C", shared);
	MakeUnique(Registry, { A, B, Own }, Owner(), Link());
	CHECK(&Get(A) == &Get(B));
	CHECK(&Get(A) != shared.get());
	CHECK(&Get(third) == shared.get());
	CHECK(&Get(A) != &Get(Own));
	CHECK(Get(A).Roughness == 0.75f);
	CHECK(DescribeMaterials(TestScene, { A }, Owner(), Link()).Files.empty());

	// In a copy of a prefab, it is a value of the copy
	MakeUnique(Registry, { Copy }, Owner(), Link());
	const auto changes = GetPartChanges(TestScene);
	REQUIRE(changes.contains(TestScene.GetID(Copy)));
	CHECK(changes.at(TestScene.GetID(Copy)).Values == Names{ "MeshRenderer.Material" });
}

TEST_CASE_FIXTURE(MaterialFixture, "Save writes only what has changed")
{
	Get(A).Metallic = 0.6f;
	Get(Copy).Alpha = Material::AlphaMode::Blend;
	Get(Copy).BaseColor.a = 0.4f;
	const std::string scene = Read("assets/a.scene");
	Document.Compare();
	CHECK(Document.IsChanged());
	CHECK_FALSE(Document.IsSceneChanged());
	CHECK(Document.GetChangedMaterials() == Names{ Brick, Lamp });

	REQUIRE(Document.Save("assets/a.scene"));
	CHECK_FALSE(Document.IsChanged());
	CHECK(Read("assets/a.scene") == scene);
	const std::string text = Read(Brick);
	CHECK(text.find("by hand") != std::string::npos);
	CHECK(text.find("\"metallic\": 0.6") != std::string::npos);
	CHECK(text.find("doubleSided") == std::string::npos);  // Never changed, and not in the file before

	Registry.clear();
	Assets::Clear();
	CHECK(Assets::GetMaterial(Brick)->Metallic == 0.6f);
	CHECK(Assets::GetMaterial(Brick)->Roughness == 0.75f);
	Runtime.SwitchScene("assets/a.scene");
	REQUIRE(Runtime.LoadWantedScene());
	const Material& glass = Get(FindByName("Lamp"));
	CHECK(glass.Alpha == Material::AlphaMode::Blend);
	CHECK(glass.BaseColor.a == 0.4f);
}

TEST_CASE_FIXTURE(MaterialFixture, "The old value again is no change, and all can go back to their files")
{
	Get(A).Roughness = 0.1f;
	CHECK(Assets::GetChangedMaterials() == Names{ Brick });
	Get(A).Roughness = 0.75f;
	CHECK(Assets::GetChangedMaterials().empty());
	Get(Own).Roughness = 0.1f;  // Part of the scene
	CHECK(Assets::GetChangedMaterials().empty());
	Document.Compare();
	CHECK(Document.IsSceneChanged());

	Material* const glass = &Get(Copy);
	Get(A).Roughness = 0.1f;
	Get(Copy).Roughness = 0.2f;
	Document.RevertMaterials();
	CHECK(Document.GetChangedMaterials().empty());
	CHECK(Get(B).Roughness == 0.75f);
	CHECK(Get(Copy).Roughness == 0.5f);
	CHECK(&Get(Copy) == glass);
	CHECK(Get(Copy).Name == "Glass");
}

TEST_CASE_FIXTURE(MaterialFixture, "A file that cannot be written keeps the star")
{
	Get(A).Roughness = 0.1f;
	fs::remove(Paths::Resolve(Brick));
	CHECK_FALSE(Document.Save("assets/a.scene"));
	CHECK(Document.IsChanged());
	CHECK_FALSE(Document.IsSceneChanged());
	CHECK(Get(A).Roughness == 0.1f);
}

TEST_CASE_FIXTURE(MaterialFixture, "Another program writes the same file")
{
	Get(A).Roughness = 0.1f;
	Write(Brick, R"({ "roughness": 0.3, "metallic": 0.9 })");
	CHECK(Get(A).Roughness == 0.1f);  // Unsaved values stay
	CHECK(Assets::GetChangedMaterials() == Names{ Brick });
	Assets::RevertMaterials(Brick);
	CHECK(Get(A).Roughness == 0.3f);  // The new file, not the old one
	CHECK(Get(A).Metallic == 0.9f);
	Write(Brick, R"({ "roughness": 0.4 })");
	CHECK(Get(A).Roughness == 0.4f);
	CHECK(Assets::GetChangedMaterials().empty());
}

TEST_CASE_FIXTURE(MaterialFixture, "Applying a value to a prefab keeps the unsaved values of its materials")
{
	Get(Copy).Roughness = 0.2f;
	Registry.emplace<PointLight>(Copy);
	REQUIRE(ApplyValue(TestScene, Copy, Copy, "PointLight"));
	CHECK(Get(Copy).Roughness == 0.2f);
	CHECK(Assets::GetChangedMaterials() == Names{ Lamp });
	REQUIRE(Assets::SaveMaterials(Lamp));
	CHECK(Read(Lamp).find("PointLight") != std::string::npos);
	CHECK(Assets::GetChangedMaterials().empty());
}

TEST_CASE_FIXTURE(MaterialFixture, "A changed material without users stays until it is saved")
{
	Get(A).Roughness = 0.1f;
	Document.Compare();
	Registry.destroy(A);
	Registry.destroy(B);
	Assets::RemoveUnused();
	Document.Compare();
	CHECK(Document.GetChangedMaterials() == Names{ Brick });
	REQUIRE(Document.Save("assets/a.scene"));
	CHECK(Read(Brick).find("0.1") != std::string::npos);
}

TEST_CASE_FIXTURE(MaterialFixture, "The copy for a crash contains changed materials")
{
	const fs::path file = Folder / "user" / "recovery" / "test.json";
	Recovery recovery(file);
	Get(A).Roughness = 0.1f;
	Get(Copy).Roughness = 0.2f;
	Document.Compare();
	recovery.Update(0.0, Document);
	Get(A).Metallic = 0.6f;  // The text of the scene is the same as before
	Document.Compare();
	recovery.Update(100.0, Document);

	// The editor after the crash
	Registry.clear();
	Assets::Clear();
	Recovery next(file);
	REQUIRE(next.Find());
	Assets::ReadChangedMaterials(next.GetMaterialText());
	Runtime.RestoreScene(next.GetText(), next.GetPath());
	REQUIRE(Runtime.LoadWantedScene());
	CHECK(Assets::GetChangedMaterials() == Names{ Brick, Lamp });
	CHECK(Assets::GetMaterial(Brick)->Roughness == 0.1f);
	CHECK(Assets::GetMaterial(Brick)->Metallic == 0.6f);
	CHECK(Get(FindByName("Lamp")).Roughness == 0.2f);
	Assets::ReadChangedMaterials("");  // From a copy without materials
	Assets::ReadChangedMaterials("[ 1 ]");
}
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

Some steps write files in `Sandbox/assets`. Have your work in git, or copy the folders `materials` and `prefabs` first.

1. **Who shares it?** Open the street, open **Left House 1** in the tree, and select `wall_door_garage_door_01`. Hold the mouse over **Used by 14 entities**:

   ![The section Material: facade_brick. A tooltip lists walls with windows and doors](../images/70c-shared.png)

2. **Rain.** Select **Road**. Make its **Base Color** darker, about 76, 84 and 97, and drag **Roughness** to 0.2:

   | Before | After |
   |---|---|
   | ![The street at night with dry cobblestones](../images/70c-before.png) | ![The same street. The cobblestones are dark, and the lamps shine in them](../images/70c-after.png) |

   The title of the window has a star, and the section says **(not saved)**.
3. **Back.** Open the menu of the section, and choose **Back to the File**. The road is dry, and the star is gone.
4. **Textures.** Hold the mouse over the small picture of **Base Color Texture**:

   ![A large picture of the cobblestones with the text 1024 x 1024](../images/70c-picture.png)

   Then open the list next to it, and type `brick`:

   ![The list of images with the search text brick](../images/70c-texture.png)

   Choose one, look at the street, and go back to the file again.
5. **All lamps.** In **Chapter 70b**, the bulbs stayed warm when the light became cold. Open **Left Lamp 1** and **Glow** in the tree, and select **Bulb**. The place of its material is `street_lamp.prefab`. Set **Emissive** to 4, 14 and 34. The glass around it glows too, with a material of its own. Give that one 0.6, 2.2 and 5.5:

   ![The street with ten lamps. All of them glow blue, but their light on the street is still warm. The inspector shows the material Bulb in assets/prefabs/street_lamp.prefab, not saved](../images/70c-bulb.png)

   No copy has a mark, because all of them still have the same material.
6. **The question.** Change the road too, and press Ctrl+N:

   ![The question Save the changes? It lists cobblestones.material and street_lamp.prefab](../images/70c-save.png)

   Choose **Don't Save**, and open the street again. The road and the bulbs are as before.
7. **Save.** Change only the roughness of the wall, press Ctrl+S, and compare `facade_brick.material` with the old one. The roughness is different. The list of `baseColor` has the same numbers, but one per line now.
8. **A material of a model.** Select `street_lamp_01` in a lamp. Its values are gray:

   ![The section of the metal of the lamp. It says that it is in a glTF file, and the engine does not write those. All values are gray, and Make Unique is not](../images/70c-gltf.png)

   After **Make Unique**, you can change them, for this lamp only. The field **Material** has a mark.
9. **A crash.** Change a value, wait for a second, and end the program from outside. After the next start, choose **Restore**. The value is there, and it is not saved.

---

## What Does It Cost?

In a Release build on a Ryzen 9 7950X3D, comparing all materials of the street takes less than 0.1 ms, twice per second. The inspector takes 0.08 ms per frame with a wall selected, with the search for all users of its material among 468 entities.

A view of a texture needs no memory for pixels.

---

## Limits of the Method

- **No undo.** **Back to the File** throws away all unsaved values of a file at once.
- **The star comes up to half a second late**, as for the scene.
- **"Used by" counts the open scene.** Other scenes can use the same file.
- **A prefab file from another program** throws away the unsaved values of its materials.
- **A new material file** cannot be made here. A material after **Make Unique** is in the scene.
- **Lists of numbers get one line per number** in a file that is written for the first time.
- **An alpha below 1 makes a surface transparent**, also if the mode is **Opaque**. The renderer has always done that, and the tooltip of **Base Color** says it.
- **Textures of a glTF file** are in the list only while the file is loaded.
- **Not tried:** Visual Studio and a real Windows.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Colors in the field are too dark | ImGui gets linear values from an sRGB texture | A view without sRGB |
| The picture stands on its head | `UIManager::Image()` flips it, which is right for a framebuffer | `ImGui::Image()`. Since **Chapter 56b**, images have their first row at 0 |
| `glTextureView` gives `GL_INVALID_OPERATION` | The texture was made with `glTexImage2D()` | `glTexStorage2D()` |
| A wrong value is still there after **Don't Save** | `Assets` keeps the material | `RevertMaterials()` |
| A roughness jumps back after **Apply** | The prefab was loaded again | Take over the unsaved values in `WriteEntries()` |
| A removed texture is back after loading | Its key is still in the file | Erase keys that the new text does not have |
| No matching function for `Choice()` | The member is in a base class | A template parameter for the owner |

---

## Milestone

**Chapter 70c Complete — Values of Materials**

At this point, your engine has:

**Fields** for colors with alpha, textures and alpha modes.

**A section for the material** of an entity, with its place and its users.

**Save** for materials in files and in prefabs, only with the values that have changed.

**A way back** to the file, and **Make Unique** for a material that nobody shares.

**Unsaved materials** that survive a crash, a new build and a change of the prefab.

---

## Exercises

1. **Select the users.** Add an entry to the menu of the section that selects everybody who uses the material. The panel cannot change the selection, so it needs a function from `EditorApp`, as for `m_Apply`. *Check:* for the brick of the first house, the line below the tree says that 14 entities are selected.
2. **Short lists.** Let the engine write a list that contains only numbers in one line. *Check:* save a new roughness for `facade_brick.material`. A comparison with the old file shows one line that is different.
3. **Copy a material.** Add **Copy Values** and **Paste Values** to the menu of the section. JSON stays inside of the engine, so it needs two functions with texts there. *Check:* copy the values of the brick, and paste them into the road. Ctrl+S writes `cobblestones.material`, and no other material.

---

## What's Next

The inspector can show each value that the engine has. A game wants more. A street needs a list of cars, and each one comes from a prefab. A field cannot be a list yet, and it cannot point to a prefab.

**Chapter 70d: Lists and Prefab References** adds both, and DuckDuckRun gets a third level with them.

> **Next:** [Chapter 70d: Lists and Prefab References](70d_ListsAndPrefabReferences.md)

> **Previous:** [Chapter 70b: Values of Copies](70b_ValuesOfCopies.md)

> **Index:** [Table of Contents](INDEX.md)
