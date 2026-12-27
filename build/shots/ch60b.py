from .ch58c import START
from .ch52 import on_entity
from .ch56b import SETTINGS
from .ch58 import OPEN, SELECT
from .ch60 import COPIES, NIGHT, SETUP
from .common import GUI, Shot, State, View


def scrolled(where):
    """The panel with this height of the line "Selected". 0 puts it at the top."""
    return OPEN + ((GUI, "ImGui::TextV(fmt, args);",
                    f'if (std::string(fmt) == "Selected: %s") ImGui::SetScrollHereY({where}f);\n\t\tImGui::TextV(fmt, args);'),)


CH60B = State("60b", setup=SETUP)
PANEL = State("60b", setup=SETUP, changes=scrolled("0.0"))
LIST = State("60b", setup=SETUP, changes=scrolled("0.95"))
CROP = (8, 8, 380, 330)
BESIDE = View((-1.0, 3.2, -15.5), (4.3, 0.4, 0.0), 45.0)   # with room for the panel

# The first lamp of the scene gets another light, as if somebody had used the inspector
BLUE = """
static bool captureBlue = false;
if (!captureBlue)
{
    captureBlue = true;
    entt::entity captureRoot = entt::null;
    for (auto [copy, transform, prefab] : m_Scene.GetRegistry().view<VizEngine::Transform, VizEngine::PrefabCopy>().each())
        if (transform.Position.z < -5.0f && transform.Position.x > 0.0f) captureRoot = copy;
    for (entt::entity part : m_Scene.GetChildren(captureRoot))
        m_Scene.GetRegistry().get<VizEngine::PointLight>(part).Diffuse = glm::vec3(1.0f, 6.0f, 20.0f);
    CAPTURE_APPLY
}
"""

# The file is as before afterwards, because the next picture uses it too
APPLY = """
    const auto captureFile = VizEngine::Paths::Resolve("assets/prefabs/lamp.prefab");
    auto captureOther = captureFile;
    captureOther += ".old";
    std::filesystem::copy_file(captureFile, captureOther, std::filesystem::copy_options::overwrite_existing);
    VizEngine::ApplyToPrefab(m_Scene, captureRoot);
    std::filesystem::rename(captureOther, captureFile);
"""

LAMPS = """
static bool captureLamps = false;
if (!captureLamps)
{
    captureLamps = true;
    const entt::entity copy = VizEngine::AddPrefab(m_Scene, "assets/prefabs/lamps.prefab");
    m_Scene.GetRegistry().get<VizEngine::Transform>(copy).Position = glm::vec3(-1.15f, 0.4f, -7.5f);
}
"""


def lamps(select):
    return NIGHT + LAMPS + "{" + on_entity("Middle", select) + "}"


SHOTS = [
    Shot("60b-before", CH60B, START, NIGHT + COPIES + BLUE.replace("CAPTURE_APPLY", "")),
    Shot("60b-after", CH60B, START, NIGHT + COPIES + BLUE.replace("CAPTURE_APPLY", APPLY)),
    Shot("60b-nested", LIST, BESIDE, lamps(SELECT), panels=SETTINGS),
    Shot("60b-panel-part", PANEL, START, lamps("m_SelectedObject = m_Scene.GetChildren(entity)[0];"), panels=SETTINGS, crop=CROP),
    Shot("60b-panel-root", PANEL, START, on_entity("Lamp Pivot", SELECT + " registry.get<Spin>(entity).Speed = 2.0f;"),
         panels=SETTINGS, crop=CROP),
]
