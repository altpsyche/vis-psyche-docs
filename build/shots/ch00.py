from .ch52 import POSE, lamp
from .common import NO_OUTLINE, Shot, State, View

# The bottle turns to the camera, which stands at the side. The lamp stops halfway up
SETUP = POSE.replace("-80.0f", "-145.0f") + NO_OUTLINE + lamp("1.5707963f")
CH52 = State("52", setup=SETUP)
FINISHED = View((11.6, 3.9, -5.4), (0.2, 0.25, -1.7), 39.0)

SHOTS = [
    Shot("00-finished-scene", CH52, FINISHED),
]
