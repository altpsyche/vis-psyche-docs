\newpage

# Chapter 26: Advanced Lifecycle

Implement event propagation with the `Handled` flag and integrate ImGui event handling for proper layer ordering. The camera also learns to leave the keyboard and the mouse to a panel that uses them.

---

## Introduction

In the previous chapter, we built an event system where GLFW callbacks create events that flow through the Engine to the Application. However, there's a problem:

**Current Issue:**
```cpp
void Engine::OnEvent(Event& e)
{
    // Routes ALL events to application, regardless of Handled flag
    if (m_App)
    {
        m_App->OnEvent(e);
    }
}
```

The `Handled` flag exists on events but nothing respects it. This means:
- A key typed into an ImGui field also reaches the application, so it can trigger a hotkey
- A click or a scroll on an ImGui panel also reaches the application as a mouse event
- No way to "consume" an event

The camera has the same problem in a different way: it does not wait for events, it polls `Input`. If you type in a field or scroll over a panel, the camera reacts too.

---

## Event Propagation

The `Handled` flag should stop event propagation once an event is consumed.

### Step 1: Check Handled Flag in Engine

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 	void Engine::OnEvent(Event& e)
 	{
-		// Route to application
-		if (m_App)
+		// Give ImGui first chance to handle events
+		m_UIManager->OnEvent(e);
+
+		// Only forward to application if not consumed
+		if (!e.Handled && m_App)
 		{
 			m_App->OnEvent(e);
```

`UIManager::OnEvent` does not exist yet; Step 2 adds it.

---

## Layer System

Events should flow through layers in order. ImGui (overlay) gets events first, then the application.

### Step 2: Add OnEvent to UIManager

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 namespace VizEngine
 {
+	// Forward declaration for event handling
+	class Event;
+
 	/**
 	 * Manages ImGui integration with the engine.
...
 		UIManager(const UIManager&) = delete;
 		UIManager& operator=(const UIManager&) = delete;
+
+		// Event handling - marks events as Handled if ImGui wants them
+		void OnEvent(Event& e);

 		// Frame lifecycle
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 #include "UIManager.h"
+#include "VizEngine/Events/Event.h"

 #include <cstdarg>
...
 	{
 		Shutdown();
+	}
+
+	void UIManager::OnEvent(Event& e)
+	{
+		ImGuiIO& io = ImGui::GetIO();
+
+		// If ImGui wants keyboard, consume keyboard events
+		if (io.WantCaptureKeyboard && e.IsInCategory(EventCategoryKeyboard))
+		{
+			e.Handled = true;
+		}
+
+		// If ImGui wants mouse, consume mouse events
+		if (io.WantCaptureMouse && e.IsInCategory(EventCategoryMouse))
+		{
+			e.Handled = true;
+		}
 	}
```

> [!NOTE]
> ImGui's `io.WantCaptureKeyboard` is true while a widget is active, for example while you type in a field. `io.WantCaptureMouse` is true while the cursor is over an ImGui window, or while you drag something that you grabbed there.

---

## Polled Input

`Handled` only stops **events**. The camera controller does not use events: it polls `Input::IsKeyHeld()` and `Input::GetScrollDelta()`, and those read the keyboard and the mouse directly. So W still moves the camera while you type in a field, and the scroll wheel still zooms while the cursor is over a panel.

Code that polls has to ask ImGui itself.

### Step 3: Let the Camera Ask First

The Sandbox cannot read the two flags, because only the engine can call ImGui (**Chapter 23**). So `UIManager` passes them on.

**Update `VizEngine/src/VizEngine/GUI/UIManager.h`:**

```diff
 		// Event handling - marks events as Handled if ImGui wants them
 		void OnEvent(Event& e);
+
+		// For code that polls Input: true while ImGui uses the keyboard or the mouse
+		bool WantsKeyboard() const;
+		bool WantsMouse() const;

 		// Frame lifecycle
```

**Update `VizEngine/src/VizEngine/GUI/UIManager.cpp`:**

```diff
 		// If ImGui wants mouse, consume mouse events
 		if (io.WantCaptureMouse && e.IsInCategory(EventCategoryMouse))
 		{
 			e.Handled = true;
 		}
+	}
+
+	bool UIManager::WantsKeyboard() const
+	{
+		return ImGui::GetIO().WantCaptureKeyboard;
+	}
+
+	bool UIManager::WantsMouse() const
+	{
+		return ImGui::GetIO().WantCaptureMouse;
 	}
```

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
 		// Camera Controller
 		// =========================================================================
+		// Input is polled, so ask whether ImGui uses it (Chapter 26)
+		auto& uiManager = VizEngine::Engine::Get().GetUIManager();
+
 		float speed = m_MoveSpeed * deltaTime;
 		if (VizEngine::Input::IsKeyHeld(VizEngine::KeyCode::LeftShift))
 			speed *= m_SprintMultiplier;
+		if (uiManager.WantsKeyboard())
+			speed = 0.0f;  // The keys belong to a panel

 		// WASD movement
...
 		// Mouse look (hold right mouse button)
-		if (VizEngine::Input::IsMouseButtonHeld(VizEngine::MouseCode::Right))
+		if (!uiManager.WantsMouse() && VizEngine::Input::IsMouseButtonHeld(VizEngine::MouseCode::Right))
 		{
 			glm::vec2 delta = VizEngine::Input::GetMouseDelta();
...
 		// Scroll zoom
-		float scroll = VizEngine::Input::GetScrollDelta();
+		float scroll = uiManager.WantsMouse() ? 0.0f : VizEngine::Input::GetScrollDelta();
 		if (scroll != 0.0f)
 		{
```

With a speed of 0, the six movement lines can stay as they are.

**The flags are up to date**, because the engine calls `UIManager::BeginFrame()` before `OnUpdate()`. ImGui sets them there.

**A look that began outside a panel goes on over a panel.** ImGui remembers where the button was pressed. If that was over the scene, `WantCaptureMouse` stays false until you release the button, so the camera does not stop when the cursor crosses a panel.

---

## Event Flow

After these changes, events flow through layers in order:

```
GLFW Callback
     ↓
GLFWManager (creates Event)
     ↓
Engine::OnEvent
     ↓
UIManager::OnEvent ← sets Handled if ImGui wants it
     ↓
if (!e.Handled):
     ↓
Application::OnEvent
```

---

## When to Mark Handled

| Scenario | Action |
|----------|--------|
| Typing in ImGui text field | Mark keyboard events Handled |
| Clicking ImGui button | Mark mouse events Handled |
| Window resize | Don't mark Handled (camera needs it) |
| ESC to close | Nothing to mark: `GLFWManager::ProcessInput()` polls this key |

Your event handlers return `bool`:
- Return `true` = event consumed; `Dispatch` sets `Handled`
- Return `false` = event not consumed; `Handled` keeps its value

`Handled` does not stop the code inside one `OnEvent` function: the `Dispatch` calls after it still run. Only code that checks the flag, such as `Engine::OnEvent`, respects it.

```cpp
dispatcher.Dispatch<KeyPressedEvent>(
    [](KeyPressedEvent& event) {
        if (event.GetKeyCode() == KeyCode::Space)
        {
            // Handle the space bar...
            return true;  // Consumed
        }
        return false;  // Let others handle it
    }
);
```

---

## Best Practices

### 1. Check Handled Before Processing

```cpp
void OnEvent(Event& e) override
{
    if (e.Handled) return;  // Early exit if already consumed

    EventDispatcher dispatcher(e);
    // ... dispatch handlers ...
}
```

### 2. Use Categories for Filtering

```cpp
// Handle all mouse events at once
if (e.IsInCategory(EventCategoryMouse))
{
    // Process mouse event
}
```

### 3. Window Events Should Propagate

Window events like resize typically shouldn't be consumed—multiple systems may need them:

```cpp
dispatcher.Dispatch<WindowResizeEvent>(
    [this](WindowResizeEvent& event) {
        if (event.GetHeight() > 0)
            m_Camera.SetAspectRatio(event.GetWidth() / (float)event.GetHeight());
        return false;  // Don't consume - others may need it
    }
);
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Hotkey fires while typing | ImGui not consuming events | Add `UIManager::OnEvent()` |
| Camera moves while typing, or zooms while scrolling over a panel | The controller polls `Input`, and `Handled` only affects events | Ask `WantsKeyboard()` and `WantsMouse()` first |
| Resize handler not called | Event incorrectly consumed | Return `false` from handlers |

---

## Engine Stats Panel

Let's tie Part VIII together with an **Engine Stats Panel** that uses most of what we've built:

| Feature | Part VIII Concept |
|---------|-------------------|
| FPS / Delta Time | `Engine::GetDeltaTime()` from Chapter 23 |
| Frame Counter | Game loop from Chapter 23 |
| Window Dimensions | Resize events from Chapter 25-26 |
| F1 Toggle | Event-driven hotkey from Chapter 25 |

### Step 1: Add Member Variables

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <algorithm>
+#include <cstdint>
 #include <memory>
 #include <string>
...
 	int m_NextObjectID = 1;  // Numbers new objects, so every name in the list stays unique

+	// Engine stats
+	bool m_ShowEngineStats = true;
+	uint64_t m_FrameCount = 0;
+	float m_FpsUpdateTimer = 0.0f;
+	int m_FpsFrameCount = 0;
+	float m_CurrentFPS = 0.0f;
+	int m_WindowWidth = 800;
+	int m_WindowHeight = 800;
+
 	// Camera controller settings
 	float m_MoveSpeed = 5.0f;
```

### Step 2: Update OnUpdate()

The time of a single frame changes a lot, so we count the frames of half a second and divide them by that time:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	void OnUpdate(float deltaTime) override
 	{
+		// =========================================================================
+		// Engine Stats
+		// =========================================================================
+		m_FrameCount++;
+		m_FpsFrameCount++;
+		m_FpsUpdateTimer += deltaTime;
+		if (m_FpsUpdateTimer >= 0.5f)  // Average of 0.5 seconds
+		{
+			m_CurrentFPS = m_FpsFrameCount / m_FpsUpdateTimer;
+			m_FpsFrameCount = 0;
+			m_FpsUpdateTimer = 0.0f;
+		}
+
 		// =========================================================================
 		// Camera Controller
```

### Step 3: Update OnEvent()

Track window dimensions and add F1 toggle:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		VizEngine::EventDispatcher dispatcher(e);

-		// Handle window resize
+		// Handle window resize - update camera and track dimensions
 		dispatcher.Dispatch<VizEngine::WindowResizeEvent>(
 			[this](VizEngine::WindowResizeEvent& event) {
-				if (event.GetWidth() > 0 && event.GetHeight() > 0)
+				m_WindowWidth = event.GetWidth();
+				m_WindowHeight = event.GetHeight();
+
+				if (m_WindowWidth > 0 && m_WindowHeight > 0)
 				{
-					float aspect = static_cast<float>(event.GetWidth())
-					             / static_cast<float>(event.GetHeight());
+					float aspect = static_cast<float>(m_WindowWidth)
+					             / static_cast<float>(m_WindowHeight);
 					m_Camera.SetAspectRatio(aspect);
 				}
...
 		);

-		// Example: handle F1
+		// F1 toggles Engine Stats panel
 		dispatcher.Dispatch<VizEngine::KeyPressedEvent>(
-			[](VizEngine::KeyPressedEvent& event) {
+			[this](VizEngine::KeyPressedEvent& event) {
 				if (event.GetKeyCode() == VizEngine::KeyCode::F1 && !event.IsRepeat())
 				{
-					VP_INFO("F1 pressed");
+					m_ShowEngineStats = !m_ShowEngineStats;
+					VP_INFO("Engine Stats: {}", m_ShowEngineStats ? "ON" : "OFF");
 					return true;  // Consumed
 				}
```

### Step 4: Add Engine Stats Panel

Add a new ImGui panel in `OnImGuiRender()`:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		auto& engine = VizEngine::Engine::Get();
 		auto& uiManager = engine.GetUIManager();
+
+		// =========================================================================
+		// Engine Stats Panel (toggle with F1)
+		// =========================================================================
+		if (m_ShowEngineStats)
+		{
+			uiManager.StartWindow("Engine Stats");
+
+			uiManager.Text("FPS: %.1f", m_CurrentFPS);
+			uiManager.Text("Delta: %.2f ms", engine.GetDeltaTime() * 1000.0f);
+			uiManager.Text("Frame: %llu", static_cast<unsigned long long>(m_FrameCount));
+			uiManager.Separator();
+			uiManager.Text("Window: %d x %d", m_WindowWidth, m_WindowHeight);
+			uiManager.Separator();
+			uiManager.Text("Press F1 to toggle");
+
+			uiManager.EndWindow();
+		}

 		// =========================================================================
```

### Step 5: Build and Run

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

Test the event flow:

1. Press **F1**. The Engine Stats panel hides and shows.
2. Resize the window. The panel shows the new size, and the objects keep their proportions.
3. Double-click one of the **Camera Pos** numbers in Scene Controls to type a value. Press **F1** while the field is active: the panel stays, because ImGui consumed the key event.
4. Press **Enter** to leave the field, then press **F1** again. The panel toggles again.
5. Scroll with the cursor over a panel. The camera does not zoom. Move the cursor over the scene and scroll: now it does.
6. Open a **Camera Pos** number for typing again and hold **W**. The camera stays where it is. Press **Enter**, then hold **W**: it moves.
7. Hold the right mouse button over the scene and drag across a panel. The camera keeps turning.

| Nothing is active | Typing in **Camera Pos** |
|---|---|
| ![Sandbox with the panels Engine Stats and Scene Controls. The last line of Engine Stats reads WantCaptureKeyboard: false](../images/26-field-idle.png) | ![The same view with the first Camera Pos number selected for typing. The line now reads WantCaptureKeyboard: true](../images/26-field-typing.png) |

The pictures show why step 3 works. On the left, no field is active, the flag is false, and **F1** reaches the Sandbox. On the right, the first **Camera Pos** number is open for typing. The flag is true, so `UIManager::OnEvent()` marks the key event as `Handled`.

The last line of the panel is a temporary change. To see it in your program, print the flag in the Engine Stats panel:

```cpp
uiManager.Text("WantCaptureKeyboard: %s", uiManager.WantsKeyboard() ? "true" : "false");
```

Remove the line again after the test.

### Result

The Engine Stats panel provides visual proof that Part VIII is working:

- **FPS/Delta**: Engine's game loop timing
- **Frame count**: Loop iterations
- **Window dimensions**: Real-time event updates on resize
- **F1 toggle**: Event-driven input without polling

The pictures above are taken a moment after the start with a fixed time step, so the frame number is small and the frame rate is exactly 60.

---

## Milestone

**Part VIII Complete**

You have:
- Event flow with proper layer ordering
- ImGui event consumption
- A camera that ignores input meant for a panel
- Handled flag that stops propagation
- Engine Stats panel with an event-driven hotkey

---

## What's Next

Part VIII: Application Lifecycle is complete! The engine now has:
- Engine singleton with game loop
- Application lifecycle methods
- Event system with propagation

In **Part IX**, we'll explore advanced OpenGL techniques like framebuffers and shadow mapping.

> **Next:** [Chapter 27: Framebuffers](27_Framebuffers.md)

> **Previous:** [Chapter 25: Event System](25_EventSystem.md)

