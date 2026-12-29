"""What every file in this folder uses: the State, View and Shot types, and file paths."""
from dataclasses import dataclass, field

WIDTH, HEIGHT = 960, 720   # every picture of the window has this size
FRAME = 5                  # the frame that is saved: ImGui needs a few to place its windows
MAX_KB = 900               # warn above this size

MAIN = "src/main.cpp"                                     # the whole program in Chapter 2
APPLICATION = "VizEngine/src/VizEngine/Application.cpp"  # draws the scene before Chapter 23
START = "Editor/src/StartScreen.cpp"                      # the list of projects, since Chapter 72i
SANDBOX = "Sandbox/src/SandboxApp.cpp"                   # draws the scene from Chapter 23 on
WINDOW = "VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp"
WINDOW_HEADER = "VizEngine/src/VizEngine/OpenGL/GLFWManager.h"
GUI = "VizEngine/src/VizEngine/GUI/UIManager.cpp"
ENGINE = "VizEngine/src/VizEngine/Engine.cpp"
EDITOR = "Editor/src/EditorApp.cpp"                      # since Chapter 67b
PLAYER = "Player/src/Player.cpp"                         # starts a game that is a library (Chapter 66d)
LIT_SHADER = "VizEngine/src/resources/shaders/defaultlit.shader"


@dataclass(frozen=True)
class State:
    """The reader's code that a picture is taken from."""
    chapter: str
    until: str = ""     # stop before this heading of the chapter, such as "## Step 7"
    changes: tuple = ()  # temporary changes: (path, old text, new text)
    setup: str = ""     # C++ that runs before every frame, for all pictures of this state
    build_type: str = "Debug"
    size: tuple = (WIDTH, HEIGHT)  # of the window, only with a project. Set it in `changes` too
    project: str = ""   # take the pictures from this project beside the repository, such as "MyGame"
    program: str = ""   # "Projects": the list of projects, since Chapter 72i. `setup` runs in StartScreen::OnImGuiRender()
    # "Editor": the editor, since Chapter 67b. With a project, it opens that one. All its panels
    # are visible, the View is the camera of its viewport, and `setup` runs in EditorApp::OnUpdate()


@dataclass(frozen=True)
class View:
    position: tuple
    target: tuple       # the point in the middle of the picture
    fov: float = 45.0   # degrees


@dataclass(frozen=True)
class Shot:
    name: str           # NN-short-name, also the file name
    state: State
    view: View | None   # None where the reader has no camera
    setup: str = ""     # C++ that runs before every frame, after the setup of the state
    panels: dict = field(default_factory=dict)  # ImGui windows to show: name: (x, y, width, height), or None for the default place
    texture: str = ""   # C++ expression with a texture ID: save that texture, up to the picture size, not the window
    seconds: float = 0.0  # run at least this long, with the real time step: the GPU times (Chapter 50) are averages
    frame: int = FRAME  # save this frame. With `step`, it says how much time has passed
    step: float = 1.0 / 60.0  # length of a frame in seconds
    rebuild: tuple = ()  # (path in the project, old text, new text): change it and build while the program of the
    # picture before this one still runs. `frame` counts from the last time that a scene was loaded (Chapter 66e)
    keys: str = ""      # keys that are pressed, such as "90:W 120:Space": at frame 90, for four frames each
    opens: tuple = ()   # projects, since Chapter 72i. The editor opens all of them before the picture, and the last one for it.
    # Folders of the reader such as "Sandbox", or "First Game: Gems": a new project from a template
    crop: tuple = ()    # keep only this part of the window: (x, y, width, height)


# A fixed rotation for the objects, so that pictures line up. Before Chapter 23, and after it
TURN = "for (size_t i = 1; i < scene.Size(); i++) scene[i].ObjectTransform.Rotation.y = -0.5f;"
M_TURN = "for (size_t i = 1; i < m_Scene.Size(); i++) m_Scene[i].ObjectTransform.Rotation.y = -0.5f;"
# The outline of the selected ground (Chapter 32) would cross the picture
NO_OUTLINE = " m_EnableOutlines = false;"
