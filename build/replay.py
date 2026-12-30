#!/usr/bin/env python3
"""Rebuild the reader's source tree from the chapters, and build it.

The tool does what a reader does: it goes through the chapters in the order of
INDEX.md and carries out every instruction on a source tree that starts empty.
The tree is kept in memory. At each requested chapter boundary it is written to
<out>/chNN, and configured and built there if --build is given.

    python build/replay.py --out /tmp/replay --to 24 --build
    python build/replay.py --out /tmp/replay --at 2,5,9-13,42b --build
    python build/replay.py --out /tmp/replay --at all --build --discard-builds

What it understands:
  **Create/Continue/Replace/Update/Modify `path`:** followed by a code block
  **Replace `Function()` in `path`:**               the block replaces one function
  **Delete these functions from `path`:**           followed by a bullet list. The same with classes
  In the `LIST` section (X subsection), add:        a CMake file list
  bash blocks                                       mv, cp, rm, sed -i 's|a|b|', git submodule add, curl

A path such as `../MyGame/src/MyGame.cpp` is outside the reader's repository (Chapter 55).
It is written to <out>/chNN-outside/MyGame, and that project is built after the engine.
If it uses the installed engine (Chapter 68), the engine is installed beside it first.

Every instruction gets one of these results:
  exact          The file has the lines the book shows.
  worked around  It does not, but a rule below found the place. Always reported.
  failed         The change is not in the tree. Always reported, exit code 1.
  left out       A decoration that is not on this computer. Always reported, no failure.

After the last chapter, the tree must be the engine. --compare lists every file that is not
the same. Only the comment at the top of a source file may differ. The code of Dune Permit (Chapter
73g) is compared too, if its repository is beside the one of the engine.

Nothing is downloaded, and nothing is written outside --out. Libraries and
binary files come from the working tree of the engine repository. Two folders are not
in Git. Sandbox/assets/gltf-samples needs the files that the chapters download from the
Khronos Group. Sandbox/assets/polyhaven has the sky of Chapter 30 and the sets of Chapters 56b, 60 and 65, and
Examples/Street/assets/polyhaven the ones of Chapter 73f: without
them everything is built, but pictures and programs show pink instead.
"""
import argparse
import concurrent.futures
import functools
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

BOOK = Path(__file__).resolve().parent.parent
MARKER = ".replay-output"

# =============================================================================
# Manual rules. Keep this short: a general rule is better.
# =============================================================================

# Files and folders that a chapter tells the reader to download in prose, not in a command.
# chapter: [(path in the reader's tree, path in the engine repository)]
DOWNLOADS = {
    "2": [
        ("include/glad/glad.h", "VizEngine/include/glad/glad.h"),
        ("include/KHR/khrplatform.h", "VizEngine/include/KHR/khrplatform.h"),
        ("src/glad.c", "VizEngine/src/VizEngine/OpenGL/glad.c"),
    ],
    "11": [
        ("VizEngine/vendor/stb_image/stb_image.h", "VizEngine/vendor/stb_image/stb_image.h"),
    ],
    # Whole folders, as links. They are not in the engine repository either: everybody downloads them once.
    # They are only decoration, see DECORATION
    **{chapter: [(f"Sandbox/assets/polyhaven/{name}", f"Sandbox/assets/polyhaven/{name}") for name in names]
       for chapter, names in {
           "56b": ("large_grey_tiles", "medieval_red_brick", "white_sandstone_bricks_03"),
           "60": ("modular_factory_facade", "modular_urban_apartments_facade"),
           "65": ("cobblestone_floor_04", "concrete_pavement", "street_lamp_01", "utility_box_01"),
       }.items()},
    # The game beside the repository has the same decoration, in a folder of its own
    "66f": [(f"../DuckDuckRun/assets/polyhaven/{name}", f"Sandbox/assets/polyhaven/{name}") for name in
            ("herringbone_parquet", "quatrefoil_jacquard_fabric", "book_encyclopedia_set_01", "chess_set",
             "baseball_01", "vintage_oil_lamp")],
    # The street is a project of its own, with copies of its sets and a new duck
    "73f": [(f"Examples/Street/assets/polyhaven/{name}",) * 2 for name in
            ("cobblestone_floor_04", "concrete_pavement", "modular_factory_facade", "modular_urban_apartments_facade",
             "rubber_duck_toy", "street_lamp_01", "utility_box_01")],
}

# Projects that the reader makes in the editor, beside the repository, and the template of each one.
# chapter: [(folder and name, template)]
PROJECTS = {
    "73g": [("DunePermit", "Empty")],
}

# Without these files the program still works, so a computer that does not have them can check the book
DECORATION = "assets/polyhaven/"

# Boundaries where the book itself says that the project does not build.
NOT_BUILDABLE = {
    "3": "the chapter says so: VizEngine/ and Sandbox/ get their CMakeLists.txt in Chapter 4",
}

# Where the files of a GitHub repository are in the engine's working tree.
OFFLINE_REPOS = {
    "vis-psyche": "",
    "vis-psyche-docs": "VizEngine/docs/vis-psyche-docs",
    "glTF-Sample-Assets": "Sandbox/assets/gltf-samples",
}

# =============================================================================
# Text helpers
# =============================================================================

GAP = {"...", "// ...", "# ..."}
FILE_ENTRY = re.compile(r"\s*(?:src|vendor|include)/\S+\.(c|cpp|h)\s*(?:#.*)?$")


