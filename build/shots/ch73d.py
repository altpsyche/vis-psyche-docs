from .ch69 import CODE
from .ch71f import LEAVE
from .ch72i import SIZE
from .ch73 import SIZES
from .ch73c import INCLUDES
from .common import Shot, State

TOOLS = ("Editor/src/EditorApp.cpp", "#include <algorithm>\n", "#include \"Core/PackTools.h\"\n#include <algorithm>\n#include <fstream>\n#include <iterator>\n")
EDITOR = State("73d", program="Editor", size=SIZE, build_type="Release", setup=CODE, changes=(LEAVE, INCLUDES, TOOLS))
# The size of the window of the game
SMALL = State("73d", program="Editor", size=(1000, 600), build_type="Release", setup=CODE, changes=EDITOR.changes)
WINDOW = (236, 60, 810, 560)

PLACE = """if (frame >= 8) for (const char* window : { "Export", "Pack File" })
	{ ImGui::SetWindowPos(window, ImVec2(236.0f, 60.0f)); ImGui::SetWindowSize(window, ImVec2(810.0f, 560.0f)); }
"""
EXPORT = """if (frame == 8) m_Export.m_IsOpen = true;
if (frame == 20) m_Export.Start(false);
const ExportResult& result = m_Export.m_Export.GetResult();
const bool isDone = m_Export.m_Export.GetState() == ExportState::Done;
"""
# Once, as the button does it
SHOW = """static bool s_IsShown = false;
if (isDone && !s_IsShown)
{
	s_IsShown = true;
	%s
	m_Export.m_IsOpen = false;
	m_Export.ShowPack(result.Pack);
}
"""
# One letter of the scene of the game
DAMAGE = """std::fstream pack(result.Pack, std::ios::binary | std::ios::in | std::ios::out);
	std::string data(std::istreambuf_iterator<char>(pack), {});
	pack.seekp(static_cast<std::streamoff>(data.rfind("\\"Entities\\"")));
	pack << "'";
	pack.close();"""
# The second pack has another material for the ball. The finished game takes the picture instead of the editor
GAME = """if (isDone)
{
	const std::filesystem::path update = result.Folder.parent_path() / "update";
	std::filesystem::create_directories(update / "assets/materials");
	std::ofstream(update / "assets/materials/ball.material") << "{ \\"baseColor\\": [0.1, 0.35, 1.0, 1.0], \\"metallic\\": 0.0, \\"roughness\\": 0.25 }";
	std::filesystem::path extra = result.Pack;
	if (!PackFolder(update, extra.replace_extension(".1.pack")).empty()) std::_Exit(1);
	setenv("CAPTURE_SECONDS", "2", 1);
	const int code = std::system(("'" + result.Program.string() + "'").c_str());
	std::_Exit(code ? 1 : 0);
}
"""
GEMS = ("First Game: Gems",)

SHOTS = [
    Shot("73d-export", EDITOR, None, EXPORT + PLACE, frame=120, seconds=30.0, crop=WINDOW, opens=GEMS),
    Shot("73d-folder", EDITOR, None, EXPORT + SHOW % "" + PLACE, frame=120, seconds=30.0, crop=WINDOW, opens=GEMS),
    Shot("73d-damaged", EDITOR, None, EXPORT + SHOW % DAMAGE + PLACE, frame=120, seconds=30.0, crop=WINDOW, opens=GEMS),
    Shot("73d-game", SMALL, None, SIZES + EXPORT + GAME, frame=60, seconds=50.0, opens=GEMS),
]
