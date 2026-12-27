from .ch56b import SETTINGS
from .ch58 import scrolled
from .ch65 import STREET
from .ch66 import CLOSE, ROAD
from .ch66b import BESIDE, by_name, use
from .common import NO_OUTLINE, Shot, State, View

# The message comes in frame 20. The arm moves until frame 90, waits, and moves again from 271 to 341
SETUP = NO_OUTLINE + STREET
CHAPTER = State("66c", setup=SETUP)
INSPECTOR = State("66c", setup=SETUP, changes=scrolled("0.0"))
MESSAGE = use("Barrier Switch")
SELECT = by_name("Barrier", "m_SelectedObject = entity;")

BOX = View((1.2, 1.9, 6.0), (2.6, 1.2, 4.0), 40.0)     # from behind the arm, so that it does not hide the lamp
UNDER = View((-1.2, 1.7, 2.7), (1.6, 2.7, 4.0), 60.0)  # the camera is in the way

SHOTS = [
    Shot("66c-moving", CHAPTER, ROAD, setup=MESSAGE, frame=57),
    Shot("66c-waiting", CHAPTER, ROAD, setup=MESSAGE, frame=180),
    Shot("66c-closed", CHAPTER, ROAD, setup=MESSAGE, frame=420),
    Shot("66c-light-off", CHAPTER, BOX, setup=MESSAGE, frame=56, crop=CLOSE),
    Shot("66c-light-on", CHAPTER, BOX, setup=MESSAGE, frame=57, crop=CLOSE),
    Shot("66c-under", CHAPTER, UNDER, setup=MESSAGE, frame=420),
    Shot("66c-inspector", INSPECTOR, BESIDE, setup=MESSAGE + SELECT, frame=180, panels=SETTINGS),
]
