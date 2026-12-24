from .common import APPLICATION, Shot, State

CH11 = State("11")
# The four corner colors set to white, so that only the texture is left
WHITE = tuple((APPLICATION, f"0.0f, 0.0f, 1.0f,  {old},", "0.0f, 0.0f, 1.0f,  1.0f, 1.0f, 1.0f, 1.0f,") for old in (
    "1.0f, 0.0f, 0.0f, 1.0f", "0.0f, 1.0f, 0.0f, 1.0f", "0.0f, 0.0f, 1.0f, 1.0f", "1.0f, 1.0f, 0.0f, 1.0f"))

SHOTS = [
    Shot("11-textured-quad", CH11, None),
    Shot("11-white-quad", State("11", changes=WHITE), None),
]
