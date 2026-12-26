# VizPsyche: Master Roadmap

> **Vision**: Build a game engine, make a game with it, document the journey.

---

## Project Direction

| Aspect | Decision |
|--------|----------|
| **Game** | First-Person Puzzle (Papers Please inspired) |
| **Graphics API** | OpenGL up to the finished game, then NVRHI for Vulkan and D3D12 |
| **Libraries** | Production libraries (EnTT, Jolt, miniaudio, NVRHI) |
| **Editor** | Featured but practical |
| **Audience** | Intermediate (assumes C++ and graphics fundamentals) |
| **Learning Goal** | Deep understanding of modern graphics APIs |

---

## Current State

At the end of Chapter 65b, the engine contains:

| Layer | Components |
|-------|------------|
| **Core** | Assets, Bounds, Camera, ComponentFile, ComponentRegistry, CPUTimer, FileWatch, GameClock, Input, InputActions, Light, Material, MaterialFile, Mesh, Model, Paths, Prefab, Scene, SceneFile, SceneRuntime, Settings, TimeAverages, Transform, UUID |
| **OpenGL** | Buffers, ShaderStorageBuffer, Shader, Texture, Texture3D, Renderer, Framebuffer, CubemapUtils, FullscreenQuad, GPUTimer, GLFWManager |
| **Renderer** | SceneRenderer, RenderPath, ForwardRenderPath, ForwardPlusRenderPath, DeferredRenderPath, ShadowPass (with instanced shadows), DepthNormalPrepass, SSAOEffect, SSREffect, PostProcessPipeline, LightManager, PBRMaterial, RenderMaterial, UnlitMaterial, MaterialFactory, Bloom, Sky, SkyAtmosphere, Skybox, DebugDraw, DebugLinePass, EntityShapes |
| **Events** | EventDispatcher, window, keyboard and mouse events |
| **GUI** | UIManager (Dear ImGui), Inspector |
| **Tests** | Transform, Scene, Paths, Settings, asset IDs, material files, watched files, the component registry, the light of sun and moon, scene files, prefabs, debug shapes, culling, the clock of the game, fixed steps, input actions, and the scene runtime (doctest, CTest) |
| **Assets** | glTF loader (tinygltf), stb_image |
| **Entities** | EnTT registry in Scene. Components: Transform, Name, MeshRenderer, Instances, PointLight, DirectionalLight, CameraLens, Disabled, Hierarchy, WorldTransform, Inactive, Environment, PostProcessing, Atmosphere, Identity, Transient, UnknownComponents, PrefabCopy, PrefabPart, SmoothMotion |

---

## Key Libraries

| Purpose | Library | Part |
|---------|---------|------|
| Entity-Component System | EnTT | XIII |
| Serialization | nlohmann/json | XIV |
| Physics | Jolt Physics | XVI |
| Audio | miniaudio | XVII |
| Graphics Abstraction | NVRHI | XXI |

---

## The Game: Checkpoint

**Genre**: First-Person Puzzle
**Inspiration**: Papers Please
**Scope**: 5–10 minute experience

**Concept**: The player is a bureaucrat in a surreal 3D checkpoint. Examine documents, inspect objects, interrogate visitors. Make decisions. Face consequences.

---

## Pedagogical Approach

| Stage | API | Purpose |
|-------|-----|---------|
| **Learn** | OpenGL | Concrete, immediate feedback, understand GPU concepts |
| **Understand** | Vulkan/D3D12 theory | Explicit memory, command buffers, synchronization |
| **Abstract** | NVRHI | Production-ready, portable, informed abstraction |

---

## Development Phases

| Phase | Focus | Parts | Chapters | Status |
|-------|-------|-------|----------|--------|
| 1. Foundation | Engine/Application separation | VIII | 23–26 | Complete
| 2. Advanced OpenGL | OpenGL essentials, PBR, multi-path rendering, screen-space | IX–XII | 27–50 | Complete
| 3. Engine Systems | ECS, infrastructure | XIII–XIV | 51–66 | (In Progress)
| 4. Editor | Scene editor, creating and opening projects | XV | 67–73 | (Not Started)
| 5. Physics and Runtime Systems | Physics, loading, lights, animation, game UI, audio | XVI–XVII | 74–87 | (Not Started)
| 6. Game Development | Checkpoint puzzle game | XVIII–XIX | 88–94 | (Not Started)
| 7. Modern Graphics | Vulkan/D3D12 concepts, NVRHI, render graph | XX–XXII | 95–110 | (Not Started)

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

