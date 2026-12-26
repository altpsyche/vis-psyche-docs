from .ch55 import GAME
from .ch56b import SETTINGS
from .common import Shot, State

GAME_STATE = State("65b", project="MyGame", changes=((GAME, "config.Width = 1280;", "config.Width = 960;"),))

# The reader removes the component in the inspector
NO_CAMERA = "m_Scene.GetRegistry().remove<VizEngine::CameraLens>(m_Scene.GetActiveCamera());\n"

SHOTS = [
    Shot("65b-my-game", GAME_STATE, None, frame=60),
    Shot("65b-no-camera", State("65b"), None, setup=NO_CAMERA, frame=10, panels=SETTINGS),
]
