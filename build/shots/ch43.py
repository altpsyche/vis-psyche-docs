from .ch42 import POSE
from .common import NO_OUTLINE, Shot, State, View

CH43 = State("43", setup=POSE + NO_OUTLINE)
SCENE_43 = View((7.6, 3.2, -10.8), (0.4, 0.6, -1.0), 40.0)
SHOTS = [Shot("43-scene-renderer", CH43, SCENE_43)]
