from .ch56b import SETTINGS
from .ch58 import CLOSED
from .common import ENGINE, NO_OUTLINE, SANDBOX, Shot, State, View

# The tool gives every frame the same length, so a real freeze would not show. This frame is one second long
LONG = ((ENGINE, "prevTime = currentTime;\n",
         "prevTime = currentTime;\n\t\t\t\tstatic int captureFrame = 0;\n"
         "\t\t\t\tif (++captureFrame == 4) m_DeltaTime = 1.0f;\n"),)
OPEN = (CLOSED, (SANDBOX, 'section("Time", &Sandbox::DrawTime);', 'section("Time", &Sandbox::DrawTime, true);'))

SETUP = NO_OUTLINE
START = State("63", until="## Step 2", setup=SETUP)                   # no long frame
WITHOUT = State("63", until="## Step 2", setup=SETUP, changes=LONG)   # measured time goes straight into the game
WITH = State("63", setup=SETUP, changes=LONG)
PANEL = State("63", setup=SETUP, changes=LONG + OPEN)

CUBE = View((1.0, 3.6, -11.5), (1.4, 0.4, 0.0), 45.0)

SHOTS = [
    Shot("63-jump-start", START, CUBE),
    Shot("63-jump-before", WITHOUT, CUBE),
    Shot("63-jump-after", WITH, CUBE),
    Shot("63-time-panel", PANEL, CUBE, panels=SETTINGS, crop=(8, 8, 380, 300)),
]
