\newpage

# Appendix A: Code Reference

## What We've Built

As of Chapter 73g, VizPsyche has:

![The finished scene on its terrace with houses, with the Settings window on the left, where the sections Quality and Lighting are open, and a table of GPU and CPU times in the upper right corner](../images/A-panels.png)

This is the finished Sandbox. Each section of the **Settings** window controls one part of the engine that is listed below. **F1** shows the table, **F2** shows the scene in a second view (Ch67), **F3** opens the debug views, **F6** shows the range of all lights and the view of all cameras, **F7** freezes the view for the culling (Ch62), **F8** pauses the game, and **F9** moves it on by one step (Ch63). **Escape** lets go of the selected object, and **Quit** closes the program (Ch64). The section **Scene** switches to another scene, and **Systems** stops the game (Ch65). The street at night is a project of its own (Ch73f).

### Core Systems
- CMake build system (cross-platform ready), a debug and a release build (Ch54); a package that games find with `find_package(VizPsyche)`, with the library, the player, the editor and the headers for games (Ch68)
- DLL architecture with proper exports
- Logging system (spdlog wrapper), also into a log file (Ch54) in the folder of the user (Ch55)
- Paths — each file belongs to the engine, the project or the user, and is found from any working directory (Ch55)
- Settings — window, VSync, render path and quality level, kept in a JSON file; every value is checked (Ch55b), and the file has only what differs from the defaults (Ch73)
- Assets — loads each model, mesh and texture once, gives it an ID, and counts its users (Ch56); materials with files of their own (Ch56b); skies (Ch58b)
- Hot reload — shaders, textures and materials follow their files while the program runs; after an error the old version stays (Ch57); input actions too (Ch64), and the game after a new build (Ch66e)
- Component registry — a name and a list of fields for each type of component, for the inspector, for copies and for JSON; the application adds its own types (Ch58); colors, skies and choices as fields (Ch58b); references to other entities (Ch59)
- Scene files — entities with IDs that last, references, shared materials and the camera in one JSON file; what is missing or unknown is not lost (Ch59)
- Prefabs — a branch of the scene as a file; the scene has a link for each copy, and only what is different at its root (Ch60); open copies follow the file in place, changes go back with Apply, and a prefab can contain others (Ch60b)
- Projects — a project file, and a CMake function for programs in other folders (Ch55), and one for games that are libraries (Ch66d); the same functions for the installed engine (Ch68); the project file also decides about the window, the icon and the user folder (Ch73); a finished game with a paths file that names nothing outside of its folder (Ch73c); the version of the engine that a project was made for (Ch73e)
- Pack files — all assets and shaders of a finished game in one file, with a check for each; one class opens files on the disk and in a pack, and extra packs replace a part of the game (Ch73d)
- CPUTimer — CPU time of each stage of a frame; stages can be nested, and each moment counts once (Ch62)
- GameClock — game time from measured time: limit for long frames, pause, single steps, scale (Ch63); hands out fixed steps (Ch63b); held by the editor, apart from the pause of the game (Ch71f)
- SmoothMotion — draws an object between its last two fixed steps (Ch63b)
- Entry point abstraction; programs include it themselves, and it takes a paths file as argument (Ch66d)
- Window and context management (GLFWManager), fullscreen and icon (Ch73)
- Engine singleton with game loop
- Application lifecycle (OnCreate, OnSceneLoaded (Ch65), OnFixedUpdate, OnUpdate, OnRender, OnImGuiRender, OnEvent, OnDestroy)
- Scene runtime — owns the active scene, runs named systems in three phases, stops the game, switches scenes between two frames; the project file names the first scene (Ch65)
- Behaviours — game logic for a single entity: a component with functions for the start, each frame, each fixed step, on and off, and the end; can remove itself safely (Ch66)
- Messages — one entity tells another one what has happened, and its behaviours decide what that means; a name for the inspector and files (Ch66b)
- Timers and coroutines — a behaviour calls a function later, or waits in the middle of a function for seconds, a frame, a fixed step, a condition or another function (Ch66c)
- Game library — the code of a game in a library with one function; the engine loads it before the first scene, removes everything that came from it, and unloads it (Ch66d); a new build replaces it while the program runs, and one that does not work changes nothing (Ch66e)
- Player — one program that starts any game (Ch66d); it finds its libraries next to itself (Ch73c)
- Editor — a program that opens the project of any game and shows its scene in a panel that can be docked, with a camera of its own, a menu bar, and the log in a console (Ch67b); preferences with search, keys that can be changed, a camera that returns to its place, and fewer pictures while nothing happens (Ch67c); themes as files, fonts that scale with the display, and layouts with names (Ch67d); new scenes, Open, Save and Save As, a mark for changes, and a question before they are lost (Ch67e); a copy of what is not saved for the case of a crash, changes that survive a new build of the game, and a question when somebody else has changed the scene file (Ch67f); a tree of all entities, with search, selection of several, and dragging to another parent (Ch69); new, copied, renamed and deleted entities, and the clipboard of the system (Ch69b); changed parts of prefab copies with marks, revert, apply and unpack (Ch69c); scenes that can be saved while a prefab is missing, another file for it, and new parts for a prefab (Ch69d); an inspector for one or many entities, with number fields that calculate, defaults, copy and paste (Ch70); marks at the changed values of a prefab copy, one change back to the file or into it, a list of all changes, Save as Prefab (Ch70b); the values of materials, with their place and their users, saved together with the scene (Ch70c); lists of values, prefabs and scenes as values (Ch70d); undo and redo for every action, with a list of all steps (Ch70e); selecting with the mouse in the viewport, and a camera that goes to the selection (Ch71); project settings (Ch73), and a page for the actions and their keys (Ch73b); export as a finished game, for Release, Test or Debug, also from a terminal (Ch73c); one pack for all files, and a window that shows what is in a pack (Ch73d); a question before a project of another version is opened, a check for CMake and a compiler, and a window with licenses and a report (Ch73e)
- Options in a file — any object with fields, with limits and defaults (Ch67c)
- DuckDuckRun — MyGame as a complete game outside of the repository: a duck crosses a street of toy cars, two levels, no change in the engine (Ch66f), and movement that does not touch the rules (Ch66g); a third level whose lanes create their cars at random (Ch70d)
- The Street — an example project outside of the build: a night street to walk through, with a barrier, switches and lamps (Ch66 to Ch66c), and a camera at eye height (Ch73f)
- Dune Permit — a game in a repository of its own, made only with the package: three visitors, two stamps, and a world that follows the papers; models by artists, with credits (Ch73g)
- Release — packages for Linux and Windows from containers, with tests, debug information apart, and checksums (Ch73f)
- The engine draws the active scene through its active camera, without a call from the application (Ch65b)
- Input system (keyboard, mouse, scroll polling with edge detection); gamepad and captured cursor (Ch64)
- Input actions — names for what the player wants, with the keys in `assets/input.json`; panels come first, and one fixed step sees each press (Ch64); names for all controls, and a dead zone for each action (Ch73b)
- Event system (window, key, mouse events with dispatcher)
- Tests for Transform and Scene with doctest and CTest (Ch54), for Paths (Ch55), Settings (Ch55b), the IDs of assets (Ch56), material files (Ch56b), watched files (Ch57), and components as JSON and copies (Ch58, Ch58b), the light of the sun (Ch58c), the hour and the moonlight (Ch58d), scene files (Ch59), prefabs (Ch60, Ch60b), the shapes of debug drawing (Ch61), culling (Ch62), the clock of the game (Ch63), fixed steps (Ch63b), input actions (Ch64), the scene runtime (Ch65), behaviours (Ch66), messages (Ch66b), timers and coroutines (Ch66c), the library of a game (Ch66d), and its replacement by a new build (Ch66e); camera and log history of the editor (Ch67b); options in a file, and the idle timer (Ch67c); themes and their contrast, names of files, and layouts (Ch67d); scenes as text, and what the editor knows about them (Ch67e); the copy for a crash (Ch67f); the selection, lines and moves of the hierarchy (Ch69); entities as text, copies, deleting (Ch69b); changes in copies (Ch69c); missing prefabs (Ch69d); calculations, values and components of several entities (Ch70); single changes of a copy (Ch70b); changed materials (Ch70c); lists as fields (Ch70d); the history (Ch70e); what a click selects (Ch71); project files, files with only the differences (Ch73); the file of the actions (Ch73b); what an export takes along, and the finished folder (Ch73c); packs, also damaged ones (Ch73d); versions of projects, the answers of CMake, the report of a problem (Ch73e)

### OpenGL Abstractions
- VertexBuffer, IndexBuffer, VertexArray, VertexBufferLayout — GPU buffer pipeline
- Shader — GLSL compilation, linking; remembers its uniforms and survives a reload (Ch57); counts its builds (Ch58c)
- Texture — 2D image loading as color or data (Ch56b), HDR, cubemap, framebuffer attachment
- Texture3D — 3D LUT for color grading
- Framebuffer — off-screen render-to-texture
- Renderer — draw calls, viewport, depth/stencil/blend state, face culling, instanced drawing, compute dispatch and memory barriers (Ch46), scissor test (Ch50)
- ShaderStorageBuffer — SSBO wrapper for arbitrary-length arrays in shaders (Ch44)
- GPUTimer — GPU time of each named pass, from timestamp queries that are read a few frames later (Ch50); also a debug group for RenderDoc (Ch54); averages in TimeAverages (Ch62)
- GLFWManager — window, context, event routing; fullscreen, a fixed size and an icon (Ch73)
- ErrorHandling — OpenGL debug callback, can stop at the wrong call; names for OpenGL objects (Ch54)
- CubemapUtils — equirectangular-to-cubemap, irradiance map, pre-filtered environment map, BRDF LUT generation
- FullscreenQuad — NDC-space quad for post-processing passes

### Engine Core
- Camera — view/projection matrices, FPS-style movement helpers; follows the world matrix of its entity (Ch53)
- Transform — position, rotation, scale with model matrix; a component that also places lights and cameras (Ch52), relative to the parent of the entity (Ch53)
- Mesh — geometry with factory shapes (Cube, Sphere, Plane, Pyramid); Vertex includes Tangent/Bitangent for TBN
- Scene — owns the entities and their components in an `entt::registry` (Ch51), connects them as parent and child, and calculates their world matrices (Ch53); copies an entity with everything below it (Ch58)
- Components — Name, MeshRenderer, Instances, CameraLens and Disabled (Ch52). They replace SceneObject (Ch15 to Ch51). Hierarchy, WorldTransform and Inactive (Ch53). Environment and PostProcessing: what the scene looks like (Ch58b). Atmosphere: a computed sky (Ch58c), with the hour, stars and a moon (Ch58d). Identity, Transient and UnknownComponents: for scene files (Ch59). PrefabCopy and PrefabPart: what comes from a prefab (Ch60)
- Model — glTF/GLB model loader (geometry, materials and nodes); knows which part of the file each mesh and texture comes from (Ch56)
- Material — glTF material struct (baseColor, metallic, roughness, emissive, textures); alpha mask, blending and double-sided surfaces (Ch42c); shared by many objects, saved as a `.material` file (Ch56b)
- Input — static keyboard, mouse, scroll polling; gamepad (Ch64)

### Lighting
- DirectionalLight — parallel rays, one color (Ch37)
- PointLight — light with distance attenuation and a range at which it ends (Ch46); its position is the Transform of its entity (Ch52)
- LightManager — collects the lights of the scene (Ch52) and uploads point lights to an SSBO, with no fixed light cap (Ch44)

### Rendering Features
- Shadow mapping — directional light shadow maps at configurable resolution (Ch29)
- Skybox — HDR equirectangular environment loaded as cubemap (Ch31); draws the sky of the active Environment (Ch58b)
- Sky — a cubemap with its two maps for IBL, shared as an asset (Ch58b)
- SkyAtmosphere — computes the sky and its light from the direction of the sun, in three lookup tables (Ch58c); the sun follows the hour, night with stars and moonlight, work spread over frames (Ch58d)
- Normal mapping — TBN matrix in vertex shader, tangent-space normal textures (Ch34)
- Hardware instancing — `Instances` component (Ch52) + `DrawInstanced` (Ch35)

### Physically Based Rendering
- Cook-Torrance BRDF — GGX/Smith microfacet model (Ch37)
- Linear lighting — color textures decoded from sRGB (Ch37), by the GPU before it filters them (Ch56b)
- Image-based lighting — irradiance map (diffuse), pre-filtered env map (specular), BRDF LUT (Ch38)
- HDR pipeline — HDR framebuffer, tone mapping (ACES), gamma correction (Ch39)
- Bloom — threshold + Gaussian blur + additive composite (Ch40)
- Color grading — 3D LUT with contribution blend (Ch41)
- glTF material maps — normal, metallic-roughness, occlusion and emissive maps from a loaded model (Ch42b)

### Material System (Ch42)
- RenderMaterial — base material: shader + typed parameter store + texture slots, single `Bind()` call
- PBRMaterial — extends RenderMaterial for the defaultlit.shader: albedo, metallic, roughness, AO, alpha, emissive (Ch42b), alpha cutoff (Ch42c), IBL maps, shadow map
- UnlitMaterial — flat color/texture material, no lighting
- MaterialFactory — creates named PBR presets (Gold, Chrome, Copper, Plastic) and handles shader caching; the panel offers them as a list
- MaterialParameter — variant type storing float/int/bool/vec2/vec3/vec4/mat3/mat4

### Scene Renderer Architecture (Ch43)
- SceneRenderer — frame orchestrator: object culling (Ch62) → shadow pass → optional depth/normal prepass (Ch45) → render path → skybox → transparent objects → post-processing → grid (Ch71b) → outline of the selected entities (Ch71) → debug lines (Ch61) → icons (Ch71b). Loads its own shaders (Ch65b). Draws a list of views, with lights, sky and shadow map only once (Ch67)
- RenderView — what belongs to one picture: camera, size, textures, last frame, visible objects and GPU times; ends in the window or in a texture (Ch67). It replaces the comparison of two paths (Ch50)
- RenderPath — abstract strategy interface (Forward, Forward+ since Ch46, Deferred since Ch47)
- ForwardRenderPath — concrete forward rendering implementation
- ForwardPlusRenderPath — forward rendering with tile-based light culling in a compute shader (Ch46)
- DeferredRenderPath — G-buffer geometry pass, tiled lighting in screen space, forward pass for instanced and transparent objects (Ch47)
- ShadowPass — shadow map generation from directional light perspective
- DepthNormalPrepass — writes depth and world-space normals before the main pass, for early-Z and later passes (Ch45)
- SSAOEffect — screen-space ambient occlusion with a bilateral blur; the render paths run it before their lighting (Ch48)
- SSREffect — screen-space reflections from depth, normals and the color of the last frame; replaces the environment map where it finds something (Ch49)
- PostProcessPipeline — composites Bloom → Tone Mapping → Color Grading from HDR buffer to screen, or to a texture (Ch67); its values come from the scene (Ch58b)
- DebugDraw — lines, boxes, spheres and views from anywhere in the program, for one frame (Ch61); a view can also have a list of its own, a LineList (Ch71b)
- IconPass, GridPass — icons with a constant size that can be clicked, and an endless grid; each view has its own (Ch71b)
- DebugLinePass — draws them after the tone mapping, some pixels wide, and weaker behind objects (Ch61)
- EntityShapes — range of a light, view of a camera, sun and its shadow map, axes of an entity without a mesh (Ch61)
- RenderPassData — POD struct threading all per-frame data between passes
- ShadowData — depth texture + light-space matrix output from ShadowPass
- PrepassOutput — depth + normal textures from DepthNormalPrepass (Ch45)
- RenderPathType — enum for runtime render path switching: Forward, ForwardPlus (Ch46), Deferred (Ch47)

