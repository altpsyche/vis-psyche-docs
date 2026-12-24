from .common import M_TURN, NO_OUTLINE, Shot, State, View

CH41 = State("41", setup=M_TURN + NO_OUTLINE)
SCENE_41 = View((4.6, 3.4, 11.5), (0.1, 0.75, 0.0))

SHOTS = [
    Shot("41-before", CH41, SCENE_41),
    Shot("41-after", CH41, SCENE_41, "m_Saturation = 1.2f; m_Contrast = 1.2f; m_Brightness = -0.03f;"),
    Shot("41-lut", CH41, SCENE_41, "m_EnableColorGrading = true;"),
    Shot("41-saturation", CH41, SCENE_41, "m_Saturation = 0.0f;"),
    Shot("41-contrast", CH41, SCENE_41, "m_Contrast = 1.5f;"),
    Shot("41-brightness", CH41, SCENE_41, "m_Brightness = 0.2f;"),
]
