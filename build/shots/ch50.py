from .ch42 import POSE
from .common import NO_OUTLINE, SANDBOX, Shot, State, View

# With VSync the GPU has free time and may run slower, so the times are taken without it
FREE = ((SANDBOX, "config.Width = ", "config.VSync = false;\n\tconfig.Width = "),)
SETUP = POSE + NO_OUTLINE
CH50 = State("50", setup=SETUP, changes=FREE)
BEFORE = State("49", setup=SETUP)

START = View((0.0, 6.0, -15.0), (0.0, 1.36, 0.0), 45.0)  # where the program starts

SPHERE = View((-3.6, 1.2, -13.0), (-0.75, 0.2, -1.0), 40.0)  # LOW of Chapter 49, with the sphere in the middle


def compare(a, b):
    """C++ that compares two render paths."""
    return f"""
m_SceneRenderer->SetRenderPath(VizEngine::RenderPathType::{a});
m_SceneRenderer->SetComparePath(VizEngine::RenderPathType::{b});
m_SceneRenderer->SetEnableComparison(true);
"""


# The same 1024 small lights as the slider in the Lighting section (Chapter 46)
MANY_LIGHTS = """
static bool captureLights = false;
if (!captureLights)
{
    captureLights = true;
    for (int i = 0; i < 1024; ++i)
    {
        const float angle = i * 2.39996f;
        const float radius = 12.0f * std::sqrt((i + 0.5f) / 1024.0f);
        VizEngine::PointLight pl;
        pl.Position = glm::vec3(radius * std::cos(angle), -0.5f, radius * std::sin(angle));
        pl.Diffuse  = 2.0f * (0.5f + 0.5f * glm::cos(glm::vec3(0.0f, 2.1f, 4.2f) + i * 1.7f));
        pl.Range    = m_SmallLightRange;
        m_SceneRenderer->AddPointLight(pl);
    }
}
"""

STATS = {"Stats": None}
TABLE = (660, 0, 300, 290)  # the upper right corner
OLD_WINDOWS = ("Engine Stats", "Offscreen Render", "Shadow Map Debug", "Scene Objects", "Lighting",
               "Scene Controls", "Skybox", "IBL", "HDR & Tone Mapping", "Post-Processing",
               "OpenGL Essentials", "Depth Prepass", "SSAO", "SSR", "Render Path")

SHOTS = [
    Shot("50-seam-paths", CH50, START, compare("Forward", "Deferred"),
         panels={"Settings": (10, 10, 310, 236)} | STATS, seconds=2.0),
    Shot("50-seam-ssr", CH50, SPHERE, compare("ForwardPlus", "ForwardPlus")
         + "m_SceneRenderer->SetCompareSSR(false);", panels=STATS, seconds=2.0),
    Shot("50-times-default", CH50, START, compare("Forward", "ForwardPlus"),
         panels=STATS, seconds=3.0, crop=TABLE),
    Shot("50-times-lights", CH50, START, compare("Forward", "ForwardPlus") + MANY_LIGHTS,
         panels=STATS, seconds=3.0, crop=TABLE),
    Shot("50-ui-before", BEFORE, START, panels=dict.fromkeys(OLD_WINDOWS)),
    Shot("50-ui-after", CH50, START, panels={"Settings": None} | STATS, seconds=2.0),
]
