\newpage

# Chapter 28: Advanced Texture Configuration

Extend our Texture class with sampling configuration for advanced rendering techniques.

---

## Introduction

In Chapter 11, we loaded textures from files and used default sampling parameters. For basic texturing, those defaults work well. However, advanced techniques like **shadow mapping**, **post-processing**, and **cubemaps** require precise control over how textures are sampled.

This chapter extends our `Texture` class with configuration methods and explains when to use each setting.

### Why This Matters

Without proper texture configuration:
- **Shadow maps** produce artifacts at scene edges
- **Post-processing** bleeds colors at screen edges
- **Tiled textures** show visible seams
- **Pixel art** appears blurry instead of crisp

| Technique | Required Configuration |
|-----------|------------------------|
| **Shadow Mapping** | `GL_CLAMP_TO_BORDER` + white border color |
| **Post-Processing** | `GL_CLAMP_TO_EDGE` to prevent bleeding |
| **Tiled Textures** | `GL_REPEAT` for seamless tiling |
| **Pixel Art** | `GL_NEAREST` for crisp pixels |

---

## Texture Sampling Theory

When a shader samples a texture using `texture(sampler, texCoord)`, OpenGL must answer two questions:

1. **Filtering**: If the texture is scaled, how do we compute the color?
2. **Wrapping**: If coordinates are outside [0, 1], what do we sample?

### Filtering Modes

Filtering determines how texture colors are computed when the texture is scaled (magnified or minified).

#### Magnification Filter

When a texture is **stretched larger** than its native resolution (camera close to surface):

| Filter | Result | Use Case |
|--------|--------|----------|
| `GL_NEAREST` | Pixelated, blocky | Pixel art, retro style |
| `GL_LINEAR` | Smooth, blurred | Most 3D rendering |

```
Original Texture    GL_NEAREST       GL_LINEAR
   ┌─┬─┐            ┌──┬──┐          ┌─────┐
   │A│B│   →        │AA│BB│          │ A→B │
   ├─┼─┤   →        ├──┼──┤          │  ↓  │
   │C│D│            │CC│DD│          │ C→D │
   └─┴─┘            └──┴──┘          └─────┘
```

`GL_NEAREST` samples the single closest texel—fast but blocky. `GL_LINEAR` interpolates the four surrounding texels—smoother but slightly blurrier.

| `GL_NEAREST` | `GL_LINEAR` |
|---|---|
| ![Copper pattern of the pyramid from very close: the edges are made of small squares](../images/28-nearest.png) | ![The same part of the pattern with smooth, slightly soft edges](../images/28-linear.png) |

This is the pattern on the pyramid, seen from very close. Look at the edges of the curls. On the left, each texel is a small square with one color. On the right, the colors blend from one texel to the next. The left picture needs a temporary call of `SetFilter()`, which you add in Step 1, on the texture of the pyramid.

#### Minification Filter

When a texture is **shrunk smaller** than its native resolution (camera far from surface):

| Filter | Mipmaps | Quality | Use Case |
|--------|---------|---------|----------|
| `GL_NEAREST` | No | Poor (shimmering) | Rarely used |
| `GL_LINEAR` | No | Fair | Simple cases |
| `GL_NEAREST_MIPMAP_NEAREST` | Yes | Good | Performance |
| `GL_LINEAR_MIPMAP_LINEAR` | Yes | Best (trilinear) | Default for 3D |

> [!TIP]
> **Trilinear filtering** (`GL_LINEAR_MIPMAP_LINEAR`) interpolates within mipmap levels AND between levels. This eliminates visible mipmap transitions ("mip banding").

Without mipmaps, distant textures "shimmer" as you move—pixels fight to represent too much detail. Mipmaps pre-compute downscaled versions, and trilinear filtering blends between them smoothly.

### Wrap Modes

Wrap mode controls what happens when texture coordinates fall outside the [0, 1] range.

#### Available Modes

| Mode | Behavior | Visual |
|------|----------|--------|
| `GL_REPEAT` | Tile infinitely | Pattern repeats |
| `GL_MIRRORED_REPEAT` | Tile with mirroring | Seamless for symmetric textures |
| `GL_CLAMP_TO_EDGE` | Stretch edge pixels | Prevents seams on edges |
| `GL_CLAMP_TO_BORDER` | Use border color | Returns specific color outside |

