from .ch56b import CLOSED, SETTINGS
from .ch70c import INCLUDE
from .ch71d import DUCK
from .ch72 import WHOLE, street
from .ch72b import QUIET, WITH_LINKS
from .ch72e import INCLUDES
from .ch72g import view
from .common import SANDBOX, Shot, State

ASSETS = street("72h", *WITH_LINKS, QUIET, INCLUDES)
SELECTION = State("72h", changes=(CLOSED,
    (SANDBOX, 'section("Selection", &Sandbox::DrawSelection);', 'section("Selection", &Sandbox::DrawSelection, true);')))

# As if somebody had imported a set of textures. Real files, not a link, because a new one goes beside them
BRICKS = """static bool isPrepared = false;
if (!std::exchange(isPrepared, true))
{
	namespace fs = std::filesystem;
	const fs::path assets = VizEngine::Paths::Resolve("assets");
	fs::remove_all(assets / "bricks");
	fs::create_directories(assets / "bricks");
	fs::remove(assets / "prefabs/Duck.prefab");
	fs::copy(fs::canonical(assets / "polyhaven/street_lamp_01").parent_path() / "white_sandstone_bricks_03/textures", assets / "bricks", fs::copy_options::recursive);
}
const std::vector<std::string> pictures = { "assets/bricks/white_sandstone_bricks_03_diff_1k.jpg", "assets/bricks/white_sandstone_bricks_03_nor_gl_1k.jpg", "assets/bricks/white_sandstone_bricks_03_rough_1k.jpg" };
(void)pictures;
"""
SELECT = "if (frame == 40) { m_Assets.m_Selected = { pictures.begin(), pictures.end() }; m_Assets.m_Main = pictures.front(); }\n"
MENU = """if (frame > 60) mouse.AddMousePosEvent(frame < 90 ? 495.0f : 600.0f, frame < 90 ? 570.0f : 540.0f);
if (frame == 70 || frame == 73) mouse.AddMouseButtonEvent(1, frame == 70);
"""
PREFAB = """if (frame == 40) { m_Selection.Clear(); select(find("Duck")); }
if (frame == 42) { m_Entities.MakePrefabs({ find("Duck") }, "assets/prefabs"); m_Assets.Refresh(); }
if (frame == 100) m_SceneFiles.Look(true, "");
if (frame == 60 || frame == 61) m_Hierarchy.ShowMain(scene, m_Selection);
"""

SHOTS = [
    Shot("72h-new", ASSETS, DUCK, BRICKS + view("bricks") + SELECT + MENU, frame=200, seconds=5.0, crop=WHOLE),
    Shot("72h-set", ASSETS, DUCK, BRICKS + view("bricks") + SELECT + 'if (frame == 60) m_FileCommands.NewMaterial("assets/bricks", pictures);\n', frame=240, seconds=6.0, crop=WHOLE),
    Shot("72h-prefab", ASSETS, DUCK, BRICKS + view("prefabs") + PREFAB, frame=240, seconds=6.0, crop=WHOLE),
    Shot("72h-sandbox", SELECTION, None, panels=SETTINGS, frame=30),
]
