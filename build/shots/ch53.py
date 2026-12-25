from .ch50 import START
from .ch52 import OPEN, POSE, SETTINGS, on_entity
from .common import NO_OUTLINE, Shot, State, View

CH53 = State("53", setup=POSE + NO_OUTLINE, changes=OPEN)


def pivot(angle, time):
    """Stops the lamp at this angle of its circle and this time of Hover."""
    return on_entity("Lamp", f"""
    auto& hover = registry.get<Hover>(entity);
    hover.Speed = 0.0f;
    hover.Time = {time};""") + f"""
for (auto [candidate, name, transform] : m_Scene.GetRegistry().view<VizEngine::Name, VizEngine::Transform>().each())
    if (name.Value == "Lamp Pivot") transform.Rotation.y = {angle};
"""


LAMP = pivot("0.0f", "0.8f")
VASE = View((3.6, 2.4, -13.5), (3.4, 0.0, -5.5), 36.0)

SHOTS = [
    # The problem, in the program of Chapter 52: only one of the two parts was moved
    Shot("53-vase-alone", State("52", setup=POSE + NO_OUTLINE), VASE,
         on_entity("Vase", "registry.get<VizEngine::Transform>(entity).Position += glm::vec3(-1.2f, 0.0f, -1.8f);")),
    Shot("53-lamp-front", CH53, START, LAMP),
    Shot("53-lamp-behind", CH53, START, pivot("3.14159265f", "0.8f")),
    Shot("53-tree", CH53, START, on_entity("Flowers1", "m_SelectedObject = entity;"),
         panels=SETTINGS, crop=(10, 72, 380, 500)),
    Shot("53-vase-start", CH53, START, LAMP),
    Shot("53-vase-moved", CH53, START, LAMP + """
for (auto [vase, name, transform] : m_Scene.GetRegistry().view<VizEngine::Name, VizEngine::Transform>().each())
    if (name.Value == "Flower Vase")
        transform = VizEngine::Transform(glm::vec3(2.5f, -0.4f, -7.5f), glm::vec3(0.0f, 0.0f, glm::radians(29.0f)), glm::vec3(16.0f));
"""),
]
