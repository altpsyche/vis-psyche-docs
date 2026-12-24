from .ch50 import START
from .ch52 import OPEN, POSE, SCROLLED, on_entity
from .common import NO_OUTLINE, SANDBOX, Shot, State, View

CH52B = State("52b", setup=POSE + NO_OUTLINE, changes=OPEN)
# The selected entity is below the list, so the reader has to scroll
PANEL = State("52b", setup=POSE + NO_OUTLINE, changes=SCROLLED.changes)
OLD = State("52", setup=POSE + NO_OUTLINE, changes=OPEN)

# The temporary code from the section "Two experiments"
BOX = State("52b", setup=POSE + NO_OUTLINE, changes=OPEN + (
    (SANDBOX, """registry.get<VizEngine::MeshRenderer>(vase).Surface = model->GetMaterialForMesh(1);
""", """registry.get<VizEngine::MeshRenderer>(vase).Surface = model->GetMaterialForMesh(1);

		const entt::entity box = m_Scene.Add(m_CubeMesh, "Leaf Box");
		registry.get<VizEngine::Transform>(box).Position = glm::vec3(0.0f, 0.5f, -7.0f);
		registry.get<VizEngine::Transform>(box).Scale = glm::vec3(2.0f);
		registry.get<VizEngine::MeshRenderer>(box).Surface = model->GetMaterialForMesh(0);

		const glm::vec3 normal(0.0f, 0.0f, -1.0f);
		const std::vector<VizEngine::Vertex> corners = {
			{ glm::vec4( 1.0f, 0.0f, 0.0f, 1.0f), normal, glm::vec4(1.0f, 0.0f, 0.0f, 1.0f), glm::vec2(0.0f) },
			{ glm::vec4(-1.0f, 0.0f, 0.0f, 1.0f), normal, glm::vec4(0.0f, 1.0f, 0.0f, 1.0f), glm::vec2(0.0f) },
			{ glm::vec4( 0.0f, 1.7f, 0.0f, 1.0f), normal, glm::vec4(0.0f, 0.0f, 1.0f, 1.0f), glm::vec2(0.0f) }
		};
		auto triangleMesh = std::make_shared<VizEngine::Mesh>(corners, std::vector<unsigned int>{ 0, 1, 2 });
		const entt::entity triangle = m_Scene.Add(triangleMesh, "Triangle");
		registry.get<VizEngine::Transform>(triangle).Position = glm::vec3(-3.0f, -0.9f, -7.0f);
		registry.get<VizEngine::MeshRenderer>(triangle).Surface.DoubleSided = true;
"""),))

VASE = View((3.0, 1.9, -11.6), (3.5, 0.35, -5.5), 40.0)
BELOW = View((3.4, 0.5, -7.8), (4.2, 1.6, -5.4), 40.0)
FLOOR = View((0.0, 5.0, -8.0), (0.0, -1.0, 0.5), 45.0)
SPHERE = View((-1.5, 1.2, -9.5), (-1.5, 0.0, -4.0), 40.0)
FRONT = View((-1.2, 2.2, -13.0), (-1.2, 0.3, -7.0), 40.0)

SURFACE = "auto& surface = registry.get<VizEngine::MeshRenderer>(entity).Surface; "
OUTLINE = "m_EnableOutlines = true; m_SceneRenderer->SetEnableOutlines(true); " \
          "m_SceneRenderer->SetSelectedObject(m_SelectedObject);"

SHOTS = [
    Shot("52b-vase", CH52B, VASE),
    Shot("52b-backs-off", CH52B, BELOW, on_entity("Flowers", SURFACE + "surface.DoubleSided = false;")),
    Shot("52b-backs-on", CH52B, BELOW),
    Shot("52b-outline", CH52B, VASE, on_entity("Flowers", "m_SelectedObject = entity;") + OUTLINE),
    Shot("52b-copper", CH52B, SPHERE, on_entity("Sphere", SURFACE +
         "auto preset = VizEngine::MaterialFactory::CreateCopper(); "
         "surface = VizEngine::Material(glm::vec4(preset->GetAlbedo(), 1.0f), preset->GetMetallic(), preset->GetRoughness());")),
    Shot("52b-panel", PANEL, START, on_entity("Flowers", "m_SelectedObject = entity;"),
         panels={"Settings": (10, 10, 380, 700)}, crop=(10, 72, 380, 384)),
    Shot("52b-pane-before", OLD, FLOOR),
    Shot("52b-pane-after", CH52B, FLOOR),
    Shot("52b-box-opaque", BOX, FRONT, on_entity("Leaf Box", SURFACE + "surface.Alpha = VizEngine::Material::AlphaMode::Opaque;")),
    Shot("52b-box-mask", BOX, FRONT),
]
