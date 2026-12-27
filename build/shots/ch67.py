from .ch50 import FREE
from .ch60 import SETUP
from .ch66b import by_name
from .common import Shot, State, View

CH67 = State("67", setup=SETUP)
RELEASE = State("67", setup=SETUP, changes=FREE, build_type="Release")

# What F2 and the section Second View do
SECOND = "m_ShowSecondView = true;\n"
ABOVE = SECOND + by_name("Camera Above", "m_SecondCamera = entity;")

LOW = View((1.0, 2.6, -13.0), (-3.0, 0.0, 0.0), 55.0)   # with room for the panel on the right
SMALL = View((1.8, 1.8, -7.5), (-1.5, 0.0, 1.0), 50.0)  # so that the lines of the frozen view are inside of the panel
START = View((0.0, 4.5, -14.0), (1.2, 0.2, 0.0), 45.0)

PANEL = {"Second View": (440, 368, 500, 330)}

FREEZE = """
static int captureFrozen = 0;
if (captureFrozen++ > 1) VizEngine::Engine::Get().GetWindowView().FreezeCulling = true;
"""

SHOTS = [
    Shot("67-second-view", CH67, LOW, ABOVE, PANEL, frame=30),
    Shot("67-frozen", CH67, SMALL, ABOVE + FREEZE, PANEL, frame=30),
    Shot("67-two-paths", RELEASE, START, SECOND + "m_SecondPath = 3;\nm_ShowEngineStats = true;\n",
         {"Second View": (10, 288, 500, 420), "Stats": None}, seconds=4.0),
]
