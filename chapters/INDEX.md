# VizPsyche Engine Book

A step-by-step guide to building a 3D game engine from scratch using C++ and OpenGL.

---

## Table of Contents

### Part I: Getting Started
- [Chapter 0: Introduction](00_Introduction.md)
- [Chapter 1: Environment Setup](01_EnvironmentSetup.md)
- [Chapter 2: Hello Triangle](02_HelloTriangle.md)
- [Chapter 3: Project Structure](03_ProjectStructure.md)
- [Chapter 4: DLL Architecture](04_DLLArchitecture.md)
- [Chapter 5: Logging System](05_LoggingSystem.md)

### Part II: OpenGL Foundations
- [Chapter 6: Window & Context](06_WindowAndContext.md)
- [Chapter 7: OpenGL Fundamentals](07_OpenGLFundamentals.md)
- [Chapter 8: RAII & Resource Management](08_RAIIAndResourceManagement.md)

### Part III: GPU Abstractions
- [Chapter 9: Buffer Classes](09_BufferClasses.md)
- [Chapter 10: Shader System](10_ShaderAndRenderer.md)
- [Chapter 11: Texture System](11_Textures.md)
- [Chapter 12: Renderer Class](12_Renderer.md)

### Part IV: Engine Architecture
- [Chapter 13: Transform & Mesh](13_TransformAndMesh.md)
- [Chapter 14: Camera System](14_CameraSystem.md)
- [Chapter 15: Scene Management](15_SceneManagement.md)
- [Chapter 16: Dear ImGui](16_DearImGui.md)

### Part V: Lighting
- [Chapter 17: Blinn-Phong Lighting](17_Lighting.md)

### Part VI: Asset Loading
- [Chapter 18: glTF Format](18_glTFFormat.md)
- [Chapter 19: Model Loader (Geometry)](19_ModelLoaderGeometry.md)
- [Chapter 20: Model Loader (Materials)](20_ModelLoaderMaterials.md)

### Part VII: Input & Controls
- [Chapter 21: Input System](21_InputSystem.md)
- [Chapter 22: Camera Controller](22_CameraController.md)

### Part VIII: Application Lifecycle
- [Chapter 23: Engine and Game Loop](23_EngineAndGameLoop.md)
- [Chapter 24: Sandbox Migration](24_SandboxMigration.md)
- [Chapter 25: Event System](25_EventSystem.md)
- [Chapter 26: Advanced Lifecycle](26_AdvancedLifecycle.md)

### Part IX: Advanced Techniques
- [Chapter 27: Framebuffers](27_Framebuffers.md)
- [Chapter 28: Advanced Texture Configuration](28_TextureParameters.md)
- [Chapter 29: Shadow Mapping](29_ShadowMapping.md)
- [Chapter 30: Cubemaps and HDR](30_CubemapsAndHDR.md)
- [Chapter 31: Skybox Rendering](31_SkyboxRendering.md)

### Part X: OpenGL Essentials
- [Chapter 32: Depth & Stencil Testing](32_DepthStencilTesting.md)
- [Chapter 33: Blending & Transparency](33_BlendingTransparency.md)
- [Chapter 34: Normal Mapping](34_NormalMapping.md)
- [Chapter 35: Instancing](35_Instancing.md)

### Part XI: Physically Based Rendering
- [Chapter 36: PBR Theory](36_PBRTheory.md)
- [Chapter 37: PBR Implementation](37_PBRImplementation.md)
- [Chapter 38: Image-Based Lighting](38_ImageBasedLighting.md)
- [Chapter 39: HDR Pipeline](39_HDRPipeline.md)
- [Chapter 40: Bloom](40_Bloom.md)
- [Chapter 41: Color Grading](41_ColorGrading.md)
- [Chapter 42: Material System](42_MaterialSystem.md)
- [Chapter 42b: glTF Material Maps](42b_glTFMaterialMaps.md)
- [Chapter 42c: Alpha and Double-Sided Surfaces](42c_AlphaAndDoubleSided.md)

