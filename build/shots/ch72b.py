from .ch70c import LINKS
from .ch71d import DUCK
from .ch72 import STREET as ASSETS, WHOLE, folder, street
from .common import Shot

BEFORE = ASSETS
WITH_LINKS = (("Editor/src/Core/AssetList.cpp", *LINKS[1:]),
              ("Editor/src/EditorApp.cpp", "#include <imgui.h>\n", "#include <imgui.h>\n#include <imgui_internal.h>\n"))
# The mouse and the keys of the hidden window would make the editor wait for a pause that never comes
QUIET = ("Editor/src/EditorApp.cpp", "m_Assets.Pictures.Update(ImGui::GetTime(), hasInput || m_Viewport.IsMoving()", "m_Assets.Pictures.Update(ImGui::GetTime(), false")
PICTURES = street("72b", *WITH_LINKS, QUIET)
STUDIO = "Editor/src/Core/Studio.cpp"
DARK = street("72b", *WITH_LINKS, QUIET, (STUDIO, "environment.IBLIntensity = 2.0f;", "environment.IBLIntensity = 0.0f;"))
# As if the stage were not there, only in the middle. The shadow map then sees the real size
UNSCALED = street("72b", *WITH_LINKS, QUIET, (STUDIO, "const float scale = s_Radius / radius;", "const float scale = 1.0f;"),
                  (STUDIO, "0.5f, 10.0f * s_Radius)", "0.01f, 100.0f * s_Radius)"))

RESET = """if (frame == 3) m_Assets.Pictures.Options = {};
if (frame == 3) m_Assets.Pictures.Angles.Reset("assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb");
"""
BIG = "m_Assets.Options.TileSize = 14.0f;\n"
TURN = """if (frame == 60) m_Assets.Pictures.StartTurning("assets/gltf-samples/Models/Duck/glTF-Binary/Duck.glb", 0.0);
if (frame == 61) m_Assets.Pictures.Turn(-120.0f, 10.0f);
"""


def view(name, search=""):
    return (folder(name, search) + RESET).replace("Size.y = 250.0f", "Size.y = 430.0f")


TALL = (0, 288, 716, 432)
TILE = (210, 345, 206, 206)

SHOTS = [
    Shot("72b-before", BEFORE, DUCK, folder("materials").replace("Size.y = 250.0f", "Size.y = 430.0f"), frame=90, seconds=3.0, crop=TALL),
    Shot("72b-materials", PICTURES, DUCK, view("materials"), frame=200, seconds=5.0, crop=TALL),
    Shot("72b-models", PICTURES, DUCK, view("", ".gl"), frame=300, seconds=9.0, crop=WHOLE),
    Shot("72b-options", PICTURES, DUCK, view("materials") + 'm_ShowPreferences = true; m_Preferences.m_Page = "Previews";', frame=200, seconds=5.0, crop=WHOLE),
    Shot("72b-sky-off", DARK, DUCK, view("materials", "gold.material") + BIG, frame=120, seconds=3.0, crop=TILE),
    Shot("72b-sky-on", PICTURES, DUCK, view("materials", "gold.material") + BIG, frame=120, seconds=3.0, crop=TILE),
    Shot("72b-size-off", UNSCALED, DUCK, view("", "GlassVaseFlowers.glb") + BIG, frame=120, seconds=3.0, crop=TILE),
    Shot("72b-size-on", PICTURES, DUCK, view("", "GlassVaseFlowers.glb") + BIG, frame=120, seconds=3.0, crop=TILE),
    Shot("72b-turn-before", PICTURES, DUCK, view("", "Duck.glb") + BIG, frame=120, seconds=3.0, crop=TILE),
    Shot("72b-turn-after", PICTURES, DUCK, view("", "Duck.glb") + BIG + TURN, frame=120, seconds=3.0, crop=TILE),
]
