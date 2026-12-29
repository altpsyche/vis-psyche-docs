from .ch70 import click
from .ch70c import INCLUDE
from .ch71d import DUCK
from .ch72 import WHOLE, folder, street
from .ch72b import QUIET, WITH_LINKS
from .ch72e import INCLUDES
from .common import Shot, View

MATERIALS = street("72g", *WITH_LINKS, QUIET, INCLUDES)
RESET = """if (frame == 3) m_Assets.Pictures.Options = {};
if (frame == 3) m_FileCommands.Options = {};
if (frame == 3) m_Inspector.Options = {};
m_Inspector.Options.Closed = "";
"""


def view(name):
    return folder(name) + RESET


def show(*names):
    """As after a click on them"""
    ids = ", ".join(f'"assets/materials/{name}.material"' for name in names)
    return f"if (frame == 30) {{ m_Assets.m_Selected = {{ {ids} }}; m_Assets.m_Main = m_Assets.m_ScrollTo = \"assets/materials/{names[0]}.material\"; m_Inspector.ShowMaterials({{ {ids} }}); }}\n"


def shape(name):
    return Shot(f"72g-{name.lower()}", MATERIALS, DUCK, view("materials") + show("facade_brick") + f"m_Inspector.Options.Preview = InspectorOptions::{name};\n", frame=120, seconds=3.0, crop=BALL)


BALL = (1015, 163, 210, 210)
INSPECTOR = (959, 20, 321, 700)
LAMPS = View((0.0, 1.8, -2.2), (-2.3, 2.1, 5.0), 45.0)
# The metal of one lamp, found by its place in the glTF file
LAMP = """if (frame == 30)
{
	auto& registry = scene.GetRegistry();
	for (entt::entity entity : registry.view<VizEngine::MeshRenderer>())
	{
		const auto& surface = registry.get<VizEngine::MeshRenderer>(entity).Surface;
		const auto copies = VizEngine::GetPrefabCopies(scene, entity);
		if (copies.empty() || copies.back() != find("Left Lamp 2") || !VizEngine::Assets::FindID(surface).ends_with("#material/0")) continue;
		SaveMaterialAs(scene, { entity }, ChosenMaterials::GetOwner(), ChosenMaterials::GetLink(), "assets/materials/golden lamp.material");
		auto& gold = *registry.get<VizEngine::MeshRenderer>(entity).Surface;
		gold.BaseColorTexture = nullptr;
		gold.BaseColor = glm::vec4(1.0f, 0.71f, 0.2f, 1.0f);
		m_Assets.Refresh();
		m_Assets.Show("assets/materials/golden lamp.material");
		m_Inspector.ShowMaterials({ "assets/materials/golden lamp.material" });
		break;
	}
}
if (frame == 100) m_SceneFiles.Look(true, "");
"""

SHOTS = [
    Shot("72g-inspector", MATERIALS, DUCK, view("materials") + show("facade_brick"), frame=200, seconds=5.0, crop=WHOLE),
    shape("Ball"), shape("Cube"), shape("Plane"),
    Shot("72g-picker", MATERIALS, DUCK, view("materials") + show("facade_brick") + "m_Inspector.Options.Preview = InspectorOptions::NoPreview;\n" + click(1160, 375, 60, "brick"), frame=300, seconds=6.0, crop=INSPECTOR),
    Shot("72g-several", MATERIALS, DUCK, view("materials") + show("brick", "cobblestones"), frame=200, seconds=5.0, crop=WHOLE),
    Shot("72g-file", MATERIALS, LAMPS, view("materials") + LAMP, frame=200, seconds=5.0, crop=WHOLE),
]
