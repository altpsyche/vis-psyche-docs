\newpage

# Chapter 25: Event System

Implement an event-driven architecture to handle window and input events through callbacks.

---

## Introduction

So far, we've used polling for input—checking button states every frame via `Input::IsKeyHeld()`. This works well for continuous actions like camera movement but has limitations:

**Problems with polling only:**
- Window resize doesn't update camera aspect ratio (objects stretch!)
- A key pressed and released within the same frame is missed
- Tightly couples input handling to the game loop

**Solution:** An event system that notifies the application when something happens.

### Polling vs Events

| Aspect | Polling | Events |
|--------|---------|--------|
| **Approach** | Check state every frame | React when something happens |
| **Best for** | Continuous input (WASD movement) | Discrete actions (resize, key press) |
| **Short key presses** | Can be missed | Never missed |
| **Example** | Camera controller | Window resize handling |

We'll keep both—polling for real-time input, events for system notifications.

Events do not arrive between frames. GLFW collects them and delivers them once per frame. The gain is that every change is reported, even if it lasted less than a frame.

---

## Architecture Overview

```
GLFW Callback → GLFWManager → Create Event → Engine → Application::OnEvent()
                                                          ↓
                                              EventDispatcher → Handler Lambda
```

**Event flow:**
1. `glfwPollEvents()` runs once per frame. Inside it, GLFW calls a callback for each thing that happened since the last frame (resize, key press, etc.)
2. GLFWManager creates an Event object
3. Event is passed to Engine
4. Engine calls `app->OnEvent(event)`
5. Application uses EventDispatcher to handle specific event types

---

## Step 1: Create Event Base Class

Create the events directory and base class.

**Create `VizEngine/src/VizEngine/Events/Event.h`:**

```cpp
// VizEngine/src/VizEngine/Events/Event.h

#pragma once

#include <string>
#include <sstream>
#include <functional>
#include "VizEngine/Core.h"

namespace VizEngine
{
    // Event types
    enum class EventType
    {
        None = 0,
        WindowClose, WindowResize, WindowFocus, WindowLostFocus,
        KeyPressed, KeyReleased, KeyTyped,
        MouseButtonPressed, MouseButtonReleased, MouseMoved, MouseScrolled
    };

    // Event categories (bit flags for filtering)
    enum EventCategory
    {
        None = 0,
        EventCategoryApplication = (1 << 0),
        EventCategoryInput       = (1 << 1),
        EventCategoryKeyboard    = (1 << 2),
        EventCategoryMouse       = (1 << 3),
        EventCategoryMouseButton = (1 << 4)
    };

    // Abstract base class for all events
    class VizEngine_API Event
    {
    public:
        virtual ~Event() = default;

        virtual EventType GetEventType() const = 0;
        virtual const char* GetName() const = 0;
        virtual int GetCategoryFlags() const = 0;
        virtual std::string ToString() const { return GetName(); }

        bool IsInCategory(EventCategory category) const
        {
            return GetCategoryFlags() & category;
        }

        bool Handled = false;
    };

    // Type-safe event dispatcher
    class EventDispatcher
    {
    public:
        EventDispatcher(Event& event) : m_Event(event) {}

        template<typename T, typename F>
        bool Dispatch(const F& func)
        {
            if (m_Event.GetEventType() == T::GetStaticType())
            {
                m_Event.Handled |= func(static_cast<T&>(m_Event));
                return true;
            }
            return false;
        }

    private:
        Event& m_Event;
    };

    using EventCallbackFn = std::function<void(Event&)>;
}

// Macros to reduce boilerplate in event classes
#define EVENT_CLASS_TYPE(type) \
    static EventType GetStaticType() { return EventType::type; } \
    virtual EventType GetEventType() const override { return GetStaticType(); } \
    virtual const char* GetName() const override { return #type; }

#define EVENT_CLASS_CATEGORY(category) \
    virtual int GetCategoryFlags() const override { return category; }
```

> [!NOTE]
> **EventDispatcher Magic**: The `Dispatch<T>()` method uses templates to call your handler only if the event matches type `T`. The check itself happens at runtime: `GetEventType()` is a virtual call, and its result is compared with `T::GetStaticType()`. The comparison costs almost nothing, and it makes the `static_cast` safe.

---

## Step 2: Create Application Events

Window-related events like resize and close.

**Create `VizEngine/src/VizEngine/Events/ApplicationEvent.h`:**

