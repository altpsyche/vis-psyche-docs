# VizPsyche: Master Roadmap

> **Vision**: Build a game engine, make a game with it, document the journey.

---

## Project Direction

| Aspect | Decision |
|--------|----------|
| **Game** | First-Person Puzzle (Papers Please inspired) |
| **Graphics API** | OpenGL up to the finished game, then our own Vulkan renderer next to it |
| **Libraries** | Production libraries (EnTT, Jolt, miniaudio) |
| **Platforms** | Windows and Linux, for the engine, the book and the releases |
| **Users of the engine** | C++ programmers, with a prebuilt engine: editor, engine library and player |
| **Editor** | Featured but practical |
| **Audience** | Intermediate (assumes C++ and graphics fundamentals) |
| **Learning Goal** | How an engine is built, from the first triangle to an editor, a finished game and a Vulkan renderer |

The book, a usable engine, the game and modern graphics are all goals, and none has priority. Their order settles conflicts: each one is finished at a release.

---

## Releases

| Release | After | Contains |
|---------|-------|----------|
| **0.1** Editor preview | Ch 73b | Prebuilt editor, engine library and player, the street scene as example project. No game yet. Published when Ch 73c has been built with it |
| **0.5** Playable Checkpoint | Ch 78 | Walking and physics, simple graphics. No final text, no sound, no animated visitors |
| **1.0** Checkpoint | Ch 94 | The finished game on OpenGL, and the engine that made it |
| **2.0** Vulkan | Ch 111 | The same engine and game on Vulkan, with OpenGL still available |

Each release is for Windows and Linux. Before it goes out:

- CI has built it with MSVC and GCC and run the tests. A workflow for this is in the repository of the engine (`check.yml`), but it has not run through yet. It matters most for the game library (Ch 66d, 66e): its parts for Windows have been compiled with Clang and run in Wine, but not with MSVC and not on a real Windows.
- A person has tried it on a clean computer with each system. For 0.1, this should be another C++ programmer.
- For 0.1, a reader who has not worked on the book has followed at least three chapters: one from the beginning, one about rendering and one from Part XIV. The scripts prove that the code fits. Only a person can say whether the explanations teach.

Between releases, a build with Clang for Windows (llvm-mingw) that runs in Wine finds many Windows errors on Linux. Its first run found two: a function with the name of a macro in `windows.h`, and a test that deleted a library which was still loaded. It does not replace MSVC or real Windows drivers.

---

## Current State

At the end of Chapter 70d, the engine contains:

| Layer | Components |
|-------|------------|
| **Core** | Assets, Behaviour, Bounds, Camera, ComponentFile, ComponentRegistry, CPUTimer, FieldFile, FileWatch, GameClock, GameLibrary, Input, InputActions, Light, Material, MaterialFile, Mesh, Messages, Model, Paths, Prefab, Scene, SceneFile, SceneRuntime, Settings, Task, TimeAverages, Transform, UUID |
| **OpenGL** | Buffers, ShaderStorageBuffer, Shader, Texture, Texture3D, Renderer, Framebuffer, CubemapUtils, FullscreenQuad, GPUTimer, GLFWManager |
| **Renderer** | SceneRenderer, RenderView, RenderPath, ForwardRenderPath, ForwardPlusRenderPath, DeferredRenderPath, ShadowPass (with instanced shadows), DepthNormalPrepass, SSAOEffect, SSREffect, PostProcessPipeline, LightManager, PBRMaterial, RenderMaterial, UnlitMaterial, MaterialFactory, Bloom, Sky, SkyAtmosphere, Skybox, DebugDraw, DebugLinePass, EntityShapes |
| **Events** | EventDispatcher, window, keyboard and mouse events |
| **GUI** | UIManager (Dear ImGui with docking, exported for the editor), Inspector |
| **Tests** | Transform, Scene, Paths, Settings, asset IDs, material files, watched files, the component registry, the light of sun and moon, scene files, prefabs, debug shapes, culling, the clock of the game, fixed steps, input actions, the scene runtime, behaviours, messages, timers and coroutines, the library of a game, its replacement by a new build, the core of the editor, options in a file, themes and layouts, scenes as text, the hierarchy of the editor, editing entities, and editing their values (doctest, CTest) |
| **Player** | A program of its own that starts any game library, and loads a new build of it while it runs. The game of the reader, MyGame and later DuckDuckRun, is one, the Sandbox is still a program |
| **Editor** | A program of its own. EditorCore, a library that draws nothing: camera, log history, rendering options, idle timer, theme and style, files with names, layout, the open scene and its changes, the copy for a crash, the selection, the lines of the hierarchy, moving entities, values and components of several entities, the changes in a copy. The program: menu commands with keys that can be changed, hierarchy, inspector, viewport, console, preferences, themes, layouts, scene files. It makes, opens and saves the scenes of any project. It can create, copy, rename and delete entities, also from one scene to another through the clipboard, change their order and parents, switch them on and off, and move the camera of the scene. All of this works for the parts of a prefab copy too, except for another parent. It can revert, apply and unpack a copy, add new parts to a prefab, and use another file for a missing one. A scene with missing prefabs can be saved. An inspector changes the components of one or many entities. In a copy, it marks the values that are different, brings one of them back or writes it into the prefab, and lists all changes. A branch of the scene can become a prefab. The values of a material are below its component, with its file and its users, and Save writes them too. A value can be a list, a prefab or a scene |
| **Package** | `cmake --install` makes a folder that can be moved: library, player, editor, resources, the headers for games, and `find_package(VizPsyche)` |
| **Assets** | glTF loader (tinygltf), stb_image |
| **Entities** | EnTT registry in Scene. Components: Transform, Name, MeshRenderer, Instances, PointLight, DirectionalLight, CameraLens, Disabled, Hierarchy, WorldTransform, Inactive, Environment, PostProcessing, Atmosphere, Identity, Transient, UnknownComponents, PrefabCopy, PrefabPart, KeptEntry, KeptReferences, KeptParent, MissingCube, SmoothMotion, and every class that inherits from Behaviour |

---

## Key Libraries

| Purpose | Library | Part |
|---------|---------|------|
| Entity-Component System | EnTT | XIII |
| Serialization | nlohmann/json | XIV |
| Physics | Jolt Physics | XVI |
| Audio | miniaudio | XVII |
| Gizmos | ImGuizmo | XV |
| Vulkan helpers | Vulkan Memory Allocator (memory), volk (loads functions) | XX |

---

## The Game: Checkpoint

**Genre**: First-Person Puzzle
**Inspiration**: Papers Please
**Scope**: 5–10 minute experience

**Concept**: The player is a bureaucrat in a surreal 3D checkpoint. Examine documents, inspect objects, interrogate visitors. Make decisions. Face consequences.

**Place**: one booth and one yard. The player walks.

**Look**: simple shapes. The visitors are animated people from free character packs (CC0). The license of each pack is checked before use.

**Start**: Ch 73c makes a playable version out of boxes, with three visitors, a document, approve or deny, and one consequence. The puzzle is designed before that chapter. Each later system chapter ends with a short step that uses its feature in the game:

