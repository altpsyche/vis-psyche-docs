from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT, drag
from .ch70 import click
from .ch70c import INCLUDE, LINKS
from .ch71d import DUCK
from .common import Shot, State


def street(chapter, links, *changes):
    return State(chapter, program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, links, *changes,
        ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))


BEFORE = street("71g", LINKS)
STREET = street("72", ("Editor/src/Core/AssetList.cpp", *LINKS[1:]),
                ("Editor/src/EditorApp.cpp", "#include <imgui.h>\n", "#include <imgui.h>\n#include <imgui_internal.h>\n"))

# Options, layout and places stay in the user folder, so every picture sets them
OLD = CODE + """m_Inspector.Options.Closed = "";
m_Viewport.Options.ShowShapes = false;
if (frame == 2) m_ResetLayout = true;
"""
BASE = OLD + """if (frame == 1) m_Assets.Options = {};
if (frame == 12) m_Viewport.Handles.Options = {};
// The window of the pictures is small. As if somebody had pulled the edge above the panel
if (frame == 6)
{
	ImGuiDockNode* bottom = ImGui::FindWindowByName(m_Assets.Name)->DockNode->ParentNode;
	bottom->Size.y = 250.0f;
	bottom->WantLockSizeOnce = true;
}
"""


def folder(name, search=""):
    return BASE + f"""if (frame == 5)
{{
	if (!m_Assets.m_Places.IsFavorite("assets/materials")) m_Assets.m_Places.SwitchFavorite("assets/materials");
	m_Assets.Go("assets/{name}");
	ImFormatString(m_Assets.m_Search, 128, "{search}");
}}
"""


WHOLE = (0, 0, *SIZE)
PANEL = (0, 468, 716, 252)

SHOTS = [
    Shot("72-before", BEFORE, DUCK, OLD + click(94, 10, 20) + "if (frame > 40) mouse.AddMousePosEvent(120.0f, 188.0f);\n", frame=70, crop=WHOLE),
    Shot("72-browser", STREET, DUCK, folder("prefabs"), frame=90, seconds=3.0, crop=PANEL),
    Shot("72-drag", STREET, DUCK, folder("prefabs", "street_lamp.prefab") + drag(262, 600, 560, 380), frame=90, seconds=3.0, crop=WHOLE),
    Shot("72-material", STREET, DUCK, folder("materials") + drag(262, 600, 560, 200), frame=90, seconds=3.0, crop=WHOLE),
    Shot("72-field", STREET, DUCK, folder("", "brick diff") + 'if (frame == 8) select(find("Road"));\n' + drag(262, 600, 1080, 535), frame=90, seconds=3.0, crop=WHOLE),
    Shot("72-search", STREET, DUCK, folder("", "brick") + "m_Assets.Options.Tiles = false;\nif (frame == 8) m_Assets.m_Query.Kinds = { AssetKind::Texture };\nif (frame == 8) m_Assets.m_IsListOld = true;\n", frame=90, seconds=3.0, crop=PANEL),
    Shot("72-parts", STREET, DUCK, folder("", "Duck.glb") + 'if (frame == 8) m_Assets.m_Query.Open = { "assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb" };\nif (frame == 8) m_Assets.m_IsListOld = true;\n', frame=90, seconds=3.0, crop=PANEL),
    Shot("72-options", STREET, DUCK, folder("prefabs") + 'm_ShowPreferences = true; m_Preferences.m_Page = "Assets";', frame=60, crop=WHOLE),
]
