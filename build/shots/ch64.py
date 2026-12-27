from .ch52 import on_entity
from .ch56b import SETTINGS
from .ch58 import CLOSED
from .ch63b import BALLS
from .common import NO_OUTLINE, SANDBOX, Shot, State, View

CHAPTER = State("64", setup=NO_OUTLINE)
WITHOUT = State("64", until="### Once for Each Press", setup=NO_OUTLINE)
OUTLINE = State("64")
PANEL = State("64", setup=NO_OUTLINE, changes=(CLOSED,
    (SANDBOX, 'section("Input", &Sandbox::DrawInput);', 'section("Input", &Sandbox::DrawInput, true);')))


def press(key, condition="true"):
    """The callback of GLFW, for the hidden window: this key goes down, and is up again in the next frame."""
    return f"if ({condition}) VizEngine::Input::KeyCallback(static_cast<int>(VizEngine::KeyCode::{key}), 1);\n"


# Both balls lie still on the ground. Then somebody presses Space for one frame
JUMP = """
static int number = 0;
if (++number == 1)
{
    DropBalls();
    for (entt::entity ball : { m_FrameBall, m_StepBall })
        m_Scene.GetRegistry().get<VizEngine::Transform>(ball).Position.y = -0.5f;
}
""" + press("Space", "number == 4")

SELECT = "static int number = 0; number++;\n" + on_entity("Duck", "if (number == 1) m_SelectedObject = entity;")
DUCK = View((-3.4, 1.6, -8.4), (-4.0, 0.0, -1.8), 40.0)

SHOTS = [
    Shot("64-cancel-before", OUTLINE, DUCK, setup=SELECT, frame=6),
    Shot("64-cancel-after", OUTLINE, DUCK, setup=SELECT + press("Escape", "number == 3"), frame=6),
    Shot("64-jump-many", WITHOUT, BALLS, setup=JUMP, frame=6, step=1.0 / 12.0),
    Shot("64-jump-lost", WITHOUT, BALLS, setup=JUMP, frame=55, step=1.0 / 240.0),
    Shot("64-jump-once", CHAPTER, BALLS, setup=JUMP, frame=7, step=1.0 / 12.0),
    Shot("64-panel", PANEL, BALLS, setup=press("W") + press("D") + press("LeftShift"), panels=SETTINGS, crop=(8, 8, 380, 470)),
]
