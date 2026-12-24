from .common import LIT_SHADER, M_TURN, SANDBOX, Shot, State, View

BIAS = "float bias = max(0.005 * (1.0 - dot(normal, lightDir)), 0.001);"
CH28 = State("28", setup=M_TURN)
CH29_STEP5 = State("29", until="## Step 6", setup=M_TURN)
CH29_NO_BIAS = State("29", until="## Step 6", setup=M_TURN,
                     changes=((LIT_SHADER, BIAS, "float bias = 0.0;"),))
CH29_STEP6 = State("29", until="## Step 7", setup=M_TURN)
CH29 = State("29", setup=M_TURN)
# Temporary: a larger preview
PREVIEW = "unsigned int shadowTexID = m_ShadowMapDepth->GetID();\n			float displaySize = "
CH29_LARGE = State("29", setup=M_TURN, changes=((SANDBOX, PREVIEW + "320.0f;", PREVIEW + "600.0f;"),))
SCENE_29 = View((-2.5, 6.2, -6.4), (0.0, -0.2, 1.1))
ACNE_29 = View((1.3, 2.6, -2.4), (0.4, 0.4, 2.6), 40.0)
EDGE_29 = View((0.0, 2.6, 0.2), (0.05, 0.62, 2.5), 16.0)
PANEL_29 = View((3.0, 6.0, -9.5), (4.6, 0.3, 1.0))  # leaves room for the panel on the left

SHOTS = [
    Shot("29-no-shadows", CH28, SCENE_29),
    Shot("29-shadows", CH29_STEP5, SCENE_29),
    Shot("29-acne", CH29_NO_BIAS, ACNE_29),
    Shot("29-acne-fixed", CH29_STEP6, ACNE_29),
    Shot("29-hard-edge", CH29_STEP6, EDGE_29),
    Shot("29-pcf", CH29, EDGE_29),
    Shot("29-shadow-map", CH29_LARGE, PANEL_29, "m_ShowShadowMap = true;",
         {"Shadow Map Debug": (12, 12, 616, 690)}),
]
