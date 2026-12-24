\newpage

# Chapter 15: Scene Management

Create a `Scene` class to manage multiple objects. Each object has a mesh, transform, color, and optional texture.

---

## What We're Building

| Class | Purpose |
|-------|---------|
| `SceneObject` | Single renderable entity |
| `Scene` | Collection of objects + render logic |

---

## Step 1: Create SceneObject.h

**Create `VizEngine/src/VizEngine/Core/SceneObject.h`:**

```cpp
// VizEngine/src/VizEngine/Core/SceneObject.h

#pragma once

#include "VizEngine/Core.h"
#include "VizEngine/Core/Transform.h"
#include "VizEngine/Core/Mesh.h"
#include "VizEngine/OpenGL/Texture.h"
#include "glm.hpp"
#include <memory>
#include <string>

namespace VizEngine
{
    /**
     * SceneObject bundles everything needed to render an object in the scene.
     */
    struct VizEngine_API SceneObject
    {
        // Geometry
        std::shared_ptr<Mesh> MeshPtr;              // Shared - many objects can use same mesh

        // Transform
        Transform ObjectTransform;                   // Position, rotation, scale (unique per object)

        // Material
        glm::vec4 Color = glm::vec4(1.0f);          // Per-object tint color
        float Roughness = 0.5f;                      // 0 = smooth, 1 = rough (used by the lighting in Chapter 17)
        std::shared_ptr<Texture> TexturePtr;        // Optional texture

        // State
        bool Active = true;                          // Enable/disable rendering
        std::string Name = "Object";                 // Display name for UI
    };

}  // namespace VizEngine
```

> [!NOTE]
> Meshes and textures are `shared_ptr`: many objects can use the same one, and it is loaded to the GPU only once.

---

## Step 2: Create Scene.h

**Create `VizEngine/src/VizEngine/Core/Scene.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Scene.h

#pragma once

#include "VizEngine/Core.h"
#include "SceneObject.h"
#include "Camera.h"
#include "VizEngine/OpenGL/Renderer.h"
#include "VizEngine/OpenGL/Shader.h"
#include <vector>
#include <memory>

namespace VizEngine
{
    class VizEngine_API Scene
    {
    public:
        Scene() = default;
        ~Scene() = default;

        // Prevent copying
        Scene(const Scene&) = delete;
        Scene& operator=(const Scene&) = delete;

        // Allow moving
        Scene(Scene&&) noexcept = default;
        Scene& operator=(Scene&&) noexcept = default;

        // Add object, return reference for configuration
        SceneObject& Add(std::shared_ptr<Mesh> mesh, const std::string& name = "Object");

        void Remove(size_t index);
        void Clear();

        // Access by index
        SceneObject& operator[](size_t index) { return m_Objects[index]; }
        const SceneObject& operator[](size_t index) const { return m_Objects[index]; }

        size_t Size() const { return m_Objects.size(); }

        // Range-based for loop support
        auto begin() { return m_Objects.begin(); }
        auto end() { return m_Objects.end(); }
        auto begin() const { return m_Objects.begin(); }
        auto end() const { return m_Objects.end(); }

        // Render all active objects
        void Render(Renderer& renderer, Shader& shader, const Camera& camera);

    private:
        std::vector<SceneObject> m_Objects;
    };

}  // namespace VizEngine
```

---

## Step 3: Create Scene.cpp

**Create `VizEngine/src/VizEngine/Core/Scene.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Scene.cpp

#include "Scene.h"

namespace VizEngine
{
    SceneObject& Scene::Add(std::shared_ptr<Mesh> mesh, const std::string& name)
    {
        SceneObject obj;
        obj.MeshPtr = mesh;
        obj.ObjectTransform = Transform{};
        obj.Color = glm::vec4(1.0f);
        obj.Active = true;
        obj.Name = name;

        m_Objects.push_back(std::move(obj));
        return m_Objects.back();
    }

    void Scene::Remove(size_t index)
    {
        if (index < m_Objects.size())
        {
            m_Objects.erase(m_Objects.begin() + static_cast<std::ptrdiff_t>(index));
        }
    }

    void Scene::Clear()
    {
        m_Objects.clear();
    }

    void Scene::Render(Renderer& renderer, Shader& shader, const Camera& camera)
    {
        shader.Bind();

        // Explicitly set texture slot for main texture
        shader.SetInt("u_MainTex", 0);

        for (auto& obj : m_Objects)
        {
            if (!obj.Active) continue;
            if (!obj.MeshPtr) continue;

            // Matrices
            glm::mat4 model = obj.ObjectTransform.GetModelMatrix();
            glm::mat4 mvp = camera.GetViewProjectionMatrix() * model;

            // Uniforms
            shader.SetMatrix4fv("u_MVP", mvp);
            shader.SetVec4("u_ObjectColor", obj.Color);

            // Texture
            shader.SetBool("u_UseTexture", obj.TexturePtr != nullptr);
            if (obj.TexturePtr)
                obj.TexturePtr->Bind();

            // Draw using renderer
            renderer.Draw(obj.MeshPtr->GetVertexArray(), obj.MeshPtr->GetIndexBuffer(), shader);
        }
    }

}  // namespace VizEngine
```

