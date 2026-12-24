\newpage

# Chapter 20: Model Loader (Materials)

Chapter 19 gave us geometry — the duck renders with correct shape and Blinn-Phong lighting. Every mesh still uses the scene object's default color and texture because we haven't taught the loader to read material data. This chapter does that.

glTF stores a base color, a roughness, and a texture for each material. Our Blinn-Phong shader already has uniforms for all three. By the end of this chapter, loading a model applies its actual material — the duck renders yellow.

---

## What glTF gives us at this stage

Every glTF material has a `pbrMetallicRoughness` block. That name will matter in Chapter 36 when we study physically-based rendering. For now, two values from it are immediately useful, together with one texture:

**`baseColorFactor`** — RGBA color multiplied against the base texture. A white `(1, 1, 1, 1)` means the texture is used as-is. A colored factor tints it.

**`roughnessFactor`** — a 0–1 value where 0 is mirror-smooth and 1 is fully rough. Our `defaultlit.shader` accepts `u_Roughness` directly and converts it to a Blinn-Phong shininess exponent internally (`mix(256.0, 8.0, u_Roughness)`). We store the raw roughness value — no conversion needed in the loader.

**`baseColorTexture`** — index into the glTF texture array. This is the albedo map our shader samples as `u_MainTex`.

Those three cover everything our renderer can currently use. The rest of glTF's PBR material data — metallic factor, normal maps, occlusion, emissive — becomes relevant as later chapters add the rendering systems that consume them.

---

## Step 1: Create Material.h

**Create `VizEngine/src/VizEngine/Core/Material.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Material.h

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/OpenGL/Texture.h"
#include "glm.hpp"
#include <memory>
#include <string>

namespace VizEngine
{
    struct VizEngine_API Material
    {
        std::string Name = "Unnamed";

        glm::vec4 BaseColor = glm::vec4(1.0f);  // RGBA albedo tint
        float     Roughness = 0.5f;              // 0 = smooth/mirror, 1 = rough/matte

        std::shared_ptr<Texture> BaseColorTexture = nullptr;  // nullptr = use solid color

        Material() = default;

        explicit Material(const glm::vec4& baseColor)
            : BaseColor(baseColor) {}

        Material(const glm::vec4& baseColor, float roughness)
            : BaseColor(baseColor), Roughness(roughness) {}
    };

}  // namespace VizEngine
```

Simple. Every field maps directly to a uniform the current shader already accepts.

---

## Step 2: Update Model.h

Add material members and `GetMaterialForMesh` alongside the geometry members from Chapter 19:

**Replace `VizEngine/src/VizEngine/Core/Model.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Model.h

#pragma once

#include "VizEngine/Core.h"
#include "Mesh.h"
#include "Material.h"
#include <vector>
#include <memory>
#include <string>

namespace VizEngine
{
    class VizEngine_API Model
    {
    public:
        static std::unique_ptr<Model> LoadFromFile(const std::string& filepath);

        ~Model() = default;

        Model(const Model&) = delete;
        Model& operator=(const Model&) = delete;

        Model(Model&&) noexcept = default;
        Model& operator=(Model&&) noexcept = default;

        // Geometry
        const std::vector<std::shared_ptr<Mesh>>& GetMeshes() const { return m_Meshes; }
        size_t GetMeshCount() const { return m_Meshes.size(); }

        // Materials
        const std::vector<Material>& GetMaterials() const { return m_Materials; }
        const Material& GetMaterialForMesh(size_t meshIndex) const;

        const std::string& GetName()     const { return m_Name; }
        const std::string& GetFilePath() const { return m_FilePath; }
        bool IsValid() const { return !m_Meshes.empty(); }

    private:
        Model() = default;

        std::string m_Name;
        std::string m_FilePath;
        std::string m_Directory;

        std::vector<std::shared_ptr<Mesh>> m_Meshes;
        std::vector<Material>              m_Materials;
        std::vector<size_t>                m_MeshMaterialIndices;

        static Material s_DefaultMaterial;

        class ModelLoader;
    };

}  // namespace VizEngine
```

---

## Step 3: LoadMaterials in Model.cpp

