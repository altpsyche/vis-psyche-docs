from .ch69 import CODE
from .ch71f import LEAVE
from .ch72i import SIZE
from .common import Shot, State

INCLUDES = ("Editor/src/EditorApp.cpp", "#include <algorithm>\n", "#include <algorithm>\n#include <fstream>\n#include <iterator>\n")
EDITOR = State("73b", program="Editor", size=SIZE, build_type="Release", setup=CODE, changes=(LEAVE, INCLUDES))

# Two of the usual actions next to the one of the template, and code that asks for an action which nobody has
OPEN = """if (frame == 2)
{
	m_Project.m_Actions.m_Document.Actions.push_back(m_Project.m_Actions.m_Usual[1]);
	m_Project.m_Actions.m_Document.Actions.push_back(m_Project.m_Actions.m_Usual[2]);
	(void)m_Project.m_Actions.m_Document.Save();
	const std::filesystem::path file = VizEngine::Paths::GetProjectFile().parent_path() / "src/GemHunt.cpp";
	std::ifstream stream(file);
	std::string text(std::istreambuf_iterator<char>(stream), {});
	stream.close();
	const std::string move = "GetActions().GetVector(\\"Move\\");\\n";
	text.insert(text.find(move) + move.size(), "\\t\\tif (Engine::Get().GetActions().IsPressed(\\"Hop\\")) VP_INFO(\\"Hop\\");\\n");
	std::ofstream(file) << text;
}
if (frame == 8) { m_Project.m_IsOpen = true; m_Project.m_Panel.m_Page = "Actions"; }
if (frame >= 8 && frame < 12) { ImGui::SetWindowPos("Project Settings", ImVec2(236.0f, 100.0f)); ImGui::SetWindowSize("Project Settings", ImVec2(810.0f, 500.0f)); }
if (frame > 12) mouse.AddMousePosEvent(1260.0f, 300.0f);
"""
PRESS = """if (frame == 20) m_Project.m_Actions.AddBinding(0, { "up", "down", "left", "right" });
if (frame == 22) m_Project.m_Actions.SetControl(*m_Project.m_Actions.m_Waiting, "I");
if (frame == 24) m_Project.m_Actions.SetControl(*m_Project.m_Actions.m_Waiting, "K");
"""
TEST = """if (frame == 20) { m_Project.m_Actions.m_IsTesting = true; m_Project.m_Actions.m_Test.Load(VizEngine::Paths::Resolve("assets/input.json")); }
"""
NAME = """if (frame == 100) m_Project.m_Actions.m_New = 0;
if (frame == 110) mouse.AddInputCharactersUTF8("Walk");
"""
WINDOW = (236, 100, 810, 500)
GEMS = ("First Game: Gem Hunt",)

SHOTS = [
    Shot("73b-actions", EDITOR, None, OPEN, frame=60, seconds=5.0, crop=WINDOW, opens=GEMS),
    Shot("73b-press", EDITOR, None, OPEN + PRESS, frame=60, seconds=5.0, crop=WINDOW, opens=GEMS),
    Shot("73b-test", EDITOR, None, OPEN + TEST, frame=60, keys="58:W 58:D 58:Space", crop=WINDOW, opens=GEMS),
    Shot("73b-code", EDITOR, None, OPEN + NAME, frame=130, seconds=6.0, crop=WINDOW, opens=GEMS),
]
