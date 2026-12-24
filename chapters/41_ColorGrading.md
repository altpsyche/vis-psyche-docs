\newpage

# Chapter 41: Color Grading

Implement LUT-based color grading and parametric color controls to achieve cinematic color palettes and establish visual identity for your scenes.

---

## Introduction

In **Chapter 40**, we implemented the bloom effect, adding realistic glow to bright surfaces by operating in HDR space before tone mapping. Our post-processing pipeline now handles bloom extraction, Gaussian blur, and bloom compositing.

**What's still missing?** The ability to establish mood and visual identity through color. Compare any AAA game screenshot—each has a distinct color palette that evokes emotion and guides the player. *The Last of Us* uses desaturated greens and browns for a post-apocalyptic feel. *Cyberpunk 2077* uses vibrant neons and deep blues. *Mad Max* uses orange/teal contrast.

**Color grading** is the process of altering the colors of an image to achieve a specific aesthetic or mood. Originated in film production, where colorists adjust footage in post-production, it's now essential in games for establishing visual identity.

This chapter completes our post-processing pipeline by adding:
- **3D LUT (Look-Up Table)** support for pre-baked color transformations
- **Parametric controls** for real-time color adjustments (saturation, contrast, brightness)
- **A format that artists know**: Photoshop and DaVinci Resolve can also work with LUTs. We build our LUTs in code and do not write a file loader

### What We're Building

By the end of this chapter, you'll have:

| Feature | Description |
|---------|-------------|
| **3D LUT Support** | Pre-baked color transformation via 3D texture sampling |
| **Neutral LUT Generation** | Identity mapping as a starting point for custom LUTs |
| **Parametric Controls** | Real-time saturation, contrast, and brightness adjustment |
| **Tone Mapping Integration** | Color grading applied after tone mapping in LDR space [0,1] |
| **ImGui Controls** | Runtime controls for all color grading parameters |

**Visual Impact**: Color grading establishes mood (warm = safe, cool = danger), differentiates locations (forest = green, desert = yellow), and creates time-of-day variations (sunrise = pink/orange, night = blue).

---

## Color Grading Theory

### What is Color Grading?

**Color grading** is the process of altering the colors of an image to achieve a specific aesthetic or mood. Originated in film production, where colorists adjust footage in post-production.

**In games**:
- Establish visual identity (e.g., *Mad Max* is desaturated orange/teal)
- Guide player emotion (warm = safe, cool = danger)
- Differentiate locations (forest = green, desert = yellow)
- Create time-of-day variations (sunrise = pink/orange, night = blue)

**Examples**:
| Look | Color Adjustments |
|------|-------------------|
| **Warm Sunset** | Shift toward orange/yellow, boost saturation |
| **Cool Night** | Shift toward blue, reduce saturation |
| **Post-Apocalyptic** | Desaturate, crush blacks, lift shadows |
| **Vintage Film** | Adjust curves, add grain, subtle vignette |

---

### 3D LUT (Look-Up Table) Approach

A **3D LUT** is a pre-baked color transformation stored as a 3D texture. It maps input RGB to output RGB.

**Structure**:
```
Input RGB (0-1, 0-1, 0-1) → Sample 3D texture at (r, g, b) → Output RGB
```

**Texture coordinates = input color**  
**Sampled value = output color**

**Resolution**: Typically 16×16×16 or 32×32×32 3D texture

Example (16×16×16):
- 16 red levels
- 16 green levels
- 16 blue levels
- Total: $16^3 = 4096$ color entries
- Memory: $4096 \times 3 \times 2$ bytes (RGB16F) = 24 KB

#### Neutral (Identity) LUT

A neutral LUT performs no transformation:

```glsl
// For each entry (r, g, b) in [0, 15]:
float red = r / 15.0;
float green = g / 15.0;
float blue = b / 15.0;

LUT[r][g][b] = vec3(red, green, blue);  // Identity mapping
```

**Result**: Looking up a color returns the same color.

---

#### Creating Custom LUTs

**Workflow**:
1. **Export neutral LUT** as a 3D texture (or 2D "strip" format: 256×16)
2. **Load into Photoshop/DaVinci Resolve**
3. **Apply color adjustments**: Curves, levels, saturation, hue shifts
4. **Export modified LUT**
5. **Import into engine**: this needs a loader for the file, which this book does not build. Our LUTs come from code

