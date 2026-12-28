from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .common import EDITOR, Shot, State

INCLUDE = (EDITOR, "#include <imgui.h>\n", "#include <VizEngine/Core/Prefab.h>\n#include <imgui.h>\n")
FINAL = State("69c", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE))
STREET = State("69c", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE,
    ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))

# A lamp that is off, and a house without a door. The mark needs the comparison with the saved text
CHANGED = """m_Viewport.Options.ShowShapes = false;
const auto part = [&](const char* copy, const std::string& name)
{
	entt::entity found = entt::null;
	for (auto [entity, each, link] : scene.GetRegistry().view<VizEngine::Name, VizEngine::PrefabPart>().each())
		if (each.Value == name && VizEngine::GetPrefabCopies(scene, entity).back() == find(copy)) found = entity;
	return found;
};
if (frame == 8)
{
	scene.SetEnabled(part("Right Lamp 1", "Glow"), false);
	scene.Remove(part("Right House 1", "door_centered_small_01"));
	open("Right Lamp 1");
	select(part("Right Lamp 1", "Glow"));
	m_Hierarchy.ShowMain(scene, m_Selection);
}
if (frame == 20) m_SceneFiles.m_Document.Compare();
"""

NESTED = """if (frame == 8)
{
	const entt::entity lamps = VizEngine::AddPrefab(scene, "assets/prefabs/lamps.prefab");
	const entt::entity low = scene.GetChildren(lamps)[0];
	const entt::entity lamp = scene.GetChildren(low)[0];
	scene.GetRegistry().get<VizEngine::Name>(lamp).Value = "Reading Lamp";
	select(lamp);
	m_Hierarchy.ShowMain(scene, m_Selection);
}
if (frame == 20) m_SceneFiles.m_Document.Compare();
"""

SHOTS = [
    Shot("69c-street", STREET, None, CODE + CHANGED, frame=60),
    Shot("69c-mark", STREET, None, CODE + CHANGED + "if (frame > 24) mouse.AddMousePosEvent(154.0f, 90.0f);",
        frame=100, seconds=2.0, crop=(0, 20, 420, 518)),
    Shot("69c-menu", FINAL, None, CODE + NESTED + """if (frame > 24) mouse.AddMousePosEvent(154.0f, frame < 32 ? 10.0f : 92.0f);
if (frame == 27) mouse.AddMouseButtonEvent(0, true);
if (frame == 29) mouse.AddMouseButtonEvent(0, false);""", frame=100, seconds=2.0, crop=(0, 0, 640, 538)),
    Shot("69c-apply", FINAL, None, CODE + NESTED + """if (frame == 24)
{
	m_Entities.m_Applied = scene.GetID(scene.GetParent(m_Selection.GetMain()));
	m_Entities.m_IsApplyNew = true;
}""", frame=60, seconds=3.0, crop=(320, 200, 640, 320)),
]
