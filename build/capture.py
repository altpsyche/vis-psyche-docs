#!/usr/bin/env python3
"""Take the pictures of the book from the reader's own program.

The tool rebuilds the reader's code with replay.py, adds capture code to that
copy, builds it, runs it once per picture in a hidden window, and writes PNG
files. The repositories are only read, except images/ with --copy.

    python build/capture.py --list
    python build/capture.py 17 29                 # all pictures of two chapters
    python build/capture.py 29 --only 29-pcf      # one picture
    python build/capture.py 17 29 --copy          # copy them to images/ once you like them

To add a picture, add a Shot to shots/chNN.py. The C++ in it uses the names of the
reader's code: `scene` and `camera` before Chapter 23, `m_Scene` and `m_Camera`
after it, `m_CameraEntity` from Chapter 52 on, and the active camera of the scene from Chapter 59 on. Two pictures that share a View line
up exactly, so use that for a before and after pair. A Shot belongs to a State:
the reader's code at the end of a chapter, or at a heading inside it, with a
temporary change if the chapter has no such state. Say so in the caption then.
Use None as the View where the reader has no camera. A State can also take the pictures from the
editor (Chapter 67b).
"""
import argparse
import importlib
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

import replay
from shots.common import APPLICATION, EDITOR, ENGINE, FRAME, GUI, HEIGHT, MAIN, MAX_KB, SANDBOX, START, WIDTH, WINDOW


def load_shots(chapters):
    """The SHOTS lists of shots/chNN.py, of the given chapters or of all."""
    files = {replay.chapter_id(path.stem[2:].lstrip("0") or "0"): path.stem
             for path in sorted((Path(__file__).resolve().parent / "shots").glob("ch*.py"))}
    return [shot for chapter, name in files.items() if not chapters or chapter in chapters
            for shot in importlib.import_module(f"shots.{name}").SHOTS]


# =============================================================================
# Capture code, added to the copy of the reader's code
# =============================================================================

CAPTURE_CPP = """
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

namespace VizEngine
{
    static unsigned int s_CaptureTexture = 0;
    void CaptureTexture(unsigned int id) { s_CaptureTexture = id; }

    // For a picture after a rebuild: a loaded scene starts to count again
    static int frame = 0;
    static bool saved = false;
    void CaptureAgain() { frame = 0; saved = false; }

    // Runs before every buffer swap. Saves one frame as a PPM file, then closes the window.
    static void CaptureFrame(GLFWwindow* window)
    {
        static int left = std::getenv("CAPTURE_COUNT") ? std::atoi(std::getenv("CAPTURE_COUNT")) : 1;
        const char* path = std::getenv("CAPTURE_FILE");
        const char* seconds = std::getenv("CAPTURE_SECONDS");
        const char* wanted = std::getenv("CAPTURE_FRAME");
        if (!path || saved || ++frame < (wanted ? std::atoi(wanted) : @FRAME@)) return;
        if (seconds && glfwGetTime() < std::atof(seconds)) return;
        saved = true;

        int width = 0, height = 0;
        std::vector<unsigned char> pixels;
        glPixelStorei(GL_PACK_ALIGNMENT, 1);
        if (s_CaptureTexture)
        {
            glBindTexture(GL_TEXTURE_2D, s_CaptureTexture);
            glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_WIDTH, &width);
            glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_HEIGHT, &height);
            pixels.resize(static_cast<size_t>(width) * height * 3);
            glGetTexImage(GL_TEXTURE_2D, 0, GL_RGB, GL_UNSIGNED_BYTE, pixels.data());
        }
        else
        {
            glfwGetFramebufferSize(window, &width, &height);
            pixels.resize(static_cast<size_t>(width) * height * 3);
            glBindFramebuffer(GL_READ_FRAMEBUFFER, 0);
            glReadBuffer(GL_BACK);
            glReadPixels(0, 0, width, height, GL_RGB, GL_UNSIGNED_BYTE, pixels.data());
        }
        const std::string part = std::string(path) + ".part";  // Under its name, the file is complete
        if (FILE* file = std::fopen(part.c_str(), "wb"))
        {
            std::fprintf(file, "P6 %d %d 255\\n", width, height);
            std::fwrite(pixels.data(), 1, pixels.size(), file);
            std::fclose(file);
            std::rename(part.c_str(), path);
        }
        if (--left == 0) glfwSetWindowShouldClose(window, GLFW_TRUE);
    }
}
"""