Add the static default material, `GetMaterialForMesh`, and `LoadMaterials` to `Model.cpp`.

First, the static default and the accessor. They go near the top of the file, after the file-path helpers:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
 #include "tiny_gltf.h"
+#include "stb_image.h"

 #include <cstdint>
 #include <filesystem>
 #include <type_traits>
+#include <unordered_map>
...
         return str.compare(str.size() - suffix.size(), suffix.size(), suffix) == 0;
     }

+    //==========================================================================
+    // Materials
+    //==========================================================================
+    Material Model::s_DefaultMaterial = Material(glm::vec4(0.8f, 0.8f, 0.8f, 1.0f));
+
+    const Material& Model::GetMaterialForMesh(size_t meshIndex) const
+    {
+        if (meshIndex < m_MeshMaterialIndices.size())
+        {
+            size_t matIdx = m_MeshMaterialIndices[meshIndex];
+            if (matIdx < m_Materials.size())
+                return m_Materials[matIdx];
+        }
+        return s_DefaultMaterial;
+    }
+
     //==========================================================================
     // Accessor helpers
```

Declare the new methods in the `ModelLoader` class, and a cache for the textures:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
         {}

+        void LoadMaterials(const tinygltf::Model& gltfModel);
         void LoadMeshes(const tinygltf::Model& gltfModel);
         void LoadIndices(const tinygltf::Model& gltfModel,
                          const tinygltf::Accessor& accessor,
                          std::vector<unsigned int>& indices);

+        std::shared_ptr<Texture> LoadTexture(const tinygltf::Model& gltfModel,
+                                             int textureIndex);
+
         Model*      m_Model;
         std::string m_Directory;
+
+        // Multiple materials can reference the same texture — load each once.
+        std::unordered_map<int, std::shared_ptr<Texture>> m_TextureCache;
     };
```

Update `ModelLoader::Load` to call `LoadMaterials` before `LoadMeshes`. Material indices in `LoadMeshes` are validated against `m_Materials.size()`, so the vector must be populated first:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
         ModelLoader modelLoader(model.get(), filepath);
+        modelLoader.LoadMaterials(gltfModel);  // fills m_Materials — must run before LoadMeshes
         modelLoader.LoadMeshes(gltfModel);
```

Now the implementation of `LoadMaterials`. Put it above `LoadMeshes`:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
+    void Model::ModelLoader::LoadMaterials(const tinygltf::Model& gltfModel)
+    {
+        for (const auto& gltfMat : gltfModel.materials)
+        {
+            Material material;
+            material.Name = gltfMat.name.empty() ? "Material" : gltfMat.name;
+
+            const auto& pbr = gltfMat.pbrMetallicRoughness;
+
+            // Base color
+            material.BaseColor = glm::vec4(
+                static_cast<float>(pbr.baseColorFactor[0]),
+                static_cast<float>(pbr.baseColorFactor[1]),
+                static_cast<float>(pbr.baseColorFactor[2]),
+                static_cast<float>(pbr.baseColorFactor[3])
+            );
+
+            // glTF roughnessFactor maps directly to our u_Roughness uniform.
+            // The shader converts roughness → shininess internally.
+            material.Roughness = static_cast<float>(pbr.roughnessFactor);
+
+            // Base color texture
+            if (pbr.baseColorTexture.index >= 0)
+                material.BaseColorTexture = LoadTexture(gltfModel, pbr.baseColorTexture.index);
+
+            m_Model->m_Materials.push_back(std::move(material));
+        }
+
+        // Always have at least one material, so GetMaterials() is never empty.
+        if (m_Model->m_Materials.empty())
+            m_Model->m_Materials.push_back(Model::s_DefaultMaterial);
+    }
+
     void Model::ModelLoader::LoadMeshes(const tinygltf::Model& gltfModel)
```

---

## Step 4: A Texture from Memory

Until now, `Texture` can only load a file. The image of a `.glb` model is already in memory, so `Texture` needs a second constructor that takes raw pixels.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
         // Load from file
         Texture(const std::string& path);
+
+        // Create from raw pixel data (for embedded textures in glTF)
+        Texture(const unsigned char* data, int width, int height, int channels = 4);
+
         ~Texture();
