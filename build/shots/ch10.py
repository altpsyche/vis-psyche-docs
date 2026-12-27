from .common import APPLICATION, Shot, State

RED = State("10", changes=((APPLICATION, 'shader.SetVec4("u_ObjectColor", glm::vec4(1.0f));',
                            'shader.SetVec4("u_ObjectColor", glm::vec4(1.0f, 0.0f, 0.0f, 1.0f));'),))

SHOTS = [
    Shot("10-quad", State("10"), None),
    Shot("10-tint", RED, None),
]