**Advantage**: Artists use familiar color grading tools (Photoshop, DaVinci Resolve) instead of programming shader code.

**Alternative**: Generate LUTs procedurally in shaders for specific looks (sepia, night vision, etc.).

---

#### Applying the LUT in Shaders

```glsl
uniform sampler3D u_ColorGradingLUT;

vec3 lutSize = vec3(textureSize(u_ColorGradingLUT, 0));
vec3 lutCoord = (ldrColor * (lutSize - 1.0) + 0.5) / lutSize;
vec3 gradedColor = texture(u_ColorGradingLUT, lutCoord).rgb;
```

**Why not use the color directly as the coordinate?** A texel stores its value at its center. In a LUT with 16 entries, color 0 is at the center of the first texel (coordinate 0.5/16) and color 1 at the center of the last one (15.5/16). Without the correction, dark colors get darker and bright ones brighter, even with a neutral LUT.

**Critical**: Apply color grading **after** tone mapping (in LDR space [0,1]), not before. Tone mapping needs the full HDR range; a LUT only covers colors from 0 to 1.

**Blending** (optional):
```glsl
vec3 finalColor = mix(ldrColor, gradedColor, u_LUTContribution);
```

Allows fading between original and graded for artistic control.

---

### Parametric Color Grading (Alternative/Complement)

Instead of pre-baked LUTs, apply adjustments procedurally:

**Saturation**:
```glsl
vec3 grayscale = vec3(dot(color, vec3(0.2126, 0.7152, 0.0722)));
color = mix(grayscale, color, u_Saturation);  // 0=grayscale, 1=normal, 2=oversaturated
```

**Contrast**:
```glsl
color = (color - 0.5) * u_Contrast + 0.5;  // 1=normal, >1=more contrast, <1=less
```

**Brightness**:
```glsl
color = color + u_Brightness;  // -1 to +1
```

**Color Filter** (tint):
```glsl
color *= u_ColorFilter;  // e.g., vec3(1.0, 0.9, 0.8) for warm tint
```

