from .common import PLAYER, Shot, State

# The window of the player, but smaller. The shape is the same, so the pictures show what the player sees
SMALL = ((PLAYER, "config.Width = 1280;", "config.Width = 960;"),
         (PLAYER, "config.Height = 720;", "config.Height = 540;"))
WIDE = (960, 540)
TEXT = {"Game": None}

ROOM = State("66f", until="## Step 3", project="DuckDuckRun", changes=SMALL, size=WIDE)
GAME = State("66f", project="DuckDuckRun", changes=SMALL, size=WIDE)

# A safe way over both streets. The cars start at the same places each time, so the keys can too
LEVEL_1 = "90:W 116:W 138:W 164:W 186:W"
LEVEL_2 = " ".join(f"{270 + frame}:W" for frame in (658, 684, 718, 740, 762, 792, 814))

SHOTS = [
    Shot("66f-room", ROOM, None, frame=30),
    Shot("66f-level1", GAME, None, "", TEXT, frame=60),
    Shot("66f-hop", GAME, None, "", TEXT, frame=96, keys="90:W"),
    Shot("66f-hit", GAME, None, "", TEXT, frame=238, keys="150:W"),
    Shot("66f-level2", GAME, None, "", TEXT, frame=330, keys=LEVEL_1),
    Shot("66f-win", GAME, None, "", TEXT, frame=1130, keys=f"{LEVEL_1} {LEVEL_2}"),
]
