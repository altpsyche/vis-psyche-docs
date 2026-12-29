from .ch71d import DUCK
from .ch72 import WHOLE, street
from .ch72b import QUIET, WITH_LINKS
from .ch72e import AGAIN, INCLUDES
from .ch72e import view as other_view
from .common import Shot, View

FILES = street("72f", *WITH_LINKS, QUIET, INCLUDES)


def view():
    return other_view().replace("/tmp/reader72e", "/tmp/reader")


START = """if (frame == 1)
{
	setenv("HOME", "/tmp/reader", 1);
	unsetenv("XDG_CONFIG_HOME");
	std::ofstream("/tmp/reader/.config/user-dirs.dirs") << "XDG_DESKTOP_DIR=\\"$HOME/Desktop\\"\\nXDG_DOWNLOAD_DIR=\\"$HOME/Downloads\\"\\nXDG_DOCUMENTS_DIR=\\"$HOME/Documents\\"\\nXDG_PICTURES_DIR=\\"$HOME/Pictures\\"\\n";
	const std::filesystem::path textures = chess / "textures";
	std::filesystem::copy(textures / "chess_set_board_diff_1k.jpg", "/tmp/reader/Downloads/marble.jpg");
	const std::filesystem::path others = std::filesystem::canonical(VizEngine::Paths::Resolve("assets/polyhaven/street_lamp_01")).parent_path();
	std::filesystem::copy(others / "../gltf-samples/Models/ToyCar/glTF-Binary/ToyCar.glb", "/tmp/reader/Downloads/ToyCar.glb");
	std::filesystem::copy(others / "lythwood_room_1k.hdr", "/tmp/reader/Downloads/room.hdr");
}
"""
DIALOG = """if (frame == 60)
{
	m_Import.OpenDialog("assets");
	m_Import.m_Dialog.Go("/tmp/reader/Downloads");
	m_Import.m_Dialog.m_Kept.Last = { "/tmp/reader/Downloads/chess_set", "/tmp/reader/Pictures" };
}
if (frame == 100) m_Import.m_Dialog.m_Selected = { "/tmp/reader/Downloads/marble.jpg", "/tmp/reader/Downloads/ToyCar.glb" };
"""
# The chess set on the street. The import takes as long as it takes, so the frames are counted from its end
CHESS = """m_Import.Options.Ask = false;
if (frame == 40) m_Import.OnDrop({ (chess / "chess_set_1k.gltf").string() });
static int step = 0;
if (step > 0 || (frame > 45 && !m_Import.IsBusy())) step++;
if (step == 5) m_Entities.Add({ "assets/chess_set_1k/chess_set_1k.gltf" });
if (step == 9) scene.GetRegistry().get<VizEngine::Transform>(find("chess_set_1k")).Position = glm::vec3(-2.63f, 0.156f, 1.59f);
if (step == 15) m_Selection.Clear();
"""
# As if somebody had painted another board: the picture with all colors turned around
PAINT = """if (step == 30)
{
	const std::string file = (chess / "textures/chess_set_board_diff_1k.jpg").string();
	(void)!std::system(("magick " + file + " -negate " + file).c_str());
	m_Import.ImportAgain({ "assets/chess_set_1k/chess_set_1k.gltf" });
}
"""
MENU = """if (step > 25) ImGui::GetIO().AddMousePosEvent(step < 60 ? 361.0f : 400.0f, step < 60 ? 503.0f : 658.0f);
if (step == 40 || step == 44) ImGui::GetIO().AddMouseButtonEvent(1, step == 40);
"""
NEAR = View((-2.1, 0.8, 0.75), (-2.62, 0.17, 1.55), 45.0)
CLOSE = (400, 100, 480, 270)

SHOTS = [
    Shot("72f-dialog", FILES, DUCK, view() + AGAIN + START + DIALOG, frame=160, seconds=4.0, crop=WHOLE),
    Shot("72f-again", FILES, DUCK, view() + AGAIN + START + CHESS + MENU, frame=400, seconds=9.0, crop=WHOLE),
    Shot("72f-old", FILES, NEAR, view() + AGAIN + START + CHESS, frame=400, seconds=9.0, crop=CLOSE),
    Shot("72f-new", FILES, NEAR, view() + AGAIN + START + CHESS + PAINT, frame=400, seconds=9.0, crop=CLOSE),
]
