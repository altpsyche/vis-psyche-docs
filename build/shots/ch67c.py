from .common import Shot, State, View

SIZE = (1280, 720)

# The driver writes warnings of its own in a debug build
FINAL = State("67c", program="Editor", size=SIZE, build_type="Release")

DUCK = View((-1.5, 2.4, -8.0), (-5.0, 1.4, 0.0), 45.0)
WINDOW = {"Preferences": (290, 90, 700, 400)}


def page(name, search=""):
    """The window, with one page or a search."""
    code = f'm_ShowPreferences = true; m_Preferences.m_Page = "{name}";'
    if search:
        code += (f' ImFormatString(m_Preferences.m_Search.InputBuf, IM_ARRAYSIZE(m_Preferences.m_Search.InputBuf), "{search}");'
                 ' m_Preferences.m_Search.Build();')
    return code


# Only the overlay, without lines over the objects
OVERLAY = "m_Viewport.Options.ShowOverlay = true; m_Viewport.Options.ShowShapes = false;"
CORNER = (0, 40, 640, 400)
LINES = (0, 536, 640, 184)
# The viewport gets another size in the first frames, as while you pull at its edge
PULL = "static int pulled = 0; if (pulled < 24) m_Viewport.Options.Resolution = 90 + pulled++ % 2;"

SHOTS = [
    Shot("67c-preferences", FINAL, None, page("Camera") + " m_Viewport.m_Camera.Options.Speed = 12.0f;"
         " m_Viewport.m_Camera.Options.InvertMouse = true;", panels=WINDOW, frame=30),
    Shot("67c-search", FINAL, None, page("Camera", "time"), panels=WINDOW, frame=30, crop=(290, 90, 700, 400)),
    Shot("67c-keys", FINAL, None, page("Keys") + ' m_Commands[0].Keys = m_Commands[1].Keys = "F5";',
         panels=WINDOW, frame=30, crop=(290, 90, 700, 400)),
    Shot("67c-resolution-100", FINAL, DUCK, OVERLAY, frame=30, seconds=2.0, crop=CORNER),
    Shot("67c-resolution-50", FINAL, DUCK, OVERLAY + " m_Viewport.Options.Resolution = 50;", frame=30, seconds=2.0, crop=CORNER),
    Shot("67c-console-all", FINAL, None, PULL, frame=30, crop=LINES),
    Shot("67c-console-merged", FINAL, None, PULL + " m_Console.Options.Merge = true;", frame=30, crop=LINES),
]
