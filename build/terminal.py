#!/usr/bin/env python3
"""Take the pictures of terminals, editors and window frames in the book.

The tool follows the reader's steps in a folder of its own, with the code from
replay.py. It types the commands into a real terminal on a private desktop that has
no screen, and saves the window. The desktop runs in a sandbox: it has an empty home
folder called /home/reader, and it cannot see your own windows or files in /home.

    python build/terminal.py --list
    python build/terminal.py --only 05-log          # one or more pictures
    python build/terminal.py                        # all pictures
    python build/terminal.py --copy                 # copy them to images/ once you like them

This works only on Linux, with bwrap, kwin_wayland, Xwayland, kitty, code-oss and
ImageMagick, and with the system's Python packages Pillow and python-xlib.
"""
import argparse
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import replay
from capture import Copy, readers_tree
from shots.common import APPLICATION, SANDBOX, State

TOOL = Path(__file__).resolve().parent
PROJECT = "dev/VizPsyche"      # the project root of Chapter 1, in the home folder
READER = Path("/home/reader") / PROJECT
CELL_HEIGHT, PADDING = 24, 13  # of the terminal, in pixels
WINDOW_WAIT = 20               # seconds


# =============================================================================
# Inside the private desktop: windows, keys and pictures
# =============================================================================

class Desktop:
    def __init__(self, out):
        from Xlib import X, XK, display
        from Xlib.ext import xtest
        self.X, self.XK, self.xtest = X, XK, xtest
        self.display = display.Display()
        self.out = out
        self.programs = []
        atexit.register(lambda: [p.kill() for p in self.programs])

    def start(self, *command):
        self.programs.append(subprocess.Popen(command))

    def find(self, name):
        """The visible window with this title or class."""
        end = time.time() + WINDOW_WAIT
        while time.time() < end:
            queue = [self.display.screen().root]
            for window in queue:
                try:
                    queue += window.query_tree().children
                    names = [window.get_wm_name() or "", *(window.get_wm_class() or ())]
                    if (name in names and window.get_geometry().width > 300
                            and window.get_attributes().map_state == self.X.IsViewable):
                        return window
                except Exception:  # the window has closed in the meantime
                    pass
            time.sleep(0.2)
        raise SystemExit(f"error: there is no window {name}")

    def focus(self, window):
        window.set_input_focus(self.X.RevertToParent, self.X.CurrentTime)
        self.display.sync()
        time.sleep(0.2)

    def press(self, *names, hold=0.05):
        """Press keys together, such as Control_L and g, and release them."""
        codes = [self.display.keysym_to_keycode(self.XK.string_to_keysym(n)) for n in names]
        for event, order in ((self.X.KeyPress, codes), (self.X.KeyRelease, codes[::-1])):
            for code in order:
                self.xtest.fake_input(self.display, event, code)
            self.display.sync()
            time.sleep(hold)
        time.sleep(0.3)

    def click(self, x, y, button):
        self.xtest.fake_input(self.display, self.X.MotionNotify, x=x, y=y)
        self.display.sync()
        time.sleep(0.2)
        for event in (self.X.ButtonPress, self.X.ButtonRelease):
            self.xtest.fake_input(self.display, event, button)
            self.display.sync()
            time.sleep(0.1)

    def close_message(self, window):
        """What the X button of a window sends to its program."""
        from Xlib.protocol import event
        atom = self.display.intern_atom
        return event.ClientMessage(window=window, client_type=atom("WM_PROTOCOLS"),
                                   data=(32, [atom("WM_DELETE_WINDOW"), 0, 0, 0, 0]))

    def resize(self, window, width, height):
        window.configure(width=width, height=height)
        self.display.sync()
        time.sleep(1)

    def save(self, window, name):
        subprocess.run(["import", "-window", str(window.id), f"{self.out}/{name}.png"], check=True)

    def editor(self, folder, file, width, height, **settings):
        """Open a folder and a file in a new, clean editor."""
        user = Path("/tmp/editor/User")
        user.mkdir(parents=True)
        (user / "settings.json").write_text(json.dumps({
            "workbench.startupEditor": "none", "security.workspace.trust.enabled": False,
            "telemetry.telemetryLevel": "off", "update.mode": "none", "chat.disableAIFeatures": True,
            "window.commandCenter": False, "window.menuBarVisibility": "hidden",
            "workbench.layoutControl.enabled": False, "workbench.activityBar.location": "hidden",
            "workbench.secondarySideBar.defaultVisibility": "hidden",
            "workbench.statusBar.visible": False, "breadcrumbs.enabled": False,
            "editor.minimap.enabled": False, "editor.stickyScroll.enabled": False,
            "editor.fontFamily": "DejaVu Sans Mono", "explorer.compactFolders": False,
            "files.associations": {"*.gltf": "json"}, **settings}), encoding="utf-8")
        self.start("code-oss", "--no-sandbox", "--disable-gpu", "--ozone-platform=x11",
                   "--user-data-dir", str(user.parent), "--extensions-dir", "/tmp/extensions",
                   "--new-window", folder, file)
        self.find("code-oss")
        time.sleep(3)
        window = self.find("code-oss")
        self.resize(window, width, height)
        time.sleep(7)
        return window