| Ch | Use in Checkpoint |
|----|-------------------|
| 74, 75 | Objects on the desk fall and collide, triggers at the gate |
| 76 | Pointing at objects |
| 77 | Walking |
| 78 | Finding errors in the level, nothing visible in the game |
| 79 | Loading picture between menu and game |
| 80 | Desk lamp, searchlight |
| 81 | A road outside the fence, longer than today's shadow box of 30 m |
| 82 | Barrier, doors, stamp |
| 83 | Fence and crates as instances |
| 83b | Scanner |
| 84 | Visitors |
| 85, 86 | Papers, menus, prompts |
| 87 | Voices, stamp, ambience |
| 92, 92b, 92c | Dust and smoke, smooth edges, sky over the yard |

---

## Pedagogical Approach

| Stage | API | Purpose |
|-------|-----|---------|
| **Learn** | OpenGL | Concrete, immediate feedback, understand GPU concepts |
| **Understand** | Raw Vulkan | Two small programs: explicit memory, command buffers, synchronization |
| **Abstract** | Our own rendering layer | Each pass is written once and runs on OpenGL and Vulkan |

---

## Development Phases

| Phase | Focus | Parts | Chapters | Status |
|-------|-------|-------|----------|--------|
| 1. Foundation | Engine/Application separation | VIII | 23–26 | Complete
| 2. Advanced OpenGL | OpenGL essentials, PBR, multi-path rendering, screen-space | IX–XII | 27–50 | Complete
| 3. Engine Systems | ECS, infrastructure | XIII–XIV | 51–66g | Complete
| 4. Editor | Scene editor, creating and opening projects, installed engine, export | XV | 67–73c | (In Progress)
| 5. Physics and Runtime Systems | Physics, loading, lights, animation, game UI, audio | XVI–XVII | 74–87 | (Not Started)
| 6. Game Development | Checkpoint puzzle game | XVIII–XIX | 88–94 | (Not Started)
| 7. Modern Graphics | Raw Vulkan, one layer for OpenGL and Vulkan, render graph | XX–XXII | 95–111 | (Not Started)

---

## Phase 1: Foundation

**Part VIII: Application Lifecycle** Complete

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 23 | Engine and Game Loop | Engine class, main() ownership, game loop, virtual lifecycle | Complete |
| 24 | Sandbox Migration | Refactoring Sandbox, Engine subsystems, CreateApplication | Complete |
| 25 | Event System | Dispatcher, window/input events, event callbacks | Complete |
| 26 | Advanced Lifecycle | Event propagation, Handled flag, ImGui event consumption | Complete |

**Deliverable**: Engine as library; Sandbox as thin client.

---

## Phase 2: Advanced OpenGL

**Part IX: Advanced Techniques** Complete

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 27 | Framebuffers | Render targets, MRT, attachments | Complete
| 28 | Advanced Texture Configuration | Filtering, wrap modes, border colors | Complete
| 29 | Shadow Mapping | Depth from light, bias, PCF | Complete
| 30 | Cubemaps and HDR | HDR images, equirectangular to cubemap conversion | Complete
| 31 | Skybox Rendering | Cubemap background, view matrix without translation, depth trick | Complete

**Part X: OpenGL Essentials** Complete

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 32 | Depth & Stencil Testing | Depth functions, stencil buffer, face culling, outlines | Complete
| 33 | Blending & Transparency | Blend functions, alpha blending, back-to-front sorting | Complete
| 34 | Normal Mapping | Tangent space, TBN matrix, surface detail without geometry | Complete
| 35 | Instancing | GPU instancing, instance buffers, rendering many objects, instanced shadow depth shader | Complete

> **Why These Topics?** These foundational OpenGL techniques are prerequisites for production rendering. Stencil testing enables mirrors and outlines. Blending is essential for particles and UI. Normal mapping adds surface detail. Instancing is critical for performance.

**Part XI: Physically Based Rendering** Complete

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 36 | PBR Theory | Energy conservation, microfacets | Complete
| 37 | PBR Implementation | Cook-Torrance, metallic-roughness | Complete
| 38 | Image-Based Lighting | Irradiance, prefiltered environment | Complete
| 39 | HDR Pipeline | Floating-point framebuffers, exposure, tone mapping | Complete
| 40 | Bloom | Bright pass, Gaussian blur, composite | Complete
| 41 | Color Grading | 3D LUT, parametric controls, saturation/contrast | Complete
| 42 | Material System | Material abstraction, parameter binding, shader variants | Complete
| 42b | glTF Material Maps | Metallic-roughness, occlusion and emissive maps bound per object from a glTF material | Complete
| 42c | Alpha and Double-Sided Surfaces | Alpha mask, blending by texture, back-face culling and double-sided surfaces | Complete

**Part XII: Multi-Path Rendering & Screen-Space Effects** Complete

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 43 | Scene Renderer Architecture | SceneRenderer, RenderPath strategy, ShadowPass, PostProcessPipeline | Complete
| 44 | Light Management & SSBOs | Shader Storage Buffer Objects, dynamic light count, std430 layout | Complete
| 45 | Depth & Normal Prepass | Multi-pass foundation, early-Z, shared depth texture, world-space normals, invariant positions | Complete
| 46 | Forward+ Rendering | Compute shaders, tile-based light culling, memory barriers, light range | Complete
| 47 | Deferred Rendering | G-buffer, MRT, geometry pass, deferred lighting pass, shader includes | Complete
| 48 | SSAO | Screen-space ambient occlusion, hemisphere sampling, bilateral blur | Complete
| 49 | Screen-Space Reflections | Ray marching in screen space, last frame and reprojection, blur by roughness, IBL fallback | Complete
| 50 | Render Path Comparison | Split-screen comparison, GPU timer queries, performance analysis, Sandbox UI cleanup | Complete

> **Why Scene Renderer First?** Before implementing new rendering techniques (Forward+, Deferred, SSAO, SSR), we extract the monolithic render code from SandboxApp into a composable SceneRenderer with swappable render paths. This architecture (Strategy Pattern) ensures each new technique plugs in cleanly without duplicating pipeline code.

> **Why Three Render Paths?** Each path has distinct strengths: Forward is simple and handles transparency well, Forward+ scales to hundreds of lights via compute shader culling, Deferred provides free depth+normals for screen-space effects. Comparing all three teaches when to use each in production.

**Deliverable**: Production-quality rendering in OpenGL with three swappable render paths, screen-space ambient occlusion, screen-space reflections, and a composable post-processing pipeline.

> **Transition Point**: Part XII completes the rendering foundation. The SceneRenderer architecture with swappable render paths provides the infrastructure for all future rendering features. Part XIII introduces ECS to organize game objects using these rendering capabilities.

---

## Phase 3: Engine Systems

**Part XIII: Entity-Component System** (Complete)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 51 | ECS with EnTT | Registry in the scene, handles, components, views, SceneObject as one component | Complete
| 52 | Core Components | Splits SceneObject into Transform, MeshRenderer and others; lights and camera as entities, switching entities off | Complete
| 53 | Systems Architecture | World transforms, hierarchy, order of systems, camera below a parent, glTF nodes | Complete

> **Production Features**: The Material System (Ch 42) and Multi-Path Rendering (Ch 43-50) provide the rendering foundation. ECS organizes game objects to use these capabilities efficiently.

**Part XIV: Engine Infrastructure** (Complete)

