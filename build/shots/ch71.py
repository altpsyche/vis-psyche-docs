from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT, drag
from .ch70 import click
from .ch70c import INCLUDE, LINKS
from .common import Shot, State

RENDERER = "VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp"
OUTLINE = "VizEngine/src/resources/shaders/selection_outline.shader"


def street(chapter, *changes, scene="street"):
    return State(chapter, program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, LINKS,
        ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", f"assets/scenes/{scene}.scene"), *changes))


BEFORE, STREET, SANDBOX = street("70e"), street("71"), street("71", scene="sandbox")

# The numbers of all objects in each frame, with a color for each number
NUMBERS = street("71",
    (RENDERER, "m_Selection->Pick(view, scene, camera, renderer);",
     "view.Question = PickArea{ 0, 0, view.Width, view.Height };\n\t\t\tm_Selection->Pick(view, scene, camera, renderer);"),
    (RENDERER, "if (m_EnableOutlines && m_Selection->Mark(view, scene, camera, renderer))", "if (m_EnableOutlines)"),
    (OUTLINE, "    // The nearest pixel around us with a higher mark.", """    if (own == 0xFFFFFFFFu) FragColor = vec4(0.0, 0.0, 0.0, 1.0);
    else FragColor = vec4(0.25 + 0.75 * fract(vec3((own & 0xFFFFFu) + 1u) * vec3(0.618034, 0.754878, 0.569840)), 1.0);
    return;
    // The nearest pixel around us with a higher mark."""))

BASE = CODE + """m_Viewport.Options.ShowShapes = false;
"""
LAMP = BASE + 'if (frame == 8) select(find("Right Lamp 1"));\n'
RECTANGLE = drag(660, 200, 930, 400)

PICTURE = (290, 20, 669, 518)

SHOTS = [
    Shot("71-before", BEFORE, None, CODE + 'm_Viewport.Options.ShowShapes = false;\nif (frame == 8) select(find("Right Lamp 1"));\n', frame=60, crop=(0, 0, 960, 540)),
    Shot("71-outline", STREET, None, LAMP, frame=60, crop=(0, 0, 960, 540)),
    Shot("71-ids", NUMBERS, None, BASE, frame=60, crop=PICTURE),
    Shot("71-part", STREET, None, BASE + click(340, 260, 20) + click(340, 260, 40), frame=60, crop=PICTURE),
    Shot("71-rectangle", STREET, None, BASE + RECTANGLE, frame=60, crop=PICTURE),
    Shot("71-several", STREET, None, BASE + RECTANGLE + "if (frame == 40) mouse.AddMouseButtonEvent(0, false);\n", frame=70, crop=PICTURE),
    Shot("71-list", STREET, None, BASE + """if (frame == 12) mouse.AddKeyEvent(ImGuiMod_Ctrl, true);
if (frame == 30) mouse.AddKeyEvent(ImGuiMod_Ctrl, false);
if (frame > 10) mouse.AddMousePosEvent(frame < 40 ? 365.0f : 440.0f, frame < 40 ? 260.0f : 290.0f);
if (frame == 20) mouse.AddMouseButtonEvent(1, true);
if (frame == 24) mouse.AddMouseButtonEvent(1, false);
""", frame=70, crop=PICTURE),
    Shot("71-hidden", SANDBOX, None, BASE + 'if (frame == 8) select(find("Pyramid"));\n', frame=60, crop=PICTURE),
]