### Part XII: Multi-Path Rendering & Screen-Space Effects
- [Chapter 43: Scene Renderer Architecture](43_SceneRendererArchitecture.md)
- [Chapter 44: Light Management & SSBOs](44_LightManagementSSBOs.md)
- [Chapter 45: Depth & Normal Prepass](45_DepthNormalPrepass.md)
- [Chapter 46: Forward+ Rendering](46_ForwardPlusRendering.md)
- [Chapter 47: Deferred Rendering](47_DeferredRendering.md)
- [Chapter 48: SSAO](48_SSAO.md)
- [Chapter 49: Screen-Space Reflections](49_ScreenSpaceReflections.md)
- [Chapter 50: Render Path Comparison](50_RenderPathComparison.md)

### Part XIII: Entity-Component System
- [Chapter 51: ECS with EnTT](51_ECSWithEnTT.md)
- [Chapter 52: Core Components](52_CoreComponents.md)
- [Chapter 53: Systems Architecture](53_SystemsArchitecture.md)

### Part XIV: Engine Infrastructure

#### Programs and assets
- [Chapter 54: Debug and Release Builds](54_DebugAndReleaseBuilds.md)
- [Chapter 55: Projects and Paths](55_ProjectsAndPaths.md)
- [Chapter 55b: Settings and Quality Levels](55b_SettingsAndQualityLevels.md)
- [Chapter 56: Asset Manager](56_AssetManager.md)
- [Chapter 56b: Shared Materials](56b_SharedMaterials.md)
- [Chapter 57: Hot Reload](57_HotReload.md)

#### Scenes as files
- [Chapter 58: Component Registry](58_ComponentRegistry.md)
- [Chapter 58b: Environment](58b_Environment.md)
- [Chapter 58c: Sky and Atmosphere](58c_SkyAndAtmosphere.md)
- [Chapter 58d: Day and Night](58d_DayAndNight.md)
- [Chapter 59: Scene Files](59_SceneFiles.md)
- [Chapter 60: Prefabs](60_Prefabs.md)
- [Chapter 60b: Editing Prefabs](60b_EditingPrefabs.md)

#### Running a game
- [Chapter 61: Debug Drawing](61_DebugDrawing.md)
- [Chapter 62: Bounds and Frustum Culling](62_BoundsAndFrustumCulling.md)
- [Chapter 63: Time](63_Time.md)
- [Chapter 63b: Fixed Time Step](63b_FixedTimeStep.md)
- [Chapter 64: Input Actions](64_InputActions.md)
- [Chapter 65: Scene Runtime](65_SceneRuntime.md)
- [Chapter 65b: The Engine Draws](65b_TheEngineDraws.md)
- [Chapter 66: Behaviours](66_Behaviours.md)
- [Chapter 66b: Messages](66b_Messages.md)
- [Chapter 66c: Timers and Coroutines](66c_TimersAndCoroutines.md)
- [Chapter 66d: The Game as a Library](66d_TheGameAsALibrary.md)
- [Chapter 66e: Reloading the Game](66e_ReloadingTheGame.md)
- [Chapter 66f: A Tiny Complete Game](66f_ATinyCompleteGame.md)
- [Chapter 66g: Bringing It to Life](66g_BringingItToLife.md)