class Terminal:
    def __init__(self, desktop, columns, rows, folder):
        self.desktop = desktop
        Path("/tmp/bashrc").write_text("PS1='$ '\nalias ls='ls --color=auto'\n", encoding="utf-8")
        options = {"linux_display_server": "x11", "font_family": "DejaVu Sans Mono", "font_size": 15,
                   "allow_remote_control": "yes", "remember_window_size": "no",
                   "initial_window_width": f"{columns}c", "initial_window_height": f"{rows}c",
                   "window_padding_width": 10, "background": "#1e1e1e", "foreground": "#d4d4d4",
                   "cursor_blink_interval": 0, "shell_integration": "disabled"}
        desktop.start("kitty", "--config", "NONE", "--title", "Terminal",
                      *[part for key, value in options.items() for part in ("-o", f"{key}={value}")],
                      "--listen-on", "unix:/tmp/terminal", "-d", str(folder),
                      "bash", "--rcfile", "/tmp/bashrc")
        self.window = desktop.find("Terminal")
        self.wait()

    def remote(self, *command):
        return subprocess.run(["kitty", "@", "--to", "unix:/tmp/terminal", *command],
                              capture_output=True, text=True).stdout

    def lines(self):
        return self.remote("get-text").rstrip("\n").split("\n")

    def wait(self, prompt="$"):
        """Wait until the prompt is back."""
        end = time.time() + 100
        while time.time() < end:
            time.sleep(0.3)
            if self.lines()[-1].strip() == prompt:
                return
        raise SystemExit("error: a command did not end:\n" + "\n".join(self.lines()))

    def type(self, command):
        self.remote("send-text", command + "\n")
        time.sleep(0.3)

    def run(self, *commands):
        for command in commands:
            self.type(command)
            self.wait()

    def save(self, name, first="", last=""):
        """Save the rows between the ones that contain these texts, or all rows in use.
        A line that is longer than the window goes on in the next row."""
        from PIL import Image, ImageChops
        time.sleep(0.3)
        # A long line takes more than one row: kitty marks its breaks with \\r
        text = self.remote("get-text", "--add-wrap-markers").rstrip("\n")
        lines = re.split(r"\r\n|\r|\n", text)
        print("\n".join(lines))
        top = next(i for i, line in enumerate(lines) if first in line)
        end = next(i for i, line in enumerate(lines) if last in line) if last else len(lines) - 1
        self.desktop.save(self.desktop.find("Terminal"), name)
        path = f"{self.desktop.out}/{name}.png"
        with Image.open(path) as image:
            image = image.convert("RGB")
        bottom = (end + 1) * CELL_HEIGHT + PADDING + (PADDING if end == len(lines) - 1 and
                                                      lines[end].strip() == "$" else 0)
        rows = image.crop((0, top * CELL_HEIGHT + (PADDING if top else 0), image.width,
                           min(image.height, bottom)))
        used = ImageChops.difference(rows, Image.new("RGB", rows.size, rows.getpixel((2, 40)))).getbbox()
        rows.crop((0, 0, min(rows.width, used[2] + PADDING), rows.height)).save(path, optimize=True)


# =============================================================================
# The pictures
# =============================================================================