### GUI
- UIManager — Dear ImGui integration (begin/end frame, window management), sections and an overlay (Ch50)
- Inspector — shows, adds and removes every registered component of an entity (Ch58)
- ImGui for other programs — the version with docking, exported by the engine library; a program links `VizEngineImGui` (Ch67b)

---

## Third-Party Libraries

| Library | Purpose | Added |
|---------|---------|-------|
| GLFW | Window, input, OpenGL context | Ch3 |
| GLAD | OpenGL function loading | Ch2 |
| GLM | Math (vectors, matrices, transforms) | Ch3 |
| Dear ImGui | Immediate mode GUI | Ch16 |
| spdlog | Fast, formatted logging | Ch3 |
| stb_image | Image loading (LDR + HDR) | Ch11 |
| tinygltf | glTF/GLB model loading | Ch18 |
| EnTT | Entities and components | Ch51 |
| doctest | Tests | Ch54 |

---

## File Reference

### Public API

| File | Purpose |
|------|---------|
| `VizEngine.h` | Single include for programs |
| `Game.h` | Single include for games; it and the headers behind it are in the package (Ch68) |
| `Core.h` | Export macros, platform detection, `VP_DEBUG_BUILD` (Ch54) |
| `EntryPoint.h` | Defines `main()`, calls `CreateApplication`; exit code 1 after a failure (Ch54); finds the folders first (Ch55); takes a paths file, and is not a part of `VizEngine.h` (Ch66d); the project fills the config before the application gets it (Ch73); a finished game does not wait for changes (Ch73c) |
| `Application.h` | Base class with lifecycle methods; CanQuit() (Ch67e); KeepScene() (Ch67f); CanReloadGame(), OnGameFault() (Ch71f) |
| `Engine.h` | Engine singleton, game loop, subsystem access; `EngineConfig` with GraphicsDebug and BreakOnGraphicsError (Ch54); keeps the settings of the user (Ch55b); HotReload (Ch57), also for the game (Ch66e); SceneInWindow (Ch67b); SetIdleWait() (Ch67c); ReloadGame(), and exceptions of the game go to the application (Ch71f); AddScene(), RemoveScene(), and a view of another scene (Ch72b); MakeConfig(), SetFullscreen(), Alt+Enter (Ch73) |
| `Log.h` | Logging macros and assertions, log file (Ch54); more sinks from the program (Ch67b) |

### Core

| File | Purpose |
|------|---------|
| `Core/Camera.h` | View/projection matrix management |
| `Core/Transform.h` | Position, rotation, scale struct; turns around z, then x, then y; FromMatrix() is the way back (Ch53) |
| `Core/Bounds.h` | Box around a mesh, and Frustum: six planes from a matrix, tests a turned box (Ch62); GetWorldBox(), Join() (Ch71) |
| `Core/CPUTimer.h` | CPU time of each stage of a frame (Ch62); GetTimes() (Ch71c) |
| `Core/GameClock.h` | Decides how far the game moves on in each frame (Ch63), and in how many fixed steps (Ch63b); SetHeld(), StepHeld(), SetSpeed() for an editor (Ch71f) |
| `Core/TimeAverages.h` | Average of named times over half a second, for both timers (Ch62) |
| `Core/Mesh.h` | Geometry abstraction with factory shapes; Vertex includes Tangent/Bitangent (Ch34); V as in glTF (Ch56b); GetTriangles() (Ch71e) |
| `Core/Triangles.h` | Triangles of a mesh in main memory, Meet() for a ray (Ch71e) |
| `Core/Scene.h` | Entities and components of the scene, `entt::registry` (Ch51); SetParent(), UpdateWorldTransforms() (Ch53); Duplicate() (Ch58); GetID(), Find(), GetRoots(), active camera (Ch59); GetPrefabRoot() (Ch60); BeginStep(), EndStep(), SkipSmoothing(), ComputeWorldMatrix() (Ch63b); IsActive(), RemoveBehaviour(), and Remove() that waits while a behaviour runs (Ch66); Renew() for a new registry (Ch66d); Place() (Ch69); SceneLink (Ch70d) |
| `Core/Components.h` | Name, MeshRenderer, Instances, CameraLens, Disabled (Ch52); Hierarchy, WorldTransform, Inactive (Ch53); Identity, Transient, UnknownComponents (Ch59); PrefabCopy, PrefabPart (Ch60), which knows its copy (Ch60b); SmoothMotion (Ch63b) |
| `Core/Light.h` | DirectionalLight, PointLight, both components (Ch52); PointLight::Range (Ch46); one color each, Diffuse (Ch37) |
| `Core/Model.h` | glTF/GLB model loader; Model::Node (Ch53); names of the parts, CountPartUsers() (Ch56); shared materials (Ch56b) |
| `Core/Material.h` | glTF material struct (Ch20), extended with emissive, AO and texture fields (Ch42b), alpha and double-sided (Ch42c); BindAlpha() for passes that need only the shape (Ch52) |
| `Core/Input.h` | Keyboard, mouse, scroll polling with edge detection; gamepad with dead zone, SetCursorCaptured() (Ch64); OverruleCursor() for an editor (Ch71g); TakeKey() (Ch73); a dead zone of another size, GetKeyLabel() (Ch73b) |
| `Core/InputActions.h` | Actions with names and types, and their keys from `assets/input.json` (Ch64); GetControls(), CheckControl(), a dead zone for each action (Ch73b) |
| `Core/InputFile.h` | ActionEntry, BindingEntry, ReadInputFile(), WriteInputFile(): `assets/input.json` word for word (Ch73b) |
| `Core/Paths.h` | Turns `resources/...` and `assets/...` into real paths; files in the folder of the user (Ch55); one spelling for each path (Ch56); GetGameLibrary() (Ch66d); SetUserFolder() (Ch67b); GetProjectFile(), SetStartScene() (Ch72d); GetProject(), SetProject() instead of SetStartScene() (Ch73); GetExport() (Ch73c) |
| `Core/ProjectSettings.h` | ProjectSettings, ProjectWindow, ReadProject(), WriteProject(), IsFolderName(): everything that a project file says (Ch73); the version of the engine (Ch73e) |
| `Core/Settings.h` | WindowSettings, GraphicsSettings with quality levels, LoadSettings(), SaveSettings() (Ch55b); Maximized (Ch67c); Fullscreen, and SaveSettings() writes only what is different (Ch73) |
| `Core/Assets.h` | Models, meshes and textures by ID, each one loaded once; list of users, RemoveUnused() (Ch56); materials (Ch56b); ReloadChanged(), GetBrokenFiles() (Ch57); skies (Ch58b); prefabs (Ch60); GetChangedMaterials(), SaveMaterials(), RevertMaterials(), and their text for a crash (Ch70c); FindID() for prefabs (Ch70d); GetMaterialTexts() (Ch70e); Rename() (Ch72d) |
| `Core/MaterialFile.h` | LoadMaterial(), SaveMaterial(): a material as a JSON file (Ch56b); GetMaterialType(): its values as fields (Ch70c) |
| `Core/FileWatch.h` | Tells when one of several files has changed and is complete (Ch57) |
| `Core/Behaviour.h` | Base class for game logic at one entity: OnStart() to OnDestroy(), Enabled, Get(), Find(); BehaviourState (Ch66); After(), Every(), Run(), Stop(), StopAll() (Ch66c) |
| `Core/Task.h` | Task, what a coroutine returns, and what it can wait for: Seconds, NextFrame, NextStep, Until, another Task (Ch66c) |
| `Core/Messages.h` | Messages::Send(): calls the behaviours of an entity that receive a message; MessageName, a message that the inspector chooses (Ch66b); KeepFirst() (Ch66d) |
| `Core/ComponentRegistry.h` | ComponentRegistry, ComponentType, ComponentField, FieldValue: what each component is called and which fields it has (Ch58); Color(), Choice() (Ch58b); FindBehaviour and the functions that a behaviour has (Ch66); Receives() (Ch66b); KeepFirst() (Ch66d); Help() (Ch67c); Texture(), colors with alpha and alpha modes as fields (Ch70c); lists, prefabs and scenes as fields, ForEachValue(), MakeElement() (Ch70d); Shape() and Icon(), how an editor shows a component (Ch71b) |
| `Core/ComponentFile.h` | ToJson(), FromJson(): the components of one entity as text (Ch58) |
| `Core/FieldFile.h` | FieldFile, FieldGroup: options of any object in a JSON file, with limits, defaults and reset (Ch67c); Read(), for a file that somebody is still editing (Ch67d) |
| `Core/UUID.h` | A random ID with 128 bits, and its text (Ch59); Combine() for the parts of a copy (Ch60) |
| `Core/SceneFile.h` | SaveScene(), LoadScene(): a whole scene as a JSON file (Ch59); WriteSceneText(), ReadSceneText(): the same without a file (Ch67e); WriteBranches(), ReadBranches(): some entities as text, with new IDs (Ch69b); the changed parts of a copy (Ch69c); WriteComponent(), FindComponent(), ReadComponent(): one component or value as text (Ch70) |
| `Core/SceneChanges.h` | CompareScenes(), CompareMaterials(): what is different between two texts, with names (Ch70e) |
| `Core/SceneRuntime.h` | The active scene, systems and their phases, start and stop, SwitchScene() (Ch65); starts, switches and runs the behaviours (Ch66), and what waits in them (Ch66c); RestoreScene(), SetScenePath() (Ch67e); names the system or behaviour in an exception (Ch71f) |
| `Core/GameLibrary.h` | Loads and unloads the library of a game; `VP_GAME()`, its start; `VP_GAME_BUILD`, the text that both sides compare (Ch66d), with a hash of all headers; ReloadChanged(), works with copies of the library (Ch66e), and says when the old game goes (Ch67f); compares the kind of compiler, not its version (Ch68); LoadAgain() (Ch71f) |
| `Core/Files.h` | Files: Read(), Exists() and List() for what Paths::Resolve() returns, on the disk or in a pack; finds the extra packs (Ch73d) |
| `Core/PackFile.h` | PackFile: writes a pack, reads its list and single files; GetCheck() (Ch73d) |
| `Core/Image.h` | Image: pixels in memory without OpenGL; Read(), ReadSize(), Write(), Shrink(), Flip() (Ch72c) |
| `Core/Prefab.h` | SaveAsPrefab(), AddPrefab(), UnpackPrefab(), GetPrefabPath(): a branch as a file, and its copies (Ch60); UpdatePrefabs(), ApplyToPrefab(), RevertPrefab(), AddToPrefab(), GetPrefabCopies(), GetOwnValues() (Ch60b); ShowMissingPrefabs() (Ch65); RevertPart(), GetPartChanges() (Ch69c); GetMissingPrefabs(), IsPrefabComplete(), CheckOtherPrefab(), UseOtherPrefab() (Ch69d); RevertValue(), RestorePart(), CheckApply(), ApplyValue(), ApplyRemoval(), FindOtherValue(), GetValueTexts(): one change of a copy (Ch70b); FindMaterialFile(): where a material is saved (Ch70c); AddPrefab() and IsPrefabMissing() for a field (Ch70d); ReadPrefabFile(), RestorePrefabFile() (Ch70e) |
| `Core/JsonFiles.h` | What the JSON code of the engine shares. Not for applications (Ch59); struct Prefab (Ch60); IsComplete(), CollectIDs() (Ch69b); WriteCopy(), ReadCopy(), RemoveParts() (Ch69c); HasMissing() (Ch69d); WriteFields() (Ch70); the parents of all parts (Ch70b) |

### Events

| File | Purpose |
|------|---------|
| `Events/Event.h` | Base Event class, EventDispatcher, macros |
| `Events/ApplicationEvent.h` | WindowResize, WindowClose, Focus events; FileDropEvent (Ch72e) |
| `Events/KeyEvent.h` | KeyPressed, KeyReleased, KeyTyped events |
| `Events/MouseEvent.h` | MouseMoved, MouseScrolled, MouseButton events |

### OpenGL

| File | Purpose |
|------|---------|
| `OpenGL/VertexBuffer.h` | VBO wrapper |
| `OpenGL/IndexBuffer.h` | IBO wrapper |
| `OpenGL/VertexArray.h` | VAO wrapper; LinkInstanceBuffer for instancing (Ch35) |
| `OpenGL/VertexBufferLayout.h` | Vertex attribute configuration |
| `OpenGL/Shader.h` | Shader program wrapper; compute shaders (Ch46), `#include` (Ch47); Reload(), ReloadChanged(), GetBrokenFiles(), `#line` for errors (Ch57); GetBuildCount() (Ch58c) |
| `OpenGL/Texture.h` | Texture wrapper; LoadHDR() and the cubemap constructor (Ch30), SetName (Ch54); TextureUse, LoadFile() (Ch56b); GetPictureID() for ImGui (Ch70c); ReadPixels() (Ch72b); loads in several threads at once (Ch72c) |
| `OpenGL/Texture3D.h` | 3D LUT texture for color grading; CreateNeutralLUT (Ch41) |
| `OpenGL/Framebuffer.h` | FBO wrapper; AttachDepthStencilTexture (Ch32), SetDrawBuffers (Ch47), SetName (Ch54); CopyNumbers (Ch71) |
| `OpenGL/Renderer.h` | Draw calls, viewport, depth/stencil/blend/cull state, DrawInstanced and depth clamping (Ch35), ClearColor (Ch45), Dispatch and IssueMemoryBarrier (Ch46), scissor test (Ch50), ClearNumbers (Ch71); counts draw calls and triangles, DrawCount (Ch71c) |
| `OpenGL/ShaderStorageBuffer.h` | SSBO wrapper (Ch44); Reserve (Ch46); Read (Ch71) |
| `OpenGL/GPUTimer.h` | GPU time of each pass; `GPUTimer::Scope` measures a block (Ch50) and is a debug group (Ch54); averages in TimeAverages (Ch62); GetTimes() (Ch71c) |
| `OpenGL/GLFWManager.h` | Window, context, event routing; WaitEvents() (Ch67c); KeepOpen(), SetTitle() (Ch67e); files that are dropped on the window (Ch72e); SetFullscreen(), SetResizable(), SetIcon() (Ch73) |
| `OpenGL/ErrorHandling.h` | OpenGL debug output callback; SetLabel() (Ch54) |
| `OpenGL/Commons.h` | `TextureSlots`: shared texture slot constants (Ch42) |
| `OpenGL/CubemapUtils.h` | EquirectangularToCubemap (Ch30); irradiance, pre-filtered env, BRDF LUT generation (Ch38) |
| `OpenGL/FullscreenQuad.h` | NDC-space quad for post-processing passes (Ch39) |

### Renderer

