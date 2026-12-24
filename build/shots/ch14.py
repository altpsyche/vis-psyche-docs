from .common import Shot, State, View

CH14 = State("14", setup="cubeTransform.Rotation.y = 0.6f;")
# The position and direction of the program. Only the field of view changes
SHOTS = [
    Shot("14-fov-narrow", CH14, View((0.0, 5.0, -10.0), (0.0, 0.17, 0.0), 25.0)),
    Shot("14-fov-wide", CH14, View((0.0, 5.0, -10.0), (0.0, 0.17, 0.0), 70.0)),
]
