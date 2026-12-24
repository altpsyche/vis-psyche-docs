\newpage

# Chapter 21: Input System

Create an `Input` class with keyboard and mouse polling using typed enums for key codes.

> [!NOTE]
> **Replacing raw GLFW**: Chapter 14's camera controller used `glfwGetKey` and `glfwGetCursorPos` directly. This works, but it ties application logic to a windowing API. This chapter builds an `Input` abstraction. The last step updates the camera controller in `Application.cpp` to use `Input::IsKeyHeld` and `Input::GetMouseDelta` instead.

---

## Design

| Feature | Purpose |
|---------|---------|
| `KeyCode` enum | Type-safe key identifiers |
| `MouseCode` enum | Type-safe mouse button identifiers |
| Edge detection | `IsKeyPressed` vs `IsKeyHeld` |
| Static API | No instance needed |

---

## Step 1: Create Input.h

**Create `VizEngine/src/VizEngine/Core/Input.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Input.h

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"

struct GLFWwindow;

namespace VizEngine
{
    // Key codes - abstraction over GLFW key codes
    enum class KeyCode : int
    {
        // Printable keys
        Space = 32,
        Apostrophe = 39,
        Comma = 44,
        Minus = 45,
        Period = 46,
        Slash = 47,

        D0 = 48, D1, D2, D3, D4, D5, D6, D7, D8, D9,

        Semicolon = 59,
        Equal = 61,

        A = 65, B, C, D, E, F, G, H, I, J, K, L, M,
        N, O, P, Q, R, S, T, U, V, W, X, Y, Z,

        LeftBracket = 91,
        Backslash = 92,
        RightBracket = 93,
        GraveAccent = 96,

        // Function keys
        Escape = 256,
        Enter = 257,
        Tab = 258,
        Backspace = 259,
        Insert = 260,
        Delete = 261,
        Right = 262,
        Left = 263,
        Down = 264,
        Up = 265,
        PageUp = 266,
        PageDown = 267,
        Home = 268,
        End = 269,
        CapsLock = 280,
        ScrollLock = 281,
        NumLock = 282,
        PrintScreen = 283,
        Pause = 284,

        F1 = 290, F2, F3, F4, F5, F6, F7, F8, F9, F10, F11, F12,

        // Keypad
        KP0 = 320, KP1, KP2, KP3, KP4, KP5, KP6, KP7, KP8, KP9,
        KPDecimal = 330,
        KPDivide = 331,
        KPMultiply = 332,
        KPSubtract = 333,
        KPAdd = 334,
        KPEnter = 335,
        KPEqual = 336,

        // Modifiers
        LeftShift = 340,
        LeftControl = 341,
        LeftAlt = 342,
        LeftSuper = 343,
        RightShift = 344,
        RightControl = 345,
        RightAlt = 346,
        RightSuper = 347,
        Menu = 348
    };

    enum class MouseCode : int
    {
        Button0 = 0,  // Left
        Button1 = 1,  // Right
        Button2 = 2,  // Middle
        Button3 = 3,
        Button4 = 4,
        Button5 = 5,
        Button6 = 6,
        Button7 = 7,

        Left = Button0,
        Right = Button1,
        Middle = Button2
    };

    class VizEngine_API Input
    {
    public:
        static void Init(GLFWwindow* window);
        static void Update();    // Call once per frame, after polling events
        static void EndFrame();  // Call at the end of the frame, resets scroll delta

        // Keyboard
        static bool IsKeyPressed(KeyCode key);   // Just pressed this frame
        static bool IsKeyHeld(KeyCode key);      // Currently held
        static bool IsKeyReleased(KeyCode key);  // Just released this frame

        // Mouse buttons
        static bool IsMouseButtonPressed(MouseCode button);
        static bool IsMouseButtonHeld(MouseCode button);
        static bool IsMouseButtonReleased(MouseCode button);

        // Mouse position
        static glm::vec2 GetMousePosition();
        static glm::vec2 GetMouseDelta();

        // Scroll
        static float GetScrollDelta();

        // GLFW callback (called by GLFWManager)
        static void ScrollCallback(GLFWwindow* window, double xoffset, double yoffset);

    private:
        static GLFWwindow* s_Window;
        static bool s_CurrentKeys[512];
        static bool s_PreviousKeys[512];
        static bool s_CurrentMouseButtons[8];
        static bool s_PreviousMouseButtons[8];
        static glm::vec2 s_MousePosition;
        static glm::vec2 s_LastMousePosition;
        static float s_ScrollDelta;
        static bool s_FirstMouse;
    };

}  // namespace VizEngine
```

