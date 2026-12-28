from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .ch70 import PICTURE
from .common import EDITOR, Shot, State

INCLUDE = (EDITOR, "#include <imgui.h>\n", "#include <VizEngine/Core/Prefab.h>\n#include <VizEngine/Core/Light.h>\n#include <VizEngine/Core/Components.h>\n#include <imgui.h>\n")
SCENE = ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")
FINAL = State("70b", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE))
STREET = State("70b", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, SCENE))
# The file as Apply writes it
FOLLOW = State("70b", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, SCENE,
    ("Sandbox/assets/prefabs/street_lamp.prefab", '            38,\n            25,\n            13.5\n', '            10.0,\n            24.0,\n            40.0\n')))

PANEL = (959, 20, 321, 380)
LAMP = CODE + """m_Viewport.Options.ShowShapes = false;
const auto part = [&](const char* copy, const std::string& name)
{
	entt::entity found = entt::null;
	for (auto [entity, each, link] : scene.GetRegistry().view<VizEngine::Name, VizEngine::PrefabPart>().each())
		if (each.Value == name && VizEngine::GetPrefabCopies(scene, entity).back() == find(copy)) found = entity;
	return found;
};
const entt::entity glow = part("Left Lamp 1", "Glow");
if (frame == 8)
{
	open("Left Lamp 1");
	select(glow);
}
if (frame == 20) m_SceneFiles.m_Document.Compare();
"""
RANGE = "if (frame == 9) scene.GetRegistry().get<VizEngine::PointLight>(glow).Range = 20.0f;\n"
COLOR = "if (frame == 9) scene.GetRegistry().get<VizEngine::PointLight>(glow).Diffuse = glm::vec3(10.0f, 24.0f, 40.0f);\n"

SHOTS = [
    Shot("70b-marks", STREET, None, LAMP + RANGE + COLOR + "if (frame == 9) scene.GetRegistry().emplace<VizEngine::MeshRenderer>(glow);", frame=60, crop=(0, 0, 1280, 538)),
    Shot("70b-changed", STREET, None, LAMP + RANGE, frame=60, crop=PANEL),
    Shot("70b-reverted", STREET, None, LAMP + RANGE + """if (frame == 30) VizEngine::RevertValue(scene, glow, "PointLight.Range");
if (frame == 32) m_SceneFiles.m_Document.Compare();""", frame=60, crop=PANEL),
    Shot("70b-apply", STREET, None, LAMP + COLOR + """if (frame == 30)
	m_Entities.Apply({ glow, "Glow", "PointLight.Diffuse", {} }, VizEngine::GetPrefabCopies(scene, glow).back());""",
        frame=60, seconds=3.0, crop=(320, 260, 640, 210)),
    Shot("70b-before", STREET, None, CODE + "m_Viewport.Options.ShowShapes = false;", frame=60, crop=PICTURE),
    Shot("70b-follow", FOLLOW, None, CODE + "m_Viewport.Options.ShowShapes = false;", frame=60, crop=PICTURE),
    Shot("70b-list", STREET, None, CODE + """m_Viewport.Options.ShowShapes = false;
if (frame == 8)
{
	const entt::entity house = find("Right House 1");
	select(house);
	entt::entity door = entt::null, other = entt::null;
	for (auto [entity, each, link] : scene.GetRegistry().view<VizEngine::Name, VizEngine::PrefabPart>().each())
	{
		if (VizEngine::GetPrefabCopies(scene, entity).back() != house) continue;
		if (each.Value == "door_centered_small_01") door = entity;
		else if (each.Value.find("window") != std::string::npos) other = entity;
	}
	scene.SetEnabled(other, false);
	scene.Remove(door);
}
if (frame == 20) m_SceneFiles.m_Document.Compare();
if (frame > 24) mouse.AddMousePosEvent(1040.0f, 126.0f);
if (frame == 30) mouse.AddMouseButtonEvent(0, true);
if (frame == 32) mouse.AddMouseButtonEvent(0, false);""", frame=60, crop=(640, 20, 640, 300)),
    Shot("70b-save", FINAL, None, CODE + """if (frame == 8) select(find("Light 1"));
if (frame == 20) m_Entities.SaveAsPrefab();""", frame=60, seconds=3.0, crop=(320, 290, 640, 150)),
]