**Part XIV: Engine Infrastructure** (In Progress)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 54 | Debug and Release Builds | `VP_DEBUG_BUILD`, debug context on request, error policy, exit code, log file, names in RenderDoc, first tests with doctest and CTest | Complete
| 55 | Projects and Paths | Project file, engine and project folders instead of the working directory and copied files, user folder for the log and the window places, a project outside of the repository | Complete
| 55b | Settings and Quality Levels | JSON settings file in the user folder, window and VSync, quality levels with measured values, shadow map size at runtime, files that people edit by hand | Complete
| 56 | Asset Manager | Paths as asset IDs, meshes and textures inside a glTF file, built-in meshes, one shared object for all users, pink texture for a missing file, freeing what nobody uses | Complete
| 56b | Shared Materials | Materials as assets with files of their own, editing one for all objects or making it unique, color space and orientation of a texture | Complete
| 57 | Hot Reload | Shaders, textures and materials reload when their file changes, the old version stays if the new one has an error, shaders keep their uniforms, errors with the right file and line | Complete
| 58 | Component Registry | Name and fields per component type, inspector generated from them, adding and removing, duplicating an entity, one component as JSON and back | Complete
| 58b | Environment | Sky, image-based light, exposure, bloom and color grading as components, a sky as an asset, fields for colors and choices | Complete
| 58c | Sky and Atmosphere | Sky calculated from the direction of the sun: scattering, lookup tables, image-based light from it, style fields, night color | Complete
| 58d | Day and Night | Sun that follows the hour, stars, moon, moonlight, work spread over frames | Complete
| 59 | Scene Files | UUIDs, references between entities, an entity as a field type, pink cube for a missing mesh, materials inside a scene, unknown components, save and load, round-trip test | Complete
| 60 | Prefabs | A branch of the scene as a file, copies that are links, computed IDs, own values at the root, Duplicate and Unpack, missing prefabs | Complete
| 60b | Editing Prefabs | Copies in the open scene follow the file at once, entities are updated in place, Apply, Apply Root Values and Revert, prefabs inside prefabs | Complete
| 61 | Debug Drawing | Lines, boxes and spheres for one frame, wide lines after the tone mapping, weaker behind objects, shapes of lights, cameras and the shadow map | Complete
| 62 | Bounds and Frustum Culling | Box around each mesh, planes from a matrix, one list for the camera and one for the sun, frozen view, CPU time of each stage of a frame | Complete
| 63 | Time | Game time instead of measured time: limit for long frames, pause, single steps, time scale, unscaled time for the camera | Complete
| 63b | Fixed Time Step | Steps of the same length for a simulation, smooth motion between two steps, debug lines from a step | Complete
| 64 | Input Actions | Named actions with types and their keys in a project file, one place that blocks them while the UI uses the input, one press for one fixed step, captured cursor, Escape belongs to the application, gamepad | Complete
| 65 | Scene Runtime | The engine owns the active scene and runs named systems in three phases, stop, switching scenes between two frames, first scene in the project file | Complete
| 65b | The Engine Draws | The engine owns the renderer and draws the active scene through its camera, a program without code for drawing | Complete
| 66 | Behaviours | Game logic in C++ attached to entities, game code as a library for the game and the editor | Planned

> **Why This Order?** IDs and the component registry come before scene files, because a file can only refer to things that have a name that lasts. The inspector and undo of the editor use the same registry. Time, input and the scene runtime come before behaviours and physics, which run inside them.

> **Why a Sky Here?** A scene file should contain everything that a scene looks like, so the environment becomes a component before Ch 59. The two chapters after it use the same component for a sky that is calculated.

> **Left out on purpose**: a cache for compiled shaders, because the port to NVRHI replaces it. A job system for the world transforms, because 10000 entities need less than a millisecond (Ch 53).

**What the planned chapters still need**