def norm(line):
    """A line as it is compared: no whitespace, no NEW comment."""
    return re.sub(r"\s+", "", re.sub(r"(#|//)\s*NEW\b.*$", "", line))


def indent(line):
    return line[:len(line) - len(line.lstrip())].expandtabs(4)


def function_range(lines, name):
    """First and last line of the only definition of a function, or None."""
    found = []
    for start, line in enumerate(lines):
        if not re.match(r"\s*[\w:<>&*][\w:<>&*\s]*[\s&*]" + re.escape(name) + r"\s*\(", line):
            continue
        if re.match(r"\s*(return|else|new)\b", line):
            continue
        depth, opened = 0, False
        for end in range(start, len(lines)):
            code = re.sub(r'"(\\.|[^"\\])*"|//.*', "", lines[end])
            if not opened and ";" in code.split("{")[0]:
                break  # a declaration or a call
            opened = opened or "{" in code
            depth += code.count("{") - code.count("}")
            if opened and depth <= 0:
                found.append((start, end))
                break
    return found[0] if len(found) == 1 else None


def class_range(lines, name):
    """First and last line of the only definition of a class, or None."""
    found = [i for i, line in enumerate(lines) if re.match(rf"(class|struct) {re.escape(name)}\b[^;]*$", line)]
    if len(found) != 1:
        return None
    return found[0], next(i for i in range(found[0], len(lines)) if lines[i] == "};")


def cmake_list_range(lines, name):
    """Lines of `set(NAME` and its closing bracket, or None."""
    for start, line in enumerate(lines):
        if re.match(r"\s*set\(" + re.escape(name) + r"\s*$", line):
            for end in range(start + 1, len(lines)):
                if lines[end].strip() == ")":
                    return start, end
    return None


# =============================================================================
# Diff hunks
# =============================================================================

class Hunk:
    """The lines between two gaps of a diff block."""

    def __init__(self, first_line):
        self.first_line = first_line
        self.lines = []  # (operation, text), the operation is ' ', '+' or '-'

    def add(self, raw):
        if raw[:1] in ("+", "-", " "):
            self.lines.append((raw[0], raw[1:]))
        else:
            self.lines.append((" ", raw))  # a blank line, or a lost leading space

    def trim(self):
        while self.lines and self.lines[0][0] == " " and not self.lines[0][1].strip():
            self.lines.pop(0)
            self.first_line += 1
        while self.lines and self.lines[-1][0] == " " and not self.lines[-1][1].strip():
            self.lines.pop()

    def changes(self):
        return any(op != " " for op, _ in self.lines)

    def old(self):
        return [text for op, text in self.lines if op != "+" and norm(text)]


def split_hunks(block, first_line):
    hunks = [Hunk(first_line)]
    for number, raw in enumerate(block):
        if raw.strip() in GAP:
            hunks.append(Hunk(first_line + number + 1))
        else:
            hunks[-1].add(raw)
    for hunk in hunks:
        hunk.trim()
    return [h for h in hunks if h.lines]


def find(lines, old):
    """Every place where the old lines follow each other, blank lines ignored.

    Each place is the list of line numbers of the old lines."""
    index = [i for i, line in enumerate(lines) if norm(line)]
    have = [norm(lines[i]) for i in index]
    want = [norm(line) for line in old]
    return [index[i:i + len(want)] for i in range(len(have) - len(want) + 1)
            if have[i:i + len(want)] == want]


def choose(lines, old, places, position):
    """The place a reader would pick, and a note if there is more than one.

    The indentation counts, because the reader sees it. After that, a diff goes
    from top to bottom, so it is the first place below the previous hunk."""
    if len(places) == 1:
        return places[0], ""
    same = [p for p in places if all(indent(lines[i]) == indent(t) for i, t in zip(p, old))]
    if len(same) == 1:
        return same[0], f"matches in {len(places)} places, one of them with the same indentation"
    below = [p for p in same or places if p[0] >= position]
    return (below or same or places)[0], (f"matches in {len(places)} places, took the first one "
                                          "below the previous hunk")


def splice(lines, ops, place):
    """Apply (operation, text) pairs whose old lines are at `place`.

    Blank lines of the file that the book does not show stay where they are.
    Returns the line number after the change."""
    out, cursor, left, previous = [], place[0], list(place), " "
    for op, text in ops:
        if op == "+":
            out.append(text)
            continue
        if norm(text):
            target = left.pop(0)
            if op == " ":
                out += lines[cursor:target + 1]
            elif previous != "-":
                out += lines[cursor:target]
            cursor = target + 1
        elif cursor < len(lines) and not lines[cursor].strip():
            if op == " ":
                out.append(lines[cursor])
            cursor += 1
        previous = op
    lines[place[0]:cursor] = out
    return place[0] + len(out)


def explain(lines, old):
    """Why the old lines do not match: (missing lines, first difference)."""
    have = {norm(line) for line in lines}
    missing = [text for text in old if norm(text) not in have]
    if missing or not old:
        return missing, ""
    index = [i for i, line in enumerate(lines) if norm(line)]
    best, expected, found = -1, "", ""
    for start in range(len(index)):
        length = 0
        while (length < len(old) and start + length < len(index)
               and norm(lines[index[start + length]]) == norm(old[length])):
            length += 1
        if best < length < len(old):
            best, expected = length, old[length].strip()
            at = start + length
            found = lines[index[at]].strip() if at < len(index) else "<end of file>"
    return [], f"every line exists, but the book expects `{expected}` where the file has `{found}`"


