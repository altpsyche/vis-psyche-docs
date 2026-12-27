from .ch00 import SETUP
from .ch50 import FREE
from .common import SANDBOX, Shot, State, View

# Temporary: these sections of the settings window are open at the start
OPEN = tuple((SANDBOX, f'section("{label}", &Sandbox::{draw});', f'section("{label}", &Sandbox::{draw}, true);')
             for label, draw in (("Lighting", "DrawLighting"), ("SSAO", "DrawSSAO"), ("SSR", "DrawSSR")))
PANELS = State("66c", setup=SETUP, changes=FREE + OPEN)

# Far enough away that the scene fits between the two panels
PANELS_A = View((1.6, 5.2, -22.5), (0.7, 2.4, 0.0), 54.0)

SHOTS = [
    Shot("A-panels", PANELS, PANELS_A, panels={"Settings": (8, 8, 325, 704), "Stats": None}, seconds=8.0),
]