- **Ch 66**: a behaviour needs a function for fixed steps next to the one for each frame (Ch 63b).
- **Ch 66**: behaviours find actions by name (Ch 64), so the game library needs no part of them. In a fixed step, the same functions give the answer for that step.
- **Ch 66**: the functions of a registered component are inside the library that called `Register()`. Before the game library is unloaded, its types must leave the registry. The same is true for its systems, for the functions of `OnRemoved()` (Ch 65), and for its storages in the scene, which `registry.reset(id)` removes. The `Scene` object stays the same all the time, so nothing of this goes by itself. `SceneRuntime` has no function to remove a system yet.

**Deliverable**: Engine that runs scenes from files, with game logic in a library of its own.

---

## Phase 4: Editor

**Part XV: Editor Application** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 67 | Editor Architecture | EditorApp, docking, play mode on a copy of the scene | Planned
| 68 | Creating and Opening Projects | Start screen with New Project, Open Project and the last projects, a template for the four parts of a project (Ch 55), building and loading its game code | Planned
| 69 | Scene Hierarchy | Entity tree, selection, parenting | Planned
| 70 | Inspector and Properties | Layout and search of the inspector (Ch 58), several selected entities | Planned
| 71 | Viewport and Gizmos | Framebuffer viewport, picking an object by its bounds (Ch 62), transform handles | Planned
| 72 | Asset Browser | File browsing, thumbnails, drag-and-drop | Planned
| 73 | Undo System | Command pattern, history, macros | Planned

**What the planned chapters still need**

- **Ch 67**: the ImGui submodule is on the standard branch, which has no docking. The chapter must move it to a commit of ImGui's `docking` branch, turn on `ImGuiConfigFlags_DockingEnable` in `UIManager`, and add a dock space to it.
- **Ch 67**: play mode needs the copy function of the component registry (Ch 58), the scene runtime (Ch 65) and the game code as a library (Ch 66).
- **Ch 67**: play mode has to start the clock of the game again, and to bring back pause and scale at its end. `GameClock` belongs to the engine (Ch 63). The camera of the editor needs unscaled time.
- **Ch 67**: actions have no groups (Ch 64). Play mode has to switch the actions of the game on, and those of the editor off, and to free the cursor at its end. Shortcuts such as Ctrl+S need combinations of keys. `assets/input.json` belongs to the game, so the editor needs a file of its own.
- **Ch 68**: `Paths::Init()` reads one project at the start of the program, from the paths file that CMake wrote. The editor needs a way to name another one, such as a `--project` argument.
- **Ch 68**: a project is C++ code with a `CMakeLists.txt`, so creating one needs CMake and a compiler on the computer. Today each project also compiles its own copy of the engine. An editor that loads the game code has to share one engine library with it, built with the same compiler and the same settings.
- **Ch 68**: two projects with the same name share one user folder (Ch 55). The list of the last projects belongs to the editor, not to a project.
- **Ch 67**: a copy of the scene shares its materials with the original. A change of a material in play mode would stay.
- **Ch 67**: the copy for play mode must keep the IDs of the entities. `Scene::Duplicate()` gives new ones (Ch 59). `PrefabCopy` and `PrefabPart` must be copied too, and the registry of components ignores them (Ch 60). `PrefabPart::Copy` is a handle, so it must point to the root in the new scene (Ch 60b).
- **Ch 67**: `SceneRuntime::GetScene()` always returns the same object (Ch 65). Play mode has to fill this object, or give everybody a new reference. A copy in another registry needs `ComponentRegistry::ConnectHooks()` too.
- **Ch 67**: systems of the game with `RunWhenStopped`, such as its camera and its keys (Ch 65), would compete with those of the editor.
- **Ch 67**: the engine draws into the window (Ch 65b). The editor has to switch that off, because its picture belongs into a panel.
- **Ch 69**: a part cannot be dragged out of its copy of a prefab, `SetParent()` refuses it (Ch 60).
- **Ch 70**: values that differ at the parts of a copy (overrides) are left out in Ch 60. `WriteDifferences()` compares only the root.
- **Ch 71**: all viewports share the one list of debug lines (Ch 61). `DebugLinePass` draws into the framebuffer that is bound, so it works for a viewport. It could draw the handles too.
- **Ch 71**: dragging an object that has `SmoothMotion` works, because a value that is not from the last step is shown at once (Ch 63b). The next step goes on from there.
- **Ch 71**: `SSREffect` keeps the last frame of one camera, so each viewport needs its own. The engine owns one renderer, for the window (Ch 65b).
- **Ch 72**: the ID of an asset is its path (Ch 56). If the browser renames or moves a file, it must change the path in the scene files, material files and prefab files too.
- **Ch 73**: "Apply to Prefab" (Ch 60b) overwrites a file and changes all copies. To undo it, the command needs the old text of the file.
- **Ch 73**: the inspector (Ch 58) writes straight into the component. For undo, it has to report the start and the end of a change. While the time runs (Ch 58d), `Hour` changes by itself, and undoing another field must not bring back an old hour.
- **Ch 73**: with undo, the editor can do everything that the panels of the Sandbox do for scenes, objects and prefabs. Remove those panels there. The Sandbox stays, as the program that tests single features of the engine and compares pictures, also for the port to NVRHI.

