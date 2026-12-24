#!/usr/bin/env python3
"""Take the pictures of the book from the reader's own program.

The tool rebuilds the reader's code with replay.py, adds capture code to that
copy, builds it, runs it once per picture in a hidden window, and writes PNG
files. The repositories are only read, except images/ with --copy.

    python build/capture.py --list
    python build/capture.py 17 29                 # all pictures of two chapters
    python build/capture.py 29 --only 29-pcf      # one picture
    python build/capture.py 17 29 --copy          # copy them to images/ once you like them

To add a picture, add a Shot to SHOTS below. Two pictures that share a View line
up exactly, so use that for a before and after pair. A Shot belongs to a State:
the reader's code at the end of a chapter, or at a heading inside it, with a
temporary change if the chapter has no such state. Say so in the caption then.
"""
import argparse
import math
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

import replay

WIDTH, HEIGHT = 960, 720   # every picture of the window has this size
FRAME = 5                  # the frame that is saved: ImGui needs a few to place its windows
MAX_KB = 900               # warn above this size

APPLICATION = "VizEngine/src/VizEngine/Application.cpp"  # draws the scene before Chapter 23
SANDBOX = "Sandbox/src/SandboxApp.cpp"                   # draws the scene from Chapter 23 on
WINDOW = "VizEngine/src/VizEngine/OpenGL/GLFWManager.cpp"
WINDOW_HEADER = "VizEngine/src/VizEngine/OpenGL/GLFWManager.h"
GUI = "VizEngine/src/VizEngine/GUI/UIManager.cpp"
ENGINE = "VizEngine/src/VizEngine/Engine.cpp"
LIT_SHADER = "VizEngine/src/resources/shaders/defaultlit.shader"


@dataclass(frozen=True)
class State:
    """The reader's code that a picture is taken from."""
    chapter: str
    until: str = ""     # stop before this heading of the chapter, such as "## Step 7"
    changes: tuple = ()  # temporary changes: (path, old text, new text)
    setup: str = ""     # C++ that runs before every frame, for all pictures of this state


@dataclass(frozen=True)
class View:
    position: tuple
    target: tuple       # the point in the middle of the picture
    fov: float = 45.0   # degrees


@dataclass(frozen=True)
class Shot:
    name: str           # NN-short-name, also the file name
    state: State
    view: View
    setup: str = ""     # C++ that runs before every frame, after the setup of the state
    panels: dict = field(default_factory=dict)  # ImGui windows to show: name: (x, y, width, height)
    texture: str = ""   # C++ expression with a texture ID: save that texture, up to the picture size, not the window


# =============================================================================
# The pictures. The C++ uses the names of the reader's code: `scene` and `camera`
# before Chapter 23, `m_Scene` and `m_Camera` after it.
# =============================================================================

# ---- Chapter 17 ----

TURN_17 = "for (size_t i = 1; i < scene.Size(); i++) scene[i].ObjectTransform.Rotation.y = -0.5f;"
CH16 = State("16", setup=TURN_17)
CH17 = State("17", setup=TURN_17)
FRONT_17 = View((0.0, 2.6, -8.5), (0.0, 0.43, 0.0))
# The light travels along +Z, so the highlight is only visible from the other side of the cube
CUBE_TOP = View((1.06, 4.89, 1.17), (2.6, 1.0, -0.6))
INSPECTOR = {"Inspector": (12, 12, 330, 260)}

# ---- Chapter 29 ----

TURN_29 = "for (size_t i = 1; i < m_Scene.Size(); i++) m_Scene[i].ObjectTransform.Rotation.y = -0.5f;"
BIAS = "float bias = max(0.005 * (1.0 - dot(normal, lightDir)), 0.001);"
CH28 = State("28", setup=TURN_29)
CH29_STEP5 = State("29", until="## Step 6", setup=TURN_29)
CH29_NO_BIAS = State("29", until="## Step 6", setup=TURN_29,
                     changes=((LIT_SHADER, BIAS, "float bias = 0.0;"),))
CH29_STEP6 = State("29", until="## Step 7", setup=TURN_29)
CH29 = State("29", setup=TURN_29)
SCENE_29 = View((-2.5, 6.2, -6.4), (0.0, -0.2, 1.1))
ACNE_29 = View((1.3, 2.6, -2.4), (0.4, 0.4, 2.6), 40.0)
EDGE_29 = View((0.0, 2.6, 0.2), (0.05, 0.62, 2.5), 16.0)
PANEL_29 = View((3.0, 6.0, -9.5), (2.9, 0.3, 1.0))  # leaves room for the panel on the left

