from .common import M_TURN, SANDBOX, Shot, State, View

CH32 = State("32", setup=M_TURN)
SCENE_32 = View((7.6, 4.4, -6.4), (1.0, 0.7, 0.8), 40.0)
COVERED_32 = View((-3.4, 5.0, 11.5), (0.3, 0.5, 0.6), 38.0)

# Temporary: after Pass 1, paint the whole window black, and then white where the stencil is 1.
# The scaled mesh is so large that the camera is inside it.
CH32_STENCIL = State("32", setup=M_TURN, changes=(
    (SANDBOX, "		// Pass 2: Render scaled-up outline where stencil != 1", """		glm::mat4 all = glm::scale(glm::translate(glm::mat4(1.0f), m_Camera.GetPosition()), glm::vec3(4.0f));
		m_OutlineShader->Bind();
		m_OutlineShader->SetMatrix4fv("u_View", m_Camera.GetViewMatrix());
		m_OutlineShader->SetMatrix4fv("u_Projection", m_Camera.GetProjectionMatrix());
		m_OutlineShader->SetMatrix4fv("u_Model", all);
		renderer.SetDepthFunc(GL_ALWAYS);
		renderer.SetStencilMask(0x00);
		for (int value = 0; value < 2; value++)
		{
			renderer.SetStencilFunc(value ? GL_EQUAL : GL_ALWAYS, 1, 0xFF);
			m_OutlineShader->SetVec4("u_OutlineColor", glm::vec4(glm::vec3(static_cast<float>(value)), 1.0f));
			renderer.Draw(m_CubeMesh->GetVertexArray(), m_CubeMesh->GetIndexBuffer(), *m_OutlineShader);
		}
		renderer.SetDepthFunc(GL_LESS);
		renderer.SetDepthMask(true);
		renderer.SetStencilMask(0xFF);
		renderer.DisableStencilTest();
		return;

		// Pass 2: Render scaled-up outline where stencil != 1"""),))

SHOTS = [
    Shot("32-outline", CH32, SCENE_32, "m_SelectedObject = 2;"),
    Shot("32-stencil", CH32_STENCIL, SCENE_32, "m_SelectedObject = 2;"),
    Shot("32-outline-covered", CH32, COVERED_32, "m_SelectedObject = 2;"),
]
