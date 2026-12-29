from .ch60 import SETUP
from .ch66b import by_name
from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .ch70c import INCLUDE, LINKS
from .ch70d import LEVEL_3
from .common import Shot, State, View

PANEL = "Editor/src/Panels/ViewportPanel.cpp"


def game(chapter, *changes):
    return State(chapter, program="Editor", project="DuckDuckRun", size=SIZE, build_type="Release", setup=START,
                 changes=(QUIT, INCLUDE, LEVEL_3, *changes))


BEFORE, GAME = game("71"), game("71b")
STREET = State("71b", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT, INCLUDE, LINKS,
    ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene")))
SANDBOX = State("71b", setup=SETUP)

# The image of the icons is red, and its first row is the top one. The picture should be gray, and not upside down
FIELD = game("71b", (PANEL, "look.Image = std::make_shared<VizEngine::Texture>(image.Pixels.data(), image.Width, image.Height, 1);",
    """std::vector<unsigned char> gray;
				for (int y = image.Height - 1; y >= 0; y--)
					for (int x = 0; x < image.Width; x++)
						gray.insert(gray.end(), 3, image.Pixels[y * image.Width + x]);
				look.Image = std::make_shared<VizEngine::Texture>(gray.data(), image.Width, image.Height, 3);"""))

BASE = CODE + "m_Viewport.Options.ShowShapes = false;\n"
ROOM = View((0.0, 11.5, -17.5), (0.0, 0.6, -3.0), 40.0)
WHOLE = (0, 0, 1280, 538)
PICTURE = (290, 20, 669, 518)

LIST = """if (frame == 12) mouse.AddKeyEvent(ImGuiMod_Ctrl, true);
if (frame == 30) mouse.AddKeyEvent(ImGuiMod_Ctrl, false);
if (frame > 10) mouse.AddMousePosEvent(676.0f, 269.0f);
if (frame == 20) mouse.AddMouseButtonEvent(1, true);
if (frame == 24) mouse.AddMouseButtonEvent(1, false);
"""
VIEWS = by_name("Camera Above", "m_SecondCamera = entity;") + """m_ShowSecondView = true;
m_ShowShapes = m_ShowAllShapes = true;
VizEngine::Engine::Get().GetWindowView().Grid = VizEngine::GridLook{};
"""

NOON = 'if (frame == 7) scene.GetRegistry().get<VizEngine::Atmosphere>(find("Environment")).Hour = 12.0f;\n'
LOOK = "VizEngine::Engine::Get().GetSceneRenderer().GetIcons()->Look.Image"
IMAGE = f"{LOOK} ? {LOOK}->GetID() : 0"  # Not in the first frame

SHOTS = [
    Shot("71b-before", BEFORE, ROOM, BASE, frame=60, crop=WHOLE),
    Shot("71b-after", GAME, ROOM, BASE, frame=60, crop=WHOLE),
    Shot("71b-lane", GAME, View((0.0, 9.0, -17.0), (0.0, 0.0, -3.5), 50.0), BASE + 'if (frame == 8) select(find("Lane 2"));\n', frame=60, crop=WHOLE),
    Shot("71b-light", GAME, View((2.0, 34.0, -34.0), (-7.0, 0.0, 0.0), 50.0), BASE + 'if (frame == 8) select(find("Oil Lamp"));\n', frame=60, crop=PICTURE),
    Shot("71b-grid", GAME, View((12.0, 50.0, -60.0), (0.0, 0.0, 5.0), 45.0), BASE, frame=60, crop=PICTURE),
    Shot("71b-wall", STREET, View((-13.0, 9.0, -14.0), (0.0, 2.0, 4.0), 50.0), BASE + NOON + LIST, frame=60, crop=PICTURE),
    Shot("71b-field", FIELD, None, BASE, texture=IMAGE, frame=60),
    Shot("71b-views", SANDBOX, View((1.0, 2.6, -13.0), (-3.0, 0.0, 0.0), 55.0), VIEWS, {"Second View": (440, 368, 500, 330)}, frame=30, crop=(0, 60, 960, 660)),
]
