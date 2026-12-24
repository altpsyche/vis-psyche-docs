from .common import TURN, Shot, State, View

CH19 = State("19", setup=TURN)
# Chapter 20 takes its picture from the same place
DUCK = View((0.0, 2.3, -8.3), (0.0, 0.15, 0.0))

SHOTS = [
    Shot("19-duck-geometry", CH19, DUCK),
]
