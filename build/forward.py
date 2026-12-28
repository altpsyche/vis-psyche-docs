#!/usr/bin/env python3
"""Find places where a chapter uses or promises something that a later chapter brings.

    python build/forward.py            the check: exit code 1 if it finds something
    python build/forward.py --unused   list engine code that nothing uses before a later chapter

The book is built like a wall of bricks. A chapter stands on the chapters before it, and
does not lean on one that is not there yet. The rules:

  numbers   Only the next chapter may be named. "What's Next" may name all of them.
  parts     The same for parts of the book: a chapter names only its own and earlier ones.
  names     No class, function or variable of ours that is not in the reader's code yet.
            A chapter may use a name that it shows in a code block of its own.

Chapter 0 is a map of the book, so it is left out. The list of --unused needs a person:
a wrapper class may have a function that is not called yet, a feature may not.
"""
import argparse
import collections
import re
import sys
from pathlib import Path

import replay

# Names that only look like ours. Keep this short.
ALLOWED = {
    "7": {"u_MVP", "u_ObjectColor", "u_Time", "u_MainTex"},  # Examples of uniforms
    "8": {"VertexBuffer"},                                   # An example class, built there
    "10": {"SetMat4"},                                       # A name that we do not use
    "42b": {"m_Duck"},                                       # Stands for m_DuckColor and others
    "66c": {"GetSpeed"},                                     # An invented function in an example
}

CHAPTER = re.compile(r"\b(?:Chapters?|Ch\.?)\s*(\d+[a-z]?)\b(?:\s*(?:-|–|to|and|,)\s*(\d+[a-z]?)\b)?")
PART = re.compile(r"\bPart ([IVXL]+)\b")
WORD = re.compile(r"[A-Za-z_]\w{3,}")
OURS = re.compile(r"\b(?:[msu]_[A-Z]\w+|[A-Z][a-z0-9]+(?:[A-Z]\w*)+)")
SOURCES = (".h", ".cpp", ".shader", ".glsl")
FOOTER = ("> **Next", "> **Previous", "> **Index")


def number(chapter):
    return int(re.match(r"\d+", chapter)[0])


def read_index(folder):
    """The files of the chapters in their order, and the part of each."""
    names, parts, part = [], [], ""
    for line in (folder / "INDEX.md").read_text(encoding="utf-8").split("\n"):
        heading = re.match(r"### Part ([IVXL]+):", line)
        if heading:
            part = heading[1]
        for name in re.findall(r"\((\d\w*\.md)\)", line):
            if name not in names:
                names.append(name)
                parts.append(part)
    return names, parts


def sources(tree):
    for path, lines in tree.items():
        if not path.endswith(SOURCES) or "/vendor/" in path or not isinstance(lines, (list, str)):
            continue
        yield path, lines if isinstance(lines, str) else "\n".join(lines)


def check(chapter, position, text, order, parts, first):
    """Yield (line number, message) for each forward reference of a chapter."""
    last_part = parts[position]
    part_order = list(dict.fromkeys(parts))
    code, section, ours = False, "", set()
    lines = text.split("\n")
    for line in lines:
        if line.startswith("```"):
            code = not code
        elif code:
            ours |= set(WORD.findall(line))
    code = False
    for at, line in enumerate(lines, 1):
        if line.startswith("```"):
            code = not code
            continue
        if not code and line.startswith("#"):
            section = line.strip("# ").strip()
        if section == "What's Next" or line.startswith(FOOTER):
            continue
        for match in CHAPTER.finditer(line):
            for named in filter(None, match.groups()):
                later = order[named] > position + 1 if named in order else number(named) > number(chapter) + 1
                if later:
                    yield at, f"names Chapter {named}"
        for named in PART.findall(line):
            if named not in part_order or part_order.index(named) > part_order.index(last_part):
                yield at, f"names Part {named}"
        if code:
            continue
        for span in re.findall(r"`([^`]+)`", line):
            for word in OURS.findall(span):
                if first.get(word, -1) > position and word not in ours | ALLOWED.get(chapter, set()):
                    yield at, f"uses `{word}`"


def declared_and_used(path, text):
    """A rough look at a source file: the names it declares or defines, and the names it uses."""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
    declared, used = set(), set()
    for line in text.split("\n"):
        bare = line.strip()
        if not bare or bare.startswith("#include"):
            continue
        here = set()
        if path.endswith(".h"):
            if not re.match(r"(return|if|for|while|else|case)\b", bare):
                for pattern in (r"\s*[\w:<>,\s\*&]*?[\s\*&](\w+)\s*[\(=;\{\[]",
                                r"\s*(?:enum class|class|struct|using)\s+(?:VizEngine_API\s+)?(\w+)",
                                r"\s*(\w+)\s*(?:=\s*[\w<> ]+)?,?$"):
                    match = re.match(pattern, line)
                    if match:
                        here.add(match[1])
        elif not bare.endswith(";"):
            match = re.match(r"(?:\t| {4})?[^\s].*?\b\w+::(\w+)\s*\(", line)
            if match:
                here.add(match[1])
        counts = collections.Counter(WORD.findall(bare))
        declared |= here
        used |= {word for word, count in counts.items() if word not in here or count > 1}
    return declared, used


def main():
    parser = argparse.ArgumentParser(description="Find references to later chapters.")
    parser.add_argument("--unused", action="store_true",
                        help="list engine code that nothing uses before a later chapter")
    options = parser.parse_args()

    chapters = replay.BOOK / "chapters"
    names, parts = read_index(chapters)
    ids = [replay.chapter_id(name.split("_")[0]) for name in names]
    order = {chapter: position for position, chapter in enumerate(ids)}
    reader = replay.Replay(replay.BOOK.parents[2])

    texts, first, born, used, known = [], {}, {}, {}, {}
    for position, (chapter, name) in enumerate(zip(ids, names)):
        text = (chapters / name).read_text(encoding="utf-8")
        texts.append(text)
        reader.run_chapter(chapter, text)
        for path, source in sources(reader.tree):
            if known.get(path) == source:
                continue
            known[path] = source
            for word in WORD.findall(source):
                first.setdefault(word, position)
            if options.unused and not path.startswith("VizEngine/tests"):
                declared, using = declared_and_used(path, source)
                if path.startswith(("VizEngine/src", "Editor/src")):
                    for word in declared:
                        born.setdefault(word, (position, path.rsplit("/", 1)[-1]))
                for word in using:
                    used.setdefault(word, position)

    if not first:
        sys.exit("The replay gave no source files.")

    if options.unused:
        for word, (position, file) in sorted(born.items(), key=lambda item: item[1]):
            if word in used and used[word] > position:
                print(f"Ch {ids[position]:4} {file:28} {word:28} first used in Ch {ids[used[word]]}")
        return

    found = 0
    for position, (chapter, name) in enumerate(zip(ids, names)):
        if chapter == "0":
            continue
        for line, message in check(chapter, position, texts[position], order, parts, first):
            print(f"chapters/{name}:{line}  {message}")
            found += 1
    print(f"{len(names)} chapters, {found} references to a later one.")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