Programs and assets (Ch 54 to 57):

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 54 | Debug and Release Builds | `VP_DEBUG_BUILD`, debug context on request, error policy, exit code, log file, names in RenderDoc, first tests with doctest and CTest | Complete
| 55 | Projects and Paths | Project file, engine and project folders instead of the working directory and copied files, user folder for the log and the window places, a project outside of the repository | Complete
| 55b | Settings and Quality Levels | JSON settings file in the user folder, window and VSync, quality levels with measured values, shadow map size at runtime, files that people edit by hand | Complete
| 56 | Asset Manager | Paths as asset IDs, meshes and textures inside a glTF file, built-in meshes, one shared object for all users, pink texture for a missing file, freeing what nobody uses | Complete
| 56b | Shared Materials | Materials as assets with files of their own, editing one for all objects or making it unique, color space and orientation of a texture | Complete
| 57 | Hot Reload | Shaders, textures and materials reload when their file changes, the old version stays if the new one has an error, shaders keep their uniforms, errors with the right file and line | Complete

Scenes as files (Ch 58 to 60b):

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 58 | Component Registry | Name and fields per component type, inspector generated from them, adding and removing, duplicating an entity, one component as JSON and back | Complete
| 58b | Environment | Sky, image-based light, exposure, bloom and color grading as components, a sky as an asset, fields for colors and choices | Complete
| 58c | Sky and Atmosphere | Sky calculated from the direction of the sun: scattering, lookup tables, image-based light from it, style fields, night color | Complete
| 58d | Day and Night | Sun that follows the hour, stars, moon, moonlight, work spread over frames | Complete
| 59 | Scene Files | UUIDs, references between entities, an entity as a field type, pink cube for a missing mesh, materials inside a scene, unknown components, save and load, round-trip test | Complete
| 60 | Prefabs | A branch of the scene as a file, copies that are links, computed IDs, own values at the root, Duplicate and Unpack, missing prefabs | Complete
| 60b | Editing Prefabs | Copies in the open scene follow the file at once, entities are updated in place, Apply, Apply Root Values and Revert, prefabs inside prefabs | Complete

Running a game (Ch 61 to 66g):

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 61 | Debug Drawing | Lines, boxes and spheres for one frame, wide lines after the tone mapping, weaker behind objects, shapes of lights, cameras and the shadow map | Complete
| 62 | Bounds and Frustum Culling | Box around each mesh, planes from a matrix, one list for the camera and one for the sun, frozen view, CPU time of each stage of a frame | Complete
| 63 | Time | Game time instead of measured time: limit for long frames, pause, single steps, time scale, unscaled time for the camera | Complete
| 63b | Fixed Time Step | Steps of the same length for a simulation, smooth motion between two steps, debug lines from a step | Complete
| 64 | Input Actions | Named actions with types and their keys in a project file, one place that blocks them while the UI uses the input, one press for one fixed step, captured cursor, Escape belongs to the application, gamepad | Complete
| 65 | Scene Runtime | The engine owns the active scene and runs named systems in three phases, stop, switching scenes between two frames, first scene in the project file | Complete
| 65b | The Engine Draws | The engine owns the renderer and draws the active scene through its camera, a program without code for drawing | Complete
| 66 | Behaviours | Game logic for a single entity: a component with seven functions, a state for each one, two points of a frame for start, on and off, removing that waits, a barrier in the street | Complete
| 66b | Messages | One behaviour says what has happened, another one decides what it means. A message arrives at once, starts its receiver if it has to, and stops in a circle. Names for messages in the inspector, a switch for the barrier and for a lamp | Complete
| 66c | Timers and Coroutines | A story over time inside a behaviour: timers, and a function that waits in the middle for seconds, a frame, a step, a condition or another function. It stands still while the behaviour is off, and ends with it. The barrier closes by itself | Complete
| 66d | The Game as a Library | A game without `main()`, one player program that starts any game, safe unloading, MyGame as the example | Complete
| 66e | Reloading the Game | The player loads a new library while it runs, and starts the scene again: a stamp file from the build, copies, back to the old version after an exception, a hash of the headers, a new renderer at the same address | Complete
| 66f | A Tiny Complete Game | MyGame becomes DuckDuckRun, a real game: a duck crosses a street of toy cars in a living room. Cells, a hit as a message, the rules as one coroutine, two levels as files, a list of what the engine lacks. No change in the engine | Complete
| 66g | Bringing It to Life | Movement that does not touch the rules: squash and stretch, ducklings, shadows of a plant outside of the window, headlights, a flame, a camera that follows and shakes | Complete

> **Why This Order?** IDs and the component registry come before scene files, because a file can only refer to things that have a name that lasts. The inspector and undo of the editor use the same registry. Time, input and the scene runtime come before behaviours and physics, which run inside them.

> **Why a Sky Here?** A scene file should contain everything that a scene looks like, so the environment becomes a component before Ch 59. The two chapters after it use the same component for a sky that is calculated.

> **Left out on purpose**: a cache for compiled shaders, because Ch 99 brings one for SPIR-V. A job system for the world transforms, because 10000 entities need less than a millisecond (Ch 53).

**Deliverable**: Engine that runs scenes from files, with game logic in a library of its own.

---

## Phase 4: Editor

