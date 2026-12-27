from .ch60 import SETUP as LEFT_LAMP
from .common import Shot, State, View

# The bottle turns to the camera, which stands a little to the side. The lamp is left of the sphere
SETUP = LEFT_LAMP.replace("-80.0f", "-95.0f")
CH60 = State("60", setup=SETUP)
FINISHED = View((1.6, 2.6, -13.6), (-0.4, 1.2, 0.0), 45.0)

SHOTS = [
    Shot("00-finished-scene", CH60, FINISHED),
]
