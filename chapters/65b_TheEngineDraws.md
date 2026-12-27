\newpage

# Chapter 65b: The Engine Draws

The engine owns the scene, but the picture is still the work of the application. In this chapter, the engine takes the renderer too. At the end, we go back to the small game of **Chapter 55**. More than half of its code goes away, and it looks better than before.

---

## Introduction

Open `MyGame.cpp` from **Chapter 55** next to `SandboxApp.cpp`, and look for lines that are in both:

- Load a shader, make a `PBRMaterial` from it, and give it to a `SceneRenderer`.
- Listen to the size of the window, and pass it on.
- Get a camera from the scene, with the right aspect ratio, and call `Render()`.
- Do not draw while the window is minimized.

None of this is about a duck. And what MyGame does *not* do is worse. It does not pass the quality settings of the user on, so they have no effect. It does not set the time, so its stars would never twinkle. It has no shader for instanced objects, so they would be invisible. In **Chapter 65**, the Sandbox had to remember one more thing: after a new scene, `ForgetLastFrame()`.

Every feature of the renderer adds a line that each application has to know about.

**This chapter's solution**: the engine owns the renderer of the window. It has the scene, the size, the time and the settings already. In each frame, after the systems, it draws.

The idea to keep from this chapter: **a scene with a camera is enough for a picture.**

---

## What We're Building

| Class / File | Description |
|---|---|
| **SceneRenderer** update | Loads its own shaders, and works without any setup. |
| **Engine** update | Owns the renderer, and draws the active scene in each frame. |
| **Application** update | `OnRender()` now comes after the scene, for drawing on top. |
| **SandboxApp.cpp** update | Loses its renderer, its shaders and `OnRender()`. |
| **MyGame** | One system and one scene file. |

---

## Background

### Who calls whom?

There are two ways to share code. With a *library*, your program is in charge: it calls `Render()` when it wants a picture. With a *framework*, it is the other way round: the framework runs, and calls you when it is your turn. Our `Application` has been like that since **Chapter 23**, with `OnCreate()` and `OnUpdate()`. Drawing was the last big part where the application was in charge.

Godot, Unity and Unreal all do it this way. You put a camera into a scene, and there is a picture. Nobody writes a call for it.

The price is control. So we keep three ways to get it back:

- `GetSceneRenderer()` gives you the renderer, with all its switches. The panels of the Sandbox need that.
- `OnRender()` runs after the engine has drawn, so you can draw on top.
- If the scene has no camera, the engine draws nothing. A program with a renderer of its own can then do everything itself.

### Where in the frame?

```mermaid
flowchart LR
    A[Update systems] --> B[World transforms]
    B --> C[LateUpdate systems]
    C --> D[Engine draws<br/>the scene]
    D --> E[OnRender]
    E --> F[OnImGuiRender]
```

The `LateUpdate` systems are the last ones that can say something about the picture. That is why the Sandbox has put its system "Picture" there: it copies the switches of the panels into the renderer, just before the engine uses them.

---

## Step 1: A Renderer Without Setup