def ch01(desk, project):
    terminal = Terminal(desk, 80, 28, project)
    terminal.run("g++ --version", "cmake --version", "git --version", "git status")
    terminal.save("01-versions")


def ch03(desk, project):
    terminal = Terminal(desk, 98, 8, project)
    terminal.run("git submodule status")
    terminal.save("03-submodules")
    editor = desk.editor(str(project), str(project / ".gitmodules"), 1100, 640,
                         **{"window.zoomLevel": 1})
    desk.press("Control_L", "Shift_L", "e")
    # Open the folders of the tree
    for key in ("Home Right Home Down Down Right Down Right Down Down Down Right "
                "Down Down Down Right").split():
        desk.press(key)
    desk.save(editor, "03-folders")


def ch04(desk, project):
    terminal = Terminal(desk, 110, 40, project)
    terminal.run("rm -rf build; clear", "cmake -B build -DCMAKE_BUILD_TYPE=Debug")
    terminal.save("04-configure", first="=== VizPsyche")
    terminal.run("clear", "cmake --build build -j4", "clear", "ls build/bin build/lib")
    terminal.type("./build/bin/Sandbox")
    desk.focus(desk.find("VizEngine"))
    desk.press("Escape")
    terminal.wait()
    terminal.save("04-run")


def sandbox_log(desk, project, name, title, **rows):
    terminal = Terminal(desk, 88, 34, project)
    terminal.run("cmake -B build -DCMAKE_BUILD_TYPE=Debug", "cmake --build build -j4", "clear")
    terminal.type("./build/bin/Sandbox")
    window = desk.find(title)
    time.sleep(1)
    desk.focus(window)
    desk.press("Escape")
    terminal.wait()
    terminal.save(name, **rows)


def ch05(desk, project):
    sandbox_log(desk, project, "05-log", "VizEngine")


def ch06(desk, project):
    sandbox_log(desk, project, "06-log", "VizPsyche Engine")


def ch06_error(desk, project):
    sandbox_log(desk, project, "06-gl-error", "VizPsyche Engine", first="debug output", last="others)")


def ch08(desk, project):
    # The class of the chapter, and a function that copies an object of it
    text = Path("/home/chapters/08_RAIIAndResourceManagement.md").read_text(encoding="utf-8")
    example = next(block for block in re.findall(r"```cpp\n(.*?)```", text, re.S)
                   if "// Delete copy operations" in block)
    (Path("/tmp") / "copy_test.cpp").write_text(
        "#include <glad/glad.h>\n#include <cstddef>\n\n" + example +
        "\nvoid Test(const float* data, size_t size)\n{\n    VertexBuffer a(data, size);\n"
        "    VertexBuffer b = a;\n}\n", encoding="utf-8")
    terminal = Terminal(desk, 102, 20, "/tmp")
    terminal.run(f"ln -s {project}/VizEngine .; clear",
                 "g++ -fsyntax-only copy_test.cpp -I VizEngine/include")
    terminal.save("08-copy", last="^~~")


def ch09(desk, project):
    sandbox_log(desk, project, "09-log", "VizPsyche Engine")


def ch18(desk, project):
    editor = desk.editor("/home/duck", "/home/duck/Duck.gltf", 1100, 900, **{"window.zoomLevel": 0.5})
    desk.press("Control_L", "g")
    for key in ("9", "4", "Return"):
        desk.press(key)
    desk.save(editor, "18-gltf")


def ch21(desk, project):
    terminal = Terminal(desk, 104, 38, project / "build/bin")
    terminal.type("./Sandbox")
    window = desk.find("VizPsyche Engine")
    time.sleep(2)
    desk.focus(window)
    desk.press("space")
    terminal.save("21-log", first="ImGui initialized")


def ch25(desk, project):
    terminal = Terminal(desk, 104, 40, project / "build/bin")
    terminal.type("./Sandbox")
    window = desk.find("Sandbox - VizPsyche")
    time.sleep(2)
    desk.focus(window)
    desk.press("w")
    desk.press("F1")
    desk.click(800, 500, 1)
    desk.click(800, 500, 4)  # button 4 is the scroll wheel
    desk.resize(window, 1000, 700)
    terminal.save("25-log", first="KeyPressedEvent: 87")


