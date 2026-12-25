from .ch50 import START
from .ch52 import POSE
from .common import NO_OUTLINE, Shot, State

CH55B = State("55b", setup=POSE + NO_OUTLINE)
DETAIL = (395, 400, 320, 230)  # the gold sphere, and the shadows of the cube and the duck


def level(name, change=""):
    """Sets the level as the section "Quality" does it."""
    return ("{ auto& graphics = VizEngine::Engine::Get().GetGraphicsSettings();"
            f" graphics.SetLevel(VizEngine::QualityLevel::{name}); {change}"
            " m_SceneRenderer->ApplyGraphics(graphics); }")


SHOTS = [
    Shot("55b-low", CH55B, START, level("Low"), crop=DETAIL),
    Shot("55b-medium", CH55B, START, level("Medium"), crop=DETAIL),
    Shot("55b-high", CH55B, START, level("High"), crop=DETAIL),
    Shot("55b-quality", CH55B, START,
         level("High", "graphics.Level = VizEngine::QualityLevel::Custom; graphics.ShadowMapSize = 1024;"),
         panels={"Settings": (8, 8, 380, 330)}, crop=(8, 8, 380, 296)),
]
