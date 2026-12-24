from .common import M_TURN, NO_OUTLINE, Shot, State, View

BEFORE_35 = State("35", until="## Step 7", setup=M_TURN + NO_OUTLINE)
CH35 = State("35", setup=M_TURN + NO_OUTLINE)
GRID_35 = View((16.5, 18.5, 26.5), (-0.2, 2.6, 0.6))
BELOW_35 = View((8.5, 3.6, -14.0), (0.0, 1.6, 0.0), 50.0)
GRID = "m_ShowInstancingDemo = true; m_Scene[m_InstancedSceneIndex].Active = true;"

SHOTS = [
    Shot("35-instancing", CH35, GRID_35, GRID),
    Shot("35-shadows-before", BEFORE_35, BELOW_35, GRID),
    Shot("35-shadows-after", CH35, BELOW_35, GRID),
]