# Keeps only the ImGui windows named in CAPTURE_PANELS, a list such as "|Inspector|Debug|"
PANELS_CPP = """
        {
            const char* wanted = std::getenv("CAPTURE_PANELS");
            for (ImDrawList* list : ImGui::GetDrawData()->CmdLists)
            {
                std::string owner = list->_OwnerName ? list->_OwnerName : "";
                owner = "|" + owner.substr(0, owner.find('/')) + "|";
                if (wanted && std::string(wanted) == "*") break;
                if (!wanted || std::string(wanted).find(owner) == std::string::npos)
                    list->CmdBuffer.resize(0);
            }
        }
"""


# Presses the keys of a picture: "90:W 120:Space". Each one is down for four frames. The scene counts from frame 1
KEYS_CPP = """
        {
            static int frame = 0;
            frame++;
            const char* keys = std::getenv("CAPTURE_KEYS");
            std::istringstream list(keys ? keys : "");
            for (std::string entry; list >> entry; )
            {
                const std::string name = entry.substr(entry.find(':') + 1);
                const int key = name == "Space" ? GLFW_KEY_SPACE : name == "Escape" ? GLFW_KEY_ESCAPE : name[0];
                const int first = std::atoi(entry.c_str());
                if (frame == first || frame == first + 4)
                    _glfwInputKey(m_Window, key, 0, frame == first ? GLFW_PRESS : GLFW_RELEASE, 0);
            }
        }
"""


class Copy:
    """Text changes to the reader's tree. Each one must fit, or the tool stops."""

    def __init__(self, tree):
        self.tree = tree

    def change(self, path, old, new, regex=False):
        text = self.tree.get(path)
        if not isinstance(text, str):
            raise SystemExit(f"error: the reader has no {path} here")
        pattern = old if regex else re.escape(old)
        text, count = re.subn(pattern, new if regex else lambda _: new, text)
        if count != 1:
            raise SystemExit(f"error: found {count} times, not once, in {path}: {old}")
        self.tree[path] = text

    def before(self, path, old, new):
        self.change(path, old, new + old)

    def after(self, path, old, new):
        self.change(path, old, old + new)


def cpp(number):
    return f"{float(number)}f"


def shot_code(state, shots, camera):
    """C++ that sets up the picture named in CAPTURE_SHOT, before a frame is drawn."""
    code = ['{', 'const char* captureName = std::getenv("CAPTURE_SHOT");',
            'const std::string captureShot = captureName ? captureName : "";', state.setup]
    for shot in shots:
        code += [f'if (captureShot == "{shot.name}")', '{']
        if shot.view:  # None: the reader has no camera here
            view = shot.view
            x, y, z = (t - p for t, p in zip(view.target, view.position))
            pitch, yaw = math.atan2(y, math.hypot(x, z)), math.atan2(x, z)
            position = f'glm::vec3({", ".join(map(cpp, view.position))})'
            if camera == "Editor":
                place = "m_" if state.chapter == "67b" else "Place."  # a struct since Chapter 67c
                code += [f'm_Viewport.m_Camera.{place}Position = {position};',
                         f'm_Viewport.m_Camera.{place}Pitch = {cpp(pitch)};', f'm_Viewport.m_Camera.{place}Yaw = {cpp(yaw)};',
                         f'm_Viewport.m_Camera.m_FOV = {cpp(view.fov)};']
            elif camera != "m_Camera" and camera != "camera":  # An entity since Chapter 52. Its pitch has the opposite sign
                code += [f'auto& captureView = m_Scene.GetRegistry().get<VizEngine::Transform>({camera});',
                         f'captureView.Position = {position};',
                         f'captureView.Rotation = glm::vec3({cpp(-pitch)}, {cpp(yaw)}, 0.0f);',
                         f'm_Scene.GetRegistry().get<VizEngine::CameraLens>({camera}).FOV = {cpp(view.fov)};']
            else:
                code += [f'{camera}.SetPosition({position});',
                         f'{camera}.SetRotation({cpp(pitch)}, {cpp(yaw)});',
                         f'{camera}.SetFOV({cpp(view.fov)});',
                         f'{camera}.SetAspectRatio({cpp(WIDTH)} / {cpp(HEIGHT)});']
        code += [shot.setup,
                 f'VizEngine::CaptureTexture({shot.texture});' if shot.texture else '', '}']
    return "\n".join(filter(None, code + ['}'])) + "\n"