**Advantage**: Real-time tuning, no texture required.  
**Disadvantage**: Limited expressiveness compared to LUTs (can't do complex curve adjustments).

**Best of both worlds**: Use parametric controls to generate a LUT on the GPU, giving artists real-time feedback.

---

## Post-Processing Pipeline Review

Before implementing color grading, let's review where it fits in the pipeline:

```
Scene Rendering
   ↓
HDR Framebuffer (RGB16F, raw linear light values)
   ↓
Bloom Extraction → Bright regions only (threshold filter)
   ↓
Bloom Blur (horizontal + vertical) → Final bloom texture
   ↓
Bloom Composite → Add bloom to HDR buffer
   ↓
Tone Mapping → HDR→LDR (ACES Filmic, etc.)
   ↓
Color Grading → LUT or parametric (operates in LDR [0,1])  ← NEW
   ↓
Gamma Correction → Linear→sRGB (typically 1/2.2)
   ↓
Final Output → Screen (default framebuffer)
```

**Key insight**: 
- **Bloom** operates in **HDR space** (before tone mapping)
- **Color grading** operates in **LDR space** (after tone mapping)

This ensures color grading works with values in the [0,1] range. Our LUT is applied before gamma correction, so its input is linear. Many tools export LUTs for gamma-encoded colors. For those, do the lookup after the gamma correction.

---

## Step 1: Texture3D RAII Class

We use a dedicated `Texture3D` class with RAII (Resource Acquisition Is Initialization) to manage 3D textures. This ensures automatic cleanup when the texture goes out of scope—no manual deletion required.

**Create `VizEngine/src/VizEngine/OpenGL/Texture3D.h`:**

```cpp
#pragma once

#include "VizEngine/Core.h"
#include <glad/glad.h>
#include <memory>

namespace VizEngine
{
    /**
     * RAII wrapper for OpenGL 3D textures.
     * Used for color grading LUTs and volumetric textures.
     */
    class VizEngine_API Texture3D
    {
    public:
        /**
         * Create a neutral (identity) color grading LUT.
         * @param size LUT dimensions (e.g., 16 for 16x16x16)
         */
        static std::unique_ptr<Texture3D> CreateNeutralLUT(int size = 16);

        /**
         * Create from raw data.
         * @param width, height, depth Dimensions
         * @param data RGB float data (width * height * depth * 3 floats)
         */
        Texture3D(int width, int height, int depth, const float* data);

        ~Texture3D();

        // Non-copyable
        Texture3D(const Texture3D&) = delete;
        Texture3D& operator=(const Texture3D&) = delete;

        // Movable
        Texture3D(Texture3D&& other) noexcept;
        Texture3D& operator=(Texture3D&& other) noexcept;

        void Bind(unsigned int slot = 0) const;
        void Unbind() const;

        unsigned int GetID() const { return m_Texture; }
        int GetWidth() const { return m_Width; }
        int GetHeight() const { return m_Height; }
        int GetDepth() const { return m_Depth; }

    private:
        Texture3D() = default;  // For factory method

        unsigned int m_Texture = 0;
        int m_Width = 0;
        int m_Height = 0;
        int m_Depth = 0;
    };
}
```

> [!NOTE]
> **Why RAII?** The destructor automatically calls `glDeleteTextures`, preventing GPU memory leaks. When `unique_ptr<Texture3D>` goes out of scope, cleanup happens automatically—no manual `OnDestroy()` code needed.

---

## Step 2: Implement Texture3D

**Create `VizEngine/src/VizEngine/OpenGL/Texture3D.cpp`:**

```cpp
#include "Texture3D.h"
#include "VizEngine/Log.h"
#include <vector>

namespace VizEngine
{
    std::unique_ptr<Texture3D> Texture3D::CreateNeutralLUT(int size)
    {
        // Early validation to prevent division by zero
        if (size <= 0)
        {
            VP_CORE_ERROR("Texture3D::CreateNeutralLUT: Invalid size {} (must be > 0)", size);
            return nullptr;
        }

        std::vector<float> data(size * size * size * 3);

        // Safe denominator to prevent division by zero when size <= 1
        const float denom = (size > 1) ? static_cast<float>(size - 1) : 1.0f;

        // Generate identity mapping: input RGB = output RGB
        for (int b = 0; b < size; ++b)
        {
            for (int g = 0; g < size; ++g)
            {
                for (int r = 0; r < size; ++r)
                {
                    int index = (b * size * size + g * size + r) * 3;
                    data[index + 0] = static_cast<float>(r) / denom;
                    data[index + 1] = static_cast<float>(g) / denom;
                    data[index + 2] = static_cast<float>(b) / denom;
                }
            }
        }

        auto lut = std::unique_ptr<Texture3D>(new Texture3D());
        lut->m_Width = size;
        lut->m_Height = size;
        lut->m_Depth = size;

        glGenTextures(1, &lut->m_Texture);
        glBindTexture(GL_TEXTURE_3D, lut->m_Texture);

        glTexImage3D(GL_TEXTURE_3D, 0, GL_RGB16F,
            size, size, size, 0,
            GL_RGB, GL_FLOAT, data.data());

        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE);

        glBindTexture(GL_TEXTURE_3D, 0);

        VP_CORE_INFO("Texture3D LUT created: {}x{}x{}, ID={}", size, size, size, lut->m_Texture);

        return lut;
    }

    Texture3D::Texture3D(int width, int height, int depth, const float* data)
        : m_Width(width), m_Height(height), m_Depth(depth)
    {
        glGenTextures(1, &m_Texture);
        glBindTexture(GL_TEXTURE_3D, m_Texture);

        glTexImage3D(GL_TEXTURE_3D, 0, GL_RGB16F,
            width, height, depth, 0,
            GL_RGB, GL_FLOAT, data);

        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE);

        glBindTexture(GL_TEXTURE_3D, 0);
    }

    Texture3D::~Texture3D()
    {
        if (m_Texture != 0)
        {
            VP_CORE_INFO("Texture3D destroyed: ID={}", m_Texture);
            glDeleteTextures(1, &m_Texture);
            m_Texture = 0;
        }
    }

    Texture3D::Texture3D(Texture3D&& other) noexcept
        : m_Texture(other.m_Texture)
        , m_Width(other.m_Width)
        , m_Height(other.m_Height)
        , m_Depth(other.m_Depth)
    {
        other.m_Texture = 0;
        other.m_Width = 0;
        other.m_Height = 0;
        other.m_Depth = 0;
    }

    Texture3D& Texture3D::operator=(Texture3D&& other) noexcept
    {
        if (this != &other)
        {
            if (m_Texture != 0)
            {
                glDeleteTextures(1, &m_Texture);
            }

            m_Texture = other.m_Texture;
            m_Width = other.m_Width;
            m_Height = other.m_Height;
            m_Depth = other.m_Depth;

            other.m_Texture = 0;
            other.m_Width = 0;
            other.m_Height = 0;
            other.m_Depth = 0;
        }
        return *this;
    }

    void Texture3D::Bind(unsigned int slot) const
    {
        glActiveTexture(GL_TEXTURE0 + slot);
        glBindTexture(GL_TEXTURE_3D, m_Texture);
    }

    void Texture3D::Unbind() const
    {
        glBindTexture(GL_TEXTURE_3D, 0);
    }
}
```

The move operations take over the texture ID and set the source to 0. Otherwise both objects would delete the same texture.

### Update Build System

In the `VIZENGINE_SOURCES` section (OpenGL subsection), add:

```cmake
    src/VizEngine/OpenGL/Texture3D.cpp
```

In the `VIZENGINE_HEADERS` section (OpenGL headers subsection), add:

```cmake
    src/VizEngine/OpenGL/Texture3D.h
```

---

## Step 3: Add Color Grading to Tone Mapping Shader

Add the color grading uniforms, a function for the parametric controls, and apply both after tone mapping, before gamma correction. The LUT gets texture unit 11:

**Update `VizEngine/src/resources/shaders/tonemapping.shader`:**

```diff
 uniform float u_BloomIntensity;
 uniform bool u_EnableBloom;
+
+// Color Grading (Chapter 41)
+layout(binding = 11) uniform sampler3D u_ColorGradingLUT;
+uniform bool u_EnableColorGrading;
+uniform float u_LUTContribution;  // Blend factor (0=off, 1=full)
+
+// Parametric color controls
+uniform float u_Saturation;
+uniform float u_Contrast;
+uniform float u_Brightness;

 // ============================================================================
...
 // ============================================================================
+// Parametric Color Grading
+// ============================================================================
+
+vec3 ApplyParametricGrading(vec3 color)
+{
+    // Saturation
+    vec3 grayscale = vec3(dot(color, vec3(0.2126, 0.7152, 0.0722)));
+    color = mix(grayscale, color, u_Saturation);
+
+    // Contrast
+    color = (color - 0.5) * u_Contrast + 0.5;
+
+    // Brightness
+    color = color + u_Brightness;
+
+    // Clamp to valid range
+    color = clamp(color, 0.0, 1.0);
+
+    return color;
+}
+
+// ============================================================================
 // Main Fragment Shader
 // ============================================================================
...
     }

+    // ========================================================================
+    // Color Grading (AFTER tone mapping, in LDR space [0,1])
+    // ========================================================================
+
+    // Apply parametric grading first
+    ldrColor = ApplyParametricGrading(ldrColor);
+
+    // Apply LUT grading (if enabled)
+    if (u_EnableColorGrading)
+    {
+        // Color 0 and 1 are stored at the centers of the first and last texels, not at the texture edges
+        vec3 lutSize = vec3(textureSize(u_ColorGradingLUT, 0));
+        vec3 lutCoord = (ldrColor * (lutSize - 1.0) + 0.5) / lutSize;
+        vec3 lutColor = texture(u_ColorGradingLUT, lutCoord).rgb;
+        ldrColor = mix(ldrColor, lutColor, u_LUTContribution);
+    }
+
     // Apply gamma correction (linear -> sRGB)
     vec3 srgbColor = pow(ldrColor, vec3(1.0 / u_Gamma));
```

**Order is critical**:
1. Tone map HDR → LDR
2. Apply parametric grading
3. Apply LUT grading (optional)
4. Gamma correct

---

## Step 4: The Parametric Controls

The parametric controls are already in the shader from Step 3. These are their values:

**Saturation**:
- `0.0` = Grayscale (completely desaturated)
- `1.0` = Normal (original colors)
- `2.0` = Oversaturated (very vibrant)

**Contrast**:
- `0.5` = Low contrast (washed out)
- `1.0` = Normal (original contrast)
- `2.0` = High contrast (deeper blacks, brighter whites)

**Brightness**:
- `-0.5` = Very dark
- `0.0` = Normal (original brightness)
- `+0.5` = Very bright

These controls are applied **before** the LUT, allowing artists to quickly experiment with different looks without exporting new LUTs.

---

## Step 5: Integrate into SandboxApp

### Add Members

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 #include <VizEngine.h>
+#include <VizEngine/OpenGL/Texture3D.h>

 #include <algorithm>
...
 	int m_BloomBlurPasses = 5;

+	// Color grading (Chapter 41)
+	std::unique_ptr<VizEngine::Texture3D> m_ColorGradingLUT;
+	bool m_EnableColorGrading = false;
+	float m_LUTContribution = 1.0f;
+	float m_Saturation = 1.0f;
+	float m_Contrast = 1.0f;
+	float m_Brightness = 0.0f;
+
 	// Stencil outlines
 	bool m_EnableOutlines = true;
```

### OnCreate(): Create the LUT

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		m_HDREnabled = CreateHDRFramebuffer(m_WindowWidth, m_WindowHeight);
 		CreateBloom();
+
+		// Color grading LUT
+		m_ColorGradingLUT = CreateTealOrangeLUT();

 		// =========================================================================
```

### The LUT Itself

A neutral LUT returns every color unchanged, so it cannot show us that the lookup works. We fill a LUT with our own colors instead. This one gives dark colors a teal tint and bright colors an orange tint, a look that many films use:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			std::max(m_WindowHeight / 2, 1)
 		);
 	}

