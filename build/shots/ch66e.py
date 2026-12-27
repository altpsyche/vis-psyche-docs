from .common import PLAYER, Shot, State

GAME_STATE = State("66e", project="MyGame", changes=((PLAYER, "config.Width = 1280;", "config.Width = 960;"),))
HIGHER = ("src/MyGame.cpp", "float Height = 0.5f;", "float Height = 1.0f;")

# One program for both, with a real build in between. The duck waits for one second and jumps for one second,
# so after 90 frames it is at the top
SHOTS = [
    Shot("66e-before", GAME_STATE, None, frame=90),
    Shot("66e-after", GAME_STATE, None, frame=90, rebuild=HIGHER),
]
