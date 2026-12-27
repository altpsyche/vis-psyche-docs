\newpage

# Chapter 58b: Environment

The sky, the light that comes from it, and the colors of the finished picture are still in the renderer and in the Sandbox. In this chapter, they move into the scene, as two components on an entity. Then the inspector shows them, `Duplicate()` copies them, and you can have two looks of one scene and switch between them.

---

## Introduction

Start the Sandbox and look for the sky in **Scene Objects**. There is a sun, there are lights and a camera, but no sky. It is somewhere else: a checkbox in **Skybox**, a slider in **IBL**, the exposure in **HDR & Tone Mapping**, the bloom in **Post-Processing**, and the background color in **Scene Controls**. Behind them are nine members of the Sandbox and twelve values in `PostProcessPipeline`.

Now imagine a second scene, a cave at night. It needs another sky, or none, and it needs to be darker. Our program has one sky, one exposure and one bloom, and they do not know that there are scenes. You would have to write C++ code that sets all of these values whenever the scene changes. And in the text that `ToJson()` makes of an object (**Chapter 58**), there is no place for them.

**This chapter's solution**: the same step as for the lights in **Chapter 52**. The values become components, and the renderer reads them from the scene in every frame:

```cpp
const entt::entity dusk = m_Scene.Create("Environment");
registry.emplace<VizEngine::Environment>(dusk).SkyPtr = sky;
registry.emplace<VizEngine::PostProcessing>(dusk);
```

The idea to keep from this chapter: **what a scene looks like belongs to the scene, not to the program that shows it.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **Sky** | A new kind of asset: a cubemap, and the two maps for IBL that are made from it. |
| **Assets** update | `GetSky()` loads a sky from an HDR file. |
| **Environment** | Component: which sky, how strong its light is, the ground color and the background color. |
| **PostProcessing** | Component: exposure, tone mapping, bloom and color grading. |
| **ComponentRegistry** update | Fields for a sky, for a color and for a choice from a list. |
| **SceneRenderer** update | Reads both components. Loses its setters for these values. |
| **Skybox** and **PostProcessPipeline** update | Get what they need as an argument, instead of keeping it. |
| **SandboxApp** update | Two environments, and far fewer controls written by hand. |
| **Tests** | Three. |

---

## Background

### Three owners

Not every value belongs to the scene. For each one we can ask: who should decide?

| Owner | Values | Why |
|---|---|---|
| The scene | Sky, ground color, exposure, tone mapping, bloom, colors | Somebody chooses them for this place |
| The user | Bloom on or off, and all other quality settings (**Chapter 55b**), gamma | They depend on the GPU and on the display |
| The program | The color table for color grading, the shaders | They are made in C++ |

Bloom has two owners. The scene says how much a lamp glows. The user can say that this is too expensive. So both have to want it: the scene cannot switch it on for a user who does not want it.

Large engines make the same cut. In Unity, these values are in a *Volume*, and in Unreal Engine in a *Post Process Volume* and a *Sky Light*. These are objects in the scene, with the same place in the list as a chair.

### One environment at a time

A scene can have a hundred lights, and all of them shine. But a picture has only one exposure. So what happens with two environments?

```mermaid
flowchart LR
    S[Scene] --> F{Active entity with<br>an Environment?}
    F -- "none" --> D[Black background,<br>default values]
    F -- "one or more" --> N[The newest one]
    N --> E[Environment]
    N --> P["PostProcessing<br>of the same entity"]
```

**One entity decides about everything.** If we took the sky from one entity and the exposure from another, you would have to look at both to understand the picture. Now you switch a single checkbox, and everything changes together.

**The newest one wins**, so a copy that you have just made is the one you see.

### What is a sky?

In **Chapter 38**, we made three textures from the HDR photo: a cubemap for the background, a small blurred one for diffuse light, and one with several mip levels for reflections. They belong together. A blue sky with the light of a sunset would look wrong. So they become one object that nobody can take apart.

The fourth texture, the BRDF table, is not part of it. It says how a surface reflects light, not where the light comes from. One table is enough for all skies.

---

## Step 1: The Sky as an Asset

**Create `VizEngine/src/VizEngine/Renderer/Sky.h`:**

```cpp
// VizEngine/src/VizEngine/Renderer/Sky.h
// Chapter 58b: Environment — a sky and the light that comes from it.

#pragma once

#include "VizEngine/Core.h"
#include <memory>

namespace VizEngine
{
	class Texture;

	/**
	 * The background of a scene, and the two maps for image-based lighting that are made from it (Chapter 38).
	 * Many scenes can share one sky, so nothing changes it after the constructor.
	 */
	class VizEngine_API Sky
	{
	public:
		/**
		 * Computes both maps, which is too slow to do it every frame.
		 * @param cubemap Where it comes from does not matter: a photo, or a color
		 */
		explicit Sky(std::shared_ptr<Texture> cubemap);

		const std::shared_ptr<Texture>& GetCubemap() const { return m_Cubemap; }

		// nullptr if a shader is missing. Then the sky is visible, but gives no light
		const std::shared_ptr<Texture>& GetIrradianceMap() const { return m_IrradianceMap; }
		const std::shared_ptr<Texture>& GetPrefilteredMap() const { return m_PrefilteredMap; }

	private:
		std::shared_ptr<Texture> m_Cubemap;
		std::shared_ptr<Texture> m_IrradianceMap;   // Diffuse light
		std::shared_ptr<Texture> m_PrefilteredMap;  // Reflections, one mip level per roughness
	};
}
```

**Create `VizEngine/src/VizEngine/Renderer/Sky.cpp`:**

```cpp
// VizEngine/src/VizEngine/Renderer/Sky.cpp

#include "Sky.h"
#include "VizEngine/Log.h"
#include "VizEngine/OpenGL/CubemapUtils.h"
#include "VizEngine/OpenGL/Texture.h"

namespace VizEngine
{
	Sky::Sky(std::shared_ptr<Texture> cubemap)
		: m_Cubemap(std::move(cubemap))
	{
		VP_CORE_ASSERT(m_Cubemap && m_Cubemap->IsCubemap(), "A sky needs a cubemap");

		m_IrradianceMap = CubemapUtils::GenerateIrradianceMap(m_Cubemap, 32);
		m_PrefilteredMap = CubemapUtils::GeneratePrefilteredMap(m_Cubemap, 512);
	}
}
```

**The constructor takes a cubemap, not a file name.** So a `Sky` does not care where the cubemap comes from. We use this right away: in a moment, we make one without a photo.

**There are no setters.** A sky is shared, like a mesh. If one scene changed it, all others would change too. Values that somebody may want to change, such as the intensity, go into the component.

**Update `VizEngine/src/VizEngine/Core/Assets.h`:**

```diff
 // Chapter 56: Asset Manager — loads every file once and gives the same object to everybody.
 // Chapter 56b: Shared Materials — materials, and textures as color or data.
 // Chapter 57: Hot Reload — ReloadChanged and GetBrokenFiles.
+// Chapter 58b: Environment — skies.

 #pragma once

...
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Model.h"
 #include "VizEngine/OpenGL/Texture.h"
+#include "VizEngine/Renderer/Sky.h"
 #include <memory>
 #include <set>
 #include <string>
...
 namespace VizEngine
 {
 	/**
-	 * Owns the models, meshes, materials and textures of the program. The ID of an asset is a text:
+	 * Owns the models, meshes, materials, textures and skies of the program. The ID of an asset is a text:
 	 *   assets/Duck.glb             a file, see Paths (Chapter 55)
 	 *   assets/Duck.glb#mesh/0      a part of a glTF file, with its number in the file
 	 *   assets/Duck.glb#texture/0
 	 *   assets/Duck.glb#material/0
 	 *   assets/gold.material        a material file (Chapter 56b)
+	 *   assets/evening.hdr          a sky (Chapter 58b)
 	 *   builtin/cube                a shape of the engine: cube, pyramid,
 	 *   builtin/plane/20/5          plane with its size and the repeats of the texture,
 	 *   builtin/sphere/1/32         sphere with its radius and segments
...
 		 */
 		static std::shared_ptr<Texture> GetTexture(const std::string& id, TextureUse use);

+		/**
+		 * A sky from an HDR photo of all directions (Chapter 58b).
+		 * nullptr for an empty text, which means no sky. A pink sky shows where a file is missing.
+		 */
+		static std::shared_ptr<Sky> GetSky(const std::string& id);
+
 		/**
 		 * The other way round. Empty for an object that does not come from here.
 		 */
 		static std::string FindID(const std::shared_ptr<Mesh>& mesh);
 		static std::string FindID(const std::shared_ptr<Material>& material);
 		static std::string FindID(const std::shared_ptr<Texture>& texture);
+		static std::string FindID(const std::shared_ptr<Sky>& sky);

 		struct Entry
 		{
...
 		/**
 		 * Load every texture and material again whose file was written. The objects stay the same and
 		 * get new contents. If the new file has an error, the old contents stay (Chapter 57).
-		 * Models are not reloaded.
+		 * Models and skies are not reloaded.
 		 */
 		static void ReloadChanged();

 		/**
-		 * Files of textures and materials that are missing or have an error (Chapter 57).
+		 * Files of textures, materials and skies that are missing or have an error (Chapter 57).
 		 */
 		static std::set<std::string> GetBrokenFiles();

```

**Update `VizEngine/src/VizEngine/Core/Assets.cpp`:**

