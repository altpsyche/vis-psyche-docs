from .ch50 import START
from .common import GUI, NO_OUTLINE, SANDBOX, Shot, State, View

# From this chapter on, the objects are in a registry: the loops of the older files do not fit any more
POSE = """
for (auto [captureEntity, obj] : m_Scene.GetRegistry().view<VizEngine::SceneObject>().each())
{
    if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
    if (obj.Name == "Flowers" || obj.Name == "Vase") continue;
    obj.ObjectTransform.Rotation.y = obj.Name == "Water Bottle" ? glm::radians(-80.0f) : -0.5f;
}
"""


def select(name, code=""):
    """C++ that selects the object with this name once, and then runs code with it as `entity`."""
    return f"""
static bool captureSelected = false;
if (!captureSelected)
{{
    captureSelected = true;
    auto& registry = m_Scene.GetRegistry();
    for (auto [entity, obj] : registry.view<VizEngine::SceneObject>().each())
        if (obj.Name == "{name}") m_SelectedObject = entity;
    const entt::entity entity = m_SelectedObject;
    (void)entity;
    {code}
}}
"""


# The reader opens this section with a click
OPEN = ((SANDBOX, 'section("Render Path", &Sandbox::DrawRenderPath, true);',
         'section("Render Path", &Sandbox::DrawRenderPath);'),
        (SANDBOX, 'section("Scene Objects", &Sandbox::DrawSceneObjects);',
         'section("Scene Objects", &Sandbox::DrawSceneObjects, true);'))
HANDLES = State("51", until="## Step 6", setup=POSE + NO_OUTLINE, changes=OPEN)
CH51 = State("51", setup=POSE + NO_OUTLINE, changes=OPEN)
# The components are below the list and the material, so the reader has to scroll
SCROLLED = State("51", setup=POSE + NO_OUTLINE, changes=OPEN + (
    (GUI, "return ImGui::Checkbox(label, value);",
     'if (std::string(label) == "Active") ImGui::SetScrollHereY(0.07f);\n'
     "\t\treturn ImGui::Checkbox(label, value);"),))

SPHERE = View((-3.6, 1.6, -11.0), (-1.2, 0.3, -3.0), 45.0)

SETTINGS = {"Settings": (10, 10, 380, 700)}
LIST = (10, 78, 380, 218)
COMPONENTS = (10, 32, 380, 520)

# Hover at the top of its movement, and standing still there
TOP = "auto& hover = registry.emplace<Hover>(entity); hover.Speed = 0.0f; hover.Time = 3.14159265f;"

SHOTS = [
    Shot("51-list-before", HANDLES, START, select("Cube"), panels=SETTINGS, crop=LIST),
    Shot("51-list-after", HANDLES, START,
         select("Cube", "m_Scene.Remove(entity); m_SelectedObject = entt::null;"),
         panels=SETTINGS, crop=LIST),
    Shot("51-components", SCROLLED, START, select("Sphere", "registry.emplace<Hover>(entity);"),
         panels=SETTINGS, crop=COMPONENTS),
    Shot("51-hover-off", CH51, SPHERE),
    Shot("51-hover-on", CH51, SPHERE, select("Sphere", TOP)),
]
