from .ch50 import START
from .common import GUI, NO_OUTLINE, SANDBOX, Shot, State, View

# From this chapter on, the objects have a Transform and a Name instead of a SceneObject
POSE = """
for (auto [captureEntity, transform, name, spin] : m_Scene.GetRegistry().view<VizEngine::Transform, VizEngine::Name, Spin>().each())
    transform.Rotation.y = name.Value == "Water Bottle" ? glm::radians(-80.0f) : -0.5f;
"""


def on_entity(name, code):
    """C++ that runs code with the entity of this name as `entity`, once."""
    return f"""
static bool captureDone = false;
if (!captureDone)
{{
    captureDone = true;
    auto& registry = m_Scene.GetRegistry();
    entt::entity entity = entt::null;
    for (auto [candidate, entityName] : registry.view<VizEngine::Name>().each())
        if (entityName.Value == "{name}") entity = candidate;
    {code}
}}
"""


def lamp(time):
    """Stops the lamp at this time of Hover: 0 is the lowest point, pi the highest."""
    return on_entity("Lamp", f"auto& hover = registry.get<Hover>(entity); hover.Speed = 0.0f; hover.Time = {time};")


# The reader opens this section with a click
OPEN = ((SANDBOX, 'section("Render Path", &Sandbox::DrawRenderPath, true);',
         'section("Render Path", &Sandbox::DrawRenderPath);'),
        (SANDBOX, 'section("Scene Objects", &Sandbox::DrawSceneObjects);',
         'section("Scene Objects", &Sandbox::DrawSceneObjects, true);'))
CH52 = State("52", setup=POSE + NO_OUTLINE, changes=OPEN)
# The selected entity is below the list, so the reader has to scroll
SCROLLED = State("52", setup=POSE + NO_OUTLINE, changes=OPEN + (
    (GUI, "return ImGui::Checkbox(label, value);",
     'if (std::string(label) == "Active") ImGui::SetScrollHereY(0.07f);\n'
     "\t\treturn ImGui::Checkbox(label, value);"),))

LAMP = View((0.0, 2.2, -12.5), (-0.6, 0.2, -5.0), 45.0)

SETTINGS = {"Settings": (10, 10, 380, 700)}
SELECT = "m_SelectedObject = entity;"

SHOTS = [
    Shot("52-lamp-low", CH52, LAMP, lamp("0.0f")),
    Shot("52-lamp-high", CH52, LAMP, lamp("3.14159265f")),
    Shot("52-lamp-off", CH52, LAMP, on_entity("Lamp", "m_Scene.SetEnabled(entity, false);")),
    Shot("52-list", CH52, START, on_entity("Lamp", SELECT), panels=SETTINGS, crop=(10, 72, 380, 344)),
    Shot("52-panel-lamp", SCROLLED, START, on_entity("Lamp", SELECT), panels=SETTINGS, crop=(10, 32, 380, 580)),
    Shot("52-panel-sun", SCROLLED, START, on_entity("Sun", SELECT), panels=SETTINGS, crop=(10, 32, 380, 470)),
]
