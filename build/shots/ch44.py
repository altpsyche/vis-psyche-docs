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


# Step 9 adds the new files to the build, so this earlier state needs them now
CMAKE = "VizEngine/CMakeLists.txt"
BEFORE_44 = State("44", until="## Step 8", setup=POSE + NO_OUTLINE, changes=(
    (CMAKE, "    src/VizEngine/OpenGL/ErrorHandling.cpp\n",
     "    src/VizEngine/OpenGL/ErrorHandling.cpp\n    src/VizEngine/OpenGL/ShaderStorageBuffer.cpp\n"),
    (CMAKE, "    src/VizEngine/Renderer/SceneRenderer.cpp\n",
     "    src/VizEngine/Renderer/SceneRenderer.cpp\n    src/VizEngine/Renderer/LightManager.cpp\n"),))
CH44 = State("44", setup=POSE + NO_OUTLINE)
BACK_44 = View((4.5, 3.0, 11.5), (0.0, 0.2, 0.5), 40.0)
GRID_44 = View((8.5, 3.6, -14.0), (0.0, 1.6, 0.0), 50.0)
GRID = "m_ShowInstancingDemo = true;"
NO_SUN = "m_Light.Diffuse = glm::vec3(0.0f); m_SceneRenderer->SetDirectionalLight(m_Light);"
# The temporary fifth light of the check in Step 9
FIFTH_44 = State("44", setup=POSE + NO_OUTLINE, changes=(
    (SANDBOX, "\t\tm_SceneRenderer->SetSkybox(m_Skybox.get());\n",
     "\t\tm_SceneRenderer->AddPointLight(VizEngine::PointLight(\n"
     "\t\t\tglm::vec3(-1.5f, 0.0f, 4.5f), glm::vec3(10.0f, 0.0f, 0.0f)));\n"
     "\t\tm_SceneRenderer->SetSkybox(m_Skybox.get());\n"),))
SHOTS = [
    Shot("44-point-lights-off", CH44, BACK_44, NO_SUN + point_lights("glm::vec3(1.0f)", "0.0f")),
    Shot("44-point-lights-on", CH44, BACK_44, NO_SUN + point_lights("glm::vec3(1.0f)", "10.0f")),
    Shot("44-fifth-light", FIFTH_44, BACK_44),
    Shot("44-cubes-before", BEFORE_44, GRID_44, GRID),
    Shot("44-cubes-after", CH44, GRID_44, GRID),
]
