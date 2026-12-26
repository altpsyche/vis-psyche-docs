from .ch50 import START
from .ch52 import POSE, on_entity
from .ch56b import CLOSED, SETTINGS
from .common import GUI, NO_OUTLINE, SANDBOX, Shot, State, View

OPEN = (CLOSED, (SANDBOX, 'section("Scene Objects", &Sandbox::DrawSceneObjects);',
                 'section("Scene Objects", &Sandbox::DrawSceneObjects, true);'))


def scrolled(where):
    """The selected entity is below the list, so the reader has to scroll. 0 puts its name at the top, 1 at the bottom."""
    return OPEN + ((GUI, "ImGui::TextV(fmt, args);",
                    f'if (std::string(fmt) == "Selected: %s") ImGui::SetScrollHereY({where}f);\n\t\tImGui::TextV(fmt, args);'),)


# A click on "Add Component"
CLICKED = OPEN + (
    (GUI, '#include "imgui.h"\n', '#include "imgui.h"\n#include "imgui_internal.h"\n'),
    (GUI, "return ImGui::Combo(", """if (std::string(label) == "Add Component")
		{
			ImGui::SetScrollHereY(0.6f);
			const ImGuiID popup = ImHashStr("##ComboPopup", 0, ImGui::GetID(label));
			if (!ImGui::IsPopupOpen(popup, ImGuiPopupFlags_None)) ImGui::OpenPopupEx(popup);
		}
		return ImGui::Combo("""))

SETUP = POSE + NO_OUTLINE
CH58 = State("58", setup=SETUP, changes=scrolled("0.0"))
LIST = State("58", setup=SETUP, changes=scrolled("0.7"))
ADD = State("58", setup=SETUP, changes=CLICKED)
BEFORE = State("57", setup=SETUP, changes=scrolled("0.0"))

SELECT = "m_SelectedObject = entity;"
PANEL = (8, 8, 380, 440)

VASES = View((3.0, 2.6, -14.5), (7.1, 0.0, -5.0), 45.0)     # with room for the panel
LAMP = View((-0.4, 2.2, -12.5), (1.0, 0.0, -5.0), 45.0)

SHOTS = [
    Shot("58-before", BEFORE, START, on_entity("Camera", SELECT), panels=SETTINGS, crop=PANEL),
    Shot("58-after", CH58, START, on_entity("Camera", SELECT), panels=SETTINGS, crop=PANEL),
    Shot("58-vase", LIST, VASES, on_entity("Flower Vase", SELECT), panels=SETTINGS),
    Shot("58-duplicate", LIST, VASES, on_entity("Flower Vase", SELECT + " DuplicateSelected();"), panels=SETTINGS),
    Shot("58-add", ADD, START, on_entity("Lamp", SELECT), panels=SETTINGS | {"##Combo_00": None}, crop=(8, 8, 380, 700)),
    Shot("58-blink-on", CH58, LAMP, on_entity("Lamp", SELECT + " registry.emplace<Blink>(entity);"), panels=SETTINGS),
    Shot("58-blink-off", CH58, LAMP, on_entity("Lamp", SELECT + " registry.emplace<Blink>(entity); m_Scene.SetEnabled(entity, false);"),
         panels=SETTINGS),
]
