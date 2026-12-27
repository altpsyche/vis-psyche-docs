from .ch66f import LEVEL_1, SMALL, TEXT, WIDE
from .common import Shot, State

GAME = State("66g", project="DuckDuckRun", changes=SMALL, size=WIDE)
DUCK = (364, 320, 240, 200)

SHOTS = [
    Shot("66g-life", GAME, None, "", TEXT, frame=60),
    Shot("66g-stretch", GAME, None, "", TEXT, frame=92, keys="90:W", crop=DUCK),
    Shot("66g-land", GAME, None, "", TEXT, frame=104, keys="90:W", crop=DUCK),
    Shot("66g-joy", GAME, None, "", TEXT, frame=235, keys=LEVEL_1),
    Shot("66g-night", GAME, None, "", TEXT, frame=360, keys=LEVEL_1),
]