| File | Purpose |
|------|---------|
| `Renderer/RenderMaterial.h` | Base material: shader + parameter store + texture slots (Ch42) |
| `Renderer/PBRMaterial.h` | PBR material with IBL, shadow map, metallic-roughness workflow (Ch42); metallic-roughness, AO and emissive maps, emissive factor (Ch42b); alpha cutoff (Ch42c) |
| `Renderer/UnlitMaterial.h` | Flat color/texture material, no lighting (Ch42) |
| `Renderer/MaterialFactory.h` | Creates PBR and Unlit materials with presets; shader cache (Ch42) |
| `Renderer/MaterialParameter.h` | Variant type for typed shader parameters (Ch42) |
| `Renderer/Sky.h` | A cubemap and the irradiance and prefiltered maps made from it (Ch58b), or given to it (Ch58c) |
| `Renderer/SkyAtmosphere.h` | Sunlight at the ground, tables for the sky, cubemap and maps for IBL, background with the disk of the sun (Ch58c); time of day, moonlight (Ch58d) |
| `Renderer/Skybox.h` | Skybox rendering from a cubemap (Ch31), given for each frame (Ch58b) |
| `Renderer/Bloom.h` | Threshold + Gaussian blur (Ch40), BloomTargets of a view (Ch67); `tonemapping.shader` adds the result to the image |
| `Renderer/SceneRenderer.h` | Frame orchestrator: shadow → prepass (Ch45) → render path → skybox → transparent → post-process (Ch43) → outline; reads Environment and PostProcessing from the scene (Ch58b); ready without setup (Ch65b); draws a list of views (Ch67); the outline comes after post-processing (Ch71); draws several scenes in one frame (Ch72b) |
| `Renderer/RenderView.h` | Camera, size, textures, last frame and GPU times of one picture (Ch67); the selected entities, a question about pixels and TakeAnswer() (Ch71); its own lines, icons and grid (Ch71b); entities that it hides or locks, and what it has drawn (Ch71c); its scene, and a plain background (Ch72b) |
| `Renderer/SceneState.h` | SceneState: lights, shadow map, computed sky and counts of one scene; ExtraScene: a scene besides the active one (Ch72b) |
| `Renderer/RenderPath.h` | Abstract rendering strategy interface (Ch43) |
| `Renderer/ForwardRenderPath.h` | Forward rendering implementation (Ch43) |
| `Renderer/ForwardPlusRenderPath.h` | Forward+ rendering with tile-based light culling (Ch46); LightTiles of a view (Ch67) |
| `Renderer/DeferredRenderPath.h` | Deferred rendering with a G-buffer (Ch47); GBuffer of a view (Ch67) |
| `Renderer/ShadowPass.h` | Directional light shadow map generation (Ch43), instanced casters (Ch35), other sizes at runtime (Ch55b), last result (Ch61), draws a list of casters (Ch62); ShadowTargets, one shadow map for each scene (Ch72b) |
| `Renderer/DepthNormalPrepass.h` | Depth and world-space normals of opaque objects before the main pass (Ch45), draws a list of objects (Ch62); PrepassTargets of a view (Ch67) |
| `Renderer/SSAOEffect.h` | Ambient occlusion from depth and normals (Ch48); SSAOTargets of a view (Ch67) |
| `Renderer/SSREffect.h` | Reflections of the scene from depth, normals and the last frame (Ch49); SSRTargets and SSRHistory of a view (Ch67) |
| `Renderer/LightManager.h` | Collects the lights of the scene (Ch52), uploads point lights to an SSBO; GPUPointLight struct (Ch44) |
| `Renderer/PostProcessPipeline.h` | Bloom → Tone Mapping → Color Grading composition (Ch43); takes a PostProcessing (Ch58b); writes to the window or a texture (Ch67) |
| `Renderer/DebugDraw.h` | List of lines and shapes for one frame, without OpenGL (Ch61). Lines from a fixed step stay until the next one (Ch63b). Passes everything on to a LineList (Ch71b) |
| `Renderer/LineList.h` | The lines and shapes as an object: DebugDraw has one, and so does each view (Ch71b) |
| `Renderer/DebugLinePass.h` | Draws the lines of DebugDraw on top of a picture (Ch61); first the lines of everybody, then those of the view (Ch71b); the shared lines only in the active scene (Ch72b) |
| `Renderer/SelectionPass.h` | Draws the numbers of entities, answers what is at a pixel, and draws the outline; PickArea, PickAnswer, OutlineLook (Ch71); icons too (Ch71b); leaves out what is hidden or locked (Ch71c) |
| `Renderer/IconPass.h` | Draws icons with a constant size in pixels, and their numbers for clicks; ViewIcon, IconLook (Ch71b) |
| `Renderer/GridPass.h` | Draws a grid on the ground, calculated for each pixel; GridLook (Ch71b) |
| `Renderer/EntityShapes.h` | DrawEntityShapes(): the shapes of lights, cameras and the selected entity (Ch61); also for the active camera (Ch67b); no axes if the branch has a mesh (Ch71); every registered component with a shape, for whole branches; ShapeInput (Ch71b); not for what the view hides (Ch71c) |
| `Renderer/RenderPassData.h` | RenderPassData, ShadowData structs (Ch43); PrepassOutput struct (Ch45); RenderPathType enum (Ch46); the view (Ch67) |

### GUI

| File | Purpose |
|------|---------|
| `GUI/UIManager.h` | Dear ImGui integration; window places, sections, overlay (Ch50); ErrorText() (Ch57); DragFloat(), DragInt(), InputText(), InputID() (Ch58); ignores the mouse while the cursor is captured (Ch67b); Tooltip() (Ch67c); GameArea, SetGameArea(): the part of the window that the game has, and who owns the input (Ch71g) |
| `GUI/Inspector.h` | DrawInspector() for an entity, DrawField() for one value (Ch58), also of an object that is no component (Ch67c); references to something missing (Ch69d) |
| `GUI/ImGuiConfig.h` | Settings for ImGui: its functions are visible outside of the library, and its complaints go to the log (Ch67b) |

### Editor (`Editor/src`)

| File | Purpose |
|------|---------|
| `Main.cpp` | `main()` of the editor: user folder, log with a history, window without a scene (Ch67b); what an argument can be, the list of projects without one, and the next start of the program (Ch72i); goes on without a game (Ch72j); --export (Ch73c); --pack (Ch73d) |
| `EditorApp.h` | The application: panels, default layout, shapes of lights and cameras (Ch67b); preferences, idle (Ch67c); BetweenFrames(), a hook of ImGui (Ch67d); passes CanQuit() (Ch67e) and KeepScene() (Ch67f) on; the selection, given to the viewport (Ch69); the commands for entities (Ch69b); the history, and Tab as the end of a change (Ch70e); F for the selection (Ch71); what is hidden, and the statistics (Ch71c); the tools (Ch71d); dropping (Ch71e); play mode: its commands, the bar in the middle of the menu bar, exceptions of the game (Ch71f); the owner of the input, the panel in front before and after the game, Whole Window (Ch71g); the asset browser and what it can do to the scene (Ch72); the project settings (Ch73), which can take all keys (Ch73b) |
| `StartScreen.h` | StartScreen: the application with the list of projects; GetProjectPicture(), GetProjectListFile() (Ch72i); the question about versions, and which tools are missing (Ch73e) |
| `CodeCommands.h` | The commands for the code of the project, the state of the build in the menu bar, and its lines in the console (Ch72j); Open() for other windows (Ch73b); GetOptions() (Ch73c) |
| `ProjectSettingsWindow.h` | File > Project Settings...: pages for the project file, with undo (Ch73); the page Actions (Ch73b); TakeChange() (Ch73c) |
| `ExportWindow.h` | File > Export...: kind, folder, zip file, the list of files with their reasons, and Export and Run (Ch73c); pack or loose files (Ch73d) |
| `PackWindow.h` | File > Open Pack...: names, sizes and damage of the files in a pack, search, and Take Out (Ch73d) |
| `AboutWindow.h` | The menu Help; Help > About VizPsyche: version, licenses, and a report to copy (Ch73e) |
| `SceneFiles.h` | New, Open, Save, Save As, their popups, and the name of the scene in the menu bar (Ch67e); the questions after a crash and after a change from outside (Ch67f); looks for changes after each action, Undo and Redo (Ch70e); StartPlaying(), EndPlaying(): the text of the scene before the game (Ch71f); OpenWhenSaved() for another panel (Ch72); OnSaved (Ch72c); ChangeFiles(), DeleteFiles(): the open scene follows (Ch72d); TakeContents(): shows new contents of files (Ch72e); OnProjectRenamed() (Ch73) |
| `EntityCommands.h` | The menus Edit and Create, the menu of a right click, and the question before deleting (Ch69b); the menu Prefab, and the question before Apply (Ch69c); Add to, Use Another File (Ch69d); the question before one change is applied, Save as Prefab (Ch70b); tells the history before it writes a prefab file (Ch70e); the menu Visibility (Ch71c); no file is written while the game plays (Ch71f); Add(), entities from assets (Ch72); MakePrefabs() (Ch72h) |
| `FileCommands.h` | New folder, rename, duplicate, move, delete and replace, the questions before them, and the window with the users of a file; FileOptions (Ch72d); Import and Import Again (Ch72f); New Material and New Scene (Ch72h); First Scene of the Project (Ch73) |
| `ImportWindow.h` | From the drop to the new files: the list with its choices, the progress, and the model in the scene; ImportOptions (Ch72e); the dialog, and Import Again (Ch72f) |
| `Appearance.h` | The theme in use, fonts, sizes, hot reload, the list of themes in the preferences (Ch67d); the icon font (Ch69) |
| `Layouts.h` | Named arrangements of the panels, with their menu (Ch67d) |
| `Commands.h` | Command: an entry of a menu with its keys; DrawMenuBar(), RunShortcuts() (Ch67b); keys as text, ToKeys() (Ch67c); IsPossible, DrawMenuItems() (Ch69b); Label, a name that changes, and keys that repeat (Ch70e); DrawToolbar() (Ch71d); gray buttons (Ch71f); WhileGameHasInput (Ch71g) |
| `Icons.h` | The signs of the icon font, by what they mean (Ch69); tools (Ch71d); Drop and Surface (Ch71e); play mode (Ch71f); Numbers (Ch71g); kinds of assets (Ch72); Build (Ch72j) |
| `Core/EditorCamera.h` | Camera that belongs to no scene; CameraInput, what the user wants in one frame (Ch67b); CameraOptions, CameraPlace, smooth movement (Ch67c); MoveSceneCamera() (Ch67e); Focus(), and turning around a point (Ch71) |
| `Core/IdleTimer.h` | Decides when the editor draws fewer pictures (Ch67c) |
| `Core/RenderingOptions.h` | The graphics settings of the engine as fields, for the preferences (Ch67c) |
| `Core/Theme.h` | Theme, eleven colors by what they mean; their file, GetContrast(), MakeReadable() (Ch67d); two more colors for the outlines (Ch71); one for the grid (Ch71b); the axes (Ch71d); one for the running game (Ch71f) |
| `Core/Style.h` | MakeStyle(): all colors and sizes of ImGui, from a theme, options and the scale of the display (Ch67d) |
| `Core/NamedFiles.h` | A folder with files that the user gives names to, and rules for these names (Ch67d); IsDeviceName() (Ch72d) |
| `Core/SceneDocument.h` | The text of the scene at the last save, and if it is different now; MakeNewScene(), ListScenes(), ListFolders() (Ch67e); MarkUnsaved(), HasFileChanged() (Ch67f); AddSun(), AddSky(), ListPrefabs() (Ch69b); GetPartChanges() (Ch69c); GetMissingPrefabs() (Ch69d); ListFiles() (Ch70); GetChangedMaterials(), RevertMaterials() (Ch70c); Rename(), GetUnsaved() (Ch72d) |
| `Core/Recovery.h` | A copy of what is not saved, in the folder of the user; it exists only until the scene is saved (Ch67f); also changed materials (Ch70c); MoveTo() after a new name of the project (Ch73) |
| `Core/Selection.h` | The selected entities as IDs, in the order of selecting. The last one is the main entity (Ch69); IsSame(): if somebody has clicked in between (Ch72g) |
| `Core/Picking.h` | What a click or a rectangle selects: whole copies or parts, with Shift and Ctrl; GetWorldBox() (Ch71) |
| `Core/IconImage.h` | MakeIconImage(): letters of the icon font as a distance field (Ch71b) |
| `Core/ViewportIcons.h` | ListIcons(): which entity has which icon in the viewport; IconOptions (Ch71b); not for hidden entities (Ch71c) |
| `Core/Visibility.h` | What the user has hidden and locked in the viewport, for whole branches and for each scene; showing only the selection (Ch71c); follows a renamed scene (Ch72d) |
| `Core/SceneStatistics.h` | CountScene(), CountTriangles(), FormatCount() (Ch71c) |
| `Core/Gizmo.h` | Handles that move, turn and scale the selected entities; Ray, GizmoView, MeetLine(), MeetPlane(), GetClosestAngles(), GizmoOptions (Ch71d); Surface, typed numbers (Ch71e); GetPlacement(), how something stands on a surface (Ch72) |
| `Core/Surfaces.h` | SurfaceFinder: what a ray meets first in the scene; GetCorners(), GetFall(), DropEntities() (Ch71e); a surface knows its entity (Ch72) |
| `Core/PlayMode.h` | PlayMode: starts, holds, steps and stops the game, brings the scene back, keeps changes; PlayOptions, PlayState (Ch71f) |
| `Core/GameScreen.h` | GameScreen, a shape or size of a screen; PlaceScreen(), where its picture is in a panel (Ch71g); the window of the project (Ch73) |
| `Core/History.h` | The steps for undo and redo, as differences between texts: Look(), GoTo(), WillWrite(); FindChange(), DescribeChanges() (Ch70e); Rename(): all steps get the new names (Ch72d) |
| `Core/HierarchyLines.h` | ListLines(): the tree as a flat list, with search and sorting; the kind of an entity (Ch69); FindGameIcon() (Ch71b) |
| `Core/SceneEditing.h` | Checks a move of entities and makes it (Ch69); creates, groups, copies, renames and deletes entities, and counts what would be lost (Ch69b); the question before deleting is off (Ch70e); CanCreateFrom(), CreateFromAsset() for models, prefabs and meshes (Ch72) |
| `Core/AssetList.h` | ListProject(), ProjectWatch: all files of the project, read in a thread; AssetKind, GetAssetKind(); ListItems() for a folder or a search, ListParts() of a model (Ch72); GetModelTexture() (Ch72c); names without a file, a list from all folders (Ch72d); TGA and BMP (Ch72e) |
| `Core/BrowserPlaces.h` | The open folder of the asset browser, the way back, and the favorites of each project (Ch72); Rename() (Ch72d) |
| `Core/AssetPlacing.h` | DraggedObject, which is in the scene but in no file until the drop; UseSky() (Ch72) |
| `Core/Studio.h` | Studio: one asset in a scene with light and camera; FitCamera(), as close as possible; FillStudio() (Ch72b); pictures with 512 pixels (Ch72c); other shapes for a material (Ch72g) |
| `Core/Previews.h` | PreviewList: which pictures we have and which is next; Previews: makes them in quiet moments; PreviewAngles for each project (Ch72b); textures, skies and scenes, pictures from the disk in threads, a large picture (Ch72c); the angles follow a renamed file (Ch72d) |
| `Core/AssetFiles.h` | AssetFiles: which files are behind an asset, when they were changed, and a stamp for them (Ch72c); NewNames, ReplaceNames(), ReplaceNamesInModel(), FindNames(): the names inside of a file (Ch72d) |
| `Core/PictureFolder.h` | GetPictureFile(), ReadPicture(), WritePicture(), ShrinkFolder(): the pictures that the editor keeps (Ch72c) |
| `Core/AssetUsers.h` | ProjectUses, UserSearch, UsersWatch: which files and lines of code name an asset, searched in a thread; FindUnused(), FindMissing() (Ch72d); the icon of the project (Ch73); ListCode() (Ch73b); the list of the export (Ch73c) |
| `Core/FileChanges.h` | PlanChange(), CarryOut(): moves files and repairs everything that names them; CheckFileName(), FindFreeName() (Ch72d); WriteText() (Ch73) |
| `Core/Trash.h` | MoveToTrash(), on Linux and on Windows (Ch72d) |
| `Core/FileImport.h` | PlanImport(): everything that belongs to a file, and where each part goes; ImportCopy: copies in a thread, and changes the project only at the end (Ch72e); files whose place is known (Ch72f) |
| `Core/FolderList.h` | ReadFolder(), SortEntries(), ListPlaces(): what is in a folder of the computer, and where people keep their files (Ch72f) |
| `Core/ImportSources.h` | ImportSources: where each file of the project came from, on this computer (Ch72f) |
| `Core/TextureSets.h` | FindTextureSets(), MakeMaterial(): which textures belong together, and where each one goes (Ch72h) |
| `Core/ProjectList.h` | ProjectList: the projects that the editor knows, with stars and times; FindProjectFile(), SearchProjects() (Ch72i); Accept(), NeedsAnswer() (Ch73e) |
| `Core/ProjectTemplates.h` | ListTemplates(), CheckNewProject(), MakeProject(), GetCodeName(): a new project from a folder with files (Ch72i); writes the version (Ch73e) |
| `Core/ProjectVersion.h` | GetEngineVersion(), CompareVersions(), ReadProjectVersion(), UpdateProject() (Ch73e) |
| `Core/Programs.h` | StartProgram() (Ch72i); Process: a program whose text we read; FindProgram(), OpenCode() (Ch72j); FindCMake() (Ch73e) |
| `Core/BuildOutput.h` | GetBuildLevel(), GetBuildProgress(), FindCodePlace(): what CMake, Make, Ninja and the compilers write (Ch72j) |
| `Core/GameBuild.h` | GameBuild: runs CMake for the open project, and notices saved source files; BuildOptions, FindPackage() (Ch72j); a folder of its own for each build, GetEngineType() (Ch73c); GetCMakeArguments(), DescribeBuildOptions() (Ch73e) |
| `Core/ToolCheck.h` | ToolCheck: lets CMake prepare a tiny project; ReadToolReport(), GetInstallCommand() (Ch73e) |
| `Core/SystemReport.h` | GetSystemName(), GetSystemReport(), SplitLicenses() (Ch73e) |
| `Core/TextHistory.h` | TextHistory: undo for small files that are saved at once (Ch73) |
| `Core/ProjectDocument.h` | ProjectDocument: the project file while somebody changes it; FindSharedFolders() (Ch73); TakeChange() (Ch73c) |
| `Core/ActionDocument.h` | ActionDocument: `assets/input.json` while somebody changes it; ActionWatch: the actions that the code asks for (Ch73b) |
| `Core/ExportFiles.h` | ExportSettings in the project file; ListExport(): which files a finished game needs, and who names them; FindLicenses() (Ch73c); capital letters count (Ch73d) |
| `Core/ProgramFile.h` | RemoveConsole(), SetIcon(), GetNeededLibraries(): changes in a program that is already built, and what it needs (Ch73c) |
| `Core/GameExport.h` | GameExport: builds, copies, and replaces the old export; CheckExportFolder() (Ch73c); writes a pack (Ch73d); copies the runtime of Visual C++ (Ch73e) |
| `Core/ExportCommand.h` | `Editor --export Release MyGame.vizproject` (Ch73c); --loose (Ch73d) |
| `Core/PackTools.h` | PackFolder(), TakeOut(), IsSafeName(): a pack out of a folder, and files out of a pack (Ch73d) |
| `Core/Calculation.h` | What somebody types into a number field: `2*(1.5+1)`, `+=0.5` (Ch70) |
| `Core/FieldEditing.h` | One value of several entities: SetValue(), GetDefault(), NumberChange (Ch70); a value of the material of an entity (Ch70c); one element of a list, Arrange() (Ch70d) |
| `Core/ComponentEditing.h` | ListComponents(), AddComponent(), RemoveComponent(), ResetComponent(), ListAssets() (Ch70); ListAssets() for textures (Ch70c); ListAssets() for prefabs and scenes (Ch70d); GetAssetID() (Ch72) |
| `Core/CopyChanges.h` | ListChanges(), CollectChanges(): what is different in a copy, for the inspector; CheckNewPrefab() (Ch70b) |
| `Core/MaterialEditing.h` | DescribeMaterials(), MakeUnique(): where a material lives, who shares it, and a copy for some entities (Ch70c); ChosenMaterials: materials without an entity, SaveMaterialAs() (Ch72g); SaveNewMaterial() (Ch72h) |
| `Core/Layout.h` | Layout, OpenPanels: which panels are open, and where (Ch67d); the hierarchy (Ch69); a place next to any panel for a new one, the history (Ch70e); the statistics (Ch71c); the game (Ch71g); the assets (Ch72) |
| `Core/LogHistory.h` | The last 1000 lines of the log, as a sink of spdlog (Ch67b); MergeEqual(), SetLimit() (Ch67c); Forget() (Ch72j) |
| `Panels/StatisticsPanel.h` | Times of all passes, draw calls, triangles, and what the scene has (Ch71c) |
| `Panels/ViewportPanel.h` | The scene in a panel, with a view of its own (Ch67b); resolution, overlay, place of the camera in each scene (Ch67c); axes of the main entity (Ch69); click, rectangle, list, highlight and SelectingOptions (Ch71); shapes, icons, grid and their options (Ch71b); hidden entities, the button for isolation, more numbers (Ch71c); handles, and a toolbar (Ch71d); surfaces, copies and typing during a drag (Ch71e); a colored frame, and a camera that ignores the time of the game (Ch71f); fills the window, a preview of the selected camera, DescribePicture() (Ch71g); takes models, prefabs, materials and skies (Ch72); the camera for the picture of a scene (Ch72c); the camera follows a renamed scene (Ch72d); Place(): an asset at the mouse, without a drag (Ch72e) |
| `Panels/GamePanel.h` | The picture of the game's own camera, and the place where the game gets its input; GameViewOptions (Ch71g) |
| `Panels/PanelWindow.h` | BeginPanel(): a panel in its place, or over the whole window (Ch71g) |
| `Panels/AssetPanel.h` | The files of the project: tree, tiles or list, search, filter, favorites; AssetOptions (Ch72); pictures in the tiles, turning an object (Ch72b); a large picture at the mouse, a button that deletes all pictures (Ch72c); writing a name, folders as targets, filters for unused and missing files (Ch72d); GetDropFolder() (Ch72e); ShowMaterials: which materials were clicked (Ch72g); entities dropped on a folder become prefabs (Ch72h) |
| `Panels/AssetPicture.h` | PictureSource, DrawPicture(), DrawAsset(), DrawLargePicture(): the picture of an asset outside of the browser (Ch72g) |
| `Panels/FileDialog.h` | FileDialog: chooses files and folders of the computer (Ch72f); OpenForFolder() (Ch72i) |
| `Panels/AssetDrag.h` | The IDs that are on their way: DragAssets(), TakeAssets(), ShowDropFault() (Ch72); TakeDropFault() (Ch72h) |
| `Panels/HierarchyPanel.h` | The tree of the entities: selecting, dragging, switching on and off, search, options (Ch69); renaming in the line, menu (Ch69b); marks at changed parts (Ch69c); dragging an entity to a field (Ch70); icons of components of the game (Ch71b); an eye and a lock for the viewport in each line (Ch71c); takes models and prefabs (Ch72) |
| `Panels/InspectorPanel.h` | The components of what is selected: search, lock, defaults, copy and paste, adding and removing, options (Ch70); marks and a list of the changes in a copy (Ch70b); a section for the material (Ch70c); a line for each element of a list (Ch70d); shows the file of a value in the browser (Ch72); material files with a preview (Ch72g) |
| `Panels/HistoryPanel.h` | A list of all steps, a click goes to one; options for the number and the order (Ch70e) |
| `Panels/FieldWidgets.h` | A widget for each type of field, for one or several entities (Ch70); colors with alpha, alpha modes, textures with a picture (Ch70c); lists, prefabs and scenes (Ch70d); takes assets that somebody drags (Ch72); pictures of assets (Ch72g) |
| `Panels/Picker.h` | A list with a search (Ch70); pictures of assets (Ch72g); folders between pictures (Ch73c) |
| `Panels/FilePlace.h` | Folder and name of a new file, for Save As and Save as Prefab (Ch70b) |
| `Panels/ConsolePanel.h` | The log, with a filter, search, Clear and Copy (Ch67b); equal lines in one (Ch67c); colors of the theme, a font for code (Ch67d); Clear() (Ch71f); a double click opens the code, ShowError() (Ch72j) |
| `Panels/PreferencesPanel.h` | A page for each group of options, search, reset, keys (Ch67c); AddPart() (Ch67d); also for the project settings, DrawOwn() (Ch73) |
| `Panels/ActionsPage.h` | The actions with their controls: press it, a list, a test, the lines of code (Ch73b) |
| `Panels/NamePopup.h` | Asks for the name of a new file (Ch67d) |

