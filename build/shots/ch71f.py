from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .ch70c import INCLUDE
from .ch70d import LEVEL_3, ROOM
from .common import Shot, State


def game(chapter, *changes):
    return State(chapter, program="Editor", project="DuckDuckRun", size=SIZE, build_type="Release", setup=START,
                 changes=(QUIT, INCLUDE, LEVEL_3, *changes))


# The tool closes the window in the middle of the game
LEAVE = ("Editor/src/EditorApp.cpp", "if (!m_Play.IsActive()) return m_SceneFiles.CanQuit();", "return true;")
BEFORE, GAME = game("71e"), game("71f", LEAVE)
SOURCE = "../DuckDuckRun/src/DuckDuckRun.cpp"
FAULTY = game("71f", LEAVE, (SOURCE, "#include <random>\n", "#include <random>\n#include <stdexcept>\n"),
              (SOURCE, "\t\tGet<PointLight>().Diffuse = m_Diffuse * (1.0f + Strength * wave);",
               '\t\tGet<PointLight>().Diffuse = m_Diffuse * (1.0f + Strength * wave);\n\t\tif (m_Time > 1.0f) throw std::runtime_error("the lamp is broken");'))

BASE = CODE + """m_Inspector.Options.Closed = "";
m_Viewport.Options.ShowShapes = false;
"""
# The options stay in the user folder, so every picture sets them
PLAY = BASE + """m_Play.Options = {};
m_Play.Speed = 1.0f;
if (frame == 20) Play();
"""
CAR = """if (frame == 200)
{
	m_Play.Hold(true);
	select(find("Car"));
}
"""
LOOK = """if (frame == 60) select(find("Look"));
if (frame == 80)
{
	scene.GetRegistry().get<VizEngine::PostProcessing>(find("Look")).Exposure = 2.5f;
	m_Play.Keep({ find("Look") });
}
"""
WHOLE = (0, 0, 1280, 538)
ALL = (0, 0, *SIZE)

SHOTS = [
    Shot("71f-before", BEFORE, ROOM, BASE, frame=60, crop=WHOLE),
    Shot("71f-play", GAME, ROOM, PLAY, frame=200, crop=WHOLE),
    Shot("71f-held", GAME, ROOM, PLAY + CAR, frame=230, crop=WHOLE),
    Shot("71f-stop", GAME, ROOM, PLAY + "if (frame == 200) m_Play.Stop();\n", frame=240, crop=ALL),
    Shot("71f-keep", GAME, ROOM, PLAY + LOOK + "if (frame == 200) m_Play.Stop();\n", frame=240, crop=ALL),
    Shot("71f-fault", FAULTY, ROOM, PLAY, frame=240, seconds=6.0, crop=ALL),
    Shot("71f-options", GAME, ROOM, BASE + 'm_Play.Options = {};\nm_ShowPreferences = true; m_Preferences.m_Page = "Play Mode";', frame=60, crop=ALL),
]
