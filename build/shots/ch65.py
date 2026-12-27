from .ch58c import START
from .ch56b import SETTINGS
from .ch58 import CLOSED
from .common import NO_OUTLINE, SANDBOX, Shot, State, View

CHAPTER = State("65", setup=NO_OUTLINE)
STOPPED = State("65", setup=NO_OUTLINE, changes=(
    (SANDBOX, "RegisterComponents();\n\t\tAddSystems();",
     "RegisterComponents();\n\t\tAddSystems();\n\t\tGetRuntime().SetRunning(false);"),))
PANEL = State("65", setup=NO_OUTLINE, changes=(CLOSED,
    (SANDBOX, 'section("Systems", &Sandbox::DrawSystems);', 'section("Systems", &Sandbox::DrawSystems, true);')))


def once(number, code):
    """C++ that runs in one frame only. The first one is 1."""
    return f"{{ static int number = 0; if (++number == {number}) {{ {code} }} }}\n"


STREET = once(1, 'GetRuntime().SwitchScene("assets/scenes/street.scene");')

SWITCHED_OFF = """
for (VizEngine::System& system : GetRuntime().GetSystems())
    if (system.Name == "Spin" || system.Name == "Hover" || system.Name == "Blink" || system.Name == "Look At")
        system.Enabled = false;
"""

# What happens at the start of the program if the file has another name. Afterwards, the lamp moves out of the sphere
FILE = 'const auto file = VizEngine::Paths::Resolve("assets/prefabs/lamp.prefab"); auto other = file; other += ".away"; '
MISSING = once(1, FILE + """
    std::filesystem::rename(file, other);
    VizEngine::Assets::LoadPrefab("assets/prefabs/lamp.prefab");
    GetRuntime().SwitchScene(GetRuntime().GetScenePath());""") + once(2, FILE + """
    for (auto [copy, transform, prefab] : m_Scene.GetRegistry().view<VizEngine::Transform, VizEngine::PrefabCopy>().each())
        if (VizEngine::IsPrefabMissing(m_Scene, copy)) transform.Position = glm::vec3(1.6f, 0.0f, -7.5f);
    std::filesystem::rename(other, file);""")
BESIDE = View((0.4, 3.4, -14.5), (0.2, 0.9, 0.0), 45.0)

UPPER = (0, 0, 960, 640)  # less of the cobblestones, so that the file is not too large

SHOTS = [
    Shot("65-systems", PANEL, START, setup=SWITCHED_OFF, panels=SETTINGS, crop=(8, 8, 380, 600), seconds=2.0),
    Shot("65-running", CHAPTER, START, frame=181),
    Shot("65-stopped", STOPPED, START, frame=181),
    Shot("65-sandbox", CHAPTER, START, crop=UPPER),
    Shot("65-street", CHAPTER, None, setup=STREET, frame=10, crop=UPPER),
    Shot("65-missing-prefab", CHAPTER, BESIDE, setup=MISSING, frame=10),
]
