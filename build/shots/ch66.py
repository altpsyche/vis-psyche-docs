from .ch56b import SETTINGS
from .ch58 import CLOSED, scrolled
from .ch65 import STREET, once
from .common import NO_OUTLINE, SANDBOX, Shot, State, View

CHAPTER = State("66", setup=NO_OUTLINE + STREET)
INSPECTOR = State("66", setup=NO_OUTLINE + STREET, changes=scrolled("0.0"))
SYSTEMS = State("66", setup=NO_OUTLINE + STREET, changes=(CLOSED,
    (SANDBOX, 'section("Systems", &Sandbox::DrawSystems);', 'section("Systems", &Sandbox::DrawSystems, true);')))

# The street is there from the second frame on
BARRIER = "for (auto [entity, barrier] : m_Scene.GetRegistry().view<Barrier>().each()) "
OPEN = once(3, BARRIER + "barrier.IsOpen = true;")
OFF = once(3, BARRIER + "barrier.Enabled = false;")
SELECT = BARRIER + "m_SelectedObject = entity;"

ROAD = View((0.0, 1.7, -1.7), (0.0, 2.9, 4.0), 60.0)  # as high as the eyes of somebody on the road
POST = View((1.2, 1.7, 1.6), (2.5, 1.15, 4.0), 40.0)
BESIDE = View((2.4, 1.8, -0.6), (3.3, 1.3, 4.0), 55.0)  # with room for the panel

CLOSE = (40, 70, 840, 620)  # less of the walls and the road, so that the file is not too large

SHOTS = [
    Shot("66-closed", CHAPTER, ROAD, frame=120),
    Shot("66-open", CHAPTER, ROAD, setup=OPEN, frame=120),
    Shot("66-enabled", CHAPTER, POST, frame=30, crop=CLOSE),
    Shot("66-disabled", CHAPTER, POST, setup=OFF, frame=30, crop=CLOSE),
    Shot("66-inspector", INSPECTOR, BESIDE, setup=SELECT, frame=30, panels=SETTINGS),
    Shot("66-systems", SYSTEMS, None, panels=SETTINGS, crop=(8, 8, 380, 498), seconds=2.0),
]