```diff
 #include "VizEngine/Core/MaterialFile.h"
 #include "VizEngine/Core/Paths.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/OpenGL/CubemapUtils.h"

 #include <charconv>
 #include <cmath>
...
 	static std::map<std::string, std::shared_ptr<Mesh>> s_Meshes;       // Only shapes. A model owns its meshes
 	static std::map<std::string, std::shared_ptr<Material>> s_Materials;  // Files, and pink ones
 	static std::map<std::pair<std::string, TextureUse>, std::shared_ptr<Texture>> s_Textures;  // The same
+	static std::map<std::string, std::shared_ptr<Sky>> s_Skies;         // The same (Chapter 58b)
+	static std::set<std::string> s_MissingSkies;                        // Those that are pink
 	static std::set<std::string> s_MissingMeshes;                       // Already in the log

 	// The files behind s_Materials and s_Textures (Chapter 57)
...
 		return s_Textures[key] = texture;
 	}

+	std::shared_ptr<Sky> Assets::GetSky(const std::string& id)
+	{
+		if (id.empty()) return nullptr;
+
+		const std::string clean = CleanID(id);
+		const std::string key = clean.empty() ? id : clean;
+		const auto known = s_Skies.find(key);
+		if (known != s_Skies.end())
+			return known->second;
+
+		auto photo = Texture::LoadHDR(key);
+		if (!photo)
+		{
+			VP_CORE_ERROR("There is no sky \"{}\", it will be pink", id);
+			s_MissingSkies.insert(key);
+			const unsigned char pink[] = { 255, 0, 255 };
+			photo = std::make_shared<Texture>(pink, 1, 1, 3, TextureUse::Color);
+		}
+
+		// The photo is not needed any more after this. One of 2048 x 1024 pixels takes 12 MB on the GPU
+		const auto cubemap = CubemapUtils::EquirectangularToCubemap(photo, 512);
+		return s_Skies[key] = cubemap ? std::make_shared<Sky>(cubemap) : nullptr;
+	}
+
 	// =========================================================================
 	// Reloading (Chapter 57)
 	// =========================================================================
...

 	std::set<std::string> Assets::GetBrokenFiles()
 	{
-		std::set<std::string> files;
+		std::set<std::string> files = s_MissingSkies;  // Chapter 58b
 		for (const auto& [path, file] : s_Files)
 		{
 			if (file.IsBroken) files.insert(path);
...
 		return "";
 	}

+	std::string Assets::FindID(const std::shared_ptr<Sky>& sky)
+	{
+		if (!sky) return "";
+		for (const auto& [id, loaded] : s_Skies)
+		{
+			if (loaded == sky) return id;
+		}
+		return "";
+	}
+
 	// One pointer is ours. The model does not know who has a pointer to it, only who uses its parts
 	static long CountUsers(const std::shared_ptr<Model>& model)
 	{
...
 			list.push_back({ id, material.use_count() - 1 });
 		for (const auto& [key, texture] : s_Textures)
 			list.push_back({ key.first, texture.use_count() - 1 });
+		for (const auto& [id, sky] : s_Skies)
+		{
+			if (sky) list.push_back({ id, sky.use_count() - 1 });
+		}
 		return list;
 	}

...
 		std::erase_if(s_Meshes, [](const auto& entry) { return entry.second.use_count() == 1; });
 		std::erase_if(s_Textures, [](const auto& entry) { return entry.second.use_count() == 1; });

+		std::erase_if(s_Skies, [](const auto& entry) { return !entry.second || entry.second.use_count() == 1; });
+		std::erase_if(s_MissingSkies, [](const auto& id) { return !s_Skies.contains(id); });
+
 		// Files that nothing comes from any more (Chapter 57)
 		std::erase_if(s_Files, [](const auto& entry)
 		{
...
 		s_Meshes.clear();
 		s_Materials.clear();
 		s_Textures.clear();
+		s_Skies.clear();
+		s_MissingSkies.clear();
 		s_Files.clear();
 	}
 }
```

**The ID is the path of the file**, as for textures. That is all a file with a scene will have to remember about a sky.

**An empty text is not a mistake.** A scene in a cave has no sky, and its author should be able to say so. So `GetSky("")` returns `nullptr`, without an error in the log.

**A missing file is pink**, like a missing texture (**Chapter 56**). The pink sky is made of a single pink pixel, and that pixel goes the same way as a photo. It becomes a cubemap and gets its two maps. So it is not a special case anywhere else, and even the reflections are pink.

**`s_MissingSkies`** is there because skies are not watched. The list of broken files in the panel comes from `s_Files`, the watched files of **Chapter 57**. Skies are not in it, so they need a list of their own.

**The photo is gone after the function returns.** `photo` is a local variable, and nobody else has a pointer to it.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/OpenGL/Framebuffer.h"
 #include "VizEngine/OpenGL/FullscreenQuad.h"
 #include "VizEngine/OpenGL/CubemapUtils.h"
+#include "VizEngine/Renderer/Sky.h"
 #include "VizEngine/Renderer/Skybox.h"
 #include "VizEngine/Renderer/Bloom.h"

```

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/OpenGL/ShaderStorageBuffer.cpp
     src/VizEngine/OpenGL/GPUTimer.cpp
     # Renderer
+    src/VizEngine/Renderer/Sky.cpp
     src/VizEngine/Renderer/Skybox.cpp
     src/VizEngine/OpenGL/Framebuffer.cpp
     src/VizEngine/OpenGL/CubemapUtils.cpp
...
     src/VizEngine/OpenGL/ShaderStorageBuffer.h
     src/VizEngine/OpenGL/GPUTimer.h
     # Renderer headers
+    src/VizEngine/Renderer/Sky.h
     src/VizEngine/Renderer/Skybox.h
     src/VizEngine/OpenGL/Framebuffer.h
     src/VizEngine/OpenGL/CubemapUtils.h
```

Most of this needs OpenGL, which our tests do not have. The empty text does not.

**Update `Tests/src/AssetsTests.cpp`:**

```diff
 		CHECK(Assets::CleanID(id) == "");
 	}
 }
+
+TEST_CASE("No text means no sky")  // Chapter 58b
+{
+	CHECK(Assets::GetSky("") == nullptr);
+	CHECK(Assets::FindID(Assets::GetSky("")) == "");
+	CHECK(Assets::GetBrokenFiles().empty());
+}
```

The program compiles, and it looks the same. Nobody uses the new asset yet.

---

## Step 2: The Environment Component

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 // Chapter 52: Core Components — the parts that SceneObject was made of, and the lens of a camera.
 // Chapter 53: Systems Architecture — Hierarchy, and the results of the world transform system.
 // Chapter 56b: Shared Materials — many entities can use one material.
+// Chapter 58b: Environment — the sky, and how the picture is finished.
 // Transform, PointLight and DirectionalLight are components too. They stay in their own files.

 #pragma once
...

 namespace VizEngine
 {
+	class Sky;
+
 	// Display name. The object list of the Sandbox shows the entities that have one
 	struct Name
 	{
...
 		float FarPlane = 100.0f;
 	};

+	// The sky and the light that comes from it (Chapter 58b).
+	// A scene uses one environment at a time: the renderer takes the newest one that is active
+	struct Environment
+	{
+		std::shared_ptr<Sky> SkyPtr;  // nullptr: only the background color, and no light from the sky
+		float IBLIntensity = 0.3f;
+		glm::vec3 GroundColor = glm::vec3(0.15f, 0.15f, 0.2f);  // For surfaces that look down (Chapter 38)
+		float GroundIntensity = 0.5f;
+		glm::vec3 Background = glm::vec3(0.1f, 0.1f, 0.15f);
+	};
+
 	// Without data: it only matters whether an entity has it.
 	// The renderer leaves out meshes and lights that are disabled, and everything below them
 	struct Disabled {};
```

The default values are the ones that the renderer has had until now.

**The member is called `SkyPtr`**, like `MeshPtr`. A member `Sky` of the type `std::shared_ptr<Sky>` would hide the class inside the struct, and GCC refuses that.

Now the registry has to know it. A field can have seven types so far, and `std::shared_ptr<Sky>` is not one of them.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 // VizEngine/src/VizEngine/Core/ComponentRegistry.h
 // Chapter 58: Component Registry — what each type of component is called and which fields it has.
+// Chapter 58b: Environment — fields for a sky, a color and a choice from a list.

 #pragma once

...
 {
 	class Mesh;
 	struct Material;
+	class Sky;

 	// Points to one field of one component. These are the types that a field can have
 	using FieldValue = std::variant<float*, int*, bool*, std::string*, glm::vec3*,
-		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*>;
+		std::shared_ptr<Mesh>*, std::shared_ptr<Material>*, std::shared_ptr<Sky>*>;

 	// Limits for the mouse in the inspector. Code and files can set other values
 	struct FieldRange
...
 		FieldRange Range;
 		bool Degrees = false; // Radians in memory, degrees for people
 		bool Hidden = false;  // Not in the inspector, but copied and saved
+		bool Color = false;   // From 0 to 1, with a color picker (Chapter 58b)
 	};

 	/**
...
 			return *this;
 		}

+		// A color from 0 to 1. The picker cannot set brighter ones (Chapter 58b)
+		ComponentBuilder& Color(const std::string& name, glm::vec3 Component::* member)
+		{
+			Field(name, member);
+			m_Type.Fields.back().Color = true;
+			return *this;
+		}
+
 		// State that only a system changes. A copy without it would be wrong
 		template <typename Value>
 		ComponentBuilder& Hidden(const std::string& name, Value Component::* member)
```

**`Color()`** is a hint for the inspector, like `Degrees()`. The type is still `glm::vec3`, and in a file it is a list of three numbers.

Compile now, and look at the errors. They are in `Inspector.cpp` and `ComponentFile.cpp`, at each struct that has no function for a sky. This is what we wanted in **Chapter 58**: the compiler shows us what is missing.

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 			Object[Field.Name] = { numbers.x, numbers.y, numbers.z };
 		}

-		template <typename Asset>  // Mesh or Material
+		template <typename Asset>  // Mesh, Material or Sky
 		void operator()(const std::shared_ptr<Asset>* value) const
 		{
 			if (!*value) return;
...
 			if (Entry.is_string()) *value = Assets::GetMaterial(Entry.get<std::string>());
 			else Warn("the ID of a material");
 		}
+
+		void operator()(std::shared_ptr<Sky>* value) const
+		{
+			if (Entry.is_string()) *value = Assets::GetSky(Entry.get<std::string>());
+			else Warn("the ID of a sky");
+		}
 	};

 	std::string ToJson(entt::registry& registry, entt::entity entity)
```

Only the reader needs a new function. The writer already has a template for all assets, and it calls the new `FindID()`.

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff

 		void operator()(glm::vec3* value) const
 		{
+			if (Field.Color)
+			{
+				UI.ColorEdit3(Field.Name.c_str(), &value->x);
+				return;
+			}
+
 			const FieldRange& range = Field.Range;
 			glm::vec3 numbers = Field.Degrees ? glm::degrees(*value) : *value;
 			// Write only after a change: degrees and back is not always the same number
...
 			if (UI.InputID(Field.Name.c_str(), id))
 				*value = Assets::GetMaterial(id);
 		}
+
+		void operator()(std::shared_ptr<Sky>* value) const
+		{
+			std::string id = Assets::FindID(*value);
+			if (UI.InputID(Field.Name.c_str(), id))
+				*value = Assets::GetSky(id);  // No sky for an empty text (Chapter 58b)
+		}
 	};

 	void DrawField(UIManager& uiManager, const ComponentField& field, const FieldValue& value)
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Field("NearPlane", &CameraLens::NearPlane, { 0.01f, 5.0f })
 			.Field("FarPlane", &CameraLens::FarPlane, { 10.0f, 1000.0f });

+		ComponentRegistry::Register<Environment>("Environment")
+			.Field("Sky", &Environment::SkyPtr)
+			.Field("IBLIntensity", &Environment::IBLIntensity, { 0.0f, 2.0f })
+			.Color("GroundColor", &Environment::GroundColor)
+			.Field("GroundIntensity", &Environment::GroundIntensity, { 0.0f, 1.0f })
+			.Color("Background", &Environment::Background);
+
 		ComponentRegistry::Register<Disabled>("Disabled").NotInInspector();
 		// Its matrices are only on the GPU. A copy uses the same buffer
 		ComponentRegistry::Register<Instances>("Instances").NotInInspector().NotSaved();
```

