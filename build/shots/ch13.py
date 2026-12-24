from .common import Shot, State

CH13 = State("13")

# There is no camera yet, and the program turns the cube with glfwGetTime(). So the time is set
SHOTS = [
    Shot("13-cube-early", CH13, None, "glfwSetTime(0.35);"),
    Shot("13-cube-later", CH13, None, "glfwSetTime(1.1);"),
]
