from .common import EDITOR, Shot, State

SIZE = (1280, 720)

# With changes that are not saved, the editor would not let the tool close its window
FINAL = State("67e", program="Editor", size=SIZE, build_type="Release", setup="m_SceneFiles.m_CanQuit = true;",
              changes=((EDITOR, "#include <imgui.h>\n", "#include <VizEngine/Core/SceneFile.h>\n#include <imgui.h>\n"),))

COUNT = "static int frame = 0; frame++; ImGuiIO& mouse = ImGui::GetIO(); (void)mouse;\n"

# As if the user had flown a little, and had chosen the command
CHANGE = COUNT + """if (frame == 8)
{
	m_Viewport.m_Camera.Place.Position += glm::vec3(1.5f, 0.6f, 0.0f);
	MoveSceneCamera(Engine::Get().GetSceneRuntime().GetScene(), m_Viewport.GetCameraPlace());
	m_SceneFiles.m_MayHaveChanged = true;
}
"""

# The file of the lamp has another name
REFUSED = COUNT + """if (frame == 8)
{
	auto& runtime = Engine::Get().GetSceneRuntime();
	std::string text = VizEngine::WriteSceneText(runtime.GetScene());
	text.replace(text.find("prefabs/lamp.prefab"), 19, "prefabs/lamp2.prefab");
	runtime.RestoreScene(text, runtime.GetScenePath());
}
if (frame > 12) mouse.AddMousePosEvent(1200.0f, 10.0f);
"""


def show(popup, code=""):
    return f"if (frame == 20) {{ m_SceneFiles.Show(SceneFiles::Popup::{popup}); {code} }}"


SEARCH = ('ImFormatString(m_SceneFiles.m_Search.InputBuf, IM_ARRAYSIZE(m_SceneFiles.m_Search.InputBuf), "str");'
          " m_SceneFiles.m_Search.Build();")

SHOTS = [
    Shot("67e-menu", FINAL, None, CHANGE + """if (frame > 20) mouse.AddMousePosEvent(20.0f, 10.0f);
if (frame == 25) mouse.AddMouseButtonEvent(0, true);
if (frame == 27) mouse.AddMouseButtonEvent(0, false);""", frame=60),
    Shot("67e-question", FINAL, None, CHANGE + "if (frame == 20) m_SceneFiles.WhenSaved([] {});", frame=60, seconds=3.0),
    Shot("67e-new", FINAL, None, COUNT + "if (frame == 8) m_SceneFiles.New();", frame=60),
    Shot("67e-saveas", FINAL, None, COUNT + "if (frame == 8) m_SceneFiles.New();\n" + show("SaveAs", 'm_SceneFiles.m_Name = "sandbox";'), frame=60, seconds=3.0, crop=(320, 100, 640, 400)),
    Shot("67e-open", FINAL, None, COUNT + show("Open", SEARCH), frame=60, seconds=3.0, crop=(320, 100, 640, 480)),
    Shot("67e-refused", FINAL, None, REFUSED, frame=120, seconds=4.0, crop=(640, 0, 640, 200)),
]