```

The body is like the first constructor without the file loading. The format depends on the number of channels.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
+    Texture::Texture(const unsigned char* data, int width, int height, int channels)
+        : m_texture(0), m_FilePath("embedded"), m_LocalBuffer(nullptr),
+          m_Width(width), m_Height(height), m_BPP(channels)
+    {
+        if (!data || width <= 0 || height <= 0 || channels <= 0)
+        {
+            VP_CORE_ERROR("Failed to create texture from raw data: invalid parameters");
+            return;
+        }
+
+        glGenTextures(1, &m_texture);
+        glBindTexture(GL_TEXTURE_2D, m_texture);
+
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
+
+        // Determine format based on channels
+        GLenum internalFormat = GL_RGBA8;
+        GLenum dataFormat = GL_RGBA;
+
+        if (channels == 3)
+        {
+            internalFormat = GL_RGB8;
+            dataFormat = GL_RGB;
+        }
+        else if (channels == 2)
+        {
+            internalFormat = GL_RG8;
+            dataFormat = GL_RG;
+        }
+        else if (channels == 1)
+        {
+            internalFormat = GL_R8;
+            dataFormat = GL_RED;
+        }
+        else if (channels != 4)
+        {
+            VP_CORE_WARN("Unsupported channel count: {}, defaulting to RGBA", channels);
+        }
+
+        // OpenGL expects every row to start at a multiple of 4 bytes, but our rows have no padding.
+        // With 1 to 3 channels that skews the image, so read tightly packed rows, then restore the default
+        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
+        glTexImage2D(GL_TEXTURE_2D, 0, internalFormat, m_Width, m_Height, 0, dataFormat, GL_UNSIGNED_BYTE, data);
+        glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
+        glGenerateMipmap(GL_TEXTURE_2D);
+        glBindTexture(GL_TEXTURE_2D, 0);
+    }
+
     Texture::~Texture()
     {
```

> [!NOTE]
> This constructor does not flip the image. glTF puts UV (0, 0) at the first pixel of the image, and OpenGL puts it at the first pixel of the uploaded data, so they already agree.

---

## Step 5: LoadTexture

glTF images are either embedded in the binary (`.glb`) or referenced by a relative path (`.gltf`). tinygltf handles both cases and puts the decoded pixels in `image.image`. For an external file it also stores the path in `image.uri`. If there are no pixels but there is a path, we try to load the file ourselves.

Put this function between `LoadMaterials` and `LoadMeshes`:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
+    std::shared_ptr<Texture> Model::ModelLoader::LoadTexture(
+        const tinygltf::Model& gltfModel, int textureIndex)
+    {
+        if (textureIndex < 0 ||
+            textureIndex >= static_cast<int>(gltfModel.textures.size()))
+            return nullptr;
+
+        // Return cached texture if already loaded
+        auto it = m_TextureCache.find(textureIndex);
+        if (it != m_TextureCache.end())
+            return it->second;
+
+        const auto& texture = gltfModel.textures[textureIndex];
+
+        if (texture.source < 0 ||
+            texture.source >= static_cast<int>(gltfModel.images.size()))
+            return nullptr;
+
+        const auto& image = gltfModel.images[texture.source];
+        std::shared_ptr<Texture> tex;
+
+        if (!image.image.empty())
+        {
+            // Pixel data already decoded by tinygltf. Texture expects 8 bits per channel
+            if (image.bits != 8)
+            {
+                VP_CORE_WARN("Skipping a glTF texture with {} bits per channel", image.bits);
+                return nullptr;
+            }
+
+            tex = std::make_shared<Texture>(
+                image.image.data(),
+                image.width,
+                image.height,
+                image.component
+            );
+            VP_CORE_TRACE("Loaded glTF texture: {}x{}", image.width, image.height);
+        }
+        else if (!image.uri.empty())
+        {
+            // Not decoded: try the file. The path is relative to the model directory
+            std::string fullPath = m_Directory.empty()
+                ? image.uri
+                : m_Directory + "/" + image.uri;
+
+            // Texture(path) flips the image, but glTF images must not be flipped. So decode it here
+            int width = 0, height = 0, channels = 0;
+            unsigned char* pixels = stbi_load(fullPath.c_str(), &width, &height, &channels, 4);
+            if (pixels)
+            {
+                tex = std::make_shared<Texture>(pixels, width, height, 4);
+                stbi_image_free(pixels);
+                VP_CORE_TRACE("Loaded external texture: {}", image.uri);
+            }
+            else
+            {
+                VP_CORE_ERROR("Failed to load external texture: {}", fullPath);
+            }
+        }
+
+        if (tex)
+            m_TextureCache[textureIndex] = tex;
+
+        return tex;
+    }
+
     void Model::ModelLoader::LoadMeshes(const tinygltf::Model& gltfModel)
