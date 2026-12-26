from .ch50 import START
from .ch52 import POSE, on_entity
from .common import NO_OUTLINE, SANDBOX, Shot, State, View

# Temporary: only the section "Assets" is open at the start
OPEN = ((SANDBOX, 'section("Quality", &Sandbox::DrawQuality, true);', 'section("Quality", &Sandbox::DrawQuality);'),
        (SANDBOX, 'section("Assets", &Sandbox::DrawAssets);', 'section("Assets", &Sandbox::DrawAssets, true);'))
TYPO = ((SANDBOX, "wicker_basecolor.png", "wicker_basecolour.png"),)

CH56 = State("56", setup=POSE + NO_OUTLINE, changes=OPEN)
MISSING = State("56", setup=POSE + NO_OUTLINE, changes=TYPO)

DUCKS = View((4.6, 3.4, 17.5), (-2.6, 0.4, 2.0), 40.0)  # from behind the scene, with room for the panel
CUBE = View((8.2, 2.6, -5.6), (2.6, 0.1, 0.2), 38.0)

# The same as the button "Add Duck", and then new positions
TWO_MORE = on_entity("Duck", """
for (float x : { -3.0f, 3.0f })
{
    auto duck = VizEngine::Assets::GetModel(DuckFile);
    const entt::entity copy = m_Scene.Add(duck->GetMeshes()[0], "Duck " + std::to_string(m_NextObjectID++));
    registry.emplace<Spin>(copy);
    registry.get<VizEngine::Transform>(copy).Scale = glm::vec3(0.02f);
    registry.get<VizEngine::Transform>(copy).Position = glm::vec3(x, -1.2f, 3.0f);
    registry.get<VizEngine::MeshRenderer>(copy).Surface = duck->GetMaterialForMesh(0);
}
""")
NO_DUCK = "m_Scene.Remove(entity);"
PANEL = {"Settings": (8, 8, 380, 700)}
LIST = (8, 8, 380, 502)
TOP = (8, 8, 380, 220)

SHOTS = [
    Shot("56-list", CH56, START, panels=PANEL, crop=LIST),
    Shot("56-users", CH56, DUCKS, TWO_MORE, panels=PANEL),
    Shot("56-unused-before", CH56, START, on_entity("Duck", NO_DUCK), panels=PANEL, crop=TOP),
    Shot("56-unused-after", CH56, START, on_entity("Duck", NO_DUCK + " VizEngine::Assets::RemoveUnused();"),
         panels=PANEL, crop=TOP),
    Shot("56-missing", MISSING, CUBE),
]
