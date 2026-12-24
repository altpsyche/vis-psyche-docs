from .common import M_TURN, Shot, State, View

CH30 = State("30", setup=M_TURN)
CH31 = State("31", setup=M_TURN)
FIRST_31 = View((8.6, 4.6, -7.6), (0.1, 1.5, 1.2))
SECOND_31 = View((7.2, 2.0, 8.0), (0.3, 1.2, 0.6))

SHOTS = [
    Shot("31-no-skybox", CH30, FIRST_31),
    Shot("31-skybox", CH31, FIRST_31),
    Shot("31-skybox-other-side", CH31, SECOND_31),
]
