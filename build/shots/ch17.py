from .common import TURN, Shot, State, View

CH16 = State("16", setup=TURN)
CH17 = State("17", setup=TURN)
FRONT_17 = View((0.0, 2.6, -8.5), (0.0, 0.43, 0.0))
# The light travels along +Z, so the highlight is only visible from the other side of the cube
CUBE_TOP = View((1.06, 4.89, 1.17), (2.6, 1.0, -0.6))
INSPECTOR = {"Inspector": (12, 12, 330, 260)}

SHOTS = [
    Shot("17-unlit", CH16, FRONT_17),
    Shot("17-lit", CH17, FRONT_17),
    Shot("17-roughness-low", CH17, CUBE_TOP, "scene[2].Roughness = 0.0f;", INSPECTOR),
    Shot("17-roughness-high", CH17, CUBE_TOP, "scene[2].Roughness = 0.6f;", INSPECTOR),
]
