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
GLASS_33 = View((5.6, 4.4, -10.2), (-0.3, 1.7, 0.6))

SHOTS = [
    Shot("33-glass-first", GLASS_FIRST, GLASS_33),
    Shot("33-glass-last", CH33, GLASS_33),
]