# ---- Chapter 34 ----

# The outline of the selected ground (Chapter 32) would cross the picture
NO_OUTLINE = " m_EnableOutlines = false;"
CH34 = State("34", setup=TURN_29 + NO_OUTLINE)
BUMPS_34 = View((4.6, 1.9, -3.9), (2.9, 0.0, 0.0), 40.0)  # next to the glass pane, not through it

SHOTS = [
    Shot("17-unlit", CH16, FRONT_17),
    Shot("17-lit", CH17, FRONT_17),
    Shot("17-roughness-low", CH17, CUBE_TOP, "scene[2].Roughness = 0.0f;", INSPECTOR),
    Shot("17-roughness-high", CH17, CUBE_TOP, "scene[2].Roughness = 0.6f;", INSPECTOR),

    Shot("29-no-shadows", CH28, SCENE_29),
    Shot("29-shadows", CH29_STEP5, SCENE_29),
    Shot("29-acne", CH29_NO_BIAS, ACNE_29),
    Shot("29-acne-fixed", CH29_STEP6, ACNE_29),
    Shot("29-hard-edge", CH29_STEP6, EDGE_29),
    Shot("29-pcf", CH29, EDGE_29),
    Shot("29-shadow-map", CH29, PANEL_29, "m_ShowShadowMap = true;",
         {"Shadow Map Debug": (20, 20, 360, 420)}),

    Shot("34-normal-maps-off", CH34, BUMPS_34, "m_EnableNormalMaps = false;"),
    Shot("34-normal-maps-on", CH34, BUMPS_34),
    Shot("34-wicker-color", CH34, BUMPS_34, texture="m_Wicker.BaseColorTexture->GetID()"),
    Shot("34-wicker-normal", CH34, BUMPS_34, texture="m_Wicker.NormalTexture->GetID()"),
]

# =============================================================================
# Capture code, added to the copy of the reader's code
# =============================================================================