**The lights keep their number fields.** `Diffuse` of a light is a color too, so why not `Color()`? Because it can be brighter than 1. Our sun has 4, and the lamp has 8. The color picker of ImGui has a square for the brightness, and its upper edge is 1. One click into it, and the lamp would be dark.

You can now add an `Environment` to any entity. It has no effect yet, because the renderer does not look at it. That is the next step.

---

## Step 3: The Renderer Reads It

First the small classes that kept a sky for themselves.

**Update `VizEngine/src/VizEngine/Renderer/Skybox.h`:**

```diff
 	class VizEngine_API Skybox
 	{
 	public:
-		/**
-		 * Create skybox from cubemap texture.
-		 * @param cubemap Cubemap texture (must be GL_TEXTURE_CUBE_MAP)
-		 */
-		Skybox(std::shared_ptr<Texture> cubemap);
+		Skybox();
 		~Skybox() = default;

 		/**
 		 * Render the skybox.
 		 * Call this after rendering the opaque scene. It sets and restores the depth state itself.
 		 * @param camera Camera for view/projection matrices
+		 * @param cubemap Cubemap texture (must be GL_TEXTURE_CUBE_MAP)
 		 */
-		void Render(const Camera& camera);
+		void Render(const Camera& camera, const Texture& cubemap);

 	private:
-		std::shared_ptr<Texture> m_Cubemap;
 		std::unique_ptr<VertexArray> m_VAO;
 		std::unique_ptr<VertexBuffer> m_VBO;
 		std::shared_ptr<Shader> m_Shader;
```

**Update `VizEngine/src/VizEngine/Renderer/Skybox.cpp`:**

```diff

 namespace VizEngine
 {
-	Skybox::Skybox(std::shared_ptr<Texture> cubemap)
-		: m_Cubemap(cubemap)
+	Skybox::Skybox()
 	{
-		// Mistakes of the caller, not problems with a file (Chapter 54)
-		VP_CORE_ASSERT(m_Cubemap, "The skybox needs a texture");
-		VP_CORE_ASSERT(m_Cubemap->IsCubemap(), "The texture of the skybox is not a cubemap");
-
 		// Load skybox shader
 		m_Shader = std::make_shared<Shader>("resources/shaders/skybox.shader");

...
 		m_VAO->LinkVertexBuffer(*m_VBO, layout);
 	}

-	void Skybox::Render(const Camera& camera)
+	void Skybox::Render(const Camera& camera, const Texture& cubemap)
 	{
+		// A mistake of the caller, not a problem with a file (Chapter 54)
+		VP_CORE_ASSERT(cubemap.IsCubemap(), "The texture of the skybox is not a cubemap");
+
 		glDepthFunc(GL_LEQUAL);  // Allow depth = 1.0 to pass
 		glDepthMask(GL_FALSE);   // Skybox should not block other objects

...
 		m_Shader->SetMatrix4fv("u_Projection", camera.GetProjectionMatrix());

 		// Bind cubemap
-		m_Cubemap->Bind(0);
+		cubemap.Bind(0);
 		m_Shader->SetInt("u_Skybox", 0);

 		// Render cube
```

`Skybox` is now only a way to draw: a cube and a shader. It gets the sky for each frame. So the shader is compiled once, however often the sky changes, and the skybox does not hold an old sky in memory.

There is a second place that does exactly this, and it is easy to miss:

**Update `VizEngine/src/VizEngine/Renderer/PBRMaterial.h`:**

```diff
         // IBL (Environment) Maps
         // =====================================================================

+        // nullptr lets go of the old map (Chapter 58b)
         void SetIrradianceMap(std::shared_ptr<Texture> irradianceMap);
         void SetPrefilteredMap(std::shared_ptr<Texture> prefilteredMap);
         void SetBRDFLUT(std::shared_ptr<Texture> brdfLut);
```

**Update `VizEngine/src/VizEngine/Renderer/PBRMaterial.cpp`:**

```diff

     void PBRMaterial::SetIrradianceMap(std::shared_ptr<Texture> irradianceMap)
     {
-        if (irradianceMap)
-        {
-            SetTexture("u_IrradianceMap", irradianceMap, TextureSlots::Irradiance);
-        }
+        SetTexture("u_IrradianceMap", irradianceMap, TextureSlots::Irradiance);
     }

     void PBRMaterial::SetPrefilteredMap(std::shared_ptr<Texture> prefilteredMap)
     {
-        if (prefilteredMap)
-        {
-            SetTexture("u_PrefilteredMap", prefilteredMap, TextureSlots::Prefiltered);
-        }
+        SetTexture("u_PrefilteredMap", prefilteredMap, TextureSlots::Prefiltered);
     }

     void PBRMaterial::SetBRDFLUT(std::shared_ptr<Texture> brdfLut)
     {
-        if (brdfLut)
-        {
-            SetTexture("u_BRDF_LUT", brdfLut, TextureSlots::BRDF_LUT);  // Note: uniform name must match shader
-        }
+        SetTexture("u_BRDF_LUT", brdfLut, TextureSlots::BRDF_LUT);
     }

     void PBRMaterial::SetUseIBL(bool useIBL)
```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.h`:**

```diff
 // Chapter 49: The same for SSR.
 // Chapter 52: Draws a Transform and a MeshRenderer instead of a SceneObject.
 // Chapter 53: Draws with the matrix of a WorldTransform.
+// Chapter 58b: Lets go of the maps of an old sky.

 #pragma once

```

**Update `VizEngine/src/VizEngine/Renderer/ForwardRenderPath.cpp`:**

```diff

 		const bool iblValid = data.UseIBL && data.IrradianceMap && data.PrefilteredMap && data.BRDFLut;
 		material.SetUseIBL(iblValid);
-		if (iblValid)
-		{
-			material.SetIrradianceMap(data.IrradianceMap);
-			material.SetPrefilteredMap(data.PrefilteredMap);
-			material.SetBRDFLUT(data.BRDFLut);
-		}
+		// Also without IBL: the material would keep the maps of the last sky in memory (Chapter 58b)
+		material.SetIrradianceMap(data.IrradianceMap);
+		material.SetPrefilteredMap(data.PrefilteredMap);
+		material.SetBRDFLUT(data.BRDFLut);

 		// Lower hemisphere fallback — via material (stored as vec3/float, no matrix risk)
 		material.SetLowerHemisphereColor(data.LowerHemisphereColor);
```

**A pointer that nobody uses is still a pointer.** The material kept the maps of the last sky, because its setters ignored `nullptr`, and because the render path did not even call them without IBL. As long as there was one sky for the whole program, that was fine. Now somebody can take the sky away and click "Remove Unused". The list would say that the sky is gone. But the material would still hold its textures, and the memory would not come back. `u_UseIBL` tells the shader not to read them, so an empty slot does no harm.

Now the renderer itself.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 51: The selected object is an entity instead of an index.
 // Chapter 52: The lights come from the scene.
 // Chapter 55b: Takes the graphics settings of the user.
+// Chapter 58b: The sky and the post-processing come from the scene. Owns the skybox and the BRDF table.

 #pragma once

...
 	class PBRMaterial;
 	class Skybox;
 	struct GraphicsSettings;
+	struct Environment;

 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
...

 		void SetPBRMaterial(std::shared_ptr<PBRMaterial> material) { m_PBRMaterial = material; }

-		// IBL
-		void SetIBLMaps(std::shared_ptr<Texture> irradiance,
-		                std::shared_ptr<Texture> prefiltered,
-		                std::shared_ptr<Texture> brdfLut);
+		// Switches for experiments. The sky itself is in the Environment of the scene (Chapter 58b)
 		void SetUseIBL(bool use) { m_UseIBL = use; }
-		void SetIBLIntensity(float intensity) { m_IBLIntensity = intensity; }
-
+		void SetShowSkybox(bool show) { m_ShowSkybox = show; }
 		bool GetUseIBL() const { return m_UseIBL; }
-		float GetIBLIntensity() const { return m_IBLIntensity; }
+		bool GetShowSkybox() const { return m_ShowSkybox; }
+
+		// In the last frame. The switch alone is not enough, the scene also needs a sky (Chapter 58b)
+		bool IsUsingIBL() const { return m_IsUsingIBL; }

 		// Lights of the last frame. To change a light, change its components in the scene (Chapter 52)
 		LightManager* GetLightManager() { return m_LightManager.get(); }

-		// Lower hemisphere
-		void SetLowerHemisphereColor(const glm::vec3& color) { m_LowerHemisphereColor = color; }
-		void SetLowerHemisphereIntensity(float intensity) { m_LowerHemisphereIntensity = intensity; }
-
-		glm::vec3 GetLowerHemisphereColor() const { return m_LowerHemisphereColor; }
-		float GetLowerHemisphereIntensity() const { return m_LowerHemisphereIntensity; }
-
-		// Skybox
-		void SetSkybox(Skybox* skybox) { m_Skybox = skybox; }
-		void SetShowSkybox(bool show) { m_ShowSkybox = show; }
-		bool GetShowSkybox() const { return m_ShowSkybox; }
-
 		// Stencil outlines
 		void SetOutlineShader(std::shared_ptr<Shader> shader) { m_OutlineShader = shader; }
 		void SetEnableOutlines(bool enable) { m_EnableOutlines = enable; }
...
 		// Instancing (Chapter 35)
 		void SetInstancedShader(std::shared_ptr<Shader> shader) { m_InstancedShader = shader; }

-		// Clear color
-		void SetClearColor(const float color[4]);
-		const float* GetClearColor() const { return m_ClearColor; }
-
 		// Post-processing access
 		PostProcessPipeline* GetPostProcess() { return m_PostProcess.get(); }

...
 		/**
 		 * Everything in a frame after the shadow pass, for one side.
 		 */
-		void RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData);
+		void RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData,
+			const Environment& environment);
+
+		/**
+		 * The entity that decides how the picture looks, or entt::null (Chapter 58b).
+		 */
+		entt::entity FindEnvironment(const Scene& scene);

 		/**
 		 * Create a path that works. Changes the type to Forward if the wanted path does not load.
...
 		std::shared_ptr<PBRMaterial> m_PBRMaterial;
 		std::shared_ptr<FullscreenQuad> m_FullscreenQuad;

-		// IBL
-		std::shared_ptr<Texture> m_IrradianceMap;
-		std::shared_ptr<Texture> m_PrefilteredMap;
+		// IBL. The table does not depend on the sky, so one is enough (Chapter 58b)
 		std::shared_ptr<Texture> m_BRDFLut;
 		bool m_UseIBL = true;
-		float m_IBLIntensity = 0.3f;
+		bool m_IsUsingIBL = false;

 		// Lights (Chapter 44: owned by LightManager)
 		std::unique_ptr<LightManager> m_LightManager;

-		// Lower hemisphere
-		glm::vec3 m_LowerHemisphereColor = glm::vec3(0.15f, 0.15f, 0.2f);
-		float m_LowerHemisphereIntensity = 0.5f;
-
-		// Skybox (pointer to SandboxApp-owned)
-		Skybox* m_Skybox = nullptr;
+		std::unique_ptr<Skybox> m_Skybox;  // Chapter 58b
 		bool m_ShowSkybox = true;
+		size_t m_EnvironmentCount = 0;     // Active ones in the last frame

 		// Stencil outlines
 		std::shared_ptr<Shader> m_OutlineShader;
...
 		// Instancing
 		std::shared_ptr<Shader> m_InstancedShader;

-		// Clear color
-		float m_ClearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
-
 		int m_Width, m_Height;
 	};
 }
```

