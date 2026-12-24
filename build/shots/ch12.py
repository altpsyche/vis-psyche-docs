from .common import APPLICATION, Shot, State

# The picture of the unchanged program is the one of Chapter 11. A new color shows Clear() at work
CH12_COLOR = State("12", changes=((APPLICATION, "clearColor[4] = { 0.1f, 0.1f, 0.15f, 1.0f };",
                                   "clearColor[4] = { 0.1f, 0.35f, 0.4f, 1.0f };"),))

SHOTS = [
    Shot("12-clear-color", CH12_COLOR, None),
]
