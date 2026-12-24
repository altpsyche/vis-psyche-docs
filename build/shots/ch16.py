from .common import TURN, Shot, State, View

CH16 = State("16", setup=TURN)
CUBE_16 = View((4.6, 3.0, -7.6), (4.6, 0.6, 0.0))  # leaves room for the panels on the left
PANELS = {"Debug": (12, 12, 330, 70), "Inspector": (12, 94, 330, 215)}
# What dragging Position Y to 1 and picking a light blue Color does
EDIT = ("scene[2].ObjectTransform.Position.y = 1.0f; "
        "scene[2].Color = glm::vec4(0.55f, 0.9f, 1.0f, 1.0f);")

SHOTS = [
    Shot("16-panels", CH16, CUBE_16, panels=PANELS),
    Shot("16-inspector", CH16, CUBE_16, EDIT, PANELS),
]