+	// A small color grading LUT: dark colors turn toward teal, bright colors toward orange
+	static std::unique_ptr<VizEngine::Texture3D> CreateTealOrangeLUT()
+	{
+		const int size = 16;
+		const glm::vec3 shadowTint(0.50f, 1.05f, 1.25f);
+		const glm::vec3 lightTint(1.20f, 1.00f, 0.75f);
+
+		std::vector<float> data;
+		data.reserve(size * size * size * 3);
+
+		// Same order as CreateNeutralLUT(): red changes fastest, then green, then blue
+		for (int b = 0; b < size; ++b)
+		{
+			for (int g = 0; g < size; ++g)
+			{
+				for (int r = 0; r < size; ++r)
+				{
+					glm::vec3 color = glm::vec3(r, g, b) / static_cast<float>(size - 1);
+					float luminance = glm::dot(color, glm::vec3(0.2126f, 0.7152f, 0.0722f));
+
+					// sqrt: the LUT works on linear colors, where most of the picture is below 0.3
+					color *= glm::mix(shadowTint, lightTint, std::sqrt(luminance));
+					color = glm::clamp(color, 0.0f, 1.0f);
+
+					data.push_back(color.r);
+					data.push_back(color.g);
+					data.push_back(color.b);
+				}
+			}
+		}
+
+		return std::make_unique<VizEngine::Texture3D>(size, size, size, data.data());
+	}
+
 	// Create a grid of instanced cubes
 	void SetupInstancingDemo()
