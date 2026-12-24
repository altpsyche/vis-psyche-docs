from .ch42 import POSE, select
from .common import GUI, NO_OUTLINE, SANDBOX, Shot, State, View

CH42C = State("42c", setup=POSE + NO_OUTLINE)
OLD = State("42b", setup=POSE + NO_OUTLINE)
# The material may be below the list and the transform
PANEL = State("42c", setup=POSE + NO_OUTLINE, changes=(
    (GUI, "return ImGui::Checkbox(label, value);",
     'if (std::string(label) == "Active") ImGui::SetScrollHereY(0.07f);\n'
     "\t\treturn ImGui::Checkbox(label, value);"),))

# The temporary code from the section "An experiment"
BOX = State("42c", setup=POSE + NO_OUTLINE, changes=(
    (SANDBOX, """		ApplyMaterial(vase, model->GetMaterialForMesh(1));
""", """		ApplyMaterial(vase, model->GetMaterialForMesh(1));

		auto& box = m_Scene.Add(m_CubeMesh, "Leaf Box");
		box.ObjectTransform.Position = glm::vec3(0.0f, 0.5f, -7.0f);
		box.ObjectTransform.Scale = glm::vec3(2.0f);
		ApplyMaterial(box, model->GetMaterialForMesh(0));
"""),))

START = View((0.0, 6.0, -15.0), (0.0, 0.0, 0.0))
VASE = View((3.0, 1.9, -11.6), (3.5, 0.35, -5.5), 40.0)
BELOW = View((3.4, 0.5, -7.8), (4.2, 1.6, -5.4), 40.0)
FLOOR = View((0.0, 5.0, -8.0), (0.0, -1.0, 0.5), 45.0)
FRONT = View((-0.6, 2.2, -13.0), (0.0, 0.3, -7.0), 40.0)

CHOOSE = "for (size_t i = 0; i < m_Scene.Size(); i++) if (m_Scene[i].Name == \"Flowers\") m_SelectedObject = static_cast<int>(i); "

SHOTS = [
    Shot("42c-vase", CH42C, VASE),
    Shot("42c-backs-off", CH42C, BELOW, select("Flowers", "obj.DoubleSided = false;")),
    Shot("42c-backs-on", CH42C, BELOW),
    Shot("42c-outline", CH42C, VASE, CHOOSE + "m_EnableOutlines = true;"),
    Shot("42c-panel", PANEL, START, CHOOSE, panels={"Scene Objects": (10, 10, 380, 700)}, crop=(10, 10, 380, 582)),
    Shot("42c-pane-before", OLD, FLOOR),
    Shot("42c-pane-after", CH42C, FLOOR),
    Shot("42c-box-opaque", BOX, FRONT, select("Leaf Box", "obj.Alpha = VizEngine::Material::AlphaMode::Opaque;")),
    Shot("42c-box-mask", BOX, FRONT),
]