### Package (`VizEngine/cmake`, `Tests/installed`)

| File | Purpose |
|------|---------|
| `cmake/HashHeaders.cmake` | Writes the hash of the headers (Ch66e) |
| `cmake/VizPsycheGame.cmake` | `vizpsyche_add_game()`, `vizpsyche_add_project()`, for the source tree and the package (Ch68); warns about the version, and lists the files of the runtime (Ch73e) |
| `cmake/VizPsycheConfig.cmake.in` | What `find_package(VizPsyche)` reads: compiler, build type, runtime library, resources (Ch68) |
| `Tests/installed/RunTest.cmake` | Installs the engine, moves it, and builds a game with it (Ch68) |

### Release (`Packaging`, `Examples/Street`)

| File | Purpose |
|------|---------|
| `Packaging/Package.cmake` | Makes all downloads from what is committed (Ch73f) |
| `Packaging/linux`, `Packaging/windows` | One container for each system, and what it does: build, test, pack (Ch73f) |
| `Packaging/check` | Exports the street on clean Linux systems (Ch73f) |
| `Packaging/README.txt`, `CHECKLIST.md` | For the people who get the package, and for the one who tries it (Ch73f) |
| `Examples/Street/src/Street.cpp` | Walker (Ch73f); Barrier, Switch, Lamp and Spin, from the Sandbox (Ch66 to Ch66c) |
| `Editor/Editor.rc` | The icon in `Editor.exe` (Ch73f) |

### Resources (shaders, themes and fonts)

| File | Purpose |
|------|---------|
| `resources/editor/themes/*.theme.json` | The supplied themes: dark, light, high contrast (Ch67d) |
| `resources/editor/fonts/*.ttf` | Roboto Medium and Cousine, for the editor (Ch67d); Font Awesome Free Solid, for icons (Ch69) |
| `resources/shaders/unlit.shader` | Flat color / texture, no lighting |
| `resources/shaders/defaultlit.shader` | PBR material inputs for the forward paths; includes pbr_lighting.glsl (Ch47) |
| `resources/shaders/alpha_test.glsl` | Opacity and cutoff, included by every shader that draws the shape of a normal object (Ch47) |
| `resources/shaders/pbr_lighting.glsl` | Cook-Torrance PBR with IBL, shadows and light tiles, shared by all paths (Ch47); SSAO in the ambient term (Ch48); SSR in place of the environment reflection (Ch49) |
| `resources/shaders/gbuffer.shader` | Geometry pass of the deferred path: albedo, normal, material and emissive targets (Ch47) |
| `resources/shaders/gbuffer_instanced.shader` | Depth and normals of instanced objects for the G-buffer (Ch47) |
| `resources/shaders/deferred_lighting.shader` | Fullscreen lighting pass of the deferred path (Ch47) |
| `resources/shaders/view_position.glsl` | View-space position from depth, included by the SSAO shaders (Ch48) and the SSR shader (Ch49) |
| `resources/shaders/ssao.shader` | Hemisphere samples tested against the depth buffer (Ch48) |
| `resources/shaders/ssao_blur.shader` | Bilateral blur of the ambient occlusion (Ch48) |
| `resources/shaders/ssr.shader` | Follows the reflected ray of each pixel through the depth buffer (Ch49) |
| `resources/shaders/shadow_depth.shader` | Shadow map depth-only pass, with cut-outs (Ch42c) |
| `resources/shaders/shadow_depth_instanced.shader` | Shadow map depth-only pass for instanced objects (Ch35) |
| `resources/shaders/depth_normal.shader` | Depth and normal prepass, with normal mapping (Ch45) |
| `resources/shaders/depth_normal_instanced.shader` | Depth and normal prepass for instanced objects (Ch45) |
| `resources/shaders/light_culling.shader` | Compute shader: point lights per screen tile (Ch46) |
| `resources/shaders/entity_id.shader`, `entity_id_instanced.shader`, `entity_id.glsl` | Write the number of an entity instead of a color (Ch71) |
| `resources/shaders/selection_outline.shader` | The line around selected entities. Replaces `outline.shader`, which used the stencil buffer (Ch32) from Ch32 to Ch70e |
| `resources/shaders/icon.shader`, `icon_id.shader`, `icon.glsl` | Icons from a distance field, and the numbers of their entities (Ch71b) |
| `resources/shaders/grid.shader` | The grid: where the ray of a pixel hits the ground (Ch71b) |
| `resources/shaders/instanced.shader` | Instanced objects, with simple directional diffuse and specular light (Ch35); SSAO in the ambient term (Ch48) |
| `resources/shaders/equirect_to_cube.shader` | Equirectangular HDR → cubemap |
| `resources/shaders/irradiance_convolution.shader` | Diffuse IBL irradiance map generation; number of samples as a uniform (Ch58c) |
| `resources/shaders/prefilter_environment.shader` | Specular IBL pre-filtered environment map; number of samples as a uniform (Ch58c) |
| `resources/shaders/atmosphere.glsl` | What is in the air, light along a ray, layout of the tables; included by the five shaders below (Ch58c) |
| `resources/shaders/atmosphere_transmittance.shader` | Table 1: what gets through the air (Ch58c) |
| `resources/shaders/atmosphere_many.shader` | Table 2: light that has scattered more than once (Ch58c) |
| `resources/shaders/atmosphere_sky.shader` | Table 3: the whole sky (Ch58c) |
| `resources/shaders/atmosphere_cubemap.shader` | The sky as a cubemap for IBL, without the sun (Ch58c) |
| `resources/shaders/atmosphere_screen.shader` | The sky as the background, with the disk of the sun (Ch58c), stars and the moon (Ch58d) |
| `resources/shaders/brdf_integration.shader` | BRDF integration LUT generation |
| `resources/shaders/skybox.shader` | Cubemap skybox rendering |
| `resources/shaders/bloom_extract.shader` | Bright pass: soft threshold |
| `resources/shaders/bloom_blur.shader` | Separable Gaussian blur |
| `resources/shaders/tonemapping.shader` | Tone mapping, gamma correction, color grading; dithering (Ch58c) |

---

## Class Diagram

