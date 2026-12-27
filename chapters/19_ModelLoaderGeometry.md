\newpage

# Chapter 19: Model Loader (Geometry)

We have a lighting system that shades using normals, a texture system that samples using UV coordinates, and hand-authored meshes for primitives. Now we connect those systems to real 3D assets by building a loader that reads glTF files and produces the `Mesh` objects our renderer already knows how to draw.

This chapter focuses on geometry: extracting positions, normals, and UV coordinates from a glTF binary blob and handing them to `Mesh`. Chapter 20 covers materials and textures.

---

## Background

### What Has to Change on the Way

**Chapter 18** has shown how a glTF file is built. Its data is close to what we need, but not the same:

| | In the file | In our `Mesh` |
|---|---|---|
| Attributes | One block of all positions, then one of all normals, and so on | All four attributes of a vertex next to each other |
| Position | 3 floats | 4 floats, with w = 1 |
| Missing attributes | Allowed, except for the position | Every vertex has all four |
| Indices | 1, 2 or 4 bytes, or none at all | Always 4 bytes |

So we cannot give the bytes of the file directly to a `VertexBuffer`. The loader takes one value from each block, builds a `Vertex` from them, and does this for all vertices.

A glTF mesh can have several **primitives**, for example one for each material. We make one `Mesh` of each primitive, because each one is one draw call. So one glTF file gives a list of meshes.

### A File Is Not Our Code

A mistake in our code should stop the program, so that we find it. A mistake in a file is different: it can come from another person or another program, and it can happen to a player. `LoadFromFile()` returns `nullptr` then, and logs the reason. The caller decides what to do without the model. The `Shader` class of **Chapter 10** throws an exception instead, because without its shader the program cannot show anything.

---

## Keeping tinygltf out of Model.h

The natural first instinct is to put all the loading logic directly in `Model`. The problem is that `Model.h` is included by scene code, application code, and anywhere else that works with models. If `Model.h` includes `tiny_gltf.h`, that header — which is large — gets compiled into every one of those translation units. Compile times grow, and tinygltf's internal types pollute the namespace of every file that needed only `GetMeshes()`.

The fix is to forward-declare a private inner class in `Model.h` and define it entirely in `Model.cpp`. `tiny_gltf.h` is included only in `Model.cpp`. Every other file sees only the public interface.

```
Model.h   →  declares  class ModelLoader;   (no tinygltf)
Model.cpp →  defines   class Model::ModelLoader { ... }   (includes tiny_gltf.h here)
```

`Model::LoadFromFile()` delegates immediately to `ModelLoader::Load()`. The caller never sees tinygltf exist.

---

## Step 1: Create Model.h

**Create `VizEngine/src/VizEngine/Core/Model.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Model.h

#pragma once

#include "VizEngine/Core.h"
#include "Mesh.h"
#include <vector>
#include <memory>
#include <string>

namespace VizEngine
{
    class VizEngine_API Model
    {
    public:
        // Static factory — only way to construct a Model.
        // Returns nullptr if the file is missing or cannot be parsed.
        // A file without usable triangles gives a model without meshes: check IsValid().
        static std::unique_ptr<Model> LoadFromFile(const std::string& filepath);

        ~Model() = default;

        // Models own GPU resources through their Meshes — no copying.
        Model(const Model&) = delete;
        Model& operator=(const Model&) = delete;

        Model(Model&&) noexcept = default;
        Model& operator=(Model&&) noexcept = default;

        const std::vector<std::shared_ptr<Mesh>>& GetMeshes() const { return m_Meshes; }
        size_t GetMeshCount() const { return m_Meshes.size(); }

        const std::string& GetName() const { return m_Name; }
        bool IsValid() const { return !m_Meshes.empty(); }

    private:
        Model() = default;  // Only LoadFromFile may construct

        std::string m_Name;

        std::vector<std::shared_ptr<Mesh>> m_Meshes;

        // Full definition is in Model.cpp — keeps tiny_gltf.h out of this header.
        class ModelLoader;
    };

}  // namespace VizEngine
```

The only difference from what you might write naturally is the `class ModelLoader;` line at the bottom and the private constructor. Everything else is the public interface you'd expect.

---

## Step 2: Create Model.cpp — accessor helpers

`Model.cpp` is long, so we write it in four parts. Each part goes below the previous one in the same file.

