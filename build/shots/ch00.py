from .ch52 import POSE
from .ch53 import LAMP
from .common import NO_OUTLINE, Shot, State, View

# The bottle turns to the camera, which stands a little to the side. The lamp stops halfway up
SETUP = POSE.replace("-80.0f", "-105.0f") + NO_OUTLINE + LAMP
CH53 = State("53", setup=SETUP)
FINISHED = View((5.5, 3.6, -13.5), (0.9, 0.3, -2.5), 40.0)

SHOTS = [
    Shot("00-finished-scene", CH53, FINISHED),
]
