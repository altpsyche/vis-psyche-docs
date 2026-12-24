from .ch42 import POSE, select
from .common import NO_OUTLINE, Shot, State, View

CH48 = State("48", setup=POSE + NO_OUTLINE)
IBL = "m_IBLIntensity = 1.0f;"
DUCK_48 = View((-3.6, 1.7, 10.5), (-0.2, 0.2, 2.2), 32.0)
CONTACT_48 = View((-3.6, 1.7, 10.5), (-1.35, -0.85, 3.6), 4.5)
SCENE_48 = View((14.5, 5.0, -7.5), (1.3, 0.45, 1.1), 42.0)
AO_SETUP = "m_SceneRenderer->GetSSAO()->SetSampleCount(4);"  # makes the pattern easy to see
AO = "m_SceneRenderer->GetSSAO()->GetTexture()->GetID()"

SHOTS = [
    Shot("48-ssao-off", CH48, DUCK_48, IBL + "m_SceneRenderer->SetEnableSSAO(false);"),
    Shot("48-ssao-on", CH48, DUCK_48, IBL),
    Shot("48-raw", CH48, CONTACT_48, AO_SETUP + "m_SceneRenderer->GetSSAO()->SetEnableBlur(false);", texture=AO),
    Shot("48-blurred", CH48, CONTACT_48, AO_SETUP, texture=AO),
    Shot("48-panel", CH48, SCENE_48,
         select("Water Bottle", "obj.ObjectTransform.Rotation.y = glm::radians(-145.0f);"), panels={"SSAO": (12, 12, 345, 460)}),
]