Start with the includes and three small helper functions. The first two (`GetDirectory`, `GetFilename`) parse file paths. The third (`EndsWith`) detects `.glb` vs `.gltf` extension.

Then comes the important one: `GetBufferData<T>`.

In Chapter 18, the raw accessor pattern looked like this:

```cpp
const unsigned char* GetBufferData(const tinygltf::Model& model, int accessorIndex)
{
    const auto& accessor   = model.accessors[accessorIndex];
    const auto& bufferView = model.bufferViews[accessor.bufferView];
    const auto& buffer     = model.buffers[bufferView.buffer];
    return buffer.data.data() + bufferView.byteOffset + accessor.byteOffset;
}
```

That works for well-formed files. glTF files from the wild are not guaranteed to be well-formed. A negative `bufferView` index, a buffer offset past the end of the buffer, integers where we expect floats, interleaved data with a stride our code doesn't handle — all of these crash or corrupt silently if unchecked. Because this data comes from external files rather than our own code, we validate before we dereference.

The template parameter `T` makes the cast explicit at the call site — `GetBufferData<float>` for positions and normals, which makes it immediately obvious what type is expected.

**Create `VizEngine/src/VizEngine/Core/Model.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Model.cpp

#include "Model.h"
#include "VizEngine/Log.h"

#define TINYGLTF_NO_INCLUDE_STB_IMAGE
#define TINYGLTF_NO_STB_IMAGE_WRITE
#define TINYGLTF_NO_INCLUDE_STB_IMAGE_WRITE
#include "tiny_gltf.h"

#include <cstdint>
#include <filesystem>
#include <type_traits>

namespace VizEngine
{
    //==========================================================================
    // File path utilities
    //==========================================================================
    static std::string GetDirectory(const std::string& filepath)
    {
        return std::filesystem::path(filepath).parent_path().string();
    }

    static std::string GetFilename(const std::string& filepath)
    {
        return std::filesystem::path(filepath).filename().string();
    }

    static bool EndsWith(const std::string& str, const std::string& suffix)
    {
        if (suffix.size() > str.size()) return false;
        return str.compare(str.size() - suffix.size(), suffix.size(), suffix) == 0;
    }

    //==========================================================================
    // Accessor helpers
    //==========================================================================

    // Returns a typed pointer into the glTF binary buffer described by the accessor.
    // Returns nullptr and logs an error if any check fails.
    template<typename T>
    static const T* GetBufferData(const tinygltf::Model& model,
                                   const tinygltf::Accessor& accessor)
    {
        // The file must store the type that we read. glTF also allows integers, for example for UVs
        if constexpr (std::is_same_v<T, float>)
        {
            if (accessor.componentType != TINYGLTF_COMPONENT_TYPE_FLOAT)
            {
                VP_CORE_ERROR("Expected float data, but the accessor has component type {}", accessor.componentType);
                return nullptr;
            }
        }

        if (accessor.bufferView < 0 ||
            accessor.bufferView >= static_cast<int>(model.bufferViews.size()))
        {
            VP_CORE_ERROR("Accessor bufferView index {} out of range", accessor.bufferView);
            return nullptr;
        }

        const auto& bufferView = model.bufferViews[accessor.bufferView];

        if (bufferView.buffer < 0 ||
            bufferView.buffer >= static_cast<int>(model.buffers.size()))
        {
            VP_CORE_ERROR("BufferView buffer index {} out of range", bufferView.buffer);
            return nullptr;
        }

        const auto& buffer = model.buffers[bufferView.buffer];

        // Determine element size from accessor type (VEC3 = 3 floats, etc.)
        size_t componentsPerElement = 1;
        switch (accessor.type)
        {
            case TINYGLTF_TYPE_SCALAR: componentsPerElement = 1; break;
            case TINYGLTF_TYPE_VEC2:   componentsPerElement = 2; break;
            case TINYGLTF_TYPE_VEC3:   componentsPerElement = 3; break;
            case TINYGLTF_TYPE_VEC4:   componentsPerElement = 4; break;
            default: break;
        }
        size_t elementSize = componentsPerElement * sizeof(T);

        // Tightly packed data only — interleaved buffers (byteStride != 0) are not supported.
        if (bufferView.byteStride != 0 && bufferView.byteStride != elementSize)
        {
            VP_CORE_ERROR("Interleaved buffer (byteStride={}) not supported", bufferView.byteStride);
            return nullptr;
        }

        size_t totalOffset = bufferView.byteOffset + accessor.byteOffset;
        size_t requiredBytes = accessor.count * elementSize;

        if (totalOffset > buffer.data.size() ||
            totalOffset + requiredBytes > buffer.data.size())
        {
            VP_CORE_ERROR("Buffer data range exceeds buffer size");
            return nullptr;
        }

        return reinterpret_cast<const T*>(buffer.data.data() + totalOffset);
    }

    // Validates that an optional attribute accessor covers the expected vertex count.
    // Used before reading NORMAL, TEXCOORD_0, COLOR_0 — attributes that glTF does not require.
    static bool ValidateAttributeBuffer(
        const tinygltf::Model& gltfModel,
        const tinygltf::Accessor& accessor,
        size_t vertexCount,
        size_t componentsPerVertex,
        const std::string& attributeName)
    {
        if (accessor.bufferView < 0 ||
            accessor.bufferView >= static_cast<int>(gltfModel.bufferViews.size()))
        {
            VP_CORE_WARN("{} bufferView out of range, skipping", attributeName);
            return false;
        }

        const auto& bufferView = gltfModel.bufferViews[accessor.bufferView];

        if (bufferView.buffer < 0 ||
            bufferView.buffer >= static_cast<int>(gltfModel.buffers.size()))
        {
            VP_CORE_WARN("{} buffer out of range, skipping", attributeName);
            return false;
        }

        const auto& buffer  = gltfModel.buffers[bufferView.buffer];
        size_t totalOffset  = bufferView.byteOffset + accessor.byteOffset;
        size_t requiredBytes = vertexCount * componentsPerVertex * sizeof(float);

        if (totalOffset > buffer.data.size() ||
            requiredBytes > buffer.data.size() - totalOffset)
        {
            VP_CORE_WARN("{} buffer too small, skipping", attributeName);
            return false;
        }

        return true;
    }
```

