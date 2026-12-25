from .ch00 import SETUP
from .ch50 import FREE
from .common import SANDBOX, Shot, State, View

# Temporary: these sections of the settings window are open at the start
OPEN = tuple((SANDBOX, f'section("{label}", &Sandbox::{draw});', f'section("{label}", &Sandbox::{draw}, true);')
             for label, draw in (("Lighting", "DrawLighting"), ("SSAO", "DrawSSAO"), ("SSR", "DrawSSR")))
PANELS = State("55b", setup=SETUP, changes=FREE + OPEN)

# Looks past the scene, which leaves room for the panels at the left and at the top
PANELS_A = View((3.0, 4.2, -15.5), (3.6, 1.0, -1.5), 44.0)

SHOTS = [
    Shot("A-panels", PANELS, PANELS_A, panels={"Settings": (8, 8, 325, 704), "Stats": None}, seconds=2.0),
]