```cpp
// VizEngine/src/VizEngine/Events/ApplicationEvent.h

#pragma once

#include "Event.h"

namespace VizEngine
{
    class VizEngine_API WindowResizeEvent : public Event
    {
    public:
        WindowResizeEvent(int width, int height)
            : m_Width(width), m_Height(height) {}

        int GetWidth() const { return m_Width; }
        int GetHeight() const { return m_Height; }

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "WindowResizeEvent: " << m_Width << ", " << m_Height;
            return ss.str();
        }

        EVENT_CLASS_TYPE(WindowResize)
        EVENT_CLASS_CATEGORY(EventCategoryApplication)

    private:
        int m_Width, m_Height;
    };

    class VizEngine_API WindowCloseEvent : public Event
    {
    public:
        WindowCloseEvent() = default;

        EVENT_CLASS_TYPE(WindowClose)
        EVENT_CLASS_CATEGORY(EventCategoryApplication)
    };

    class VizEngine_API WindowFocusEvent : public Event
    {
    public:
        WindowFocusEvent() = default;

        EVENT_CLASS_TYPE(WindowFocus)
        EVENT_CLASS_CATEGORY(EventCategoryApplication)
    };

    class VizEngine_API WindowLostFocusEvent : public Event
    {
    public:
        WindowLostFocusEvent() = default;

        EVENT_CLASS_TYPE(WindowLostFocus)
        EVENT_CLASS_CATEGORY(EventCategoryApplication)
    };
}
```

---

## Step 3: Create Key Events

Keyboard events for press, release, and typed characters.

**Create `VizEngine/src/VizEngine/Events/KeyEvent.h`:**

```cpp
// VizEngine/src/VizEngine/Events/KeyEvent.h

#pragma once

#include "Event.h"
#include "VizEngine/Core/Input.h"
#include <sstream>

namespace VizEngine
{
    class VizEngine_API KeyEvent : public Event
    {
    public:
        KeyCode GetKeyCode() const { return m_KeyCode; }

        EVENT_CLASS_CATEGORY(EventCategoryKeyboard | EventCategoryInput)

    protected:
        KeyEvent(KeyCode keycode) : m_KeyCode(keycode) {}
        KeyCode m_KeyCode;
    };

    class VizEngine_API KeyPressedEvent : public KeyEvent
    {
    public:
        KeyPressedEvent(KeyCode keycode, bool isRepeat = false)
            : KeyEvent(keycode), m_IsRepeat(isRepeat) {}

        bool IsRepeat() const { return m_IsRepeat; }

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "KeyPressedEvent: " << static_cast<int>(m_KeyCode)
               << (m_IsRepeat ? " (repeat)" : "");
            return ss.str();
        }

        EVENT_CLASS_TYPE(KeyPressed)

    private:
        bool m_IsRepeat;
    };

    class VizEngine_API KeyReleasedEvent : public KeyEvent
    {
    public:
        KeyReleasedEvent(KeyCode keycode) : KeyEvent(keycode) {}

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "KeyReleasedEvent: " << static_cast<int>(m_KeyCode);
            return ss.str();
        }

        EVENT_CLASS_TYPE(KeyReleased)
    };

    class VizEngine_API KeyTypedEvent : public Event
    {
    public:
        KeyTypedEvent(uint32_t codepoint) : m_Codepoint(codepoint) {}

        uint32_t GetCodepoint() const { return m_Codepoint; }

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "KeyTypedEvent: U+" << std::hex << std::uppercase << m_Codepoint;
            return ss.str();
        }

        EVENT_CLASS_TYPE(KeyTyped)
        EVENT_CLASS_CATEGORY(EventCategoryKeyboard | EventCategoryInput)

    private:
        uint32_t m_Codepoint;
    };
}
```

---

## Step 4: Create Mouse Events

Mouse movement, scroll, and button events.

**Create `VizEngine/src/VizEngine/Events/MouseEvent.h`:**