**The setters are gone, not only unused.** If `SetIBLIntensity()` were still there, it would do nothing, because the next frame reads the component. A function that does nothing without a message is worse than one that does not exist.

**`SetUseIBL()` and `SetShowSkybox()` stay.** They are switches for experiments. "What does the scene look like without IBL?" is a question about the renderer, not about the scene.

**`IsUsingIBL()`** is new, because there are now two reasons for not using it: the switch, and a scene without a sky. SSR replaces a part of the IBL (**Chapter 49**), so it has to know which one is true.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 #include "PostProcessPipeline.h"
 #include "PBRMaterial.h"
 #include "LightManager.h"
+#include "Sky.h"
+#include "Skybox.h"
+#include "VizEngine/OpenGL/CubemapUtils.h"
 #include "VizEngine/OpenGL/Renderer.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
...
 #include "VizEngine/Core/Light.h"
 #include "VizEngine/Core/Mesh.h"
 #include "VizEngine/Core/Settings.h"
-#include "VizEngine/Renderer/Skybox.h"
 #include "VizEngine/Log.h"

 #include "imgui.h"
 #include <glad/glad.h>
 #include <algorithm>
+#include <exception>
+#include <iterator>

 namespace VizEngine
 {
...
 		// Create GPU timer (Chapter 50)
 		m_Timer = std::make_unique<GPUTimer>();

+		// Create the skybox and the table for IBL (Chapter 58b)
+		m_BRDFLut = CubemapUtils::GenerateBRDFLUT(512);
+		try
+		{
+			m_Skybox = std::make_unique<Skybox>();
+		}
+		catch (const std::exception& e)
+		{
+			VP_CORE_ERROR("SceneRenderer: The sky stays invisible: {}", e.what());
+		}
+
 		// Create the default render path
 		m_ActivePath = CreatePath(m_CurrentPathType);

...
 		m_LightManager->Upload();
 		m_LightManager->Bind(0);

+		// Without an environment: black, and no light from a sky (Chapter 58b)
+		Environment environment;
+		environment.Background = glm::vec3(0.0f);
+		const auto& registry = scene.GetRegistry();
+		if (const entt::entity entity = FindEnvironment(scene); entity != entt::null)
+			environment = registry.get<Environment>(entity);
+		const Sky* sky = environment.SkyPtr.get();
+		m_IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();
+
 		// =====================================================================
 		// 1. Shadow Pass (shared across all render paths)
 		// =====================================================================
...
 			compareSide.Region = &right;

 			// Side B first: the sides share their framebuffers, and debug views should show side A
-			RenderSide(compareSide, scene, camera, renderer, shadowData);
+			RenderSide(compareSide, scene, camera, renderer, shadowData, environment);
 			m_CompareTimer->EndFrame();
 		}

-		RenderSide(side, scene, camera, renderer, shadowData);
+		RenderSide(side, scene, camera, renderer, shadowData, environment);
 		m_Timer->EndFrame();
 	}

-	void SceneRenderer::RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData)
+	entt::entity SceneRenderer::FindEnvironment(const Scene& scene)
+	{
+		// EnTT visits the newest first, so a copy replaces its original
+		const auto environments = scene.GetRegistry().view<const Environment>(entt::exclude<Inactive>);
+		const auto count = static_cast<size_t>(std::distance(environments.begin(), environments.end()));
+		const entt::entity entity = count > 0 ? *environments.begin() : entt::null;
+
+		if (count > 1 && count != m_EnvironmentCount)
+		{
+			const auto* name = scene.GetRegistry().try_get<Name>(entity);
+			VP_CORE_WARN("{} environments are active, the picture uses only \"{}\"", count, name ? name->Value : "");
+		}
+		m_EnvironmentCount = count;
+		return entity;
+	}
+
+	void SceneRenderer::RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData,
+		const Environment& environment)
 	{
 		const bool drawInstanced = m_InstancedShader != nullptr;

...
 		// A path with a G-buffer writes its own depth and normals (Chapter 47)
 		// SSAO and SSR need depth and normals from one of the two (Chapters 48, 49)
 		const bool useSSAO = side.EnableSSAO && m_SSAO && m_SSAO->IsValid();
-		const bool useIBL = m_UseIBL && m_IrradianceMap && m_PrefilteredMap && m_BRDFLut;
-		const bool useSSR = side.EnableSSR && useIBL && side.SSR && side.SSR->IsValid();
+		const bool useSSR = side.EnableSSR && m_IsUsingIBL && side.SSR && side.SSR->IsValid();
 		const bool wantsPrepass = pathReady && (side.Path->NeedsDepthPrepass()
 			|| ((m_EnableDepthPrepass || useSSAO || useSSR) && !side.Path->ProvidesGBufferDepth()));
 		if (wantsPrepass
...
 			passData.Material = m_PBRMaterial;
 			passData.InstancedShader = m_InstancedShader;
 			passData.Quad = m_FullscreenQuad;
-			passData.IrradianceMap = m_IrradianceMap;
-			passData.PrefilteredMap = m_PrefilteredMap;
+			if (environment.SkyPtr)  // Chapter 58b
+			{
+				passData.IrradianceMap = environment.SkyPtr->GetIrradianceMap();
+				passData.PrefilteredMap = environment.SkyPtr->GetPrefilteredMap();
+			}
 			passData.BRDFLut = m_BRDFLut;
-			passData.UseIBL = useIBL;
-			passData.IBLIntensity = m_IBLIntensity;
+			passData.UseIBL = m_IsUsingIBL;
+			passData.IBLIntensity = environment.IBLIntensity;
 			passData.Lights = m_LightManager.get();
 			passData.SSAO = useSSAO ? m_SSAO.get() : nullptr;
 			passData.SSR = useSSR ? side.SSR : nullptr;
 			passData.Timer = side.Timer;
-			passData.LowerHemisphereColor = m_LowerHemisphereColor;
-			passData.LowerHemisphereIntensity = m_LowerHemisphereIntensity;
-			std::copy(std::begin(m_ClearColor), std::end(m_ClearColor), std::begin(passData.ClearColor));
+			passData.LowerHemisphereColor = environment.GroundColor;
+			passData.LowerHemisphereIntensity = environment.GroundIntensity;
+			for (int i = 0; i < 3; i++)
+				passData.ClearColor[i] = environment.Background[i];

 			side.Path->Execute(passData);
 		}
...
 		// =====================================================================
 		// 4. Skybox (after opaque so hidden sky is skipped, before transparent so glass blends over it)
 		// =====================================================================
-		if (m_ShowSkybox && m_Skybox)
+		if (m_ShowSkybox && m_Skybox && environment.SkyPtr)
 		{
 			GPUTimer::Scope scope(side.Timer, "Sky");
-			m_Skybox->Render(camera);
+			m_Skybox->Render(camera, *environment.SkyPtr->GetCubemap());
 		}

 		// Keep this picture for the reflections of the next frame (Chapter 49). Glass and outlines are not
...
 		show("Side B", m_ComparePath.get());
 	}

