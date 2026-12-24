from .common import M_TURN, NO_OUTLINE, Shot, State, View

CH38 = State("38", setup=M_TURN + NO_OUTLINE)
CH39 = State("39", setup=M_TURN + NO_OUTLINE)
SUNSET_39 = View((-8.0, 2.2, -7.0), (-0.4, 1.1, -0.2), 48.0)

SHOTS = [
    Shot("39-clamped", CH38, SUNSET_39),
    Shot("39-hdr", CH39, SUNSET_39),
    Shot("39-reinhard", CH39, SUNSET_39, "m_ToneMappingMode = 0;"),
    Shot("39-reinhard-extended", CH39, SUNSET_39, "m_ToneMappingMode = 1;"),
    Shot("39-exposure", CH39, SUNSET_39, "m_ToneMappingMode = 2;"),
    Shot("39-uncharted2", CH39, SUNSET_39, "m_ToneMappingMode = 4;"),
    Shot("39-exposure-low", CH39, SUNSET_39, "m_Exposure = 0.5f;"),
    Shot("39-exposure-high", CH39, SUNSET_39, "m_Exposure = 2.0f;"),
]