```

Each entry starts as the neutral color, then the tint changes it. An artist does the same in Photoshop or DaVinci Resolve and exports the result as a file. Our engine has no loader for such files, so we compute the table in code.

### OnRender(): Set the Color Grading Uniforms

Extend the tone mapping pass from Chapter 40. The parametric controls always apply, the checkbox only switches the LUT:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 		// =========================================================================
-		// Pass 4: Tone Mapping + Bloom Composite to Screen
+		// Pass 4: Tone Mapping + Bloom + Color Grading to Screen
 		// =========================================================================
 		if (m_HDREnabled)
...
 				bloomTexture->Bind(10);
 				m_ToneMappingShader->SetInt("u_BloomTexture", 10);
+			}
+
+			// Color grading (texture unit 11)
+			bool enableColorGrading = m_EnableColorGrading && m_ColorGradingLUT;
+			m_ToneMappingShader->SetBool("u_EnableColorGrading", enableColorGrading);
+			m_ToneMappingShader->SetFloat("u_LUTContribution", m_LUTContribution);
+			m_ToneMappingShader->SetFloat("u_Saturation", m_Saturation);
+			m_ToneMappingShader->SetFloat("u_Contrast", m_Contrast);
+			m_ToneMappingShader->SetFloat("u_Brightness", m_Brightness);
+			if (enableColorGrading)
+			{
+				m_ColorGradingLUT->Bind(11);
+				m_ToneMappingShader->SetInt("u_ColorGradingLUT", 11);
 			}
```

### OnImGuiRender(): Color Grading Controls

Add a second section to the Post-Processing panel:

**Update `Sandbox/src/SandboxApp.cpp`:**