> [!IMPORTANT]
> Use `KeyCode::W` and `IsKeyHeld()`, not raw GLFW constants. This provides type safety and intellisense support.

---

## Step 2: Create Input.cpp

**Create `VizEngine/src/VizEngine/Core/Input.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Input.cpp

#include "Input.h"
#include <GLFW/glfw3.h>
#include <cstring>

namespace VizEngine
{
    // Array size constants
    static constexpr int MAX_KEYS = 512;
    static constexpr int MAX_MOUSE_BUTTONS = 8;

    // Static member definitions
    GLFWwindow* Input::s_Window = nullptr;
    bool Input::s_CurrentKeys[MAX_KEYS] = { false };
    bool Input::s_PreviousKeys[MAX_KEYS] = { false };
    bool Input::s_CurrentMouseButtons[MAX_MOUSE_BUTTONS] = { false };
    bool Input::s_PreviousMouseButtons[MAX_MOUSE_BUTTONS] = { false };
    glm::vec2 Input::s_MousePosition = glm::vec2(0.0f);
    glm::vec2 Input::s_LastMousePosition = glm::vec2(0.0f);
    float Input::s_ScrollDelta = 0.0f;
    bool Input::s_FirstMouse = true;

    void Input::Init(GLFWwindow* window)
    {
        s_Window = window;
        
        // Note: Scroll callback is registered by GLFWManager
        // GLFWManager.cpp calls Input::ScrollCallback to update s_ScrollDelta
        
        // Initialize mouse position
        double x, y;
        glfwGetCursorPos(window, &x, &y);
        s_MousePosition = glm::vec2(static_cast<float>(x), static_cast<float>(y));
        s_LastMousePosition = s_MousePosition;
    }

    void Input::Update()
    {
        // Copy current state to previous state
        std::memcpy(s_PreviousKeys, s_CurrentKeys, sizeof(s_CurrentKeys));
        std::memcpy(s_PreviousMouseButtons, s_CurrentMouseButtons, sizeof(s_CurrentMouseButtons));
        
        // Update current key states. GLFW has no keys below GLFW_KEY_SPACE or above GLFW_KEY_LAST
        for (int key = GLFW_KEY_SPACE; key <= GLFW_KEY_LAST; key++)
        {
            s_CurrentKeys[key] = (glfwGetKey(s_Window, key) == GLFW_PRESS);
        }
        
        // Update current mouse button states
        for (int button = 0; button < MAX_MOUSE_BUTTONS; button++)
        {
            s_CurrentMouseButtons[button] = (glfwGetMouseButton(s_Window, button) == GLFW_PRESS);
        }
        
        // Update mouse position
        s_LastMousePosition = s_MousePosition;
        double x, y;
        glfwGetCursorPos(s_Window, &x, &y);
        s_MousePosition = glm::vec2(static_cast<float>(x), static_cast<float>(y));
        
        // Handle first mouse movement (avoid large delta on first frame)
        if (s_FirstMouse)
        {
            s_LastMousePosition = s_MousePosition;
            s_FirstMouse = false;
        }
    }

    void Input::EndFrame()
    {
        // Reset scroll delta after frame processing
        // Called at the end of the frame, when the scroll data has been used
        s_ScrollDelta = 0.0f;
    }

    bool Input::IsKeyPressed(KeyCode key)
    {
        int k = static_cast<int>(key);
        if (k < 0 || k >= MAX_KEYS) return false;
        return s_CurrentKeys[k] && !s_PreviousKeys[k];
    }

    bool Input::IsKeyHeld(KeyCode key)
    {
        int k = static_cast<int>(key);
        if (k < 0 || k >= MAX_KEYS) return false;
        return s_CurrentKeys[k];
    }

    bool Input::IsKeyReleased(KeyCode key)
    {
        int k = static_cast<int>(key);
        if (k < 0 || k >= MAX_KEYS) return false;
        return !s_CurrentKeys[k] && s_PreviousKeys[k];
    }

    bool Input::IsMouseButtonPressed(MouseCode button)
    {
        int b = static_cast<int>(button);
        if (b < 0 || b >= MAX_MOUSE_BUTTONS) return false;
        return s_CurrentMouseButtons[b] && !s_PreviousMouseButtons[b];
    }

    bool Input::IsMouseButtonHeld(MouseCode button)
    {
        int b = static_cast<int>(button);
        if (b < 0 || b >= MAX_MOUSE_BUTTONS) return false;
        return s_CurrentMouseButtons[b];
    }

    bool Input::IsMouseButtonReleased(MouseCode button)
    {
        int b = static_cast<int>(button);
        if (b < 0 || b >= MAX_MOUSE_BUTTONS) return false;
        return !s_CurrentMouseButtons[b] && s_PreviousMouseButtons[b];
    }

    glm::vec2 Input::GetMousePosition()
    {
        return s_MousePosition;
    }

    glm::vec2 Input::GetMouseDelta()
    {
        return s_MousePosition - s_LastMousePosition;
    }

    float Input::GetScrollDelta()
    {
        return s_ScrollDelta;
    }

    void Input::ScrollCallback(GLFWwindow* window, double xoffset, double yoffset)
    {
        (void)window;
        (void)xoffset;
        s_ScrollDelta += static_cast<float>(yoffset);  // Accumulates during frame
    }

}  // namespace VizEngine
```

