from .ch50 import FREE
from .ch52 import on_entity
from .ch58c import START
from .ch60 import SETUP
from .common import SANDBOX, Shot, State, View

RENDERER = "VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp"

CH62 = State("62", setup=SETUP)
RELEASE = State("62", setup=SETUP, changes=FREE, build_type="Release")
NEAR_PLANE = State("62", setup=SETUP, changes=(
    (RENDERER, "GetDirectionalLight()), false)", "GetDirectionalLight()), true)"),))

STATS = {"Stats": None}
OUTSIDE = View((-58.0, 46.0, -44.0), (0.0, 0.0, 12.0), 45.0)   # the frozen view from the side, with the sun behind us
FIELD = View((-16.0, 13.0, -40.0), (0.0, 0.0, 6.0), 45.0)      # over the terrace and the cubes around it
SUN_VIEW = View((0.0, 13.0, -19.0), (0.0, 1.5, 3.0), 45.0)
SHADOWS = View((-10.0, 8.0, -14.0), (0.5, 1.2, 0.0), 45.0)


# The cubes are below the sea, so the reader switches it off
NO_SEA = "{" + on_entity("Sea", "m_Scene.SetEnabled(entity, false);") + "}\n"


def grid(count):
    """What the slider does."""
    return NO_SEA + f"if (m_GridCubeCount != {count}) {{ m_GridCubeCount = {count}; UpdateGrid(); }}\n"


def freeze(position, target):
    """Freeze the view of another camera than the one of the picture, as if somebody had pressed F7 there."""
    return f"""
static int captureFrozen = 0;
if (captureFrozen++ == 0)
{{
    const glm::vec3 captureWay = glm::normalize(glm::vec3{target} - glm::vec3{position});
    captureView.Position = glm::vec3{position};
    captureView.Rotation = glm::vec3(-std::asin(captureWay.y), std::atan2(captureWay.x, captureWay.z), 0.0f);
}}
else
    m_SceneRenderer->SetFreezeCulling(true);
"""


# A cube between the sun and the box of the shadow map
HIGH = """
static bool captureHigh = false;
if (!captureHigh)
{
    captureHigh = true;
    const entt::entity captureCube = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "High");
    auto& captureTransform = m_Scene.GetRegistry().get<VizEngine::Transform>(captureCube);
    captureTransform.Position = m_SceneRenderer->GetLightManager()->GetDirectionalLight().GetDirection() * -40.0f + glm::vec3(0.0f, 0.0f, -2.0f);
    captureTransform.Scale = glm::vec3(5.0f);
}
"""
LATER = "static int captureWait = 0;\nif (captureWait++ > 0)\n{\n" + HIGH + "}\n"  # the first frame finds the light

SHOTS = [
    Shot("62-grid-off", RELEASE, FIELD, grid(10000) + "m_SceneRenderer->SetEnableCulling(false);", panels=STATS, seconds=3.0),
    Shot("62-grid-on", RELEASE, FIELD, grid(10000), panels=STATS, seconds=3.0),
    Shot("62-frozen", CH62, OUTSIDE, grid(900) + freeze(START.position, START.target)),
    Shot("62-boxes", CH62, OUTSIDE, grid(900) + freeze(START.position, START.target) + "m_SceneRenderer->SetShowObjectBoxes(true);"),
    Shot("62-shadows", CH62, SHADOWS, freeze((0.0, 3.0, -9.0), (-9.0, 0.0, 0.0))),
    Shot("62-near-wrong", NEAR_PLANE, SUN_VIEW, LATER),
    Shot("62-near-right", CH62, SUN_VIEW, LATER),
]
