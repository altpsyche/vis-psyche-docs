from .ch42 import POSE, select
from .common import NO_OUTLINE, Shot, State, View

SETUP = POSE + NO_OUTLINE
CH49 = State("49", setup=SETUP)
LOW = View((-3.6, 1.2, -13.0), (-1.6, 0.2, -1.0), 45.0)
DOWN = View((-3.6, 1.2, -13.0), (-1.8, -2.6, -2.0), 45.0)

# Temporary: the ground and the cube are smooth metal without textures
MIRROR = """
for (auto& obj : m_Scene)
{
    if (obj.Name != "Ground" && obj.Name != "Cube") continue;
    obj.Color = glm::vec4(0.98f, 0.98f, 0.98f, 1.0f);
    obj.Metallic = 1.0f;
    obj.Roughness = 0.05f;
    obj.TexturePtr = nullptr;
    obj.NormalTexturePtr = nullptr;
    obj.MetallicRoughnessTexturePtr = nullptr;
}"""

# Mistakes on purpose
SHADER = "VizEngine/src/resources/shaders/ssr.shader"
FILTERED = State("49", setup=SETUP, changes=((SHADER,
    "texelFetch(u_DepthTexture, clamp(ivec2(uv * vec2(size)), ivec2(0), size - 1), 0).r",
    "texture(u_DepthTexture, uv).r"),))
NO_THICKNESS = State("49", setup=SETUP, changes=((SHADER,
    "surfaceZ - ScreenToView(hit).z < u_Thickness", "true"),))

SHOTS = [
    Shot("49-ssr-off", CH49, LOW, "m_SceneRenderer->SetEnableSSR(false);"),
    Shot("49-ssr-on", CH49, LOW),
    Shot("49-panel", CH49, LOW, panels={"SSR": (12, 12, 345, 430)}),
    Shot("49-mirror", CH49, LOW, MIRROR),
    Shot("49-mirror-rough", CH49, LOW, MIRROR + select("Ground", "obj.Roughness = 0.3f;")),
    Shot("49-off-screen", CH49, DOWN, MIRROR),
    Shot("49-filtered-depth", FILTERED, LOW, MIRROR),
    Shot("49-no-thickness", NO_THICKNESS, LOW, MIRROR),
]