```
VizEngine (namespace)
│
├── Engine (singleton)
│   ├── Get() → singleton access
│   ├── Run() → main game loop, false after a failure [Ch54]
│   ├── Quit() → request shutdown, which Application::CanQuit() may refuse [Ch67e]
│   ├── GetWindow(), GetRenderer(), GetUIManager()
│   ├── GetCPUTimer() → CPUTimer& [Ch62]
│   ├── GetClock() → GameClock& [Ch63] — GetStepFraction() for UpdateWorldTransforms() [Ch63b]
│   ├── GetActions() → const InputActions& [Ch64]
│   ├── GetSceneRuntime() → SceneRuntime& [Ch65]
│   ├── GetSceneRenderer() → SceneRenderer&, created by the first call [Ch65b]
│   ├── GetWindowView() → RenderView&, AddView(name, width, height), RemoveView(view) [Ch67]
│   ├── GetDeltaTime() — measured, without pause and limit
│   ├── HasDebugContext() [Ch54]
│   ├── GetSettings(), GetGraphicsSettings(), SetVSync(), ResetSettings() [Ch55b]
│   ├── SetIdleWait(seconds) [Ch67c]
│   ├── SetTitle(title) [Ch67e]
│   └── OnEvent() → routes to Application
│
├── Application (base class)
│   ├── OnCreate() → initialization, before the first scene is loaded
│   ├── OnSceneLoaded(scene) → what is not in the scene file [Ch65]
│   ├── OnFixedUpdate(step) → simulation, 0 or more times per frame, before OnUpdate() [Ch63b]
│   ├── OnUpdate(deltaTime) → game logic, in game time [Ch63], before the systems of this phase [Ch65]
│   ├── OnRender() → drawing on top, after the engine has drawn the scene [Ch65b]
│   ├── OnImGuiRender() → UI
│   ├── OnEvent() → event handling
│   ├── CanQuit() → false: the program goes on [Ch67e]
│   ├── KeepScene() → the text of the scene for after a new build of the game [Ch67f]
│   └── OnDestroy() → cleanup
│
├── Input (static)
│   ├── Init(), Update(), EndFrame()
│   ├── IsKeyPressed/Held/Released()
│   ├── IsMouseButtonPressed/Held/Released()
│   ├── GetMousePosition(), GetMouseDelta()
│   ├── GetScrollDelta()
│   ├── SetCursorCaptured(captured), IsCursorCaptured() [Ch64]
│   └── IsGamepadConnected(), IsGamepadButtonHeld(), GetGamepadStick(), GetGamepadTrigger() [Ch64]
│
├── InputActions [Ch64]
│   ├── IsPressed/IsHeld/IsReleased(name) — for a button
│   ├── GetAxis(name), GetVector(name) — GetVector() also for a motion, which is a distance already
│   ├── GetAll(), IsFileBroken()
│   ├── Load(file), ReloadChanged() — by the Engine
│   └── Update(frame), BeginStep(), EndSteps() — by the Engine, after UIManager::BeginFrame()
│
├── SceneRuntime [Ch65]
│   ├── GetScene() → always the same object, GetScenePath()
│   ├── SwitchScene(path) — a wish, the Engine loads it before the next frame
│   ├── AddSystem(name, Phase::FixedStep/Update/LateUpdate, function, RunWhenStopped), GetSystems()
│   ├── SetRunning(running), IsRunning()
│   ├── SetSmoothMotion(smooth), GetSmoothMotion()
│   └── LoadWantedScene(), SwitchBehaviours() [Ch66], RunSystems(), Update(), Clear() — by the Engine
│
├── GameLibrary [Ch66d]
│   ├── GameLibrary(runtime, letGo) — letGo runs in each unloading, for what others keep of the game [Ch66e]
│   ├── Load(file, copies) → false if it is missing, does not fit, or has thrown. Nothing of it is left then
│   ├── ReloadChanged() → true if a new build has replaced the game, by the Engine [Ch66e]
│   ├── Unload() → the scene is empty afterwards
│   └── IsLoaded()
│
├── Behaviour (base class, component) [Ch66]
│   ├── OnStart(), OnEnable() → before the first update
│   ├── OnFixedUpdate(step), OnUpdate(deltaTime), OnLateUpdate(deltaTime) → before the systems of the phase
│   ├── OnDisable(), OnDestroy()
│   ├── Enabled — the first field in the inspector and in files
│   ├── GetScene(), GetEntity() — from OnStart() on
│   ├── Get<T>() → component of this entity, Find<T>(entity) → component or behaviour, nullptr without one
│   ├── After(seconds, function), Every(seconds, function), Run(task) → a number for Stop(), before OnUpdate() [Ch66c]
│   ├── Stop(number), StopAll() [Ch66c]
│   └── GetState(), SwitchOn(), SwitchOff(), End(), GoOn(), IsAnyWaiting() [Ch66c] — by the Engine
│
├── Task (what a coroutine returns) [Ch66c]
│   ├── co_await Seconds{ time }, NextFrame{}, NextStep{}, Until{ condition }, or another Task
│   └── GoOn(deltaTime, isFixedStep) → true at the end — by Behaviour
│
├── Messages (static) [Ch66b]
│   ├── Send(scene, receiver, message, sender) → how many have received it. Also with a MessageName
│   ├── Register<T>(name) → a name for the inspector and files, only for a message without data
│   └── GetAll(), Find(name) → MessageType: Name, Send
│
├── Paths (static) [Ch55]
│   ├── Init(file) → error text, empty if all is well
│   ├── Resolve(path), HasRoot(path)
│   ├── GetUserFile(ending) → <user folder>/<program><ending>
│   ├── Clean(path) → one spelling for each path [Ch56]
│   ├── GetStartScene() → from the project file, can be empty [Ch65]
│   ├── GetGameLibrary() → from the paths file, can be empty [Ch66d]
│   └── GetProjectName(), ToUtf8(path)
│
├── Files (static) [Ch73d]
│   ├── Read(path) → the whole file, from the disk or a pack. Nothing if it is missing or damaged
│   ├── Exists(path), List(folder)
│   └── GetFault(path) → why its pack cannot be used
│
├── Assets (static) [Ch56]
│   ├── GetModel(path), GetMesh(id) → a missing model is nullptr, a missing mesh a pink cube [Ch59]
│   ├── GetTexture(id, use) → pink if missing; use: TextureUse::Color or Data [Ch56b]
│   ├── GetMaterial(id) → pink if missing, SaveMaterial(material, path) [Ch56b]
│   ├── GetSky(id) → pink if missing, nullptr for an empty text [Ch58b]
│   ├── GetPrefab(path) → marked as missing if there is no file, LoadPrefab(path) reads it again [Ch60]
│   ├── FindID(mesh), FindID(material), FindID(texture), FindID(sky), CleanID(id)
│   ├── GetList() → ID and number of users of each asset
│   ├── ReloadChanged(), GetBrokenFiles() [Ch57]
│   └── RemoveUnused(), Clear()
│
├── ComponentRegistry (static) [Ch58]
│   ├── Register<T>(name) → ComponentBuilder: Field(), Degrees(), Hidden(), Color(), Choice() [Ch58b],
│   │     NotInInspector(), NotRemovable(), NotSaved(), OnRemoved<&Function>() [Ch65],
│   │     Receives<&Class::Function>() [Ch66b]
│   ├── Ignore<T>() → for results of systems, never copied or saved
│   ├── GetAll(), Find(name) → ComponentType: Name, ID, Fields, Has, Find, Add, Remove, Copy
│   ├── ConnectHooks(registry) — by the Engine, for the functions of OnRemoved() [Ch65]
│   └── WarnAboutUnknown(registry, entity)
│
│   Functions that use it
│   ├── DrawInspector(uiManager, registry, entity), DrawField(uiManager, field, value)
│   └── ToJson(registry, entity), FromJson(text, registry, entity)
│
├── Log (static)
│   ├── Init(file) — without a name only the console [Ch54]
│   ├── SetCoreLogLevel(), SetClientLogLevel()
│   ├── GetCoreLogger(), GetClientLogger()
│
├── Camera
│   ├── SetPosition(), SetRotation()
│   ├── SetWorldMatrix(world) [Ch53] — follows an entity, without its scale
│   ├── GetViewMatrix(), GetProjectionMatrix()
│   ├── GetViewProjectionMatrix()
│   └── Move*() helpers
│
├── Transform (struct, component) [Ch52]
│   ├── Position, Rotation, Scale
│   ├── GetRotationDegrees(), SetRotationDegrees()
│   ├── GetModelMatrix() — relative to the parent [Ch53]
│   └── FromMatrix(matrix) [static, Ch53]
│
├── Mesh
│   ├── Bind(), Unbind()
│   ├── GetVertexArray(), GetIndexBuffer()
│   ├── GetBounds() → const Bounds& [Ch62]
│   └── CreateCube(), CreatePlane(), CreatePyramid(), CreateSphere() [static factories]
│
│   Vertex (struct)
│   ├── Position, Normal, Color, TexCoords [Ch13]
│   ├── Tangent, Bitangent            [Ch34 — TBN normal mapping]
│
├── Scene
│   ├── Add() → entt::entity, Remove(entity), Clear() [Ch51]
│   ├── Renew() → after Clear(): an empty registry that still knows the old handles [Ch66d]
│   ├── Create(name) → entt::entity [Ch52] — an entity with only a Name
│   ├── SetEnabled(entity, enabled), IsEnabled(entity) [Ch52], IsActive(entity) → also asks the parents [Ch66]
│   ├── RemoveBehaviour<T>(entity) [Ch66] — as Remove(), it waits while a behaviour runs
│   ├── GetCamera(entity, aspectRatio) → Camera [Ch52]
│   ├── Add(model, name) → entt::entity [Ch53] — all nodes below one new entity
│   ├── SetParent(child, parent, keepWorld), GetParent(), GetChildren(), IsBelow() [Ch53]
│   ├── Place(entity, parent, before, keepWorld) [Ch69] — also the order among siblings and roots
│   ├── Duplicate(entity) → entt::entity [Ch58] — with everything below it, same meshes and materials
│   ├── GetID(entity) → UUID, Find(id), CreateWithID(id), GetRoots() [Ch59]
│   ├── GetActiveCamera(), SetActiveCamera(entity) [Ch59]
│   ├── SaveScene(file, scene), LoadScene(file, scene) — free functions in SceneFile.h [Ch59]
│   ├── WriteBranches(scene, entities), ReadBranches(text, name, scene) — free functions in SceneFile.h [Ch69b]
│   ├── WriteSceneText(scene), ReadSceneText(text, name, scene) — also there [Ch67e]
│   ├── GetPrefabRoot(entity) → root of its copy, or entt::null [Ch60]
│   ├── SaveAsPrefab(scene, entity, path), AddPrefab(scene, path), UnpackPrefab(scene, root) — in Prefab.h [Ch60]
│   ├── UpdatePrefabs(scene) once per frame, before UpdateWorldTransforms() [Ch60b]
│   ├── ApplyToPrefab(scene, root, withRootValues), RevertPrefab(scene, root), AddToPrefab(scene, entity, copy) [Ch60b]
│   ├── GetPrefabCopies(scene, entity) → roots from the inside to the outside, GetOwnValues(scene, root) [Ch60b]
│   ├── UpdateWorldTransforms(stepFraction = 1) [Ch53] — once per frame, after all that changes a Transform. Below 1, it shows SmoothMotion between two steps [Ch63b]
│   ├── BeginStep(), EndStep() — around the systems of a fixed step [Ch63b]
│   ├── SkipSmoothing(entity) — for a jump inside a step [Ch63b]
│   ├── ComputeWorldMatrix(entity) — the exact place, not the one in the picture [public: Ch63b]
│   └── GetRegistry() → entt::registry& [Ch51]
│
├── Components (structs) [Ch52]
│   ├── Name: Value — display name
│   ├── MeshRenderer: MeshPtr, Surface (a shared Material, never nullptr [Ch56b]), GetSurface() for drawing [Ch59]
│   ├── Instances: Count, Matrices — draws the mesh once per matrix
│   ├── CameraLens: FOV, NearPlane, FarPlane
│   ├── Environment: SkyPtr, IBLIntensity, GroundColor, GroundIntensity, Background [Ch58b]
│   ├── Atmosphere: SkyColor, Air, HazeColor, Haze, GroundColor, SunSize, Brightness, SunsetColor,
│   │     Sunset, NightColor [Ch58c] — next to an Environment, replaces its sky
│   │     UseTime, Hour, DayMinutes, NoonHeight, North, Stars, StarBrightness, Twinkling,
│   │     MoonColor, MoonBrightness, MoonSize, MoonPhase [Ch58d]
│   ├── PostProcessing: Exposure, ToneMapping, WhitePoint, Bloom*, ColorGrading, LUTContribution,
│   │     Saturation, Contrast, Brightness [Ch58b] — read from the entity with the active Environment
│   ├── Disabled — no data; the renderer leaves out the entity and everything below it
│   ├── Hierarchy: Parent, FirstChild, LastChild, Previous, Next — written only by Scene [Ch53]
│   ├── WorldTransform: Matrix — a result, never set by hand [Ch53]
│   └── Inactive — a result: the entity or one above it is Disabled [Ch53]
│
├── Model
│   ├── LoadFromFile() [static factory]
│   ├── GetMeshes(), GetMaterials()
│   ├── GetNodes() [Ch53] — Node: Name, Parent, Local, FirstMesh, MeshCount
│   ├── GetMaterialForMesh()
│   ├── GetTextures(use), GetMeshPart(index), CountPartUsers() [Ch56]
│   ├── GetName(), IsValid()
│   └── (ModelLoader inner class drives tinygltf)
│
├── Material (struct) — glTF material data
│   ├── BaseColor, Metallic, Roughness, AO
│   ├── EmissiveFactor, Alpha (AlphaMode), AlphaCutoff, DoubleSided
│   ├── BaseColorTexture, MetallicRoughnessTexture, NormalTexture
│   ├── OcclusionTexture, EmissiveTexture
│   └── BindAlpha(shader), IsTransparent(), GetCutoff() [Ch52]
│
├── DirectionalLight (struct, component) [Ch52]
│   ├── Direction, Diffuse
│   └── GetDirection() → normalized
│
├── PointLight (struct, component) [Ch52]
│   ├── Diffuse — the position is in the Transform [Ch52]
│   ├── Constant, Linear, Quadratic attenuation
│   └── Range, GetRange()              [Ch46] — 0 = computed from the attenuation
│
├── OpenGL Wrappers
│   ├── VertexBuffer: Bind(), Unbind(), GetID()
│   ├── IndexBuffer: Bind(), Unbind(), GetCount()
│   ├── VertexArray: LinkVertexBuffer(), LinkInstanceBuffer(), Bind(), Unbind()
│   ├── VertexBufferLayout: Push<T>(), GetElements()
│   ├── Shader: Bind(), Unbind(), Set*() uniforms, remembered for a reload [Ch57],
│   │     #shader compute files [Ch46], #include "file" [Ch47],
│   │     Reload(), ReloadChanged() [static], GetBrokenFiles() [static] [Ch57]
│   ├── Texture: Bind(slot), Unbind(), GetWidth(), GetHeight()
│   │     LoadHDR() [static], empty cubemap constructor [Ch30]
│   │     SetFilter(), SetWrap(), SetBorderColor() [Ch28]
│   ├── Texture3D: CreateNeutralLUT() [static], Bind(slot), Unbind() [Ch41 — 3D color grading LUT]
│   ├── Framebuffer: Bind(), Unbind(), AttachColorTexture(),
│   │     AttachDepthTexture(), AttachDepthStencilTexture(),
│   │     SetDrawBuffers() [Ch47], IsComplete(), SetName() [Ch54]
│   ├── Renderer: Clear(), ClearColor() [Ch45], Draw(), DrawInstanced(), SetViewport(),
│   │     PushViewport(), PopViewport() [Ch29],
│   │     SetDepthFunc(), SetDepthMask(), SetColorMask() [Ch32],
│   │     EnableStencilTest(), SetStencilFunc/Op/Mask(), ClearStencil() [Ch32],
│   │     EnableFaceCulling(), DisableFaceCulling() [Ch32], EnableBlending(), SetBlendFunc() [Ch33],
│   │     EnablePolygonOffset(), DisablePolygonOffset() [Ch29],
│   │     EnableDepthClamp(), DisableDepthClamp() [Ch35],
│   │     Dispatch(), IssueMemoryBarrier() [Ch46]
│   ├── ShaderStorageBuffer: SetData(), Bind(bindingPoint), Unbind(bindingPoint) [Ch44],
│   │     Reserve(size) [Ch46]
│   ├── GLFWManager: PollEvents(), SwapBuffers(), WindowShouldClose(),
│   │     SetEventCallback(), GetWidth(), GetHeight(), GetWindow()
│   ├── ErrorHandling (namespace): HandleErrors(breakOnError) → enables debug output, logs messages,
│   │     SetLabel(type, id, name) [Ch54]
│   ├── CubemapUtils: EquirectangularToCubemap() [Ch30], GenerateIrradianceMap(),
│   │     GeneratePrefilteredMap(), GenerateBRDFLUT() [Ch38]
│   └── FullscreenQuad: Render() [Ch39 — NDC quad for post-process]
│
├── Material System
│   ├── RenderMaterial
│   │   ├── Bind(), Unbind()
│   │   ├── SetFloat/Int/Bool/Vec2/Vec3/Vec4/Mat3/Mat4()
│   │   ├── SetTexture(name, texture, slot)
│   │   ├── GetParameter<T>(), HasParameter()
│   │   ├── GetName(), GetShader(), IsValid()
│   │   └── UploadParameters() [virtual, can be overridden]
│   │
│   ├── PBRMaterial : RenderMaterial
│   │   ├── SetAlbedo/Metallic/Roughness/AO/Alpha()
│   │   ├── SetAlbedoTexture(), SetNormalTexture()
│   │   ├── SetMetallicRoughnessTexture/AOTexture/EmissiveTexture(), SetEmissiveFactor() [Ch42b]
│   │   ├── SetAlphaCutoff() [Ch42c]
│   │   ├── SetIrradianceMap/PrefilteredMap/BRDFLUT()
│   │   ├── SetUseIBL(), SetLowerHemisphereColor/Intensity()
│   │   └── SetShadowMap()
│   │
│   ├── UnlitMaterial : RenderMaterial
│   │   ├── SetColor(), SetMainTexture()
│   │   └── SetUseTexture(), SetMVP()
│   │
│   └── MaterialFactory (static)
│       ├── CreatePBR(name), CreatePBR(shader, name)
│       ├── CreateUnlit(name), CreateUnlit(shader, name)
│       ├── CreateGold(), CreateChrome(), CreateCopper(), CreatePlastic()
│       └── ClearCache()
│
├── Scene Renderer
│   ├── SceneRenderer
│   │   ├── SceneRenderer()
│   │   ├── Render(scene, views, renderer, state = nullptr) [views: Ch67, another scene: Ch72b]
│   │   ├── SetRenderPath(type), GetRenderPathType() [Ch46], GetRenderPathName(view)
│   │   ├── ApplyGraphics(settings), UsesGraphics(settings) [Ch55b]
│   │   ├── OnImGuiDebug(view)
│   │   ├── Set*() — material, instanced shader, outlines
│   │   ├── SetUseIBL(), SetShowSkybox() and their getters, IsUsingIBL() [Ch58b]
│   │   ├── GetPostProcess() → PostProcessPipeline*
│   │   ├── GetLightManager() → LightManager* [Ch44]
│   │   ├── GetShadowPass() → ShadowPass*
│   │   ├── GetShadow() → const ShadowData& [Ch72b]
│   │   ├── SetEnableDepthPrepass(), GetEnableDepthPrepass() [Ch45]
│   │   ├── GetDepthPrepass() → DepthNormalPrepass* [Ch45]
│   │   ├── SetEnableSSAO(), GetEnableSSAO() [Ch48]
│   │   ├── GetSSAO() → SSAOEffect* [Ch48]
│   │   ├── SetEnableSSR(), GetEnableSSR() [Ch49]
│   │   ├── GetSSR() → SSREffect* [Ch49]
│   │   ├── GetTimer() → const GPUTimer* [Ch50] — shadow map and sky, the rest is in the view [Ch67]
│   │   ├── GetDebugLines() → DebugLinePass* [Ch61]
│   │   ├── SetEnableCulling(), GetEnableCulling() [Ch62]
│   │   ├── GetObjectCount(), GetShadowCasterCount() → size_t [Ch62]
│   │   ├── SetCPUTimer(timer) [Ch62]
│   │   └── SetTime(seconds) — game time, for the stars [Ch63]
│   │
│   ├── RenderView (struct) [Ch67]
│   │   ├── RenderView(name, width, height, isWindow)
│   │   ├── Name, IsWindow, Width, Height, ActiveCamera (for one frame), Path (optional)
│   │   ├── SelectedObject, FreezeCulling, ShowObjectBoxes, ForgetLastFrame()
│   │   ├── Picture, PictureTarget — null for the window
│   │   ├── HDRColor, HDRDepth, HDRTarget
│   │   ├── Prepass, SSAO, SSR, Tiles, Geometry, Glow — written again in each frame
│   │   ├── LastFrame, CullingView, Timer — kept until the next frame
│   │   └── VisibleObjects, Prepare()
│   │
│   ├── RenderPath (abstract)
│   │   ├── OnAttach(), OnDetach()
│   │   ├── Execute(data), ExecuteTransparent(data), OnImGuiDebug(view)
│   │   ├── NeedsDepthPrepass() [Ch46], ProvidesGBufferDepth() [Ch47]
│   │   ├── GetName()
│   │   └── IsValid()
│   │
│   ├── ForwardRenderPath : RenderPath
│   │   └── (implements all RenderPath pure virtuals)
│   │
│   ├── ForwardPlusRenderPath : ForwardRenderPath [Ch46]
│   │   └── TileSize = 16
│   │
│   ├── DeferredRenderPath : ForwardPlusRenderPath [Ch47]
│   │   └── G-buffer: albedo, normal, material (roughness, AO, metallic), emissive, depth
│   │
│   ├── ShadowPass
│   │   ├── ShadowPass(resolution = 2048)
│   │   ├── Process(targets, scene, casters, light, renderer, drawInstanced = true) → ShadowData [casters: Ch62, targets: Ch72b]
│   │   ├── ComputeLightSpaceMatrix(light) → mat4 [public since Ch62]
│   │   └── IsValid(), GetResolution(), SetResolution() [Ch55b]
│   │
│   ├── SSAOEffect [Ch48]
│   │   ├── SSAOEffect(), MaxSamples = 64
│   │   ├── Process(targets, camera, renderer, quad, depth, normals) → shared_ptr<Texture>
│   │   ├── IsValid(), GetTexture(targets)
│   │   └── Set/Get: Radius, Bias, Power, SampleCount, EnableBlur
│   │
│   ├── SSREffect [Ch49]
│   │   ├── SSREffect()
│   │   ├── Process(targets, last, camera, renderer, quad, depth, normals) → shared_ptr<Texture>
│   │   ├── StoreFrame(last, color, camera), IsValid()
│   │   └── Set/Get: StepCount, MaxDistance, Thickness
│   │
│   ├── DepthNormalPrepass [Ch45]
│   │   ├── DepthNormalPrepass()
│   │   ├── Process(targets, depth, scene, objects, camera, renderer, drawInstanced = true) → PrepassOutput [objects: Ch62]
│   │   └── IsValid()
│   │
│   ├── LightManager [Ch44]
│   │   ├── Collect(scene) [Ch52] — replaces all lights, once per frame
│   │   ├── AddPointLight(position, light), ClearPointLights(), GetPointLightCount()
│   │   ├── SetDirectionalLight(), ClearDirectionalLight(), GetDirectionalLight(), HasDirectionalLight()
│   │   └── Upload(), Bind(bindingPoint = 0)
│   │
│   ├── DebugDraw [Ch61] — all static
│   │   ├── Line(from, to, color), Arrow(from, to, color), Box(matrix, color)
│   │   ├── Sphere(center, radius, color), Frustum(viewProjection, color), Axes(matrix, length = 1)
│   │   ├── GetLines(), Clear() — once per frame, by the Engine
│   │   └── BeginStep(), EndSteps() — by the Engine, around the fixed steps [Ch63b]
│   │
│   ├── DrawEntityShapes(scene, selected, all, aspectRatio, renderer, activeCameraToo) [Ch61, last one Ch67b]
│   │
│   ├── DebugLinePass [Ch61]
│   │   ├── Upload() — once per frame [Ch67]
│   │   ├── Render(camera, renderer, depth) — into the bound framebuffer
│   │   └── IsValid(), Set/Get: Width, HiddenOpacity
│   │
│   └── PostProcessPipeline
│       ├── PostProcessPipeline()
│       ├── Process(hdrColorTexture, look, renderer, bloomTargets, target, timer = nullptr) — look: PostProcessing [Ch58b]
│       └── SetEnableBloom(), SetGamma(), SetColorGradingLUT()
│
├── Renderer Features
│   ├── Sky [Ch58b]
│   │   ├── Sky(cubemap) — makes the maps for IBL
│   │   ├── Sky(cubemap, irradianceMap, prefilteredMap) [Ch58c]
│   │   └── GetCubemap(), GetIrradianceMap(), GetPrefilteredMap()
│   │
│   ├── SkyAtmosphere [Ch58c]
│   │   ├── GetSunlight(atmosphere, toSun) — static, without OpenGL
│   │   ├── GetSunDirection(atmosphere), GetMoonlight(atmosphere, toSun) — static [Ch58d]
│   │   ├── AdvanceTime(scene, deltaTime) — static, moves the hour [Ch58d]
│   │   ├── Update(atmosphere, toSun, sunColor, renderer, quad) — only works after a change
│   │   ├── Render(camera, renderer, quad, time) [time: Ch63]
│   │   └── GetSky(), IsValid()
│   │
│   ├── Skybox
│   │   ├── Skybox()
│   │   └── Render(camera, cubemap) [Ch58b]
│   │
│   └── Bloom
│       ├── Bloom()
│       ├── Process(targets, hdrTexture) → blurred bright texture
│       └── SetThreshold/Knee/BlurPasses()
│
├── Events
│   ├── Event (base): GetEventType(), GetName(), IsInCategory(), Handled
│   ├── EventDispatcher: Dispatch<T>(handler)
│   ├── WindowResizeEvent, WindowCloseEvent, WindowFocusEvent, WindowLostFocusEvent
│   ├── KeyPressedEvent(keycode, isRepeat), KeyReleasedEvent, KeyTypedEvent(codepoint)
│   └── MouseMovedEvent, MouseScrolledEvent, MouseButtonPressedEvent, MouseButtonReleasedEvent
│
├── UIManager
│   ├── BeginFrame(), Render()
│   ├── StartWindow(), StartFixedWindow() [Ch27], EndWindow()
│   ├── Text(), Button(), Checkbox(), SliderFloat(), ColorEdit4(), ...
│   ├── Combo() [Ch39], SliderInt() [Ch40]
│   ├── Image() [Ch27], CollapsingHeader() [Ch32]
│   ├── SetNextWindowPlace(), StartOverlay(), StartSection(), EndSection() [Ch50]
│   ├── ErrorText() [Ch57]
│   └── OnEvent(), WantsKeyboard(), WantsMouse() [Ch26]
│
└── ErrorHandling (namespace)
    ├── HandleErrors(breakOnError) → enables debug output and sets the OpenGL debug callback
    └── SetLabel(type, id, name) [Ch54] — the name that RenderDoc shows
```

