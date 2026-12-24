from .common import APPLICATION, Shot, State

CH13 = State("13")
NO_DEPTH = State("13", changes=((APPLICATION, "glEnable(GL_DEPTH_TEST);", "// glEnable(GL_DEPTH_TEST);"),))

# There is no camera yet, and the program turns the cube with glfwGetTime(). So the time is set
SHOTS = [
    Shot("13-cube-early", CH13, None, "glfwSetTime(0.35);"),
    Shot("13-cube-later", CH13, None, "glfwSetTime(1.1);"),
    Shot("13-depth-on", CH13, None, "glfwSetTime(0.6);"),
    Shot("13-depth-off", NO_DEPTH, None, "glfwSetTime(0.6);"),
]
