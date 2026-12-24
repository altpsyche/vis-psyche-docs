\newpage

# Chapter 18: glTF Format

Add **tinygltf** to load 3D models in the glTF format. This chapter covers the format and integration.

---

## Understanding glTF

glTF (GL Transmission Format) is an open standard for 3D models.

### File Types

| Extension | Description |
|-----------|-------------|
| `.gltf` | JSON text + external binary/textures |
| `.glb` | Single binary file (embedded data) |

### Structure

```
glTF Document
├── scenes[]         ← Scene hierarchy
├── nodes[]          ← Transform nodes
├── meshes[]         ← Geometry data
│   └── primitives[] ← Draw calls
├── materials[]      ← Material definitions
├── textures[]       ← Texture references
├── images[]         ← Image data
├── accessors[]      ← Data layout descriptions
├── bufferViews[]    ← Buffer chunks
└── buffers[]        ← Raw binary data
```

### Key Concepts

**Accessor** — Describes how to read data:
- Type (SCALAR, VEC2, VEC3, VEC4)
- Component type (FLOAT, UNSIGNED_INT, etc.)
- Count
- Byte offset

**BufferView** — Points to a range within a buffer

**Primitive** — A single draw call with:
- Vertex attributes (POSITION, NORMAL, TEXCOORD_0)
- Index accessor
- Material index

The Khronos sample repository, where our textures come from, has models too. One of them is a duck. Its `.gltf` file is [Models/Duck/glTF/Duck.gltf](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/Duck/glTF/Duck.gltf). It is JSON text, so you can read it in an editor:

![Editor with Duck.gltf open at the meshes and accessors, beside the files Duck0.bin and DuckCM.png](../images/18-gltf.png)

The one primitive names an accessor for each vertex attribute, and `"indices": 0` points to the first accessor. That accessor describes 12636 indices, and `"bufferView": 0` says where they are in `Duck0.bin`. Component type 5123 is `UNSIGNED_SHORT`. The texture is a separate file, `DuckCM.png`.

---

## Adding tinygltf

### Step 1: Add Submodule

```bash
git submodule add https://github.com/syoyo/tinygltf.git VizEngine/vendor/tinygltf
git -C VizEngine/vendor/tinygltf checkout v2.9.7
git add VizEngine/vendor/tinygltf
```

The second command selects a release of version 2. The newest version of tinygltf has a different API and does not have the `tiny_gltf.h` that we use. The third command records the commit, as in **Chapter 16**, so CMake does not return to the newest version.

### Step 2: Create TinyGLTF.cpp

tinygltf is header-only but needs implementation defines in one file.

**Create `VizEngine/src/VizEngine/Core/TinyGLTF.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/TinyGLTF.cpp

// Silence MSVC warnings in vendor code
#ifdef _MSC_VER
#pragma warning(push)
#pragma warning(disable: 4018 4267 4244 4706)
#endif

#define TINYGLTF_IMPLEMENTATION
#define TINYGLTF_NO_INCLUDE_STB_IMAGE
#define TINYGLTF_NO_STB_IMAGE_WRITE
#define TINYGLTF_NO_INCLUDE_STB_IMAGE_WRITE

#include "stb_image.h"  // We already have this
#include "tiny_gltf.h"

#ifdef _MSC_VER
#pragma warning(pop)
#endif
```

### Step 3: Update CMakeLists.txt

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Scene.cpp
+    src/VizEngine/Core/TinyGLTF.cpp
     # GUI
...
         ${CMAKE_CURRENT_SOURCE_DIR}/vendor/imgui/backends
+        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/tinygltf
 )
```

---

### Step 4: Get a Sample Model

The next chapters load the same duck from `Duck.glb`, the version with everything in one file. If you added that repository as a submodule in **Chapter 11**, you already have it. Otherwise download it:

```bash
# Windows (PowerShell)
curl.exe -L --create-dirs -o VizEngine/assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/Duck/glTF-Binary/Duck.glb

# Linux
curl -L --create-dirs -o VizEngine/assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/Duck/glTF-Binary/Duck.glb
```

Good starter models, each with a single mesh:
- `Duck.glb` — Simple textured model
- `Box.glb` — Minimal cube
- `BoxTextured.glb` — Cube with a texture
- `Avocado.glb` — More detail and several textures. It is only 6 cm tall, so scale it up

### Step 5: Copy the Model

The program looks for files next to the executable, so the build must copy the model there, as it does with the resources.

**Update `Sandbox/CMakeLists.txt`:**

```diff
     COMMAND ${CMAKE_COMMAND} -E copy_directory
         "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/ChairDamaskPurplegold/glTF"
         "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/ChairDamaskPurplegold/glTF"
+    COMMAND ${CMAKE_COMMAND} -E make_directory "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/Duck/glTF-Binary"
+    COMMAND ${CMAKE_COMMAND} -E copy
+        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb"
+        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/Duck/glTF-Binary/"
     VERBATIM
 )
```

### Step 6: Build

```bash
cmake --build build
```

The program looks the same as before. After the build, `Duck.glb` is in the `assets` folder next to the executable.

---

## Loading with tinygltf

The next two sections show how the library works. You do not need to add this code, because Chapter 19 builds the real loader.

```cpp
#include "tiny_gltf.h"

tinygltf::Model model;
tinygltf::TinyGLTF loader;
std::string err, warn;

// Load GLB (binary)
bool success = loader.LoadBinaryFromFile(&model, &err, &warn, "model.glb");

// Or load GLTF (text)
// bool success = loader.LoadASCIIFromFile(&model, &err, &warn, "model.gltf");

if (!warn.empty())
    VP_CORE_WARN("glTF warning: {}", warn);

if (!err.empty())
    VP_CORE_ERROR("glTF error: {}", err);

if (!success)
    return;

// Access data
for (const auto& mesh : model.meshes)
{
    for (const auto& primitive : mesh.primitives)
    {
        // Get position accessor
        const auto& posAccessor = model.accessors[primitive.attributes.at("POSITION")];
        // ...
    }
}
```

---

## Extracting Vertex Data

```cpp
const unsigned char* GetBufferData(const tinygltf::Model& model, int accessorIndex)
{
    const auto& accessor = model.accessors[accessorIndex];
    const auto& bufferView = model.bufferViews[accessor.bufferView];
    const auto& buffer = model.buffers[bufferView.buffer];

    return buffer.data.data() + bufferView.byteOffset + accessor.byteOffset;
}

// Usage
const float* positions = reinterpret_cast<const float*>(
    GetBufferData(model, primitive.attributes.at("POSITION"))
);
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| "Failed to load" | Wrong path | Check file path relative to exe |
| `tiny_gltf.h` not found | Newest tinygltf version, or CMake returned to it | Check out `v2.9.7` and run `git add` as in Step 1 |
| Missing textures | Textures not embedded | Use .glb or fix paths |
| Wrong scale | Model units | Scale transform (glTF uses meters) |

---

## Milestone

**tinygltf Integrated**

You have:
- tinygltf submodule added
- TinyGLTF.cpp implementation file
- Understanding of glTF structure

---

## What's Next

In **Chapter 19**, we'll create a `Model` class to load glTF geometry.

> **Next:** [Chapter 19: Model Loader (Geometry)](19_ModelLoaderGeometry.md)

> **Previous:** [Chapter 17: Lighting](17_Lighting.md)
