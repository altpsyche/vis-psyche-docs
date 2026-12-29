from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .ch70 import PICTURE, click
from .common import EDITOR, Shot, State

INCLUDE = (EDITOR, "#include <imgui.h>\n", "#include <VizEngine/Core/Assets.h>\n#include <VizEngine/Core/Components.h>\n#include <VizEngine/Core/Material.h>\n#include <VizEngine/Core/Prefab.h>\n#include <imgui.h>\n")
# In the tree that the tool builds, the downloaded folders are links. The reader has real ones
LINKS = ("Editor/src/Core/SceneDocument.cpp", "i(root, fs::directory_options::skip_permission_denied, error)",
         "i(root, fs::directory_options::skip_permission_denied | fs::directory_options::follow_directory_symlink, error)")
STREET = State("70c", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, LINKS,
    ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))

BASE = CODE + """m_Inspector.Options.Closed = "";
m_Viewport.Options.ShowShapes = false;
const auto part = [&](const char* copy, const std::string& name)
{
	entt::entity found = entt::null;
	for (auto [entity, each, link] : scene.GetRegistry().view<VizEngine::Name, VizEngine::PrefabPart>().each())
		if (each.Value == name && VizEngine::GetPrefabCopies(scene, entity).back() == find(copy)) found = entity;
	return found;
};
(void)part;
if (frame == 20) m_SceneFiles.m_Document.Compare();
"""
WALL = BASE + 'if (frame == 8) { open("Left House 1"); select(part("Left House 1", "wall_door_garage_door_01")); }\n'
ROAD = BASE + 'if (frame == 8) select(find("Road"));\n'
RAIN = """if (frame == 9)
{
	auto& road = *VizEngine::Assets::GetMaterial("assets/materials/cobblestones.material");
	road.Roughness = 0.2f;
	road.BaseColor = glm::vec4(0.3f, 0.33f, 0.38f, 1.0f);
}
"""
# The first part of the lamp with this material
BULB = BASE + """if (frame == 8)
{
	open("Left Lamp 1");
	m_Hierarchy.m_Open.insert(scene.GetID(part("Left Lamp 1", "Glow")));
	entt::entity bulb = entt::null;
	for (auto [entity, renderer, link] : scene.GetRegistry().view<VizEngine::MeshRenderer, VizEngine::PrefabPart>().each())
	{
		if (renderer.Surface->Name != "Bulb" || VizEngine::GetPrefabCopies(scene, entity).back() != find("Left Lamp 1")) continue;
		bulb = entity;
	}
	select(bulb);
}
"""
COLD = """if (frame == 9)
	for (auto [entity, renderer] : scene.GetRegistry().view<VizEngine::MeshRenderer>().each())
	{
		if (renderer.Surface->Name == "Bulb") renderer.Surface->EmissiveFactor = glm::vec3(4.0f, 14.0f, 34.0f);
		if (renderer.Surface->Name == "Bright glass") renderer.Surface->EmissiveFactor = glm::vec3(0.6f, 2.2f, 5.5f);
	}
"""

SHOTS = [
    Shot("70c-material", STREET, None, WALL + 'm_Inspector.Options.Closed = "Transform,";', frame=60, crop=(0, 0, 1280, 640)),
    Shot("70c-shared", STREET, None, WALL + "if (frame > 20) mouse.AddMousePosEvent(1000.0f, 375.0f);", frame=80, seconds=3.0, crop=(959, 20, 321, 680)),
    Shot("70c-before", STREET, None, BASE, frame=60, crop=PICTURE),
    Shot("70c-after", STREET, None, BASE + RAIN, frame=60, crop=PICTURE),
    Shot("70c-texture", STREET, None, ROAD + click(1190, 564, 20, "brick"), frame=60, crop=(959, 20, 321, 680)),
    Shot("70c-picture", STREET, None, ROAD + "if (frame > 20) mouse.AddMousePosEvent(1090.0f, 564.0f);", frame=80, seconds=3.0, crop=(959, 20, 321, 680)),
    Shot("70c-gltf", STREET, None, BASE + 'if (frame == 8) { open("Left Lamp 1"); select(part("Left Lamp 1", "street_lamp_01")); }', frame=60, crop=(959, 20, 321, 590)),
    Shot("70c-bulb", STREET, None, BULB + COLD, frame=60, crop=(0, 0, 1280, 620)),
    Shot("70c-save", STREET, None, BASE + RAIN + COLD + "if (frame == 24) m_SceneFiles.WhenSaved([] {});", frame=60, seconds=3.0, crop=(320, 290, 640, 150)),
]