def ch54_tests(name):
    def take(desk, project):
        terminal = Terminal(desk, 100, 34, READER)
        terminal.run("ctest --test-dir build --output-on-failure")
        terminal.save(name, first="$ ctest", last="tests passed")
    return take


def ch54_break(desk, project):
    terminal = Terminal(desk, 112, 36, READER / "build/bin")
    terminal.type("gdb -q ./Sandbox")
    terminal.wait("(gdb)")
    terminal.type("run")
    terminal.wait("(gdb)")
    terminal.type("bt")
    terminal.wait("(gdb)")
    terminal.save("54-break", first="Program received")


def run_and_close(desk, terminal, command, title):
    terminal.type(command)
    window = desk.find(title)
    time.sleep(2)
    window.send_event(desk.close_message(window))
    desk.display.sync()
    terminal.wait()


def ch55_before(desk, project):
    terminal = Terminal(desk, 130, 40, READER)
    terminal.run("./build/bin/Sandbox")
    terminal.save("55-start-before", first="error] Failed to load texture", last="Exception in engine loop")


def ch55_after(desk, project):
    terminal = Terminal(desk, 112, 20, READER)
    run_and_close(desk, terminal, './build/bin/Sandbox | grep -E "Log file|Duck|error"', "Sandbox - VizPsyche")
    terminal.save("55-start-after")


def ch55_user_folder(desk, project):
    shutil.rmtree("/home/reader/.local/share/VizPsyche", ignore_errors=True)
    terminal = Terminal(desk, 80, 40, READER)
    run_and_close(desk, terminal, "./build/bin/Sandbox", "Sandbox - VizPsyche")
    run_and_close(desk, terminal, "../MyGame/build/bin/MyGame", "My Game")
    terminal.run("clear", "ls -R ~/.local/share/VizPsyche")
    terminal.save("55-user-folder")


def ch55b_broken(desk, project):
    folder = Path("/home/reader/.local/share/VizPsyche/Sandbox")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    (folder / "Sandbox.settings.json").write_text(
        '{\n  "window": { "width": "wide", "height": 720.5, "vsync": "yes" },\n'
        '  "graphics": { "path": "Raytracing", "level": "Custom", "ssaoSamples": 1000 }\n}\n')
    terminal = Terminal(desk, 118, 40, folder)
    start = '~/dev/VizPsyche/build/bin/Sandbox | grep -i settings'
    terminal.run("cat Sandbox.settings.json")
    run_and_close(desk, terminal, start, "Sandbox - VizPsyche")
    terminal.run("""echo '{ "window": ' > Sandbox.settings.json""")
    run_and_close(desk, terminal, start, "Sandbox - VizPsyche")
    terminal.run("ls")
    terminal.save("55b-broken")


def ch56_twice(desk, project):
    terminal = Terminal(desk, 118, 20, READER)
    run_and_close(desk, terminal, "./build/bin/Sandbox | grep -i WaterBottle", "Sandbox - VizPsyche")
    terminal.save("56-twice")


def ch57_log(desk, project):
    shader = READER / "VizEngine/src/resources/shaders/defaultlit.shader"
    text = shader.read_text(encoding="utf-8")
    terminal = Terminal(desk, 112, 30, READER)
    terminal.type("./build/bin/Sandbox")
    window = desk.find("Sandbox - VizPsyche")
    time.sleep(3)
    shader.write_text(text.replace("vec4(color, alpha)", "vec4(colour, alpha)"), encoding="utf-8")
    time.sleep(2)
    terminal.save("57-log", first="FRAGMENT Shader Error", last="keeps its old version")
    shader.write_text(text, encoding="utf-8")
    window.send_event(desk.close_message(window))
    desk.display.sync()
    terminal.wait()


def ch58_json(desk, project):
    terminal = Terminal(desk, 80, 34, READER)
    run_and_close(desk, terminal, "./build/bin/Sandbox | grep -A 28 '^{'", "Sandbox - VizPsyche")
    terminal.save("58-json")


def ch66d_crash(desk, project):
    terminal = Terminal(desk, 112, 20, READER.with_name("MyGame"))
    for _ in range(2):  # the first run fills the shader cache of the driver, with many lines in the log
        run_and_close(desk, terminal, "./build/bin/Player build/bin/MyGame.paths.json", "My Game")
    terminal.run("echo $?")
    terminal.save("66d-crash", first="SceneRenderer created")