# =============================================================================
# Replay
# =============================================================================

class Result:
    def __init__(self, chapter, line, target, status, text, missing=()):
        self.chapter, self.line, self.target = chapter, line, target
        self.status, self.text, self.missing = status, text, list(missing)


@functools.cache
def last_checkout(path):
    """The version of a submodule after the last chapter that names one."""
    index = (BOOK / "chapters/INDEX.md").read_text(encoding="utf-8")
    text = "\n".join((BOOK / "chapters" / name).read_text(encoding="utf-8")
                     for name in dict.fromkeys(re.findall(r"\((\d\w*\.md)\)", index)))
    return re.findall(rf"^git -C {re.escape(path)} checkout (\S+)", text, re.M)[-1]


class Replay:
    def __init__(self, engine):
        self.engine = engine
        # Reader's path: str for text, Path for a file or folder of the engine
        self.tree = {}
        self.results = []
        self.skipped = []  # blocks that are not instructions
        self.versions = {}  # repository: commit that the first link to it uses
        self.chapter = ""

    def report(self, line, target, status, text="", missing=()):
        self.results.append(Result(self.chapter, line, target, status, text, missing))

    # ---- Files ----

    def get(self, path):
        value = self.tree.get(path)
        return value.split("\n") if isinstance(value, str) else None

    def put(self, path, lines):
        self.tree[path] = "\n".join(lines).rstrip("\n") + "\n"

    def take(self, line, path, source):
        """Use a file or folder of the engine repository in the reader's tree."""
        source = self.engine / source
        if not source.exists() or (source.is_dir() and not any(source.iterdir())):
            self.report(line, path, "left out" if DECORATION in path else "failed",
                        f"not available offline: {path if DECORATION in path else source}")
            return
        if source.is_file():
            with open(source, "rb") as f:
                if f.read(30).startswith(b"version https://git-lfs"):
                    self.report(line, path, "failed", f"{source} is a Git LFS pointer, not the file")
                    return
        self.tree[path] = source
        self.report(line, path, "exact")

    # ---- Chapters ----

    def run_chapter(self, chapter, text):
        self.chapter = chapter
        lines = text.split("\n")
        for path, source in DOWNLOADS.get(chapter, []):
            at = next((n for n, l in enumerate(lines, 1) if Path(path).name in l), 0)
            if at:
                self.take(at, path, source)
            else:
                self.report(1, path, "failed", "the DOWNLOADS table is out of date: the chapter "
                                               "does not mention this file")

        for name, template in PROJECTS.get(chapter, []):
            start = f"VizEngine/src/resources/editor/templates/{template}/"
            files = {p[len(start):]: v for p, v in self.tree.items() if p.startswith(start)}
            for inside, text in files.items():
                if inside != "template.txt":
                    text = text.read_text(encoding="utf-8") if isinstance(text, Path) else text
                    self.tree[f"../{name}/{inside}".replace("@CODE@", name)] = \
                        text.replace("@CODE@", name).replace("@NAME@", name)
            self.report(1, f"../{name}", "exact" if files else "failed", "" if files else f"no template {template}")

        target = None  # (line, verb, function, path) that waits for its block
        lead = ""      # last text line before a block
        i = 0
        while i < len(lines):
            line, number = lines[i], i + 1
            fence = re.match(r"(`{3,})\s*(\w*)", line)
            if fence:
                end = i + 1
                while end < len(lines) and lines[end].strip() != fence[1]:
                    end += 1
                block = lines[i + 1:end]
                if self.block(target, lead, fence[2], block, number):
                    target = None
                i = end + 1
                continue
            instruction = self.instruction(line, number)
            if instruction or line.startswith("#"):
                self.unused(target)
                target = instruction
            if target and target[1] == "Delete":
                bullet = re.match(r"[-*] `(?:\w+::)?(\w+)(\(\))?`", line)
                if bullet:
                    self.delete_code(number, target[3], bullet[1], function_range if bullet[2] else class_range)
                    target = target[:2] + ("done",) + target[3:]
            if line.strip():
                lead = line
            i += 1
        self.unused(target)

    def unused(self, target):
        if target and not (target[1] == "Delete" and target[2]) and target[1] != "Listed":
            self.report(target[0], target[3], "failed", f"no code block follows `{target[1]}`")

    def instruction(self, line, number):
        match = re.match(r"\*\*(Create|Continue|Update both file lists in|Update|Modify|Replace|"
                         r"Delete these (?:functions|classes) from)(?: `(\w+)\(\)` in)? `([^`]+)`[^*]*:\*\*", line)
        if match:
            path = re.sub(r"^VizPsyche/", "", match[3])
            return number, match[1].split()[0], match[2], path
        path = re.match(r"\*\*(.*)`([\w./]+\.(?:h|cpp|c|txt|shader|glsl))`[^*]*:\*\*\s*$", line)
        if path:
            self.report(number, path[2], "failed", f"unknown instruction: {line.strip()}")
        return None

    def block(self, target, lead, language, block, number):
        """Carry out one code block. Returns True if it used the target."""
        if language in ("bash", "sh", "powershell") and not (target and target[3].endswith(".sh")):
            self.shell(block, number)
            return False
        into = re.match(r"In the `(\w+)` section \((.+?) subsection\), add:", lead)
        if into:
            self.add_to_list(number, into[1], into[2], block)
            return True
        if not target:
            if language == "diff" and self.chapter != "0":  # Chapter 0 explains the notation
                self.report(number, "?", "failed", "a diff block without a file name")
            elif language:
                self.skipped.append((self.chapter, number, language, lead.strip()))
            return False
        _, verb, function, path = target
        if language == "diff":
            self.diff(number, path, block)
        elif function:
            self.replace_function(number, path, function, block)
        elif verb == "Create":
            if path in self.tree:
                self.report(number, path, "worked around", "`Create`, but the file exists already")
            else:
                self.report(number, path, "exact")
            self.put(path, block)
        elif path not in self.tree:
            self.report(number, path, "failed", f"`{verb}`, but the file does not exist")
        elif verb == "Continue":
            self.put(path, self.get(path) + block)
            self.report(number, path, "exact")
        elif verb == "Replace" or path in (block[0] if block else ""):
            # An `Update` that starts with the path as a comment shows the complete file
            self.put(path, block)
            self.report(number, path, "exact")
        elif re.match(r"set\(\w+", block[0] if block else ""):
            self.replace_lists(number, path, block)
        else:
            self.report(number, path, "failed", f"`{verb}` with a block that is not a diff and "
                                                "does not start with the path")
        return True

    # ---- CMake file lists ----

    def replace_lists(self, number, path, block):
        """The block has complete `set(NAME ... )` lists."""
        lines = self.get(path)
        for name in re.findall(r"^set\((\w+)", "\n".join(block), re.M):
            old, new = cmake_list_range(lines, name), cmake_list_range(block, name)
            if not old or not new:
                self.report(number, path, "failed", f"list {name} not found")
                continue
            lines[old[0]:old[1] + 1] = block[new[0]:new[1] + 1]
            self.report(number, path, "exact")
        self.put(path, lines)

    def add_to_list(self, number, name, section, block):
        """Add files at the end of a subsection, which starts with a comment."""
        for path in [p for p in self.tree if p.endswith("CMakeLists.txt")]:
            lines = self.get(path)
            area = lines and cmake_list_range(lines, name)
            if area:
                break
        else:
            self.report(number, "CMakeLists.txt", "failed", f"list {name} not found")
            return
        start, end = area
        heading = next((i for i in range(start, end) if norm(lines[i]) == norm("# " + section)), None)
        if heading is None:
            self.report(number, path, "worked around",
                        f"{name} has no subsection; added at the end of the list", ["# " + section])
        else:
            end = next((i for i in range(heading + 1, end) if lines[i].strip().startswith("#")), end)
            self.report(number, path, "exact")
        lines[end:end] = block
        self.put(path, lines)

    # ---- Functions ----

    def replace_function(self, number, path, name, block):
        lines = self.get(path) or []
        area = function_range(lines, name)
        if not area:
            self.report(number, path, "failed", f"no single definition of {name}()")
            return
        lines[area[0]:area[1] + 1] = block
        self.put(path, lines)
        self.report(number, path, "exact")

    def delete_code(self, number, path, name, find_range):
        lines = self.get(path) or []
        area = find_range(lines, name)
        if not area:
            self.report(number, path, "failed", f"no single definition of {name}")
            return
        start, end = area[0], area[1] + 1
        while start and lines[start - 1].strip().startswith("//"):
            start -= 1  # the comment that describes the function
        if end < len(lines) and not lines[end].strip():
            end += 1
        del lines[start:end]
        self.put(path, lines)
        self.report(number, path, "exact")

    # ---- Diffs ----

    def diff(self, number, path, block):
        lines = self.get(path)
        if lines is None:
            self.report(number, path, "failed", "the file does not exist")
            return
        position = 0
        for hunk in split_hunks(block, number + 1):
            old = hunk.old()
            places = find(lines, old) if old else []
            if places:
                place, note = choose(lines, old, places, position)
                if hunk.changes():
                    position = splice(lines, hunk.lines, place)
                else:
                    position = place[0]
                self.report(hunk.first_line, path, "exact", note)
                continue
            missing, why = explain(lines, old)
            how = None
            if not old:
                why = "the hunk has no context lines"
            elif not hunk.changes():
                how = "the hunk only shows a position"
            elif path.endswith("CMakeLists.txt"):
                how = self.list_entries(lines, hunk)
            if not how and old:
                how, position = self.less_context(lines, hunk, position)
            text = "; ".join(t for t in (why, how) if t)
            self.report(hunk.first_line, path, "worked around" if how else "failed", text, missing)
        self.put(path, lines)

    @staticmethod
    def list_entries(lines, hunk):
        """Workaround: add file names to a list next to any neighbor that exists."""
        changed = [(op, t) for op, t in hunk.lines if op != " " and t.strip()]
        if not all(FILE_ENTRY.match(t) or t.strip().startswith("#") for _, t in changed):
            return None
        where = {norm(line): i for i, line in enumerate(lines) if norm(line)}
        if any(op == "-" and norm(t) not in where for op, t in changed):
            return None
        result = list(lines)
        anchor, waiting = None, []
        for op, text in hunk.lines:
            at = next((i for i, l in enumerate(result) if norm(l) == norm(text)), None) \
                if norm(text) else None
            if op == "+":
                if not text.strip():
                    continue
                if anchor is None:
                    waiting.append(text)
                else:
                    anchor += 1
                    result.insert(anchor, text)
            elif at is not None and op == "-":
                del result[at]
                anchor = at - 1
            elif at is not None:
                result[at:at] = waiting
                anchor, waiting = at + len(waiting), []
        if waiting:
            return None
        lines[:] = result
        return "added the files to the list by name"

    @staticmethod
    def less_context(lines, hunk, position):
        """Workaround: leave out context lines at the edges, as few as possible."""
        ops = hunk.lines
        first = next(i for i, (op, _) in enumerate(ops) if op != " ")
        last = next(i for i in reversed(range(len(ops))) if ops[i][0] != " ")
        options = sorted(((a, b) for a in range(first + 1) for b in range(len(ops) - last)), key=sum)
        for a, b in options:
            part = ops[a:len(ops) - b]
            old = [t for op, t in part if op != "+" and norm(t)]
            # A lone bracket or comment sign says nothing about the place
            if not any(len(re.sub(r"\W", "", t)) > 2 for t in old):
                continue
            places = find(lines, old)
            if len(places) == 1:
                return f"left out {a + b} context lines", splice(lines, part, places[0])
        return None, position

    # ---- Commands ----

    def shell(self, block, number):
        windows = False
        for offset, line in enumerate(block, 1):
            if line.startswith("#"):
                if re.match(r"# (Windows|Linux)", line):
                    windows = line.startswith("# Windows")
                continue
            if windows or not line.strip():
                continue
            at = number + offset
            try:
                words = shlex.split(line, comments=True)
            except ValueError:
                self.report(at, "shell", "failed", f"cannot read the command: {line}")
                continue
            self.command(at, words, line)

    def command(self, at, words, line):
        name, rest = words[0], [w for w in words[1:] if not w.startswith("-")]
        if name in ("mv", "cp"):  # {a,b} in a path means both. Several files go into one folder
            parts = [re.match(r"(.*)\{(.*)\}(.*)", w) for w in rest]
            rest = [w for m, r in zip(parts, rest) for w in ([m[1] + p + m[3] for p in m[2].split(",")] if m else [r])]
            if len(rest) > 2:
                for source in rest[:-1]:
                    self.command(at, [name, source, rest[-1] + source.split("/")[-1]], line)
                return
        if name == "mv" and len(rest) == 2:
            self.move(at, *(p.rstrip("/") for p in rest))
        elif name == "cp" and len(rest) == 2:
            target = rest[1] + Path(rest[0]).name if rest[1].endswith("/") else rest[1]
            if rest[0] in self.tree:
                self.tree[target] = self.tree[rest[0]]
                self.report(at, target, "exact")
                return
            # A file inside of a library, which the tree has as one folder (Chapter 67d)
            for folder, value in self.tree.items():
                if isinstance(value, Path) and rest[0].startswith(folder + "/") and (value / rest[0][len(folder) + 1:]).is_file():
                    self.tree[target] = value / rest[0][len(folder) + 1:]
                    self.report(at, target, "exact")
                    return
            self.report(at, rest[0], "failed", "cp: the file does not exist")
        elif name == "rm":
            for path in rest:
                # A missing path is fine: the chapters say which folders only Windows has
                for key in [k for k in self.tree if k == path or k.startswith(path + "/")]:
                    del self.tree[key]
        elif words[:2] == ["sed", "-i"] and len(words) == 4 and isinstance(self.tree.get(words[3]), str):
            _, old, new, _ = words[2].split("|")  # only s|text|text|, without patterns
            text = self.tree[words[3]]
            self.put(words[3], text.replace(old, new).split("\n"))
            self.report(at, words[3], "exact" if old in text else "failed")
        elif words[:3] == ["git", "submodule", "add"] and len(rest) >= 4:
            self.submodule(at, rest[-2], rest[-1])
        elif words[:2] == ["git", "-C"] and len(words) > 4 and words[3] == "checkout":
            self.checkout(at, words[2], words[4])
        elif name == "curl" and "-o" in words:
            url = next((w for w in words if w.startswith("http")), "")
            github = re.match(r"https://github\.com/[^/]+/([^/]+)/raw/([^/]+)/(.+)", url)
            path = words[words.index("-o") + 1]
            if github and github[1] in OFFLINE_REPOS:
                # The copy on this computer is one version of the files, so all links must name the same one
                ours = github[1].startswith("vis-psyche")
                if not ours:
                    first = self.versions.setdefault(github[1], github[2])
                    if first != github[2]:
                        self.report(at, path, "worked around", f"{github[1]}: this link uses "
                                                               f"{github[2][:9]}, the first one {first[:9]}")
                # {a,b} in the URL means one download each, and #1 in the path is that part
                braces = re.search(r"\{(.*)\}", github[3])
                for part in braces[1].split(",") if braces else [""]:
                    source = github[3].replace(braces[0], part) if braces else github[3]
                    # A commit of our own repository: a later chapter has changed this text file
                    old = self.git("-C", str(self.engine / OFFLINE_REPOS[github[1]]), "show",
                                   f"{github[2]}:{source}") if ours and \
                        re.fullmatch(r"[0-9a-f]{40}", github[2]) and not source.endswith((".png", ".ico")) else ""
                    if old:
                        self.put(path.replace("#1", part), old.split("\n"))
                        self.report(at, path.replace("#1", part), "exact")
                        continue
                    self.take(at, path.replace("#1", part),
                              Path(OFFLINE_REPOS[github[1]]) / source)
            elif url.startswith("https://dl.polyhaven.org/"):
                self.take(at, path, "Sandbox/" + DECORATION + url.rsplit("/", 1)[1])
            elif url.startswith("https://github.com/FortAwesome/"):  # Chapter 69: the engine has the same files
                self.take(at, path, path)
            else:
                self.report(at, path, "failed", f"no offline copy of {url}")
        elif name not in ("mkdir", "cd", "cmake", "ctest", "git", "sudo", "cl") and not name.startswith("."):
            self.report(at, "shell", "failed", f"unknown command: {line.strip()}")

    def move(self, at, source, target):
        keys = [k for k in self.tree if k == source or k.startswith(source + "/")]
        if not keys:
            self.report(at, source, "failed", "mv: the file does not exist")
            return
        for key in keys:
            self.tree[target + key[len(source):]] = self.tree.pop(key)
        self.report(at, target, "exact")

    def git(self, *args):
        done = subprocess.run(["git", "-C", str(self.engine), *args], text=True,
                              capture_output=True)
        return done.stdout.strip() if done.returncode == 0 else ""

    def submodule(self, at, url, path):
        self.take(at, path, path)
        ours = self.git("config", "-f", ".gitmodules", f"submodule.{path}.url")

        def repo(u):
            return re.sub(r"\.git$", "", "/".join(re.split(r"[/:]", u.rstrip("/"))[-2:])).lower()
        if ours and repo(ours) != repo(url):
            self.report(at, path, "worked around", f"the chapter uses {url}, the engine's copy "
                                                   f"is from {ours}")

    def checkout(self, at, path, version):
        want = self.git("-C", path, "rev-parse", "--verify", "-q", version + "^{commit}")
        have = self.git("-C", path, "rev-parse", "HEAD")
        if want and version != last_checkout(path):
            return  # a later chapter takes another version, and that is the one of the engine
        if not want or want != have:
            self.report(at, path, "worked around", f"the chapter uses {version} ({want[:9] or '?'}), "
                                                   f"the engine's copy is at {have[:9]}")

    # ---- Output ----

    def write(self, folder):
        """Make the folder equal to the tree. Unchanged files keep their time, so a
        second run builds only what changed. The build folder stays."""
        projects = {}
        for path, value in self.tree.items():
            if path.startswith("../"):
                _, project, inside = path.split("/", 2)
                projects.setdefault(project, {})[inside] = value
        self.write_tree(folder, {p: v for p, v in self.tree.items() if not p.startswith("../")})
        for project, tree in projects.items():
            self.write_tree(outside(folder) / project, tree)

    @staticmethod
    def write_tree(folder, tree):
        folder.mkdir(parents=True, exist_ok=True)
        root = folder.resolve()
        for current, folders, files in os.walk(folder, topdown=True, followlinks=False):
            here = Path(current)
            if here == folder and "build" in folders:
                folders.remove("build")
            for name in files + [f for f in folders if (here / f).is_symlink()]:
                item = here / name
                value = tree.get(item.relative_to(folder).as_posix())
                if value is None or item.is_symlink() != (isinstance(value, Path) and value.is_dir()):
                    item.unlink()
        for path, value in sorted(tree.items()):
            item = folder / path
            item.parent.mkdir(parents=True, exist_ok=True)
            if root not in item.parent.resolve().joinpath(item.name).parents:
                raise SystemExit(f"error: {path} would be written outside {folder}")
            if isinstance(value, Path) and value.is_dir():
                if item.is_symlink() and item.readlink() != value:
                    item.unlink()
                if not item.is_symlink():
                    item.symlink_to(value, target_is_directory=True)
                continue
            data = value.read_bytes() if isinstance(value, Path) else value.encode()
            if not item.exists() or item.read_bytes() != data:
                item.write_bytes(data)


