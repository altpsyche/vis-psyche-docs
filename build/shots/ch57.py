from .ch50 import SPHERE, START
from .ch52 import POSE
from .ch56b import CUBE, SETTINGS
from .common import NO_OUTLINE, Shot, State

# The lamp stands still, so that both pictures of a pair have the same light
SETUP = POSE + NO_OUTLINE + " m_AnimationSpeed = 0.0f;\n"
CH57 = State("57", setup=SETUP)
FORGETFUL = State("57", until="## Step 3", setup=SETUP)

LIT = "resources/shaders/defaultlit.shader"
SSAO = "resources/shaders/ssao.shader"
BRICK = "assets/materials/brick.material"
MINE = "assets/materials/mine.png"
WAIT = 2.5  # the engine needs up to half a second to notice

FOG = r"""    vec3 color = ComputeLighting(surface);
    float fog = 1.0 - exp(-0.03 * distance(u_ViewPos, v_WorldPos));
    color = mix(color, vec3(0.6, 0.65, 0.8), fog);
"""


def edit(path, old="", new="", copy=""):
    """What the reader does in an editor while the program runs. Undone when it ends."""
    return f"""
static struct Edit
{{
    std::filesystem::path File = VizEngine::Paths::Resolve("{path}");
    std::filesystem::path Copy = VizEngine::Paths::Resolve("{MINE}");
    std::string Text = [this] {{ std::ifstream in(File); return std::string(std::istreambuf_iterator<char>(in), {{}}); }}();
    Edit()
    {{
        std::string text = Text;
        const std::string old = R"~({old})~";
        text.replace(text.find(old), old.size(), R"~({new})~");
        std::ofstream(File) << text;
    }}
    ~Edit()
    {{
        std::ofstream(File) << Text;
        std::filesystem::remove(Copy);
    }}
}} captureEdit;
""" + (f"""
static int captureFrames = 0;
if (++captureFrames == 60)
    std::filesystem::copy_file(VizEngine::Paths::Resolve("{copy}"), captureEdit.Copy);
""" if copy else "")


OWN_IMAGE = ("assets/polyhaven/medieval_red_brick/textures/medieval_red_brick_diff_1k.jpg", MINE)

CLOSE = (80, 40, 800, 600)  # only the cube: a wall of bricks makes a large file

SHOTS = [
    Shot("57-before", CH57, START, seconds=WAIT),
    Shot("57-after", CH57, START, edit(LIT, "    vec3 color = ComputeLighting(surface);\n", FOG), seconds=WAIT),
    Shot("57-ssao-kept", CH57, SPHERE, edit(SSAO), seconds=WAIT),
    Shot("57-ssao-lost", FORGETFUL, SPHERE, edit(SSAO), seconds=WAIT),
    Shot("57-error", CH57, START, edit(LIT, "vec4(color, alpha)", "vec4(colour, alpha)"), seconds=WAIT,
         panels=SETTINGS, crop=(8, 8, 380, 110)),
    Shot("57-pink", CH57, CUBE, edit(BRICK, *OWN_IMAGE), seconds=WAIT, crop=CLOSE),
    Shot("57-appeared", CH57, CUBE,
         edit(BRICK, *OWN_IMAGE, copy="assets/gltf-samples/Models/IridescentDishWithOlives/glTF/goldleaf_col.png"), seconds=WAIT,
         crop=CLOSE),
]
