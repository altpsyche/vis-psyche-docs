from .common import M_TURN, NO_OUTLINE, Shot, State, View

SKYBOX_SHADER = "VizEngine/src/resources/shaders/skybox.shader"
SAMPLE = "texture(u_Skybox, v_TexCoords)"


def sky(level):
    """The skybox pass shows one mip level of its cubemap."""
    return State("38", setup=M_TURN + NO_OUTLINE,
                 changes=((SKYBOX_SHADER, SAMPLE, f"textureLod(u_Skybox, v_TexCoords, {level}.0)"),))


CH38 = State("38", setup=M_TURN + NO_OUTLINE)
SCENE_38 = View((4.6, 3.4, 11.5), (0.1, 0.75, 0.0))  # the same as in Chapter 37
BALLS_38 = View((0.0, 1.8, 8.6), (0.0, 1.4, 0.0), 35.0)
SKY_38 = View((0.0, 2.0, 0.0), (-8.0, 3.0, -9.5), 50.0)

# Four spheres from the Add Sphere button: smooth and rough, plastic above metal. Added only once
BALLS = """
static bool ballsReady = false;
if (!ballsReady)
{
    ballsReady = true;
    while (m_Scene.Size() > 1) m_Scene.Remove(1);
    m_InstancedSceneIndex = -1;
    for (int i = 0; i < 4; i++)
    {
        auto& sphere = m_Scene.Add(m_SphereMesh, "Sphere " + std::to_string(m_NextObjectID++));
        sphere.ObjectTransform.Position = glm::vec3(i % 2 * 2.6f - 1.3f, i < 2 ? 2.7f : 0.1f, 0.0f);
        sphere.Color = i < 2 ? glm::vec4(0.8f, 0.2f, 0.2f, 1.0f) : glm::vec4(1.0f, 0.76f, 0.33f, 1.0f);
        sphere.Metallic = i < 2 ? 0.0f : 1.0f;
        sphere.Roughness = i % 2 == 0 ? 0.05f : 1.0f;
    }
    m_Light.Direction = glm::vec3(-0.2f, -0.4f, -1.0f);
}
"""
NO_IBL = "m_UseIBL = false;"

# The cube as smooth metal. The camera looks down on it, so its sides reflect what is below the horizon
CUBE_38 = View((5.6, 3.2, 5.6), (3.0, -0.1, 0.0), 32.0)
METAL_CUBE = """m_LowerHemisphereColor = glm::vec3(1.0f);
for (auto& obj : m_Scene)
    if (obj.Name == "Cube") { obj.Metallic = 1.0f; obj.Roughness = 0.05f; }
"""


def show(cubemap):
    """Only the sky, drawn from the given cubemap."""
    return f"""for (size_t i = 0; i < m_Scene.Size(); i++) m_Scene[i].Active = false;
static bool skyReady = false;
if (!skyReady) m_Skybox = std::make_unique<VizEngine::Skybox>({cubemap});
skyReady = true;"""


SHOTS = [
    Shot("38-ibl-off", CH38, SCENE_38, NO_IBL),
    Shot("38-ibl-on", CH38, SCENE_38),
    Shot("38-spheres-ibl-off", CH38, BALLS_38, BALLS + NO_IBL),
    Shot("38-spheres-ibl-on", CH38, BALLS_38, BALLS),
    Shot("38-ground-off", CH38, CUBE_38, METAL_CUBE + "m_LowerHemisphereIntensity = 0.0f;"),
    Shot("38-ground-on", CH38, CUBE_38, METAL_CUBE + "m_LowerHemisphereIntensity = 1.0f;"),
    Shot("38-brdf-lut", CH38, SCENE_38, texture="m_BRDFLut->GetID()"),
    Shot("38-environment", CH38, SKY_38, show("m_SkyboxCubemap")),
    Shot("38-irradiance", CH38, SKY_38, show("m_IrradianceMap")),
    Shot("38-prefiltered-1", sky(1), SKY_38, show("m_PrefilteredMap")),
    Shot("38-prefiltered-2", sky(2), SKY_38, show("m_PrefilteredMap")),
    Shot("38-prefiltered-4", sky(4), SKY_38, show("m_PrefilteredMap")),
]
