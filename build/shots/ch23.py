from .common import Shot, State

CH23 = State("23")
PANEL = {"Engine": (30, 30, 400, 105)}
# What picking another Clear Color in the panel does
COLOR = "m_ClearColor[0] = 0.1f; m_ClearColor[1] = 0.35f; m_ClearColor[2] = 0.4f;"

SHOTS = [
    Shot("23-engine-panel", CH23, None, panels=PANEL),
    Shot("23-clear-color", CH23, None, COLOR, PANEL),
]