-	void SceneRenderer::SetIBLMaps(std::shared_ptr<Texture> irradiance,
-	                               std::shared_ptr<Texture> prefiltered,
-	                               std::shared_ptr<Texture> brdfLut)
-	{
-		m_IrradianceMap = irradiance;
-		m_PrefilteredMap = prefiltered;
-		m_BRDFLut = brdfLut;
-	}
-
-	void SceneRenderer::SetClearColor(const float color[4])
-	{
-		std::copy(color, color + 4, m_ClearColor);
-	}
-
 	void SceneRenderer::CreateHDRFramebuffer(int width, int height)
 	{
 		m_HDRColorTexture = std::make_shared<Texture>(
```

**`FindEnvironment()`** goes through all active environments, although it needs only the first one. It counts them. Two active environments are allowed, but usually they are a mistake, and then you change a slider and nothing happens. So the log says which one is used. `m_EnvironmentCount` makes sure that it says it once, and not sixty times per second.

**`environment` is a copy**, not a reference. It exists in any case, also when the scene has no environment, and then the rest of the frame does not have to ask. The copy has a pointer to the sky, so the sky cannot disappear in the middle of a frame. At the end of `Render()` the copy is gone again.

**Without an environment, the background is black.** We could take the default color of the component. But then a scene without an environment would look like a scene with one, and you would look for the entity that is not there.

**The BRDF table and the skybox** are created once, in the constructor. If the shader of the skybox has an error, the constructor of `Shader` throws. We catch it, because a program without a visible sky is better than none.

Now the Sandbox can forget about the sky.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine/Renderer/RenderPath.h>

 #include <cctype>
-#include <chrono>
 #include <cmath>
 #include <cstdint>
 #include <filesystem>
...
 		m_DefaultLitShader = std::make_shared<VizEngine::Shader>("resources/shaders/defaultlit.shader");
 		m_InstancedShader = std::make_shared<VizEngine::Shader>("resources/shaders/instanced.shader");

-		// =========================================================================
-		// Create Skybox from HDRI
-		// =========================================================================
-		VP_INFO("Loading environment HDRI...");
-
-		// Load HDR equirectangular map
-		auto environmentHDRI = VizEngine::Texture::LoadHDR(
-			"assets/polyhaven/qwantani_dusk_2_puresky_2k.hdr"
-		);
-
-		// Convert to cubemap (one-time operation)
-		int cubemapResolution = 512;  // 512x512 per face
-		m_SkyboxCubemap = VizEngine::CubemapUtils::EquirectangularToCubemap(
-			environmentHDRI,
-			cubemapResolution
-		);
-
-		// Release the original HDRI (12.6 MB of GPU memory for a 2K image)
-		// The cubemap now contains all the data we need
-		environmentHDRI.reset();
-
-		if (!m_SkyboxCubemap)
-		{
-			VP_ERROR("Failed to create skybox cubemap - disabling skybox/IBL");
-			m_ShowSkybox = false;
-			m_UseIBL = false;
-		}
-		else
-		{
-			m_Skybox = std::make_unique<VizEngine::Skybox>(m_SkyboxCubemap);
-			VP_INFO("Skybox ready!");
-		}
-
-		// =========================================================================
-		// Generate IBL Maps (one-time cost at startup)
-		// =========================================================================
-		if (m_UseIBL)
-		{
-			auto iblStart = std::chrono::high_resolution_clock::now();
-
-			m_IrradianceMap = VizEngine::CubemapUtils::GenerateIrradianceMap(m_SkyboxCubemap, 32);
-			m_PrefilteredMap = VizEngine::CubemapUtils::GeneratePrefilteredMap(m_SkyboxCubemap, 512);
-			m_BRDFLut = VizEngine::CubemapUtils::GenerateBRDFLUT(512);
-
-			auto iblEnd = std::chrono::high_resolution_clock::now();
-			auto iblDuration = std::chrono::duration_cast<std::chrono::milliseconds>(iblEnd - iblStart);
-
-			if (m_IrradianceMap && m_PrefilteredMap && m_BRDFLut)
-			{
-				VP_INFO("IBL maps generated in {}ms", iblDuration.count());
-			}
-			else
-			{
-				VP_ERROR("Failed to generate IBL maps - IBL disabled");
-				m_UseIBL = false;
-			}
-		}
-
 		// =========================================================================
 		// Material System Setup (Chapter 42)
 		// =========================================================================
 		m_PBRMaterial = std::make_shared<VizEngine::PBRMaterial>(m_DefaultLitShader, "Scene PBR Material");

-		// Textures that are the same for every object
-		m_PBRMaterial->SetIrradianceMap(m_IrradianceMap);
-		m_PBRMaterial->SetPrefilteredMap(m_PrefilteredMap);
-		m_PBRMaterial->SetBRDFLUT(m_BRDFLut);
-
 		// =========================================================================
 		// Create Scene Renderer (Chapter 43)
 		// =========================================================================
...

 		// Wire up external resources
 		m_SceneRenderer->SetPBRMaterial(m_PBRMaterial);
-		m_SceneRenderer->SetIBLMaps(m_IrradianceMap, m_PrefilteredMap, m_BRDFLut);
-		m_SceneRenderer->SetUseIBL(m_UseIBL);
-		m_SceneRenderer->SetIBLIntensity(m_IBLIntensity);
-		m_SceneRenderer->SetSkybox(m_Skybox.get());
-		m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
-		m_SceneRenderer->SetClearColor(m_ClearColor);

 		// Outline settings
 		auto outlineShader = std::make_shared<VizEngine::Shader>("resources/shaders/outline.shader");
...
 		// Chapter 52: An object that is also a light
 		// =========================================================================
 		CreateLamp();
+
+		// =========================================================================
+		// Chapter 58b: The sky and the look of the scene
+		// =========================================================================
+		CreateEnvironments();
 	}

 	void OnUpdate(float deltaTime) override
...
 		if (m_SceneRenderer)
 		{
 			m_SceneRenderer->SetUseIBL(m_UseIBL);
-			m_SceneRenderer->SetIBLIntensity(m_IBLIntensity);
 			m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
-			m_SceneRenderer->SetClearColor(m_ClearColor);
-			m_SceneRenderer->SetLowerHemisphereColor(m_LowerHemisphereColor);
-			m_SceneRenderer->SetLowerHemisphereIntensity(m_LowerHemisphereIntensity);
 			m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
 			m_SceneRenderer->SetOutlineColor(m_OutlineColor);
 			m_SceneRenderer->SetOutlineScale(m_OutlineScale);
...
 			show("World normals", m_SceneRenderer->GetDepthPrepass()->GetNormalTexture());
 		if (m_SceneRenderer->GetEnableSSAO())
 			show("SSAO (red: open, black: occluded)", m_SceneRenderer->GetSSAO()->GetTexture());
-		if (m_SceneRenderer->GetEnableSSR() && m_UseIBL)
+		if (m_SceneRenderer->GetEnableSSR() && m_SceneRenderer->IsUsingIBL())
 			show("SSR (what a mirror would show)", m_SceneRenderer->GetSSR()->GetTexture());

 		// Tiles, heatmap and G-buffer
...
 	{
 		auto& registry = m_Scene.GetRegistry();

-		uiManager.Text("Background");
-		uiManager.ColorEdit4("Clear Color", m_ClearColor);
-		uiManager.Separator();
-
 		uiManager.Text("Animation");
 		uiManager.SliderFloat("Animation Speed", &m_AnimationSpeed, 0.0f, 5.0f);
 		uiManager.Separator();
...
 		}
 	}

+	// Switches for experiments. The values are in the entity "Environment" (Chapter 58b)
 	void DrawSkybox(VizEngine::UIManager& uiManager)
 	{
 		uiManager.Checkbox("Show Skybox", &m_ShowSkybox);
-
-		if (m_SkyboxCubemap)
-		{
-			uiManager.Text("Cubemap: %dx%d per face", m_SkyboxCubemap->GetWidth(), m_SkyboxCubemap->GetHeight());
-		}
-		else
-		{
-			uiManager.Text("Cubemap: Not loaded");
-		}
 	}

 	void DrawIBL(VizEngine::UIManager& uiManager)
 	{
 		uiManager.Checkbox("Use IBL", &m_UseIBL);
-		uiManager.SliderFloat("IBL Intensity", &m_IBLIntensity, 0.0f, 2.0f);
-
-		if (m_IrradianceMap && m_PrefilteredMap && m_BRDFLut)
-		{
-			uiManager.Text("Irradiance: 32x32 cubemap");
-			uiManager.Text("Prefiltered: 512x512 cubemap (5 mips)");
-			uiManager.Text("BRDF LUT: 512x512 RG texture");
-		}
-		else
-		{
-			uiManager.Text("IBL maps not generated!");
-		}
-
-		uiManager.Separator();
-		uiManager.Text("Lower Hemisphere");
-		uiManager.ColorEdit3("Ground Color", &m_LowerHemisphereColor.x);
-		uiManager.SliderFloat("Ground Intensity", &m_LowerHemisphereIntensity, 0.0f, 1.0f);
+		if (m_UseIBL && !m_SceneRenderer->IsUsingIBL())
+			uiManager.Text("Off: the scene has no sky");
 	}

 	void DrawToneMapping(VizEngine::UIManager& uiManager)
...
 			uiManager.Text("Always on: Forward+ needs it");
 		else if (path == VizEngine::RenderPathType::Deferred)
 			uiManager.Text("Not used: Deferred has a G-buffer");
-		else if (m_SceneRenderer->GetEnableSSAO() || (m_SceneRenderer->GetEnableSSR() && m_UseIBL))
+		else if (m_SceneRenderer->GetEnableSSAO() || (m_SceneRenderer->GetEnableSSR() && m_SceneRenderer->IsUsingIBL()))
 			uiManager.Text("On: SSAO or SSR needs it");
 	}

...
 		bool enableSSR = m_SceneRenderer->GetEnableSSR();
 		if (uiManager.Checkbox("Enable SSR", &enableSSR))
 			m_SceneRenderer->SetEnableSSR(enableSSR);
-		if (!m_UseIBL)
+		if (!m_SceneRenderer->IsUsingIBL())
 			uiManager.Text("Off: SSR replaces a part of the IBL");

 		int steps = ssr->GetStepCount();
...
 		m_Scene.SetParent(lamp, pivot, false);
 	}

+	// Chapter 58b: what the scene looks like
+	void CreateEnvironments()
+	{
+		auto& registry = m_Scene.GetRegistry();
+		const auto sky = VizEngine::Assets::GetSky("assets/polyhaven/qwantani_dusk_2_puresky_2k.hdr");
+
+		const entt::entity dusk = m_Scene.Create("Environment");
+		registry.emplace<VizEngine::Environment>(dusk).SkyPtr = sky;
+	}
+
 	// Create a grid of instanced cubes
 	void SetupInstancingDemo()
 	{
...
 	// Shadow map, normals, occlusion and other textures (Chapter 50)
 	bool m_ShowDebugViews = false;

-	// Skybox
-	std::shared_ptr<VizEngine::Texture> m_SkyboxCubemap;
-	std::unique_ptr<VizEngine::Skybox> m_Skybox;
+	// Switches for experiments. What the sky looks like is in the scene (Chapter 58b)
 	bool m_ShowSkybox = true;
-
-	// IBL maps (Chapter 38)
-	std::shared_ptr<VizEngine::Texture> m_IrradianceMap;
-	std::shared_ptr<VizEngine::Texture> m_PrefilteredMap;
-	std::shared_ptr<VizEngine::Texture> m_BRDFLut;
 	bool m_UseIBL = true;
-	float m_IBLIntensity = 0.3f;  // Balance between direct and ambient lighting
-
-	// Lower hemisphere fallback
-	glm::vec3 m_LowerHemisphereColor = glm::vec3(0.15f, 0.15f, 0.2f);  // Slightly blue-ish ground
-	float m_LowerHemisphereIntensity = 0.5f;

 	// Material System (Chapter 42)
 	std::shared_ptr<VizEngine::PBRMaterial> m_PBRMaterial;
...
 	std::shared_ptr<VizEngine::Shader> m_InstancedShader;

 	// Runtime state
-	float m_ClearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
 	float m_AnimationSpeed = 1.0f;  // Factor for the time of all systems
 	entt::entity m_SelectedObject = entt::null;
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique
```

Most of these lines are red. What the Sandbox did in about sixty lines, from the photo to the IBL maps, is now one call of `GetSky()`.

Start the program. It looks as before, but **Environment** is in the list of objects, and it has the values that you had to look for in three sections.

---

## Step 4: A Number with a Name

The second component has a field that is different from all others. `ToneMapping` is a number from 0 to 4, and each number stands for a curve. In the inspector, a field where you type a 3 would not help anybody. And in a file, `"ToneMapping": 3` says nothing.

We could make it an `enum class`. But then `FieldValue` would need a type for each enum of each program. Instead, the field stays an `int`, and we give it a list of names.

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.h`:**

```diff
 		bool Degrees = false; // Radians in memory, degrees for people
 		bool Hidden = false;  // Not in the inspector, but copied and saved
 		bool Color = false;   // From 0 to 1, with a color picker (Chapter 58b)
+		std::vector<std::string> Choices = {};  // Names for the values 0, 1, 2... of an int (Chapter 58b)
 	};

 	/**
...
 			return *this;
 		}

+		// A number that stands for one of these names. Files contain the name (Chapter 58b)
+		ComponentBuilder& Choice(const std::string& name, int Component::* member, const std::vector<std::string>& choices)
+		{
+			Field(name, member);
+			m_Type.Fields.back().Choices = choices;
+			return *this;
+		}
+
 		// State that only a system changes. A copy without it would be wrong
 		template <typename Value>
 		ComponentBuilder& Hidden(const std::string& name, Value Component::* member)
```

**Update `VizEngine/src/VizEngine/GUI/Inspector.cpp`:**

```diff

 		void operator()(int* value) const
 		{
+			// A list, if the numbers have names (Chapter 58b)
+			if (!Field.Choices.empty())
+			{
+				std::vector<const char*> names;
+				for (const std::string& choice : Field.Choices)
+					names.push_back(choice.c_str());
+				UI.Combo(Field.Name.c_str(), value, names.data(), static_cast<int>(names.size()));
+				return;
+			}
 			UI.DragInt(Field.Name.c_str(), value, static_cast<int>(Field.Range.Min), static_cast<int>(Field.Range.Max));
 		}

```

**Update `VizEngine/src/VizEngine/Core/ComponentFile.cpp`:**

```diff
 		json& Object;

 		void operator()(const float* value) const { Object[Field.Name] = *value; }
-		void operator()(const int* value) const { Object[Field.Name] = *value; }
+		void operator()(const int* value) const
+		{
+			// A name says more than a number, and stays right when the list gets a new order (Chapter 58b)
+			if (*value >= 0 && *value < static_cast<int>(Field.Choices.size()))
+				Object[Field.Name] = Field.Choices[*value];
+			else
+				Object[Field.Name] = *value;
+		}
+
 		void operator()(const bool* value) const { Object[Field.Name] = *value; }
 		void operator()(const std::string* value) const { Object[Field.Name] = *value; }

...

 		void operator()(int* value) const
 		{
-			if (Entry.is_number_integer()) *value = Entry.get<int>();
-			else Warn("a whole number");
+			// The number of a name. Without a name for it, the number itself (Chapter 58b)
+			const auto& choices = Field.Choices;
+			const auto choice = Entry.is_string() ? std::find(choices.begin(), choices.end(), Entry.get<std::string>()) : choices.end();
+
+			if (choice != choices.end()) *value = static_cast<int>(choice - choices.begin());
+			else if (Entry.is_number_integer()) *value = Entry.get<int>();
+			else Warn(choices.empty() ? "a whole number" : "one of the names in the list");
 		}

 		void operator()(bool* value) const
```

**A file contains the name, not the number.** You can read it, and it stays correct if somebody sorts the list in another way.

**A number that has no name is written as a number.** This should not happen. But if it does, the value is still there after saving and loading. The reader takes both, a known name or a number. For anything else, it warns, and the old value stays.

---

## Step 5: Post-Processing

**Update `VizEngine/src/VizEngine/Core/Components.h`:**

```diff
 		glm::vec3 Background = glm::vec3(0.1f, 0.1f, 0.15f);
 	};

+	// What happens to the finished picture (Chapters 39 to 41). Only works next to an Environment.
+	// How bright the display is belongs to the user, so gamma is not here (Chapter 58b)
+	struct PostProcessing
+	{
+		float Exposure = 1.0f;
+		int ToneMapping = 3;  // ACES. The names are in ComponentRegistry.cpp
+		float WhitePoint = 4.0f;
+
+		float BloomThreshold = 1.5f;
+		float BloomKnee = 0.5f;
+		float BloomIntensity = 0.04f;  // 0: no bloom
+		int BloomBlurPasses = 5;
+
+		bool ColorGrading = false;
+		float LUTContribution = 1.0f;
+		float Saturation = 1.0f;
+		float Contrast = 1.0f;
+		float Brightness = 0.0f;
+	};
+
 	// Without data: it only matters whether an entity has it.
 	// The renderer leaves out meshes and lights that are disabled, and everything below them
 	struct Disabled {};
```

**Update `VizEngine/src/VizEngine/Core/ComponentRegistry.cpp`:**

```diff
 			.Color("GroundColor", &Environment::GroundColor)
 			.Field("GroundIntensity", &Environment::GroundIntensity, { 0.0f, 1.0f })
 			.Color("Background", &Environment::Background);
+		ComponentRegistry::Register<PostProcessing>("PostProcessing")
+			.Field("Exposure", &PostProcessing::Exposure, { 0.1f, 5.0f })
+			// The order of the numbers in tonemapping.shader
+			.Choice("ToneMapping", &PostProcessing::ToneMapping,
+				{ "Reinhard", "Reinhard Extended", "Exposure", "ACES Filmic", "Uncharted 2" })
+			.Field("WhitePoint", &PostProcessing::WhitePoint, { 1.0f, 20.0f })
+			.Field("BloomThreshold", &PostProcessing::BloomThreshold, { 0.0f, 5.0f })
+			.Field("BloomKnee", &PostProcessing::BloomKnee, { 0.0f, 1.0f })
+			.Field("BloomIntensity", &PostProcessing::BloomIntensity, { 0.0f, 0.2f })
+			.Field("BloomBlurPasses", &PostProcessing::BloomBlurPasses, { 1.0f, 10.0f })
+			.Field("ColorGrading", &PostProcessing::ColorGrading)
+			.Field("LUTContribution", &PostProcessing::LUTContribution, { 0.0f, 1.0f })
+			.Field("Saturation", &PostProcessing::Saturation, { 0.0f, 2.0f })
+			.Field("Contrast", &PostProcessing::Contrast, { 0.5f, 2.0f })
+			.Field("Brightness", &PostProcessing::Brightness, { -0.5f, 0.5f });

 		ComponentRegistry::Register<Disabled>("Disabled").NotInInspector();
 		// Its matrices are only on the GPU. A copy uses the same buffer
```

The ranges and the names are the ones that the Sandbox had in its panels.

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.h`:**

```diff
 // VizEngine/src/VizEngine/Renderer/PostProcessPipeline.h
 // Chapter 43: Composes Bloom + Tone Mapping + Color Grading (extracted from SandboxApp).
 // Chapter 50: Can write to a part of the window only, and measures its passes.
+// Chapter 58b: The look comes from the scene. Only what belongs to the user or the program stays here.

 #pragma once

...
 	class FullscreenQuad;
 	class Renderer;
 	class GPUTimer;
+	struct PostProcessing;

 	/**
 	 * A part of the window, from its bottom to its top (Chapter 50).
...
 		/**
 		 * Process the HDR buffer and render to the default framebuffer (screen).
 		 * @param hdrColorTexture The HDR scene color texture
+		 * @param look Exposure, bloom and colors, from the scene (Chapter 58b)
 		 * @param renderer The renderer for state management
 		 * @param windowWidth Window width for viewport
 		 * @param windowHeight Window height for viewport
 		 * @param region The part of the window to write, or null for all of it (Chapter 50)
 		 * @param timer Measures bloom and tone mapping, may be null (Chapter 50)
 		 */
-		void Process(std::shared_ptr<Texture> hdrColorTexture, Renderer& renderer,
+		void Process(std::shared_ptr<Texture> hdrColorTexture, const PostProcessing& look, Renderer& renderer,
 		             int windowWidth, int windowHeight,
 		             const ScreenRegion* region = nullptr, GPUTimer* timer = nullptr);

...

 		bool IsValid() const { return m_IsValid; }

-		// Bloom settings
+		// The user can switch bloom off, but only the scene says how strong it is (Chapter 58b)
 		void SetEnableBloom(bool enable) { m_EnableBloom = enable; }
-		void SetBloomThreshold(float threshold) { m_BloomThreshold = threshold; }
-		void SetBloomKnee(float knee) { m_BloomKnee = knee; }
-		void SetBloomIntensity(float intensity) { m_BloomIntensity = intensity; }
-		void SetBloomBlurPasses(int passes) { m_BloomBlurPasses = passes; }
-
 		bool GetEnableBloom() const { return m_EnableBloom; }
-		float GetBloomThreshold() const { return m_BloomThreshold; }
-		float GetBloomKnee() const { return m_BloomKnee; }
-		float GetBloomIntensity() const { return m_BloomIntensity; }
-		int GetBloomBlurPasses() const { return m_BloomBlurPasses; }
-
-		// Tone mapping settings
-		void SetToneMappingMode(int mode) { m_ToneMappingMode = mode; }
-		void SetExposure(float exposure) { m_Exposure = exposure; }
-		void SetGamma(float gamma) { m_Gamma = gamma; }
-		void SetWhitePoint(float wp) { m_WhitePoint = wp; }

-		int GetToneMappingMode() const { return m_ToneMappingMode; }
-		float GetExposure() const { return m_Exposure; }
+		// Depends on the display
+		void SetGamma(float gamma) { m_Gamma = gamma; }
 		float GetGamma() const { return m_Gamma; }
-		float GetWhitePoint() const { return m_WhitePoint; }
-
-		// Color grading settings
-		void SetEnableColorGrading(bool enable) { m_EnableColorGrading = enable; }
-		void SetLUTContribution(float contrib) { m_LUTContribution = contrib; }
-		void SetSaturation(float sat) { m_Saturation = sat; }
-		void SetContrast(float contrast) { m_Contrast = contrast; }
-		void SetBrightness(float brightness) { m_Brightness = brightness; }

 		/**
 		 * Replace the neutral LUT. Null is ignored.
 		 */
 		void SetColorGradingLUT(std::unique_ptr<Texture3D> lut);

-		bool GetEnableColorGrading() const { return m_EnableColorGrading; }
-		float GetLUTContribution() const { return m_LUTContribution; }
-		float GetSaturation() const { return m_Saturation; }
-		float GetContrast() const { return m_Contrast; }
-		float GetBrightness() const { return m_Brightness; }
-
 	private:
 		// Bloom processor
 		std::unique_ptr<Bloom> m_Bloom;
...
 		// Color grading
 		std::unique_ptr<Texture3D> m_ColorGradingLUT;

-		// Bloom parameters
 		bool m_EnableBloom = true;
-		float m_BloomThreshold = 1.5f;
-		float m_BloomKnee = 0.5f;
-		float m_BloomIntensity = 0.04f;
-		int m_BloomBlurPasses = 5;
-
-		// Tone mapping parameters
-		int m_ToneMappingMode = 3;  // ACES
-		float m_Exposure = 1.0f;
 		float m_Gamma = 2.2f;
-		float m_WhitePoint = 4.0f;
-
-		// Color grading parameters
-		bool m_EnableColorGrading = false;
-		float m_LUTContribution = 1.0f;
-		float m_Saturation = 1.0f;
-		float m_Contrast = 1.0f;
-		float m_Brightness = 0.0f;

 		int m_Width, m_Height;
 		bool m_IsValid = false;
```

**Update `VizEngine/src/VizEngine/Renderer/PostProcessPipeline.cpp`:**

```diff

 #include "PostProcessPipeline.h"
 #include "Bloom.h"
+#include "VizEngine/Core/Components.h"
 #include "VizEngine/OpenGL/Shader.h"
 #include "VizEngine/OpenGL/Texture.h"
 #include "VizEngine/OpenGL/Texture3D.h"
...
 	}

 	void PostProcessPipeline::Process(std::shared_ptr<Texture> hdrColorTexture,
+	                                  const PostProcessing& look,
 	                                  Renderer& renderer,
 	                                  int windowWidth, int windowHeight,
 	                                  const ScreenRegion* region, GPUTimer* timer)
...

 		// Pass 1: Bloom processing
 		std::shared_ptr<Texture> bloomTexture = nullptr;
-		if (m_EnableBloom && m_Bloom && m_Bloom->IsValid())
+		if (m_EnableBloom && look.BloomIntensity > 0.0f && m_Bloom && m_Bloom->IsValid())
 		{
-			m_Bloom->SetThreshold(m_BloomThreshold);
-			m_Bloom->SetKnee(m_BloomKnee);
-			m_Bloom->SetBlurPasses(m_BloomBlurPasses);
+			m_Bloom->SetThreshold(look.BloomThreshold);
+			m_Bloom->SetKnee(look.BloomKnee);
+			// A file can contain any number, and each pass costs time (Chapter 58b)
+			m_Bloom->SetBlurPasses(std::clamp(look.BloomBlurPasses, 1, 10));

 			GPUTimer::Scope scope(timer, "Bloom");  // Chapter 50
 			bloomTexture = m_Bloom->Process(hdrColorTexture);
...
 		m_ToneMappingShader->SetInt("u_HDRBuffer", TextureSlots::HDRBuffer);

 		// Tone mapping parameters
-		m_ToneMappingShader->SetInt("u_ToneMappingMode", m_ToneMappingMode);
-		m_ToneMappingShader->SetFloat("u_Exposure", m_Exposure);
+		m_ToneMappingShader->SetInt("u_ToneMappingMode", look.ToneMapping);
+		m_ToneMappingShader->SetFloat("u_Exposure", look.Exposure);
 		m_ToneMappingShader->SetFloat("u_Gamma", m_Gamma);
-		m_ToneMappingShader->SetFloat("u_WhitePoint", m_WhitePoint);
+		m_ToneMappingShader->SetFloat("u_WhitePoint", look.WhitePoint);

 		// Bloom (only enable when the texture is actually available)
-		bool enableBloom = m_EnableBloom && bloomTexture;
+		bool enableBloom = bloomTexture != nullptr;
 		m_ToneMappingShader->SetBool("u_EnableBloom", enableBloom);
-		m_ToneMappingShader->SetFloat("u_BloomIntensity", m_BloomIntensity);
+		m_ToneMappingShader->SetFloat("u_BloomIntensity", look.BloomIntensity);
 		if (enableBloom)
 		{
 			bloomTexture->Bind(TextureSlots::BloomTexture);
...
 		}

 		// Color grading (only enable when the LUT is actually available)
-		bool enableColorGrading = m_EnableColorGrading && m_ColorGradingLUT;
+		bool enableColorGrading = look.ColorGrading && m_ColorGradingLUT;
 		m_ToneMappingShader->SetBool("u_EnableColorGrading", enableColorGrading);
-		m_ToneMappingShader->SetFloat("u_LUTContribution", m_LUTContribution);
-		m_ToneMappingShader->SetFloat("u_Saturation", m_Saturation);
-		m_ToneMappingShader->SetFloat("u_Contrast", m_Contrast);
-		m_ToneMappingShader->SetFloat("u_Brightness", m_Brightness);
+		m_ToneMappingShader->SetFloat("u_LUTContribution", look.LUTContribution);
+		m_ToneMappingShader->SetFloat("u_Saturation", look.Saturation);
+		m_ToneMappingShader->SetFloat("u_Contrast", look.Contrast);
+		m_ToneMappingShader->SetFloat("u_Brightness", look.Brightness);

 		if (enableColorGrading)
 		{
...
 			auto oldBloom = std::move(m_Bloom);
 			m_Bloom = std::make_unique<Bloom>(std::max(width / 2, 1), std::max(height / 2, 1));

-			if (m_Bloom && m_Bloom->IsValid())
-			{
-				m_Bloom->SetThreshold(m_BloomThreshold);
-				m_Bloom->SetKnee(m_BloomKnee);
-				m_Bloom->SetBlurPasses(m_BloomBlurPasses);
-			}
-			else
+			if (!m_Bloom->IsValid())
 			{
 				VP_CORE_ERROR("PostProcessPipeline: Failed to recreate Bloom on resize, restoring old");
 				m_Bloom = std::move(oldBloom);
```

**Twenty-four functions are gone**, and one parameter is new. `look` has all values, and the pipeline does not have to remember them. What stays belongs to somebody else: the switch for bloom and gamma to the user, and the color table to the program.

**`look.BloomIntensity > 0.0f`**: bloom that is multiplied by 0 cannot be seen, but its passes would still take time. So 0 means "no bloom", and the component needs no switch of its own.

**`std::clamp()` for the blur passes.** The slider ends at 10, but the slider is only one way to set the value. A file can say 1000000, and then the GPU would be busy with a single frame for a very long time.

**`OnResize()`** does not set the values of the new `Bloom` any more, because `Process()` sets them in every frame.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 	class Skybox;
 	struct GraphicsSettings;
 	struct Environment;
+	struct PostProcessing;

 	/**
 	 * SceneRenderer orchestrates the full rendering pipeline:
...
 		 * Everything in a frame after the shadow pass, for one side.
 		 */
 		void RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData,
-			const Environment& environment);
+			const Environment& environment, const PostProcessing& look);

 		/**
 		 * The entity that decides how the picture looks, or entt::null (Chapter 58b).
```

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff
 		m_LightManager->Upload();
 		m_LightManager->Bind(0);

-		// Without an environment: black, and no light from a sky (Chapter 58b)
+		// Without an environment: black, no light from a sky, and the default values (Chapter 58b)
 		Environment environment;
 		environment.Background = glm::vec3(0.0f);
+		PostProcessing look;
 		const auto& registry = scene.GetRegistry();
 		if (const entt::entity entity = FindEnvironment(scene); entity != entt::null)
+		{
 			environment = registry.get<Environment>(entity);
+			if (const auto* found = registry.try_get<PostProcessing>(entity))
+				look = *found;
+		}
 		const Sky* sky = environment.SkyPtr.get();
 		m_IsUsingIBL = m_UseIBL && m_BRDFLut && sky && sky->GetIrradianceMap() && sky->GetPrefilteredMap();

...
 			compareSide.Region = &right;

 			// Side B first: the sides share their framebuffers, and debug views should show side A
-			RenderSide(compareSide, scene, camera, renderer, shadowData, environment);
+			RenderSide(compareSide, scene, camera, renderer, shadowData, environment, look);
 			m_CompareTimer->EndFrame();
 		}

-		RenderSide(side, scene, camera, renderer, shadowData, environment);
+		RenderSide(side, scene, camera, renderer, shadowData, environment, look);
 		m_Timer->EndFrame();
 	}

...
 	}

 	void SceneRenderer::RenderSide(const Side& side, Scene& scene, Camera& camera, Renderer& renderer, const ShadowData& shadowData,
-		const Environment& environment)
+		const Environment& environment, const PostProcessing& look)
 	{
 		const bool drawInstanced = m_InstancedShader != nullptr;

...
 		// =====================================================================
 		if (m_PostProcess && m_PostProcess->IsValid() && m_HDRColorTexture)
 		{
-			m_PostProcess->Process(m_HDRColorTexture, renderer, m_Width, m_Height, side.Region, side.Timer);
+			m_PostProcess->Process(m_HDRColorTexture, look, renderer, m_Width, m_Height, side.Region, side.Timer);
 		}

 		// Re-enable depth test (post-processing disables it)
```

`PostProcessing` is read only from the entity that has the environment. If it has none, the default values are used.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	void DrawToneMapping(VizEngine::UIManager& uiManager)
 	{
 		auto* postProcess = m_SceneRenderer->GetPostProcess();
-		if (postProcess)
-		{
-			int toneMode = postProcess->GetToneMappingMode();
-			float exposure = postProcess->GetExposure();
-			float gamma = postProcess->GetGamma();
-			float whitePoint = postProcess->GetWhitePoint();
-
-			const char* toneMappingModes[] = {
-				"Reinhard", "Reinhard Extended", "Exposure", "ACES Filmic", "Uncharted 2"
-			};
-			if (uiManager.Combo("Tone Mapping", &toneMode, toneMappingModes, 5))
-				postProcess->SetToneMappingMode(toneMode);
-
-			if (toneMode != 0)
-			{
-				if (uiManager.SliderFloat("Exposure", &exposure, 0.1f, 5.0f))
-					postProcess->SetExposure(exposure);
-				uiManager.Text("(%.2f f-stops)", std::log2(exposure));
-			}
-
-			if (toneMode == 1)
-			{
-				if (uiManager.SliderFloat("White Point", &whitePoint, 1.0f, 20.0f))
-					postProcess->SetWhitePoint(whitePoint);
-			}
-
-			if (uiManager.SliderFloat("Gamma", &gamma, 1.8f, 2.6f))
-				postProcess->SetGamma(gamma);
-		}
-
-		uiManager.Separator();
+		float gamma = postProcess->GetGamma();
+		if (uiManager.SliderFloat("Gamma", &gamma, 1.8f, 2.6f))
+			postProcess->SetGamma(gamma);

-		if (m_SceneRenderer)
+		if (auto hdrFB = m_SceneRenderer->GetHDRFramebuffer())
 		{
-			auto hdrFB = m_SceneRenderer->GetHDRFramebuffer();
-			if (hdrFB)
-			{
-				uiManager.Text("HDR Buffer: %dx%d RGB16F", hdrFB->GetWidth(), hdrFB->GetHeight());
-				uiManager.Text("Memory: ~%.2f MB",
-					(hdrFB->GetWidth() * hdrFB->GetHeight() * 6) / (1024.0f * 1024.0f));
-			}
+			uiManager.Text("HDR Buffer: %dx%d RGB16F", hdrFB->GetWidth(), hdrFB->GetHeight());
+			uiManager.Text("Memory: ~%.2f MB",
+				(hdrFB->GetWidth() * hdrFB->GetHeight() * 6) / (1024.0f * 1024.0f));
 		}
 	}

 	void DrawPostProcessing(VizEngine::UIManager& uiManager)
 	{
 		auto* postProcess = m_SceneRenderer->GetPostProcess();
-		if (postProcess)
-		{
-			if (uiManager.CollapsingHeader("Bloom"))
-			{
-				bool enableBloom = postProcess->GetEnableBloom();
-				float threshold = postProcess->GetBloomThreshold();
-				float knee = postProcess->GetBloomKnee();
-				float intensity = postProcess->GetBloomIntensity();
-				int blurPasses = postProcess->GetBloomBlurPasses();
-
-				if (uiManager.Checkbox("Enable Bloom", &enableBloom))
-					postProcess->SetEnableBloom(enableBloom);
-				if (uiManager.SliderFloat("Threshold", &threshold, 0.0f, 5.0f))
-					postProcess->SetBloomThreshold(threshold);
-				if (uiManager.SliderFloat("Knee", &knee, 0.0f, 1.0f))
-					postProcess->SetBloomKnee(knee);
-				if (uiManager.SliderFloat("Intensity", &intensity, 0.0f, 0.2f))
-					postProcess->SetBloomIntensity(intensity);
-				if (uiManager.SliderInt("Blur Passes", &blurPasses, 1, 10))
-					postProcess->SetBloomBlurPasses(blurPasses);
-			}
-
-			if (uiManager.CollapsingHeader("Color Grading"))
-			{
-				bool enableCG = postProcess->GetEnableColorGrading();
-				float lutContrib = postProcess->GetLUTContribution();
-				float saturation = postProcess->GetSaturation();
-				float contrast = postProcess->GetContrast();
-				float brightness = postProcess->GetBrightness();
-
-				if (uiManager.Checkbox("Enable Color Grading", &enableCG))
-					postProcess->SetEnableColorGrading(enableCG);
-				if (uiManager.SliderFloat("LUT Contribution", &lutContrib, 0.0f, 1.0f))
-					postProcess->SetLUTContribution(lutContrib);
-				uiManager.Separator();
-				uiManager.Text("Parametric Controls");
-				if (uiManager.SliderFloat("Saturation", &saturation, 0.0f, 2.0f))
-					postProcess->SetSaturation(saturation);
-				if (uiManager.SliderFloat("Contrast", &contrast, 0.5f, 2.0f))
-					postProcess->SetContrast(contrast);
-				if (uiManager.SliderFloat("Brightness", &brightness, -0.5f, 0.5f))
-					postProcess->SetBrightness(brightness);
-			}
-		}
+		bool enableBloom = postProcess->GetEnableBloom();
+		if (uiManager.Checkbox("Enable Bloom", &enableBloom))
+			postProcess->SetEnableBloom(enableBloom);
 	}

 	void DrawDepthPrepass(VizEngine::UIManager& uiManager)
...

 		const entt::entity dusk = m_Scene.Create("Environment");
 		registry.emplace<VizEngine::Environment>(dusk).SkyPtr = sky;
+		registry.emplace<VizEngine::PostProcessing>(dusk);
 	}

 	// Create a grid of instanced cubes
```

Both components have only simple values if there is no sky, so we can test them without OpenGL.

**Update `Tests/src/ComponentRegistryTests.cpp`:**

```diff
 	CHECK(ComponentRegistry::Find("Gate") == nullptr);
 	CHECK(ComponentRegistry::Find("TestDoor")->Fields.size() == 6);
 }
+
+// Chapter 58b
+
+TEST_CASE_FIXTURE(ComponentFixture, "The look of a scene survives JSON")
+{
+	auto& environment = Registry.emplace<Environment>(Entity);  // Without a sky, which needs OpenGL
+	environment.IBLIntensity = 0.7f;
+	environment.GroundColor = glm::vec3(0.1f, 0.2f, 0.3f);
+	auto& look = Registry.emplace<PostProcessing>(Entity);
+	look.ToneMapping = 1;
+	look.ColorGrading = true;
+	look.Brightness = -0.2f;
+
+	const std::string text = ToJson(Registry, Entity);
+	CHECK(text.find("\"Reinhard Extended\"") != std::string::npos);
+	CHECK(text.find("\"Sky\"") == std::string::npos);
+
+	const entt::entity copy = Registry.create();
+	REQUIRE(FromJson(text, Registry, copy));
+	CHECK(Registry.get<Environment>(copy).SkyPtr == nullptr);
+	CHECK(Registry.get<Environment>(copy).IBLIntensity == 0.7f);
+	CHECK(Registry.get<Environment>(copy).GroundColor == glm::vec3(0.1f, 0.2f, 0.3f));
+	CHECK(Registry.get<PostProcessing>(copy).ToneMapping == 1);
+	CHECK(Registry.get<PostProcessing>(copy).ColorGrading);
+	CHECK(Registry.get<PostProcessing>(copy).Brightness == -0.2f);
+}
+
+TEST_CASE_FIXTURE(ComponentFixture, "A choice is a known name or a number")
+{
+	auto& look = Registry.emplace<PostProcessing>(Entity);
+	REQUIRE(FromJson(R"({ "PostProcessing": { "ToneMapping": "Uncharted 2" } })", Registry, Entity));
+	CHECK(look.ToneMapping == 4);
+	REQUIRE(FromJson(R"({ "PostProcessing": { "ToneMapping": "Sepia" } })", Registry, Entity));
+	CHECK(look.ToneMapping == 4);
+	REQUIRE(FromJson(R"({ "PostProcessing": { "ToneMapping": 2 } })", Registry, Entity));
+	CHECK(look.ToneMapping == 2);
+
+	// Nobody has a name for 9, so the number stays a number
+	look.ToneMapping = 9;
+	const std::string text = ToJson(Registry, Entity);
+	look.ToneMapping = 0;
+	REQUIRE(FromJson(text, Registry, Entity));
+	CHECK(look.ToneMapping == 9);
+}
```

---

## Step 6: A Second Look

One environment shows that nothing is broken. Two show what it is good for.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_Scene.SetParent(lamp, pivot, false);
 	}

