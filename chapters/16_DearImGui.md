\newpage

# Chapter 16: Dear ImGui

Add **Dear ImGui** for debug UI. ImGui is an **immediate-mode** GUI library: our code describes the whole UI again in every frame. We do not create button or slider objects and keep them. A call such as `ImGui::Button("Reset")` draws the button, and returns `true` in the frame when it is clicked.

---

## Adding Dear ImGui

### Step 1: Add Submodule

```bash
git submodule add https://github.com/ocornut/imgui.git VizEngine/vendor/imgui
git -C VizEngine/vendor/imgui checkout v1.92.8
git add VizEngine/vendor/imgui
```

The second command selects a release. Without it you get the newest development version, which can change in ways that break our code.

The third command records that commit in your repository. CMake runs `git submodule update` every time it configures (**Chapter 3**), and that command returns each submodule to the recorded commit. Without `git add`, the next configure would undo the checkout.

### Step 2: Update CMakeLists.txt

ImGui has no build files of its own. We compile its sources as part of our library. The two files in `backends/` connect it to GLFW and OpenGL.

**Update `VizEngine/CMakeLists.txt`:**

```diff
 set(VENDOR_SOURCES
     vendor/stb_image/stb_image.cpp
+    # ImGui
+    vendor/imgui/imgui.cpp
+    vendor/imgui/imgui_demo.cpp
+    vendor/imgui/imgui_draw.cpp
+    vendor/imgui/imgui_tables.cpp
+    vendor/imgui/imgui_widgets.cpp
+    vendor/imgui/backends/imgui_impl_glfw.cpp
+    vendor/imgui/backends/imgui_impl_opengl3.cpp
 )
...
         ${CMAKE_CURRENT_SOURCE_DIR}/vendor/stb_image
+        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/imgui
+        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/imgui/backends
 )
```

Add the two files that we write in the next steps:

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Scene.cpp
+    # GUI
+    src/VizEngine/GUI/UIManager.cpp
     # OpenGL
...
     src/VizEngine/Core/SceneObject.h
+    # GUI headers
+    src/VizEngine/GUI/UIManager.h
     # OpenGL headers
```

---

## Step 3: Create UIManager.h

**Create `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```cpp
// VizEngine/src/VizEngine/GUI/UIManager.h

#pragma once

#include <string>
#include <glad/glad.h>
#include <GLFW/glfw3.h>
#include "imgui.h"
#include "imgui_impl_glfw.h"
#include "imgui_impl_opengl3.h"
#include "VizEngine/Core.h"

namespace VizEngine
{
    class VizEngine_API UIManager
    {
    public:
        UIManager(GLFWwindow* window);
        ~UIManager();

        // Non-copyable (owns the ImGui context)
        UIManager(const UIManager&) = delete;
        UIManager& operator=(const UIManager&) = delete;

        void BeginFrame();
        void EndFrame();
        void Render();
        void StartWindow(const std::string& windowName);
        void EndWindow();

    private:
        void Init(GLFWwindow* window);
        void Shutdown();
    };
}
```

> [!NOTE]
> UIManager is a **non-static class** with a constructor. Use `StartWindow()`/`EndWindow()` for panels, and `Render()` to draw the UI. `ImGui::Render()` ends the frame itself, so `EndFrame()` is only for a frame that you do not draw.

---

## Step 4: Create UIManager.cpp

**Create `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```cpp
// VizEngine/src/VizEngine/GUI/UIManager.cpp

#include "UIManager.h"
#include "VizEngine/Log.h"

namespace VizEngine
{
    UIManager::UIManager(GLFWwindow* window)
    {
        Init(window);
    }

    UIManager::~UIManager()
    {
        Shutdown();
    }

    void UIManager::Init(GLFWwindow* window)
    {
        IMGUI_CHECKVERSION();
        ImGui::CreateContext();

        ImGuiIO& io = ImGui::GetIO();
        io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;

        ImGui::StyleColorsDark();

        ImGui_ImplGlfw_InitForOpenGL(window, true);
        ImGui_ImplOpenGL3_Init("#version 460");

        VP_CORE_INFO("ImGui initialized");
    }

    void UIManager::Shutdown()
    {
        ImGui_ImplOpenGL3_Shutdown();
        ImGui_ImplGlfw_Shutdown();
        ImGui::DestroyContext();
        VP_CORE_TRACE("ImGui shutdown");
    }

    void UIManager::BeginFrame()
    {
        ImGui_ImplOpenGL3_NewFrame();
        ImGui_ImplGlfw_NewFrame();
        ImGui::NewFrame();
    }

    void UIManager::EndFrame()
    {
        ImGui::EndFrame();
    }

    void UIManager::Render()
    {
        ImGui::Render();
        ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
    }