Both functions follow the same way, which you know from **Chapter 18**: accessor, buffer view, buffer. Each step is an index from the file, so each one is checked before we use it. The last check compares the end of the data with the end of the buffer.

Why two functions? A primitive without positions is useless, so a mistake there is an error. Normals and texture coordinates can be replaced, so a mistake there is only a warning. The second function also compares with the number of **positions**: a file with 100 positions and 50 normals would make our loop read past the end.

---

## Step 3: ModelLoader — the inner class

Still inside `Model.cpp`, define `Model::ModelLoader` and its `Load` entry point. The constructor takes a raw pointer to the `Model` being built — ModelLoader exists only during the load call and writes directly into the model's private members.

**Continue `VizEngine/src/VizEngine/Core/Model.cpp`:**

```cpp
    //==========================================================================
    // ModelLoader — inner class definition (Model.h only forward-declares this)
    //==========================================================================
    class Model::ModelLoader
    {
    public:
        static std::unique_ptr<Model> Load(const std::string& filepath);

    private:
        ModelLoader(Model* model, const std::string& filepath)
            : m_Model(model)
            , m_Directory(GetDirectory(filepath))
        {}

        void LoadMeshes(const tinygltf::Model& gltfModel);
        void LoadIndices(const tinygltf::Model& gltfModel,
                         const tinygltf::Accessor& accessor,
                         std::vector<unsigned int>& indices);

        Model*      m_Model;
        std::string m_Directory;
    };

    //==========================================================================
    // Model public interface — delegates to ModelLoader
    //==========================================================================
    std::unique_ptr<Model> Model::LoadFromFile(const std::string& filepath)
    {
        return ModelLoader::Load(filepath);
    }

    std::unique_ptr<Model> Model::ModelLoader::Load(const std::string& filepath)
    {
        VP_CORE_INFO("Loading model: {}", filepath);

        if (!std::filesystem::exists(filepath))
        {
            VP_CORE_ERROR("Model file not found: {}", filepath);
            return nullptr;
        }

        tinygltf::Model   gltfModel;
        tinygltf::TinyGLTF loader;
        std::string err, warn;
        bool success = false;

        if (EndsWith(filepath, ".glb"))
            success = loader.LoadBinaryFromFile(&gltfModel, &err, &warn, filepath);
        else if (EndsWith(filepath, ".gltf"))
            success = loader.LoadASCIIFromFile(&gltfModel, &err, &warn, filepath);
        else
        {
            VP_CORE_ERROR("Unsupported format: {}", filepath);
            return nullptr;
        }

        if (!warn.empty()) VP_CORE_WARN("glTF warning: {}", warn);
        if (!err.empty())  VP_CORE_ERROR("glTF error: {}", err);

        if (!success)
        {
            VP_CORE_ERROR("Failed to parse: {}", filepath);
            return nullptr;
        }

        auto model = std::unique_ptr<Model>(new Model());
        model->m_Name = GetFilename(filepath);

        ModelLoader modelLoader(model.get(), filepath);
        modelLoader.LoadMeshes(gltfModel);

        VP_CORE_INFO("Loaded '{}': {} mesh(es)", model->m_Name, model->m_Meshes.size());
        return model;
    }
```

