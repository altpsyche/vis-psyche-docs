from .common import GUI, M_TURN, SANDBOX, Shot, State, View

# The timer runs out in the first frames, so that the panel shows a frame rate
CH26 = State("26", setup=M_TURN + " if (m_FrameCount == 1) m_FpsUpdateTimer = 0.5f;")
SCENE_26 = View((-1.0, 6.5, -10.5), (0.6, -0.6, 0.6))

# Temporary: show the two ImGui flags in the panel, and open the Camera Pos field for typing
FLAGS = (GUI, "	void UIManager::Text(", """	VizEngine_API void ShowCaptureFlags()
	{
		ImGui::Text("WantCaptureKeyboard: %s", ImGui::GetIO().WantCaptureKeyboard ? "true" : "false");
	}

	void UIManager::Text(""")
SHOW_FLAGS = (SANDBOX, 'uiManager.Text("Press F1 to toggle");',
              'uiManager.Text("Press F1 to toggle");\n			VizEngine::ShowCaptureFlags();')
DECLARE = (SANDBOX, "class Sandbox : public", "namespace VizEngine { VizEngine_API void ShowCaptureFlags(); }\n\nclass Sandbox : public")
TYPE = (GUI, "return ImGui::DragFloat3(label, ",
        """static int frame = 0;
		if (std::string(label) == "Camera Pos" && ++frame == 2) ImGui::SetKeyboardFocusHere();
		return ImGui::DragFloat3(label, """)
CH26_IDLE = State("26", changes=(FLAGS, SHOW_FLAGS, DECLARE), setup=CH26.setup)
CH26_TYPING = State("26", changes=(FLAGS, SHOW_FLAGS, DECLARE, TYPE), setup=CH26.setup)
PANELS = {"Engine Stats": (12, 12, 250, 150), "Scene Controls": (12, 540, 330, 165)}

SHOTS = [
    Shot("26-engine-stats", CH26, SCENE_26, "", {"Engine Stats": (12, 12, 250, 135)}),
    Shot("26-field-idle", CH26_IDLE, SCENE_26, "", PANELS),
    Shot("26-field-typing", CH26_TYPING, SCENE_26, "", PANELS),
]
