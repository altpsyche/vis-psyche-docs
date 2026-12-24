from .common import GUI, SANDBOX, Shot, State, View

# Without the objects, so that nothing shines through the panel
EMPTY = "for (auto& obj : m_Scene) obj.Active = false;"
CUBEMAP = "VizEngine/src/VizEngine/OpenGL/CubemapUtils.cpp"
PANEL = 'uiManager.StartWindow("Skybox");'
MEMBER = "std::shared_ptr<VizEngine::Texture> m_SkyboxCubemap;"

# Temporary: keep the loaded HDRI, and show it in a panel
CH30_HDRI = State("30", setup=EMPTY, changes=(
    (SANDBOX, "environmentHDRI.reset();", "m_CaptureHDRI = environmentHDRI;"),
    (SANDBOX, MEMBER, MEMBER + "\n	std::shared_ptr<VizEngine::Texture> m_CaptureHDRI;"),
    (SANDBOX, PANEL, """uiManager.StartWindow("HDRI");
		uiManager.Image(reinterpret_cast<void*>(static_cast<uintptr_t>(m_CaptureHDRI->GetID())), 912.0f, 456.0f);
		uiManager.EndWindow();
		""" + PANEL),
))

# Temporary: copy each face to a 2D texture, and show them in a panel. The first row of a
# face is its top, so the preview must not flip them. Texture 6 stays transparent.
CH30_FACES = State("30", setup=EMPTY, changes=(
    (CUBEMAP, "	std::shared_ptr<Texture> CubemapUtils::EquirectangularToCubemap(",
     """	VizEngine_API unsigned int g_CaptureFaces[7] = {};

	std::shared_ptr<Texture> CubemapUtils::EquirectangularToCubemap("""),
    (CUBEMAP, 'VP_CORE_INFO("Cubemap conversion complete', """glGenTextures(7, g_CaptureFaces);
		for (int i = 0; i < 7; i++)
		{
			const float clear[4] = {};
			glBindTexture(GL_TEXTURE_2D, g_CaptureFaces[i]);
			glTexStorage2D(GL_TEXTURE_2D, 1, i < 6 ? GL_RGB16F : GL_RGBA8, resolution, resolution);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
			if (i < 6)
				glCopyImageSubData(cubemap->GetID(), GL_TEXTURE_CUBE_MAP, 0, 0, 0, i,
					g_CaptureFaces[i], GL_TEXTURE_2D, 0, 0, 0, 0, resolution, resolution, 1);
			else
				glClearTexImage(g_CaptureFaces[i], 0, GL_RGBA, GL_FLOAT, clear);
		}
		glBindTexture(GL_TEXTURE_2D, 0);
		VP_CORE_INFO("Cubemap conversion complete"""),
    (GUI, "ImVec2(width, height), ImVec2(0, 1), ImVec2(1, 0)", "ImVec2(width, height)"),
    (SANDBOX, "class Sandbox : public",
     "namespace VizEngine { VizEngine_API extern unsigned int g_CaptureFaces[7]; }\n\nclass Sandbox : public"),
    (SANDBOX, PANEL, """uiManager.StartWindow("Cubemap faces");
		const int cross[12] = { 6, 2, 6, 6,  1, 4, 0, 5,  6, 3, 6, 6 };  // As in the drawing of the chapter
		for (int i = 0; i < 12; i++)
		{
			if (i % 4) uiManager.SameLine();
			uiManager.Image(reinterpret_cast<void*>(static_cast<uintptr_t>(VizEngine::g_CaptureFaces[cross[i]])), 214.0f, 214.0f);
		}
		uiManager.EndWindow();
		""" + PANEL),
))
SCENE_30 = View((-2.0, 7.4, -9.2), (0.0, 1.6, 1.1))

SHOTS = [
    Shot("30-hdri", CH30_HDRI, SCENE_30, "", {"HDRI": (16, 113, 928, 494)}),
    Shot("30-cubemap-faces", CH30_FACES, SCENE_30, "", {"Cubemap faces": (32, 14, 896, 692)}),
]
