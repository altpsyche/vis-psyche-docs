\newpage

# Chapter 22: Camera Controller

Use the Input system to create a fly camera with WASD movement and mouse look.

---

## Controls

| Input | Action |
|-------|--------|
| **W/A/S/D** | Move forward/left/back/right |
| **Q/E** | Move down/up |
| **Shift** | Sprint (faster movement) |
| **Right-click + drag** | Look around |
| **Scroll** | Adjust FOV (zoom) |

---

## Implementation in Application.cpp

Chapter 21 already moves the camera with `Input`. Now we add up and down movement, sprint, zoom, and a panel that shows and changes the camera values. This is the whole file, so you can check your version against it.

**Replace `VizEngine/src/VizEngine/Application.cpp`:**

```cpp
// VizEngine/src/VizEngine/Application.cpp

#include "Application.h"
#include "Log.h"
#include "OpenGL/GLFWManager.h"
#include "OpenGL/ErrorHandling.h"
#include "OpenGL/Renderer.h"
#include "OpenGL/Shader.h"
#include "OpenGL/Texture.h"
#include "Core/Camera.h"
#include "Core/Input.h"
#include "Core/Light.h"
#include "Core/Mesh.h"
#include "Core/Model.h"
#include "Core/Scene.h"
#include "GUI/UIManager.h"

namespace VizEngine
{
    static void RenderObjectInspector(SceneObject& obj)
    {
        ImGui::Begin("Inspector");

        ImGui::Text("Name: %s", obj.Name.c_str());
        ImGui::Separator();

        if (ImGui::CollapsingHeader("Transform", ImGuiTreeNodeFlags_DefaultOpen))
        {
            ImGui::DragFloat3("Position", &obj.ObjectTransform.Position.x, 0.1f);

            glm::vec3 rotDeg = obj.ObjectTransform.GetRotationDegrees();
            if (ImGui::DragFloat3("Rotation", &rotDeg.x, 1.0f))
                obj.ObjectTransform.SetRotationDegrees(rotDeg);

            ImGui::DragFloat3("Scale", &obj.ObjectTransform.Scale.x, 0.1f);
        }

        if (ImGui::CollapsingHeader("Appearance", ImGuiTreeNodeFlags_DefaultOpen))
        {
            ImGui::ColorEdit4("Color", &obj.Color.r);
            ImGui::SliderFloat("Roughness", &obj.Roughness, 0.0f, 1.0f);
            ImGui::Checkbox("Active", &obj.Active);
        }

        ImGui::End();
    }

    Application::Application()
    {
        VP_CORE_TRACE("Application constructor");
    }

    Application::~Application()
    {
        VP_CORE_TRACE("Application destructor");
    }

    int Application::Run()
    {
        // Create window (constructor initializes everything)
        const int windowWidth = 1280;
        const int windowHeight = 720;
        GLFWManager window(windowWidth, windowHeight, "VizPsyche Engine");

        // Start the input system (needs the window)
        Input::Init(window.GetWindow());

        // Load OpenGL functions (after context is current)
        if (!gladLoadGLLoader((GLADloadproc)glfwGetProcAddress))
        {
            VP_CORE_CRITICAL("Failed to initialize GLAD!");
            return -1;
        }

        VP_CORE_INFO("OpenGL {}", (const char*)glGetString(GL_VERSION));

        // Enable features
        // Blending stays off by default: only transparent draws enable it, and they disable it again
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        glEnable(GL_DEPTH_TEST);

        // Enable debug output
        ErrorHandling::HandleErrors();

        // Create shared meshes
        std::shared_ptr<Mesh> planeMesh = Mesh::CreatePlane(20.0f, 5.0f);  // The texture repeats 5 times
        std::shared_ptr<Mesh> pyramidMesh = Mesh::CreatePyramid();
        std::shared_ptr<Mesh> cubeMesh = Mesh::CreateCube();

        // Load the textures
        auto marbleTexture = std::make_shared<Texture>("assets/gltf-samples/Models/AlphaBlendModeTest/glTF/MatBed_baseColor.jpg");
        auto damaskTexture = std::make_shared<Texture>("assets/gltf-samples/Models/ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg");
        auto wickerTexture = std::make_shared<Texture>("assets/gltf-samples/Models/ClearcoatWicker/glTF/wicker_basecolor.png");

        // Build the scene
        Scene scene;

        auto& ground = scene.Add(planeMesh, "Ground");
        ground.ObjectTransform.Position = glm::vec3(0.0f, -1.0f, 0.0f);
        ground.TexturePtr = marbleTexture;

        auto& pyramid = scene.Add(pyramidMesh, "Pyramid");
        pyramid.ObjectTransform.Position = glm::vec3(-3.0f, -1.0f, 0.0f);
        pyramid.ObjectTransform.Scale = glm::vec3(2.0f, 4.0f, 2.0f);
        pyramid.TexturePtr = damaskTexture;

        auto& cube = scene.Add(cubeMesh, "Cube");
        cube.ObjectTransform.Position = glm::vec3(3.0f, 0.0f, 0.0f);
        cube.ObjectTransform.Scale = glm::vec3(2.0f);
        cube.TexturePtr = wickerTexture;

        // Load a glTF model and add each of its meshes to the scene
        auto duck = Model::LoadFromFile("assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb");
        if (duck)
        {
            for (size_t i = 0; i < duck->GetMeshCount(); i++)
            {
                auto& duckObj = scene.Add(duck->GetMeshes()[i], "Duck");
                duckObj.ObjectTransform.Position = glm::vec3(0.0f, -1.1f, -3.0f);
                duckObj.ObjectTransform.Scale = glm::vec3(0.01f);

                // Copy the glTF material to the scene object
                const auto& material = duck->GetMaterialForMesh(i);
                duckObj.Color = material.BaseColor;
                duckObj.Roughness = material.Roughness;
                duckObj.TexturePtr = material.BaseColorTexture;  // nullptr if no texture
            }
        }
        else
        {
            VP_CORE_ERROR("Failed to load the duck model");
        }

        // Create the camera: above the scene, 10 units in front of it, looking slightly down
        Camera camera(45.0f, float(windowWidth) / float(windowHeight), 0.1f, 100.0f);
        camera.SetPosition(glm::vec3(0.0f, 5.0f, -10.0f));
        camera.SetRotation(-0.45f, 0.0f);  // In RADIANS

        // Load the shader
        Shader defaultLitShader("resources/shaders/defaultlit.shader");

        // Create the light
        DirectionalLight light;
        light.Direction = glm::vec3(-0.5f, -1.0f, 0.3f);
        light.Ambient = glm::vec3(0.2f, 0.2f, 0.25f);
        light.Diffuse = glm::vec3(0.8f, 0.8f, 0.75f);
        light.Specular = glm::vec3(1.0f, 1.0f, 0.95f);

        // Give the marble to every object without a texture
        for (auto& obj : scene)
        {
            if (!obj.TexturePtr)
                obj.TexturePtr = marbleTexture;
        }

        Renderer renderer;
        float clearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };
        UIManager uiManager(window.GetWindow());

        // Camera controller settings
        float moveSpeed = 5.0f;
        float sprintMultiplier = 2.5f;
        float lookSensitivity = 0.003f;

        // Time of the previous frame
        double prevTime = glfwGetTime();

        // Main loop
        while (!window.WindowShouldClose())
        {
            window.PollEvents();
            window.ProcessInput();

            // Delta time: seconds since the last frame
            double currentTime = glfwGetTime();
            float deltaTime = static_cast<float>(currentTime - prevTime);
            prevTime = currentTime;

            // Movement speed
            float speed = moveSpeed * deltaTime;
            if (Input::IsKeyHeld(KeyCode::LeftShift))
                speed *= sprintMultiplier;

            // WASD movement, Q/E for down/up
            if (Input::IsKeyHeld(KeyCode::W)) camera.MoveForward(speed);
            if (Input::IsKeyHeld(KeyCode::S)) camera.MoveForward(-speed);
            if (Input::IsKeyHeld(KeyCode::A)) camera.MoveRight(-speed);
            if (Input::IsKeyHeld(KeyCode::D)) camera.MoveRight(speed);
            if (Input::IsKeyHeld(KeyCode::E)) camera.MoveUp(speed);
            if (Input::IsKeyHeld(KeyCode::Q)) camera.MoveUp(-speed);

            // Mouse look (hold right mouse button)
            if (Input::IsMouseButtonHeld(MouseCode::Right))
            {
                glm::vec2 delta = Input::GetMouseDelta();
                float yaw = camera.GetYaw() - delta.x * lookSensitivity;
                float pitch = camera.GetPitch() - delta.y * lookSensitivity;
                pitch = glm::clamp(pitch, -1.5f, 1.5f);  // Clamp in radians
                camera.SetRotation(pitch, yaw);
            }

            // Scroll zoom
            float scroll = Input::GetScrollDelta();
            if (scroll != 0.0f)
            {
                float fov = camera.GetFOV() - scroll * 2.0f;
                camera.SetFOV(glm::clamp(fov, 10.0f, 90.0f));
            }

            // Clear the screen
            renderer.Clear(clearColor);

            // Rotate every object except the ground plane at index 0
            for (size_t i = 1; i < scene.Size(); i++)
                scene[i].ObjectTransform.Rotation.y += 0.5f * deltaTime;

            // Set light uniforms
            defaultLitShader.Bind();
            defaultLitShader.SetVec3("u_LightDirection", light.GetDirection());
            defaultLitShader.SetVec3("u_LightAmbient", light.Ambient);
            defaultLitShader.SetVec3("u_LightDiffuse", light.Diffuse);
            defaultLitShader.SetVec3("u_LightSpecular", light.Specular);
            defaultLitShader.SetVec3("u_ViewPos", camera.GetPosition());

            // Render the scene
            scene.Render(renderer, defaultLitShader, camera);

            // UI panels, drawn on top of the scene
            uiManager.BeginFrame();

            uiManager.StartWindow("Debug");
            ImGui::Text("Hello, ImGui!");
            ImGui::Text("FPS: %.1f", ImGui::GetIO().Framerate);
            uiManager.EndWindow();

            RenderObjectInspector(scene[2]);  // The cube

            uiManager.StartWindow("Camera");
            ImGui::Text("Position: %.2f, %.2f, %.2f",
                camera.GetPosition().x,
                camera.GetPosition().y,
                camera.GetPosition().z);
            ImGui::Text("Pitch: %.2f rad, Yaw: %.2f rad",
                camera.GetPitch(),
                camera.GetYaw());
            ImGui::Text("FOV: %.1f degrees", camera.GetFOV());
            ImGui::SliderFloat("Speed", &moveSpeed, 0.5f, 20.0f);
            ImGui::SliderFloat("Sensitivity", &lookSensitivity, 0.001f, 0.01f);
            uiManager.EndWindow();

            uiManager.Render();

            window.SwapBuffers();
            Input::EndFrame();  // Reset scroll delta for the next frame
        }

        return 0;
    }

}  // namespace VizEngine
```