```
Texture: [ABCD]     Coordinates: -0.5 to 1.5

GL_REPEAT:          [CD|ABCD|AB]
GL_MIRRORED_REPEAT: [BA|ABCD|DC]
GL_CLAMP_TO_EDGE:   [AA|ABCD|DD]
GL_CLAMP_TO_BORDER: [##|ABCD|##]  (# = border color)
```

| `GL_REPEAT` | `GL_MIRRORED_REPEAT` |
|---|---|
| ![Wall with a copper pattern on black: the pattern continues over the whole wall](../images/28-repeat.png) | ![The same wall: in every second row of tiles the pattern stands on its head](../images/28-mirrored-repeat.png) |

| `GL_CLAMP_TO_EDGE` | `GL_CLAMP_TO_BORDER` |
|---|---|
| ![The texture appears once in the middle, and the colors of its edge run outward as long stripes](../images/28-clamp-to-edge.png) | ![The texture appears once in the middle, and a plain copper color fills the rest](../images/28-clamp-to-border.png) |

All four pictures show the same wall with the texture of the pyramid. The coordinates 0 to 1 are in the middle, and everything around is outside this range. With `GL_REPEAT` the pattern fits together at the tile edges. With `GL_MIRRORED_REPEAT` each tile is a mirror image of its neighbors. The Sandbox has no such wall: the pictures need a temporary change that adds it and moves its texture coordinates. The copper color is the border color.

#### When to Use Each

| Use Case | Recommended Mode | Why |
|----------|------------------|-----|
| Tiled floor/wall textures | `GL_REPEAT` | Seamless repetition |
| Tiling a texture whose edges don't match | `GL_MIRRORED_REPEAT` | Neighboring tiles share the same edge |
| UI elements, render targets | `GL_CLAMP_TO_EDGE` | Prevents edge bleeding |
| Shadow maps | `GL_CLAMP_TO_BORDER` | Areas outside light = not shadowed |

### Border Color

When using `GL_CLAMP_TO_BORDER`, you must specify what color to return for coordinates outside [0, 1].

**Shadow Map Example:**

For shadow maps, we want areas **outside the light's view** to be treated as "not in shadow". Since we compare fragment depth against shadow map depth:
- Shadow map stores depth values (0.0 = near, 1.0 = far)
- Border color of **white (1.0)** means "maximum depth"
- A fragment inside the light's range has a depth below 1.0, so comparison passes → not shadowed

Without this configuration, shadows would appear incorrectly at the edges of the light's frustum.

---

## Architecture Overview

We'll add three configuration methods to our existing `Texture` class:

```cpp
class Texture
{
public:
    // Existing constructors and methods...
    
    // NEW: Configuration methods
    void SetFilter(unsigned int minFilter, unsigned int magFilter);
    void SetWrap(unsigned int sWrap, unsigned int tWrap);
    void SetBorderColor(const float color[4]);
};
```

Each method binds the texture, sets the parameter via `glTexParameteri` or `glTexParameterfv`, then unbinds.

---

## Step 1: Add SetFilter Method

The filter method controls how textures appear when scaled.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
         void Unbind() const;

+        /**
+         * Set texture filtering modes.
+         * @param minFilter Minification filter (GL_LINEAR, GL_LINEAR_MIPMAP_LINEAR, etc.)
+         * @param magFilter Magnification filter (GL_LINEAR or GL_NEAREST)
+         */
+        void SetFilter(unsigned int minFilter, unsigned int magFilter);
+
         inline int GetWidth() const { return m_Width; }
         inline int GetHeight() const { return m_Height; }
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     }

+    void Texture::SetFilter(unsigned int minFilter, unsigned int magFilter)
+    {
+        glBindTexture(GL_TEXTURE_2D, m_texture);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, minFilter);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, magFilter);
+        glBindTexture(GL_TEXTURE_2D, 0);
+    }
+
 }  // namespace VizEngine