```cpp
// VizEngine/src/VizEngine/Events/MouseEvent.h

#pragma once

#include "Event.h"
#include "VizEngine/Core/Input.h"
#include <sstream>

namespace VizEngine
{
    class VizEngine_API MouseMovedEvent : public Event
    {
    public:
        MouseMovedEvent(float x, float y) : m_MouseX(x), m_MouseY(y) {}

        float GetX() const { return m_MouseX; }
        float GetY() const { return m_MouseY; }

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "MouseMovedEvent: " << m_MouseX << ", " << m_MouseY;
            return ss.str();
        }

        EVENT_CLASS_TYPE(MouseMoved)
        EVENT_CLASS_CATEGORY(EventCategoryMouse | EventCategoryInput)

    private:
        float m_MouseX, m_MouseY;
    };

    class VizEngine_API MouseScrolledEvent : public Event
    {
    public:
        MouseScrolledEvent(float xOffset, float yOffset)
            : m_XOffset(xOffset), m_YOffset(yOffset) {}

        float GetXOffset() const { return m_XOffset; }
        float GetYOffset() const { return m_YOffset; }

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "MouseScrolledEvent: " << m_XOffset << ", " << m_YOffset;
            return ss.str();
        }

        EVENT_CLASS_TYPE(MouseScrolled)
        EVENT_CLASS_CATEGORY(EventCategoryMouse | EventCategoryInput)

    private:
        float m_XOffset, m_YOffset;
    };

    class VizEngine_API MouseButtonEvent : public Event
    {
    public:
        MouseCode GetMouseButton() const { return m_Button; }

        EVENT_CLASS_CATEGORY(EventCategoryMouse | EventCategoryInput | EventCategoryMouseButton)

    protected:
        MouseButtonEvent(MouseCode button) : m_Button(button) {}
        MouseCode m_Button;
    };

    class VizEngine_API MouseButtonPressedEvent : public MouseButtonEvent
    {
    public:
        MouseButtonPressedEvent(MouseCode button) : MouseButtonEvent(button) {}

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "MouseButtonPressedEvent: " << static_cast<int>(m_Button);
            return ss.str();
        }

        EVENT_CLASS_TYPE(MouseButtonPressed)
    };

    class VizEngine_API MouseButtonReleasedEvent : public MouseButtonEvent
    {
    public:
        MouseButtonReleasedEvent(MouseCode button) : MouseButtonEvent(button) {}

        std::string ToString() const override
        {
            std::stringstream ss;
            ss << "MouseButtonReleasedEvent: " << static_cast<int>(m_Button);
            return ss.str();
        }

        EVENT_CLASS_TYPE(MouseButtonReleased)
    };
}
```

---

## Step 5: Update Application

Add `OnEvent()` to the application lifecycle.

**Update `VizEngine/src/VizEngine/Application.h`:**

```diff
 namespace VizEngine
 {
-	// Forward declaration
+	// Forward declarations
 	struct EngineConfig;
+	class Event;

 	/**
...
 		/**
+		 * Called when an event occurs (window resize, input, etc.).
+		 * Use EventDispatcher to handle specific event types.
+		 * @param e The event to handle
+		 */
+		virtual void OnEvent(Event& e) { (void)e; }
+
+		/**
 		 * Called once after the game loop ends.
 		 * Use for cleanup (though RAII handles most cases).
```

The forward declaration of `Event` is enough here, because the header only uses a reference to it.

> [!IMPORTANT]
> `OnEvent()` is called before `OnUpdate()` each frame for any pending events. The default implementation does nothing—override it to handle events in your application.

---

## Step 6: Update GLFWManager

Add event callback storage and update callbacks to fire events.

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff
 #include <GLFW/glfw3.h>
 #include "VizEngine/Core.h"
+#include "VizEngine/Events/Event.h"

 namespace VizEngine
...
         GLFWwindow* GetWindow() const;

+        void SetEventCallback(const EventCallbackFn& callback) { m_EventCallback = callback; }
+
+        int GetWidth() const { return m_Width; }
+        int GetHeight() const { return m_Height; }
+
     private:
         GLFWwindow* m_Window;
+        int m_Width, m_Height;
+        EventCallbackFn m_EventCallback;
+
         static void FramebufferSizeCallback(GLFWwindow* window, int width, int height);
         static void KeyCallback(GLFWwindow* window, int key, int scancode, int action, int mods);
+        static void MouseButtonCallback(GLFWwindow* window, int button, int action, int mods);
         static void ScrollCallback(GLFWwindow* window, double xoffset, double yoffset);
+        static void CursorPosCallback(GLFWwindow* window, double xpos, double ypos);
+        static void WindowCloseCallback(GLFWwindow* window);
+        static void WindowFocusCallback(GLFWwindow* window, int focused);
+        static void CharCallback(GLFWwindow* window, unsigned int codepoint);
         void Init(unsigned int width, unsigned int height, const std::string& title);
         void Shutdown();
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff
 #include "VizEngine/Log.h"
 #include "VizEngine/Core/Input.h"