CAPTURE_CPP = """
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace VizEngine
{
    static unsigned int s_CaptureTexture = 0;
    void CaptureTexture(unsigned int id) { s_CaptureTexture = id; }

    // Runs before every buffer swap. Saves one frame as a PPM file, then closes the window.
    static void CaptureFrame(GLFWwindow* window)
    {
        static int frame = 0;
        const char* path = std::getenv("CAPTURE_FILE");
        if (!path || ++frame != @FRAME@) return;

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
        if (FILE* file = std::fopen(path, "wb"))
        {
            std::fprintf(file, "P6 %d %d 255\\n", width, height);
            std::fwrite(pixels.data(), 1, pixels.size(), file);
            std::fclose(file);
        }
        glfwSetWindowShouldClose(window, GLFW_TRUE);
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
                if (!wanted || std::string(wanted).find(owner) == std::string::npos)
                    list->CmdBuffer.resize(0);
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
        view = shot.view
        x, y, z = (t - p for t, p in zip(view.target, view.position))
        pitch, yaw = math.atan2(y, math.hypot(x, z)), math.atan2(x, z)
        code += [f'if (captureShot == "{shot.name}")', '{',
                 f'{camera}.SetPosition(glm::vec3({", ".join(map(cpp, view.position))}));',
                 f'{camera}.SetRotation({cpp(pitch)}, {cpp(yaw)});',
                 f'{camera}.SetFOV({cpp(view.fov)});',
                 f'{camera}.SetAspectRatio({cpp(WIDTH)} / {cpp(HEIGHT)});',
                 shot.setup,
                 f'VizEngine::CaptureTexture({shot.texture});' if shot.texture else '', '}']
    return "\n".join(filter(None, code + ['}'])) + "\n"


def add_capture_code(tree, state, shots):
    copy = Copy(tree)
    for path, old, new in state.changes:
        copy.change(path, old, new)

    # A hidden window, saved just before it swaps its buffers
    copy.before(WINDOW, "m_Window = glfwCreateWindow(",
                "glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);\n        ")
    copy.after(WINDOW, '#include "GLFWManager.h"\n',
               '#include "VizEngine/Core.h"\n'
               'namespace VizEngine { VizEngine_API void CaptureTexture(unsigned int id); }\n'
               + CAPTURE_CPP.replace("@FRAME@", str(FRAME)))
    copy.before(WINDOW, "glfwSwapBuffers(m_Window);", "CaptureFrame(m_Window);\n        ")
    if GUI in tree:
        copy.after(GUI, '#include "UIManager.h"\n', "#include <cstdlib>\n#include <string>\n")
        copy.after(GUI, "ImGui::Render();", PANELS_CPP)

    # The size, a fixed time step, and the settings of each picture
    declare = ("#include <cstdlib>\n#include <string>\n"
               "namespace VizEngine { VizEngine_API void CaptureTexture(unsigned int id); }\n")
    if SANDBOX in tree and "void OnRender() override" in tree[SANDBOX]:
        copy.after(SANDBOX, "#include <VizEngine.h>\n", declare)
        for name, size in (("Width", WIDTH), ("Height", HEIGHT)):
            copy.change(SANDBOX, rf"config\.{name} = \d+;", f"config.{name} = {size};", regex=True)
            copy.change(SANDBOX, rf"int m_Window{name} = \d+;", f"int m_Window{name} = {size};",
                        regex=True)
        copy.change(ENGINE, "m_DeltaTime = static_cast<float>(currentTime - prevTime);",
                    "m_DeltaTime = 1.0f / 60.0f;")
        copy.change(SANDBOX, r"void OnRender\(\) override\s*\{\n",
                    lambda m: m[0] + shot_code(state, shots, "m_Camera"), regex=True)
    else:
        copy.after(APPLICATION, '#include "Log.h"\n', '#include "Core.h"\n' + declare)
        for name, size in (("Width", WIDTH), ("Height", HEIGHT)):
            copy.change(APPLICATION, rf"int window{name} = \d+;", f"int window{name} = {size};",
                        regex=True)
        copy.change(APPLICATION, "float deltaTime = static_cast<float>(currentTime - prevTime);",
                    "float deltaTime = 1.0f / 60.0f;")
        copy.before(APPLICATION, "// Clear the screen", shot_code(state, shots, "camera"))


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


def take(shot, program, target):
    """Run the program for one picture. Returns the size of the PNG file in KB."""
    ini = "".join(f"[Window][{name}]\nPos={x},{y}\nSize={w},{h}\nCollapsed=0\n\n"
                  for name, (x, y, w, h) in shot.panels.items())
    (program.parent / "imgui.ini").write_text(ini, encoding="utf-8")
    raw = target.with_suffix(".ppm")
    raw.unlink(missing_ok=True)
    env = dict(os.environ, CAPTURE_SHOT=shot.name, CAPTURE_FILE=str(raw),
               CAPTURE_PANELS="|" + "|".join(shot.panels) + "|")
    result = subprocess.run([str(program)], cwd=program.parent, env=env, timeout=60,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    target.with_suffix(".log").write_text(result.stdout, encoding="utf-8")
    if result.returncode or not raw.exists():
        raise SystemExit(f"error: no picture, see {target.with_suffix('.log')}")
    with Image.open(raw) as image:
        picture = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)  # OpenGL starts at the bottom
    raw.unlink()
    if not shot.texture and picture.size != (WIDTH, HEIGHT):
        raise SystemExit(f"error: {shot.name} is {picture.width}x{picture.height}, "
                         f"not {WIDTH}x{HEIGHT}. Is the display scaled?")
    picture.crop((0, 0, min(WIDTH, picture.width), min(HEIGHT, picture.height))).save(target, optimize=True)
    return target.stat().st_size / 1024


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
    shots = [s for s in SHOTS
             if (not chapters or replay.chapter_id(s.name.split("-")[0]) in chapters)
             and (not only or s.name in only)]
    unknown = (set(only) - {s.name for s in shots}) | (
        set(chapters) - {replay.chapter_id(s.name.split("-")[0]) for s in SHOTS})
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
        tree = readers_tree(state, args.engine.resolve())
        add_capture_code(tree, state, chosen)
        book = replay.Replay(args.engine.resolve())
        book.tree = tree
        folder = out / f"ch{number}"
        book.write(folder)
        result, detail = replay.build(state.chapter, folder, out / "logs" / f"ch{number}.log",
                                      args.jobs, False)
        print(f"Chapter {state.chapter} {state.until and 'before ' + state.until}: "
              f"build {result} {detail}")
        if result != "ok":
            return 1
        for shot in chosen:
            size = take(shot, folder / "build" / "bin" / "Sandbox", pictures / f"{shot.name}.png")
            print(f"  {pictures / shot.name}.png  {size:.0f} KB"
                  + (f"  larger than {MAX_KB} KB" if size > MAX_KB else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
