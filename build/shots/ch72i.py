from .ch69 import CODE
from .ch72 import WHOLE
from .common import Shot, State

SIZE = WHOLE[2:]
STREET = (("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene"),)
INCLUDES = ("Editor/src/StartScreen.cpp", "#include <algorithm>\n", "#include <algorithm>\n#include <cstdlib>\n#include <fstream>\n")
LIST = State("72i", program="Projects", size=SIZE, build_type="Release", changes=(*STREET, INCLUDES), setup="""static int frame = 0;
frame++;
if (frame == 1) setenv("HOME", "/tmp/reader", 1);
if (frame == 2) { m_List.Options.Order = ProjectOptions::ByTime; m_List.Options.Folder.clear(); m_List.Save(); }
""")
FIRST = State("72i", program="Editor", size=SIZE, build_type="Release", changes=STREET, setup=CODE)

# A project that was moved to another place
OLD = """if (frame == 5)
{
	const fs::path old = "/tmp/reader/projects/Old Idea/OldIdea.vizproject";
	fs::create_directories(old.parent_path());
	std::ofstream(old) << "{ \\"name\\": \\"Old Idea\\" }";
	m_List.Add({ old.string() });
	fs::remove(old);
	m_List.Remove(Paths::Clean(Paths::ToUtf8(Paths::GetProgramFile().parent_path().parent_path().parent_path() / "Sandbox/Sandbox.vizproject")));  // Its path is long, and says where this picture was made
	m_List.SwitchStar("/tmp/reader/VizPsyche Projects/Gems/Gems.vizproject");
	m_Selected = m_List.Get().front().File;
}
"""
NEW = """if (frame == 10 || frame == 14) for (const ImGuiKey key : { ImGuiMod_Ctrl, ImGuiKey_N }) ImGui::GetIO().AddKeyEvent(key, frame == 10);
if (frame == 5) m_Name = "Duck Pond";
if (frame == 20) m_Template = 1;
"""
PROJECTS = ("Sandbox", "Empty: Night Walk", "DuckDuckRun", "First Game: Gems")

SHOTS = [
    Shot("72i-projects", LIST, None, OLD, frame=60, crop=WHOLE, opens=PROJECTS),
    Shot("72i-new", LIST, None, OLD + NEW, frame=60, crop=WHOLE, opens=PROJECTS),
    Shot("72i-first", FIRST, None, frame=90, seconds=3.0, crop=WHOLE, opens=("First Game: Gems",)),
]
