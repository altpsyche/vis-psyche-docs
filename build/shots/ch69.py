from .ch67e import COUNT, SIZE
from .ch67f import START
from .common import Shot, State

QUIT = ("Editor/src/SceneFiles.cpp", "if (WaitsForAnswer()) return false;", "")
FINAL = State("69", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT,))
STREET = State("69", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT,
    ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))

CODE = COUNT + """auto& scene = Engine::Get().GetSceneRuntime().GetScene();
const auto find = [&scene](const std::string& name)
{
	for (auto [entity, each] : scene.GetRegistry().view<VizEngine::Name>().each())
		if (each.Value == name) return entity;
	return entt::entity(entt::null);
};
const auto select = [&](entt::entity entity) { m_Selection.Add(scene.GetID(entity)); m_Selection.Update(scene); };
const auto open = [&](const char* name) { m_Hierarchy.m_Open.insert(scene.GetID(find(name))); };
(void)select; (void)open;
"""


def drag(x, y, x2, y2):
    """The button goes down at the first place, and is still down at the second one when the picture is taken."""
    return f"""if (frame > 10) mouse.AddMousePosEvent(frame < 20 ? {x}.0f : {x2}.0f, frame < 20 ? {y}.0f : {y2}.0f);
if (frame == 15) mouse.AddMouseButtonEvent(0, true);
"""


TREE = (0, 20, 420, 518)
DRAG = (0, 20, 420, 170)

SHOTS = [
    Shot("69-hierarchy", STREET, None, CODE + """m_Viewport.Options.ShowShapes = false;
if (frame == 8) { open("Left Lamp 1"); select(scene.GetChildren(find("Left Lamp 1")).back()); }""", frame=60),
    Shot("69-several", FINAL, None, CODE + """if (frame == 8)
	for (const char* name : { "Duck", "Sphere", "Glass Pane", "Light 1" }) select(find(name));""", frame=60, crop=TREE),
    Shot("69-search", FINAL, None, CODE + 'if (frame == 8) ImFormatString(m_Hierarchy.m_Search, 128, "light");', frame=60, crop=(0, 20, 420, 210)),
    Shot("69-between", FINAL, None, CODE + drag(100, 160, 130, 96), frame=60, crop=DRAG),
    Shot("69-onto", FINAL, None, CODE + drag(100, 160, 130, 104), frame=60, crop=DRAG),
    Shot("69-refused", FINAL, None, CODE + 'if (frame == 8) open("Lamp Pivot");\n' + drag(100, 389, 130, 344), frame=60, crop=(0, 290, 600, 170)),
    Shot("69-options", FINAL, None, CODE + """auto& options = m_Hierarchy.Options;
options.Order = 2; options.Stripes = options.ShowCount = true; options.RowHeight = 1.6f;
if (frame > 10) mouse.AddMousePosEvent(300.0f, 60.0f);
if (frame == 15) mouse.AddMouseButtonEvent(0, true);
if (frame == 17) mouse.AddMouseButtonEvent(0, false);""", frame=60, crop=(0, 20, 640, 518)),
]
