from .common import APPLICATION, Shot, State, View

CH14 = State("14", setup="cubeTransform.Rotation.y = 0.6f;")
NEAR_END = State("14", setup="cubeTransform.Rotation.y = 0.6f;", changes=(
    (APPLICATION, "0.1f, 100.0f);\n        camera.SetPosition", "0.1f, 11.0f);\n        camera.SetPosition"),))
# The position and direction of the program. Only the field of view changes
SHOTS = [
    Shot("14-fov-narrow", CH14, View((0.0, 5.0, -10.0), (0.0, 0.17, 0.0), 25.0)),
    Shot("14-fov-wide", CH14, View((0.0, 5.0, -10.0), (0.0, 0.17, 0.0), 70.0)),
    Shot("14-far-plane", NEAR_END, View((0.0, 5.0, -10.0), (0.0, 0.17, 0.0))),
]