**Part XV: Editor Application** (In Progress)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 67 | Views | What belongs to one picture moves out of `SceneRenderer` into a view: camera, target, size, last frame. The engine owns the views, shadows and sky are made once for all. A second view in the Sandbox replaces the split screen of Ch 50 | Complete
| 67b | The Editor Program | ImGui with docking, exported by the engine, a program of its own, menu bar, viewport panel with the camera of the editor, console with the log, folder for the layout | Complete
| 67c | Preferences | A file for any object with fields, a window with search and reset, options for camera, viewport, rendering, console and power, keys that can be changed, a smooth camera that remembers its place, waiting while nothing happens | Complete
| 67d | Themes and Layouts | Themes as files with eleven colors, from which all others are calculated, hot reload and color pickers, an accent of the user, corners and spacing, fonts that scale with the display, layouts with names | Complete
| 67e | Scene Documents | New, Open, Save and Save As, a mark for unsaved changes, a question before they are lost, a scene as JSON text in memory, a new scene with camera, sun and sky | Complete
| 67f | Never Losing Work | A copy of what is not saved in the folder of the user, recovery after a crash, a new build of the game without losing changes, scene files that others change | Complete
| 68 | Installed Engine | Install rules, CMake package, a small public header for games, headers of the dependencies, a check that asks for the kind of compiler and not for its version, Debug games in a Release engine, a test project that uses only the installed copy | Complete
| 69 | Scene Hierarchy | Entity tree as a list of lines, search, sorting, icons from a font, selection of one or several entities as IDs, order and parents by dragging, switching on and off | Complete
| 69b | Editing Entities | Creating, deleting, renaming, duplicating, cut, copy and paste through the clipboard of the system, a branch of the scene as JSON text | Complete
| 69c | Changes in Copies | Every part of a prefab copy keeps its own values, or is gone, in scene files and in prefab files with others inside. Marks in the hierarchy, a menu with Revert, Apply and Unpack | Complete
| 69d | Missing Prefabs | A copy whose prefab is missing keeps its entry, and references to its parts stay, so that each scene can be saved. When the file comes back, the copy repairs itself. In the editor, Use Another File for a renamed one, and Add to Prefab, which writes the file at once | Complete
| 70 | Inspector and Properties | The components of one or many entities in the editor. Dragging shifts all, a change has a start and an end, calculations in number fields, defaults, lists with a search for entities and assets, one component or value as text for the clipboard, lock, adding and removing components | Complete
| 70b | Values of Copies | In a copy of a prefab: a mark at each value that is different, one value back to the file or into it, a list of all changes, single deleted parts that come back, Save as Prefab | Complete
| 70c | Values of Materials | The values of a material in the inspector, with textures and colors with alpha as fields. Where a material is saved and who shares it, Make Unique. Save writes only changed values into material files and prefabs | Complete
| 70d | Lists and Prefab References | Lists, prefabs and scenes as fields. A list is one value of a prefab copy. Elements can be added, removed and dragged, also for several entities. DuckDuckRun gets a third level: each lane has a list of cars and creates them at random | Complete
| 70e | Undo System | Command pattern, history, macros, shortcuts | Planned
| 71 | Viewport Tools | Picking with a picture of entity IDs, focus on the selection, grid, icons for lights and cameras, outline of a whole branch, statistics, drawing of a component in the viewport | Planned
| 71b | Gizmos | A handle for moving, written by hand: ray from the mouse, closest point on an axis. Then ImGuizmo for moving, rotating and scaling, local and world, snapping, several selected entities | Planned
| 71c | Play Mode | Play, pause, step and stop, going back to the text of the scene, a game view next to the scene view, input for the game or for the editor, an exception in the game stops only the game | Planned
| 72 | Asset Browser | File browsing, thumbnails, drag-and-drop, importing files that are dropped on the window, renaming with all references | Planned
| 72b | Materials and New Assets | Material editor with a preview, creating materials, scenes and prefabs, choosing textures | Planned
| 72c | Creating and Opening Projects | Start screen with New Project, Open Project and the last projects, a template for the four parts of a project (Ch 55), building the game code in the background with its errors in the console, loading it | Planned
| 73 | Project Settings | First scene, size and title of the window, the actions and their keys (Ch 64) | Planned
| 73b | Export | A folder or zip with player, game library and the assets that the game uses, the Sandbox and its assets get a repository of their own, release 0.1 | Planned
| 73c | Checkpoint Begins | Project of the game, made in the editor, playable with boxes: three visitors, one decision, one consequence | Planned

**What the planned chapters still need**