A new `SceneRenderer` can do almost everything on its own. It makes its framebuffers, its shadow map and its effects. Only three shaders had to come from outside: for normal objects, for instanced ones, and for the outline. Every application gave it the same three.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp`:**

```diff

 namespace VizEngine
 {
+	// Without one of its shaders, the renderer leaves something out, but the program goes on (Chapter 65b)
+	static std::shared_ptr<Shader> LoadShader(const char* path)
+	{
+		try
+		{
+			return std::make_shared<Shader>(path);
+		}
+		catch (const std::exception& e)
+		{
+			VP_CORE_ERROR("SceneRenderer: {}", e.what());
+			return nullptr;
+		}
+	}
+
 	SceneRenderer::SceneRenderer(int width, int height)
 		: m_Width(width), m_Height(height)
 	{
...
 		// Create the computed sky (Chapter 58c)
 		m_SkyAtmosphere = std::make_unique<SkyAtmosphere>();

+		// Load the shaders for objects (Chapter 65b)
+		if (auto shader = LoadShader("resources/shaders/defaultlit.shader"))
+			m_PBRMaterial = std::make_shared<PBRMaterial>(shader, "Scene PBR Material");
+		m_InstancedShader = LoadShader("resources/shaders/instanced.shader");
+		m_OutlineShader = LoadShader("resources/shaders/outline.shader");
+
 		// Create the default render path
 		m_ActivePath = CreatePath(m_CurrentPathType);

```

**`LoadShader()` catches the exception.** The constructor of `Shader` throws if there is an error in the file. In `OnCreate()` of an application, that ended the program, with a clear message. But now the engine can create the renderer in the middle of the loop, for a program that has never asked for one. Without the outline shader, there is no outline, and everything else is fine. The renderer already knew how to live without each of the three, because an application could always forget one.

**Update `VizEngine/src/VizEngine/Renderer/SceneRenderer.h`:**

```diff
 // Chapter 62: Leaves out the objects that the camera or the sun does not see.
 // Chapter 63: Gets the time of the game, for everything that moves in a shader.
 // Chapter 65: Can leave out normal maps, and forget the last frame.
+// Chapter 65b: Loads its own shaders. The engine owns the one for the window.

 #pragma once

...
 	 *   7. Post-processing (Bloom -> Tone Mapping -> Color Grading)
 	 *   8. Debug lines (Chapter 61)
 	 *
-	 * SandboxApp creates a SceneRenderer and calls Render() each frame,
-	 * reducing the application to scene setup and UI code.
+	 * The engine has one for the window and calls Render() in each frame, see Engine::GetSceneRenderer()
+	 * (Chapter 65b). It works without any setup.
 	 */
 	class VizEngine_API SceneRenderer
 	{
...
 		void OnImGuiDebug();

 		// =====================================================================
-		// External resource setters (called by SandboxApp during OnCreate)
+		// Setters for resources and switches. The shaders are there from the start (Chapter 65b), so an
+		// application calls SetPBRMaterial(), SetOutlineShader() or SetInstancedShader() only to replace one
 		// =====================================================================

 		void SetPBRMaterial(std::shared_ptr<PBRMaterial> material) { m_PBRMaterial = material; }
...
 		std::shared_ptr<Texture> m_HDRDepthTexture;
 		bool m_HDREnabled = true;

-		// Shared rendering resources (set externally)
+		// Shared rendering resources
 		std::shared_ptr<PBRMaterial> m_PBRMaterial;
 		std::shared_ptr<FullscreenQuad> m_FullscreenQuad;

```

The setters stay. If you want another shader for your objects, `SetPBRMaterial()` replaces ours.

---

## Step 2: The Engine Draws

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 // Chapter 63b: Fixed Time Step — runs the fixed steps of each frame.
 // Chapter 64: Input Actions — owns the actions.
 // Chapter 65: Scene Runtime — owns the active scene and runs its systems.
+// Chapter 65b: The Engine Draws — owns the renderer of the window and draws the active scene.

 #pragma once

...
 	class Application;
 	class GLFWManager;
 	class Renderer;
+	class SceneRenderer;
 	class UIManager;
 	class Event;

...
 		const InputActions& GetActions() const { return m_Actions; }  // Chapter 64, from assets/input.json
 		SceneRuntime& GetSceneRuntime() { return m_SceneRuntime; }    // Chapter 65

+		/**
+		 * Draws the active scene into the window, through its active camera (Chapter 65b).
+		 * The first call creates it, from OnCreate() on. An application only needs it to change settings.
+		 */
+		SceneRenderer& GetSceneRenderer();
+
 		/**
 		 * Get the measured time (seconds) since the last frame. It ignores pause, scale and limit.
 		 * For the time of the game, use GetClock() (Chapter 63).
...
 		// Loads the scene that somebody has asked for (Chapter 65)
 		bool SwitchScene();

+		// Draws the active scene (Chapter 65b). False without a camera
+		bool DrawScene();
+
 		// Settings (Chapter 55b)
 		Settings m_Settings;
 		Settings m_DefaultSettings;
...
 		std::unique_ptr<GLFWManager> m_Window;
 		std::unique_ptr<Renderer> m_Renderer;
 		std::unique_ptr<UIManager> m_UIManager;
+		std::unique_ptr<SceneRenderer> m_SceneRenderer;  // Chapter 65b

 		CPUTimer m_CPUTimer;  // Chapter 62
 		GameClock m_Clock;    // Chapter 63
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Events/ApplicationEvent.h"
 #include "Renderer/DebugDraw.h"
 #include "Renderer/MaterialFactory.h"
+#include "Renderer/SceneRenderer.h"

 #include <glad/glad.h>
 #include <GLFW/glfw3.h>
...
 				m_CPUTimer.End();

 				m_CPUTimer.Begin("Drawing");
+				const bool isDrawn = DrawScene();  // Chapter 65b
+				if (isDrawn)
+					DebugDraw::Clear();  // Not at the end: lines from OnImGuiRender() wait for the next picture (Chapter 61)
 				app->OnRender();
+				if (!isDrawn)
+					DebugDraw::Clear();  // An application with a renderer of its own has drawn them now
 				m_CPUTimer.End();
-				DebugDraw::Clear();  // Not at the end: lines from OnImGuiRender() wait for the next picture (Chapter 61)

 				m_CPUTimer.Begin("Interface");
 				app->OnImGuiRender();
...
 		DebugDraw::BeginStep();
 		DebugDraw::EndSteps();

+		if (m_SceneRenderer)
+			m_SceneRenderer->ForgetLastFrame();  // Chapter 65b
+
 		ShowMissingPrefabs(m_SceneRuntime.GetScene());
 		m_App->OnSceneLoaded(m_SceneRuntime.GetScene());

...
 		return true;
 	}

+	SceneRenderer& Engine::GetSceneRenderer()
+	{
+		VP_CORE_ASSERT(m_Window, "Engine not initialized or already shut down!");
+		if (!m_SceneRenderer)
+		{
+			int width = 0, height = 0;
+			glfwGetFramebufferSize(m_Window->GetWindow(), &width, &height);
+			m_SceneRenderer = std::make_unique<SceneRenderer>(std::max(width, 1), std::max(height, 1));  // 0 while minimized
+			m_SceneRenderer->SetCPUTimer(&m_CPUTimer);
+			m_SceneRenderer->ApplyGraphics(m_Settings.Graphics);
+		}
+		return *m_SceneRenderer;
+	}
+
+	bool Engine::DrawScene()
+	{
+		// Without a camera, the window is black
+		const float black[4] = { 0.0f, 0.0f, 0.0f, 1.0f };
+		m_Renderer->Clear(black);
+
+		Scene& scene = m_SceneRuntime.GetScene();
+		const entt::entity camera = scene.GetActiveCamera();
+		if (camera == entt::null || !scene.GetRegistry().all_of<WorldTransform, CameraLens>(camera))
+		{
+			if (m_SceneRenderer)
+				m_SceneRenderer->ForgetLastFrame();
+			return false;
+		}
+
+		// A minimized window has no area, so there is nothing to draw
+		int width = 0, height = 0;
+		glfwGetFramebufferSize(m_Window->GetWindow(), &width, &height);
+		if (width <= 0 || height <= 0) return true;
+
+		SceneRenderer& sceneRenderer = GetSceneRenderer();
+		sceneRenderer.SetTime(m_Clock.GetTime());
+		Camera view = scene.GetCamera(camera, static_cast<float>(width) / static_cast<float>(height));
+		sceneRenderer.Render(scene, view, *m_Renderer);
+		return true;
+	}
+
 	void Engine::Quit()
 	{
 		m_Running = false;
...
 	void Engine::OnEvent(Event& e)
 	{
 		if (e.GetEventType() == EventType::WindowResize)
+		{
 			RememberWindowSize();
+			const auto& size = static_cast<const WindowResizeEvent&>(e);
+			if (m_SceneRenderer)
+				m_SceneRenderer->OnResize(size.GetWidth(), size.GetHeight());  // Chapter 65b
+		}

 		// Give ImGui first chance to handle events
 		m_UIManager->OnEvent(e);
...
 		Assets::Clear();

 		// Reset subsystems in reverse order of creation
+		m_SceneRenderer.reset();
 		m_Renderer.reset();
 		m_UIManager.reset();
 		m_Window.reset();
```

Let us go through it in the order of a frame.

**`GetSceneRenderer()` creates the renderer when somebody needs it for the first time.** Shaders, a shadow map and the framebuffers cost memory and time at the start. A program that draws only panels, or has a renderer of its own, never pays for them. The same function gives it the settings of the user and the timer, so nobody can forget that.

**`std::max(width, 1)`**: a program can start minimized, and then its window has the size 0. A framebuffer cannot have that size.

**`DrawScene()` clears the window first.** Until now, nobody had to: the last pass of the renderer covers every pixel. But if there is no camera, that pass does not run, and the window would show what happens to be in its memory. A black window is a clear message.

**The camera needs a `CameraLens`.** Before, `GetCamera()` gave a default camera at the origin if there was none. That was useful while code made the cameras. Now a scene without a camera should look like one.

**`ForgetLastFrame()`** is there twice: for a new scene, as in **Chapter 65**, and while there is no camera. When the camera comes back, the last picture can be old.

**The size of the window** goes to the renderer directly from the event. This comes before the application, so in its own `OnEvent()` the textures of the renderer have the new size already.

**The debug lines** need a closer look. The rule of **Chapter 61** was: when `OnRender()` is over, the lines are drawn, so forget them. Now they are drawn *before* `OnRender()`. If you add a line in `OnRender()`, it is too late for this picture. If we cleared the list after `OnRender()`, nobody would ever see that line. So we clear it directly after drawing, and the line is in the next picture, one frame late. But if the engine has not drawn, `OnRender()` may do it with a renderer of its own, and it needs the lines. Then we clear afterwards, as before.

**In `Shutdown()`**, the renderer goes first. It owns textures and shaders, and they need the OpenGL context.

Two comments tell others about the new order:

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 // Chapter 63: Time — OnUpdate() gets game time.
 // Chapter 63b: Fixed Time Step — OnFixedUpdate added.
 // Chapter 65: Scene Runtime — OnSceneLoaded added.
+// Chapter 65b: The Engine Draws — the scene is there before OnRender().

 #pragma once

...
 		virtual void OnUpdate(float deltaTime) { (void)deltaTime; }

 		/**
-		 * Called every frame after OnUpdate.
-		 * Use for rendering the scene.
+		 * Called every frame after the engine has drawn the active scene into the window (Chapter 65b).
+		 * Use for drawing on top of it. Without a camera in the scene, the window is black.
 		 */
 		virtual void OnRender() {}

```

**Update `VizEngine/src/VizEngine/Renderer/DebugDraw.h`:**

```diff

 		static const std::vector<DebugLine>& GetLines();

-		/** Engine::Run() calls this after OnRender(). */
+		/** Engine::Run() calls this when the picture is drawn (Chapter 65b). */
 		static void Clear();

 		/** Engine::Run() calls this before each fixed step. Forgets the lines of the last one (Chapter 63b). */
```

If you start the program now, it works, but it draws everything twice. The Sandbox still has a renderer too, and paints over the picture of the engine.

---

## Step 3: The Sandbox Lets Go

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		RegisterComponents();
 		AddSystems();

-		// =========================================================================
-		// Load Assets
-		// =========================================================================
-		m_DefaultLitShader = std::make_shared<VizEngine::Shader>("resources/shaders/defaultlit.shader");
-		m_InstancedShader = std::make_shared<VizEngine::Shader>("resources/shaders/instanced.shader");
-
-		// =========================================================================
-		// Material System Setup (Chapter 42)
-		// =========================================================================
-		m_PBRMaterial = std::make_shared<VizEngine::PBRMaterial>(m_DefaultLitShader, "Scene PBR Material");
-
-		// =========================================================================
-		// Create Scene Renderer (Chapter 43)
-		// =========================================================================
-		m_SceneRenderer = std::make_unique<VizEngine::SceneRenderer>(m_WindowWidth, m_WindowHeight);
-
-		// Wire up external resources
-		m_SceneRenderer->SetPBRMaterial(m_PBRMaterial);
-
-		// Outline settings
-		auto outlineShader = std::make_shared<VizEngine::Shader>("resources/shaders/outline.shader");
-		m_SceneRenderer->SetOutlineShader(outlineShader);
-		m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
-		m_SceneRenderer->SetOutlineColor(m_OutlineColor);
-		m_SceneRenderer->SetOutlineScale(m_OutlineScale);
-		m_SceneRenderer->SetInstancedShader(m_InstancedShader);
-		m_SceneRenderer->SetCPUTimer(&VizEngine::Engine::Get().GetCPUTimer());  // Chapter 62
+		// The engine draws. The Sandbox only changes settings (Chapter 65b)
+		m_SceneRenderer = &VizEngine::Engine::Get().GetSceneRenderer();

 		// Color grading LUT (Chapter 41)
 		if (auto* postProcess = m_SceneRenderer->GetPostProcess())
 			postProcess->SetColorGradingLUT(CreateTealOrangeLUT());
-
-		// Render path and quality level, as the user left them (Chapter 55b)
-		m_SceneRenderer->ApplyGraphics(VizEngine::Engine::Get().GetGraphicsSettings());
-
-		VP_INFO("Scene Renderer initialized: {}", m_SceneRenderer->GetRenderPathName());
 	}

-	// What is not in the file, and what still knows the old scene (Chapter 65)
+	// What is not in the file (Chapter 65)
 	void OnSceneLoaded(VizEngine::Scene&) override
 	{
 		CreateGenerated();
-		m_SceneRenderer->ForgetLastFrame();

 		// The old handles are invalid, but in the same scene the ID is the same
 		m_SelectedObject = m_Scene.Find(m_SelectedID);
...
 		}
 	}

-	void OnRender() override
-	{
-		auto& engine = VizEngine::Engine::Get();
-		auto& renderer = engine.GetRenderer();
-
-		// A minimized window has no area, so there is nothing to draw
-		if (m_WindowWidth <= 0 || m_WindowHeight <= 0) return;
-
-		// =========================================================================
-		// Main Rendering Pipeline (Chapter 43: SceneRenderer)
-		// =========================================================================
-		if (m_SceneRenderer)
-		{
-			VizEngine::Camera camera = m_Scene.GetCamera(m_Scene.GetActiveCamera(), GetAspectRatio());
-			m_SceneRenderer->Render(m_Scene, camera, renderer);
-		}
-	}
-
 	void OnImGuiRender() override
 	{
-		if (!m_SceneRenderer) return;
 		auto& uiManager = VizEngine::Engine::Get().GetUIManager();

 		// One window with a section for each topic (Chapter 50)
```

**`m_SceneRenderer` keeps its name, but it becomes a pointer** to the renderer of the engine. So all the lines in the panels that use it stay as they are.

The Sandbox gets the renderer in `OnCreate()`, because it wants to give it a table for color grading. The other values for the outline were there twice: `UpdatePicture()` sets them in each frame anyway.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	{
 		VizEngine::EventDispatcher dispatcher(e);

-		// Handle window resize. The camera asks for the size every frame
+		// For the shapes of cameras and for the panel
 		dispatcher.Dispatch<VizEngine::WindowResizeEvent>(
 			[this](VizEngine::WindowResizeEvent& event) {
 				m_WindowWidth = event.GetWidth();
 				m_WindowHeight = event.GetHeight();
-
-				if (m_WindowWidth > 0 && m_WindowHeight > 0)
-				{
-					// Delegate resize to SceneRenderer
-					if (m_SceneRenderer)
-						m_SceneRenderer->OnResize(m_WindowWidth, m_WindowHeight);
-				}
 				return false;  // Don't consume, allow propagation
 			}
 		);
...
 		runtime.AddSystem("Shapes", Phase::LateUpdate, [this](Scene& scene, float)
 			{
 				VizEngine::DrawEntityShapes(scene, m_ShowShapes ? m_SelectedObject : entt::null, m_ShowAllShapes,
-					GetAspectRatio(), m_SceneRenderer.get());  // Chapter 61
+					GetAspectRatio(), m_SceneRenderer);  // Chapter 61
 			}, RunWhenStopped);
 		runtime.AddSystem("Picture", Phase::LateUpdate, [this](Scene&, float) { UpdatePicture(); }, RunWhenStopped);
 	}
...
 	// What the renderer needs to know (Chapter 43)
 	void UpdatePicture()
 	{
-		m_SceneRenderer->SetTime(VizEngine::Engine::Get().GetClock().GetTime());  // Chapter 63
 		m_SceneRenderer->SetUseIBL(m_UseIBL);
 		m_SceneRenderer->SetShowSkybox(m_ShowSkybox);
 		m_SceneRenderer->SetEnableOutlines(m_EnableOutlines);
...
 	}

 	// Scene Renderer (Chapter 43)
-	std::unique_ptr<VizEngine::SceneRenderer> m_SceneRenderer;
+	VizEngine::SceneRenderer* m_SceneRenderer = nullptr;  // Belongs to the engine (Chapter 65b)

 	// The one of the engine. It stays the same object when another scene is loaded (Chapter 65)
 	VizEngine::Scene& m_Scene = GetRuntime().GetScene();
...
 	float m_SmallLightRange = 2.5f;
 	int m_GridCubeCount = 0;           // Chapter 62

-	// Assets
-	std::shared_ptr<VizEngine::Shader> m_DefaultLitShader;
-
 	// Shadow map, normals, occlusion and other textures (Chapter 50)
 	bool m_ShowDebugViews = false;

...
 	bool m_ShowSkybox = true;
 	bool m_UseIBL = true;

-	// Material System (Chapter 42)
-	std::shared_ptr<VizEngine::PBRMaterial> m_PBRMaterial;
-
 	// Stencil outlines
 	bool m_EnableOutlines = true;
 	glm::vec4 m_OutlineColor = glm::vec4(1.0f, 0.6f, 0.0f, 1.0f);  // Orange
 	float m_OutlineScale = 1.05f;

-	// Chapter 35: Instancing
-	std::shared_ptr<VizEngine::Shader> m_InstancedShader;
-
 	// Runtime state
 	float m_LongFrame = 0.0f;          // Seconds, for the panel Time (Chapter 63)
 	float m_LongFrameGameTime = 0.0f;
```

`OnEvent()` still keeps the size of the window. The panel shows it, and the shapes of the cameras need the aspect ratio.

---

## Step 4: MyGame, Again

Now the test: what does a program need that shows a turning duck? Go to the game from **Chapter 55**. It still works without any change, by the way. Its own scene is not the one of the engine, so the engine finds no camera, leaves the window black, and `OnRender()` does the rest.

But we can do better. The project file gets a first scene:

**Replace `../MyGame/MyGame.vizproject`:**

```json
{
  "name": "My Game",
  "assets": "assets",
  "startScene": "assets/scenes/duck.scene"
}
```

What `OnCreate()` has built until now goes into this scene:

**Create `../MyGame/assets/scenes/duck.scene`:**

```json
{
  "Version": 2,
  "Camera": "1b6a0d0e-52f1-4a7c-9d3e-0c5f8a2b7e01",
  "Materials": [
    { "name": "Ground", "baseColor": [ 0.35, 0.4, 0.3, 1.0 ], "roughness": 0.9, "metallic": 0.0 }
  ],
  "Entities": [
    {
      "ID": "1b6a0d0e-52f1-4a7c-9d3e-0c5f8a2b7e01",
      "Components": {
        "Name": { "Value": "Camera" },
        "Transform": { "Position": [ 0.0, 2.0, -5.0 ], "Rotation": [ 11.5, 0.0, 0.0 ] },
        "CameraLens": { "FOV": 45.0 }
      }
    },
    {
      "ID": "2c7b1e1f-63a2-4b8d-8e4f-1d6a9b3c8f02",
      "Components": {
        "Name": { "Value": "Sky" },
        "Environment": {},
        "Atmosphere": {}
      }
    },
    {
      "ID": "3d8c2f2a-74b3-4c9e-9f5a-2e7bac4d9a03",
      "Components": {
        "Name": { "Value": "Sun" },
        "DirectionalLight": { "Direction": [ -0.5, -1.0, 0.3 ], "Diffuse": [ 4.0, 4.0, 4.0 ] }
      }
    },
    {
      "ID": "4e9d3a3b-85c4-4daf-8a6b-3f8cbd5eab04",
      "Components": {
        "Name": { "Value": "Ground" },
        "Transform": {},
        "MeshRenderer": { "Mesh": "builtin/plane/20/5", "Material": 0 }
      }
    },
    {
      "ID": "5fae4b4c-96d5-4eb0-9b7c-4a9dce6fbc05",
      "Components": {
        "Name": { "Value": "Duck" },
        "Transform": { "Scale": [ 0.01, 0.01, 0.01 ] },
        "MeshRenderer": {
          "Mesh": "assets/Duck.glb#mesh/0",
          "Material": "assets/Duck.glb#material/0"
        },
        "Spin": { "Speed": 0.5 }
      }
    }
  ]
}
```

You do not have to write all fields. What is missing gets its default value, as the many settings of the sky. The IDs only have to be different from each other. In your own scenes, let the program make them: build the scene in the Sandbox, and save it.

And this is the whole program:

**Replace `../MyGame/src/MyGame.cpp`:**

```cpp
// MyGame/src/MyGame.cpp
// Chapter 65b: The engine draws. What is left is the game.

#include <VizEngine.h>

// Turns an object around its vertical axis
struct Spin
{
	float Speed = 0.5f;  // Radians per second
};

class MyGame : public VizEngine::Application
{
public:
	void OnCreate() override
	{
		VizEngine::ComponentRegistry::Register<Spin>("Spin")
			.Field("Speed", &Spin::Speed, { -3.0f, 3.0f });

		VizEngine::Engine::Get().GetSceneRuntime().AddSystem("Spin", VizEngine::Phase::Update,
			[](VizEngine::Scene& scene, float deltaTime)
			{
				for (auto [entity, transform, spin] : scene.GetRegistry().view<VizEngine::Transform, Spin>().each())
					transform.Rotation.y += spin.Speed * deltaTime;
			});
	}
};

std::unique_ptr<VizEngine::Application> VizEngine::CreateApplication(VizEngine::EngineConfig& config)
{
	config.Title = "My Game";
	config.Width = 1280;
	config.Height = 720;
	return std::make_unique<MyGame>();
}
```

There are 35 lines instead of 78. No shader, no renderer, no camera, no window size, and no call that draws. What is left is what makes this game different from others: things can turn, and how fast.

Build it as in **Chapter 55**. The program reads the project file and the scene when it starts, so for a change in those you do not have to build at all:

```bash
# Windows
cd ..\MyGame
cmake --build build --config Debug
build\bin\Debug\MyGame.exe
cd ..\VizPsyche

# Linux
cd ../MyGame
cmake --build build
./build/bin/MyGame
cd ../VizPsyche
```

| Chapter 55 (78 lines) | Now (35 lines) |
|---|---|
| ![A yellow duck with a black shadow on a gray ground, in front of a dark background](../images/55-my-game.png) | ![A yellow duck on a green ground under a blue sky](../images/65b-my-game.png) |

The new picture has a sky, light from this sky, and reflections. The scene file asks for the sky, in two lines. The rest was in the engine all the time, but MyGame did not know how to ask for it.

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

There are no new tests. Everything in this chapter needs a window.

### Check it

1. **The same picture.** The Sandbox looks as before, with each of the three paths in **Quality**. We have compared pictures from before and after this chapter, and not a single pixel is different.
2. **The settings.** Change the quality level, close the program, and start it again. The level is still there.
3. **The size.** Pull at the window, maximize it, and minimize it.
4. **No camera.** Select **Camera** in **Scene Objects**, and remove its component **CameraLens**. The window is black, and the panels still work:

   ![A black window with the Settings panel on the left](../images/65b-no-camera.png)

   In **Scene**, click on the current scene, and the picture is back.
5. **A broken shader.** Close the program, rename `outline.shader`, and start again. The log has an error, there is no outline, and everything else works. Give the file its name back.
6. **The game.** Open `duck.scene` in an editor, change `Speed` to 3, and start MyGame again.

---

## Limits of the Method

- **One picture for one window.** The engine draws the active scene through one camera. Two views next to each other, or a mirror with a camera of its own, are not possible yet.
- **You cannot switch the drawing off**, except with a scene that has no camera.
- **Nothing can come between.** `OnRender()` runs when the picture is finished. If you want to add a pass in the middle, you have to change `SceneRenderer`.
- **The first frame is late.** A program that does not call `GetSceneRenderer()` in `OnCreate()` compiles all shaders in its first frame.
- **Switches of the renderer are not in the scene.** Things like the outline or the color grading table still belong to the program.

---

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| The window is black | The scene has no active camera, or the camera has no `CameraLens` | Look for `"Camera"` in the scene file. It must be the ID of an entity with this component |
| The window is black, and the log has an error about `defaultlit.shader` | There is no material without this shader, so nothing is drawn | Repair the file |
| Everything is drawn twice, and the frame rate is low | The application still has a `SceneRenderer` and calls `Render()` | Use the one of the engine |
| A debug line from `OnRender()` is one frame late | The picture was finished before | Draw it in a system |
| Something from `OnRender()` is not behind the objects of the scene | The window has no depth values of the scene, they are in a texture of the renderer | Make it an entity |
| MyGame shows only a black window | The key `startScene` is missing or misspelled, or its file does not exist | Correct `MyGame.vizproject`. For a missing file, there is an error in the log |

---

## Milestone

**Chapter 65b Complete — The Engine Draws**

At this point, your engine has:

**A renderer that needs no setup**, created when it is needed for the first time.

**An owner for the picture.** Scene, camera, size, time and settings come together in one place.

**A game without code for drawing**: a scene file and one system.

---

## Exercises

1. **A program of your own.** Create a project next to MyGame, with a scene that you wrote yourself. Use nothing of the renderer in the C++ code. *Check:* count the lines of your program. Then list the things that you wanted and could not have without the renderer.
2. **Nothing to draw.** Give the engine a switch that leaves out the drawing of the scene, while the UI and the systems go on. *Check:* the times of the passes go down to 0. Switch it on again: the reflections must not show an old picture.

---

## What's Next

MyGame has one system, for all ducks that turn. That is the right tool for a thousand objects that do the same. But a door, a switch or an enemy has a story of its own: when it starts, what it waits for, and what happens at the end.

**Chapter 66: Behaviours** attaches game logic to a single entity.

> **Next:** [Chapter 66: Behaviours](66_Behaviours.md)

> **Previous:** [Chapter 65: Scene Runtime](65_SceneRuntime.md)

> **Index:** [Table of Contents](INDEX.md)