### Part XV: Editor
- [Chapter 67: Views](67_Views.md)
- [Chapter 67b: The Editor Program](67b_TheEditorProgram.md)
- [Chapter 67c: Preferences](67c_Preferences.md)
- [Chapter 67d: Themes and Layouts](67d_ThemesAndLayouts.md)
- [Chapter 67e: Scene Documents](67e_SceneDocuments.md)
- [Chapter 67f: Never Losing Work](67f_NeverLosingWork.md)
- [Chapter 68: Installed Engine](68_InstalledEngine.md)
- [Chapter 69: Scene Hierarchy](69_SceneHierarchy.md)
- [Chapter 69b: Editing Entities](69b_EditingEntities.md)
- [Chapter 69c: Changes in Copies](69c_ChangesInCopies.md)
- [Chapter 69d: Missing Prefabs](69d_MissingPrefabs.md)
- [Chapter 70: Inspector and Properties](70_InspectorAndProperties.md)
- [Chapter 70b: Values of Copies](70b_ValuesOfCopies.md)
- [Chapter 70c: Values of Materials](70c_ValuesOfMaterials.md)
- [Chapter 70d: Lists and Prefab References](70d_ListsAndPrefabReferences.md)
- [Chapter 70e: Undo System](70e_UndoSystem.md)
- [Chapter 71: Selecting in the Viewport](71_SelectingInTheViewport.md)
- [Chapter 71b: Viewport Helpers](71b_ViewportHelpers.md)
- [Chapter 71c: Hiding and Locking](71c_HidingAndLocking.md)
- [Chapter 71d: Gizmos](71d_Gizmos.md)
- [Chapter 71e: Placing](71e_Placing.md)
- [Chapter 71f: Play Mode](71f_PlayMode.md)
- [Chapter 71g: Game View](71g_GameView.md)
- [Chapter 72: Asset Browser](72_AssetBrowser.md)
- [Chapter 72b: Previews](72b_Previews.md)
- [Chapter 72c: Thumbnails](72c_Thumbnails.md)
- [Chapter 72d: Changing Files](72d_ChangingFiles.md)
- [Chapter 72e: Importing Files](72e_ImportingFiles.md)
- [Chapter 72f: File Dialog](72f_FileDialog.md)
- [Chapter 72g: Materials](72g_Materials.md)
- [Chapter 72h: New Assets](72h_NewAssets.md)
- [Chapter 72i: Creating and Opening Projects](72i_Projects.md)
- [Chapter 72j: Building the Code](72j_BuildingTheCode.md)
- [Chapter 73: Project Settings](73_ProjectSettings.md)
- [Chapter 73b: Editing Actions](73b_EditingActions.md)
- [Chapter 73c: Export](73c_Export.md)
- [Chapter 73d: Pack Files](73d_PackFiles.md)
- [Chapter 73e: Versions and Tools](73e_VersionsAndTools.md)
- [Chapter 73f: Release 0.1](73f_Release.md)
- [Chapter 73g: Dune Permit Begins](73g_DunePermitBegins.md)

### Appendices
- [Appendix A: Code Reference](A_Reference.md)

---

## Dependencies Added By Chapter

| Chapter | Library | Method |
|---------|---------|--------|
| 2 | GLAD | Downloaded |
| 3 | GLFW, GLM, spdlog | Git submodules |
| 11 | stb_image | Downloaded |
| 16 | Dear ImGui (v1.92.8) | Git submodule |
| 18 | tinygltf (v2.9.7) | Git submodule |
| 51 | EnTT (v4.0.0) | Git submodule |
| 54 | doctest (v2.5.3) | Git submodule |

---

## Build Instructions

```bash
# Clone with submodules
git clone --recursive https://github.com/altpsyche/vis-psyche.git
cd vis-psyche

# Windows
cmake -B build -G "Visual Studio 17 2022"
cmake --build build --config Debug
cd build\bin\Debug
.\Sandbox.exe

# Linux
cmake -B build -DCMAKE_BUILD_TYPE=Debug
cmake --build build
cd build/bin
./Sandbox
```

Up to Chapter 54, run the program from its own folder, because it looks for `resources` and `assets` in the current folder. From Chapter 55 on, it finds them from anywhere.

---

## Requirements

- Windows 10/11 with Visual Studio 2022 (17.14 or newer), or Linux with GCC 11+ or Clang 14+
- CMake 3.21+
- GPU with OpenGL 4.6 support