`new Model()` instead of `std::make_unique`: the constructor is private, and `ModelLoader` may call it, because a nested class can use the private parts of the class around it. `make_unique` is a function outside of the class, so it may not.

---

## Step 4: LoadMeshes

This is the core of the chapter. Each glTF mesh contains one or more primitives — each primitive is a single draw call. We iterate all primitives, extract vertex attributes into a `std::vector<Vertex>`, build the index list, and hand both to `Mesh`.

POSITION is the only attribute our loader requires. NORMAL and TEXCOORD_0 are optional — our Blinn-Phong shader needs both, so we extract them when present and fall back to safe defaults when not.

COLOR_0 is optional too. It holds one color per vertex, and our shader already multiplies the base color with it. It has three or four components, so we must check the type before we read it. glTF can also store these colors as integers. We read only floats, and use white for the others.

**Continue `VizEngine/src/VizEngine/Core/Model.cpp`:**

```cpp
    void Model::ModelLoader::LoadMeshes(const tinygltf::Model& gltfModel)
    {
        for (const auto& gltfMesh : gltfModel.meshes)
        {
            for (const auto& primitive : gltfMesh.primitives)
            {
                // We only handle triangle primitives.
                // mode == -1 means the default, which is triangles.
                if (primitive.mode != TINYGLTF_MODE_TRIANGLES && primitive.mode != -1)
                {
                    VP_CORE_WARN("Skipping non-triangle primitive in '{}'", gltfMesh.name);
                    continue;
                }

                //--------------------------------------------------------------
                // POSITION — required
                //--------------------------------------------------------------
                if (primitive.attributes.find("POSITION") == primitive.attributes.end())
                {
                    VP_CORE_ERROR("Primitive in '{}' missing POSITION", gltfMesh.name);
                    continue;
                }

                int posIdx = primitive.attributes.at("POSITION");
                if (posIdx < 0 || posIdx >= static_cast<int>(gltfModel.accessors.size()))
                {
                    VP_CORE_ERROR("POSITION accessor index out of range");
                    continue;
                }

                const auto& posAccessor = gltfModel.accessors[posIdx];
                const float* positions  = GetBufferData<float>(gltfModel, posAccessor);
                if (!positions)
                {
                    VP_CORE_ERROR("Failed to read POSITION data");
                    continue;
                }

                size_t vertexCount = posAccessor.count;

                //--------------------------------------------------------------
                // NORMAL — optional
                // Default: glm::vec3(0, 1, 0) — facing up.
                // This will shade incorrectly on most models but will not crash.
                //--------------------------------------------------------------
                const float* normals = nullptr;
                if (primitive.attributes.find("NORMAL") != primitive.attributes.end())
                {
                    int normIdx = primitive.attributes.at("NORMAL");
                    if (normIdx >= 0 && normIdx < static_cast<int>(gltfModel.accessors.size()))
                    {
                        const auto& normAccessor = gltfModel.accessors[normIdx];
                        if (ValidateAttributeBuffer(gltfModel, normAccessor, vertexCount, 3, "NORMAL"))
                            normals = GetBufferData<float>(gltfModel, normAccessor);
                    }
                }

                //--------------------------------------------------------------
                // TEXCOORD_0 — optional
                // Default: glm::vec2(0, 0) — samples top-left corner of any texture.
                //--------------------------------------------------------------
                const float* texCoords = nullptr;
                if (primitive.attributes.find("TEXCOORD_0") != primitive.attributes.end())
                {
                    int uvIdx = primitive.attributes.at("TEXCOORD_0");
                    if (uvIdx >= 0 && uvIdx < static_cast<int>(gltfModel.accessors.size()))
                    {
                        const auto& uvAccessor = gltfModel.accessors[uvIdx];
                        if (ValidateAttributeBuffer(gltfModel, uvAccessor, vertexCount, 2, "TEXCOORD_0"))
                            texCoords = GetBufferData<float>(gltfModel, uvAccessor);
                    }
                }

                //--------------------------------------------------------------
                // COLOR_0 — optional, vec3 or vec4
                // Default: white, which leaves the base color unchanged.
                //--------------------------------------------------------------
                const float* colors = nullptr;
                int colorComponents = 0;
                if (primitive.attributes.find("COLOR_0") != primitive.attributes.end())
                {
                    int colorIdx = primitive.attributes.at("COLOR_0");
                    if (colorIdx >= 0 && colorIdx < static_cast<int>(gltfModel.accessors.size()))
                    {
                        const auto& colorAccessor = gltfModel.accessors[colorIdx];
                        colorComponents = (colorAccessor.type == TINYGLTF_TYPE_VEC4) ? 4 : 3;
                        if (colorAccessor.componentType != TINYGLTF_COMPONENT_TYPE_FLOAT)
                            VP_CORE_WARN("Integer COLOR_0 is not supported, using white");
                        else if (ValidateAttributeBuffer(gltfModel, colorAccessor, vertexCount, colorComponents, "COLOR_0"))
                            colors = GetBufferData<float>(gltfModel, colorAccessor);
                    }
                }

                //--------------------------------------------------------------
                // Build vertex array
                //--------------------------------------------------------------
                std::vector<Vertex> vertices;
                vertices.reserve(vertexCount);

                for (size_t i = 0; i < vertexCount; i++)
                {
                    Vertex v;

                    v.Position = glm::vec4(
                        positions[i * 3 + 0],
                        positions[i * 3 + 1],
                        positions[i * 3 + 2],
                        1.0f
                    );

                    v.Normal = normals
                        ? glm::vec3(normals[i * 3 + 0], normals[i * 3 + 1], normals[i * 3 + 2])
                        : glm::vec3(0.0f, 1.0f, 0.0f);

                    v.TexCoords = texCoords
                        ? glm::vec2(texCoords[i * 2 + 0], texCoords[i * 2 + 1])
                        : glm::vec2(0.0f);

                    // The material color is applied at render time
                    v.Color = colors
                        ? glm::vec4(
                            colors[i * colorComponents + 0],
                            colors[i * colorComponents + 1],
                            colors[i * colorComponents + 2],
                            colorComponents == 4 ? colors[i * colorComponents + 3] : 1.0f)
                        : glm::vec4(1.0f);

                    vertices.push_back(v);
                }

                //--------------------------------------------------------------
                // Build index array
                //--------------------------------------------------------------
                std::vector<unsigned int> indices;

                if (primitive.indices >= 0 &&
                    primitive.indices < static_cast<int>(gltfModel.accessors.size()))
                {
                    LoadIndices(gltfModel, gltfModel.accessors[primitive.indices], indices);
                }
                else
                {
                    // Non-indexed geometry — generate sequential indices
                    indices.reserve(vertexCount);
                    for (size_t i = 0; i < vertexCount; i++)
                        indices.push_back(static_cast<unsigned int>(i));
                }

                m_Model->m_Meshes.push_back(std::make_shared<Mesh>(vertices, indices));
            }
        }
    }
```