> **Why Before Physics?** From Ch 72 on, a project can be created, built and played without writing the scene in C++. Every later system is then tried in a real project instead of in the Sandbox. The price: the systems of Phase 5 bring their own additions to the editor.

**Deliverable**: Functional level editor that creates and opens projects, with asset management.

---

## Phase 5: Physics and Runtime Systems

**Part XVI: Physics** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 74 | Physics World | Jolt setup, simulation in the fixed time step, debug draw | Planned
| 75 | Collision System | Shapes, layers, filtering, triggers | Planned
| 76 | Queries and Raycasting | Ray and shape queries against bodies. Picking in the editor stays with the bounds (Ch 71) | Planned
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
- **Ch 74**: the simulation is a system in the phase `FixedStep` (Ch 65), and its place among the others must be decided. It writes `Transform`, and its bodies get `SmoothMotion` (Ch 63b). A step reads `ComputeWorldMatrix()`, not `WorldTransform`. Lines from a step already stay until the next one.
- **Ch 75**: `Mesh` keeps no vertices in main memory. Shapes made from a mesh need them.
- **Ch 79**: `Shader` and `Texture` read the file and create the OpenGL object in one step. That has to be split, because only the main thread has the OpenGL context.
- **Ch 79**: `LoadScene()` empties the scene first, and `SceneRuntime` does it between two frames (Ch 65). A scene that loads over several frames would be visible half finished.
- **Ch 79**: a placeholder can stand in for a mesh or a texture. A model that is not loaded has no nodes yet, so `Scene::Add(model)` cannot run before.
- **Ch 80**: `DebugDraw::Frustum()` can show the cone of a spot light as the view of its shadow map (Ch 61). It is one more view, so it needs one more list from `SceneRenderer::CollectVisible()` (Ch 62).
- **Ch 81**: the box of the shadow map is visible since Ch 61, through `ShadowPass::GetLastResult()`. `ShadowPass::ComputeLightSpaceMatrix()` is public since Ch 62, and the list of shadow casters follows it.
- **Ch 83**: instanced objects are always drawn (Ch 62), because their matrices are only on the GPU.
- **Ch 84**: the box of a mesh is made once from its vertices (Ch 62). An animated mesh leaves it, so it needs a box of its own.
- **Ch 83**: the matrices of `Instances` are not in a scene file, because so far code makes them (Ch 59). Instances that somebody places must be saved.
- **Ch 83b**: the list `Materials` in a scene file or a prefab file has the format of the `.material` files (Ch 59), so it changes with it.
- **Ch 83b**: the format of the `.material` files (Ch 56b) changes, and the material controls of the Sandbox, still written by hand after Ch 58, go away. `DrawField()` can show the parameters.
- **Ch 86**: the player cannot choose keys yet (Ch 64). A page for that needs a second file in the folder of the user, on top of `assets/input.json`. A menu needs a group of actions of its own, and has to work with the gamepad.

**Deliverable**: Complete engine with physics, animation, game UI and audio, all of it usable in the editor.

---

## Phase 6: Game Development