# =============================================================================
# Comparison with the engine
# =============================================================================

COMPARED = ("CMakeLists.txt", "VizEngine", "Sandbox", "Player", "Editor", "Tests", "Examples", "Packaging")
NOT_COMPARED = ("VizEngine/vendor/", "VizEngine/docs/")


def without_head(data):
    """A source file without the comment at its top. There, the engine lists the chapters of a file."""
    lines = data.split(b"\n")
    start = next((i for i, l in enumerate(lines) if l.strip() and not l.startswith(b"//")), len(lines))
    return b"\n".join(lines[start:]).rstrip()


def compare(replay):
    """Files that are not the same in the reader's tree and in the engine repository."""
    tracked = {p for p in replay.git("ls-files", "--", *COMPARED).split("\n")
               if p and not p.startswith(NOT_COMPARED)}
    ours = {p: v for p, v in replay.tree.items()
            if p.split("/")[0] in COMPARED and not p.startswith(NOT_COMPARED)}
    different = [f"{p}  is only in the engine" for p in tracked - set(ours)]
    for path, value in ours.items():
        if isinstance(value, Path):
            continue  # taken from the engine, or a download that is not in Git
        if path not in tracked:
            different.append(f"{path}  is only in the book")
            continue
        clean = without_head if path.endswith((".h", ".cpp", ".shader", ".glsl")) else bytes.rstrip
        if clean(value.encode()) != clean((replay.engine / path).read_bytes()):
            different.append(f"{path}  is different")
    for name in (name for projects in PROJECTS.values() for name, _ in projects):
        game = replay.engine.parent / name  # it has a repository of its own
        for path in ("src/" + name + ".cpp", "assets/input.json"):
            ours = replay.tree.get(f"../{name}/{path}")
            if ours and (game / path).exists() and ours.rstrip() != (game / path).read_text(encoding="utf-8").rstrip():
                different.append(f"../{name}/{path}  is different")
    return sorted(different)