```diff
 			uiManager.SliderInt("Blur Passes", &m_BloomBlurPasses, 1, 10);
 		}

+		if (uiManager.CollapsingHeader("Color Grading"))
+		{
+			uiManager.Checkbox("Enable Color Grading", &m_EnableColorGrading);
+			uiManager.SliderFloat("LUT Contribution", &m_LUTContribution, 0.0f, 1.0f);
+			uiManager.Separator();
+			uiManager.Text("Parametric Controls");
+			uiManager.SliderFloat("Saturation", &m_Saturation, 0.0f, 2.0f);
+			uiManager.SliderFloat("Contrast", &m_Contrast, 0.5f, 2.0f);
+			uiManager.SliderFloat("Brightness", &m_Brightness, -0.5f, 0.5f);
+		}
+
 		uiManager.EndWindow();
```

### Build and Run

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

With the default values, the picture looks the same as before. Open the **Post-Processing** panel and move the parametric sliders.

| Default values | With grading |
|---|---|
| ![Duck, cube and pyramid with pale colors](../images/41-before.png) | ![The same view after grading: strong yellow, blue and brown, and darker shadows](../images/41-after.png) |

The right picture uses **Saturation** 1.2, **Contrast** 1.2 and **Brightness** -0.03. Small changes are enough to give the picture stronger colors and darker shadows.

---

## Step 6: Resource Cleanup (RAII)

### Automatic Cleanup via RAII

Because `m_ColorGradingLUT` is a `unique_ptr<Texture3D>`, cleanup is **automatic**. When the `Sandbox` object is destroyed, the `unique_ptr` destructor runs, which calls `Texture3D::~Texture3D()`, which calls `glDeleteTextures`.

**No manual cleanup required**: `OnDestroy()` stays as it is.

> [!TIP]
> **RAII Advantage**: By wrapping OpenGL resources in classes with proper destructors, we eliminate memory leak bugs. The compiler ensures cleanup happens—even if exceptions are thrown or early returns occur.

**Key points**:
- **No manual deletion**: `unique_ptr` destructor handles it
- **No null checks**: `unique_ptr::reset()` handles null automatically
- **No double-free bugs**: Move semantics prevent aliasing
- **Resolution-independent**: LUT doesn't need recreation on window resize (it's a lookup table, not a render target)

> [!NOTE]
> This RAII pattern is consistent with how we handle `Texture`, `Shader`, `Framebuffer`, and other GPU resources throughout the engine.

---

## Step 7: Testing and Validation

### Visual Tests

**Color grading verification**:
1. **Saturation = 0**: Image should be grayscale
2. **Saturation = 2**: Colors should be very vibrant (potentially oversaturated)
3. **Contrast = 0.5**: Flat, washed out
4. **Contrast = 2**: High contrast, deeper blacks, brighter whites
5. **Brightness = -0.5**: Darker overall
6. **Brightness = +0.5**: Brighter overall

| Saturation 0.0 | Contrast 1.5 | Brightness 0.2 |
|---|---|---|
| ![Saturation 0: the scene in shades of gray](../images/41-saturation.png) | ![Contrast 1.5: dark areas are nearly black, and the colors are strong](../images/41-contrast.png) | ![Brightness 0.2: everything is lighter, and the black pyramid is gray](../images/41-brightness.png) |

Each picture changes one slider, and the others keep their default values. Compare them with the picture with default values in Step 5. Contrast makes the dark sides of the cube nearly black. Brightness adds the same amount everywhere, so black becomes gray.

**LUT verification**:
1. **Enable Color Grading** off: only the parametric sliders have an effect
2. **Enable Color Grading** on: the sunlit floor turns to a warm cream color, while the shadows and the dark parts of the sky turn colder and bluer
3. **LUT Contribution** 0.5: half of the effect
4. **Neutral LUT**: replace `CreateTealOrangeLUT()` with `VizEngine::Texture3D::CreateNeutralLUT(16)` for a moment. Now the checkbox must not change the picture. If it does, the texture coordinates in the shader are wrong.

| LUT off | LUT on |
|---|---|
| ![The scene with its normal colors](../images/41-before.png) | ![The same view with the LUT: the sunlit floor is cream-colored, and the shadows, the glass and the dark clouds are bluer](../images/41-lut.png) |

---

### Performance Benchmarks

**Expected timings**:
- **Color grading (parametric)**: < 0.05 ms
- **Color grading (LUT)**: < 0.1 ms (single 3D texture lookup)
- **Total post-processing overhead** (bloom + color grading): 1.6-2.6 ms