```

---

## Step 6: Track material indices in LoadMeshes

Each glTF primitive carries a `material` index (-1 means none). After pushing the mesh, record which material it uses:

**Update `VizEngine/src/VizEngine/Core/Model.cpp`:**

```diff
                 m_Model->m_Meshes.push_back(std::make_shared<Mesh>(vertices, indices));
+
+                // SIZE_MAX is never a valid index, so GetMaterialForMesh returns the default material
+                size_t materialIndex = SIZE_MAX;
+                if (primitive.material >= 0)
+                {
+                    size_t matIdx = static_cast<size_t>(primitive.material);
+                    if (matIdx < m_Model->m_Materials.size())
+                        materialIndex = matIdx;
+                    else
+                        VP_CORE_WARN("Material index {} out of bounds, using default", matIdx);
+                }
+                m_Model->m_MeshMaterialIndices.push_back(materialIndex);
             }
```

---

## Step 7: Update CMakeLists.txt

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Model.h
+    src/VizEngine/Core/Material.h
     # GUI headers
```

---

## Step 8: Use the Material

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
                 duckObj.ObjectTransform.Position = glm::vec3(0.0f, -1.1f, -3.0f);
                 duckObj.ObjectTransform.Scale = glm::vec3(0.01f);
+
+                // Copy the glTF material to the scene object
+                const auto& material = duck->GetMaterialForMesh(i);
+                duckObj.Color = material.BaseColor;
+                duckObj.Roughness = material.Roughness;
+                duckObj.TexturePtr = material.BaseColorTexture;  // nullptr if no texture
             }
         }
```

A mesh without a texture gets the marble, as before.

---

## Step 9: Build and Run

```bash
# Windows
cmake --build build --config Debug
cd build\bin\Debug
.\Sandbox.exe
cd ..\..\..

# Linux
cmake --build build
cd build/bin
./Sandbox
cd ../..
```

| Chapter 19: geometry only | This chapter: with its material |
|---|---|
| ![The duck in white marble, with small bright highlights](../images/19-duck-geometry.png) | ![The same view: the duck is yellow, with an orange beak and a black and white eye](../images/20-duck-material.png) |

The duck renders yellow with its embedded texture and a highlight that follows its glTF roughness value. The shape and the camera are the same in both pictures. The colors of the body, the beak and the eye all come from one texture.

---

## Common Issues

| Problem | Cause | Fix |
|---------|-------|-----|
| No texture on mesh | `BaseColorTexture` is nullptr | Check glTF export — enable texture embedding for `.glb` |
| Correct shape, wrong color | Scene object color overriding | Apply `mat.BaseColor` to `obj.Color` |
| All meshes same color | `GetMaterialForMesh` always returning default | Verify materials are assigned in your 3D modeling program |
| External textures not loading | Path resolution failure | Use `.glb`, or ensure texture files sit beside the `.gltf` |

---

## Milestone

**Model Loader (Materials) complete.**

You have:
- `Material` struct with BaseColor, Roughness, BaseColorTexture
- `LoadMaterials()` extracting color, roughness (direct from glTF), and base texture
- `LoadTexture()` with cache — each glTF texture is loaded once, even if several materials use it
- `GetMaterialForMesh()` for per-mesh material lookup
- Models render with their actual colors and textures

---

## What's Next

In **Chapter 21**, we'll add an input system to handle keyboard and mouse events.

> **Next:** [Chapter 21: Input System](21_InputSystem.md)

> **Previous:** [Chapter 19: Model Loader (Geometry)](19_ModelLoaderGeometry.md)