def add_capture_code(tree, state, shots):
    copy = Copy(tree)
    for path, old, new in state.changes:
        copy.change(path, old, new)

    if MAIN in tree:  # Chapter 2 is a single file
        copy.after(MAIN, "#include <iostream>\n", CAPTURE_CPP.replace("@FRAME@", str(FRAME)))
        copy.change(MAIN, "GLFWwindow* window = glfwCreateWindow(800, 600,",
                    "glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);\n"
                    f"    GLFWwindow* window = glfwCreateWindow({WIDTH}, {HEIGHT},")
        copy.before(MAIN, "// Clear screen with dark gray", shot_code(state, shots, "camera"))
        copy.before(MAIN, "glfwSwapBuffers(window);", "VizEngine::CaptureFrame(window);\n        ")
        return

    # A hidden window, saved just before it swaps its buffers
    copy.before(WINDOW, "m_Window = glfwCreateWindow(",
                "glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);\n        ")
    copy.after(WINDOW, '#include "GLFWManager.h"\n',
               '#include "VizEngine/Core.h"\n'
               'namespace VizEngine { VizEngine_API void CaptureTexture(unsigned int id); }\n'
               + CAPTURE_CPP.replace("@FRAME@", str(FRAME)))
    copy.before(WINDOW, "glfwSwapBuffers(m_Window);", "CaptureFrame(m_Window);\n        ")
    if any(shot.keys for shot in shots):  # an inner function of GLFW, which sends a key to the window
        copy.after(WINDOW, '#include "GLFWManager.h"\n', "#include <sstream>\n"
                   'extern "C" void _glfwInputKey(GLFWwindow* window, int key, int scancode, int action, int mods);\n')
        copy.after(WINDOW, "glfwPollEvents();", KEYS_CPP)
    if any(shot.rebuild for shot in shots):  # since Chapter 66e, a new build of the game loads the scene again
        copy.after(ENGINE, '#include "Engine.h"\n', "namespace VizEngine { void CaptureAgain(); }\n")
        copy.before(ENGINE, "m_App->OnSceneLoaded(", "CaptureAgain();\n\t\t")
    if GUI in tree:
        copy.after(GUI, '#include "UIManager.h"\n', "#include <cstdlib>\n#include <string>\n")
        copy.after(GUI, "ImGui::Render();", PANELS_CPP)

    # The size, a fixed time step, and the settings of each picture
    declare = ("#include <cstdlib>\n#include <string>\n"
               "namespace VizEngine { VizEngine_API void CaptureTexture(unsigned int id); }\n")
    if state.program == "Projects":
        copy.after(START, '#include "StartScreen.h"\n', declare)
        copy.before(START, "const ImGuiViewport* window = ImGui::GetMainViewport();\n\t\tImGui::SetNextWindowPos(window->WorkPos);", shot_code(state, shots, "") + "\t\t")
        copy.change("Editor/src/StartScreen.h", "private:", "public:")
        for name, size in zip(("Width", "Height"), state.size):
            copy.change("Editor/src/Main.cpp", rf"config\.{name} = \d+;", f"config.{name} = {size};", regex=True)
    elif state.program == "Editor":
        copy.after(EDITOR, '#include "EditorApp.h"\n', declare)
        copy.change(EDITOR, r"(m_HasPicked = )?m_Viewport\.Update\(.*\);", lambda m: shot_code(state, shots, "Editor") + m[0], regex=True)
        for name in ("Core/EditorCamera.h", "Panels/ViewportPanel.h", "Panels/ConsolePanel.h",
                     "Panels/PreferencesPanel.h", "Appearance.h", "Layouts.h", "SceneFiles.h",
                     "Core/Recovery.h", "Core/Selection.h", "Panels/HierarchyPanel.h",
                     "EntityCommands.h", "Panels/GamePanel.h", "Panels/AssetPanel.h", "FileCommands.h",
                     "ImportWindow.h", "Panels/FileDialog.h", "CodeCommands.h", "ProjectSettingsWindow.h",
                     "Panels/ActionsPage.h", "ExportWindow.h", "PackWindow.h"):
            if f"Editor/src/{name}" in tree:
                copy.change(f"Editor/src/{name}", "private:", "public:")
        for name, size in zip(("Width", "Height"), state.size):
            copy.change("Editor/src/Main.cpp", rf"config\.{name} = \d+;", f"config.{name} = {size};", regex=True)
    elif SANDBOX in tree and ("void OnRender() override" in tree[SANDBOX] or "GetSceneRenderer()" in tree[SANDBOX]):
        copy.after(SANDBOX, "#include <VizEngine.h>\n", declare)
        if "config.Width" not in tree[SANDBOX]:  # Chapter 23 has no size of its own and no camera
            copy.before(SANDBOX, "config.Title =", "config.Width = 0;\n\tconfig.Height = 0;\n\t")
        for name, size in (("Width", WIDTH), ("Height", HEIGHT)):
            copy.change(SANDBOX, rf"config\.{name} = \d+;", f"config.{name} = {size};", regex=True)
            if f"int m_Window{name}" in tree[SANDBOX]:
                copy.change(SANDBOX, rf"int m_Window{name} = \d+;", f"int m_Window{name} = {size};",
                            regex=True)
        copy.after(ENGINE, '#include "Engine.h"\n', "#include <cstdlib>\n")
        copy.change(ENGINE, "m_DeltaTime = static_cast<float>(currentTime - prevTime);",
                    'm_DeltaTime = std::getenv("CAPTURE_SECONDS")\n'
                    "\t\t\t\t\t? static_cast<float>(currentTime - prevTime)\n"
                    '\t\t\t\t\t: std::getenv("CAPTURE_STEP") ? static_cast<float>(std::atof(std::getenv("CAPTURE_STEP"))) : 1.0f / 60.0f;')
        camera = next((c for c in ("m_CameraEntity", "m_Scene.GetActiveCamera()") if c in tree[SANDBOX]), "m_Camera")
        # From Chapter 53 on, the world matrices are calculated before OnRender(). The shots change
        # the scene after that, so without a second call their objects would be one frame late
        call = re.search(r"m_Scene\.UpdateWorldTransforms\(.*?\);", tree[SANDBOX])
        late = call[0] + "\n" if call else ""
        if "clock." in late:  # since Chapter 63b, with a local variable of OnUpdate()
            late = "{ const auto& clock = VizEngine::Engine::Get().GetClock(); " + call[0] + " }\n"
        if not call and "GetSceneRuntime()" in tree[SANDBOX]:  # since Chapter 65, the engine calls it
            late = "m_Scene.UpdateWorldTransforms(VizEngine::Engine::Get().GetClock().GetStepFraction());\n"
        # Since Chapter 65b, the engine draws before OnRender(). The first system after the world transforms
        # is the last place where a shot can change the scene
        place = r"void OnRender\(\) override\s*\{\n"
        if not re.search(place, tree[SANDBOX]):
            place = r'AddSystem\("Shapes", Phase::LateUpdate, \[this\]\(Scene& scene, float\)\s*\{\n'
        copy.change(SANDBOX, place, lambda m: m[0] + shot_code(state, shots, camera) + late, regex=True)
    else:
        copy.after(APPLICATION, '#include "Log.h"\n', '#include "Core.h"\n' + declare)
        if "GLFWManager window(1280, 720," in tree[APPLICATION]:  # Chapters 6 to 12
            copy.change(APPLICATION, "window(1280, 720,", f"window({WIDTH}, {HEIGHT},")
        else:
            for name, size in (("Width", WIDTH), ("Height", HEIGHT)):
                copy.change(APPLICATION, rf"int window{name} = \d+;", f"int window{name} = {size};",
                            regex=True)
        if "float deltaTime" in tree[APPLICATION]:  # from Chapter 14 on
            copy.change(APPLICATION, "float deltaTime = static_cast<float>(currentTime - prevTime);",
                        "float deltaTime = 1.0f / 60.0f;")
        copy.before(APPLICATION, "// Clear the screen", shot_code(state, shots, "camera"))