def ch66d_usage(desk, project):
    terminal = Terminal(desk, 112, 30, READER)
    terminal.run("./build/bin/Player", "./build/bin/Player build/bin/WrongGame.paths.json | grep -A2 error")
    terminal.save("66d-usage")


def ch66e_log(desk, project):
    outside = replay.outside(project) / "MyGame"  # where it was built. The sandbox sees it there too
    paths = outside / "build/bin/MyGame.paths.json"
    text = paths.read_text(encoding="utf-8")
    paths.write_text(text.replace(str(outside), str(READER.with_name("MyGame")))  # the log prints them
                     .replace(str(project), str(READER)), encoding="utf-8")
    game = outside / "src/MyGame.cpp"
    code = game.read_text(encoding="utf-8")
    terminal = Terminal(desk, 112, 40, READER.with_name("MyGame"))
    terminal.type("./build/bin/Player build/bin/MyGame.paths.json")
    window = desk.find("My Game")
    time.sleep(3)
    game.write_text(code.replace("float Height = 0.5f;", "float Height = 1.0f;"), encoding="utf-8")
    subprocess.run(["cmake", "--build", str(outside / "build"), "--target", "MyGame"], check=True)
    time.sleep(2)
    terminal.save("66e-log", first="There is a new version", last="Loaded 5 entities")
    game.write_text(code, encoding="utf-8")
    paths.write_text(text, encoding="utf-8")
    window.send_event(desk.close_message(window))
    desk.display.sync()
    terminal.wait()


def ch68_package(desk, project):
    terminal = Terminal(desk, 90, 34, READER.parent)
    terminal.run("ls VizPsycheEngine", "cd VizPsycheEngine", "ls bin lib share/vizpsyche/resources lib/cmake/VizPsyche",
                 "ls include include/VizEngine")
    terminal.save("68-package")


def ch73f_release(desk, project):
    terminal = Terminal(desk, 112, 24, READER / "build/release/out")
    terminal.run("du -h *", "cat SHA256SUMS")
    terminal.save("73f-release")


def ch68_refused(desk, project):
    terminal = Terminal(desk, 112, 34, READER.with_name("DuckDuckRun"))
    terminal.run("cmake -B build-clang -DCMAKE_PREFIX_PATH=../VizPsycheEngine -DCMAKE_CXX_COMPILER=clang++")
    terminal.save("68-refused", first="CMake Error", last="Choose another one")


def ch68_editor(desk, project):
    folder = READER.with_name("DuckDuckRun")
    paths = replay.outside(project) / "DuckDuckRun/build/DuckDuckRun.paths.json"
    terminal = Terminal(desk, 112, 34, folder)
    settings = Path("/home/reader/.local/share/VizPsyche/Editor/Editor.settings.json")
    shutil.rmtree(settings.parent, ignore_errors=True)  # the editor remembers its last view
    settings.parent.mkdir(parents=True)
    for picture in (False, True):  # the first run makes the cache of the driver
        settings.write_text('{ "window": { "width": 1180, "height": 720, "maximized": false } }', encoding="utf-8")
        terminal.type(f"{READER.with_name(replay.PACKAGE)}/bin/Editor {paths}")
        window = desk.find("level1 - DuckDuckRun - VizPsyche Editor")
        time.sleep(4)
        if picture:
            for _ in range(13):  # the wheel, away from the floor
                desk.click(800, 400, 5)
            time.sleep(3)
            desk.save(window, "68-editor")
        window.send_event(desk.close_message(window))
        desk.display.sync()
        terminal.wait()


