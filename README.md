# VizPsyche Book

The book of the VizPsyche engine - a hands-on guide to building a 3D game engine from scratch.

## Reading the Book

The book chapters are in the `chapters/` folder. Start with:
- **[Chapter Index](chapters/INDEX.md)** - Table of contents and reading order
- **[Roadmap](ROADMAP.md)** - What is written, and what comes next

## Building the Book

This repository includes a build system that generates the book in multiple formats.

### Prerequisites

| Tool | Installation | Purpose |
|------|-------------|---------|
| Python 3.8+ | [python.org](https://python.org) | Build script |
| Pandoc 3.8+ | Windows: `scoop install pandoc`<br>Linux: package manager or [pandoc.org](https://pandoc.org/installing.html) | Document conversion |
| LaTeX | Windows: `scoop install miktex`<br>Linux: TeX Live from the package manager | PDF generation |
| Mermaid CLI 12.2+ (optional) | [Node.js](https://nodejs.org), then `npm install -g @mermaid-js/mermaid-cli` | Draws the diagrams. Without it, they stay code |

### Quick Start

```bash
# Get the PDF template (a git submodule)
git submodule update --init

# Install Python dependencies
pip install -r build/requirements.txt

# Build all formats
python build/build.py all
```

### Build Commands

| Command | Output |
|---------|--------|
| `python build/build.py pdf` | `dist/vizpsyche-book.pdf` |
| `python build/build.py html` | `dist/html/index.html` |
| `python build/build.py epub` | `dist/vizpsyche-book.epub` |
| `python build/build.py all` | All formats |
| `python build/build.py clean` | Remove `dist/` |

### Output

Generated files are saved to `dist/`:

```
dist/
├── vizpsyche-book.pdf    # Professional PDF with Eisvogel template
├── vizpsyche-book.epub   # eBook format
└── html/
    └── index.html        # Standalone HTML with dark theme
```

## Checking the Code in the Chapters

`build/replay.py` does what a reader does. It applies the code blocks of the chapters in order to an empty source tree, and can configure and build the result at any chapter boundary. It needs Python 3, CMake 3.21 or later, a compiler, and this repository as a submodule of the engine repository, with the engine's submodules checked out. It does not use the network.

```bash
# Apply all chapters, and report every block that does not fit
python build/replay.py --out /tmp/replay

# Build the engine as it is at the end of Chapter 24
python build/replay.py --out /tmp/replay --to 24 --build

# Build several boundaries, or all of them
python build/replay.py --out /tmp/replay --at 2,5,9-13,42b --build
python build/replay.py --out /tmp/replay --at all --build --discard-builds
```

The output folder must be outside both repositories. Each boundary gets its own folder there, such as `ch24/`, with the program in `ch24/build/bin/`. The build logs are in `logs/`.

The exit code is 1 if an instruction failed or a build failed. "Worked around" means that the file does not have the lines the book shows, but the tool found the place anyway. A reader has the same problem, so fix the chapter. `--strict` makes these count as errors too.

After the last chapter, the reader's code must be the engine. `--compare` lists every file that is different:

```bash
python build/replay.py --out /tmp/replay --compare
```

`build/forward.py` finds places where a chapter uses or promises something that only a later chapter brings. It must find nothing:

```bash
python build/forward.py
```

## Taking the Pictures

`build/capture.py` takes the pictures in `images/` from the reader's own program. It rebuilds the code of a chapter with `replay.py`, adds capture code to that copy, and runs it once per picture in a hidden window. It needs a desktop session with OpenGL 4.6, and Pillow (`pip install pillow`) in addition to what `replay.py` needs.

```bash
# List the pictures and the code each one is taken from
python build/capture.py --list

# Take all pictures of Chapters 17 and 29, or only one
python build/capture.py 17 29
python build/capture.py 29 --only 29-pcf

# Look at them, then copy them to images/
python build/capture.py 17 29 --copy
```

The pictures go to `vizpsyche-capture/images/` in the temporary folder of the system, or to the folder given with `--out`. To add a picture, add a `Shot` to the list `SHOTS` in `build/shots/chNN.py`: the chapter, the camera (`None` where the reader has none yet), and the settings as C++ code. Two pictures with the same `View` line up exactly.

`build/terminal.py` takes the pictures of terminals, editors and window frames. It types the reader's commands into a real terminal on a private desktop without a screen, so nothing of your own desktop is visible. It works only on Linux, and the top of the script lists the programs it needs.

```bash
python build/terminal.py --list
python build/terminal.py --only 05-log
python build/terminal.py --only 05-log --copy
```

`build/frames.py` takes the RenderDoc pictures. It records one frame of the reader's own program and opens it in RenderDoc on the same kind of private desktop. `build/renderdoc_ui.py` holds the view of each picture and runs inside RenderDoc.

```bash
python build/frames.py --only 12-draw-call --renderdoc path/to/renderdoc_1.47
python build/frames.py --only 12-draw-call --copy
```

## Project Structure

```
vis-psyche-docs/
├── chapters/              # Markdown source files, one per chapter
│   ├── 00_Introduction.md
│   ├── 01_EnvironmentSetup.md
│   └── ...
├── images/                # Screenshots (PNG)
├── files/                 # Scene and prefab files that the reader downloads for DuckDuckRun
├── build/                 # Build system
│   ├── build.py           # Main build script
│   ├── replay.py          # Rebuilds the reader's code from the chapters
│   ├── forward.py         # Finds references to later chapters
│   ├── capture.py         # Takes the pictures of the reader's program
│   ├── shots/             # What capture.py takes, one file per chapter
│   ├── terminal.py        # Takes the pictures of terminals and windows
│   ├── frames.py          # Takes the RenderDoc pictures
│   ├── renderdoc_ui.py    # The views for frames.py, runs inside RenderDoc
│   ├── chapters.yaml      # Chapter order manifest
│   ├── metadata.yaml      # Book metadata (title, author, styling)
│   ├── requirements.txt   # Python dependencies
│   └── templates/
│       ├── style.css      # Dark theme for HTML/EPUB
│       └── pandoc-latex-template/  # Eisvogel template (submodule)
├── dist/                  # Generated output (gitignored)
├── ROADMAP.md             # Written and planned chapters
└── README.md              # This file
```

## Customization

### Book Metadata

Edit `build/metadata.yaml` to change:
- Title, author, date
- Title page colors
- Link colors
- Font size

### Chapter Order

Edit `build/chapters.yaml` to add/remove/reorder chapters.

### Styling

- **PDF**: Uses [Eisvogel](https://github.com/Wandmalfarbe/pandoc-latex-template) template
- **HTML/EPUB**: Edit `build/templates/style.css`

## License

The book is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

Third-party libraries, models, textures and templates that the book uses keep their own licenses.
