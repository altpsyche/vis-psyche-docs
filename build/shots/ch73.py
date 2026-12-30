from .ch69 import CODE
from .ch71f import LEAVE
from .ch72 import WHOLE
from .ch72i import SIZE
from .common import Shot, State

INCLUDES = ("Editor/src/EditorApp.cpp", "#include <algorithm>\n", "#include <algorithm>\n#include <cstdlib>\n#include <fstream>\n#include <VizEngine/Core/Image.h>\n")
EDITOR = State("73", program="Editor", size=SIZE, build_type="Release", setup=CODE, changes=(LEAVE, INCLUDES))
# The size of the window of the game
SMALL = State("73", program="Editor", size=(1000, 600), build_type="Release", setup=CODE, changes=EDITOR.changes)
WINDOW = (236, 146, 810, 450)
TOP = (236, 146, 810, 300)

# The page has the path of the user folder, so it is one of the reader and not of this computer
OPEN = """const std::filesystem::path project = VizEngine::Paths::GetProjectFile().parent_path();
if (frame == 8) { m_Project.m_IsOpen = true; m_Project.m_Panel.m_Page = "%s"; }
if (frame == 20)
{
	setenv("XDG_DATA_HOME", "/tmp/reader/.local/share", 1);
	std::filesystem::create_directories("/tmp/reader/.local/share/VizPsyche/Gems");
}
"""
ICON = """if (frame == 2)
{
	VizEngine::Image icon;
	icon.Width = icon.Height = 64;
	icon.Pixels.assign(64 * 64 * 4, 200);
	(void)icon.Write(project / "assets/icon.png");
	m_Project.m_Document.Settings.Icon = "assets/icon.png";
	m_Project.Save();
}
"""
SIZES = """if (frame == 2)
{
	auto& window = m_Project.m_Document.Settings.Window;
	window.Title = "The Pond";
	window.Width = 1000;
	window.Height = 600;
	m_Project.Save();
}
"""
# The other project of the list, after somebody has changed its file
SAME = """if (frame == 2) std::ofstream(project.parent_path() / "Duck Pond/DuckPond.vizproject")
	<< "{ \\"name\\": \\"Duck Pond\\", \\"assets\\": \\"assets\\", \\"startScene\\": \\"assets/scenes/main.scene\\", \\"userFolder\\": \\"Gems\\" }\\n";
"""
# When the game is built, the player starts, and it takes the picture instead of the editor
PLAYER = """static int built = 0;
if (!m_Code.IsWorking() && VizEngine::ComponentRegistry::Find("Ball") && ++built == 10)
{
	setenv("CAPTURE_SECONDS", "2", 1);
	const std::string player = (VizEngine::Paths::GetProgramFile().parent_path() / "Player").string();
	const int result = std::system(("'" + player + "' '" + (project / "build/editor/Gems.paths.json").string() + "'").c_str());
	std::_Exit(result ? 1 : 0);
}
"""
GEMS = ("First Game: Gems",)

SHOTS = [
    Shot("73-general", EDITOR, None, OPEN % "General" + ICON, frame=60, crop=WINDOW, opens=GEMS),
    Shot("73-window", EDITOR, None, OPEN % "Window" + SIZES, frame=60, crop=TOP, opens=GEMS),
    Shot("73-folder", EDITOR, None, OPEN % "General" + SAME, frame=60, crop=TOP, opens=("First Game: Duck Pond",) + GEMS),
    Shot("73-player", SMALL, None, OPEN % "Window" + SIZES + PLAYER, frame=60, seconds=40.0, opens=GEMS),
]
