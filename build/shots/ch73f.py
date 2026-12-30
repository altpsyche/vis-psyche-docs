from .ch69 import CODE
from .ch71f import LEAVE
from .ch72i import SIZE
from .ch73 import SIZES
from .ch73c import EXPORT, GAME, INCLUDES, OPEN
from .common import Shot, State

STREET = ("Examples/Street",)
EDITOR = State("73f", program="Editor", size=SIZE, build_type="Release", setup=CODE, changes=(LEAVE, INCLUDES))
# Where a player stands who has walked to the barrier. The export reads the scene from its file
WALKED = ("Examples/Street/assets/scenes/street.scene", """            1.0,
            1.7,
            -7.0
""", """            -0.6,
            1.7,
            -2.8
""")
GAME_WINDOW = State("73f", program="Editor", size=(1000, 600), build_type="Release", setup=CODE, changes=(LEAVE, INCLUDES, WALKED))

SHOTS = [
    Shot("73f-street", EDITOR, None, "", frame=120, seconds=12.0, opens=STREET),
    Shot("73f-game", GAME_WINDOW, None, OPEN + SIZES + EXPORT % "false" + GAME, frame=60, seconds=50.0, opens=STREET),
]
