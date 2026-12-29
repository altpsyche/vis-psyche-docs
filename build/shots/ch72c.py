from .ch71d import DUCK
from .ch72 import WHOLE, folder, street
from .ch72b import PICTURES as BEFORE, QUIET, TALL, WITH_LINKS
from .common import Shot

PICTURES = street("72c", *WITH_LINKS, QUIET)
RESET = "if (frame == 3) m_Assets.Pictures.Options = {};\n"


def view(name, search=""):
    return (folder(name, search) + RESET).replace("Size.y = 250.0f", "Size.y = 430.0f")


def rest(x, y):
    return f"if (frame > 100) mouse.AddMousePosEvent({x}.0f, {y}.0f);\n"


SHOTS = [
    Shot("72c-before", BEFORE, DUCK, view("", "diff"), frame=90, seconds=3.0, crop=TALL),
    Shot("72c-textures", PICTURES, DUCK, view("", "diff"), frame=150, seconds=4.0, crop=TALL),
    Shot("72c-skies", PICTURES, DUCK, view("", ".hdr") + "m_Assets.Options.TileSize = 10.0f;\n", frame=150, seconds=4.0, crop=TALL),
    Shot("72c-scenes", PICTURES, DUCK, view("scenes") + "m_Assets.Options.TileSize = 10.0f;\nif (frame == 60) m_SceneFiles.Save();\n", frame=150, seconds=4.0, crop=TALL),
    Shot("72c-large", PICTURES, DUCK, view("prefabs") + rest(480, 380), frame=260, seconds=7.0, crop=WHOLE),
    Shot("72c-options", PICTURES, DUCK, view("materials") + rest(699, 329) + "ImGuiWindow* top = ImGui::FindWindowByName(m_Assets.Name);\nif (frame == 120 && top) { ImGui::PushOverrideID(top->ID); ImGui::OpenPopup(\"Options\"); ImGui::PopID(); }\n", frame=160, seconds=4.0, crop=WHOLE),
]