---

## Step 3: Update CMakeLists.txt

Add the new `Input.cpp` to the build system.

**Update `VizEngine/CMakeLists.txt`:**

```diff
     src/VizEngine/Core/Model.cpp
+    src/VizEngine/Core/Input.cpp
...
     src/VizEngine/Core/Material.h
+    src/VizEngine/Core/Input.h
```

---

## Step 4: Connect Input to GLFWManager

GLFW has functions to ask for keys, buttons, and the cursor, but it reports the scroll wheel only through a callback. `GLFWManager` owns the window callbacks, so it receives the scroll event and passes it to `Input`.

`ProcessInput()` already runs once per frame, right after `PollEvents()`. That is the correct place for `Input::Update()`.

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.h`:**

```diff
         static void KeyCallback(GLFWwindow* window, int key, int scancode, int action, int mods);
+        static void ScrollCallback(GLFWwindow* window, double xoffset, double yoffset);
```

**Update `VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp`:**

```diff
 #include "GLFWManager.h"
 #include "VizEngine/Log.h"
+#include "VizEngine/Core/Input.h"
...
         glfwSetKeyCallback(m_Window, KeyCallback);
+        glfwSetScrollCallback(m_Window, ScrollCallback);
...
     void GLFWManager::ProcessInput()
     {
-        // Basic input: Escape to close
-        if (glfwGetKey(m_Window, GLFW_KEY_ESCAPE) == GLFW_PRESS)
+        // Update input state first
+        Input::Update();
+
+        // Handle escape key to close window
+        if (Input::IsKeyPressed(KeyCode::Escape))
         {
...
             VP_CORE_TRACE("Key pressed: {}", key);
         }
     }
+
+    void GLFWManager::ScrollCallback(GLFWwindow* window, double xoffset, double yoffset)
+    {
+        Input::ScrollCallback(window, xoffset, yoffset);
+    }
```

> [!IMPORTANT]
> Call `Input::Update()` only here. A second call in the same frame copies the new state over the previous state, so `IsKeyPressed` is never true and `GetMouseDelta` is always zero.

---

## Step 5: Use Input in Application.cpp

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "OpenGL/Texture.h"
 #include "Core/Camera.h"
+#include "Core/Input.h"
 #include "Core/Light.h"
 #include "Core/Mesh.h"
...
         const int windowHeight = 720;
         GLFWManager window(windowWidth, windowHeight, "VizPsyche Engine");
+
+        // Start the input system (needs the window)
+        Input::Init(window.GetWindow());

         // Load OpenGL functions (after context is current)
...
         UIManager uiManager(window.GetWindow());

-        // Time and cursor position of the previous frame
+        // Time of the previous frame
         double prevTime = glfwGetTime();
-        double lastX, lastY;
-        glfwGetCursorPos(window.GetWindow(), &lastX, &lastY);

         // Main loop
...
             // WASD movement
-            GLFWwindow* handle = window.GetWindow();
             float speed = 5.0f * deltaTime;
-            if (glfwGetKey(handle, GLFW_KEY_W) == GLFW_PRESS) camera.MoveForward(speed);
-            if (glfwGetKey(handle, GLFW_KEY_S) == GLFW_PRESS) camera.MoveForward(-speed);
-            if (glfwGetKey(handle, GLFW_KEY_A) == GLFW_PRESS) camera.MoveRight(-speed);
-            if (glfwGetKey(handle, GLFW_KEY_D) == GLFW_PRESS) camera.MoveRight(speed);
+            if (Input::IsKeyHeld(KeyCode::W)) camera.MoveForward(speed);
+            if (Input::IsKeyHeld(KeyCode::S)) camera.MoveForward(-speed);
+            if (Input::IsKeyHeld(KeyCode::A)) camera.MoveRight(-speed);
+            if (Input::IsKeyHeld(KeyCode::D)) camera.MoveRight(speed);

             // Mouse look (hold right mouse button)
-            double mouseX, mouseY;
-            glfwGetCursorPos(handle, &mouseX, &mouseY);
-            float dx = static_cast<float>(mouseX - lastX);
-            float dy = static_cast<float>(mouseY - lastY);
-            lastX = mouseX;
-            lastY = mouseY;
-            if (glfwGetMouseButton(handle, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS)
+            if (Input::IsMouseButtonHeld(MouseCode::Right))
             {
-                float sensitivity = 0.003f;
-                float yaw = camera.GetYaw() - dx * sensitivity;
-                float pitch = camera.GetPitch() - dy * sensitivity;
+                glm::vec2 delta = Input::GetMouseDelta();
+                float yaw = camera.GetYaw() - delta.x * 0.003f;
+                float pitch = camera.GetPitch() - delta.y * 0.003f;
                 pitch = glm::clamp(pitch, -1.5f, 1.5f);  // Clamp in radians
                 camera.SetRotation(pitch, yaw);
...
             window.SwapBuffers();
+            Input::EndFrame();  // Reset scroll delta for the next frame
         }
```

