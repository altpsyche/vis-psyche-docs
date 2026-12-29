from .ch71d import BASE, NEAR, PICTURE, WHOLE, drag, street
from .common import Shot, View

BEFORE, STREET = street("71d"), street("71e")


def tool(name="Move", surfaces=False, turn=False):
    """The options stay in the user folder, so every picture sets all of them."""
    return BASE + f"""auto& options = m_Viewport.Handles.Options;
options.Tool = GizmoOptions::{name};
options.Axes = GizmoOptions::World;
options.Middle = GizmoOptions::Common;
options.Steps = false;
options.Surfaces = {str(surfaces).lower()};
options.TurnToSurface = {str(turn).lower()};
"""


OLD = BASE + """auto& options = m_Viewport.Handles.Options;
options.Tool = GizmoOptions::Move;
options.Axes = GizmoOptions::World;
options.Steps = false;
"""

RAMP = """if (frame == 13)
{
	const entt::entity ramp = scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Ramp");
	scene.GetRegistry().get<VizEngine::Transform>(ramp) = VizEngine::Transform({ -4.1f, 0.4f, 0.9f }, { 0.0f, 0.0f, glm::radians(-25.0f) }, { 1.3f, 0.1f, 1.0f });
}
"""

DUCKS = """if (frame == 13)
{
	const entt::entity first = find("Duck");
	const auto duck = scene.GetRegistry().get<VizEngine::Transform>(first);
	m_Selection.Clear();
	for (const glm::vec3& place : { glm::vec3(-3.3f, 1.7f, 1.9f), glm::vec3(-3.3f, 1.2f, 0.9f), glm::vec3(-2.5f, 0.8f, 1.5f) })
	{
		const entt::entity copy = scene.Duplicate(first);
		scene.GetRegistry().get<VizEngine::Transform>(copy) = VizEngine::Transform(place, duck.Rotation, duck.Scale);
		select(copy);
	}
	scene.GetRegistry().get<VizEngine::Transform>(first).Position.y = -5.0f;
}
"""

BOX = """if (frame == 13)
{
	m_Selection.Clear();
	select(find("Utility Box 1"));
}
"""
# One copy stands already, and the next one is on its way
ROW = """if (frame == 13)
{
	scene.GetRegistry().get<VizEngine::Transform>(find("Duck")).Position.y = -5.0f;
	const entt::entity copy = scene.Duplicate(find("Utility Box 1"));
	scene.GetRegistry().get<VizEngine::Name>(copy).Value = "Utility Box 5";
	scene.GetRegistry().get<VizEngine::Transform>(copy).Position.z -= 0.8f;
	m_Selection.Clear();
	select(copy);
}
"""
SHIFT = "if (frame == 22) mouse.AddKeyEvent(ImGuiMod_Shift, true);\n"
TYPE = "if (frame == 34) mouse.AddInputCharactersUTF8(\"2.35\");\n"
OPEN = """if (frame > 13) mouse.AddMousePosEvent(643.0f, 53.0f);
if (frame == 18) mouse.AddMouseButtonEvent(0, true);
if (frame == 20) mouse.AddMouseButtonEvent(0, false);
"""

DUCK = View((-0.9, 1.5, -1.1), (-3.2, 0.75, 1.4), 45.0)
LOW = View((-0.9, 0.35, 0.2), (-3.3, 0.35, 0.8), 30.0)
SLOPE = View((-3.7, 1.1, -1.6), (-3.8, 0.45, 1.4), 40.0)
STREET_SIDE = View((0.8, 1.7, 0.4), (-3.2, 0.5, 2.6), 45.0)
ROW_SIDE = View((0.8, 1.7, -0.6), (-3.2, 0.5, 1.4), 45.0)

SHOTS = [
    Shot("71e-before", BEFORE, LOW, OLD + 'if (frame == 13) scene.GetRegistry().get<VizEngine::Transform>(find("Duck")).Position.y = 0.09f;', frame=60, crop=PICTURE),
    Shot("71e-surface", STREET, DUCK, tool(surfaces=True) + drag("MoveView", 0, -122, -205), frame=60, crop=WHOLE),
    Shot("71e-upright", STREET, SLOPE, tool(surfaces=True) + RAMP + drag("MoveView", 0, 200, -60), frame=60, crop=PICTURE),
    Shot("71e-turned", STREET, SLOPE, tool(surfaces=True, turn=True) + RAMP + drag("MoveView", 0, 200, -60), frame=60, crop=PICTURE),
    Shot("71e-wall", STREET, DUCK, tool(surfaces=True, turn=True) + drag("MoveView", 0, 40, -245), frame=60, crop=PICTURE),
    Shot("71e-air", STREET, DUCK, tool() + DUCKS, frame=60, crop=PICTURE),
    Shot("71e-dropped", STREET, DUCK, tool() + DUCKS + "if (frame == 30) DropSelection();", frame=60, crop=PICTURE),
    Shot("71e-copy", STREET, ROW_SIDE, tool() + ROW + SHIFT + drag("MoveAxis", 2, 100, 14), frame=60, crop=WHOLE),
    Shot("71e-typed", STREET, STREET_SIDE, tool() + BOX + drag("MoveAxis", 2, 20, 0) + TYPE, frame=60, crop=PICTURE),
    Shot("71e-options", STREET, DUCK, tool(surfaces=True) + OPEN, frame=60, crop=PICTURE),
]