> [!NOTE]
> **Controller Logic Location**: Camera movement, input handling, and game-specific logic currently live in `Application::Run()`. This works but couples game behavior to the engine. Later, we'll introduce lifecycle methods (`OnUpdate`, `OnRender`) that separate engine flow from game logic, making it easier to create different applications using the same engine.

> [!IMPORTANT]
> Remember:
> - `window.ProcessInput()` calls `Input::Update()`, so do not call it again in your loop
> - `Input::EndFrame()` comes after `SwapBuffers()`, or the scroll value is lost
> - Camera rotation is in **radians**
> - Multiply movement by `deltaTime` for frame-rate independence

---

## Build and Run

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

Fly around the scene with the controls in the table above. The "Camera" panel starts on top of the other two, so drag it aside. It shows how the position changes.

| Start of the program | After moving and looking around |
|---|---|
| ![The scene from above, with the Camera panel at position 0, 5, -10](../images/22-view-start.png) | ![The duck from close by, with its open beak and the pyramid behind it. The panel shows position 3.40, 1.30, -6.40](../images/22-view-close.png) |

The **Camera** panel shows the difference. The camera has moved to the left, down and forward, and it has turned to the right, so **Yaw** is negative. We set the second view in the code, but you can reach it with the keys and the mouse. The other two panels are not in the pictures.

