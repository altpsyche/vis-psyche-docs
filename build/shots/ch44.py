from .ch42 import POSE
from .common import NO_OUTLINE, Shot, State, View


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
SHOTS = [
    Shot("44-point-lights-off", CH44, BACK_44, point_lights("glm::vec3(1.0f)", "0.0f")),
    Shot("44-point-lights-on", CH44, BACK_44, point_lights("glm::vec3(1.0f)", "3.0f")),
    Shot("44-cubes-before", BEFORE_44, GRID_44, GRID),
    Shot("44-cubes-after", CH44, GRID_44, GRID),
]
