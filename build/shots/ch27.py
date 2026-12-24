from .common import M_TURN, Shot, State, View

CH27 = State("27", setup=M_TURN)
SCENE_27 = View((7.9, 7.8, -11.8), (1.95, -0.4, 1.7))

SHOTS = [
    Shot("27-offscreen", CH27, SCENE_27, "", {"Offscreen Render": (16, 16, 360, 420)}),
]