- **From Ch 67e on**: a new panel gets a field in `DescribePanels()` and a place in the default layout. A new color with a meaning goes into `Theme` and all three supplied themes, whose test asks for it (Ch 67d).
- **Ch 70e**: `SetValue()`, `NumberChange`, `AddComponent()`, `RemoveComponent()` and `ReadComponent()` (Ch 70) are the places where the inspector changes the scene. `NumberChange` has a start and an end, but texts and colors are written with each key and each movement. While the time runs (Ch 58d), `Hour` changes by itself, and undoing another field must not bring back an old hour.
- **Ch 70e**: a part of a prefab copy has no entry of its own in the scene (Ch 69c). To undo that it was deleted, the command has to bring back the entry of the whole copy.
- **Ch 70e**: `ApplyToPrefab()` (Ch 60b), `ApplyValue()` and `ApplyRemoval()` (Ch 70b) write a file and change all copies. To undo one of them, the command needs the old text of the file. To undo Save as Prefab, the entity becomes a normal one again, and the new file goes only if no other copy uses it.
- **Ch 70e**: `RevertValue()` and `RestorePart()` (Ch 70b) change the scene from the inspector too. Undoing `RevertValue()` is a change of one value, or of one component.
- **Ch 70e**: a value of a material (Ch 70c) belongs to a file and not to an entity. The command names the file and the place of the material in it. After Save, undoing it makes the file count as changed again.
- **Ch 70e**: `Arrange()` (Ch 70d) changes the order of a list. A list is one value, so undoing it writes the whole old list, with the references that wait for a missing prefab.
- **Ch 70e**: the history and the clipboard must not hold components of the game, for the same reason as in Ch 71c. They hold the ID of the entity, the name of the component and of the field, and a value as JSON. A name can be gone after a new build.
- **Ch 71**: all viewports share the one list of debug lines (Ch 61). `DebugLinePass` draws into the framebuffer that is bound, so it works for a viewport. It could draw the handle of Ch 71b too. But grid and handles must not appear in the game view, so the lines of the editor need a list of their own.
- **Ch 71**: the bounds of a room contain everything in it, so a click in the booth of Checkpoint would select the booth. The chapter draws entity IDs into a texture and reads one pixel.
- **Ch 71**: the outline (Ch 32) shows one entity with a mesh. The root of a model, a light and a camera have none.
- **Ch 71**: a component can bring a function that draws it in the viewport. Colliders (Ch 75), spot lights (Ch 80) and triggers use it.
- **Ch 71b**: dragging an object that has `SmoothMotion` works, because a value that is not from the last step is shown at once (Ch 63b). The next step goes on from there.
- **Ch 71b**: ImGuizmo has open problems in docked windows, so the chapter sets its draw list and its rectangle itself. A drag has to report its start and its end, for undo (Ch 70e).
- **Ch 71c**: decided: play mode does not copy the registry. The scene is written as JSON text in memory (Ch 67e) at the start, and read again at the end. A second `Scene` with behaviours would keep pointers into the library of the game after a reload, because `GameLibrary` empties only the scene of the runtime (Ch 66e). The same text serves the reload, automatic saving, undoing a deletion, and copy and paste.
- **Ch 71c**: while the game plays in the editor, the scene changes all the time. The star, the copy for a crash, `KeepScene()` and the watch of the scene file (Ch 67f) have to work with the text from before the start, or a recovery would bring back a scene in the middle of a game.
- **Ch 71c**: play mode has to start the clock of the game again, and to bring back pause and scale at its end. `GameClock` belongs to the engine (Ch 63). The camera of the editor needs unscaled time.
- **Ch 71c**: the lanes of DuckDuckRun (Ch 70d) are empty in the editor, because they create their cars in `OnStart()`. In play mode, the cars appear in the tree. They are `Transient`, so they are not in the text of the scene.
- **Ch 71c**: actions have no groups (Ch 64). Play mode has to switch the actions of the game on, and to free the cursor at its end. The editor does not use actions: its keys come from ImGui (Ch 67b).
- **Ch 71c**: the scene shares its material files with the editor (Ch 56b). The text does not contain them, so a change of a material in play mode would stay. `Assets::WriteChangedMaterials()` (Ch 70c) is the text of those that are not saved. At the end, all materials go back to their files, and then this text is read.
- **Ch 71c**: `SceneRuntime::GetScene()` always returns the same object (Ch 65). Going back empties this object and fills it from the text. `Clear()` calls `OnDestroy()` (Ch 66), and play mode begins with `OnStart()`. The handles of the entities are new afterwards, so the selection is kept as IDs.
- **Ch 71c**: systems of the game with `RunWhenStopped`, such as its camera and its keys (Ch 65), would compete with those of the editor.
- **Ch 71c**: a dock space covers the window, so ImGui wants the mouse everywhere, and every mouse action of the game is blocked (Ch 64). The game view has to give it free. The game also needs the size of this view and the place of the mouse in it.
- **Ch 71c**: `UIManager::StartOverlay()` places text in a corner of the window. In the editor, it belongs into the game view.
- **Ch 71c**: an exception from a behaviour ends the program today. In the editor, it stops play mode, goes to the console, and the scene comes back.
- **Ch 71c**: the captured cursor needs a fixed key that always gives it back to the editor. Ch 77 depends on it.
- **Ch 71c**: each viewport is a view of its own (Ch 67), with its own last frame for SSR. All views show the debug lines, and the game view must not show those of the editor, so a view needs a switch for them.
- **Ch 71c**: what the game changes while it plays must not go into the history of undo (Ch 70e), and Ctrl+Z after the end of play mode still undoes the last change before the start.
- **Ch 72**: the ID of an asset is its path (Ch 56). If the browser renames or moves a file, it must change the path in the scene files, material files and prefab files too.
- **Ch 72b**: a plain editor for the material of today. Ch 83b replaces its inside, when the shader declares the parameters.
- **Ch 72b**: with this chapter, the editor can do everything that the panels of the Sandbox do for scenes, objects and prefabs. Remove those panels there. The Sandbox stays, as the program that tests single features of the engine and compares pictures, also for the Vulkan renderer.
- **Ch 72c**: a reload gives the renderer of the engine new contents (Ch 66e). A pointer to the renderer stays valid, one to `GetPostProcess()` or to a texture of it does not, and all settings are back at the defaults.
- **Ch 72c**: `Paths::Init()` reads one project at the start of the program, from the paths file that CMake wrote. The editor needs a way to name another one. Since Ch 66d, each program takes a paths file as its argument, but still only once, at the start.
- **Ch 72c**: the installed editor (Ch 68) needs a paths file as its argument, and shows an error without one. The start screen replaces that. To open a project without a paths file, the editor has to find the resources of the engine relative to itself: `../share/vizpsyche/resources`.
- **Ch 72c**: the paths file of a game is in the build folder of the game if the engine is installed (Ch 68), with Visual Studio in the folder of the configuration. The template uses `find_package`. The editor gives `CMAKE_PREFIX_PATH` itself, because it is in the package.
- **Ch 72c**: a project is C++ code with a `CMakeLists.txt`, so creating one needs CMake and a compiler on the computer. It uses the package of Ch 68, which stops CMake with a reason if the kind or the version of the compiler does not fit. The editor shows this reason.
- **Ch 72c**: to build a game from the editor, starting the build is enough. The stamp file tells the engine when the library is complete (Ch 66e). If a header of the engine has changed, the editor itself has to be started again.
- **Ch 72c**: two projects with the same name share one user folder (Ch 55). The list of the last projects belongs to the editor, not to a project.
- **Ch 72c**: the engine cannot start another program and has no threads. The build must not block the window, and its output is read piece by piece.
- **Ch 72c**: on Windows, a debugger that is attached probably locks the `.pdb` file of the game (Ch 66e), so each build needs another name for it. This has not been tried.
- **Ch 72c**: `assets/input.json` and the layout of ImGui are read once in `Engine::Init()`, before a project is open.
- **Ch 72c**: `SceneFiles` looks for the recovery of the project (Ch 67f) in its constructor, before the first scene. The start screen has no project yet, so this has to move to the moment when a project is opened.
- **Ch 73b**: the paths file names the library of the game with an absolute path (Ch 66d). `Paths` also reads relative ones, so the export writes its own file. A game cannot choose the size or the icon of its window yet, and an exported game should start without an argument, from a paths file with the name of the player.
- **Ch 73b**: with `HotReload`, a game without its stamp file `<library>.stamp` does not start, and the library is copied to the folder of the user (Ch 66e). An exported game needs neither, so its player sets `HotReload` to `false`. Then shaders and textures are not watched either.
- **Ch 73b**: the export follows scenes, prefabs, materials and textures, because a folder of downloaded assets can be much larger than what a game uses. A field that refers to an asset (Ch 70c), a prefab or another scene (Ch 70d), alone or in a list, is followed too. Only an asset that C++ code names as plain text needs a list in the project file.
- **Ch 73b**: the street scene uses `Spin`, `Barrier`, `Switch` and `Lamp`, components of the Sandbox, so the example project needs a game library (Ch 66d). They move out of the Sandbox, which has a `Spin` of its own that would refuse the one of a game.
- **Ch 73b**: the Duck has a license of its own (SCEA) and should be replaced. The gold leaf comes from a Khronos sample and needs a credit (CC BY 4.0). The stones, bricks and houses are from Poly Haven (CC0) and need none, but the repository does not contain them, so the export has to run on a computer that has them. A file lists the licenses of all assets and libraries.
- **Ch 73b**: on Linux, a release runs only on systems with the same C library or a newer one, so it is built in a container with the oldest supported system. On Windows, it needs the Visual C++ runtime, and an exported game opens no console.
- **Ch 73b**: the assets of the Sandbox are in `Sandbox/assets` since Ch 55. A repository of their own changes the links to new versions of scenes and prefabs, `replay.py`, `terminal.py` and the `README.md` of the engine. Asset IDs stay the same. The sky image in `VizEngine/src/resources` is used only by the Sandbox too. Moving it changes its ID, and Ch 30 downloads it from `main`, so that link needs a fixed commit first.
- **Ch 73b**: `CMakeLists.txt` gives the version 1.0.0, which must become 0.1.0.
- **Ch 73b**: the package (Ch 68) has 217 MB with debug information, and the engine library 6.4 MB without it. The release has to decide if the debug information is a download of its own. One download with a Release engine is enough for both build types, on Windows too.
- **Ch 73b**: the package contains glm, EnTT, spdlog, glad, GLFW, ImGui, stb_image and tinygltf, without their license texts (Ch 68).
- **Ch 73b**: `build.bat` and the package have not been tried with Visual Studio. `clang-cl` with the libraries of Microsoft (`xwin`), in Wine, passes all tests (Ch 68).
- **Ch 73b**: an exported game leaves out `resources/editor`, the themes and fonts of the editor (Ch 67d). The installed engine (Ch 68) contains it.
- **Ch 73c**: the game is in this repository, but it is built only against the installed engine, so it tests what users get. Downloads of models and sounds from this repository need a change in `replay.py`, which reads them as text.
- **Ch 73c**: 0.1 is made after Ch 73b, but published only when Ch 73c has been built with it. The first real use shows what is missing.

> **Why Before Physics?** From Ch 73c on, the game itself is made in the editor. A project can be created, built and played without writing the scene in C++. Every later system is then tried in a real project instead of in the Sandbox. The price: the systems of Phase 5 bring their own additions to the editor.

**Deliverable**: Release 0.1, an editor that creates, opens and exports projects, and the first playable version of Checkpoint.

---

## Phase 5: Physics and Runtime Systems

**Part XVI: Physics** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 74 | Physics World | Jolt setup, simulation in the fixed time step, debug draw | Planned
| 75 | Collision System | Shapes, layers, filtering, triggers | Planned
| 76 | Queries and Raycasting | Ray and shape queries against bodies. Picking in the editor stays with the entity IDs (Ch 71) | Planned
| 77 | Character Controller | Kinematic body, ground detection, slopes | Planned
| 78 | Physics Debugging | Visualization, profiling, common issues | Planned

