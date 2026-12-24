from .common import NO_OUTLINE, Shot, State, View

# Fixes the rotation of the objects. The bottle (Chapter 42b) turns its logo and display to the camera
POSE = """
for (auto& obj : m_Scene)
{
    if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
    obj.ObjectTransform.Rotation.y = obj.Name == "Water Bottle" ? glm::radians(-80.0f) : -0.5f;
}
"""


def select(name, code=""):
    """C++ that selects the object with this name, and changes it through `obj`."""
    return f"""
for (size_t i = 0; i < m_Scene.Size(); i++)
{{
    auto& obj = m_Scene[i];
    if (obj.Name != "{name}") continue;
    m_SelectedObject = static_cast<int>(i);
    {code}
}}"""


CH42 = State("42", setup=POSE + NO_OUTLINE)
SPHERE_42 = View((-0.4, 3.0, -8.6), (-0.6, 0.0, -4.0), 38.0)
OBJECTS = {"Scene Objects": (12, 12, 330, 460)}

SHOTS = [
    Shot("42-plastic", CH42, SPHERE_42, select(
        "Sphere", "obj.Color = glm::vec4(1.0f, 0.25f, 0.2f, 1.0f); obj.Metallic = 0.0f; obj.Roughness = 0.15f;"), OBJECTS),
    Shot("42-metal", CH42, SPHERE_42, select(
        "Sphere", "obj.Color = glm::vec4(1.0f); obj.Metallic = 1.0f; obj.Roughness = 0.1f;"), OBJECTS),
    Shot("42-rough-metal", CH42, SPHERE_42, select(
        "Sphere", "obj.Color = glm::vec4(1.0f); obj.Metallic = 1.0f; obj.Roughness = 0.6f;"), OBJECTS),
]