```

> [!NOTE]
> We bind, set parameters, then unbind. The parameters belong to the texture object, so OpenGL remembers them. Call these methods once, after you create the texture, not between `Bind()` and a draw call: they leave no texture bound to the active unit.

---

## Step 2: Add SetWrap Method

The wrap method controls edge behavior when sampling outside [0, 1].

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
         void SetFilter(unsigned int minFilter, unsigned int magFilter);

+        /**
+         * Set texture wrap modes for S and T coordinates.
+         * @param sWrap Horizontal wrap mode (GL_REPEAT, GL_CLAMP_TO_EDGE, etc.)
+         * @param tWrap Vertical wrap mode
+         */
+        void SetWrap(unsigned int sWrap, unsigned int tWrap);
+
         inline int GetWidth() const { return m_Width; }
         inline int GetHeight() const { return m_Height; }
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     }

+    void Texture::SetWrap(unsigned int sWrap, unsigned int tWrap)
+    {
+        glBindTexture(GL_TEXTURE_2D, m_texture);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, sWrap);
+        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, tWrap);
+        glBindTexture(GL_TEXTURE_2D, 0);
+    }
+
 }  // namespace VizEngine
```

> [!NOTE]
> `S` and `T` are OpenGL's names for texture coordinates (equivalent to `U` and `V` in other APIs). `S` is horizontal, `T` is vertical.

---

## Step 3: Add SetBorderColor Method

The border color method specifies what color to return when using `GL_CLAMP_TO_BORDER`.

**Update `VizEngine/src/VizEngine/OpenGL/Texture.h`:**

```diff
         void SetWrap(unsigned int sWrap, unsigned int tWrap);

+        /**
+         * Set border color for GL_CLAMP_TO_BORDER wrap mode.
+         * @param color RGBA color array (4 floats)
+         */
+        void SetBorderColor(const float color[4]);
+
         inline int GetWidth() const { return m_Width; }
         inline int GetHeight() const { return m_Height; }
```

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
     }

+    void Texture::SetBorderColor(const float color[4])
+    {
+        glBindTexture(GL_TEXTURE_2D, m_texture);
+        glTexParameterfv(GL_TEXTURE_2D, GL_TEXTURE_BORDER_COLOR, color);
+        glBindTexture(GL_TEXTURE_2D, 0);
+    }
+
 }  // namespace VizEngine
```

> [!IMPORTANT]
> Border color only has an effect when wrap mode is `GL_CLAMP_TO_BORDER`. Setting it with other wrap modes does nothing.

---

## Step 4: Anisotropic Filtering

Look along the marble floor. Close to the camera it is sharp, but further away the veins turn into a gray blur. Mipmaps cause this. A pixel far away on the floor covers a long, thin strip of the texture. Trilinear filtering must pick one level for the whole strip, and it picks the level for the long side. That level is too small for the short side.

**Anisotropic filtering** takes several samples along the strip instead, from a sharper level. The number is the maximum of samples along it. OpenGL 4.6 guarantees at least 16, and 8 looks good on most surfaces. The cost is small on today's graphics cards, so we turn it on for every texture that has mipmaps.

Two constructors create such textures. Add the line to the one that loads a file:

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
         glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
         glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
+        glTexParameterf(GL_TEXTURE_2D, GL_TEXTURE_MAX_ANISOTROPY, 8.0f);

         // Upload to GPU
```

And to the one that takes pixels from a glTF file:

**Update `VizEngine/src/VizEngine/OpenGL/Texture.cpp`:**

```diff
         glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
         glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
+        glTexParameterf(GL_TEXTURE_2D, GL_TEXTURE_MAX_ANISOTROPY, 8.0f);

         // Determine format based on channels
```

---

## Step 5: Practical Examples

Let's see how the three methods are used in practice. These are examples to read; you don't add them to the project now.

### Example 1: Shadow Map Configuration

```cpp
// Create depth texture for shadow map
auto shadowMap = std::make_shared<Texture>(2048, 2048, 
    GL_DEPTH_COMPONENT24, GL_DEPTH_COMPONENT, GL_FLOAT);

// Configure for shadow sampling
shadowMap->SetFilter(GL_LINEAR, GL_LINEAR);
shadowMap->SetWrap(GL_CLAMP_TO_BORDER, GL_CLAMP_TO_BORDER);
float borderWhite[] = { 1.0f, 1.0f, 1.0f, 1.0f };
shadowMap->SetBorderColor(borderWhite);
```