**Part XVII: Runtime Systems** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 79 | Background Loading | One worker thread reads and decodes, the main thread uploads, placeholder until an asset is ready | Planned
| 80 | Spot Lights and Their Shadows | Spot light in all three render paths, shadow map with perspective projection | Planned
| 81 | Fitting the Sun Shadow | The box of the sun's shadow map follows the view instead of the world origin | Planned
| 82 | Transform Animation | glTF node animation, keyframes, tweens for doors, stamps and papers | Planned
| 83 | Shader Variants | Defines per variant, one lit shader for single and instanced objects, PBR for instanced objects | Planned
| 83b | Shader Materials | The shader declares its parameters, a material is a shader with values, inspector and material file come from the shader, one surface function for all passes | Planned
| 84 | Skeletal Animation | glTF skins, joint matrices, skinning in every pass that draws meshes, blending two clips | Planned
| 85 | 2D Drawing and Text | Font atlas, batch of quads, text on the screen and into a texture | Planned
| 86 | Game UI | HUD, menus, buttons, prompts, input from mouse and gamepad | Planned
| 87 | Audio | miniaudio, source and listener components, 3D sound, ambience | Planned

> **Why After the Editor?** The component registry (Ch 58) gives a new component its fields in the inspector, its place in the scene file and its copy for play mode. So each system is built and tried in the editor. What the registry cannot give is part of the chapter that adds the component: the shape of a collider, the cone of a spot light, a preview of an animation.

**What the planned chapters still need**

- **Ch 74**: a physics body has a place in the world, a `Transform` is relative to the parent. The scene needs a function that sets the world place of an entity. World transforms may have to run before and after the simulation. `Transform` stores angles, so each result needs a conversion from a quaternion.
- **Ch 74**: the simulation is a system in the phase `FixedStep` (Ch 65). It comes after the behaviours (Ch 66), so a force from `OnFixedUpdate()` acts in the same step. Its place among the other systems must be decided. It writes `Transform`, and its bodies get `SmoothMotion` (Ch 63b). A step reads `ComputeWorldMatrix()`, not `WorldTransform`. Lines from a step already stay until the next one.
- **Ch 77**: the player walks in Checkpoint from here on. The cursor is captured the whole time, not only while a button is held (Ch 64). `UIManager` keeps ImGui from using the invisible cursor since Ch 67b.
- **Ch 78**: ends with release 0.5.
- **Ch 75**: `Mesh` keeps no vertices in main memory. Shapes made from a mesh need them.
- **Ch 75**: a trigger calls `Messages::Send(scene, receiver, message, sender)` (Ch 66b). The message is a struct with data, so it has no name for the inspector. The entity that has entered is a field of it, or the sender. Jolt reports contacts from its own threads, and `Send()` works only on the main thread, so they wait in a list until the step is over. An entity in the list can be gone by then, `Send()` accepts that and returns 0. A message goes to one entity only, so a trigger at a child does not reach the behaviour at the root by itself.
- **Ch 75**: DuckDuckRun tests its cars against the duck by hand, with boxes that were measured (Ch 66f). Physics can replace this test. The message `Hit` stays.
- **Ch 79**: `Shader` and `Texture` read the file and create the OpenGL object in one step. That has to be split, because only the main thread has the OpenGL context.
- **Ch 79**: `LoadScene()` empties the scene first, and `SceneRuntime` does it between two frames (Ch 65). A scene that loads over several frames would be visible half finished.
- **Ch 79**: a placeholder can stand in for a mesh or a texture. A model that is not loaded has no nodes yet, so `Scene::Add(model)` cannot run before.
- **Before Ch 80**: a decision about the three render paths. Each new kind of light costs work in all of them, and again on Vulkan (Ch 101, 102, 108). Measure them with a second view that has the camera and size of the window and another path (Ch 67): a room with few lights, a street with many, objects behind each other, glass, in a release build and on more than one GPU. Then decide which ones get new features. The others keep working as they are, because no chapter takes code away without a reason. The rows of Ch 80, 101, 102 and 108 follow the decision.
- **Ch 80**: `DebugDraw::Frustum()` can show the cone of a spot light as the view of its shadow map (Ch 61). It is one more view, so it needs one more list from `SceneRenderer::CollectVisible()` (Ch 62).
- **Ch 81**: the box of the shadow map is visible since Ch 61, through `ShadowPass::GetLastResult()`. `ShadowPass::ComputeLightSpaceMatrix()` is public since Ch 62, and the list of shadow casters follows it.
- **Ch 83**: instanced objects are always drawn (Ch 62), because their matrices are only on the GPU.
- **Ch 84**: the box of a mesh is made once from its vertices (Ch 62). An animated mesh leaves it, so it needs a box of its own.
- **Ch 80**: the headlights of DuckDuckRun are point lights in front of the cars (Ch 66g). Real cones are a good example.
- **Ch 83**: the plant in Ch 66g has 125 leaves and stems that are drawn one by one, and costs 1.3 ms. It is a good test for instances in a scene file.
- **Ch 83**: the matrices of `Instances` are not in a scene file, because so far code makes them (Ch 59). Instances that somebody places must be saved.
- **Ch 83b**: the list `Materials` in a scene file or a prefab file has the format of the `.material` files (Ch 59), so it changes with it.
- **Ch 83b**: the format of the `.material` files (Ch 56b) changes, and the material controls of the Sandbox, still written by hand after Ch 58, go away. `DrawField()` can show the parameters.
- **Ch 83 and 83b**: games use this shader format, and 1.0 fixes it. It should already declare parameters in blocks with fixed bindings, because Vulkan has no loose uniforms. Then only the inside of the engine changes in Ch 99.
- **Ch 86**: DuckDuckRun shows its text as an overlay of ImGui, with one size in one corner (Ch 66f).
- **Ch 86**: the player cannot choose keys yet (Ch 64). A page for that needs a second file in the folder of the user, on top of `assets/input.json`. A menu needs a group of actions of its own, and has to work with the gamepad.

**Deliverable**: Complete engine with physics, animation, game UI and audio, all of it usable in the editor.

---

## Phase 6: Game Development

**Part XVIII: Game Systems** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 88 | First-Person Controller | How the walking of Ch 77 feels: head height, steps, sprinting | Planned
| 89 | Object Interaction | Pick up, inspect, place | Planned
| 90 | Document System | Inspection UI, stamps, decisions | Planned
| 91 | Game State | State machine, transitions, saved games | Planned

**Part XIX: Polish and Ship** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 92 | Visual Polish | Particles, anti-aliasing (FXAA, before the debug lines of Ch 61), tuning | Planned
| 92b | Flat Clouds | High, thin clouds as a layer of the sky (Ch 58c) | Planned
| 92c | Volumetric Clouds | Low, thick clouds with ray marching, reuse of earlier frames | Planned
| 93 | Performance | Profiling, draw sorting, uniform buffer for the camera, optimization | Planned
| 94 | Distribution | Release 1.0 on the base of the export (Ch 73b): optimized builds, credits, icon, version, test on clean computers | Planned

**What the planned chapters still need**

- **Ch 91**: waiting timers and coroutines are not saved (Ch 66c). A saved game contains the registered fields of a behaviour, and `OnStart()` makes the rest from them (Ch 66). So a story begins again, and cannot go on in the middle. The barrier shows the way: `IsOpen` is saved, and `OnStart()` starts the closing again.

