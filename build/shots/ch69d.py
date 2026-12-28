from .ch50 import START as VIEW
from .ch52 import on_entity
from .ch56b import SETTINGS
from .ch58 import SETUP, scrolled
from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .common import EDITOR, Shot, State

INCLUDE = (EDITOR, "#include <imgui.h>\n", """#include <VizEngine/Core/Assets.h>
#include <VizEngine/Core/Paths.h>
#include <VizEngine/Core/Prefab.h>
#include <VizEngine/Core/SceneFile.h>
#include <imgui.h>
#include <filesystem>
""")
STREET = State("69d", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE,
    ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))
SANDBOX = State("69d", build_type="Release", setup=SETUP, changes=scrolled("0.0"))

# A lamp that is off. Then the file gets another name, and the scene is loaded again. The pictures share one
# project, so the file gets its old name back first
LOSE = """m_Viewport.Options.ShowShapes = false;
const std::string old = "assets/prefabs/street_lamp.prefab", other = "assets/prefabs/lantern.prefab";
const auto oldFile = VizEngine::Paths::Resolve(old), otherFile = VizEngine::Paths::Resolve(other);
if (frame == 1 && std::filesystem::exists(otherFile))
{
	std::filesystem::rename(otherFile, oldFile);
	VizEngine::Assets::LoadPrefab(old);
	VizEngine::UpdatePrefabs(scene);
}
if (frame == 8)
{
	for (auto [entity, each, link] : scene.GetRegistry().view<VizEngine::Name, VizEngine::PrefabPart>().each())
		if (each.Value == "Glow" && VizEngine::GetPrefabCopies(scene, entity).back() == find("Right Lamp 1"))
		{
			scene.SetEnabled(entity, false);
			break;
		}
	const std::string text = VizEngine::WriteSceneText(scene);
	std::filesystem::rename(oldFile, otherFile);
	VizEngine::Assets::LoadPrefab(old);
	VizEngine::Assets::LoadPrefab(other);
	Engine::Get().GetSceneRuntime().RestoreScene(text, m_SceneFiles.m_Document.GetPath());
}
if (frame == 12)
{
	select(find("Right Lamp 1"));
	m_Hierarchy.ShowMain(scene, m_Selection);
}
if (frame == 20) m_SceneFiles.m_Document.Compare();
"""
LOST = CODE + LOSE

# As after a start of the Sandbox while the file of the lamp has another name
WAITING = """
static bool captureMissing = false;
if (!captureMissing)
{
    captureMissing = true;
    const auto file = VizEngine::Paths::Resolve("assets/prefabs/lamp.prefab");
    auto other = file;
    other += ".away";
    std::filesystem::rename(file, other);
    VizEngine::Assets::LoadPrefab("assets/prefabs/lamp.prefab");
    VizEngine::LoadScene(VizEngine::Paths::Resolve(GetRuntime().GetScenePath()), m_Scene);
    CreateGenerated();
    std::filesystem::rename(other, file);
}
"""

SHOTS = [
    Shot("69d-missing", STREET, None, LOST + "if (frame > 24) mouse.AddMousePosEvent(1235.0f, 10.0f);", frame=100, seconds=2.0, crop=(0, 0, 1280, 538)),
    Shot("69d-other", STREET, None, LOST + """if (frame == 24)
{
	m_Entities.m_Missing = old;
	m_Entities.m_Other = other;
	m_Entities.m_Result = VizEngine::CheckOtherPrefab(scene, old, other);
	m_Entities.m_IsOtherNew = true;
}""", frame=60, seconds=3.0, crop=(320, 200, 640, 320)),
    Shot("69d-repaired", STREET, None, LOST + """if (frame == 24)
{
	VizEngine::UseOtherPrefab(scene, old, other);
	m_SceneFiles.m_Document.Compare();
}""", frame=60, crop=(0, 0, 1280, 538)),
    Shot("69d-reference", SANDBOX, VIEW, WAITING + on_entity("Duck", "m_SelectedObject = entity;"), panels=SETTINGS, crop=(8, 8, 380, 488)),
]