# Pictures, chapter of the code (or a State, for a heading inside of it), temporary changes, function
SESSIONS = [
    (["01-versions"], "1", (), ch01),
    (["03-submodules", "03-folders"], "3", (), ch03),
    (["04-configure", "04-run"], "4", (), ch04),
    (["05-log"], "5", (), ch05),
    (["06-log"], "6", (), ch06),
    (["06-gl-error"], "6", (
        (APPLICATION, "        // Main loop\n", "        glEnable(GL_TRIANGLES);\n\n        // Main loop\n"),), ch06_error),
    (["08-copy"], "8", (), ch08),
    (["09-log"], "9", (), ch09),
    (["18-gltf"], "18", (), ch18),
    (["21-log"], "21", (
        (APPLICATION, "window.ProcessInput();\n", """window.ProcessInput();
            if (Input::IsKeyPressed(KeyCode::Space)) VP_CORE_INFO("Space: pressed");
            if (Input::IsKeyHeld(KeyCode::Space)) VP_CORE_TRACE("Space: held");
            if (Input::IsKeyReleased(KeyCode::Space)) VP_CORE_INFO("Space: released");
"""),), ch21),
    (["25-log"], "25", (
        (SANDBOX, "VizEngine::EventDispatcher dispatcher(e);",
         'VP_TRACE("{}", e.ToString());\n\t\tVizEngine::EventDispatcher dispatcher(e);'),), ch25),
    (["54-tests-pass"], "54", (), ch54_tests("54-tests-pass")),
    (["54-tests-fail"], "54", (
        ("VizEngine/src/VizEngine/Core/Scene.cpp",
         "world.Matrix = m_Registry.get<WorldTransform>(parent).Matrix * world.Matrix;",
         "world.Matrix = world.Matrix * m_Registry.get<WorldTransform>(parent).Matrix;"),),
     ch54_tests("54-tests-fail")),
    (["54-break"], "54", (
        ("VizEngine/src/VizEngine/Renderer/SceneRenderer.cpp", "\t\tm_LightManager->Collect(scene);\n",
         "\t\tglEnable(GL_TRIANGLES);\n\t\tm_LightManager->Collect(scene);\n"),
        (SANDBOX, "\tconfig.Height = 720;\n",
         "\tconfig.Height = 720;\n\tconfig.BreakOnGraphicsError = true;\n")), ch54_break),
    (["55-start-before"], "54", (), ch55_before),
    (["55-start-after"], "55", (), ch55_after),
    (["55-user-folder"], "55", (), ch55_user_folder),
    (["55b-broken"], "55b", (), ch55b_broken),
    (["56-twice"], "55b", (
        (SANDBOX, "\t\tauto bottleModel = ", '\t\tauto second = VizEngine::Model::LoadFromFile("assets/gltf-samples/Models/'
         'WaterBottle/glTF-Binary/WaterBottle.glb");\n\t\tauto bottleModel = '),), ch56_twice),
    (["57-log"], "57", (), ch57_log),
    (["58-json"], "58", (
        (SANDBOX, """(pyramidEntity).Surface = GetMaterial("sandstone");
""", """(pyramidEntity).Surface = GetMaterial("sandstone");
		VP_INFO("\\n{}", VizEngine::ToJson(registry, pyramidEntity));
"""),), ch58_json),
    (["66d-crash"], State("66d", "## Step 6"), (), ch66d_crash),
    (["66d-usage"], "66d", (), ch66d_usage),
    (["66e-log"], "66e", (), ch66e_log),
    (["68-package"], "68", (), ch68_package),
    (["68-refused"], "68", (), ch68_refused),
    (["68-editor"], "68", (), ch68_editor),
    (["73f-release"], "73f", (), ch73f_release),
]


# =============================================================================
# Outside: the reader's folder, and the private desktop
# =============================================================================

def git(project, *command):
    env = dict(os.environ, HOME=str(project.parents[1]), GIT_CONFIG_NOSYSTEM="1",
               XDG_CONFIG_HOME=str(project.parents[1] / ".config"))
    subprocess.run(["git", "-c", "protocol.file.allow=always", "-c", "user.name=Reader",
                    "-c", "user.email=reader@example.com", "-c", "init.defaultBranch=main",
                    "-c", "advice.detachedHead=false", *command],
                   cwd=project, env=env, check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)