---

## Understanding the Controls

### Movement Vectors

```cpp
camera.MoveForward(speed);  // Uses GetForward() internally
camera.MoveRight(speed);    // Uses GetRight() internally
camera.MoveUp(speed);       // Uses GetUp() internally: the camera's up, not the world's
```

### Mouse Look

`delta.x` is positive when the mouse moves right, and a positive yaw turns the camera left. `delta.y` is positive when the mouse moves down, and a positive pitch looks up. So we subtract both:

```cpp
float yaw = camera.GetYaw() - delta.x * sensitivity;
float pitch = camera.GetPitch() - delta.y * sensitivity;
```

### Delta Time

Movement is multiplied by `deltaTime` to be frame-rate independent:

```cpp
float speed = moveSpeed * deltaTime;
// At 60 FPS: deltaTime ≈ 0.0167
// At 30 FPS: deltaTime ≈ 0.0333
// Result: Same distance per second
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Camera jumps on click | Large first delta | `s_FirstMouse` in Input handles this |
| Movement too fast | Missing deltaTime | Multiply speed by deltaTime |
| Can't look up past limit | Pitch overflow | Clamp to ±1.5 radians |
| Wrong rotation direction | Sign error | Adjust ± in yaw/pitch calculation |

---

## Milestone

**Camera Controller Complete**

You have:
- WASD + Q/E movement
- Shift to sprint
- Right-click mouse look
- Scroll wheel zoom
- Frame-rate independent movement

---

## Part Complete!

Congratulations! You've built a small but complete 3D renderer:

- **Windowing**: GLFW + OpenGL context
- **Rendering**: Buffers, Shaders, Textures
- **Architecture**: Mesh, Scene, Camera
- **Lighting**: Blinn-Phong shading
- **Assets**: glTF model loading
- **UI**: Dear ImGui integration
- **Input**: Keyboard + mouse controls

---

## What's Next

In **Chapter 23**, we'll refactor the engine to cleanly separate infrastructure from game logic with a proper game loop architecture.

> **Next:** [Chapter 23: Engine and Game Loop](23_EngineAndGameLoop.md)

> **Previous:** [Chapter 21: Input System](21_InputSystem.md)

> **Appendix:** [Code Reference](A_Reference.md)
