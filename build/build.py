#!/usr/bin/env python3
"""
VizPsyche Book Build System

Converts markdown chapters into PDF, HTML, and EPUB formats using Pandoc.
The chapters are written for GitHub, where each one is a page of its own. So before Pandoc writes
the book, load_book() makes one document of them: links between chapters, notes and diagrams.
Future: This will be adapted as a BobReview plugin.

Usage:
    python build.py pdf      # Build PDF only
    python build.py html     # Build HTML only
    python build.py epub     # Build EPUB only
    python build.py all      # Build all formats
    python build.py clean    # Remove dist/
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

# Paths
BUILD_DIR = Path(__file__).parent
DOCS_DIR = BUILD_DIR.parent
DIST_DIR = DOCS_DIR / "dist"
TEMPLATES_DIR = BUILD_DIR / "templates"
CHAPTERS_FILE = BUILD_DIR / "chapters.yaml"
METADATA_FILE = BUILD_DIR / "metadata.yaml"

# Eisvogel template path (submodule)
EISVOGEL_TEMPLATE = TEMPLATES_DIR / "pandoc-latex-template" / "template-multi-file" / "eisvogel.latex"
STYLE_CSS = TEMPLATES_DIR / "style.css"

REPOSITORY = "https://github.com/altpsyche/vis-psyche-docs/blob/main/"


def load_chapters() -> list[str]:
    """Load chapter order from chapters.yaml."""
    with open(CHAPTERS_FILE, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    
    chapters = config.get("chapters", [])
    appendices = config.get("appendices", [])
    return chapters + appendices


def get_chapter_paths(chapters: list[str]) -> list[Path]:
    """Convert chapter filenames to full paths."""
    paths = []
    for chapter in chapters:
        path = DOCS_DIR / chapter
        if path.exists():
            paths.append(path)
        else:
            print(f"Warning: Chapter not found: {chapter}")
    return paths


def ensure_dist_dir():
    """Create dist directory if it doesn't exist."""
    DIST_DIR.mkdir(exist_ok=True)


def check_pandoc():
    """Check if Pandoc is installed."""
    try:
        result = subprocess.run(
            ["pandoc", "--version"],
            capture_output=True,
            text=True,
            check=True
        )
        version = result.stdout.split("\n")[0]
        print(f"[OK] Found {version}")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("[ERROR] Pandoc not found. Please install: https://pandoc.org/installing.html")
        return False


# =============================================================================
# One document out of all chapters
# =============================================================================

def walk(node, change):
    """Replace every element of a Pandoc tree by change(element), the inner ones first."""
    if isinstance(node, list):
        return [walk(item, change) for item in node]
    if isinstance(node, dict):
        node = {key: walk(value, change) for key, value in node.items()}
        return change(node) if "t" in node else node
    return node


def read_chapter(path: Path) -> dict:
    result = subprocess.run(["pandoc", "-f", "gfm+smart", "-t", "json", str(path)],
                            capture_output=True, encoding="utf-8", check=True)
    return json.loads(result.stdout)


def chapter_id(name: str) -> str:
    """14_CameraSystem.md is ch-14, and A_Reference.md is ch-A."""
    return "ch-" + name.split("_")[0]


def join_chapter(path: Path, tree: dict, known: set[str]) -> list:
    """The blocks of a chapter, with names and links that work in the whole book."""
    chapter = chapter_id(path.name)
    is_first = True

    def change(element):
        nonlocal is_first
        kind, content = element["t"], element.get("c")
        if kind == "Header":  # Many chapters have the same headings, such as "Background"
            content[1][0] = chapter if is_first else f"{chapter}-{content[1][0]}"
            is_first = False
        elif kind == "Link":
            target = content[2][0]
            if target.startswith("#"):
                content[2][0] = f"#{chapter}-{target[1:]}"
            elif target.startswith("../"):  # A file beside the chapters, such as the roadmap
                content[2][0] = REPOSITORY + target[3:]
            elif re.fullmatch(r"\w+\.md(#.*)?", target):
                name, _, heading = target.partition("#")
                if name not in known:  # INDEX.md: the book has a table of contents instead
                    return {"t": "Span", "c": [["", [], []], content[1]]}
                content[2][0] = "#" + chapter_id(name) + (f"-{heading}" if heading else "")
        elif kind == "RawInline" and re.fullmatch(r"<br\s*/?>", content[1]):
            return {"t": "LineBreak"}  # In tables. Raw HTML would be missing in the PDF
        return element

    blocks = walk(tree["blocks"], change)
    if blocks and blocks[0] == {"t": "Para", "c": [{"t": "Str", "c": "\\newpage"}]}:
        del blocks[0]
    return blocks