# =============================================================================
# Build
# =============================================================================

PACKAGE = "VizPsycheEngine"  # where Chapter 68 installs the engine, beside the repository


def outside(folder):
    """Where the projects are that the reader makes beside the repository."""
    return folder.with_name(folder.name + "-outside")


def build(chapter, folder, log, jobs, discard, build_type="Debug"):
    """Configure and build one boundary, and run its tests. Returns (result, detail)."""
    if chapter in NOT_BUILDABLE:
        return "skipped", NOT_BUILDABLE[chapter]
    if not (folder / "CMakeLists.txt").exists():
        return "skipped", "there is no CMakeLists.txt yet"
    options = [f"-DCMAKE_BUILD_TYPE={build_type}"]
    if "GIT_SUBMODULE" in (folder / "CMakeLists.txt").read_text(encoding="utf-8"):
        # The tree has no .git folder, so CMake would skip the update anyway
        options.append("-DGIT_SUBMODULE=OFF")
    if shutil.which("ccache"):
        options += ["-DCMAKE_C_COMPILER_LAUNCHER=ccache", "-DCMAKE_CXX_COMPILER_LAUNCHER=ccache"]
    configure = ["cmake", "-S", str(folder), "-B", str(folder / "build"), *options]
    compile_ = ["cmake", "--build", str(folder / "build"), "--parallel", str(jobs)]
    steps = [("configure", configure), ("build", compile_)]
    if (folder / "Tests/CMakeLists.txt").exists():  # from Chapter 54 on
        steps.append(("tests", ["ctest", "--test-dir", str(folder / "build"), "--output-on-failure",
                                "--no-tests=error"]))
    package = outside(folder) / PACKAGE
    for project in sorted(p.parent for p in outside(folder).glob("*/CMakeLists.txt")):  # from Chapter 55 on
        engine = f"-DVIZPSYCHE_DIR={folder}"
        if "find_package(VizPsyche" in (project / "CMakeLists.txt").read_text(encoding="utf-8"):  # from Chapter 68 on
            shutil.rmtree(package, ignore_errors=True)
            steps.append(("install", ["cmake", "--install", str(folder / "build"), "--prefix", str(package)]))
            engine = f"-DCMAKE_PREFIX_PATH={package}"
        steps.append((f"configure {project.name}", ["cmake", "-S", str(project), "-B", str(project / "build"),
                                                    engine, *options]))
        steps.append((f"build {project.name}", ["cmake", "--build", str(project / "build"),
                                                "--parallel", str(jobs)]))
    started = time.monotonic()
    with open(log, "w", encoding="utf-8") as out:
        for step, command in steps:
            out.write("$ " + shlex.join(command) + "\n")
            out.flush()
            if subprocess.run(command, stdout=out, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL).returncode:
                text = log.read_text(encoding="utf-8", errors="replace")
                errors = re.findall(r"^.*(?:\berror\b|ERROR:|CMake Error|undefined reference).*$", text, re.M)
                return "FAILED", f"{step}, see {log}\n" + "\n".join(
                    "        " + e.replace(f"{folder}/", "").strip()[:180] for e in errors[:5])
    if discard:
        for done in (folder, *outside(folder).glob("*")):
            shutil.rmtree(done / "build")
    return "ok", f"{time.monotonic() - started:.0f} s"


