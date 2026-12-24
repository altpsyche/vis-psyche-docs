from .common import LIT_SHADER, M_TURN, NO_OUTLINE, Shot, State, View

CH36 = State("36", setup=M_TURN + NO_OUTLINE)
CH37 = State("37", setup=M_TURN + NO_OUTLINE)
# The color texture is used as it is stored
NO_DECODE = State("37", setup=M_TURN + NO_OUTLINE, changes=(
    (LIT_SHADER, "albedo *= pow(texColor, vec3(2.2));", "albedo *= texColor;"),
))
SCENE_37 = View((4.6, 3.4, 11.5), (0.1, 0.75, 0.0))
GRID_37 = View((0.0, 2.6, 15.0), (0.0, 2.15, 0.0), 38.0)

# What the reader gets with Add Sphere and Delete Object: the ground and three rows of five spheres.
# This code runs before every frame, but it adds the spheres only once.
SPHERES = """
static bool spheresReady = false;
if (!spheresReady)
{
    spheresReady = true;
    while (m_Scene.Size() > 1) m_Scene.Remove(1);
    m_InstancedSceneIndex = -1;
    for (int row = 0; row < 3; row++)
    {
        for (int i = 0; i < 5; i++)
        {
            float t = i / 4.0f;
            auto& sphere = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
            sphere.ObjectTransform.Position = glm::vec3((i - 2) * 2.4f, 4.8f - row * 2.4f, 0.0f);
            sphere.Color = row == 0 ? glm::vec4(0.5f, 0.0f, 0.0f, 1.0f)
                         : row == 1 ? glm::vec4(1.0f, 0.76f, 0.33f, 1.0f) : glm::vec4(0.9f, 0.6f, 0.2f, 1.0f);
            sphere.Metallic = row == 0 ? 0.0f : row == 1 ? 1.0f : t;
            sphere.Roughness = row == 2 ? 0.3f : glm::mix(0.05f, 1.0f, t);
        }
    }
}
"""
# The sun shines from the front here, so that the upper rows throw no shadows on the lower ones
LIGHTS = """for (auto& color : m_PBRLightColors) color = glm::vec3(100.0f);
m_Light.Direction = glm::vec3(-0.2f, -0.4f, -1.0f);"""

SHOTS = [
    Shot("37-before", CH36, SCENE_37),
    Shot("37-after", CH37, SCENE_37),
    Shot("37-srgb-before", NO_DECODE, SCENE_37),
    Shot("37-materials", CH37, GRID_37, SPHERES + LIGHTS),
]
