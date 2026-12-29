from .ch71d import DUCK
from .ch72 import WHOLE, folder, street
from .ch72b import QUIET, TALL, WITH_LINKS
from .common import Shot

# As if somebody had renamed the file before the start
OUTSIDE = ("Editor/src/EditorApp.cpp", "		m_Assets.Load();\n", """		m_Assets.Load();
		std::error_code outside;
		std::filesystem::rename(VizEngine::Paths::Resolve("assets/materials/cobblestones.material"), VizEngine::Paths::Resolve("assets/materials/road.material"), outside);
""")
BEFORE = street("72c", *WITH_LINKS, QUIET, OUTSIDE)
MISSING = street("72d", *WITH_LINKS, QUIET, OUTSIDE)
FILES = street("72d", *WITH_LINKS, QUIET)
RESET = "if (frame == 3) m_Assets.Pictures.Options = {};\nif (frame == 3) m_FileCommands.Options = {};\n"
FILTER = "if (frame == 20) { m_Assets.m_Filter = AssetPanel::Filter::Missing; m_Assets.m_IsListOld = true; }\n"

DRAG = """if (frame > 100) mouse.AddMousePosEvent(frame < 120 ? 262.0f : 107.0f, frame < 120 ? 490.0f : 541.0f);
if (frame == 110) mouse.AddMouseButtonEvent(0, true);
"""


def view(name):
    return (folder(name) + RESET).replace("Size.y = 250.0f", "Size.y = 330.0f")


SHOTS = [
    Shot("72d-before", BEFORE, DUCK, view("materials").replace("if (frame == 3) m_FileCommands.Options = {};\n", ""), frame=150, seconds=4.0, crop=WHOLE),
    Shot("72d-missing", MISSING, DUCK, view("materials") + FILTER, frame=200, seconds=5.0, crop=WHOLE),
    # It repairs the scene, so the next one finds a whole street
    Shot("72d-repaired", MISSING, DUCK, view("materials") + FILTER + 'if (frame == 100) m_FileCommands.Change({ { "assets/materials/cobblestones.material", "assets/materials/road.material" } }, false);\n', frame=300, seconds=8.0, crop=WHOLE),
    Shot("72d-rename", MISSING, DUCK, view("materials") + 'if (frame == 120) m_Assets.StartRenaming("assets/materials/road.material");\n', frame=160, seconds=4.0, crop=TALL),
    Shot("72d-question", FILES, DUCK, view("") + 'if (frame == 100) m_FileCommands.Rename("assets/materials", "surfaces");\n', frame=140, seconds=4.0, crop=WHOLE),
    Shot("72d-move", FILES, DUCK, view("prefabs") + 'if (frame == 90) m_Assets.m_Selected = { "assets/prefabs/barrier.prefab", "assets/prefabs/house_brick.prefab" };\n' + DRAG, frame=160, seconds=4.0, crop=WHOLE),
    Shot("72d-delete", FILES, DUCK, view("prefabs") + 'if (frame == 100) { m_Assets.m_Selected = { "assets/prefabs/lamp.prefab" }; m_FileCommands.Delete({ "assets/prefabs/lamp.prefab" }); m_FileCommands.m_Other = "assets/prefabs/street_lamp.prefab"; }\n', frame=160, seconds=4.0, crop=WHOLE),
    Shot("72d-users", FILES, DUCK, view("prefabs") + 'if (frame == 90) { m_Assets.m_Selected = { "assets/prefabs/lamp.prefab" }; m_FileCommands.m_Shown = "assets/prefabs/lamp.prefab"; }\n', frame=200, seconds=5.0, crop=WHOLE),
]
