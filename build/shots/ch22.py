from .common import TURN, Shot, State, View

CH22 = State("22", setup=TURN)
CAMERA = {"Camera": (12, 12, 340, 148)}

SHOTS = [
    Shot("22-view-start", CH22, View((0.0, 5.0, -10.0), (0.0, 0.17, 0.0)), panels=CAMERA),
    Shot("22-view-close", CH22, View((3.4, 1.3, -6.4), (-1.15, 0.0, -2.2)), panels=CAMERA),
]