# =============================================================================
# Command line
# =============================================================================

def chapter_id(text):
    return text.strip().lower().lstrip("0") or "0"


def pick_boundaries(text, order):
    if text == "all":
        return list(order)
    chosen = set()
    for part in text.split(","):
        ends = [chapter_id(e) for e in part.split("-")]
        for end in ends:
            if end not in order:
                raise SystemExit(f"error: there is no chapter {end}")
        chosen.update(order[order.index(ends[0]):order.index(ends[-1]) + 1])
    return [c for c in order if c in chosen]


def prepare_output(out, protected):
    out = out.resolve()
    for repo in protected:
        repo = repo.resolve()
        if out == repo or repo in out.parents or out in repo.parents:
            raise SystemExit(f"error: --out must be outside the repositories, not {out}")
    if out.exists() and any(out.iterdir()) and not (out / MARKER).exists():
        raise SystemExit(f"error: {out} is not empty, and it is not from an earlier replay")
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).touch()
    (out / "logs").mkdir(exist_ok=True)
    return out


def folder_name(chapter):
    digits = re.match(r"\d+", chapter)[0]
    return "ch" + digits.zfill(2) + chapter[len(digits):]


def print_results(results, skipped, verbose):
    def show(title, chosen):
        if chosen:
            print(f"\n{title}")
        for r in chosen:
            print(f"  {r.chapter}:{r.line}  {r.target}" + (f"  {r.text}" if r.text else ""))
            for line in r.missing:
                print(f"        not in the file | {line.strip()}")

    show("Failed:", [r for r in results if r.status == "failed"])
    show("Left out, only decoration:", [r for r in results if r.status == "left out"])
    show("Worked around:", [r for r in results if r.status == "worked around"])
    show("Exact, but in more than one place:",
         [r for r in results if r.status == "exact" and r.text])
    if verbose:
        print("\nCode blocks without an instruction, not applied:")
        for chapter, line, language, lead in skipped:
            print(f"  {chapter}:{line}  {language}  {lead[:100]}")
    count = {s: sum(r.status == s for r in results) for s in ("exact", "worked around", "failed", "left out")}
    print(f"\nInstructions: {count['exact']} exact, {count['worked around']} worked around, "
          f"{count['failed']} failed" + (f", {count['left out']} left out" if count["left out"] else "") + f". {len(skipped)} code blocks have no instruction"
          + ("." if verbose else " (--verbose lists them)."))


