from .common import M_TURN, NO_OUTLINE, Shot, State, View

# The gold sphere is the sixth object of the scene
CH35 = State("35", setup=M_TURN + NO_OUTLINE)
SPHERE_36 = View((-0.9, 7.6, -7.8), (-1.45, -0.1, -4.1), 20.0)
GOLD = 'for (size_t i = 0; i < m_Scene.Size(); i++) if (m_Scene[i].Name == "Sphere") m_Scene[i].Roughness = %s;'

SHOTS = [
    Shot("36-smooth", CH35, SPHERE_36, GOLD % "0.05f"),
    Shot("36-rough", CH35, SPHERE_36, GOLD % "1.0f"),
]
