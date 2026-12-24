from .ch42 import POSE
from .common import NO_OUTLINE, Shot, State, View

PREPASS = "m_SceneRenderer->SetEnableDepthPrepass(true);"
CH45 = State("45", setup=POSE + NO_OUTLINE + PREPASS)
# Writes the distance from the camera instead of the normal, in a copy of the prepass shader
DEPTH_45 = State("45", setup=POSE + NO_OUTLINE + PREPASS, changes=(
    ("VizEngine/src/resources/shaders/depth_normal.shader", "NormalOut = vec4(N, 1.0);",
     "NormalOut = vec4(vec3(1.0 / gl_FragCoord.w / 25.0), 1.0);"),))
VIEW_45 = View((9.5, 3.2, 8.5), (0.6, 0.0, -0.6), 46.0)
NORMALS = "m_SceneRenderer->GetDepthPrepass()->GetNormalTexture()->GetID()"
SHOTS = [
    Shot("45-panel", CH45, VIEW_45, panels={"Depth Prepass": (12, 12, 345, 330)}),
    Shot("45-normals", CH45, VIEW_45, texture=NORMALS),
    Shot("45-depth", DEPTH_45, VIEW_45, texture=NORMALS),
]
