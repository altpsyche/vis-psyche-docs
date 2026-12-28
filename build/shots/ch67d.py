from .common import Shot, State
from .ch67c import SIZE, WINDOW, page

BEFORE = State("67c", program="Editor", size=SIZE, build_type="Release")
FINAL = State("67d", program="Editor", size=SIZE, build_type="Release")

LOOK = page("Appearance")
LOOK_WINDOW = {"Preferences": (290, 90, 700, 420)}

# A theme of the user, as Copy and the pickers would write it
FOREST = """static bool isWritten = false;
if (!isWritten)
{
	Theme forest;
	forest.Background = { 0.04f, 0.08f, 0.06f };
	forest.Panel = { 0.07f, 0.13f, 0.10f };
	forest.Popup = { 0.09f, 0.16f, 0.12f };
	forest.Field = { 0.12f, 0.21f, 0.16f };
	forest.Button = forest.Line = { 0.16f, 0.28f, 0.21f };
	WriteTheme(m_Appearance.m_Files.GetFile("forest"), forest);
	isWritten = true;
}
m_Appearance.Options.Theme = "forest";
m_Appearance.Options.OwnAccent = true;
m_Appearance.Options.Accent = { 0.95f, 0.55f, 0.2f };"""

# The console on the left. Then the mouse opens the menu
DEBUG = """static int frame = 0;
if (++frame == 3)
{
	const char* places = "[Docking][Data]\\nDockSpace ID=0xA0CE3128 Window=0x1BBC0F80 Pos=0,21 Size=1280,699 Split=X\\n"
		"  DockNode ID=0x00000001 Parent=0xA0CE3128 SizeRef=520,699 Selected=0xEA83D666\\n"
		"  DockNode ID=0x00000002 Parent=0xA0CE3128 SizeRef=758,699 CentralNode=1 Selected=0xC450F867\\n"
		"[Window][Viewport]\\nDockId=0x00000002,0\\n\\n[Window][Console]\\nDockId=0x00000001,0\\n\\n";
	WriteLayout(m_Layouts.m_Files.GetFile("Debug"), { OpenPanels(), places });
	m_Layouts.m_Next = Layout{ OpenPanels(), places };
	m_Layouts.Options.Current = "Debug";
}
ImGuiIO& mouse = ImGui::GetIO();
if (frame > 10) mouse.AddMousePosEvent(115.0f, frame < 20 ? 10.0f : 98.0f);
if (frame == 13) mouse.AddMouseButtonEvent(0, true);
if (frame == 15) mouse.AddMouseButtonEvent(0, false);"""

SHOTS = [
    Shot("67d-before", BEFORE, None, page("Camera"), panels=WINDOW, frame=30),
    Shot("67d-dark", FINAL, None, LOOK, panels=LOOK_WINDOW, frame=30),
    Shot("67d-light", FINAL, None, LOOK + ' m_Appearance.Options.Theme = "light";', panels=LOOK_WINDOW, frame=30),
    Shot("67d-contrast", FINAL, None, LOOK + ' m_Appearance.Options.Theme = "high contrast";', panels=LOOK_WINDOW, frame=30),
    Shot("67d-appearance", FINAL, None, LOOK + "\n" + FOREST, panels=LOOK_WINDOW, frame=30),
    Shot("67d-scale", FINAL, None, "m_Appearance.Options.Scale = 2.0f;", frame=30, crop=(0, 0, 640, 400)),
    Shot("67d-layouts", FINAL, None, DEBUG, frame=60),
]
