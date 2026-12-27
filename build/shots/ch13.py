from .common import APPLICATION, Shot, State

CH13 = State("13")
NO_DEPTH = State("13", changes=((APPLICATION, "glEnable(GL_DEPTH_TEST);", "// glEnable(GL_DEPTH_TEST);"),))
TRANSFORM = "VizEngine/src/VizEngine/Core/Transform.h"
SWAP = "            window.SwapBuffers();\n"
TWO_CUBES = State("13", changes=((APPLICATION, SWAP, """            Transform second = cubeTransform;
            second.Position = glm::vec3(3.0f, 0.0f, 0.0f);
            shader.SetMatrix4fv("u_MVP", projection * view * second.GetModelMatrix());
            renderer.Draw(cubeMesh->GetVertexArray(), cubeMesh->GetIndexBuffer(), shader);

""" + SWAP),))
BEAM = (APPLICATION, "cubeTransform.Scale = glm::vec3(2.0f);", "cubeTransform.Scale = glm::vec3(4.0f, 1.0f, 1.0f);")
SCALE = "            model = glm::scale(model, Scale);\n"
YAW = "            model = glm::rotate(model, Rotation.y,"
SCALE_FIRST = State("13", changes=(BEAM,))
ROTATION_FIRST = State("13", changes=(BEAM, (TRANSFORM, SCALE, ""), (TRANSFORM, YAW, SCALE + YAW)))

# There is no camera yet, and the program turns the cube with glfwGetTime(). So the time is set
SHOTS = [
    Shot("13-cube-early", CH13, None, "glfwSetTime(0.35);"),
    Shot("13-cube-later", CH13, None, "glfwSetTime(1.1);"),
    Shot("13-depth-on", CH13, None, "glfwSetTime(0.6);"),
    Shot("13-depth-off", NO_DEPTH, None, "glfwSetTime(0.6);"),
    Shot("13-two-cubes", TWO_CUBES, None, "glfwSetTime(0.6);"),
    Shot("13-scale-first", SCALE_FIRST, None, "glfwSetTime(0.6);"),
    Shot("13-rotation-first", ROTATION_FIRST, None, "glfwSetTime(0.6);"),
]
