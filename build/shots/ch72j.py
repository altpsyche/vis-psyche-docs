from .ch69 import CODE
from .ch71f import LEAVE
from .ch72 import WHOLE
from .ch72i import SIZE
from .common import Shot, State, WINDOW

EDITOR = State("72j", program="Editor", size=SIZE, build_type="Release", setup=CODE,
               changes=(LEAVE, ("Editor/src/EditorApp.cpp", "#include <algorithm>\n", "#include <algorithm>\n#include <fstream>\n#include <iterator>\n")))
GEMS = ("First Game: Gems",)

# A line without its semicolon, as if somebody had saved it
MISTAKE = """if (frame == 1)
{
	const std::filesystem::path file = VizEngine::Paths::GetProjectFile().parent_path() / "src/Gems.cpp";
	std::ifstream stream(file);
	std::string text(std::istreambuf_iterator<char>(stream), {});
	stream.close();
	text.erase(text.find(';', text.find("float Limit")), 1);
	std::ofstream(file) << text;
}
"""
# The first build takes about ten seconds. Then W is held, until the ball has reached the gem in the middle.
# The build does not always end at the same frame, so `keys` is no help here
PLAYED = State("72j", program="Editor", size=SIZE, build_type="Release", setup=CODE, changes=(*EDITOR.changes,
    (WINDOW, '#include "GLFWManager.h"\n', '#include "GLFWManager.h"\n#include <cstdlib>\nextern "C" void _glfwInputKey(GLFWwindow* window, int key, int scancode, int action, int mods);\n'),
    (WINDOW, "glfwPollEvents();", """glfwPollEvents();
        static bool isDown = false;
        const bool wantsDown = std::getenv("CAPTURE_HOLD_W");
        if (wantsDown != isDown) _glfwInputKey(m_Window, GLFW_KEY_W, 0, wantsDown ? GLFW_PRESS : GLFW_RELEASE, 0);
        isDown = wantsDown;""")))
PLAY = """static int built = 0;
if (!m_Code.IsWorking() && VizEngine::ComponentRegistry::Find("Ball")) built++;
if (built == 30) Play();
if (built == 20) ImGui::SetWindowFocus("Console");  // Play() gives the input to the game afterwards
static double begin = 0.0;
if (built == 60) begin = ImGui::GetTime();
if (built == 60) setenv("CAPTURE_HOLD_W", "1", 1);
if (built > 60 && ImGui::GetTime() > begin + 1.0) unsetenv("CAPTURE_HOLD_W");
"""

SHOTS = [
    Shot("72j-build", EDITOR, None, frame=60, seconds=3.0, crop=WHOLE, opens=GEMS),
    Shot("72j-error", EDITOR, None, MISTAKE + "mouse.AddMousePosEvent(300.0f, 612.0f);\n", frame=60, seconds=25.0, crop=WHOLE, opens=GEMS),
    Shot("72j-play", PLAYED, None, PLAY, frame=60, seconds=22.0, crop=WHOLE, opens=GEMS),
]
