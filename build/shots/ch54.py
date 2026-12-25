from .ch50 import START
from .ch52 import POSE
from .common import NO_OUTLINE, Shot, State

SETUP = POSE + NO_OUTLINE
CH54 = State("54", setup=SETUP)
STATS = {"Stats": None}
TOP = (700, 0, 260, 53)  # the first lines of the overlay

# Not pictures of their own: frames.py captures these frames
FRAMES_54 = [
    Shot("54-events-before", State("53", setup=SETUP), START),
    Shot("54-events-after", CH54, START),
    Shot("54-resources", CH54, START,
         "m_SceneRenderer->SetRenderPath(VizEngine::RenderPathType::Deferred);"),
]

SHOTS = [
    Shot("54-stats-debug", CH54, START, panels=STATS, crop=TOP, seconds=3.0),
    Shot("54-stats-release", State("54", setup=SETUP, build_type="Release"), START,
         panels=STATS, crop=TOP, seconds=3.0),
]
