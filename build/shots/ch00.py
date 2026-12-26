from .ch52 import POSE
from .ch53 import LAMP
from .common import NO_OUTLINE, Shot, State, View

# The bottle turns to the camera, which stands a little to the side and sees the sun. The lamp stops halfway up
SETUP = POSE.replace("-80.0f", "-105.0f") + NO_OUTLINE + LAMP
CH59 = State("59", setup=SETUP)
FINISHED = View((3.2, 3.2, -14.5), (-0.3, 1.6, 0.0), 45.0)

SHOTS = [
    Shot("00-finished-scene", CH59, FINISHED),
]
