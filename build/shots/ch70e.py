from .ch67f import START
from .ch69 import CODE, QUIT
from .ch67e import SIZE
from .ch70 import click
from .ch70c import INCLUDE, LINKS
from .common import Shot, State


def street(name):
    """A program for itself, because the pictures of Apply write into the files of the project."""
    return State("70e", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, LINKS,
        ("Editor/src/EditorApp.cpp", '#include "EditorApp.h"', '#include "EditorApp.h"\n#include <VizEngine/Core/Light.h>'),
        ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene"),
        ("Editor/src/Main.cpp", "// Editor/src/Main.cpp", f"// Editor/src/Main.cpp ({name})")))


STREET, APPLY, UNDONE = street("actions"), street("apply"), street("undone")

# What the mouse would do, and the look at the end of the same frame
BASE = CODE + """m_Inspector.Options.Closed = "";
m_Viewport.Options.ShowShapes = false;
const auto act = [&](int when, auto action)
{
	if (frame != when) return;
	action();
	m_SceneFiles.m_HasAction = true;
	m_SceneFiles.m_Looks = 1;
};
const auto choose = [&](entt::entity entity) { m_Selection.Clear(); select(entity); };
const auto glow = [&](const char* lamp)
{
	for (entt::entity child : scene.GetChildren(find(lamp)))
		if (GetName(scene, child) == "Glow") return child;
	return entt::entity(entt::null);
};
const auto erase = [&](std::vector<const char*> names)
{
	m_Selection.Clear();
	for (const char* name : names) select(find(name));
	m_Entities.DeleteNow();
};
(void)act; (void)choose; (void)glow; (void)erase;
"""

ACTIONS = BASE + """act(10, [&] { open("Left Lamp 1"); choose(glow("Left Lamp 1")); });
act(14, [&] { scene.GetRegistry().get<VizEngine::PointLight>(glow("Left Lamp 1")).Range = 14.0f; });
act(18, [&] { choose(find("Duck")); });
act(22, [&] { scene.GetRegistry().get<VizEngine::Transform>(find("Duck")).Position.y += 0.5f; });
act(26, [&] { RenameEntity(scene, find("Duck"), "Flying Duck"); });
act(30, [&] { VizEngine::Assets::GetMaterial("assets/materials/cobblestones.material")->Roughness = 0.2f; });
act(34, [&] { erase({ "Left House 3", "Left House 4" }); });
if (frame == 44) m_SceneFiles.GoTo(4);
"""

HOUSES = BASE + """act(10, [&] { erase({ "Left House 1", "Left House 2", "Left House 3", "Left House 4", "Right House 2" }); });
"""
BLUE = BASE + """act(10, [&] { choose(find("Right Lamp 1")); });
act(14, [&] { scene.GetRegistry().get<VizEngine::PointLight>(glow("Right Lamp 1")).Diffuse = glm::vec3(6.0f, 18.0f, 45.0f); });
act(18, [&]
{
	const std::string path = "assets/prefabs/street_lamp.prefab";
	m_SceneFiles.GetHistory().WillWrite(path);
	VizEngine::ApplyToPrefab(scene, find("Right Lamp 1"));
});
"""

PICTURE = (290, 20, 669, 700)

SHOTS = [
    Shot("70e-panel", STREET, None, ACTIONS, frame=70, crop=(0, 0, 1280, 720)),
    Shot("70e-before", STREET, None, HOUSES, frame=70, crop=PICTURE),
    Shot("70e-undone", STREET, None, HOUSES + "if (frame == 30) m_SceneFiles.GoTo(0);\n", frame=70, crop=PICTURE),
    Shot("70e-menu", STREET, None, ACTIONS + click(47, 10, 52), frame=80, crop=(0, 0, 420, 260)),
    Shot("70e-apply", APPLY, None, BLUE, frame=70, crop=PICTURE),
    Shot("70e-apply-undone", UNDONE, None, BLUE + "if (frame == 30) m_SceneFiles.GoTo(1);\n", frame=70, crop=PICTURE),
]