def write_project(project, tree, engine):
    """The tree as a Git repository. The submodules are copies of the ones of the engine."""
    if not (project / ".git").exists():
        project.mkdir(parents=True)
        git(project, "init")
    modules = {path: value for path, value in tree.items() if isinstance(value, Path) and value.is_dir()}
    for item in sorted(project.rglob("*")):
        path = item.relative_to(project).as_posix()
        if (item.is_file() and path not in tree and path != ".gitmodules"
                and not path.startswith((".git/", "build/", "VizEngine/vendor/"))):
            item.unlink()
    for path, value in tree.items():
        if path in modules:
            continue
        data = value.read_bytes() if isinstance(value, Path) else value.encode()
        item = project / path
        item.parent.mkdir(parents=True, exist_ok=True)
        if not item.exists() or item.read_bytes() != data:
            item.write_bytes(data)
    known = subprocess.run(["git", "config", "-f", ".gitmodules", "--get-regexp", r"\.url$"],
                           cwd=engine, capture_output=True, text=True, check=True).stdout
    urls = {line.split()[0][10:-4]: line.split()[1] for line in known.splitlines()}
    for path, source in modules.items():
        if (project / path).exists():
            continue
        url = urls[path].removesuffix(".git") + ".git"
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, capture_output=True,
                                text=True, check=True).stdout.strip()
        git(project, "-c", f"url.file://{source}.insteadOf={url}", "submodule", "add", url, path)
        git(project / path, "checkout", commit)
    if tree and "VizEngine/src/glad.c" in tree:  # empty folders of Chapter 3
        for folder in ("VizEngine/src/VizEngine", "Sandbox/src"):
            (project / folder).mkdir(parents=True, exist_ok=True)
    git(project, "add", ".")
    git(project, "commit", "--allow-empty", "-m", "Reader's code")


def open_desktop(names, home, out, project, engine, script="terminal.py", binds=()):
    """Run a script of this folder again on a private desktop, for one session."""
    runtime = f"/run/user/{os.getuid()}"
    duck = engine / "Sandbox/assets/gltf-samples/Models/Duck/glTF"
    kwin = home / ".config/kwinrc"
    kwin.parent.mkdir(parents=True, exist_ok=True)
    kwin.write_text("[Xwayland]\nXwaylandEisNoPrompt=true\n", encoding="utf-8")  # allow the key presses
    environment = {"PATH": "/usr/bin", "HOME": "/home/reader", "USER": "reader", "LANG": "C.UTF-8",
                   "XDG_RUNTIME_DIR": runtime}
    inside = (f"/usr/bin/env -u WAYLAND_DISPLAY XDG_SESSION_TYPE=x11 /usr/bin/python3 -B "
              f"/home/tool/{script} --inside {names[0]} --out {out} --project {project}")
    command = ["bwrap", "--dev-bind", "/", "/", "--tmpfs", "/home", "--tmpfs", "/tmp",
               "--perms", "1777", "--dir", "/tmp/.X11-unix",
               "--perms", "0700", "--tmpfs", runtime,
               "--bind", str(home), "/home/reader", "--ro-bind", str(TOOL), "/home/tool",
               "--ro-bind", str(TOOL.parent / "chapters"), "/home/chapters",
               "--ro-bind", str(duck), "/home/duck", *binds, "--bind", str(out), str(out),
               "--unshare-pid", "--unshare-ipc", "--proc", "/proc", "--die-with-parent",
               "--chdir", "/home/reader", "--clearenv",
               *[part for item in environment.items() for part in ("--setenv", *item)],
               "dbus-run-session", "--", "kwin_wayland", "--virtual", "--width", "1600",
               "--height", "1000", "--no-lockscreen", "--no-global-shortcuts", "--xwayland",
               "--socket", "book", "--exit-with-session", inside]
    log = out / "logs" / f"{names[0]}.log"
    with open(log, "w", encoding="utf-8") as file:
        subprocess.run(command, stdin=subprocess.DEVNULL, stdout=file, stderr=file, timeout=300)
    missing = [n for n in names if not (out / "images" / f"{n}.png").exists()]
    if missing:
        raise SystemExit(f"error: no picture {', '.join(missing)}, see {log}")