The order in each frame is: `PollEvents()`, `ProcessInput()` (which calls `Input::Update()`), your code, `SwapBuffers()`, `Input::EndFrame()`.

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

The camera moves as before, and Escape still closes the window.

| Before | After one second of W |
|---|---|
| ![The cube, the duck and the pyramid, small and far away](../images/21-before-w.png) | ![The same objects from closer: the duck is twice as large](../images/21-after-w.png) |

The camera moves 5 units per second, so holding **W** for one second brings it 5 units closer. For these pictures no key was pressed: we put the camera at (0.2, 2.2, -13) and then called `camera.MoveForward(5.0f)`, which gives the same result.

Chapter 22 adds the scroll wheel and more keys.

---

## Edge Detection

| Method | When True |
|--------|-----------|
| `IsKeyPressed` | First frame key goes down |
| `IsKeyHeld` | Every frame while key is down |
| `IsKeyReleased` | First frame key goes up |

```
Frame 1: Key up      → Pressed:NO  Held:NO  Released:NO
Frame 2: Key down    → Pressed:YES Held:YES Released:NO
Frame 3: Key down    → Pressed:NO  Held:YES Released:NO
Frame 4: Key up      → Pressed:NO  Held:NO  Released:YES
Frame 5: Key up      → Pressed:NO  Held:NO  Released:NO
```

To see this in the log, add these lines for a moment in `Application.cpp`, after `window.ProcessInput();`:

```cpp
if (Input::IsKeyPressed(KeyCode::Space))  VP_CORE_INFO("Space: pressed");
if (Input::IsKeyHeld(KeyCode::Space))     VP_CORE_TRACE("Space: held");
if (Input::IsKeyReleased(KeyCode::Space)) VP_CORE_INFO("Space: released");
```

Run the Sandbox and tap the space bar once:

![Terminal with the log: Key pressed 32, then Space pressed once, Space held three times and Space released once](../images/21-log.png)

The key was down for three frames, so there are three `held` lines, but only one `pressed` and one `released`. Hold the key longer, and only the number of `held` lines grows. The line `Key pressed: 32` comes from the `KeyCallback` of Chapter 6, and 32 is the value of `KeyCode::Space`.

Remove the three lines again.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Keys don't work | `Update()` not called | Call `window.ProcessInput()` each frame |
| `IsKeyPressed` is never true | `Update()` called twice per frame | Call it only in `GLFWManager::ProcessInput()` |
| Scroll delta is always 0 | Callback not set, or `EndFrame()` too early | Set it in `GLFWManager::Init()`, call `EndFrame()` after `SwapBuffers()` |
| Double input | `IsKeyPressed` vs `IsKeyHeld` | Use `IsKeyHeld` for movement |
| Mouse jumps | First frame delta | `s_FirstMouse` flag handles this |

---

## Milestone

**Input System Complete**

You have:
- `KeyCode` and `MouseCode` enums
- `IsKeyPressed` / `IsKeyHeld` / `IsKeyReleased`
- Mouse button state
- Mouse position and delta
- Scroll wheel support

---

## What's Next

In **Chapter 22**, we'll use Input to create a fly camera controller.

> **Next:** [Chapter 22: Camera Controller](22_CameraController.md)

> **Previous:** [Chapter 20: Model Loader (Materials)](20_ModelLoaderMaterials.md)
