from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .ch70c import INCLUDE, LINKS
from .common import Shot, State, View


def street(chapter):
    return State(chapter, program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, LINKS,
        ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))


BEFORE, STREET = street("71c"), street("71d")

# The duck has fallen from its box
BASE = CODE + """m_Viewport.Options.ShowShapes = false;
if (frame == 12)
{
	scene.GetRegistry().get<VizEngine::Transform>(find("Duck")).Position = glm::vec3(-3.3f, 0.15f, 0.8f);
	select(find("Duck"));
}
"""


def tool(name, axes="World", middle="Common", steps=False):
    """The options stay in the user folder, so every picture sets all of them."""
    return BASE + f"""auto& options = m_Viewport.Handles.Options;
options.Tool = GizmoOptions::{name};
options.Axes = GizmoOptions::{axes};
options.Middle = GizmoOptions::{middle};
options.Steps = {str(steps).lower()};
"""


def drag(kind, axis, x, y):
    """Takes a handle where it is on the screen, and still holds it when the picture is taken."""
    return f"""static ImVec2 grip;
if (frame == 18)
	for (const GizmoShape& shape : m_Viewport.Handles.GetShapes())
	{{
		if (!(shape.Handle == GizmoHandle{{ GizmoHandle::Kind::{kind}, {axis} }})) continue;
		const auto& points = shape.Line.empty() ? shape.Area : shape.Line;
		const glm::vec2 point = shape.Line.empty() ? 0.5f * (points[0] + points[2]) : 0.5f * (points[points.size() / 2] + points[(points.size() - 1) / 2]);
		grip = ImVec2(point.x, point.y);
	}}
if (frame > 18) mouse.AddMousePosEvent(grip.x + (frame < 30 ? 0.0f : {x}.0f), grip.y + (frame < 30 ? 0.0f : {y}.0f));
if (frame == 24) mouse.AddMouseButtonEvent(0, true);
"""


ROW = """if (frame == 13)
{
	m_Selection.Clear();
	for (float x : { -1.0f, 0.0f, 1.0f })
	{
		const entt::entity duck = scene.Duplicate(find("Duck"));
		scene.GetRegistry().get<VizEngine::Transform>(duck) = VizEngine::Transform({ x, 0.0f, 1.0f }, {}, glm::vec3(0.003f));
		select(duck);
	}
}
"""

DUCK = View((-0.9, 1.5, -1.1), (-3.2, 0.75, 1.4), 45.0)
NEAR = View((-1.6, 1.3, -1.1), (-3.3, 0.45, 0.8), 40.0)
ABOVE = View((0.6, 3.6, -2.8), (0.0, 0.1, 1.0), 40.0)
WHOLE = (0, 0, 1280, 538)
PICTURE = (290, 20, 669, 518)

SHOTS = [
    Shot("71d-before", BEFORE, DUCK, BASE, frame=60, crop=WHOLE),
    Shot("71d-move", STREET, DUCK, tool("Move"), frame=60, crop=WHOLE),
    Shot("71d-drag", STREET, DUCK, tool("Move") + drag("MoveAxis", 1, 10, -165), frame=60, crop=WHOLE),
    Shot("71d-rotate", STREET, NEAR, tool("Turn", steps=True) + drag("TurnAxis", 1, -60, -10), frame=60, crop=PICTURE),
    Shot("71d-scale", STREET, NEAR, tool("Scale") + drag("ScaleAll", 0, 50, -25), frame=60, crop=PICTURE),
    Shot("71d-all", STREET, NEAR, tool("All", axes="Own"), frame=60, crop=PICTURE),
    Shot("71d-world", STREET, NEAR, tool("Move"), frame=60, crop=PICTURE),
    Shot("71d-own", STREET, NEAR, tool("Move", axes="Own"), frame=60, crop=PICTURE),
    Shot("71d-common", STREET, ABOVE, tool("Turn") + ROW + drag("TurnAxis", 1, 70, 5), frame=60, crop=PICTURE),
    Shot("71d-each", STREET, ABOVE, tool("Turn", middle="Each") + ROW + drag("TurnAxis", 1, 70, 5), frame=60, crop=PICTURE),
]
