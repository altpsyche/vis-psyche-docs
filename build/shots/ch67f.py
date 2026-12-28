from .ch67c import page
from .ch67e import CHANGE, COUNT, SIZE
from .common import EDITOR, Shot, State

# The pictures share one user folder. The copy of the last picture is no crash
START = """m_SceneFiles.m_CanQuit = true;
static bool isFirst = true;
if (std::exchange(isFirst, false) && std::exchange(m_SceneFiles.m_HasRecovery, false)) m_SceneFiles.m_Recovery.Clear();
"""

# With changes that are not saved, or a question without an answer, the editor would not let the tool close its window
FINAL = State("67f", program="Editor", size=SIZE, build_type="Release", setup=START,
              changes=((EDITOR, "#include <imgui.h>\n", "#include <VizEngine/Core/SceneFile.h>\n#include <imgui.h>\n"),
                       ("Editor/src/SceneFiles.cpp", "if (WaitsForAnswer()) return false;", "")))

# As after a start: the scene without the change, and a copy from three minutes ago. The tool has just made
# the scene file, so that one gets an older time too
CRASH = "static std::string saved;\n" + CHANGE + """if (frame == 7) saved = VizEngine::WriteSceneText(Engine::Get().GetSceneRuntime().GetScene());
if (frame == 20)
{
	auto& files = m_SceneFiles;
	files.m_Document.Compare();
	files.m_Recovery.Write(files.m_Document);
	const auto age = [](const std::filesystem::path& file, int minutes)
	{
		std::filesystem::last_write_time(file, std::filesystem::file_time_type::clock::now() - std::chrono::minutes(minutes));
	};
	age(files.m_Recovery.m_File, 3);
	age(VizEngine::Paths::Resolve(files.m_Document.GetPath()), 60);
	files.m_HasRecovery = files.m_Recovery.Find();
	Engine::Get().GetSceneRuntime().RestoreScene(saved, files.m_Document.GetPath());
}
"""

OUTSIDE = CHANGE + "if (frame == 20) m_SceneFiles.m_ChangedPath = m_SceneFiles.m_Document.GetPath();"

SHOTS = [
    Shot("67f-recovery", FINAL, None, CRASH, frame=60, seconds=3.0),
    Shot("67f-file", FINAL, None, OUTSIDE, frame=60, seconds=3.0),
    Shot("67f-options", FINAL, None, page("Recovery"), panels={"Preferences": (290, 90, 700, 400)}, frame=30, crop=(290, 90, 700, 240)),
]