def draw_diagrams(blocks: list) -> list:
    """Replace the code of the Mermaid diagrams by pictures, as GitHub does."""
    def is_diagram(element):
        return element["t"] == "CodeBlock" and "mermaid" in element["c"][0][1]

    found = []
    walk(blocks, lambda element: (found.append(element["c"][1]) if is_diagram(element) else None, element)[1])
    program = shutil.which("mmdc")
    if not found or not program:
        if found:
            print(f"Warning: mmdc not found, so {len(found)} diagrams stay code. See README.md")
        return blocks

    folder = DIST_DIR / "diagrams"
    folder.mkdir(exist_ok=True)
    source = folder / "all.md"
    result = folder / "drawn.md"  # Written last, so then all pictures are there
    scale = 3  # Sharp enough for print
    text = "\n\n".join(f"```mermaid\n{code}\n```" for code in found)
    if not result.exists() or source.read_text(encoding="utf-8") != text:
        result.unlink(missing_ok=True)
        source.write_text(text, encoding="utf-8")
        # One after the other (-j 1): with several at the same time, version 12.2 can wait forever
        subprocess.run([program, "-q", "-j", "1", "-i", str(source), "-o", str(result), "-e", "png",
                        "-t", "neutral", "-s", str(scale)], check=True)

    pictures = iter(range(1, len(found) + 1))

    def change(element):
        if not is_diagram(element):
            return element
        file = folder / f"drawn-{next(pictures)}.png"
        header = file.read_bytes()[16:24]
        width, height = (int.from_bytes(part, "big") / scale for part in (header[:4], header[4:]))
        width *= min(1.0, 620 / width, 780 / height)  # A page has about 620 x 860 of these pixels
        return {"t": "Para", "c": [{"t": "Image", "c": [
            ["", ["diagram"], [["width", f"{width:.0f}px"]]], [{"t": "Str", "c": "Diagram"}], [str(file), ""]]}]}

    print(f"[OK] {len(found)} diagrams")
    return walk(blocks, change)


def load_book(chapters: list[Path]) -> dict:
    """All chapters as one Pandoc tree."""
    with ThreadPoolExecutor() as pool:
        trees = list(pool.map(read_chapter, chapters))
    known = {path.name for path in chapters}
    blocks = []
    for path, tree in zip(chapters, trees):
        blocks += join_chapter(path, tree, known)
    return {"pandoc-api-version": trees[0]["pandoc-api-version"], "meta": {}, "blocks": draw_diagrams(blocks)}


