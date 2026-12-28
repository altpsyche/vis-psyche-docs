from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .common import Shot, State

FINAL = State("70", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT,))
STREET = State("70", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT,
    ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))
GAME = State("70", program="Editor", project="DuckDuckRun", size=SIZE, build_type="Release", setup=START, changes=(QUIT,))

PANEL = (959, 20, 321, 250)
PICTURE = (290, 43, 666, 494)
LAMPS = CODE + """m_Viewport.Options.ShowShapes = false;
if (frame == 8)
	for (int i = 5; i > 0; i--) select(find("Right Lamp " + std::to_string(i)));
"""


def click(x, y, at, text=""):
    """The mouse button goes down and up. Then somebody types."""
    code = f"""if (frame > {at - 5} && frame < {at + 10}) mouse.AddMousePosEvent({x}.0f, {y}.0f);
if (frame == {at}) mouse.AddMouseButtonEvent(0, true);
if (frame == {at + 2}) mouse.AddMouseButtonEvent(0, false);
"""
    return code + (f'if (frame == {at + 15}) mouse.AddInputCharactersUTF8("{text}");\n' if text else "")


SHOTS = [
    Shot("70-inspector", STREET, None, CODE + """m_Viewport.Options.ShowShapes = false;
if (frame == 8)
{
	m_Hierarchy.m_Open.insert(scene.GetID(find("Left Lamp 1")));
	for (entt::entity child : scene.GetChildren(find("Left Lamp 1")))
		if (GetName(scene, child) == "Glow") select(child);
}""", frame=60, crop=(0, 0, 1280, 538)),
    Shot("70-several", STREET, None, LAMPS, frame=60, crop=PANEL),
    Shot("70-before", STREET, None, LAMPS, frame=60, crop=PICTURE),
    Shot("70-shift", STREET, None, LAMPS + """if (frame > 10) mouse.AddMousePosEvent(frame < 20 ? 1140.0f : 1150.0f, 137.0f);
if (frame == 15) mouse.AddMouseButtonEvent(0, true);""", frame=60, crop=PICTURE),
    Shot("70-list", FINAL, None, CODE + 'if (frame == 8) select(find("Duck"));\n' + click(1130, 266, 20, "gold"), frame=60, crop=(959, 20, 321, 400)),
    Shot("70-add", FINAL, None, CODE + 'if (frame == 8) select(find("Light 3"));\n' + click(1100, 391, 20, "cam"), frame=60, crop=(959, 20, 321, 520)),
    Shot("70-game", GAME, None, CODE + """m_Viewport.Options.ShowShapes = false;
if (frame == 8) select(find("Duck"));""", frame=60, crop=(0, 0, 1280, 538)),
]
