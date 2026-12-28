from .common import Shot, State, View

SIZE = (1280, 720)

DOCKED = State("67b", until="## Step 7", program="Editor", size=SIZE)
FLOATING = State("67b", until="## Step 6", program="Editor", size=SIZE)
STREET = State("67b", program="Editor", size=SIZE, changes=(
    ("Sandbox/Sandbox.vizproject", "assets/scenes/sandbox.scene", "assets/scenes/street.scene"),))
# The driver writes warnings of its own in a debug build
RELEASE = State("67b", program="Editor", size=SIZE, build_type="Release")
GAME = State("67b", program="Editor", project="DuckDuckRun", size=SIZE)

WARNINGS = "m_Console.m_Level = 2;"

SHOTS = [
    Shot("67b-editor", STREET, View((3.2, 3.4, -13.0), (-0.6, 1.6, 2.0), 50.0), frame=30),
    Shot("67b-floating", FLOATING, None, panels={"Viewport": (90, 60, 640, 400), "Console": (420, 330, 640, 260)}, frame=30),
    Shot("67b-docked", DOCKED, None, frame=30),
    Shot("67b-console", RELEASE, None, WARNINGS, frame=30, crop=(0, 536, 760, 184)),
    Shot("67b-game", GAME, View((17.0, 11.0, -19.0), (0.0, 3.0, -3.0), 50.0), frame=30),
]
