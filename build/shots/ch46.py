from .ch42 import POSE
from .common import NO_OUTLINE, Shot, State, View


def small_lights(count):
    """C++ that does what the Lighting panel does when Small Lights changes."""
    return f"""
m_SmallLightCount = {count};
m_SceneRenderer->ClearPointLights();
for (int i = 0; i < 4 + m_SmallLightCount; ++i)
{{
    VizEngine::PointLight pl;
    if (i < 4)
    {{
        pl.Position = m_PBRLightPositions[i];
        pl.Diffuse = m_PBRLightColors[i];
    }}
    else
    {{
        const int n = i - 4;
        const float angle = n * 2.39996f;
        const float radius = 12.0f * std::sqrt((n + 0.5f) / static_cast<float>(m_SmallLightCount));
        pl.Position = glm::vec3(radius * std::cos(angle), -0.5f, radius * std::sin(angle));
        pl.Diffuse = 2.0f * (0.5f + 0.5f * glm::cos(glm::vec3(0.0f, 2.1f, 4.2f) + n * 1.7f));
        pl.Range = m_SmallLightRange;
    }}
    m_SceneRenderer->AddPointLight(pl);
}}"""


FORWARD_PLUS = """
if (m_SceneRenderer->GetRenderPathType() != VizEngine::RenderPathType::ForwardPlus)
    m_SceneRenderer->SetRenderPath(VizEngine::RenderPathType::ForwardPlus);
"""
SETUP_46 = POSE + NO_OUTLINE + FORWARD_PLUS + small_lights(300)
CH46 = State("46", setup=SETUP_46)
# The Sandbox cannot reach the checkbox of the Forward+ panel, so it starts turned on
HEATMAP = State("46", setup=SETUP_46, changes=(
    ("VizEngine/src/VizEngine/Renderer/ForwardPlusRenderPath.h", "bool m_ShowHeatmap = false;",
     "bool m_ShowHeatmap = true;"),))
VIEW_46 = View((11.0, 5.0, -3.2), (0.0, -0.5, -1.7), 47.0)
NO_SUN = "m_Light.Diffuse = glm::vec3(0.0f); m_SceneRenderer->SetDirectionalLight(m_Light);"
SHOTS = [
    Shot("46-small-lights", CH46, VIEW_46, NO_SUN),
    Shot("46-heatmap", HEATMAP, VIEW_46, panels={"Forward+": (12, 12, 320, 120)}),
]
