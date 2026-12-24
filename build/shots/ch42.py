from .common import NO_OUTLINE, SANDBOX, Shot, State, View

# Fixes the rotation of the objects. The bottle (Chapter 42b) turns its logo and display to the camera
POSE = """
for (auto& obj : m_Scene)
{
    if (obj.Name == "Ground" || obj.Name == "Glass Pane") continue;
    if (obj.Name == "Flowers" || obj.Name == "Vase") continue;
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


def preset(name):
    """C++ that does what the preset list does with an object. Leaves `obj` to `select()`."""
    return f"""
    auto preset = VizEngine::MaterialFactory::Create{name}();
    obj.Color = glm::vec4(preset->GetAlbedo(), 1.0f);
    obj.Metallic = preset->GetMetallic();
    obj.Roughness = preset->GetRoughness();
    obj.TexturePtr = nullptr;
    obj.NormalTexturePtr = nullptr;"""


# Temporary: a sphere with an unlit material
DRAW_SCENE = """		SetupDefaultLitShader();
		RenderSceneObjects();
"""
UNLIT = """		// Temporary: a sphere with an unlit material. It needs one matrix and no lights
		auto unlit = VizEngine::MaterialFactory::CreateUnlit();
		glm::mat4 model = glm::translate(glm::mat4(1.0f), glm::vec3(0.9f, 0.0f, -4.0f));
		unlit->SetColor(glm::vec4(0.8f, 0.2f, 0.2f, 1.0f));
		unlit->SetMVP(m_Camera.GetProjectionMatrix() * m_Camera.GetViewMatrix() * model);
		unlit->Bind();
		renderer.Draw(m_SphereMesh->GetVertexArray(), m_SphereMesh->GetIndexBuffer(), *unlit->GetShader());
"""
CH42 = State("42", setup=POSE + NO_OUTLINE)
CH42_UNLIT = State("42", setup=POSE + NO_OUTLINE, changes=(
    (SANDBOX, DRAW_SCENE, DRAW_SCENE + UNLIT),
))

# From this side the sphere reflects the warm light at the horizon. The copper looks gray under the violet sky
COPPER_42 = View((1.3, 0.9, -0.6), (-1.5, 0.0, -4.0), 45.0)

SHOTS = [
    Shot("42-copper", CH42, COPPER_42, select("Sphere", preset("Copper"))),
    Shot("42-unlit", CH42_UNLIT, View((-0.3, 1.2, -9.5), (-0.3, 0.0, -4.0), 40.0), select("Sphere", preset("Plastic"))),
]
