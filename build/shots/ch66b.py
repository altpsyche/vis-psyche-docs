from .ch56b import SETTINGS
from .ch58 import scrolled
from .ch65 import STREET, once
from .common import NO_OUTLINE, Shot, State, View

CHAPTER = State("66b", setup=NO_OUTLINE + STREET)
INSPECTOR = State("66b", setup=NO_OUTLINE + STREET, changes=scrolled("0.0"))


def by_name(name, code):
    return (f'for (auto [entity, name] : m_Scene.GetRegistry().view<VizEngine::Name>().each()) '
            f'if (name.Value == "{name}") {{ {code} }}\n')


def use(name):
    """The switch sends its message once. Nobody presses a key."""
    return once(20, by_name(name, "auto& used = m_Scene.GetRegistry().get<Switch>(entity); "
                                  "VizEngine::Messages::Send(m_Scene, used.Target, used.Message, entity);"))


SELECT = by_name("Barrier Switch", "m_SelectedObject = entity;")
UNKNOWN = by_name("Barrier Switch", 'm_Scene.GetRegistry().get<Switch>(entity).Message.Value = "Kick";')

GATE = View((1.3, 1.7, -0.7), (0.9, 2.2, 4.0), 60.0)   # in the range of its switch
LAMP = View((-0.9, 1.7, 6.7), (-2.6, 2.1, 10.5), 60.0)  # in the range of the other one
BESIDE = View((2.1, 1.7, -0.6), (3.0, 1.2, 4.0), 55.0)  # with room for the panel

GATE_CROP = (0, 0, 960, 680)  # less of the cobblestones

SHOTS = [
    Shot("66b-closed", CHAPTER, GATE, frame=150, crop=GATE_CROP),
    Shot("66b-open", CHAPTER, GATE, setup=use("Barrier Switch"), frame=150, crop=GATE_CROP),
    Shot("66b-lamp-on", CHAPTER, LAMP, frame=150),
    Shot("66b-lamp-off", CHAPTER, LAMP, setup=use("Lamp Switch"), frame=150),
    Shot("66b-switch", INSPECTOR, BESIDE, setup=SELECT, frame=30, panels=SETTINGS),
    Shot("66b-unknown", INSPECTOR, BESIDE, setup=SELECT + UNKNOWN, frame=30, panels=SETTINGS, crop=(8, 8, 380, 510)),
]
