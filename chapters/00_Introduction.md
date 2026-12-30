\newpage

# VizPsyche Engine: A Technical Journey

## What is VizPsyche?

**VizPsyche** is a 3D game engine built from scratch using **C++20** and **OpenGL 4.6**. The name combines "Viz" (visualization) with "Psyche" (the mind/soul)—representing the goal of understanding the soul of graphics programming.

This book takes you from an empty folder to an engine that you can make a small game with. At the end of the finished chapters, it can:

- Draw textured, lit 3D models with physically based materials, loaded from glTF files
- Light a scene with a computed sky, day and night, shadows and many small lamps
- Finish the picture with bloom, tone mapping, ambient occlusion and reflections
- Keep objects as entities with components, and save scenes and prefabs as files
- Reload shaders, textures, materials and C++ game code while the program runs
- Run game logic: behaviours, messages, timers, coroutines, input actions and a clock
- Start any game with the same player program

![The finished scene in the afternoon sun: pink flowers, a brick cube behind a small green glass pane, a metal water bottle, a gold sphere, a small glowing lamp, a sandstone pyramid and a yellow duck on a stone terrace. Behind them are a brick house, a tall house with lit windows, and the sea](../images/00-finished-scene.png)

This is the scene after Chapter 60, drawn by the engine you will write. You can see most of the topics of the book in it: the computed sky with its sun, the glTF duck, bottle and houses, the shadows, the bumps of the stones, the reflections on the metal, the transparent glass, the cut-out leaves, and the light of the lamp.

---

## Why Build an Engine from Scratch?

| Reason | Benefit |
|--------|---------|
| **Deep Understanding** | Using Unity or Unreal hides the fundamentals |
| **Complete Control** | Every line of code is yours to understand and modify |
| **Industry Knowledge** | Game studios value engineers who understand the "how" |
| **Problem Solving** | Debugging becomes easier when you know the internals |

### What this book is, and what it is not

The goal is a real engine, not a set of demos. The code that you type in is the code of the engine in our repository: after the last chapter, the two are the same.

It is also an engine that a small group of people can understand completely. Unity, Unreal and Godot have more features, run on more devices, and have been tested by thousands of games. If you only want to finish a game soon, take one of them.

Some things are still missing. There is no physics, no sound, no animated characters and no editor yet. The [roadmap](../ROADMAP.md) lists what is planned.

---

## Who This Book Is For

You are in the right place if you can write a C++ program of a few hundred lines, and want to know what happens inside of an engine.

| You should know | You do not need to know |
|---|---|
| Classes, inheritance, references and pointers | OpenGL or any other graphics API |
| `std::vector`, `std::string`, `std::unique_ptr`, `std::shared_ptr` | CMake |
| Lambdas, and how to read a simple template | GLSL, the language of shaders |
| What a vector and a matrix are, and what a dot product is | How light is calculated |
| How to use a terminal, and a debugger for the first steps | Libraries for windows, models or entities |

Less common parts of C++, such as coroutines, are explained in the chapter that needs them. The later parts are harder than the first ones: they are longer, and they expect that you remember what you have built.

---

## What You'll Build

By the end of the finished chapters, you will have built:

```
VizPsyche/
├── VizEngine/                 ← The engine, a shared library
│   ├── src/VizEngine/
│   │   ├── Core/              ← Scenes, entities, assets, input, time, behaviours
│   │   ├── Events/            ← Window and input events
│   │   ├── OpenGL/            ← Buffer, shader and texture wrappers
│   │   ├── Renderer/          ← Render paths, shadows, sky, post-processing
│   │   └── GUI/               ← ImGui integration
│   ├── src/resources/         ← Shaders
│   └── vendor/                ← Third-party libraries
├── Sandbox/                   ← The program in which you try out each feature
│   ├── src/
│   └── assets/                ← Its scenes, prefabs, materials and models
├── Player/                    ← A small program that starts any game
├── Tests/                     ← Tests of the engine
└── CMakeLists.txt             ← Build system

MyGame/                        ← A game in a folder of its own, outside of the engine
```

The folders appear one after the other, each in the chapter that needs it.

---

## What You'll Learn