-	// Chapter 58b: what the scene looks like
+	// Chapter 58b: one sky, two looks. Switch them with the checkbox Active
 	void CreateEnvironments()
 	{
 		auto& registry = m_Scene.GetRegistry();
...
 		const entt::entity dusk = m_Scene.Create("Environment");
 		registry.emplace<VizEngine::Environment>(dusk).SkyPtr = sky;
 		registry.emplace<VizEngine::PostProcessing>(dusk);
+
+		// Weaker colors and shadows, and a darker picture
+		const entt::entity overcast = m_Scene.Create("Overcast Environment");
+		auto& environment = registry.emplace<VizEngine::Environment>(overcast);
+		environment.SkyPtr = sky;
+		environment.IBLIntensity = 0.6f;
+		environment.GroundColor = glm::vec3(0.15f);
+		auto& look = registry.emplace<VizEngine::PostProcessing>(overcast);
+		look.Exposure = 0.6f;
+		look.ColorGrading = true;
+		look.LUTContribution = 0.0f;  // The color table of the Sandbox is a warm one
+		look.Saturation = 0.3f;
+		look.Contrast = 0.9f;
+		m_Scene.SetEnabled(overcast, false);  // Only one at a time
 	}

 	// Create a grid of instanced cubes
```

**Both use the same sky.** `Assets` loads the photo once, and both components have a pointer to it. The list in **Assets** shows two users.

**It starts disabled.** It is newer than the first one, so it would win.

**`LUTContribution` is 0**, because the color table of the Sandbox turns bright colors toward orange (**Chapter 41**). Here we want only the saturation and the contrast.

| Environment | Overcast Environment |
|---|---|
| ![The terrace at dusk, with a pale pink sky and strong colors](../images/58b-dusk.png) | ![The same terrace with weak colors and a gray sky, as on a cloudy day](../images/58b-overcast.png) |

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

Open **Scene Objects** for all of these.

1. **The picture has not changed.** We compared the first pictures of Chapters 58 and 58b in all three render paths. They are equal in every pixel.
2. **Everything is in one place.** Select **Environment**:

   ![The inspector of the entity Environment, with the fields of Environment and PostProcessing](../images/58b-inspector.png)

3. **Switch the look.** Select **Environment** and clear the checkbox **Active**. The background is black, and the metal has nothing to reflect but the lights. Select **Overcast Environment** and switch it on.
4. **Both at once.** Switch **Environment** on again. The picture stays gray, and the log says `2 environments are active, the picture uses only "Overcast Environment"`.
5. **No sky.** With only **Environment** active, click into the field **Sky**, delete the text and press Enter. You see the background color. **IBL** and **SSR** say that they are off.
6. **A wrong path.** Type `assets/no.hdr` and press Enter. Nobody can miss this:

   ![A pink sky, pink reflections in the metal sphere, and a red line in the panel with the name of the file](../images/58b-missing.png)

7. **Copy a look.** Select **Environment** and click **Duplicate**. The copy is newer, so you see the copy. Change its **Exposure**, then switch its **Active** off and on to compare it with the original.

---

## What does it cost?

Reading the components is a few lookups per frame. Loading a sky takes longer. On an NVIDIA RTX 5080, the CPU was busy for about 43 ms with the file, 4 ms with the cubemap and 24 ms with the two maps. If you type another path, the program stops for this long. That is about four frames.

One sky takes about 36 MB on the GPU. We loaded 20 different ones, took the last one away and clicked "Remove Unused". The memory went from 2098 MB up to 2821 MB, and back to 2100 MB. With the old setters of `PBRMaterial`, it stops at 2118 MB: the two maps of the last sky are still there.

---

## Limits of the Method

- **The look jumps.** Two environments cannot be mixed, so there is no slow change from day to evening.
- **An environment is everywhere.** Unity and Unreal can limit one to a part of the world, such as the inside of a house. Ours has no place, and a `Transform` on the same entity does nothing.
- **A sky is not reloaded** when its file changes. Use another name, or start again.
- **Loading blocks the program**, as for all our assets.
- **The ground color and the intensity need a sky.** Without IBL, the shader does not read them.
- **Color grading is all or nothing.** The table is still made in C++, and a scene can only say how strong it is.
- **The instanced cubes** have simple lighting of their own, without IBL, so the environment does not light them.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Black background and dark metal | No active entity has an `Environment` | Add one, or switch it on |
| A slider in the inspector does nothing | Another environment is active and newer | Look into the log, it says which one is used |
| The values of `PostProcessing` do nothing | It is on an entity without an `Environment` | Put both on the same entity |
| Bloom does not appear, whatever the scene says | It is off in **Quality** | Switch it on there |
| Memory does not come back after "Remove Unused" | Somebody still has a pointer to a texture of the sky, not to the `Sky` | Do not keep the maps. Ask the sky for them in every frame |
| `declaration of ... changes meaning of 'Sky'` | A member has the same name as its type | Call it `SkyPtr` |
| Everything is pink | The file of the sky is missing, or the path does not begin with `resources/` or `assets/` | Read the log, it has the full path |

---

## Milestone

**Chapter 58b Complete — Environment**

At this point, your engine has:

**Skies as assets**, loaded once, with an ID, and pink if the file is missing.

**The look of a scene in the scene**, as two components that the inspector shows, that `Duplicate()` copies and that can become JSON.

**A renderer that keeps no copy** of these values and reads them in every frame.

**Fields for colors and for choices** in the component registry.

**Three more tests**, and a second look of the same scene.

---

## Exercises

1. **A place for an environment.** Give `Environment` a radius. With 0 it is everywhere, as now. With another value it counts only while the camera is within this distance of its `Transform`. *Check:* place a dark environment around the pyramid and fly into it. Decide which one wins if the camera is in two of them.
2. **From day to evening.** Let exposure, bloom and saturation change slowly over two seconds when another environment becomes active. The sky itself may still jump. `ColorGrading` is a switch, so it must stay on until the change is over. *Check:* switch back in the middle of the change. The values must turn around where they are, without a jump.

---

## What's Next

A photo of a sky has one sun, in one place, at one time of day. If we turn our directional light, the sun in the photo stays where it is.

**Chapter 58c: Sky and Atmosphere** calculates the sky from the direction of the sun, and gives it a style that you can change.

> **Next:** [Chapter 58c: Sky and Atmosphere](58c_SkyAndAtmosphere.md)

> **Previous:** [Chapter 58: Component Registry](58_ComponentRegistry.md)

> **Index:** [Table of Contents](INDEX.md)