---

## Key Design Patterns

### RAII (Resource Acquisition Is Initialization)
All OpenGL wrappers acquire resources in constructor, release in destructor. No manual `glDelete*` calls in application code.

### Factory Method
`Mesh::CreateCube()`, `MaterialFactory::CreateGold()`, `Model::LoadFromFile()`.

### Strategy (Ch43)
`RenderPath` is an abstract strategy. `SceneRenderer` holds one object per type, made when it is first needed, and delegates `Execute()` to the path of the view (Ch67). `SetRenderPath(type)` switches the path at runtime, and a view can have one of its own. All three types exist since Chapter 47, and Forward+ is the default since Chapter 50. A path whose shaders fail to load logs a warning and falls back to Forward.

### Entity-Component System (Ch51)
An entity is an `entt::entity`, a number with a version. Components are plain structs in the `entt::registry` of the `Scene`, and systems are functions that loop over a view. Store entities, not pointers to components. The Sandbox defines components of its own (`Spin`, `Hover`), which the engine does not know.

### Template Method (Ch42)
`RenderMaterial::Bind()` calls the virtual `UploadParameters()`. Derived classes can override `UploadParameters()` to add custom uniform logic without reimplementing the bind sequence.

### Singleton
`Engine` uses a Meyer's singleton. `Log` uses static methods over a static logger instance.

### State Machine Wrapper
All OpenGL wrappers have `Bind()`/`Unbind()` to manage OpenGL's global state machine.

### Errors (Ch54)
A mistake of the caller is a `VP_CORE_ASSERT`, which exists only in debug builds. A missing or broken file is logged, and the program goes on. A constructor that cannot make a usable object throws.

### An Owner for Every File (Ch55)
The first folder of a path names the owner: `resources/` is the engine, `assets/` the project. Files that the program writes go to the folder of the user, through `Paths::GetUserFile()`. No code uses the working directory. Files of the project and the engine are read with `Files`, because they can be in a pack (Ch73d).

### Rule of 5
Resource-owning classes delete copy operations and implement move semantics.

---

## Memory Management

### Ownership Rules

