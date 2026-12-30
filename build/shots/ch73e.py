from .ch72 import WHOLE
from .ch72i import SIZE
from .common import Shot, State

INCLUDES = ("Editor/src/StartScreen.cpp", "#include <algorithm>\n", "#include <algorithm>\n#include <cstdlib>\n")
LIST = State("73e", program="Projects", size=SIZE, build_type="Release", changes=(INCLUDES,), setup="""static int frame = 0;
frame++;
if (frame == 1) setenv("HOME", "/tmp/reader", 1);
if (frame == 2) { m_List.Options.Order = ProjectOptions::ByTime; m_List.Options.Folder.clear(); m_List.Save(); }
if (frame == 5)
{
	m_List.Remove(Paths::Clean(Paths::ToUtf8(Paths::GetProgramFile().parent_path().parent_path().parent_path() / "Sandbox/Sandbox.vizproject")));  // Its path is long, and says where this picture was made
	m_Selected = m_List.Get().empty() ? "" : m_List.Get().front().File;
}
""")

# A PATH with only a few programs. The frame of the window is drawn with the help of bwrap on some desktops
NO_COMPILER = """if (frame == 6)
{
	const fs::path few = "/tmp/reader/few";
	fs::remove_all(few);
	fs::create_directories(few);
	for (const char* program : { "cmake", "make", "sh", "bwrap" }) if (fs::exists(fs::path("/usr/bin") / program)) fs::create_symlink(fs::path("/usr/bin") / program, few / program);
	setenv("PATH", few.c_str(), 1);
	m_Tools.Start(m_BuildOptions);
}
"""
# A project from before this chapter
OLD = """if (frame == 7)
{
	const fs::path old = "/tmp/reader/VizPsyche Projects/Duck Pond/DuckPond.vizproject";
	fs::create_directories(old.parent_path());
	std::ofstream(old) << "{ \\"name\\": \\"Duck Pond\\", \\"assets\\": \\"assets\\" }";
	m_List.Add({ old.string() });
	m_Selected = old.string();
	Open(old.string());
}
"""
PROJECTS = ("Empty: Night Walk", "First Game: Gems")

SHOTS = [
    Shot("73e-tools", LIST, None, NO_COMPILER, frame=120, seconds=5.0, crop=WHOLE, opens=PROJECTS),
    Shot("73e-update", LIST, None, OLD, frame=120, seconds=5.0, crop=WHOLE, opens=PROJECTS),
    Shot("73e-about", LIST, None, "if (frame == 7) m_About.Open();\n", frame=120, seconds=5.0, crop=WHOLE, opens=PROJECTS),
]