def words_of(node) -> list[str]:
    """The text of a table cell, in parts that LaTeX cannot break."""
    text = []

    def collect(element):
        if element["t"] == "Str":
            text.append(element["c"])
        elif element["t"] == "Code":
            code = element["c"][1]
            text.append(code + "." * (len(code) // 3))  # Its letters are wider
        elif element["t"] in ("Space", "SoftBreak", "LineBreak"):
            text.append(" ")
        return element
    walk(node, collect)
    return "".join(text).split() or [""]


def set_column_widths(table: dict):
    """In LaTeX, a table without widths has one line per row, also if that is wider than the page."""
    _, _, columns, head, bodies, _ = table["c"]
    rows = head[1] + [row for body in bodies for row in body[3]]
    has_picture = [any('"t": "Image"' in json.dumps(row[1][i][4]) for row in rows) for i in range(len(columns))]
    if any(has_picture):  # To compare pictures, they need the same size
        shares = [1.0 if picture else 0.4 for picture in has_picture]
        for column, share in zip(columns, shares):
            column[1] = {"t": "ColWidth", "c": share / sum(shares)}
        return
    cells = [[words_of(row[1][i][4]) for row in rows] for i in range(len(columns))]
    longest = [max(len(" ".join(words)) for words in column) for column in cells]
    line = 85  # Characters that fit into the width of a page
    if sum(longest) + 3 * len(columns) <= line:
        return
    # Every column gets its longest word. What is left goes to the columns with more text
    needed = [max(len(word) for words in column for word in words) + 3 for column in cells]
    left = max(0, line - sum(needed))
    more = [max(0, length - need) for length, need in zip(longest, needed)]
    widths = [need + left * part / (sum(more) or 1) for need, part in zip(needed, more)]
    for column, width in zip(columns, widths):
        column[1] = {"t": "ColWidth", "c": width / max(line, sum(widths))}


def code_with_long_words(code: str) -> dict:
    """In colored code, LaTeX breaks lines only at spaces, and a long address would leave the page. So: no colors."""
    escaped = re.sub(r"[\\{}]", lambda m: {"\\": r"\textbackslash{}"}.get(m[0], "\\" + m[0]), code)
    return {"t": "RawBlock", "c": ["latex", "\\begin{Shaded}\n\\begin{Highlighting}"
                                   "[breakafter=/,formatcom={\\color[HTML]{CCCCCC}}]\n"
                                   f"{escaped}\n\\end{{Highlighting}}\n\\end{{Shaded}}"]}


def prepare_for_pdf(book: dict) -> dict:
    def change(element):
        if element["t"] == "Table":
            set_column_widths(element)
        if element["t"] == "CodeBlock":
            if any(len(word) > 95 for word in element["c"][1].split()):
                return code_with_long_words(element["c"][1])
            if not element["c"][0][1]:
                element["c"][0][1] = ["default"]  # Only code with a language gets line breaks
        # LaTeX does not know the boxes of the notes, but the template has a style for quotes
        if element["t"] == "Div" and {"note", "tip", "important", "warning", "caution"} & set(element["c"][0][1]):
            title, *rest = element["c"][1]
            title = {"t": "Para", "c": [{"t": "Strong", "c": title["c"][1][0]["c"]}]}
            return {"t": "BlockQuote", "c": [title, *rest]}
        return element
    return dict(book, blocks=walk(book["blocks"], change))


def run_pandoc(cmd: list[str], book: dict):
    subprocess.run(cmd, input=json.dumps(book), encoding="utf-8", check=True, cwd=DOCS_DIR)


# =============================================================================
# The three formats
# =============================================================================

def build_pdf(book: dict) -> bool:
    """Build PDF using Pandoc with Eisvogel template."""
    print("\n[PDF] Building...")
    start_time = time.time()
    
    output = DIST_DIR / "vizpsyche-book.pdf"
    
    cmd = [
        "pandoc",
        "-f", "json",
        "-o", str(output),
        "--metadata-file", str(METADATA_FILE),
        "--template", str(EISVOGEL_TEMPLATE),
        "--pdf-engine", "xelatex",
        "--syntax-highlighting=zenburn",
        "--toc",
        "--toc-depth=2",
        "--top-level-division=chapter",
        "--resource-path", str(DOCS_DIR / "chapters"),  # The chapters write ../images/
        "-V", "geometry:margin=1in",
        "-V", "fontsize=11pt",
    ]
    
    try:
        run_pandoc(cmd, prepare_for_pdf(book))
        elapsed = time.time() - start_time
        print(f"[OK] PDF generated: {output} ({elapsed:.1f}s)")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] PDF build failed: {e}")
        return False
    except FileNotFoundError:
        print("[ERROR] xelatex not found. Please install TeX Live or MiKTeX.")
        return False


def build_html(book: dict) -> bool:
    """Build standalone HTML with custom CSS."""
    print("\n[HTML] Building...")
    start_time = time.time()
    
    html_dir = DIST_DIR / "html"
    html_dir.mkdir(exist_ok=True)
    output = html_dir / "index.html"
    
    # Copy images
    images_src = DOCS_DIR / "images"
    images_dst = html_dir / "images"
    if images_src.exists():
        if images_dst.exists():
            shutil.rmtree(images_dst)
        shutil.copytree(images_src, images_dst)
    
    cmd = [
        "pandoc",
        "-f", "json",
        "-o", str(output),
        "--metadata-file", str(METADATA_FILE),
        "--standalone",
        "--css", str(STYLE_CSS),
        "--embed-resources",
        "--toc",
        "--toc-depth=2",
        "--syntax-highlighting=zenburn",
        "--resource-path", str(DOCS_DIR / "chapters"),  # The chapters write ../images/
        "-V", "title-prefix=VizPsyche",
    ]
    
    try:
        run_pandoc(cmd, book)
        elapsed = time.time() - start_time
        print(f"[OK] HTML generated: {output} ({elapsed:.1f}s)")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] HTML build failed: {e}")
        return False