### Foundation
- **Build Systems** — CMake project organization
- **DLL Architecture** — Separating engine from application
- **Logging** — Debugging with structured output

### Graphics
- **OpenGL Pipeline** — How pixels get from code to screen
- **Buffers & Shaders** — GPU memory and programs
- **Textures** — Image loading and mapping

### Engine Architecture
- **Transforms** — Position, rotation, scale
- **Camera** — View and projection matrices
- **Scene Management** — Managing multiple objects

### Advanced Topics
- **Lighting** — Blinn-Phong illumination model
- **Model Loading** — glTF format with PBR materials
- **Input** — Keyboard, mouse, camera controls
- **Shadows & Environment** — Shadow mapping, cubemaps, skyboxes
- **Physically Based Rendering** — Cook-Torrance, image-based lighting
- **Post-Processing** — HDR, bloom, color grading
- **Render Architecture** — Material system, scene renderer, light management, three render paths

### From a Renderer to an Engine
- **Entities and Components** — Objects made of small parts
- **Projects and Assets** — Folders, settings, shared assets, hot reload
- **Scenes as Files** — Component registry, saving, loading, prefabs
- **Running a Game** — Time, fixed steps, input actions, systems
- **Game Logic** — Behaviours, messages, coroutines, a game as a library
- **Tools** — Debug drawing, GPU timing, tests

---

## Prerequisites

Before starting, ensure you have:

| Requirement | Version | Check Command |
|-------------|---------|---------------|
| **Operating system** | Windows 10/11 or Linux | – |
| **Compiler (Windows)** | Visual Studio 2022 (17.14+) | Open VS Installer |
| **Compiler (Linux)** | GCC 11+ or Clang 14+ | `g++ --version` |
| **CMake** | 3.21+ | `cmake --version` |
| **Git** | 2.30+ | `git --version` |
| **GPU and driver** | OpenGL 4.6 | Chapter 2 prints the version |

> [!IMPORTANT]
> **Visual Studio Workload Required:** On Windows, select the **"Desktop development with C++"** workload during installation.

If you're missing any of these, **Chapter 1** walks through installation.

---

## How to Use This Book

### For Those Building Along

Each chapter:
1. Explains the **concepts**
2. Shows **complete, copy-paste ready** code
3. Ends with a program that you can build and run

Most chapters also have a list of **common issues** with their solutions, and a **milestone** that sums up what you have.

**Build and test after every chapter.** Don't skip ahead—each chapter builds on the previous.

Commit your code with Git after each chapter. If something breaks later, you can compare it with a state that worked.

### Exercises

From Chapter 42b on, most chapters end with exercises. They start from the limits of the chapter: something that our solution leaves out, and that you can add with what you know by then. Exercises for the earlier chapters are in **Appendix A**.

There are no solutions in the book. Each exercise of a chapter says how you can check your result, by looking, by measuring or with a test.

> [!IMPORTANT]
> Do the exercises on a Git branch of their own. The next chapter starts from the code of the book, and its changes may not fit to a file that you have changed.

### For Those Reading to Understand

Browse the documentation and reference it when modifying the existing codebase. Use **Appendix A** as a quick lookup for class structures and file locations.

> **Either path is valid.** The book enables; it doesn't demand.

---

## Milestones Overview

