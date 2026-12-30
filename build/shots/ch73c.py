from .ch69 import CODE
from .ch71f import LEAVE
from .ch72i import SIZE
from .ch73 import SIZES
from .common import Shot, State

INCLUDES = ("Editor/src/EditorApp.cpp", "#include <algorithm>\n", "#include <algorithm>\n#include <cstdlib>\n#include <filesystem>\n")
EDITOR = State("73c", program="Editor", size=SIZE, build_type="Release", setup=CODE, changes=(LEAVE, INCLUDES))
# The size of the window of the game
SMALL = State("73c", program="Editor", size=(1000, 600), build_type="Release", setup=CODE, changes=EDITOR.changes)
WINDOW = (236, 60, 810, 560)

OPEN = """const std::filesystem::path project = VizEngine::Paths::GetProjectFile().parent_path();
if (frame == 8) m_Export.m_IsOpen = true;
if (frame >= 8 && frame < 12) { ImGui::SetWindowPos("Export", ImVec2(236.0f, 60.0f)); ImGui::SetWindowSize("Export", ImVec2(810.0f, 560.0f)); }
"""
GONE = "if (frame == 20) std::filesystem::remove(project / \"assets/materials/gem.material\");\n"
EXPORT = """if (frame == 20) { m_Export.m_Options.Zip = %s; m_Export.Start(false); }
"""
# The finished game takes the picture instead of the editor
GAME = """if (m_Export.m_Export.GetState() == ExportState::Done)
{
	setenv("CAPTURE_SECONDS", "2", 1);
	const int result = std::system(("'" + m_Export.m_Export.GetResult().Program.string() + "'").c_str());
	std::_Exit(result ? 1 : 0);
}
"""
GEMS = ("First Game: Gems",)

SHOTS = [
    Shot("73c-window", EDITOR, None, OPEN, frame=120, seconds=4.0, crop=WINDOW, opens=GEMS),
    Shot("73c-missing", EDITOR, None, OPEN + GONE, frame=120, seconds=5.0, crop=WINDOW, opens=GEMS),
    Shot("73c-done", EDITOR, None, OPEN + EXPORT % "true", frame=120, seconds=30.0, crop=WINDOW, opens=GEMS),
    Shot("73c-game", SMALL, None, OPEN + SIZES + EXPORT % "false" + GAME, frame=60, seconds=50.0, opens=GEMS),
]