def main():
    parser = argparse.ArgumentParser(description="Take the pictures of terminals and editors.")
    parser.add_argument("--only", metavar="LIST", help="names of single pictures, such as 05-log")
    parser.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "vizpsyche-terminal",
                        help="output folder, outside the repositories (default: %(default)s)")
    parser.add_argument("--copy", action="store_true",
                        help="copy pictures taken earlier from --out to images/, and take none")
    parser.add_argument("--list", action="store_true", help="list the pictures and stop")
    parser.add_argument("--engine", type=Path,
                        help="engine repository (default: the one that contains this book)")
    parser.add_argument("--inside", help=argparse.SUPPRESS)
    parser.add_argument("--project", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.inside:
        take = next(s[3] for s in SESSIONS if args.inside in s[0])
        take(Desktop(args.out / "images"), args.project)
        return 0

    only = args.only.split(",") if args.only else [n for s in SESSIONS for n in s[0]]
    unknown = set(only) - {n for s in SESSIONS for n in s[0]}
    if unknown:
        parser.error("no picture for: " + ", ".join(sorted(unknown)))
    if args.list:
        for names, chapter, changes, _ in SESSIONS:
            for name in names:
                place = f"{chapter.chapter}, before {chapter.until}" if isinstance(chapter, State) else chapter
                print(f"{name:28} Chapter {place}" + (", with a temporary change" if changes else ""))
        return 0
    engine = (args.engine or replay.BOOK.parents[2]).resolve()
    out = replay.prepare_output(args.out, [engine, replay.BOOK])
    (out / "images").mkdir(exist_ok=True)
    if args.copy:
        for name in only:
            (replay.BOOK / "images" / f"{name}.png").write_bytes(
                (out / "images" / f"{name}.png").read_bytes())
            print(f"images/{name}.png")
        return 0

    home = out / "home"
    for names, chapter, changes, _ in SESSIONS:
        if not set(names) & set(only):
            continue
        for name in names:
            (out / "images" / f"{name}.png").unlink(missing_ok=True)
        state = chapter if isinstance(chapter, State) else State(chapter)
        chapter = state.chapter
        folder = out / (f"ch{chapter}" + ("-inside" if state.until else ""))
        tree = readers_tree(state, engine)
        for path, old, new in changes:
            Copy(tree).change(path, old, new)
        # Debuggers and tests print where the code is. Show the reader's folder, not ours
        # Only the tests of Chapter 54 print __FILE__. A test of Chapter 66e opens this file, so there it stays
        kind = "file" if chapter == "54" else "debug"
        os.environ["CXXFLAGS"] = f"-f{kind}-prefix-map={folder}={READER}"
        project = Path("/home/reader") / PROJECT
        number = int(re.match(r"\d+", chapter)[0])
        if number < 10:
            write_project(home / PROJECT, tree, engine)
        else:  # the commands show no path here, so a plain build will do
            home.mkdir(exist_ok=True)
            project = folder
            if chapter != "18":  # that picture shows only a file
                book = replay.Replay(engine)
                book.tree = tree
                book.write(project)
                result, detail = replay.build(chapter, project, out / "logs" / f"ch{chapter}.log", 8, False)
                if result != "ok" and names != ["54-tests-fail"]:  # that one has to fail
                    raise SystemExit(f"error: Chapter {chapter} does not build: {detail}")
        binds = ()
        if number >= 54:
            (home / PROJECT).mkdir(parents=True, exist_ok=True)
            binds = ("--bind", str(project), str(READER))
            for other in sorted(replay.outside(project).glob("*")):  # projects beside the repository
                (home / PROJECT).with_name(other.name).mkdir(exist_ok=True)
                binds += ("--bind", str(other), str(READER.with_name(other.name)))
        if chapter == "66e":  # the game is built in there, and CMake looks for the libraries behind our links
            binds += ("--ro-bind", str(engine / "VizEngine"), str(engine / "VizEngine"))
        if chapter == "68":  # the models and textures of the game are links too
            binds += ("--ro-bind", str(engine / "Sandbox/assets"), str(engine / "Sandbox/assets"))
        if chapter == "73f":  # Packaging/Package.cmake has made them, in the engine repository
            (project / "build/release/out").mkdir(parents=True, exist_ok=True)
            binds += ("--ro-bind", str(engine / "build/release/out"), str(READER / "build/release/out"))
        open_desktop(names, home, out, project, engine, binds=binds)
        for name in names:
            size = (out / "images" / f"{name}.png").stat().st_size / 1024
            print(f"{out / 'images' / name}.png  {size:.0f} KB", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
