from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT, drag
from .ch70c import INCLUDE, LINKS
from .common import Shot, State, View


def street(chapter, size=SIZE):
    return State(chapter, program="Editor", size=size, build_type="Release", setup=START, changes=(QUIT, INCLUDE, LINKS,
        ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))


BEFORE, STREET, HIGH = street("71b"), street("71c"), street("71c", (1280, 830))

BASE = CODE + """m_Viewport.Options.ShowShapes = false;
"""
# Not before the scene is there, or loading takes it back
NOON = 'if (frame == 12) scene.GetRegistry().get<VizEngine::Atmosphere>(find("Environment")).Hour = 12.0f;\n'
MARKS = BASE + """
const auto mark = [&](Mark which, entt::entity entity) { m_Visibility.Switch(which, scene, { entity }); };
(void)mark;
"""
BEHIND = View((-17.0, 9.5, 2.0), (0.0, 3.0, 3.2), 50.0)
LAMP = View((0.8, 3.0, -4.0), (-2.6, 2.6, 3.5), 45.0)
WHOLE = (0, 0, 1280, 538)


def scroll(pixels):
    """The lines of the tree are in a window of their own."""
    return f"""for (ImGuiWindow* window : ImGui::GetCurrentContext()->Windows)
	if (frame > 20 && std::string(window->Name).starts_with("Hierarchy/")) ImGui::SetScrollY(window, {pixels}.0f);
"""


SHOTS = [
    Shot("71c-before", BEFORE, BEHIND, BASE + NOON, frame=60, crop=WHOLE),
    Shot("71c-hidden", STREET, BEHIND, MARKS + NOON + 'if (frame == 12) mark(Mark::Hidden, find("Left House 2"));\n', frame=60, crop=WHOLE),
    Shot("71c-below", STREET, None, MARKS + scroll(195) + """if (frame == 12)
{
	open("Left Pavement");
	open("Right Pavement");
	mark(Mark::Hidden, scene.GetChildren(find("Left Pavement"))[1]);
	mark(Mark::Hidden, find("Right Pavement"));
}
""", frame=60, crop=(0, 20, 290, 518)),
    Shot("71c-only", STREET, LAMP, MARKS + """if (frame == 12) select(find("Left Lamp 2"));
if (frame == 14) m_Visibility.Isolate(scene, { find("Left Lamp 2") });
""", frame=60, crop=WHOLE),
    Shot("71c-lock", STREET, None, MARKS + scroll(0) + 'if (frame == 12) mark(Mark::Locked, find("Road"));\n' + drag(560, 370, 900, 440)
        + "if (frame == 40) mouse.AddMouseButtonEvent(0, false);\n", frame=70, crop=WHOLE),
    Shot("71c-statistics", HIGH, None, MARKS + """m_Open.Statistics = true;
if (frame == 12) { select(find("Left House 1")); mark(Mark::Hidden, find("Right House 1")); mark(Mark::Locked, find("Road")); }
if (frame == 10) ImGui::DockBuilderDockWindow("Statistics", 0);
if (ImGuiWindow* window = ImGui::FindWindowByName("Statistics"); window && frame > 10)
{
	window->StateStorage.SetInt(window->GetID("CPU"), 0);  // Or the picture would be too high
	ImGui::SetWindowPos(window, ImVec2(300.0f, 20.0f));
	ImGui::SetWindowSize(window, ImVec2(420.0f, 810.0f));
}
""", frame=60, seconds=2.0, crop=(300, 20, 420, 810)),
]