---

## Step 5: LoadIndices

glTF allows index buffers to use three different integer widths: `uint8` for small meshes (< 256 vertices), `uint16` for typical meshes (< 65536 vertices), and `uint32` for large ones. Our `Mesh` uses `unsigned int` throughout, so we promote each type uniformly. This part also closes the namespace.

**Continue `VizEngine/src/VizEngine/Core/Model.cpp`:**

```cpp
    void Model::ModelLoader::LoadIndices(
        const tinygltf::Model& gltfModel,
        const tinygltf::Accessor& accessor,
        std::vector<unsigned int>& indices)
    {
        if (accessor.bufferView < 0 ||
            accessor.bufferView >= static_cast<int>(gltfModel.bufferViews.size()))
        {
            VP_CORE_ERROR("Index accessor bufferView out of range");
            return;
        }

        const auto& bufferView = gltfModel.bufferViews[accessor.bufferView];

        if (bufferView.buffer < 0 ||
            bufferView.buffer >= static_cast<int>(gltfModel.buffers.size()))
        {
            VP_CORE_ERROR("Index bufferView buffer out of range");
            return;
        }

        const auto& buffer  = gltfModel.buffers[bufferView.buffer];
        size_t totalOffset  = bufferView.byteOffset + accessor.byteOffset;

        size_t componentSize = 0;
        switch (accessor.componentType)
        {
            case TINYGLTF_COMPONENT_TYPE_UNSIGNED_BYTE:  componentSize = 1; break;
            case TINYGLTF_COMPONENT_TYPE_UNSIGNED_SHORT: componentSize = 2; break;
            case TINYGLTF_COMPONENT_TYPE_UNSIGNED_INT:   componentSize = 4; break;
            default:
                VP_CORE_ERROR("Unsupported index component type: {}", accessor.componentType);
                return;
        }

        if (totalOffset > buffer.data.size() ||
            accessor.count * componentSize > buffer.data.size() - totalOffset)
        {
            VP_CORE_ERROR("Index buffer out of bounds");
            return;
        }

        const void* dataPtr = buffer.data.data() + totalOffset;
        indices.reserve(accessor.count);

        switch (accessor.componentType)
        {
            case TINYGLTF_COMPONENT_TYPE_UNSIGNED_BYTE:
            {
                const uint8_t* buf = static_cast<const uint8_t*>(dataPtr);
                for (size_t i = 0; i < accessor.count; i++)
                    indices.push_back(static_cast<unsigned int>(buf[i]));
                break;
            }
            case TINYGLTF_COMPONENT_TYPE_UNSIGNED_SHORT:
            {
                const uint16_t* buf = static_cast<const uint16_t*>(dataPtr);
                for (size_t i = 0; i < accessor.count; i++)
                    indices.push_back(static_cast<unsigned int>(buf[i]));
                break;
            }
            case TINYGLTF_COMPONENT_TYPE_UNSIGNED_INT:
            {
                const uint32_t* buf = static_cast<const uint32_t*>(dataPtr);
                for (size_t i = 0; i < accessor.count; i++)
                    indices.push_back(buf[i]);
                break;
            }
        }
    }

}  // namespace VizEngine
```