**Why these settings?**
- `GL_LINEAR` interpolates between the stored depths. It does not blur the shadow edge, because the comparison happens later, in the shader. Chapter 29 softens the edge with PCF
- `GL_CLAMP_TO_BORDER` returns border color outside shadow map bounds
- White border (1.0 depth) means "no shadow" for areas outside light's view

### Example 2: Render Target for Post-Processing

```cpp
auto colorBuffer = std::make_shared<Texture>(width, height,
    GL_RGBA16F, GL_RGBA, GL_FLOAT);

// Prevent edge bleeding during blur/bloom
colorBuffer->SetWrap(GL_CLAMP_TO_EDGE, GL_CLAMP_TO_EDGE);
```

### Example 3: Tiled Floor Texture

```cpp
auto floorTile = std::make_shared<Texture>("floor.png");

// Repeat seamlessly across large surfaces
floorTile->SetWrap(GL_REPEAT, GL_REPEAT);
floorTile->SetFilter(GL_LINEAR_MIPMAP_LINEAR, GL_LINEAR);
```

---

## Step 6: Build and Run

```bash
# Windows
cmake --build build --config Debug
cd build\bin\Debug
.\Sandbox.exe
cd ..\..\..

# Linux
cmake --build build
cd build/bin
./Sandbox
cd ../..
```

The veins of the marble now stay sharp much further away.

| Before (Chapter 27) | With anisotropic filtering |
|---|---|
| ![Marble floor seen at a flat angle: the veins are blurred in front of the objects and gone at the horizon](../images/28-trilinear.png) | ![The same view: the veins are sharp and visible much further away](../images/28-anisotropic.png) |

The camera is close to the ground and looks along it. Compare the floor just in front of the cube and the pyramid. On the left it is a pale blur, on the right you can follow single veins.

Nothing calls the three new methods yet. To see one at work, add this line temporarily after the marble texture is loaded in `OnCreate()`, and move the camera very close to the ground:

```cpp
m_Marble.BaseColorTexture->SetFilter(GL_NEAREST, GL_NEAREST);
```

The marble becomes blocky up close, and it shimmers in the distance when the camera moves. Remove the line again.

---

## Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| Texture edges visible on tiled floors | Wrong wrap mode | Use `GL_REPEAT` |
| Shadow artifacts at scene edges | Missing border config | Use `GL_CLAMP_TO_BORDER` + white |
| Blocky textures up close | `GL_NEAREST` mag filter | Use `GL_LINEAR` (keep `GL_NEAREST` for pixel art) |
| Blurry textures up close | Texture resolution too low | Use a larger texture |
| Texture turns black | Mipmap filter on a texture without mipmaps | Use `GL_LINEAR`, or call `glGenerateMipmap` |
| Shimmering in distance | No mipmaps | Use `GL_LINEAR_MIPMAP_LINEAR` |
| Floor blurry in distance | Only trilinear filtering | Set `GL_TEXTURE_MAX_ANISOTROPY` |
| Visible mip transitions | Only nearest mipmap | Switch to trilinear filtering |

---

## Best Practices

1. **Always use mipmaps** for 3D scene textures (generate with `glGenerateMipmap`)
2. **Use `GL_CLAMP_TO_EDGE`** for render targets and UI to prevent bleeding
3. **Use `GL_CLAMP_TO_BORDER`** for shadow maps with appropriate border color
4. **Default to trilinear filtering** (`GL_LINEAR_MIPMAP_LINEAR`) for quality
5. **Use anisotropic filtering** for surfaces viewed at flat angles

---

## Milestone

**Chapter 28 Complete - Advanced Texture Configuration**

You have:
- Implemented `SetFilter()`, `SetWrap()`, and `SetBorderColor()` methods
- Turned on anisotropic filtering for all textures with mipmaps
- Understood when to use each filtering and wrap mode
- Learned practical applications for shadow maps and render targets

Your `Texture` class now supports the configuration needed for advanced rendering techniques.

---

## What's Next

In **Chapter 29: Shadow Mapping**, we'll use these texture configuration methods to create realistic shadows using depth maps and two-pass rendering.

> **Next:** [Chapter 29: Shadow Mapping](29_ShadowMapping.md)

> **Previous:** [Chapter 27: Framebuffers](27_Framebuffers.md)
