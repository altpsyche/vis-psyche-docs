from .common import M_TURN, NO_OUTLINE, Shot, State, View

CH35 = State("35", setup=M_TURN + NO_OUTLINE)
GRID_35 = View((16.5, 18.5, 26.5), (-0.2, 2.6, 0.6))

SHOTS = [
    Shot("35-instancing", CH35, GRID_35,
         "m_ShowInstancingDemo = true; m_Scene[m_InstancedSceneIndex].Active = true;"),
]
