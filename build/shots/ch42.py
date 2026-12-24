from .common import NO_OUTLINE, SANDBOX, Shot, State, View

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


# Temporary: draw spheres with materials from the factory
DRAW_SCENE = """		SetupDefaultLitShader();
		RenderSceneObjects();
"""
FACTORY = """		// Temporary: draw spheres with materials from the factory
		auto gold = VizEngine::MaterialFactory::CreateGold();
		auto chrome = VizEngine::MaterialFactory::CreateChrome();
		auto plastic = VizEngine::MaterialFactory::CreatePlastic();
		auto unlit = VizEngine::MaterialFactory::CreateUnlit();

		// The PBR materials share the factory's shader. It needs the camera and the lights as well
		auto sceneShader = m_DefaultLitShader;
		m_DefaultLitShader = gold->GetShader();
		SetupDefaultLitShader();

		float x = -3.6f;
		for (auto& material : { gold, chrome, plastic })
		{
			material->SetIrradianceMap(m_IrradianceMap);
			material->SetPrefilteredMap(m_PrefilteredMap);
			material->SetBRDFLUT(m_BRDFLut);
			material->SetShadowMap(m_ShadowMapDepth);
			material->SetUseIBL(true);
			material->Bind();

			glm::mat4 model = glm::translate(glm::mat4(1.0f), glm::vec3(x, 4.5f, 0.0f));
			m_DefaultLitShader->SetMatrix4fv("u_Model", model);
			m_DefaultLitShader->SetMatrix3fv("u_NormalMatrix", glm::mat3(1.0f));
			renderer.Draw(m_SphereMesh->GetVertexArray(), m_SphereMesh->GetIndexBuffer(), *m_DefaultLitShader);
			x += 2.4f;
		}
		m_DefaultLitShader = sceneShader;

		// The unlit material needs one matrix and no lights
		glm::mat4 model = glm::translate(glm::mat4(1.0f), glm::vec3(x, 4.5f, 0.0f));
		unlit->SetColor(glm::vec4(0.8f, 0.2f, 0.2f, 1.0f));
		unlit->SetMVP(m_Camera.GetProjectionMatrix() * m_Camera.GetViewMatrix() * model);
		unlit->Bind();
		renderer.Draw(m_SphereMesh->GetVertexArray(), m_SphereMesh->GetIndexBuffer(), *unlit->GetShader());
"""
CH42 = State("42", setup=POSE + NO_OUTLINE, changes=(
    (SANDBOX, DRAW_SCENE, DRAW_SCENE + FACTORY),
))

SHOTS = [
    Shot("42-factory", CH42, View((0.0, 5.0, 11.0), (0.0, 3.4, 0.0))),
]
