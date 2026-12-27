\newpage

# Chapter 14: Camera System

Create a `Camera` class that generates view and projection matrices. This lets you look at your 3D scene from any angle.

---

## Background

### The View Matrix

There is no camera in OpenGL. The GPU draws what is in front of the origin, and nothing can change that. So we do not move the camera through the world. We move the whole world in the opposite direction.

An example: our camera stands at (0, 0, -10) and looks along +Z. A cube at the origin is 10 units in front of it. The **view matrix** moves and turns the world, until the camera is at the origin and looks along -Z. That is the direction that OpenGL uses for "forward". The cube is at (0, 0, -10) after that, again 10 units in front.

We build this matrix with `glm::lookAt` from the position of the camera and the point it looks at.

### Two Angles and a Direction

The camera stores where it looks as two angles: **yaw** turns it to the left and right, and **pitch** up and down. `GetForward()` turns them into a direction:

$$\text{forward} = (\cos p \cdot \sin y,\ \ \sin p,\ \ \cos p \cdot \cos y)$$

Read it in two steps. The pitch $p$ decides how steep the direction is: $\sin p$ is the height, and $\cos p$ is what is left for the ground. The yaw $y$ then divides this rest between x and z. With both angles at 0, the result is (0, 0, 1).

The other two directions follow from the cross product, which gives a vector at a right angle to two others. Forward and the up of the world give right. Right and forward give the up of the camera, which is tilted when it looks down.

This has a limit. If the camera looks straight up, forward and up are the same direction, and there is no right angle to find. So the code below stops the pitch at 1.5 radians, about 86 degrees.

### The Projection Matrix

The **projection matrix** decides how much of the world fits into the picture, and makes far objects small. It needs three things:

- **Field of view (FOV)**: the angle between the upper and the lower edge of the picture. At a distance $d$, the picture is $2 \cdot d \cdot \tan(\text{FOV} / 2)$ units high. With 45 degrees and 10 units, that is 8.3. So our cube with a height of 2 takes about a quarter of the picture.
- **Aspect ratio**: the width of the window divided by its height. Without it, a cube in a wide window would be wide too.
- **Near and far plane**: the camera sees only what is between these two distances (**Chapter 7**). We use `0.1f` and `100.0f`.

Why not a near plane of 0.0001, to be safe? The depth buffer does not spread its values evenly. With our two numbers, half of all values are used up at a distance of only 0.2, and everything behind it shares the other half. The closer the near plane, the worse this gets. Then two surfaces far away get the same depth, and flicker.

---

## Step 1: Create Camera.h

**Create `VizEngine/src/VizEngine/Core/Camera.h`:**

```cpp
// VizEngine/src/VizEngine/Core/Camera.h

#pragma once

#include "VizEngine/Core.h"
#include "glm.hpp"
#include "gtc/matrix_transform.hpp"

namespace VizEngine
{
    class VizEngine_API Camera
    {
    public:
        Camera(float fov = 45.0f, float aspectRatio = 1.0f,
               float nearPlane = 0.1f, float farPlane = 100.0f);

        // Setters
        void SetPosition(const glm::vec3& position);
        void SetRotation(float pitch, float yaw);  // In RADIANS
        void SetFOV(float fov);                    // In DEGREES
        void SetAspectRatio(float aspectRatio);

        // Getters
        const glm::vec3& GetPosition() const { return m_Position; }
        float GetPitch() const { return m_Pitch; }  // Returns RADIANS
        float GetYaw() const { return m_Yaw; }      // Returns RADIANS
        float GetFOV() const { return m_FOV; }      // Returns DEGREES

        // Matrix getters
        const glm::mat4& GetViewMatrix() const { return m_ViewMatrix; }
        const glm::mat4& GetProjectionMatrix() const { return m_ProjectionMatrix; }
        glm::mat4 GetViewProjectionMatrix() const { return m_ProjectionMatrix * m_ViewMatrix; }

        // Movement (convenience methods)
        void Move(const glm::vec3& offset);
        void MoveForward(float amount);
        void MoveRight(float amount);
        void MoveUp(float amount);

        // Direction vectors
        glm::vec3 GetForward() const;
        glm::vec3 GetRight() const;
        glm::vec3 GetUp() const;

    private:
        void RecalculateViewMatrix();
        void RecalculateProjectionMatrix();

        glm::vec3 m_Position;
        float m_Pitch;  // Up/down rotation (RADIANS)
        float m_Yaw;    // Left/right rotation (RADIANS)

        float m_FOV;    // Field of view (DEGREES)
        float m_AspectRatio;
        float m_NearPlane;
        float m_FarPlane;

        glm::mat4 m_ViewMatrix;
        glm::mat4 m_ProjectionMatrix;
    };
}
```