---

## Step 6: Update CMakeLists.txt

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/TinyGLTF.cpp
+    src/VizEngine/Core/Model.cpp
...
     src/VizEngine/Core/Light.h
+    src/VizEngine/Core/Model.h
```

`tinygltf` include path was already added in Chapter 18. No change needed there.

---

## Step 7: Add the Duck to the Scene

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "Core/Light.h"
 #include "Core/Mesh.h"
+#include "Core/Model.h"
 #include "Core/Scene.h"
 #include "GUI/UIManager.h"
...
         cube.ObjectTransform.Scale = glm::vec3(2.0f);
         cube.TexturePtr = wickerTexture;
+
+        // Load a glTF model and add each of its meshes to the scene
+        auto duck = Model::LoadFromFile("assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb");
+        if (duck)
+        {
+            for (size_t i = 0; i < duck->GetMeshCount(); i++)
+            {
+                auto& duckObj = scene.Add(duck->GetMeshes()[i], "Duck");
+                duckObj.ObjectTransform.Position = glm::vec3(0.0f, -1.1f, -3.0f);
+                duckObj.ObjectTransform.Scale = glm::vec3(0.01f);
+            }
+        }
+        else
+        {
+            VP_CORE_ERROR("Failed to load the duck model");
+        }

         // Create the camera: above the scene, 10 units in front of it, looking slightly down
```

**Why the scale of 0.01?** The duck's vertices are in centimeters. The file has a node that scales them to meters, but our loader reads only the meshes and not the nodes. So we apply the scale ourselves.

**Why is y -1.1 and not -1?** The ground is at -1, but the lowest point of the duck is not at its origin. It is 9.93 units above it, or about 0.1 after scaling. So we move the duck 0.1 further down.

