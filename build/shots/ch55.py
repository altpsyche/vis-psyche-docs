from .ch50 import START
from .ch52 import POSE
from .common import NO_OUTLINE, Shot, State

SETUP = POSE + NO_OUTLINE
TONEMAPPING = "VizEngine/src/resources/shaders/tonemapping.shader"
COLOR = "FragColor = vec4(srgbColor, 1.0);\n"
GAME = "../MyGame/src/MyGame.cpp"

SHOTS = [
    Shot("55-shader-before", State("55", setup=SETUP), START),
    # The line that the reader adds in "Check it"
    Shot("55-shader-after", State("55", setup=SETUP, changes=(
        (TONEMAPPING, COLOR, COLOR + "    FragColor.rgb = 1.0 - FragColor.rgb;\n"),)), START),
    # The game sets its own camera, so only its window gets the size of the other pictures
    Shot("55-my-game", State("55", project="MyGame", changes=(
        (GAME, "config.Width = 1280;", "config.Width = 960;"),
        (GAME, "m_Width = 1280;", "m_Width = 960;"))), None),
]
