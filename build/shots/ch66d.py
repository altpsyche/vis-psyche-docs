from .common import PLAYER, Shot, State

# The window belongs to the player, and the game is a library
GAME_STATE = State("66d", project="MyGame", changes=((PLAYER, "config.Width = 1280;", "config.Width = 960;"),))

# The duck waits for one second and jumps for one second
SHOTS = [
    Shot("66d-player", GAME_STATE, None, frame=30),
    Shot("66d-jump", GAME_STATE, None, frame=90),
]