---

## Step 8: Build and Run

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

![A plain white duck on the marble floor, with the wicker cube and the black pyramid behind it](../images/19-duck-geometry.png)

The camera of this picture is lower and closer than the start position, at (0, 2.3, -8.3). The duck stands between it and the other objects, lit by `defaultlit.shader` with the normals from the glTF file. It is plain white, because it has no texture and no color of its own yet. Chapter 20 will replace that with the glTF material.

---

## Check it

1. **The numbers.** The log must contain these lines:

   ```
   [HH:MM:SS] [VizPsyche] [trace] Mesh created: 2399 vertices, 12636 indices
   [HH:MM:SS] [VizPsyche] [info] Loaded 'Duck.glb': 1 mesh(es)
   ```

   12636 indices are 4212 triangles. On average, five triangles use the same vertex, so the index buffer saves a lot here. For the cube, it was only one and a half.

2. **The normals as colors.** Change the last line of `defaultlit.shader` for a moment:

   ```glsl
   FragColor = vec4(norm * 0.5 + 0.5, 1.0);
   ```

   ![The scene in artificial colors: the floor is light green, each side of cube and pyramid has one color, and the colors flow smoothly over the duck](../images/19-normals.png)

   Red, green and blue are x, y and z of the normal. Everything that points up is light green. A side of the cube has one color, because its four vertices have the same normal. On the duck, the colors flow into each other. Its triangles are as flat as those of the cube, but neighbors share their vertices and with them their normals, so the light sees a round body. If the duck had a single color here, its normals would be missing.

   The log now has some warnings about uniforms that were not found. The compiler has removed the light, because nothing uses it any more (**Chapter 10**).

3. **A missing file.** Write `Dukc.glb` in `Application.cpp`. The log shows `Model file not found` and `Failed to load the duck model`. The scene appears without the duck, and the program runs.

---

## What the Loader Does Not Support

The loader covers what this book needs, not the whole glTF specification. Three limits matter when you try other models:

- **Nodes are ignored.** A glTF file places its meshes with a tree of nodes. We read only the meshes, so the position, rotation and scale from the nodes are lost. A model made of several parts can show all its parts at the origin.
- **Interleaved buffers are rejected.** Some files store position, normal and UV of one vertex next to each other. `GetBufferData` needs each attribute in its own tight block. Otherwise it logs an error, and the loader skips the mesh or uses the default for that attribute.
- **Not every image format can be read.** glTF extensions allow formats such as WebP and KTX2. `stb_image` cannot decode them, so such a file can fail to load.

---

## Common Issues

| Problem | Cause | Fix |
|---------|-------|-----|
| Returns `nullptr` | File not found | Path is relative to the executable, not the project root |
| Correct shape, flat shading | glTF file missing NORMAL | Regenerate normals in your 3D modeling program (such as Blender or Maya) and export again |
| Correct shape, all same UV | glTF file missing TEXCOORD_0 | Check export settings in Blender/Maya — enable UV export |
| Wrong scale | The loader ignores the scale in glTF nodes | Set `ObjectTransform.Scale` (0.01 for centimeter-scale assets) |
| Load succeeds but `GetMeshCount()` is 0 | All primitives were non-triangle, or their buffers are interleaved | Read the log. Check export: ensure triangulate is enabled |

---

## Milestone

**Model Loader (Geometry) complete.**

You have:
- `Model::LoadFromFile()` — static factory, returns `nullptr` on failure
- `Model::ModelLoader` inner class — tinygltf confined to `Model.cpp`
- Typed, bounds-checked accessor reading with `GetBufferData<T>()`
- POSITION, NORMAL, TEXCOORD_0, COLOR_0 extraction with safe defaults for optional attributes
- Index buffer handling for `uint8`, `uint16`, and `uint32` index types
- glTF models, binary or text, load and render with lighting, within the limits listed above

---

## What's Next

Models render with correct geometry and lighting. The material — color, roughness, textures — is still the scene object's default. Chapter 20 extracts glTF's PBR material data and applies it.

> **Next:** [Chapter 20: Model Loader (Materials)](20_ModelLoaderMaterials.md)

> **Previous:** [Chapter 18: glTF Format](18_glTFFormat.md)
