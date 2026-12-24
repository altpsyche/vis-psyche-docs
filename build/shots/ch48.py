from .ch42 import POSE, select
from .common import NO_OUTLINE, Shot, State, View

CH48 = State("48", setup=POSE + NO_OUTLINE)
IBL = "m_IBLIntensity = 1.0f;"
DUCK_48 = View((-3.6, 1.7, 10.5), (-0.2, 0.2, 2.2), 32.0)
SCENE_48 = View((11.0, 5.0, -15.0), (3.2, 0.45, -1.2), 42.0)
AO_SETUP = "m_SceneRenderer->GetSSAO()->SetSampleCount(4);"  # makes the pattern easy to see
AO = "m_SceneRenderer->GetSSAO()->GetTexture()->GetID()"
# 160x120 pixels of the occlusion texture at the foot of the duck, enlarged six times without smoothing.
# Only the engine can call OpenGL here, so the function goes into one of its files.
SSAO_CPP = "VizEngine/src/VizEngine/Renderer/SSAOEffect.cpp"
CROP_48 = State("48", setup=POSE + NO_OUTLINE, changes=((SSAO_CPP, "#include <cmath>\n", """#include <cmath>
VizEngine_API unsigned int EnlargePart(unsigned int source, int x, int y)
{
    static unsigned int fbo[2] = {}, enlarged = 0;
    if (!enlarged)
    {
        glCreateFramebuffers(2, fbo);
        glCreateTextures(GL_TEXTURE_2D, 1, &enlarged);
        glTextureStorage2D(enlarged, 1, GL_R16F, 960, 720);
    }
    glNamedFramebufferTexture(fbo[0], GL_COLOR_ATTACHMENT0, source, 0);
    glNamedFramebufferTexture(fbo[1], GL_COLOR_ATTACHMENT0, enlarged, 0);
    glBlitNamedFramebuffer(fbo[0], fbo[1], x, y, x + 160, y + 120, 0, 0, 960, 720,
                           GL_COLOR_BUFFER_BIT, GL_NEAREST);
    return enlarged;
}
"""),))
AO_CROP = f"[&] {{ unsigned int EnlargePart(unsigned int, int, int); return EnlargePart({AO}, 265, 150); }}()"

SHOTS = [
    Shot("48-ssao-off", CH48, DUCK_48, IBL + "m_SceneRenderer->SetEnableSSAO(false);"),
    Shot("48-ssao-on", CH48, DUCK_48, IBL),
    Shot("48-raw", CROP_48, DUCK_48, AO_SETUP + "m_SceneRenderer->GetSSAO()->SetEnableBlur(false);", texture=AO_CROP),
    Shot("48-blurred", CROP_48, DUCK_48, AO_SETUP, texture=AO_CROP),
    Shot("48-panel", CH48, SCENE_48,
         select("Water Bottle", "obj.ObjectTransform.Rotation.y = glm::radians(-145.0f);"), panels={"SSAO": (12, 12, 345, 460)}),
]
