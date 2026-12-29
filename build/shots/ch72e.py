from .ch71d import DUCK
from .ch72 import WHOLE, folder, street
from .ch72b import QUIET, TALL, WITH_LINKS
from .common import Shot

# The folders of somebody who has downloaded a model, and another project with a prefab. Made again for each picture
HOME = """static bool isPrepared = false;
if (!std::exchange(isPrepared, true))
{
	namespace fs = std::filesystem;
	const fs::path home = "/tmp/reader72e", assets = VizEngine::Paths::Resolve("assets");
	const fs::path others = fs::canonical(assets / "polyhaven/street_lamp_01").parent_path();  // The folder that the links point to
	fs::remove_all(home);
	fs::remove_all(assets / "chess_set_1k");
	fs::remove(assets / "chess_set_1k.gltf");
	fs::remove(assets / "chess_set.bin");
	for (const char* name : { "Desktop", "Documents", "Pictures", "Downloads", ".config", "Castle/assets/prefabs", "Castle/assets/walls" }) fs::create_directories(home / name);
	fs::copy(others / "chess_set", home / "Downloads/chess_set", fs::copy_options::recursive);
	fs::copy(others / "white_sandstone_bricks_03/textures", home / "Castle/assets/walls", fs::copy_options::recursive);
	std::ofstream(home / "Castle/assets/prefabs/tower.prefab") << R"({ "Version": 2, "Entities": [ { "Mesh": "builtin/cube", "Material": "assets/walls/sandstone.material" } ] })";
	std::ofstream(home / "Castle/assets/walls/sandstone.material") << R"({ "baseColorTexture": "assets/walls/white_sandstone_bricks_03_diff_1k.jpg", "normalTexture": "assets/walls/white_sandstone_bricks_03_nor_gl_1k.jpg", "metallicRoughnessTexture": "assets/walls/white_sandstone_bricks_03_rough_1k.jpg" })";
}
const std::filesystem::path chess = "/tmp/reader72e/Downloads/chess_set";
"""
# The mouse of the hidden window is somewhere. In the pictures, it is where the reader lets go
MOUSE = "if (frame > 20) ImGui::GetIO().AddMousePosEvent(860.0f, 560.0f);\n"
RESET = "if (frame == 3) m_Assets.Pictures.Options = {};\nif (frame == 3) m_FileCommands.Options = {};\n"

INCLUDES = ("Editor/src/EditorApp.cpp", "#include \"EditorApp.h\"\n", "#include \"EditorApp.h\"\n#include <filesystem>\n#include <fstream>\n")
BEFORE = street("72d", *WITH_LINKS, QUIET, INCLUDES)
FILES = street("72e", *WITH_LINKS, QUIET, INCLUDES)


def view(name=""):
    return HOME + (folder(name) + RESET).replace("Size.y = 250.0f", "Size.y = 330.0f") + MOUSE


AGAIN = "if (frame == 3) m_Import.Options = {};\n"
DROP = 'if (frame == 60) m_Import.OnDrop({ "/tmp/reader72e/Downloads/chess_set/chess_set_1k.gltf" });\n'
ALONE = """if (frame == 10)
{
	std::filesystem::copy(chess / "chess_set_1k.gltf", VizEngine::Paths::Resolve("assets/chess_set_1k.gltf"));
	std::filesystem::copy(chess / "chess_set.bin", VizEngine::Paths::Resolve("assets/chess_set.bin"));
}
if (frame == 40) m_Entities.Add({ "assets/chess_set_1k.gltf" });
if (frame == 44) scene.GetRegistry().get<VizEngine::Transform>(find("chess_set_1k")).Position = glm::vec3(-2.63f, 0.156f, 1.59f);
if (frame == 50) m_Selection.Clear();
"""
OLDER = """if (frame == 10)
{
	const std::filesystem::path target = VizEngine::Paths::Resolve("assets/chess_set_1k");
	std::filesystem::copy(chess, target, std::filesystem::copy_options::recursive);
	for (const char* name : { "board_diff", "pieces_black_diff" }) std::ofstream(target / ("textures/chess_set_" + std::string(name) + "_1k.jpg"), std::ios::app) << "old";
}
"""

SHOTS = [
    Shot("72e-before", BEFORE, DUCK, view() + ALONE, frame=200, seconds=5.0, crop=(294, 70, 668, 322)),
    Shot("72e-window", FILES, DUCK, view() + AGAIN + 'if (frame == 30) std::filesystem::remove(chess / "textures/chess_set_board_arm_1k.jpg");\n' + DROP, frame=160, seconds=4.0, crop=WHOLE),
    Shot("72e-folder", FILES, DUCK, view() + AGAIN + "m_Import.Options.Ask = false;\n" + DROP, frame=260, seconds=6.0, crop=TALL),
    Shot("72e-conflict", FILES, DUCK, view() + AGAIN + OLDER + DROP, frame=160, seconds=4.0, crop=WHOLE),
    Shot("72e-viewport", FILES, DUCK, view().replace("860.0f, 560.0f", "560.0f, 300.0f") + AGAIN + "m_Import.Options.Ask = false;\n" + DROP, frame=260, seconds=6.0, crop=WHOLE),
    Shot("72e-project", FILES, DUCK, view() + AGAIN + 'if (frame == 60) m_Import.OnDrop({ "/tmp/reader72e/Castle/assets/prefabs/tower.prefab" });\n', frame=160, seconds=4.0, crop=WHOLE),
]
