from .ch58c import START
from .ch52 import on_entity
from .ch56b import SETTINGS
from .ch58 import SELECT
from .ch60 import SETUP
from .common import SANDBOX, Shot, State, View

LINES = "VizEngine/src/resources/shaders/debug_line.shader"

CH60B = State("60b", setup=SETUP)
CH61 = State("61", setup=SETUP)
NO_CLIP = State("61", setup=SETUP, changes=(
    (LINES, "    if (fromDistance < 0.0)\n", "    if (false)\n"),
    (LINES, "    if (toDistance < 0.0)\n", "    if (false)\n")))
PANEL = State("61", setup=SETUP, changes=(
    (SANDBOX, 'section("Quality", &Sandbox::DrawQuality, true);', 'section("Quality", &Sandbox::DrawQuality);'),
    (SANDBOX, 'section("Debug Drawing", &Sandbox::DrawDebugDrawing);', 'section("Debug Drawing", &Sandbox::DrawDebugDrawing, true);')))

FAR = View((-32.0, 24.0, -34.0), (0.0, 1.0, 0.0), 50.0)      # the whole box of the shadow map
WIDE = View((3.0, 8.0, -25.0), (-0.6, 0.6, -4.0), 45.0)      # far enough for the whole range of the lamp
SIDE = View((-20.0, 12.0, -27.0), (1.5, 2.0, -5.0), 52.0)    # the second camera from the side
CUBE = View((7.6, 3.0, -2.6), (3.0, 0.0, 0.0), 40.0)
INSIDE = View((1.0, 4.2, -14.0), (2.0, 2.8, 20.0), 45.0)     # just in front of the second camera

BOX = on_entity("Cube", "captureCube = entity;").replace("static bool", "static entt::entity captureCube = entt::null;\nstatic bool", 1) + """
m_SelectedObject = entt::null;
VizEngine::DebugDraw::Box(m_Scene.GetRegistry().get<VizEngine::WorldTransform>(captureCube).Matrix, glm::vec4(0.0f, 1.0f, 0.0f, 1.0f));
"""

# At 17, the sun is so low that the arrow is behind the objects
HOUR = """
for (auto [captureSky, atmosphere] : m_Scene.GetRegistry().view<VizEngine::Atmosphere>().each()) atmosphere.Hour = 13.0f;
"""


def camera(far):
    """What Add Camera does at the place where the program starts, with another far plane."""
    return f"""
static bool captureCamera = false;
if (!captureCamera)
{{
    captureCamera = true;
    m_SelectedObject = m_Scene.Create("Camera 1");
    auto& captureTransform = m_Scene.GetRegistry().emplace<VizEngine::Transform>(m_SelectedObject);
    captureTransform.Position = glm::vec3(0.0f, 3.4f, -14.5f);
    captureTransform.Rotation = glm::vec3(0.14f, 0.0f, 0.0f);
    m_Scene.GetRegistry().emplace<VizEngine::CameraLens>(m_SelectedObject).FarPlane = {far}f;
}}
"""


SHOTS = [
    Shot("61-before", CH60B, WIDE, on_entity("Lamp", SELECT), crop=(40, 0, 880, 700)),
    Shot("61-after", CH61, WIDE, on_entity("Lamp", SELECT), crop=(40, 0, 880, 700)),
    Shot("61-hidden", CH61, CUBE, BOX, crop=(200, 120, 640, 480)),
    Shot("61-sun", CH61, FAR, HOUR + on_entity("Sun", SELECT)),
    Shot("61-camera", CH61, SIDE, camera("20.0")),
    Shot("61-no-clip", NO_CLIP, INSIDE, camera("100.0")),
    Shot("61-clip", CH61, INSIDE, camera("100.0")),
    Shot("61-all", PANEL, START, "m_ShowAllShapes = true;" + on_entity("Lamp Pivot", SELECT), panels=SETTINGS),
]
