from .ch19 import DUCK
from .common import TURN, Shot, State

CH20 = State("20", setup=TURN)

SHOTS = [
    Shot("20-duck-material", CH20, DUCK),
]