READER = Path("/tmp/reader")  # the home folder of a reader, for pictures that show paths


# =============================================================================
# Build and run
# =============================================================================

def readers_tree(state, engine):
    """The reader's files at the state, as a replay.Replay tree."""
    folder = replay.BOOK / "chapters"
    names = dict.fromkeys(re.findall(r"\((\d\w*\.md)\)",
                                     (folder / "INDEX.md").read_text(encoding="utf-8")))
    book = replay.Replay(engine)
    for name in names:
        chapter = replay.chapter_id(name.split("_")[0])
        text = (folder / name).read_text(encoding="utf-8")
        if chapter == state.chapter and state.until:
            end = re.search(rf"^{re.escape(state.until)}\b", text, re.M)
            if not end:
                raise SystemExit(f"error: Chapter {chapter} has no heading {state.until}")
            text = text[:end.start()]
        book.run_chapter(chapter, text)
        if chapter == state.chapter:
            break
    failed = [r for r in book.results if r.status == "failed"]
    if failed:
        raise SystemExit(f"error: {len(failed)} instructions failed up to Chapter {state.chapter}. "
                         "Run replay.py to see them.")
    return book.tree


def prepare(shot, command, target):
    """The user folder and the environment for one picture. Returns the environment."""
    program = command[0]
    ini = "".join(f"[Window][{name}]\nPos={x},{y}\nSize={w},{h}\nCollapsed=0\n\n"
                  for name, (x, y, w, h) in
                  ((name, place) for name, place in shot.panels.items() if place))
    # An empty user folder, or the program would change the panels and settings of whoever runs this
    data = target.parent.parent / "data" / shot.name
    paths = command[1] if len(command) > 1 else program.with_name(program.name + ".paths.json")
    if program.name == "Editor" or paths.exists():  # since Chapter 55
        name = "Editor"
        if program.name != "Editor":
            name = json.loads(Path(json.loads(paths.read_text(encoding="utf-8"))["project"]).read_text(encoding="utf-8"))["name"]
        user = data / "VizPsyche" / name
        user.mkdir(parents=True, exist_ok=True)
        (user / f"{program.name}.imgui.ini").write_text(ini, encoding="utf-8")
    else:
        (program.parent / "imgui.ini").write_text(ini, encoding="utf-8")
    raw = target.with_suffix(".ppm")
    raw.unlink(missing_ok=True)
    env = dict(os.environ, CAPTURE_SHOT=shot.name, CAPTURE_FILE=str(raw), XDG_DATA_HOME=str(data),
               CAPTURE_PANELS="*" if program.name == "Editor" else "|" + "|".join(shot.panels) + "|")
    if shot.frame != FRAME:
        env["CAPTURE_FRAME"] = str(shot.frame)
    if shot.step != 1.0 / 60.0:
        env["CAPTURE_STEP"] = repr(shot.step)
    if shot.keys:
        env["CAPTURE_KEYS"] = shot.keys
    if shot.seconds:
        env["CAPTURE_SECONDS"] = str(shot.seconds)
    return env


