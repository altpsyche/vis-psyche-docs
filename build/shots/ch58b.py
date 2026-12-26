from .ch50 import SPHERE, START
from .ch52 import POSE, on_entity
from .ch56b import SETTINGS
from .ch58 import SELECT, scrolled
from .common import NO_OUTLINE, Shot, State

SETUP = POSE + NO_OUTLINE
CH58B = State("58b", setup=SETUP)
PANEL = State("58b", setup=SETUP, changes=scrolled("0.0"))

# Two blocks, because each one has a variable of the same name
OVERCAST = ("{" + on_entity("Environment", "m_Scene.SetEnabled(entity, false);") + "}\n{"
            + on_entity("Overcast Environment", "m_Scene.SetEnabled(entity, true);") + "}\n")
MISSING = on_entity("Environment", SELECT
                    + ' registry.get<VizEngine::Environment>(entity).SkyPtr = VizEngine::Assets::GetSky("assets/no.hdr");')

SHOTS = [
    Shot("58b-inspector", PANEL, START, on_entity("Environment", SELECT), panels=SETTINGS, crop=(8, 8, 380, 704)),
    Shot("58b-dusk", CH58B, START),
    Shot("58b-overcast", CH58B, START, OVERCAST),
    Shot("58b-missing", CH58B, SPHERE, MISSING, panels=SETTINGS),
]
