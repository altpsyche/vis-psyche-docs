from .common import M_TURN, NO_OUTLINE, Shot, State, View

CH34 = State("34", setup=M_TURN + NO_OUTLINE)
BUMPS_34 = View((4.6, 1.9, -3.9), (2.9, 0.0, 0.0), 40.0)  # next to the glass pane, not through it
GOLD_34 = View((-0.7, 6.6, -8.6), (-1.35, 0.7, -4.6), 9.0)  # from above, so that the pane is not behind the sphere

SHOTS = [
    Shot("34-normal-maps-off", CH34, BUMPS_34, "m_EnableNormalMaps = false;"),
    Shot("34-normal-maps-on", CH34, BUMPS_34),
    Shot("34-sphere-off", CH34, GOLD_34, "m_EnableNormalMaps = false;"),
    Shot("34-sphere-on", CH34, GOLD_34),
    Shot("34-wicker-color", CH34, BUMPS_34, texture="m_Wicker.BaseColorTexture->GetID()"),
    Shot("34-wicker-normal", CH34, BUMPS_34, texture="m_Wicker.NormalTexture->GetID()"),
]