> [!IMPORTANT]
> **Rotation is in radians**, not degrees. Pitch and Yaw are stored and returned in radians for consistency with GLM functions. FOV is in degrees (as is standard for camera settings).

---

## Step 2: Create Camera.cpp

**Create `VizEngine/src/VizEngine/Core/Camera.cpp`:**

```cpp
// VizEngine/src/VizEngine/Core/Camera.cpp

#include "Camera.h"
#include "VizEngine/Log.h"
#include <cmath>

namespace VizEngine
{
    Camera::Camera(float fov, float aspectRatio, float nearPlane, float farPlane)
        : m_Position(0.0f, 0.0f, 0.0f)
        , m_Pitch(0.0f)
        , m_Yaw(0.0f)
        , m_FOV(fov)
        , m_AspectRatio(aspectRatio)
        , m_NearPlane(nearPlane)
        , m_FarPlane(farPlane)
    {
        RecalculateViewMatrix();
        RecalculateProjectionMatrix();
        VP_CORE_TRACE("Camera created: FOV={}, Aspect={}", m_FOV, m_AspectRatio);
    }

    void Camera::SetPosition(const glm::vec3& position)
    {
        m_Position = position;
        RecalculateViewMatrix();
    }

    void Camera::SetRotation(float pitch, float yaw)
    {
        m_Pitch = pitch;
        m_Yaw = yaw;
        RecalculateViewMatrix();
    }

    void Camera::SetFOV(float fov)
    {
        m_FOV = glm::clamp(fov, 10.0f, 120.0f);
        RecalculateProjectionMatrix();
    }

    void Camera::SetAspectRatio(float aspectRatio)
    {
        m_AspectRatio = aspectRatio;
        RecalculateProjectionMatrix();
    }

    glm::vec3 Camera::GetForward() const
    {
        return glm::vec3(
            cos(m_Pitch) * sin(m_Yaw),
            sin(m_Pitch),
            cos(m_Pitch) * cos(m_Yaw)
        );
    }

    glm::vec3 Camera::GetRight() const
    {
        return glm::normalize(glm::cross(GetForward(), glm::vec3(0, 1, 0)));
    }

    glm::vec3 Camera::GetUp() const
    {
        return glm::normalize(glm::cross(GetRight(), GetForward()));
    }

    void Camera::Move(const glm::vec3& offset)
    {
        m_Position += offset;
        RecalculateViewMatrix();
    }

    void Camera::MoveForward(float amount)
    {
        m_Position += GetForward() * amount;
        RecalculateViewMatrix();
    }

    void Camera::MoveRight(float amount)
    {
        m_Position += GetRight() * amount;
        RecalculateViewMatrix();
    }

    void Camera::MoveUp(float amount)
    {
        m_Position += GetUp() * amount;
        RecalculateViewMatrix();
    }

    void Camera::RecalculateViewMatrix()
    {
        m_ViewMatrix = glm::lookAt(m_Position, m_Position + GetForward(), glm::vec3(0, 1, 0));
    }

    void Camera::RecalculateProjectionMatrix()
    {
        m_ProjectionMatrix = glm::perspective(
            glm::radians(m_FOV),
            m_AspectRatio,
            m_NearPlane,
            m_FarPlane
        );
    }

}  // namespace VizEngine
```

