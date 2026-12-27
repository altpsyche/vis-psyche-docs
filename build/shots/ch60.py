from .ch58c import START
from .ch52 import POSE, on_entity
from .ch56b import SETTINGS
from .ch58 import OPEN, SELECT
from .common import GUI, NO_OUTLINE, Shot, State, View

SETUP = POSE + NO_OUTLINE + """
for (auto [captureLamp, hover] : m_Scene.GetRegistry().view<Hover>().each()) hover.Speed = 0.0f;
for (auto [captureLamp, transform, name] : m_Scene.GetRegistry().view<VizEngine::Transform, VizEngine::Name>().each())
    if (name.Value == "Lamp Pivot") transform.Rotation.y = -0.5f;  // Left of the sphere, not in front of the duck
"""
CH60 = State("60", setup=SETUP)
# With the end of the object list and the lines about the prefab
PANEL = State("60", setup=SETUP, changes=OPEN + (
    (GUI, "ImGui::TextV(fmt, args);",
     'if (std::string(fmt) == "Selected: %s") ImGui::SetScrollHereY(0.45f);\n\t\tImGui::TextV(fmt, args);'),))
BESIDE = View((2.0, 3.4, -15.5), (3.6, 1.0, 0.0), 45.0)   # with room for the panel

# The lamps are hard to see during the day
NIGHT = """
for (auto [captureSky, atmosphere] : m_Scene.GetRegistry().view<VizEngine::Atmosphere>().each())
{
    atmosphere.UseTime = true;
    atmosphere.Hour = 21.0f;
}
"""

COPIES = """
static bool captureCopies = false;
if (!captureCopies)
{
    captureCopies = true;
    const glm::vec3 places[] = { { 7.0f, 0.3f, -1.5f }, { 1.8f, 0.3f, -6.0f }, { -6.4f, 0.6f, -1.0f }, { 1.0f, 1.2f, 3.5f }, { -4.4f, 0.2f, -5.5f } };
    for (const glm::vec3& place : places)
    {
        const entt::entity copy = VizEngine::AddPrefab(m_Scene, "assets/prefabs/lamp.prefab");
        m_Scene.GetRegistry().get<VizEngine::Transform>(copy).Position = place;
    }
}
"""

# The reader has not yet added the houses at this place of the chapter
NO_HOUSES = """
static bool captureHouses = false;
if (!captureHouses)
{
    captureHouses = true;
    std::vector<entt::entity> houses;
    for (auto [copy, name, prefab] : m_Scene.GetRegistry().view<VizEngine::Name, VizEngine::PrefabCopy>().each())
        if (name.Value.find("House") != std::string::npos) houses.push_back(copy);
    for (entt::entity house : houses) m_Scene.Remove(house);
}
"""

# What happens at the start of the program if the file has another name
MISSING = """
static bool captureMissing = false;
if (!captureMissing)
{
    captureMissing = true;
    const auto file = VizEngine::Paths::Resolve("assets/prefabs/lamp.prefab");
    auto other = file;
    other += ".away";
    std::filesystem::rename(file, other);
    VizEngine::Assets::LoadPrefab("assets/prefabs/lamp.prefab");
    VizEngine::LoadScene(VizEngine::Paths::Resolve(SceneFile), m_Scene);
    CreateGenerated();
    for (auto [copy, transform, prefab] : m_Scene.GetRegistry().view<VizEngine::Transform, VizEngine::PrefabCopy>().each())
        if (VizEngine::IsPrefabMissing(m_Scene, copy)) transform.Position = glm::vec3(1.6f, 0.0f, -7.5f);  // Out of the sphere
    std::filesystem::rename(other, file);
}
"""

SHOTS = [
    Shot("60-houses", CH60, START),
    Shot("60-one-lamp", CH60, START, NIGHT),
    Shot("60-many-lamps", CH60, START, NIGHT + COPIES),
    Shot("60-panel", PANEL, START, NO_HOUSES + "{" + on_entity("Lamp", SELECT) + "}", panels=SETTINGS, crop=(8, 8, 380, 704)),
    Shot("60-missing", CH60, BESIDE, MISSING, panels=SETTINGS),
]
