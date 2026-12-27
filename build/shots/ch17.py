from .common import LIT_SHADER, TURN, Shot, State, View

CH16 = State("16", setup=TURN)
CH17 = State("17", setup=TURN)
FRONT_17 = View((0.0, 2.6, -8.5), (0.0, 0.43, 0.0))
# The light travels along +Z, so the highlight is only visible from the other side of the cube
CUBE_TOP = View((1.06, 4.89, 1.17), (2.6, 1.0, -0.6))
INSPECTOR = {"Inspector": (12, 12, 330, 260)}
# The three parts of the light, each alone. A smooth cube on the rougher floor shows two sizes of highlight
SMOOTH = "scene[2].Roughness = 0.0f;"


def only(part):
    return State("17", setup=TURN, changes=((LIT_SHADER, "vec3 result = ambient + diffuse + specular;",
                                             f"vec3 result = {part};"),))


NOT_NORMALIZED = State("17", setup=TURN, changes=((LIT_SHADER, "vec3 norm = normalize(v_Normal);", "vec3 norm = v_Normal;"),))

SHOTS = [
    Shot("17-ambient", only("ambient"), CUBE_TOP, SMOOTH),
    Shot("17-diffuse", only("diffuse"), CUBE_TOP, SMOOTH),
    Shot("17-specular", only("specular"), CUBE_TOP, SMOOTH),
    Shot("17-combined", CH17, CUBE_TOP, SMOOTH),
    Shot("17-unlit", CH16, FRONT_17),
    Shot("17-lit", CH17, FRONT_17),
    Shot("17-not-normalized", NOT_NORMALIZED, FRONT_17),
    Shot("17-roughness-low", CH17, CUBE_TOP, SMOOTH, INSPECTOR),
    Shot("17-roughness-high", CH17, CUBE_TOP, "scene[2].Roughness = 0.6f;", INSPECTOR),
]