def main():
    parser = argparse.ArgumentParser(
        description="Rebuild the reader's source tree from the chapters, and build it.")
    parser.add_argument("--out", type=Path, required=True,
                        help="output folder, outside the repositories; empty or from an earlier replay")
    parser.add_argument("--to", metavar="CH", help="last chapter to apply, such as 24 or 42b")
    parser.add_argument("--at", metavar="LIST",
                        help="boundaries to write: 'all' or a list such as 2,5,9-13,42b "
                             "(default: only the last chapter)")
    parser.add_argument("--build", action="store_true", help="configure and build every boundary")
    parser.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 1),
                        help="compiler processes in total (default: %(default)s)")
    parser.add_argument("--parallel", type=int, default=4,
                        help="boundaries to build at the same time (default: %(default)s)")
    parser.add_argument("--discard-builds", action="store_true",
                        help="delete each build folder after a successful build")
    parser.add_argument("--strict", action="store_true", help="exit with 1 for workarounds too")
    parser.add_argument("--compare", action="store_true",
                        help="after the last chapter: exit with 1 if the engine has other source files")
    parser.add_argument("--verbose", action="store_true", help="list the blocks that were not applied")
    parser.add_argument("--engine", type=Path, default=BOOK.parents[2],
                        help="engine repository (default: the one that contains this book)")
    parser.add_argument("--chapters", type=Path, default=BOOK / "chapters",
                        help="chapters folder (default: the one of this book)")
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)

    if not (args.engine / "VizEngine" / "vendor").is_dir():
        parser.error(f"{args.engine} is not the engine repository, use --engine")
    if args.jobs < 1 or args.parallel < 1:
        parser.error("--jobs and --parallel must be at least 1")
    index = (args.chapters / "INDEX.md").read_text(encoding="utf-8")
    names = dict.fromkeys(re.findall(r"\((\d\w*\.md)\)", index))
    # Read everything first, so that an edit during the run cannot mix two versions
    chapters = {chapter_id(n.split("_")[0]): (args.chapters / n).read_text(encoding="utf-8")
                for n in names}
    order = list(chapters)
    boundaries = pick_boundaries(args.at, order) if args.at else []
    last = chapter_id(args.to) if args.to else (boundaries or order)[-1]
    if last not in order:
        parser.error(f"there is no chapter {last}")
    order = order[:order.index(last) + 1]
    if any(b not in order for b in boundaries):
        parser.error("--at has a chapter after --to")
    boundaries = boundaries or [last]
    out = prepare_output(args.out, [args.engine, BOOK])

    replay = Replay(args.engine.resolve())
    failed_so_far = {}
    for chapter in order:
        replay.run_chapter(chapter, chapters[chapter])
        if chapter in boundaries:
            replay.write(out / folder_name(chapter))
            failed_so_far[chapter] = sum(r.status == "failed" for r in replay.results)
    print(f"Applied chapters {order[0]} to {order[-1]}")
    print_results(replay.results, replay.skipped, args.verbose)

    different = compare(replay) if args.compare else []
    if args.compare:
        print(f"\nCompared with the engine: {len(different) or 'no'} differences")
        for line in different:
            print(f"  {line}")

    built = {}
    if args.build:
        workers = min(args.parallel, len(boundaries), args.jobs)
        print(f"\nBuilding {len(boundaries)} boundaries, {workers} at a time")
        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            running = {}
            for chapter in boundaries:
                name = folder_name(chapter)
                running[pool.submit(build, chapter, out / name, out / "logs" / f"{name}.log",
                                    args.jobs // workers, args.discard_builds)] = chapter
            for done in concurrent.futures.as_completed(running):
                chapter = running[done]
                built[chapter] = done.result()
                print(f"  {folder_name(chapter)}: {built[chapter][0]}", flush=True)
    print("\nBoundaries:")
    for chapter in boundaries:
        result, detail = built.get(chapter, ("written", ""))
        failures = f"  [{failed_so_far[chapter]} failed instructions]" if failed_so_far[chapter] else ""
        print(f"  {folder_name(chapter):6} {result:8}{failures} {detail}")

    bad = any(r.status == "failed" or (args.strict and r.status == "worked around")
              for r in replay.results)
    return 1 if bad or different or any(result == "FAILED" for result, _ in built.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