| Object | Owned By | Smart Pointer | Lifetime |
|--------|----------|---------------|----------|
| VertexBuffer, IndexBuffer, VertexArray | Mesh | `unique_ptr` | Until Mesh destroyed |
| Shader | SandboxApp / MaterialFactory cache | `shared_ptr` | Until last reference gone |
| Texture (scene textures) | SandboxApp | `shared_ptr` | Until scope ends |
| Texture (IBL maps) | SandboxApp → SceneRenderer | `shared_ptr` | Until scope ends |
| Mesh | Scene / SandboxApp | `shared_ptr` | Until last reference gone |
| Components | Registry of the Scene (Ch51) | value | Until removed, or their entity destroyed |
| Camera | RenderView (Ch67) | value | One frame, built from WorldTransform and CameraLens (Ch52, Ch53) |
| Instance buffer | Instances component (Ch52) | `shared_ptr` | Until its entity destroyed |
| Model | SandboxApp | `unique_ptr` | Until scope ends |
| Material (glTF or file) | Model or Assets, MeshRenderer | `shared_ptr` (Ch56b) | Until last reference gone |
| RenderMaterial / PBRMaterial | SandboxApp / Scene | `shared_ptr` | Until last reference gone |
| RenderPath | SceneRenderer | `unique_ptr`, one per type (Ch67) | Until SceneRenderer destroyed |
| LogHistory | Log and ConsolePanel | `shared_ptr` (Ch67b) | Until both are gone |
| RenderView | Engine | `unique_ptr` (Ch67) | The one of the window until the program ends, others until one frame after `RemoveView()` |
| Textures and framebuffers of a picture | RenderView | `shared_ptr` (Ch67) | Until the view has another size, or is gone |
| GPUTimer | SceneState (Ch72b), RenderView (Ch67) | value | Until its owner is destroyed |
| CPUTimer | Engine | value, SceneRenderer has a pointer (Ch62) | Until the program ends |
| GameClock | Engine | value (Ch63) | New at each `Run()` |
| InputActions | Engine | value (Ch64) | Until the program ends |
| Scene, systems | SceneRuntime, owned by Engine | value (Ch65) | Emptied before the application goes. The scene also at each switch |
| Library of the game | GameLibrary, owned by Engine | a handle of the system (Ch66d) | From before the first scene until after `OnDestroy()`, or until there is a new build (Ch66e) |
| ShadowPass | SceneRenderer | `unique_ptr` | Until SceneRenderer destroyed |
| DepthNormalPrepass | SceneRenderer | `unique_ptr` | Until SceneRenderer destroyed |
| SSAOEffect | SceneRenderer | `unique_ptr` | Until SceneRenderer destroyed |
| SSREffect | SceneRenderer | `unique_ptr` | Until SceneRenderer destroyed |
| PostProcessPipeline | SceneRenderer | `unique_ptr` | Until SceneRenderer destroyed |
| DebugLinePass | SceneRenderer | `unique_ptr` (Ch61) | Until SceneRenderer destroyed |
| Bloom | PostProcessPipeline | `unique_ptr` | Until PostProcessPipeline destroyed |
| LightManager, ShadowTargets | SceneState (Ch72b) | value | Until the state is destroyed |
| SceneState | SceneRenderer for the active scene, ExtraScene | `unique_ptr`, value (Ch72b) | Until its owner is destroyed |
| ExtraScene | Engine | `unique_ptr` (Ch72b) | Until `RemoveScene()` or the end of the program. Emptied when the game is loaded again |
| SceneRenderer | Engine | `unique_ptr` (Ch65b), before that the application | Until the program ends, before the library of the game goes (Ch66d). New contents at the same address when the game is loaded again (Ch66e) |
| Skybox | SceneRenderer | `unique_ptr` (Ch58b) | Until SceneRenderer destroyed |
| SkyAtmosphere | SceneState (Ch72b) | `unique_ptr` (Ch58c) | Until the state is destroyed |
| Sky | Assets, Environment component | `shared_ptr` (Ch58b) | Until nobody uses it and `RemoveUnused()` runs |

### No Raw `new`/`delete`

- Stack allocation for small, local objects
- `std::unique_ptr` for single-owned heap objects
- `std::shared_ptr` for resources used by multiple owners (textures, meshes, shaders)
- RAII classes that clean up OpenGL resources in destructors

---

## Logging Quick Reference

### Core Logger (Engine)

```cpp
VP_CORE_TRACE("Detailed debug info");
VP_CORE_INFO("General info");
VP_CORE_WARN("Something unexpected");
VP_CORE_ERROR("Error occurred");
VP_CORE_CRITICAL("Fatal error");
```

### Client Logger (Application)

```cpp
VP_TRACE("Detailed debug info");
VP_INFO("General info");
VP_WARN("Something unexpected");
VP_ERROR("Error occurred");
VP_CRITICAL("Fatal error");
```

### Format Strings

```cpp
VP_INFO("Value: {}", 42);
VP_INFO("{} + {} = {}", 1, 2, 3);
VP_INFO("Float: {:.2f}", 3.14159);
```

---

## Performance Notes

### Optimizations in Place
- Uniform location caching in Shader (no `glGetUniformLocation` per frame)
- Index buffers reduce vertex duplication
- Shared mesh geometry via `shared_ptr` (multiple objects, one GPU upload)
- Hardware instancing for large object counts via `DrawInstanced` (Ch35) and the `Instances` component (Ch52)
- Optional depth prepass, so hidden fragments are rejected before shading (Ch45)
- Tile-based light culling, so a fragment loops only over the point lights near it (Ch46)
- Deferred path, so hidden fragments never run the lighting shader (Ch47)

### Current Limitations (appropriate for learning)
- Single directional light shadow map (no point light shadows, no cascades)
- Instanced objects are never culled (Ch62)
- No occlusion culling: objects behind other objects are drawn
- No draw call batching
- No LOD (Level of Detail)
- The GPU times (Ch50) do not include the user interface, and they grow when the GPU waits for the CPU (Ch62)

---

## Debugging Tips

### OpenGL Errors
Debug output is enabled by default. Check the console for lines with the source, the type and the id of the message:
```
[GL API 33356] (1282): GL_INVALID_OPERATION error generated. ...
```

### Shader Errors
Compilation failures print to console:
```
VERTEX Shader Error:
...
```

### Shadow Artifacts
- **Peter Panning** — bias too high; reduce the bias in `CalculateShadow()` or the polygon offset in `ShadowPass`
- **Shadow Acne** — bias too low; increase one of them slightly
- **Hard cutoff** — object outside the light frustum. Select the sun to see its box (Ch61); increase `orthoSize` in `ShadowPass::ComputeLightSpaceMatrix()`

### HDR / Post-Processing
- **Overexposed scene** — reduce `Exposure` in the component PostProcessing (Ch58b)
- **No bloom** — threshold too high; lower `BloomThreshold` in the component PostProcessing (Ch58b)
- **Washed-out colors** — LUT contribution or saturation off; clear `ColorGrading` in the component PostProcessing (Ch58b)

### Common Issues

| Symptom | Likely Cause |
|---------|--------------|
| Black screen | Shader not bound, or MVP wrong |
| Black texture | Texture not loaded, wrong path |
| Upside-down texture | Missing `stbi_set_flip_vertically_on_load(1)`, or the flag not reset to 0 after the load (glTF images) |
| Nothing renders | Forgot `Draw()`, or indices wrong |
| Crash on exit | Double-delete (check Rule of 5) |
| IBL too bright | `IBLIntensity` of the Environment too high (default 0.3) |
| Black background, dark metal | No active entity has an Environment (Ch58b) |
| A change of the Environment does nothing | Another one is active and newer, the log names it (Ch58b) |
| The sun is dark or has an unexpected color | The entity with the Environment has an Atmosphere. It takes from the sun what the air scatters (Ch58c) |
| Changing the direction of the sun has no effect | `UseTime` of the Atmosphere is on, so the hour decides (Ch58d) |
| An object is a pink cube | Its mesh is missing. The ID is in red in the **Settings** window (Ch59) |
| **Save Scene** does nothing | The file of a prefab is missing (Ch60), or a new part is not applied yet (Ch60b). The log names the prefab |
| A change of an entity is gone after loading, or after a change of the file | It is a part of a prefab copy. Press **Apply to Prefab** (Ch60b), or unpack the copy (Ch60) |
| `SetParent()` returns false for a part | It cannot leave its copy. Unpack first (Ch60) |
| A handle is invalid after loading a scene | Keep the ID from `Scene::GetID()`, and use `Scene::Find()` (Ch59) |
| No shadows | `ShadowPass` not initialized, light direction is zero, or no enabled entity with a DirectionalLight |
| A light does nothing | Its entity has no `Transform` (Ch52) |
| A debug line is visible for one moment only | It exists for one frame. Draw it in every `OnUpdate()` (Ch61), or in a fixed step (Ch63b) |
| An object moves in little jumps, mostly in slow motion | It moves in fixed steps and has no `SmoothMotion`, or `OnUpdate()` moves it too (Ch63b) |
| A key press is missing or counts twice | A fixed step reads `IsKeyPressed()`. Read it in `OnUpdate()` (Ch63b), or use an action (Ch64) |
| An action does nothing | Wrong name or type, see the log, or `assets/input.json` is missing (Ch64) |
| Mouse movement does nothing in an action | The cursor is not captured (Ch64) |
| The window is black | The scene has no active camera with a `CameraLens`, or `defaultlit.shader` has an error, see the log (Ch65b) |
| Everything is drawn twice | The application calls `Render()`, and the engine does it too (Ch65b) |
| Entities from `OnCreate()` are gone | The engine loads the first scene after it. Use `OnSceneLoaded()` (Ch65) |
| A system does nothing | The game is stopped, the system is switched off, or its name exists twice, see the log (Ch65) |
| An object is one frame behind | A system in `LateUpdate` moves it (Ch65), or `OnLateUpdate()` (Ch66) |
| A function of a behaviour is never called | The class is not registered, the behaviour or its entity is off, the game is stopped, or a private function has the wrong parameters. Write `override` (Ch66) |
| Values of a behaviour are lost after a change of the prefab file | They are not registered fields at the root. `OnStart()` makes the rest from them (Ch66) |
| A message does not arrive | No `Receives()` at the class, the receiver is off or on a child, the game is stopped, or the name is not registered, see the log (Ch66b) |
| `32 messages inside of each other` | Two behaviours answer each other (Ch66b) |
| A coroutine does nothing | Nobody has given its `Task` to `Run()`, or waits for it with `co_await` (Ch66c) |
| A crash after a `co_await` | A pointer to a component, a parameter by reference, or a lambda with captures as a coroutine (Ch66c) |
| The program stops in a coroutine | A loop without `co_await` in it (Ch66c) |
| The linker finds no `main` | The program does not include `VizEngine/EntryPoint.h` (Ch66d) |
| A game does not load | The log says why: a missing function, no `VP_GAME()`, or another build (Ch66d) |
| A crash when a game ends | Something from its library is still in use outside of the scene (Ch66d) |
| A new build of the game has no effect | The scene file has a value for this field, or only a `.cpp` file of the engine has changed (Ch66e) |
| `There is no complete game` | The stamp file is missing: the build is running, has failed, or the library was copied without it (Ch66e) |
| The editor finds no function of ImGui | The engine is compiled without `IMGUI_USER_CONFIG` (Ch67b) |
| `The engine has changed` | A header of the engine is different. Start the program again (Ch66e) |
| Something moves although the game is paused | It uses `Engine::GetDeltaTime()` or a clock of its own instead of the parameter of `OnUpdate()` (Ch63) |
| All objects are gone, instanced cubes appear | Nobody calls `Scene::UpdateWorldTransforms()` (Ch53). Since Ch65, the engine does it, but only for its own scene |
| Crash only in the release build | A mistake that an assertion reports in the debug build (Ch54) |
| `must begin with resources/ or assets/` | The path has no owner (Ch55) |
| No shader is found after the repository was moved | The paths file still has the old folder: delete `build` and run CMake again (Ch55) |
| A new `config.Width` has no effect | The settings file has a value already: press Reset (Ch55b) |
| A pink surface | The file of a texture or material is missing, the log names it (Ch56, Ch56b) |
| Textures are pale and too bright | Loaded without `TextureUse::Color` (Ch56b) |
| A change in a shader does nothing, a red line in the panel | The new version has an error, so the old one stays: read the log (Ch57) |

---

## Building & Running

```bash
# Clone with submodules
git clone --recursive https://github.com/altpsyche/vis-psyche.git
cd vis-psyche

# Windows
cmake -B build -G "Visual Studio 17 2022"
cmake --build build --config Debug
build\bin\Debug\Sandbox.exe

# Linux
cmake -B build -DCMAKE_BUILD_TYPE=Debug
cmake --build build
./build/bin/Sandbox
```

You can start the program from any folder. Its log is in `%APPDATA%\VizPsyche\Sandbox` on Windows and in `~/.local/share/VizPsyche/Sandbox` on Linux (Ch55).

For a release build and the tests (Ch54):

```bash
# Windows
cmake --build build --config Release
ctest --test-dir build -C Debug --output-on-failure

# Linux
cmake -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release
ctest --test-dir build --output-on-failure
```

---

## Chapter Cross-Reference