| After Part | What Works |
|------------|------------|
| **Part I** (Ch 0–5) | DLL compiles, logging works |
| **Part II** (Ch 6–8) | Window opens, understand OpenGL concepts |
| **Part III** (Ch 9–12) | Textured geometry renders |
| **Part IV** (Ch 13–16) | Multiple objects with ImGui controls |
| **Part V** (Ch 17) | Lit scene with Blinn-Phong shading |
| **Part VI** (Ch 18–20) | glTF models load and display |
| **Part VII** (Ch 21–22) | Fly-camera with WASD + mouse |
| **Part VIII** (Ch 23–26) | Engine/App separation, events |
| **Part IX** (Ch 27–31) | Framebuffers, shadows, HDR skybox |
| **Part X** (Ch 32–35) | Outlines, transparency, normal maps, instancing |
| **Part XI** (Ch 36–42c) | PBR, image-based lighting, bloom, color grading, materials, cut-out and double-sided surfaces |
| **Part XII** (Ch 43–50) | Scene renderer, any number of point lights, depth and normal prepass, Forward+ light culling, deferred rendering, ambient occlusion, screen-space reflections, GPU timing |
| **Part XIII** (Ch 51–53) | Entities with components instead of a list of objects, also for lights and the camera, connected as parent and child |
| **Part XIV** (Ch 54–57) | A debug and a release build, first tests, projects in folders of their own, settings and quality levels, shared assets, hot reload |
| **Part XIV** (Ch 58–60b) | An inspector made from a list of components, a computed sky with day and night, scenes and prefabs as files |
| **Part XIV** (Ch 61–66g) | Debug lines, frustum culling, game time and fixed steps, input actions, an engine that runs and draws scenes, game logic in a library that reloads, and a tiny complete game |
| **Part XV** (Ch 67) | Several pictures of a scene in one frame |

### Architecture Evolution after Part VIII

The codebase architecture evolves as you learn:

```mermaid
flowchart TD
    subgraph before["Parts I to VII: everything in one place"]
        run["Application::Run(): window setup, game loop, rendering, cleanup"]
    end
    subgraph after["Part VIII: separate jobs"]
        engine["Engine: window, OpenGL, ImGui, game loop"]
        subgraph app["Application: your program"]
            create["OnCreate(): setup"]
            update["OnUpdate(): game logic"]
            render["OnRender(): rendering"]
            destroy["OnDestroy(): cleanup"]
        end
        engine -->|calls| create
        create --> update
        update --> render
        render -->|next frame| update
        render -->|window closed| destroy
    end
    before --> after
```

One class is easier to understand at first. Two classes with separate jobs are easier to reuse and to test.

> [!NOTE]
> This evolution is intentional. You first learn the complete pipeline in one place, then refactor for scalability. Each stage is correct for its learning goal.

---

## Platform Note

The book covers two setups:

- **Windows** with Visual Studio 2022
- **Linux** with GCC or Clang

The code is the same on both. Where a command differs, both versions are shown. On Windows, type the commands in **PowerShell**.

> [!CAUTION]
> **macOS is not supported.** The engine needs OpenGL 4.6, and macOS stops at OpenGL 4.1.

---

## Reading Order

Chapters are designed to be read **in order**. Each builds on concepts from the previous:

