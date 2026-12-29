from .ch66g import SMALL, TEXT, WIDE
from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT, drag
from .ch70 import click
from .ch70c import INCLUDE
from .common import Shot, State, View

LEVEL_3 = ("../DuckDuckRun/DuckDuckRun.vizproject", "level1.scene", "level3.scene")
GAME = State("70d", program="Editor", project="DuckDuckRun", size=SIZE, build_type="Release", setup=START,
             changes=(QUIT, INCLUDE, LEVEL_3, ("Editor/src/EditorApp.cpp", "#include <imgui.h>\n", "#include <VizEngine/Core/ComponentRegistry.h>\n#include <imgui.h>\n")))
PLAYER = State("70d", project="DuckDuckRun", changes=(*SMALL, LEVEL_3), size=WIDE)

BASE = CODE + """m_Inspector.Options.Closed = "";
m_Viewport.Options.ShowShapes = false;
const auto cars = [&](entt::entity entity) -> auto&
{
	const auto* type = VizEngine::ComponentRegistry::Find("Lane");
	return *std::get<std::vector<std::shared_ptr<const VizEngine::Prefab>>*>(type->Fields[1].Get(type->Find(scene.GetRegistry(), entity)));
};
(void)cars;
"""
LANE = BASE + 'if (frame == 8) select(find("Lane 1"));\n'
ROOM = View((0.0, 11.5, -17.5), (0.0, 0.6, -3.0), 40.0)
PANEL = (959, 20, 321, 345)

SHOTS = [
    Shot("70d-lane", GAME, ROOM, LANE, frame=60, crop=(0, 0, 1280, 538)),
    Shot("70d-prefab", GAME, None, LANE + click(1130, 341, 20), frame=60, crop=(959, 20, 321, 530)),
    Shot("70d-list", GAME, None, LANE + drag(1010, 341, 1030, 311), frame=60, crop=(959, 20, 321, 410)),
    Shot("70d-mixed", GAME, None, BASE + """if (frame == 7) cars(find("Lane 2")).pop_back();
if (frame == 8) { select(find("Lane 1")); select(find("Lane 2")); }""", frame=60, crop=PANEL),
    Shot("70d-copy", GAME, None, BASE + """if (frame == 7)
{
	VizEngine::SaveAsPrefab(scene, find("Lane 1"), "assets/prefabs/lane.prefab");
	cars(find("Lane 1")).pop_back();
}
if (frame == 8) select(find("Lane 1"));
if (frame > 20) mouse.AddMousePosEvent(1000.0f, 304.0f);
if (frame == 20) m_SceneFiles.m_Document.Compare();""", frame=80, seconds=3.0, crop=(959, 20, 321, 480)),
    Shot("70d-game", PLAYER, None, "", TEXT, frame=150),
]
