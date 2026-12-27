from .ch58c import START
from .ch52 import POSE, on_entity
from .ch56b import SETTINGS
from .ch58 import SELECT, scrolled
from .common import NO_OUTLINE, Shot, State, View

SETUP = POSE + NO_OUTLINE
CH59 = State("59", setup=SETUP)
PANEL = State("59", setup=SETUP, changes=scrolled("0.0"))
BESIDE = View((9.0, 3.8, -12.0), (4.6, 0.5, -2.5), 45.0)   # with room for the panel


def lamp_at(angle, time):
    """The lamp at this angle around its pivot, and at this time of Hover. The duck turns by itself."""
    return f"""
for (auto [captureLamp, transform, name] : m_Scene.GetRegistry().view<VizEngine::Transform, VizEngine::Name>().each())
    if (name.Value == "Lamp Pivot") transform.Rotation.y = {angle}f;
""" + on_entity("Lamp", f"auto& hover = registry.get<Hover>(entity); hover.Speed = 0.0f; hover.Time = {time}f;")


def without_mesh(name):
    return ("{" + on_entity(name, "registry.get<VizEngine::MeshRenderer>(entity).MeshPtr = "
                            f'VizEngine::Assets::GetMesh("assets/{name.split()[0].lower()}.glb#mesh/0");') + "}\n")


SHOTS = [
    Shot("59-lookat-1", CH59, START, lamp_at(0.3, 0.0)),
    Shot("59-lookat-2", CH59, START, lamp_at(3.9, 0.0)),
    Shot("59-inspector", PANEL, START, on_entity("Duck", SELECT), panels=SETTINGS, crop=(8, 8, 380, 704)),
    Shot("59-missing", CH59, BESIDE, without_mesh("Cube") + without_mesh("Glass Pane"), panels=SETTINGS),
]
