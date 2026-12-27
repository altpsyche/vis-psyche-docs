from .ch56b import SETTINGS
from .ch63 import OPEN
from .common import NO_OUTLINE, Shot, State, View

SETUP = NO_OUTLINE
CHAPTER = State("63b", setup=SETUP)
PANEL = State("63b", setup=SETUP, changes=OPEN)

# 1.5 seconds after the balls have been dropped: 90 frames at 60 per second, 18 at 12
DROP = "static bool dropped = false; if (!dropped) { DropBalls(); dropped = true; }"
BALLS = View((3.0, 1.2, -6.7), (0.5, 0.45, -3.0), 45.0)  # past the bottle

# One mark per frame at the place where the picture shows the green ball, each a little to the right of the last one
MARKS = DROP + """
VizEngine::Engine::Get().GetClock().SetScale(0.1f);
m_SmoothMotion = @SMOOTH@;
m_Scene.SetEnabled(m_FrameBall, false);
static std::vector<glm::vec3> marks;
static int number = 0;
if (++number > 270)
    marks.push_back(m_Scene.GetRegistry().get<VizEngine::WorldTransform>(m_StepBall).GetPosition() + glm::vec3(0.8f - 0.02f * marks.size(), 0.0f, -0.6f));
for (const glm::vec3& mark : marks)
    VizEngine::DebugDraw::Line(mark - glm::vec3(0.0f, 0.03f, 0.0f), mark + glm::vec3(0.0f, 0.03f, 0.0f), glm::vec4(1.0f, 1.0f, 0.0f, 1.0f));
"""
NEAR = View((0.0, 1.55, -7.0), (0.0, 1.45, -3.0), 30.0)

SHOTS = [
    Shot("63b-balls-fast", CHAPTER, BALLS, setup=DROP, frame=91),
    Shot("63b-balls-slow", CHAPTER, BALLS, setup=DROP, frame=19, step=1.0 / 12.0),
    Shot("63b-stutter", CHAPTER, NEAR, setup=MARKS.replace("@SMOOTH@", "false"), frame=350),
    Shot("63b-smooth", CHAPTER, NEAR, setup=MARKS.replace("@SMOOTH@", "true"), frame=350),
    Shot("63b-panel", PANEL, BALLS, panels=SETTINGS, crop=(8, 8, 380, 420)),
]
