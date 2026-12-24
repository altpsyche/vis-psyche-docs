from .ch42 import POSE
from .common import NO_OUTLINE, SANDBOX, Shot, State, View


def point_lights(color, intensity):
    """C++ that does what the Lighting panel does for the four point lights."""
    return f"""
m_PBRLightColor = {color};
m_PBRLightIntensity = {intensity};
m_SceneRenderer->ClearPointLights();
for (int i = 0; i < 4; ++i)
{{
    VizEngine::PointLight pl;
    pl.Position = m_PBRLightPositions[i];
    pl.Diffuse = m_PBRLightColor * m_PBRLightIntensity;
    m_SceneRenderer->AddPointLight(pl);
}}"""


CH44 = State("44", setup=POSE + NO_OUTLINE)
BACK_44 = View((4.5, 3.0, 11.5), (0.0, 0.2, 0.5), 40.0)
NO_SUN = "m_Light.Diffuse = glm::vec3(0.0f); m_SceneRenderer->SetDirectionalLight(m_Light);"
# The temporary fifth light of the check in Step 8
FIFTH_44 = State("44", setup=POSE + NO_OUTLINE, changes=(
    (SANDBOX, "\t\tm_SceneRenderer->SetSkybox(m_Skybox.get());\n",
     "\t\tm_SceneRenderer->AddPointLight(VizEngine::PointLight(\n"
     "\t\t\tglm::vec3(-1.5f, 0.0f, 4.5f), glm::vec3(8.0f, 0.0f, 0.0f)));\n"
     "\t\tm_SceneRenderer->SetSkybox(m_Skybox.get());\n"),))
# Not a picture of its own: frames.py captures this frame for 44-light-buffer
LIGHT_BUFFER = Shot("44-light-buffer", CH44, View((8.5, 3.6, -14.0), (0.0, 1.6, 0.0), 50.0),
                    "m_ShowInstancingDemo = true;")
SHOTS = [
    Shot("44-point-lights-off", CH44, BACK_44, NO_SUN + point_lights("glm::vec3(1.0f)", "0.0f")),
    Shot("44-point-lights-on", CH44, BACK_44, NO_SUN + point_lights("glm::vec3(1.0f)", "10.0f")),
    Shot("44-fifth-light", FIFTH_44, BACK_44),
]