**Deliverable**: Release 1.0, the complete game on OpenGL.

---

## Phase 7: Modern Graphics

> **Why Last?** The game is finished before this work starts, and the Vulkan renderer has a complete program to be compared with. The price: there are more passes to move than today.

> **Why Not a Library?** NVRHI would hide memory, barriers and descriptors, and it has no OpenGL backend, so OpenGL would be lost. With a layer of our own, the reader writes these parts, and everything that the earlier chapters built keeps working.

> **How Both Stay**: A thin layer lies between the passes and the graphics API. It has the shape of Vulkan, and OpenGL imitates it. First all passes move to the layer while it still runs on OpenGL, and the pictures must stay the same. Then Vulkan is added behind it. So each pass exists once.

**Part XX: Raw Vulkan** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 95 | Vulkan Triangle | A small program of its own: GPU queues and command processors, instance, device, validation layers, command buffers, fences and semaphores, first pipeline, GLSL to SPIR-V | Planned
| 96 | Vulkan Textured Cube | Memory heaps and allocation, staging, barriers and layouts for an upload, depth buffer, descriptor sets | Planned

**Part XXI: Two Backends** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 97 | A Rendering Layer | Pipelines, binding groups, command lists, rules for bindings, which OpenGL class each part replaces. D3D12 devices, command lists, descriptor heaps and root signatures as a comparison | Planned
| 98 | OpenGL Behind the Layer | Buffers, textures and pipelines on OpenGL, formats and depth range that both APIs support, reading pictures back to compare them | Planned
| 99 | Shaders for Both | Uniform blocks instead of loose uniforms, one GLSL source, SPIR-V compiled offline and in the editor, cache. HLSL, DXC and DXIL as a comparison | Planned
| 100 | Shader Permutations | The variants of Ch 83 compiled offline, caching, reflection | Planned
| 101 | Moving Shadows and Render Paths | All shadow maps, prepass, Forward and Deferred on the layer | Planned
| 102 | Moving Compute and Screen Space | Light culling of Forward+, SSAO, SSR | Planned
| 103 | Moving the Rest | Sky, clouds, particles, post-processing, debug lines, 2D drawing | Planned
| 104 | Vulkan Device and Swapchain | Choosing the API at the start, window without an OpenGL context, frames in flight, presenting, resize, debug names | Planned
| 105 | Vulkan Resources | Buffers, textures, views, memory and residency, mipmap generation | Planned
| 106 | Vulkan Pipelines and Bindings | Graphics and compute pipelines, pipeline cache, GPU timers, reloading a shader | Planned
| 107 | The UI on Vulkan | ImGui backend, its textures as descriptor sets, 2D drawing and text, viewport of the editor | Planned
| 108 | Shadows and Render Paths on Vulkan | Barriers by hand, also between compute and graphics, comparison with the OpenGL pictures | Planned
| 109 | The Other Passes on Vulkan | Screen-space effects, sky, post-processing, the whole game on both APIs | Planned

**Part XXII: Frame Architecture** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 110 | Render Graph Concepts | Frame graphs, resource lifetimes, render passes, hazards of a whole frame | Planned
| 111 | Implementing Render Graph | Automatic barriers, resource aliasing, pass ordering, async compute | Planned

> **Production Features**: Render Graph automates resource barriers, enables async compute, and optimizes resource memory usage through aliasing.

**What the planned chapters still need**

- **Ch 97**: OpenGL has separate numbers for textures and storage buffers, a set in Vulkan has not. Today `u_AlbedoTexture` and the buffer of the lights both have binding 0. `set` and `push_constant` do not compile for OpenGL, and `gl_VertexID` and `gl_InstanceID` have other names in Vulkan. Macros can hide these differences. Combined samplers work in both.
- **Ch 97**: 35 direct OpenGL calls are outside of `OpenGL/`: `SkyAtmosphere` 10, `Bloom` 6, `Engine` 5, `Skybox` 5, `SSREffect` 4, `SSAOEffect` 2, `DebugLinePass` 2, `DeferredRenderPath` 1. Most bind textures, set states or make mipmaps. No new ones until then, and each one moves behind the layer together with its pass (Ch 101 to 103). The five in `Engine` belong to the choice of the API (Ch 104).
- **Ch 97**: the raw classes `Shader`, `Texture` and `Framebuffer` stay public, but they work only when the program starts with OpenGL. The types of the layer get other names. A game made with 1.0 starts with OpenGL.
- **Ch 98**: many GPUs cannot use textures with three channels in Vulkan, and some have no 24 bit depth. The engine uses RGB16F, RGB8 and D24S8. They become RGBA16F, RGBA8 and a 32 bit depth. New OpenGL pictures for the comparison are taken after this step.
- **Ch 98**: `glClipControl(GL_LOWER_LEFT, GL_ZERO_TO_ONE)` gives OpenGL the depth range of Vulkan and keeps the direction of rendered textures. Only the presented picture is flipped, and front faces change sides in the Vulkan backend. The new depth range changes `view_position.glsl`, `ssr.shader`, `deferred_lighting.shader`, `light_culling.shader`, `pbr_lighting.glsl`, the near plane in `Bounds.cpp`, `DebugDraw.cpp` and every projection matrix.
- **Ch 99**: about 150 loose uniforms move into blocks, and members of a block cannot have default values. The old functions `Shader::Set...()` have to work until Ch 103, so that each chapter compiles.
- **Ch 99**: hot reload (Ch 57) and the shaders of a project (Ch 83b) need a compiler in the editor. The player gets only compiled files.

**Deliverable**: Release 2.0, the engine and the game on Vulkan and OpenGL, with render graph and shader pipeline.

---

## Gaps in the Finished Chapters

Found in a review of Chapters 0 to 53 on 2026-12-25. Each one is closed in a planned chapter, which extends the existing code, so the diffs of the finished chapters stay valid. One was fixed in its own chapter: since Ch 26, the camera ignores input that the UI uses. One is closed: since Ch 55, the program finds its files from any working directory. Another one too: since Ch 62, no pass draws the objects outside of its view, except for instanced ones. Since Ch 63, a long frame no longer gives a large time step. Since Ch 64, Escape does not close the program, and the cursor can be captured. And since Ch 65 and 65b, the scene, the order of a frame and the drawing belong to the engine.

| Gap | Where in the code | Closed in |
|-----|-------------------|-----------|
| No spot light, and only the sun has a shadow | `Light.h`, `ShadowPass` | 80 |
| The shadow map covers only a fixed box around the world origin | `ShadowPass::ComputeLightSpaceMatrix()` | 81 |
| Instanced objects have simple lighting: only the sun, no received shadows, no IBL | `instanced.shader` | 83 |
| No anti-aliasing | `PostProcessPipeline` | 92 |
| No draw sorting for opaque objects, camera matrices are set per shader | Render paths | 93 |

Left as they are: shadows of point lights and cascaded shadow maps.

---

## Book Structure

