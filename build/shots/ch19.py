from .common import LIT_SHADER, TURN, Shot, State, View

CH19 = State("19", setup=TURN)
NORMALS = State("19", setup=TURN, changes=((LIT_SHADER, "FragColor = vec4(result, texColor.a * u_ObjectColor.a);",
                                            "FragColor = vec4(norm * 0.5 + 0.5, 1.0);"),))
# Chapter 20 takes its picture from the same place
DUCK = View((0.0, 2.3, -8.3), (0.0, 0.15, 0.0))

SHOTS = [
    Shot("19-duck-geometry", CH19, DUCK),
    Shot("19-normals", NORMALS, DUCK),
]
