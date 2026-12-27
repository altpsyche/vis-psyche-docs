#!/usr/bin/env python3
"""Take the RenderDoc pictures of the book: one captured frame of the reader's own program.

The program comes from capture.py, and RenderDoc runs on the private desktop of terminal.py.

    python build/frames.py --list
    python build/frames.py --only 12-draw-call      # one or more pictures
    python build/frames.py                          # all pictures
    python build/frames.py --copy                   # copy them to images/ once you like them

This needs what terminal.py needs, and RenderDoc 1.47 or later (https://renderdoc.org).
Give the folder that contains bin/qrenderdoc with --renderdoc if it is not installed.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import replay
from capture import build_program, load_shots
from shots.ch44 import LIGHT_BUFFER
from shots.ch54 import FRAMES_54
from terminal import Desktop, open_desktop

# Name of the picture: the Shot with the same scene, and the size of the window
FRAMES = {
    "07-mesh-viewer": ("02-triangle", 1200, 800),
    "12-draw-call": ("12-clear-color", 1200, 800),
    "35-instanced-call": ("35-instancing", 1200, 800),
    "43-passes": ("43-scene-renderer", 1200, 960),
    "44-light-buffer": ("44-light-buffer", 1200, 640),
    "54-events-before": ("54-events-before", 1200, 860),
    "54-events-after": ("54-events-after", 1200, 860),
    "54-resources": ("54-resources", 1200, 860),
}


def inside(name, out, program):
    """On the private desktop: open RenderDoc, and save its window."""
    shot, width, height = FRAMES[name]
    settings = Path.home() / ".local/share/qrenderdoc/UI.config"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps({
        "rdocConfigData": 1, "UIStyle": "RDDark", "Tips_HasSeenFirst": True,
        "Analytics_TotalOptOut": True, "CheckUpdate_AllowChecks": False}), encoding="utf-8")
    folder = Path("/tmp/frame")
    folder.mkdir()
    os.environ.update(FRAME_FOLDER=str(folder), FRAME_PROGRAM=str(program), FRAME_PICTURE=name,
                      CAPTURE_SHOT=shot, QT_QPA_PLATFORM="xcb")
    desk = Desktop(out / "images")
    desk.start("/home/renderdoc/bin/qrenderdoc", "--ui-python", "/home/tool/renderdoc_ui.py")
    end = time.time() + 60
    while not (folder / "done").exists():
        if time.time() > end:
            raise SystemExit("error: RenderDoc did not finish")
        time.sleep(0.2)
    time.sleep(1)
    result = (folder / "done").read_text(encoding="utf-8")
    if result != "ok":
        raise SystemExit(result)
    window = desk.find("qrenderdoc")
    desk.resize(window, width, height)
    time.sleep(2)
    if name == "54-resources":  # the tab Inputs, which RenderDoc does not open by itself
        corner = window.translate_coords(desk.display.screen().root, 0, 0)
        desk.click(1027 - corner.x, 208 - corner.y, 1)
        time.sleep(2)
    desk.save(window, name)


def main():
    parser = argparse.ArgumentParser(description="Take the RenderDoc pictures of the book.")
    parser.add_argument("--only", metavar="LIST", help="names of single pictures, such as 12-draw-call")
    parser.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "vizpsyche-frames",
                        help="output folder, outside the repositories (default: %(default)s)")
    parser.add_argument("--copy", action="store_true",
                        help="copy pictures taken earlier from --out to images/, and take none")
    parser.add_argument("--list", action="store_true", help="list the pictures and stop")
    parser.add_argument("--renderdoc", type=Path, help="folder that contains bin/qrenderdoc")
    parser.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1),
                        help="compiler processes (default: %(default)s)")
    parser.add_argument("--engine", type=Path,
                        help="engine repository (default: the one that contains this book)")
    parser.add_argument("--inside", help=argparse.SUPPRESS)
    parser.add_argument("--project", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.inside:
        inside(args.inside, args.out, args.project)
        return 0

    only = args.only.split(",") if args.only else list(FRAMES)
    if set(only) - set(FRAMES):
        parser.error("no picture for: " + ", ".join(sorted(set(only) - set(FRAMES))))
    if args.list:
        print("\n".join(only))
        return 0
    engine = (args.engine or replay.BOOK.parents[2]).resolve()
    out = replay.prepare_output(args.out, [engine, replay.BOOK])
    (out / "images").mkdir(exist_ok=True)
    if args.copy:
        for name in only:
            shutil.copyfile(out / "images" / f"{name}.png", replay.BOOK / "images" / f"{name}.png")
            print(f"images/{name}.png")
        return 0

    installed = shutil.which("qrenderdoc")
    if not args.renderdoc and not installed:
        parser.error("RenderDoc is not installed. Give its folder with --renderdoc")
    renderdoc = args.renderdoc.resolve() if args.renderdoc else Path(installed).resolve().parents[1]
    shots = {shot.name: shot for shot in [*load_shots([]), LIGHT_BUFFER, *FRAMES_54]}
    home = out / "home"
    home.mkdir(exist_ok=True)
    for name in only:
        (out / "images" / f"{name}.png").unlink(missing_ok=True)
        shot = shots[FRAMES[name][0]]
        program = build_program(name.split("-")[0], shot.state, [shot], out, engine, args.jobs)[0]
        open_desktop([name], home, out, program, engine, "frames.py",
                     ("--ro-bind", str(renderdoc), "/home/renderdoc"))
        size = (out / "images" / f"{name}.png").stat().st_size / 1024
        print(f"{out / 'images' / name}.png  {size:.0f} KB", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
