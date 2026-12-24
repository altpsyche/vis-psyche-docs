from .common import M_TURN, Shot, State, View

CH24 = State("24", setup=M_TURN)
START_24 = View((0.0, 6.0, -13.0), (0.0, 2.7, 0.0))

SHOTS = [
    Shot("24-migrated-scene", CH24, START_24, "m_SelectedObject = 3;",
         {"Scene Objects": (12, 12, 300, 385), "Lighting": (648, 12, 300, 141),
          "Scene Controls": (628, 159, 320, 165)}),
]
