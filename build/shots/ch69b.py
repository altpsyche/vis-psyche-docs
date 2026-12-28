from .ch67e import SIZE
from .ch67f import START
from .ch69 import CODE, QUIT
from .common import EDITOR, Shot, State

FINAL = State("69b", program="Editor", size=SIZE, build_type="Release", setup=START, changes=(QUIT,
    (EDITOR, "#include <imgui.h>\n", "#include <VizEngine/Core/SceneFile.h>\n#include <imgui.h>\n")))

# The lamp comes from the street as text, as if it had been in the clipboard while the user opened the other scene
PASTE = """static std::string text;
auto& runtime = Engine::Get().GetSceneRuntime();
if (frame == 8) runtime.SwitchScene("assets/scenes/street.scene");
if (frame == 20)
{
	text = VizEngine::WriteBranches(scene, { find("Left Lamp 1") });
	runtime.SwitchScene("assets/scenes/sandbox.scene");
}
if (frame == 40) m_Entities.Show(PasteEntities(scene, text, entt::null, entt::null, true, m_Entities.Options));
"""

TREE = (0, 20, 420, 518)

SHOTS = [
    Shot("69b-menu", FINAL, None, CODE + """if (frame == 8) select(find("Duck"));
if (frame > 10 && frame < 25) mouse.AddMousePosEvent(100.0f, 152.0f);
if (frame == 15) mouse.AddMouseButtonEvent(1, true);
if (frame == 17) mouse.AddMouseButtonEvent(1, false);
if (frame > 25) mouse.AddMousePosEvent(140.0f, 164.0f);""", frame=90, seconds=2.0),
    Shot("69b-created", FINAL, None, CODE + "if (frame == 8) m_Entities.Create(NewEntity::Cube);", frame=60),
    Shot("69b-rename", FINAL, None, CODE + """if (frame == 8) select(find("Duck"));
if (frame == 10 || frame == 12) m_Entities.Show(DuplicateEntities(scene, m_Selection.GetOutermost(scene), m_Entities.Options));
if (frame == 20) m_Hierarchy.StartRenaming(scene, m_Selection.GetMain());
if (frame == 30) mouse.AddInputCharactersUTF8("Bath Duck");""", frame=60, crop=TREE),
    Shot("69b-paste", FINAL, None, CODE + PASTE, frame=100, crop=(0, 20, 1280, 518)),
    Shot("69b-delete", FINAL, None, CODE + """if (frame == 8) { select(find("Camera")); select(find("Brick House")); }
if (frame == 20) m_Entities.Delete(false);""", frame=60, seconds=3.0),
]
