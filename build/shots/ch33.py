from .common import M_TURN, NO_OUTLINE, SANDBOX, Shot, State, View

TURN_33 = M_TURN.replace("m_Scene[i]", 'if (m_Scene[i].Name != "Glass Pane") m_Scene[i]', 1) + NO_OUTLINE
CH33 = State("33", setup=TURN_33)

# Temporary: draw the glass before everything else, and let it write depth
SCREEN_PASS = """		// Render scene to screen (same as framebuffer for demonstration)
		renderer.Clear(m_ClearColor);
"""
GLASS_FIRST = State("33", setup=TURN_33, changes=(
    (SANDBOX, SCREEN_PASS, SCREEN_PASS + "		RenderTransparentObjects();\n"),
    (SANDBOX, "renderer.SetDepthMask(false);  // Test depth, but do not write it", ""),
))
# Temporary: a second pane in front of the first one, and the wrong sort order
GLASS_TEXTURE = "		glass.TexturePtr = std::make_shared<VizEngine::Texture>(white, 1, 1, 4);\n"
RED_PANE = (SANDBOX, GLASS_TEXTURE, GLASS_TEXTURE + """
		// The name keeps this pane still too. Copy the texture first: Add() can move the first pane in memory
		auto whiteTexture = glass.TexturePtr;
		auto& redPane = m_Scene.Add(m_CubeMesh, "Glass Pane");
		redPane.ObjectTransform.Position = glm::vec3(1.5f, 3.0f, -4.0f);
		redPane.ObjectTransform.Scale = glm::vec3(4.0f, 4.0f, 0.1f);
		redPane.Color = glm::vec4(0.9f, 0.2f, 0.2f, 0.7f);
		redPane.TexturePtr = whiteTexture;
""")
TWO_PANES = State("33", setup=TURN_33, changes=(RED_PANE,))
NEAR_FIRST = State("33", setup=TURN_33, changes=(
    RED_PANE, (SANDBOX, "return distA > distB;", "return distA < distB;")))
PANES_33 = View((3.2, 5.0, -13.0), (0.4, 2.0, -1.0))
GLASS_33 = View((5.6, 4.4, -10.2), (-0.3, 1.7, 0.6))

SHOTS = [
    Shot("33-glass-first", GLASS_FIRST, GLASS_33),
    Shot("33-glass-last", CH33, GLASS_33),
    Shot("33-far-first", TWO_PANES, PANES_33),
    Shot("33-near-first", NEAR_FIRST, PANES_33),
]