> [!IMPORTANT]
> **Which way is forward?** At yaw 0, `GetForward()` returns `(0, 0, 1)`, so the camera looks along **+Z**. To see objects at the origin, place the camera at a **negative** Z.

Each setter calculates only the matrix that it changes. The position and the angles belong to the view matrix, and the field of view and the aspect ratio to the projection matrix. Both are stored, so asking for one of them several times in a frame costs nothing.

---

## Step 3: Update CMakeLists.txt

Add the new `Camera.cpp` to the build system.

**Modify `VizEngine/CMakeLists.txt`:**

In the `VIZENGINE_SOURCES` section (Core subsection), add:

```cmake
    src/VizEngine/Core/Camera.cpp
```

In the `VIZENGINE_HEADERS` section (Core headers subsection), add:

```cmake
    src/VizEngine/Core/Camera.h
```

---

## Step 4: Use the Camera

The camera replaces the two hand-made matrices. **WASD** moves it, and holding the **right mouse button** turns it.

Movement needs **delta time**, the seconds since the last frame. Multiplying the speed by it makes the camera equally fast at every frame rate.

**Update `VizEngine/src/VizEngine/Application.cpp`:**

```diff
 #include "OpenGL/Shader.h"
 #include "OpenGL/Texture.h"
+#include "Core/Camera.h"
 #include "Core/Mesh.h"
 #include "Core/Transform.h"
...
         cubeTransform.Scale = glm::vec3(2.0f);

-        // View and projection matrices (Chapter 7)
-        glm::mat4 view = glm::lookAt(
-            glm::vec3(0.0f, 5.0f, -10.0f),  // Camera position
-            glm::vec3(0.0f, 0.0f, 0.0f),    // Point to look at
-            glm::vec3(0.0f, 1.0f, 0.0f));   // Up
-        glm::mat4 projection = glm::perspective(
-            glm::radians(45.0f), float(windowWidth) / float(windowHeight), 0.1f, 100.0f);
+        // Create the camera: above the scene, 10 units in front of it, looking slightly down
+        Camera camera(45.0f, float(windowWidth) / float(windowHeight), 0.1f, 100.0f);
+        camera.SetPosition(glm::vec3(0.0f, 5.0f, -10.0f));
+        camera.SetRotation(-0.45f, 0.0f);  // In RADIANS

         // Load the shader
...
         float clearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };

+        // Time and cursor position of the previous frame
+        double prevTime = glfwGetTime();
+        double lastX, lastY;
+        glfwGetCursorPos(window.GetWindow(), &lastX, &lastY);
+
         // Main loop
         while (!window.WindowShouldClose())
...
             window.ProcessInput();

+            // Delta time: seconds since the last frame
+            double currentTime = glfwGetTime();
+            float deltaTime = static_cast<float>(currentTime - prevTime);
+            prevTime = currentTime;
+
+            // WASD movement
+            GLFWwindow* handle = window.GetWindow();
+            float speed = 5.0f * deltaTime;
+            if (glfwGetKey(handle, GLFW_KEY_W) == GLFW_PRESS) camera.MoveForward(speed);
+            if (glfwGetKey(handle, GLFW_KEY_S) == GLFW_PRESS) camera.MoveForward(-speed);
+            if (glfwGetKey(handle, GLFW_KEY_A) == GLFW_PRESS) camera.MoveRight(-speed);
+            if (glfwGetKey(handle, GLFW_KEY_D) == GLFW_PRESS) camera.MoveRight(speed);
+
+            // Mouse look (hold right mouse button)
+            double mouseX, mouseY;
+            glfwGetCursorPos(handle, &mouseX, &mouseY);
+            float dx = static_cast<float>(mouseX - lastX);
+            float dy = static_cast<float>(mouseY - lastY);
+            lastX = mouseX;
+            lastY = mouseY;
+            if (glfwGetMouseButton(handle, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS)
+            {
+                float sensitivity = 0.003f;
+                float yaw = camera.GetYaw() - dx * sensitivity;
+                float pitch = camera.GetPitch() - dy * sensitivity;
+                pitch = glm::clamp(pitch, -1.5f, 1.5f);  // Clamp in radians
+                camera.SetRotation(pitch, yaw);
+            }
+
             // Clear the screen
             renderer.Clear(clearColor);

             // Rotate the cube
-            cubeTransform.Rotation.y = static_cast<float>(glfwGetTime());
-            glm::mat4 mvp = projection * view * cubeTransform.GetModelMatrix();
+            cubeTransform.Rotation.y += deltaTime;
+            glm::mat4 mvp = camera.GetViewProjectionMatrix() * cubeTransform.GetModelMatrix();

             // Set uniforms
```

