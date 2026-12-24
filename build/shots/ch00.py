from .ch42 import POSE, select
from .common import NO_OUTLINE, Shot, State, View

# The bottle turns to the camera, which stands at the side
SETUP = POSE + NO_OUTLINE + select("Water Bottle", "obj.ObjectTransform.Rotation.y = glm::radians(-145.0f);")
CH48 = State("48", setup=SETUP)
FINISHED = View((11.6, 3.9, -5.4), (0.2, 0.25, -0.8), 35.0)

SHOTS = [
    Shot("00-finished-scene", CH48, FINISHED),
]