| Topic | Chapter |
|-------|---------|
| CMake, build system | [01 Environment Setup](01_EnvironmentSetup.md) |
| GLFW, GLAD, GLM, spdlog | [03 Project Structure](03_ProjectStructure.md) |
| DLL exports, `__declspec` | [04 DLL Architecture](04_DLLArchitecture.md) |
| Log class, VP_* macros | [05 Logging System](05_LoggingSystem.md) |
| GLFWManager, context | [06 Window & Context](06_WindowAndContext.md) |
| Buffers, shaders, pipeline, GPU architecture | [07 OpenGL Fundamentals](07_OpenGLFundamentals.md) |
| RAII, Rule of 5, move semantics | [08 RAII & Resource Management](08_RAIIAndResourceManagement.md) |
| VertexBuffer, IndexBuffer, VertexArray, Layout | [09 Buffer Classes](09_BufferClasses.md) |
| Shader class, uniform caching, Renderer | [10 Shader & Renderer](10_ShaderAndRenderer.md) |
| Texture class, stb_image, mipmaps | [11 Textures](11_Textures.md) |
| Renderer class, simplified API | [12 Renderer](12_Renderer.md) |
| Transform, Vertex, Mesh, factory methods | [13 Transform & Mesh](13_TransformAndMesh.md) |
| Camera, view/projection matrices | [14 Camera System](14_CameraSystem.md) |
| Scene, SceneObject, shared resources | [15 Scene Management](15_SceneManagement.md) |
| UIManager, ImGui widgets | [16 Dear ImGui](16_DearImGui.md) |
| DirectionalLight, Blinn-Phong, normals | [17 Lighting](17_Lighting.md) |
| glTF format, tinygltf integration | [18 glTF Format](18_glTFFormat.md) |
| Model, glTF geometry loading | [19 Model Loader (Geometry)](19_ModelLoaderGeometry.md) |
| Material textures, PBR properties from glTF | [20 Model Loader (Materials)](20_ModelLoaderMaterials.md) |
| Input class, keyboard, mouse, edge detection | [21 Input System](21_InputSystem.md) |
| WASD movement, mouse look, zoom | [22 Camera Controller](22_CameraController.md) |
| Engine class, game loop, lifecycle methods | [23 Engine and Game Loop](23_EngineAndGameLoop.md) |
| SandboxApp refactoring, CreateApplication | [24 Sandbox Migration](24_SandboxMigration.md) |
| Event dispatcher, window/input events | [25 Event System](25_EventSystem.md) |
| Engine lifecycle, OnEvent routing | [26 Advanced Lifecycle](26_AdvancedLifecycle.md) |
| Framebuffer, render-to-texture, offscreen rendering | [27 Framebuffers](27_Framebuffers.md) |
| Texture wrapping, filtering, mipmaps, anisotropy | [28 Advanced Texture Configuration](28_TextureParameters.md) |
| Shadow maps, depth FBO, PCF | [29 Shadow Mapping](29_ShadowMapping.md) |
| Cubemaps, HDR loading, equirectangular conversion | [30 Cubemaps and HDR](30_CubemapsAndHDR.md) |
| Skybox rendering, HDR environment | [31 Skybox Rendering](31_SkyboxRendering.md) |
| Depth test, stencil test, face culling | [32 Depth & Stencil Testing](32_DepthStencilTesting.md) |
| Blending, transparency, depth sorting | [33 Blending & Transparency](33_BlendingTransparency.md) |
| Normal maps, TBN matrix, Tangent/Bitangent in Vertex | [34 Normal Mapping](34_NormalMapping.md) |
| Hardware instancing, DrawInstanced, InstanceCount, instanced shadows, depth clamping | [35 Instancing](35_Instancing.md) |
| Microfacet theory, Cook-Torrance BRDF | [36 PBR Theory](36_PBRTheory.md) |
| PBR shader, GGX, Smith, u_NormalMatrix | [37 PBR Implementation](37_PBRImplementation.md) |
| IBL, irradiance map, pre-filtered env, BRDF LUT | [38 Image-Based Lighting](38_ImageBasedLighting.md) |
| HDR framebuffer, tone mapping, FullscreenQuad | [39 HDR Pipeline](39_HDRPipeline.md) |
| Bloom, threshold, Gaussian blur | [40 Bloom](40_Bloom.md) |
| Color grading, 3D LUT, Texture3D | [41 Color Grading](41_ColorGrading.md) |
| RenderMaterial, PBRMaterial, MaterialFactory | [42 Material System](42_MaterialSystem.md) |
| Metallic-roughness, occlusion and emissive maps | [42b glTF Material Maps](42b_glTFMaterialMaps.md) |
| Alpha mask and blend, discard, back-face culling, double-sided surfaces | [42c Alpha and Double-Sided Surfaces](42c_AlphaAndDoubleSided.md) |
| SceneRenderer, RenderPath, ShadowPass, PostProcessPipeline | [43 Scene Renderer Architecture](43_SceneRendererArchitecture.md) |
| ShaderStorageBuffer, LightManager | [44 Light Management & SSBOs](44_LightManagementSSBOs.md) |
| DepthNormalPrepass, early-Z, `invariant gl_Position` | [45 Depth & Normal Prepass](45_DepthNormalPrepass.md) |
| Compute shaders, memory barriers, light range, ForwardPlusRenderPath | [46 Forward+ Rendering](46_ForwardPlusRendering.md) |
| G-buffer, MRT, position from depth, shader `#include`, DeferredRenderPath | [47 Deferred Rendering](47_DeferredRendering.md) |
| Ambient occlusion, hemisphere sampling, bilateral blur, SSAOEffect | [48 SSAO](48_SSAO.md) |
| Reflections, ray marching in screen space, reprojection, SSREffect | [49 Screen-Space Reflections](49_ScreenSpaceReflections.md) |
| GPUTimer, timestamp queries, scissor test, comparison of render paths, UI sections | [50 Render Path Comparison](50_RenderPathComparison.md) |
| EnTT, entities, components, views, handles | [51 ECS with EnTT](51_ECSWithEnTT.md) |
| MeshRenderer, Instances, CameraLens, Disabled, lights and camera as entities | [52 Core Components](52_CoreComponents.md) |
| Parent and child, world transforms, order of systems, glTF nodes | [53 Systems Architecture](53_SystemsArchitecture.md) |
| Build types, assertions and errors, log file, debug context, names in RenderDoc, tests | [54 Debug and Release Builds](54_DebugAndReleaseBuilds.md) |
| Paths, project file, folder of the user, projects outside of the repository | [55 Projects and Paths](55_ProjectsAndPaths.md) |
| Settings file, checking values, quality levels, window size | [55b Settings and Quality Levels](55b_SettingsAndQualityLevels.md) |
| Asset IDs, shared meshes and textures, counting users, missing files | [56 Asset Manager](56_AssetManager.md) |
| Shared materials, material files, color and data textures, orientation of images | [56b Shared Materials](56b_SharedMaterials.md) |
| Reloading changed files, watching files, uniforms that survive, lines in shader errors | [57 Hot Reload](57_HotReload.md) |
| Describing components, generated inspector, copies, components as JSON | [58 Component Registry](58_ComponentRegistry.md) |
| Sky as an asset, look of a scene as components, fields for colors and choices | [58b Environment](58b_Environment.md) |
| Scattering, computed sky, lookup tables, fast maps for IBL, dithering | [58c Sky and Atmosphere](58c_SkyAndAtmosphere.md) |
| Time of day, path of the sun, spreading work over frames, stars, moonlight | [58d Day and Night](58d_DayAndNight.md) |
| UUIDs, references between entities, saving and loading a scene, missing meshes | [59 Scene Files](59_SceneFiles.md) |
| Prefabs, links with own values, computed IDs, unpacking | [60 Prefabs](60_Prefabs.md) |
| Updating entities in place, Apply and Revert, prefabs inside prefabs | [60b Editing Prefabs](60b_EditingPrefabs.md) |
| Debug lines and shapes, view frustum, wide lines, depth comparison in a shader | [61 Debug Drawing](61_DebugDrawing.md) |
| Bounds, frustum planes, culling lists, CPUTimer, who is slower: CPU or GPU | [62 Bounds and Frustum Culling](62_BoundsAndFrustumCulling.md) |
| Game time, limit for long frames, pause, single steps, time scale | [63 Time](63_Time.md) |
| Fixed time step, smooth motion between two steps, quaternions with slerp, debug lines from a step | [63b Fixed Time Step](63b_FixedTimeStep.md) |
| Input actions, captured cursor, input and UI, presses in fixed steps, gamepad, dead zone, distance and speed | [64 Input Actions](64_InputActions.md) |
| Systems and phases, stop and pause, switching scenes, start scene, functions for removed components | [65 Scene Runtime](65_SceneRuntime.md) |
| Who calls the renderer, a program without drawing code, window without a camera | [65b The Engine Draws](65b_TheEngineDraws.md) |
| Behaviours or systems, order of calls, safe removal, functions that a class overrides, state that survives | [66 Behaviours](66_Behaviours.md) |
| Messages, sender and receiver, circles, functions as template arguments, names in files | [66b Messages](66b_Messages.md) |
| Timers, coroutines, promise and handle, functions that wait for each other, cleaning up with a destructor | [66c Timers and Coroutines](66c_TimersAndCoroutines.md) |
| Shared libraries while the program runs, exported functions, a player for any game, unloading without a trace | [66d The Game as a Library](66d_TheGameAsALibrary.md) |
| New code in a running program, when a build is complete, copies of a library, hash of the headers, going back to the old version | [66e Reloading the Game](66e_ReloadingTheGame.md) |
| Rules of a game in one place, cells, a hit, starting again from the file, levels without code, light for a room, what the engine lacks | [66f A Tiny Complete Game](66f_ATinyCompleteGame.md) |
| Squash and stretch, two waves, looks that do not touch the rules, shadows of things outside the picture, a camera that follows | [66g Bringing It to Life](66g_BringingItToLife.md) |
| Views, what is shared, per scene, per view or history, a picture in a texture, two cameras in one frame, removing a texture that the UI still shows | [67 Views](67_Views.md) |
| An editor outside of the engine, one ImGui for two programs, docking and a first layout, menus and shortcuts from one table, a camera that is not in the scene, a sink for the log | [67b The Editor Program](67b_TheEditorProgram.md) |
| Options described once, a file that keeps what it does not know, movement that does not depend on the frame rate, keys that can be changed, waiting instead of drawing | [67c Preferences](67c_Preferences.md) |
| Colors by what they mean, shades by mixing, contrast as a number, a style made new in each frame, display scale, names that work on each system, layouts | [67d Themes and Layouts](67d_ThemesAndLayouts.md) |
| Comparing instead of recording changes, a scene as text in memory, an application that may refuse to quit, one function in front of everything that throws a scene away | [67e Scene Documents](67e_SceneDocuments.md) |
| Automatic saving that asks, a file whose existence says that the program crashed, going on after a new build, two versions of one file | [67f Never Losing Work](67f_NeverLosingWork.md) |
| Install rules, imported targets, a folder that can be moved, a small public API, which compilers fit together, Debug games in a Release engine | [68 Installed Engine](68_InstalledEngine.md) |
| A tree as a flat list, selecting by ID, several selected lines, order of siblings, dragging with a reason when it is refused, icons from a font | [69 Scene Hierarchy](69_SceneHierarchy.md) |
| Entities as text, new IDs and references that follow, clipboard, numbered names, references that deleting would break | [69b Editing Entities](69b_EditingEntities.md) |
| Own values and deletion of the parts of a copy, an untouched copy to compare with, marks, revert one part | [69c Changes in Copies](69c_ChangesInCopies.md) |
| Copies and references whose prefab is missing, repair when the file comes back, another file, new parts of a prefab | [69d Missing Prefabs](69d_MissingPrefabs.md) |
| Values of several entities, start and end of a change, calculations in number fields, one component as text | [70 Inspector and Properties](70_InspectorAndProperties.md) |
| One change of a prefab copy: back to the file, or into it. Deleted parts, which file, who follows | [70b Values of Copies](70b_ValuesOfCopies.md) |
| Values of a material: where they are saved, who shares them, what has changed. A texture view without sRGB | [70c Values of Materials](70c_ValuesOfMaterials.md) |
| Lists as fields: files, references, copies, several entities. Prefabs and scenes as values | [70d Lists and Prefab References](70d_ListsAndPrefabReferences.md) |
| Undo and redo, differences between texts, names of steps, files that go back | [70e Undo System](70e_UndoSystem.md) |
| A picture of entity numbers, reading pixels back, outlines, focus and orbit | [71 Selecting in the Viewport](71_SelectingInTheViewport.md) |
| Lines of one view, components that draw themselves, distance fields, icons, an endless grid | [71b Viewport Helpers](71b_ViewportHelpers.md) |
| Entities that one view leaves out, clicks that go through, showing only the selection, counting draw calls and triangles | [71c Hiding and Locking](71c_HidingAndLocking.md) |
| Handles in the viewport, the mouse as a ray, closest point on a line, angles of a rotation without jumps, a toolbar from commands | [71d Gizmos](71d_Gizmos.md) |
| Rays against triangles in main memory, boxes first, objects on surfaces, falling, copies during a drag, typed numbers | [71e Placing](71e_Placing.md) |
| Playing in the editor, going back to the text of the scene, holding the clock, exceptions of the game, loading a library again, changes that are kept | [71f Play Mode](71f_PlayMode.md) |
| Playing in a panel of the editor, one owner for keys and mouse, a wish and a decision for the cursor, shapes and sizes of screens, windows of the game with IDs of their own, a panel that fills the window, preview of a camera | [71g Game View](71g_GameView.md) |
| The files of a project, a thread that reads a folder, dragging IDs, an object that is in the scene but in no file, selecting many items in ImGui, lists of which only a part is drawn | [72 Asset Browser](72_AssetBrowser.md) |
| Several scenes in one frame, a scene for pictures of single objects, a camera that is as close as possible, reading pixels back, work in quiet moments | [72b Previews](72b_Previews.md) |
| Images without a graphics card, small pictures of images and skies, files behind an asset, a folder of pictures whose names contain a hash, several threads, a size limit for the folder | [72c Thumbnails](72c_Thumbnails.md) |
| Other names for files, who uses a file, a plan before a change, an open scene and a history that follow, the trash of the system, unused and missing files | [72d Changing Files](72d_ChangingFiles.md) |
| Files that are dropped on the window, what belongs to a file, a list before a copy, files with the same name, a copy that can be stopped | [72e Importing Files](72e_ImportingFiles.md) |
| Reading a folder in a thread, the folders of the user, a list for thousands of files, where a file came from, importing again | [72f File Dialog](72f_FileDialog.md) |
| Files in the inspector, a scene that nobody sees, what was clicked last, a preview that stays, a material that becomes a file | [72g Materials](72g_Materials.md) |
| New files with a name that is typed afterwards, textures that belong together, prefabs from a drag | [72h New Assets](72h_NewAssets.md) |
| One program for each project, a list of projects, templates with placeholders, starting another program, a program without a project | [72i Creating and Opening Projects](72i_Projects.md) |
| A program that works for us, a pipe that must be read, all processes that it has started, messages of compilers, a package in the build folder, a game that comes later | [72j Building the Code](72j_BuildingTheCode.md) |
| Defaults of the engine, the project and the player, a file with only the differences, fullscreen, icons, undo with whole texts | [73 Project Settings](73_ProjectSettings.md) |
| A file that is read word for word, choosing a key by pressing it, dead zones, names of keys on other keyboards, names in the code | [73b Editing Actions](73b_EditingActions.md) |
| A folder without absolute paths, the files behind a first scene, symbols and consoles, icons in a program, `$ORIGIN`, versions of the C library, replacing a folder safely | [73c Export](73c_Export.md) |
| A file format, the order of bytes, a check for accidents, numbers that nobody should trust, one place that opens files, names that lead out of a folder | [73d Pack Files](73d_PackFiles.md) |
| What a version says, older and newer projects, changing a file of the user, asking a program instead of guessing, files that must come along on Windows, a report without names | [73e Versions and Tools](73e_VersionsAndTools.md) |
| Containers, an old system for the build, the compiler of Windows in Wine, clean systems for the test, what may be in a release, walking on a flat street | [73f Release 0.1](73f_Release.md) |
| A puzzle on paper, licenses of models and credits, looking at something without a ray, rules as one coroutine, a world that changes | [73g Dune Permit Begins](73g_DunePermitBegins.md) |

---

## Exercises for Practice

### Foundations (Ch1-15)
1. Add a second object — create another Mesh and Transform, draw both
2. Implement `Mesh::CreateCylinder()` with configurable segments
3. Implement a simple scene serializer — save/load the positions of the objects to JSON

### Rendering (Ch17-35)
4. Add a point light — upload position and attenuation to the defaultlit shader
5. Support multiple point lights — use a uniform array, loop in the shader
6. Load a glTF model and render all its meshes with their materials
7. Add a normal map to a loaded model using the existing TBN pipeline
8. Render 1000 trees with hardware instancing and measure the frame time difference

### PBR & Post-Processing (Ch36-41)
9. Add a roughness slider in ImGui and see the GGX highlight change in real time
10. Toggle IBL off and compare the scene — note what diffuse and specular lose without it
11. Tune Bloom threshold until only the brightest specular highlights glow
12. Create a sepia color grade: write a function like `CreateTealOrangeLUT()` and apply the result at 50% contribution

### Material System (Ch42-43)
13. Create a `MaterialFactory::CreateRustedIron()` preset with an albedo, normal, and metallic-roughness texture
14. The render paths do not use a `RenderMaterial` of an object. Write a component that holds a `std::shared_ptr<RenderMaterial>`, and change `ForwardRenderPath` so that an entity with this component is drawn with that material. The material has its own shader, so it also needs the view, projection and lighting uniforms. Then give two objects the same `PBRMaterial`, change it, and watch both update
15. Move the small lights of the Sandbox every frame and compare Forward with Forward+ while you raise their number

### Entity-Component System (Ch51-53)
16. Add a component `Pulse` to the Sandbox that changes the scale of an object over time, with a system and a checkbox. Like `Hover`, it must leave the object as it was when you remove it
17. Add a component `Flicker` that changes the brightness of a `PointLight` over time. Give it to the lamp. What do you have to store so that the light is the same as before when you remove it?
18. Build a small solar system: a sphere that lights its surroundings, a planet that circles it, and a moon that circles the planet. You only need `Spin`, pivots and `SetParent()`. Then give planet and moon different speeds, and explain why the moon also needs a pivot of its own