| Part | Title | Chapters | Status |
|------|-------|----------|--------|
| I | Getting Started | 0–5 | Complete |
| II | OpenGL Foundations | 6–8 | Complete |
| III | GPU Abstractions | 9–12 | Complete |
| IV | Engine Architecture | 13–16 | Complete |
| V | Lighting | 17 | Complete |
| VI | Asset Loading | 18–20 | Complete |
| VII | Input and Controls | 21–22 | Complete |
| VIII | Application Lifecycle | 23–26 | Complete |
| IX | Advanced Techniques | 27–31 | Complete |
| X | OpenGL Essentials | 32–35 | Complete |
| XI | Physically Based Rendering | 36–42c | Complete |
| XII | Multi-Path Rendering & Screen-Space Effects | 43–50 | Complete |
| XIII | Entity-Component System | 51–53 | Complete |
| XIV | Engine Infrastructure | 54–66g | Complete |
| XV | Editor | 67–73c | In Progress |
| XVI | Physics | 74–78 | Planned |
| XVII | Runtime Systems | 79–87 | Planned |
| XVIII | Game Systems | 88–91 | Planned |
| XIX | Polish and Ship | 92–94 | Planned |
| XX | Raw Vulkan | 95–96 | Planned |
| XXI | Two Backends | 97–109 | Planned |
| XXII | Frame Architecture | 110–111 | Planned |

**Total**: chapters 0–111, 42b, 42c, 55b, 56b, 58b, 58c, 58d, 60b, 63b, 65b, 66b, 66c, 66d, 66e, 66f, 66g, 67b, 67c, 67d, 67e, 67f, 69b, 69c, 69d, 70b, 70c, 70d, 70e, 71b, 71c, 72b, 72c, 73b, 73c, 83b, 92b and 92c, across 22 parts

---

## Architectural Philosophy: Layered Learning

VizPsyche uses a **layered architecture** that maintains educational primitives while adding production features:

```
┌─────────────────────────────────────────────────┐
│  Production Layer (Ch 51+)                      │
│  - ECS organizes game objects                   │
│  - Asset Manager with hot-reload                │
│  - Render Graph automates pass ordering         │
└─────────────────────────────────────────────────┘
                     ↓ (uses)
┌─────────────────────────────────────────────────┐
│  Rendering Layer (Ch 43-50)                     │
│  - SceneRenderer orchestrates multi-pass        │
│  - Swappable render paths (Fwd/Fwd+/Deferred)  │
│  - Screen-space effects (SSAO, SSR)             │
│  - Material System manages shader parameters    │
└─────────────────────────────────────────────────┘
                     ↓ (uses)
┌─────────────────────────────────────────────────┐
│  Educational Layer (Ch 1-42) - Always Available │
│  - Direct Framebuffer, Shader, Texture access   │
│  - Manual render passes                         │
│  - Raw OpenGL understanding                     │
└─────────────────────────────────────────────────┘
```

### Design Principle: **Opt-In Complexity**

**Chapters 1-42** (Educational):
- Students implement techniques manually (shadow mapping, PBR, bloom)
- Direct access to primitives (framebuffers, shaders, textures)
- Understand **how** rendering techniques work

**Chapters 43-50** (Rendering Architecture):
- SceneRenderer automates multi-pass rendering
- Strategy Pattern enables swappable render paths
- Screen-space effects build on depth/normal prepass
- **Students appreciate architecture because they built the manual version first**

**Chapters 51+** (Production):
- ECS organizes game objects with rendering capabilities
- Asset Manager with hot-reload enables rapid iteration
- Render Graph automates resource barriers and pass ordering

### Transition Example:

```cpp
// Educational approach (manual, Chapters 1-42)
void OnRender() {
    // Shadow pass
    m_ShadowFramebuffer->Bind();
    renderer.ClearDepth();
    m_ShadowShader->Bind();
    // ... 20 lines of manual setup ...

    // Main pass
    // ... 30 lines of lighting setup ...
}

// Rendering Architecture (Chapter 43+)
void OnRender() {
    m_SceneRenderer->Render(m_Scene, m_Camera, renderer); // ONE LINE!
    // SceneRenderer internally does what you built
}

// The engine draws (Chapter 65b+)
// Nothing. A scene with a camera is enough
```

**Key Insight**: Both approaches coexist. Students can bypass SceneRenderer and use raw primitives (in `OnRender()`, with a scene that has no camera) when needed for custom effects or learning.

---

## Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| OpenGL before abstraction | Learn concretely before abstracting |
| OpenGL Essentials before PBR | Depth/stencil, blending, normal mapping are prerequisites |
| Scene Renderer before Deferred | Architecture enables clean render path plug-in |
| Forward+ before Deferred | Compute shaders + tile culling are simpler than full G-buffer |
| SSAO before SSR | Both read depth and normals before the lighting, in all three paths. SSAO teaches the comparison with the depth buffer, SSR adds the ray and the last frame |
| Raw Vulkan before our own layer | The reader has done by hand what the layer hides |
| Our own layer instead of NVRHI | OpenGL stays, and memory, barriers and descriptors are part of the book |
| Passes move to the layer before Vulkan exists | Each step can be compared with a picture that is known to be right |
| Shaders stay in GLSL | Vulkan does not need HLSL, and the reader knows the shaders |
| Modern graphics after the game | The work touches every pass. The game does not have to wait for it |
| Prebuilt engine for C++ programmers | Nobody has to build the engine to use it. Scripting can follow on top of the behaviours |
| Checkpoint starts before physics | The game shows what the later systems must do, and early whether it is fun |
| Installed engine before projects | A new project uses the installed engine |
| Undo right after the inspector | Gizmos, asset browser and materials are written with commands from the start |
| Play mode with a scene as text, not a copied registry | No component of the game outlives its library, and one mechanism serves five purposes |
| Own handle, then ImGuizmo | The mathematics is taught, and the editor gets complete gizmos |
| Sandbox stays after the editor | It tests single features and compares pictures of both APIs |
| Component registry before scene files | Files, inspector, undo and play mode use one description of each component |
| Editor before physics and the runtime systems | Projects can be used much earlier, and each later system is built and tried in the editor |
| Shader variants before skeletal animation | Without them, skinning would double the shader files of every pass that draws meshes |
| Separate shader permutations chapter | Complex system affecting entire pipeline |
| Render graph as its own part | Modern architecture, enables async compute |
| Asset browser in editor | Essential for content creation workflow |
| Physics debugging chapter | Real projects need debugging tools |
| **Material System before Scene Renderer** | **Bridge manual rendering to composable architecture** |

---

## Cross-platform support
 - Linux builds and runs with GCC and Clang: `main()` no longer sits behind `VP_PLATFORM_WINDOWS`, and `VertexBufferLayout`'s specialisations moved to namespace scope. The chapters give the build steps for Windows and Linux.
 - `VP_DEBUG_BREAK()` works on Windows, GCC and Clang.
 - `build.bat` is for Windows only. On Linux, run CMake directly.

## Future Considerations

- **Scripting**: Lua or C# integration, on top of the behaviours in C++ (Ch 66)
- **Cross-Platform**: macOS support (its OpenGL stops at 4.1, so this needs our Vulkan backend on a layer such as MoltenVK)
- **Networking**: Multiplayer foundations
- **D3D12**: a third backend behind the layer of Ch 97, for Windows only
- **Ray Tracing**: with the Vulkan extension `VK_KHR_ray_tracing_pipeline`, only on Vulkan
- **Mesh Shaders**: Modern geometry pipeline
- **Virtual Texturing**: Large world streaming