    void UIManager::StartWindow(const std::string& windowName)
    {
        ImGui::Begin(windowName.c_str());
    }

    void UIManager::EndWindow()
    {
        ImGui::End();
    }

}  // namespace VizEngine
```

---

## Step 5: Integrate in Application

We add two panels. "Debug" shows the frame rate, and "Inspector" edits one scene object, here the cube.

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "Core/Mesh.h"
 #include "Core/Scene.h"
+#include "GUI/UIManager.h"

 namespace VizEngine
 {
+    static void RenderObjectInspector(SceneObject& obj)
+    {
+        ImGui::Begin("Inspector");
+
+        ImGui::Text("Name: %s", obj.Name.c_str());
+        ImGui::Separator();
+
+        if (ImGui::CollapsingHeader("Transform", ImGuiTreeNodeFlags_DefaultOpen))
+        {
+            ImGui::DragFloat3("Position", &obj.ObjectTransform.Position.x, 0.1f);
+
+            glm::vec3 rotDeg = obj.ObjectTransform.GetRotationDegrees();
+            if (ImGui::DragFloat3("Rotation", &rotDeg.x, 1.0f))
+                obj.ObjectTransform.SetRotationDegrees(rotDeg);
+
+            ImGui::DragFloat3("Scale", &obj.ObjectTransform.Scale.x, 0.1f);
+        }
+
+        if (ImGui::CollapsingHeader("Appearance", ImGuiTreeNodeFlags_DefaultOpen))
+        {
+            ImGui::ColorEdit4("Color", &obj.Color.r);
+            ImGui::Checkbox("Active", &obj.Active);
+        }
+
+        ImGui::End();
+    }
+
     Application::Application()
     {
...
         Renderer renderer;
         float clearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
+        UIManager uiManager(window.GetWindow());

         // Time and cursor position of the previous frame
...
             scene.Render(renderer, shader, camera);

+            // UI panels, drawn on top of the scene
+            uiManager.BeginFrame();
+
+            uiManager.StartWindow("Debug");
+            ImGui::Text("Hello, ImGui!");
+            ImGui::Text("FPS: %.1f", ImGui::GetIO().Framerate);
+            uiManager.EndWindow();
+
+            RenderObjectInspector(scene[2]);  // The cube
+
+            uiManager.Render();
+
             window.SwapBuffers();
         }
```

> [!NOTE]
> **Direct ImGui Access**: All game code currently runs inside the DLL's `Application::Run()`. You're calling `ImGui::` functions directly, which works fine since everything is within the same binary. When we later refactor to move game logic to the client application, direct `ImGui::` calls across the DLL boundary will cause context issues. We'll then add UIManager wrapper methods to handle this safely.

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

Two panels appear over the scene. They start at the same place, so drag one of them aside. Drag the values in the Inspector and the cube follows.

| Start values | Position Y at 1, light blue Color |
|---|---|
| ![The Debug and Inspector panels on the left, the brown wicker cube on the floor on the right](../images/16-panels.png) | ![The Inspector shows the new values, and the cube floats above the floor and is green-gray](../images/16-inspector.png) |

Compare the numbers in the Inspector with the cube. The second value of **Position** moves it up. **Color** is multiplied with the texture, so light blue turns the brown wicker green-gray. For these pictures we set the values in the code, and moved the camera to the side, so that the panels do not cover the cube.

ImGui saves the panel positions in a file named `imgui.ini` next to the executable. The `.gitignore` from Chapter 1 already ignores it.

---

## Common ImGui Widgets

```cpp
// Text
ImGui::Text("Hello, World!");
ImGui::TextColored({1, 0, 0, 1}, "Red text");

// Inputs
static float value = 0.0f;
ImGui::SliderFloat("Value", &value, 0.0f, 1.0f);
ImGui::DragFloat("Position", &position.x, 0.1f);
ImGui::ColorEdit4("Color", &color.r);

// Buttons
if (ImGui::Button("Click Me"))
{
    // Do something
}

// Checkbox
static bool enabled = true;
ImGui::Checkbox("Enable Feature", &enabled);
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| ImGui not visible | Render not called | Call `uiManager.Render()` after scene |
| Input not working | Backend not initialized | Ensure constructor called |
| Crash on shutdown | Wrong order | UIManager destructor handles cleanup |

---

## Milestone

**Dear ImGui Integrated**

You have:
- UIManager class (constructor-based)
- `StartWindow()`/`EndWindow()` for panels
- `Render()` method
- Object inspector example with Color and Active

---

## What's Next

In **Chapter 17**, we'll add Blinn-Phong lighting.

> **Next:** [Chapter 17: Lighting](17_Lighting.md)

> **Previous:** [Chapter 15: Scene Management](15_SceneManagement.md)