+#include "VizEngine/Events/ApplicationEvent.h"
+#include "VizEngine/Events/KeyEvent.h"
+#include "VizEngine/Events/MouseEvent.h"

 #include <stdexcept>
...
 {
     GLFWManager::GLFWManager(unsigned int width, unsigned int height, const std::string& title)
-        : m_Window(nullptr)
+        : m_Window(nullptr), m_Width(0), m_Height(0)
     {
         Init(width, height, title);
...
         VP_CORE_INFO("Window created: {}x{} - '{}'", width, height, title);

+        m_Width = static_cast<int>(width);
+        m_Height = static_cast<int>(height);
+
         // Make context current
         glfwMakeContextCurrent(m_Window);
+
+        // Store this pointer for callbacks
+        glfwSetWindowUserPointer(m_Window, this);

         // Set callbacks
         glfwSetFramebufferSizeCallback(m_Window, FramebufferSizeCallback);
         glfwSetKeyCallback(m_Window, KeyCallback);
+        glfwSetCharCallback(m_Window, CharCallback);
+        glfwSetMouseButtonCallback(m_Window, MouseButtonCallback);
         glfwSetScrollCallback(m_Window, ScrollCallback);
+        glfwSetCursorPosCallback(m_Window, CursorPosCallback);
+        glfwSetWindowCloseCallback(m_Window, WindowCloseCallback);
+        glfwSetWindowFocusCallback(m_Window, WindowFocusCallback);

         // Initialize Input system with the new window
...
     void GLFWManager::FramebufferSizeCallback(GLFWwindow* window, int width, int height)
     {
-        (void)window;
         glViewport(0, 0, width, height);
-        VP_CORE_TRACE("Framebuffer resized: {}x{}", width, height);
+
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (manager)
+        {
+            manager->m_Width = width;
+            manager->m_Height = height;
+
+            if (manager->m_EventCallback)
+            {
+                WindowResizeEvent event(width, height);
+                manager->m_EventCallback(event);
+            }
+        }
     }

     void GLFWManager::KeyCallback(GLFWwindow* window, int key, int scancode, int action, int mods)
     {
-        (void)window;
         (void)scancode;
         (void)mods;

-        if (action == GLFW_PRESS)
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (!manager || !manager->m_EventCallback)
+            return;
+
+        switch (action)
         {
-            VP_CORE_TRACE("Key pressed: {}", key);
+            case GLFW_PRESS:
+            {
+                KeyPressedEvent event(static_cast<KeyCode>(key), false);
+                manager->m_EventCallback(event);
+                break;
+            }
+            case GLFW_RELEASE:
+            {
+                KeyReleasedEvent event(static_cast<KeyCode>(key));
+                manager->m_EventCallback(event);
+                break;
+            }
+            case GLFW_REPEAT:
+            {
+                KeyPressedEvent event(static_cast<KeyCode>(key), true);
+                manager->m_EventCallback(event);
+                break;
+            }
+        }
+    }
+
+    void GLFWManager::MouseButtonCallback(GLFWwindow* window, int button, int action, int mods)
+    {
+        (void)mods;
+
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (!manager || !manager->m_EventCallback)
+            return;
+
+        switch (action)
+        {
+            case GLFW_PRESS:
+            {
+                MouseButtonPressedEvent event(static_cast<MouseCode>(button));
+                manager->m_EventCallback(event);
+                break;
+            }
+            case GLFW_RELEASE:
+            {
+                MouseButtonReleasedEvent event(static_cast<MouseCode>(button));
+                manager->m_EventCallback(event);
+                break;
+            }
         }
     }
...
     void GLFWManager::ScrollCallback(GLFWwindow* window, double xoffset, double yoffset)
     {
+        // Forward to the Input system for polling (camera zoom)
         Input::ScrollCallback(window, xoffset, yoffset);
+
+        // Fire an event for event-driven handling
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (manager && manager->m_EventCallback)
+        {
+            MouseScrolledEvent event(static_cast<float>(xoffset), static_cast<float>(yoffset));
+            manager->m_EventCallback(event);
+        }
+    }
+
+    void GLFWManager::CursorPosCallback(GLFWwindow* window, double xpos, double ypos)
+    {
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (manager && manager->m_EventCallback)
+        {
+            MouseMovedEvent event(static_cast<float>(xpos), static_cast<float>(ypos));
+            manager->m_EventCallback(event);
+        }
+    }
+
+    void GLFWManager::WindowCloseCallback(GLFWwindow* window)
+    {
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (manager && manager->m_EventCallback)
+        {
+            WindowCloseEvent event;
+            manager->m_EventCallback(event);
+        }
+    }
+
+    void GLFWManager::WindowFocusCallback(GLFWwindow* window, int focused)
+    {
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (manager && manager->m_EventCallback)
+        {
+            if (focused)
+            {
+                WindowFocusEvent event;
+                manager->m_EventCallback(event);
+            }
+            else
+            {
+                WindowLostFocusEvent event;
+                manager->m_EventCallback(event);
+            }
+        }
+    }
+
+    void GLFWManager::CharCallback(GLFWwindow* window, unsigned int codepoint)
+    {
+        auto* manager = static_cast<GLFWManager*>(glfwGetWindowUserPointer(window));
+        if (manager && manager->m_EventCallback)
+        {
+            KeyTypedEvent event(codepoint);  // Pass uint32_t directly, no cast
+            manager->m_EventCallback(event);
+        }
     }
```

Two points about these callbacks:

- **The user pointer.** GLFW callbacks are plain functions, so they have no `this`. `glfwSetWindowUserPointer` stores the manager in the window, and each callback reads it back.
- **`ScrollCallback` does two jobs.** It still forwards to `Input::ScrollCallback`. Without that line, `Input::GetScrollDelta()` would always return 0 and the camera zoom would stop working.

---

## Step 7: Update Engine

Store the application pointer and wire events.

**Update `VizEngine/src/VizEngine/Engine.h`:**

```diff
 	class Renderer;
 	class UIManager;
+	class Event;

 	/**
...
 		float GetDeltaTime() const { return m_DeltaTime; }

+		/**
+		 * Handle an event from the window system.
+		 * Routes to the application's OnEvent handler.
+		 */
+		void OnEvent(Event& e);
+
 	private:
 		Engine() = default;
...
 		std::unique_ptr<UIManager> m_UIManager;

+		Application* m_App = nullptr;  // Stored for event routing
 		float m_DeltaTime = 0.0f;
 		bool m_Running = false;
```

**Update `VizEngine/src/VizEngine/Engine.cpp`:**

```diff
 #include "Application.h"
 #include "Log.h"
+#include "Events/Event.h"

 #include "OpenGL/GLFWManager.h"
...
 			return;
 		}
+
+		m_App = app.get();  // Store raw pointer for event routing

 		if (!Init(config))
 		{
 			VP_CORE_ERROR("Engine initialization failed!");
+			m_App = nullptr;
 			Shutdown();  // Frees what Init() created before it failed
 			return;
 		}
...
 		// Destroy the application while the OpenGL context still exists: its shaders, textures and
 		// buffers call glDelete* in their destructors
+		m_App = nullptr;
 		app.reset();
...
 		glEnable(GL_DEPTH_TEST);

+		// Wire event callback
+		m_Window->SetEventCallback([this](Event& e) {
+			OnEvent(e);
+		});
+
 		// Create subsystems
 		m_UIManager = std::make_unique<UIManager>(m_Window->GetWindow());
...
 		VP_CORE_INFO("Engine initialized successfully");
 		return true;
+	}
+
+	void Engine::OnEvent(Event& e)
+	{
+		// Route to application
+		if (m_App)
+		{
+			m_App->OnEvent(e);
+		}
 	}