**Part XVIII: Game Systems** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 88 | First-Person Controller | Movement, physics character | Planned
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
| 94 | Distribution | Release builds, packaging, a paths file with relative paths (Ch 55) | Planned

**What the planned chapters still need**

- **Ch 88**: the cursor is captured the whole time, not only while a button is held (Ch 64). ImGui does not know that, so the invisible cursor would point at panels. While `Input::IsCursorCaptured()` is true, `UIManager` has to set `ImGuiConfigFlags_NoMouse`.

**Deliverable**: Complete, polished game on OpenGL.

---

## Phase 7: Modern Graphics

> **Why Last?** NVRHI supports Vulkan and D3D12, but not OpenGL. The port therefore replaces every pass, every shader and the ImGui backend. With this order the game is finished before that work starts, and the port has a complete program to be compared with.

**Part XX: Understanding Modern APIs** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 95 | GPU Architecture | Queues, command processors, async compute | Planned
| 96 | Vulkan Concepts | Instance, device, queues, command buffers | Planned
| 97 | D3D12 Concepts | Devices, command lists, descriptor heaps | Planned
| 98 | Memory Management | Heaps, allocation strategies, residency | Planned
| 99 | Synchronization | Fences, semaphores, barriers, hazards | Planned
| 100 | Pipeline State | PSOs, root signatures, descriptor sets | Planned

**Part XXI: NVRHI Integration** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 101 | NVRHI Architecture | How it maps to Vulkan and D3D12, what replaces our OpenGL classes | Planned
| 102 | Device and Swapchain | Window without an OpenGL context, device creation, frames in flight, presenting, resize | Planned
| 103 | Porting Buffers and Textures | Resource creation, views, memory, mipmap generation | Planned
| 104 | Shader Compilation | GLSL to HLSL, HLSL to SPIR-V and DXIL, DXC, offline compilation | Planned
| 105 | Shader Permutations | The variants of Ch 83 compiled offline, caching, reflection | Planned
| 106 | Porting Pipelines | Graphics/compute PSOs, binding layouts | Planned
| 107 | Porting the UI | ImGui backend, 2D drawing and text, viewport of the editor | Planned
| 108 | Porting the Passes | Shadows, render paths, screen-space effects and post-processing, comparison with the OpenGL pictures | Planned

**Part XXII: Frame Architecture** (Not Started)

| Ch | Title | Topics | Status |
|----|-------|--------|--------|
| 109 | Render Graph Concepts | Frame graphs, resource lifetimes, render passes | Planned
| 110 | Implementing Render Graph | Automatic barriers, resource aliasing, pass ordering | Planned

> **Production Features**: Render Graph automates resource barriers, enables async compute, and optimizes resource memory usage through aliasing.

**Deliverable**: The game on Vulkan and D3D12, with render graph and shader pipeline.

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
| XIV | Engine Infrastructure | 54–66 | In Progress |
| XV | Editor | 67–73 | Planned |
| XVI | Physics | 74–78 | Planned |
| XVII | Runtime Systems | 79–87 | Planned |
| XVIII | Game Systems | 88–91 | Planned |
| XIX | Polish and Ship | 92–94 | Planned |
| XX | Understanding Modern APIs | 95–100 | Planned |
| XXI | NVRHI Integration | 101–108 | Planned |
| XXII | Frame Architecture | 109–110 | Planned |

**Total**: chapters 0–110, 42b, 42c, 55b, 56b, 58b, 58c, 58d, 60b, 63b, 65b, 83b, 92b and 92c, across 22 parts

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
| Dedicated modern API theory | Deep understanding, not just NVRHI usage |
| Modern graphics after the game | NVRHI has no OpenGL backend, so the port replaces the whole renderer. The game does not have to wait for it |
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
- **Cross-Platform**: macOS support (its OpenGL stops at 4.1, and NVRHI lists only Windows and Linux, so this needs a Vulkan layer such as MoltenVK)
- **Networking**: Multiplayer foundations
- **Ray Tracing**: NVRHI supports DXR and VK_KHR_ray_tracing
- **Mesh Shaders**: Modern geometry pipeline
- **Virtual Texturing**: Large world streaming