> [!IMPORTANT]
> Note how `Render()` uses `renderer.Draw()` with `mesh->GetVertexArray()` and `mesh->GetIndexBuffer()`. This connects the Mesh, Renderer, and Scene classes.

`TexturePtr` is optional, so the shader must also work without a texture. The new uniform `u_UseTexture` tells it which case it has:

**Update `VizEngine/src/resources/shaders/unlit.shader`:**

```diff
 uniform vec4 u_ObjectColor;
 uniform sampler2D u_MainTex;
+uniform bool u_UseTexture;

 void main()
 {
-    // Sample texture and multiply with vertex color and object color
-    vec4 texColor = texture(u_MainTex, v_TexCoord);
+    // Sample texture and multiply with vertex color and object color. White stands for "no texture"
+    vec4 texColor = u_UseTexture ? texture(u_MainTex, v_TexCoord) : vec4(1.0);
     vec3 combinedColor = v_Color.rgb * u_ObjectColor.rgb * texColor.rgb;
```

Multiplying with white changes nothing, so an object without a texture shows its plain color. A uniform keeps its value until we set it again, so `Render()` sets the flag for every object.

---

## Step 4: Update CMakeLists.txt

Add the new `Scene.cpp` to the build system.

**Modify `VizEngine/CMakeLists.txt`:**

In the `VIZENGINE_SOURCES` section (Core subsection), add:

```cmake
    src/VizEngine/Core/Scene.cpp
```

In the `VIZENGINE_HEADERS` section (Core headers subsection), add:

```cmake
    src/VizEngine/Core/Scene.h
    src/VizEngine/Core/SceneObject.h
```

> [!NOTE]
> `SceneObject.h` is a header-only struct, so it only needs to be in `VIZENGINE_HEADERS`.

---

## Step 5: Build a Scene in Application.cpp

A ground plane, a pyramid, and a cube replace the single cube. Each of them gets its own texture: marble, damask and wicker. Damask is a cloth with a woven pattern. Download the two new ones from the folder of your project:

```bash
# Windows (PowerShell)
curl.exe -L --create-dirs -o "VizEngine/assets/gltf-samples/Models/#1" "https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/{AlphaBlendModeTest/glTF/MatBed_baseColor.jpg,ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg}"

# Linux
curl -L --create-dirs -o "VizEngine/assets/gltf-samples/Models/#1" "https://github.com/KhronosGroup/glTF-Sample-Assets/raw/5109ab2a499c5a2c784b86e460fa491d52256e25/Models/{AlphaBlendModeTest/glTF/MatBed_baseColor.jpg,ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg}"
```

`curl` downloads each file in the braces and puts its name in place of `#1`.

**Update `Sandbox/CMakeLists.txt`:**

```diff
     COMMAND ${CMAKE_COMMAND} -E copy_directory
         "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/ClearcoatWicker/glTF"
         "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/ClearcoatWicker/glTF"
+    COMMAND ${CMAKE_COMMAND} -E copy_directory
+        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/AlphaBlendModeTest/glTF"
+        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/AlphaBlendModeTest/glTF"
+    COMMAND ${CMAKE_COMMAND} -E copy_directory
+        "${CMAKE_SOURCE_DIR}/VizEngine/assets/gltf-samples/Models/ChairDamaskPurplegold/glTF"
+        "${SANDBOX_OUTPUT_DIR}/assets/gltf-samples/Models/ChairDamaskPurplegold/glTF"
     VERBATIM
 )
```

Now build the scene. `Scene::Render()` replaces the uniform and draw calls in the main loop.

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "Core/Camera.h"
 #include "Core/Mesh.h"
-#include "Core/Transform.h"
+#include "Core/Scene.h"

 namespace VizEngine
...
         ErrorHandling::HandleErrors();

