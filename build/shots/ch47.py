from .ch42 import POSE, select
from .ch42b import DISPLAY
from .common import NO_OUTLINE, Shot, State, View

DEFERRED = """
if (m_SceneRenderer->GetRenderPathType() != VizEngine::RenderPathType::Deferred)
    m_SceneRenderer->SetRenderPath(VizEngine::RenderPathType::Deferred);
"""
BOTTLE = select("Water Bottle", "obj.ObjectTransform.Rotation.y = glm::radians(-145.0f);")  # display to the camera
RENDER_PATH = "VizEngine/src/VizEngine/Renderer/DeferredRenderPath.cpp"
# The G-buffer is private, so the panel that shows a texture also hands it to the capture code
CH47 = State("47", setup=POSE + NO_OUTLINE + DEFERRED + BOTTLE, changes=(
    (RENDER_PATH, "#include <exception>\n",
     '#include <cstdlib>\n#include <exception>\n#include <string>\n'
     'namespace VizEngine { void CaptureTexture(unsigned int id); }\n'),
    (RENDER_PATH, 'show("Albedo", *m_AlbedoTexture);', """
        const char* name = std::getenv("CAPTURE_SHOT");
        const std::string wanted = name ? name : "";
        if (wanted == "47-albedo") CaptureTexture(m_AlbedoTexture->GetID());
        if (wanted == "47-normals") CaptureTexture(m_NormalTexture->GetID());
        if (wanted == "47-material") CaptureTexture(m_MaterialTexture->GetID());
        if (wanted == "47-emissive") CaptureTexture(m_EmissiveTexture->GetID());
        show("Albedo", *m_AlbedoTexture);"""),
))
VIEW_47 = View((8.6, 3.8, -12.5), (1.1, 0.2, -2.4), 40.0)
SHOTS = [
    Shot("47-albedo", CH47, VIEW_47),
    Shot("47-normals", CH47, VIEW_47),
    Shot("47-material", CH47, VIEW_47),
    # The bottle turns back, and the camera is close to its display
    Shot("47-emissive", CH47, DISPLAY, POSE),
    Shot("47-final", CH47, VIEW_47),
]