```

`m_App` does not own the application. `Run()` owns it through the `unique_ptr`, so `m_App` is cleared just before the application is destroyed.

---

## Step 8: Update VizEngine.h and CMakeLists.txt

Applications need the event classes, so add them to the public header.

**Update `VizEngine/src/VizEngine.h`:**

```diff
 #include "VizEngine/Core/Material.h"

+// Events (for event-driven applications)
+#include "VizEngine/Events/Event.h"
+#include "VizEngine/Events/ApplicationEvent.h"
+#include "VizEngine/Events/KeyEvent.h"
+#include "VizEngine/Events/MouseEvent.h"
+
 // Entry point (must be last)
 #include "VizEngine/EntryPoint.h"
```

The events are header-only, so there are no new sources.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Input.h
     src/VizEngine/Engine.h
+    # Events headers
+    src/VizEngine/Events/Event.h
+    src/VizEngine/Events/ApplicationEvent.h
+    src/VizEngine/Events/KeyEvent.h
+    src/VizEngine/Events/MouseEvent.h
     # GUI headers
     src/VizEngine/GUI/UIManager.h
```

---

## Step 9: Update Sandbox

Handle window resize to fix camera aspect ratio.

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 	}

+	void OnEvent(VizEngine::Event& e) override
+	{
+		VizEngine::EventDispatcher dispatcher(e);
+
+		// Handle window resize
+		dispatcher.Dispatch<VizEngine::WindowResizeEvent>(
+			[this](VizEngine::WindowResizeEvent& event) {
+				if (event.GetWidth() > 0 && event.GetHeight() > 0)
+				{
+					float aspect = static_cast<float>(event.GetWidth())
+					             / static_cast<float>(event.GetHeight());
+					m_Camera.SetAspectRatio(aspect);
+				}
+				return false;  // Don't consume, allow propagation
+			}
+		);
+
+		// Example: handle F1
+		dispatcher.Dispatch<VizEngine::KeyPressedEvent>(
+			[](VizEngine::KeyPressedEvent& event) {
+				if (event.GetKeyCode() == VizEngine::KeyCode::F1 && !event.IsRepeat())
+				{
+					VP_INFO("F1 pressed");
+					return true;  // Consumed
+				}
+				return false;
+			}
+		);
+	}
+
 	void OnDestroy() override
 	{
```

The size check matters: a minimized window reports a size of 0 x 0, and a division by a height of 0 would break the projection matrix.

---

## Step 10: Build and Run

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

Resize the window. The objects keep their proportions now; before this chapter they stretched.

| Before (Chapter 24) | After |
|---|---|
| ![Duck, cube and pyramid in a wide window: all of them are stretched to the sides](../images/25-stretched.png) | ![The same view with the correct aspect ratio: the duck is round and the cube is a cube again](../images/25-resized.png) |

Both windows have a size of 960 x 720. On the left, the camera still uses the aspect ratio 1:1 from its constructor, so everything is too wide. On the right, `OnEvent()` received a `WindowResizeEvent` and gave the camera the new aspect ratio.

Press **F1** and look for `F1 pressed` in the console. The scroll wheel must still zoom.

To see every event, add this line at the start of `OnEvent()` for a moment: `VP_TRACE("{}", e.ToString());`. Then press **W** and **F1**, click, scroll, and resize the window:

![Terminal with one log line per event: keys 87 and 290, F1 pressed, a mouse click, the scroll wheel and a new window size](../images/25-log.png)

The numbers are the key codes: 87 is **W**, and 290 is **F1**. Between the two events of **F1** is the message from our handler. Remove the line again, because every mouse movement also writes one.

---

## Lifecycle Order

Events are processed during input handling, before game logic:

```
Frame Start
├── glfwPollEvents()         ← GLFW callbacks fire here
│   └── Event callbacks      ← Your OnEvent() called
├── Input::Update()
├── OnUpdate(deltaTime)
├── OnRender()
├── OnImGuiRender()
└── SwapBuffers
Frame End
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Events not firing | Callback not set | Verify `SetEventCallback()` in Engine::Init |
| Camera still stretches | OnEvent not overridden | Add `OnEvent` override to Sandbox |
| Scroll zoom stopped working | `ScrollCallback` only fires the event | Keep the call to `Input::ScrollCallback` |
| Crash in callback | Null manager pointer | Check `glfwSetWindowUserPointer` call |
| Handler not called | Wrong event type | Verify `Dispatch<CorrectType>()` |

---

## Milestone

**Event System Complete**

You have:
- Event base class with polymorphic dispatch
- Application, Key, and Mouse event types
- EventDispatcher for type-safe handling
- GLFWManager firing events from callbacks
- Engine routing events to Application
- Window resize properly updating camera

---

## Summary

| Component | Purpose |
|-----------|---------|
| `Event.h` | Base class, EventDispatcher, macros |
| `ApplicationEvent.h` | WindowResize, WindowClose, Focus events |
| `KeyEvent.h` | KeyPressed, KeyReleased, KeyTyped |
| `MouseEvent.h` | MouseMoved, MouseScrolled, MouseButton events |
| `Application::OnEvent()` | Application-level event handler |
| `Engine::OnEvent()` | Routes events to application |

---

## What's Next

In **Chapter 26**, we'll let ImGui consume the events that belong to its panels, and use an event to toggle a debug panel.

> **Next:** [Chapter 26: Advanced Lifecycle](26_AdvancedLifecycle.md)

> **Previous:** [Chapter 24: Sandbox Migration](24_SandboxMigration.md)