def find_project(name, folder):
    """The folder of a project, below /tmp/reader, because its path is in the picture (Chapter 72i)."""
    template, _, title = name.partition(": ")
    if not title:
        source = folder / name if (folder / name).exists() else replay.outside(folder) / name
        link = READER / "projects" / name
        link.parent.mkdir(parents=True, exist_ok=True)
        if "/" in name:  # The export leaves out folders that are links, so this one gets real files
            link.unlink() if link.is_symlink() else shutil.rmtree(link, ignore_errors=True)
            return shutil.copytree(source, link, ignore=shutil.ignore_patterns("build"))
        link.unlink(missing_ok=True)
        link.symlink_to(source)
        return link
    project, code = READER / "VizPsyche Projects" / title, title.replace(" ", "")
    shutil.rmtree(project, ignore_errors=True)
    source = folder / "VizEngine/src/resources/editor/templates" / template
    for file in source.rglob("*"):
        if file.is_file() and file.name != "template.txt":
            fill = lambda text: text.replace("@NAME@", title).replace("@CODE@", code)
            target = project / fill(str(file.relative_to(source)))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(fill(file.read_text(encoding="utf-8")), encoding="utf-8")
    if (folder / "Editor/src/Core/ProjectVersion.h").exists():  # The editor writes its version into a new project (Chapter 73e)
        version = re.search(r"project\(VizPsyche VERSION (\d+\.\d+)", (folder / "CMakeLists.txt").read_text(encoding="utf-8"))[1]
        file = project / f"{code}.vizproject"
        file.write_text(json.dumps({**json.loads(file.read_text(encoding="utf-8")), "engine": version}, indent=2), encoding="utf-8")
    return project


