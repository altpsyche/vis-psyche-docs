from .ch50 import START
from .ch52 import POSE, on_entity
from .ch56 import CH56
from .common import GUI, NO_OUTLINE, SANDBOX, Shot, State, View

SETUP = POSE + NO_OUTLINE
CH56B = State("56b", setup=SETUP)

# Temporary: only one section is open at the start
CLOSED = (SANDBOX, 'section("Quality", &Sandbox::DrawQuality, true);', 'section("Quality", &Sandbox::DrawQuality);')
LIST = State("56b", setup=SETUP, changes=(CLOSED,
    (SANDBOX, 'section("Assets", &Sandbox::DrawAssets);', 'section("Assets", &Sandbox::DrawAssets, true);')))
# The selected entity is below the list, so the reader has to scroll
OBJECTS = State("56b", setup=SETUP, changes=(CLOSED,
    (SANDBOX, 'section("Scene Objects", &Sandbox::DrawSceneObjects);', 'section("Scene Objects", &Sandbox::DrawSceneObjects, true);'),
    (GUI, "return ImGui::Button(label);",
     'if (std::string(label) == "Make Unique") ImGui::SetScrollHereY(0.4f);\n\t\treturn ImGui::Button(label);')))

# Before the terrace the scene is still the old one. For the pair with Chapter 56, it also keeps the old textures
OLD_TEXTURES = """
static bool captureOld = false;
if (!captureOld)
{
    captureOld = true;
    const std::string models = "assets/gltf-samples/Models/";
    const auto old = [&](const std::string& color, const std::string& roughMetal, const std::string& normal, float roughness)
    {
        auto surface = std::make_shared<VizEngine::Material>();
        surface->Metallic = 1.0f;
        surface->Roughness = roughness;
        surface->BaseColorTexture = VizEngine::Assets::GetTexture(models + color, VizEngine::TextureUse::Color);
        surface->MetallicRoughnessTexture = VizEngine::Assets::GetTexture(models + roughMetal, VizEngine::TextureUse::Data);
        surface->NormalTexture = VizEngine::Assets::GetTexture(models + normal, VizEngine::TextureUse::Data);
        return surface;
    };
    for (auto [entity, name, mesh] : m_Scene.GetRegistry().view<VizEngine::Name, VizEngine::MeshRenderer>().each())
    {
        if (name.Value == "Ground")
        {
            const auto ground = old("AlphaBlendModeTest/glTF/MatBed_baseColor.jpg", "AlphaBlendModeTest/glTF/MatBed_occlusionRoughnessMetallic.jpg",
                               "AlphaBlendModeTest/glTF/MatBed_normal.jpg", 0.3f);
            ground->OcclusionTexture = ground->MetallicRoughnessTexture;
            mesh.Surface = ground;
        }
        if (name.Value == "Pyramid")
            mesh.Surface = old("ChairDamaskPurplegold/glTF/chair_damask_basecolor.jpg", "ChairDamaskPurplegold/glTF/chair_damask_roughmetal.jpg",
                               "ChairDamaskPurplegold/glTF/chair_damask_normal.jpg", 1.0f);
        const auto copy = std::make_shared<VizEngine::Material>(*mesh.Surface);
        if (name.Value == "Glass Pane")
        {
            copy->BaseColor = glm::vec4(0.3f, 0.6f, 0.9f, 0.4f);
            copy->Roughness = VizEngine::Material().Roughness;
        }
        if (name.Value == "Lamp") copy->EmissiveFactor = glm::vec3(2.0f, 0.6f, 0.1f);
        if (name.Value == "Glass Pane" || name.Value == "Lamp") mesh.Surface = copy;
    }
}
"""
OLD_SCENE = State("56b", until="### The Terrace", setup=SETUP + OLD_TEXTURES)

CUBE = View((6.6, 1.5, -2.7), (3.0, 0.0, 0.0), 40.0)
DUCKS = View((-4.4, 1.3, -8.2), (-5.2, -0.1, -1.6), 40.0)
PYRAMID = (540, 290, 220, 240)  # from START: the threads are thinner than a pixel there

BOTTLE_ON_CUBE = on_entity("Cube", """
auto bottle = VizEngine::Assets::GetModel("assets/gltf-samples/Models/WaterBottle/glTF-Binary/WaterBottle.glb");
registry.get<VizEngine::MeshRenderer>(entity).Surface = bottle->GetMaterialForMesh(0);
""")


def two_ducks(unique):
    """The button "Add Duck", a new position, and a new color for the first duck."""
    return on_entity("Duck", """
auto duck = VizEngine::Assets::GetModel(DuckFile);
const entt::entity copy = m_Scene.Add(duck->GetMeshes()[0], "Duck " + std::to_string(m_NextObjectID++));
registry.emplace<Spin>(copy);
registry.get<VizEngine::Transform>(copy).Scale = glm::vec3(0.02f);
registry.get<VizEngine::Transform>(copy).Position = glm::vec3(-6.6f, -1.2f, -1.6f);
registry.get<VizEngine::MeshRenderer>(copy).Surface = duck->GetMaterialForMesh(0);
auto& surface = registry.get<VizEngine::MeshRenderer>(entity).Surface;
""" + ("surface = std::make_shared<VizEngine::Material>(*surface);\n" if unique else "")
        + "surface->BaseColor = glm::vec4(0.3f, 1.0f, 0.4f, 1.0f);")


# The button "Add Cube", and a click on the old cube in the list
SECOND_CUBE = on_entity("Cube", """
const entt::entity copy = m_Scene.Add(VizEngine::Assets::GetMesh("builtin/cube"), "Cube " + std::to_string(m_NextObjectID++));
registry.emplace<Spin>(copy);
registry.get<VizEngine::Transform>(copy).Scale = glm::vec3(2.0f);
registry.get<VizEngine::MeshRenderer>(copy).Surface = GetMaterial("brick");
m_SelectedObject = entity;
""")

SETTINGS = {"Settings": (8, 8, 380, 700)}

SHOTS = [
    Shot("56b-terrace", CH56B, START),
    Shot("56b-upside-down", CH56, CUBE, BOTTLE_ON_CUBE),
    Shot("56b-upright", CH56B, CUBE, BOTTLE_ON_CUBE),
    Shot("56b-pow", CH56, START, crop=PYRAMID),
    Shot("56b-srgb", OLD_SCENE, START, crop=PYRAMID),
    Shot("56b-shared", CH56B, DUCKS, two_ducks(False)),
    Shot("56b-unique", CH56B, DUCKS, two_ducks(True)),
    Shot("56b-panel", OBJECTS, START, SECOND_CUBE, panels=SETTINGS, crop=(8, 8, 380, 700)),
    Shot("56b-list", LIST, START, panels=SETTINGS, crop=(8, 8, 380, 700)),
]