```
Part I: Getting Started
├── Ch 0: Introduction (you are here)
├── Ch 1: Environment Setup
├── Ch 2: Hello Triangle
├── Ch 3: Project Structure
├── Ch 4: DLL Architecture
└── Ch 5: Logging System

Part II: OpenGL Foundations
├── Ch 6: Window & Context
├── Ch 7: OpenGL Fundamentals
└── Ch 8: RAII & Resource Management

Part III: GPU Abstractions
├── Ch 9: Buffer Classes
├── Ch 10: Shader System
├── Ch 11: Texture System
└── Ch 12: Renderer Class

Part IV: Engine Architecture
├── Ch 13: Transform & Mesh
├── Ch 14: Camera System
├── Ch 15: Scene Management
└── Ch 16: Dear ImGui

Part V: Lighting
└── Ch 17: Blinn-Phong Lighting

Part VI: Asset Loading
├── Ch 18: glTF Format
├── Ch 19: Model Loader (Geometry)
└── Ch 20: Model Loader (Materials)

Part VII: Input & Controls
├── Ch 21: Input System
└── Ch 22: Camera Controller

Part VIII: Application Lifecycle
├── Ch 23: Engine and Game Loop
├── Ch 24: Sandbox Migration
├── Ch 25: Event System
└── Ch 26: Advanced Lifecycle

Part IX: Advanced Techniques
├── Ch 27: Framebuffers
├── Ch 28: Advanced Texture Configuration
├── Ch 29: Shadow Mapping
├── Ch 30: Cubemaps and HDR
└── Ch 31: Skybox Rendering

Part X: OpenGL Essentials
├── Ch 32: Depth & Stencil Testing
├── Ch 33: Blending & Transparency
├── Ch 34: Normal Mapping
└── Ch 35: Instancing

Part XI: Physically Based Rendering
├── Ch 36: PBR Theory
├── Ch 37: PBR Implementation
├── Ch 38: Image-Based Lighting
├── Ch 39: HDR Pipeline
├── Ch 40: Bloom
├── Ch 41: Color Grading
├── Ch 42: Material System
├── Ch 42b: glTF Material Maps
└── Ch 42c: Alpha and Double-Sided Surfaces

Part XII: Multi-Path Rendering & Screen-Space Effects
├── Ch 43: Scene Renderer Architecture
├── Ch 44: Light Management & SSBOs
├── Ch 45: Depth & Normal Prepass
├── Ch 46: Forward+ Rendering
├── Ch 47: Deferred Rendering
├── Ch 48: SSAO
├── Ch 49: Screen-Space Reflections
└── Ch 50: Render Path Comparison

Part XIII: Entity-Component System
├── Ch 51: ECS with EnTT
├── Ch 52: Core Components
└── Ch 53: Systems Architecture

Part XIV: Engine Infrastructure
├── Programs and assets
│   ├── Ch 54: Debug and Release Builds
│   ├── Ch 55: Projects and Paths
│   ├── Ch 55b: Settings and Quality Levels
│   ├── Ch 56: Asset Manager
│   ├── Ch 56b: Shared Materials
│   └── Ch 57: Hot Reload
├── Scenes as files
│   ├── Ch 58: Component Registry
│   ├── Ch 58b: Environment
│   ├── Ch 58c: Sky and Atmosphere
│   ├── Ch 58d: Day and Night
│   ├── Ch 59: Scene Files
│   ├── Ch 60: Prefabs
│   └── Ch 60b: Editing Prefabs
└── Running a game
    ├── Ch 61: Debug Drawing
    ├── Ch 62: Bounds and Frustum Culling
    ├── Ch 63: Time
    ├── Ch 63b: Fixed Time Step
    ├── Ch 64: Input Actions
    ├── Ch 65: Scene Runtime
    ├── Ch 65b: The Engine Draws
    ├── Ch 66: Behaviours
    ├── Ch 66b: Messages
    ├── Ch 66c: Timers and Coroutines
    ├── Ch 66d: The Game as a Library
    ├── Ch 66e: Reloading the Game
    ├── Ch 66f: A Tiny Complete Game
    └── Ch 66g: Bringing It to Life

Part XV: Editor
└── Ch 67: Views

Appendices
└── A: Code Reference
```

---

## Conventions Used

### Code Blocks

Complete files are shown with the path as a comment:

```cpp
// VizEngine/src/VizEngine/Core.h

#pragma once

#ifdef VP_PLATFORM_WINDOWS
    // ...
#endif
```

### Incremental Changes

When modifying existing files, we show `diff` blocks:

```diff
 set(VIZENGINE_SOURCES
     src/VizEngine/Application.cpp
+    src/VizEngine/Log.cpp           # NEW: Added this chapter
 )
```

Add the lines marked `+` and delete the lines marked `-`. The other lines are already in your file and show where the change goes. A line with only `...` means some unchanged code is left out.

### Commands

Terminal commands are shown in their own blocks. Building differs slightly between the platforms, so both versions are given:

```bash
# Windows
cmake -B build -G "Visual Studio 17 2022"
cmake --build build --config Debug

# Linux
cmake -B build -DCMAKE_BUILD_TYPE=Debug
cmake --build build
```

### Pictures

The pictures come from the program as it is at the end of the chapter, or from a small change that the text shows. They are taken in a window of 960 x 720 pixels. Your window has a different shape, so you see more or less at the sides. Some pictures also move the camera closer to the topic of the chapter.

### Callouts

> [!NOTE]
> Background information or helpful context.

> [!TIP]
> Performance advice or best practices.

> [!IMPORTANT]
> Critical information you shouldn't skip.

> [!WARNING]
> Potential issues that could cause problems.

> [!CAUTION]
> Dangerous operations that could break things.

---

## Let's Begin

You have everything you need to start. **Chapter 1** ensures your development environment is ready.

> **Next:** [Chapter 1: Environment Setup](01_EnvironmentSetup.md)