**Optimization tips**:
- Disable LUT if using only parametric controls (saves texture lookup)
- Consider baking parametric settings into a custom LUT for production

---

### Common Issues

| Problem | Cause | Solution |
|---------|-------|----------|
| **Color grading too strong** | LUT contribution = 1.0 with extreme LUT | Lower `u_LUTContribution` (try 0.5-0.8) |
| **Washed out colors** | Contrast too low or saturation = 0 | Reset parametric controls to neutral |
| **No effect visible** | Applied before tone mapping | Ensure color grading is after tone mapping |
| **LUT has no effect or wrong colors** | Wrong texture format or binding | Check `glTexImage3D` parameters |

---

## Cross-Chapter Integration

### Callbacks to Previous Chapters

> In **Chapter 39**, we built the HDR pipeline with tone mapping. Color grading extends this by operating in the LDR space after tone mapping, where values are in the [0,1] range that a LUT covers.

> In **Chapter 40**, we implemented bloom which operates in HDR space (before tone mapping). Color grading complements bloom by working in LDR space (after tone mapping), demonstrating the complete post-processing pipeline architecture.

> The multi-pass rendering approach from **Chapter 27** (Framebuffers) underlies both bloom and color grading, showing how custom framebuffers enable complex image-space effects.

---

### Forward References

> The post-processing architecture established in Chapters 40-41 serves as the foundation for additional effects:
> - **Depth of Field**: Uses G-buffer depth to blur based on focus distance
> - **Motion Blur**: Samples velocity buffer to streak along movement
> - **Screen-Space Reflections** (Chapter 49): Ray-marches against depth buffer for reflections

> **Color grading LUTs** can be extended with temporal interpolation for cinematic sequences. Imagine a character entering a dark cave—the LUT crossfades from warm (outdoor) to cool/desaturated (cave interior) over 2 seconds, creating a smooth mood transition.

> In **Chapter 42b**, some materials give off their own light. Bloom works on the finished HDR image, so it makes them glow without any change, as long as they are brighter than the threshold.

---

## Best Practices

### Color Grading Configuration

1. **LDR space only**: Apply after tone mapping, never before.
2. **Artist workflow**: Export neutral LUT, grade in Photoshop/DaVinci, import result. The import needs a file loader, which this book does not build.
3. **Blend factor**: Allow artists to dial down LUT intensity (`u_LUTContribution < 1.0`).
4. **Multiple LUTs**: Load different LUTs for different scenes/moods, crossfade between them.
5. **Parametric as preview**: Use parametric controls for quick iteration, bake into LUT for final quality.

### General Post-Processing

1. **Order matters**: Bloom → Tone Map → Color Grade → Gamma is the standard pipeline.
2. **Toggle-able**: All effects should have an enable/disable flag for debugging.
3. **ImGui controls**: Expose all parameters for real-time tuning.
4. **Profiling**: Measure GPU time per effect to identify bottlenecks.

---

## Milestone

**Chapter 41 Complete - Color Grading**

At this point, your engine has **complete post-processing**:

**3D LUT color grading** for cinematic looks  
**Parametric color controls** (saturation, contrast, brightness)  
**Complete post-processing pipeline**: Scene → HDR → Bloom → Tone Map → Color Grade → sRGB  
**Modular architecture**: Each effect is independent and toggle-able  
**Your own LUTs**: Computed in code. Files from Photoshop or DaVinci Resolve need a loader, which we did not build  

Combined with Chapter 40's bloom implementation, you now have:

**Visual comparison**:
- **Before Chapters 40-41**: Functional PBR rendering but lacks cinematic polish
- **After Chapters 40-41**: Film-like quality with depth, glow, and mood-establishing color palettes

**Pipeline summary**:
```
Scene → HDR → Bloom Extract → Blur → Composite → Tone Map → Color Grade → Gamma → Screen
```

---

## What's Next

In **Chapter 42: Material System**, we'll build an abstraction layer for shaders and materials, preparing for component-based rendering with ECS. **Chapter 42b** then adds materials that give off their own light, and the bloom from Chapter 40 can make them glow.

> **Next:** [Chapter 42: Material System](42_MaterialSystem.md)

> **Previous:** [Chapter 40: Bloom](40_Bloom.md)

> **Index:** [Table of Contents](INDEX.md)
