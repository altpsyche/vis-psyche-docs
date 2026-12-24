from .common import TURN, Shot, State, View

CH15 = State("15", setup=TURN)

SHOTS = [
    Shot("15-scene", CH15, View((0.0, 3.3, -8.2), (0.0, 0.25, 0.0))),
]
