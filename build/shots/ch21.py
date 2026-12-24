from .common import TURN, Shot, State, View

CH21 = State("21", setup=TURN)
START_21 = View((0.2, 2.2, -13.0), (0.2, -0.1, 0.0))

# No key is pressed here. W moves the camera 5 units per second, so this is one second of it
SHOTS = [
    Shot("21-before-w", CH21, START_21),
    Shot("21-after-w", CH21, START_21, "camera.MoveForward(5.0f);"),
]
