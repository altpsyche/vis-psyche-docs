from .ch67e import SIZE
from .ch70d import ROOM
from .ch71f import ALL, BASE, LEAVE, PLAY, WHOLE, game
from .common import Shot

BEFORE = game("71f", LEAVE)
GAME = game("71g", LEAVE, ("Editor/src/EditorApp.cpp", "#include <imgui.h>\n", "#include <imgui.h>\n#include <imgui_internal.h>\n"))

# Options and layout stay in the user folder, so every picture sets them
FRESH = "m_Game.Options = {};\nm_Open.Inspector = true;\nif (frame == 2) m_ResetLayout = true;\n"
PANEL = BASE + FRESH + "if (frame == 20) ImGui::SetWindowFocus(m_Game.Name);\n"
PLAYED = PLAY + FRESH
BOTH = """m_Open.Inspector = false;
if (frame == 10)
{
	const ImGuiID place = ImGui::FindWindowByName(m_Viewport.Name)->DockId;
	ImGuiID left = 0, right = 0;
	ImGui::DockBuilderSplitNode(place, ImGuiDir_Right, 0.5f, &right, &left);
	ImGui::DockBuilderDockWindow(m_Viewport.Name, left);
	ImGui::DockBuilderDockWindow(m_Game.Name, right);
	ImGui::DockBuilderFinish(place);
}
"""

SHOTS = [
    Shot("71g-before", BEFORE, ROOM, PLAY, frame=200, crop=WHOLE),
    Shot("71g-play", GAME, ROOM, PLAYED, frame=200, crop=WHOLE),
    Shot("71g-free", GAME, ROOM, PLAYED + "if (frame == 150) m_Game.ReleaseInput();\n", frame=200, crop=WHOLE),
    Shot("71g-whole", GAME, ROOM, PLAYED + "if (frame == 100) ToggleWhole();\n", frame=200, crop=(0, 0, 1280, 500)),
    Shot("71g-shape", GAME, ROOM, PANEL + "m_Game.Options.Screen = 3;\nm_Game.Options.ShowNumbers = true;\n", frame=90, seconds=3.0, crop=WHOLE),
    Shot("71g-both", GAME, ROOM, PLAYED + BOTH, frame=200, crop=WHOLE),
    Shot("71g-preview", GAME, ROOM, BASE + FRESH + 'if (frame == 20) select(find("Camera"));\n', frame=90, crop=WHOLE),
    Shot("71g-options", GAME, ROOM, BASE + FRESH + 'm_ShowPreferences = true; m_Preferences.m_Page = "Game View";', frame=60, crop=ALL),
]