**Why the minus in the mouse code?** The camera looks along +Z, so +X is on its left (**Chapter 13**). A larger yaw turns it towards +X, which means to the left. If the mouse moves to the right, `dx` is positive, and the yaw has to become smaller. The y coordinate of a cursor grows downwards, so `dy` needs a minus too.

**Why `+= deltaTime` for the cube?** Before, the angle was the time since the start. Now each frame adds what belongs to it, as for the camera. After one second, the cube has turned by one radian, no matter how many frames that took.

> [!NOTE]
> **Raw GLFW**: This code asks GLFW directly for the state of a key. For four keys that is good enough.

> [!NOTE]
> The aspect ratio is set once. If you resize the window, the picture is stretched. That is expected for now: nothing tells the camera about the new size.

---

## Step 5: Build and Run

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

The cube looks the same as before, but now you can fly around it.

The first value in the constructor is the field of view. Change the `45.0f` in `Camera camera(45.0f, ...)` for a moment to see what it does:

| Field of view of 25 degrees | Field of view of 70 degrees |
|---|---|
| ![The wicker cube fills the middle of the picture](../images/14-fov-narrow.png) | ![The same cube is small, with a lot of empty space around it](../images/14-fov-wide.png) |

The camera stands at the same place in both pictures. A narrow field of view shows a small part of the world, so the cube looks large. A wide one shows more of the world, so the cube looks small. Set it back to `45.0f` before you continue.

---

## Check it

1. Hold **W** until you are inside of the cube. You see its sides from inside, and then you leave it on the other side. The camera is only a point, and nothing stops it.
2. Hold the right mouse button and turn around by 180 degrees. Now press **W**. You move away from the cube: forward is where the camera looks, and not a fixed axis.
3. Look down and press **W**. You sink. `GetForward()` contains the pitch.
4. **The far plane.** Change `100.0f` in the constructor to `11.0f` for a moment:

   ![Wicker cube whose rear corners are cut off in a straight line, against an empty background](../images/14-far-plane.png)

   The center of the cube is 11.2 units away from the start position, so the plane goes through the middle of it. Everything behind the plane is missing. Move closer, and the cube becomes complete.
5. **Without the limit.** Remove the line with `glm::clamp` for a moment, and look up farther and farther. Behind the highest point, the picture turns over, and left and right are swapped. Put the line back.

---

## Radians vs Degrees

| Property | Unit | Why |
|----------|------|-----|
| `Pitch`, `Yaw` | **Radians** | GLM trigonometric functions use radians |
| `FOV` | **Degrees** | Industry standard for camera settings |

Converting:
```cpp
float radians = glm::radians(degrees);
float degrees = glm::degrees(radians);
```

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Nothing visible | Camera inside the object or past it | Move camera back (decrease Z) |
| Camera flips | Pitch > ~89° | Clamp pitch to ±1.5 radians |
| Movement too fast | Not using deltaTime | Multiply speed by deltaTime |

---

## Milestone

**Camera System Complete**

You have:
- `Camera` class with position and rotation
- View matrix from lookAt
- Perspective projection matrix
- Movement methods (`MoveForward`, `MoveRight`, `MoveUp`)
- Direction vectors (`GetForward`, `GetRight`, `GetUp`)
- Note: **Rotation uses radians**

---

## What's Next

In **Chapter 15**, we'll create a `Scene` class to manage multiple objects.

> **Next:** [Chapter 15: Scene Management](15_SceneManagement.md)

> **Previous:** [Chapter 13: Transform & Mesh](13_TransformAndMesh.md)