-        // Create a cube
-        std::unique_ptr<Mesh> cubeMesh = Mesh::CreateCube();
-        Transform cubeTransform;
-        cubeTransform.Scale = glm::vec3(2.0f);
+        // Create shared meshes
+        std::shared_ptr<Mesh> planeMesh = Mesh::CreatePlane(20.0f, 5.0f);  // The texture repeats 5 times
+        std::shared_ptr<Mesh> pyramidMesh = Mesh::CreatePyramid();
+        std::shared_ptr<Mesh> cubeMesh = Mesh::CreateCube();
+
+        // Load the textures
+        auto marbleTexture = std::make_shared<Texture>("assets/gltf-samples/Models/AlphaBlendModeTest/glTF/MatBed_baseColor.jpg");
+        auto damaskTexture = std::make_shared<Texture>("assets/gltf-samples/Models/ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg");
+        auto wickerTexture = std::make_shared<Texture>("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");
+
+        // Build the scene
+        Scene scene;
+
+        auto& ground = scene.Add(planeMesh, "Ground");
+        ground.ObjectTransform.Position = glm::vec3(0.0f, -1.0f, 0.0f);
+        ground.TexturePtr = marbleTexture;
+
+        auto& pyramid = scene.Add(pyramidMesh, "Pyramid");
+        pyramid.ObjectTransform.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
+        pyramid.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
+        pyramid.TexturePtr = damaskTexture;
+
+        auto& cube = scene.Add(cubeMesh, "Cube");
+        cube.ObjectTransform.Position = glm::vec3(3.0f, 0.0f, 0.0f);
+        cube.ObjectTransform.Scale = glm::vec3(2.0f);
+        cube.TexturePtr = wickerTexture;

         // Create the camera: above the scene, 10 units in front of it, looking slightly down
...
         Shader shader("resources/shaders/unlit.shader");

-        // Load the texture
-        Texture texture("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");
-
         Renderer renderer;
...
             renderer.Clear(clearColor);

-            // Rotate the cube
-            cubeTransform.Rotation.y += deltaTime;
-            glm::mat4 mvp = camera.GetViewProjectionMatrix() * cubeTransform.GetModelMatrix();
+            // Rotate every object except the ground plane at index 0
+            for (size_t i = 1; i < scene.Size(); i++)
+                scene[i].ObjectTransform.Rotation.y += 0.5f * deltaTime;

-            // Set uniforms
-            shader.Bind();
-            shader.SetMatrix4fv("u_MVP", mvp);
-            shader.SetVec4("u_ObjectColor", glm::vec4(1.0f));
-
-            // Bind the texture to slot 0 and tell the shader to read slot 0
-            texture.Bind(0);
-            shader.SetInt("u_MainTex", 0);
-
-            // Draw the cube
-            renderer.Draw(cubeMesh->GetVertexArray(), cubeMesh->GetIndexBuffer(), shader);
+            // Render the scene
+            scene.Render(renderer, shader, camera);

             window.SwapBuffers();
```

> [!WARNING]
> The reference returned by `scene.Add()` is valid only until the next `Add()` or `Remove()`, because the vector may move its objects in memory. Configure an object right after you add it, as above.

> [!NOTE]
> **Scene Setup Location**: Scene creation and management currently happens in `Application::Run()`. When we later separate game logic from engine infrastructure, scene setup will move to an `OnCreate()` lifecycle method, keeping Application focused on game-specific code.

---

## Step 6: Build and Run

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

![A wicker cube on the left and a black pyramid with a copper pattern on the right, on a floor of light marble](../images/15-scene.png)

A pyramid of black damask with a copper pattern and a cube of wicker turn on a marble floor. The camera of this picture is a little lower and closer than at the start of the program. The cube is on the left, although its X is `3`: the camera looks along +Z, so +X is on its left.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Object not visible | `Active = false` | Set `obj.Active = true` |
| Object is plain white | No texture | Set `obj.TexturePtr` |
| An object without a texture shows the texture of another one | `u_UseTexture` still has the value of the last object | Set it for every object, not only when there is a texture |
| Can't call Draw | Missing Renderer param | Scene::Render takes Renderer& |

---

## Milestone

**Scene Management Complete**

You have:
- `SceneObject` with mesh, transform, texture, color, roughness
- `Scene::Add()` returns reference
- Optional textures: without one, an object shows its color
- `Scene::Render()` uses `renderer.Draw(mesh->GetVertexArray(), mesh->GetIndexBuffer(), shader)`
- Range-based for loop support

---

## What's Next

In **Chapter 16**, we'll add Dear ImGui for debug UI.

> **Next:** [Chapter 16: Dear ImGui](16_DearImGui.md)

> **Previous:** [Chapter 14: Camera System](14_CameraSystem.md)