def take(shot, command, target):
    """Run the program for one picture. Returns the size of the PNG file in KB."""
    program, raw = command[0], target.with_suffix(".ppm")
    shutil.rmtree(target.parent.parent / "data" / shot.name, ignore_errors=True) if shot.opens else None
    projects = [find_project(name, program.parents[2]) for name in shot.opens]
    for project in projects if shot.state.program == "Projects" else projects[:-1]:
        env = dict(prepare(shot, command, target), CAPTURE_SHOT="", CAPTURE_SECONDS="4")
        subprocess.run([str(program), str(project)], cwd=program.parent, env=env, timeout=60, check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        raw.unlink(missing_ok=True)
    if projects and shot.state.program == "Editor":
        command = [program, projects[-1]]
    env = prepare(shot, command, target)
    result = subprocess.run([str(part) for part in command], cwd=program.parent, env=env, timeout=60,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    target.with_suffix(".log").write_text(result.stdout, encoding="utf-8")
    if result.returncode or not raw.exists():
        raise SystemExit(f"error: no picture, see {target.with_suffix('.log')}")
    return save(shot, raw, target)


def take_with_rebuilds(shots, command, folder):
    """Several pictures from one program. It keeps running while the game is changed and built between them."""
    program, env = command[0], prepare(shots[0], command, folder / f"{shots[0].name}.png")
    raw, log = Path(env["CAPTURE_FILE"]), folder / f"{shots[0].name}.log"
    env["CAPTURE_COUNT"] = str(len(shots))
    project = program.parents[2]  # <project>/build/bin/Player
    build = ["cmake", "--build", str(project / "build"), "--target", project.name]
    before = {}  # the files as they were
    sizes = []
    with open(log, "w", encoding="utf-8") as out:
        running = subprocess.Popen([str(part) for part in command], cwd=program.parent, env=env,
                                   stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
        try:
            for shot in shots:
                if shot.rebuild:
                    path, old, new = shot.rebuild
                    text = (project / path).read_text(encoding="utf-8")
                    before.setdefault(path, text)
                    if text.count(old) != 1:
                        raise SystemExit(f"error: found {text.count(old)} times, not once, in {path}: {old}")
                    (project / path).write_text(text.replace(old, new), encoding="utf-8")
                    subprocess.run(build, check=True, stdout=subprocess.DEVNULL)
                end = time.monotonic() + 60
                while not raw.exists():
                    if running.poll() is not None or time.monotonic() > end:
                        raise SystemExit(f"error: no picture {shot.name}, see {log}")
                    time.sleep(0.05)
                sizes.append(save(shot, raw, folder / f"{shot.name}.png"))
            if running.wait(timeout=60):
                raise SystemExit(f"error: the program has failed, see {log}")
        finally:
            running.kill()
            for path, text in before.items():
                (project / path).write_text(text, encoding="utf-8")
            if before:
                subprocess.run(build, check=True, stdout=subprocess.DEVNULL)
    return sizes


def save(shot, raw, target):
    """Turn the saved frame into a PNG file. Returns its size in KB."""
    with Image.open(raw) as image:
        picture = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)  # OpenGL starts at the bottom
    raw.unlink()
    width, height = shot.state.size
    if not shot.texture and picture.size != (width, height):
        raise SystemExit(f"error: {shot.name} is {picture.width}x{picture.height}, "
                         f"not {width}x{height}. Is the display scaled?")
    x, y, w, h = shot.crop or (0, 0, min(width, picture.width), min(height, picture.height))
    picture.crop((x, y, x + w, y + h)).save(target, optimize=True)
    return target.stat().st_size / 1024


def build_program(number, state, shots, out, engine, jobs):
    """Build the reader's program with the settings of these pictures. Returns its path, and for a game
    that is a library the player and the paths file of the game."""
    tree = readers_tree(state, engine)
    add_capture_code(tree, state, shots)
    book = replay.Replay(engine)
    book.tree = tree
    folder = out / f"ch{number}"
    book.write(folder)
    log = out / "logs" / f"ch{number}.log"
    result, detail = replay.build(state.chapter, folder, log, jobs, False, state.build_type)
    print(f"Chapter {state.chapter} {state.until and 'before ' + state.until}: build {result} {detail}")
    if result != "ok":
        raise SystemExit(f"error: Chapter {state.chapter} does not build, see {log}")
    if state.project:
        build = replay.outside(folder) / state.project / "build"
        program, paths = build / "bin" / state.project, build / "bin" / f"{state.project}.paths.json"
        if not paths.exists():  # since Chapter 68, player and editor are in the package, beside the project
            program = replay.outside(folder) / replay.PACKAGE / "bin" / state.project
            paths = build / f"{state.project}.paths.json"
        if state.program:
            return [program.with_name(state.program), paths]
        is_library = json.loads(paths.read_text(encoding="utf-8")).get("library")  # since Chapter 66d
        return [program.with_name("Player"), paths] if is_library else [program]
    editor = folder / "build/bin/Editor"
    if state.program == "Projects":
        return [editor, "--projects"]
    if state.program == "Editor" and START in tree:  # without an argument, it shows the list
        return [editor, folder / "Sandbox/Sandbox.vizproject"]
    return [folder / "build" / "bin" / (state.program or ("HelloTriangle" if MAIN in tree else "Sandbox"))]


def main():
    parser = argparse.ArgumentParser(
        description="Take the pictures of the book from the reader's own program.")
    parser.add_argument("chapters", nargs="*", help="chapters such as 17 or 42b (default: all)")
    parser.add_argument("--only", metavar="LIST", help="names of single pictures, such as 29-pcf")
    parser.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "vizpsyche-capture",
                        help="output folder, outside the repositories (default: %(default)s)")
    parser.add_argument("--copy", action="store_true",
                        help="copy pictures taken earlier from --out to images/, and take none")
    parser.add_argument("--list", action="store_true", help="list the pictures and stop")
    parser.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1),
                        help="compiler processes (default: %(default)s)")
    parser.add_argument("--engine", type=Path, default=replay.BOOK.parents[2],
                        help="engine repository (default: the one that contains this book)")
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)

    chapters = [replay.chapter_id(c) for c in args.chapters]
    only = args.only.split(",") if args.only else []
    shots = load_shots(chapters)
    missing = set(chapters) - {replay.chapter_id(s.name.split("-")[0]) for s in shots}
    # A picture after a rebuild needs the running program of the one before it
    shots = [s for i, s in enumerate(shots) if not only or any(n.name in only for n in [s, *itertools.takewhile(
        lambda n: n.rebuild, shots[i + 1:])])]
    unknown = (set(only) - {s.name for s in shots}) | missing
    if unknown or not shots:
        parser.error("no picture for: " + ", ".join(sorted(unknown) or ["this selection"]))
    if args.list:
        for shot in shots:
            place = f"Chapter {shot.state.chapter}" + (
                f", before {shot.state.until}" if shot.state.until else "") + (
                ", with a temporary change" if shot.state.changes else "")
            print(f"{shot.name:28} {place}")
        return 0

    out = replay.prepare_output(args.out, [args.engine, replay.BOOK])
    pictures = out / "images"
    pictures.mkdir(exist_ok=True)
    if args.copy:
        missing = [s.name for s in shots if not (pictures / f"{s.name}.png").exists()]
        if missing:
            parser.error("not taken yet: " + ", ".join(missing))
        (replay.BOOK / "images").mkdir(exist_ok=True)
        for shot in shots:
            name = f"{shot.name}.png"
            (replay.BOOK / "images" / name).write_bytes((pictures / name).read_bytes())
            print(f"images/{name}")
        return 0

    # One source folder per chapter, so that the states of a chapter share their build
    states = dict.fromkeys((s.name.split("-")[0], s.state) for s in shots)
    for number, state in states:
        chosen = [s for s in shots if s.state == state and s.name.split("-")[0] == number]
        command = build_program(number, state, chosen, out, args.engine.resolve(), args.jobs)
        while chosen:
            series = [chosen.pop(0)]
            while chosen and chosen[0].rebuild:
                series.append(chosen.pop(0))
            sizes = (take_with_rebuilds(series, command, pictures) if len(series) > 1
                     else [take(series[0], command, pictures / f"{series[0].name}.png")])
            for shot, size in zip(series, sizes):
                print(f"  {pictures / shot.name}.png  {size:.0f} KB"
                      + (f"  larger than {MAX_KB} KB" if size > MAX_KB else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