def build_epub(book: dict) -> bool:
    """Build EPUB eBook format."""
    print("\n[EPUB] Building...")
    start_time = time.time()
    
    output = DIST_DIR / "vizpsyche-book.epub"
    
    cmd = [
        "pandoc",
        "-f", "json",
        "-o", str(output),
        "--metadata-file", str(METADATA_FILE),
        "--css", str(STYLE_CSS),
        "--toc",
        "--toc-depth=2",
        "--syntax-highlighting=zenburn",
        "--resource-path", str(DOCS_DIR / "chapters"),  # The chapters write ../images/
        "--split-level=1",
    ]
    
    try:
        run_pandoc(cmd, book)
        elapsed = time.time() - start_time
        print(f"[OK] EPUB generated: {output} ({elapsed:.1f}s)")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] EPUB build failed: {e}")
        return False


def clean():
    """Remove dist directory."""
    print("[CLEAN] Cleaning dist/...")
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
        print("[OK] Removed dist/")
    else:
        print("[OK] dist/ already clean")


def main():
    parser = argparse.ArgumentParser(
        description="VizPsyche Book Build System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python build.py pdf      Build PDF only
    python build.py html     Build HTML only
    python build.py epub     Build EPUB only
    python build.py all      Build all formats
    python build.py clean    Remove dist/
        """
    )
    parser.add_argument(
        "command",
        choices=["pdf", "html", "epub", "all", "clean"],
        help="Build command to run"
    )
    
    args = parser.parse_args()
    
    print("=" * 50)
    print("VizPsyche Book Build System")
    print("=" * 50)
    
    if args.command == "clean":
        clean()
        return
    
    # Check dependencies
    if not check_pandoc():
        sys.exit(1)
    
    # Load chapters
    chapters_list = load_chapters()
    print(f"[OK] Found {len(chapters_list)} chapters")
    
    chapter_paths = get_chapter_paths(chapters_list)
    if not chapter_paths:
        print("[ERROR] No chapters found!")
        sys.exit(1)
    
    ensure_dist_dir()
    
    try:
        book = load_book(chapter_paths)
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Cannot prepare the chapters: {e}\n{e.stderr or ''}")
        sys.exit(1)

    # Build requested format(s)
    success = True
    
    if args.command in ("pdf", "all"):
        success = build_pdf(book) and success
    
    if args.command in ("html", "all"):
        success = build_html(book) and success
    
    if args.command in ("epub", "all"):
        success = build_epub(book) and success
    
    print("\n" + "=" * 50)
    if success:
        print("[OK] Build complete!")
        print(f"  Output: {DIST_DIR}")
    else:
        print("[ERROR] Build completed with errors")
        sys.exit(1)


if __name__ == "__main__":
    main()

