from .common import M_TURN, Shot, State, View

CH24 = State("24", setup=M_TURN)
CH25 = State("25", setup=M_TURN)
WIDE_25 = View((-2.9, 6.3, -9.8), (0.0, 0.0, 1.0))

SHOTS = [
    # The camera of Chapter 24 keeps the 1:1 aspect ratio of its constructor
    Shot("25-stretched", CH24, WIDE_25, "m_Camera.SetAspectRatio(800.0f / 800.0f);"),
    # The event that GLFW sends when the window gets this size
    Shot("25-resized", CH25, WIDE_25,
         "m_Camera.SetAspectRatio(800.0f / 800.0f);\n"
         "VizEngine::WindowResizeEvent resize(960, 720); OnEvent(resize);"),
]
